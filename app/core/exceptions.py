from uuid import UUID


class IncidentNotFoundError(Exception):
    """Raised when the requested incident does not exist."""

    def __init__(self, incident_id: UUID):
        self.incident_id = incident_id

        super().__init__(f"Incident with ID '{incident_id}' was not found")
