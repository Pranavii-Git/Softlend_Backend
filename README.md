# Softlend — Customer Credit Profile & Loan Offer Management API

A REST API that manages a customer's credit profile (CIBIL score + the
specific issues dragging it down), tracks their credit-improvement
actions over time, and serves loan offers that are gated by credit
score — an offer is never returned as usable to a customer who doesn't
yet qualify for it.

Built for the Softlend Backend Intern Evaluation Activity.

---

## 1. Project Overview

Three things are modeled here, matching how Softlend's real product works:

1. **Customers** — name, mobile (unique), PAN, and an optional CIBIL score.
2. **Credit gaps** — specific, actionable problems on a customer's credit
   report (e.g. "87% utilisation"), each with an estimated score-point
   recovery if fixed. Gaps can be resolved over time.
3. **Offers** — loan offers tied to a customer, each with a minimum score
   requirement. An offer is **locked** until the customer's score meets
   that requirement, and the API enforces this — a locked offer cannot be
   moved to `active` no matter what the caller requests.

The core derived concept is `potential_score`: what the customer's score
*could* become if they fixed every open gap. This is what powers
Softlend's "fix these 3 things → unlock this loan" pitch.

---

## 2. Architecture

```
Request
  │
  ▼
app/api/*            -- FastAPI routers: parse request, call service, return response
  │
  ▼
app/schemas/*         -- Pydantic v2 models: strict input validation, response shaping
  │
  ▼
app/services/*        -- business logic: locking rules, status transitions,
  │                       potential_score math, EMI formula
  ▼
app/models/*           -- SQLAlchemy ORM models + DB-level CHECK constraints
  │
  ▼
SQLite (softlend.db)
```

Design choices worth calling out:

- **Routes never touch the database directly.** Every route delegates to a
  service function and returns whatever it gives back. This keeps HTTP
  concerns (status codes, query params) separate from business rules
  (locking, transitions, score math), which is what makes the business
  logic independently testable (see `tests/`).
- **All errors funnel through one shape.** A single set of exception
  classes (`app/core/exceptions.py`) and global handlers
  (`app/main.py`) guarantee every error response — whether it's a
  domain rule violation, a Pydantic validation failure, or a raw DB
  constraint violation — comes back as:
  ```json
  { "error": "Human readable message", "code": "SNAKE_CASE_CODE" }
  ```
- **Validation is enforced twice**: once at the Pydantic layer (so bad
  requests fail fast with a clear message) and again at the DB layer via
  `CHECK` constraints (so the database itself can never end up in an
  invalid state, even from a bug elsewhere in the code).
- **Decimal, not float, for money.** `amount` and `interest_rate` use
  `Decimal` to avoid floating-point rounding drift on monetary values.
- **`StrictInt` on numeric identity fields** (`cibil_score`,
  `estimated_score_gain`, `tenure_months`, `min_score_required`). Plain
  Pydantic `int` silently accepts `True` (as `1`) and numeric strings
  like `"680"` — `StrictInt` rejects both, which matters for a field
  like a credit score where a silently-coerced boolean would be a real
  data integrity bug, not just a style nitpick.

---

## 3. Folder Structure

```
softlend-backend/
├── app/
│   ├── main.py                      # FastAPI app, global exception handlers
│   ├── config.py                    # .env-driven settings (no hardcoded values)
│   ├── database.py                  # SQLAlchemy engine/session/Base
│   ├── models/
│   │   └── models.py                # Customer, CreditGap, Offer ORM models
│   ├── schemas/
│   │   ├── customer.py
│   │   ├── credit_gap.py
│   │   ├── credit_profile.py
│   │   └── offer.py
│   ├── services/
│   │   ├── customer_service.py
│   │   ├── credit_gap_service.py    # potential_score logic lives here
│   │   └── offer_service.py         # locking, status transitions, EMI
│   ├── api/
│   │   ├── customers.py
│   │   ├── credit_gaps.py
│   │   └── offers.py
│   ├── core/
│   │   └── exceptions.py            # domain exceptions + error codes
│   └── middleware/
│       └── logging_middleware.py    # request logging (bonus)
├── migrations/
│   └── 001_init.sql                 # standalone schema script
├── scripts/
│   └── seed.py                      # seeds 5 customers / 15 gaps / 20 offers
├── postman/
│   └── softlend_api.postman_collection.json
├── tests/
│   ├── conftest.py                  # isolated in-memory DB per test
│   ├── test_customers.py
│   ├── test_credit_gaps.py
│   └── test_offers.py
├── requirements.txt
├── pytest.ini
├── .env.example
└── README.md
```

---

## 4. Setup Instructions

**Requirements:** Python 3.11+ (developed and tested on 3.12).

```bash
# 1. Clone and enter the project
cd softlend-backend

# 2. Create a virtual environment (recommended)
python3 -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Set up environment config
cp .env.example .env
# (defaults work out of the box — no editing required to run locally)
```

### Migration command

The app auto-creates all tables on startup (via SQLAlchemy metadata), so
**no manual migration step is required** for normal use. The schema is
also provided standalone for review/manual runs:

```bash
sqlite3 softlend.db < migrations/001_init.sql
```

### Seed command

```bash
python scripts/seed.py
```

This creates 5 customers, 15 credit gaps, and 20 offers, including one
customer of each required archetype (poor credit, excellent credit, no
score yet, resolved-gaps-only, mixed gaps). It prints each customer's ID
and label so you know what to hit in Postman/curl.

### Run command

```bash
uvicorn app.main:app --reload
```

The API is now live at `http://127.0.0.1:8000`. Interactive docs (Swagger
UI) are available at `http://127.0.0.1:8000/docs`.

### Run tests

```bash
pytest
```

49 tests covering success, failure, boundary, status-transition, and
score-gating cases (see [Section 8](#8-edge-cases-handled)).

---

## 5. API Documentation

All endpoints are prefixed with the base URL (e.g. `http://127.0.0.1:8000`).

| Method | Path | Description |
|---|---|---|
| POST | `/customers` | Create a customer |
| POST | `/customers/{id}/credit-score` | Update a customer's CIBIL score |
| POST | `/customers/{id}/credit-gaps` | Add a credit gap / improvement action |
| PATCH | `/credit-gaps/{id}/resolve` | Mark a gap as resolved |
| GET | `/customers/{id}/credit-profile` | Full credit profile: score, gaps, potential score |
| POST | `/customers/{id}/offers` | Create a loan offer for a customer |
| GET | `/customers/{id}/offers` | List offers, score-gated, with optional `?locked=` filter |
| PATCH | `/offers/{id}/status` | Transition offer status |
| GET | `/offers/{id}/emi` | Calculate monthly EMI (no DB write) |
| GET | `/customers/{id}/improvement-summary` | **Bonus**: resolved-gap stats |
| GET | `/health` | Liveness check |

### Example: Create a customer

**Request**
```http
POST /customers
Content-Type: application/json

{
  "name": "Ravi Kumar",
  "mobile": "9876543210",
  "pan": "ABCDE1234F"
}
```

**Response** `201 Created`
```json
{ "id": 1, "name": "Ravi Kumar", "mobile": "9876543210" }
```

**Failure — duplicate mobile** `409 Conflict`
```json
{ "error": "A customer with mobile number 9876543210 already exists.", "code": "DUPLICATE_MOBILE" }
```

**Failure — invalid PAN** `422 Unprocessable Entity`
```json
{ "error": "pan: pan must match the format AAAAA9999A (5 letters, 4 digits, 1 letter)", "code": "INVALID_PAN" }
```

### Example: Update credit score

```http
POST /customers/1/credit-score
Content-Type: application/json

{ "cibil_score": 680 }
```

```json
{ "customer_id": 1, "cibil_score": 680, "score_fetched_at": "2026-06-22T06:13:04.95Z" }
```

### Example: Get credit profile

```http
GET /customers/1/credit-profile
```

```json
{
  "customer_id": 1,
  "name": "Ravi Kumar",
  "cibil_score": 620,
  "score_fetched_at": "2026-01-10T00:00:00Z",
  "potential_score": 665,
  "gaps": [
    {
      "id": 1,
      "factor": "Credit utilisation",
      "current_value": "87%",
      "ideal_value": "below 30%",
      "impact": "high",
      "estimated_score_gain": 35,
      "action_description": "Pay down your HDFC credit card...",
      "status": "open",
      "resolved_at": null
    }
  ],
  "open_gaps": 2,
  "resolved_gaps": 0
}
```

`potential_score` is `null` if the customer has no `cibil_score` on
record yet — adding gap gains to "no score" isn't meaningful, so this
explicitly distinguishes "no score yet" from "score is zero."

### Example: List offers with filter

```http
GET /customers/1/offers?locked=false
```

```json
[
  {
    "id": 1,
    "lender": "HDFC Bank",
    "amount": "500000.00",
    "interest_rate": "10.50",
    "tenure_months": 36,
    "min_score_required": 620,
    "status": "pending",
    "locked": false,
    "score_gap": 0,
    "created_at": "2026-06-22T06:13:42.50Z"
  }
]
```

### Example: Invalid status transition

```http
PATCH /offers/1/status
Content-Type: application/json

{ "status": "disbursed" }
```

If the offer is currently `pending` (only `pending → active` is valid
from there):

```json
{ "error": "Cannot transition offer from 'pending' to 'disbursed'.", "code": "INVALID_STATUS_TRANSITION" }
```
`422 Unprocessable Entity`

### Example: Locked offer activation attempt

```json
{ "error": "Offer is locked. Customer has score 620, which is below the required 700.", "code": "OFFER_LOCKED" }
```
`422 Unprocessable Entity`

### Example: EMI calculation

```http
GET /offers/1/emi
```

```json
{
  "offer_id": 1,
  "principal": "500000.00",
  "interest_rate": "10.50",
  "tenure_months": 36,
  "monthly_emi": 16251.22
}
```

Formula: `EMI = [P × r × (1+r)^n] / [(1+r)^n − 1]`, where
`r = interest_rate / 12 / 100` and `n = tenure_months`.

### Example: Improvement summary (bonus)

```http
GET /customers/1/improvement-summary
```

```json
{
  "customer_id": 1,
  "resolved_gaps_count": 1,
  "total_score_points_recovered": 50,
  "remaining_potential_score_gain": 0,
  "current_score": 880,
  "potential_score": 880
}
```

---

## 6. Postman Usage

1. Open Postman → **Import** → select `postman/softlend_api.postman_collection.json`.
2. The collection uses a `base_url` variable (defaults to
   `http://127.0.0.1:8000`) — update it in the collection's **Variables**
   tab if running elsewhere.
3. Three folders: **Customers**, **Credit Gaps**, **Offers**. Every
   endpoint has at least one success request and one failure request;
   several also include explicit boundary cases (exact-score-boundary
   unlock, locked-offer activation rejection, invalid status transitions).
4. Some failure requests are intentionally order-dependent (e.g.
   "already resolved" assumes the success request before it has run) —
   each such request has a note explaining the dependency.

---

## 7. Design Decisions

- **No-score customers are treated as locked for every offer.** The spec
  defines `locked = cibil_score < min_score_required`, but doesn't say
  what happens when `cibil_score` is `null`. Since we have no basis to
  say an unscored customer meets any threshold, every offer is locked
  for them until a score is fetched. `score_gap` in this case equals the
  full `min_score_required`, since the entire threshold is unmet.
- **`potential_score` is `null`, not `0 + gains`, when there's no score
  yet.** Returning a fabricated number would misleadingly imply we know
  the customer's baseline is zero.
- **`potential_score` is capped at 900** even if summed gains would push
  it higher — 900 is the maximum valid CIBIL score.
- **Same-state "transitions" are rejected.** `pending → pending` isn't
  in the allowed transition map, so it correctly falls through to
  `INVALID_STATUS_TRANSITION` rather than being treated as a no-op.
- **PAN is validated as-is, not silently uppercased.** A PAN is a legal
  identifier; auto-correcting case could mask a genuine data-entry
  mistake from upstream.
- **Surrounding whitespace is trimmed before validating `name`, `mobile`,
  and `pan`** (e.g. accidental space from copy-paste), but the
  underlying value must still satisfy the exact format afterward —
  trimming is forgiving about *formatting*, never about *content*.
- **Decimal over float for money fields**, to avoid floating-point
  rounding drift on `amount` and `interest_rate`.
- **DB-level `CHECK` constraints mirror the Pydantic validation** (score
  ranges, positive amounts, valid enums) as defense in depth — the
  database itself can't end up in an invalid state even if a future code
  change skips a service-layer check.
- **A generic `IntegrityError` handler** is registered alongside the
  explicit `DuplicateMobile` check, to safely handle a theoretical race
  condition (two near-simultaneous requests with the same mobile number)
  without crashing with a raw 500.

---

## 8. Edge Cases Handled

| Area | Edge case | Behavior |
|---|---|---|
| Customer | Duplicate mobile | `409 DUPLICATE_MOBILE` |
| Customer | Invalid PAN format | `422 INVALID_PAN` |
| Customer | Invalid mobile (wrong length / non-digit) | `422 INVALID_MOBILE` |
| Customer | Whitespace-only name | `422 INVALID_NAME` |
| Customer | Surrounding whitespace on valid values | Trimmed, then accepted |
| Credit score | Customer not found | `404 CUSTOMER_NOT_FOUND` |
| Credit score | Score > 900 or < 300 | `422 INVALID_CREDIT_SCORE` |
| Credit score | Wrong type (bool, float, numeric string) | `422 INVALID_CREDIT_SCORE` (`StrictInt`) |
| Credit gap | Customer not found | `404 CUSTOMER_NOT_FOUND` |
| Credit gap | Invalid `impact` value | `422 INVALID_IMPACT` |
| Credit gap | Zero or negative `estimated_score_gain` | `422 INVALID_SCORE_GAIN` |
| Resolve gap | Gap not found | `404 CREDIT_GAP_NOT_FOUND` |
| Resolve gap | Already resolved | `422 GAP_ALREADY_RESOLVED` |
| Credit profile | No score yet | `cibil_score` / `potential_score` are `null` |
| Credit profile | No gaps | Empty `gaps` array, counts are `0` |
| Credit profile | All gaps resolved | `potential_score == cibil_score` |
| Offers | Customer not found | `404 CUSTOMER_NOT_FOUND` |
| Offers | Invalid amount | `422 INVALID_AMOUNT` |
| Offers | Invalid interest rate | `422 INVALID_INTEREST_RATE` |
| Offers | Invalid tenure | `422 INVALID_TENURE` |
| Offers | `min_score_required` out of range | `422 INVALID_MIN_SCORE` |
| Offer listing | Exact boundary score (`customer == min_score_required`) | Unlocked |
| Offer status | Locked offer → active | `422 OFFER_LOCKED` |
| Offer status | Invalid status value (not pending/active/disbursed) | `422 INVALID_STATUS_VALUE` |
| Offer status | Invalid transitions (`pending→disbursed`, any backward move, same-state) | `422 INVALID_STATUS_TRANSITION` |
| Offer status | Offer not found | `404 OFFER_NOT_FOUND` |
| EMI | Offer not found | `404 OFFER_NOT_FOUND` |
| EMI | Zero-rate defensive guard | Falls back to simple division (unreachable via API today, but safe if validation is ever relaxed) |

Every validation failure gets its own specific SNAKE_CASE code rather than
one generic `VALIDATION_ERROR` — this is enforced by a single mapping in
`app/main.py` (`FIELD_ERROR_CODES`) plus a `"CODE::message"` convention in
custom Pydantic validators, so the codes stay centrally defined instead of
being duplicated across every schema file.

---

## 9. Bonus Features Implemented

- ✅ `GET /customers/{id}/improvement-summary`
- ✅ Request-level logging middleware, in the exact requested format:
  ```
  [2026-06-22 06:13:59] POST /customers 201 25ms
  ```

---

## 10. requirements.txt

See `requirements.txt` for exact pinned versions (FastAPI, SQLAlchemy
2.x, Pydantic v2, Uvicorn).
