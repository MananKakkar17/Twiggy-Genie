BASE_PROFILE = {"diet": "veg", "allergens": ["peanut"], "city": "Bengaluru", "budget": 400}


def signup_payload(email: str = "asha@example.com", **profile_overrides) -> dict:
    return {
        "email": email,
        "password": "correct-horse-1",
        "name": "Asha",
        "profile": {**BASE_PROFILE, **profile_overrides},
    }


def signup(client, email: str = "asha@example.com", **profile_overrides) -> dict:
    response = client.post("/api/auth/signup", json=signup_payload(email, **profile_overrides))
    assert response.status_code == 201, response.text
    return response.json()


def bearer(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}
