from __future__ import annotations

import logging
import time
from concurrent.futures import ThreadPoolExecutor
from typing import TypeVar

from google import genai
from google.genai import types
from pydantic import BaseModel

from app.config import settings

logger = logging.getLogger(__name__)
T = TypeVar("T", bound=BaseModel)


def _strip_unsupported_schema_keys(node):
    """Ensure Pydantic JSON schema stays clean for Gemini structured output."""
    if isinstance(node, dict):
        cleaned = {}
        for k, v in node.items():
            if k in ("$schema", "title", "default"):
                continue
            cleaned[k] = _strip_unsupported_schema_keys(v)
        return cleaned
    if isinstance(node, list):
        return [_strip_unsupported_schema_keys(item) for item in node]
    return node


def _resolve_refs(schema: dict) -> dict:
    """Inline $defs/$ref so nested Pydantic models work smoothly in JSON schema."""
    defs = schema.get("$defs", {})

    def _expand(node):
        if isinstance(node, dict):
            if "$ref" in node:
                ref_name = node["$ref"].split("/")[-1]
                target = defs.get(ref_name, {})
                merged = {**target, **{k: v for k, v in node.items() if k != "$ref"}}
                return _expand(merged)
            return {
                k: _expand(v)
                for k, v in node.items()
                if k not in ("$defs", "$schema", "title", "default")
            }
        if isinstance(node, list):
            return [_expand(item) for item in node]
        return node

    return _expand(schema)


class GeminiService:
    """Wrapper over google-genai Interactions & Embeddings APIs with resilient model fallback."""

    def __init__(self) -> None:
        self.client = genai.Client(
            api_key=settings.gemini_api_key,
            http_options={"timeout": 60_000},
        )
        self.embedding_model = settings.gemini_embedding_model
        self.embedding_dim = settings.embedding_dim

    def embed_one(self, text: str, mode: str = "document") -> list[float]:
        if self.embedding_model == "gemini-embedding-2":
            prefix = (
                "task: search result | query: "
                if mode == "query"
                else "task: retrieval document | text: "
            )
            payload = f"{prefix}{text}"
            config = types.EmbedContentConfig(output_dimensionality=self.embedding_dim)
        else:
            payload = text
            task_type = "RETRIEVAL_QUERY" if mode == "query" else "RETRIEVAL_DOCUMENT"
            config = types.EmbedContentConfig(
                output_dimensionality=self.embedding_dim,
                task_type=task_type,
            )

        res = self.client.models.embed_content(
            model=self.embedding_model,
            contents=payload,
            config=config,
        )
        return list(res.embeddings[0].values)

    def embed_batch(self, texts: list[str], mode: str = "document") -> list[list[float]]:
        if not texts:
            return []
        with ThreadPoolExecutor(max_workers=4) as pool:
            return list(pool.map(lambda t: self.embed_one(t, mode=mode), texts))

    def generate_structured(
        self,
        prompt: str,
        schema: type[T],
        system_instruction: str = "",
        prefer_fast: bool = False,
        temperature: float = 0.0,
    ) -> tuple[T, str]:
        candidates = list(settings.fallback_model_list)
        if prefer_fast and settings.gemini_fast_model in candidates:
            candidates.remove(settings.gemini_fast_model)
            candidates.insert(0, settings.gemini_fast_model)
        elif prefer_fast:
            candidates.insert(0, settings.gemini_fast_model)

        json_schema = _resolve_refs(schema.model_json_schema())
        last_err: Exception | None = None

        for model_name in candidates:
            for attempt in range(2):
                try:
                    gen_config: dict = {"temperature": temperature}
                    if "lite" not in model_name:
                        gen_config["thinking_level"] = "low"
                    kwargs: dict = {
                        "model": model_name,
                        "input": prompt,
                        "response_format": {
                            "type": "text",
                            "mime_type": "application/json",
                            "schema": json_schema,
                        },
                        "generation_config": gen_config,
                        "store": False,
                    }
                    if system_instruction:
                        kwargs["system_instruction"] = system_instruction

                    interaction = self.client.interactions.create(**kwargs)
                    raw_text = interaction.output_text
                    if not raw_text:
                        raise ValueError(f"Empty output_text from {model_name}")
                    parsed = schema.model_validate_json(raw_text)
                    return parsed, model_name
                except Exception as exc:
                    last_err = exc
                    logger.warning(
                        "Gemini call failed (model=%s, attempt=%s): %s",
                        model_name,
                        attempt + 1,
                        exc,
                    )
                    err_str = str(exc)
                    if "429" in err_str and "limit: 0" in err_str:
                        break
                    time.sleep(0.5 * (attempt + 1))

        raise RuntimeError(f"All Gemini models failed: {last_err}")


gemini_service = GeminiService()
