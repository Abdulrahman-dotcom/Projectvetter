from fastapi.testclient import TestClient

from tests.conftest import make_auth_headers


def test_username_availability_and_validation(api: TestClient) -> None:
    headers_a = make_auth_headers("user-u1", "ada@unilag.edu.ng")
    headers_b = make_auth_headers("user-u2", "bode@unilag.edu.ng")

    # Initial profile auto-generates a valid username from email local part ("ada")
    p1 = api.get("/api/v1/me", headers=headers_a)
    assert p1.status_code == 200
    assert p1.json()["username"] == "ada"

    # Taken username returns available=False, valid=True
    taken = api.get("/api/v1/auth/username-available", params={"username": "ada"})
    assert taken.status_code == 200
    assert taken.json() == {"available": False, "valid": True}

    # Case-insensitive check also reports taken
    taken_upper = api.get("/api/v1/auth/username-available", params={"username": "ADA"})
    assert taken_upper.status_code == 200
    assert taken_upper.json() == {"available": False, "valid": True}

    # Unused valid username returns available=True, valid=True
    free = api.get("/api/v1/auth/username-available", params={"username": "ada_unilag"})
    assert free.status_code == 200
    assert free.json() == {"available": True, "valid": True}

    # Invalid usernames (too short, disallowed chars, email-like) return valid=False
    for bad in ["ab", "ada-unilag", "ada.unilag", "ada@unilag.edu.ng", "a" * 21]:
        res = api.get("/api/v1/auth/username-available", params={"username": bad})
        assert res.status_code == 200
        assert res.json() == {"available": False, "valid": False}

    # User A can update their username (trimmed & lowercased)
    upd = api.patch("/api/v1/me", headers=headers_a, json={"username": "  Ada_Unilag  "})
    assert upd.status_code == 200
    assert upd.json()["username"] == "ada_unilag"

    # User B cannot claim User A's username (case-insensitive)
    dup = api.patch("/api/v1/me", headers=headers_b, json={"username": "ada_unilag"})
    assert dup.status_code == 409
    assert "taken" in dup.json()["detail"].lower()

    # Invalid username on PATCH returns 422
    bad_upd = api.patch("/api/v1/me", headers=headers_b, json={"username": "bad@email.com"})
    assert bad_upd.status_code == 422


def test_signin_unknown_or_invalid_username_returns_generic_401(api: TestClient) -> None:
    for identifier in ["nonexistent_user", "bad-user!", "a"]:
        res = api.post(
            "/api/v1/auth/signin",
            json={"identifier": identifier, "password": "Password123!"},
        )
        assert res.status_code == 401
        assert res.json()["detail"] == "Invalid username or password."
