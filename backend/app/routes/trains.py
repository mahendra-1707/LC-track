
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.database.connection import get_db
from app.models import Train, Station
from app.schemas.train import TrainCreate, TrainResponse

router = APIRouter(prefix="/api/trains", tags=["Trains"])


@router.post(
    "/",
    response_model=TrainResponse,
    status_code=status.HTTP_201_CREATED
)
def create_train(
    train_data: TrainCreate,
    db: Session = Depends(get_db)
):
    # Check source station
    source = db.query(Station).filter(
        Station.id == train_data.source_station_id
    ).first()

    if not source:
        raise HTTPException(
            status_code=404,
            detail="Source station not found"
        )

    # Check destination station
    destination = db.query(Station).filter(
        Station.id == train_data.destination_station_id
    ).first()

    if not destination:
        raise HTTPException(
            status_code=404,
            detail="Destination station not found"
        )

    # Check duplicate train number
    train_number = train_data.train_number.strip()

    existing = db.query(Train).filter(
        Train.train_number == train_number
    ).first()

    if existing:
        raise HTTPException(
            status_code=409,
            detail="Train number already exists"
        )

    new_train = Train(
        train_number=train_number,
        train_name=train_data.train_name.strip(),
        source_station_id=train_data.source_station_id,
        destination_station_id=train_data.destination_station_id,
        days_of_operation=train_data.days_of_operation,
        is_verified=train_data.is_verified,
        source_url=train_data.source_url,
        verified_date=train_data.verified_date,
    )

    try:
        db.add(new_train)
        db.commit()
        db.refresh(new_train)

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Could not create train. Check the train details."
        )

    return new_train


@router.get("", response_model=list[TrainResponse], include_in_schema=False)
@router.get("/", response_model=list[TrainResponse])
def get_trains(
    verified_only: bool = False,
    db: Session = Depends(get_db)
):
    query = db.query(Train)
    if verified_only:
        query = query.filter(Train.is_verified == True)
    return query.order_by(Train.id).all()


@router.get("/{train_id}", response_model=TrainResponse)
def get_train(train_id: int, db: Session = Depends(get_db)):
    train = db.query(Train).filter(
        Train.id == train_id
    ).first()

    if not train:
        raise HTTPException(
            status_code=404,
            detail="Train not found"
        )

    return train
