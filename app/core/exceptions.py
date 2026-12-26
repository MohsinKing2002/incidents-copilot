from uuid import UUID


## Base class exception
class AppException(Exception):
    """Base exception for all custom application/domain errors."""


## Database & System exceptions
class DatabaseIntegrityError(AppException):
    """Raised when a database constraint (unique, foreign key, etc.) is violated."""

    def __init__(
        self, message: str = "Database constraint violation or duplicate entry"
    ):
        super().__init__(message)


class DatabaseOperationError(AppException):
    """Raised when a general SQLAlchemy database error occurs."""

    def __init__(
        self, message: str = "A database error occurred while processing the request"
    ):
        super().__init__(message)


class InternalServerError(AppException):
    """Raised when an unexpected internal error occurs."""

    def __init__(self, message: str = "An unexpected internal server error occurred"):
        super().__init__(message)


## Incident-related exceptions
class IncidentNotFoundError(AppException):
    """Raised when the requested incident does not exist."""

    def __init__(self, incident_id: UUID):
        self.incident_id = incident_id

        super().__init__(f"Incident with ID '{incident_id}' was not found")


class InvalidIncidentTransitionError(AppException):
    """Raised when user tries to update invalid status"""

    def __init__(self, current_status: str, requested_status: str):
        self.current_status = current_status
        self.requested_status = requested_status

        super().__init__(
            f"Cannot transition incident from "
            f"'{current_status}' to '{requested_status}'"
        )


## User-related exceptions
class UserAlreadyExistsError(AppException):
    """Raised when a user with the same email already exists"""

    def __init__(self, email: str):
        self.email = email

        super().__init__(f"User with email '{email}' already exists")


class UserNotFoundError(AppException):
    """Raised when a user is not found"""

    def __init__(self, user_id: UUID | None = None, email: str | None = None):
        self.user_id = user_id
        self.email = email

        if user_id:
            super().__init__(f"User with ID '{user_id}' not found")
        else:
            super().__init__(f"User with email '{email}' not found")


## user-auth exceptions = Authentication
class InvalidCredentialsError(AppException):
    """Raised when user credentials are invalid"""

    def __init__(self):
        super().__init__("Invalid email or password")


## user-Invalid-permission exceptions = Authorization
class InsufficientPermissionError(AppException):
    """Raised when user doesn't have sufficient permissions"""

    def __init__(self):
        super().__init__("You don't have permission to perform this action")
