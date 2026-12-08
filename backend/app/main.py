import os
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.routes.stations import router as stations_router
from app.routes.crossings import router as crossings_router
from app.routes.trains import router as trains_router
from app.routes.train_schedules import router as schedules_router
from app.routes.gate_status import router as gate_status_router
from app.routes.gate_history import router as gate_history_router
from app.routes.community_reports import router as community_reports_router
from app.routes.predictions import router as predictions_router

from app.database.connection import engine

app = FastAPI(
    title="Railway Gate Tracking API",
    description="Railway Gate Tracking and Waiting Time Prediction System",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        *[origin.strip() for origin in os.getenv("FRONTEND_ORIGINS", "").split(",") if origin.strip()],
        "http://127.0.0.1:5500",
        "http://localhost:5500",
        "http://127.0.0.1:8765",
        "http://localhost:8765",
        "http://127.0.0.1:5173",
        "http://localhost:5173",
    ],
    allow_origin_regex=r"^https?://(127\.0\.0\.1|localhost)(:\d+)?$",
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)

@app.middleware("http")
async def restrict_public_writes(request: Request, call_next):
    if os.getenv("READ_ONLY", "true").lower() == "true" and request.method not in ("GET", "HEAD", "OPTIONS"):
        return JSONResponse(status_code=403, content={"detail": "This deployment is read-only."})
    return await call_next(request)


app.include_router(stations_router)
app.include_router(crossings_router)
app.include_router(trains_router)
app.include_router(schedules_router)
app.include_router(gate_status_router)
app.include_router(gate_history_router)
app.include_router(community_reports_router)
app.include_router(predictions_router)


@app.get("/")
def home():
    return {
        "message": "Railway Gate Backend Running",
        "status": "success"
    }


@app.get("/health")
def health():
    return {"status": "healthy"}



@app.get("/health/db")
def database_health():
    try:
        with engine.connect() as connection:
            result = connection.execute(
                text("SELECT current_database(), version()")
            ).fetchone()

            return {
                "status": "connected",
                "database": result[0],
                "postgresql_version": result[1].split(",")[0]
            }

    except SQLAlchemyError as e:
        print("DATABASE CONNECTION ERROR:", repr(e))

        raise HTTPException(
            status_code=503,
            detail="Database connection failed. Check backend terminal."
        )
