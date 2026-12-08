
from pydantic import BaseModel, ConfigDict, Field


class StationCreate(BaseModel):
    name: str = Field(min_length=2, max_length=150)
    station_code: str = Field(min_length=2, max_length=10)
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)


class StationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    station_code: str
    latitude: float
    longitude: float
