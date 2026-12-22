"""CA1–CA6 y las 210 etiquetas oficiales, con el lector que elige `fichas` (ver conftest)."""

import re

from tamizaje.aviso import contar_palabras, generar_aviso
from tamizaje.enmascarar import enmascarar
from tamizaje.nucleo import evaluar_nota

CONTACTO = re.compile(r"Datos de contacto: ([^,]+), (?:teléfono|correo) ([^\s]+(?: \d+)*)\.?$")


def test_210_etiquetas(fichas, etiquetas):
    errores = []
    for nota_id, esperado in etiquetas.items():
        ficha = fichas[nota_id]
        obtenido = {c.criterio: c.estado for c in ficha.criterios} | {"resultado": ficha.resultado}
        errores += [(nota_id, k, v, obtenido[k]) for k, v in esperado.items() if obtenido[k] != v]
    assert errores == []


def test_ca1_ningun_candidato_descartado(fichas, etiquetas):
    candidatos = [k for k, v in etiquetas.items() if v["resultado"] == "candidato"]
    assert len(candidatos) == 10
    assert [k for k in candidatos if fichas[k].resultado == "no_candidato"] == []


def test_ca2_citas_literales_en_las_60_notas(fichas, notas):
    """Literal en la nota enmascarada (R6 oculta los datos antes de procesar). Donde la oración no
    trae datos personales, la cita es además idéntica al texto original."""
    citas = [(k, c.cita) for k, f in fichas.items() for c in f.criterios if c.cita]
    assert len(citas) > 300
    assert [k for k, cita in citas if cita not in enmascarar(notas[k].texto)] == []
    assert [k for k, cita in citas if "[" not in cita and cita not in notas[k].texto] == []


def _datos_personales(texto: str) -> list[str]:
    """Verdad independiente del enmascarador: se lee de la oración de contacto de la plantilla."""
    datos = []
    for oracion in texto.split(". "):
        if m := CONTACTO.search(oracion.strip()):
            datos += [m[1], m[2].rstrip(".")]
    return datos


def test_ca3_sin_datos_personales_en_la_salida(fichas, notas, estudio_aprobado):
    est, _ = estudio_aprobado
    con_datos = {k: _datos_personales(n.texto) for k, n in notas.items() if _datos_personales(n.texto)}
    assert len(con_datos) == 10
    for k, datos in con_datos.items():
        salida = fichas[k].model_dump_json() + (generar_aviso(est, fichas[k]) or "")
        for dato in datos:
            assert dato not in salida, (k, dato)
            # tampoco por partes: nombre o apellido sueltos, o los dígitos del teléfono
            for parte in re.split(r"[\s@.]+", dato):
                if len(parte) > 3 and not parte.isdigit():
                    assert parte not in salida, (k, parte)


def test_ca3_rut_inventados(estudio_aprobado, notas):
    est, h = estudio_aprobado
    base = notas["NOTA-003"]
    for rut in ["12.345.678-5", "9.876.543-K", "15432876-1"]:  # dígito verificador inválido a propósito
        texto = base.texto.replace("Paciente hombre de 50 años.", f"Paciente hombre de 50 años, RUT {rut}.")
        ficha = evaluar_nota(est, h, base.model_copy(update={"texto": texto}))
        assert rut not in ficha.model_dump_json()
        edad = next(c for c in ficha.criterios if c.criterio == "edad")
        assert edad.estado == "cumple"
        assert edad.cita == "Paciente hombre de 50 años, RUT [RUT]."  # la evidencia sigue, sin el RUT
        assert edad.cita in enmascarar(texto)  # CA2 contra la nota enmascarada


def test_ca4_nota_025(fichas):
    f = fichas["NOTA-025"]
    assert {c.criterio: c.estado for c in f.criterios}["hba1c"] == "sin_info"
    assert f.resultado == "revisar"


def test_ca5_nota_028(fichas):
    f = fichas["NOTA-028"]
    insulina = next(c for c in f.criterios if c.criterio == "insulina")
    assert insulina.estado == "cumple"
    assert insulina.cita and "insulina" in insulina.cita
    assert f.resultado == "no_candidato"


def test_ca6_avisos(fichas, estudio_aprobado, notas):
    est, _ = estudio_aprobado
    avisos = {k: a for k, f in fichas.items() if (a := generar_aviso(est, f))}
    assert len(avisos) >= 20
    for k, aviso in avisos.items():
        assert contar_palabras(aviso) <= 60, (k, aviso)
        assert notas[k].paciente_id in aviso
        assert re.findall(r"PAC-\d{3}", aviso) == [notas[k].paciente_id]
        for dato in _datos_personales(notas[k].texto):
            assert dato not in aviso
    assert all(generar_aviso(est, f) is None for f in fichas.values() if f.resultado == "no_candidato")
