from datetime import date
from pydantic import BaseModel, ConfigDict, Field, model_validator


class TrainCreate(BaseModel):
    train_number: str = Field(min_length=1, max_length=10)
    train_name: str = Field(min_length=2, max_length=150)
    source_station_id: int = Field(gt=0)
    destination_station_id: int = Field(gt=0)
    days_of_operation: str | None = Field(default=None, max_length=50)
    is_verified: bool = Field(default=False)
    source_url: str | None = Field(default=None, max_length=255)
    verified_date: date | None = Field(default=None)

    @model_validator(mode="after")
    def validate_stations(self):
        if self.source_station_id == self.destination_station_id:
            raise ValueError(
                "Source and destination stations must be different"
            )
        return self


class TrainResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    train_number: str
    train_name: str
    source_station_id: int
    destination_station_id: int
    days_of_operation: str | None = None
    is_verified: bool = False
    source_url: str | None = None
    verified_date: date | None = None
