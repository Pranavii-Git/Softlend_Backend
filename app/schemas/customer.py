"""
Pydantic v2 schemas for the Customer resource.

Validation here is deliberately strict and matches the assessment spec
exactly:
- name: required, trimmed, must not be empty after trimming
- mobile: required, exactly 10 digits (no +91, no spaces, no dashes)
- pan: required, must match ^[A-Z]{5}[0-9]{4}[A-Z]{1}$ exactly (uppercase
  enforced — we do NOT silently uppercase user input, since a PAN is a
  legal identifier and silent mutation could mask a real data-entry bug)

Validators raise messages prefixed "CODE::" (e.g. "INVALID_PAN::...").
The global validation handler in app/main.py strips this prefix and uses
it as the response's `code` field, so each field gets the exact
SNAKE_CASE error code the brief specifies (INVALID_PAN, INVALID_MOBILE)
instead of one generic VALIDATION_ERROR for every failure.
"""
import re
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, StrictInt, field_validator

MOBILE_REGEX = re.compile(r"^\d{10}$")
PAN_REGEX = re.compile(r"^[A-Z]{5}[0-9]{4}[A-Z]{1}$")


class CustomerCreate(BaseModel):
    name: str
    mobile: str
    pan: str

    @field_validator("name")
    @classmethod
    def validate_name(cls, v: str) -> str:
        trimmed = v.strip()
        if not trimmed:
            raise ValueError("INVALID_NAME::name must not be empty or whitespace-only")
        return trimmed

    @field_validator("mobile")
    @classmethod
    def validate_mobile(cls, v: str) -> str:
        trimmed = v.strip()
        if not MOBILE_REGEX.match(trimmed):
            raise ValueError("INVALID_MOBILE::mobile must be exactly 10 digits")
        return trimmed

    @field_validator("pan")
    @classmethod
    def validate_pan(cls, v: str) -> str:
        trimmed = v.strip()
        if not PAN_REGEX.match(trimmed):
            raise ValueError(
                "INVALID_PAN::pan must match the format AAAAA9999A (5 letters, 4 digits, 1 letter)"
            )
        return trimmed


class CustomerCreateResponse(BaseModel):
    id: int
    name: str
    mobile: str

    model_config = ConfigDict(from_attributes=True)


class CreditScoreUpdate(BaseModel):
    cibil_score: StrictInt

    @field_validator("cibil_score")
    @classmethod
    def validate_score_range(cls, v: int) -> int:
        if v < 300 or v > 900:
            raise ValueError("INVALID_CREDIT_SCORE::cibil_score must be between 300 and 900")
        return v


class CreditScoreUpdateResponse(BaseModel):
    customer_id: int = Field(validation_alias="id")
    cibil_score: int
    score_fetched_at: datetime

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)
