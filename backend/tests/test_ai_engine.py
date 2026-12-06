import asyncio
import json

import httpx
import pytest
from fastapi.testclient import TestClient

from app.ai_engine.bootstrap import open_ai_engine
from app.ai_engine.public import AiEngineError
from app.config import Settings
from app.main import create_app


@pytest.fixture
def settings():
    def build(**overrides):
        return Settings(
            _env_file=None,
            environment="test",
            database_url="postgresql+psycopg://localhost/test",
            secret_key="x" * 32,
            **overrides,
        )

    return build


@pytest.fixture
def mock_provider(monkeypatch):
    original = httpx.AsyncClient

    def install(handler):
        def client(**kwargs):
            assert kwargs["follow_redirects"] is False
            assert kwargs["trust_env"] is False
            return original(transport=httpx.MockTransport(handler), **kwargs)

        monkeypatch.setattr("app.ai_engine.bootstrap.httpx.AsyncClient", client)

    return install


def completed():
    return {
        "status": "completed",
        "output": [
            {
                "type": "message",
                "role": "assistant",
                "status": "completed",
                "content": [{"type": "output_text", "text": "سلام"}],
            }
        ],
    }


def codex_settings(settings, **overrides):
    values = {
        "ai_provider": "codex_lb",
        "codex_lb_endpoint": "https://lb.example/backend-api/codex/responses",
        "codex_lb_api_key": "lb-key",
        "codex_lb_model": "lb-model",
        "openai_compatible_api_key": "unused-key",
    }
    return settings(**(values | overrides))


def test_codex_lb_uses_active_provider_and_validates_completion(settings, mock_provider):
    class SplitSse(httpx.AsyncByteStream):
        async def __aiter__(self):
            payload = json.dumps({"response": completed()}, ensure_ascii=False).encode()
            split = payload.index("س".encode()) + 1
            yield b"event: response.completed\r\ndata: " + payload[:split]
            yield payload[split:] + b"\r\n\r\n"

    def handle(request):
        assert str(request.url) == "https://lb.example/backend-api/codex/responses"
        assert request.headers["authorization"] == "Bearer lb-key"
        assert request.headers["accept"] == "text/event-stream"
        assert json.loads(request.content) == {
            "model": "lb-model",
            "stream": True,
            "store": False,
            "input": [{"role": "developer", "content": "short"}, {"role": "user", "content": "درود"}],
        }
        return httpx.Response(200, headers={"Content-Type": "text/event-stream"}, stream=SplitSse())

    mock_provider(handle)

    async def probe():
        async with open_ai_engine(codex_settings(settings)) as engine:
            return await engine.generate("درود", instructions="short")

    assert asyncio.run(probe()) == "سلام"


@pytest.mark.parametrize(
    "api, path", [("responses", "/responses"), ("chat_completions", "/chat/completions")]
)
def test_compatible_uses_its_own_settings_through_app_lifespan(settings, mock_provider, api, path):
    endpoint = f"https://compatible.example/custom/v1{path}"

    def handle(request):
        assert str(request.url) == endpoint
        assert request.headers["authorization"] == "Bearer compatible-key"
        assert request.headers["accept"] == "application/json"
        data = json.loads(request.content)
        assert data["stream"] is False
        assert data["model"] == "compatible-model"
        if api == "responses":
            assert data["input"] == [{"role": "user", "content": "درود"}]
            assert data["store"] is False
            return httpx.Response(200, json=completed())
        assert data["messages"] == [{"role": "user", "content": "درود"}]
        return httpx.Response(
            200, json={"choices": [{"finish_reason": "stop", "message": {"content": "سلام"}}]}
        )

    mock_provider(handle)
    app = create_app(
        settings(
            ai_provider="openai_compatible",
            openai_compatible_endpoint=endpoint,
            openai_compatible_api=api,
            openai_compatible_model="compatible-model",
            openai_compatible_api_key="compatible-key",
            codex_lb_api_key="other-key",
        )
    )
    with TestClient(app) as client:
        assert client.portal.call(app.state.ai_engine.generate, "درود") == "سلام"


@pytest.mark.parametrize(
    "response, error",
    [
        (httpx.Response(302, headers={"location": "https://elsewhere.example"}), "HTTP 302"),
        (httpx.Response(401, text="upstream-secret"), "HTTP 401"),
        (httpx.Response(200, text="not an event stream"), "unsupported response format"),
        (
            httpx.Response(
                200,
                text='data: {"type":"response.output_text.delta"}\n\n',
                headers={"Content-Type": "text/event-stream"},
            ),
            "ended before completion",
        ),
        (
            httpx.Response(200, content=b"x" * 513, headers={"Content-Type": "text/event-stream"}),
            "size limit",
        ),
    ],
)
def test_codex_lb_failure_is_sanitized_without_retry_or_fallback(settings, mock_provider, response, error):
    calls = []

    def handle(request):
        calls.append(str(request.url))
        return response

    mock_provider(handle)

    async def probe():
        async with open_ai_engine(codex_settings(settings, ai_max_response_bytes=512)) as engine:
            await engine.generate("درود")

    with pytest.raises(AiEngineError, match=error) as exc:
        asyncio.run(probe())
    assert "upstream-secret" not in str(exc.value)
    assert calls == ["https://lb.example/backend-api/codex/responses"]


def test_disabled_and_invalid_config_never_open_connections(settings):
    app = create_app(settings())
    with TestClient(app):
        assert app.state.ai_engine is None

    app = create_app(codex_settings(settings, codex_lb_endpoint="https://lb.example/v1/responses?secret"))
    with pytest.raises(ValueError, match="Invalid endpoint for codex_lb"), TestClient(app):
        pass


def test_wall_clock_timeout_cancels_the_upstream_request(settings, mock_provider):
    async def probe():
        interrupted = False

        async def handle(request):
            nonlocal interrupted
            try:
                await asyncio.Future()
            finally:
                interrupted = True

        mock_provider(handle)
        async with open_ai_engine(codex_settings(settings, ai_timeout_seconds=0.1)) as engine:
            with pytest.raises(AiEngineError, match="timed out"):
                await engine.generate("درود")
        assert interrupted

    asyncio.run(probe())
