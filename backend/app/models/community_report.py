
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base


class CommunityReport(Base):
    __tablename__ = "community_reports"

    __table_args__ = (
        CheckConstraint(
            "reported_status IN ('OPEN', 'CLOSED')",
            name="ck_community_report_status"
        ),
    )

    id: Mapped[int] = mapped_column(
        primary_key=True,
        index=True
    )

    crossing_id: Mapped[int] = mapped_column(
        ForeignKey("crossings.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    reported_status: Mapped[str] = mapped_column(
        String(10),
        nullable=False
    )

    reported_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        index=True
    )

    description: Mapped[str | None] = mapped_column(
        Text,
        nullable=True
    )

    source: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="COMMUNITY",
        server_default="COMMUNITY"
    )

    crossing = relationship("Crossing")

    def __repr__(self):
        return (
            f"<CommunityReport(crossing_id={self.crossing_id}, "
            f"status={self.reported_status})>"
        )
