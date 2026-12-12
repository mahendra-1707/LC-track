
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import cast, func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from geoalchemy2 import Geometry
from geoalchemy2.elements import WKTElement

from app.database.connection import get_db
from app.models import Crossing, Station
from app.schemas.crossing import CrossingCreate, CrossingResponse


router = APIRouter(
    prefix="/api/crossings",
    tags=["Crossings"]
)


def crossing_response(crossing, latitude, longitude):
    return CrossingResponse(
        id=crossing.id,
        name=crossing.name,
        crossing_code=crossing.crossing_code,
        station_id=crossing.station_id,
        latitude=latitude,
        longitude=longitude,
        is_active=crossing.is_active,
        operational_status=crossing.operational_status,
        railway_division=crossing.railway_division,
        is_verified=crossing.is_verified,
        source_url=crossing.source_url,
        verified_date=crossing.verified_date,
    )


@router.post(
    "/",
    response_model=CrossingResponse,
    status_code=status.HTTP_201_CREATED
)
def create_crossing(
    crossing_data: CrossingCreate,
    db: Session = Depends(get_db)
):
    # Verify that the associated station exists
    station = db.query(Station).filter(
        Station.id == crossing_data.station_id
    ).first()

    if not station:
        raise HTTPException(
            status_code=404,
            detail="Station not found"
        )

    crossing_code = crossing_data.crossing_code.upper()

    # Prevent duplicate crossing codes
    existing_crossing = db.query(Crossing).filter(
        Crossing.crossing_code == crossing_code
    ).first()

    if existing_crossing:
        raise HTTPException(
            status_code=409,
            detail="Crossing code already exists"
        )

    # Convert coordinates into a PostGIS geography point
    location = WKTElement(
        f"POINT({crossing_data.longitude} {crossing_data.latitude})",
        srid=4326
    )

    new_crossing = Crossing(
        name=crossing_data.name,
        crossing_code=crossing_code,
        station_id=crossing_data.station_id,
        location=location,
        operational_status=crossing_data.operational_status,
        railway_division=crossing_data.railway_division,
        is_verified=crossing_data.is_verified,
        source_url=crossing_data.source_url,
        verified_date=crossing_data.verified_date,
    )

    try:
        db.add(new_crossing)
        db.commit()
        db.refresh(new_crossing)

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Could not create crossing. Check the crossing code and station."
        )

    return crossing_response(
        new_crossing,
        crossing_data.latitude,
        crossing_data.longitude
    )


@router.get("", response_model=list[CrossingResponse], include_in_schema=False)
@router.get("/", response_model=list[CrossingResponse])
def get_crossings(
    active_only: bool = False,
    verified_only: bool = False,
    db: Session = Depends(get_db)
):
    latitude = func.ST_Y(
        cast(Crossing.location, Geometry)
    ).label("latitude")

    longitude = func.ST_X(
        cast(Crossing.location, Geometry)
    ).label("longitude")

    query = db.query(
        Crossing,
        latitude,
        longitude
    )

    if active_only:
        query = query.filter(Crossing.is_active == True)
    if verified_only:
        query = query.filter(
            Crossing.is_verified == True,
            Crossing.operational_status != "TEST_RECORD"
        )

    results = query.order_by(Crossing.id).all()

    return [
        crossing_response(crossing, lat, lon)
        for crossing, lat, lon in results
    ]


@router.get("/{crossing_id}", response_model=CrossingResponse)
def get_crossing(
    crossing_id: int,
    db: Session = Depends(get_db)
):
    latitude = func.ST_Y(
        cast(Crossing.location, Geometry)
    ).label("latitude")

    longitude = func.ST_X(
        cast(Crossing.location, Geometry)
    ).label("longitude")

    result = db.query(
        Crossing,
        latitude,
        longitude
    ).filter(
        Crossing.id == crossing_id
    ).first()

    if not result:
        raise HTTPException(
            status_code=404,
            detail="Crossing not found"
        )

    crossing, lat, lon = result

    return crossing_response(crossing, lat, lon)
