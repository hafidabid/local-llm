"""SPA static-serving tests. These only assert real behavior when the UI has
been built (ui/dist present); otherwise they assert the placeholder + API-404
fallback so the suite passes with or without a frontend build."""
from app.main import UI_DIST


def test_root_serves_something(client):
    r = client.get("/")
    assert r.status_code == 200
    assert "text/html" in r.headers["content-type"]


def test_unknown_api_path_404_not_index(client):
    r = client.get("/api/definitely-not-a-route")
    assert r.status_code == 404


def test_spa_fallback_for_client_route(client):
    r = client.get("/some/client/side/route")
    if UI_DIST.is_dir():
        # SPA fallback -> index.html
        assert r.status_code == 200 and "text/html" in r.headers["content-type"]
    else:
        assert r.status_code == 200  # placeholder


def test_static_asset_served_when_built(client):
    if not UI_DIST.is_dir():
        return
    # favicon.svg is emitted at the dist root by the build
    fav = UI_DIST / "favicon.svg"
    if fav.is_file():
        r = client.get("/favicon.svg")
        assert r.status_code == 200
