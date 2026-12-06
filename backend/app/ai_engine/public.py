from typing import Protocol


class AiEngineError(Exception):
    """An upstream request failed without exposing provider or prompt details."""


class AiEngine(Protocol):
    async def generate(self, prompt: str, *, instructions: str | None = None) -> str:
        """Return completed assistant text or raise AiEngineError."""
        ...
