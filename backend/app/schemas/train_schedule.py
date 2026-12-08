from datetime import time, date
from pydantic import BaseModel, ConfigDict, Field, model_validator


class TrainScheduleCreate(BaseModel):
    train_id: int = Field(gt=0, description="ID of the train")
    station_id: int = Field(gt=0, description="ID of the station")
    arrival_time: time | None = Field(default=None, description="Arrival time at station")
    departure_time: time | None = Field(default=None, description="Departure time from station")
    day_offset: int = Field(default=0, ge=0, description="Day offset for midnight crossing")
    stop_sequence: int = Field(gt=0, description="Positive stop sequence order (1, 2, ...)")
    halt_duration_minutes: int | None = Field(default=0, description="Halt duration in minutes")
    is_scheduled_stop: bool = Field(default=True, description="Whether train has scheduled halt")
    is_verified: bool = Field(default=False, description="Whether timetable entry is officially verified")
    source_url: str | None = Field(default=None, max_length=255)
    verified_date: date | None = Field(default=None)

    @model_validator(mode="after")
    def validate_times(self):
        if self.arrival_time is None and self.departure_time is None:
            raise ValueError("At least one of arrival_time or departure_time must be provided")
        return self


class TrainScheduleResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    train_id: int
    station_id: int
    arrival_time: time | None
    departure_time: time | None
    day_offset: int
    stop_sequence: int
    halt_duration_minutes: int | None = 0
    is_scheduled_stop: bool = True
    is_verified: bool = False
    source_url: str | None = None
    verified_date: date | None = None
    train_number: str | None = None
    train_name: str | None = None
    station_name: str | None = None
    station_code: str | None = None
