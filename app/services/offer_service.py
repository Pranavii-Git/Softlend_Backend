"""
Business logic for offers: creation, score-gated listing, status
transitions, and EMI calculation.

Locked/unlocked semantics (per spec):
    locked   = customer.cibil_score < offer.min_score_required
    unlocked = customer.cibil_score >= offer.min_score_required

Extension not explicitly in the spec: a customer with NO score yet
(cibil_score is None) is treated as locked for every offer, since we
have no basis to say they meet any threshold. This is the safer
interpretation of "we don't serve a locked offer just because they
asked" from the brief's background section.

score_gap (per spec):
    score_gap = max(0, min_score_required - cibil_score)
Extended the same way: if cibil_score is None, score_gap equals the
full min_score_required (the entire threshold is still unmet).

Status transitions allowed: pending -> active -> disbursed only.
An offer cannot move to 'active' while locked.
"""
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import InvalidStatusTransition, OfferLocked, OfferNotFound
from app.models.models import Customer, Offer
from app.schemas.offer import OfferCreate
from app.services.customer_service import get_customer_or_404

ALLOWED_TRANSITIONS: dict[str, set[str]] = {
    "pending": {"active"},
    "active": {"disbursed"},
    "disbursed": set(),
}


def is_locked(customer: Customer, offer: Offer) -> bool:
    if customer.cibil_score is None:
        return True
    return customer.cibil_score < offer.min_score_required


def compute_score_gap(customer: Customer, offer: Offer) -> int:
    if customer.cibil_score is None:
        return offer.min_score_required
    return max(0, offer.min_score_required - customer.cibil_score)


def create_offer(db: Session, customer_id: int, payload: OfferCreate) -> dict:
    customer = get_customer_or_404(db, customer_id)

    offer = Offer(
        customer_id=customer_id,
        lender=payload.lender,
        amount=payload.amount,
        interest_rate=payload.interest_rate,
        tenure_months=payload.tenure_months,
        min_score_required=payload.min_score_required,
        status="pending",
    )
    db.add(offer)
    db.commit()
    db.refresh(offer)
    return _to_offer_dict(offer, customer, is_locked(customer, offer))


def list_offers(db: Session, customer_id: int, locked_filter: bool | None) -> list[dict]:
    customer = get_customer_or_404(db, customer_id)

    offers = list(
        db.execute(
            select(Offer)
            .where(Offer.customer_id == customer_id)
            .order_by(Offer.created_at.asc())
        ).scalars()
    )

    enriched = []
    for offer in offers:
        locked = is_locked(customer, offer)
        if locked_filter is not None and locked != locked_filter:
            continue
        enriched.append(_to_offer_dict(offer, customer, locked))
    return enriched


def get_offer_or_404(db: Session, offer_id: int) -> Offer:
    offer = db.get(Offer, offer_id)
    if offer is None:
        raise OfferNotFound(offer_id)
    return offer


def update_offer_status(db: Session, offer_id: int, target_status: str) -> dict:
    offer = get_offer_or_404(db, offer_id)
    current_status = offer.status

    if target_status not in ALLOWED_TRANSITIONS.get(current_status, set()):
        raise InvalidStatusTransition(current_status, target_status)

    customer = get_customer_or_404(db, offer.customer_id)

    if target_status == "active" and is_locked(customer, offer):
        raise OfferLocked(customer.cibil_score, offer.min_score_required)

    offer.status = target_status
    db.commit()
    db.refresh(offer)

    return _to_offer_dict(offer, customer, is_locked(customer, offer))


def calculate_emi(db: Session, offer_id: int) -> dict:
    offer = get_offer_or_404(db, offer_id)

    principal = float(offer.amount)
    annual_rate = float(offer.interest_rate)
    n = offer.tenure_months

    r = annual_rate / 12 / 100
    if r == 0:
        # Defensive guard: schema validation requires interest_rate > 0,
        # so this path should be unreachable in practice, but a 0% rate
        # is mathematically valid (simple division) and must not raise
        # a ZeroDivisionError if this constraint is ever relaxed.
        monthly_emi = principal / n
    else:
        factor = (1 + r) ** n
        monthly_emi = principal * r * factor / (factor - 1)

    return {
        "offer_id": offer.id,
        "principal": offer.amount,
        "interest_rate": offer.interest_rate,
        "tenure_months": offer.tenure_months,
        "monthly_emi": round(monthly_emi, 2),
    }


def _to_offer_dict(offer: Offer, customer: Customer, locked: bool) -> dict:
    return {
        "id": offer.id,
        "lender": offer.lender,
        "amount": offer.amount,
        "interest_rate": offer.interest_rate,
        "tenure_months": offer.tenure_months,
        "min_score_required": offer.min_score_required,
        "status": offer.status,
        "locked": locked,
        "score_gap": compute_score_gap(customer, offer),
        "created_at": offer.created_at,
    }
