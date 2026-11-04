"""API 集成测试（成员 C）：用 TestClient 覆盖 建项目 → 上传解析 全链路。"""
from dataclasses import replace

from fastapi.testclient import TestClient

from apps.api.main import app
from apps.api.routers import sources as sources_router


def test_health():
    with TestClient(app) as client:
        resp = client.get("/health")
        assert resp.status_code == 200
        assert resp.json() == {"status": "ok"}


def test_create_and_list_project():
    with TestClient(app) as client:
        resp = client.post("/api/projects", json={"name": "测试项目"})
        assert resp.status_code == 201
        body = resp.json()
        assert body["id"].startswith("proj_")
        assert body["name"] == "测试项目"
        assert body["status"] == "DRAFT"
        assert body["latest_run_id"] is None

        listing = client.get("/api/projects")
        assert listing.status_code == 200
        assert body["id"] in [p["id"] for p in listing.json()]


def test_upload_source_pasted_text():
    with TestClient(app) as client:
        pid = client.post("/api/projects", json={"name": "粘贴上传"}).json()["id"]
        resp = client.post(
            f"/api/projects/{pid}/sources",
            data={"text": "第一章 初遇\n\n林澈和苏晚在巷口相遇。", "filename": "ch1.txt"},
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["span_count"] == 2
        assert body["chapter_count"] == 1
        assert body["document_id"]


def test_upload_source_file():
    with TestClient(app) as client:
        pid = client.post("/api/projects", json={"name": "文件上传"}).json()["id"]
        resp = client.post(
            f"/api/projects/{pid}/sources",
            files={"file": ("ch1.txt", "第一章 测试\n\n内容段落。".encode(), "text/plain")},
        )
        assert resp.status_code == 200
        assert resp.json()["span_count"] == 2


def test_upload_source_limit_counts_hanzi_only(monkeypatch):
    monkeypatch.setattr(
        sources_router,
        "settings",
        replace(sources_router.settings, max_source_hanzi=7),
    )

    with TestClient(app) as client:
        pid = client.post("/api/projects", json={"name": "汉字上限"}).json()["id"]

        too_long = client.post(
            f"/api/projects/{pid}/sources",
            data={"text": "一二三四五六七八", "filename": "too-long.txt"},
        )
        assert too_long.status_code == 413
        assert "8 汉字" in too_long.json()["detail"]

        accepted = client.post(
            f"/api/projects/{pid}/sources",
            data={"text": "一二三四五六七 abc 123！？", "filename": "accepted.txt"},
        )
        assert accepted.status_code == 200


def test_upload_source_missing_returns_400():
    with TestClient(app) as client:
        pid = client.post("/api/projects", json={"name": "空输入"}).json()["id"]
        resp = client.post(f"/api/projects/{pid}/sources", data={})
        assert resp.status_code == 400


def test_upload_source_unknown_project_404():
    with TestClient(app) as client:
        resp = client.post("/api/projects/nope/sources", data={"text": "x"})
        assert resp.status_code == 404


def test_upload_source_twice_returns_409():
    with TestClient(app) as client:
        pid = client.post("/api/projects", json={"name": "重复上传"}).json()["id"]
        first = client.post(
            f"/api/projects/{pid}/sources",
            data={"text": "第一章 甲\n\n内容。", "filename": "ch1.txt"},
        )
        assert first.status_code == 200
        second = client.post(
            f"/api/projects/{pid}/sources",
            data={"text": "第一章 乙\n\n另一段。", "filename": "ch2.txt"},
        )
        assert second.status_code == 409
