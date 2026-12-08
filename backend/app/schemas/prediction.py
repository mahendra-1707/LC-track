from datetime import datetime
from pydantic import BaseModel


class PredictionResponse(BaseModel):
    crossing_id: int
    crossing_name: str
    crossing_code: str
    current_status: str
    is_stale: bool
    last_reported_at: datetime | None = None
    estimated_wait_minutes: float | None = None
    expected_train_number: str | None = None
    expected_train_name: str | None = None
    estimated_closure_time: datetime | None = None
    estimated_opening_time: datetime | None = None
    confidence_level: str  # HIGH, MEDIUM, LOW
    prediction_source: str
    generated_at: datetime
    data_freshness: str
    explanation: str
