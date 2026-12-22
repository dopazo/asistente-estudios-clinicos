"""Lectura de notas, etiquetas y listas oficiales de la Norma Técnica N°231."""

import csv
from functools import cache
from pathlib import Path

from tamizaje import RAIZ
from tamizaje.modelos import CodigoN231, Nota

DATOS_OFICIALES = RAIZ / "03_estudios_clinicos"
CARPETA_N231 = DATOS_OFICIALES / "codigos_n231"
LISTA_SEXO = "sexo_biologico_v1.0.0"
LISTA_IDENTIFICADOR = "tipo_identificador_v1.0.0"

# Códigos de sexo de la N°231 con los que no se sabe si un criterio según sexo aplica.
SEXO_INDETERMINADO = {"3", "93", "99"}


class CodigoDesconocido(ValueError):
    """Error de datos: el código no está en la lista oficial. No se adivina."""


@cache
def lista_n231(nombre: str) -> dict[str, str]:
    # Formato oficial: UTF-8 con BOM, separador «;», columnas Código;Valor.
    with (CARPETA_N231 / f"{nombre}.csv").open(encoding="utf-8-sig", newline="") as f:
        return {fila["Código"]: fila["Valor"] for fila in csv.DictReader(f, delimiter=";")}


def codigo_n231(lista: str, codigo: str) -> CodigoN231:
    valores = lista_n231(lista)
    if codigo not in valores:
        raise CodigoDesconocido(f"el código {codigo!r} no está en la lista {lista}")
    return CodigoN231(codigo=codigo, valor=valores[codigo], lista=lista)


def leer_notas(ruta: Path = DATOS_OFICIALES / "notas_clinicas.csv") -> list[Nota]:
    with ruta.open(encoding="utf-8-sig", newline="") as f:
        return [
            Nota(
                nota_id=r["nota_id"],
                paciente_id=r["paciente_id"],
                tipo_identificador=r["tipo_identificador"],
                sexo_biologico=r["sexo_biologico_codigo"],
                medico_id=r["medico_id"],
                texto=r["texto"],
            )
            for r in csv.DictReader(f)
        ]


def carpeta_conjunto(estudio_id: str, conjunto: str) -> Path:
    """Notas difíciles: EST-01 usa `datos_dificiles/`; los demás estudios, `estudios_ficticios/<id>/`."""
    if conjunto not in ("ajuste", "prueba"):
        raise ValueError(f"conjunto desconocido: {conjunto}")
    base = RAIZ / "datos_dificiles" if estudio_id == "EST-01" else RAIZ / "estudios_ficticios" / estudio_id
    return base / conjunto


def leer_etiquetas(ruta: Path = DATOS_OFICIALES / "etiquetas.csv") -> dict[str, dict[str, str]]:
    with ruta.open(encoding="utf-8-sig", newline="") as f:
        return {r["nota_id"]: {k: v for k, v in r.items() if k != "nota_id"} for r in csv.DictReader(f)}
