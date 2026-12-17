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
    from tamizaje.nucleo import evaluar_nota

    est, h = estudio_aprobado
    return {k: evaluar_nota(est, h, n) for k, n in notas.items()}
