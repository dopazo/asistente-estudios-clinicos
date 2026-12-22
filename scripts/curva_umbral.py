"""Curva de umbrales y errores por criterio del asistente, con las respuestas de Jev ya guardadas (no llama al modelo).

Usa `notas/respuestas_jev.jsonl` y recalcula el asistente con distintos umbrales. Las 30 notas oficiales no se incluyen: salen de una
plantilla y no distinguen umbrales. Ajuste y prueba ya no son ciegas, así que la curva es informativa: muestra
el costo de cada umbral, no sirve para elegirlo.

    uv run python scripts/curva_umbral.py
"""

from collections import Counter

from tamizaje import RAIZ
from tamizaje.datos import leer_etiquetas, leer_notas
from tamizaje.estudio import cargar_estudio, ruta_estudio
from tamizaje.evaluar import _pred, metricas, resultados_correctos
from tamizaje.lector_decision import LectorDecision
from tamizaje.modelo_nube import JevGuardado
from tamizaje.nucleo import evaluar_nota

DD, E2 = RAIZ / "datos_dificiles", RAIZ / "estudios_ficticios" / "EST-02"
CONJUNTOS = {
    "EST-01 ajuste": ("EST-01", DD / "ajuste"),
    "EST-01 prueba": ("EST-01", DD / "prueba"),
    "EST-02 prueba": ("EST-02", E2 / "prueba"),
}
UMBRALES = [(0.0, 0.0), (0.5, 0.5), (0.6, 0.6), (0.7, 0.7), (0.8, 0.8), (0.8, 0.9), (0.9, 0.9), (0.95, 0.95)]


def correr(general: float, descarta: float, backend: JevGuardado) -> tuple[dict, Counter]:
    total, por_criterio = Counter(), Counter()
    for est_id, carpeta in CONJUNTOS.values():
        estudio, h = cargar_estudio(ruta_estudio(est_id))
        estudio = estudio.model_copy(update={"umbrales": {"general": general, "descarta": descarta}})
        lector = LectorDecision(backend)  # uno por umbral y estudio: su memoria guarda respuestas, no decisiones
        etiquetas = leer_etiquetas(carpeta / "etiquetas.csv")
        filas = []
        for n in leer_notas(carpeta / "notas.csv"):
            pred = _pred(evaluar_nota(estudio, h, n, lector_modelo=lector))
            real = etiquetas[n.nota_id]
            filas.append({"real": real, "pred": pred})
            for k, v in real.items():
                if k not in ("resultado", "categoria") and pred.get(k) != v:
                    por_criterio[f"{est_id} {k}: {v} → {pred.get(k)}"] += 1
        m = metricas(estudio, filas)
        total["notas"] += m["notas"]
        total["correctos"] += resultados_correctos(m)
        total["perdidos"] += m["candidatos_perdidos"]
        total["revisar_a_candidato"] += m["revisar_a_candidato"]
        total["evitables"] += m["revisiones_evitables"]
    return total, por_criterio


def main():
    backend = JevGuardado()
    print("| Umbral (general / descarta) | Resultados correctos | Candidatos perdidos | «Revisar» → candidato | Revisiones evitables |")
    print("|---|---|---|---|---|")
    for g, d in UMBRALES:
        t, _ = correr(g, d, backend)
        marca = " (actual)" if (g, d) == (0.8, 0.9) else ""
        print(f"| {g:.2f} / {d:.2f}{marca} | {t['correctos']}/{t['notas']} | {t['perdidos']} | {t['revisar_a_candidato']} | {t['evitables']} |")
    _, errores = correr(0.8, 0.9, backend)
    print("\nErrores por criterio con los umbrales actuales (esperado → obtenido):")
    for k, v in sorted(errores.items(), key=lambda x: (-x[1], x[0])):
        print(f"- {k}: {v}")


if __name__ == "__main__":
    main()
