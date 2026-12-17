"""Oculta datos personales (R6) y revisa toda salida antes de mostrarla (última barrera).

Correos, teléfonos y RUT se detectan con expresiones regulares. Los nombres usan por ahora una
heurística (dos o más palabras con mayúscula inicial en medio de una oración); en la fase 3 la
reemplaza un modelo local de nombres.
"""

import re

CORREO = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
# +56 9 5550 5687, 9 5550 5687, 955505687, (32) 255 1234
TELEFONO = re.compile(r"(?:\+?56[\s-]?)?(?:\(?\d{1,2}\)?[\s-]?)?\d{4}[\s-]?\d{4}\b")
# 12.345.678-5, 12345678-K. No se valida el dígito verificador: los inventados lo traen inválido.
RUT = re.compile(r"\b\d{1,2}\.?\d{3}\.?\d{3}-[\dkK]\b")
_PALABRA_NOMBRE = r"[A-ZÁÉÍÓÚÑ][a-záéíóúñü]+"
# Dos o más palabras capitalizadas seguidas que no inician la oración (precedidas por un carácter
# que no es espacio ni fin de oración, y un espacio).
NOMBRE = re.compile(rf"(?<=[^\s.!?;]\s){_PALABRA_NOMBRE}(?:[ \t]+{_PALABRA_NOMBRE})+")

MARCAS = [(CORREO, "[CORREO]"), (RUT, "[RUT]"), (TELEFONO, "[TELEFONO]"), (NOMBRE, "[NOMBRE]")]


def detectar(texto: str) -> list[str]:
    """Datos personales encontrados en el texto, en el orden en que se ocultan."""
    encontrados: list[str] = []
    for patron, marca in MARCAS:
        encontrados += patron.findall(texto)
        texto = patron.sub(marca, texto)
    return encontrados


def enmascarar(texto: str) -> str:
    for patron, marca in MARCAS:
        texto = patron.sub(marca, texto)
    return texto


def barrera(salida: str, datos_de_la_nota: list[str]) -> tuple[str, bool]:
    """Última revisión de una salida: oculta lo que se haya colado. Devuelve (texto, se_activó)."""
    limpio = salida
    for patron, marca in MARCAS[:3]:  # correo, RUT y teléfono; los nombres se buscan por su texto exacto
        limpio = patron.sub(marca, limpio)
    for dato in datos_de_la_nota:
        limpio = limpio.replace(dato, "[OCULTO]")
    return limpio, limpio != salida
