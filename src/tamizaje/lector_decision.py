"""Lector con modelo de decisión: por criterio, «¿qué oración lo demuestra?» y, en `presencia` y
`abierto`, «¿qué dice la nota?». El modelo solo elige opciones; el código copia la cita y, en las
clases numéricas, lee el valor en la oración elegida con el lector de reglas.

El modelo nunca ve la nota original: recibe las oraciones enmascaradas.
"""

from typing import Protocol

from tamizaje.estudio import Criterio, Estudio
from tamizaje.fusion import LecturaModelo
from tamizaje.lector_reglas import leer_criterio, restar_meses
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


ESTADOS_V2 = {
    "si": "Sí: la nota lo afirma para el paciente y dentro del plazo indicado.",
    "no": "No: la nota lo niega o lo descarta explícitamente para el paciente.",
    "sin_dato": "Sin dato: la nota no lo menciona, lo dice de otra persona o no permite decidir. "
    "Si la nota no lo menciona, elige esta opción, aunque lo más probable sea que no.",
}


def _contexto_v2(estudio: Estudio, c: Criterio) -> str:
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


ESTADOS_V3 = {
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


def preguntas(estudio: Estudio, oraciones: list[Oracion], version: str = "v1") -> dict:
    """Dos preguntas por criterio: evidencia (siempre) y estado (presencia y abierto).

    v2 agrega la fecha de referencia y los plazos calculados, nombra los términos que buscar
    (pueden venir abreviados) y describe «sin dato» como la opción cuando la nota no lo menciona."""
    if version == "v2":
        return _preguntas_v2(estudio, oraciones)
    if version == "v3":
        return _preguntas_v3(estudio, oraciones)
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


def _preguntas_v2(estudio: Estudio, oraciones: list[Oracion]) -> dict:
    opciones = {o.id: o.enmascarada for o in oraciones} | {OTRA: "Ninguna oración trata este criterio del paciente."}
    q = {}
    for c in estudio.criterios:
        terminos = ", ".join(c.verificacion.terminos + c.sinonimos)
        contexto = _contexto_v2(estudio, c)
        q[f"{c.id}__oracion"] = {
            "type": "choice",
            "instructions": f"{contexto} ¿Qué oración trae la información del paciente para decidir este criterio? "
            f"Puede aparecer como: {terminos}, o abreviado. Si ninguna oración lo trata, elige {OTRA}.",
            "criteria": opciones,
        }
        if c.verificacion.clase in ("presencia", "abierto"):
            pregunta = c.pregunta or f"¿Se cumple «{c.texto_original}» para el paciente?"
            q[f"{c.id}__estado"] = {"type": "choice", "instructions": f"{contexto} {pregunta}", "criteria": dict(ESTADOS_V2)}
    return q


def _preguntas_v3(estudio: Estudio, oraciones: list[Oracion]) -> dict:
    """v2, más: la pregunta de estado también en las clases numéricas (se usa cuando el código no puede
    leer el valor), los equivalentes entre los términos y «sin dato» sin la mención a otra persona."""
    opciones = {o.id: o.enmascarada for o in oraciones} | {OTRA: "Ninguna oración trata este criterio del paciente."}
    q = {}
    for c in estudio.criterios:
        equivalentes = [f for frases in c.equivalentes.values() for f in frases]
        terminos = ", ".join(c.verificacion.terminos + c.sinonimos + equivalentes)
        contexto = _contexto_v2(estudio, c)
        if c.verificacion.clase == "rango_numerico":
            contexto += " " + _rango_texto(c)
        q[f"{c.id}__oracion"] = {
            "type": "choice",
            "instructions": f"{contexto} ¿Qué oración trae la información del paciente para decidir este criterio? "
            f"Puede aparecer como: {terminos}, o abreviado. Si ninguna oración lo trata, elige {OTRA}.",
            "criteria": opciones,
        }
        pregunta = c.pregunta or f"Según la nota, ¿se cumple este criterio para el paciente: «{c.texto_original}»?"
        q[f"{c.id}__estado"] = {"type": "choice", "instructions": f"{contexto} {pregunta}", "criteria": dict(ESTADOS_V3)}
    return q


def _indecidible(estudio: Estudio, c: Criterio, oracion: Oracion) -> bool:
    return leer_criterio(c, [oracion], estudio.fecha_referencia).indecidible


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
            if estado != "sin_info" and oracion and _indecidible(estudio, c, por_id[oracion]):
                # Un plazo con fecha parcial que cruza el límite: el modelo no lo resuelve.
                lecturas[c.id] = LecturaModelo("sin_info", oracion, p_es[clave], "estado")
                continue
            lecturas[c.id] = LecturaModelo(estado, oracion if estado != "sin_info" else None, p_es[clave], "estado")
        else:
            # Clases numéricas: el modelo elige la oración y el código lee el valor en ella.
            # Si la lectura de esa oración es dudosa (varios valores, comparador), el modelo no la confirma.
            # Una lectura hallada por sinónimo sí se puede confirmar: para eso está el modelo.
            estado = "sin_info"
            if oracion:
                lectura = leer_criterio(c, [por_id[oracion]], estudio.fecha_referencia)
                if lectura.indecidible:  # el código leyó el dato y no alcanza: el modelo no lo resuelve
                    lecturas[c.id] = LecturaModelo("sin_info", oracion, p_or[oracion], "oracion")
                    continue
                estado = "sin_info" if lectura.duda else lectura.estado
            if estado == "sin_info" and f"{c.id}__estado" in respuestas:
                # v3: el código no pudo leer el valor (otra oración, varios valores, abreviatura): responde el modelo.
                p_es = respuestas[f"{c.id}__estado"]
                clave = max(p_es, key=p_es.get)
                modelo_estado = ESTADOS[clave][0]
                lecturas[c.id] = LecturaModelo(modelo_estado, oracion if modelo_estado != "sin_info" else None, p_es[clave], "estado")
                continue
            lecturas[c.id] = LecturaModelo(estado, oracion, p_or.get(oracion or OTRA, 0.0), "oracion")
    return lecturas


class LectorDecision:
    """Callable que `nucleo.evaluar_nota` usa como `lector_modelo`."""

    def __init__(self, backend: Backend, version: str = "v1"):
        self.backend = backend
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
            self._memoria[clave] = self.backend.decidir(estado, preguntas(estudio, oraciones, self.version))
        self.ultimas_respuestas = self._memoria[clave]
        return interpretar(estudio, oraciones, self.ultimas_respuestas)
