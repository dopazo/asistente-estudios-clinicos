"""Borrador desde el texto (sin llamar al modelo) y comparación de exp-03."""

from tamizaje import RAIZ
from tamizaje.estructurar import a_estudio, fecha_referencia
from tamizaje.estudio import Estudio, leer_datos, ruta_estudio
from tamizaje.experimento03 import comparar

FUENTE = RAIZ / "03_estudios_clinicos" / "criterios_EST-01.md"


def _crudo_edad(**cambios):
    c = {"id": "edad", "tipo": "inclusion", "nombre": "Edad", "corto": "edad", "texto_original": "Edad de 40 a 75 años.",
         "clase": "rango_numerico", "terminos": ["años"], "unidad": None, "minimo": 40, "maximo": 75, "incluye_limites": True,
         "numero_antes": True, "minimo_meses": None, "ventana_meses": None, "lista_de_medicamentos": False,
         "aplica_solo_mujeres": False, "edad_maxima": None, "sinonimos": [], "equivalentes_cumple": [],
         "equivalentes_no_cumple": [], "pregunta": None, "aclaraciones": [], "ejemplos": []}
    return c | cambios


def test_fecha_referencia_del_texto():
    assert str(fecha_referencia(FUENTE.read_text(encoding="utf-8"))) == "2026-12-16"


def test_borrador_queda_en_borrador_y_resuelve_edad_segun():
    emb = _crudo_edad(id="embarazo", tipo="exclusion", clase="presencia", terminos=["embarazo"], minimo=None, maximo=None,
                      texto_original="Embarazo. Si la persona es hombre o tiene más de 50 años, este criterio no aplica.",
                      aplica_solo_mujeres=True, edad_maxima=50)
    datos, pendientes = a_estudio("EST-01", FUENTE, {"cie10": [{"codigo": "E11", "terminos": ["DM2"]}], "criterios": [_crudo_edad(), emb]})
    est = Estudio.model_validate(datos)
    assert est.estado == "borrador" and not pendientes
    assert est.criterio("embarazo").aplica_si.edad_segun == "edad"
    assert est.criterio("embarazo").aplica_si.sexo_biologico == ["2"]


def test_comparar_detecta_limite_equivocado():
    manual = leer_datos(ruta_estudio("EST-01"))
    datos, _ = a_estudio("EST-01", FUENTE, {"cie10": [], "criterios": [_crudo_edad(maximo=70)]})
    r = comparar(manual, datos)
    edad = next(f for f in r["por_criterio"] if f["criterio"] == "edad")
    assert edad["fallas"] == ["maximo"] and edad["emparejado"] == "texto_original"
    assert next(f for f in r["por_criterio"] if f["criterio"] == "renal")["fallas"] == ["no_encontrado"]
