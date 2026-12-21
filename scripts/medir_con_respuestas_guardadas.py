"""Mide S2 y S3 con el código actual reutilizando las respuestas de Jev v3 ya guardadas: no llama al modelo.

Sirve para medir cambios del motor (reglas, fusión) sin gastar ni cambiar las respuestas del modelo. Si un
cambio altera la división en oraciones o las preguntas, las respuestas guardadas dejan de corresponder y
hay que correr de nuevo con el modelo.

- oficial y ajuste: `experimentos/exp-01/corridas/jev-v3-20261219-002739`
- prueba: `experimentos/exp-02/corridas/prueba-20261219-005231`. Desde el 19-12 estas notas ya no son
  ciegas: todo resultado en prueba con código posterior a `5f8296f` es *post hoc*.
- EST-02 prueba: `experimentos/exp-02/corridas/EST-02-prueba-20261219-152755`. Ya no son ciegas desde esa corrida
  (código `c965c4b`). Una nota sin respuestas guardadas (la barrera bloqueó el envío) se evalúa con solo reglas.

    uv run python scripts/medir_con_respuestas_guardadas.py
"""

import json
import sys

from tamizaje import RAIZ
from tamizaje.datos import leer_etiquetas, leer_notas
from tamizaje.estudio import cargar_estudio, ruta_estudio
from tamizaje.evaluar import metricas, resultados_correctos
from tamizaje.lector_decision import LectorDecision
from tamizaje.experimentos import fusion_s3
from tamizaje.nucleo import evaluar_nota

EXP01 = RAIZ / "experimentos" / "exp-01" / "corridas" / "jev-v3-20261219-002739" / "respuestas.jsonl"
EXP02 = RAIZ / "experimentos" / "exp-02" / "corridas" / "prueba-20261219-005231" / "respuestas.jsonl"
CONJUNTOS = {
    "oficial": (None, None, EXP01),
    "ajuste": (RAIZ / "datos_dificiles/ajuste/notas.csv", RAIZ / "datos_dificiles/ajuste/etiquetas.csv", EXP01),
    "prueba": (RAIZ / "datos_dificiles/prueba/notas.csv", RAIZ / "datos_dificiles/prueba/etiquetas.csv", EXP02),
}
EST02 = RAIZ / "estudios_ficticios" / "EST-02" / "prueba"
OTROS = {  # conjunto: (estudio, notas, etiquetas, respuestas)
    "EST-02 prueba": ("EST-02", EST02 / "notas.csv", EST02 / "etiquetas.csv",
                      RAIZ / "experimentos/exp-02/corridas/EST-02-prueba-20261219-152755/respuestas.jsonl"),
}


class Guardadas:
    nombre = "respuestas guardadas"

    def __init__(self, ruta, conjunto):
        filas = [json.loads(x) for x in ruta.open(encoding="utf-8")]
        self.por_nota = {f["nota_id"]: f["respuestas"] for f in filas if f.get("conjunto", conjunto) == conjunto}
        self.actual = None

    def decidir(self, estado, preguntas):
        return self.por_nota[self.actual]


def medir(conjunto: str, detalle: bool = False) -> dict:
    if conjunto in OTROS:
        estudio_id, ruta_notas, ruta_etiquetas, ruta_resp = OTROS[conjunto]
    else:
        estudio_id, (ruta_notas, ruta_etiquetas, ruta_resp) = "EST-01", CONJUNTOS[conjunto]
    estudio, h = cargar_estudio(ruta_estudio(estudio_id))
    etiquetas = leer_etiquetas(ruta_etiquetas) if ruta_etiquetas else leer_etiquetas()
    notas = [n for n in (leer_notas(ruta_notas) if ruta_notas else leer_notas()) if n.nota_id in etiquetas]
    backend = Guardadas(ruta_resp, conjunto)
    lector = LectorDecision(backend)
    filas = {"S2_reglas": [], "S3_asistente": [], "jev_decide": []}
    for n in notas:
        backend.actual = n.nota_id
        real = etiquetas[n.nota_id]
        if backend.por_nota.get(n.nota_id) is None:  # sin respuestas guardadas: respaldo con solo reglas
            s2 = evaluar_nota(estudio, h, n)
            for sistema in filas:
                filas[sistema].append({"real": real, "pred": {c.criterio: c.estado for c in s2.criterios} | {"resultado": s2.resultado}})
            continue
        sistemas = (
            ("S2_reglas", evaluar_nota(estudio, h, n)),
            ("S3_asistente", evaluar_nota(estudio, h, n, lector_modelo=lector, decidir=fusion_s3)),
            # Sin reglas, pero con los umbrales del estudio: el modelo decide y lo dudoso va a revisión.
            ("jev_decide", evaluar_nota(estudio, h, n, lector_modelo=lector)),
        )
        for sistema, ficha in sistemas:
            pred = {c.criterio: c.estado for c in ficha.criterios} | {"resultado": ficha.resultado}
            filas[sistema].append({"real": real, "pred": pred})
            if detalle and sistema == "jev_decide":
                for k, v in pred.items():
                    if v != real[k]:
                        print(f"  {n.nota_id} {k}: esperado {real[k]}, obtenido {v}")
    return {s: metricas(estudio, f) for s, f in filas.items()}


def main():
    for conjunto in [*CONJUNTOS, *OTROS]:
        print(f"== {conjunto}")
        m = medir(conjunto, detalle="-v" in sys.argv)
        for s, x in m.items():
            ok = resultados_correctos(x)
            print(
                f"  {s}: resultados {ok}/{x['notas']}, criterios {x['aciertos_criterio']}/{x['total_criterio']}, "
                f"perdidos {x['candidatos_perdidos']}, revisar→candidato {x['revisar_a_candidato']}, "
                f"revisar→no {x['confusion_resultado']['revisar']['no_candidato']}, evitables {x['revisiones_evitables']}"
            )


if __name__ == "__main__":
    main()
