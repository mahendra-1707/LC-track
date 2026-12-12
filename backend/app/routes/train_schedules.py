from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.database.connection import get_db
from app.models.train_schedule import TrainSchedule
from app.models.train import Train
from app.models.station import Station
from app.schemas.train_schedule import TrainScheduleCreate, TrainScheduleResponse

router = APIRouter(prefix="/api/schedules", tags=["Train Schedules"])


def format_schedule_response(schedule: TrainSchedule) -> TrainScheduleResponse:
    return TrainScheduleResponse(
        id=schedule.id,
        train_id=schedule.train_id,
        station_id=schedule.station_id,
        arrival_time=schedule.arrival_time,
        departure_time=schedule.departure_time,
        day_offset=schedule.day_offset,
        stop_sequence=schedule.stop_sequence,
        halt_duration_minutes=schedule.halt_duration_minutes,
        is_scheduled_stop=schedule.is_scheduled_stop,
        is_verified=schedule.is_verified,
        source_url=schedule.source_url,
        verified_date=schedule.verified_date,
        train_number=schedule.train.train_number if schedule.train else None,
        train_name=schedule.train.train_name if schedule.train else None,
        station_name=schedule.station.name if schedule.station else None,
        station_code=schedule.station.station_code if schedule.station else None,
    )


@router.post("/", response_model=TrainScheduleResponse, status_code=status.HTTP_201_CREATED)
def create_schedule(
    schedule_data: TrainScheduleCreate,
    db: Session = Depends(get_db)
):
    # Verify train exists
    train = db.query(Train).filter(Train.id == schedule_data.train_id).first()
    if not train:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Train with ID {schedule_data.train_id} not found"
        )

    # Verify station exists
    station = db.query(Station).filter(Station.id == schedule_data.station_id).first()
    if not station:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Station with ID {schedule_data.station_id} not found"
        )

    # Check for existing schedule for this train and station
    existing = db.query(TrainSchedule).filter(
        TrainSchedule.train_id == schedule_data.train_id,
        TrainSchedule.station_id == schedule_data.station_id
    ).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Schedule entry already exists for Train {train.train_number} at Station {station.station_code}"
        )

    new_schedule = TrainSchedule(
        train_id=schedule_data.train_id,
        station_id=schedule_data.station_id,
        arrival_time=schedule_data.arrival_time,
        departure_time=schedule_data.departure_time,
        day_offset=schedule_data.day_offset,
        stop_sequence=schedule_data.stop_sequence,
        halt_duration_minutes=schedule_data.halt_duration_minutes,
        is_scheduled_stop=schedule_data.is_scheduled_stop,
        is_verified=schedule_data.is_verified,
        source_url=schedule_data.source_url,
        verified_date=schedule_data.verified_date,
    )

    try:
        db.add(new_schedule)
        db.commit()
        db.refresh(new_schedule)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Could not save schedule. Check unique constraints."
        )

    return format_schedule_response(new_schedule)


@router.get("", response_model=list[TrainScheduleResponse], include_in_schema=False)
@router.get("/", response_model=list[TrainScheduleResponse])
def get_all_schedules(
    verified_only: bool = False,
    db: Session = Depends(get_db)
):
    query = db.query(TrainSchedule)
    if verified_only:
        query = query.filter(TrainSchedule.is_verified == True)
    schedules = query.order_by(
        TrainSchedule.train_id,
        TrainSchedule.day_offset,
        TrainSchedule.stop_sequence
    ).all()
    return [format_schedule_response(s) for s in schedules]


@router.get("/{schedule_id}", response_model=TrainScheduleResponse)
def get_schedule_by_id(schedule_id: int, db: Session = Depends(get_db)):
    schedule = db.query(TrainSchedule).filter(TrainSchedule.id == schedule_id).first()
    if not schedule:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Schedule entry not found"
        )
    return format_schedule_response(schedule)


@router.get("/train/{train_id}", response_model=list[TrainScheduleResponse])
def get_schedules_for_train(train_id: int, db: Session = Depends(get_db)):
    train = db.query(Train).filter(Train.id == train_id).first()
    if not train:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Train with ID {train_id} not found"
        )

    schedules = db.query(TrainSchedule).filter(
        TrainSchedule.train_id == train_id
    ).order_by(TrainSchedule.stop_sequence).all()

    return [format_schedule_response(s) for s in schedules]


@router.get("/station/{station_id}", response_model=list[TrainScheduleResponse])
def get_schedules_for_station(station_id: int, db: Session = Depends(get_db)):
    station = db.query(Station).filter(Station.id == station_id).first()
    if not station:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Station with ID {station_id} not found"
        )

    schedules = db.query(TrainSchedule).filter(
        TrainSchedule.station_id == station_id
    ).order_by(TrainSchedule.arrival_time).all()

    return [format_schedule_response(s) for s in schedules]
