"""Del texto de criterios al archivo del estudio: un modelo generativo propone un borrador (sección 3 de la spec).

El comando usa por defecto GPT-6 Luna con el prompt v2, el mejor en exp-03 (clave `OPENAI_API_KEY`): el texto de
criterios no trae datos de pacientes, así que puede salir del equipo. La alternativa local es MedGemma 2 4B servido
por Ollama (`--modelo medgemma2:e4b`). El modelo llena un esquema plano (más fácil para un modelo
pequeño) y el código lo pasa al esquema del estudio. Los datos que el código conoce (id, fuente y su hash,
fecha de referencia, umbrales) no se le piden al modelo.

El borrador nunca sale aprobado: queda en `estudios/<id>/estudio.yaml`, con `estado: borrador` y, en `pendientes`,
todo lo que no pasa la validación. El motor no lo usa hasta que una persona lo revisa y lo aprueba.

El ejemplo del prompt es un criterio inventado que no está en EST-01 ni en EST-02, para no darle la respuesta.
"""

import json
import re
import urllib.request
from datetime import date
from pathlib import Path

import yaml

from tamizaje import RAIZ
from tamizaje.estudio import Estudio, ruta_estudio, sha256_archivo, validar

URL = "http://127.0.0.1:11434/api/chat"
MODELO = "medgemma2:e4b"
UMBRALES = {"general": 0.80, "descarta": 0.90}

_texto = {"type": "string"}
_lista = {"type": "array", "items": {"type": "string"}}
_num = {"type": ["number", "null"]}
_ent = {"type": ["integer", "null"]}
ESQUEMA = {
    "type": "object",
    "properties": {
        "cie10": {"type": "array", "items": {"type": "object", "properties": {"codigo": _texto, "terminos": _lista}, "required": ["codigo", "terminos"]}},
        "criterios": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "id": _texto,
                    "tipo": {"type": "string", "enum": ["inclusion", "exclusion"]},
                    "nombre": _texto,
                    "corto": _texto,
                    "texto_original": _texto,
                    "clase": {"type": "string", "enum": ["rango_numerico", "antiguedad", "presencia", "abierto"]},
                    "terminos": _lista,
                    "unidad": {"type": ["string", "null"]},
                    "minimo": _num,
                    "maximo": _num,
                    "incluye_limites": {"type": "boolean"},
                    "numero_antes": {"type": "boolean"},
                    "minimo_meses": _ent,
                    "ventana_meses": _ent,
                    "lista_de_medicamentos": {"type": "boolean"},
                    "aplica_solo_mujeres": {"type": "boolean"},
                    "edad_maxima": _ent,
                    "sinonimos": _lista,
                    "equivalentes_cumple": _lista,
                    "equivalentes_no_cumple": _lista,
                    "pregunta": {"type": ["string", "null"]},
                    "aclaraciones": _lista,
                    "ejemplos": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {"frase": _texto, "estado": {"type": "string", "enum": ["cumple", "no_cumple", "sin_info"]}},
                            "required": ["frase", "estado"],
                        },
                    },
                },
                "required": ["id", "tipo", "nombre", "corto", "texto_original", "clase", "terminos"],
            },
        },
    },
    "required": ["cie10", "criterios"],
}

SISTEMA = """Conviertes los criterios de un estudio clínico, escritos en texto libre, en datos estructurados (JSON).
Un criterio por cada punto de las listas de inclusión y exclusión. Campos:
- id: nombre corto en minúsculas con guion bajo.
- tipo: inclusion o exclusion.
- nombre: cómo se nombra ante el médico; en las exclusiones termina en «(excluye)». corto: dos o tres palabras.
- texto_original: el punto copiado LITERAL del texto, sin el número de la lista.
- clase: rango_numerico (un valor con límites: edad, un examen), antiguedad (un diagnóstico con un mínimo de
  tiempo), presencia (algo que se da o no: un medicamento, una condición) o abierto (requiere juicio clínico y no
  se puede leer con reglas).
- terminos: palabras con que aparece en una nota. sinonimos: abreviaturas o nombres alternativos.
- rango_numerico: unidad, minimo, maximo (null si no hay), incluye_limites (true si «entre A y B» o «de A a B»;
  false si «menor de» o «mayor de»). numero_antes: true si el número va antes del término («58 años»).
- antiguedad: minimo_meses (1 año = 12). presencia: ventana_meses si hay un plazo («en los últimos 6 meses»);
  lista_de_medicamentos: true si se trata de un medicamento.
- aplica_solo_mujeres y edad_maxima: si el texto dice que el criterio no aplica a hombres o sobre cierta edad.
- equivalentes_cumple / equivalentes_no_cumple: frases que, sin el valor, ya deciden el criterio.
- pregunta: la pregunta que respondería el médico (presencia y abierto). aclaraciones: precisiones del texto.
- ejemplos: frases de la sección de ejemplos del texto y su estado (en exclusiones, cumple = la exclusión se da).
- cie10: códigos CIE-10 que mencione el texto, con sus nombres.
No inventes criterios, plazos ni límites que el texto no diga."""

# v2 (post hoc, después de exp-03 v1): explica cómo usa el motor cada campo, sin nombrar los criterios de EST-01 ni
# EST-02 salvo la edad, que está en casi todo estudio. Los errores de v1 venían de no saber eso: términos que no
# son los de la nota, equivalentes con verbos que también aparecen negados y campos de otra clase.
SISTEMA_V2 = SISTEMA + """

Cómo usa el motor cada campo (síguelo, porque un error aquí descarta o deja sin revisar a pacientes reales):
- Las reglas buscan los términos tal como aparecen en la nota. En un rango numérico, el término es la palabra que
  va pegada al número: para la edad es «años» (no «edad»), con numero_antes = true porque se escribe «58 años»;
  para un examen es su sigla o nombre («LDL 130 mg/dL»), con numero_antes = false.
- Los equivalentes se buscan literales y SIN mirar si hay una negación delante. Solo pon nombres que deciden por sí
  solos y que nadie escribe negados, como una etapa o un diagnóstico («ERC etapa 4»). Nunca frases con verbo
  («usa X», «está en X», «con X»): aparecen dentro de «no usa X» y «no está en X». Ante la duda, deja la lista vacía.
- Llena solo los campos de la clase del criterio y deja null los demás: minimo_meses es solo de antiguedad;
  ventana_meses es solo de presencia («en los últimos 6 meses» es ventana_meses: 6, no minimo_meses).
- Es abierto todo criterio que depende del juicio del médico (pronóstico, expectativa de vida, gravedad,
  fragilidad), aunque nombre un plazo o un número: las reglas no pueden leerlo y lo decide el modelo de decisión.
- Las precisiones del texto (qué cuenta y qué no) van en aclaraciones, con las palabras del texto.
- ejemplos: solo frases que el texto da como ejemplo, copiadas tal cual; no inventes otras."""

EJEMPLO_TEXTO = """## Criterios de inclusión
1. IMC entre 25 y 35 kg/m2.
## Criterios de exclusión
1. Uso de warfarina en los últimos 3 meses.
## Cómo suelen aparecer en una nota (ejemplos)
- IMC: «IMC 28,4».
- Warfarina: «no usa anticoagulantes»."""

EJEMPLO_SALIDA = {
    "cie10": [],
    "criterios": [
        {"id": "imc", "tipo": "inclusion", "nombre": "IMC entre 25 y 35 kg/m2", "corto": "IMC", "texto_original": "IMC entre 25 y 35 kg/m2.",
         "clase": "rango_numerico", "terminos": ["IMC", "índice de masa corporal"], "unidad": "kg/m2", "minimo": 25, "maximo": 35,
         "incluye_limites": True, "numero_antes": False, "minimo_meses": None, "ventana_meses": None, "lista_de_medicamentos": False,
         "aplica_solo_mujeres": False, "edad_maxima": None, "sinonimos": [], "equivalentes_cumple": [], "equivalentes_no_cumple": [],
         "pregunta": None, "aclaraciones": [], "ejemplos": [{"frase": "IMC 28,4", "estado": "cumple"}]},
        {"id": "warfarina", "tipo": "exclusion", "nombre": "Usa warfarina (excluye)", "corto": "warfarina",
         "texto_original": "Uso de warfarina en los últimos 3 meses.", "clase": "presencia", "terminos": ["warfarina"], "unidad": None,
         "minimo": None, "maximo": None, "incluye_limites": True, "numero_antes": False, "minimo_meses": None, "ventana_meses": 3,
         "lista_de_medicamentos": True, "aplica_solo_mujeres": False, "edad_maxima": None, "sinonimos": ["Coumadin"],
         "equivalentes_cumple": [], "equivalentes_no_cumple": [], "pregunta": "¿El paciente usó warfarina en los últimos 3 meses?",
         "aclaraciones": [], "ejemplos": [{"frase": "no usa anticoagulantes", "estado": "no_cumple"}]},
    ],
}


def _mensajes(texto: str, version: str = "v1") -> list[dict]:
    return [
        {"role": "system", "content": SISTEMA_V2 if version == "v2" else SISTEMA},
        {"role": "user", "content": EJEMPLO_TEXTO},
        {"role": "assistant", "content": json.dumps(EJEMPLO_SALIDA, ensure_ascii=False)},
        {"role": "user", "content": texto},
    ]


def _estricto(esquema):
    """Structured Outputs estricto de OpenAI: todo objeto lista todas sus propiedades como requeridas y no admite
    otras. Los campos opcionales ya admiten null, así que el significado no cambia."""
    if isinstance(esquema, dict):
        nuevo = {k: _estricto(v) for k, v in esquema.items()}
        if nuevo.get("type") == "object":
            nuevo["required"] = list(nuevo["properties"])
            nuevo["additionalProperties"] = False
        return nuevo
    if isinstance(esquema, list):
        return [_estricto(x) for x in esquema]
    return esquema


def pedir_a_openai(texto: str, modelo: str, version: str = "v1", razonamiento: str = "none") -> dict:
    """Chat Completions con el mismo prompt y esquema. Por defecto sin razonamiento y con temperatura 0, como MedGemma.
    Los modelos que exigen razonamiento (GPT-6.1 y 6.2 Sol) solo aceptan la temperatura por defecto."""
    import os

    clave = os.environ.get("OPENAI_API_KEY")
    if not clave:
        raise RuntimeError("falta OPENAI_API_KEY (cárguela con `uv run --env-file .env`)")
    cuerpo = {
        "model": modelo, "messages": _mensajes(texto, version), "reasoning_effort": razonamiento,
        **({"temperature": 0} if razonamiento == "none" else {}),
        "response_format": {"type": "json_schema", "json_schema": {"name": "estudio", "strict": True, "schema": _estricto(ESQUEMA)}},
    }
    req = urllib.request.Request(
        "https://api.openai.com/v1/chat/completions", data=json.dumps(cuerpo).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {clave}"},
    )
    with urllib.request.urlopen(req, timeout=300) as r:
        salida = json.loads(r.read().decode("utf-8"))
    crudo = json.loads(salida["choices"][0]["message"]["content"])
    crudo["_uso"] = salida.get("usage", {})
    return crudo


def pedir_al_modelo(texto: str, modelo: str = MODELO, version: str = "v1", razonamiento: str = "none") -> dict:
    if modelo.startswith("openai/"):
        return pedir_a_openai(texto, modelo.removeprefix("openai/"), version, razonamiento)
    cuerpo = {
        "model": modelo, "stream": False, "think": False, "format": ESQUEMA,
        "options": {"temperature": 0, "num_predict": 6000, "num_ctx": 12000},
        "messages": _mensajes(texto, version),
    }
    req = urllib.request.Request(URL, data=json.dumps(cuerpo).encode("utf-8"), headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=900) as r:
        salida = json.loads(r.read().decode("utf-8"))
    return json.loads(salida["message"]["content"])


def fecha_referencia(texto: str) -> date | None:
    m = re.search(r"[Ff]echa de referencia:?\s*(\d{1,2})-(\d{1,2})-(\d{4})", texto)
    return date(int(m[3]), int(m[2]), int(m[1])) if m else None


def _sin_nulos(d: dict) -> dict:
    return {k: v for k, v in d.items() if v not in (None, [], {})}


def a_estudio(estudio_id: str, fuente: Path, crudo: dict) -> tuple[dict, list[str]]:
    """Pasa la salida plana del modelo al esquema del estudio. Devuelve los datos y los pendientes del paso."""
    texto = fuente.read_text(encoding="utf-8")
    pendientes: list[str] = []
    ref = fecha_referencia(texto)
    if ref is None:
        pendientes.append("fecha_referencia: el texto no la trae; la fija una persona")
    criterios = []
    for c in crudo.get("criterios", []):
        verif = {"clase": c["clase"], "terminos": c.get("terminos", [])}
        for k in ("unidad", "minimo", "maximo", "minimo_meses", "ventana_meses"):
            if c.get(k) is not None:
                verif[k] = c[k]
        if c["clase"] == "rango_numerico":
            verif["incluye_limites"] = c.get("incluye_limites", True)
            if c.get("numero_antes"):
                verif["numero_antes"] = True
        if c.get("lista_de_medicamentos"):
            verif["lista_de_medicamentos"] = True
        crit = {
            "id": c["id"], "tipo": c["tipo"], "nombre": c["nombre"], "corto": c["corto"],
            "texto_original": c["texto_original"], "verificacion": verif,
            "sinonimos": c.get("sinonimos", []),
            "equivalentes": _sin_nulos({"cumple": c.get("equivalentes_cumple", []), "no_cumple": c.get("equivalentes_no_cumple", [])}),
            "pregunta": c.get("pregunta"), "aclaraciones": c.get("aclaraciones", []),
            "ejemplos": c.get("ejemplos", []),
        }
        criterios.append(_sin_nulos(crit))
    # aplica_si: la edad la entrega el criterio de rango con «años» (si no hay uno, lo resuelve una persona).
    id_edad = next((c["id"] for c in criterios if c["verificacion"]["clase"] == "rango_numerico" and "años" in c["verificacion"]["terminos"]), None)
    for c, cr in zip(criterios, crudo.get("criterios", [])):
        if cr.get("aplica_solo_mujeres") or cr.get("edad_maxima"):
            aplica = {"sexo_biologico": ["2"] if cr.get("aplica_solo_mujeres") else ["1", "2"]}
            if cr.get("edad_maxima"):
                aplica["edad_maxima"] = cr["edad_maxima"]
                if id_edad:
                    aplica["edad_segun"] = id_edad
                else:
                    pendientes.append(f"{c['id']}: aplica según edad, pero ningún criterio entrega la edad")
            c["aplica_si"] = aplica
    datos = {
        "id": estudio_id,
        "fuente": {"archivo": fuente.relative_to(RAIZ).as_posix(), "sha256": sha256_archivo(fuente)},
        "fecha_referencia": ref or date(1900, 1, 1),
        "cie10": {x["codigo"]: x["terminos"] for x in crudo.get("cie10", []) if x.get("codigo")},
        "umbrales": dict(UMBRALES),
        "estado": "borrador",
        "pendientes": pendientes,
        "criterios": criterios,
    }
    return datos, pendientes


def escribir(datos: dict, ruta: Path) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    cabecera = (
        f"# Borrador de {datos['id']} generado por un modelo desde {datos['fuente']['archivo']}.\n"
        "# No se usa hasta que una persona lo revise, resuelva `pendientes` y lo apruebe.\n"
    )
    ruta.write_text(cabecera + yaml.safe_dump(datos, allow_unicode=True, sort_keys=False, width=120), encoding="utf-8")


def estructurar(estudio_id: str, fuente: Path, modelo: str = MODELO, crudo: dict | None = None, ruta: Path | None = None,
                version: str = "v2", razonamiento: str = "none") -> tuple[Path, dict]:
    """Genera el borrador y lo deja en `ruta` (por defecto `estudios/<id>/estudio.yaml`) con sus pendientes.

    `crudo` permite reconstruir el borrador desde una salida guardada del modelo, sin volver a llamarlo."""
    crudo = crudo if crudo is not None else pedir_al_modelo(fuente.read_text(encoding="utf-8"), modelo, version, razonamiento)
    datos, pendientes = a_estudio(estudio_id, fuente, crudo)
    ruta = ruta or ruta_estudio(estudio_id)
    try:
        Estudio.model_validate(datos)
    except Exception as e:  # noqa: BLE001  # se guarda igual, para que una persona lo corrija
        pendientes.append(f"esquema: {e}")
    escribir(datos, ruta)
    errores = validar(ruta) if not any(p.startswith("esquema") for p in pendientes) else []
    if errores:
        datos["pendientes"] = pendientes + errores
        escribir(datos, ruta)
    return ruta, crudo
