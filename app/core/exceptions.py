"""
Custom application exceptions.

Every business-logic failure in this API raises one of these instead of
a generic HTTPException, so that the global handler in `main.py` can
guarantee the exact error shape the assessment requires:

    { "error": "Human readable message", "code": "SNAKE_CASE_CODE" }

This keeps error formatting out of route handlers entirely — routes only
decide *when* to raise, never *how* the error is serialised.
"""
from fastapi import status


class AppError(Exception):
    """Base class for all domain errors. Carries an HTTP status, a
    machine-readable SNAKE_CASE code, and a human-readable message."""

    status_code: int = status.HTTP_400_BAD_REQUEST
    code: str = "BAD_REQUEST"

    def __init__(self, message: str, code: str | None = None, status_code: int | None = None):
        self.message = message
        if code:
            self.code = code
        if status_code:
            self.status_code = status_code
        super().__init__(message)


class CustomerNotFound(AppError):
    status_code = status.HTTP_404_NOT_FOUND
    code = "CUSTOMER_NOT_FOUND"

    def __init__(self, customer_id: int):
        super().__init__(f"Customer with id {customer_id} not found.")


class CreditGapNotFound(AppError):
    status_code = status.HTTP_404_NOT_FOUND
    code = "CREDIT_GAP_NOT_FOUND"

    def __init__(self, gap_id: int):
        super().__init__(f"Credit gap with id {gap_id} not found.")


class OfferNotFound(AppError):
    status_code = status.HTTP_404_NOT_FOUND
    code = "OFFER_NOT_FOUND"

    def __init__(self, offer_id: int):
        super().__init__(f"Offer with id {offer_id} not found.")


class DuplicateMobile(AppError):
    status_code = status.HTTP_409_CONFLICT
    code = "DUPLICATE_MOBILE"

    def __init__(self, mobile: str):
        super().__init__(f"A customer with mobile number {mobile} already exists.")


class InvalidStatusTransition(AppError):
    status_code = 422
    code = "INVALID_STATUS_TRANSITION"

    def __init__(self, current: str, target: str):
        super().__init__(f"Cannot transition offer from '{current}' to '{target}'.")


class OfferLocked(AppError):
    status_code = 422
    code = "OFFER_LOCKED"

    def __init__(self, current_score: int | None, required_score: int):
        score_text = "no score on record" if current_score is None else f"score {current_score}"
        super().__init__(
            f"Offer is locked. Customer has {score_text}, which is below the required {required_score}."
        )


class GapAlreadyResolved(AppError):
    status_code = 422
    code = "GAP_ALREADY_RESOLVED"

    def __init__(self, gap_id: int):
        super().__init__(f"Credit gap {gap_id} is already resolved.")
