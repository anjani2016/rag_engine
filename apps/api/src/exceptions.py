"""Custom exception hierarchy for the RAG API."""


class RagEngineError(Exception):
    """Root exception for rag_engine."""


class ConfigurationError(RagEngineError):
    """Raised when required configuration is missing or invalid."""


class ValidationError(RagEngineError):
    """Raised when input fails schema or domain checks."""


class DocumentLoadError(RagEngineError):
    """Raised when a document cannot be read or parsed."""


class EmbeddingError(RagEngineError):
    """Raised when embedding generation fails."""


class GenerationError(RagEngineError):
    """Raised when the chat model fails to generate a response."""


class VectorStoreError(RagEngineError):
    """Raised when the vector store operation fails."""
