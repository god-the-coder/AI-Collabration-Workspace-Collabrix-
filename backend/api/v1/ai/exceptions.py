"""Domain-specific exceptions for the provider-independent AI layer."""


class AIError(Exception):
    """Base exception for all AI layer errors."""


class AIConfigurationError(AIError):
    """Raised when AI provider configuration or credentials are missing/invalid."""


class AITimeoutError(AIError):
    """Raised when an AI provider request times out."""


class AIProviderError(AIError):
    """Raised when an upstream AI provider returns an error or invalid response."""

    def __init__(self, message: str, status_code: int | None = None):
        super().__init__(message)
        self.status_code = status_code
