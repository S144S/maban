import asyncio
import json
from collections.abc import AsyncIterator
from contextlib import aclosing
from typing import Any, Literal

import httpx

from .public import AiEngineError


class HttpAiEngine:
    def __init__(
        self,
        client: httpx.AsyncClient,
        endpoint: httpx.URL,
        model: str,
        api: Literal["responses", "chat_completions"],
        stream: bool,
        timeout: float,
        max_response_bytes: int,
    ) -> None:
        self._client = client
        self._endpoint = endpoint
        self._model = model
        self._api = api
        self._stream = stream
        self._timeout = timeout
        self._max_response_bytes = max_response_bytes

    async def generate(self, prompt: str, *, instructions: str | None = None) -> str:
        if not prompt.strip():
            raise ValueError("An AI prompt is required")
        messages = []
        if instructions:
            role = "system" if self._api == "chat_completions" else "developer"
            messages.append({"role": role, "content": instructions})
        messages.append({"role": "user", "content": prompt})
        payload: dict[str, Any] = {"model": self._model, "stream": self._stream}
        if self._api == "chat_completions":
            payload["messages"] = messages
        else:
            payload.update(input=messages, store=False)

        media_type = "text/event-stream" if self._stream else "application/json"
        try:
            async with (
                asyncio.timeout(self._timeout),
                self._client.stream(
                    "POST", self._endpoint, json=payload, headers={"Accept": media_type}
                ) as response,
            ):
                if not response.is_success:
                    raise AiEngineError(f"AI provider returned HTTP {response.status_code}")
                if (
                    response.headers.get("content-type", "").split(";", 1)[0].strip().lower() != media_type
                    or response.headers.get("content-encoding", "identity").strip().lower() != "identity"
                ):
                    raise AiEngineError("AI provider returned an unsupported response format")
                chunks = self._bounded_chunks(response)
                if self._stream:
                    text = await _stream_text(chunks)
                else:
                    data = _json_object(b"".join([chunk async for chunk in chunks]))
                    text = _chat_text(data) if self._api == "chat_completions" else _responses_text(data)
        except TimeoutError, httpx.TimeoutException:
            raise AiEngineError("AI provider timed out") from None
        except httpx.HTTPError:
            raise AiEngineError("AI provider connection failed") from None

        if not text.strip():
            raise AiEngineError("AI provider returned no text")
        return text.strip()

    async def _bounded_chunks(self, response: httpx.Response) -> AsyncIterator[bytes]:
        size = 0
        async for chunk in response.aiter_bytes():
            size += len(chunk)
            if size > self._max_response_bytes:
                raise AiEngineError("AI provider response exceeded the size limit")
            yield chunk


def _json_object(body: bytes) -> dict[str, Any]:
    try:
        value = json.loads(body.decode("utf-8"))
    except ValueError, RecursionError:
        raise AiEngineError("AI provider returned invalid JSON") from None
    if not isinstance(value, dict):
        raise AiEngineError("AI provider returned invalid JSON")
    return value


def _chat_text(data: dict[str, Any]) -> str:
    choices = data.get("choices")
    if isinstance(choices, list) and len(choices) == 1:
        choice = choices[0]
        if isinstance(choice, dict) and choice.get("finish_reason") == "stop":
            message = choice.get("message")
            if isinstance(message, dict) and not any(
                message.get(field) for field in ("refusal", "tool_calls", "function_call")
            ):
                content = message.get("content")
                if isinstance(content, str):
                    return content
    raise AiEngineError("AI provider did not complete a text reply")


def _responses_text(data: dict[str, Any], streamed_items: tuple[dict[str, Any], ...] = ()) -> str:
    output = data.get("output")
    if data.get("status") != "completed" or data.get("error") or not isinstance(output, list):
        raise AiEngineError("AI provider did not complete a text reply")
    if any(not isinstance(item, dict) for item in output):
        raise AiEngineError("AI provider returned invalid output")
    terminal_ids = {item["id"] for item in output if isinstance(item.get("id"), str)}
    items = output + [item for item in streamed_items if item["id"] not in terminal_ids]
    parts = []
    for item in items:
        if item.get("type") == "reasoning":
            continue
        if (
            item.get("type") != "message"
            or item.get("role") != "assistant"
            or item.get("status", "completed") != "completed"
            or not isinstance(item.get("content"), list)
        ):
            raise AiEngineError("AI provider returned unsupported output")
        for part in item["content"]:
            if (
                not isinstance(part, dict)
                or part.get("type") != "output_text"
                or not isinstance(part.get("text"), str)
            ):
                raise AiEngineError("AI provider returned unsupported output")
            parts.append(part["text"])
    return "".join(parts)


async def _stream_text(chunks: AsyncIterator[bytes]) -> str:
    items: dict[str, dict[str, Any]] = {}
    async with aclosing(_sse_events(chunks)) as events:
        async for event, data in events:
            if event in {"error", "response.failed", "response.incomplete", "response.cancelled"} or (
                event in {"response.refusal.delta", "response.refusal.done"}
            ):
                raise AiEngineError("AI provider did not complete a text reply")
            if event == "response.output_item.done":
                item = data.get("item")
                if not isinstance(item, dict) or not isinstance(item.get("id"), str):
                    raise AiEngineError("AI provider returned invalid output")
                items[item["id"]] = item
            if event == "response.completed":
                response = data.get("response")
                if not isinstance(response, dict):
                    raise AiEngineError("AI provider returned an invalid completion event")
                return _responses_text(response, tuple(items.values()))
    raise AiEngineError("AI provider stream ended before completion")


async def _sse_events(chunks: AsyncIterator[bytes]) -> AsyncIterator[tuple[str, dict[str, Any]]]:
    # Frame the byte stream before decoding, including Persian characters split across chunks.
    line = bytearray()
    data_lines: list[bytes] = []
    event_name = b""
    async for chunk in chunks:
        *lines, tail = chunk.split(b"\n")
        for segment in lines:
            line.extend(segment)
            complete = bytes(line).removesuffix(b"\r")
            line.clear()
            if complete.startswith(b"data:"):
                data_lines.append(complete[5:].removeprefix(b" "))
            elif complete.startswith(b"event:"):
                event_name = complete[6:].strip()
            elif not complete:
                if data_lines:
                    body = b"\n".join(data_lines)
                    if body != b"[DONE]":
                        data = _json_object(body)
                        try:
                            name = event_name.decode("utf-8")
                        except UnicodeDecodeError:
                            raise AiEngineError("AI provider returned an invalid event name") from None
                        kind = data.get("type", name)
                        if not isinstance(kind, str) or (name not in {"", "message", kind}):
                            raise AiEngineError("AI provider returned an invalid event type")
                        yield kind, data
                data_lines.clear()
                event_name = b""
        line.extend(tail)
