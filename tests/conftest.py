import os
import shutil
from datetime import date

import pytest

from tamizaje.datos import leer_etiquetas, leer_notas
from tamizaje.estudio import aprobar, cargar_estudio, ruta_estudio


@pytest.fixture(scope="session")
def estudio_aprobado(tmp_path_factory):
    """Copia aprobada de EST-01 para las pruebas. El archivo real lo aprueba una persona."""
    copia = tmp_path_factory.mktemp("estudios") / "EST-01.yaml"
    shutil.copy(ruta_estudio("EST-01"), copia)
    aprobar(copia, "pruebas automáticas", date(2026, 12, 17))
    return cargar_estudio(copia)


@pytest.fixture(scope="session")
def notas():
    return {n.nota_id: n for n in leer_notas()}


@pytest.fixture(scope="session")
def etiquetas():
    return leer_etiquetas()


@pytest.fixture(scope="session")
def fichas(estudio_aprobado, notas):
    """Por defecto, solo reglas (sin red ni costo). Con TAMIZAJE_CON_JEV=1, el asistente tal como corre:
    decide Jev con los umbrales del estudio. Así se comprueba que CA1–CA6 pasan también con el modelo:

        TAMIZAJE_CON_JEV=1 uv run --env-file .env pytest tests/test_aceptacion.py

    Las pruebas no cargan .env por su cuenta: la clave se pasa a mano, para no gastar sin querer.
    """
    from tamizaje.nucleo import evaluar_nota

    est, h = estudio_aprobado
    if os.environ.get("TAMIZAJE_CON_JEV") == "1":
        from tamizaje.lector_decision import LectorDecision
        from tamizaje.modelo_nube import Jev

        lector = LectorDecision(Jev(), "v3")
        return {k: evaluar_nota(est, h, n, lector_modelo=lector, usar_reglas=False) for k, n in notas.items()}
    return {k: evaluar_nota(est, h, n) for k, n in notas.items()}
