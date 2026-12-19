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


def cargar(nombre: str, dispositivo: str | None = None):
    if nombre not in MODELOS:
        raise ValueError(f"modelo desconocido: {nombre}; disponibles: {list(MODELOS)}")
    clase = Glide if nombre.startswith("glide") else D1
    return clase(*MODELOS[nombre], dispositivo)
