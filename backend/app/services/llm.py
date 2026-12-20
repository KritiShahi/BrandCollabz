"""One interface for every model provider. Ollama and OpenAI share a client,
because Ollama offers an OpenAI-compatible endpoint."""

import logging
import re
from collections.abc import Iterator
from functools import lru_cache
from typing import Protocol, TypeVar

from openai import OpenAI, OpenAIError
from pydantic import BaseModel, ValidationError

from app.config import Settings, get_settings

log = logging.getLogger(__name__)
T = TypeVar("T", bound=BaseModel)


class LLMError(RuntimeError):
    """The model could not be reached or did not return usable output."""


class LLM(Protocol):
    name: str

    def extract(self, system: str, user: str, schema: type[T]) -> T: ...
    def stream(self, system: str, user: str) -> Iterator[str]: ...
    def embed(self, texts: list[str]) -> list[list[float]] | None: ...


def strict_schema(schema: type[BaseModel]) -> dict:
    """OpenAI's strict mode needs every field required and no extra ones."""

    def tighten(node: object) -> object:
        if isinstance(node, dict):
            node = {k: tighten(v) for k, v in node.items() if k not in ("default", "title")}
            if node.get("type") == "object" and "properties" in node:
                node["required"] = list(node["properties"])
                node["additionalProperties"] = False
            return node
        return [tighten(v) for v in node] if isinstance(node, list) else node

    return tighten(schema.model_json_schema())  # type: ignore[return-value]


class ChatLLM:
    def __init__(self, settings: Settings) -> None:
        local = settings.llm_provider == "ollama"
        if not local and not settings.llm_api_key:
            raise LLMError("LLM_API_KEY is not set on the server.")
        self.model = settings.llm_model
        self.embedding_model = settings.embedding_model or (
            "nomic-embed-text" if local else "text-embedding-3-small"
        )
        self.name = f"{settings.llm_provider}:{self.model}"
        self.client = OpenAI(
            base_url="http://localhost:11434/v1" if local else None,
            api_key=settings.llm_api_key or "ollama",
            timeout=90 if local else 30,
            max_retries=1,
        )

    def extract(self, system: str, user: str, schema: type[T]) -> T:
        messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
        response_format = {
            "type": "json_schema",
            "json_schema": {"name": schema.__name__, "strict": True, "schema": strict_schema(schema)},
        }
        for attempt in (1, 2):
            try:
                reply = self.client.chat.completions.create(
                    model=self.model, messages=messages, response_format=response_format, temperature=0
                )
            except OpenAIError as error:
                log.warning("LLM request failed: %s", type(error).__name__)
                raise LLMError("The AI model isn't available right now. Try again shortly.") from error
            try:
                return schema.model_validate_json(reply.choices[0].message.content or "")
            except ValidationError:
                log.warning("LLM returned invalid %s on attempt %d", schema.__name__, attempt)
        raise LLMError("The AI model returned something we couldn't read. Try again.")

    def stream(self, system: str, user: str) -> Iterator[str]:
        try:
            chunks = self.client.chat.completions.create(
                model=self.model,
                messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
                temperature=0.4,
                stream=True,
            )
            for chunk in chunks:
                if chunk.choices and chunk.choices[0].delta.content:
                    yield chunk.choices[0].delta.content
        except OpenAIError as error:
            log.warning("LLM stream failed: %s", type(error).__name__)
            raise LLMError("The AI model isn't available right now. Try again shortly.") from error

    def embed(self, texts: list[str]) -> list[list[float]] | None:
        try:
            result = self.client.embeddings.create(model=self.embedding_model, input=texts)
        except OpenAIError as error:
            log.warning("Embedding failed, matching on categories only: %s", type(error).__name__)
            return None
        return [row.embedding for row in result.data]


class StubLLM:
    """Keyword rules for tests. Makes no network calls."""

    name = "stub"

    def extract(self, system: str, user: str, schema: type[T]) -> T:
        from app.agents.intake import RawOffer
        from app.agents.interpreter import RawReading

        text = user.split("<message>")[-1].split("</message>")[0]
        money = [int(v.replace(",", "")) for v in re.findall(r"\$(\d[\d,]*)", text)]
        if schema is RawOffer:
            return schema(
                brand="GlowUp", product="serum", category="Skincare", goal="awareness",
                budget=money[0] if money else None,
                deliverables=[{"format": "Instagram reel", "count": 2}],
                deadline=None, audience="Women 18-34, US", open_to_bonus="bonus" in text,
            )
        assert schema is RawReading
        low = text.lower()
        refuses = "not a fit" in low
        different = bool(money) or "instead" in low
        asks = "?" in text
        agrees = not (refuses or different or asks) and ("happy to" in low or "sounds" in low)
        intent = (
            "DECLINE" if refuses else "COUNTEROFFER" if different else "CLARIFICATION" if asks else "ACCEPT"
        )
        preferences = []
        if "creative control" in low:
            preferences.append({"key": "creative_control", "quote": "creative control"})
        return schema(
            refuses=refuses, wants_different_terms=different, asks_question=asks, agrees=agrees,
            intent=intent, clarity="unclear" if not (refuses or different or asks or agrees) else "clear",
            requested_fee=max(money) if money else None, requested_deliverables=[],
            objections=[{"kind": "compensation", "quote": "rate"}] if "rate" in low else [],
            questions=[text.strip()] if asks else [], preferences=preferences,
            future_interest_quote="future" if "future" in low else None,
        )

    def stream(self, system: str, user: str) -> Iterator[str]:
        yield "Hi there, "
        yield "thanks for your message. The details are in the offer we sent."

    def embed(self, texts: list[str]) -> list[list[float]] | None:
        return None


@lru_cache
def get_llm() -> LLM:
    settings = get_settings()
    return StubLLM() if settings.llm_provider == "stub" else ChatLLM(settings)
