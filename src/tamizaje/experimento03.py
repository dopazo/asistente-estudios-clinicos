"""exp-03: ¿qué campos falla el borrador automático? (sección 7 de la spec)

Para cada estudio, el borrador del modelo se compara con el archivo escrito a mano, campo por campo. Los criterios
se emparejan por `texto_original` (debe ser literal), y si no calza, por el orden. Los campos que deciden a
quién se descarta se comparan exacto; los términos se informan como cobertura, porque hay muchas listas válidas.

Además, para EST-01 se evalúan las 30 notas oficiales con solo reglas usando el borrador en vez del archivo a
mano: muestra qué cambiaría para los pacientes si alguien aprobara el borrador sin revisarlo.
"""

import json
from datetime import datetime

from tamizaje import RAIZ
from tamizaje.datos import leer_etiquetas, leer_notas
from tamizaje.estructurar import MODELO, SISTEMA, SISTEMA_BASE, estructurar
from tamizaje.estudio import Estudio, calcular_hash, cargar_estudio, leer_datos, ruta_estudio
from tamizaje.evaluar import metricas, resultados_correctos
from tamizaje.experimentos import _commit
from tamizaje.lector_reglas import normalizar
from tamizaje.nucleo import evaluar_nota

CARPETA = RAIZ / "experimentos" / "exp-03" / "corridas"
# v1: el prompt del 19-12, sin las reglas sobre cómo usa el motor cada campo; v2: el de `estudio estructurar`.
SISTEMAS = {"v1": SISTEMA_BASE, "v2": SISTEMA}

# Campos que cambian a quién se incluye o descarta: se comparan exacto.
CAMPOS = ["tipo", "clase", "minimo", "maximo", "incluye_limites", "unidad", "numero_antes", "minimo_meses",
          "ventana_meses", "lista_de_medicamentos", "aplica_si"]


def _campos(c: dict) -> dict:
    v = c.get("verificacion", {})
    unidad = v.get("unidad")
    return {
        "tipo": c.get("tipo"),
        "clase": v.get("clase"),
        "minimo": None if v.get("minimo") is None else float(v["minimo"]),
        "maximo": None if v.get("maximo") is None else float(v["maximo"]),
        "incluye_limites": v.get("incluye_limites", True) if v.get("clase") == "rango_numerico" else None,
        "unidad": normalizar(unidad).replace(" ", "") if unidad else None,
        "numero_antes": bool(v.get("numero_antes", False)),
        "minimo_meses": v.get("minimo_meses"),
        "ventana_meses": v.get("ventana_meses"),
        "lista_de_medicamentos": bool(v.get("lista_de_medicamentos", False)),
        "aplica_si": {k: (sorted(x) if isinstance(x, list) else x) for k, x in (c.get("aplica_si") or {}).items() if k != "edad_segun"} or None,
    }


def _terminos(c: dict) -> set[str]:
    v = c.get("verificacion", {})
    return {normalizar(t) for t in v.get("terminos", []) + c.get("sinonimos", [])}


def comparar(manual: dict, borrador: dict) -> dict:
    texto = {normalizar(c["texto_original"]): c for c in borrador.get("criterios", [])}
    usados = set()
    filas = []
    for i, cm in enumerate(manual["criterios"]):
        cb = texto.get(normalizar(cm["texto_original"]))
        emparejado = "texto_original"
        if cb is None and i < len(borrador.get("criterios", [])):
            cb, emparejado = borrador["criterios"][i], "orden"
        if cb is None:
            filas.append({"criterio": cm["id"], "emparejado": None, "fallas": ["no_encontrado"]})
            continue
        usados.add(id(cb))
        fm, fb = _campos(cm), _campos(cb)
        fallas = [k for k in CAMPOS if fm[k] != fb[k]]
        tm = _terminos(cm)
        filas.append({
            "criterio": cm["id"], "id_borrador": cb.get("id"), "emparejado": emparejado,
            "fallas": fallas, "detalle": {k: {"manual": fm[k], "borrador": fb[k]} for k in fallas},
            "cobertura_terminos": round(len(tm & _terminos(cb)) / len(tm), 2) if tm else None,
        })
    sobrantes = [c.get("id") for c in borrador.get("criterios", []) if id(c) not in usados]
    campos_ok = sum(len(CAMPOS) - len(f["fallas"]) for f in filas if "no_encontrado" not in f["fallas"])
    return {
        "criterios_manual": len(manual["criterios"]),
        "criterios_borrador": len(borrador.get("criterios", [])),
        "criterios_sin_fallas": sum(not f["fallas"] for f in filas),
        "campos_correctos": campos_ok,
        "campos_total": len(CAMPOS) * len(manual["criterios"]),
        "sobrantes": sobrantes,
        "cie10_igual": sorted(manual.get("cie10", {})) == sorted(borrador.get("cie10", {})),
        "fecha_igual": str(manual["fecha_referencia"]) == str(borrador.get("fecha_referencia")),
        "pendientes_borrador": borrador.get("pendientes", []),
        "por_criterio": filas,
    }


def _s2_oficial(datos: dict, a_manual: dict[str, str]) -> dict | None:
    """Solo reglas sobre las 30 notas oficiales de EST-01 con el borrador tal como salió (sin aprobar)."""
    try:
        estudio = Estudio.model_validate(datos)
    except Exception as e:  # noqa: BLE001
        return {"error": f"el borrador no cumple el esquema: {type(e).__name__}"}
    h = calcular_hash(datos)
    etiquetas = leer_etiquetas()
    filas = []
    for n in leer_notas():
        if n.nota_id not in etiquetas:
            continue
        real = etiquetas[n.nota_id]
        try:
            f = evaluar_nota(estudio, h, n)
        except Exception as e:  # noqa: BLE001  # un borrador roto puede romper la evaluación
            return {"error": f"la evaluación falla con el borrador: {type(e).__name__}: {e}"}
        # Los ids del borrador se traducen a los del archivo a mano con el emparejamiento de `comparar`;
        # un criterio que falta en el borrador cuenta como error.
        pred = {a_manual.get(c.criterio, c.criterio): c.estado for c in f.criterios} | {"resultado": f.resultado}
        filas.append({"real": real, "pred": {k: pred.get(k, "falta") for k in real}})
    manual, _ = cargar_estudio(ruta_estudio("EST-01"))
    m = metricas(manual, filas)
    return {k: m[k] for k in ("candidatos_perdidos", "revisar_a_candidato", "avisos_equivocados", "revisiones_evitables", "aciertos_criterio", "total_criterio")} | {
        "resultados_ok": resultados_correctos(m)}


def correr_exp03(estudios: dict[str, str], modelo: str = MODELO, version: str = "v1", razonamiento: str = "none") -> dict:
    """`estudios`: id → ruta (relativa a la raíz) del texto de criterios."""
    sufijo = ("" if version == "v1" else f"-{version}") + ("" if razonamiento == "none" else f"-razonamiento_{razonamiento}")
    carpeta = CARPETA / f"{modelo.replace(':', '_').replace('/', '_')}{sufijo}-{datetime.now():%Y%m%d-%H%M%S}"
    carpeta.mkdir(parents=True)
    (carpeta / "config.json").write_text(json.dumps({
        "experimento": "exp-03", "modelo": modelo if modelo.startswith("openai/") else f"ollama/{modelo}", "prompt": version, "razonamiento": razonamiento, "estudios": estudios, "commit": _commit(),
        "inicio": datetime.now().isoformat(timespec="seconds"),
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    informe = {"modelo": modelo, "prompt": version, "estudios": {}}
    for eid, fuente in estudios.items():
        inicio = datetime.now()
        ruta, crudo = estructurar(eid, RAIZ / fuente, modelo, ruta=carpeta / f"{eid}_borrador.yaml", sistema=SISTEMAS[version], razonamiento=razonamiento)
        segundos = (datetime.now() - inicio).total_seconds()
        (carpeta / f"{eid}_crudo.json").write_text(json.dumps(crudo, ensure_ascii=False, indent=2), encoding="utf-8")
        borrador = leer_datos(ruta)
        r = comparar(leer_datos(ruta_estudio(eid)), borrador)
        r["segundos"] = round(segundos, 1)
        if eid == "EST-01":
            a_manual = {f["id_borrador"]: f["criterio"] for f in r["por_criterio"] if f.get("id_borrador")}
            r["s2_oficial_con_borrador"] = _s2_oficial(borrador, a_manual)
        informe["estudios"][eid] = r
    (carpeta / "metricas.json").write_text(json.dumps(informe, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    informe["carpeta"] = str(carpeta.relative_to(RAIZ))
    return informe


def resumen(informe: dict) -> str:
    lineas = [f"# exp-03 · {informe['modelo']} · prompt {informe.get('prompt', 'v1')}", "", "| Estudio | Criterios sin fallas | Campos correctos | Sobrantes | CIE-10 | Fecha | Pendientes |", "|---|---|---|---|---|---|---|"]
    for eid, r in informe["estudios"].items():
        lineas.append(f"| {eid} | {r['criterios_sin_fallas']}/{r['criterios_manual']} | {r['campos_correctos']}/{r['campos_total']} | "
                      f"{len(r['sobrantes'])} | {'sí' if r['cie10_igual'] else 'no'} | {'sí' if r['fecha_igual'] else 'no'} | {len(r['pendientes_borrador'])} |")
    for eid, r in informe["estudios"].items():
        lineas += ["", f"## {eid}"]
        for f in r["por_criterio"]:
            lineas.append(f"- {f['criterio']}: {', '.join(f['fallas']) or 'sin fallas'} (términos {f.get('cobertura_terminos')})")
        if "s2_oficial_con_borrador" in r:
            lineas.append(f"- S2 en las 30 oficiales con el borrador: {r['s2_oficial_con_borrador']}")
    lineas += ["", f"Corrida: `{informe['carpeta']}`"]
    return "\n".join(lineas)
