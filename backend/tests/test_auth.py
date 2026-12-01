from app.auth.passwords import hash_secret
from app.extensions import db
from tests.conftest import PASSWORD, login, make_person


def test_rejects_personal_and_unknown_domains(client, world):
    for email, code in (("alguien@gmail.com", "personal_email"), ("x@hotmail.com", "personal_email"),
                        ("x@otra-universidad.edu.co", "unknown_domain"), ("no-es-correo", "invalid_email")):
        response = client.post("/api/v1/auth/identify", json={"email": email})
        assert response.status_code == 422
        assert response.get_json()["error"]["code"] == code


def test_identify_does_not_reveal_unknown_institutional_addresses(client, world):
    assert client.post("/api/v1/auth/identify", json={"email": "nadie99@up.edu.co"}).get_json() == {"next": "password"}
    assert client.post("/api/v1/auth/identify", json={"email": "rector@up.edu.co"}).get_json() == {"next": "password"}


def test_first_sign_in_activates_with_code_and_chosen_password(app, client, world):
    make_person(world.university, "Nuevo", "Usuario", None, "nusuario1@up.edu.co", status="pending",
                code_hash=hash_secret("ABCD-EFGH"))
    db.session.commit()

    step = client.post("/api/v1/auth/identify", json={"email": "nusuario1@up.edu.co"}).get_json()
    assert step == {"next": "activate", "activationCodeRequired": True}

    wrong = client.post("/api/v1/auth/activate", json={"email": "nusuario1@up.edu.co", "activationCode": "ZZZZ-ZZZZ", "password": PASSWORD})
    assert wrong.status_code == 400

    weak = client.post("/api/v1/auth/activate", json={"email": "nusuario1@up.edu.co", "activationCode": "abcdefgh", "password": "corta"})
    assert weak.status_code == 422
    assert weak.get_json()["error"]["code"] == "weak_password"

    ok = client.post("/api/v1/auth/activate", json={"email": "nusuario1@up.edu.co", "activationCode": "abcd efgh", "password": PASSWORD})
    assert ok.status_code == 200
    assert ok.get_json()["user"]["email"] == "nusuario1@up.edu.co"
    assert client.get("/api/v1/auth/me").status_code == 200

    # Activation cannot be repeated once the account is active (fresh browser, no session).
    again = app.test_client().post("/api/v1/auth/activate", json={"email": "nusuario1@up.edu.co", "activationCode": "ABCD-EFGH", "password": PASSWORD})
    assert again.status_code == 400


def test_login_errors_are_generic_and_lock_after_repeated_failures(client, world):
    for _ in range(5):
        response = client.post("/api/v1/auth/login", json={"email": "rector@up.edu.co", "password": "incorrecta-123"})
        assert response.status_code == 401
        assert response.get_json()["error"]["message"] == "Correo o contraseña incorrectos."
    locked = client.post("/api/v1/auth/login", json={"email": "rector@up.edu.co", "password": PASSWORD})
    assert locked.status_code == 429


def test_mutations_require_csrf_token_and_logout_ends_session(client, world):
    csrf = login(client, "rector@up.edu.co")
    assert client.post("/api/v1/auth/logout").status_code == 403
    assert client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": csrf}).status_code == 200
    assert client.get("/api/v1/auth/me").status_code == 401


def test_me_reports_roles_and_permissions(client, world):
    login(client, "rector@up.edu.co")
    me = client.get("/api/v1/auth/me").get_json()
    assert me["primaryRole"] == "rector"
    assert "finance.read" in me["permissions"]
    assert me["university"]["domain"] == "up.edu.co"


def test_dev_switch_is_blocked_outside_debug_and_bypasses_password_in_debug(app, client, world):
    # Off (as in testing/production): the endpoints don't exist.
    assert client.get("/api/v1/auth/dev-accounts").status_code == 404
    assert client.post("/api/v1/auth/dev-switch", json={"email": "rector@up.edu.co"}).status_code == 404

    app.config["DEBUG"] = True
    try:
        accounts = client.get("/api/v1/auth/dev-accounts").get_json()
        assert {"rector", "profesor", "decano", "estudiante"} <= {a["role"] for a in accounts}

        switched = client.post("/api/v1/auth/dev-switch", json={"email": "rector@up.edu.co"})
        assert switched.status_code == 200
        assert switched.get_json()["primaryRole"] == "rector"
        assert client.get("/api/v1/auth/me").get_json()["user"]["email"] == "rector@up.edu.co"

        csrf = client.get_cookie("unihub_csrf", path="/").value
        missing = client.post("/api/v1/auth/dev-switch", json={"email": "nadie@up.edu.co"}, headers={"X-CSRF-Token": csrf})
        assert missing.status_code == 404
    finally:
        app.config["DEBUG"] = False


def test_disabled_accounts_do_not_get_activation_codes(world):
    import pytest

    from app.core.errors import ApiError
    from app.services.auth_service import issue_activation_code

    world.rector.status = "disabled"
    with pytest.raises(ApiError):
        issue_activation_code(world.rector)
