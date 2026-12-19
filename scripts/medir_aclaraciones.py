"""Vuelve a consultar a Jev en todos los conjuntos con el archivo de estudio actual (post hoc).

Desde `fa0b80a` las aclaraciones de EST-01 y EST-02 se leen enteras: antes, la lista en línea del YAML se cortaba
en cada coma y la pregunta llegaba a Jev sin esas comas. Las respuestas guardadas no sirven para medir el cambio,
porque la pregunta es otra. Este script corre el asistente (Jev con los umbrales del estudio, sin reglas) en las
80 notas etiquetadas y guarda las respuestas y las métricas en `experimentos/exp-02/corridas/aclaraciones-<fecha>/`.

    uv run --env-file .env python scripts/medir_aclaraciones.py
"""

import json
import time
from datetime import datetime

from tamizaje import RAIZ
from tamizaje.datos import leer_etiquetas, leer_notas
from tamizaje.estudio import cargar_estudio, ruta_estudio
from tamizaje.evaluar import metricas
from tamizaje.experimentos import PRECIO_USD_POR_MILLON, _commit
from tamizaje.lector_decision import LectorDecision
from tamizaje.modelo_nube import Jev
from tamizaje.nucleo import evaluar_nota

DD, E2 = RAIZ / "datos_dificiles", RAIZ / "estudios_ficticios" / "EST-02"
CONJUNTOS = {  # nombre: (estudio, notas, etiquetas); None = archivos oficiales
    "EST-01 oficial": ("EST-01", None, None),
    "EST-01 ajuste": ("EST-01", DD / "ajuste/notas.csv", DD / "ajuste/etiquetas.csv"),
    "EST-01 prueba": ("EST-01", DD / "prueba/notas.csv", DD / "prueba/etiquetas.csv"),
    "EST-02 prueba": ("EST-02", E2 / "prueba/notas.csv", E2 / "prueba/etiquetas.csv"),
}


class Grabadora:
    """Envuelve a Jev para guardar las respuestas de la nota en curso."""

    def __init__(self, jev):
        self.jev, self.nombre, self.respuestas = jev, jev.nombre, None

    def __getattr__(self, k):
        return getattr(self.jev, k)

    def __setattr__(self, k, v):
        if k == "datos_de_la_nota":
            setattr(self.jev, k, v)
        else:
            super().__setattr__(k, v)

    def decidir(self, estado, preguntas):
        self.respuestas = self.jev.decidir(estado, preguntas)
        return self.respuestas


def main():
    jev = Jev()
    grab = Grabadora(jev)
    lector = LectorDecision(grab, "v3")
    carpeta = RAIZ / "experimentos/exp-02/corridas" / f"aclaraciones-{datetime.now():%Y%m%d-%H%M%S}"
    carpeta.mkdir(parents=True)
    hashes, resumen, n_total = {}, {}, 0
    with (carpeta / "respuestas.jsonl").open("w", encoding="utf-8") as out:
        for nombre, (est_id, ruta_n, ruta_e) in CONJUNTOS.items():
            estudio, h = cargar_estudio(ruta_estudio(est_id))
            hashes[est_id] = h
            etiquetas = leer_etiquetas(ruta_e) if ruta_e else leer_etiquetas()
            notas = [n for n in (leer_notas(ruta_n) if ruta_n else leer_notas()) if n.nota_id in etiquetas]
            filas, respaldo = [], []
            for n in notas:
                grab.respuestas = None
                for intento in range(3):
                    try:
                        ficha = evaluar_nota(estudio, h, n, lector_modelo=lector, usar_reglas=False)
                        break
                    except Exception:  # noqa: BLE001: reintento, como el corredor de exp-02
                        time.sleep(2 * (intento + 1))
                else:
                    ficha = evaluar_nota(estudio, h, n)
                    respaldo.append(n.nota_id)
                if ficha.lector == "reglas_respaldo" or grab.respuestas is None:
                    respaldo.append(n.nota_id)
                pred = {c.criterio: c.estado for c in ficha.criterios} | {"resultado": ficha.resultado}
                real = etiquetas[n.nota_id]
                filas.append({"real": real, "pred": pred})
                out.write(json.dumps({"conjunto": nombre, "nota_id": n.nota_id, "respuestas": grab.respuestas,
                                      "pred": pred, "real": real}, ensure_ascii=False) + "\n")
            m = metricas(estudio, filas)
            ok = sum(m["confusion_resultado"][k][k] for k in m["confusion_resultado"])
            resumen[nombre] = {
                "resultados": f"{ok}/{m['notas']}", "criterios": f"{m['aciertos_criterio']}/{m['total_criterio']}",
                "perdidos": m["candidatos_perdidos"], "revisar_a_candidato": m["revisar_a_candidato"],
                "revisiones_evitables": m["revisiones_evitables"], "sin_modelo": sorted(set(respaldo)),
            }
            n_total += len(notas)
            print(nombre, resumen[nombre], flush=True)
    costo = jev.tokens_entrada * PRECIO_USD_POR_MILLON / 1e6
    (carpeta / "metricas.json").write_text(json.dumps({
        "commit": _commit(), "estudio_hash": hashes, "modelo": jev.nombre, "prompt": "v3",
        "notas": n_total, "tokens_entrada": jev.tokens_entrada, "costo_usd_por_nota": round(costo / n_total, 6),
        "resumen": resumen,
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"costo por nota: USD {costo / n_total:.6f}  ->  {carpeta.relative_to(RAIZ)}")


if __name__ == "__main__":
    main()
