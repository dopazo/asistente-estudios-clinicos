"""Lector con modelo de decisión: por criterio, «¿qué oración lo demuestra?» y, en `presencia` y
`abierto`, «¿qué dice la nota?». El modelo solo elige opciones; el código copia la cita y, en las
clases numéricas, lee el valor en la oración elegida con el lector de reglas.

El modelo nunca ve la nota original: recibe las oraciones enmascaradas.
"""

from typing import Protocol

from tamizaje.estudio import Criterio, Estudio
from tamizaje.decision import LecturaModelo
from tamizaje.lector_reglas import leer_criterio, restar_meses
from tamizaje.modelos import Oracion

OTRA = "other"
ESTADO = {"si": "cumple", "no": "no_cumple", "sin_dato": "sin_info"}  # opción del modelo → estado del criterio


class Backend(Protocol):
    """Un modelo de decisión: preguntas cerradas sobre un estado → probabilidades por opción."""

    nombre: str

    def decidir(self, estado: str, preguntas: dict) -> dict[str, dict[str, float]]:
        """Devuelve, por pregunta, {opción: probabilidad}."""
        ...


def _estado_texto(oraciones: list[Oracion]) -> str:
    return "\n".join(f"{o.id}: {o.enmascarada}" for o in oraciones)


def contexto_criterio(estudio: Estudio, c: Criterio) -> str:
    """Fecha de referencia y plazos ya calculados, todo desde el archivo del estudio."""
    ref = estudio.fecha_referencia
    v = c.verificacion
    partes = [f"Fecha de referencia (hoy): {ref:%d-%m-%Y}.", f"Criterio del estudio: {c.texto_original}"]
    if v.minimo_meses:
        partes.append(f"Cumple si ocurrió el {restar_meses(ref, v.minimo_meses):%d-%m-%Y} o antes.")
    if v.ventana_meses:
        partes.append(f"Cuenta solo si ocurre o terminó después del {restar_meses(ref, v.ventana_meses):%d-%m-%Y}.")
    if c.aclaraciones:
        partes.append("Aclaraciones: " + " ".join(c.aclaraciones))
    return " ".join(partes)


DESCRIPCIONES = {
    "si": "Sí: según la nota, el criterio se cumple para el paciente, dentro del plazo o rango indicado.",
    "no": "No: según la nota, el criterio no se cumple para el paciente.",
    "sin_dato": "Sin dato: la nota no trae información del paciente sobre esto o no permite decidir. "
    "Si la nota no lo menciona, elige esta opción, aunque lo más probable sea que no.",
}


def _rango_texto(c: Criterio) -> str:
    v = c.verificacion
    u = f" {v.unidad}" if v.unidad else ""
    if v.minimo is not None and v.maximo is not None:
        limites = f"entre {v.minimo:g}{u} y {v.maximo:g}{u}" + ("" if v.incluye_limites else ", sin incluir los límites")
    elif v.maximo is not None:
        limites = f"{'hasta' if v.incluye_limites else 'menor que'} {v.maximo:g}{u}"
    else:
        limites = f"{'desde' if v.incluye_limites else 'mayor que'} {v.minimo:g}{u}"
    return (
        f"Se cumple si el valor está {limites}. Si hay varios valores con fecha, vale el más reciente; "
        "si no tienen fecha y dan resultados distintos, no se puede decidir."
    )


def _significados(c: Criterio) -> str:
    """Lo que el archivo del estudio sabe y el texto del criterio no dice: expresiones equivalentes y la convención de
    la lista de medicamentos."""
    partes = []
    for estado, respuesta in (("cumple", "sí"), ("no_cumple", "no")):
        if frases := c.equivalentes.get(estado):
            partes.append(f"Dicho del paciente y sin negarlo, equivale a «{respuesta}»: {', '.join(frases)}.")
    if c.verificacion.lista_de_medicamentos:
        partes.append("Si la nota trae la lista de medicamentos del paciente y no aparece en ella, la respuesta es «no».")
    return "".join(" " + p for p in partes)


def preguntas(estudio: Estudio, oraciones: list[Oracion], significados: bool = True) -> dict:
    """Dos preguntas por criterio: qué oración trae el dato y qué dice. La de estado se usa en las clases numéricas
    solo cuando el código no puede leer el valor. Lleva la fecha de referencia, los plazos ya calculados, los términos
    (pueden venir abreviados), las aclaraciones y los significados que da el estudio. `significados=False` es la v3."""
    opciones = {o.id: o.enmascarada for o in oraciones} | {OTRA: "Ninguna oración trata este criterio del paciente."}
    q = {}
    for c in estudio.criterios:
        equivalentes = [f for frases in c.equivalentes.values() for f in frases]
        terminos = ", ".join(c.verificacion.terminos + c.sinonimos + equivalentes)
        contexto = contexto_criterio(estudio, c)
        if c.verificacion.clase == "rango_numerico":
            contexto += " " + _rango_texto(c)
        if significados:
            contexto += _significados(c)
        q[f"{c.id}__oracion"] = {
            "type": "choice",
            "instructions": f"{contexto} ¿Qué oración trae la información del paciente para decidir este criterio? "
            f"Puede aparecer como: {terminos}, o abreviado. Si ninguna oración lo trata, elige {OTRA}.",
            "criteria": opciones,
        }
        pregunta = c.pregunta or f"Según la nota, ¿se cumple este criterio para el paciente: «{c.texto_original}»?"
        q[f"{c.id}__estado"] = {"type": "choice", "instructions": f"{contexto} {pregunta}", "criteria": dict(DESCRIPCIONES)}
    return q


def _mejor(p: dict[str, float]) -> tuple[str, float]:
    """La opción de estado más probable, traducida a cumple / no_cumple / sin_info, y su probabilidad."""
    clave = max(p, key=p.get)
    return ESTADO[clave], p[clave]


def interpretar(estudio: Estudio, oraciones: list[Oracion], respuestas: dict) -> dict[str, LecturaModelo]:
    por_id = {o.id: o for o in oraciones}
    lecturas = {}
    for c in estudio.criterios:
        p_or = respuestas[f"{c.id}__oracion"]
        oracion = max(p_or, key=p_or.get)
        oracion = None if oracion == OTRA else oracion
        # Lo que lee el código en la oración elegida. «Indecidible»: un plazo con fecha parcial que cruza el
        # límite. Ese dato no alcanza para decidir, y el modelo no lo resuelve.
        codigo = leer_criterio(c, [por_id[oracion]], estudio.fecha_referencia) if oracion else None
        indecidible = codigo is not None and codigo.indecidible

        if c.verificacion.clase in ("presencia", "abierto"):
            estado, p = _mejor(respuestas[f"{c.id}__estado"])
            if estado != "sin_info" and indecidible:
                lecturas[c.id] = LecturaModelo("sin_info", oracion, p, "estado")
            else:
                lecturas[c.id] = LecturaModelo(estado, oracion if estado != "sin_info" else None, p, "estado")
            continue

        # Clases numéricas: el modelo elige la oración y el código lee el valor en ella.
        if indecidible:
            lecturas[c.id] = LecturaModelo("sin_info", oracion, p_or[oracion], "oracion")
            continue
        # Si la lectura es dudosa (varios valores, comparador), el modelo no la confirma.
        estado = "sin_info" if codigo is None or codigo.duda else codigo.estado
        if estado == "sin_info" and f"{c.id}__estado" in respuestas:
            # El código no pudo leer el valor (otra oración, varios valores, abreviatura): responde el modelo.
            estado, p = _mejor(respuestas[f"{c.id}__estado"])
            lecturas[c.id] = LecturaModelo(estado, oracion if estado != "sin_info" else None, p, "estado")
            continue
        lecturas[c.id] = LecturaModelo(estado, oracion, p_or.get(oracion or OTRA, 0.0), "oracion")
    return lecturas


class LectorDecision:
    """Callable que `nucleo.evaluar_nota` usa como `lector_modelo`."""

    def __init__(self, backend: Backend, preguntas=preguntas, version: str = "v4"):
        """`preguntas` y `version` solo cambian en exp-01, que compara versiones anteriores de las preguntas."""
        self.backend = backend
        self._preguntas = preguntas
        self.version = version
        self.nombre = backend.nombre
        self.ultimas_respuestas: dict = {}
        self._memoria: dict[tuple, dict] = {}  # misma nota y estudio → mismas respuestas, sin repetir la llamada

    def fijar_datos_personales(self, datos: list[str]) -> None:
        """Los datos personales de la nota en curso, para que un modelo en la nube revise su solicitud."""
        if hasattr(self.backend, "datos_de_la_nota"):
            self.backend.datos_de_la_nota = datos

    def __call__(self, estudio: Estudio, oraciones: list[Oracion]) -> dict[str, LecturaModelo]:
        estado = _estado_texto(oraciones)
        clave = (estudio.id, self.version, estado)
        if clave not in self._memoria:
            self._memoria[clave] = self.backend.decidir(estado, self._preguntas(estudio, oraciones))
        self.ultimas_respuestas = self._memoria[clave]
        return interpretar(estudio, oraciones, self.ultimas_respuestas)
