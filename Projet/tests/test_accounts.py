from datetime import timedelta

import pytest
from fastapi.testclient import TestClient

from subtitler.api import create_app
from subtitler.users import LoginThrottle
from tests.conftest import ADMIN, PASSWORD, login, login_admin

NEW_PASSWORD = "new-password"


@pytest.fixture
def anonymous(settings, transcriber):
    with TestClient(create_app(settings, transcriber_factory=lambda name: transcriber)) as client:
        yield client


def try_login(client, username: str, password: str):
    return client.post("/api/auth/login", json={"username": username, "password": password})


def register(client, username: str = "alice") -> None:
    # Sans passer par login(), dont la première tentative compte comme un échec.
    client.post("/api/auth/register", json={"username": username, "password": PASSWORD}).raise_for_status()


def account_id(client, username: str) -> str:
    accounts = client.get("/api/admin/users").json()
    return next(account["id"] for account in accounts if account["username"] == username)


# --- Changement du mot de passe par l'utilisateur ---

def test_change_password(anonymous, settings, transcriber):
    token = login(anonymous)["token"]
    with TestClient(create_app(settings, transcriber_factory=lambda name: transcriber)) as other:
        other_token = login(other)["token"]  # session ouverte ailleurs

    wrong = anonymous.post("/api/auth/password", json={"current_password": "nope-nope", "new_password": NEW_PASSWORD})
    assert wrong.status_code == 400 and "incorrect" in wrong.json()["detail"]
    short = anonymous.post("/api/auth/password", json={"current_password": PASSWORD, "new_password": "short"})
    assert short.status_code == 400 and "trop court" in short.json()["detail"]

    changed = anonymous.post("/api/auth/password", json={"current_password": PASSWORD, "new_password": NEW_PASSWORD})
    assert changed.status_code == 204
    # La session en cours reste ouverte, les autres sont fermées.
    assert anonymous.get("/api/auth/me").status_code == 200
    anonymous.cookies.clear()
    assert anonymous.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"}).status_code == 200
    assert anonymous.get("/api/auth/me", headers={"Authorization": f"Bearer {other_token}"}).status_code == 401

    assert try_login(anonymous, "alice", PASSWORD).status_code == 401
    assert try_login(anonymous, "alice", NEW_PASSWORD).status_code == 200


# --- Gestion des comptes par l'administrateur ---

def test_account_management_is_admin_only(client):
    assert client.get("/api/admin/users").status_code == 403
    assert client.post("/api/admin/users", json={"username": "bob", "password": PASSWORD}).status_code == 403
    assert client.patch("/api/admin/users/x", json={"is_admin": True}).status_code == 403
    assert client.post("/api/admin/users/x/password", json={"password": PASSWORD}).status_code == 403


def test_admin_lists_and_creates_accounts(anonymous):
    login(anonymous, "alice")
    login_admin(anonymous)
    created = anonymous.post("/api/admin/users", json={"username": "bob", "password": PASSWORD, "is_admin": True})
    assert created.status_code == 201 and created.json()["is_admin"] is True
    duplicate = anonymous.post("/api/admin/users", json={"username": "BOB", "password": PASSWORD})
    assert duplicate.status_code == 400

    accounts = anonymous.get("/api/admin/users").json()
    assert [(a["username"], a["is_admin"], a["is_active"]) for a in accounts] == [
        (ADMIN[0], True, True), ("alice", False, True), ("bob", True, True),
    ]
    assert try_login(anonymous, "bob", PASSWORD).status_code == 200


def test_admin_resets_password(anonymous, settings, transcriber):
    with TestClient(create_app(settings, transcriber_factory=lambda name: transcriber)) as alice:
        token = login(alice)["token"]
    login_admin(anonymous)
    alice_id = account_id(anonymous, "alice")

    assert anonymous.post(f"/api/admin/users/{alice_id}/password", json={"password": "short"}).status_code == 400
    assert anonymous.post("/api/admin/users/unknown/password", json={"password": NEW_PASSWORD}).status_code == 404
    assert anonymous.post(f"/api/admin/users/{alice_id}/password", json={"password": NEW_PASSWORD}).status_code == 204

    # Toutes les sessions d'alice sont fermées : elle doit se reconnecter.
    assert anonymous.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"}).status_code == 401
    assert try_login(anonymous, "alice", NEW_PASSWORD).status_code == 200


def test_disable_and_enable_account(anonymous, settings, transcriber):
    with TestClient(create_app(settings, transcriber_factory=lambda name: transcriber)) as alice:
        token = login(alice)["token"]
    login_admin(anonymous)
    alice_id = account_id(anonymous, "alice")

    disabled = anonymous.patch(f"/api/admin/users/{alice_id}", json={"is_active": False})
    assert disabled.json()["is_active"] is False
    assert anonymous.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"}).status_code == 401
    refused = try_login(anonymous, "alice", PASSWORD)
    assert refused.status_code == 403 and "désactivé" in refused.json()["detail"]
    # Le mauvais mot de passe ne révèle pas que le compte est désactivé.
    assert try_login(anonymous, "alice", "nope-nope").status_code == 401

    login_admin(anonymous)
    anonymous.patch(f"/api/admin/users/{alice_id}", json={"is_active": True})
    assert try_login(anonymous, "alice", PASSWORD).status_code == 200


def test_grant_and_revoke_admin(anonymous):
    login(anonymous, "alice")
    login_admin(anonymous)
    alice_id = account_id(anonymous, "alice")

    assert anonymous.patch(f"/api/admin/users/{alice_id}", json={"is_admin": True}).json()["is_admin"] is True
    login(anonymous, "alice")
    assert anonymous.get("/api/stats").status_code == 200

    login_admin(anonymous)
    anonymous.patch(f"/api/admin/users/{alice_id}", json={"is_admin": False})
    login(anonymous, "alice")
    assert anonymous.get("/api/stats").status_code == 403


def test_admin_cannot_lock_themselves_out(anonymous):
    admin_id = login_admin(anonymous)["user"]["id"]
    for update in ({"is_admin": False}, {"is_active": False}):
        response = anonymous.patch(f"/api/admin/users/{admin_id}", json=update)
        assert response.status_code == 400, update
    assert anonymous.get("/api/stats").status_code == 200
    assert anonymous.patch("/api/admin/users/unknown", json={"is_admin": True}).status_code == 404


def test_configured_admin_is_restored_at_startup(settings, transcriber):
    with TestClient(create_app(settings, transcriber_factory=lambda name: transcriber)) as client:
        login_admin(client)
        client.post("/api/admin/users", json={"username": "bob", "password": PASSWORD, "is_admin": True})
        login(client, "bob")
        client.patch(f"/api/admin/users/{account_id(client, ADMIN[0])}", json={"is_active": False, "is_admin": False})
        assert try_login(client, *ADMIN).status_code == 403

    # Au redémarrage, le compte de SUBTITLER_ADMIN_USERNAME est réactivé.
    with TestClient(create_app(settings, transcriber_factory=lambda name: transcriber)) as client:
        assert login_admin(client)["user"]["is_admin"] is True


# --- Limitation des tentatives de connexion ---

def test_login_is_throttled_after_failures(anonymous, settings):
    register(anonymous)
    for _ in range(settings.login_max_attempts):
        assert try_login(anonymous, "alice", "nope-nope").status_code == 401

    blocked = try_login(anonymous, "alice", PASSWORD)  # même le bon mot de passe
    assert blocked.status_code == 429
    assert "Trop de tentatives" in blocked.json()["detail"]
    assert int(blocked.headers["Retry-After"]) > 0
    # Les autres comptes ne sont pas touchés.
    assert try_login(anonymous, *ADMIN).status_code == 200


def test_successful_login_resets_failures(anonymous, settings):
    register(anonymous)
    for _ in range(settings.login_max_attempts - 1):
        try_login(anonymous, "alice", "nope-nope")
    assert try_login(anonymous, "alice", PASSWORD).status_code == 200
    assert try_login(anonymous, "alice", "nope-nope").status_code == 401  # compteur reparti de zéro


def test_throttle_window_expires():
    throttle = LoginThrottle(max_failures=2, window=timedelta(seconds=-1))
    for _ in range(3):
        throttle.failed("1.2.3.4", "alice")
    assert throttle.retry_after("1.2.3.4", "alice") == 0  # échecs trop anciens, oubliés

    throttle = LoginThrottle(max_failures=2, window=timedelta(minutes=15))
    throttle.failed("1.2.3.4", "alice")
    throttle.failed("1.2.3.4", "ALICE ")
    assert 0 < throttle.retry_after("1.2.3.4", "alice") <= 15 * 60
    assert throttle.retry_after("5.6.7.8", "alice") == 0  # autre adresse
