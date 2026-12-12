"""Backend entry point with authenticated admin catalog routes.
Run from the new folder: python -m uvicorn admin_backend:app --port 8000
"""
import os
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent / "backend"))
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from app.main import app as public_app
from admin_routes import router as admin_router
from user_accounts import router as accounts_router

app = FastAPI(title="Railway Gate Tracking API with Admin")
app.add_middleware(CORSMiddleware,
    allow_origins=[origin.strip() for origin in os.getenv("FRONTEND_ORIGINS", "").split(",") if origin.strip()],
    allow_origin_regex=r"^https?://(127\.0\.0\.1|localhost)(:\d+)?$",
    allow_methods=["GET", "POST", "PUT", "DELETE"], allow_headers=["*"])
@app.middleware("http")
async def protect_catalog_writes(request: Request, call_next):
    if request.method not in ("GET", "HEAD", "OPTIONS") and request.url.path.rstrip("/") in ("/api/stations", "/api/trains", "/api/crossings"):
        return JSONResponse(status_code=403, content={"detail": "Use the authenticated admin API"})
    return await call_next(request)

app.include_router(admin_router)
app.include_router(accounts_router)
app.mount("/", public_app)
