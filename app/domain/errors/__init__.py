"""Transport-independent failures; metadata is internal by default."""

from collections.abc import Mapping
from types import MappingProxyType
from typing import ClassVar


class AppError(Exception):
    code: ClassVar[str] = "APP_ERROR"
    message: ClassVar[str] = "The operation failed."
    retryable: ClassVar[bool] = False

    def __init__(self, *, metadata: Mapping[str, object] | None = None) -> None:
        super().__init__(self.message)
        self.metadata = MappingProxyType(dict(metadata or {}))


class DomainError(AppError):
    pass


class ApplicationError(AppError):
    pass


class InfrastructureError(AppError):
    pass


class ValidationError(DomainError):
    code = "VALIDATION_ERROR"
    message = "The supplied values are invalid."


class ResourceNotFoundError(ApplicationError):
    code = "RESOURCE_NOT_FOUND"
    message = "The resource was not found."


class ConflictError(ApplicationError):
    code = "CONFLICT"
    message = "The operation conflicts with the current state."


class ResourceAlreadyExistsError(ConflictError):
    code = "RESOURCE_ALREADY_EXISTS"
    message = "The resource already exists."


class InvalidStateError(ConflictError):
    code = "INVALID_STATE"
    message = "The resource is not in a state that permits this operation."


class AuthenticationError(ApplicationError):
    code = "AUTHENTICATION_REQUIRED"
    message = "Valid authentication is required."


class AuthorizationError(ApplicationError):
    code = "FORBIDDEN"
    message = "The operation is not permitted."


class RateLimitError(ApplicationError):
    code = "RATE_LIMITED"
    message = "Too many requests."
    retryable = True


class DatabaseError(InfrastructureError):
    code = "DATABASE_ERROR"


class DatabaseIntegrityError(DatabaseError):
    code = "DATABASE_INTEGRITY_ERROR"


class DatabaseUnavailableError(DatabaseError):
    code = "DATABASE_UNAVAILABLE"
    retryable = True
