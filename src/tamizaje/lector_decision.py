"""Lector con modelo de decisión: por criterio, «¿qué oración lo demuestra?» y, en `presencia` y
`abierto`, «¿qué dice la nota?». El modelo solo elige opciones; el código copia la cita y, en las
clases numéricas, lee el valor en la oración elegida con el lector de reglas.

El modelo nunca ve la nota original: recibe las oraciones enmascaradas.
"""

from typing import Protocol

from tamizaje.estudio import Criterio, Estudio
from tamizaje.fusion import LecturaModelo
from tamizaje.lector_reglas import leer_criterio
from tamizaje.modelos import Oracion

OTRA = "other"
ESTADOS = {
    "si": ("cumple", "La nota afirma que sí, para el paciente y en el periodo que pide el criterio."),
    "no": ("no_cumple", "La nota afirma que no, o lo descarta."),
    "sin_dato": ("sin_info", "La nota no lo dice o no permite decidirlo."),
}


class Backend(Protocol):
    """Un modelo de decisión: preguntas cerradas sobre un estado → probabilidades por opción."""

    nombre: str

    def decidir(self, estado: str, preguntas: dict) -> dict[str, dict[str, float]]:
        """Devuelve, por pregunta, {opción: probabilidad}."""
        ...


def _estado_texto(oraciones: list[Oracion]) -> str:
    return "\n".join(f"{o.id}: {o.enmascarada}" for o in oraciones)


def _instrucciones(c: Criterio) -> str:
    partes = [f"Criterio del estudio: {c.texto_original}"]
    if c.aclaraciones:
        partes.append("Aclaraciones: " + " ".join(c.aclaraciones))
    return " ".join(partes)


def preguntas(estudio: Estudio, oraciones: list[Oracion]) -> dict:
    """Dos preguntas por criterio: evidencia (siempre) y estado (presencia y abierto)."""
    opciones = {o.id: o.enmascarada for o in oraciones} | {OTRA: "Ninguna oración trata este criterio."}
    q = {}
    for c in estudio.criterios:
        q[f"{c.id}__oracion"] = {
            "type": "choice",
            "instructions": f"{_instrucciones(c)} ¿Qué oración de la nota contiene la información para decidir este criterio sobre el paciente?",
            "criteria": opciones,
        }
        if c.verificacion.clase in ("presencia", "abierto"):
            pregunta = c.pregunta or f"¿Se cumple «{c.texto_original}» para el paciente?"
            q[f"{c.id}__estado"] = {
                "type": "choice",
                "instructions": f"{_instrucciones(c)} {pregunta}",
                "criteria": {k: d for k, (_, d) in ESTADOS.items()},
            }
    return q


def interpretar(estudio: Estudio, oraciones: list[Oracion], respuestas: dict) -> dict[str, LecturaModelo]:
    por_id = {o.id: o for o in oraciones}
    lecturas = {}
    for c in estudio.criterios:
        p_or = respuestas[f"{c.id}__oracion"]
        oracion = max(p_or, key=p_or.get)
        oracion = None if oracion == OTRA else oracion
        if c.verificacion.clase in ("presencia", "abierto"):
            p_es = respuestas[f"{c.id}__estado"]
            clave = max(p_es, key=p_es.get)
            estado = ESTADOS[clave][0]
            lecturas[c.id] = LecturaModelo(estado, oracion if estado != "sin_info" else None, p_es[clave], "estado")
        else:
            # Clases numéricas: el modelo elige la oración y el código lee el valor en ella.
            # Si la lectura de esa oración es dudosa (varios valores, comparador), el modelo no la confirma.
            # Una lectura hallada por sinónimo sí se puede confirmar: para eso está el modelo.
            estado = "sin_info"
            if oracion:
                lectura = leer_criterio(c, [por_id[oracion]], estudio.fecha_referencia)
                estado = "sin_info" if lectura.duda else lectura.estado
            lecturas[c.id] = LecturaModelo(estado, oracion, p_or.get(oracion or OTRA, 0.0), "oracion")
    return lecturas


class LectorDecision:
    """Callable que `nucleo.evaluar_nota` usa como `lector_modelo`."""

    def __init__(self, backend: Backend):
        self.backend = backend
        self.nombre = backend.nombre
        self.ultimas_respuestas: dict = {}
        self._memoria: dict[tuple, dict] = {}  # misma nota y estudio → mismas respuestas, sin repetir la llamada

    def fijar_datos_personales(self, datos: list[str]) -> None:
        """Los datos personales de la nota en curso, para que un modelo en la nube revise su solicitud."""
        if hasattr(self.backend, "datos_de_la_nota"):
            self.backend.datos_de_la_nota = datos

    def __call__(self, estudio: Estudio, oraciones: list[Oracion]) -> dict[str, LecturaModelo]:
        estado = _estado_texto(oraciones)
        clave = (estudio.id, estado)
        if clave not in self._memoria:
            self._memoria[clave] = self.backend.decidir(estado, preguntas(estudio, oraciones))
        self.ultimas_respuestas = self._memoria[clave]
        return interpretar(estudio, oraciones, self.ultimas_respuestas)
