"""
Business logic for credit gaps and the derived credit profile.

Key formula (from the assessment spec):

    potential_score = cibil_score + sum(estimated_score_gain for OPEN gaps)
    capped at 900, never includes resolved gaps

Edge case not explicitly covered by the spec: what if the customer has no
cibil_score yet? Summing gains onto "no score" is not meaningful, so we
return `potential_score = None` in that case rather than treating the
missing score as 0 — a fabricated "0 + gains" figure would misleadingly
imply we know the customer's score is zero, when in fact we simply don't
have one on file.
"""
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import CreditGapNotFound, GapAlreadyResolved
from app.models.models import CreditGap, Customer
from app.schemas.credit_gap import CreditGapCreate
from app.services.customer_service import get_customer_or_404

MAX_CIBIL_SCORE = 900


def create_credit_gap(db: Session, customer_id: int, payload: CreditGapCreate) -> CreditGap:
    get_customer_or_404(db, customer_id)  # raises CustomerNotFound if missing

    gap = CreditGap(
        customer_id=customer_id,
        factor=payload.factor,
        current_value=payload.current_value,
        ideal_value=payload.ideal_value,
        impact=payload.impact,
        estimated_score_gain=payload.estimated_score_gain,
        action_description=payload.action_description,
        status="open",
    )
    db.add(gap)
    db.commit()
    db.refresh(gap)
    return gap


def get_gap_or_404(db: Session, gap_id: int) -> CreditGap:
    gap = db.get(CreditGap, gap_id)
    if gap is None:
        raise CreditGapNotFound(gap_id)
    return gap


def resolve_credit_gap(db: Session, gap_id: int) -> CreditGap:
    gap = get_gap_or_404(db, gap_id)
    if gap.status == "resolved":
        raise GapAlreadyResolved(gap_id)

    gap.status = "resolved"
    gap.resolved_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(gap)
    return gap


def compute_potential_score(customer: Customer, open_gaps: list[CreditGap]) -> int | None:
    """Returns None if the customer has no score on record yet."""
    if customer.cibil_score is None:
        return None
    total_gain = sum(g.estimated_score_gain for g in open_gaps)
    return min(MAX_CIBIL_SCORE, customer.cibil_score + total_gain)


def get_credit_profile(db: Session, customer_id: int) -> dict:
    customer = get_customer_or_404(db, customer_id)

    gaps = list(
        db.execute(
            select(CreditGap)
            .where(CreditGap.customer_id == customer_id)
            .order_by(CreditGap.created_at.asc())
        ).scalars()
    )
    open_gaps = [g for g in gaps if g.status == "open"]
    resolved_gaps = [g for g in gaps if g.status == "resolved"]

    return {
        "customer_id": customer.id,
        "name": customer.name,
        "cibil_score": customer.cibil_score,
        "score_fetched_at": customer.score_fetched_at,
        "potential_score": compute_potential_score(customer, open_gaps),
        "gaps": gaps,
        "open_gaps": len(open_gaps),
        "resolved_gaps": len(resolved_gaps),
    }


def get_improvement_summary(db: Session, customer_id: int) -> dict:
    """Bonus endpoint logic: resolved gap count, points recovered so far,
    and remaining potential gain from gaps still open."""
    customer = get_customer_or_404(db, customer_id)

    gaps = list(
        db.execute(select(CreditGap).where(CreditGap.customer_id == customer_id)).scalars()
    )
    resolved_gaps = [g for g in gaps if g.status == "resolved"]
    open_gaps = [g for g in gaps if g.status == "open"]

    total_recovered = sum(g.estimated_score_gain for g in resolved_gaps)
    remaining_potential = sum(g.estimated_score_gain for g in open_gaps)

    return {
        "customer_id": customer.id,
        "resolved_gaps_count": len(resolved_gaps),
        "total_score_points_recovered": total_recovered,
        "remaining_potential_score_gain": remaining_potential,
        "current_score": customer.cibil_score,
        "potential_score": compute_potential_score(customer, open_gaps),
    }
