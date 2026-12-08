import json
import os

import pytest

from scripts import diagnose_chapter_obligations as cli
from scripts import export_chapter_diagnostic as export
from tests.test_diagnose_chapter_obligations import install

pytest_plugins = ["tests.test_diagnose_chapter_obligations"]


async def evidence(configured, monkeypatch):
    install(monkeypatch)
    configured.execute = True
    await cli.execute(configured)
    root = cli.ROOT
    (root / "notes/reviews").mkdir(parents=True)
    path = root / "notes/reviews/public.json"
    public = {"private_evidence": str(configured.workdir.relative_to(root)),
        "artifacts_sha256": {p.name: export.sha(p.read_bytes()) for p in configured.workdir.iterdir()}}
    cli.write_private(path, public)
    return root, path, public


async def test_export_readback_and_safe_html(configured, monkeypatch):
    root, path, _ = await evidence(configured, monkeypatch)
    before = configured.database.read_bytes()
    view = export.load_view(path, configured.database, root=root)
    assert view["kind"] == "OFFLINE_SINGLE_CANDIDATE_DIAGNOSTIC_REVIEW"
    assert "cases" not in view and "proposed" not in view
    assert view["candidate"]["identity"]["scene_id"] != view["candidate"]["identity"]["source_scene_id"]
    output = root / "data/real_acceptance/view"
    export.export(view, output, root=root)
    receipt = json.loads((output / "receipt.json").read_text())
    assert all(export.sha((output / n).read_bytes()) == h for n, h in receipt["files_sha256"].items())
    # 0o600/0o700 是 POSIX 权限语义；Windows stat 的 mode 位不含该信息。
    if os.name == "posix":
        assert all(p.stat().st_mode & 0o777 == 0o600 for p in output.iterdir())
        assert output.stat().st_mode & 0o777 == 0o700
    with pytest.raises(FileExistsError):
        export.export(view, output, root=root)
    view["candidate"]["payload"]["lines"][0]["text"] = '<script>alert("test")</script>'
    html = export.render_html(view)
    assert '<script>' not in html and '&lt;script&gt;' in html
    assert '<button' not in html and '<form' not in html and 'Content-Security-Policy' in html
    assert configured.database.read_bytes() == before


@pytest.mark.parametrize("change", ["hash", "extra", "missing", "symlink", "raw", "failed", "scene"])
async def test_rejects_changed_evidence(configured, monkeypatch, change):
    root, path, public = await evidence(configured, monkeypatch)
    directory = configured.workdir
    if change == "hash":
        (directory / "raw-source.json").write_text("{}")
    elif change == "extra":
        (directory / "extra.json").write_text("{}")
    elif change == "missing":
        del public["artifacts_sha256"]["budget.sqlite"]
    elif change == "symlink":
        raw = directory / "raw-source.json"
        alternate = root / "raw-copy.json"
        alternate.write_bytes(raw.read_bytes()); raw.unlink()
        try:
            raw.symlink_to(alternate)
        except OSError:  # Windows 非开发者模式无符号链接权限
            pytest.skip("symlink not permitted on this platform/user")
    else:
        result = json.loads((directory / "result.json").read_text())
        if change == "failed":
            result["status"] = "FAILED"
        elif change == "scene":
            result["report"]["source_scene_id"] = "other"
        else:
            raw = json.loads((directory / "raw-source.json").read_text())
            raw["response"]["requirements"][0]["claim"] = "changed raw response"
            (directory / "raw-source.json").write_text(json.dumps(raw))
            checksum = export.sha((directory / "raw-source.json").read_bytes())
            result["artifacts_sha256"]["raw-source.json"] = checksum
            public["artifacts_sha256"]["raw-source.json"] = checksum
        (directory / "result.json").write_text(json.dumps(result))
        public["artifacts_sha256"]["result.json"] = export.sha((directory / "result.json").read_bytes())
    path.write_text(json.dumps(public))
    with pytest.raises(ValueError):
        export.load_view(path, configured.database, root=root)


async def test_stale_db_or_public_output_rejected(configured, monkeypatch):
    root, path, _ = await evidence(configured, monkeypatch)
    view = export.load_view(path, configured.database, root=root)
    with pytest.raises(ValueError):
        export.export(view, root / "public", root=root)
    original = export.ChapterCheckpointStore.load

    def stale(self, **kwargs):
        session, revision = original(self, **kwargs)
        return session, revision + 1

    monkeypatch.setattr(export.ChapterCheckpointStore, "load", stale)
    with pytest.raises(ValueError):
        export.load_view(path, configured.database, root=root)
