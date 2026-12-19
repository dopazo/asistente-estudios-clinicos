"""Núcleo: `evaluar_nota(estudio, nota) -> Ficha`. Comandos y API llaman solo a esto."""

import re

from tamizaje.datos import LISTA_IDENTIFICADOR, LISTA_SEXO, SEXO_INDETERMINADO, codigo_n231, lista_n231
from tamizaje.enmascarar import barrera_datos, detectar, enmascarar, tramos
from tamizaje.estudio import Criterio, Estudio
from tamizaje.fusion import Fusionado, LecturaModelo, fusionar, resultado
from tamizaje.lector_reglas import leer_nota, normalizar, patron
from tamizaje.modelos import CriterioEvaluado, Ficha, Lectura, Nota, Oracion
from tamizaje.oraciones import dividir


def _aplica(c: Criterio, nota: Nota, oraciones: list[Oracion], edad: Lectura | None) -> Fusionado | None:
    """None si el criterio aplica; si no, el estado que corresponde (no_aplica o sin_info)."""
    regla = c.aplica_si
    if regla is None:
        return None
    sexo = nota.sexo_biologico
    if sexo in SEXO_INDETERMINADO:
        return Fusionado("sin_info", None, "sin_dato", duda=True, valor=f"sexo N°231 {sexo}")
    # El texto contradice el código: menciona otro valor de la lista de sexo biológico.
    texto = normalizar(" ".join(o.original for o in oraciones))
    otros = [v for k, v in lista_n231(LISTA_SEXO).items() if k != sexo and k not in SEXO_INDETERMINADO]
    if any(re.search(rf"\bpaciente {normalizar(v)}\b", texto) for v in otros):
        return Fusionado("sin_info", None, "sin_dato", duda=True, valor="el texto contradice el sexo codificado")
    if sexo not in regla.sexo_biologico:
        return Fusionado("no_aplica", None, "no_aplica")
    if regla.edad_maxima is not None:
        if edad is None or edad.valor is None:
            return Fusionado("sin_info", None, "sin_dato", duda=True, valor="sin edad")
        if float(edad.valor.replace(",", ".")) > regla.edad_maxima:
            return Fusionado("no_aplica", edad.oracion, "no_aplica", valor=edad.valor)
    return None


def _cie10(estudio: Estudio, texto: str) -> str | None:
    norm = normalizar(texto)
    for codigo, frases in estudio.cie10.items():
        if any(patron(f).search(norm) for f in frases):
            return codigo
    return None


def evaluar_nota(
    estudio: Estudio,
    estudio_hash: str,
    nota: Nota,
    lector_modelo=None,
    usar_reglas: bool = True,
) -> Ficha:
    """Evalúa una nota. Sin `lector_modelo` usa solo reglas (`--solo-reglas` y respaldo).

    Con modelo y `usar_reglas=False` decide el modelo con los umbrales del estudio: es el modo del asistente
    desde el 19-12 (exp-02). Las reglas no deciden, pero el código sigue leyendo números y fechas en la
    oración que elige el modelo, y la edad para los criterios que dependen de ella. Con `usar_reglas=True`
    se combinan con la tabla de `fusion` (S3 de exp-01 y exp-02)."""
    ts = tramos(nota.texto)  # una sola pasada del detector por nota
    datos_personales = detectar(nota.texto, ts)
    oraciones = dividir(nota.texto, ts)
    nota_enmascarada = enmascarar(nota.texto, ts)  # R6: lo que el asistente procesa y muestra
    por_id = {o.id: o for o in oraciones}

    reglas = leer_nota(estudio.criterios, oraciones, estudio.fecha_referencia)
    if not usar_reglas:  # las reglas no deciden: se conserva solo el valor leído (edad para `aplica_si`)
        reglas = {k: Lectura(estado="sin_info", valor=v.valor) for k, v in reglas.items()}
    if lector_modelo is not None and hasattr(lector_modelo, "fijar_datos_personales"):
        lector_modelo.fijar_datos_personales(datos_personales)
    modelo = lector_modelo(estudio, oraciones) if lector_modelo else {}

    fusionados: dict[str, Fusionado] = {}
    for c in estudio.criterios:
        edad = reglas.get(c.aplica_si.edad_segun) if c.aplica_si and c.aplica_si.edad_segun else None
        fusionados[c.id] = _aplica(c, nota, oraciones, edad) or fusionar(
            c, reglas[c.id], modelo.get(c.id), estudio.umbrales
        )

    criterios = []
    for c in estudio.criterios:
        f = fusionados[c.id]
        cita = None
        if f.oracion:
            # Se copia de la nota enmascarada: literal por construcción (R3) y sin datos personales (R6).
            cita = por_id[f.oracion].enmascarada
            assert cita in nota_enmascarada
        criterios.append(
            CriterioEvaluado(
                criterio=c.id, estado=f.estado, cita=cita, duda=f.duda, origen=f.origen,
                probabilidad=f.probabilidad, probabilidad_de=f.probabilidad_de, valor=f.valor,
            )
        )

    estados = {c.criterio: c.estado for c in criterios}
    ficha = Ficha(
        estudio_id=estudio.id,
        estudio_hash=estudio_hash,
        nota_id=nota.nota_id,
        paciente_id=nota.paciente_id,
        tipo_identificador=codigo_n231(LISTA_IDENTIFICADOR, nota.tipo_identificador),
        sexo_biologico=codigo_n231(LISTA_SEXO, nota.sexo_biologico),
        medico_id=nota.medico_id,
        resultado=resultado(estudio.criterios, estados),
        cie10=_cie10(estudio, nota.texto),
        criterios=criterios,
        datos_faltantes=[c.criterio for c in criterios if c.estado == "sin_info"],
        lector="asistente" if lector_modelo else "reglas",
        modelo=getattr(lector_modelo, "nombre", None),
    )
    # Última barrera: nada de lo que sale puede traer datos personales de la nota (R6).
    limpio, activada = barrera_datos(ficha.model_dump(), datos_personales)
    return Ficha.model_validate(limpio) if activada else ficha


__all__ = ["evaluar_nota", "LecturaModelo"]
