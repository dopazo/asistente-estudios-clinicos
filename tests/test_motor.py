"""Motor genérico: archivo del estudio, N°231, oraciones, reglas, registro y S1."""

import re
import shutil
from datetime import date

import pytest
import yaml

from tamizaje import RAIZ
from tamizaje.aviso import registrar
from tamizaje.datos import CodigoDesconocido, codigo_n231
from tamizaje.estudio import EstudioNoAprobado, aprobar, cargar_estudio, ruta_estudio, validar
from tamizaje.evaluar import evaluar_conjunto
from tamizaje.lector_reglas import leer_frase
from tamizaje.nucleo import evaluar_nota
from tamizaje.oraciones import dividir

# --- Archivo del estudio -----------------------------------------------------------------------


def test_est01_es_valido():
    assert validar(ruta_estudio("EST-01")) == []


def test_rechaza_borrador(tmp_path):
    copia = tmp_path / "EST-01.yaml"
    texto = ruta_estudio("EST-01").read_text(encoding="utf-8")
    texto = "\n".join(l for l in texto.splitlines() if not l.startswith("aprobacion:"))
    copia.write_text(re.sub(r"^estado: .*$", "estado: borrador", texto, flags=re.M), encoding="utf-8")
    with pytest.raises(EstudioNoAprobado, match="borrador"):
        cargar_estudio(copia)


def test_rechaza_archivo_modificado(tmp_path):
    copia = tmp_path / "EST-01.yaml"
    shutil.copy(ruta_estudio("EST-01"), copia)
    aprobar(copia, "pruebas", date(2026, 12, 17))
    cargar_estudio(copia)
    copia.write_text(copia.read_text(encoding="utf-8").replace("minimo: 40", "minimo: 18"), encoding="utf-8")
    with pytest.raises(EstudioNoAprobado, match="cambió"):
        cargar_estudio(copia)


def test_rechaza_pendientes(tmp_path):
    copia = tmp_path / "EST-01.yaml"
    shutil.copy(ruta_estudio("EST-01"), copia)
    copia.write_text(copia.read_text(encoding="utf-8").replace("pendientes: []", "pendientes: [revisar plazo]"), encoding="utf-8")
    with pytest.raises(EstudioNoAprobado, match="pendientes"):
        aprobar(copia, "pruebas", date(2026, 12, 17))


def test_validacion_detecta_ejemplo_que_no_calza(tmp_path):
    copia = tmp_path / "EST-01.yaml"
    datos = yaml.safe_load(ruta_estudio("EST-01").read_text(encoding="utf-8"))
    datos["criterios"][0]["ejemplos"] = [{"frase": "paciente de 80 años", "estado": "cumple"}]
    copia.write_text(yaml.safe_dump(datos, allow_unicode=True), encoding="utf-8")
    assert any("80 años" in e for e in validar(copia))


def test_validacion_detecta_aclaracion_cortada_en_una_coma(tmp_path):
    """Sin comillas, «[No cuentan A, B.]» en YAML son dos aclaraciones, y el modelo recibe la frase partida."""
    copia = tmp_path / "EST-01.yaml"
    texto = ruta_estudio("EST-01").read_text(encoding="utf-8")
    texto = texto.replace(
        '    aclaraciones:\n      - "No cuentan la insulina de familiares, la suspendida ni la solo propuesta."',
        "    aclaraciones: [No cuentan la insulina de familiares, la suspendida ni la solo propuesta.]",
    )
    copia.write_text(texto, encoding="utf-8")
    assert any("no termina como una oración" in e for e in validar(copia))


def test_codigo_no_nombra_criterios_del_estudio():
    """El motor no conoce EST-01: todo lo específico está en el YAML."""
    prohibidas = ["insulina", "embarazo", "hba1c", "vfg", "glargina", "diabetes", "lantus", "dm2"]
    for archivo in (RAIZ / "src").rglob("*.py"):
        texto = archivo.read_text(encoding="utf-8").lower()
        assert [p for p in prohibidas if p in texto] == [], archivo.name


# --- N°231 -------------------------------------------------------------------------------------


def test_codigos_n231_desde_listas_oficiales():
    assert codigo_n231("sexo_biologico_v1.0.0", "2").valor == "Mujer"
    assert codigo_n231("tipo_identificador_v1.0.0", "7").valor == "Número de Historia Clínica"
    with pytest.raises(CodigoDesconocido):
        codigo_n231("sexo_biologico_v1.0.0", "4")


@pytest.mark.parametrize(("sexo", "esperado"), [("1", "no_aplica"), ("2", "sin_info"), ("3", "sin_info"), ("93", "sin_info"), ("99", "sin_info")])
def test_sexo_n231_y_aplica_si(estudio_aprobado, notas, sexo, esperado):
    est, h = estudio_aprobado
    nota = notas["NOTA-017"]  # mujer de 42 sin mención de embarazo
    texto = nota.texto.replace("Paciente mujer", "Paciente") if sexo != "2" else nota.texto
    ficha = evaluar_nota(est, h, nota.model_copy(update={"sexo_biologico": sexo, "texto": texto}))
    assert {c.criterio: c.estado for c in ficha.criterios}["embarazo"] == esperado
    assert ficha.sexo_biologico.codigo == sexo


def test_texto_contradice_sexo_codificado(estudio_aprobado, notas):
    est, h = estudio_aprobado
    nota = notas["NOTA-020"]  # mujer de 47 con test negativo, pero codificada como hombre
    ficha = evaluar_nota(est, h, nota.model_copy(update={"sexo_biologico": "1"}))
    embarazo = next(c for c in ficha.criterios if c.criterio == "embarazo")
    assert embarazo.estado == "sin_info" and embarazo.duda


# --- Oraciones y reglas -------------------------------------------------------------------------


def test_oraciones_no_cortan_decimales():
    o = dividir("HbA1c 7,6 %, LDL 8.4 mg/dL. ERC et. 4 en control. Sin insulina")
    assert [x.original for x in o] == ["HbA1c 7,6 %, LDL 8.4 mg/dL.", "ERC et. 4 en control.", "Sin insulina"]


@pytest.mark.parametrize(
    ("criterio", "frase", "estado"),
    [
        ("edad", "Paciente de 50 años", "cumple"),
        ("edad", "Paciente de 76 años", "no_cumple"),
        ("hba1c", "HbA1c 10,0 %", "cumple"),
        ("hba1c", "HbA1c 7,4 %", "no_cumple"),
        ("hba1c", "Meta de HbA1c < 7 %", "sin_info"),
        ("hba1c", "HbA1c 7,2 %. HbA1c 8,1 %", "sin_info"),
        ("renal", "VFG estimada 30 mL/min", "no_cumple"),
        ("renal", "VFG estimada 29 mL/min", "cumple"),
        ("renal", "ERC etapa 4", "cumple"),
        ("diagnostico", "Diabetes mellitus tipo 2 diagnosticada en diciembre de 2025", "sin_info"),
        ("diagnostico", "Diabetes mellitus tipo 2 diagnosticada en noviembre de 2025", "cumple"),
        ("diagnostico", "Diabetes mellitus tipo 2 de larga data", "sin_info"),
        ("diagnostico", "Diabetes mellitus tipo 1 desde 2009", "no_cumple"),
        ("insulina", "Madre usuaria de insulina", "sin_info"),
        ("insulina", "Medicamentos: metformina 850 mg cada 12 horas", "no_cumple"),
        ("otro_estudio", "Participó en un estudio que terminó en junio de 2026", "sin_info"),
        ("otro_estudio", "Participó en un ensayo que terminó en agosto de 2026", "cumple"),
        ("otro_estudio", "Se realizó un estudio del sueño", "sin_info"),
        ("otro_estudio", "Se solicita estudio de orina en noviembre de 2026", "sin_info"),
        ("otro_estudio", "Participa actualmente en el estudio ABC-82", "cumple"),
        ("edad", "DM2 hace 10 años", "sin_info"),
        ("edad", "Diabetes de 12 años de evolución", "sin_info"),
        ("edad", "Paciente de 61 años, con diabetes desde hace 10 años", "cumple"),
        ("embarazo", "Embarazos anteriores sin complicaciones", "sin_info"),
        ("insulina", "Tto: metformina 850 c/12h, s/insulina", "no_cumple"),
        ("insulina", "Se conversa sobre insulina basal por mal control", "sin_info"),
        ("hba1c", "HbA1c 8,8 % en marzo de 2026 y 7,1 % en noviembre de 2026", "sin_info"),
        ("hba1c", "HbA1c 8,1 %, colesterol LDL 104 mg/dL", "cumple"),
        ("embarazo", "Refiere atraso menstrual, aún sin test de embarazo", "sin_info"),
        ("embarazo", "Sin embarazo actual", "no_cumple"),
    ],
)
def test_reglas_casos_de_las_convenciones(estudio_aprobado, criterio, frase, estado):
    """Sin modelo, una lectura dudosa queda como sin_info (ver fusión); aquí se mira la lectura de reglas."""
    est, _ = estudio_aprobado
    lectura = leer_frase(est.criterio(criterio), frase, est.fecha_referencia)
    obtenido = lectura.estado if lectura.firme else "sin_info"
    assert obtenido == estado


# --- Registro y evaluación ----------------------------------------------------------------------


@pytest.mark.parametrize(
    ("criterio", "frase", "estado", "valor"),
    [
        ("hba1c", "HbA1c del 3 de marzo de 2026: 9,1 %.", "cumple", "9,1"),
        ("hba1c", "HbA1c del 5 de octubre: 6,9 %.", "no_cumple", "6,9"),
        ("hba1c", "HbA1c (03-10-2026): 8,8 %.", "cumple", "8,8"),
        ("hba1c", "HbA1c 21/10: 8,2 %.", "cumple", "8,2"),
        ("hba1c", "Hemoglobina glicosilada de agosto 2026: 7,7 %.", "cumple", "7,7"),
        ("renal", "VFG del 12 de septiembre de 2026: 78 mL/min.", "no_cumple", "78"),
        ("renal", "VFG en 2026: 22 mL/min.", "cumple", "22"),
        ("hba1c", "HbA1c del 9 de noviembre de 2026 pendiente.", "sin_info", None),
        ("hba1c", "HbA1c 7,9 %, tomada el 14 de octubre de 2026.", "cumple", "7,9"),
    ],
)
def test_la_fecha_del_examen_no_es_su_valor(estudio_aprobado, criterio, frase, estado, valor):
    est, _ = estudio_aprobado
    lectura = leer_frase(est.criterio(criterio), frase, est.fecha_referencia)
    assert (lectura.estado, lectura.valor) == (estado, valor)


def test_registro_de_eventos(tmp_path):
    ruta = tmp_path / "registro.jsonl"
    registrar("PAC-303", "EST-01", "visto", ruta=ruta)
    registrar("PAC-303", "EST-01", "descarta", "ya_evaluado", ruta=ruta)
    with pytest.raises(ValueError):
        registrar("PAC-303", "EST-01", "descarta", "porque sí", ruta=ruta)
    assert len(ruta.read_text(encoding="utf-8").splitlines()) == 2


def test_evaluacion_oficial(estudio_aprobado, tmp_path):
    est, h = estudio_aprobado
    informe = evaluar_conjunto(est, h, salida=tmp_path)
    asistente = informe["sistemas"]["asistente"]  # con las respuestas de Jev guardadas
    assert informe["sin_evaluar"] == []
    assert asistente["candidatos_perdidos"] == 0 and asistente["aciertos_criterio"] == 210
    s2 = informe["sistemas"]["S2_reglas"]
    assert s2["candidatos_perdidos"] == 0
    assert s2["aciertos_criterio"] == 210
    assert (tmp_path / "EST-01_oficial.md").exists()


# --- Enmascarador de nombres (fase 3) -----------------------------------------------------------


def test_nombre_al_inicio_de_oracion():
    """La heurística no ve un nombre que abre la oración; el modelo sí."""
    from tamizaje.enmascarar import tramos

    texto = "Control de diabetes. Carolina Muñoz Leiva llamó para pedir resultados."
    assert "Carolina Muñoz Leiva" in [texto[a:b] for a, b, _ in tramos(texto)]


def test_no_tapa_texto_clinico():
    from tamizaje.enmascarar import tramos

    texto = "Antecedente familiar: madre usuaria de insulina. Medicamentos: metformina, Lantus 18 UI. HbA1c 8,4 %."
    assert tramos(texto) == []


def test_barrera_no_toca_numeros_ni_hash():
    """Una probabilidad o un hash con 8 dígitos seguidos no es un teléfono."""
    from tamizaje.enmascarar import barrera_datos

    datos = {"estudio_hash": "ab12345678cd", "probabilidad": 0.912345678, "cita": "Llamar al 9 5550 1234."}
    limpio, activada = barrera_datos(datos, [])
    assert activada
    assert limpio["estudio_hash"] == "ab12345678cd" and limpio["probabilidad"] == 0.912345678
    assert limpio["cita"] == "Llamar al [TELEFONO]."


def test_acuerdo_flexible_exige_umbral(estudio_aprobado):
    """Reglas dudosas y modelo de acuerdo, pero con baja probabilidad: no descarta (R5)."""
    from tamizaje.decision import LecturaModelo
    from tamizaje.experimentos import fusion_s3 as fusionar  # S3: lo usan exp-01 y exp-02
    from tamizaje.modelos import Lectura

    est, _ = estudio_aprobado
    c = next(c for c in est.criterios if c.tipo == "exclusion" and c.verificacion.clase == "presencia")
    reglas = Lectura(estado="cumple", oracion="O03", firme=False)
    assert fusionar(c, reglas, LecturaModelo("cumple", "O03", 0.58, "estado"), est.umbrales).estado == "sin_info"
    assert fusionar(c, reglas, LecturaModelo("cumple", "O03", 0.95, "estado"), est.umbrales).estado == "cumple"


def test_modelo_confirma_sinonimo_pero_no_lectura_dudosa(estudio_aprobado):
    from tamizaje.lector_decision import interpretar
    from tamizaje.oraciones import dividir

    est, _ = estudio_aprobado
    oraciones = dividir("DM2 dg 2019. HbA1c 8,8 % en marzo de 2026 y 7,1 % en noviembre de 2026.")
    respuestas = {f"{c.id}__oracion": {"other": 1.0} for c in est.criterios}
    respuestas |= {f"{c.id}__estado": {"sin_dato": 1.0} for c in est.criterios if c.verificacion.clase in ("presencia", "abierto")}
    respuestas["diagnostico__oracion"] = {"O01": 0.99, "other": 0.01}
    respuestas["hba1c__oracion"] = {"O02": 0.99, "other": 0.01}
    lecturas = interpretar(est, oraciones, respuestas)
    assert lecturas["diagnostico"].estado == "cumple"  # sinónimo «DM2», confirmado por el modelo
    assert lecturas["hba1c"].estado == "sin_info"  # dos valores en la oración: no se confirma


def test_modelo_no_resuelve_fecha_que_cruza_el_limite(estudio_aprobado):
    """Fecha parcial que cruza el límite: el código la marca indecidible y el modelo no la resuelve (E2P-10)."""
    from tamizaje.lector_decision import interpretar
    from tamizaje.oraciones import dividir

    est, _ = estudio_aprobado
    oraciones = dividir("Diabetes tipo 2 diagnosticada en diciembre de 2025. Participó en un estudio clínico que terminó en junio de 2026.")
    respuestas = {f"{c.id}__oracion": {"other": 1.0} for c in est.criterios}
    respuestas |= {f"{c.id}__estado": {"sin_dato": 1.0} for c in est.criterios}
    respuestas["diagnostico__oracion"] = {"O01": 0.99, "other": 0.01}
    respuestas["diagnostico__estado"] = {"si": 0.99, "no": 0.0, "sin_dato": 0.01}
    respuestas["otro_estudio__oracion"] = {"O02": 0.99, "other": 0.01}
    respuestas["otro_estudio__estado"] = {"si": 0.99, "no": 0.0, "sin_dato": 0.01}
    lecturas = interpretar(est, oraciones, respuestas)
    assert lecturas["diagnostico"].estado == "sin_info" and lecturas["diagnostico"].oracion == "O01"
    assert lecturas["otro_estudio"].estado == "sin_info"


def test_solicitud_a_la_nube_sin_datos_personales():
    from tamizaje.modelo_nube import DatosPersonalesEnSolicitud, revisar_solicitud

    revisar_solicitud({"state": "O01: Paciente [NOMBRE], 41 años. O02: Llamar al [TELEFONO]."}, ["Carolina Muñoz"])
    with pytest.raises(DatosPersonalesEnSolicitud):
        revisar_solicitud({"state": "O01: Llamar al +56 9 5550 7781."})
    with pytest.raises(DatosPersonalesEnSolicitud):
        revisar_solicitud({"state": "O01: Paciente Carolina Muñoz, 41 años."}, ["Carolina Muñoz"])


def test_modelo_gana_desacuerdo_sobre_umbral(estudio_aprobado):
    """Regla dudosa y modelo en desacuerdo: si el modelo supera el umbral de su estado, gana."""
    from tamizaje.decision import LecturaModelo
    from tamizaje.experimentos import fusion_s3 as fusionar  # S3: lo usan exp-01 y exp-02
    from tamizaje.modelos import Lectura

    est, _ = estudio_aprobado
    c = next(c for c in est.criterios if c.tipo == "exclusion" and c.verificacion.clase == "presencia")
    reglas = Lectura(estado="cumple", oracion="O03", firme=False, duda=True)
    assert fusionar(c, reglas, LecturaModelo("no_cumple", "O03", 0.98, "estado"), est.umbrales).estado == "no_cumple"
    assert fusionar(c, reglas, LecturaModelo("no_cumple", "O03", 0.60, "estado"), est.umbrales).estado == "sin_info"
    assert fusionar(c, reglas, LecturaModelo("sin_info", None, 0.99, "estado"), est.umbrales).estado == "sin_info"


def test_exp02_detecta_fuga_del_enmascarador():
    from tamizaje.experimento02 import fugas

    texto = "Control de Rosa Pérez Lagos, fono +56 9 5550 1234. DM2 hace 3 años."
    assert fugas(texto, ["+56 9 5550 1234"]) == 0  # el teléfono se enmascara
    assert fugas(texto, ["Zapallar"]) == 0  # un dato que no está en la nota no cuenta
    assert fugas(texto, ["DM2"]) == 1  # un dato conocido que el enmascarador no tapa cuenta como fuga


def test_exp02_carpeta_por_estudio():
    from tamizaje import RAIZ
    from tamizaje.experimento02 import carpeta_conjunto

    assert carpeta_conjunto("EST-01", "prueba") == RAIZ / "datos_dificiles" / "prueba"
    assert carpeta_conjunto("EST-02", "prueba") == RAIZ / "estudios_ficticios" / "EST-02" / "prueba"


# --- Un ciclo más con Jev (exp-04) ---------------------------------------------------------------


class _Fijo:
    """Responde siempre lo mismo: `estados` por criterio; el resto, «no» o la primera oración."""

    nombre = "fijo"

    def __init__(self, **estados):
        self.estados = estados

    def decidir(self, estado, preguntas):
        salida = {}
        for q in preguntas:
            criterio, tipo = q.rsplit("__", 1)
            salida[q] = {"O01": 1.0} if tipo == "oracion" else {self.estados.get(criterio, ("no", 1.0))[0]: self.estados.get(criterio, ("no", 1.0))[1]}
        return salida


@pytest.mark.parametrize(
    ("respuesta", "esperado"),
    [(("no", 0.95), "no_cumple"), (("si", 0.95), "cumple"), (("si", 0.85), "sin_info"), (("sin_dato", 0.99), "sin_info")],
)
def test_sin_edad_legible_vale_la_respuesta_segura_del_modelo(estudio_aprobado, notas, respuesta, esperado):
    from tamizaje.lector_decision import LectorDecision

    est, h = estudio_aprobado
    nota = notas["NOTA-003"].model_copy(update={"sexo_biologico": "2", "texto": "Pcte de 47a en control por diabetes."})
    ficha = evaluar_nota(est, h, nota, lector_modelo=LectorDecision(_Fijo(embarazo=respuesta)))
    assert next(c for c in ficha.criterios if c.criterio == "embarazo").estado == esperado


def test_un_termino_del_estudio_no_se_oculta_como_nombre(monkeypatch):
    from tamizaje import enmascarar

    texto = "Consulta por AINE y viene con Rosa."
    monkeypatch.setattr(enmascarar, "_nombres_modelo", lambda t: ((13, 17), (30, 34)))
    assert enmascarar.enmascarar(texto, enmascarar.tramos(texto)) == "Consulta por [NOMBRE] y viene con [NOMBRE]."
    est, _ = cargar_estudio(ruta_estudio("EST-02"))
    assert enmascarar.enmascarar(texto, enmascarar.tramos(texto, est.terminos())) == "Consulta por AINE y viene con [NOMBRE]."


def test_las_preguntas_llevan_los_significados_del_estudio(estudio_aprobado):
    from tamizaje.lector_decision import preguntas

    est, _ = estudio_aprobado
    q = preguntas(est, dividir("Paciente de 50 años."))
    assert "equivale a «sí»: ERC etapa 4" in q["renal__estado"]["instructions"]
    assert "lista de medicamentos" in q["insulina__estado"]["instructions"]
    assert "lista de medicamentos" not in q["edad__estado"]["instructions"]
