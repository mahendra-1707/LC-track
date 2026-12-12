from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.models.feedback import Feedback
from app.user_accounts import normalize_email, permit_request

router = APIRouter(prefix="/api/feedback", tags=["Feedback"])


class FeedbackInput(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    email: str | None = Field(default=None, max_length=254)
    message: str = Field(min_length=1, max_length=2000)


@router.post("", status_code=201)
def submit_feedback(data: FeedbackInput, request: Request, db: Session = Depends(get_db)):
    name, message = data.name.strip(), data.message.strip()
    if not name or not message:
        raise HTTPException(422, "Enter your name and feedback.")
    email = normalize_email(data.email) if data.email and data.email.strip() else None
    client = request.client.host if request.client else "unknown"
    if not permit_request(db, "feedback", client, limit=20):
        raise HTTPException(429, "Too many submissions. Please try again later.")
    db.add(Feedback(name=name, email=email, message=message))
    db.commit()
    return {"message": "Thank you for your feedback!"}
