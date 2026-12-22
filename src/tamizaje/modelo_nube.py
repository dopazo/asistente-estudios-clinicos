"""Jev, el modelo de decisión del asistente, en la nube (por HTTP, sin SDK) o con sus respuestas ya guardadas.

Antes de cada solicitud se revisa que no lleve datos personales (R6): solo viaja texto enmascarado.
La clave se lee de una variable de entorno; nunca se escribe en archivos ni en registros.
"""

import hashlib
import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path

from tamizaje import RAIZ
from tamizaje.enmascarar import REGEX

GUARDADAS = RAIZ / "notas" / "respuestas_jev.jsonl"


class DatosPersonalesEnSolicitud(Exception):
    pass


class SinRespuestaGuardada(Exception):
    pass


def revisar_solicitud(cuerpo: dict, datos_de_la_nota: list[str] | None = None) -> None:
    """Última barrera antes de salir del equipo: ningún correo, teléfono, RUT ni dato conocido de la nota."""
    texto = json.dumps(cuerpo, ensure_ascii=False)
    for patron, marca in REGEX:
        if patron.search(texto):
            raise DatosPersonalesEnSolicitud(f"la solicitud contiene un dato tipo {marca}")
    for dato in datos_de_la_nota or []:
        if dato in texto:
            raise DatosPersonalesEnSolicitud("la solicitud contiene un dato personal de la nota")


class Jev:
    """Jev de Typesafe: `POST /v1/systemone`, mismo formato de preguntas que los modelos locales."""

    URL = "https://api.typesafe.ai/v1/systemone"

    def __init__(self, modelo: str = "jev-1.16.0"):
        self.clave = os.environ.get("TYPESAFE_API_KEY")
        if not self.clave:
            raise RuntimeError("falta TYPESAFE_API_KEY: póngala en el archivo .env de la raíz")
        self.nombre = f"typesafe/{modelo}"
        self.modelo = modelo
        self.dispositivo = "nube"
        self.uso: dict = {}
        self.tokens_entrada = 0
        self.datos_de_la_nota: list[str] = []  # los fija el lector antes de cada nota

    def decidir(self, estado: str, preguntas: dict) -> dict[str, dict[str, float]]:
        cuerpo = {"model": self.modelo, "state": estado, "questions": preguntas}
        revisar_solicitud(cuerpo, self.datos_de_la_nota)
        datos = json.dumps(cuerpo, ensure_ascii=False).encode("utf-8")
        for intento in range(5):
            req = urllib.request.Request(
                self.URL, data=datos, method="POST",
                headers={"Authorization": f"Bearer {self.clave}", "Content-Type": "application/json"},
            )
            try:
                with urllib.request.urlopen(req, timeout=60) as r:  # más de 60 s: falla y la nota queda sin evaluar
                    salida = json.loads(r.read().decode("utf-8"))
                break
            except urllib.error.HTTPError as e:
                if e.code in (429, 529) and intento < 4:
                    time.sleep(float(e.headers.get("retry-after") or 2 ** intento))
                    continue
                raise RuntimeError(f"Typesafe respondió {e.code}: {e.read().decode('utf-8', 'replace')[:300]}") from None
        self.uso = salida.get("usage", {})
        self.tokens_entrada += self.uso.get("input_tokens", 0)
        return {k: dict(v["probabilities"]) for k, v in salida["answers"].items()}


def clave_solicitud(estado: str, preguntas: dict) -> str:
    """Identifica una solicitud exacta: si cambia la nota o el estudio, la respuesta guardada deja de servir."""
    return hashlib.sha256(json.dumps([estado, preguntas], ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()


class JevGuardado:
    """Respuestas reales de Jev, guardadas con `scripts/guardar_respuestas.py`: permite probar sin clave ni costo.
    Solo sirve para esas notas con esos estudios; cualquier otra solicitud falla y la nota queda sin evaluar."""

    nombre = "typesafe/jev-1.16.0 (respuestas guardadas)"

    def __init__(self, ruta: Path = GUARDADAS):
        with ruta.open(encoding="utf-8") as f:
            self.respuestas = {r["clave"]: r["respuestas"] for r in map(json.loads, f)}
        self.datos_de_la_nota: list[str] = []

    def decidir(self, estado: str, preguntas: dict) -> dict[str, dict[str, float]]:
        revisar_solicitud({"state": estado, "questions": preguntas}, self.datos_de_la_nota)  # la misma barrera que con Jev
        clave = clave_solicitud(estado, preguntas)
        if clave not in self.respuestas:
            raise SinRespuestaGuardada("no hay respuesta guardada para esta nota con este estudio")
        return self.respuestas[clave]
