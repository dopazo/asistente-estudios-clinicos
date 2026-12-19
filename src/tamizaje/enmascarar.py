"""Oculta datos personales (R6) y revisa toda salida antes de mostrarla (última barrera).

- Correos, teléfonos y RUT: expresiones regulares. No se valida el dígito verificador del RUT.
- Nombres: DeTars-PII, un modelo local en CPU (ONNX), elegido en la fase 3 por no filtrar ningún nombre
  ni tapar texto clínico (`experimentos/enmascarador/`). Se suma una heurística (dos o más palabras
  con mayúscula inicial en medio de una oración) como segunda red; si el modelo no está disponible,
  queda solo la heurística y se avisa.

Las posiciones se calculan una vez sobre la nota completa, para que las oraciones enmascaradas
calcen con la nota enmascarada.
"""

import os
import re
import sys
from functools import cache, lru_cache

CORREO = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
# +56 9 5550 5687, 9 5550 5687, 955505687, (32) 255 1234
TELEFONO = re.compile(r"(?:\+?56[\s-]?)?(?:\(?\d{1,2}\)?[\s-]?)?\d{4}[\s-]?\d{4}\b")
# 12.345.678-5, 12345678-K. No se valida el dígito verificador: los inventados lo traen inválido.
RUT = re.compile(r"\b\d{1,2}\.?\d{3}\.?\d{3}-[\dkK]\b")
_PALABRA_NOMBRE = r"[A-ZÁÉÍÓÚÑ][a-záéíóúñü]+"
# Dos o más palabras capitalizadas seguidas que no inician la oración.
NOMBRE_HEURISTICO = re.compile(rf"(?<=[^\s.!?;]\s){_PALABRA_NOMBRE}(?:[ \t]+{_PALABRA_NOMBRE})+")

REGEX = [(CORREO, "[CORREO]"), (RUT, "[RUT]"), (TELEFONO, "[TELEFONO]")]
Tramo = tuple[int, int, str]  # inicio, fin, marca


@cache
def _modelo_nombres():
    """DeTars-PII si está disponible; None si no (se usa solo la heurística)."""
    if os.environ.get("TAMIZAJE_SIN_MODELO_NOMBRES"):
        return None
    try:
        from detars_pii import Detector

        return Detector.from_pretrained()
    except Exception as e:  # sin modelo descargado ni internet, por ejemplo
        print(f"Aviso: no se pudo cargar DeTars-PII ({e}); los nombres se ocultan solo con la heurística.", file=sys.stderr)
        return None


@lru_cache(maxsize=2048)
def _nombres_modelo(texto: str) -> tuple[tuple[int, int], ...]:
    """Nombres según el modelo (~1,4 s por nota en CPU); se recuerda por texto."""
    modelo = _modelo_nombres()
    if modelo is None:
        return ()
    return tuple((e["start"], e["end"]) for e in modelo.detect(texto) if e["category"] == "PERSON")


def modelo_nombres() -> str:
    return "DeTars-PII" if _modelo_nombres() else "heurística"


def tramos(texto: str) -> list[Tramo]:
    """Posiciones de los datos personales del texto, sin solaparse."""
    crudos: list[Tramo] = [(m.start(), m.end(), marca) for patron, marca in REGEX for m in patron.finditer(texto)]
    crudos += [(m.start(), m.end(), "[NOMBRE]") for m in NOMBRE_HEURISTICO.finditer(texto)]
    crudos += [(a, b, "[NOMBRE]") for a, b in _nombres_modelo(texto)]
    unidos: list[Tramo] = []
    for a, b, marca in sorted(crudos, key=lambda t: (t[0], -t[1])):  # el más largo manda: RUT antes que teléfono
        if unidos and a < unidos[-1][1]:
            pa, pb, pm = unidos[-1]
            unidos[-1] = (pa, max(pb, b), pm)
        else:
            unidos.append((a, b, marca))
    return unidos


def aplicar(texto: str, ts: list[Tramo], desde: int = 0) -> str:
    """Reemplaza los tramos (en posiciones de la nota) dentro de `texto`, que empieza en `desde`."""
    partes, cursor = [], 0
    for a, b, marca in ts:
        a, b = max(a - desde, 0), min(b - desde, len(texto))
        if a >= b:
            continue
        partes += [texto[cursor:a], marca]
        cursor = b
    return "".join(partes) + texto[cursor:]


def detectar(texto: str, ts: list[Tramo] | None = None) -> list[str]:
    return [texto[a:b] for a, b, _ in (ts if ts is not None else tramos(texto))]


def enmascarar(texto: str, ts: list[Tramo] | None = None) -> str:
    return aplicar(texto, ts if ts is not None else tramos(texto))


def barrera(salida: str, datos_de_la_nota: list[str]) -> tuple[str, bool]:
    """Última revisión de una salida: oculta lo que se haya colado. Devuelve (texto, se_activó)."""
    limpio = salida
    for patron, marca in REGEX:  # los nombres se buscan por su texto exacto
        limpio = patron.sub(marca, limpio)
    for dato in sorted(datos_de_la_nota, key=len, reverse=True):
        limpio = limpio.replace(dato, "[OCULTO]")
    return limpio, limpio != salida


# Campos que son identificadores del sistema, no texto de la nota: la barrera no los toca.
NO_SON_TEXTO = {"estudio_hash", "estudio_id", "nota_id", "paciente_id", "medico_id", "lista", "codigo", "modelo"}


def barrera_datos(valor, datos_de_la_nota: list[str]):
    """La barrera aplicada a cada texto de una estructura (dict, lista); números e identificadores no cambian.
    Devuelve (estructura limpia, se_activó)."""
    if isinstance(valor, str):
        return barrera(valor, datos_de_la_nota)
    if isinstance(valor, list):
        pares = [barrera_datos(v, datos_de_la_nota) for v in valor]
        return [p[0] for p in pares], any(p[1] for p in pares)
    if isinstance(valor, dict):
        limpio, activada = {}, False
        for k, v in valor.items():
            if k in NO_SON_TEXTO:
                limpio[k] = v
                continue
            limpio[k], a = barrera_datos(v, datos_de_la_nota)
            activada |= a
        return limpio, activada
    return valor, False
