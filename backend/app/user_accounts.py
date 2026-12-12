"""Registration and session endpoints for regular users."""
import hashlib
import hmac
import os
import re
import secrets
import logging
import requests
from datetime import datetime, timedelta, timezone
from urllib.parse import urlsplit
from fastapi import APIRouter, Depends, Header, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import case
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from app.database.connection import get_db
from app.models.user_account import UserAccount, UserSession, AccountAction, AccountRateLimit

router = APIRouter(prefix="/api/accounts", tags=["Accounts"])
ITERATIONS = 600_000

class Credentials(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=256)

class Registration(Credentials):
    display_name: str = Field(min_length=1, max_length=100)
    email: str | None = Field(default=None, max_length=254)

class EmailInput(BaseModel):
    email: str = Field(min_length=3, max_length=254)

class TokenInput(BaseModel):
    token: str = Field(min_length=1, max_length=256)

class ResetInput(TokenInput):
    password: str = Field(min_length=8, max_length=256)

class GoogleInput(BaseModel):
    credential: str = Field(min_length=1, max_length=10000)

def normalize(username):
    return username.strip().lower()

def normalize_email(email):
    email = email.strip().lower()
    if not re.fullmatch(r"[a-z0-9.!#$%&'*+/=?^_`{|}~-]+@[a-z0-9](?:[a-z0-9.-]*[a-z0-9])?\.[a-z]{2,63}", email) or len(email) > 254:
        raise HTTPException(422, "Enter a valid email address")
    return email

def mail_configured():
    return all(os.getenv(k) for k in ("RESEND_API_KEY", "EMAIL_FROM", "PUBLIC_APP_URL"))

def action_link(purpose, token):
    base = os.environ["PUBLIC_APP_URL"].rstrip("/")
    parsed = urlsplit(base)
    if not parsed.hostname or parsed.path not in ("", "/") or parsed.query or parsed.fragment or (parsed.scheme != "https" and not (parsed.scheme == "http" and parsed.hostname in ("localhost", "127.0.0.1"))):
        raise ValueError("PUBLIC_APP_URL must be an HTTPS origin")
    return f"{base}/Fontend/admin/#{purpose}={token}"

def send_action_email(email, purpose, token):
    response = requests.post("https://api.resend.com/emails", headers={"Authorization": "Bearer " + os.environ["RESEND_API_KEY"]}, json={"from": os.environ["EMAIL_FROM"], "to": [email], "subject": "LC-track: " + ("verify your recovery email" if purpose == "verify" else "reset your password"), "text": "Open this link within 30 minutes: " + action_link(purpose, token) + "\n\nIf you did not request this, ignore this message."}, timeout=15)
    response.raise_for_status()

def permit_request(db, purpose, email, limit=5):
    """Limit each address and purpose to five attempts per 15 minutes across workers."""
    now = datetime.now(timezone.utc)
    key = hashlib.sha256((purpose + ":" + email).encode()).hexdigest()
    statement = insert(AccountRateLimit).values(key=key, window_start=now, count=1)
    expired = AccountRateLimit.window_start < now - timedelta(minutes=15)
    statement = statement.on_conflict_do_update(index_elements=[AccountRateLimit.key], set_={"window_start": case((expired, now), else_=AccountRateLimit.window_start), "count": case((expired, 1), else_=AccountRateLimit.count + 1)}).returning(AccountRateLimit.count)
    count = db.execute(statement).scalar_one()
    db.commit()
    return count <= limit

def issue_action(db, user, email, purpose):
    token = secrets.token_urlsafe(32)
    db.query(AccountAction).filter_by(user_id=user.id, purpose=purpose).delete()
    db.add(AccountAction(token_hash=hashlib.sha256(token.encode()).hexdigest(), user_id=user.id, purpose=purpose, email=email, expires_at=datetime.now(timezone.utc) + timedelta(minutes=30)))
    db.commit()
    try:
        send_action_email(email, purpose, token)
    except Exception:
        logging.error("Account email delivery failed")

@router.get("/config")
def account_config():
    return {"google_client_id": os.getenv("GOOGLE_CLIENT_ID", ""), "email_enabled": mail_configured()}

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
    email = normalize_email(data.email) if data.email else None
    if mail_configured() and not email:
        raise HTTPException(422, "A recovery email is required for new accounts")
    user = UserAccount(username=username, display_name=name, email=email, password_hash=salt + "$" + hash_password(data.password, salt))
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "This username is already registered")
    db.refresh(user)
    if email and mail_configured() and permit_request(db, "verify", email):
        issue_action(db, user, email, "verify")
    return create_session(user, db)

@router.post("/login")
def login(data: Credentials, db: Session = Depends(get_db)):
    user = db.query(UserAccount).filter_by(username=normalize(data.username)).first()
    salt, stored = user.password_hash.split("$", 1) if user and user.password_hash else ("0" * 32, "0" * 64)
    if not hmac.compare_digest(hash_password(data.password, salt), stored) or not user or not user.password_hash:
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
    return {"username": user.username, "display_name": user.display_name, "email_verified": user.email_verified, "has_password": bool(user.password_hash)}

@router.post("/logout")
def logout(current=Depends(authenticated), db: Session = Depends(get_db)):
    db.delete(current[1]); db.commit()
    return {"ok": True}

@router.post("/recovery-email")
def set_recovery_email(data: EmailInput, current=Depends(authenticated), db: Session = Depends(get_db)):
    if not mail_configured():
        raise HTTPException(503, "Email verification is not configured yet")
    if not current[0].password_hash:
        raise HTTPException(400, "Google accounts are recovered through Google")
    email = normalize_email(data.email)
    if not permit_request(db, "verify", email):
        raise HTTPException(429, "Too many requests. Try again later")
    issue_action(db, current[0], email, "verify")
    return {"message": "Check your email for a verification link."}

def get_action(db, token, purpose):
    hashed = hashlib.sha256(token.encode()).hexdigest()
    action = db.query(AccountAction).filter_by(token_hash=hashed, purpose=purpose).with_for_update().first()
    if not action or action.expires_at <= datetime.now(timezone.utc):
        raise HTTPException(400, "This link is invalid or has expired")
    return action

@router.post("/verify-email")
def verify_email(data: TokenInput, db: Session = Depends(get_db)):
    action = get_action(db, data.token, "verify")
    user = db.get(UserAccount, action.user_id)
    user.email, user.email_verified = action.email, True
    db.query(AccountAction).filter_by(user_id=user.id).delete()
    db.commit()
    return {"message": "Email verified. You can now recover your password."}

@router.post("/forgot-password")
def forgot_password(data: EmailInput, db: Session = Depends(get_db)):
    if not mail_configured():
        raise HTTPException(503, "Password recovery is not configured yet")
    email = normalize_email(data.email)
    if permit_request(db, "reset", email):
        for user in db.query(UserAccount).filter_by(email=email, email_verified=True).all():
            if user.password_hash:
                issue_action(db, user, email, "reset")
    return {"message": "If a verified account exists, a reset link has been sent."}

@router.post("/reset-password")
def reset_password(data: ResetInput, request: Request, db: Session = Depends(get_db)):
    if not permit_request(db, "reset-attempt", request.client.host if request.client else "unknown", limit=50):
        raise HTTPException(429, "Too many attempts. Try again later")
    action = get_action(db, data.token, "reset")
    user = db.get(UserAccount, action.user_id)
    if not user.email_verified or user.email != action.email or not user.password_hash:
        raise HTTPException(400, "This link is invalid or has expired")
    salt = secrets.token_hex(16)
    user.password_hash = salt + "$" + hash_password(data.password, salt)
    db.query(UserSession).filter_by(user_id=user.id).delete()
    db.query(AccountAction).filter_by(user_id=user.id).delete()
    db.commit()
    return {"message": "Password changed. Sign in with your new password."}

@router.post("/google")
def google_login(data: GoogleInput, db: Session = Depends(get_db)):
    client_id = os.getenv("GOOGLE_CLIENT_ID")
    if not client_id:
        raise HTTPException(503, "Google sign-in is not configured yet")
    from google.auth.transport import requests as google_requests
    from google.oauth2 import id_token
    try:
        info = id_token.verify_oauth2_token(data.credential, google_requests.Request(), client_id)
        if info.get("iss") not in ("accounts.google.com", "https://accounts.google.com") or not info.get("email_verified") or not info.get("sub"):
            raise ValueError("Invalid identity")
        email = normalize_email(info.get("email", ""))
    except (ValueError, HTTPException):
        raise HTTPException(401, "Google sign-in could not be verified") from None
    user = db.query(UserAccount).filter_by(google_sub=info["sub"]).first()
    if not user:
        user = UserAccount(username="google_" + secrets.token_hex(16), display_name=(info.get("name") or email)[:100], google_sub=info["sub"], email=email, email_verified=True, password_hash=None)
        db.add(user)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            user = db.query(UserAccount).filter_by(google_sub=info["sub"]).first()
            if not user:
                raise HTTPException(409, "Could not create account") from None
    return create_session(user, db)
