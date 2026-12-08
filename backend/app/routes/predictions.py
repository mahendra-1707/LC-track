from datetime import datetime, timezone, timedelta, time
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.database.connection import get_db
from app.models.crossing import Crossing
from app.models.station import Station
from app.models.train_schedule import TrainSchedule
from app.models.gate_status import GateStatus, GateState
from app.models.gate_history import GateHistory
from app.schemas.prediction import PredictionResponse

router = APIRouter(prefix="/api/predictions", tags=["Predictions"])

# Default estimated duration in minutes if no history is recorded
DEFAULT_CLOSURE_MINUTES = 10.0
CLOSED_STALE_MINUTES = 25.0
OPEN_STALE_MINUTES = 60.0


def calculate_prediction_for_crossing(crossing: Crossing, db: Session) -> PredictionResponse:
    now = datetime.now(timezone.utc)
    current_time_of_day = now.time()

    # 1. Fetch latest gate status
    latest_status = db.query(GateStatus).filter(
        GateStatus.crossing_id == crossing.id
    ).order_by(GateStatus.reported_at.desc(), GateStatus.id.desc()).first()

    raw_status = latest_status.status if latest_status else GateState.UNKNOWN
    is_stale = False
    minutes_ago = None
    rep_time = None

    if latest_status:
        rep_time = latest_status.reported_at
        if rep_time.tzinfo is None:
            rep_time = rep_time.replace(tzinfo=timezone.utc)
        minutes_ago = max(0.0, (now - rep_time).total_seconds() / 60.0)

        if raw_status == GateState.CLOSED and minutes_ago > CLOSED_STALE_MINUTES:
            is_stale = True
        elif raw_status == GateState.OPEN and minutes_ago > OPEN_STALE_MINUTES:
            is_stale = True

    effective_status = GateState.UNKNOWN if (is_stale or not latest_status) else raw_status

    # 2. Historical average closure duration for this crossing
    durations = []
    histories = db.query(GateHistory).filter(
        GateHistory.crossing_id == crossing.id,
        GateHistory.opened_at.isnot(None),
        GateHistory.closed_at.isnot(None)
    ).all()

    for h in histories:
        if h.opened_at and h.closed_at and h.opened_at > h.closed_at:
            durations.append((h.opened_at - h.closed_at).total_seconds() / 60.0)

    avg_closure_minutes = round(sum(durations) / len(durations), 1) if durations else DEFAULT_CLOSURE_MINUTES

    # 3. Find relevant train schedules for this crossing's station
    schedules = db.query(TrainSchedule).filter(
        TrainSchedule.station_id == crossing.station_id
    ).all()

    # Look for upcoming or immediate trains
    next_schedule = None
    min_delta_seconds = float("inf")
    now_seconds = current_time_of_day.hour * 3600 + current_time_of_day.minute * 60 + current_time_of_day.second

    for s in schedules:
        sched_time = s.arrival_time or s.departure_time
        if not sched_time:
            continue
        s_seconds = sched_time.hour * 3600 + sched_time.minute * 60 + sched_time.second
        # Delta in seconds (allowing today window)
        diff = s_seconds - now_seconds
        # If train is within -10 mins (-600s) to +60 mins (+3600s)
        if -600 <= diff <= 3600 and abs(diff) < abs(min_delta_seconds):
            min_delta_seconds = diff
            next_schedule = s

    # 4. Formulate Rule-Based Prediction
    data_freshness = f"{round(minutes_ago, 1)} minutes ago" if minutes_ago is not None else "No live records"

    # CASE A: Gate is currently CLOSED (and fresh)
    if effective_status == GateState.CLOSED:
        estimated_total_duration = avg_closure_minutes
        elapsed_closure = minutes_ago if minutes_ago is not None else 0.0
        remaining_wait = max(1.0, round(estimated_total_duration - elapsed_closure, 1))

        est_closing_time = rep_time
        est_opening_time = rep_time + timedelta(minutes=estimated_total_duration) if rep_time else now + timedelta(minutes=remaining_wait)

        confidence = "HIGH" if (latest_status and latest_status.is_verified) else "MEDIUM"
        expected_train_num = next_schedule.train.train_number if next_schedule and next_schedule.train else None
        expected_train_name = next_schedule.train.train_name if next_schedule and next_schedule.train else None

        train_info = f" for passing Train #{expected_train_num} ({expected_train_name})" if expected_train_num else ""
        explanation = (
            f"Gate is currently CLOSED{train_info} (reported {round(elapsed_closure, 1)}m ago). "
            f"Based on historical average closure time ({avg_closure_minutes} min), "
            f"estimated wait until reopening is ~{remaining_wait} minutes."
        )

        return PredictionResponse(
            crossing_id=crossing.id,
            crossing_name=crossing.name,
            crossing_code=crossing.crossing_code,
            current_status="CLOSED",
            is_stale=False,
            last_reported_at=rep_time,
            estimated_wait_minutes=remaining_wait,
            expected_train_number=expected_train_num,
            expected_train_name=expected_train_name,
            estimated_closure_time=est_closing_time,
            estimated_opening_time=est_opening_time,
            confidence_level=confidence,
            prediction_source="Rule-Based Engine (Live Observation + Historical Average)",
            generated_at=now,
            data_freshness=data_freshness,
            explanation=explanation
        )

    # CASE B: Gate is currently OPEN (and fresh)
    if effective_status == GateState.OPEN:
        if next_schedule and min_delta_seconds > 0 and min_delta_seconds <= 1800:
            # Train approaching within 30 minutes! Gate typically closes 5-7 min before arrival
            mins_to_arrival = round(min_delta_seconds / 60.0, 1)
            mins_to_close = max(0.0, round(mins_to_arrival - 6.0, 1))
            est_closure = now + timedelta(minutes=mins_to_close)
            est_opening = est_closure + timedelta(minutes=avg_closure_minutes)

            train_num = next_schedule.train.train_number if next_schedule.train else "Scheduled"
            train_name = next_schedule.train.train_name if next_schedule.train else "Train"

            explanation = (
                f"Gate is currently OPEN. Next train #{train_num} ({train_name}) scheduled to arrive in ~{mins_to_arrival} min. "
                f"Gate expected to close in ~{mins_to_close} min. Waiting time once closed will be ~{avg_closure_minutes} min."
            )

            return PredictionResponse(
                crossing_id=crossing.id,
                crossing_name=crossing.name,
                crossing_code=crossing.crossing_code,
                current_status="OPEN",
                is_stale=False,
                last_reported_at=rep_time,
                estimated_wait_minutes=0.0,
                expected_train_number=train_num,
                expected_train_name=train_name,
                estimated_closure_time=est_closure,
                estimated_opening_time=est_opening,
                confidence_level="MEDIUM",
                prediction_source="Rule-Based Engine (Schedule Timetable Projection)",
                generated_at=now,
                data_freshness=data_freshness,
                explanation=explanation
            )
        else:
            explanation = (
                "Gate is currently OPEN with free vehicular movement. "
                "No trains scheduled to cross within the next 30 minutes."
            )
            return PredictionResponse(
                crossing_id=crossing.id,
                crossing_name=crossing.name,
                crossing_code=crossing.crossing_code,
                current_status="OPEN",
                is_stale=False,
                last_reported_at=rep_time,
                estimated_wait_minutes=0.0,
                expected_train_number=None,
                expected_train_name=None,
                estimated_closure_time=None,
                estimated_opening_time=None,
                confidence_level="HIGH" if (latest_status and latest_status.is_verified) else "MEDIUM",
                prediction_source="Rule-Based Engine (Sensor/Community Report)",
                generated_at=now,
                data_freshness=data_freshness,
                explanation=explanation
            )

    # CASE C: Status is UNKNOWN (or stale)
    if next_schedule and abs(min_delta_seconds) <= 600:
        # A train is scheduled right around now (+/- 10 min)
        train_num = next_schedule.train.train_number if next_schedule.train else "Scheduled"
        train_name = next_schedule.train.train_name if next_schedule.train else "Train"
        explanation = (
            f"Gate status is UNKNOWN (no recent reports), but Train #{train_num} ({train_name}) is scheduled right now. "
            f"Gate is likely closed or closing. Anticipated wait time is approximately {avg_closure_minutes} min."
        )
        return PredictionResponse(
            crossing_id=crossing.id,
            crossing_name=crossing.name,
            crossing_code=crossing.crossing_code,
            current_status="UNKNOWN",
            is_stale=is_stale,
            last_reported_at=rep_time,
            estimated_wait_minutes=avg_closure_minutes,
            expected_train_number=train_num,
            expected_train_name=train_name,
            estimated_closure_time=now,
            estimated_opening_time=now + timedelta(minutes=avg_closure_minutes),
            confidence_level="LOW",
            prediction_source="Rule-Based Engine (Schedule Correlation Only)",
            generated_at=now,
            data_freshness="Stale or missing observation",
            explanation=explanation
        )

    explanation = (
        "No recent reliable live reports available for this crossing, and no immediate scheduled trains found. "
        "Status is UNKNOWN. Commuters are advised to proceed with awareness."
    )
    return PredictionResponse(
        crossing_id=crossing.id,
        crossing_name=crossing.name,
        crossing_code=crossing.crossing_code,
        current_status="UNKNOWN",
        is_stale=is_stale,
        last_reported_at=rep_time,
        estimated_wait_minutes=None,
        expected_train_number=None,
        expected_train_name=None,
        estimated_closure_time=None,
        estimated_opening_time=None,
        confidence_level="LOW",
        prediction_source="Rule-Based Engine (Fallback Default)",
        generated_at=now,
        data_freshness="No fresh observation",
        explanation=explanation
    )


@router.get("/", response_model=list[PredictionResponse])
def get_all_predictions(
    verified_only: bool = False,
    db: Session = Depends(get_db)
):
    query = db.query(Crossing).filter(Crossing.is_active == True)
    if verified_only:
        query = query.filter(
            Crossing.is_verified == True,
            Crossing.operational_status != "TEST_RECORD"
        )
    crossings = query.order_by(Crossing.id).all()
    return [calculate_prediction_for_crossing(c, db) for c in crossings]


@router.get("/{crossing_id}", response_model=PredictionResponse)
def get_prediction_for_crossing(
    crossing_id: int,
    db: Session = Depends(get_db)
):
    crossing = db.query(Crossing).filter(Crossing.id == crossing_id).first()
    if not crossing:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Crossing with ID {crossing_id} not found"
        )

    return calculate_prediction_for_crossing(crossing, db)
