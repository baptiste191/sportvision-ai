import re
from pathlib import Path
from urllib.parse import urljoin

from fastapi.testclient import TestClient
from starlette import status

from sportvision_ai.web import app as web

HEADERS = {"X-SportVision-Client": "local", "Content-Type": "application/octet-stream"}


def test_training_page_loads_one_version_of_the_module_graph() -> None:
    with TestClient(web.create_app(), base_url="http://localhost") as client:
        page = client.get("/entrainements")
        script = re.search(r'<script type="module" src="([^"]+)"', page.text)[1]
        assert page.headers["cache-control"] == "no-store"
        assert re.fullmatch(r"/assets/[0-9a-f]{16}/training\.js", script)
        assert f'href="{urljoin(script, "training.css")}"' in page.text
        assert client.get(script).status_code == 200
        library = client.get(urljoin(script, "./library.mjs"))
        assert library.status_code == 200
        assert "javascript" in library.headers["content-type"]


def test_asset_revision_changes_when_an_imported_module_changes(tmp_path: Path) -> None:
    entry = tmp_path / "training.js"
    entry.write_text('import "./library.mjs";')
    dependency = tmp_path / "library.mjs"
    dependency.write_text("export const value = 1;")
    old_prefix = web.asset_prefix(tmp_path)
    dependency.write_text("export const value = 2;")
    assert web.asset_prefix(tmp_path) != old_prefix


def test_upload_returns_pose_and_seekable_preview(monkeypatch) -> None:
    def fake_analysis(source: Path, preview: Path) -> dict:
        assert source.read_bytes() == b"clip"
        preview.write_bytes(b"0123456789")
        return {
            "status": "completed",
            "poses": [{"time_ms": 0, "angle": 171, "points": {"left_hip": [0.5, 0.6]}}],
        }

    monkeypatch.setattr(web, "analyze_clip", fake_analysis)
    with TestClient(web.create_app(), base_url="http://localhost") as client:
        page = client.get("/")
        assert page.status_code == status.HTTP_200_OK
        assert "Analyse de squat" in page.text

        result = client.post("/api/analyze", headers=HEADERS, content=b"clip")
        assert result.status_code == status.HTTP_200_OK
        report = result.json()
        assert report["poses"][0]["points"]["left_hip"] == [0.5, 0.6]

        preview = client.get(report["preview_url"], headers={"Range": "bytes=2-5"})
        assert preview.status_code == status.HTTP_206_PARTIAL_CONTENT
        assert preview.content == b"2345"
        assert preview.headers["content-type"] == "video/mp4"

        second = client.post("/api/analyze", headers=HEADERS, content=b"clip")
        assert second.status_code == status.HTTP_200_OK
        assert (
            client.get(report["preview_url"]).status_code == status.HTTP_404_NOT_FOUND
        )


def test_rejects_empty_oversized_and_unmarked_uploads(monkeypatch) -> None:
    monkeypatch.setattr(web, "MAX_UPLOAD_BYTES", 4)
    with TestClient(web.create_app(), base_url="http://localhost") as client:
        assert client.post("/api/analyze", content=b"test").status_code == 403
        assert (
            client.post("/api/analyze", headers=HEADERS, content=b"").status_code == 400
        )
        assert (
            client.post("/api/analyze", headers=HEADERS, content=b"large").status_code
            == 413
        )
        streamed = client.post(
            "/api/analyze", headers=HEADERS, content=iter([b"abc", b"de"])
        )
        assert streamed.status_code == 413
