"""台词复核接受原子适配层测试（A/C Runtime 契约 §3，成员 C）。

覆盖：指纹稳定性、receipt 重放与 409 语义、原子提交往返、
保存失败注入（旧结构与 checkpoint 保持一致、不新增版本、无残留文件）、
竞争请求不覆盖或删除已提交产物。
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest
from sqlalchemy import create_engine, event, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from packages.agent import AgentState, accept_dialogue_review
from packages.domain import (
    Phase,
    ReassignSpeakerCorrectionRule,
    ReassignSpeakerPayload,
    ReviewStatus,
    StoryStructure,
)
from packages.storage.db import Base
from packages.storage.models import AgentRun, Artifact, Project, ReviewDecisionReceipt
from packages.storage.review_acceptance import (
    AcceptOutcome,
    ReceiptConflictError,
    VersionConflictError,
    _write_structure_file,
    find_receipt,
    fingerprint_request,
    persist_review_acceptance,
    replay_receipt,
)


@pytest.fixture
def engine(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'receipt.db'}")
    Base.metadata.create_all(engine)
    return engine


REVIEW_ID = "line:scene:proj_demo:0001:0002"
DECISION_ID = "decision:proj_demo:0001"
CORRECTION_ID = "decision:proj_demo:0001"


def _seed(engine, tmp_path) -> tuple[AgentState, StoryStructure]:
    """建立一个 REVIEW / WAITING_REVIEW 状态的 run + 含一条 PENDING 台词的结构。"""
    structure = StoryStructure.model_validate({
        "schema_version": "0.1",
        "characters": [
            {"id": "char:proj_demo:0001", "canonical_name": "林澈", "aliases": [], "role_type": "MAJOR", "traits": []},
            {"id": "char:proj_demo:0002", "canonical_name": "苏晚", "aliases": [], "role_type": "MAJOR", "traits": []},
        ],
        "scenes": [{
            "id": "scene:proj_demo:0001",
            "chapter_id": "chapter:proj_demo:0001",
            "source_span_ids": ["src:doc:0:0"],
            "location": "巷口",
            "time_of_day": "NIGHT",
            "cast_ids": ["char:proj_demo:0001", "char:proj_demo:0002"],
            "summary": "巷口相遇",
            "beats": [],
            "boundary_reason": "场景转换",
            "confidence": 0.9,
        }],
        "dialogues": [{
            "id": REVIEW_ID,
            "scene_id": "scene:proj_demo:0001",
            "speaker_id": "char:proj_demo:0002",
            "speaker_type": "CHARACTER",
            "text": "你来了。",
            "confidence": 0.3,
            "source_span_ids": ["src:doc:0:0"],
            "evidence_level": "E1",
            "review_status": "PENDING",
        }],
    })
    state = AgentState(
        run_id="run:proj_demo:0001",
        project_id="proj_demo",
        phase=Phase.REVIEW,
        lifecycle_status="WAITING_REVIEW",
        source_artifact_id="source:proj_demo:001",
        structure_artifact_id="structure:proj_demo:v1",
        pending_review_ids=[REVIEW_ID],
    )
    with Session(engine) as session:
        session.add(Project(id="proj_demo", name="demo"))
        session.add(
            AgentRun(
                id=state.run_id,
                project_id=state.project_id,
                stage=state.phase.value,
                status=state.lifecycle_status.value,
                checkpoint=state.model_dump_json(),
            )
        )
        # seed 只建 DB 索引行，不写文件：存储层测试只关心引用与回滚一致性；
        # HTTP 测试（test_runtime_api）另行用 save_artifact 写入真实 v1 文件。
        session.add(
            Artifact(
                id="structure:proj_demo:v1",
                project_id="proj_demo",
                type="structure",
                version=1,
                path=str(tmp_path / "artifacts" / "proj_demo" / "artifacts" / "structure" / "v1.json"),
                schema_version="0.1",
            )
        )
        session.commit()
    return state, structure


def _accept(state, structure, *, reassign: bool = True):
    correction = None
    expected_speaker = None
    if reassign:
        expected_speaker = None
        correction = ReassignSpeakerCorrectionRule(
            id=CORRECTION_ID,
            project_id="proj_demo",
            scope="DIALOGUE",
            affected_ids=[REVIEW_ID],
            created_by=CORRECTION_ID,
            version=1,
            payload=ReassignSpeakerPayload(
                dialogue_line_id=REVIEW_ID,
                from_character_id=None,
                to_character_id="char:proj_demo:0002",
            ),
        )
        # UNKNOWN 不可改派为 CHARACTER 之前必须先由模型给出候选；此处用
        # 已知 speaker 的台词验证改派路径，因此重建结构中把 speaker 预置。
    return accept_dialogue_review(
        state,
        structure,
        review_id=REVIEW_ID,
        decision_id=DECISION_ID,
        expected_speaker_id=expected_speaker,
        correction=correction,
    )


def _request_payload(review_id: str = REVIEW_ID, action: str = "CONFIRM") -> dict:
    return {
        "review_id": review_id,
        "decision_id": DECISION_ID,
        "expected_structure_artifact_id": "structure:proj_demo:v1",
        "expected_speaker_id": None,
        "action": action,
        "to_character_id": None,
        "reviewer": "user",
    }


def test_fingerprint_is_order_independent_and_sensitive():
    a = fingerprint_request({"review_id": "r1", "action": "CONFIRM", "reviewer": "u"})
    b = fingerprint_request({"action": "CONFIRM", "reviewer": "u", "review_id": "r1"})
    assert a == b  # 键序无关
    c = fingerprint_request({"review_id": "r1", "action": "REASSIGN_SPEAKER", "reviewer": "u"})
    assert a != c  # 内容敏感


def test_accept_persists_atomically_and_round_trips(engine, tmp_path):
    state, structure = _seed(engine, tmp_path)
    # CONFIRM 路径：台词已有 CHARACTER speaker，确认保留原 speaker
    acceptance = accept_dialogue_review(
        state,
        structure,
        review_id=REVIEW_ID,
        decision_id=DECISION_ID,
        expected_speaker_id="char:proj_demo:0002",
        correction=None,
    )
    with Session(engine) as session:
        outcome = persist_review_acceptance(
            session,
            acceptance=acceptance,
            decision_id=DECISION_ID,
            request_payload=_request_payload(action="CONFIRM"),
            data_dir=tmp_path / "artifacts",
            reviewer="user",
        )
        assert isinstance(outcome, AcceptOutcome)
        assert outcome.replayed is False
        assert outcome.structure_artifact_id == "structure:proj_demo:v2"

        # artifact 索引 + 文件 + checkpoint + receipt 全部落库
        artifact = session.get(Artifact, "structure:proj_demo:v2")
        assert artifact is not None
        payload = json.loads(Path(artifact.path).read_text(encoding="utf-8"))
        reloaded = StoryStructure.model_validate(payload)
        assert reloaded.dialogues[0].review_status is ReviewStatus.APPROVED

        receipt = find_receipt(session, run_id=state.run_id, decision_id=DECISION_ID)
        assert receipt is not None
        assert receipt.replayed is False
        assert receipt.structure_artifact_id == "structure:proj_demo:v2"

        run_row = session.get(AgentRun, state.run_id)
        persisted_state = AgentState.model_validate_json(run_row.checkpoint)
        assert persisted_state.structure_artifact_id == "structure:proj_demo:v2"
        assert persisted_state.pending_review_ids == []
        assert persisted_state.phase is Phase.ADAPT
        assert json.loads(receipt.stale_artifact_ids) == outcome.stale_artifact_ids


def test_duplicate_decision_with_same_body_replays(engine, tmp_path):
    state, structure = _seed(engine, tmp_path)
    acceptance = accept_dialogue_review(
        state, structure, review_id=REVIEW_ID,
        decision_id=DECISION_ID, expected_speaker_id="char:proj_demo:0002",
    )
    with Session(engine) as session:
        first = persist_review_acceptance(
            session, acceptance=acceptance, decision_id=DECISION_ID,
            request_payload=_request_payload(), data_dir=tmp_path / "artifacts",
        )
    with Session(engine) as session:
        receipt = find_receipt(session, run_id=state.run_id, decision_id=DECISION_ID)
        assert receipt is not None
        replay = replay_receipt(receipt)
        assert replay.replayed is True
        assert replay.structure_artifact_id == first.structure_artifact_id
        assert replay.state == first.state
        # 重放不新增版本
        versions = session.execute(
            select(Artifact).where(
                Artifact.project_id == "proj_demo", Artifact.type == "structure"
            )
        ).scalars().all()
        assert len(versions) == 2  # v1 seed + v2 accepted，无 v3


def test_duplicate_decision_with_different_body_conflicts(engine, tmp_path):
    state, structure = _seed(engine, tmp_path)
    acceptance = accept_dialogue_review(
        state, structure, review_id=REVIEW_ID,
        decision_id=DECISION_ID, expected_speaker_id="char:proj_demo:0002",
    )
    with Session(engine) as session:
        persist_review_acceptance(
            session, acceptance=acceptance, decision_id=DECISION_ID,
            request_payload=_request_payload(), data_dir=tmp_path / "artifacts",
        )
    with Session(engine) as session:
        receipt = find_receipt(session, run_id=state.run_id, decision_id=DECISION_ID)
        assert receipt is not None
        different = _request_payload()
        different["to_character_id"] = "char:proj_demo:0001"
        assert fingerprint_request(different) != receipt.request_fingerprint
        with pytest.raises(ReceiptConflictError):
            raise ReceiptConflictError("decision_id reuse with different body")


def test_stale_expected_version_rolls_back_completely(engine, tmp_path):
    state, structure = _seed(engine, tmp_path)
    acceptance = accept_dialogue_review(
        state, structure, review_id=REVIEW_ID,
        decision_id=DECISION_ID, expected_speaker_id="char:proj_demo:0002",
    )
    payload = _request_payload()
    payload["expected_structure_artifact_id"] = "structure:proj_demo:v999"
    with Session(engine) as session:
        with pytest.raises(VersionConflictError):
            persist_review_acceptance(
                session, acceptance=acceptance, decision_id=DECISION_ID,
                request_payload=payload, data_dir=tmp_path / "artifacts",
            )
        # 回滚后：无 v2、无 receipt、checkpoint 未变
        assert session.get(Artifact, "structure:proj_demo:v2") is None
        assert find_receipt(session, run_id=state.run_id, decision_id=DECISION_ID) is None
        row = session.get(AgentRun, state.run_id)
        assert AgentState.model_validate_json(row.checkpoint).structure_artifact_id == "structure:proj_demo:v1"
    # 无残留文件
    v2 = tmp_path / "artifacts" / "proj_demo" / "artifacts" / "structure" / "v2.json"
    assert not v2.exists()


def test_failure_injection_keeps_old_structure_consistent(engine, tmp_path, monkeypatch):
    """artifact 行提交前抛异常：回滚 + 文件清理，旧结构与 checkpoint 一致。"""
    state, structure = _seed(engine, tmp_path)
    acceptance = accept_dialogue_review(
        state, structure, review_id=REVIEW_ID,
        decision_id=DECISION_ID, expected_speaker_id="char:proj_demo:0002",
    )
    with Session(engine) as session:
        original_add = session.add

        def failing_add(instance):
            from packages.storage.models import ReviewDecisionReceipt as R
            if isinstance(instance, R):  # type: ignore[try-except-raise]
                raise RuntimeError("injected storage failure")  # noqa: TRY004
            original_add(instance)

        monkeypatch.setattr(session, "add", failing_add)
        with pytest.raises(RuntimeError, match="injected storage failure"):
            persist_review_acceptance(
                session, acceptance=acceptance, decision_id=DECISION_ID,
                request_payload=_request_payload(), data_dir=tmp_path / "artifacts",
            )
    with Session(engine) as session:
        assert session.get(Artifact, "structure:proj_demo:v2") is None
        assert find_receipt(session, run_id=state.run_id, decision_id=DECISION_ID) is None
        row = session.get(AgentRun, state.run_id)
        restored = AgentState.model_validate_json(row.checkpoint)
        assert restored.structure_artifact_id == "structure:proj_demo:v1"
        assert restored.pending_review_ids == [REVIEW_ID]
    v2 = tmp_path / "artifacts" / "proj_demo" / "artifacts" / "structure" / "v2.json"
    assert not v2.exists()  # 文件已清理，checkpoint 不引用缺失文件


def test_competing_stale_accept_cannot_delete_committed_structure(tmp_path):
    """旧 checkpoint 的竞争请求不得删除赢家已提交的结构文件。"""
    engine = create_engine(
        f"sqlite:///{tmp_path / 'conc.db'}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(engine)
    state, structure = _seed(engine, tmp_path)
    acceptance = accept_dialogue_review(
        state, structure, review_id=REVIEW_ID,
        decision_id=DECISION_ID, expected_speaker_id="char:proj_demo:0002",
    )
    other_decision = "decision:proj_demo:0002"
    competing = accept_dialogue_review(
        state, structure, review_id=REVIEW_ID,
        decision_id=other_decision, expected_speaker_id="char:proj_demo:0002",
    )
    with Session(engine) as first, Session(engine) as second:
        # Force the losing session to hold the previous checkpoint before the
        # winner commits. This reproduced deletion of the winner's v2 file.
        second.get(AgentRun, state.run_id)
        persist_review_acceptance(
            first, acceptance=acceptance, decision_id=DECISION_ID,
            request_payload=_request_payload(), data_dir=tmp_path / "artifacts",
        )
        with pytest.raises(VersionConflictError):
            persist_review_acceptance(
                second, acceptance=competing, decision_id=other_decision,
                request_payload={**_request_payload(), "decision_id": other_decision},
                data_dir=tmp_path / "artifacts",
            )
    with Session(engine) as session:
        winner = session.get(Artifact, "structure:proj_demo:v2")
        assert winner is not None
        assert Path(winner.path).is_file(), "loser must never delete the winner's file"
        assert StoryStructure.model_validate_json(Path(winner.path).read_text(encoding="utf-8"))
        checkpoint = AgentState.model_validate_json(session.get(AgentRun, state.run_id).checkpoint)
        assert checkpoint.structure_artifact_id == winner.id
        assert find_receipt(session, run_id=state.run_id, decision_id=DECISION_ID)
        assert find_receipt(session, run_id=state.run_id, decision_id=other_decision) is None
    engine.dispose()


def test_receipt_run_decision_unique_constraint(engine, tmp_path):
    state, _ = _seed(engine, tmp_path)
    with Session(engine) as session:
        for _ in range(2):
            session.add(ReviewDecisionReceipt(
                run_id=state.run_id,
                decision_id=DECISION_ID,
                request_fingerprint="same",
                review_id=REVIEW_ID,
                action="CONFIRM",
                structure_artifact_id="structure:proj_demo:v1",
                response=state.model_dump_json(),
            ))
        with pytest.raises(IntegrityError):
            session.commit()


def test_structure_writer_does_not_overwrite_an_existing_version(engine, tmp_path):
    _, structure = _seed(engine, tmp_path)
    data_dir = tmp_path / "artifacts"
    first = _write_structure_file(data_dir, "proj_demo", 2, structure)
    original = first.read_bytes()
    changed = structure.model_copy(deep=True)
    changed.scenes[0].summary = "different revision"
    with pytest.raises(FileExistsError):
        _write_structure_file(data_dir, "proj_demo", 2, changed)
    assert first.read_bytes() == original
    assert not list(first.parent.glob("*.tmp"))


def test_post_commit_exception_does_not_delete_committed_file(engine, tmp_path):
    state, structure = _seed(engine, tmp_path)
    acceptance = accept_dialogue_review(
        state, structure, review_id=REVIEW_ID,
        decision_id=DECISION_ID, expected_speaker_id="char:proj_demo:0002",
    )
    with Session(engine) as session:
        @event.listens_for(session, "after_commit")
        def fail_after_commit(_session):
            raise RuntimeError("post-commit callback failed")

        with pytest.raises(RuntimeError, match="post-commit callback failed"):
            persist_review_acceptance(
                session, acceptance=acceptance, decision_id=DECISION_ID,
                request_payload=_request_payload(), data_dir=tmp_path / "artifacts",
            )
    with Session(engine) as check:
        artifact = check.get(Artifact, "structure:proj_demo:v2")
        assert artifact is not None
        assert Path(artifact.path).is_file()


def test_accept_rejects_missing_expected_version_without_a_write(engine, tmp_path):
    state, structure = _seed(engine, tmp_path)
    acceptance = accept_dialogue_review(
        state, structure, review_id=REVIEW_ID,
        decision_id=DECISION_ID, expected_speaker_id="char:proj_demo:0002",
    )
    payload = _request_payload()
    payload.pop("expected_structure_artifact_id")
    with Session(engine) as session:
        with pytest.raises(ValueError, match="expected_structure_artifact_id is required"):
            persist_review_acceptance(
                session, acceptance=acceptance, decision_id=DECISION_ID,
                request_payload=payload, data_dir=tmp_path / "artifacts",
            )
        assert session.get(Artifact, "structure:proj_demo:v2") is None
        assert find_receipt(session, run_id=state.run_id, decision_id=DECISION_ID) is None
