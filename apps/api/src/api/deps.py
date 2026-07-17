"""FastAPI dependency wiring."""

from functools import lru_cache

from src.adapters.chroma_store import ChromaStore
from src.adapters.ollama_client import OllamaClient
from src.config import Settings, get_settings
from src.services.rag_service import RagService, ensure_data_dirs


@lru_cache
def get_ollama() -> OllamaClient:
    """Build a shared Ollama client."""
    settings = get_settings()
    return OllamaClient(
        base_url=settings.ollama_base_url,
        chat_model=settings.ollama_chat_model,
        embed_model=settings.ollama_embed_model,
    )


@lru_cache
def get_store() -> ChromaStore:
    """Build a shared Chroma store."""
    settings = get_settings()
    ensure_data_dirs(settings)
    return ChromaStore(settings.chroma_persist_dir)


def get_rag_service() -> RagService:
    """Compose the RAG application service."""
    settings = get_settings()
    return RagService(settings=settings, ollama=get_ollama(), store=get_store())


def get_app_settings() -> Settings:
    """Expose settings for route handlers."""
    return get_settings()
