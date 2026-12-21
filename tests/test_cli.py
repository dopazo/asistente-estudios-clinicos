"""El comando completo sobre una copia aprobada del estudio, sin escribir en resultados/."""

import json
import shutil
from datetime import date

import pytest
from typer.testing import CliRunner

import tamizaje.aviso
import tamizaje.cli
import tamizaje.estudio
from tamizaje.cli import app
from tamizaje.estudio import aprobar, ruta_estudio

runner = CliRunner()


@pytest.fixture
def entorno(tmp_path, monkeypatch):
    estudios = tmp_path / "estudios"
    estudios.mkdir()
    (estudios / "EST-01").mkdir()
    shutil.copy(ruta_estudio("EST-01"), estudios / "EST-01" / "estudio.yaml")
    aprobar(estudios / "EST-01" / "estudio.yaml", "pruebas", date(2026, 12, 17))
    monkeypatch.setattr(tamizaje.estudio, "CARPETA_ESTUDIOS", estudios)
    monkeypatch.setattr(tamizaje.cli, "SALIDA", tmp_path / "resultados")
    monkeypatch.setattr(tamizaje.aviso, "REGISTRO", tmp_path / "resultados" / "registro.jsonl")
    monkeypatch.delenv("TYPESAFE_API_KEY", raising=False)  # las pruebas no llaman al servicio: sin clave, respaldo
    return tmp_path / "resultados"


def test_procesar_una_nota(entorno):
    r = runner.invoke(app, ["procesar", "--estudio", "EST-01", "--nota", "NOTA-028", "--solo-reglas"])
    assert r.exit_code == 0, r.output
    assert "no_candidato" in r.output and "insulina glargina" in r.output
    ficha = json.loads((entorno / "fichas" / "EST-01" / "NOTA-028.json").read_text(encoding="utf-8"))
    assert ficha["ficha"]["lector"] == "reglas" and ficha["aviso"] is None


def test_procesar_todas_y_respaldo(entorno):
    r = runner.invoke(app, ["procesar", "--estudio", "EST-01", "--todas"])
    assert r.exit_code == 0, r.output
    fichas = list((entorno / "fichas" / "EST-01").glob("*.json"))
    assert len(fichas) == 60
    assert json.loads(fichas[0].read_text(encoding="utf-8"))["ficha"]["lector"] == "reglas_respaldo"
    assert (entorno / "datos_faltantes_EST-01.csv").exists()
    assert (entorno / "registro.jsonl").exists()


def test_evaluar(entorno):
    r = runner.invoke(app, ["evaluar", "--estudio", "EST-01", "--conjunto", "oficial"])
    assert r.exit_code == 0, r.output
    assert "210/210" in r.output
    assert (entorno / "evaluacion" / "EST-01_oficial.json").exists()


def test_registrar(entorno):
    assert runner.invoke(app, ["registrar", "PAC-303", "visto"]).exit_code == 0
    assert runner.invoke(app, ["registrar", "PAC-303", "descarta", "--motivo", "otro"]).exit_code == 0
    assert runner.invoke(app, ["registrar", "PAC-303", "descarta"]).exit_code == 1
    assert len((entorno / "registro.jsonl").read_text(encoding="utf-8").splitlines()) == 2


def test_con_modelo_decide_el_modelo_sin_reglas(monkeypatch):
    """Desde el 19-12 (exp-02) el asistente no combina reglas y modelo: decide el modelo con umbral."""
    from tamizaje import cli, nucleo

    llamadas = []
    monkeypatch.setattr(nucleo, "evaluar_nota", lambda *a, **k: llamadas.append(k) or "ficha")
    assert cli._evaluar_con_respaldo(None, None, None, object(), False) == "ficha"
    assert llamadas[0]["usar_reglas"] is False and llamadas[0]["lector_modelo"] is not None


def test_main_carga_env_sin_pisar_el_entorno(tmp_path, monkeypatch):
    """El comando `tamizaje` carga .env de la raíz; lo que ya está en el entorno manda. `app` no carga nada."""
    import os

    from tamizaje import cli

    (tmp_path / ".env").write_text("TAMIZAJE_PRUEBA_A=del_archivo\nTAMIZAJE_PRUEBA_B=del_archivo\n", encoding="utf-8")
    monkeypatch.setattr(cli, "RAIZ", tmp_path)
    monkeypatch.delenv("TAMIZAJE_PRUEBA_A", raising=False)
    monkeypatch.setenv("TAMIZAJE_PRUEBA_B", "del_entorno")
    vistos = {}
    monkeypatch.setattr(cli, "app", lambda: vistos.update(a=os.environ.get("TAMIZAJE_PRUEBA_A"), b=os.environ["TAMIZAJE_PRUEBA_B"]))
    cli.main()
    monkeypatch.delenv("TAMIZAJE_PRUEBA_A", raising=False)
    assert vistos == {"a": "del_archivo", "b": "del_entorno"}
