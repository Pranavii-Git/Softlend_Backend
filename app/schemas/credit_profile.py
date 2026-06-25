"""
Response schema for GET /customers/{id}/credit-profile.

`cibil_score`, `score_fetched_at`, and `potential_score` are all
nullable to correctly represent a customer who has never had a score
fetched yet (explicit edge case: "no score yet" in the brief).
"""
from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.schemas.credit_gap import CreditGapDetail


class CreditProfileResponse(BaseModel):
    customer_id: int
    name: str
    cibil_score: int | None
    score_fetched_at: datetime | None
    potential_score: int | None
    gaps: list[CreditGapDetail]
    open_gaps: int
    resolved_gaps: int

    model_config = ConfigDict(from_attributes=True)


class ImprovementSummaryResponse(BaseModel):
    """Bonus endpoint: GET /customers/{id}/improvement-summary"""

    customer_id: int
    resolved_gaps_count: int
    total_score_points_recovered: int
    remaining_potential_score_gain: int
    current_score: int | None
    potential_score: int | None

    model_config = ConfigDict(from_attributes=True)
