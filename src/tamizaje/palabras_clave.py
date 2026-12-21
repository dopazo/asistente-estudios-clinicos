"""S1: la regla simple de palabras clave con la que R8 pide comparar.

Usa solo palabras del archivo y una negación delante: no lee números ni fechas.

- Si el término aparece, el criterio se cumple; si aparece negado, no; si no aparece, falta.
- En una exclusión que se mide con un número (por ejemplo, un examen bajo un límite), ver el término
  solo dice que se midió: se da por no cumplida salvo que aparezca una frase de `equivalentes.cumple`.
- Del código N°231 solo usa el sexo, porque es un campo estructurado de la nota.
"""

import re

from tamizaje.estudio import Estudio
from tamizaje.decision import resultado
from tamizaje.lector_reglas import normalizar, patron
from tamizaje.modelos import Estado, Nota, Resultado
from tamizaje.oraciones import dividir

NEGACION = re.compile(r"\b(no|sin)\b")


def evaluar_palabras_clave(estudio: Estudio, nota: Nota) -> tuple[dict[str, Estado], Resultado]:
    oraciones = [normalizar(o.original) for o in dividir(nota.texto)]
    estados: dict[str, Estado] = {}
    for c in estudio.criterios:
        if c.aplica_si and nota.sexo_biologico not in c.aplica_si.sexo_biologico:
            estados[c.id] = "no_aplica"
            continue
        estado: Estado = "sin_info"
        if c.tipo == "exclusion" and c.verificacion.clase != "presencia":
            if any(patron(f).search(o) for f in c.equivalentes.get("cumple", []) for o in oraciones):
                estados[c.id] = "cumple"
                continue
            medido = any(patron(t).search(o) for t in c.verificacion.terminos for o in oraciones)
            estados[c.id] = "no_cumple" if medido else "sin_info"
            continue
        for o in oraciones:
            m = next((m for t in c.verificacion.terminos if (m := patron(t).search(o))), None)
            if m:
                estado = "no_cumple" if NEGACION.search(o[: m.start()]) else "cumple"
                break
        estados[c.id] = estado
    return estados, resultado(estudio.criterios, estados)
