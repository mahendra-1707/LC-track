from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.database.connection import get_db
from app.models.crossing import Crossing
from app.models.train import Train
from app.models.gate_history import GateHistory
from app.schemas.gate_history import GateHistoryCreate, GateHistoryResponse

router = APIRouter(prefix="/api/gate-history", tags=["Gate History"])


def format_history_response(item: GateHistory) -> GateHistoryResponse:
    duration = None
    if item.closed_at and item.opened_at:
        duration = round((item.opened_at - item.closed_at).total_seconds() / 60.0, 1)

    return GateHistoryResponse(
        id=item.id,
        crossing_id=item.crossing_id,
        train_id=item.train_id,
        train_number=item.train.train_number if item.train else None,
        train_name=item.train.train_name if item.train else None,
        closed_at=item.closed_at,
        train_passed_at=item.train_passed_at,
        opened_at=item.opened_at,
        closure_duration_minutes=duration,
        source=item.source,
        created_at=item.created_at
    )


@router.post("/", response_model=GateHistoryResponse, status_code=status.HTTP_201_CREATED)
def create_gate_history(
    history_data: GateHistoryCreate,
    db: Session = Depends(get_db)
):
    crossing = db.query(Crossing).filter(Crossing.id == history_data.crossing_id).first()
    if not crossing:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Crossing with ID {history_data.crossing_id} not found"
        )

    if history_data.train_id:
        train = db.query(Train).filter(Train.id == history_data.train_id).first()
        if not train:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Train with ID {history_data.train_id} not found"
            )

    new_history = GateHistory(
        crossing_id=history_data.crossing_id,
        train_id=history_data.train_id,
        closed_at=history_data.closed_at,
        train_passed_at=history_data.train_passed_at,
        opened_at=history_data.opened_at,
        source=history_data.source.strip().upper()
    )

    try:
        db.add(new_history)
        db.commit()
        db.refresh(new_history)
    except IntegrityError as e:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid history data or constraint violation: {str(e.orig)}"
        )

    return format_history_response(new_history)


@router.get("/", response_model=list[GateHistoryResponse])
def get_all_gate_history(
    limit: int = 100,
    db: Session = Depends(get_db)
):
    records = db.query(GateHistory).order_by(GateHistory.closed_at.desc()).limit(limit).all()
    return [format_history_response(r) for r in records]


@router.get("/{crossing_id}", response_model=list[GateHistoryResponse])
def get_gate_history_for_crossing(
    crossing_id: int,
    limit: int = 50,
    db: Session = Depends(get_db)
):
    crossing = db.query(Crossing).filter(Crossing.id == crossing_id).first()
    if not crossing:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Crossing with ID {crossing_id} not found"
        )

    records = db.query(GateHistory).filter(
        GateHistory.crossing_id == crossing_id
    ).order_by(GateHistory.closed_at.desc()).limit(limit).all()

    return [format_history_response(r) for r in records]
