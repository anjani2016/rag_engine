"""FastAPI entrypoint for the local RAG pilot."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from src.api.deps import get_app_settings, get_rag_service
from src.api.routes import router
from src.services.rag_service import ensure_data_dirs

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Ensure data directories exist at startup."""
    settings = get_app_settings()
    ensure_data_dirs(settings)
    logger.info(
        "RAG API ready | chat=%s embed=%s chroma=%s",
        settings.ollama_chat_model,
        settings.ollama_embed_model,
        settings.chroma_persist_dir,
    )
    # Touch service so Chroma initializes early
    get_rag_service()
    yield


def create_app() -> FastAPI:
    """Application factory."""
    settings = get_app_settings()
    app = FastAPI(
        title="rag_engine",
        description="Local RAG pilot for EPC bidding docs and engineering standards.",
        version="0.1.0",
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(router, prefix="/api")
    return app


app = create_app()


if __name__ == "__main__":
    settings = get_app_settings()
    uvicorn.run(
        "main:app",
        host=settings.api_host,
        port=settings.api_port,
        reload=True,
    )
