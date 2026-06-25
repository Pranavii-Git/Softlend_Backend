"""
Business logic for customer creation and credit-score updates.

Kept thin and DB-aware — these functions own transactions and raise
domain exceptions; they never touch HTTP concepts (status codes, request
objects). That belongs entirely to the api/ layer.
"""
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import CustomerNotFound, DuplicateMobile
from app.models.models import Customer
from app.schemas.customer import CreditScoreUpdate, CustomerCreate


def create_customer(db: Session, payload: CustomerCreate) -> Customer:
    existing = db.execute(
        select(Customer).where(Customer.mobile == payload.mobile)
    ).scalar_one_or_none()
    if existing is not None:
        raise DuplicateMobile(payload.mobile)

    customer = Customer(name=payload.name, mobile=payload.mobile, pan=payload.pan)
    db.add(customer)
    db.commit()
    db.refresh(customer)
    return customer


def get_customer_or_404(db: Session, customer_id: int) -> Customer:
    customer = db.get(Customer, customer_id)
    if customer is None:
        raise CustomerNotFound(customer_id)
    return customer


def update_credit_score(db: Session, customer_id: int, payload: CreditScoreUpdate) -> Customer:
    customer = get_customer_or_404(db, customer_id)
    customer.cibil_score = payload.cibil_score
    customer.score_fetched_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(customer)
    return customer
