"""Evaluación contra notas etiquetadas: S1 (palabras clave) frente a S2 (reglas).

Métricas en orden de importancia (sección 7 de la spec). No se usa exactitud: con pocas exclusiones,
responder siempre que una exclusión poco frecuente no se da acierta casi todo sin leer nada.
"""

import csv
import json
from pathlib import Path

from tamizaje import RAIZ
from tamizaje.datos import leer_etiquetas, leer_notas
from tamizaje.estudio import Estudio
from tamizaje.nucleo import evaluar_nota
from tamizaje.palabras_clave import evaluar_palabras_clave

RESULTADOS = RAIZ / "resultados" / "evaluacion"
CLASES_RESULTADO = ["candidato", "no_candidato", "revisar"]
CLASES_CRITERIO = ["cumple", "no_cumple", "sin_info", "no_aplica"]


def macro_f1(reales: list[str], predichos: list[str], clases: list[str]) -> float:
    f1s = []
    for k in clases:
        vp = sum(r == k and p == k for r, p in zip(reales, predichos))
        fp = sum(r != k and p == k for r, p in zip(reales, predichos))
        fn = sum(r == k and p != k for r, p in zip(reales, predichos))
        if vp + fp + fn == 0:
            continue  # clase ausente en ambos: no cuenta
        f1s.append(2 * vp / (2 * vp + fp + fn))
    return sum(f1s) / len(f1s)


def resultados_correctos(m: dict) -> int:
    """Notas cuyo resultado coincide con la etiqueta: la diagonal de la matriz de confusión de `metricas`."""
    return sum(m["confusion_resultado"][k][k] for k in m["confusion_resultado"])


def metricas(estudio: Estudio, filas: list[dict]) -> dict:
    """`filas`: una por nota con `real`, `pred` y los estados reales y predichos por criterio."""
    reales = [f["real"]["resultado"] for f in filas]
    pred = [f["pred"]["resultado"] for f in filas]
    ids = [c.id for c in estudio.criterios]
    por_criterio = {}
    for k in ids:
        r = [f["real"][k] for f in filas]
        p = [f["pred"][k] for f in filas]
        por_criterio[k] = {"aciertos": sum(a == b for a, b in zip(r, p)), "total": len(r), "macro_f1": round(macro_f1(r, p, CLASES_CRITERIO), 3)}
    confusion = {r: {p: sum(a == r and b == p for a, b in zip(reales, pred)) for p in CLASES_RESULTADO} for r in CLASES_RESULTADO}
    return {
        "notas": len(filas),
        "candidatos_perdidos": confusion["candidato"]["no_candidato"],
        "avisos_equivocados": sum(r == "no_candidato" and p != "no_candidato" for r, p in zip(reales, pred)),
        "macro_f1_resultado": round(macro_f1(reales, pred, CLASES_RESULTADO), 3),
        "revisiones_evitables": sum(p == "revisar" and r != "revisar" for r, p in zip(reales, pred)),
        # R5: falta un dato, pero se informa «posible candidato» (el dato faltante se dio por resuelto).
        "revisar_a_candidato": confusion["revisar"]["candidato"],
        "macro_f1_criterio": round(sum(v["macro_f1"] for v in por_criterio.values()) / len(ids), 3),
        "aciertos_criterio": sum(v["aciertos"] for v in por_criterio.values()),
        "total_criterio": sum(v["total"] for v in por_criterio.values()),
        "confusion_resultado": confusion,
        "por_criterio": por_criterio,
    }


def evaluar_oficial(estudio: Estudio, estudio_hash: str, salida: Path | None = None) -> dict:
    etiquetas = leer_etiquetas()
    notas = [n for n in leer_notas() if n.nota_id in etiquetas]
    filas = {"S1_palabras_clave": [], "S2_reglas": []}
    errores = []
    for n in notas:
        real = etiquetas[n.nota_id]
        estados_s1, res_s1 = evaluar_palabras_clave(estudio, n)
        ficha = evaluar_nota(estudio, estudio_hash, n)
        estados_s2 = {c.criterio: c.estado for c in ficha.criterios}
        filas["S1_palabras_clave"].append({"real": real, "pred": {**estados_s1, "resultado": res_s1}})
        filas["S2_reglas"].append({"real": real, "pred": {**estados_s2, "resultado": ficha.resultado}})
        for sistema, est, res in (("S1_palabras_clave", estados_s1, res_s1), ("S2_reglas", estados_s2, ficha.resultado)):
            for k, v in {**est, "resultado": res}.items():
                if v != real[k]:
                    errores.append({"sistema": sistema, "nota_id": n.nota_id, "campo": k, "esperado": real[k], "obtenido": v})

    informe = {
        "estudio": estudio.id,
        "estudio_hash": estudio_hash,
        "conjunto": "oficial",
        "sistemas": {s: metricas(estudio, f) for s, f in filas.items()},
    }
    salida = salida or RESULTADOS
    salida.mkdir(parents=True, exist_ok=True)
    base = salida / f"{estudio.id}_oficial"
    base.with_suffix(".json").write_text(json.dumps(informe, ensure_ascii=False, indent=2), encoding="utf-8")
    with base.with_name(base.name + "_errores.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["sistema", "nota_id", "campo", "esperado", "obtenido"])
        w.writeheader()
        w.writerows(errores)
    base.with_suffix(".md").write_text(tabla_markdown(informe), encoding="utf-8")
    return informe


def tabla_markdown(informe: dict) -> str:
    s = informe["sistemas"]
    nombres = list(s)
    filas = [
        ("Candidatos perdidos (meta 0)", "candidatos_perdidos"),
        ("Avisos equivocados", "avisos_equivocados"),
        ("Macro-F1 del resultado", "macro_f1_resultado"),
        ("Revisiones evitables", "revisiones_evitables"),
        ("Macro-F1 por criterio", "macro_f1_criterio"),
    ]
    lineas = [
        f"# {informe['estudio']}: notas oficiales etiquetadas ({s[nombres[0]]['notas']})",
        "",
        "| Métrica | " + " | ".join(nombres) + " |",
        "|---|" + "---|" * len(nombres),
    ]
    for etiqueta, clave in filas:
        lineas.append(f"| {etiqueta} | " + " | ".join(str(s[n][clave]) for n in nombres) + " |")
    lineas.append(
        "| Criterios acertados | " + " | ".join(f"{s[n]['aciertos_criterio']}/{s[n]['total_criterio']}" for n in nombres) + " |"
    )
    lineas += ["", "Hash del estudio: `" + informe["estudio_hash"] + "`", ""]
    return "\n".join(lineas)
