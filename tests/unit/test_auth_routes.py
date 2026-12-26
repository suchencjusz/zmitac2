import base64

from models.models import Player
from routes import auth_bp as auth_module
from werkzeug.security import generate_password_hash


def _add_player(app, nick="gracz", password="Password123!"):
    from extensions import db

    with app.app_context():
        if not Player.query.filter_by(nick=nick).first():
            db.session.add(Player(nick=nick, password=generate_password_hash(password)))
            db.session.commit()


def test_login_is_blocked_after_too_many_failures(app, test_client):
    _add_player(app)
    auth_module.failed_logins.clear()

    for _ in range(auth_module.MAX_FAILED_LOGINS):
        res = test_client.post("/auth/login", data={"nick": "gracz", "password": "zle"})
        assert res.status_code == 200

    res = test_client.post("/auth/login", data={"nick": "gracz", "password": "Password123!"})
    assert res.status_code == 429


def test_successful_login_resets_failures(app, test_client):
    _add_player(app)
    auth_module.failed_logins.clear()

    test_client.post("/auth/login", data={"nick": "gracz", "password": "zle"})
    res = test_client.post("/auth/login", data={"nick": "gracz", "password": "Password123!"})

    assert res.status_code == 302
    assert "gracz" not in auth_module.failed_logins


def test_webauthn_login_with_unknown_key_is_rejected(test_client):
    with test_client.session_transaction() as sess:
        sess["login_challenge"] = b"challenge"

    unknown_id = base64.urlsafe_b64encode(b"unknown").decode().rstrip("=")
    res = test_client.post("/webauthn/verify_webauthn", json={"id": unknown_id})

    assert res.status_code == 400
    assert res.get_json()["verified"] is False
