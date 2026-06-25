"""
FastAPI application entrypoint.

Global exception handlers here are what guarantee EVERY error response —
whether raised deliberately by our services, thrown by Pydantic request
validation, or surfaced by a raw DB integrity violation — comes back in
the exact shape the assessment requires:

    { "error": "Human readable message", "code": "SNAKE_CASE_CODE" }

This is deliberately centralised rather than handled per-route, so no
route can accidentally leak FastAPI's default error shape.
"""
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api import credit_gaps, customers, offers
from app.core.exceptions import AppError
from app.database import Base, engine
from app.middleware.logging_middleware import RequestLoggingMiddleware


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Equivalent to running migrations/001_init.sql for a fresh DB; safe
    # to call repeatedly since create_all is a no-op for existing tables.
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title="Softlend Customer Credit Profile & Loan Offer Management API",
    description=(
        "Manages customer credit profiles, tracks credit-improvement gaps, "
        "and serves score-gated loan offers."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(RequestLoggingMiddleware)

app.include_router(customers.router)
app.include_router(credit_gaps.router)
app.include_router(offers.router)


# Fallback codes for built-in Pydantic failures (missing field, wrong
# type, Literal mismatch) that never reach a custom validator and so
# never carry a "CODE::" prefix of their own.
FIELD_ERROR_CODES = {
    "name": "INVALID_NAME",
    "mobile": "INVALID_MOBILE",
    "pan": "INVALID_PAN",
    "cibil_score": "INVALID_CREDIT_SCORE",
    "impact": "INVALID_IMPACT",
    "estimated_score_gain": "INVALID_SCORE_GAIN",
    "amount": "INVALID_AMOUNT",
    "interest_rate": "INVALID_INTEREST_RATE",
    "tenure_months": "INVALID_TENURE",
    "min_score_required": "INVALID_MIN_SCORE",
    "status": "INVALID_STATUS_VALUE",
    "lender": "INVALID_LENDER",
}


@app.exception_handler(AppError)
def handle_app_error(request: Request, exc: AppError) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": exc.message, "code": exc.code},
    )


@app.exception_handler(RequestValidationError)
def handle_validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
    """Pydantic/FastAPI request-validation failures -> consistent shape,
    with a SPECIFIC error code per field rather than one generic
    VALIDATION_ERROR for everything.

    Two sources of specific codes:
    1. Custom field_validators raise "CODE::message" (see e.g.
       app/schemas/customer.py) — we split on "::" and use CODE directly.
    2. Pydantic's own built-in checks (missing field, wrong type, a
       Literal mismatch like `impact`) carry no such prefix, so we fall
       back to a field-name -> code lookup for the fields the brief
       names explicitly.
    """
    first_error = exc.errors()[0]
    loc = [str(part) for part in first_error.get("loc", []) if part != "body"]
    field = ".".join(loc)
    raw_msg = first_error.get("msg", "Invalid request data.")

    # Pydantic prefixes custom ValueError messages with "Value error, ".
    cleaned_msg = raw_msg.removeprefix("Value error, ")

    if "::" in cleaned_msg:
        code, message = cleaned_msg.split("::", 1)
    else:
        code = FIELD_ERROR_CODES.get(field, "VALIDATION_ERROR")
        message = cleaned_msg

    full_message = f"{field}: {message}" if field else message
    return JSONResponse(
        status_code=422,
        content={"error": full_message, "code": code},
    )


@app.exception_handler(IntegrityError)
def handle_integrity_error(request: Request, exc: IntegrityError) -> JSONResponse:
    """Catch-all for DB-level constraint violations not already caught by
    an application-level check (defence in depth — e.g. a value that
    passes Pydantic validation but still violates a CHECK constraint
    after rounding, or a race condition on a UNIQUE constraint).

    SQLite's error text distinguishes the constraint type, so we use it
    to pick the more accurate status code: CHECK violations are caller
    error (422), UNIQUE violations are a conflict with existing data (409).
    """
    detail = str(exc.orig).lower() if exc.orig else ""
    if "unique" in detail:
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content={"error": "A unique constraint was violated.", "code": "DUPLICATE_RESOURCE"},
        )
    return JSONResponse(
        status_code=422,
        content={"error": "A database constraint was violated.", "code": "INTEGRITY_ERROR"},
    )


@app.exception_handler(StarletteHTTPException)
def handle_http_exception(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    code = "NOT_FOUND" if exc.status_code == 404 else "HTTP_ERROR"
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": str(exc.detail), "code": code},
    )


@app.get("/health", tags=["meta"])
def health_check():
    return {"status": "ok"}
