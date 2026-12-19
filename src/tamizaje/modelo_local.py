"""Modelos de decisión locales (sección 5 de la spec). Las dependencias pesadas se importan al usarlos."""

# repo y revisión fija: el modelo trae su propio código (trust_remote_code) y así no cambia sin aviso.
MODELOS = {
    "d1-2b": ("LiquidAI/d1-2B", "8d1a2371d74692795ed438fef5c425f2978c80f0"),
    "glide-0.8b": ("fastino/GLiDE-0.8B", "34f575d63c5c8fdc608e59cd8bcc649064904835"),
}


class D1:
    """Modelos d1 de Liquid AI: `system_one` responde todas las preguntas en una pasada."""

    def __init__(self, repo: str, revision: str, dispositivo: str | None = None):
        import torch
        from transformers import AutoModel

        self.nombre = repo
        self.dispositivo = dispositivo or ("cuda" if torch.cuda.is_available() else "cpu")
        dtype = torch.float32 if self.dispositivo == "cpu" else torch.bfloat16
        # trust_remote_code: el modelo trae su propio código, publicado en su repositorio.
        self.modelo = AutoModel.from_pretrained(repo, revision=revision, trust_remote_code=True, dtype=dtype).to(self.dispositivo)
        self.uso: dict = {}
        if self.dispositivo == "cuda" and not torch.backends.cuda.is_flash_attention_available():
            self._sin_flash_attention()

    @staticmethod
    def _sin_flash_attention():
        """PyTorch para Windows no trae flash attention: se usa la ruta SDPA que el mismo código del modelo
        tiene para CPU y GPU antiguas."""
        import sys

        for nombre, modulo in list(sys.modules.items()):
            if nombre.startswith("transformers_modules.LiquidAI") and nombre.endswith(".attention") and hasattr(modulo, "_fused"):
                modulo._fused = lambda q: False

    def decidir(self, estado: str, preguntas: dict) -> dict[str, dict[str, float]]:
        salida = self.modelo.system_one(estado, preguntas)
        self.uso = salida.get("usage", {})
        return {k: dict(v["probabilities"]) for k, v in salida["answers"].items()}


class Glide:
    """GLiDE de Fastino: trae su paquete `glide/` en el repositorio del modelo; una pasada por pregunta."""

    def __init__(self, repo: str, revision: str, dispositivo: str | None = None):
        import sys

        import torch
        from huggingface_hub import snapshot_download

        carpeta = snapshot_download(repo, revision=revision)
        sys.path.insert(0, carpeta)
        from glide import Glide as _Glide

        self.nombre = repo
        self.dispositivo = dispositivo or ("cuda" if torch.cuda.is_available() else "cpu")
        self.modelo = _Glide.from_pretrained(carpeta)
        self.uso: dict = {}

    def decidir(self, estado: str, preguntas: dict) -> dict[str, dict[str, float]]:
        salida = self.modelo.decide(state=estado, questions=preguntas)
        self.uso = salida.get("usage", {})
        return {k: dict(v["probabilities"]) for k, v in salida["answers"].items()}


class MedGemmaOllama:
    """Plan B: MedGemma 2 4B, generativo, servido por Ollama en el equipo. No es un modelo de decisión:
    cada pregunta se hace aparte, las opciones se etiquetan con letras (un token cada una) y la
    probabilidad sale de los `top_logprobs` del primer token, renormalizados entre las letras válidas.
    `masa_valida` guarda cuánta probabilidad cayó en letras válidas: si es baja, el modelo no siguió el formato."""

    URL = "http://127.0.0.1:11434/api/chat"
    LETRAS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    SISTEMA = (
        "Respondes preguntas cerradas sobre una nota clínica ficticia. Lee las oraciones numeradas, "
        "elige una opción y responde solo con su letra, sin explicar."
    )

    def __init__(self, modelo: str = "medgemma2:e4b"):
        self.nombre = f"ollama/{modelo}"
        self.modelo = modelo
        self.dispositivo = "ollama"
        self.uso: dict = {}
        self.masa_valida: list[float] = []

    def _preguntar(self, estado: str, pregunta: dict) -> dict[str, float]:
        import json
        import math
        import urllib.request

        claves = list(pregunta["criteria"])
        if len(claves) > len(self.LETRAS):
            raise ValueError("demasiadas opciones para etiquetarlas con letras")
        letras = dict(zip(self.LETRAS, claves))
        opciones = "\n".join(f"{l}) {c}: {pregunta['criteria'][c]}" for l, c in letras.items())
        mensaje = f"Nota:\n{estado}\n\nPregunta: {pregunta['instructions']}\n\nOpciones:\n{opciones}\n\nResponde solo con la letra."
        cuerpo = {
            "model": self.modelo, "stream": False, "think": False, "logprobs": True, "top_logprobs": 20,
            "options": {"temperature": 0, "num_predict": 1},
            "messages": [{"role": "system", "content": self.SISTEMA}, {"role": "user", "content": mensaje}],
        }
        req = urllib.request.Request(self.URL, data=json.dumps(cuerpo).encode("utf-8"), headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=300) as r:
            salida = json.loads(r.read().decode("utf-8"))
        primero = salida["logprobs"][0]
        masa = {}
        for alt in primero.get("top_logprobs", []) or [primero]:
            t = alt["token"].strip().rstrip(")").upper()
            if t in letras:
                masa[letras[t]] = masa.get(letras[t], 0.0) + math.exp(alt["logprob"])
        total = sum(masa.values())
        self.masa_valida.append(round(total, 4))
        if total == 0:  # no respondió con una letra válida: sin preferencia
            return {c: 1 / len(claves) for c in claves}
        return {c: masa.get(c, 0.0) / total for c in claves}

    def decidir(self, estado: str, preguntas: dict) -> dict[str, dict[str, float]]:
        return {k: self._preguntar(estado, q) for k, q in preguntas.items()}


def cargar(nombre: str, dispositivo: str | None = None):
    if nombre == "medgemma2-4b":
        return MedGemmaOllama()
    if nombre not in MODELOS:
        raise ValueError(f"modelo desconocido: {nombre}; disponibles: {list(MODELOS)}")
    clase = Glide if nombre.startswith("glide") else D1
    return clase(*MODELOS[nombre], dispositivo)
