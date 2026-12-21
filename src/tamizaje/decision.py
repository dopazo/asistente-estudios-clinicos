"""Decisión por criterio y resultado por paciente (R4).

- `decide_modelo`: el asistente. Vale la respuesta del modelo si supera el umbral del estudio.
- `decide_reglas`: S2, el sistema de comparación con solo reglas."""

from dataclasses import dataclass

from tamizaje.estudio import Criterio
from tamizaje.modelos import Estado, Lectura, Origen, Resultado


@dataclass
class LecturaModelo:
    estado: Estado
    oracion: str | None
    probabilidad: float
    probabilidad_de: str  # "estado" u "oracion"


@dataclass
class Decision:
    estado: Estado
    oracion: str | None
    origen: Origen
    duda: bool = False
    probabilidad: float | None = None
    probabilidad_de: str | None = None
    valor: str | None = None


def descarta(c: Criterio, estado: Estado) -> bool:
    """¿Este estado deja fuera a la persona? Inclusión no cumplida o exclusión que se da."""
    return (c.tipo == "inclusion" and estado == "no_cumple") or (c.tipo == "exclusion" and estado == "cumple")


def decide_modelo(
    c: Criterio, modelo: LecturaModelo | None, umbrales: dict[str, float], oracion: str | None = None, valor: str | None = None
) -> Decision:
    """Decide el modelo si alcanza el umbral (más alto si la respuesta deja fuera a la persona); si no,
    `sin_info` y la nota va a revisión. `oracion` y `valor` son lo que leyó el código, si leyó algo."""
    if modelo and modelo.estado != "sin_info":
        umbral = umbrales["descarta"] if descarta(c, modelo.estado) else umbrales["general"]
        if modelo.probabilidad >= umbral:
            return Decision(modelo.estado, modelo.oracion, "modelo", probabilidad=modelo.probabilidad, probabilidad_de=modelo.probabilidad_de)
        return Decision("sin_info", modelo.oracion, "modelo", duda=True, probabilidad=modelo.probabilidad, probabilidad_de=modelo.probabilidad_de)
    return Decision("sin_info", oracion, "sin_dato", duda=oracion is not None, valor=valor)


def decide_reglas(c: Criterio, reglas: Lectura) -> Decision:
    """S2, el sistema de comparación: deciden solo las lecturas firmes de las reglas; lo dudoso queda `sin_info`."""
    if reglas.estado != "sin_info" and reglas.firme:
        return Decision(reglas.estado, reglas.oracion, "regla_firme", valor=reglas.valor)
    return Decision("sin_info", reglas.oracion, "sin_dato", duda=reglas.oracion is not None, valor=reglas.valor)


def resultado(criterios: list[Criterio], estados: dict[str, Estado]) -> Resultado:
    """R4: el descarte gana aunque falten datos; si no, falta alguno → revisar."""
    if any(descarta(c, estados[c.id]) for c in criterios):
        return "no_candidato"
    if any(estados[c.id] == "sin_info" for c in criterios):
        return "revisar"
    return "candidato"
