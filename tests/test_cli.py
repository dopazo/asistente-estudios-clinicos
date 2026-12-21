"""El comando completo sobre una copia aprobada del estudio, sin escribir en resultados/."""

import json
import shutil
from datetime import date
from pathlib import Path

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
    monkeypatch.delenv("TYPESAFE_API_KEY", raising=False)  # las pruebas no llaman al servicio
    return tmp_path / "resultados"


CORRIDA = Path(__file__).parents[1] / "experimentos/exp-02/corridas/aclaraciones-20261219-200902/respuestas.jsonl"


def _jev_guardado(notas_ids):
    """Un lector como el de `procesar`, pero con las respuestas de Jev ya guardadas: no llama al servicio.
    Una nota sin respuesta guardada falla como fallaría Jev sin conexión."""
    from tamizaje.datos import leer_notas
    from tamizaje.enmascarar import tramos
    from tamizaje.lector_decision import LectorDecision, _estado_texto
    from tamizaje.oraciones import dividir

    guardadas = {}
    for linea in CORRIDA.open(encoding="utf-8"):
        f = json.loads(linea)
        if f["conjunto"] == "EST-01 oficial":
            guardadas[f["nota_id"]] = f["respuestas"]
    tabla = {_estado_texto(dividir(n.texto, tramos(n.texto))): guardadas.get(n.nota_id) for n in leer_notas() if n.nota_id in notas_ids}

    class Guardado:
        nombre = "typesafe/jev-1.16.0 (respuestas guardadas)"

        def decidir(self, estado, preguntas):
            if tabla.get(estado) is None:
                raise ConnectionError("sin respuesta guardada")
            return tabla[estado]

    return LectorDecision(Guardado(), "v3")


def test_procesar_sin_clave_no_evalua(entorno):
    """Sin Jev no hay respaldo con reglas: el comando se niega y no escribe fichas (21-12)."""
    r = runner.invoke(app, ["procesar", "--estudio", "EST-01", "--nota", "NOTA-028"])
    assert r.exit_code == 1
    assert "TYPESAFE_API_KEY" in r.output and "necesita a Jev" in r.output
    assert not (entorno / "fichas").exists()


def test_procesar_una_nota(entorno, monkeypatch):
    monkeypatch.setattr(tamizaje.cli, "_lector_jev", lambda: _jev_guardado({"NOTA-028"}))
    r = runner.invoke(app, ["procesar", "--estudio", "EST-01", "--nota", "NOTA-028"])
    assert r.exit_code == 0, r.output
    assert "no_candidato" in r.output and "insulina glargina" in r.output
    ficha = json.loads((entorno / "fichas" / "EST-01" / "NOTA-028.json").read_text(encoding="utf-8"))
    assert ficha["ficha"]["lector"] == "asistente" and ficha["aviso"] is None


def test_nota_que_jev_no_responde_queda_sin_evaluar(entorno, monkeypatch, tmp_path):
    """NOTA-001 no tiene respuesta guardada: falla como sin conexión. No se evalúa con reglas: va a la lista."""
    from tamizaje.datos import leer_notas

    csv_notas = tmp_path / "notas.csv"
    filas = [n for n in leer_notas() if n.nota_id in ("NOTA-001", "NOTA-003")]
    with csv_notas.open("w", encoding="utf-8", newline="") as f:
        w = __import__("csv").writer(f)
        w.writerow(["nota_id", "paciente_id", "tipo_identificador", "sexo_biologico_codigo", "medico_id", "texto"])
        w.writerows([n.nota_id, n.paciente_id, n.tipo_identificador, n.sexo_biologico, n.medico_id, n.texto] for n in filas)
    monkeypatch.setattr(tamizaje.cli, "_lector_jev", lambda: _jev_guardado({"NOTA-001", "NOTA-003"}))
    monkeypatch.setattr(tamizaje.cli, "REINTENTOS", 1)
    r = runner.invoke(app, ["procesar", "--estudio", "EST-01", "--todas", "--notas", str(csv_notas)])
    assert r.exit_code == 1
    assert [p.name for p in (entorno / "fichas" / "EST-01").glob("*.json")] == ["NOTA-003.json"]
    sin = (entorno / "notas_sin_evaluar_EST-01.csv").read_text(encoding="utf-8").splitlines()
    assert len(sin) == 2 and sin[1].startswith("NOTA-001,") and "Jev no respondió" in sin[1]
    assert (entorno / "registro.jsonl").exists()  # NOTA-003 es candidata: aviso generado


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
    from tamizaje import nucleo

    llamadas = []
    monkeypatch.setattr(nucleo, "evaluar_nota", lambda *a, **k: llamadas.append(k) or "ficha")
    assert nucleo.evaluar_asistente(None, None, None, object()) == "ficha"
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
