from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.credit_profile import CreditProfileResponse, ImprovementSummaryResponse
from app.schemas.customer import (
    CreditScoreUpdate,
    CreditScoreUpdateResponse,
    CustomerCreate,
    CustomerCreateResponse,
)
from app.services import credit_gap_service, customer_service

router = APIRouter(tags=["customers"])


@router.post("/customers", response_model=CustomerCreateResponse, status_code=status.HTTP_201_CREATED)
def create_customer(payload: CustomerCreate, db: Session = Depends(get_db)):
    customer = customer_service.create_customer(db, payload)
    return customer


@router.post("/customers/{customer_id}/credit-score", response_model=CreditScoreUpdateResponse)
def update_credit_score(
    customer_id: int, payload: CreditScoreUpdate, db: Session = Depends(get_db)
):
    customer = customer_service.update_credit_score(db, customer_id, payload)
    return customer


@router.get("/customers/{customer_id}/credit-profile", response_model=CreditProfileResponse)
def get_credit_profile(customer_id: int, db: Session = Depends(get_db)):
    profile = credit_gap_service.get_credit_profile(db, customer_id)
    return profile


@router.get(
    "/customers/{customer_id}/improvement-summary", response_model=ImprovementSummaryResponse
)
def get_improvement_summary(customer_id: int, db: Session = Depends(get_db)):
    summary = credit_gap_service.get_improvement_summary(db, customer_id)
    return summary
