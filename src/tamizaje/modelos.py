"""Tipos compartidos por todo el asistente (sección 2 de la spec)."""

from typing import Literal

from pydantic import BaseModel

Estado = Literal["cumple", "no_cumple", "sin_info", "no_aplica"]
Resultado = Literal["candidato", "no_candidato", "revisar"]
Origen = Literal["regla_firme", "acuerdo", "modelo", "desacuerdo", "sin_dato", "no_aplica"]


class CodigoN231(BaseModel):
    codigo: str  # tal como viene en la nota: "2"
    valor: str  # valor oficial de la lista: "Mujer"
    lista: str  # "sexo_biologico_v1.0.0"

    def __str__(self) -> str:
        return f"{self.codigo} · {self.valor} (N°231)"


class Nota(BaseModel):
    nota_id: str
    paciente_id: str
    tipo_identificador: str
    sexo_biologico: str
    medico_id: str
    texto: str


class Oracion(BaseModel):
    id: str  # "O01"
    original: str  # nunca sale del equipo
    enmascarada: str  # lo que leería un modelo
    inicio: int  # posición en la nota original
    fin: int


class Lectura(BaseModel):
    """Lo que un lector (reglas o modelo) concluye sobre un criterio."""

    estado: Estado
    oracion: str | None = None  # id de la oración de evidencia
    firme: bool = False
    duda: bool = False  # la lectura misma es dudosa (varios valores, comparador, señal de duda), no solo un sinónimo
    valor: str | None = None  # valor leído: "7,6", "agosto de 2026"
    nota: str | None = None  # por qué, en pocas palabras
    # Se leyó el dato y no alcanza para decidir (una fecha parcial que cruza el límite). No es falta de dato:
    # el modelo no lo puede resolver, porque ninguna lectura de la nota lo decide (EST-02, E2P-10).
    indecidible: bool = False


class CriterioEvaluado(BaseModel):
    criterio: str  # id del archivo del estudio
    estado: Estado
    cita: str | None
    duda: bool = False  # hay dato, pero no es concluyente
    origen: Origen
    probabilidad: float | None = None
    probabilidad_de: Literal["estado", "oracion"] | None = None
    valor: str | None = None


class Ficha(BaseModel):
    estudio_id: str
    estudio_hash: str
    nota_id: str
    paciente_id: str  # PAC-###
    tipo_identificador: CodigoN231
    sexo_biologico: CodigoN231
    medico_id: str
    resultado: Resultado
    cie10: str | None
    criterios: list[CriterioEvaluado]
    datos_faltantes: list[str]
    lector: Literal["asistente", "reglas", "reglas_respaldo"]  # reglas: S2; reglas_respaldo: solo en exp-02
    modelo: str | None
