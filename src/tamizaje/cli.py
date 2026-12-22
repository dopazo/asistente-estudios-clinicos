"""Comando `tamizaje`. Solo traduce opciones a llamadas del núcleo: no contiene lógica."""

import csv
import json
from pathlib import Path
from datetime import date
from typing import Annotated

import typer

from tamizaje import RAIZ
from tamizaje.aviso import MOTIVOS_DESCARTE, generar_aviso, registrar
from tamizaje.datos import leer_notas
from tamizaje.estudio import EstudioNoAprobado, aprobar, cargar_estudio, leer_datos, ruta_criterios, ruta_estudio, validar
from tamizaje.enmascarar import ModeloNombresNoDisponible, modelo_nombres
from tamizaje.evaluar import evaluar_conjunto, tabla_markdown
from tamizaje.nucleo import evaluar_asistente

app = typer.Typer(no_args_is_help=True, help="Asistente de tamizaje para estudios clínicos.")
estudio_app = typer.Typer(no_args_is_help=True, help="Validar y aprobar archivos de estudio.")
app.add_typer(estudio_app, name="estudio")

SALIDA = RAIZ / "resultados"
NOTAS = RAIZ / "notas" / "notas_clinicas.csv"
MOSTRAR = {"cumple": "cumple", "no_cumple": "no cumple", "sin_info": "sin información", "no_aplica": "no aplica"}


def _cargar(estudio_id: str):
    try:
        return cargar_estudio(ruta_estudio(estudio_id))
    except EstudioNoAprobado as e:
        typer.secho(f"No se puede usar el estudio: {e}", fg="red", err=True)
        raise typer.Exit(1)


@app.command()
def procesar(
    estudio: Annotated[str, typer.Option(help="Id del estudio, por ejemplo EST-01")],
    nota: Annotated[str | None, typer.Option(help="Id de una nota")] = None,
    todas: Annotated[bool, typer.Option(help="Procesa todas las notas")] = False,
    notas_csv: Annotated[Path, typer.Option("--notas", help="CSV con las notas a evaluar")] = NOTAS,
    guardadas: Annotated[bool, typer.Option("--guardadas", help="Usa las respuestas de Jev ya guardadas, sin clave ni costo. Solo para las notas incluidas en el repositorio")] = False,
):
    """Evalúa notas con Jev y guarda fichas, avisos, datos faltantes y notas sin evaluar en resultados/."""
    est, h = _cargar(estudio)
    lector = _lector_jev(guardadas)
    _exigir_modelo_nombres()
    notas = leer_notas(notas_csv)
    if nota:
        notas = [n for n in notas if n.nota_id == nota]
        if not notas:
            typer.secho(f"No existe la nota {nota}", fg="red", err=True)
            raise typer.Exit(1)
    elif not todas:
        typer.secho("Indique --nota o --todas", fg="red", err=True)
        raise typer.Exit(1)

    carpeta = SALIDA / "fichas" / est.id
    carpeta.mkdir(parents=True, exist_ok=True)
    faltantes, sin_evaluar = [], []
    for n in notas:
        try:
            ficha = evaluar_asistente(est, h, n, lector, REINTENTOS)
        except Exception as e:  # noqa: BLE001  # la nota queda sin evaluar: la revisa una persona
            motivo = _motivo(e)
            sin_evaluar.append({"nota_id": n.nota_id, "paciente_id": n.paciente_id, "motivo": motivo})
            (carpeta / f"{n.nota_id}.json").unlink(missing_ok=True)  # una ficha anterior ya no vale
            typer.secho(f"{n.nota_id}: sin evaluar ({motivo}). Queda para revisión manual.", fg="yellow", err=True)
            continue
        aviso = generar_aviso(est, ficha)
        (carpeta / f"{n.nota_id}.json").write_text(
            json.dumps({"ficha": ficha.model_dump(), "aviso": aviso}, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        if aviso:
            registrar(ficha.paciente_id, est.id, "generado")
        faltantes += [{"nota_id": n.nota_id, "paciente_id": n.paciente_id, "criterio": c} for c in ficha.datos_faltantes]
        if len(notas) == 1:
            _mostrar(est, ficha, aviso)
    procesadas = {n.nota_id for n in notas}
    _actualizar_lista(SALIDA / f"datos_faltantes_{est.id}.csv", "criterio", faltantes, procesadas)
    _actualizar_lista(SALIDA / f"notas_sin_evaluar_{est.id}.csv", "motivo", sin_evaluar, procesadas)
    if len(notas) > 1:
        typer.echo(f"{len(notas) - len(sin_evaluar)} fichas en {carpeta}")
    if sin_evaluar:
        typer.secho(f"{len(sin_evaluar)} notas sin evaluar: resultados/notas_sin_evaluar_{est.id}.csv", fg="yellow", err=True)
        raise typer.Exit(1)


REINTENTOS = 2  # fallas de red o del servicio en una nota


def _actualizar_lista(ruta: Path, campo: str, nuevas: list[dict], procesadas: set[str]) -> None:
    """Reemplaza las filas de las notas recién procesadas y conserva las de las demás, igual que las fichas."""
    previas = []
    if ruta.exists():
        with ruta.open(encoding="utf-8", newline="") as f:
            previas = [r for r in csv.DictReader(f) if r["nota_id"] not in procesadas]
    with ruta.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["nota_id", "paciente_id", campo])
        w.writeheader()
        w.writerows(sorted(previas + nuevas, key=lambda r: r["nota_id"]))


def _exigir_modelo_nombres():
    """Sin el modelo que oculta los nombres no se evalúa: un nombre podría salir del equipo (R6)."""
    try:
        modelo_nombres()
    except ModeloNombresNoDisponible as e:
        typer.secho(f"No se puede evaluar: {e}. Sin él, un nombre podría salir del equipo.", fg="red", err=True)
        raise typer.Exit(1)


def _lector_jev(guardadas: bool = False):
    """Jev (Typesafe), el modelo de decisión del asistente. Sin clave no se evalúa: las reglas solas no alcanzan
    (en las notas difíciles pierden candidatos y no detectan ninguno)."""
    from tamizaje.lector_decision import LectorDecision
    from tamizaje.modelo_nube import Jev, JevGuardado

    if guardadas:
        return LectorDecision(JevGuardado())
    try:
        return LectorDecision(Jev())
    except RuntimeError as e:
        typer.secho(f"No se puede evaluar: {e}. El asistente necesita a Jev; con --guardadas puede probarlo con las notas del repositorio.", fg="red", err=True)
        raise typer.Exit(1)


def _motivo(e: Exception) -> str:
    from tamizaje.modelo_nube import DatosPersonalesEnSolicitud, SinRespuestaGuardada

    if isinstance(e, DatosPersonalesEnSolicitud):
        return "la última barrera bloqueó el envío: la solicitud traía un posible dato personal"
    if isinstance(e, SinRespuestaGuardada):
        return str(e)
    return f"Jev no respondió ({type(e).__name__})"


def _mostrar(est, ficha, aviso):
    nombres = {c.id: c.nombre for c in est.criterios}
    typer.echo(f"{ficha.nota_id} · {ficha.paciente_id} · sexo {ficha.sexo_biologico} · CIE-10 {ficha.cie10 or '—'}")
    typer.secho(f"Resultado: {ficha.resultado}", bold=True)
    for c in ficha.criterios:
        extra = " (dudoso)" if c.duda else ""
        prob = f" p={c.probabilidad:.2f}" if c.probabilidad is not None else ""
        typer.echo(f"  {nombres[c.criterio]}: {MOSTRAR[c.estado]}{extra} [{c.origen}{prob}]")
        if c.cita:
            typer.echo(f"      «{c.cita}»")
    if aviso:
        typer.echo(f"\nAviso: {aviso}")


@app.command()
def evaluar(
    estudio: Annotated[str, typer.Option(help="Id del estudio")],
    conjunto: Annotated[str, typer.Option(help="oficial, ajuste o prueba")] = "oficial",
):
    """Compara el asistente (con las respuestas de Jev guardadas), S1 (palabras clave) y S2 (reglas) con las notas etiquetadas."""
    from tamizaje.datos import carpeta_conjunto

    if conjunto not in ("oficial", "ajuste", "prueba") or (conjunto == "oficial" and estudio != "EST-01") or (
        conjunto != "oficial" and not carpeta_conjunto(estudio, conjunto).exists()
    ):
        typer.secho(f"No hay notas etiquetadas «{conjunto}» para {estudio}. EST-01 tiene oficial, ajuste y prueba; EST-02, prueba.", fg="red", err=True)
        raise typer.Exit(1)
    est, h = _cargar(estudio)
    _exigir_modelo_nombres()
    typer.echo(tabla_markdown(evaluar_conjunto(est, h, conjunto, salida=SALIDA / "evaluacion")))


@estudio_app.command("validar")
def estudio_validar(estudio: str):
    """Revisa esquema, textos literales, fuente y ejemplos del archivo."""
    errores = validar(ruta_estudio(estudio))
    for e in errores:
        typer.secho(e, fg="red")
    if errores:
        raise typer.Exit(1)
    typer.secho(f"{estudio}: válido", fg="green")


@estudio_app.command("aprobar")
def estudio_aprobar(
    estudio: str,
    rol: Annotated[str, typer.Option(help="Quién aprueba")] = "equipo científico",
):
    """Aprueba el archivo con su hash actual. Lo ejecuta la persona responsable."""
    try:
        h = aprobar(ruta_estudio(estudio), rol, date.today())
    except EstudioNoAprobado as e:
        typer.secho(str(e), fg="red", err=True)
        raise typer.Exit(1)
    typer.secho(f"{estudio} aprobado. sha256 {h}", fg="green")


@estudio_app.command("estructurar")
def estudio_estructurar(
    estudio: str,
    modelo: Annotated[str, typer.Option(help="openai/<modelo> (necesita OPENAI_API_KEY) o un modelo de Ollama, como medgemma2:e4b")] = "openai/gpt-6-luna",
    salida: Annotated[Path | None, typer.Option(help="Dónde dejar el borrador; por defecto estudios/<id>/estudio.yaml")] = None,
):
    """Lee estudios/<id>/criterios.md y propone el archivo del estudio, en borrador. Lo revisa y aprueba una persona."""
    from tamizaje.estructurar import estructurar

    texto, destino = ruta_criterios(estudio), (salida.resolve() if salida else ruta_estudio(estudio))
    if not texto.exists():
        typer.secho(f"Falta el texto de criterios: {texto.relative_to(RAIZ)}", fg="red", err=True)
        raise typer.Exit(1)
    if destino.exists() and leer_datos(destino).get("estado") == "aprobado":
        typer.secho(f"{destino} ya está aprobado: no se reemplaza. Use --salida para otro archivo.", fg="red", err=True)
        raise typer.Exit(1)
    ruta, _ = estructurar(estudio, texto, modelo, ruta=destino)
    pendientes = leer_datos(ruta).get("pendientes") or []
    typer.echo(f"Borrador en {ruta} con {len(pendientes)} pendientes:")
    for p in pendientes:
        typer.secho(f"- {p}", fg="yellow")


@app.command("registrar")
def registrar_evento(
    paciente: str,
    evento: Annotated[str, typer.Argument(help="visto, acepta_evaluar o descarta")],
    estudio: Annotated[str, typer.Option(help="Id del estudio")] = "EST-01",
    motivo: Annotated[str | None, typer.Option(help=f"Solo para descarta: {', '.join(MOTIVOS_DESCARTE)}")] = None,
):
    """Registra lo que hizo el médico con un aviso."""
    if evento not in ("visto", "acepta_evaluar", "descarta"):
        typer.secho("Evento inválido", fg="red", err=True)
        raise typer.Exit(1)
    try:
        fila = registrar(paciente, estudio, evento, motivo)  # type: ignore[arg-type]
    except ValueError as e:
        typer.secho(str(e), fg="red", err=True)
        raise typer.Exit(1)
    typer.echo(json.dumps(fila, ensure_ascii=False))


@app.command()
def experimento(
    nombre: Annotated[str, typer.Argument(help="exp-01, exp-02 o exp-03")],
    modelo: Annotated[str, typer.Option(help="exp-01: glide-0.8b, d1-2b, medgemma2-4b (Ollama) o jev. exp-02 usa siempre jev. exp-03: MedGemma 2 por defecto, u openai/<modelo>")] = "jev",
    estudio: Annotated[str, typer.Option(help="Id del estudio")] = "EST-01",
    razonamiento: Annotated[str, typer.Option(help="Solo exp-03 con openai/: none (por defecto, con temperatura 0), low, medium o high")] = "none",
    dispositivo: Annotated[str | None, typer.Option(help="cuda o cpu; por defecto, cuda si hay")] = None,
    prompt: Annotated[str | None, typer.Option(help="Versión de las preguntas: v1, v2 o v3 (exp-01, por defecto v3); del prompt de estructurar: v1 o v2 (exp-03, por defecto v2)")] = None,
    conjunto: Annotated[str, typer.Option(help="Solo exp-02: ajuste (probar el corredor) o prueba (una vez, congelado). EST-01 lee datos_dificiles/; otros estudios, estudios_ficticios/<id>/")] = "prueba",
):
    """Corre un experimento y guarda la corrida en experimentos/<nombre>/corridas/."""
    if nombre not in ("exp-01", "exp-02", "exp-03"):
        typer.secho("Existen exp-01, exp-02 y exp-03.", fg="red", err=True)
        raise typer.Exit(1)
    if nombre == "exp-03":  # borrador desde el texto de EST-01 y EST-02: MedGemma 2 en Ollama u openai/<modelo>
        from tamizaje.experimento03 import correr_exp03, resumen as resumen03

        textos = {e: ruta_criterios(e).relative_to(RAIZ).as_posix() for e in ("EST-01", "EST-02")}
        typer.echo(resumen03(correr_exp03(textos, "medgemma2:e4b" if modelo == "jev" else modelo, prompt or "v2", razonamiento)))
        return
    from tamizaje.experimentos import correr_exp01, resumen
    from tamizaje.lector_decision import LectorDecision
    est, h = _cargar(estudio)
    if nombre == "exp-02":  # el asistente, como en `procesar`
        from tamizaje.experimento02 import correr_exp02, resumen as resumen02, revisar_privacidad

        previa = revisar_privacidad(conjunto, est.id)
        typer.echo(f"Privacidad previa: {previa['datos']} datos en {previa['notas']} notas; con fuga: {previa['notas_con_fuga'] or 'ninguna'}")
        lector = _lector_jev()
        try:
            typer.echo(resumen02(correr_exp02(est, h, lector, conjunto)))
        except RuntimeError as e:
            typer.secho(str(e), fg="red", err=True)
            raise typer.Exit(1)
        return
    if modelo == "jev":
        from tamizaje.modelo_nube import Jev

        backend = Jev()
    else:
        from tamizaje.modelo_local import cargar

        backend = cargar(modelo, dispositivo)
    from tamizaje.experimentos import PREGUNTAS

    prompt = prompt or "v3"
    lector = LectorDecision(backend, PREGUNTAS[prompt], prompt)
    nombre_corrida = modelo if prompt == "v1" else f"{modelo}-{prompt}"
    typer.echo(resumen(correr_exp01(est, h, lector, nombre_corrida)))


def main():
    """Entrada del comando `tamizaje`. Carga las claves de `.env` en la raíz del proyecto; las variables que ya
    existen en el entorno tienen prioridad. Va aquí y no en `app`, para que las pruebas, que invocan `app`
    directamente, nunca carguen claves ni llamen a un servicio pagado."""
    from dotenv import load_dotenv

    load_dotenv(RAIZ / ".env")
    app()
