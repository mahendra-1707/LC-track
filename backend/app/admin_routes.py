from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from geoalchemy2.elements import WKTElement
from app.admin_auth import require_admin
from app.database.connection import get_db
from app.models import Station, Train, Crossing, TrainSchedule, GateStatus, GateHistory, CommunityReport
from app.schemas.station import StationCreate
from app.schemas.train import TrainCreate
from app.schemas.crossing import CrossingCreate
from app.schemas.train_schedule import TrainScheduleCreate
from app.routes.trains import create_train
from app.routes.stations import create_station
from app.routes.crossings import create_crossing
from app.routes.train_schedules import create_schedule
from app.models.user_account import UserAccount
from app.models.feedback import Feedback

router = APIRouter(prefix="/api/admin", tags=["Admin"], dependencies=[Depends(require_admin)])

@router.post("/stations", status_code=201)
def add_station(data: StationCreate, db: Session = Depends(get_db)):
    return create_station(data, db)

@router.post("/trains", status_code=201)
def add_train(data: TrainCreate, db: Session = Depends(get_db)):
    return create_train(data, db)

@router.post("/crossings", status_code=201)
def add_crossing(data: CrossingCreate, db: Session = Depends(get_db)):
    return create_crossing(data, db)

@router.post("/schedules", status_code=201)
def add_schedule(data: TrainScheduleCreate, db: Session = Depends(get_db)):
    return create_schedule(data, db)

@router.get("/session")
def session():
    return {"authenticated": True}

@router.get("/users")
def list_users(db: Session = Depends(get_db)):
    return [{"id": user.id, "username": user.username, "display_name": user.display_name, "created_at": user.created_at.isoformat()} for user in db.query(UserAccount).order_by(UserAccount.created_at.desc()).all()]

@router.get("/feedback")
def list_feedback(db: Session = Depends(get_db)):
    return [{"id": item.id, "name": item.name, "email": item.email, "message": item.message, "created_at": item.created_at.isoformat()} for item in db.query(Feedback).order_by(Feedback.created_at.desc(), Feedback.id.desc()).all()]

def get_record(db, model, record_id):
    record = db.get(model, record_id)
    if record is None:
        raise HTTPException(404, "Record not found")
    return record

def save(db):
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Could not save: check for duplicate codes or related records")

@router.put("/stations/{record_id}")
def update_station(record_id: int, data: StationCreate, db: Session = Depends(get_db)):
    record = get_record(db, Station, record_id)
    record.name, record.station_code = data.name.strip(), data.station_code.strip().upper()
    record.location = WKTElement(f"POINT({data.longitude} {data.latitude})", srid=4326)
    save(db)
    return {"ok": True}

@router.put("/trains/{record_id}")
def update_train(record_id: int, data: TrainCreate, db: Session = Depends(get_db)):
    record = get_record(db, Train, record_id)
    get_record(db, Station, data.source_station_id)
    get_record(db, Station, data.destination_station_id)
    for key, value in data.model_dump().items():
        setattr(record, key, value.strip() if isinstance(value, str) else value)
    save(db)
    return {"ok": True}

@router.put("/crossings/{record_id}")
def update_crossing(record_id: int, data: CrossingCreate, db: Session = Depends(get_db)):
    record = get_record(db, Crossing, record_id)
    get_record(db, Station, data.station_id)
    for key, value in data.model_dump(exclude={"latitude", "longitude"}).items():
        if isinstance(value, str):
            value = value.strip()
        setattr(record, key, value.upper() if key == "crossing_code" else value)
    record.location = WKTElement(f"POINT({data.longitude} {data.latitude})", srid=4326)
    save(db)
    return {"ok": True}

@router.put("/schedules/{record_id}")
def update_schedule(record_id: int, data: TrainScheduleCreate, db: Session = Depends(get_db)):
    record = get_record(db, TrainSchedule, record_id)
    get_record(db, Train, data.train_id)
    get_record(db, Station, data.station_id)
    for key, value in data.model_dump().items():
        setattr(record, key, value)
    # A changed timetable should not retain a claim of verification.
    record.is_verified = False
    record.verified_date = None
    save(db)
    return {"ok": True}

@router.delete("/schedules/{record_id}")
def delete_schedule(record_id: int, db: Session = Depends(get_db)):
    db.delete(get_record(db, TrainSchedule, record_id))
    save(db)
    return {"ok": True}

@router.delete("/{kind}/{record_id}")
def delete_record(kind: str, record_id: int, db: Session = Depends(get_db)):
    models = {"stations": Station, "trains": Train, "crossings": Crossing}
    if kind not in models:
        raise HTTPException(404, "Unknown catalog")
    record = get_record(db, models[kind], record_id)
    # Avoid silently deleting dependent timetables, reports, or observations.
    checks = {
        "stations": [(Crossing, Crossing.station_id), (Train, Train.source_station_id), (Train, Train.destination_station_id), (TrainSchedule, TrainSchedule.station_id)],
        "trains": [(TrainSchedule, TrainSchedule.train_id), (GateHistory, GateHistory.train_id)],
        "crossings": [(GateStatus, GateStatus.crossing_id), (GateHistory, GateHistory.crossing_id), (CommunityReport, CommunityReport.crossing_id)],
    }
    if any(db.query(model).filter(column == record_id).first() for model, column in checks[kind]):
        raise HTTPException(409, "Cannot delete this record because it has related records")
    db.delete(record)
    save(db)
    return {"ok": True}
