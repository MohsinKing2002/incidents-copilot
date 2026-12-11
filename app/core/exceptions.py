from uuid import UUID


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
