"""Decisión por criterio y resultado por paciente (R4).

- `decide_modelo`: el asistente actual. Vale la respuesta del modelo si supera el umbral del estudio.
- `fusionar`: la tabla de reglas + modelo de la sección 4 de la spec (S3). Ya no es el modo del asistente, pero
  reproduce los resultados publicados de exp-01 y exp-02; cuando las reglas no concluyen, usa `decide_modelo`."""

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
class Fusionado:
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
) -> Fusionado:
    """Decide el modelo si alcanza el umbral (más alto si la respuesta deja fuera a la persona); si no,
    `sin_info` y la nota va a revisión. `oracion` y `valor` son lo que leyó el código, si leyó algo."""
    if modelo and modelo.estado != "sin_info":
        umbral = umbrales["descarta"] if descarta(c, modelo.estado) else umbrales["general"]
        if modelo.probabilidad >= umbral:
            return Fusionado(modelo.estado, modelo.oracion, "modelo", probabilidad=modelo.probabilidad, probabilidad_de=modelo.probabilidad_de)
        return Fusionado("sin_info", modelo.oracion, "modelo", duda=True, probabilidad=modelo.probabilidad, probabilidad_de=modelo.probabilidad_de)
    return Fusionado("sin_info", oracion, "sin_dato", duda=oracion is not None, valor=valor)


def fusionar(c: Criterio, reglas: Lectura, modelo: LecturaModelo | None, umbrales: dict[str, float]) -> Fusionado:
    concluye = reglas.estado != "sin_info"
    if concluye and reglas.firme:
        return Fusionado(reglas.estado, reglas.oracion, "regla_firme", valor=reglas.valor)
    if concluye:  # flexible: el modelo debe coincidir, y con la probabilidad que exige el umbral
        umbral = umbrales["descarta"] if descarta(c, reglas.estado) else umbrales["general"]
        if modelo and modelo.estado == reglas.estado and modelo.probabilidad >= umbral:
            return Fusionado(
                reglas.estado, reglas.oracion, "acuerdo",
                probabilidad=modelo.probabilidad, probabilidad_de=modelo.probabilidad_de, valor=reglas.valor,
            )
        # Desacuerdo: gana el modelo solo si da otro estado concreto y supera el umbral de ese estado.
        if modelo and modelo.estado not in ("sin_info", reglas.estado):
            umbral_m = umbrales["descarta"] if descarta(c, modelo.estado) else umbrales["general"]
            if modelo.probabilidad >= umbral_m:
                return Fusionado(
                    modelo.estado, modelo.oracion or reglas.oracion, "modelo",
                    probabilidad=modelo.probabilidad, probabilidad_de=modelo.probabilidad_de,
                )
        return Fusionado("sin_info", reglas.oracion, "desacuerdo", duda=True, valor=reglas.valor)
    # Las reglas no concluyen: decide el modelo si alcanza el umbral.
    return decide_modelo(c, modelo, umbrales, reglas.oracion, reglas.valor)


def resultado(criterios: list[Criterio], estados: dict[str, Estado]) -> Resultado:
    """R4: el descarte gana aunque falten datos; si no, falta alguno → revisar."""
    if any(descarta(c, estados[c.id]) for c in criterios):
        return "no_candidato"
    if any(estados[c.id] == "sin_info" for c in criterios):
        return "revisar"
    return "candidato"
