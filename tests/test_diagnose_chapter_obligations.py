import asyncio
import json
import os
import shutil
from types import SimpleNamespace

import pytest

from packages.agent.chapter_obligation_binding import prepare_obligation_inputs
from scripts import diagnose_chapter_obligations as cli
from tests.test_chapter_obligation_diagnostic import Provider

pytest_plugins = ["tests.test_chapter_obligation_binding"]


@pytest.fixture
def configured(saved, tmp_path, monkeypatch):
    store, session, revision, common, _ = saved
    inputs = tmp_path / "inputs.json"
    manifest = prepare_obligation_inputs(session, revision)
    cli.write_private(inputs, manifest)
    (tmp_path / "data/real_acceptance").mkdir(parents=True)
    for name in ("scripts", "packages"):
        try:
            (tmp_path / name).symlink_to(cli.ROOT / name, target_is_directory=True)
        except OSError:  # Windows 非开发者模式无符号链接特权；CLI 只读，复制等价
            shutil.copytree(cli.ROOT / name, tmp_path / name)
    monkeypatch.setattr(cli, "ROOT", tmp_path)
    monkeypatch.setenv("DEEPSEEK_API_KEY", "synthetic-test-only")
    return SimpleNamespace(database=store.path, inputs=inputs, **common,
        scene_id=manifest["scenes"][0]["screenplay_scene_id"], execute=False,
        workdir=tmp_path / "data/real_acceptance/run")


def install(monkeypatch, *, fail=None, bad=None, cancel=False, repair=False):
    instances = []

    class BoundedFake(Provider):
        def __init__(self, budget, **kwargs):
            super().__init__(fail=fail, bad=bad)
            self.budget, self.closed = budget, False
            instances.append(self)

        async def generate_json(self, **kwargs):
            self.budget.reserve(kwargs["messages"])
            if cancel:
                raise asyncio.CancelledError
            if repair and not self.calls:
                self.budget.reserve(kwargs["messages"])
            return await super().generate_json(**kwargs)

        async def close(self):
            self.closed = True

    monkeypatch.setattr(cli, "BoundedDeepSeekProvider", BoundedFake)
    return instances


async def test_dry_run_no_provider_no_write(configured, monkeypatch):
    instances = install(monkeypatch)
    monkeypatch.delenv("DEEPSEEK_API_KEY")
    result = await cli.execute(configured)
    assert result["status"] == "DRY_RUN" and result["model_calls"] == 0
    assert not instances and not configured.workdir.exists()


async def test_success_private_record_reuse_rejected_and_db_unchanged(configured, monkeypatch):
    instances = install(monkeypatch)
    configured.execute = True
    before = configured.database.read_bytes()
    result = await cli.execute(configured)
    assert result["status"] == "DIAGNOSTIC_SAVED_NOT_ACCEPTED"
    assert result["budget"]["reserved_requests"] == 2
    record = json.loads((configured.workdir / "result.json").read_text())
    assert record["report"]["decision"] == "KEEP_ORIGINAL"
    # 0o600/0o700 是 POSIX 权限语义；Windows stat 的 mode 位不含该信息。
    if os.name == "posix":
        assert configured.workdir.stat().st_mode & 0o777 == 0o700
        assert all(p.stat().st_mode & 0o777 == 0o600 for p in configured.workdir.iterdir())
    assert configured.database.read_bytes() == before and instances[0].closed
    with pytest.raises(FileExistsError):
        await cli.execute(configured)
    assert len(instances) == 1


@pytest.mark.parametrize("mode", ["fail", "bad", "repair", "cancel"])
async def test_failures_retained_no_accepted_partial(configured, monkeypatch, mode):
    instances = install(monkeypatch, **{mode: 1 if mode in {"fail", "bad"} else True})
    configured.execute = True
    if mode == "cancel":
        with pytest.raises(asyncio.CancelledError):
            await cli.execute(configured)
    else:
        assert (await cli.execute(configured))["status"] == "FAILED"
    record = json.loads((configured.workdir / "result.json").read_text())
    assert record["report"] is None and record["published"] is False
    assert record["budget"]["reserved_requests"] <= 2 and instances[0].closed
    if mode in {"bad", "repair"}:
        assert (configured.workdir / "raw-source.json").exists()
    assert "synthetic provider failure" not in json.dumps(record)


@pytest.mark.parametrize("change", ["key", "directory", "stale", "scene", "size"])
async def test_preflight_rejects_before_provider(configured, monkeypatch, change):
    instances = install(monkeypatch)
    configured.execute = True
    if change == "key":
        monkeypatch.delenv("DEEPSEEK_API_KEY")
    elif change == "directory":
        configured.workdir = configured.workdir.parent.parent / "public"
    elif change == "stale":
        data = json.loads(configured.inputs.read_text())
        data["binding"]["revision"] += 1
        configured.inputs.write_text(json.dumps(data))
    elif change == "scene":
        configured.scene_id = "other"
    else:
        monkeypatch.setattr(cli, "LIMITS", {**cli.LIMITS, "max_input_chars": 1})
    with pytest.raises(ValueError):
        await cli.execute(configured)
    assert not instances and not configured.workdir.exists()
