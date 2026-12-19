"""Modelos de decisión locales (sección 5 de la spec). Las dependencias pesadas se importan al usarlos."""

# repo y revisión fija: el modelo trae su propio código (trust_remote_code) y así no cambia sin aviso.
MODELOS = {
    "d1-2b": ("LiquidAI/d1-2B", "8d1a2371d74692795ed438fef5c425f2978c80f0"),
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


def cargar(nombre: str, dispositivo: str | None = None):
    if nombre not in MODELOS:
        raise ValueError(f"modelo desconocido: {nombre}; disponibles: {list(MODELOS)}")
    return D1(*MODELOS[nombre], dispositivo)
