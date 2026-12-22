"""Arma `notas/respuestas_jev.jsonl`, lo que usan `procesar --guardadas` y `evaluar`.

Reutiliza las respuestas de la corrida `aclaraciones-20261219-200902` (80 notas etiquetadas) y consulta a Jev solo por
las que falten, que son las 30 notas oficiales sin etiqueta. Cada respuesta se guarda con el hash de su solicitud: si
cambia la nota o el estudio, deja de usarse. El archivo no trae texto de las notas.

    uv run python scripts/guardar_respuestas.py
"""

import json

from dotenv import load_dotenv

from tamizaje import RAIZ
from tamizaje.datos import carpeta_conjunto, leer_notas
from tamizaje.enmascarar import detectar, tramos
from tamizaje.estudio import cargar_estudio, ruta_estudio
from tamizaje.lector_decision import _estado_texto, preguntas
from tamizaje.modelo_nube import GUARDADAS, DatosPersonalesEnSolicitud, Jev, clave_solicitud
from tamizaje.oraciones import dividir

CORRIDA = RAIZ / "experimentos/exp-02/corridas/aclaraciones-20261219-200902/respuestas.jsonl"
CONJUNTOS = [("EST-01", "oficial"), ("EST-01", "ajuste"), ("EST-01", "prueba"), ("EST-02", "prueba")]


def main():
    load_dotenv(RAIZ / ".env")
    previas = {(f["conjunto"], f["nota_id"]): f["respuestas"] for f in map(json.loads, CORRIDA.open(encoding="utf-8"))}
    jev, filas, consultadas = None, [], 0
    for est_id, conjunto in CONJUNTOS:
        estudio, _ = cargar_estudio(ruta_estudio(est_id))
        for n in leer_notas() if conjunto == "oficial" else leer_notas(carpeta_conjunto(est_id, conjunto) / "notas.csv"):
            ts = tramos(n.texto)
            oraciones = dividir(n.texto, ts)
            estado, q = _estado_texto(oraciones), preguntas(estudio, oraciones)
            respuestas = previas.get((f"{est_id} {conjunto}", n.nota_id))
            if respuestas is None:
                jev = jev or Jev()
                jev.datos_de_la_nota = detectar(n.texto, ts)
                try:
                    respuestas = jev.decidir(estado, q)
                except DatosPersonalesEnSolicitud as e:
                    print(f"{n.nota_id}: sin respuesta, {e}")
                    continue
                consultadas += 1
            filas.append({"clave": clave_solicitud(estado, q), "estudio": est_id, "nota_id": n.nota_id, "respuestas": respuestas})
    with GUARDADAS.open("w", encoding="utf-8", newline="\n") as f:
        f.writelines(json.dumps(x, ensure_ascii=False) + "\n" for x in filas)
    print(f"{len(filas)} respuestas en {GUARDADAS.relative_to(RAIZ)}; {consultadas} consultas nuevas a Jev")


if __name__ == "__main__":
    main()
