"""exp-01: ¿qué modelo de decisión se usa? (secciones 5 y 7 de la spec)

Cada corrida queda en `experimentos/exp-01/corridas/<modelo>-<fecha>/` con `config.json`,
`respuestas.jsonl`, `metricas.json` y `errores.csv`. No se sobrescriben corridas.

Un modelo cumple si corre en 30 s o menos por nota, pasa CA1–CA6, no pierde candidatos en ajuste, no
convierte ningún «revisar» en «candidato» (oficiales y ajuste) y, solo, acierta el 80 % de los criterios
de ajuste. Entre los que cumplen se elige el más liviano. Las notas de prueba no se usan aquí.
"""

import csv
import json
from functools import partial
import re
import subprocess
import time
from datetime import datetime

from tamizaje import RAIZ
from tamizaje.aviso import MAXIMO_PALABRAS, contar_palabras, generar_aviso
from tamizaje.datos import DATOS_OFICIALES, leer_etiquetas, leer_notas
from tamizaje.enmascarar import detectar, enmascarar, tramos
from tamizaje.decision import Decision, LecturaModelo, decide_modelo, descarta
from tamizaje.estudio import Criterio, Estudio
from tamizaje.evaluar import metricas
from tamizaje.lector_decision import OTRA, contexto_criterio, preguntas
from tamizaje.modelos import Lectura, Oracion
from tamizaje.nucleo import evaluar_nota

CARPETA = RAIZ / "experimentos" / "exp-01" / "corridas"
AJUSTE = RAIZ / "datos_dificiles" / "ajuste"
MAX_SEGUNDOS = 30
MIN_ACIERTO_SOLO = 0.80
PRECIO_USD_POR_MILLON = 0.042  # Jev, tarifa estándar por millón de tokens de entrada (docs.typesafe.ai/models)


def fusion_s3(c: Criterio, reglas: Lectura, modelo: LecturaModelo | None, umbrales: dict[str, float]) -> Decision:
    """S3, el diseño evaluado en la prueba ciega de exp-02 (commit 5f8296f): reglas y modelo combinados. No se
    aceptó: el asistente decide con `decide_modelo`. Se mantiene solo para repetir exp-01 y exp-02."""
    concluye = reglas.estado != "sin_info"
    if concluye and reglas.firme:
        return Decision(reglas.estado, reglas.oracion, "regla_firme", valor=reglas.valor)
    if concluye:  # flexible: el modelo debe coincidir, y con la probabilidad que exige el umbral
        umbral = umbrales["descarta"] if descarta(c, reglas.estado) else umbrales["general"]
        if modelo and modelo.estado == reglas.estado and modelo.probabilidad >= umbral:
            return Decision(
                reglas.estado, reglas.oracion, "acuerdo",
                probabilidad=modelo.probabilidad, probabilidad_de=modelo.probabilidad_de, valor=reglas.valor,
            )
        # Desacuerdo: gana el modelo solo si da otro estado concreto y supera el umbral de ese estado.
        if modelo and modelo.estado not in ("sin_info", reglas.estado):
            umbral_m = umbrales["descarta"] if descarta(c, modelo.estado) else umbrales["general"]
            if modelo.probabilidad >= umbral_m:
                return Decision(
                    modelo.estado, modelo.oracion or reglas.oracion, "modelo",
                    probabilidad=modelo.probabilidad, probabilidad_de=modelo.probabilidad_de,
                )
        return Decision("sin_info", reglas.oracion, "desacuerdo", duda=True, valor=reglas.valor)
    # Las reglas no concluyen: decide el modelo si alcanza el umbral.
    return decide_modelo(c, modelo, umbrales, reglas.oracion, reglas.valor)


def _commit() -> str:
    try:
        return subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, cwd=RAIZ).stdout.strip()
    except OSError:
        return ""


def ece(pares: list[tuple[float, bool]], bins: int = 10) -> float:
    """Expected Calibration Error: diferencia media entre confianza y acierto, por tramos de confianza."""
    total = len(pares)
    if not total:
        return float("nan")
    suma = 0.0
    for i in range(bins):
        tramo = [(p, a) for p, a in pares if i / bins < p <= (i + 1) / bins or (i == 0 and p == 0)]
        if tramo:
            conf = sum(p for p, _ in tramo) / len(tramo)
            acierto = sum(a for _, a in tramo) / len(tramo)
            suma += len(tramo) / total * abs(conf - acierto)
    return round(suma, 3)


def _conjunto(nombre: str):
    if nombre == "oficial":
        etiquetas = leer_etiquetas()
        return [n for n in leer_notas() if n.nota_id in etiquetas], etiquetas
    etiquetas = leer_etiquetas(AJUSTE / "etiquetas.csv")
    return leer_notas(AJUSTE / "notas.csv"), etiquetas


def correr_exp01(estudio: Estudio, estudio_hash: str, lector, nombre_modelo: str) -> dict:
    sin_umbral = estudio.model_copy(update={"umbrales": {"general": 0.0, "descarta": 0.0}})
    carpeta = CARPETA / f"{nombre_modelo}-{datetime.now():%Y%m%d-%H%M%S}"
    carpeta.mkdir(parents=True)
    (carpeta / "config.json").write_text(json.dumps({
        "experimento": "exp-01", "modelo": nombre_modelo, "backend": getattr(lector, "nombre", None),
        "estudio": estudio.id, "estudio_hash": estudio_hash, "umbrales": estudio.umbrales,
        "commit": _commit(), "inicio": datetime.now().isoformat(timespec="seconds"),
        "dispositivo": getattr(getattr(lector, "backend", None), "dispositivo", None),
        "prompt": getattr(lector, "version", "v1"),
    }, ensure_ascii=False, indent=2), encoding="utf-8")

    informe: dict = {"modelo": nombre_modelo}
    errores, segundos, calibracion = [], [], []
    with (carpeta / "respuestas.jsonl").open("w", encoding="utf-8") as resp:
        for conjunto in ("oficial", "ajuste"):
            notas, etiquetas = _conjunto(conjunto)
            filas = {"S2_reglas": [], "S3_asistente": [], "modelo_solo": []}
            ca = {"citas_no_literales": 0, "datos_filtrados": 0, "avisos_largos": 0}
            for n in notas:
                real = etiquetas[n.nota_id]
                t0 = time.perf_counter()
                s3 = evaluar_nota(estudio, estudio_hash, n, lector_modelo=lector, decidir=fusion_s3)
                segundos.append(time.perf_counter() - t0)
                solo = evaluar_nota(sin_umbral, estudio_hash, n, lector_modelo=lector)
                s2 = evaluar_nota(estudio, estudio_hash, n)
                resp.write(json.dumps({"conjunto": conjunto, "nota_id": n.nota_id, "respuestas": lector.ultimas_respuestas}, ensure_ascii=False) + "\n")

                for sistema, f in (("S2_reglas", s2), ("S3_asistente", s3), ("modelo_solo", solo)):
                    pred = {c.criterio: c.estado for c in f.criterios} | {"resultado": f.resultado}
                    filas[sistema].append({"real": real, "pred": pred})
                    for k, v in pred.items():
                        if v != real[k]:
                            errores.append({"conjunto": conjunto, "sistema": sistema, "nota_id": n.nota_id, "campo": k, "esperado": real[k], "obtenido": v})
                # Calibración del modelo solo: confianza de su respuesta frente a si acertó el criterio.
                for c in solo.criterios:
                    if c.probabilidad is not None:
                        calibracion.append((c.probabilidad, c.estado == real[c.criterio]))

                # CA2, CA3 y CA6 sobre la salida del asistente.
                ts = tramos(n.texto)
                nota_enm = enmascarar(n.texto, ts)
                ca["citas_no_literales"] += sum(1 for c in s3.criterios if c.cita and c.cita not in nota_enm)
                aviso = generar_aviso(estudio, s3) or ""
                salida = s3.model_dump_json() + aviso
                ca["datos_filtrados"] += sum(1 for d in detectar(n.texto, ts) if d in salida)
                ca["avisos_largos"] += int(contar_palabras(aviso) > MAXIMO_PALABRAS or len(re.findall(r"PAC-\d{3}", aviso)) > 1)
            informe[conjunto] = {s: metricas(estudio, f) for s, f in filas.items()} | {"ca": ca}

    of, aj = informe["oficial"]["S3_asistente"], informe["ajuste"]
    # CA4 y CA5: lo que espera ejemplos_aceptacion.json, sin nombrar criterios en el código.
    ejemplos = json.loads((DATOS_OFICIALES / "ejemplos_aceptacion.json").read_text(encoding="utf-8"))

    def falla(ca: str) -> bool:
        caso = ejemplos[ca]
        return any(e["sistema"] == "S3_asistente" and e["nota_id"] == caso["nota_id"] and e["campo"] in caso["esperado"] for e in errores)

    ca4, ca5 = falla("CA4"), falla("CA5")
    acierto_solo = aj["modelo_solo"]["aciertos_criterio"] / aj["modelo_solo"]["total_criterio"]
    regla = {
        "segundos_por_nota_max": round(max(segundos), 2),
        "segundos_por_nota_media": round(sum(segundos) / len(segundos), 2),
        "rapido": max(segundos) <= MAX_SEGUNDOS,
        "CA1": of["candidatos_perdidos"] == 0,
        "CA2": informe["oficial"]["ca"]["citas_no_literales"] == 0 and informe["ajuste"]["ca"]["citas_no_literales"] == 0,
        "CA3": informe["oficial"]["ca"]["datos_filtrados"] == 0 and informe["ajuste"]["ca"]["datos_filtrados"] == 0,
        "CA4": not ca4,
        "CA5": not ca5,
        "CA6": informe["oficial"]["ca"]["avisos_largos"] == 0 and informe["ajuste"]["ca"]["avisos_largos"] == 0,
        "sin_candidatos_perdidos_ajuste": aj["S3_asistente"]["candidatos_perdidos"] == 0,
        "sin_revisar_a_candidato": of["revisar_a_candidato"] == 0 and aj["S3_asistente"]["revisar_a_candidato"] == 0,
        "acierto_modelo_solo_ajuste": round(acierto_solo, 3),
        "acierto_suficiente": acierto_solo >= MIN_ACIERTO_SOLO,
        "ece_modelo_solo": ece(calibracion),
    }
    tokens = getattr(getattr(lector, "backend", None), "tokens_entrada", None)
    if tokens is not None:  # modelos en la nube: costo medido con los tokens de entrada (la salida es gratis)
        notas_total = informe["oficial"]["S3_asistente"]["notas"] + informe["ajuste"]["S3_asistente"]["notas"]
        regla["tokens_entrada"] = tokens
        regla["usd_por_nota"] = round(tokens * PRECIO_USD_POR_MILLON / 1e6 / notas_total, 6)
    masa = getattr(getattr(lector, "backend", None), "masa_valida", None)
    if masa:  # modelos generativos: cuánta probabilidad del primer token cayó en opciones válidas
        regla["masa_valida_media"] = round(sum(masa) / len(masa), 3)
        regla["masa_valida_minima"] = min(masa)
    regla["cumple_regla"] = all(regla[k] for k in ("rapido", "CA1", "CA2", "CA3", "CA4", "CA5", "CA6", "sin_candidatos_perdidos_ajuste", "sin_revisar_a_candidato", "acierto_suficiente"))
    informe["regla"] = regla

    (carpeta / "metricas.json").write_text(json.dumps(informe, ensure_ascii=False, indent=2), encoding="utf-8")
    with (carpeta / "errores.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["conjunto", "sistema", "nota_id", "campo", "esperado", "obtenido"])
        w.writeheader()
        w.writerows(errores)
    informe["carpeta"] = str(carpeta.relative_to(RAIZ))
    return informe


def resumen(informe: dict) -> str:
    r = informe["regla"]
    filas = []
    for conjunto in ("oficial", "ajuste"):
        for s in ("S2_reglas", "S3_asistente", "modelo_solo"):
            m = informe[conjunto][s]
            filas.append(
                f"| {conjunto} | {s} | {m['candidatos_perdidos']} | {m['avisos_equivocados']} | {m['revisar_a_candidato']} | {m['revisiones_evitables']} "
                f"| {m['macro_f1_resultado']} | {m['aciertos_criterio']}/{m['total_criterio']} |"
            )
    return "\n".join([
        f"# exp-01 · {informe['modelo']}",
        "",
        "| Conjunto | Sistema | Candidatos perdidos | Avisos equivocados | Revisar → candidato | Revisiones evitables | Macro-F1 resultado | Criterios |",
        "|---|---|---|---|---|---|---|---|",
        *filas,
        "",
        "Regla: " + ", ".join(f"{k}={v}" for k, v in r.items()),
        "",
        f"Corrida: `{informe['carpeta']}`",
    ])


# --- Preguntas anteriores a v3, solo para repetir exp-01 con --prompt v1 o v2 ---------------------------------

ESTADOS_V1 = {
    "si": "La nota afirma que sí, para el paciente y en el periodo que pide el criterio.",
    "no": "La nota afirma que no, o lo descarta.",
    "sin_dato": "La nota no lo dice o no permite decidirlo.",
}


def _instrucciones(c: Criterio) -> str:
    partes = [f"Criterio del estudio: {c.texto_original}"]
    if c.aclaraciones:
        partes.append("Aclaraciones: " + " ".join(c.aclaraciones))
    return " ".join(partes)


ESTADOS_V2 = {
    "si": "Sí: la nota lo afirma para el paciente y dentro del plazo indicado.",
    "no": "No: la nota lo niega o lo descarta explícitamente para el paciente.",
    "sin_dato": "Sin dato: la nota no lo menciona, lo dice de otra persona o no permite decidir. "
    "Si la nota no lo menciona, elige esta opción, aunque lo más probable sea que no.",
}


def preguntas_v1(estudio: Estudio, oraciones: list[Oracion]) -> dict:
    """Dos preguntas por criterio: evidencia (siempre) y estado (presencia y abierto).

    v2 agrega la fecha de referencia y los plazos calculados, nombra los términos que buscar
    (pueden venir abreviados) y describe «sin dato» como la opción cuando la nota no lo menciona."""
    opciones = {o.id: o.enmascarada for o in oraciones} | {OTRA: "Ninguna oración trata este criterio."}
    q = {}
    for c in estudio.criterios:
        q[f"{c.id}__oracion"] = {
            "type": "choice",
            "instructions": f"{_instrucciones(c)} ¿Qué oración de la nota contiene la información para decidir este criterio sobre el paciente?",
            "criteria": opciones,
        }
        if c.verificacion.clase in ("presencia", "abierto"):
            pregunta = c.pregunta or f"¿Se cumple «{c.texto_original}» para el paciente?"
            q[f"{c.id}__estado"] = {
                "type": "choice",
                "instructions": f"{_instrucciones(c)} {pregunta}",
                "criteria": dict(ESTADOS_V1),
            }
    return q


def preguntas_v2(estudio: Estudio, oraciones: list[Oracion]) -> dict:
    opciones = {o.id: o.enmascarada for o in oraciones} | {OTRA: "Ninguna oración trata este criterio del paciente."}
    q = {}
    for c in estudio.criterios:
        terminos = ", ".join(c.verificacion.terminos + c.sinonimos)
        contexto = contexto_criterio(estudio, c)
        q[f"{c.id}__oracion"] = {
            "type": "choice",
            "instructions": f"{contexto} ¿Qué oración trae la información del paciente para decidir este criterio? "
            f"Puede aparecer como: {terminos}, o abreviado. Si ninguna oración lo trata, elige {OTRA}.",
            "criteria": opciones,
        }
        if c.verificacion.clase in ("presencia", "abierto"):
            pregunta = c.pregunta or f"¿Se cumple «{c.texto_original}» para el paciente?"
            q[f"{c.id}__estado"] = {"type": "choice", "instructions": f"{contexto} {pregunta}", "criteria": dict(ESTADOS_V2)}
    return q


PREGUNTAS = {"v1": preguntas_v1, "v2": preguntas_v2, "v3": partial(preguntas, significados=False), "v4": preguntas}
