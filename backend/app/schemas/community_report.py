from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field, field_validator


class CommunityReportCreate(BaseModel):
    crossing_id: int = Field(gt=0, description="ID of the crossing")
    reported_status: str = Field(description="Must be 'OPEN' or 'CLOSED'")
    description: str | None = Field(default=None, max_length=500, description="Optional commuter note")
    reported_at: datetime | None = Field(default=None, description="Optional report timestamp")

    @field_validator("reported_status")
    @classmethod
    def validate_status(cls, v: str) -> str:
        cleaned = v.strip().upper()
        if cleaned not in ("OPEN", "CLOSED"):
            raise ValueError("reported_status must be either 'OPEN' or 'CLOSED'")
        return cleaned


class CommunityReportResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    crossing_id: int
    crossing_name: str | None = None
    crossing_code: str | None = None
    reported_status: str
    reported_at: datetime
    description: str | None = None
    source: str = "COMMUNITY"
    is_verified: bool = False
    disclaimer: str = "Community-provided report (unverified). Informational only."
