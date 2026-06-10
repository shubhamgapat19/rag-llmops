"""Custom exceptions for the application.

Each exception maps to a specific HTTP status code.
The API layer catches these and returns proper error responses.
"""


class AppException(Exception):
    """Base exception for all application errors."""

    def __init__(self, message: str, code: str = "INTERNAL_ERROR"):
        self.message = message
        self.code = code
        super().__init__(message)


# --- Client Errors (4xx) ---


class ValidationError(AppException):
    """Invalid input from the user (400)."""

    def __init__(self, message: str):
        super().__init__(message, code="VALIDATION_ERROR")


class UnauthorizedError(AppException):
    """Missing or invalid API key (401)."""

    def __init__(self, message: str = "Invalid or missing API key"):
        super().__init__(message, code="UNAUTHORIZED")


class NotFoundError(AppException):
    """Resource not found (404)."""

    def __init__(self, resource: str, resource_id: str):
        message = f"{resource} with id '{resource_id}' not found"
        super().__init__(message, code="NOT_FOUND")


class DuplicateError(AppException):
    """Resource already exists (409)."""

    def __init__(self, message: str):
        super().__init__(message, code="DUPLICATE")


class FileTooLargeError(AppException):
    """Uploaded file exceeds size limit (413)."""

    def __init__(self, message: str = "File exceeds maximum allowed size"):
        super().__init__(message, code="FILE_TOO_LARGE")


class RateLimitError(AppException):
    """Too many requests (429)."""

    def __init__(self, message: str = "Rate limit exceeded. Please try again later."):
        super().__init__(message, code="RATE_LIMITED")


class GuardrailError(AppException):
    """Input blocked by guardrails (400)."""

    def __init__(self, message: str):
        super().__init__(message, code="GUARDRAIL_BLOCKED")


# --- Server Errors (5xx) ---


class ServiceUnavailableError(AppException):
    """External service is down (503)."""

    def __init__(self, service: str):
        message = f"Service unavailable: {service}"
        super().__init__(message, code="SERVICE_UNAVAILABLE")


class AllModelsDownError(ServiceUnavailableError):
    """All LLM models are unavailable."""

    def __init__(self, message: str = "All LLM models are currently unavailable"):
        AppException.__init__(self, message, code="SERVICE_UNAVAILABLE")


# --- LLMOps Specific ---


class GuardrailError(AppException):
    """Guardrail blocked the request (400)."""

    def __init__(self, reason: str):
        message = f"Request blocked by guardrail: {reason}"
        super().__init__(message, code="GUARDRAIL_BLOCKED")


class PromptNotFoundError(NotFoundError):
    """Active prompt version not found."""

    def __init__(self, prompt_name: str):
        super().__init__(resource="Prompt", resource_id=prompt_name)
