from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.offer import EmiResponse, OfferCreate, OfferResponse, OfferStatusUpdate
from app.services import offer_service

router = APIRouter(tags=["offers"])


@router.post(
    "/customers/{customer_id}/offers",
    response_model=OfferResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_offer(customer_id: int, payload: OfferCreate, db: Session = Depends(get_db)):
    return offer_service.create_offer(db, customer_id, payload)


@router.get("/customers/{customer_id}/offers", response_model=list[OfferResponse])
def list_offers(
    customer_id: int,
    locked: bool | None = Query(default=None, description="Filter by locked status: true/false"),
    db: Session = Depends(get_db),
):
    return offer_service.list_offers(db, customer_id, locked)


@router.patch("/offers/{offer_id}/status", response_model=OfferResponse)
def update_offer_status(offer_id: int, payload: OfferStatusUpdate, db: Session = Depends(get_db)):
    return offer_service.update_offer_status(db, offer_id, payload.status)


@router.get("/offers/{offer_id}/emi", response_model=EmiResponse)
def get_emi(offer_id: int, db: Session = Depends(get_db)):
    return offer_service.calculate_emi(db, offer_id)
