from uuid import UUID


## Incident-related exceptions
class IncidentNotFoundError(Exception):
    """Raised when the requested incident does not exist."""

    def __init__(self, incident_id: UUID):
        self.incident_id = incident_id

        super().__init__(f"Incident with ID '{incident_id}' was not found")


class InvalidIncidentTransitionError(Exception):
    """Raised when user tries to update invalid status"""

    def __init__(self, current_status: str, requested_status: str):
        self.current_status = current_status
        self.requested_status = requested_status

        super().__init__(
            f"Cannot transition incident from "
            f"'{current_status}' to '{requested_status}'"
        )


## User-related exceptions
class UserAlreadyExistsError(Exception):
    """Raised when a user with the same email already exists"""

    def __init__(self, email: str):
        self.email = email

        super().__init__(f"User with email '{email}' already exists")


class UserNotFoundError(Exception):
    """Raised when a user is not found"""

    def __init__(self, user_id: UUID | None = None, email: str | None = None):
        self.user_id = user_id
        self.email = email

        if user_id:
            super().__init__(f"User with ID '{user_id}' not found")
        else:
            super().__init__(f"User with email '{email}' not found")


## user-auth exceptions = Authentication
class InvalidCredentialsError(Exception):
    """Raised when user credentials are invalid"""

    def __init__(self):
        super().__init__("Invalid email or password")


## user-Invalid-permission exceptions = Authorization
class InsufficientPermissionError(Exception):
    """Raised when user doesn't have sufficient permissions"""

    def __init__(self):
        super().__init__("You don't have permission to perform this action")
