"""Compara enmascaradores de nombres (fase 3). Se ejecuta un modelo por vez, con sus dependencias:

    uv run --with detars-pii python scripts/comparar_enmascaradores.py detars
    uv run --with "gliner2[local]" python scripts/comparar_enmascaradores.py gliner2
    uv run --with transformers --with torch python scripts/comparar_enmascaradores.py bsc

Guarda el resultado en experimentos/enmascarador/corridas/<modelo>.json. No usa las notas de prueba.
"""

import csv
import json
import re
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))
from tamizaje.datos import leer_notas  # noqa: E402

CONTACTO = re.compile(r"Datos de contacto: ([^,]+),")


def notas_y_nombres():
    notas = {n.nota_id: n.texto for n in leer_notas()}
    nombres = {k: [m[1]] for k, t in notas.items() if (m := CONTACTO.search(t))}
    ajuste = RAIZ / "datos_dificiles" / "ajuste"
    for n in leer_notas(ajuste / "notas.csv"):
        notas[n.nota_id] = n.texto
    with (ajuste / "datos_personales.csv").open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["tipo"] == "nombre":
                nombres.setdefault(r["nota_id"], []).append(r["valor"])
    return notas, nombres


def detector(modelo: str):
    """Devuelve una función texto -> [(inicio, fin)] con los nombres detectados."""
    if modelo == "detars":
        from detars_pii import Detector

        d = Detector.from_pretrained()
        return lambda t: [(e["start"], e["end"]) for e in d.detect(t) if e["category"] == "PERSON"]
    if modelo == "gliner2":
        from gliner2 import GLiNER2

        m = GLiNER2.from_pretrained("fastino/gliner2-privacy-filter-PII-multi")

        def gliner(t):
            r = m.extract_entities(t, ["person"], threshold=0.5, include_spans=True)
            spans = []
            for v in r.get("entities", {}).get("person", []):
                if isinstance(v, dict):
                    spans.append((v["start"], v["end"]))
                elif (i := t.find(v)) >= 0:
                    spans.append((i, i + len(v)))
            return spans

        return gliner
    if modelo == "bsc":
        from transformers import pipeline

        p = pipeline("token-classification", model="BSC-NLP4BIA/bsc-bio-ehr-es-meddocan", aggregation_strategy="simple")
        etiquetas = {"NOMBRE_SUJETO_ASISTENCIA", "NOMBRE_PERSONAL_SANITARIO", "FAMILIARES_SUJETO_ASISTENCIA"}
        return lambda t: [(e["start"], e["end"]) for e in p(t) if e["entity_group"] in etiquetas]
    raise SystemExit(f"modelo desconocido: {modelo}")


def main(modelo: str):
    notas, nombres = notas_y_nombres()
    inicio = time.perf_counter()
    detectar = detector(modelo)
    carga = time.perf_counter() - inicio

    filtrados, de_mas, segundos = [], [], []
    for nota_id, texto in notas.items():
        t0 = time.perf_counter()
        spans = detectar(texto)
        segundos.append(time.perf_counter() - t0)
        tapado = set()
        for a, b in spans:
            tapado.update(range(a, b))
        verdad = set()
        for nombre in nombres.get(nota_id, []):
            i = texto.find(nombre)
            verdad.update(range(i, i + len(nombre)))
            if not set(range(i, i + len(nombre))) <= tapado:
                filtrados.append({"nota_id": nota_id, "nombre": nombre})
        for a, b in spans:
            if not set(range(a, b)) <= verdad:
                de_mas.append({"nota_id": nota_id, "texto": texto[a:b]})

    resultado = {
        "modelo": modelo,
        "notas": len(notas),
        "nombres": sum(len(v) for v in nombres.values()),
        "nombres_filtrados": len(filtrados),
        "detecciones_de_mas": len(de_mas),
        "caracteres_de_mas": sum(len(d["texto"]) for d in de_mas),
        "segundos_carga": round(carga, 1),
        "segundos_por_nota": round(sum(segundos) / len(segundos), 3),
        "filtrados": filtrados,
        "de_mas": de_mas,
    }
    salida = RAIZ / "experimentos" / "enmascarador" / "corridas" / f"{modelo}.json"
    salida.parent.mkdir(parents=True, exist_ok=True)
    salida.write_text(json.dumps(resultado, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in resultado.items() if k not in ("filtrados", "de_mas")}, ensure_ascii=False))
    print("de más:", sorted({d["texto"] for d in de_mas})[:30])


if __name__ == "__main__":
    main(sys.argv[1])
