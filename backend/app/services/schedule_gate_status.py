from datetime import datetime, time as dt_time
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app.models.crossing import Crossing
from app.models.gate_status import GateState, GateStatus
from app.models.station import Station
from app.models.train_schedule import TrainSchedule

# Closure window around train_schedules.arrival_time (local time)
CLOSURE_BEFORE_MINUTES = 5
CLOSURE_AFTER_MINUTES = 5
SCHEDULE_SOURCE = "TRAIN_SCHEDULE"
SECONDS_PER_DAY = 86400
LOCAL_TIMEZONE = ZoneInfo("Asia/Kolkata")


def _to_seconds(t: dt_time) -> int:
    return t.hour * 3600 + t.minute * 60 + t.second


def _circular_diff_seconds(target: dt_time, current: dt_time) -> int:
    """Signed seconds from current to target (+ ahead, - behind), modulo 24h."""
    diff = _to_seconds(target) - _to_seconds(current)
    if diff > SECONDS_PER_DAY // 2:
        diff -= SECONDS_PER_DAY
    elif diff < -(SECONDS_PER_DAY // 2):
        diff += SECONDS_PER_DAY
    return diff


def _serialize_schedule_train(schedule: TrainSchedule, now_time: dt_time) -> dict[str, Any]:
    train = schedule.train
    src_code = train.source_station.station_code if train and train.source_station else None
    dst_code = train.destination_station.station_code if train and train.destination_station else None
    direction = f"{src_code} → {dst_code}" if src_code and dst_code else "Corridor Service"
    diff_sec = _circular_diff_seconds(schedule.arrival_time, now_time)
    return {
        "schedule_id": schedule.id,
        "train_id": schedule.train_id,
        "train_number": train.train_number if train else None,
        "train_name": train.train_name if train else None,
        "direction": direction,
        "arrival_time": schedule.arrival_time.strftime("%H:%M:%S") if schedule.arrival_time else None,
        "departure_time": schedule.departure_time.strftime("%H:%M:%S") if schedule.departure_time else None,
        "minutes_from_now": round(diff_sec / 60.0, 1),
    }


def evaluate_station_schedule_status(
    station_id: int,
    db: Session,
    now_local: datetime | None = None,
    before_minutes: int = CLOSURE_BEFORE_MINUTES,
    after_minutes: int = CLOSURE_AFTER_MINUTES,
) -> dict[str, Any]:
    """
    Evaluate gate status for a station from train_schedules.arrival_time.
    Returns CLOSED if current local time is within [-after_minutes, +before_minutes]
    of any scheduled arrival_time at this station; otherwise returns OPEN.
    """
    now_dt = now_local or datetime.now(LOCAL_TIMEZONE)
    now_time = now_dt.time()
    before_sec = before_minutes * 60
    after_sec = after_minutes * 60

    schedules = (
        db.query(TrainSchedule)
        .filter(
            TrainSchedule.station_id == station_id,
            TrainSchedule.arrival_time.isnot(None),
        )
        .all()
    )

    if not schedules:
        return {
            "status": GateState.UNKNOWN,
            "active_train": None,
            "next_train": None,
            "evaluated_at": now_dt,
            "reason": "No arrival schedules available for this station.",
        }

    active_matches: list[tuple[int, TrainSchedule]] = []
    upcoming_candidates: list[tuple[int, TrainSchedule]] = []

    for sched in schedules:
        diff_sec = _circular_diff_seconds(sched.arrival_time, now_time)
        if -after_sec <= diff_sec <= before_sec:
            active_matches.append((abs(diff_sec), sched))
        ahead_sec = (_to_seconds(sched.arrival_time) - _to_seconds(now_time)) % SECONDS_PER_DAY
        upcoming_candidates.append((ahead_sec, sched))

    if active_matches:
        active_matches.sort(key=lambda pair: pair[0])
        active_sched = active_matches[0][1]
        return {
            "status": GateState.CLOSED,
            "active_train": _serialize_schedule_train(active_sched, now_time),
            "next_train": _serialize_schedule_train(active_sched, now_time),
            "evaluated_at": now_dt,
            "reason": (
                f"Train #{active_sched.train.train_number if active_sched.train else active_sched.train_id} "
                f"arrival_time {active_sched.arrival_time.strftime('%H:%M:%S')} is within "
                f"closure window (-{before_minutes}m / +{after_minutes}m)."
            ),
        }

    next_train = None
    if upcoming_candidates:
        upcoming_candidates.sort(key=lambda pair: pair[0])
        next_train = _serialize_schedule_train(upcoming_candidates[0][1], now_time)

    return {
        "status": GateState.OPEN,
        "active_train": None,
        "next_train": next_train,
        "evaluated_at": now_dt,
        "reason": f"No train arrival_time within -{before_minutes}m / +{after_minutes}m window.",
    }


def sync_crossing_status_from_schedules(
    crossing: Crossing,
    db: Session,
    now_local: datetime | None = None,
    commit: bool = True,
) -> tuple[GateStatus, dict[str, Any]]:
    """
    Evaluate train_schedules.arrival_time for crossing.station_id and update
    the gate_status table to CLOSED or OPEN accordingly.
    """
    now_dt = now_local or datetime.now(LOCAL_TIMEZONE)
    eval_info = evaluate_station_schedule_status(crossing.station_id, db, now_local=now_dt)
    target_state: GateState = eval_info["status"]

    latest = (
        db.query(GateStatus)
        .filter(GateStatus.crossing_id == crossing.id)
        .order_by(GateStatus.reported_at.desc(), GateStatus.id.desc())
        .first()
    )

    if latest and latest.source == SCHEDULE_SOURCE and latest.status == target_state:
        latest.reported_at = now_dt
        latest.is_verified = False
        record = latest
    else:
        record = GateStatus(
            crossing_id=crossing.id,
            status=target_state,
            source=SCHEDULE_SOURCE,
            is_verified=False,
            reported_at=now_dt,
        )
        db.add(record)

    if commit:
        db.commit()
        db.refresh(record)

    return record, eval_info


def sync_all_crossings_from_schedules(
    db: Session,
    now_local: datetime | None = None,
) -> list[tuple[Crossing, GateStatus, dict[str, Any]]]:
    """Evaluate and persist gate_status (CLOSED else OPEN) for all crossings."""
    now_dt = now_local or datetime.now(LOCAL_TIMEZONE)
    crossings = db.query(Crossing).order_by(Crossing.id).all()
    station_cache: dict[int, dict[str, Any]] = {}
    synced: list[tuple[Crossing, GateStatus, dict[str, Any]]] = []

    for crossing in crossings:
        if crossing.station_id not in station_cache:
            station_cache[crossing.station_id] = evaluate_station_schedule_status(
                crossing.station_id, db, now_local=now_dt
            )
        eval_info = station_cache[crossing.station_id]
        target_state: GateState = eval_info["status"]

        latest = (
            db.query(GateStatus)
            .filter(GateStatus.crossing_id == crossing.id)
            .order_by(GateStatus.reported_at.desc(), GateStatus.id.desc())
            .first()
        )

        if latest and latest.source == SCHEDULE_SOURCE and latest.status == target_state:
            latest.reported_at = now_dt
            latest.is_verified = False
            record = latest
        else:
            record = GateStatus(
                crossing_id=crossing.id,
                status=target_state,
                source=SCHEDULE_SOURCE,
                is_verified=False,
                reported_at=now_dt,
            )
            db.add(record)

        synced.append((crossing, record, eval_info))

    db.commit()
    for _, record, _ in synced:
        db.refresh(record)

    return synced


def build_station_schedule_summary(
    db: Session,
    now_local: datetime | None = None,
) -> dict[str, Any]:
    """Sync crossing gate statuses and return station-keyed schedule status summary."""
    now_dt = now_local or datetime.now(LOCAL_TIMEZONE)
    synced = []

    stations = db.query(Station).order_by(Station.id).all()
    stations_summary: dict[str, Any] = {}
    for st in stations:
        eval_info = evaluate_station_schedule_status(st.id, db, now_local=now_dt)
        stations_summary[st.station_code] = {
            "station_id": st.id,
            "station_code": st.station_code,
            "station_name": st.name,
            "status": "UNKNOWN",
            "active_train": eval_info["active_train"],
            "next_train": eval_info["next_train"],
            "reason": "Station timetable estimate; gate status is unknown.",
            "last_updated": now_dt.isoformat(),
        }

    crossing_items = []
    for crossing, record, eval_info in synced:
        crossing_items.append({
            "crossing_id": crossing.id,
            "crossing_code": crossing.crossing_code,
            "crossing_name": crossing.name,
            "station_id": crossing.station_id,
            "status": record.status.value,
            "source": record.source,
            "reported_at": record.reported_at.isoformat(),
            "active_train": eval_info["active_train"],
            "next_train": eval_info["next_train"],
            "reason": "Station timetable estimate; gate status is unknown.",
        })

    return {
        "evaluated_at": now_dt.isoformat(),
        "window_before_minutes": CLOSURE_BEFORE_MINUTES,
        "window_after_minutes": CLOSURE_AFTER_MINUTES,
        "stations": stations_summary,
        "crossings": crossing_items,
    }
