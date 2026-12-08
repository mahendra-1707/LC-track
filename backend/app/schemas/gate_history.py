from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field, model_validator


class GateHistoryCreate(BaseModel):
    crossing_id: int = Field(gt=0, description="ID of the crossing")
    train_id: int | None = Field(default=None, description="Optional ID of associated train")
    closed_at: datetime = Field(description="Timestamp when gate was closed")
    train_passed_at: datetime | None = Field(default=None, description="Timestamp when train passed")
    opened_at: datetime | None = Field(default=None, description="Timestamp when gate was reopened")
    source: str = Field(default="SYSTEM", max_length=30, description="Data source")

    @model_validator(mode="after")
    def validate_timestamps(self):
        if self.train_passed_at and self.train_passed_at < self.closed_at:
            raise ValueError("train_passed_at cannot be earlier than closed_at")
        if self.opened_at and self.opened_at < self.closed_at:
            raise ValueError("opened_at cannot be earlier than closed_at")
        if self.opened_at and self.train_passed_at and self.opened_at < self.train_passed_at:
            raise ValueError("opened_at cannot be earlier than train_passed_at")
        return self


class GateHistoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    crossing_id: int
    train_id: int | None
    train_number: str | None = None
    train_name: str | None = None
    closed_at: datetime
    train_passed_at: datetime | None
    opened_at: datetime | None
    closure_duration_minutes: float | None = None
    source: str
    created_at: datetime
