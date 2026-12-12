"""Registration and session endpoints for regular users."""
import hashlib
import hmac
import os
import re
import secrets
from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from app.database.connection import get_db
from app.models.user_account import UserAccount, UserSession

router = APIRouter(prefix="/api/accounts", tags=["Accounts"])
ITERATIONS = 600_000

class Credentials(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=256)

class Registration(Credentials):
    display_name: str = Field(min_length=1, max_length=100)

def normalize(username):
    return username.strip().lower()

def hash_password(password, salt):
    return hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), ITERATIONS).hex()

def create_session(user, db):
    token = secrets.token_urlsafe(32)
    db.add(UserSession(token_hash=hashlib.sha256(token.encode()).hexdigest(), user_id=user.id, expires_at=datetime.now(timezone.utc) + timedelta(hours=12)))
    db.commit()
    return {"token": token, "username": user.username, "display_name": user.display_name}

@router.post("/register", status_code=201)
def register(data: Registration, db: Session = Depends(get_db)):
    username = normalize(data.username)
    name = data.display_name.strip()
    if not re.fullmatch(r"[a-z0-9_.-]{3,64}", username):
        raise HTTPException(422, "Username must be 3–64 letters, numbers, dots, underscores or hyphens")
    if not name or len(data.password) < 8:
        raise HTTPException(422, "Enter your name and a password of at least 8 characters")
    if username == normalize(os.getenv("ADMIN_USERNAME", "")):
        raise HTTPException(409, "This username is unavailable")
    salt = secrets.token_hex(16)
    user = UserAccount(username=username, display_name=name, password_hash=salt + "$" + hash_password(data.password, salt))
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "This username is already registered")
    db.refresh(user)
    return create_session(user, db)

@router.post("/login")
def login(data: Credentials, db: Session = Depends(get_db)):
    user = db.query(UserAccount).filter_by(username=normalize(data.username)).first()
    salt, stored = user.password_hash.split("$", 1) if user else ("0" * 32, "0" * 64)
    if not hmac.compare_digest(hash_password(data.password, salt), stored) or not user:
        raise HTTPException(401, "Invalid username or password")
    return create_session(user, db)

def authenticated(authorization: str = Header(default=""), db: Session = Depends(get_db)):
    scheme, _, token = authorization.partition(" ")
    session = db.get(UserSession, hashlib.sha256(token.encode()).hexdigest()) if scheme.lower() == "bearer" and token else None
    if not session or session.expires_at <= datetime.now(timezone.utc):
        raise HTTPException(401, "Session expired. Please sign in again")
    user = db.get(UserAccount, session.user_id)
    if not user:
        raise HTTPException(401, "Session expired. Please sign in again")
    return user, session

@router.get("/me")
def me(current=Depends(authenticated)):
    user, _ = current
    return {"username": user.username, "display_name": user.display_name}

@router.post("/logout")
def logout(current=Depends(authenticated), db: Session = Depends(get_db)):
    db.delete(current[1]); db.commit()
    return {"ok": True}
