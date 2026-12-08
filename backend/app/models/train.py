from datetime import date
from sqlalchemy import Boolean, Date, ForeignKey, String, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base


class Train(Base):
    __tablename__ = "trains"

    id: Mapped[int] = mapped_column(
        primary_key=True,
        index=True
    )

    train_number: Mapped[str] = mapped_column(
        String(10),
        unique=True,
        nullable=False,
        index=True
    )

    train_name: Mapped[str] = mapped_column(
        String(150),
        nullable=False
    )

    source_station_id: Mapped[int] = mapped_column(
        ForeignKey("stations.id", ondelete="RESTRICT"),
        nullable=False
    )

    destination_station_id: Mapped[int] = mapped_column(
        ForeignKey("stations.id", ondelete="RESTRICT"),
        nullable=False
    )

    days_of_operation: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True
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

    source_station = relationship(
        "Station",
        foreign_keys=[source_station_id]
    )

    destination_station = relationship(
        "Station",
        foreign_keys=[destination_station_id]
    )

    schedules = relationship(
        "TrainSchedule",
        back_populates="train",
        cascade="all, delete-orphan"
    )

    def __repr__(self):
        return f"<Train(number={self.train_number}, name={self.train_name})>"
