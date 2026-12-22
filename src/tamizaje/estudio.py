"""Archivo del estudio: esquema, hash, carga, validación y aprobación (sección 3 de la spec)."""

import hashlib
import json
from datetime import date
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, Field

from tamizaje import RAIZ
from tamizaje.modelos import Estado

CARPETA_ESTUDIOS = RAIZ / "estudios"


class Verificacion(BaseModel):
    clase: Literal["rango_numerico", "antiguedad", "presencia", "abierto"]
    terminos: list[str] = []
    # rango_numerico
    unidad: str | None = None
    minimo: float | None = None
    maximo: float | None = None
    incluye_limites: bool = True
    numero_antes: bool = False  # «58 años»: el número va antes del término
    # antiguedad
    minimo_meses: int | None = None
    # presencia
    lista_de_medicamentos: bool = False
    ventana_meses: int | None = None


class AplicaSi(BaseModel):
    sexo_biologico: list[str]  # códigos N°231 a los que aplica
    edad_maxima: int | None = None
    edad_segun: str | None = None  # id del criterio que entrega la edad


class Ejemplo(BaseModel):
    frase: str
    estado: Estado


class Criterio(BaseModel):
    id: str
    tipo: Literal["inclusion", "exclusion"]
    nombre: str  # cómo se nombra ante personas en la ficha: «Edad de 40 a 75 años»
    corto: str  # cómo se nombra en el aviso, que tiene 60 palabras o menos: «edad»
    texto_original: str
    verificacion: Verificacion
    aplica_si: AplicaSi | None = None
    sinonimos: list[str] = []
    equivalentes: dict[Estado, list[str]] = {}
    no_cuentan: list[str] = []
    contexto: list[str] = []  # raíces que deben estar en la oración para que un término cuente: «particip»
    pregunta: str | None = None
    aclaraciones: list[str] = []
    ejemplos: list[Ejemplo] = []


class Fuente(BaseModel):
    archivo: str
    sha256: str


class Aprobacion(BaseModel):
    rol: str
    fecha: date
    sha256: str


class Estudio(BaseModel):
    id: str
    fuente: Fuente
    fecha_referencia: date
    cie10: dict[str, list[str]] = {}
    umbrales: dict[Literal["general", "descarta"], float] = {"general": 0.80, "descarta": 0.90}
    estado: Literal["borrador", "aprobado"] = "borrador"
    aprobacion: Aprobacion | None = None
    pendientes: list[str] = []
    criterios: list[Criterio] = Field(min_length=1)

    def criterio(self, criterio_id: str) -> Criterio:
        return next(c for c in self.criterios if c.id == criterio_id)

    def terminos(self) -> frozenset[str]:
        """Todas las expresiones del archivo, en minúsculas y con plural simple: no son nombres de personas."""
        frases = [f for c in self.criterios for f in (*c.verificacion.terminos, *c.sinonimos, *(x for v in c.equivalentes.values() for x in v))]
        return frozenset(f.lower() + s for f in frases for s in ("", "s"))


class EstudioNoAprobado(Exception):
    pass


def ruta_estudio(estudio_id: str) -> Path:
    """Archivo estructurado del estudio: `estudios/<id>/estudio.yaml`."""
    return CARPETA_ESTUDIOS / estudio_id / "estudio.yaml"


def ruta_criterios(estudio_id: str) -> Path:
    """Texto libre de los criterios, tal como lo entrega el equipo científico: `estudios/<id>/criterios.md`."""
    return CARPETA_ESTUDIOS / estudio_id / "criterios.md"


def calcular_hash(datos: dict) -> str:
    """sha256 del contenido sin `estado` ni `aprobacion`: aprobar no cambia el hash."""
    contenido = {k: v for k, v in datos.items() if k not in ("estado", "aprobacion")}
    canon = json.dumps(contenido, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(canon.encode("utf-8")).hexdigest()


def sha256_archivo(ruta: Path) -> str:
    return hashlib.sha256(ruta.read_bytes()).hexdigest()


def leer_datos(ruta: Path) -> dict:
    return yaml.safe_load(ruta.read_text(encoding="utf-8"))


def cargar_estudio(ruta: Path, exigir_aprobado: bool = True) -> tuple[Estudio, str]:
    """Devuelve el estudio y su hash. Rechaza borradores, pendientes y archivos modificados."""
    datos = leer_datos(ruta)
    estudio = Estudio.model_validate(datos)
    hash_actual = calcular_hash(datos)
    if exigir_aprobado:
        if estudio.estado != "aprobado" or estudio.aprobacion is None:
            raise EstudioNoAprobado(f"{estudio.id} está en borrador: falta `tamizaje estudio aprobar`.")
        if estudio.pendientes:
            raise EstudioNoAprobado(f"{estudio.id} tiene pendientes: {estudio.pendientes}")
        if estudio.aprobacion.sha256 != hash_actual:
            raise EstudioNoAprobado(f"{estudio.id} cambió después de aprobarse: hay que aprobarlo de nuevo.")
    return estudio, hash_actual


def validar(ruta: Path) -> list[str]:
    """Errores del archivo: esquema, fuente, textos literales y ejemplos. Lista vacía = válido."""
    from tamizaje.lector_reglas import leer_frase  # evita importación circular

    errores: list[str] = []
    datos = leer_datos(ruta)
    try:
        estudio = Estudio.model_validate(datos)
    except Exception as e:  # el esquema no calza: no tiene sentido seguir
        return [f"esquema: {e}"]

    fuente = RAIZ / estudio.fuente.archivo
    if not fuente.exists():
        return [f"fuente: no existe {estudio.fuente.archivo}"]
    if sha256_archivo(fuente) != estudio.fuente.sha256:
        errores.append("fuente: el sha256 no coincide con el archivo de criterios")
    texto_fuente = fuente.read_text(encoding="utf-8")

    ids = [c.id for c in estudio.criterios]
    if len(ids) != len(set(ids)):
        errores.append("criterios: hay ids repetidos")
    for c in estudio.criterios:
        if c.texto_original not in texto_fuente:
            errores.append(f"{c.id}: texto_original no aparece literal en la fuente")
        if c.aplica_si and c.aplica_si.edad_segun and c.aplica_si.edad_segun not in ids:
            errores.append(f"{c.id}: aplica_si.edad_segun apunta a un criterio que no existe")
        for a in c.aclaraciones:
            # Una aclaración sin comillas dentro de una lista en línea ([A, B]) se corta en cada coma, y el modelo
            # recibe la frase partida. Los pedazos casi nunca terminan como una oración.
            if not a.rstrip().endswith((".", "?", "!", "»", ")")):
                errores.append(f"{c.id}: la aclaración «{a}» no termina como una oración; ¿se cortó en una coma? Póngala entre comillas")
        for ej in c.ejemplos:
            obtenido = leer_frase(c, ej.frase, estudio.fecha_referencia).estado
            if obtenido != ej.estado:
                errores.append(f"{c.id}: el ejemplo «{ej.frase}» da {obtenido}, se esperaba {ej.estado}")
    return errores


def aprobar(ruta: Path, rol: str, fecha: date) -> str:
    """Marca el archivo como aprobado con el hash actual. Lo ejecuta una persona."""
    errores = validar(ruta)
    if errores:
        raise EstudioNoAprobado("no pasa la validación:\n" + "\n".join(errores))
    datos = leer_datos(ruta)
    if datos.get("pendientes"):
        raise EstudioNoAprobado(f"tiene pendientes: {datos['pendientes']}")
    h = calcular_hash(datos)
    texto = ruta.read_text(encoding="utf-8")
    lineas = [l for l in texto.splitlines() if not l.startswith(("estado:", "aprobacion:"))]
    i = next(n for n, l in enumerate(lineas) if l.startswith("pendientes:"))
    lineas[i:i] = [
        "estado: aprobado",
        f'aprobacion: {{rol: {rol}, fecha: {fecha.isoformat()}, sha256: "{h}"}}',
    ]
    ruta.write_text("\n".join(lineas) + "\n", encoding="utf-8")
    cargar_estudio(ruta)  # comprueba que quedó bien
    return h
