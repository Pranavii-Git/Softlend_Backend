"""
Pydantic v2 schemas for the CreditGap resource.

- impact: restricted to the literal set {high, medium, low}
- estimated_score_gain: StrictInt, must be a positive integer (bools and
  numeric strings are rejected — see customer.py for rationale)

Custom validators raise "CODE::message" -- see customer.py's module
docstring for how the global handler turns this into a specific error
code instead of a generic VALIDATION_ERROR.
"""
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, StrictInt, field_validator


class CreditGapCreate(BaseModel):
    factor: str
    current_value: str
    ideal_value: str
    impact: Literal["high", "medium", "low"]
    estimated_score_gain: StrictInt
    action_description: str

    @field_validator("factor", "current_value", "ideal_value", "action_description")
    @classmethod
    def not_blank(cls, v: str) -> str:
        trimmed = v.strip()
        if not trimmed:
            raise ValueError("INVALID_FIELD::field must not be empty or whitespace-only")
        return trimmed

    @field_validator("estimated_score_gain")
    @classmethod
    def gain_must_be_positive(cls, v: int) -> int:
        if v <= 0:
            raise ValueError(
                "INVALID_SCORE_GAIN::estimated_score_gain must be a positive integer"
            )
        return v


class CreditGapCreateResponse(BaseModel):
    id: int
    factor: str
    status: str

    model_config = ConfigDict(from_attributes=True)


class CreditGapResolveResponse(BaseModel):
    id: int
    factor: str
    status: str
    resolved_at: datetime

    model_config = ConfigDict(from_attributes=True)


class CreditGapDetail(BaseModel):
    id: int
    factor: str
    current_value: str
    ideal_value: str
    impact: str
    estimated_score_gain: int
    action_description: str
    status: str
    resolved_at: datetime | None = None

    model_config = ConfigDict(from_attributes=True)
