"""Datos reales por nota para la sección «Cómo se mide» de docs/arquitectura.html. No llama a ningún modelo.

Por nota y por sistema (S1 palabras clave, S2 reglas, asistente) guarda el resultado y los criterios errados, en
dos momentos:
- `unica`: lo que dio la corrida única con el sistema congelado (prueba de EST-01: commit `5f8296f`, cuando el
  asistente aún era la fusión; EST-02: commit `c965c4b`). Sale de los `respuestas.jsonl` guardados.
- `hoy`: el código y los archivos de estudio actuales, con las respuestas de Jev guardadas
  (`notas/respuestas_jev.jsonl`). En las notas de prueba es post hoc.
Oficiales y ajuste no tienen corrida única: se usan al desarrollar, así que solo tienen `hoy`.

También exporta, para la sección «El archivo del estudio», cada criterio escrito a mano y en los borradores de
exp-03, marcando qué valores aparecen en el texto de criterios y qué campos difieren del archivo a mano.

    uv run python scripts/exportar_html.py
"""

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from medir_con_respuestas_guardadas import CONJUNTOS  # noqa: E402

from tamizaje import RAIZ  # noqa: E402
from tamizaje.datos import carpeta_conjunto, leer_etiquetas, leer_notas  # noqa: E402
from tamizaje.estudio import leer_datos  # noqa: E402
from tamizaje.lector_reglas import normalizar  # noqa: E402
from tamizaje.estudio import cargar_estudio, ruta_criterios, ruta_estudio  # noqa: E402
from tamizaje.evaluar import _pred  # noqa: E402
from tamizaje.lector_decision import LectorDecision  # noqa: E402
from tamizaje.modelo_nube import DatosPersonalesEnSolicitud, JevGuardado  # noqa: E402
from tamizaje.nucleo import evaluar_nota  # noqa: E402
from tamizaje.palabras_clave import evaluar_palabras_clave  # noqa: E402

HTML = RAIZ / "docs" / "arquitectura.html"
CORRIDAS = RAIZ / "experimentos" / "exp-02" / "corridas"
UNICA_EST01 = CORRIDAS / "prueba-20261219-005231" / "respuestas.jsonl"
UNICA_EST02 = CORRIDAS / "EST-02-prueba-20261219-152755" / "respuestas.jsonl"


def _par(pred: dict, real: dict) -> list:
    """[resultado, criterios errados]."""
    return [pred["resultado"], [k for k in real if k not in ("resultado", "categoria") and pred.get(k) != real[k]]]


def _jsonl(ruta: Path) -> dict:
    return {json.loads(x)["nota_id"]: json.loads(x) for x in ruta.open(encoding="utf-8")}


def _hoy(estudio, h, n, real, lector) -> dict:
    """Los tres sistemas con el código actual. Una nota que la barrera bloquea queda sin evaluar: va a revisión, con
    todos los criterios sin información."""
    s1, r1 = evaluar_palabras_clave(estudio, n)
    try:
        asistente = _pred(evaluar_nota(estudio, h, n, lector_modelo=lector))
    except DatosPersonalesEnSolicitud:
        asistente = {c.id: "sin_info" for c in estudio.criterios} | {"resultado": "revisar"}
    return {"S1": _par(s1 | {"resultado": r1}, real), "S2": _par(_pred(evaluar_nota(estudio, h, n)), real), "A": _par(asistente, real)}


def est01() -> list[dict]:
    estudio, h = cargar_estudio(ruta_estudio("EST-01"))
    unica, lector = _jsonl(UNICA_EST01), LectorDecision(JevGuardado())
    filas = []
    for conjunto, (rn, re_, _) in CONJUNTOS.items():
        etiquetas = leer_etiquetas(re_) if re_ else leer_etiquetas()
        notas = [n for n in (leer_notas(rn) if rn else leer_notas()) if n.nota_id in etiquetas]
        for n in notas:
            real = etiquetas[n.nota_id]
            hoy = _hoy(estudio, h, n, real, lector)
            fila = {"id": n.nota_id, "est": "EST-01", "conj": conjunto, "real": real["resultado"], "cat": real.get("categoria", ""), "hoy": hoy}
            if conjunto == "prueba":
                p = unica[n.nota_id]["pred"]
                fila["unica"] = {"S1": _par(p["S1_palabras_clave"], real), "S2": _par(p["S2_reglas"], real), "A": _par(p["S3_asistente"], real)}
            filas.append(fila)
    return filas


def est02() -> list[dict]:
    estudio, h = cargar_estudio(ruta_estudio("EST-02"))
    unica, lector = _jsonl(UNICA_EST02), LectorDecision(JevGuardado())
    notas = {n.nota_id: n for n in leer_notas(carpeta_conjunto("EST-02", "prueba") / "notas.csv")}
    filas = []
    for nid, u in unica.items():
        real = u["real"]
        par = lambda r, k: _par(r["pred"][k], real)  # noqa: E731
        filas.append({
            "id": nid, "est": "EST-02", "conj": "prueba", "real": real["resultado"], "cat": real.get("categoria", ""),
            "unica": {"S1": par(u, "S1_palabras_clave"), "S2": par(u, "S2_reglas"), "A": par(u, "asistente")},
            "hoy": _hoy(estudio, h, notas[nid], real, lector),
        })
    return filas


EXP03 = RAIZ / "experimentos" / "exp-03" / "corridas"
BORRADORES = {  # nombre visible: carpeta de la corrida
    "GPT-6 Luna · prompt v1": "openai_gpt-6-luna-20261219-150326",
    "GPT-6 Luna · prompt v2": "openai_gpt-6-luna-v2-20261219-154053",
    "GPT-6 Luna · v2, otra corrida": "openai_gpt-6-luna-v2-20261220-151640",
    "GPT-6 Sol · prompt v2": "openai_gpt-6-sol-v2-20261220-151833",
    "GPT-6.2 Sol · v2, razonamiento low": "openai_gpt-6.2-sol-v2-razonamiento_low-20261220-152040",
    "MedGemma 2 · prompt v1": "medgemma2_e4b-20261219-143618",
}
CAMPOS_VERIF = ["clase", "terminos", "unidad", "minimo", "maximo", "incluye_limites", "numero_antes", "minimo_meses",
                "ventana_meses", "lista_de_medicamentos"]


def _lineas(c: dict, texto: str, fallas: list[str]) -> list[list]:
    """[campo, valor, ¿está en el texto?, ¿difiere del archivo a mano?] por línea."""
    t = normalizar(texto)

    def en_texto(v) -> bool:
        vals = v if isinstance(v, list) else [v]
        return all(normalizar(f"{x:g}".replace(".", ",") if isinstance(x, float) else str(x)) in t for x in vals)

    v = c.get("verificacion", {})
    out = [["tipo", c["tipo"], True, "tipo" in fallas]]
    for k in CAMPOS_VERIF:
        if k in v and v[k] not in (None, [], False) or (k == "incluye_limites" and v.get("clase") == "rango_numerico" and k in v):
            out.append([k, v[k], en_texto(v[k]) if k not in ("clase", "incluye_limites", "numero_antes", "lista_de_medicamentos") else False, k in fallas])
    if c.get("aplica_si"):
        out.append(["aplica_si", {k: x for k, x in c["aplica_si"].items()}, False, "aplica_si" in fallas])
    for k in ("sinonimos", "no_cuentan", "contexto", "pregunta", "aclaraciones"):
        if c.get(k):
            out.append([k, c[k], en_texto(c[k]), False])
    for estado, frases in (c.get("equivalentes") or {}).items():
        out.append([f"equivalentes.{estado}", frases, en_texto(frases), False])
    for e in c.get("ejemplos", []):
        out.append(["ejemplo", f"«{e['frase']}» → {e['estado']}", en_texto(e["frase"]), False])
    return out


def borradores() -> dict:
    fuentes = {e: ruta_criterios(e) for e in ("EST-01", "EST-02")}
    out = {}
    for est, fuente in fuentes.items():
        texto = fuente.read_text(encoding="utf-8")
        mano = leer_datos(ruta_estudio(est))
        crit = [{"id": c["id"], "texto": c["texto_original"], "fuentes": {"A mano (aprobado)": {"lineas": _lineas(c, texto, []), "pendientes": []}}} for c in mano["criterios"]]
        resumen = {}
        for nombre, carpeta in BORRADORES.items():
            m = __import__("json").loads((EXP03 / carpeta / "metricas.json").read_text(encoding="utf-8"))["estudios"][est]
            b = leer_datos(EXP03 / carpeta / f"{est}_borrador.yaml")
            por_id = {c["id"]: c for c in b["criterios"]}
            for fila, cr in zip(m["por_criterio"], crit):
                cb = por_id.get(fila.get("id_borrador"))
                pend = [p.split(": ", 1)[1] for p in b.get("pendientes", []) if cb and p.startswith(cb["id"] + ":")]
                cr["fuentes"][nombre] = {"lineas": _lineas(cb, texto, fila["fallas"]) if cb else [], "pendientes": pend, "id": cb and cb["id"]}
            s2 = m.get("s2_oficial_con_borrador")
            resumen[nombre] = {"campos": f"{m['campos_correctos']}/{m['campos_total']}", "pendientes": len(m["pendientes_borrador"]),
                               "s2": s2 and f"{s2['resultados_ok']}/30", "perdidos": s2 and s2["candidatos_perdidos"]}
        out[est] = {"criterios": crit, "resumen": resumen}
    return out


def main():
    datos = {"notas": est01() + est02(), "borradores": borradores()}
    bloque = (
        "/* DATOS_MEDICION:inicio (scripts/exportar_html.py) */\n"
        f"const DATOS_MEDICION = {json.dumps(datos, ensure_ascii=False, separators=(',', ':'))};\n"
        "/* DATOS_MEDICION:fin */"
    )
    html = HTML.read_text(encoding="utf-8")
    patron = re.compile(r"/\* DATOS_MEDICION:inicio.*?/\* DATOS_MEDICION:fin \*/", re.S)
    if not patron.search(html):
        raise SystemExit("faltan los marcadores DATOS_MEDICION en el HTML")
    HTML.write_text(patron.sub(lambda _: bloque, html), encoding="utf-8")
    # Comprobación: mismas cifras que los resultados publicados.
    for est, conj, modo, esperado in (("EST-01", "prueba", "unica", 23), ("EST-01", "prueba", "hoy", 28), ("EST-02", "prueba", "unica", 6), ("EST-02", "prueba", "hoy", 8), ("EST-01", "oficial", "hoy", 30), ("EST-01", "ajuste", "hoy", 12)):
        ok = sum(f[modo]["A"][0] == f["real"] for f in datos["notas"] if f["est"] == est and f["conj"] == conj)
        assert ok == esperado, (est, conj, modo, ok)
    print(f"{len(datos['notas'])} notas escritas en {HTML.relative_to(RAIZ)}")


if __name__ == "__main__":
    main()
