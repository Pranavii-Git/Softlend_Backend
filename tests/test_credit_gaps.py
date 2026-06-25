from tests.conftest import create_customer


def _make_gap(client, customer_id=1, impact="high", gain=35, factor="Credit utilisation"):
    return client.post(
        f"/customers/{customer_id}/credit-gaps",
        json={
            "factor": factor,
            "current_value": "87%",
            "ideal_value": "below 30%",
            "impact": impact,
            "estimated_score_gain": gain,
            "action_description": "Pay down your credit card.",
        },
    )


def test_create_credit_gap_success(client):
    create_customer(client)
    resp = _make_gap(client)
    assert resp.status_code == 201
    body = resp.json()
    assert body["factor"] == "Credit utilisation"
    assert body["status"] == "open"


def test_create_credit_gap_customer_not_found(client):
    resp = _make_gap(client, customer_id=999)
    assert resp.status_code == 404
    assert resp.json()["code"] == "CUSTOMER_NOT_FOUND"


def test_create_credit_gap_invalid_impact_rejected(client):
    create_customer(client)
    resp = _make_gap(client, impact="critical")
    assert resp.status_code == 422
    assert resp.json()["code"] == "INVALID_IMPACT"


def test_create_credit_gap_negative_score_gain_rejected(client):
    create_customer(client)
    resp = _make_gap(client, gain=-5)
    assert resp.status_code == 422
    assert resp.json()["code"] == "INVALID_SCORE_GAIN"


def test_create_credit_gap_zero_score_gain_rejected(client):
    create_customer(client)
    resp = _make_gap(client, gain=0)
    assert resp.status_code == 422
    assert resp.json()["code"] == "INVALID_SCORE_GAIN"


def test_resolve_credit_gap_success(client):
    create_customer(client)
    _make_gap(client)
    resp = client.patch("/credit-gaps/1/resolve")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "resolved"
    assert body["resolved_at"] is not None


def test_resolve_credit_gap_not_found(client):
    resp = client.patch("/credit-gaps/999/resolve")
    assert resp.status_code == 404
    assert resp.json()["code"] == "CREDIT_GAP_NOT_FOUND"


def test_resolve_credit_gap_already_resolved_rejected(client):
    create_customer(client)
    _make_gap(client)
    client.patch("/credit-gaps/1/resolve")
    resp = client.patch("/credit-gaps/1/resolve")
    assert resp.status_code == 422
    assert resp.json()["code"] == "GAP_ALREADY_RESOLVED"


def test_potential_score_sums_only_open_gaps(client):
    create_customer(client)
    client.post("/customers/1/credit-score", json={"cibil_score": 620})
    _make_gap(client, gain=35, factor="Gap A")  # open
    _make_gap(client, gain=10, factor="Gap B")  # open
    _make_gap(client, gain=100, factor="Gap C")  # will be resolved, excluded
    client.patch("/credit-gaps/3/resolve")

    resp = client.get("/customers/1/credit-profile")
    body = resp.json()
    assert body["potential_score"] == 620 + 35 + 10  # Gap C excluded
    assert body["open_gaps"] == 2
    assert body["resolved_gaps"] == 1


def test_potential_score_capped_at_900(client):
    create_customer(client)
    client.post("/customers/1/credit-score", json={"cibil_score": 880})
    _make_gap(client, gain=50)  # 880 + 50 = 930 -> should cap at 900

    resp = client.get("/customers/1/credit-profile")
    assert resp.json()["potential_score"] == 900


def test_potential_score_none_when_no_score_set(client):
    create_customer(client)
    _make_gap(client, gain=20)

    resp = client.get("/customers/1/credit-profile")
    assert resp.json()["potential_score"] is None


def test_improvement_summary(client):
    create_customer(client)
    client.post("/customers/1/credit-score", json={"cibil_score": 650})
    _make_gap(client, gain=30, factor="A")
    _make_gap(client, gain=20, factor="B")
    client.patch("/credit-gaps/1/resolve")  # resolve the 30-point gap

    resp = client.get("/customers/1/improvement-summary")
    assert resp.status_code == 200
    body = resp.json()
    assert body["resolved_gaps_count"] == 1
    assert body["total_score_points_recovered"] == 30
    assert body["remaining_potential_score_gain"] == 20
    assert body["current_score"] == 650
    assert body["potential_score"] == 670
