"""The installed UI must supply every entry asset, not silently accept a 404."""

import re

from fastapi.testclient import TestClient

from docscope.api.app import create_app


def test_offline_assets_and_document_route(tmp_path):
    app = create_app(tmp_path / "profile")
    with TestClient(app, base_url="http://127.0.0.1") as client:
        for path in ["/", "/documents/example"]:
            response = client.get(path)
            assert response.status_code == 200
            assert "<title>DocScope</title>" in response.text
            assert "Content-Security-Policy" in response.headers
        html = client.get("/").text
        for asset in re.findall(r'(?:src|href)="(/static/[^"]+)"', html):
            assert client.get(asset).status_code == 200, asset
        assert client.get("/static/vendor/pdf.worker.min.mjs").status_code == 200
        assert "fonts.googleapis.com" not in html
        assert 'id="folder-source"' in html
        assert 'id="markdown-editor"' in html
        assert 'id="document-content"' in html
        assert client.get("/api/v1/documents").status_code == 401


def test_missing_asset_is_reported(tmp_path):
    app = create_app(tmp_path / "profile")
    with TestClient(app, base_url="http://127.0.0.1") as client:
        assert client.get("/static/not-present.js").status_code == 404
