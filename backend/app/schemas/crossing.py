from datetime import date
from pydantic import BaseModel, ConfigDict, Field


class CrossingCreate(BaseModel):
    name: str = Field(min_length=2, max_length=150)
    crossing_code: str = Field(min_length=2, max_length=30)
    station_id: int = Field(gt=0)
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    operational_status: str = Field(default="ACTIVE_LC", max_length=50)
    railway_division: str | None = Field(default=None, max_length=100)
    is_verified: bool = Field(default=False)
    source_url: str | None = Field(default=None, max_length=255)
    verified_date: date | None = Field(default=None)


class CrossingResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    crossing_code: str
    station_id: int
    latitude: float
    longitude: float
    is_active: bool
    operational_status: str = "ACTIVE_LC"
    railway_division: str | None = None
    is_verified: bool = False
    source_url: str | None = None
    verified_date: date | None = None
