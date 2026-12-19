"""Datos reales para el explorador de umbrales de `docs/arquitectura.html`.

Por cada nota etiquetada (oficial, ajuste y prueba) y cada criterio guarda lo que respondió Jev (estado y
probabilidad, de las respuestas guardadas) o el estado fijo si el criterio no aplica, más la etiqueta. Con eso
el HTML recalcula «decide Jev con umbral» para cualquier par de umbrales, igual que `fusion.fusionar` cuando
las reglas no deciden. Antes de escribir comprueba que con 0,80 y 0,90 se reproduce `evaluar_nota`.

    uv run python scripts/exportar_umbral_html.py   # reescribe el bloque de datos dentro de docs/arquitectura.html
"""

import json

from tamizaje import RAIZ
from tamizaje.enmascarar import tramos
from tamizaje.estudio import cargar_estudio, ruta_estudio
from tamizaje.fusion import descarta
from tamizaje.lector_decision import LectorDecision
from tamizaje.lector_reglas import leer_nota
from tamizaje.nucleo import _aplica, evaluar_nota
from tamizaje.oraciones import dividir

from medir_con_respuestas_guardadas import CONJUNTOS, Guardadas, leer_etiquetas, leer_notas  # noqa: E402

SALIDA = RAIZ / "docs" / "arquitectura.html"
INICIO, FIN = "/* DATOS_UMBRAL:inicio (scripts/exportar_umbral_html.py) */", "/* DATOS_UMBRAL:fin */"


def main():
    estudio, h = cargar_estudio(ruta_estudio("EST-01"))
    criterios = [{"id": c.id, "corto": c.corto, "tipo": c.tipo} for c in estudio.criterios]
    datos = {"criterios": criterios, "notas": []}
    for conjunto, (ruta_notas, ruta_etiquetas, ruta_resp) in CONJUNTOS.items():
        etiquetas = leer_etiquetas(ruta_etiquetas) if ruta_etiquetas else leer_etiquetas()
        notas = [n for n in (leer_notas(ruta_notas) if ruta_notas else leer_notas()) if n.nota_id in etiquetas]
        backend = Guardadas(ruta_resp, conjunto)
        lector = LectorDecision(backend, "v3")
        for n in notas:
            backend.actual = n.nota_id
            oraciones = dividir(n.texto, tramos(n.texto))
            reglas = leer_nota(estudio.criterios, oraciones, estudio.fecha_referencia)
            modelo = lector(estudio, oraciones)
            fila = {"id": n.nota_id, "conjunto": conjunto, "real": etiquetas[n.nota_id]["resultado"], "c": []}
            for c in estudio.criterios:
                edad = reglas.get(c.aplica_si.edad_segun) if c.aplica_si and c.aplica_si.edad_segun else None
                fijo = _aplica(c, n, oraciones, edad)
                m = modelo[c.id]
                fila["c"].append({"fijo": fijo.estado} if fijo else {"e": m.estado, "p": round(m.probabilidad, 3)})
            # Comprobación: con los umbrales del estudio, lo mismo que el motor.
            g, d = estudio.umbrales["general"], estudio.umbrales["descarta"]
            estados = {}
            for c, x in zip(estudio.criterios, fila["c"]):
                if "fijo" in x:
                    estados[c.id] = x["fijo"]
                else:
                    u = d if descarta(c, x["e"]) else g
                    estados[c.id] = x["e"] if x["e"] != "sin_info" and x["p"] >= u else "sin_info"
            ficha = evaluar_nota(estudio, h, n, lector_modelo=lector, usar_reglas=False)
            assert estados == {k.criterio: k.estado for k in ficha.criterios}, n.nota_id
            datos["notas"].append(fila)
    html = SALIDA.read_text(encoding="utf-8")
    i, j = html.index(INICIO) + len(INICIO), html.index(FIN)
    bloque = "\nconst DATOS_UMBRAL = " + json.dumps(datos, ensure_ascii=False, separators=(",", ":")) + ";\n"
    SALIDA.write_text(html[:i] + bloque + html[j:], encoding="utf-8")
    print(f"{len(datos['notas'])} notas → {SALIDA.relative_to(RAIZ)}")


if __name__ == "__main__":
    main()
