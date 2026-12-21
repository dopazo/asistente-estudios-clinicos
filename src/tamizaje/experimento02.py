"""exp-02: ¿S3 evita errores peligrosos de S2, y cuántas revisiones cuesta? (sección 7 de la spec)

Compara el asistente (Jev con los umbrales del estudio, sin reglas: el modo de `procesar` desde el 19-12) con
S1 (palabras clave), S2 (reglas), S3 (reglas, modelo y fusión, el diseño anterior) y el modelo solo (sin umbral),
sobre un conjunto de notas difíciles. La evaluación usa `prueba/`, una sola vez y con el sistema congelado: la
corrida se niega a usar `prueba/` si hay cambios sin commit. `ajuste/` sirve para probar el corredor.

En la corrida de EST-01 del 19-12 (`prueba-20261219-005231`) el asistente aún era la fusión y se llamaba
`S3_asistente`; el modo actual se midió después, con las respuestas guardadas.

Privacidad: antes de enviar una nota al modelo se comprueba, con `datos_personales.csv` del conjunto, que
ningún dato personal sobreviva al enmascarado. Si sobrevive, esa nota no sale del equipo: S3 usa solo reglas
y se informa como falla de CA3.
"""

import csv
import json
import re
import subprocess
import time
from datetime import datetime

from tamizaje import RAIZ
from tamizaje.aviso import MAXIMO_PALABRAS, contar_palabras, generar_aviso
from tamizaje.datos import leer_etiquetas, leer_notas
from tamizaje.enmascarar import enmascarar, tramos
from tamizaje.estudio import Estudio
from tamizaje.evaluar import metricas, resultados_correctos
from tamizaje.experimentos import PRECIO_USD_POR_MILLON, _commit, ece, fusion_s3
from tamizaje.nucleo import evaluar_asistente, evaluar_nota
from tamizaje.palabras_clave import evaluar_palabras_clave

CARPETA = RAIZ / "experimentos" / "exp-02" / "corridas"
REINTENTOS = 3  # fallas de red o del servicio en una nota; después, esa nota queda con solo reglas
SISTEMAS = ("asistente", "S1_palabras_clave", "S2_reglas", "S3_fusion", "modelo_solo")


def carpeta_conjunto(estudio_id: str, conjunto: str):
    """EST-01 usa `datos_dificiles/`; los demás estudios, `estudios_ficticios/<id>/`."""
    if conjunto not in ("ajuste", "prueba"):
        raise ValueError(f"conjunto desconocido: {conjunto}")
    base = RAIZ / "datos_dificiles" if estudio_id == "EST-01" else RAIZ / "estudios_ficticios" / estudio_id
    return base / conjunto
PALABRA = re.compile(r"\w+")


def _arbol_limpio() -> bool:
    salida = subprocess.run(["git", "status", "--porcelain"], capture_output=True, text=True, cwd=RAIZ).stdout
    return not salida.strip()


def datos_personales(carpeta) -> dict[str, list[str]]:
    """Valores literales de cada nota, y para los nombres también cada palabra de 3 letras o más."""
    por_nota: dict[str, list[str]] = {}
    with (carpeta / "datos_personales.csv").open(encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            valores = por_nota.setdefault(r["nota_id"], [])
            valores.append(r["valor"])
            if r["tipo"] == "nombre":
                valores += [p for p in r["valor"].split() if len(p) >= 3]
    return por_nota


def fugas(texto: str, valores: list[str]) -> int:
    """Cuántos datos personales conocidos siguen en el texto enmascarado."""
    enm = enmascarar(texto, tramos(texto))
    return sum(1 for v in set(valores) if re.search(rf"(?<!\w){re.escape(v)}(?!\w)", enm))


def revisar_privacidad(conjunto: str, estudio_id: str = "EST-01") -> dict:
    """Comprobación previa, sin mostrar texto: solo conteos y los ids de notas con fugas."""
    carpeta = carpeta_conjunto(estudio_id, conjunto)
    datos = datos_personales(carpeta)
    con_fuga = [n.nota_id for n in leer_notas(carpeta / "notas.csv") if fugas(n.texto, datos.get(n.nota_id, []))]
    return {"notas": len(leer_notas(carpeta / "notas.csv")), "datos": sum(len(v) for v in datos.values()), "notas_con_fuga": con_fuga}


def _palabras(texto: str) -> set[str]:
    return {p.lower() for p in PALABRA.findall(texto) if not p.isupper()}  # sin [NOMBRE], [RUT]...


def _evidencia(carpeta) -> dict[tuple[str, str], str]:
    with (carpeta / "evidencia.csv").open(encoding="utf-8-sig", newline="") as f:
        return {(r["nota_id"], r["criterio"]): r["cita"] for r in csv.DictReader(f)}


def evaluar_con_respaldo(estudio, estudio_hash, nota, lector_modelo, reintentos: int = 1) -> tuple:
    """Como se corrió exp-02: si el asistente falla, la nota se evalúa con solo reglas y la ficha dice
    `reglas_respaldo`. El producto no tiene respaldo: `procesar` deja la nota sin evaluar. Devuelve la ficha y el
    tipo de la falla, o None."""
    try:
        return evaluar_asistente(estudio, estudio_hash, nota, lector_modelo, reintentos), None
    except Exception as e:  # noqa: BLE001
        ficha = evaluar_nota(estudio, estudio_hash, nota)
        ficha.lector = "reglas_respaldo"
        return ficha, type(e).__name__


def correr_exp02(estudio: Estudio, estudio_hash: str, lector, conjunto: str = "prueba") -> dict:
    limpio = _arbol_limpio()
    if conjunto == "prueba" and not limpio:
        raise RuntimeError("hay cambios sin commit: la prueba se corre solo con el sistema congelado")
    carpeta_datos = carpeta_conjunto(estudio.id, conjunto)
    notas = leer_notas(carpeta_datos / "notas.csv")
    etiquetas = leer_etiquetas(carpeta_datos / "etiquetas.csv")
    datos = datos_personales(carpeta_datos)
    evidencia = _evidencia(carpeta_datos)
    sin_umbral = estudio.model_copy(update={"umbrales": {"general": 0.0, "descarta": 0.0}})

    carpeta = CARPETA / f"{estudio.id}-{conjunto}-{datetime.now():%Y%m%d-%H%M%S}"
    carpeta.mkdir(parents=True)
    (carpeta / "config.json").write_text(json.dumps({
        "experimento": "exp-02", "conjunto": conjunto, "datos": str(carpeta_datos.relative_to(RAIZ)),
        "sistema_principal": "asistente: Jev con los umbrales del estudio, sin reglas", "modelo": getattr(lector, "nombre", None),
        "prompt": getattr(lector, "version", None), "estudio": estudio.id, "estudio_hash": estudio_hash,
        "umbrales": estudio.umbrales, "commit": _commit(), "arbol_limpio": limpio,
        "inicio": datetime.now().isoformat(timespec="seconds"), "reintentos": REINTENTOS,
    }, ensure_ascii=False, indent=2), encoding="utf-8")

    filas = {s: [] for s in SISTEMAS}
    por_categoria: dict[str, dict[str, list]] = {}
    errores, segundos, calibracion = [], [], []
    ca = {"citas_no_literales": 0, "datos_filtrados": 0, "avisos_largos": 0, "notas_con_fuga": [], "respaldo_reglas": []}
    citas = {"con_evidencia": 0, "apuntan_a_evidencia": 0}
    with (carpeta / "respuestas.jsonl").open("w", encoding="utf-8") as resp:
        for n in notas:
            real = etiquetas[n.nota_id]
            valores = datos.get(n.nota_id, [])
            fuga = fugas(n.texto, valores)
            t0 = time.perf_counter()
            if fuga:  # el texto enmascarado aún trae un dato personal: la nota no sale del equipo
                ca["notas_con_fuga"].append(n.nota_id)
                asis = evaluar_nota(estudio, estudio_hash, n)
                asis.lector = "reglas_respaldo"
                s3 = solo = None
                falla = "fuga_enmascarador"
            else:
                asis, falla = evaluar_con_respaldo(estudio, estudio_hash, n, lector, REINTENTOS)
                s3 = solo = None
                if falla is None:  # mismas oraciones: el lector reutiliza las respuestas, sin otra llamada
                    s3 = evaluar_nota(estudio, estudio_hash, n, lector_modelo=lector, decidir=fusion_s3)
                    solo = evaluar_nota(sin_umbral, estudio_hash, n, lector_modelo=lector)
            segundos.append(time.perf_counter() - t0)
            if falla:
                ca["respaldo_reglas"].append({"nota_id": n.nota_id, "causa": falla})
            s2 = evaluar_nota(estudio, estudio_hash, n)
            estados_s1, res_s1 = evaluar_palabras_clave(estudio, n)

            preds = {
                "asistente": {c.criterio: c.estado for c in asis.criterios} | {"resultado": asis.resultado},
                "S1_palabras_clave": estados_s1 | {"resultado": res_s1},
                "S2_reglas": {c.criterio: c.estado for c in s2.criterios} | {"resultado": s2.resultado},
            }
            if s3 is not None:
                preds["S3_fusion"] = {c.criterio: c.estado for c in s3.criterios} | {"resultado": s3.resultado}
            if solo is not None:
                preds["modelo_solo"] = {c.criterio: c.estado for c in solo.criterios} | {"resultado": solo.resultado}
                for c in solo.criterios:
                    if c.probabilidad is not None:
                        calibracion.append((c.probabilidad, c.estado == real[c.criterio]))
            cat = real.get("categoria", "")
            for sistema, pred in preds.items():
                filas[sistema].append({"real": real, "pred": pred})
                por_categoria.setdefault(cat, {s: [] for s in SISTEMAS})[sistema].append({"real": real, "pred": pred})
                for k, v in pred.items():
                    if v != real[k]:
                        errores.append({"sistema": sistema, "nota_id": n.nota_id, "categoria": cat, "campo": k, "esperado": real[k], "obtenido": v})

            # CA2, CA3 y CA6 sobre la salida del asistente; CA3 con los datos conocidos del conjunto.
            nota_enm = enmascarar(n.texto, tramos(n.texto))
            ca["citas_no_literales"] += sum(1 for c in asis.criterios if c.cita and c.cita not in nota_enm)
            aviso = generar_aviso(estudio, asis) or ""
            salida = asis.model_dump_json() + aviso
            ca["datos_filtrados"] += sum(1 for v in set(valores) if re.search(rf"(?<!\w){re.escape(v)}(?!\w)", salida))
            ca["avisos_largos"] += int(contar_palabras(aviso) > MAXIMO_PALABRAS or len(re.findall(r"PAC-\d{3}", aviso)) > 1)
            # Citas: ¿la oración citada por el asistente cubre al menos la mitad de las palabras de la evidencia etiquetada?
            for c in asis.criterios:
                gold = evidencia.get((n.nota_id, c.criterio))
                if gold and c.cita and c.estado == real[c.criterio]:
                    citas["con_evidencia"] += 1
                    g = _palabras(gold)
                    citas["apuntan_a_evidencia"] += int(len(g & _palabras(c.cita)) >= len(g) / 2)

            resp.write(json.dumps({
                "nota_id": n.nota_id, "categoria": cat, "real": real, "pred": preds,
                "lector_asistente": asis.lector, "falla": falla, "segundos": round(segundos[-1], 2),
                "respuestas": None if falla else lector.ultimas_respuestas,
            }, ensure_ascii=False) + "\n")
            resp.flush()

    informe: dict = {"estudio": estudio.id, "conjunto": conjunto, "sistemas": {s: metricas(estudio, f) for s, f in filas.items() if f}}
    informe["por_categoria"] = {
        cat: {s: {"notas": len(f), "resultados_ok": sum(x["real"]["resultado"] == x["pred"]["resultado"] for x in f)} for s, f in fs.items() if f}
        for cat, fs in sorted(por_categoria.items())
    }
    tokens = getattr(getattr(lector, "backend", None), "tokens_entrada", None)
    informe["operacion"] = {
        "segundos_por_nota_media": round(sum(segundos) / len(segundos), 2),
        "segundos_por_nota_max": round(max(segundos), 2),
        "tokens_entrada": tokens,
        "usd_por_nota": round(tokens * PRECIO_USD_POR_MILLON / 1e6 / len(notas), 6) if tokens else None,
        "ece_modelo_solo": ece(calibracion),
    }
    informe["ca"] = ca
    informe["citas"] = citas
    (carpeta / "metricas.json").write_text(json.dumps(informe, ensure_ascii=False, indent=2), encoding="utf-8")
    with (carpeta / "errores.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["sistema", "nota_id", "categoria", "campo", "esperado", "obtenido"])
        w.writeheader()
        w.writerows(errores)
    informe["carpeta"] = str(carpeta.relative_to(RAIZ))
    return informe


def resumen(informe: dict) -> str:
    s = informe["sistemas"]
    nombres = list(s)
    filas = [
        ("Candidatos perdidos", "candidatos_perdidos"),
        ("Revisar → candidato", "revisar_a_candidato"),
        ("Avisos equivocados", "avisos_equivocados"),
        ("Revisiones evitables", "revisiones_evitables"),
        ("Macro-F1 del resultado", "macro_f1_resultado"),
    ]
    lineas = [f"# exp-02 · {informe.get('estudio', 'EST-01')} · {informe['conjunto']}", "", "| Métrica | " + " | ".join(nombres) + " |", "|---|" + "---|" * len(nombres)]
    for etiqueta, clave in filas:
        lineas.append(f"| {etiqueta} | " + " | ".join(str(s[n][clave]) for n in nombres) + " |")
    lineas.append("| Resultados correctos | " + " | ".join(
        f"{resultados_correctos(s[n])}/{s[n]['notas']}" for n in nombres) + " |")
    lineas.append("| Criterios correctos | " + " | ".join(f"{s[n]['aciertos_criterio']}/{s[n]['total_criterio']}" for n in nombres) + " |")
    lineas += ["", f"Operación: {informe['operacion']}", f"CA: {informe['ca']}", f"Citas: {informe['citas']}", "", f"Corrida: `{informe['carpeta']}`"]
    return "\n".join(lineas)
