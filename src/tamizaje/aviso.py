"""Aviso al médico (R7): plantilla fija, 60 palabras o menos, solo el código del paciente."""

import json
from datetime import datetime
from pathlib import Path
from typing import Literal

from tamizaje import RAIZ
from tamizaje.estudio import Estudio
from tamizaje.modelos import Ficha

MAXIMO_PALABRAS = 60
REGISTRO = RAIZ / "resultados" / "registro_eventos.jsonl"
Evento = Literal["generado", "visto", "acepta_evaluar", "descarta"]
MOTIVOS_DESCARTE = ["no_cumple_criterio", "contraindicacion_clinica", "ya_evaluado", "otro"]


def contar_palabras(texto: str) -> int:
    return len(texto.split())


def generar_aviso(estudio: Estudio, ficha: Ficha) -> str | None:
    """Solo para posibles candidatos o casos por revisar sin descarte. No contacta al paciente."""
    if ficha.resultado == "no_candidato":
        return None
    por_id = {c.id: c for c in estudio.criterios}
    estados = {c.criterio: c.estado for c in ficha.criterios}
    cumple = [por_id[k].corto for k, v in estados.items() if por_id[k].tipo == "inclusion" and v == "cumple"]
    sin_exclusion = [
        por_id[k].corto for k, v in estados.items() if por_id[k].tipo == "exclusion" and v in ("no_cumple", "no_aplica")
    ]
    faltan = [por_id[k].corto for k in ficha.datos_faltantes]

    titulo = "podría ser candidato" if ficha.resultado == "candidato" else "requiere revisión"
    partes = [f"{ficha.paciente_id} {titulo} para {estudio.id}" + (f" ({ficha.cie10})." if ficha.cie10 else ".")]
    if cumple:
        partes.append("Cumple: " + ", ".join(cumple) + ".")
    if sin_exclusion:
        partes.append("Sin exclusión por: " + ", ".join(sin_exclusion) + ".")
    if faltan:
        partes.append("Falta verificar: " + ", ".join(faltan) + ".")
    partes.append("Vea las citas en la ficha. Usted decide si conversa con el paciente.")
    aviso = " ".join(partes)
    if contar_palabras(aviso) > MAXIMO_PALABRAS:
        raise ValueError(f"el aviso tiene {contar_palabras(aviso)} palabras: acorte los nombres `corto` del estudio")
    return aviso


def registrar(paciente_id: str, estudio_id: str, evento: Evento, motivo: str | None = None, ruta: Path | None = None) -> dict:
    """Agrega un evento del médico al registro (R7). El motivo de descarte sale de una lista cerrada."""
    if evento == "descarta" and motivo not in MOTIVOS_DESCARTE:
        raise ValueError(f"motivo de descarte inválido; use uno de {MOTIVOS_DESCARTE}")
    if evento != "descarta" and motivo is not None:
        raise ValueError("solo el descarte lleva motivo")
    fila = {
        "momento": datetime.now().isoformat(timespec="seconds"),
        "paciente_id": paciente_id,
        "estudio_id": estudio_id,
        "evento": evento,
        "motivo": motivo,
    }
    ruta = ruta or REGISTRO
    ruta.parent.mkdir(parents=True, exist_ok=True)
    with ruta.open("a", encoding="utf-8") as f:
        f.write(json.dumps(fila, ensure_ascii=False) + "\n")
    return fila
