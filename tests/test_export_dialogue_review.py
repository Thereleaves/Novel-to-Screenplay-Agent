"""Offline report tests use synthetic responses, not live provider requests."""
import json
from copy import deepcopy

import pytest

from scripts import check_dialogue_newtext as pilot
from scripts import export_dialogue_review as review
from scripts.dialogue_human_review import write_json


async def bundle(tmp_path, *, partial=False):
    directory = tmp_path / "data/real_acceptance/source"
    directory.mkdir(parents=True)
    reports = tmp_path / "notes/reviews"
    reports.mkdir(parents=True)
    manifest = pilot.manifest()
    record = pilot.initial_record(manifest)

    class Provider:
        calls = 0

        async def generate_json(self, **kwargs):
            self.calls += 1
            if partial and self.calls == 2:
                raise ValueError("SYNTHETIC_FAILURE")
            payload = json.loads(kwargs["messages"][-1]["content"])
            if "source_bank" in payload:
                raw = {"requirements": [{"check": check, "requirement": "NOT_REQUIRED",
                    "claim": "SYNTHETIC <script>alert(1)</script>", "reason": "SYNTHETIC",
                    "source_evidence_ids": ["S0001"]} for check in sorted(pilot.base.CHECKS)]}
            else:
                line = payload["lines"][0]
                raw = {"observations": [{"check": check, "observation": "NOT_OBSERVED",
                    "claim": "SYNTHETIC", "reason": "SYNTHETIC", "evidence": [
                        {"line_id": line["line_id"], "quote": line["text"], "occurrence": 0}]}
                    for check in sorted(pilot.base.CHECKS)]}
            return kwargs["response_model"].model_validate(raw)

    write_json(directory / "manifest.json", manifest)
    try:
        await pilot.run_benchmark(Provider(), manifest, record,
            lambda n, value: write_json(directory / f"structured-{n:02d}.json", value))
    except ValueError:
        record["status"] = "FAILED_STOPPED"
    record["summary"] = pilot.summarize(manifest, record["results"])
    record["artifacts_sha256"] = {p.name: review.sha(p.read_bytes()) for p in directory.iterdir()}
    write_json(directory / "result.json", record)
    path = reports / "synthetic.json"
    public = {"private_evidence": {"directory": "data/real_acceptance/source"},
              "artifacts_sha256": {p.name: review.sha(p.read_bytes()) for p in directory.iterdir()}}
    write_json(path, public)
    return path, directory


@pytest.mark.parametrize("partial", [False, True])
async def test_readback_export_and_partial_status(tmp_path, partial):
    path, source = await bundle(tmp_path, partial=partial)
    before = {p.name: p.read_bytes() for p in source.iterdir()}
    view = review.load_view(path, root=tmp_path)
    assert view["model_calls"] == 0 and not view["published"] and not view["applied"]
    assert view["provenance"]["complete"] is not partial
    assert len(view["cases"]) == 4
    html = review.render_html(view)
    assert "<script>" not in html and "&lt;script&gt;" in html
    assert "<form" not in html and "<button" not in html
    assert "default-src 'none'" in html
    if partial:
        assert all(c["comparison"] is None for c in view["cases"])
        assert "未完成比较" in html
    else:
        assert all(not c["missing_phases"] for c in view["cases"])
        assert "待复核，未批准" in html
    output = tmp_path / "data/real_acceptance/view"
    receipt = review.export(view, output, root=tmp_path)
    assert output.stat().st_mode & 0o777 == 0o700
    assert all(p.stat().st_mode & 0o777 == 0o600 for p in output.iterdir())
    for name, checksum in receipt["files_sha256"].items():
        assert review.sha((output / name).read_bytes()) == checksum
    assert before == {p.name: p.read_bytes() for p in source.iterdir()}
    with pytest.raises(FileExistsError):
        review.export(view, output, root=tmp_path)


@pytest.mark.parametrize("change", ["bytes", "summary", "extra", "symlink", "escape", "missing"])
async def test_tamper_or_unsafe_paths_rejected(tmp_path, change):
    path, source = await bundle(tmp_path)
    public = json.loads(path.read_text())
    if change == "bytes":
        (source / "structured-01.json").write_text("{}")
    elif change == "summary":
        result = json.loads((source / "result.json").read_text())
        result["summary"]["decision"] = "APPROVE"
        (source / "result.json").write_text(json.dumps(result), encoding="utf-8")
        public["artifacts_sha256"]["result.json"] = review.sha((source / "result.json").read_bytes())
    elif change == "extra":
        (source / "unexpected.json").write_text("{}")
    elif change == "symlink":
        outside = tmp_path / "target.json"
        outside.write_bytes((source / "structured-01.json").read_bytes())
        (source / "structured-01.json").unlink()
        (source / "structured-01.json").symlink_to(outside)
    elif change == "escape":
        public["private_evidence"]["directory"] = "../outside"
    else:
        del public["artifacts_sha256"]["result.json"]
    path.write_text(json.dumps(public), encoding="utf-8")
    with pytest.raises(ValueError):
        review.load_view(path, root=tmp_path)


async def test_output_cannot_escape_private_area(tmp_path):
    path, _ = await bundle(tmp_path)
    view = review.load_view(path, root=tmp_path)
    with pytest.raises(ValueError, match="PRIVATE_EXPORT"):
        review.export(view, tmp_path / "public", root=tmp_path)


async def test_default_validates_without_writes(tmp_path, monkeypatch, capsys):
    path, source = await bundle(tmp_path)
    view = review.load_view(path, root=tmp_path)
    monkeypatch.setattr(review, "load_view", lambda _: deepcopy(view))
    monkeypatch.setattr(review.sys, "argv", ["command", "--report", str(path)])
    before = {p.name: p.read_bytes() for p in source.iterdir()}
    assert review.main() == 0
    result = json.loads(capsys.readouterr().out)
    assert result["status"] == "VERIFIED_NO_WRITE" and not result["writes"]
    assert before == {p.name: p.read_bytes() for p in source.iterdir()}
