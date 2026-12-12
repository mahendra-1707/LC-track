"""Backend entry point with authenticated admin catalog routes.
Run from the project root: python -m uvicorn app.admin_backend:app --app-dir backend --port 8000
"""
import os
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from app.main import app as public_app
from app.admin_routes import router as admin_router
from app.user_accounts import router as accounts_router
from app.routes.feedback import router as feedback_router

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
app.include_router(feedback_router)
app.mount("/", public_app)
