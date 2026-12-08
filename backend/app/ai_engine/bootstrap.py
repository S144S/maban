from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from urllib.parse import urlsplit

import httpx

from app.config import Settings

from .provider import HttpAiEngine
from .public import AiEngine


@asynccontextmanager
async def open_ai_engine(settings: Settings) -> AsyncIterator[AiEngine | None]:
    if settings.ai_provider == "disabled":
        yield None
        return

    codex_lb = settings.ai_provider == "codex_lb"
    if codex_lb:
        endpoint = settings.codex_lb_endpoint
        key = settings.codex_lb_api_key.get_secret_value()
        model = settings.codex_lb_model
        api = "responses"
    else:
        endpoint = settings.openai_compatible_endpoint
        key = settings.openai_compatible_api_key.get_secret_value()
        model = settings.openai_compatible_model
        api = settings.openai_compatible_api

    if not key or len(key) > 4096 or any(not 33 <= ord(char) <= 126 for char in key):
        raise ValueError(f"Invalid API key for {settings.ai_provider}")
    if not model or len(model) > 256 or any(not 33 <= ord(char) <= 126 for char in model):
        raise ValueError(f"Invalid model for {settings.ai_provider}")

    try:
        url = urlsplit(endpoint)
        port = url.port
        httpx_url = httpx.URL(endpoint)
    except ValueError, httpx.InvalidURL:
        raise ValueError(f"Invalid endpoint for {settings.ai_provider}") from None
    local_http = (
        not codex_lb
        and settings.environment != "production"
        and url.scheme == "http"
        and url.hostname in {"localhost", "127.0.0.1", "::1"}
    )
    valid_path = (
        url.path in {"/v1/responses", "/backend-api/codex/responses"}
        if codex_lb
        else url.path.endswith("/responses" if api == "responses" else "/chat/completions")
    )
    if (
        (url.scheme != "https" and not local_http)
        or not url.hostname
        or not httpx_url.host
        or url.username is not None
        or url.password is not None
        or port == 0
        or url.netloc.endswith(":")
        or any(ord(char) <= 32 or ord(char) == 127 or char in "\\?#" for char in endpoint)
        or not valid_path
    ):
        raise ValueError(f"Invalid endpoint for {settings.ai_provider}")

    async with httpx.AsyncClient(
        headers={"Authorization": f"Bearer {key}", "Accept-Encoding": "identity"},
        timeout=settings.ai_timeout_seconds,
        follow_redirects=False,
        trust_env=False,
        limits=httpx.Limits(max_connections=4),
    ) as client:
        yield HttpAiEngine(
            client,
            httpx_url,
            model,
            api,
            codex_lb,
            settings.ai_timeout_seconds,
            settings.ai_max_response_bytes,
        )
