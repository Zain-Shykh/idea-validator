"""Gemini adapter and budgeted LLM admission."""

import asyncio
import json
import logging
import math
import os
import re
from dataclasses import dataclass
from hashlib import sha256
from time import monotonic
from typing import Any, Protocol

import httpx
from prometheus_client import Counter

from common.contracts.tools import LlmChatRequest, LlmChatResponse
from common.service import ApiError
from tools.policy import Models, quiet_http
from tools.state import TOKENS, Cache, Charge, Ledger, WindowRate, cache_metric

HOST = "generativelanguage.googleapis.com"
SLOT_WAIT_SECONDS = 4
RETRY_DELAYS_S = (1.0, 4.0)
COST = Counter("ideaval_tools_cost_usd_total", "Known provider cost in USD", ["model"])


@dataclass(frozen=True)
class Price:
    input: float
    output: float


@dataclass(frozen=True)
class Completion:
    content: str
    tokens_in: int
    tokens_out: int
    cost: float


class Provider(Protocol):
    def price(self, model: str) -> Price: ...
    async def complete(self, model: str, body: LlmChatRequest) -> Completion: ...


def messages(body: LlmChatRequest) -> list[dict[str, str]]:
    result = [item.model_dump() for item in body.messages]
    if body.response_format is not None:
        result.insert(
            0,
            {
                "role": "system",
                "content": "Reply with JSON only, matching this JSON Schema: "
                + json.dumps(body.response_format, allow_nan=False),
            },
        )
    return result


async def recipient(request: httpx.Request) -> None:
    url = request.url
    if url.scheme != "https" or url.host != HOST or url.port not in (None, 443):
        raise httpx.RequestError("Unexpected Gemini destination")


class Gemini:
    def __init__(self, key: str, transport: httpx.AsyncBaseTransport | None = None) -> None:
        self.key = key
        self.transport = transport

    @staticmethod
    def library() -> Any:
        os.environ["LITELLM_LOCAL_MODEL_COST_MAP"] = "True"
        os.environ["LITELLM_TELEMETRY"] = "False"
        # The default mode loads any .env above the install directory into os.environ.
        os.environ["LITELLM_MODE"] = "PRODUCTION"
        import litellm

        litellm.suppress_debug_info = True
        litellm.set_verbose = False
        litellm.turn_off_message_logging = True
        for name in ("LiteLLM", "LiteLLM Router", "LiteLLM Proxy"):
            logging.getLogger(name).disabled = True
        return litellm

    def price(self, model: str) -> Price:
        if not self.key:
            raise ApiError(503, "PROVIDER_UNCONFIGURED", "Gemini credentials are unavailable")
        library = self.library()
        entry = library.model_cost.get(model, {})
        values = (entry.get("input_cost_per_token"), entry.get("output_cost_per_token"))
        if not all(type(v) in (float, int) and math.isfinite(v) and v > 0 for v in values):
            raise ApiError(503, "PRICE_UNAVAILABLE", "Configured model has no known pricing")
        return Price(*values)

    async def complete(self, model: str, body: LlmChatRequest) -> Completion:
        library = self.library()
        from litellm.llms.custom_httpx.http_handler import AsyncHTTPHandler

        measured: tuple[int, int] | None = None
        saw_reply = False

        async def check_usage(response: httpx.Response) -> None:
            nonlocal measured, saw_reply
            if not response.is_success:
                return
            await response.aread()
            saw_reply = True
            try:
                data = response.json()["usageMetadata"]
                values = (
                    data["promptTokenCount"],
                    data["candidatesTokenCount"],
                    data.get("thoughtsTokenCount", 0),
                )
                if any(type(value) is not int or value < 0 for value in values):
                    return
                if values[1] > 0:
                    measured = (values[0], values[1] + values[2])
            except (ValueError, KeyError, AttributeError, TypeError):
                return

        handler = AsyncHTTPHandler(
            follow_redirects=False,
            event_hooks={"request": [recipient], "response": [check_usage]},
            transport=self.transport or httpx.AsyncHTTPTransport(trust_env=False),
        )
        try:
            with quiet_http():
                async with asyncio.timeout(45):
                    with_options = (
                        {"response_format": {"type": "json_object"}} if body.response_format else {}
                    )
                    # The free tier answers 503 "high demand" in bursts: at most two retries,
                    # inside the same 45 s budget.
                    for delay in (*RETRY_DELAYS_S, None):
                        try:
                            reply = await library.acompletion(
                                model=model,
                                api_base=f"https://{HOST}/v1beta",
                                api_key=self.key,
                                messages=messages(body),
                                max_tokens=body.max_tokens,
                                temperature=body.temperature,
                                timeout=40,
                                num_retries=0,
                                client=handler,
                                **with_options,
                            )
                            break
                        except library.ServiceUnavailableError:
                            if delay is None:
                                raise
                            await asyncio.sleep(delay)
        except (TimeoutError, library.Timeout):
            raise ApiError(504, "PROVIDER_TIMEOUT", "Gemini request timed out") from None
        except library.RateLimitError:
            raise ApiError(429, "PROVIDER_THROTTLED", "Gemini rate limit reached") from None
        except (library.AuthenticationError, library.PermissionDeniedError):
            raise ApiError(
                503, "PROVIDER_UNCONFIGURED", "Gemini rejected its credentials"
            ) from None
        except Exception as exc:
            if getattr(exc, "status_code", None) == 403:
                raise ApiError(503, "PROVIDER_UNCONFIGURED", "Gemini denied access") from None
            if saw_reply and measured is None:
                raise ApiError(502, "USAGE_UNAVAILABLE", "Gemini accounting unavailable") from None
            raise ApiError(502, "PROVIDER_UNAVAILABLE", "Gemini request failed") from None
        finally:
            await handler.close()

        try:
            content = reply.choices[0].message.content
            if not isinstance(content, str) or not content.strip():
                raise ValueError
        except (AttributeError, IndexError, TypeError, ValueError):
            raise ApiError(502, "PROVIDER_INVALID", "Gemini returned no usable message") from None
        try:
            if measured is None:
                raise ValueError
            tokens_in, tokens_out = measured
            cost = library.completion_cost(completion_response=reply, model=model)
            if not math.isfinite(cost) or cost <= 0:
                raise ValueError
        except Exception:
            raise ApiError(
                502, "USAGE_UNAVAILABLE", "Gemini usage or price is unavailable"
            ) from None
        return Completion(content, tokens_in, tokens_out, cost)


type Outcome = LlmChatResponse | tuple[int, str, str]


class Chat:
    def __init__(self, models: Models, provider: Provider, ledger: Ledger) -> None:
        self.models = models
        self.provider = provider
        self.ledger = ledger
        self.cache: Cache[LlmChatResponse] = Cache(64, 900)
        self.deliveries: Cache[tuple[str, Outcome]] = Cache(512, 600)
        self.pending: set[str] = set()
        self.rate = WindowRate(60)
        self.slots = asyncio.Semaphore(models.concurrency)

    async def chat(self, body: LlmChatRequest, idempotency: str | None) -> LlmChatResponse:
        model = self.models.aliases.get(body.model_alias)
        if model is None:
            raise ApiError(422, "UNSUPPORTED_ALIAS", "Use a configured model alias")
        encoded = body.model_dump_json()
        fingerprint = sha256(encoded.encode()).hexdigest()
        if idempotency is None:
            return await self.call(body, model, fingerprint)
        if not re.fullmatch(r"[a-zA-Z0-9_.:-]{1,128}", idempotency):
            raise ApiError(422, "INVALID_IDEMPOTENCY_KEY", "Invalid idempotency key")
        key = json.dumps([body.run_id, idempotency])
        existing = self.deliveries.get(key)
        if existing is not None:
            previous, result = existing
            if previous != fingerprint:
                raise ApiError(409, "IDEMPOTENCY_CONFLICT", "Key already used for another request")
            if isinstance(result, tuple):
                raise ApiError(*result)
            return result
        if key in self.pending:
            raise ApiError(409, "REQUEST_IN_PROGRESS", "The same request is still running")
        self.pending.add(key)
        # Retain a fail-closed result even if the client cancels while the provider runs.
        outcome: Outcome | None = (502, "USAGE_UNAVAILABLE", "Provider outcome is unavailable")
        try:
            outcome = await self.call(body, model, fingerprint)
            return outcome
        except ApiError as exc:
            outcome = (
                None
                if exc.code in {"PROVIDER_BUSY", "RATE_LIMITED"}
                else (exc.status_code, exc.code, exc.message)
            )
            raise
        finally:
            if outcome is not None:
                self.deliveries.put(key, (fingerprint, outcome))
            self.pending.remove(key)

    async def call(self, body: LlmChatRequest, model: str, key: str) -> LlmChatResponse:
        if len(body.messages) > 32 or body.max_tokens > 8000:
            raise ApiError(422, "INVALID_LIMIT", "Request exceeds Tools message or output bounds")
        try:
            prompt = messages(body)
            size = sum(len(m["content"].encode()) + 8 for m in prompt) + 64
        except (ValueError, RecursionError):
            raise ApiError(422, "INVALID_SCHEMA", "Invalid structured response schema") from None
        if size > 128_000:
            raise ApiError(422, "INVALID_LIMIT", "Prompt exceeds the Tools byte limit")
        if body.temperature == 0:
            cached = self.cache.get(key)
            cache_metric("llm", cached is not None)
            if cached is not None:
                return cached.model_copy(
                    update={
                        "tokens_in": 0,
                        "tokens_out": 0,
                        "cost_usd": 0,
                        "latency_ms": 0,
                        "cache_hit": True,
                    }
                )
        # Keep byte-size validation separate from the token reservation. Settle against
        # provider-reported tokens and cost, including the per-action cap.
        estimated_input = (size + 2) // 3
        price = self.provider.price(model)
        hold = Charge(
            steps=1,
            tokens=estimated_input + body.max_tokens,
            cost=estimated_input * price.input + body.max_tokens * price.output,
        )
        start = monotonic()
        try:
            async with asyncio.timeout(SLOT_WAIT_SECONDS):
                await self.slots.acquire()
        except TimeoutError:
            raise ApiError(429, "PROVIDER_BUSY", "Gemini concurrency limit reached") from None
        try:
            self.rate.check(self.models.rpm)
            self.ledger.reserve(body.run_id, hold, llm=True)
            self.rate.record()
            result = await self.provider.complete(model, body)
        finally:
            self.slots.release()
        if (
            type(result.tokens_in) is not int or type(result.tokens_out) is not int
            or min(result.tokens_in, result.tokens_out) < 0
            or not math.isfinite(result.cost) or result.cost <= 0
        ):  # fmt: skip
            raise ApiError(502, "USAGE_UNAVAILABLE", "Provider usage or price is unavailable")
        if not result.content.strip() or len(result.content) > 128_000:
            raise ApiError(502, "PROVIDER_INVALID", "Provider returned an invalid message")
        TOKENS.labels(model, "in").inc(result.tokens_in)
        TOKENS.labels(model, "out").inc(result.tokens_out)
        COST.labels(model).inc(result.cost)
        self.ledger.settle(body.run_id, hold, Charge(
            steps=1, tokens=result.tokens_in + result.tokens_out, cost=result.cost,
        ))  # fmt: skip
        reply = LlmChatResponse(
            content=result.content, model=model, tokens_in=result.tokens_in,
            tokens_out=result.tokens_out,
            cost_usd=result.cost, latency_ms=int((monotonic() - start) * 1000), cache_hit=False,
        )  # fmt: skip
        if body.temperature == 0:
            self.cache.put(key, reply)
        return reply
