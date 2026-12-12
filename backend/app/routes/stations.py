
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import cast, func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from geoalchemy2 import Geometry
from geoalchemy2.elements import WKTElement

from app.database.connection import get_db
from app.models import Station
from app.schemas.station import StationCreate, StationResponse


router = APIRouter(
    prefix="/api/stations",
    tags=["Stations"]
)


@router.post("/", response_model=StationResponse, status_code=status.HTTP_201_CREATED)
def create_station(
    station_data: StationCreate,
    db: Session = Depends(get_db)
):
    # Check whether station code already exists
    existing_station = db.query(Station).filter(
        Station.station_code == station_data.station_code
    ).first()

    if existing_station:
        raise HTTPException(
            status_code=409,
            detail="Station code already exists"
        )

    # Convert latitude and longitude into a PostGIS point
    location = WKTElement(
        f"POINT({station_data.longitude} {station_data.latitude})",
        srid=4326
    )

    new_station = Station(
        name=station_data.name,
        station_code=station_data.station_code.upper(),
        location=location
    )

    try:
        db.add(new_station)
        db.commit()
        db.refresh(new_station)

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Could not create station. Check for duplicate station code."
        )

    return StationResponse(
        id=new_station.id,
        name=new_station.name,
        station_code=new_station.station_code,
        latitude=station_data.latitude,
        longitude=station_data.longitude
    )


@router.get("", response_model=list[StationResponse], include_in_schema=False)
@router.get("/", response_model=list[StationResponse])
def get_stations(db: Session = Depends(get_db)):
    # Extract coordinates from the PostGIS geography column
    latitude = func.ST_Y(
        cast(Station.location, Geometry)
    ).label("latitude")

    longitude = func.ST_X(
        cast(Station.location, Geometry)
    ).label("longitude")

    results = db.query(
        Station,
        latitude,
        longitude
    ).order_by(Station.id).all()

    return [
        StationResponse(
            id=station.id,
            name=station.name,
            station_code=station.station_code,
            latitude=lat,
            longitude=lon
        )
        for station, lat, lon in results
    ]
