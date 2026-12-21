"""Núcleo: `evaluar_nota(estudio, nota) -> Ficha`. Los comandos y los experimentos llaman solo a esto."""

import re
import time

from tamizaje.datos import LISTA_IDENTIFICADOR, LISTA_SEXO, SEXO_INDETERMINADO, codigo_n231, lista_n231
from tamizaje.enmascarar import barrera_datos, detectar, enmascarar, tramos
from tamizaje.estudio import Criterio, Estudio
from tamizaje.fusion import Fusionado, decide_modelo, fusionar, resultado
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
    """Evalúa una nota. Sin `lector_modelo` usa solo reglas: es S2, el sistema de comparación de los experimentos.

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
    if lector_modelo is not None and hasattr(lector_modelo, "fijar_datos_personales"):
        lector_modelo.fijar_datos_personales(datos_personales)
    modelo = lector_modelo(estudio, oraciones) if lector_modelo else {}

    fusionados: dict[str, Fusionado] = {}
    for c in estudio.criterios:
        edad = reglas.get(c.aplica_si.edad_segun) if c.aplica_si and c.aplica_si.edad_segun else None
        if edad and not usar_reglas:  # sin reglas, la edad solo aporta su valor; «no aplica» no cita la oración
            edad = Lectura(estado="sin_info", valor=edad.valor)
        if usar_reglas:
            decision = fusionar(c, reglas[c.id], modelo.get(c.id), estudio.umbrales)
        else:  # las reglas no deciden: del código solo queda el valor leído, que la ficha muestra
            decision = decide_modelo(c, modelo.get(c.id), estudio.umbrales, valor=reglas[c.id].valor)
        fusionados[c.id] = _aplica(c, nota, oraciones, edad) or decision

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


def evaluar_asistente(estudio: Estudio, estudio_hash: str, nota: Nota, lector_modelo, reintentos: int = 1) -> Ficha:
    """El asistente: decide Jev con los umbrales del estudio. Reintenta si el servicio falla; si falla en todos los
    intentos, propaga el error de la última falla. Una solicitud bloqueada por la barrera no se reintenta."""
    from tamizaje.modelo_nube import DatosPersonalesEnSolicitud

    for intento in range(reintentos):
        if intento:
            time.sleep(2 * intento)
        try:
            return evaluar_nota(estudio, estudio_hash, nota, lector_modelo=lector_modelo, usar_reglas=False)
        except DatosPersonalesEnSolicitud:
            raise
        except Exception:  # noqa: BLE001  # se reintenta; el último error se propaga
            if intento == reintentos - 1:
                raise
    raise ValueError("reintentos debe ser 1 o más")


def evaluar_con_respaldo(estudio: Estudio, estudio_hash: str, nota: Nota, lector_modelo, reintentos: int = 1) -> tuple[Ficha, str | None]:
    """Solo para reproducir exp-02 y los scripts de medición, que se corrieron con respaldo: si el asistente falla,
    la nota se evalúa con solo reglas y la ficha dice `reglas_respaldo`. El comando `procesar` ya no lo usa (21-12):
    sin Jev, la nota queda sin evaluar. Devuelve la ficha y el tipo de la falla, o None."""
    try:
        return evaluar_asistente(estudio, estudio_hash, nota, lector_modelo, reintentos), None
    except Exception as e:  # noqa: BLE001
        ficha = evaluar_nota(estudio, estudio_hash, nota)
        ficha.lector = "reglas_respaldo"
        return ficha, type(e).__name__
