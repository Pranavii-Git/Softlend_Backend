from tests.conftest import create_customer


def test_create_customer_success(client):
    resp = create_customer(client)
    assert resp.status_code == 201
    body = resp.json()
    assert body["name"] == "Ravi Kumar"
    assert body["mobile"] == "9876543210"
    assert "id" in body


def test_create_customer_trims_whitespace_in_name(client):
    resp = client.post(
        "/customers",
        json={"name": "  Ravi Kumar  ", "mobile": "9876543210", "pan": "ABCDE1234F"},
    )
    assert resp.status_code == 201
    assert resp.json()["name"] == "Ravi Kumar"


def test_create_customer_empty_name_rejected(client):
    resp = client.post(
        "/customers", json={"name": "   ", "mobile": "9876543210", "pan": "ABCDE1234F"}
    )
    assert resp.status_code == 422
    assert resp.json()["code"] == "INVALID_NAME"


def test_create_customer_invalid_mobile_rejected(client):
    for bad_mobile in ["12345", "98765432101", "98765abcde"]:
        resp = client.post(
            "/customers",
            json={"name": "X", "mobile": bad_mobile, "pan": "ABCDE1234F"},
        )
        assert resp.status_code == 422, f"mobile {bad_mobile!r} should be rejected"
        assert resp.json()["code"] == "INVALID_MOBILE"


def test_create_customer_mobile_surrounding_whitespace_is_trimmed(client):
    """A mobile number with accidental leading/trailing whitespace (e.g.
    from copy-paste) is trimmed before validation, consistent with how
    `name` is trimmed -- the digits themselves are what's validated."""
    resp = client.post(
        "/customers",
        json={"name": "X", "mobile": " 9876543210 ", "pan": "ABCDE1234F"},
    )
    assert resp.status_code == 201
    assert resp.json()["mobile"] == "9876543210"


def test_create_customer_invalid_pan_rejected(client):
    for bad_pan in ["abcde1234f", "ABCD1234F", "ABCDE12345", "ABCDE1234", ""]:
        resp = client.post(
            "/customers",
            json={"name": "X", "mobile": "9876543299", "pan": bad_pan},
        )
        assert resp.status_code == 422, f"pan {bad_pan!r} should be rejected"
        assert resp.json()["code"] == "INVALID_PAN"


def test_create_customer_duplicate_mobile_returns_409(client):
    create_customer(client, mobile="9876543210")
    resp = create_customer(client, mobile="9876543210", pan="FGHIJ5678K", name="Someone Else")
    assert resp.status_code == 409
    assert resp.json()["code"] == "DUPLICATE_MOBILE"


def test_update_credit_score_success(client):
    create_customer(client)
    resp = client.post("/customers/1/credit-score", json={"cibil_score": 700})
    assert resp.status_code == 200
    body = resp.json()
    assert body["customer_id"] == 1
    assert body["cibil_score"] == 700
    assert body["score_fetched_at"] is not None


def test_update_credit_score_customer_not_found(client):
    resp = client.post("/customers/999/credit-score", json={"cibil_score": 700})
    assert resp.status_code == 404
    assert resp.json()["code"] == "CUSTOMER_NOT_FOUND"


def test_update_credit_score_out_of_range_rejected(client):
    create_customer(client)
    for bad_score in [299, 901, -100, 0]:
        resp = client.post("/customers/1/credit-score", json={"cibil_score": bad_score})
        assert resp.status_code == 422, f"score {bad_score} should be rejected"
        assert resp.json()["code"] == "INVALID_CREDIT_SCORE"


def test_update_credit_score_boundary_values_accepted(client):
    create_customer(client)
    for boundary_score in [300, 900]:
        resp = client.post("/customers/1/credit-score", json={"cibil_score": boundary_score})
        assert resp.status_code == 200, f"score {boundary_score} should be accepted"


def test_update_credit_score_rejects_non_integer_types(client):
    create_customer(client)
    for bad_value in [680.5, "680", True, None]:
        resp = client.post("/customers/1/credit-score", json={"cibil_score": bad_value})
        assert resp.status_code == 422, f"{bad_value!r} should be rejected as invalid type"


def test_credit_profile_with_no_score_yet(client):
    create_customer(client)
    resp = client.get("/customers/1/credit-profile")
    assert resp.status_code == 200
    body = resp.json()
    assert body["cibil_score"] is None
    assert body["potential_score"] is None
    assert body["open_gaps"] == 0
    assert body["resolved_gaps"] == 0


def test_credit_profile_customer_not_found(client):
    resp = client.get("/customers/999/credit-profile")
    assert resp.status_code == 404
    assert resp.json()["code"] == "CUSTOMER_NOT_FOUND"
