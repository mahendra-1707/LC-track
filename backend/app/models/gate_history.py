
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    String,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base


class GateHistory(Base):
    __tablename__ = "gate_history"

    __table_args__ = (
        CheckConstraint(
            "train_passed_at IS NULL OR train_passed_at >= closed_at",
            name="ck_gate_history_train_after_close"
        ),
        CheckConstraint(
            "opened_at IS NULL OR opened_at >= closed_at",
            name="ck_gate_history_open_after_close"
        ),
        CheckConstraint(
            "opened_at IS NULL OR train_passed_at IS NULL "
            "OR opened_at >= train_passed_at",
            name="ck_gate_history_open_after_train"
        ),
    )

    id: Mapped[int] = mapped_column(
        primary_key=True,
        index=True
    )

    crossing_id: Mapped[int] = mapped_column(
        ForeignKey("crossings.id", ondelete="RESTRICT"),
        nullable=False,
        index=True
    )

    train_id: Mapped[int | None] = mapped_column(
        ForeignKey("trains.id", ondelete="SET NULL"),
        nullable=True,
        index=True
    )

    closed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False
    )

    train_passed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )

    opened_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )

    source: Mapped[str] = mapped_column(
        String(30),
        nullable=False
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now()
    )

    crossing = relationship("Crossing")
    train = relationship("Train")

    def __repr__(self):
        return (
            f"<GateHistory(crossing_id={self.crossing_id}, "
            f"closed_at={self.closed_at}, opened_at={self.opened_at})>"
        )
