"""Authenticated public API integration tests using real isolated state."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from docscope.api.app import create_app


@pytest.fixture
def client(tmp_path):
    app = create_app(tmp_path / "profile")
    with TestClient(app, base_url="http://127.0.0.1") as c:
        r = c.post("/api/session", json={"token": app.state.session.bootstrap})
        c.headers["X-DocScope-CSRF"] = r.json()["csrf_token"]
        yield c


@pytest.mark.parametrize(
    "route",
    [
        "health",
        "health/live",
        "health/ready",
        "health/stats",
        "health/metrics",
        "categories",
        "categories/tree",
        "tags",
        "tags/popular",
        "tags/cloud",
        "capabilities",
    ],
)
def test_service_routes(client, route):
    result = client.get("/api/v1/" + route)
    assert result.status_code == 200, result.text


def upload(client, name="guide.md", text="# Guide\n\nSearchable quasar content."):
    result = client.post(
        "/api/v1/documents/upload", files={"file": (name, text.encode(), "text/markdown")}
    )
    assert result.status_code == 201, result.text
    return result.json()


def test_catalog_annotation_search_and_removal(client):
    doc = upload(client)
    result = client.patch(
        "/api/v1/documents/" + doc["id"],
        json={"category": "Guides", "tags": ["reviewed", "public"]},
    )
    assert result.status_code == 200, result.text
    assert set(client.get("/api/v1/documents/" + doc["id"]).json()["tags"]) == {
        "reviewed",
        "public",
    }
    for method in ["get", "post"]:
        result = (
            client.get("/api/v1/search", params={"q": "quasar"})
            if method == "get"
            else client.post("/api/v1/search", json={"query": "quasar"})
        )
        assert result.status_code == 200, result.text
        assert result.json()["results"][0]["document_id"] == doc["id"]
    assert client.get("/api/v1/documents", params={"category": "Guides"}).json()["total"] == 1
    assert client.get("/api/v1/search", params={"q": "tags:reviewed"}).json()["total"] == 1
    original = Path(doc["path"])
    assert client.delete("/api/v1/documents/" + doc["id"]).status_code == 204
    assert original.exists()
    assert client.get("/api/v1/documents/" + doc["id"]).status_code == 404
    assert client.get("/api/v1/search", params={"q": "quasar"}).json()["total"] == 0


def test_arbitrary_path_creation_and_old_overwrite_routes_are_closed(client):
    assert (
        client.post(
            "/api/v1/documents", json={"path": "/arbitrary/file", "content": "bad"}
        ).status_code
        == 405
    )
    doc = upload(client)
    assert client.put("/api/v1/documents/" + doc["id"], json={"content": "bad"}).status_code == 405
    assert client.get("/api/v1/filesystem/browse", params={"path": "/"}).status_code == 404
    assert client.post("/api/v1/scanner/scan", json={"paths": ["/"]}).status_code == 404


def test_validation_and_errors(client):
    assert client.get("/api/v1/nonexistent").status_code == 404
    assert client.post("/api/v1/scans", json={"invalid": "data"}).status_code == 422
    assert (
        client.post(
            "/api/v1/search", content="not json", headers={"Content-Type": "application/json"}
        ).status_code
        == 422
    )
    assert client.get("/api/v1/documents?page=0").status_code == 422
    assert (
        client.post(
            "/api/v1/documents/upload", files={"file": ("app.exe", b"\x00binary")}
        ).status_code
        == 415
    )


def test_source_browse_open_and_filename_search_do_not_require_scan(client, tmp_path):
    folder = tmp_path / "docs"
    folder.mkdir()
    (folder / "nested").mkdir()
    (folder / "nested" / "target.md").write_text("# Nested target\nneedle")
    select = client.post("/api/v1/source-selections", json={"path": str(folder)}).json()
    source = client.post("/api/v1/sources", json={"selection_id": select["selection_id"]}).json()
    result = client.get(f'/api/v1/sources/{source["id"]}/entries').json()
    assert result["items"][0]["name"] == "nested"
    assert client.get("/api/v1/jobs").json()["items"] == []
    result = client.get(f'/api/v1/sources/{source["id"]}/entries', params={"q": "target"}).json()
    assert result["items"][0]["path"] == "nested/target.md"
    result = client.post(f'/api/v1/sources/{source["id"]}/open', json={"path": "nested/target.md"})
    assert result.status_code == 200, result.text
    key = result.json()["document_id"]
    assert client.get(f"/api/v1/documents/{key}/preview").json()["content"].endswith("needle")
    assert (
        client.get("/api/v1/search", params={"q": "needle", "source_id": source["id"]}).json()[
            "total"
        ]
        == 1
    )
    assert (
        client.get("/api/v1/search", params={"q": "needle", "source_id": "different"}).json()[
            "total"
        ]
        == 0
    )
    assert (
        client.get(f'/api/v1/sources/{source["id"]}/entries', params={"path": "../"}).status_code
        == 403
    )


def test_websocket_boundary(client):
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect(
            "ws://127.0.0.1/api/v1/ws/connect", headers={"Origin": "http://evil.test"}
        ):
            pass
    with client.websocket_connect(
        "ws://127.0.0.1/api/v1/ws/connect", headers={"Origin": "http://127.0.0.1"}
    ) as socket:
        socket.send_json({"type": "ping"})
        assert socket.receive_json()["type"] == "pong"


def test_folder_sort_filter_and_search_sort(client, tmp_path):
    import os

    folder = tmp_path / "implementation-docs"
    folder.mkdir()
    (folder / "designs").mkdir()
    for name, stamp in [("z-plan.md", 100), ("a-tracker.md", 300), ("code.py", 200)]:
        path = folder / name
        path.write_text("# Shared title\nImplementation checkpoint.")
        os.utime(path, (stamp, stamp))
    runtime = client.app.state.runtime
    source = runtime.documents.add_source(str(folder))
    route = f'/api/v1/sources/{source["id"]}/entries'

    def names(**params):
        response = client.get(route, params=params)
        assert response.status_code == 200, response.text
        return [item["name"] for item in response.json()["items"]]

    assert names(sort_by="-modified_at") == ["designs", "a-tracker.md", "code.py", "z-plan.md"]
    assert names(sort_by="modified_at", limit=2) == ["designs", "z-plan.md"]
    assert names(sort_by="filename", format="markdown") == ["designs", "a-tracker.md", "z-plan.md"]
    assert names(sort_by="-filename", q=".md") == ["z-plan.md", "a-tracker.md"]
    for path in folder.iterdir():
        if path.is_file():
            runtime.documents.ingest(path, source)
    for sort, expected in [
        ("filename", ["a-tracker.md", "code.py", "z-plan.md"]),
        ("modified_at", ["z-plan.md", "code.py", "a-tracker.md"]),
    ]:
        response = client.get(
            "/api/v1/search", params={"q": "checkpoint", "source_id": source["id"], "sort_by": sort}
        )
        assert response.status_code == 200, response.text
        assert [Path(item["path"]).name for item in response.json()["results"]] == expected
        assert all(item["modified_at"] for item in response.json()["results"])
