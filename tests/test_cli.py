"""El comando completo sobre una copia aprobada del estudio, sin escribir en resultados/."""

import csv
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
    monkeypatch.delenv("TYPESAFE_API_KEY", raising=False)  # las pruebas no llaman al servicio
    return tmp_path / "resultados"


def test_procesar_sin_clave_no_evalua(entorno):
    """Sin Jev no hay respaldo con reglas: el comando se niega y no escribe fichas."""
    r = runner.invoke(app, ["procesar", "--estudio", "EST-01", "--nota", "NOTA-028"])
    assert r.exit_code == 1
    assert "TYPESAFE_API_KEY" in r.output and "necesita a Jev" in r.output
    assert not (entorno / "fichas").exists()


def test_procesar_una_nota_con_respuestas_guardadas(entorno):
    r = runner.invoke(app, ["procesar", "--estudio", "EST-01", "--nota", "NOTA-028", "--guardadas"])
    assert r.exit_code == 0, r.output
    assert "no_candidato" in r.output and "insulina glargina" in r.output
    ficha = json.loads((entorno / "fichas" / "EST-01" / "NOTA-028.json").read_text(encoding="utf-8"))
    assert ficha["ficha"]["lector"] == "asistente" and ficha["aviso"] is None
    assert "guardadas" in ficha["ficha"]["modelo"]


def _csv_notas(ruta, cambios):
    """Notas oficiales en un CSV aparte; `cambios` agrega texto a una nota, que queda sin respuesta guardada."""
    from tamizaje.datos import leer_notas

    with ruta.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["nota_id", "paciente_id", "tipo_identificador", "sexo_biologico_codigo", "medico_id", "texto"])
        for n in leer_notas():
            if n.nota_id in cambios:
                w.writerow([n.nota_id, n.paciente_id, n.tipo_identificador, n.sexo_biologico, n.medico_id, n.texto + cambios[n.nota_id]])
    return str(ruta)


def test_nota_sin_respuesta_queda_sin_evaluar(entorno, tmp_path):
    """No se evalúa con reglas: va a la lista, y si tenía una ficha anterior, esa ficha se quita."""
    ficha = entorno / "fichas" / "EST-01" / "NOTA-001.json"
    buenas = _csv_notas(tmp_path / "a.csv", {"NOTA-001": "", "NOTA-003": ""})
    orden = ["procesar", "--estudio", "EST-01", "--todas", "--guardadas", "--notas"]
    assert runner.invoke(app, [*orden, buenas]).exit_code == 0
    assert ficha.exists()
    r = runner.invoke(app, [*orden, _csv_notas(tmp_path / "b.csv", {"NOTA-001": " Control en 3 meses.", "NOTA-003": ""})])
    assert r.exit_code == 1
    assert not ficha.exists() and ficha.with_name("NOTA-003.json").exists()
    sin = (entorno / "notas_sin_evaluar_EST-01.csv").read_text(encoding="utf-8").splitlines()
    assert len(sin) == 2 and sin[1].startswith("NOTA-001,") and "no hay respuesta guardada" in sin[1]
    assert (entorno / "registro.jsonl").exists()  # NOTA-003 es candidata: aviso generado


def test_procesar_una_nota_conserva_las_listas_de_las_demas(entorno):
    """NOTA-025 no trae HbA1c. Procesar otra nota no la borra de los datos faltantes, y repetirla no la duplica."""
    lista = entorno / "datos_faltantes_EST-01.csv"
    for nota in ("NOTA-025", "NOTA-028", "NOTA-025"):
        assert runner.invoke(app, ["procesar", "--estudio", "EST-01", "--nota", nota, "--guardadas"]).exit_code == 0
    assert [l.split(",")[0] for l in lista.read_text(encoding="utf-8").splitlines()[1:]].count("NOTA-025") == 1


def test_sin_modelo_de_nombres_no_evalua(entorno, monkeypatch):
    """Sin DeTars-PII un nombre podría salir del equipo: el comando se niega y no llega a Jev."""
    import detars_pii

    from tamizaje import enmascarar

    def falla(*a, **k):
        raise OSError("sin conexión")

    monkeypatch.setattr(detars_pii.Detector, "from_pretrained", falla)
    enmascarar.modelo_nombres.cache_clear()
    try:
        r = runner.invoke(app, ["procesar", "--estudio", "EST-01", "--nota", "NOTA-028", "--guardadas"])
        assert r.exit_code == 1 and "DeTars-PII" in r.output
        assert not (entorno / "fichas").exists()
        with pytest.raises(enmascarar.ModeloNombresNoDisponible):
            enmascarar.enmascarar("Marta refiere mareos. Consulta con Pedro, su esposo.")
    finally:
        enmascarar.modelo_nombres.cache_clear()


def test_evaluar(entorno):
    r = runner.invoke(app, ["evaluar", "--estudio", "EST-01", "--conjunto", "oficial"])
    assert r.exit_code == 0, r.output
    assert "| Resultados correctos | 30/30 |" in r.output and "210/210" in r.output
    assert (entorno / "evaluacion" / "EST-01_oficial.json").exists()


def test_registrar(entorno):
    assert runner.invoke(app, ["registrar", "PAC-303", "visto"]).exit_code == 0
    assert runner.invoke(app, ["registrar", "PAC-303", "descarta", "--motivo", "otro"]).exit_code == 0
    assert runner.invoke(app, ["registrar", "PAC-303", "descarta"]).exit_code == 1
    assert len((entorno / "registro.jsonl").read_text(encoding="utf-8").splitlines()) == 2


def test_con_modelo_decide_el_modelo_sin_reglas(monkeypatch):
    """El asistente no combina reglas y modelo: decide el modelo con umbral."""
    from tamizaje import nucleo

    llamadas = []
    monkeypatch.setattr(nucleo, "evaluar_nota", lambda *a, **k: llamadas.append(k) or "ficha")
    assert nucleo.evaluar_asistente(None, None, None, object()) == "ficha"
    assert llamadas[0]["lector_modelo"] is not None and llamadas[0].get("decidir") is None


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
