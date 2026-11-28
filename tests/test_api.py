import importlib
import io
import sys
import types

import pytest
from PIL import Image


def png_bytes(size=(300, 300)):
    buf = io.BytesIO()
    Image.new("RGB", size, (200, 100, 50)).save(buf, format="PNG")
    return buf.getvalue()


RESULT = {
    "grade": 2, "grade_name": "Moderate", "probabilities": {"No DR": 0.1, "Mild": 0.1, "Moderate": 0.6, "Severe": 0.1, "Proliferative": 0.1},
    "referable_probability": 0.8, "referable": True, "threshold": 0.1, "uncertain": False, "reasons": [], "agreement": 0.95, "heatmap": "data:image/png;base64,AAAA",
}


@pytest.fixture()
def client(monkeypatch):
    """Load main.py with a fake model so the API can be tested without PyTorch."""
    for k in ("SUPABASE_URL", "SUPABASE_ANON_KEY", "REQUIRE_AUTH", "ALLOWED_ORIGINS"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("RATE_LIMIT", "3")
    fake = types.ModuleType("inference")
    fake.REFERABLE_THRESHOLD = 0.1
    fake.mode = {"error": None}

    class Screener:
        def predict(self, img):
            if fake.mode["error"]:
                raise ValueError(fake.mode["error"])
            return dict(RESULT)

    fake.Screener = Screener
    monkeypatch.setitem(sys.modules, "inference", fake)
    sys.modules.pop("main", None)
    main = importlib.import_module("main")
    from fastapi.testclient import TestClient

    with TestClient(main.app) as c:
        c.fake, c.main = fake, main
        yield c


def post(client, data=None, ctype="image/png", headers=None):
    return client.post("/predict", files={"file": ("a.png", data or png_bytes(), ctype)}, headers=headers or {})


def test_health(client):
    j = client.get("/health").json()
    assert j["models_loaded"] is True and j["login_required"] is False


def test_open_in_local_development(client):
    assert post(client).status_code == 200


def test_validation_errors(client):
    assert post(client, ctype="image/gif").status_code == 415
    assert post(client, data=b"not an image").status_code == 400
    assert post(client, data=b"x" * (10 * 1024 * 1024 + 5)).status_code == 413


def test_photo_rejections_use_codes(client):
    for code in ("not_fundus", "too_small"):
        client.fake.mode["error"] = code
        r = post(client)
        assert r.status_code == 422 and r.json()["detail"] == code


def test_login_required_when_supabase_is_configured(client, monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "https://x.supabase.co")
    monkeypatch.setenv("SUPABASE_ANON_KEY", "k")
    sec = client.main.security

    def fake_verify(token):
        if token != "good":
            raise sec.AuthError("bad")
        return "user-1"

    monkeypatch.setattr(sec, "verify_token", fake_verify)
    assert post(client).status_code == 401
    assert post(client, headers={"Authorization": "Bearer nope"}).status_code == 401
    assert post(client, headers={"Authorization": "Bearer good"}).status_code == 200


def test_rate_limit(client):
    codes = [post(client).status_code for _ in range(5)]
    assert codes[:3] == [200, 200, 200] and codes[3] == 429
    assert "retry-after" in post(client).headers


def test_cors_allows_authorization_header_only_for_listed_origins(client):
    ok = client.options("/predict", headers={"Origin": "http://127.0.0.1:5173", "Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "authorization"})
    assert ok.status_code == 200 and "authorization" in ok.headers["access-control-allow-headers"].lower()
    bad = client.options("/predict", headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "authorization"})
    assert "access-control-allow-origin" not in bad.headers


def test_require_auth_without_keys_refuses_to_start(monkeypatch):
    from security import check_config

    monkeypatch.setenv("REQUIRE_AUTH", "1")
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    with pytest.raises(RuntimeError):
        check_config()
