from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.credit_gap import (
    CreditGapCreate,
    CreditGapCreateResponse,
    CreditGapResolveResponse,
)
from app.services import credit_gap_service

router = APIRouter(tags=["credit-gaps"])


@router.post(
    "/customers/{customer_id}/credit-gaps",
    response_model=CreditGapCreateResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_credit_gap(customer_id: int, payload: CreditGapCreate, db: Session = Depends(get_db)):
    gap = credit_gap_service.create_credit_gap(db, customer_id, payload)
    return gap


@router.patch("/credit-gaps/{gap_id}/resolve", response_model=CreditGapResolveResponse)
def resolve_credit_gap(gap_id: int, db: Session = Depends(get_db)):
    gap = credit_gap_service.resolve_credit_gap(db, gap_id)
    return gap
