import datetime as dt
from decimal import Decimal

from sqlalchemy import ForeignKey, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(254), unique=True)
    password_hash: Mapped[str] = mapped_column(String(72))


class Trip(Base):
    __tablename__ = "trips"
    id: Mapped[int] = mapped_column(primary_key=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(120))
    destination: Mapped[str] = mapped_column(String(120))
    start_date: Mapped[dt.date]
    end_date: Mapped[dt.date]
    budget: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    share_token: Mapped[str | None] = mapped_column(String(64), unique=True)

    stops: Mapped[list["Stop"]] = relationship(
        cascade="all, delete-orphan", order_by="(Stop.day, Stop.position, Stop.id)"
    )
    expenses: Mapped[list["Expense"]] = relationship(
        cascade="all, delete-orphan", order_by="(Expense.spent_on, Expense.id)"
    )


class Stop(Base):
    __tablename__ = "stops"
    id: Mapped[int] = mapped_column(primary_key=True)
    trip_id: Mapped[int] = mapped_column(ForeignKey("trips.id", ondelete="CASCADE"), index=True)
    day: Mapped[int]
    position: Mapped[int]
    name: Mapped[str] = mapped_column(String(200))
    latitude: Mapped[float]
    longitude: Mapped[float]
    note: Mapped[str] = mapped_column(String(500), default="")


class Expense(Base):
    __tablename__ = "expenses"
    id: Mapped[int] = mapped_column(primary_key=True)
    trip_id: Mapped[int] = mapped_column(ForeignKey("trips.id", ondelete="CASCADE"), index=True)
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    category: Mapped[str] = mapped_column(String(40))
    spent_on: Mapped[dt.date]
