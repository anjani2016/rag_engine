"""HTTP client for local Ollama chat and embeddings."""

from __future__ import annotations

import logging
from typing import Sequence

import httpx

from src.exceptions import EmbeddingError, GenerationError

logger = logging.getLogger(__name__)


class OllamaClient:
    """Thin adapter around the Ollama HTTP API."""

    def __init__(self, base_url: str, chat_model: str, embed_model: str, timeout: float = 120.0):
        self.base_url = base_url.rstrip("/")
        self.chat_model = chat_model
        self.embed_model = embed_model
        self.timeout = timeout

    def is_reachable(self) -> bool:
        """Return True when the Ollama daemon responds."""
        try:
            with httpx.Client(timeout=5.0) as client:
                response = client.get(f"{self.base_url}/api/tags")
                return response.status_code == 200
        except httpx.HTTPError:
            logger.warning("Ollama is not reachable at %s", self.base_url, exc_info=True)
            return False

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        """Embed one or more texts with the configured embedding model."""
        vectors: list[list[float]] = []
        try:
            with httpx.Client(timeout=self.timeout) as client:
                for text in texts:
                    response = client.post(
                        f"{self.base_url}/api/embeddings",
                        json={"model": self.embed_model, "prompt": text},
                    )
                    response.raise_for_status()
                    payload = response.json()
                    embedding = payload.get("embedding")
                    if not embedding:
                        raise EmbeddingError("Ollama returned an empty embedding")
                    vectors.append(embedding)
        except EmbeddingError:
            raise
        except httpx.HTTPError as exc:
            logger.error("Embedding request failed", exc_info=True)
            raise EmbeddingError(f"Embedding failed: {exc}") from exc
        return vectors

    def chat(self, messages: list[dict[str, str]], temperature: float = 0.2) -> str:
        """Generate a completion from chat messages."""
        try:
            with httpx.Client(timeout=self.timeout) as client:
                response = client.post(
                    f"{self.base_url}/api/chat",
                    json={
                        "model": self.chat_model,
                        "messages": messages,
                        "stream": False,
                        "options": {"temperature": temperature},
                    },
                )
                response.raise_for_status()
                payload = response.json()
                content = payload.get("message", {}).get("content")
                if not content:
                    raise GenerationError("Ollama returned an empty chat response")
                return content.strip()
        except GenerationError:
            raise
        except httpx.HTTPError as exc:
            logger.error("Chat generation failed", exc_info=True)
            raise GenerationError(f"Generation failed: {exc}") from exc
