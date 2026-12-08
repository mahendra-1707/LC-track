
from datetime import datetime
from enum import Enum

from sqlalchemy import (
    DateTime,
    Enum as SQLEnum,
    ForeignKey,
    String,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base


class GateState(str, Enum):
    OPEN = "OPEN"
    CLOSED = "CLOSED"
    UNKNOWN = "UNKNOWN"


class GateStatus(Base):
    __tablename__ = "gate_status"

    id: Mapped[int] = mapped_column(
        primary_key=True,
        index=True
    )

    crossing_id: Mapped[int] = mapped_column(
        ForeignKey("crossings.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    status: Mapped[GateState] = mapped_column(
        SQLEnum(
            GateState,
            name="gate_state",
            values_callable=lambda enum_cls: [
                item.value for item in enum_cls
            ],
        ),
        nullable=False,
        default=GateState.UNKNOWN
    )

    reported_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        index=True
    )

    source: Mapped[str] = mapped_column(
        String(30),
        nullable=False
    )

    is_verified: Mapped[bool] = mapped_column(
        nullable=False,
        default=False,
        server_default="false"
    )

    crossing = relationship("Crossing")

    def __repr__(self):
        return (
            f"<GateStatus(crossing_id={self.crossing_id}, "
            f"status={self.status.value})>"
        )
