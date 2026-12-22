"""exp-04: mide el asistente con las preguntas v3 y v4 en las 80 notas etiquetadas, con el código actual.

Consulta a Jev solo por las solicitudes que no estén guardadas. Las respuestas de v4, la versión actual, quedan en
`notas/respuestas_jev.jsonl`, que usan `procesar --guardadas` y `evaluar`: por eso incluyen también las 30 notas del
desafío sin respuesta. Cada una lleva el hash de su solicitud y no trae texto de las notas.

    uv run python scripts/ciclo_jev.py
"""

import json

from dotenv import load_dotenv

from tamizaje import RAIZ
from tamizaje.datos import carpeta_conjunto, leer_etiquetas, leer_notas
from tamizaje.estudio import cargar_estudio, ruta_estudio
from tamizaje.evaluar import _pred, metricas, resultados_correctos
from tamizaje.experimentos import PREGUNTAS
from tamizaje.lector_decision import LectorDecision
from tamizaje.modelo_nube import GUARDADAS, Jev, clave_solicitud, revisar_solicitud
from tamizaje.nucleo import evaluar_nota

CARPETA = RAIZ / "experimentos" / "exp-04"
CONJUNTOS = [("EST-01", "oficial"), ("EST-01", "ajuste"), ("EST-01", "prueba"), ("EST-02", "prueba")]


class JevConMemoria:
    """Jev, sin repetir las solicitudes ya guardadas."""

    def __init__(self, ruta):
        self.ruta, self.jev, self.nombre, self.actual = ruta, Jev(), "typesafe/jev-1.16.0", None
        self.datos_de_la_nota: list[str] = []
        self.filas = {}
        for origen in (GUARDADAS, ruta):
            if origen.exists():
                self.filas |= {f["clave"]: f for f in map(json.loads, origen.open(encoding="utf-8"))}
        self.usadas, self.nuevas = {}, 0

    def decidir(self, estado, preguntas):
        revisar_solicitud({"state": estado, "questions": preguntas}, self.datos_de_la_nota)
        clave = clave_solicitud(estado, preguntas)
        if clave not in self.filas:
            self.jev.datos_de_la_nota = self.datos_de_la_nota
            self.filas[clave] = {"respuestas": self.jev.decidir(estado, preguntas)}
            self.nuevas += 1
        est, nota = self.actual
        self.usadas[clave] = {"clave": clave, "estudio": est, "nota_id": nota, "respuestas": self.filas[clave]["respuestas"]}
        return self.usadas[clave]["respuestas"]

    def guardar(self):
        with self.ruta.open("w", encoding="utf-8", newline="\n") as f:
            f.writelines(json.dumps(x, ensure_ascii=False) + "\n" for x in self.usadas.values())


def main():
    load_dotenv(RAIZ / ".env")
    informe = {}
    for version in ("v3", "v4"):
        backend = JevConMemoria(GUARDADAS if version == "v4" else CARPETA / "respuestas_v3.jsonl")
        informe[version] = {}
        for est_id, conjunto in CONJUNTOS:
            estudio, h = cargar_estudio(ruta_estudio(est_id))
            lector = LectorDecision(backend, PREGUNTAS[version], version)
            carpeta = None if conjunto == "oficial" else carpeta_conjunto(est_id, conjunto)
            etiquetas = leer_etiquetas(carpeta / "etiquetas.csv") if carpeta else leer_etiquetas()
            filas, errores = [], []
            for n in leer_notas(carpeta / "notas.csv") if carpeta else leer_notas():
                if n.nota_id not in etiquetas and version == "v3":
                    continue
                backend.actual = (est_id, n.nota_id)
                pred = _pred(evaluar_nota(estudio, h, n, lector_modelo=lector))
                if real := etiquetas.get(n.nota_id):
                    filas.append({"real": real, "pred": pred})
                    errores += [f"{n.nota_id} {k}: {real[k]} → {v}" for k, v in pred.items() if v != real[k]]
            backend.guardar()
            m = metricas(estudio, filas)
            informe[version][f"{est_id} {conjunto}"] = {
                "aciertos": f"{resultados_correctos(m)}/{m['notas']}", "criterios": f"{m['aciertos_criterio']}/{m['total_criterio']}",
                "candidatos_descartados": m["candidatos_perdidos"], "revisar_a_candidato": m["revisar_a_candidato"], "errores": errores,
            }
            print(version, est_id, conjunto, json.dumps(informe[version][f"{est_id} {conjunto}"], ensure_ascii=False, indent=1), flush=True)
        informe[version]["consultas_nuevas"] = backend.nuevas
        informe[version]["tokens_entrada"] = backend.jev.tokens_entrada
        print(version, "consultas nuevas:", backend.nuevas, "tokens:", backend.jev.tokens_entrada, flush=True)
    (CARPETA / "metricas.json").write_text(json.dumps(informe, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
