def test_health(client):
    assert client.get("/api/v1/health").json() == {"status": "ok"}
    assert client.get("/api/v1/health/ready").status_code == 200


def test_signup_flow(h):
    headers, _ = h.signup()
    me = h.client.get("/api/v1/users/me", headers=headers)
    assert me.status_code == 200 and me.json()["email"] == "user@example.com"
    assert "password_hash" not in me.text
    assert h.wallet(headers)["currency"] == "AOA"
