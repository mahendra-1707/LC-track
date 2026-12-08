from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field
from app.models.gate_status import GateState


class GateStatusCreate(BaseModel):
    crossing_id: int = Field(gt=0, description="ID of the railway crossing")
    status: GateState = Field(description="Gate status: OPEN, CLOSED, or UNKNOWN")
    source: str = Field(default="OFFICIAL", max_length=30, description="Source of report (e.g., OFFICIAL, SENSOR, COMMUNITY)")
    is_verified: bool = Field(default=False, description="Whether status is officially verified")
    reported_at: datetime | None = Field(default=None, description="Timestamp of status observation")


class GateStatusResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    crossing_id: int
    status: GateState
    reported_at: datetime
    source: str
    is_verified: bool


class GateStatusCurrentResponse(BaseModel):
    crossing_id: int
    crossing_name: str | None = None
    crossing_code: str | None = None
    status: GateState
    raw_status: GateState
    is_stale: bool
    staleness_reason: str | None = None
    reported_at: datetime | None = None
    minutes_ago: float | None = None
    source: str
    is_verified: bool
