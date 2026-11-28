import importlib
import sys
import types

import pytest


@pytest.fixture()
def make_client(monkeypatch, tmp_path):
    site = tmp_path / "site"
    (site / "demo").mkdir(parents=True)
    (site / "index.html").write_text("<h1>home</h1>")
    (site / "demo" / "x.jpg").write_bytes(b"jpg")

    def build(**env):
        for k in ("SUPABASE_URL", "SUPABASE_ANON_KEY", "REQUIRE_AUTH", "SERVE_FRONTEND", "ALLOW_DEMO_PHOTOS"):
            monkeypatch.delenv(k, raising=False)
        for k, v in env.items():
            monkeypatch.setenv(k, v)
        fake = types.ModuleType("inference")
        fake.REFERABLE_THRESHOLD = 0.1
        fake.Screener = type("Screener", (), {})
        monkeypatch.setitem(sys.modules, "inference", fake)
        sys.modules.pop("main", None)
        main = importlib.import_module("main")
        from fastapi.testclient import TestClient

        return TestClient(main.app)

    return build, str(site)


def test_site_is_served_next_to_the_api_and_demo_photos_are_hidden(make_client):
    build, site = make_client
    with build(SERVE_FRONTEND=site) as c:
        assert c.get("/").text == "<h1>home</h1>"
        assert c.get("/health").json()["status"] == "ok"
        assert c.get("/demo/x.jpg").status_code == 404


def test_demo_photos_can_be_enabled(make_client):
    build, site = make_client
    with build(SERVE_FRONTEND=site, ALLOW_DEMO_PHOTOS="1") as c:
        assert c.get("/demo/x.jpg").status_code == 200


def test_nothing_is_served_unless_asked(make_client):
    build, _ = make_client
    with build() as c:
        assert c.get("/").status_code == 404
