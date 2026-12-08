from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.models.crossing import Crossing
from app.models.gate_status import GateStatus, GateState
from app.schemas.gate_status import (
    GateStatusCreate,
    GateStatusResponse,
    GateStatusCurrentResponse
)
from app.services.schedule_gate_status import (
    build_station_schedule_summary,
    sync_all_crossings_from_schedules,
    sync_crossing_status_from_schedules,
)

router = APIRouter(prefix="/api/gate-status", tags=["Gate Status"])

# Staleness thresholds in minutes
CLOSED_STALE_MINUTES = 25.0
OPEN_STALE_MINUTES = 60.0


def compute_effective_status(
    crossing: Crossing,
    latest_status: GateStatus | None
) -> GateStatusCurrentResponse:
    if not latest_status:
        return GateStatusCurrentResponse(
            crossing_id=crossing.id,
            crossing_name=crossing.name,
            crossing_code=crossing.crossing_code,
            status=GateState.UNKNOWN,
            raw_status=GateState.UNKNOWN,
            is_stale=False,
            staleness_reason="No status records exist for this crossing.",
            reported_at=None,
            minutes_ago=None,
            source="SYSTEM",
            is_verified=False
        )

    now = datetime.now(timezone.utc)
    rep_time = latest_status.reported_at
    if rep_time.tzinfo is None:
        rep_time = rep_time.replace(tzinfo=timezone.utc)

    minutes_ago = max(0.0, (now - rep_time).total_seconds() / 60.0)
    raw = latest_status.status

    is_stale = False
    staleness_reason = None
    effective_status = raw

    if raw == GateState.CLOSED and minutes_ago > CLOSED_STALE_MINUTES:
        is_stale = True
        effective_status = GateState.UNKNOWN
        staleness_reason = f"Last CLOSED report is {round(minutes_ago)} minutes old (> {CLOSED_STALE_MINUTES}m threshold). Gates rarely stay closed this long; status defaulted to UNKNOWN."
    elif raw == GateState.OPEN and minutes_ago > OPEN_STALE_MINUTES:
        is_stale = True
        effective_status = GateState.UNKNOWN
        staleness_reason = f"Last OPEN report is {round(minutes_ago)} minutes old (> {OPEN_STALE_MINUTES}m threshold). Status defaulted to UNKNOWN."
    elif raw == GateState.UNKNOWN:
        effective_status = GateState.UNKNOWN

    return GateStatusCurrentResponse(
        crossing_id=crossing.id,
        crossing_name=crossing.name,
        crossing_code=crossing.crossing_code,
        status=effective_status,
        raw_status=raw,
        is_stale=is_stale,
        staleness_reason=staleness_reason,
        reported_at=rep_time,
        minutes_ago=round(minutes_ago, 1),
        source=latest_status.source,
        is_verified=latest_status.is_verified
    )


@router.post("/", response_model=GateStatusResponse, status_code=status.HTTP_201_CREATED)
def create_gate_status(
    status_data: GateStatusCreate,
    db: Session = Depends(get_db)
):
    crossing = db.query(Crossing).filter(Crossing.id == status_data.crossing_id).first()
    if not crossing:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Crossing with ID {status_data.crossing_id} not found"
        )

    reported_at = status_data.reported_at or datetime.now(timezone.utc)

    new_status = GateStatus(
        crossing_id=status_data.crossing_id,
        status=status_data.status,
        source=status_data.source.strip().upper(),
        is_verified=status_data.is_verified,
        reported_at=reported_at
    )

    db.add(new_status)
    db.commit()
    db.refresh(new_status)

    return new_status


@router.get("/schedule-summary")
def get_schedule_based_gate_summary(db: Session = Depends(get_db)):
    return build_station_schedule_summary(db)


@router.post("/sync-from-schedules")
def sync_gate_status_from_schedules(db: Session = Depends(get_db)):
    return build_station_schedule_summary(db)


@router.get("/", response_model=list[GateStatusCurrentResponse])
def get_all_crossings_current_status(db: Session = Depends(get_db)):
    crossings = db.query(Crossing).order_by(Crossing.id).all()
    return [compute_effective_status(crossing, None) for crossing in crossings]


@router.get("/{crossing_id}", response_model=GateStatusCurrentResponse)
def get_crossing_current_status(
    crossing_id: int,
    db: Session = Depends(get_db)
):
    crossing = db.query(Crossing).filter(Crossing.id == crossing_id).first()
    if not crossing:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Crossing with ID {crossing_id} not found"
        )

    return compute_effective_status(crossing, None)


@router.get("/{crossing_id}/history", response_model=list[GateStatusResponse])
def get_crossing_status_history(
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

    records = db.query(GateStatus).filter(
        GateStatus.crossing_id == crossing_id
    ).order_by(GateStatus.reported_at.desc()).limit(limit).all()

    return records
