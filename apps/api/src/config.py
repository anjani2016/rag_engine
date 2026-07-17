"""Application configuration loaded from environment."""

from functools import lru_cache
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_API_ROOT = Path(__file__).resolve().parents[1]
_REPO_ROOT = _API_ROOT.parents[1]

DOC_TYPES = ("admin", "quotations", "datasheets", "reports")


class Settings(BaseSettings):
    """Runtime settings for the FastAPI RAG service."""

    model_config = SettingsConfigDict(
        env_file=str(_REPO_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    ollama_base_url: str = "http://127.0.0.1:11434"
    ollama_chat_model: str = "qwen2.5:3b"
    ollama_embed_model: str = "nomic-embed-text"

    api_host: str = "0.0.0.0"
    api_port: int = 8000
    cors_origins: str = "http://localhost:3000"

    chroma_persist_dir: Path = _REPO_ROOT / "data" / "processed" / "chroma"
    projects_dir: Path = _REPO_ROOT / "data" / "raw" / "projects"

    chunk_size: int = Field(default=900, ge=200, le=4000)
    chunk_overlap: int = Field(default=150, ge=0, le=1000)
    top_k: int = Field(default=5, ge=1, le=20)
    analysis_top_k: int = Field(default=10, ge=1, le=20)
    max_upload_mb: int = Field(default=50, ge=1, le=200)
    allowed_extensions: str = ".pdf,.md,.txt,.docx"

    @field_validator("chunk_overlap")
    @classmethod
    def overlap_less_than_size(cls, value: int, info: object) -> int:
        """Ensure overlap stays below chunk size when both are set."""
        data = getattr(info, "data", {}) or {}
        chunk_size = data.get("chunk_size", 900)
        if value >= chunk_size:
            raise ValueError("chunk_overlap must be smaller than chunk_size")
        return value

    @property
    def cors_origin_list(self) -> list[str]:
        """Parse CORS origins from a comma-separated string."""
        return [item.strip() for item in self.cors_origins.split(",") if item.strip()]

    @property
    def allowed_extension_set(self) -> set[str]:
        """Normalize allowed file extensions to a lowercase set."""
        return {
            ext.strip().lower() if ext.strip().startswith(".") else f".{ext.strip().lower()}"
            for ext in self.allowed_extensions.split(",")
            if ext.strip()
        }

    @property
    def max_upload_bytes(self) -> int:
        """Maximum upload size in bytes."""
        return self.max_upload_mb * 1024 * 1024


@lru_cache
def get_settings() -> Settings:
    """Return cached settings instance."""
    return Settings()
