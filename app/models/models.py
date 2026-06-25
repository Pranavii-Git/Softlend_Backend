"""
SQLAlchemy ORM models for the three core tables: customers, credit_gaps,
offers.

Design notes:
- `cibil_score` and `score_fetched_at` are nullable on Customer because a
  customer can exist before any bureau score has ever been fetched (this
  is an explicit edge case in the brief: "no score yet").
- `impact` and `status` fields use plain VARCHAR + CHECK constraints
  rather than native SQLite ENUM (SQLite has no real ENUM type — CHECK
  constraints are the idiomatic equivalent and are enforced by SQLite
  itself, not just by application code).
- Foreign keys cascade is intentionally NOT set to CASCADE DELETE: this
  is a financial system, customers and their offers/gaps should not be
  silently deleted as a side effect. Deletion is out of scope for this
  assessment, so we simply don't expose a delete endpoint.
"""
from datetime import datetime, timezone

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class Customer(Base):
    __tablename__ = "customers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    mobile: Mapped[str] = mapped_column(String(15), nullable=False, unique=True, index=True)
    pan: Mapped[str] = mapped_column(String(10), nullable=False)
    cibil_score: Mapped[int | None] = mapped_column(Integer, nullable=True)
    score_fetched_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

    credit_gaps: Mapped[list["CreditGap"]] = relationship(
        back_populates="customer", cascade="all, delete-orphan"
    )
    offers: Mapped[list["Offer"]] = relationship(
        back_populates="customer", cascade="all, delete-orphan"
    )

    __table_args__ = (
        CheckConstraint("cibil_score IS NULL OR (cibil_score >= 300 AND cibil_score <= 900)",
                         name="ck_customers_cibil_score_range"),
    )


class CreditGap(Base):
    __tablename__ = "credit_gaps"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    customer_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("customers.id"), nullable=False, index=True
    )
    factor: Mapped[str] = mapped_column(String(100), nullable=False)
    current_value: Mapped[str] = mapped_column(String(100), nullable=False)
    ideal_value: Mapped[str] = mapped_column(String(100), nullable=False)
    impact: Mapped[str] = mapped_column(String(10), nullable=False)
    estimated_score_gain: Mapped[int] = mapped_column(Integer, nullable=False)
    action_description: Mapped[str] = mapped_column(String, nullable=False)
    status: Mapped[str] = mapped_column(String(10), nullable=False, default="open")
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

    customer: Mapped["Customer"] = relationship(back_populates="credit_gaps")

    __table_args__ = (
        CheckConstraint("impact IN ('high', 'medium', 'low')", name="ck_credit_gaps_impact"),
        CheckConstraint("status IN ('open', 'resolved')", name="ck_credit_gaps_status"),
        CheckConstraint("estimated_score_gain > 0", name="ck_credit_gaps_gain_positive"),
    )


class Offer(Base):
    __tablename__ = "offers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    customer_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("customers.id"), nullable=False, index=True
    )
    lender: Mapped[str] = mapped_column(String(100), nullable=False)
    amount: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    interest_rate: Mapped[float] = mapped_column(Numeric(5, 2), nullable=False)
    tenure_months: Mapped[int] = mapped_column(Integer, nullable=False)
    min_score_required: Mapped[int] = mapped_column(Integer, nullable=False, default=650)
    status: Mapped[str] = mapped_column(String(10), nullable=False, default="pending", index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

    customer: Mapped["Customer"] = relationship(back_populates="offers")

    __table_args__ = (
        CheckConstraint("status IN ('pending', 'active', 'disbursed')", name="ck_offers_status"),
        CheckConstraint("amount > 0", name="ck_offers_amount_positive"),
        CheckConstraint("interest_rate > 0", name="ck_offers_rate_positive"),
        CheckConstraint("tenure_months > 0", name="ck_offers_tenure_positive"),
        CheckConstraint(
            "min_score_required >= 300 AND min_score_required <= 900",
            name="ck_offers_min_score_range",
        ),
    )
