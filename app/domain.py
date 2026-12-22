from datetime import datetime, timezone
from enum import Enum
from pydantic import BaseModel, Field

class Severity(str, Enum):
    info = "info"
    warning = "warning"
    critical = "critical"

class EventIn(BaseModel):
    service: str = Field(min_length=2, max_length=100)
    source: str = Field(min_length=2, max_length=100)
    event_type: str = Field(min_length=2, max_length=100)
    severity: Severity
    message: str = Field(min_length=3, max_length=1000)
    correlation_key: str = Field(min_length=2, max_length=160)
    occurred_at: datetime | None = None
    attributes: dict = Field(default_factory=dict)
    def timestamp(self):
        value = self.occurred_at or datetime.now(timezone.utc)
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)

class IncidentStatus(str, Enum):
    open = "open"
    investigating = "investigating"
    mitigated = "mitigated"
    resolved = "resolved"

class ApprovalRequest(BaseModel):
    operator: str = Field(min_length=2, max_length=120)
    action: str
    reason: str = Field(min_length=8, max_length=500)

class ExecuteRequest(BaseModel):
    approval_token: str
    operator: str

class VerifyRequest(BaseModel):
    healthy: bool
    observed_note: str = Field(min_length=3, max_length=500)
