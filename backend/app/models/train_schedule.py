from datetime import time, date
from sqlalchemy import (
    Boolean,
    Date,
    ForeignKey,
    Integer,
    SmallInteger,
    String,
    Time,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base


class TrainSchedule(Base):
    __tablename__ = "train_schedules"

    __table_args__ = (
        UniqueConstraint(
            "train_id",
            "station_id",
            name="uq_train_station_schedule"
        ),
    )

    id: Mapped[int] = mapped_column(
        primary_key=True,
        index=True
    )

    train_id: Mapped[int] = mapped_column(
        ForeignKey("trains.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    station_id: Mapped[int] = mapped_column(
        ForeignKey("stations.id", ondelete="RESTRICT"),
        nullable=False,
        index=True
    )

    arrival_time: Mapped[time | None] = mapped_column(
        Time,
        nullable=True
    )

    departure_time: Mapped[time | None] = mapped_column(
        Time,
        nullable=True
    )

    day_offset: Mapped[int] = mapped_column(
        SmallInteger,
        nullable=False,
        default=0
    )

    stop_sequence: Mapped[int] = mapped_column(
        Integer,
        nullable=False
    )

    halt_duration_minutes: Mapped[int | None] = mapped_column(
        SmallInteger,
        nullable=True,
        default=0
    )

    is_scheduled_stop: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default=text("true")
    )

    is_verified: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default=text("false")
    )

    source_url: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True
    )

    verified_date: Mapped[date | None] = mapped_column(
        Date,
        nullable=True
    )

    train = relationship(
        "Train",
        back_populates="schedules"
    )

    station = relationship("Station")

    def __repr__(self):
        return (
            f"<TrainSchedule(train_id={self.train_id}, "
            f"station_id={self.station_id}, "
            f"sequence={self.stop_sequence})>"
        )
