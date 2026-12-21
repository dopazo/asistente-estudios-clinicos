"""¿La fusión ayudó o estorbó? Recalcula, con las respuestas guardadas de una corrida de exp-01 (sin
llamar al modelo), qué pasa en cada criterio donde las reglas no son firmes, y quién acertaba.

    uv run python scripts/analizar_fusion.py experimentos/exp-01/corridas/<corrida>
"""

import json
import sys
from collections import Counter
from pathlib import Path

from tamizaje.datos import leer_etiquetas, leer_notas
from tamizaje.enmascarar import tramos
from tamizaje.estudio import cargar_estudio, ruta_estudio
from tamizaje.decision import descarta
from tamizaje.lector_decision import interpretar
from tamizaje.lector_reglas import leer_nota
from tamizaje.oraciones import dividir

RAIZ = Path(__file__).resolve().parents[1]


def main(corrida: Path) -> None:
    est, _ = cargar_estudio(ruta_estudio("EST-01"))
    ajuste = RAIZ / "datos_dificiles" / "ajuste"
    conjuntos = {
        "oficial": ({n.nota_id: n for n in leer_notas()}, leer_etiquetas()),
        "ajuste": ({n.nota_id: n for n in leer_notas(ajuste / "notas.csv")}, leer_etiquetas(ajuste / "etiquetas.csv")),
    }
    casos = Counter()
    detalle = []
    for linea in (corrida / "respuestas.jsonl").open(encoding="utf-8"):
        d = json.loads(linea)
        notas, etiquetas = conjuntos[d["conjunto"]]
        if d["nota_id"] not in etiquetas:
            continue
        n, real = notas[d["nota_id"]], etiquetas[d["nota_id"]]
        oraciones = dividir(n.texto, tramos(n.texto))
        reglas = leer_nota(est.criterios, oraciones, est.fecha_referencia)
        modelo = interpretar(est, oraciones, d["respuestas"])
        for c in est.criterios:
            r, m, verdad = reglas[c.id], modelo[c.id], real[c.id]
            if r.firme or verdad == "no_aplica":
                continue
            umbral = est.umbrales["descarta"] if descarta(c, m.estado) else est.umbrales["general"]
            if r.estado != "sin_info":  # regla dudosa
                if m.estado == r.estado:
                    tipo = "acuerdo, sobre umbral" if m.probabilidad >= umbral else "acuerdo, bajo umbral → revisar"
                elif m.estado != "sin_info" and m.probabilidad >= umbral:
                    tipo = "desacuerdo, modelo sobre umbral → modelo"  # fusión desde el 19-12
                else:
                    tipo = "desacuerdo → revisar"
            else:  # las reglas no encontraron nada
                if m.estado == "sin_info":
                    tipo = "sin regla, modelo sin dato"
                else:
                    tipo = "sin regla, modelo sobre umbral" if m.probabilidad >= umbral else "sin regla, modelo bajo umbral → revisar"
            quien = ("regla ✓" if r.estado == verdad else "regla ✗") + " / " + ("modelo ✓" if m.estado == verdad else "modelo ✗")
            casos[(tipo, quien)] += 1
            detalle.append((d["conjunto"], n.nota_id, c.id, tipo, r.estado, m.estado, round(m.probabilidad, 2), verdad))
    for (tipo, quien), k in sorted(casos.items()):
        print(f"{k:3d}  {tipo:42s} {quien}")
    print()
    for fila in detalle:
        if "desacuerdo" in fila[3] or "bajo umbral" in fila[3]:
            print(fila)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
