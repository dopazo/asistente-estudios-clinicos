"""Recuento post hoc de las citas de exp-02 con la convención del 18-12: la cita es correcta si la oración
citada está dentro de la evidencia de referencia. Sin llamar al modelo: reutiliza las respuestas guardadas.

Las marcas de la cita ([NOMBRE], [RUT]...) se comparan como comodines contra la referencia original; así no
hace falta enmascarar la referencia aislada, que sin contexto puede tapar palabras como «HbA1c».

    uv run python scripts/recontar_citas_exp02.py [carpeta_de_la_corrida]
"""

import csv
import json
import re
import sys
from collections import Counter

from tamizaje import RAIZ
from tamizaje.datos import leer_etiquetas, leer_notas
from tamizaje.estudio import cargar_estudio, ruta_estudio
from tamizaje.lector_decision import LectorDecision
from tamizaje.experimentos import fusion_s3
from tamizaje.nucleo import evaluar_nota

DATOS = RAIZ / "datos_dificiles" / "prueba"
CORRIDA = RAIZ / "experimentos" / "exp-02" / "corridas" / (sys.argv[1] if len(sys.argv) > 1 else "prueba-20261219-005231")


class Guardadas:
    """Devuelve las respuestas de Jev guardadas en la corrida, nota por nota."""

    nombre = "respuestas guardadas"

    def __init__(self):
        filas = map(json.loads, (CORRIDA / "respuestas.jsonl").open(encoding="utf-8"))
        self.por_nota = {f["nota_id"]: f["respuestas"] for f in filas}
        self.actual = None

    def decidir(self, estado, preguntas):
        return self.por_nota[self.actual]


def patron(cita: str) -> re.Pattern:
    partes = re.split(r"\[[A-Z]+\]", cita.strip().rstrip(".;").strip())
    return re.compile(r".+?".join(re.escape(p) for p in partes))


def main():
    estudio, h = cargar_estudio(ruta_estudio("EST-01"))
    backend = Guardadas()
    lector = LectorDecision(backend)
    with (DATOS / "evidencia.csv").open(encoding="utf-8-sig", newline="") as f:
        evidencia = {(r["nota_id"], r["criterio"]): r["cita"] for r in csv.DictReader(f)}
    etiquetas = leer_etiquetas(DATOS / "etiquetas.csv")
    cuenta = Counter()
    for n in leer_notas(DATOS / "notas.csv"):
        backend.actual = n.nota_id
        ficha = evaluar_nota(estudio, h, n, lector_modelo=lector, decidir=fusion_s3)  # S3: el asistente de esa corrida
        for c in ficha.criterios:
            ref = evidencia.get((n.nota_id, c.criterio))
            if not (ref and c.cita and c.estado == etiquetas[n.nota_id][c.criterio]):
                continue
            if patron(c.cita).search(ref):
                cuenta["dentro_de_la_referencia"] += 1
            elif patron(ref).search(c.cita) or ref.strip() in c.cita:
                cuenta["contiene_la_referencia"] += 1
                print(f"{n.nota_id} {c.criterio}: la cita contiene la referencia y es más larga")
            else:
                cuenta["no_apunta"] += 1
                print(f"{n.nota_id} {c.criterio}: no apunta a la evidencia\n   cita: {c.cita}\n   ref:  {ref}")
    print(dict(cuenta), "total", sum(cuenta.values()))


if __name__ == "__main__":
    main()
