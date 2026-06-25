"""
Pydantic v2 schemas for the Offer resource.

- amount, interest_rate: Decimal (not float) to avoid binary floating
  point rounding issues on monetary values; both must be > 0. Values are
  explicitly rounded to 2 decimal places here (matching the DB column's
  DECIMAL(12,2) / DECIMAL(5,2) precision) so the rounding is a documented,
  intentional API behavior rather than an implicit side effect of the
  database silently truncating extra precision on insert.
- tenure_months: StrictInt, must be > 0
- min_score_required: StrictInt, must be within the valid CIBIL range
  (300-900) — an offer that nobody could ever unlock, or one that's
  unlocked for everyone regardless of score, is almost certainly a data
  entry mistake worth catching at the API boundary
"""
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal

from pydantic import BaseModel, ConfigDict, Field, StrictInt, field_validator

TWO_PLACES = Decimal("0.01")


class OfferCreate(BaseModel):
    lender: str
    amount: Decimal = Field(gt=0)
    interest_rate: Decimal = Field(gt=0)
    tenure_months: StrictInt = Field(gt=0)
    min_score_required: StrictInt = Field(default=650)

    @field_validator("lender")
    @classmethod
    def lender_not_blank(cls, v: str) -> str:
        trimmed = v.strip()
        if not trimmed:
            raise ValueError("INVALID_LENDER::lender must not be empty or whitespace-only")
        return trimmed

    @field_validator("amount", "interest_rate")
    @classmethod
    def round_to_two_decimal_places(cls, v: Decimal) -> Decimal:
        rounded = v.quantize(TWO_PLACES, rounding=ROUND_HALF_UP)
        if rounded <= 0:
            raise ValueError(
                "INVALID_AMOUNT::value must be greater than 0 after rounding to 2 decimal places"
            )
        return rounded

    @field_validator("min_score_required")
    @classmethod
    def score_in_range(cls, v: int) -> int:
        if v < 300 or v > 900:
            raise ValueError(
                "INVALID_MIN_SCORE::min_score_required must be between 300 and 900"
            )
        return v


class OfferResponse(BaseModel):
    id: int
    lender: str
    amount: Decimal
    interest_rate: Decimal
    tenure_months: int
    min_score_required: int
    status: str
    locked: bool
    score_gap: int
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class OfferStatusUpdate(BaseModel):
    status: str

    @field_validator("status")
    @classmethod
    def status_must_be_known(cls, v: str) -> str:
        allowed = {"pending", "active", "disbursed"}
        if v not in allowed:
            raise ValueError(f"INVALID_STATUS_VALUE::status must be one of {sorted(allowed)}")
        return v


class EmiResponse(BaseModel):
    offer_id: int
    principal: Decimal
    interest_rate: Decimal
    tenure_months: int
    monthly_emi: float
