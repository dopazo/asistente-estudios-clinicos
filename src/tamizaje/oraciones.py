"""Divide la nota en oraciones numeradas, guardando su posición en el texto original."""

import re

from tamizaje.modelos import Oracion

# Corte: punto seguido de espacio y mayúscula (no corta «7,6», «8.4» ni «et. 4»), punto y coma, o salto de línea.
_CORTE = re.compile(r"(?<=\.)\s+(?=[A-ZÁÉÍÓÚÑ¿¡«\"])|(?<=;)\s+|\n+")


def dividir(texto: str, tramos=None) -> list[Oracion]:
    """`tramos`: posiciones de datos personales en `texto` (ver `enmascarar.tramos`)."""
    from tamizaje.enmascarar import aplicar

    oraciones: list[Oracion] = []
    inicio = 0
    cortes = [(m.start(), m.end()) for m in _CORTE.finditer(texto)] + [(len(texto), len(texto))]
    for fin, siguiente in cortes:
        trozo = texto[inicio:fin]
        izq = len(trozo) - len(trozo.lstrip())
        der = len(trozo.rstrip())
        if der > izq:
            original = texto[inicio + izq : inicio + der]
            oraciones.append(
                Oracion(
                    id=f"O{len(oraciones) + 1:02d}",
                    original=original,
                    enmascarada=aplicar(original, tramos, inicio + izq) if tramos else original,
                    inicio=inicio + izq,
                    fin=inicio + der,
                )
            )
        inicio = siguiente
    return oraciones
