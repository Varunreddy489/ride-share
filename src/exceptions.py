from fastapi import HTTPException, status


class BaseException(HTTPException):
    """Base exception for the application."""

    def __init__(self, message: str, status_code: int = status.HTTP_400_BAD_REQUEST):
        """Initialize an application exception with a message and status."""
        self.message = message
        self.status_code = status_code
        super().__init__(status_code=status_code, detail=message)


class DuplicateResourceException(BaseException):
    """Exception raised when a duplicate resource is found."""

    def __init__(self, message: str):
        """Initialize a duplicate-resource exception."""
        super().__init__(message, status_code=status.HTTP_409_CONFLICT)


class ValidationException(BaseException):
    """Exception raised for validation errors."""

    def __init__(self, message: str):
        """Initialize a validation exception."""
        super().__init__(message, status_code=status.HTTP_422_UNPROCESSABLE_ENTITY)


class ResourceNotFoundException(BaseException):
    """Exception raised when a resource is not found."""

    def __init__(self, message: str):
        """Initialize a resource-not-found exception."""
        super().__init__(message, status_code=status.HTTP_404_NOT_FOUND)


class InvalidStateTransitionError(BaseException):
    """Exception raised when a resource is not found."""

    def __init__(self, message: str):
        """Initialize an invalid-state-transition exception."""
        super().__init__(message, status_code=status.HTTP_405_METHOD_NOT_ALLOWED)


class UnauthorizedException(BaseException):
    """Exception raised when a user is not authorized to perform an action."""

    def __init__(self, message: str):
        """Initialize an unauthorized exception."""
        super().__init__(message, status_code=status.HTTP_401_UNAUTHORIZED)


class ForbiddenException(BaseException):
    """Exception raised when a user is forbidden to perform an action."""

    def __init__(self, message: str):
        """Initialize a forbidden exception."""
        super().__init__(message, status_code=status.HTTP_403_FORBIDDEN)


class AuthenticationException(BaseException):
    """Exception raised when authentication fails."""

    def __init__(self, message: str):
        """Initialize an authentication exception."""
        super().__init__(message, status_code=status.HTTP_401_UNAUTHORIZED)
