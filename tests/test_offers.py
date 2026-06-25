from tests.conftest import create_customer


def _make_offer(client, customer_id=1, min_score=650, amount=500000, rate=10.5, tenure=36, lender="HDFC Bank"):
    return client.post(
        f"/customers/{customer_id}/offers",
        json={
            "lender": lender,
            "amount": amount,
            "interest_rate": rate,
            "tenure_months": tenure,
            "min_score_required": min_score,
        },
    )


def test_create_offer_success(client):
    create_customer(client)
    resp = _make_offer(client)
    assert resp.status_code == 201
    body = resp.json()
    assert body["status"] == "pending"
    assert body["lender"] == "HDFC Bank"


def test_create_offer_customer_not_found(client):
    resp = _make_offer(client, customer_id=999)
    assert resp.status_code == 404
    assert resp.json()["code"] == "CUSTOMER_NOT_FOUND"


def test_create_offer_invalid_amount_rejected(client):
    create_customer(client)
    resp = _make_offer(client, amount=-100)
    assert resp.status_code == 422
    assert resp.json()["code"] == "INVALID_AMOUNT"


def test_create_offer_invalid_interest_rate_rejected(client):
    create_customer(client)
    resp = _make_offer(client, rate=0)
    assert resp.status_code == 422
    assert resp.json()["code"] == "INVALID_INTEREST_RATE"


def test_create_offer_invalid_tenure_rejected(client):
    create_customer(client)
    resp = _make_offer(client, tenure=0)
    assert resp.status_code == 422
    assert resp.json()["code"] == "INVALID_TENURE"


def test_create_offer_amount_rounding_to_zero_rejected(client):
    """amount=0.001 is technically > 0, but rounds to 0.00 at 2 decimal
    places -- must be rejected with a clear 422, not silently stored as
    zero or surfaced as a confusing DB-level error."""
    create_customer(client)
    resp = _make_offer(client, amount=0.001)
    assert resp.status_code == 422


def test_create_offer_amount_rounds_to_two_decimal_places(client):
    create_customer(client)
    resp = _make_offer(client, amount=100000.567, rate=10.567)
    assert resp.status_code == 201
    body = resp.json()
    assert body["amount"] == "100000.57"
    assert body["interest_rate"] == "10.57"


def test_offer_locked_when_score_below_requirement(client):
    create_customer(client)
    client.post("/customers/1/credit-score", json={"cibil_score": 600})
    resp = _make_offer(client, min_score=700)
    body = resp.json()
    assert body["locked"] is True
    assert body["score_gap"] == 100


def test_offer_unlocked_when_score_meets_requirement(client):
    create_customer(client)
    client.post("/customers/1/credit-score", json={"cibil_score": 750})
    resp = _make_offer(client, min_score=700)
    body = resp.json()
    assert body["locked"] is False
    assert body["score_gap"] == 0


def test_offer_exact_boundary_score_is_unlocked(client):
    """customer=620, required=620 -> must be unlocked (explicit spec edge case)."""
    create_customer(client)
    client.post("/customers/1/credit-score", json={"cibil_score": 620})
    resp = _make_offer(client, min_score=620)
    body = resp.json()
    assert body["locked"] is False
    assert body["score_gap"] == 0


def test_offer_locked_when_customer_has_no_score(client):
    create_customer(client)
    resp = _make_offer(client, min_score=650)
    body = resp.json()
    assert body["locked"] is True
    assert body["score_gap"] == 650


def test_list_offers_filter_locked_true(client):
    create_customer(client)
    client.post("/customers/1/credit-score", json={"cibil_score": 620})
    _make_offer(client, min_score=620, lender="Unlocked Bank")
    _make_offer(client, min_score=700, lender="Locked Bank")

    resp = client.get("/customers/1/offers?locked=true")
    offers = resp.json()
    assert len(offers) == 1
    assert offers[0]["lender"] == "Locked Bank"


def test_list_offers_filter_locked_false(client):
    create_customer(client)
    client.post("/customers/1/credit-score", json={"cibil_score": 620})
    _make_offer(client, min_score=620, lender="Unlocked Bank")
    _make_offer(client, min_score=700, lender="Locked Bank")

    resp = client.get("/customers/1/offers?locked=false")
    offers = resp.json()
    assert len(offers) == 1
    assert offers[0]["lender"] == "Unlocked Bank"


def test_offer_locked_status_updates_dynamically_as_score_changes(client):
    """Core product behavior: locked/score_gap are computed live from the
    customer's current score, never frozen at offer-creation time. As the
    customer's score improves, previously-locked offers unlock without
    needing to touch the offer record itself."""
    create_customer(client)
    client.post("/customers/1/credit-score", json={"cibil_score": 600})
    _make_offer(client, min_score=700)

    resp_before = client.get("/customers/1/offers").json()[0]
    assert resp_before["locked"] is True
    assert resp_before["score_gap"] == 100

    client.post("/customers/1/credit-score", json={"cibil_score": 750})

    resp_after = client.get("/customers/1/offers").json()[0]
    assert resp_after["locked"] is False
    assert resp_after["score_gap"] == 0


def test_list_offers_customer_not_found(client):
    resp = client.get("/customers/999/offers")
    assert resp.status_code == 404


def test_status_transition_pending_to_active_success(client):
    create_customer(client)
    client.post("/customers/1/credit-score", json={"cibil_score": 700})
    _make_offer(client, min_score=650)
    resp = client.patch("/offers/1/status", json={"status": "active"})
    assert resp.status_code == 200
    assert resp.json()["status"] == "active"


def test_status_transition_active_to_disbursed_success(client):
    create_customer(client)
    client.post("/customers/1/credit-score", json={"cibil_score": 700})
    _make_offer(client, min_score=650)
    client.patch("/offers/1/status", json={"status": "active"})
    resp = client.patch("/offers/1/status", json={"status": "disbursed"})
    assert resp.status_code == 200
    assert resp.json()["status"] == "disbursed"


def test_status_transition_pending_to_disbursed_rejected(client):
    create_customer(client)
    client.post("/customers/1/credit-score", json={"cibil_score": 700})
    _make_offer(client, min_score=650)
    resp = client.patch("/offers/1/status", json={"status": "disbursed"})
    assert resp.status_code == 422
    assert resp.json()["code"] == "INVALID_STATUS_TRANSITION"


def test_status_transition_active_to_pending_rejected(client):
    create_customer(client)
    client.post("/customers/1/credit-score", json={"cibil_score": 700})
    _make_offer(client, min_score=650)
    client.patch("/offers/1/status", json={"status": "active"})
    resp = client.patch("/offers/1/status", json={"status": "pending"})
    assert resp.status_code == 422


def test_status_transition_disbursed_to_active_rejected(client):
    create_customer(client)
    client.post("/customers/1/credit-score", json={"cibil_score": 700})
    _make_offer(client, min_score=650)
    client.patch("/offers/1/status", json={"status": "active"})
    client.patch("/offers/1/status", json={"status": "disbursed"})
    resp = client.patch("/offers/1/status", json={"status": "active"})
    assert resp.status_code == 422


def test_status_transition_disbursed_to_pending_rejected(client):
    create_customer(client)
    client.post("/customers/1/credit-score", json={"cibil_score": 700})
    _make_offer(client, min_score=650)
    client.patch("/offers/1/status", json={"status": "active"})
    client.patch("/offers/1/status", json={"status": "disbursed"})
    resp = client.patch("/offers/1/status", json={"status": "pending"})
    assert resp.status_code == 422


def test_locked_offer_cannot_be_activated(client):
    create_customer(client)
    client.post("/customers/1/credit-score", json={"cibil_score": 600})
    _make_offer(client, min_score=700)
    resp = client.patch("/offers/1/status", json={"status": "active"})
    assert resp.status_code == 422
    assert resp.json()["code"] == "OFFER_LOCKED"


def test_status_transition_response_includes_correct_lock_info(client):
    """Regression test: update_offer_status must enrich the response with
    accurate locked/score_gap info using a single customer fetch, not a
    stale value from before the transition."""
    create_customer(client)
    client.post("/customers/1/credit-score", json={"cibil_score": 700})
    _make_offer(client, min_score=650)
    resp = client.patch("/offers/1/status", json={"status": "active"})
    body = resp.json()
    assert body["locked"] is False
    assert body["score_gap"] == 0
    assert body["status"] == "active"


def test_status_update_offer_not_found(client):
    resp = client.patch("/offers/999/status", json={"status": "active"})
    assert resp.status_code == 404
    assert resp.json()["code"] == "OFFER_NOT_FOUND"


def test_status_update_invalid_status_value_rejected(client):
    create_customer(client)
    _make_offer(client)
    resp = client.patch("/offers/1/status", json={"status": "cancelled"})
    assert resp.status_code == 422
    assert resp.json()["code"] == "INVALID_STATUS_VALUE"


def test_emi_calculation_success(client):
    create_customer(client)
    _make_offer(client, amount=500000, rate=10.5, tenure=36)
    resp = client.get("/offers/1/emi")
    assert resp.status_code == 200
    body = resp.json()
    assert body["offer_id"] == 1
    # Standard amortization formula, verified independently:
    assert body["monthly_emi"] == 16251.22


def test_emi_calculation_offer_not_found(client):
    resp = client.get("/offers/999/emi")
    assert resp.status_code == 404
    assert resp.json()["code"] == "OFFER_NOT_FOUND"
