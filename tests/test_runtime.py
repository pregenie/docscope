"""Real source-byte, lifecycle and local API boundary regressions."""

import codecs
import os
import time
from io import BytesIO
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from docscope.api.app import create_app
from docscope.runtime.files import DocumentError, revision
from docscope.runtime.management import backup, restore


@pytest.fixture
def client(tmp_path):
    app = create_app(tmp_path / "profile")
    with TestClient(app, base_url="http://127.0.0.1") as client:
        reply = client.post("/api/session", json={"token": app.state.session.bootstrap})
        assert reply.status_code == 200
        client.headers["X-DocScope-CSRF"] = reply.json()["csrf_token"]
        yield client


@pytest.fixture
def source(client, tmp_path):
    root = tmp_path / "originals"
    root.mkdir()
    selected = client.post("/api/v1/source-selections", json={"path": str(root)}).json()
    result = client.post("/api/v1/sources", json={"selection_id": selected["selection_id"]})
    assert result.status_code == 201
    return result.json()


def ingest(client, source, name="guide.md", data=b"# Guide\n\nOriginal text.\n"):
    path = Path(source["path"]) / name
    path.write_bytes(data)
    return client.app.state.runtime.documents.ingest(path, source), path


def test_session_host_origin_and_csrf_boundaries(tmp_path):
    app = create_app(tmp_path / "profile")
    with TestClient(app, base_url="http://127.0.0.1") as c:
        assert c.get("/").status_code == 200
        assert c.get("/api/v1/documents").status_code == 401
        assert c.get("/api/v1/jobs", headers={"Host": "attacker.example"}).status_code == 403
        assert c.post("/api/session", json={"token": "wrong"}).status_code == 401
        token = app.state.session.bootstrap
        assert (
            c.post(
                "/api/session", json={"token": token}, headers={"Origin": "http://evil.test"}
            ).status_code
            == 403
        )
        assert c.post("/api/session", json={"token": token}).status_code == 200
        assert c.post("/api/session", json={"token": token}).status_code == 401
        assert c.post("/api/v1/scans", json={"source_id": "x"}).status_code == 403
        assert c.get("/api/v1/documents", headers={"Origin": "http://evil.test"}).status_code == 403
        assert c.get("/api/v1/filesystem/browse").status_code == 404


def test_folder_confirmation_does_not_scan(client, source):
    assert client.get("/api/v1/jobs").json()["items"] == []
    assert client.get("/api/v1/documents").json()["total"] == 0
    assert client.post("/api/v1/sources", json={"selection_id": "forged"}).status_code == 403


@pytest.mark.parametrize(
    "data",
    [
        b"# Guide\r\nOld\r\n",
        codecs.BOM_UTF8 + b"# Guide\nOld\n",
        codecs.BOM_UTF16_LE + "# Guide\r\nOld\r\n".encode("utf-16-le"),
    ],
)
def test_save_preserves_bom_encoding_newlines(client, source, data):
    doc, path = ingest(client, source, data=data)
    src = client.get(f"/api/v1/documents/{doc.id}/source").json()
    updated = src["content"].replace("Old", "New")
    r = client.put(
        f"/api/v1/documents/{doc.id}/source",
        json={"content": updated, "editor_id": "one"},
        headers={"If-Match": f'"{doc.content_hash}"'},
    )
    assert r.status_code == 200, r.text
    assert path.read_bytes() == data.replace(
        "Old".encode(src["encoding"]), "New".encode(src["encoding"])
    )
    assert r.json()["revision"] == revision(path.read_bytes())
    result = client.app.state.runtime.search.search("New")
    assert any(hit.document_id == doc.id for hit in result.results)


def test_noop_save_keeps_exact_bytes_and_identity(client, source):
    data = b"# Guide\r\n\r\nMixed\n"
    doc, path = ingest(client, source, data=data)
    inode = path.stat().st_ino
    r = client.put(
        f"/api/v1/documents/{doc.id}/source",
        json={"content": data.decode().replace("\r\n", "\n"), "editor_id": "one"},
        headers={"If-Match": doc.content_hash},
    )
    assert r.status_code == 200
    assert path.read_bytes() == data and path.stat().st_ino == inode


def test_conflict_keeps_external_content_and_draft(client, source):
    doc, path = ingest(client, source)
    path.write_text("# External change\n")
    r = client.put(
        f"/api/v1/documents/{doc.id}/source",
        json={"content": "# My draft", "editor_id": "two"},
        headers={"If-Match": doc.content_hash},
    )
    assert r.status_code == 409
    assert path.read_text() == "# External change\n"
    drafts = client.get(f"/api/v1/documents/{doc.id}/drafts").json()["items"]
    assert drafts[0]["content"] == "# My draft"


def test_missing_precondition_never_writes(client, source):
    doc, path = ingest(client, source)
    before = path.read_bytes()
    assert (
        client.put(
            f"/api/v1/documents/{doc.id}/source", json={"content": "lost", "editor_id": "one"}
        ).status_code
        == 428
    )
    assert path.read_bytes() == before


def test_failed_replace_preserves_original_and_draft(client, source, monkeypatch):
    doc, path = ingest(client, source)
    before = path.read_bytes()
    replace = os.replace

    def fail(src, dst):
        if Path(dst) == path:
            raise OSError(28, "No space")
        return replace(src, dst)

    monkeypatch.setattr(os, "replace", fail)
    r = client.put(
        f"/api/v1/documents/{doc.id}/source",
        json={"content": "new", "editor_id": "one"},
        headers={"If-Match": doc.content_hash},
    )
    assert r.status_code == 507
    assert path.read_bytes() == before
    assert client.get(f"/api/v1/documents/{doc.id}/drafts").json()["items"]


def test_readonly_file_requires_save_as(client, source):
    doc, path = ingest(client, source)
    path.chmod(0o444)
    try:
        r = client.put(
            f"/api/v1/documents/{doc.id}/source",
            json={"content": "new", "editor_id": "one"},
            headers={"If-Match": doc.content_hash},
        )
        assert r.status_code == 403
        body = {
            "content": "# Copy",
            "editor_id": "one",
            "source_id": source["id"],
            "name": "copy.md",
        }
        r = client.post(f"/api/v1/documents/{doc.id}/save-as", json=body)
        assert r.status_code == 201, r.text
        assert client.post(f"/api/v1/documents/{doc.id}/save-as", json=body).status_code == 409
        assert (path.parent / "copy.md").read_text() == "# Copy"
    finally:
        path.chmod(0o644)


def test_grant_revocation_and_symlink_escape(client, source, tmp_path):
    doc, path = ingest(client, source)
    outside = tmp_path / "private.md"
    outside.write_text("private")
    (path.parent / "link.md").symlink_to(outside)
    r = client.get(f"/api/v1/documents/{doc.id}/resolve", params={"href": "link.md"})
    assert r.status_code == 403
    assert (
        client.get(
            f"/api/v1/documents/{doc.id}/resolve", params={"href": "../../private.md"}
        ).status_code
        == 403
    )
    path.unlink()
    path.symlink_to(outside)
    assert client.get(f"/api/v1/documents/{doc.id}/source").status_code == 403
    client.delete("/api/v1/sources/" + source["id"])
    assert client.get(f"/api/v1/documents/{doc.id}/original").status_code == 404
    assert outside.read_text() == "private"


def test_binary_import_download_is_byte_identical_and_readonly(client):
    buffer = BytesIO()
    Image.new("RGB", (40, 20), "blue").save(buffer, format="PNG")
    data = buffer.getvalue()
    r = client.post("/api/v1/documents/upload", files={"file": ("image.png", data, "image/png")})
    assert r.status_code == 201, r.text
    key = r.json()["id"]
    assert client.get(f"/api/v1/documents/{key}/original").content == data
    assert client.get(f"/api/v1/documents/{key}/source").status_code == 415
    r = client.get(f"/api/v1/documents/{key}/original", headers={"Range": "bytes=0-7"})
    assert r.status_code == 206 and r.content == data[:8]
    assert (
        client.get(
            f"/api/v1/documents/{key}/original", headers={"Range": "bytes=999999-"}
        ).status_code
        == 416
    )


def test_scan_tracks_errors_and_keeps_stable_ids(client, source):
    root = Path(source["path"])
    (root / "good.md").write_text("# Good")
    (root / "invalid.md").write_bytes(b"\xffbad")

    def scan():
        job = client.post("/api/v1/scans", json={"source_id": source["id"]}).json()
        for _ in range(200):
            value = client.get("/api/v1/jobs/" + job["id"]).json()
            if value["state"] not in {"queued", "processing"}:
                return value
            time.sleep(0.01)
        pytest.fail("scan did not finish")

    first = scan()
    assert first["state"] == "completed_with_errors"
    assert first["failed"] == 1 and first["indexed"] == 1
    key = client.get("/api/v1/documents").json()["items"][0]["id"]
    scan()
    assert client.get("/api/v1/documents").json()["items"][0]["id"] == key


def test_backup_restore_keeps_managed_originals_and_drafts(client, source, tmp_path):
    doc, path = ingest(client, source)
    runtime = client.app.state.runtime
    imported = runtime.documents.import_bytes("import.md", b"# Imported")
    runtime.documents.draft(doc.id, "one", "draft", doc.content_hash)
    artifact = backup(runtime)
    destination = (tmp_path / "restored").resolve()
    restore(Path(artifact["path"]), destination)
    from docscope.runtime.context import RuntimeContext

    restored = RuntimeContext(destination)
    try:
        assert restored.documents.read(imported.id)[2] == b"# Imported"
        assert restored.state.list("drafts")[0]["content"] == "draft"
        assert restored.documents.read(doc.id)[2] == path.read_bytes()
    finally:
        restored.close()
    with pytest.raises(DocumentError):
        restore(Path(artifact["path"]), destination)


def test_incremental_read_and_rename_preserve_identity(client, source, monkeypatch):
    from docscope.runtime import documents

    doc, path = ingest(client, source)
    original_extract = documents.extract
    monkeypatch.setattr(
        documents, "extract", lambda *_: pytest.fail("Unchanged bytes were reparsed")
    )
    assert client.app.state.runtime.documents.ingest(path, source).id == doc.id
    monkeypatch.setattr(documents, "extract", original_extract)
    renamed = path.with_name("renamed.md")
    path.rename(renamed)
    result = client.app.state.runtime.documents.ingest(renamed, source)
    assert result.id == doc.id
    assert client.app.state.runtime.storage.count_documents() == 1
    assert client.app.state.runtime.search.search("Original").results[0].path == str(renamed)


def test_folder_preferences_survive_runtime_restart(tmp_path):
    folder = tmp_path / "docs"
    folder.mkdir()
    (folder / "design").mkdir()
    profile = tmp_path / "profile"
    expected = None
    for launch in range(2):
        app = create_app(profile)
        with TestClient(app, base_url="http://127.0.0.1") as client:
            session = client.post("/api/session", json={"token": app.state.session.bootstrap})
            client.headers["X-DocScope-CSRF"] = session.json()["csrf_token"]
            if launch == 0:
                source = app.state.runtime.documents.add_source(str(folder))
                expected = {
                    "source_id": source["id"],
                    "path": "design",
                    "query": "",
                    "search_mode": "filename",
                    "sort_by": "filename",
                    "format": "markdown",
                }
                response = client.put("/api/v1/preferences/browser", json=expected)
                assert response.status_code == 200, response.text
            assert client.get("/api/v1/preferences/browser").json() == expected
