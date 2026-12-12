"""Experimental, in-memory chapter analysis with explicit identity decisions.

No API wiring, screenplay publication or automatic identity merging.
Each chapter uses existing VS1A. Optional boundary checkpoints can be explicitly
saved using ChapterCheckpointStore; completed generation candidates also persist.
Fenced per-scene saving belongs to ChapterRuntime; no automatic crash recovery.
"""
from __future__ import annotations

import asyncio
import hashlib
import json
from collections import Counter
from collections.abc import Awaitable, Callable
from copy import deepcopy

from pydantic import TypeAdapter

from packages.agent.chapter_context import ContextualAnalysisProvider, build_chapter_context
from packages.agent.chapter_units import VERSION as UNIT_VERSION
from packages.agent.chapter_units import plan_chapter_units
from packages.agent.character_profile_review import apply_profile_review, replay_profile_review
from packages.agent.dialogue_normalization import assemble_story_structure
from packages.agent.dialogue_replay import (
    AttributionReplay,
    replay_attribution,
    validate_saved_attribution,
)
from packages.agent.entity_identity_review import (
    EntityIdentityDecision,
    identity_context_fingerprint,
    replay_entity_identity,
    resolve_entity_identity,
)
from packages.agent.entity_separation_review import (
    EntitySeparationDecision,
    replay_entity_separation,
    separate_entity,
)
from packages.agent.multi_scene_execution import MultiSceneResult, execute_multi_scene
from packages.agent.multi_scene_plan import build_multi_scene_plan
from packages.agent.review import accept_dialogue_review
from packages.agent.scene_metadata_review import apply_metadata_decision, parse_metadata_decision
from packages.agent.scene_partition_review import (
    parse_partition_decision,
    partition_scene,
    replay_scene_partition,
)
from packages.agent.single_scene_execution import SingleSceneCandidate, _validate
from packages.agent.state import AgentState, RunLifecycleStatus
from packages.agent.structure_review import (
    MentionDecision,
    StructureReviewSnapshot,
    confirm_structure_item,
    resolve_alias_conflict,
    review_mention,
)
from packages.agent.structure_source_checks import SUPPORTED_VERSIONS
from packages.agent.structure_source_checks import VERSION as SOURCE_CHECK_VERSION
from packages.agent.structure_source_review import (
    replay_source_risks,
    review_source_risks,
    source_review_context,
)
from packages.agent.validation import derive_rolebook
from packages.agent.vs1a import VS1AResult, continue_structure_analysis, run_vs1a
from packages.domain import (
    Phase,
    ReassignSpeakerCorrectionRule,
    ReviewStatus,
    ScreenplayBlockType,
    SourceSpan,
    SpeakerType,
    StoryStructure,
    make_character_id,
    make_dialogue_line_id,
    make_scene_id,
)
from packages.infra.llm import LLMProvider


def fingerprint(value: dict) -> str:
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
                                     separators=(",", ":")).encode()).hexdigest()


def reconcile_chapter(previous: StoryStructure, chapter: StoryStructure, *, project_id: str,
                      chapter_id: str, source_spans: list[SourceSpan],
                      decisions: dict[str, str | None]) -> tuple[StoryStructure, dict]:
    """Pure atomic reconciliation: None explicitly means NEW, strings mean REUSE.

    REUSE retains the established character profile. New candidate traits/aliases
    are not silently promoted to project-wide facts. Decisions must cover all local
    characters, including names with no apparent match. Many-to-one is rejected.
    """
    old = StoryStructure.model_validate(previous.model_dump())
    local = StoryStructure.model_validate(chapter.model_dump())
    if not project_id.strip() or not local.scenes or not source_spans:
        raise ValueError("EMPTY_CHAPTER")
    for collection in (old.characters, old.scenes, old.dialogues, local.characters,
                       local.scenes, local.dialogues, source_spans):
        if len({item.id for item in collection}) != len(collection):
            raise ValueError("DUPLICATE_ID")
    if [c.id for c in old.characters] != [make_character_id(project_id, i + 1)
                                         for i in range(len(old.characters))]:
        raise ValueError("FOREIGN_REGISTRY")
    if [s.id for s in old.scenes] != [make_scene_id(project_id, i + 1)
                                     for i in range(len(old.scenes))]:
        raise ValueError("FOREIGN_SCENES")
    if set(decisions) != {c.id for c in local.characters}:
        raise ValueError("IDENTITY_DECISIONS_INCOMPLETE")
    known = {c.id for c in old.characters}
    reuse = [target for target in decisions.values() if target is not None]
    if any(not isinstance(target, str) or target not in known for target in reuse):
        raise ValueError("UNKNOWN_IDENTITY_TARGET")
    if len(reuse) != len(set(reuse)):
        raise ValueError("MANY_TO_ONE_REQUIRES_REVIEW")
    if any(s.chapter_id == chapter_id for s in old.scenes):
        raise ValueError("CHAPTER_ALREADY_ACCEPTED")
    span_ids = [s.id for s in source_spans]
    if (len({s.document_id for s in source_spans}) != 1
            or len({s.chapter_index for s in source_spans}) != 1):
        raise ValueError("INVALID_CHAPTER_SOURCE")
    if [s.paragraph_index for s in source_spans] != sorted({s.paragraph_index for s in source_spans}):
        raise ValueError("UNORDERED_SOURCE")
    # Reject missing, overlapping, reordered or foreign source coverage.
    if [sid for scene in local.scenes for sid in scene.source_span_ids] != span_ids:
        raise ValueError("CHAPTER_SOURCE_COVERAGE")
    local_chars = {c.id for c in local.characters}
    scenes = {s.id: s for s in local.scenes}
    for scene in local.scenes:
        if (scene.chapter_id != chapter_id or not scene.source_span_ids
                or not set(scene.cast_ids) <= local_chars
                or len(scene.cast_ids) != len(set(scene.cast_ids))):
            raise ValueError("INVALID_LOCAL_SCENE")
    for line in local.dialogues:
        if line.review_status is ReviewStatus.PENDING or line.speaker_type is SpeakerType.UNKNOWN:
            raise ValueError("DIALOGUE_REVIEW_REQUIRED")
        scene = scenes.get(line.scene_id)
        if (scene is None or not line.source_span_ids
                or not set(line.source_span_ids) <= set(scene.source_span_ids)):
            raise ValueError("INVALID_LINE_EVIDENCE")
        if line.speaker_type is SpeakerType.CHARACTER:
            if line.speaker_id not in scene.cast_ids:
                raise ValueError("INVALID_SPEAKER")
        elif line.speaker_id is not None:
            raise ValueError("INVALID_SPEAKER")
    char_map = {}
    for character in local.characters:
        target = decisions[character.id]
        if target is None:
            target = make_character_id(project_id, len(old.characters) + 1)
            old.characters.append(character.model_copy(deep=True, update={"id": target}))
        char_map[character.id] = target
    scene_map = {}
    for scene in local.scenes:
        target = make_scene_id(project_id, len(old.scenes) + 1)
        scene_map[scene.id] = target
        old.scenes.append(scene.model_copy(deep=True, update={
            "id": target, "cast_ids": [char_map[c] for c in scene.cast_ids],
        }))
    line_map = {}
    counts: Counter = Counter()
    for line in local.dialogues:
        scene_id = scene_map[line.scene_id]
        counts[scene_id] += 1
        target = make_dialogue_line_id(scene_id, counts[scene_id])
        line_map[line.id] = target
        old.dialogues.append(line.model_copy(deep=True, update={
            "id": target, "scene_id": scene_id,
            "speaker_id": char_map[line.speaker_id] if line.speaker_id is not None else None,
        }))
    return old, {"characters": char_map, "scenes": scene_map, "dialogues": line_map}


class ChapterAnalysisSession:
    """Single-process coordinator. Explicit retry and explicit accept, never auto-run."""

    def __init__(self, spans: list[SourceSpan], *, state: AgentState, max_chapter_chars: int = 6000,
                 split_long_chapters: bool = False, require_structure_review: bool = False,
                 require_source_checks: bool = False):
        if type(require_structure_review) is not bool:
            raise ValueError("INVALID_STRUCTURE_REVIEW_POLICY")
        if type(require_source_checks) is not bool:
            raise ValueError("INVALID_SOURCE_CHECK_POLICY")
        self._require_structure_review = require_structure_review or require_source_checks
        self._source_checks_from_unit = 0 if require_source_checks else None
        self._source_reviews: list[dict] = []
        self._source_check_version = SOURCE_CHECK_VERSION
        self._restoring_checkpoint = False
        self._state = AgentState.model_validate(state.model_dump())
        self._spans = [SourceSpan.model_validate(s.model_dump()) for s in spans]
        coordinates = [(s.chapter_index, s.paragraph_index) for s in self._spans]
        if (not spans or len({s.document_id for s in spans}) != 1
                or len({s.id for s in spans}) != len(spans)
                or coordinates != sorted(set(coordinates))):
            raise ValueError("INVALID_ORDERED_SOURCE")
        if (state.structure_artifact_id or state.screenplay_artifact_id
                or state.rolebook_artifact_ids or state.pending_review_ids
                or state.phase is not Phase.INGEST or state.task is not None
                or state.lifecycle_status is not RunLifecycleStatus.PENDING):
            raise ValueError("FRESH_EXPERIMENTAL_STATE_REQUIRED")
        self._units = plan_chapter_units(self._spans, max_chars=max_chapter_chars,
                                         split_long_chapters=split_long_chapters)
        self._split_long_chapters = split_long_chapters
        # Internal cursor tracks units; public chapter counts retain original chapters.
        self._chapters = [unit.chapter_index for unit in self._units]
        self._accepted = StoryStructure()
        self._max_chapter_chars = max_chapter_chars
        self._accepted_candidates: list[dict] = []
        self._receipts: list[dict] = []
        self._attempts: list[dict] = []
        self._review_receipts: list[dict] = []
        self._candidate: VS1AResult | None = None
        self._candidate_base: dict | None = None
        self._candidate_review_offset = 0
        self._error: str | None = None
        self._busy = False
        self._generation_result: MultiSceneResult | None = None
        self._generation_attempted = False
        self._generation_binding: dict | None = None
        self._context_receipts: list[dict] = []
        self._scene_metadata_reviews: list[dict] = []
        self._entity_identity_reviews: list[dict] = []
        self._entity_separation_reviews: list[dict] = []
        self._scene_partition_reviews: list[dict] = []
        self._scene_beat_reviews: list[dict] = []
        self._character_profile_reviews: list[dict] = []

    def snapshot(self) -> dict:
        index = len(self._receipts)
        status = ("RUNNING" if self._busy else "FAILED" if self._error else
                  "COMPLETE_ANALYSIS" if index == len(self._chapters) else
                  "WAITING_REVIEW" if self._candidate else "PENDING")
        candidate = self._candidate.model_dump(mode="json") if self._candidate else None
        value = {
            "run_id": self._state.run_id, "project_id": self._state.project_id,
            "source_sha256": fingerprint({"spans": [s.model_dump() for s in self._spans]}),
            "status": status,
            "accepted_chapters": sum(u.part_index == u.part_count - 1 for u in self._units[:index]),
            "chapter_count": len(set(self._chapters)),
            "current_chapter_index": self._chapters[index] if index < len(self._chapters) else None,
            "accepted_structure": self._accepted.model_dump(mode="json"),
            "candidate": candidate, "receipts": deepcopy(self._receipts), "error": self._error,
            "attempts": deepcopy(self._attempts),
            "review_receipts": deepcopy(self._review_receipts),
            "context_receipts": deepcopy(self._context_receipts),
            "publication_allowed": False, "durable_recovery_supported": False,
            "generation_outcome": self._generation_result.outcome if self._generation_result else None,
        }
        if self._split_long_chapters:
            value["analysis_units"] = {"version": UNIT_VERSION, "max_unit_chars": self._max_chapter_chars,
                "units": [unit.metadata(self._state.project_id) for unit in self._units],
                "accepted_units": index, "current_unit_index": index if index < len(self._units) else None}
        if self._require_structure_review:
            value["require_structure_review"] = True
        if self._scene_metadata_reviews:
            value["scene_metadata_reviews"] = deepcopy(self._scene_metadata_reviews)
        if self._entity_identity_reviews:
            value["entity_identity_reviews"] = deepcopy(self._entity_identity_reviews)
        if self._entity_separation_reviews:
            value["entity_separation_reviews"] = deepcopy(self._entity_separation_reviews)
        if self._scene_partition_reviews:
            value["scene_partition_reviews"] = deepcopy(self._scene_partition_reviews)
        if self._scene_beat_reviews:
            value["scene_beat_reviews"] = deepcopy(self._scene_beat_reviews)
        if self._character_profile_reviews:
            value["character_profile_reviews"] = deepcopy(self._character_profile_reviews)
        if self._source_checks_from_unit is not None:
            value["structure_source_checks"] = {
                "from_unit_index": self._source_checks_from_unit, "current": self._source_status()}
            value["structure_source_reviews"] = deepcopy(self._source_reviews)
        value["fingerprint"] = fingerprint(value)
        return value

    def _current_source(self) -> tuple[list[SourceSpan], str]:
        unit = self._units[len(self._receipts)]
        source = {s.id: s for s in self._spans}
        return ([source[sid].model_copy(deep=True) for sid in unit.source_span_ids],
                unit.chapter_id(self._state.project_id))

    def _context(self, provider: LLMProvider) -> ContextualAnalysisProvider | None:
        if not self._receipts:
            return None
        spans, _ = self._current_source()
        return ContextualAnalysisProvider(provider, build_chapter_context(
            self._accepted, self._spans, chapter_index=spans[0].chapter_index,
            before_paragraph_index=spans[0].paragraph_index if self._split_long_chapters else None))

    def enable_source_checks(self, *, expected_fingerprint: str) -> dict:
        if expected_fingerprint != self.snapshot()['fingerprint']:
            raise ValueError('STALE_SOURCE_CHECK_POLICY')
        if (self._busy or self._error or self._generation_attempted
                or len(self._receipts) == len(self._units)
                or self._source_checks_from_unit is not None
                or (self._candidate is not None and self._candidate.structure_review_snapshot is None)):
            raise ValueError('SOURCE_CHECKS_REQUIRE_UNATTRIBUTED_BOUNDARY')
        self._source_checks_from_unit = len(self._receipts)
        self._require_structure_review = True
        return self.snapshot()

    def _source_scope(self, index: int) -> list[SourceSpan]:
        allowed = {sid for unit in self._units[:index + 1] for sid in unit.source_span_ids}
        return [s for s in self._spans if s.id in allowed]

    def _require_current_source_policy(self) -> None:
        # Historical verification may reconstruct local decisions, but is never
        # authorization for new inference, unit acceptance or generation.
        if not self._restoring_checkpoint and self._source_check_version != SOURCE_CHECK_VERSION:
            raise ValueError('LEGACY_SOURCE_CHECKS_REQUIRE_INDEPENDENT_REVIEW')

    def _source_boundary(self) -> dict | None:
        return next((r for r in self._source_reviews if r['unit_index'] == len(self._receipts)), None)

    def _source_status(self) -> dict | None:
        if self._candidate is None or len(self._receipts) < self._source_checks_from_unit:
            return None
        record = self._source_boundary()
        review = self._candidate.structure_review_snapshot
        if review is None:
            if record is None:
                raise ValueError('MISSING_SOURCE_REVIEW_BOUNDARY')
            review = StructureReviewSnapshot.model_validate(record['snapshot'])
        context = source_review_context(review, self._source_scope(len(self._receipts)),
                                        version=self._source_check_version)
        context['reviewed'] = record is not None
        context['remaining_risk_ids'] = [] if record is not None else [r['id'] for r in context['report']['risks']]
        return context

    def _ensure_no_source_boundary(self) -> None:
        if self._source_boundary() is not None:
            raise ValueError('SOURCE_REVIEW_MUST_BE_LAST_STRUCTURE_REVIEW')

    def _validate_source_record(self, record: dict) -> StructureReviewSnapshot:
        index = record['unit_index']
        review = StructureReviewSnapshot.model_validate(record['snapshot'])
        unit = self._units[index]
        spans = {s.id: s for s in self._spans}
        if (review.project_id != self._state.project_id
                or review.chapter_id != unit.chapter_id(self._state.project_id)
                or review.source_spans != [spans[sid] for sid in unit.source_span_ids]):
            raise ValueError('SOURCE_REVIEW_OWNER_OR_SOURCE_MISMATCH')
        replay_source_risks(review, self._source_scope(index), record['receipt'],
                            version=self._source_check_version)
        return review

    def review_source_checks(self, *, expected_fingerprint: str, review: dict) -> dict:
        candidate = self._reviewable(expected_fingerprint)
        self._ensure_no_source_boundary()
        boundary = candidate.structure_review_snapshot
        if (self._source_checks_from_unit is None or self._error or boundary is None
                or candidate.pending_review_ids or candidate.structure_core.unresolved):
            raise ValueError('SOURCE_REVIEW_REQUIRES_READY_STRUCTURE')
        self._validate_entity_identity(candidate)
        receipt = review_source_risks(boundary, self._source_scope(len(self._receipts)), review,
                                     version=self._source_check_version)
        self._source_reviews.append({'unit_index': len(self._receipts),
            'snapshot': boundary.model_dump(mode='json'), 'receipt': receipt})
        return self.snapshot()

    def _check_source_gate(self, candidate: VS1AResult, *, capture: bool = False) -> None:
        if self._source_checks_from_unit is None or len(self._receipts) < self._source_checks_from_unit:
            return
        record = self._source_boundary()
        if record is None:
            review = candidate.structure_review_snapshot
            if review is None:
                raise ValueError('MISSING_SOURCE_REVIEW_BOUNDARY')
            context = source_review_context(review, self._source_scope(len(self._receipts)),
                                            version=self._source_check_version)
            if context['report']['risks']:
                raise ValueError('STRUCTURE_SOURCE_REVIEW_REQUIRED')
            if not capture:
                raise ValueError('MISSING_SOURCE_REVIEW_BOUNDARY')
            receipt = review_source_risks(review, self._source_scope(len(self._receipts)),
                {'context_sha256': context['context_sha256'], 'decisions': []},
                version=self._source_check_version)
            record = {'unit_index': len(self._receipts), 'snapshot': review.model_dump(mode='json'),
                      'receipt': receipt}
            self._source_reviews.append(record)
        boundary = self._validate_source_record(record)
        if (boundary.normalized() != candidate.structure_core
                or (candidate.structure_review_snapshot is not None and candidate.structure_review_snapshot != boundary)):
            raise ValueError('SOURCE_REVIEW_CORE_MISMATCH')

    async def analyze_next(self, provider: LLMProvider, *, retry: bool = False) -> dict:
        self._require_current_source_policy()
        if self._busy or self._candidate or len(self._receipts) == len(self._chapters):
            raise ValueError("NOT_READY_FOR_ANALYSIS")
        if self._error and not retry:
            raise ValueError("EXPLICIT_RETRY_REQUIRED")
        index = self._chapters[len(self._receipts)]
        chapter_spans, chapter_id = self._current_source()
        contextual = self._context(provider)
        self._busy = True
        self._error = None
        try:
            result = await run_vs1a(contextual or provider, chapter_spans, chapter_id=chapter_id,
                                    state=self._state.model_copy(deep=True), pause_structure_review=True,
                                    require_structure_review=self._require_structure_review)
            self._candidate = result.model_copy(deep=True)
            self._candidate_base = result.model_dump(mode="json")
            self._candidate_review_offset = len(self._review_receipts)
            self._attempts.append({"chapter_index": index, "status": "CANDIDATE_READY"})
        except asyncio.CancelledError:
            self._error = "ANALYSIS_CANCELLED"
            self._attempts.append({"chapter_index": index, "status": self._error})
            raise
        except Exception:
            self._error = "CHAPTER_ANALYSIS_FAILED"
            self._attempts.append({"chapter_index": index, "status": self._error})
            raise
        finally:
            if contextual:
                self._context_receipts.extend(deepcopy(contextual.receipts))
            self._busy = False
        return self.snapshot()

    async def generate_candidate(self, provider: LLMProvider, *, expected_fingerprint: str,
                                 target_format: str, retry: bool = False,
                                 narrative_reviews: dict | None = None,
                                 generation_key: str | None = None,
                                 resume_candidates: tuple[SingleSceneCandidate, ...] = (),
                                 save_scene: Callable[[SingleSceneCandidate], Awaitable[None]] | None = None,
                                 before_scene: Callable[[str], Awaitable[None]] | None = None) -> MultiSceneResult:
        """Reuse ADAPT → DERIVE → VERIFY on the fully mapped multi-chapter structure.

        Only the command runtime supplies fenced internal scene checkpoints.
        A failed scene never exposes a partial screenplay as a whole-run result.
        """
        self._require_current_source_policy()
        if self._busy or len(self._receipts) != len(self._chapters) or self._candidate is not None:
            raise ValueError("ALL_CHAPTERS_MUST_BE_ACCEPTED")
        if expected_fingerprint != self.snapshot()["fingerprint"]:
            raise ValueError("STALE_CHAPTER_DECISION")
        if self._generation_result and self._generation_result.outcome == "READY_CANDIDATE":
            raise ValueError("CANDIDATE_ALREADY_GENERATED")
        if self._generation_attempted and not retry:
            raise ValueError("EXPLICIT_RETRY_REQUIRED")
        if not isinstance(target_format, str) or not target_format.strip():
            raise ValueError("INVALID_TARGET_FORMAT")
        from packages.agent.narrative_layer_review import prepare_reviews
        reviews, review_bindings = prepare_reviews(self._accepted, self._spans, target_format, narrative_reviews)
        self._enforce_narrative_requirements(reviews)
        artifact_id = f"experimental-structure:{self._state.project_id}:{generation_key or expected_fingerprint}"
        state = self._state.model_copy(deep=True, update={
            "phase": Phase.ADAPT, "task": None, "lifecycle_status": RunLifecycleStatus.PENDING,
            "structure_artifact_id": artifact_id,
        })
        self._busy = True
        self._generation_attempted = True
        self._generation_binding = {"structure_artifact_id": artifact_id, "target_format": target_format}
        if reviews:
            self._generation_binding.update(narrative_reviews=reviews, narrative_bindings=review_bindings)
        self._generation_result = None
        self._error = None
        try:
            result = await execute_multi_scene(
                provider, self._accepted, self._spans, state=state,
                structure_artifact_id=artifact_id, target_format=target_format,
                resume_candidates=resume_candidates, save_scene=save_scene, before_scene=before_scene,
                narrative_reviews=reviews,
            )
            self._generation_result = deepcopy(result)
            if result.outcome != "READY_CANDIDATE":
                self._error = "CHAPTER_GENERATION_FAILED"
            self._attempts.append({"stage": "GENERATION", "status": result.outcome,
                                   "error_code": result.error_code})
            return result
        except asyncio.CancelledError:
            self._error = "GENERATION_CANCELLED"
            self._attempts.append({"stage": "GENERATION", "status": "CANCELLED"})
            raise
        except Exception:
            self._error = "CHAPTER_GENERATION_FAILED"
            self._attempts.append({"stage": "GENERATION", "status": "FAILED"})
            raise
        finally:
            self._busy = False

    def generation_key(self, target_format: str, profile: dict, narrative_reviews: dict | None = None) -> str:
        """Bind reusable scenes to immutable inputs, not changing failure/revision state.

        Bump the contract when generation/normalization/validation semantics change.
        Provider identity is an explicit non-secret allowlist, never its __dict__.
        """
        self._require_current_source_policy()
        from packages.agent.narrative_layer_review import prepare_reviews
        from packages.agent.quote_repair import CALL_VERSION
        from packages.agent.screenplay_content import CONTENT_CONTRACT
        from packages.agent.screenplay_normalization import EVIDENCE_NORMALIZATION_VERSION
        from packages.prompts import screenplay_generate_v0_1 as prompt

        reviews, bindings = prepare_reviews(self._accepted, self._spans, target_format, narrative_reviews)
        self._enforce_narrative_requirements(reviews)
        payload = {"contract": "chapter-scene-resume-v3", "content_contract": CONTENT_CONTRACT,
            "evidence_normalization": EVIDENCE_NORMALIZATION_VERSION,
            "prompt": [prompt.PROMPT_VERSION, prompt.SYSTEM_MESSAGE, CALL_VERSION],
            "state": self._state.model_dump(mode="json"),
            "structure": self._accepted.model_dump(mode="json"),
            "spans": [s.model_dump(mode="json") for s in self._spans],
            "target_format": target_format, "provider": profile}
        if bindings:
            payload["narrative_bindings"] = bindings
        return fingerprint(payload)

    def required_generation_reviews(self) -> dict:
        """Carry approved time annotations across local → project scene ID remapping."""
        from packages.agent.narrative_layer_review import narrative_context_fingerprint

        if len(self._receipts) != len(self._units):
            return {}
        reviews = {}
        for record in self._source_reviews:
            for decision in record["receipt"]["review"]["decisions"]:
                required = decision.get("required_narrative_review")
                if not required:
                    continue
                ids = [p["span_id"] for p in required["paragraphs"]]
                matches = [s for s in self._accepted.scenes if s.source_span_ids == ids]
                if len(matches) != 1:
                    raise ValueError("REQUIRED_NARRATIVE_SCENE_CHANGED")
                scene = matches[0]
                spans = [s for s in self._spans if s.id in ids]
                reviews[scene.id] = {**deepcopy(required),
                    "context_fingerprint": narrative_context_fingerprint(scene, spans)}
        self._enforce_narrative_requirements(reviews)
        return reviews

    def _enforce_narrative_requirements(self, reviews):
        from packages.agent.structure_source_review import enforce_narrative_requirements
        enforce_narrative_requirements(self._source_reviews, self._accepted, reviews)

    def _reviewable(self, expected_fingerprint: str) -> VS1AResult:
        if self._busy or self._candidate is None:
            raise ValueError("NO_REVIEWABLE_CANDIDATE")
        if self.snapshot()["fingerprint"] != expected_fingerprint:
            raise ValueError("STALE_CHAPTER_DECISION")
        return self._candidate

    def review_structure(self, *, expected_fingerprint: str, review_id: str | None = None,
                         alias: str | None = None, target_character_id: str | None = None,
                         mention_decision: dict | None = None) -> dict:
        candidate = self._reviewable(expected_fingerprint)
        self._ensure_no_source_boundary()
        snapshot = candidate.structure_review_snapshot
        if snapshot is None:
            raise ValueError("NO_STRUCTURE_REVIEW")
        extra = {}
        if mention_decision is not None:
            if any(x is not None for x in (review_id, alias, target_character_id)):
                raise ValueError("ONE_STRUCTURE_DECISION_REQUIRED")
            parsed = MentionDecision.model_validate(mention_decision)
            updated, cites = review_mention(snapshot, parsed, accepted=self._accepted, sources=self._spans)
            extra = {"mention_decision": parsed.model_dump(mode="json"), "citations": cites,
                     "original": snapshot.raw.model_dump(mode="json")}
        elif review_id is not None and alias is None and target_character_id is None:
            updated = confirm_structure_item(snapshot, expected_fingerprint=snapshot.fingerprint(),
                                             review_id=review_id)
        elif review_id is None and alias is not None and target_character_id is not None:
            updated = resolve_alias_conflict(snapshot, expected_fingerprint=snapshot.fingerprint(),
                                             alias=alias, target_character_id=target_character_id)
        else:
            raise ValueError("ONE_STRUCTURE_DECISION_REQUIRED")
        core = updated.normalized()
        # Keep this as a structure-review candidate until explicit attribution.
        self._candidate = candidate.model_copy(deep=True, update={
            "structure_review_snapshot": updated, "structure_core": core,
            "story_structure": core.structure, "pending_review_ids": core.pending_review_ids,
            "state": candidate.state.model_copy(deep=True, update={
                "pending_review_ids": core.pending_review_ids,
                "lifecycle_status": RunLifecycleStatus.WAITING_REVIEW if core.pending_review_ids
                else RunLifecycleStatus.PENDING,
            }),
        })
        self._review_receipts.append({"chapter_index": self._chapters[len(self._receipts)],
                                      "before": expected_fingerprint, "kind": "STRUCTURE",
                                      "review_id": review_id, "alias": alias,
                                      "target_character_id": target_character_id, **extra})
        return self.snapshot()

    def review_entity_identity(self, *, expected_fingerprint: str, decision: dict) -> dict:
        """Narrow first contract: one final identity issue per analysis unit.

        No inferred merges. Other pending causes remain blocked, and successful
        review still requires an explicit attribution command before acceptance.
        """
        candidate = self._reviewable(expected_fingerprint)
        self._ensure_no_source_boundary()
        if any(r["unit_index"] == len(self._receipts) for r in self._scene_partition_reviews):
            raise ValueError("ENTITY_REVIEW_MUST_PRECEDE_PARTITION")
        if any(r["unit_index"] == len(self._receipts) for r in self._entity_separation_reviews):
            raise ValueError("ENTITY_REVIEW_ALREADY_RECORDED")
        review = candidate.structure_review_snapshot
        if review is None:
            raise ValueError("NO_STRUCTURE_REVIEW")
        if any(r["unit_index"] == len(self._receipts) for r in self._entity_identity_reviews):
            raise ValueError("ENTITY_REVIEW_ALREADY_RECORDED")
        updated, receipt = resolve_entity_identity(
            review, accepted=self._accepted, source_spans=self._spans,
            decision=EntityIdentityDecision.model_validate(decision),
            expected_context_fingerprint=identity_context_fingerprint(
                review, accepted=self._accepted, source_spans=self._spans))
        core = updated.normalized()
        if core.pending_review_ids or core.unresolved:
            raise ValueError("OTHER_STRUCTURE_REVIEW_REQUIRED")
        self._candidate = candidate.model_copy(deep=True, update={
            "structure_review_snapshot": updated, "structure_core": core,
            "story_structure": core.structure, "pending_review_ids": [],
            "state": candidate.state.model_copy(deep=True, update={
                "pending_review_ids": [], "lifecycle_status": RunLifecycleStatus.PENDING}),
        })
        self._entity_identity_reviews.append({"unit_index": len(self._receipts), "receipt": receipt})
        # This durable receipt becomes the new boundary; earlier ordinary reviews
        # remain in history and are not replayed a second time against this base.
        self._candidate_base = self._candidate.model_dump(mode="json")
        self._candidate_review_offset = len(self._review_receipts)
        return self.snapshot()

    def review_entity_separation(self, *, expected_fingerprint: str, decision: dict) -> dict:
        """One final split per unit; explicit attribution and acceptance still required."""
        candidate = self._reviewable(expected_fingerprint)
        self._ensure_no_source_boundary()
        if any(r["unit_index"] == len(self._receipts) for r in self._scene_partition_reviews):
            raise ValueError("ENTITY_REVIEW_MUST_PRECEDE_PARTITION")
        review = candidate.structure_review_snapshot
        if review is None:
            raise ValueError("NO_STRUCTURE_REVIEW")
        if any(r["unit_index"] == len(self._receipts)
               for r in self._entity_identity_reviews + self._entity_separation_reviews):
            raise ValueError("ENTITY_REVIEW_ALREADY_RECORDED")
        spans, _ = self._current_source()
        updated, receipt = separate_entity(
            review, source_spans=spans, decision=EntitySeparationDecision.model_validate(decision),
            expected_fingerprint=review.fingerprint())
        core = updated.normalized()
        if core.pending_review_ids or core.unresolved:
            raise ValueError("OTHER_STRUCTURE_REVIEW_REQUIRED")
        self._candidate = candidate.model_copy(deep=True, update={
            "structure_review_snapshot": updated, "structure_core": core,
            "story_structure": core.structure, "pending_review_ids": [],
            "state": candidate.state.model_copy(deep=True, update={
                "pending_review_ids": [], "lifecycle_status": RunLifecycleStatus.PENDING}),
        })
        self._entity_separation_reviews.append({"unit_index": len(self._receipts), "receipt": receipt})
        self._candidate_base = self._candidate.model_dump(mode="json")
        self._candidate_review_offset = len(self._review_receipts)
        return self.snapshot()

    def review_scene_partition(self, *, expected_fingerprint: str, decision: dict) -> dict:
        """Partition before attribution only; prior identities remain chained evidence."""
        candidate = self._reviewable(expected_fingerprint)
        self._ensure_no_source_boundary()
        review = candidate.structure_review_snapshot
        if review is None or candidate.dialogue_results:
            raise ValueError("PARTITION_REQUIRES_PRE_ATTRIBUTION_REVIEW")
        self._validate_entity_identity(candidate)
        spans, _ = self._current_source()
        if (not any(r["unit_index"] == len(self._receipts) for r in
                    self._entity_identity_reviews + self._entity_separation_reviews + self._scene_partition_reviews)
                and review.version != 1):
            raise ValueError("PARTITION_REQUIRES_MODEL_OR_ENTITY_BOUNDARY")
        updated, receipt = partition_scene(
            review, source_spans=spans, decision=parse_partition_decision(decision),
            expected_fingerprint=review.fingerprint())
        core = updated.normalized()
        if core.pending_review_ids or core.unresolved:
            raise ValueError("OTHER_STRUCTURE_REVIEW_REQUIRED")
        self._candidate = candidate.model_copy(deep=True, update={
            "structure_review_snapshot": updated, "structure_core": core,
            "story_structure": core.structure, "pending_review_ids": [], "dialogue_results": [],
            "state": candidate.state.model_copy(deep=True, update={
                "pending_review_ids": [], "lifecycle_status": RunLifecycleStatus.PENDING}),
        })
        self._scene_partition_reviews.append({"unit_index": len(self._receipts), "receipt": receipt})
        self._candidate_base = self._candidate.model_dump(mode="json")
        self._candidate_review_offset = len(self._review_receipts)
        return self.snapshot()

    def _validate_entity_identity(self, candidate: VS1AResult) -> None:
        partitions = [r for r in self._scene_partition_reviews if r["unit_index"] == len(self._receipts)]
        target_core = candidate.structure_core
        target_review = candidate.structure_review_snapshot
        if partitions:
            spans, chapter_id = self._current_source()
            first = StructureReviewSnapshot.model_validate(partitions[0]["receipt"]["before"])
            if first.project_id != self._state.project_id or first.chapter_id != chapter_id:
                raise ValueError("PARTITION_OWNER_MISMATCH")
            if (not any(r["unit_index"] == len(self._receipts)
                        for r in self._entity_identity_reviews + self._entity_separation_reviews)
                    and first.version != 1):
                raise ValueError("PARTITION_ORIGIN_MISMATCH")
            after = first
            for record in partitions:
                after = replay_scene_partition(after, source_spans=spans, receipt=record["receipt"])
            if (after.normalized() != target_core or (target_review is not None and target_review != after)):
                raise ValueError("PARTITION_CORE_MISMATCH")
            # Identity receipts end where the first partition begins, not at the final core.
            target_core, target_review = first.normalized(), first
        for record in self._entity_separation_reviews:
            if record["unit_index"] != len(self._receipts):
                continue
            receipt = record["receipt"]
            if not isinstance(receipt, dict) or "before" not in receipt:
                raise ValueError("INVALID_SEPARATION_RECEIPT")
            before = StructureReviewSnapshot.model_validate(receipt["before"])
            spans, chapter_id = self._current_source()
            if before.project_id != self._state.project_id or before.chapter_id != chapter_id:
                raise ValueError("SEPARATION_REVIEW_OWNER_MISMATCH")
            after = replay_entity_separation(before, source_spans=spans, receipt=receipt)
            if (after.normalized() != target_core
                    or (target_review is not None and target_review != after)):
                raise ValueError("SEPARATION_REVIEW_CORE_MISMATCH")
        for record in self._entity_identity_reviews:
            if record["unit_index"] != len(self._receipts):
                continue
            receipt = record["receipt"]
            if not isinstance(receipt, dict) or set(receipt) != {
                    "version", "context_fingerprint", "before", "after_fingerprint",
                    "decision", "semantic_verification"}:
                raise ValueError("INVALID_ENTITY_RECEIPT")
            before = StructureReviewSnapshot.model_validate(receipt["before"])
            spans, chapter_id = self._current_source()
            if (before.project_id != self._state.project_id or before.chapter_id != chapter_id
                    or before.source_spans != spans):
                raise ValueError("ENTITY_REVIEW_OWNER_MISMATCH")
            after = replay_entity_identity(before, accepted=self._accepted,
                                           source_spans=self._spans, receipt=receipt)
            if (after.normalized() != target_core
                    or (target_review is not None and target_review != after)):
                raise ValueError("ENTITY_REVIEW_CORE_MISMATCH")

    async def continue_current(self, provider: LLMProvider, *, expected_fingerprint: str,
                               retry: bool = False) -> dict:
        self._require_current_source_policy()
        candidate = self._reviewable(expected_fingerprint)
        snapshot = candidate.structure_review_snapshot
        if snapshot is None and retry:
            # Explicit re-attribution after a content audit (e.g. missing lines).
            # Only the saved reviewed source boundary may be reused, and never
            # discard downstream decisions or accepted units.
            if (self._current_profile_review() is not None
                    or len(self._review_receipts) != self._candidate_review_offset
                    or self._generation_attempted):
                raise ValueError('ATTRIBUTION_RETRY_HAS_DOWNSTREAM_REVIEWS')
            boundary = self._source_boundary()
            snapshot = self._validate_source_record(boundary) if boundary is not None else None
            if snapshot is None or snapshot.normalized() != candidate.structure_core:
                raise ValueError('ATTRIBUTION_RETRY_REQUIRES_REVIEWED_SOURCE_BOUNDARY')
        if snapshot is None or snapshot.normalized().pending_review_ids or snapshot.normalized().unresolved:
            raise ValueError("STRUCTURE_NOT_READY")
        self._validate_entity_identity(candidate)
        if self._error and not retry:
            raise ValueError("EXPLICIT_RETRY_REQUIRED")
        self._check_source_gate(candidate, capture=True)
        index = self._chapters[len(self._receipts)]
        contextual = self._context(provider)
        self._busy = True
        self._error = None
        try:
            result = await continue_structure_analysis(contextual or provider, snapshot,
                                                        state=self._state.model_copy(deep=True))
            result.call_traces = [*candidate.call_traces, *result.call_traces]
            self._candidate = result.model_copy(deep=True)
            self._candidate_base = result.model_dump(mode="json")
            self._candidate_review_offset = len(self._review_receipts)
            self._attempts.append({"chapter_index": index, "status": "ATTRIBUTION_READY"})
        except asyncio.CancelledError:
            self._error = "ATTRIBUTION_CANCELLED"
            self._attempts.append({"chapter_index": index, "status": self._error})
            raise
        except Exception:
            self._error = "CHAPTER_ATTRIBUTION_FAILED"
            self._attempts.append({"chapter_index": index, "status": self._error})
            raise
        finally:
            if contextual:
                self._context_receipts.extend(deepcopy(contextual.receipts))
            self._busy = False
        return self.snapshot()

    def replay_saved_attribution(self, *, expected_fingerprint: str, replay: dict) -> dict:
        """Offline import bound to local source and, after unit 0, accepted context."""
        candidate = self._reviewable(expected_fingerprint)
        if self._error or self._generation_attempted:
            raise ValueError("SAVED_ATTRIBUTION_REQUIRES_FRESH_FIRST_UNIT_BOUNDARY")
        self._validate_entity_identity(candidate)
        parsed = AttributionReplay.model_validate(replay)
        self._validate_attribution_unit_context(parsed)
        result = replay_attribution(candidate, self._current_source()[0], parsed)
        self._check_source_gate(candidate, capture=True)
        self._candidate = result
        self._candidate_base = result.model_dump(mode="json")
        self._candidate_review_offset = len(self._review_receipts)
        self._attempts.append({"chapter_index": self._chapters[len(self._receipts)],
                               "status": "OFFLINE_ATTRIBUTION_REPLAY_READY"})
        return self.snapshot()

    def saved_attribution_unit_context(self) -> dict | None:
        """Detached source/prefix binding for explicit captures, never model authority."""
        if not self._receipts:
            return None
        if len(self._receipts) >= len(self._units):
            raise ValueError('NO_CURRENT_CHAPTER')
        spans, _ = self._current_source()
        return {'version': 1, 'project_id': self._state.project_id, 'run_id': self._state.run_id,
            'source_artifact_id': self._state.source_artifact_id, 'source_sha256': self.snapshot()['source_sha256'],
            'unit_index': len(self._receipts),
            'accepted_structure_sha256': fingerprint(self._accepted.model_dump(mode='json')),
            'prior_chapter_context': build_chapter_context(self._accepted, self._spans,
                chapter_index=spans[0].chapter_index,
                before_paragraph_index=spans[0].paragraph_index if self._split_long_chapters else None)}

    def _validate_attribution_unit_context(self, replay: AttributionReplay) -> None:
        actual = replay.unit_context.model_dump(mode='json') if replay.unit_context is not None else None
        if actual != self.saved_attribution_unit_context():
            raise ValueError('SAVED_ATTRIBUTION_ACCEPTED_PREFIX_CONTEXT_CHANGED')

    def _validate_saved_attribution(self, candidate: VS1AResult) -> None:
        if candidate.attribution_replay is not None:
            self._validate_attribution_unit_context(candidate.attribution_replay)
        validate_saved_attribution(candidate, self._current_source()[0])

    def review_dialogue(self, *, expected_fingerprint: str, review_id: str, decision_id: str,
                        expected_speaker_id: str | None,
                        correction: ReassignSpeakerCorrectionRule | None = None) -> dict:
        candidate = self._reviewable(expected_fingerprint)
        if self._current_profile_review() is not None:
            raise ValueError("PROFILE_REVIEW_MUST_BE_LAST_LOCAL_REVIEW")
        if candidate.structure_review_snapshot or candidate.story_structure is None:
            raise ValueError("ATTRIBUTION_REQUIRED")
        review_state, review_story = candidate.state, candidate.story_structure
        if correction is not None and review_id not in candidate.pending_review_ids:
            # Confidence is not correctness. An explicit correction may reopen a
            # completed local line, but never silently confirm/rewrite other lines.
            from packages.domain import ReviewStatus
            if self._error or self._generation_attempted:
                raise ValueError('CORRECTION_REQUIRES_IDLE_LOCAL_CANDIDATE')
            review_story = candidate.story_structure.model_copy(deep=True)
            lines = [line for line in review_story.dialogues if line.id == review_id]
            if len(lines) != 1 or lines[0].speaker_id != expected_speaker_id:
                raise ValueError('CORRECTION_LINE_OR_SPEAKER_CHANGED')
            if correction.payload.to_character_id == expected_speaker_id:
                raise ValueError('EXPLICIT_SPEAKER_CHANGE_REQUIRED')
            lines[0].review_status = ReviewStatus.PENDING
            review_state = candidate.state.model_copy(deep=True, update={
                'phase': Phase.REVIEW, 'lifecycle_status': RunLifecycleStatus.WAITING_REVIEW,
                'pending_review_ids': [*candidate.state.pending_review_ids, review_id]})
        accepted = accept_dialogue_review(
            review_state, review_story, review_id=review_id,
            decision_id=decision_id, expected_speaker_id=expected_speaker_id, correction=correction,
        )
        self._candidate = candidate.model_copy(deep=True, update={
            "story_structure": accepted.structure, "state": accepted.state,
            "pending_review_ids": accepted.state.pending_review_ids,
            "final_phase": accepted.state.phase,
        })
        self._review_receipts.append({"chapter_index": self._chapters[len(self._receipts)],
                                      "before": expected_fingerprint, "kind": "DIALOGUE",
                                      "review_id": review_id, "decision_id": decision_id,
                                      "expected_speaker_id": expected_speaker_id,
                                      "correction": correction.model_dump(mode="json") if correction else None})
        return self.snapshot()

    def review_scene_metadata(self, *, expected_fingerprint: str, decision: dict) -> dict:
        candidate = self._reviewable(expected_fingerprint)
        if self._current_profile_review() is not None:
            raise ValueError("PROFILE_REVIEW_MUST_BE_LAST_LOCAL_REVIEW")
        if (candidate.structure_review_snapshot or candidate.story_structure is None
                or candidate.pending_review_ids or candidate.structure_core.pending_review_ids
                or candidate.structure_core.unresolved):
            raise ValueError("LOCAL_REVIEW_REQUIRED")
        parsed = parse_metadata_decision(decision)
        story, before = apply_metadata_decision(candidate.story_structure, parsed,
            current_spans=self._current_source()[0],
            previous=self._accepted.scenes[-1] if self._accepted.scenes else None, all_spans=self._spans)
        self._candidate = candidate.model_copy(deep=True, update={"story_structure": story})
        self._scene_metadata_reviews.append({"unit_index": len(self._receipts),
            "decision": parsed.model_dump(mode="json"), "before_value": before})
        return self.snapshot()

    def review_dialogue_form(self, *, expected_fingerprint: str, decision: dict) -> dict:
        """Retain a recalled/written quote without forcing it into current speech.

        This is explicit editorial judgment. It neither deletes source words nor
        picks a voiceover; raw attribution and confidence remain in the history.
        """
        from packages.agent.dialogue_form_review import (
            DialogueFormDecision,
            apply_non_spoken_reference,
        )
        parsed = DialogueFormDecision.model_validate(decision)
        candidate = self._reviewable(expected_fingerprint)
        if (self._error or self._generation_attempted or self._current_profile_review() is not None
                or candidate.structure_review_snapshot or candidate.story_structure is None):
            raise ValueError('FORM_REVIEW_REQUIRES_ATTRIBUTED_LOCAL_CANDIDATE')
        if parsed.decision_id in candidate.state.correction_rule_ids:
            raise ValueError('FORM_DECISION_ALREADY_APPLIED')
        story = candidate.story_structure.model_copy(deep=True)
        matches = [i for i, d in enumerate(story.dialogues) if d.id == parsed.review_id]
        if len(matches) != 1:
            raise ValueError('FORM_REVIEW_LINE_CHANGED')
        line = apply_non_spoken_reference(story.dialogues[matches[0]], self._current_source()[0], parsed)
        story.dialogues[matches[0]] = line
        story = StoryStructure.model_validate(story.model_dump(mode='json'))
        pending = [x for x in candidate.state.pending_review_ids if x != line.id]
        state = candidate.state.model_copy(deep=True, update={
            'pending_review_ids': pending, 'correction_rule_ids': [*candidate.state.correction_rule_ids, parsed.decision_id],
            'phase': Phase.REVIEW if pending else Phase.ADAPT, 'task': None,
            'lifecycle_status': RunLifecycleStatus.WAITING_REVIEW if pending else RunLifecycleStatus.PENDING})
        self._candidate = candidate.model_copy(deep=True, update={'story_structure': story,
            'state': state, 'pending_review_ids': pending, 'final_phase': state.phase})
        self._review_receipts.append({'chapter_index': self._chapters[len(self._receipts)],
            'before': expected_fingerprint, 'kind': 'DIALOGUE_FORM', 'decision': parsed.model_dump(mode='json')})
        return self.snapshot()

    def review_dialogue_source_text(self, *, expected_fingerprint: str, decision: dict) -> dict:
        """Restore source punctuation with provenance; never clear a review gate."""
        from packages.agent.dialogue_source_text_review import (
            DialogueSourceTextDecision,
            restore_source_punctuation,
        )
        parsed = DialogueSourceTextDecision.model_validate(decision)
        candidate = self._reviewable(expected_fingerprint)
        if (self._error or self._generation_attempted or self._current_profile_review() is not None
                or candidate.structure_review_snapshot or candidate.story_structure is None):
            raise ValueError('SOURCE_TEXT_REQUIRES_ATTRIBUTED_LOCAL_CANDIDATE')
        if parsed.decision_id in candidate.state.correction_rule_ids:
            raise ValueError('SOURCE_TEXT_DECISION_ALREADY_APPLIED')
        story = candidate.story_structure.model_copy(deep=True)
        matches = [i for i, line in enumerate(story.dialogues) if line.id == parsed.review_id]
        if len(matches) != 1:
            raise ValueError('SOURCE_TEXT_LINE_CHANGED')
        index = matches[0]
        story.dialogues[index] = restore_source_punctuation(
            story.dialogues[index], self._current_source()[0], parsed)
        story = StoryStructure.model_validate(story.model_dump(mode='json'))
        state = candidate.state.model_copy(deep=True, update={
            'correction_rule_ids': [*candidate.state.correction_rule_ids, parsed.decision_id]})
        self._candidate = candidate.model_copy(deep=True, update={'story_structure': story, 'state': state})
        self._review_receipts.append({'chapter_index': self._chapters[len(self._receipts)],
            'before': expected_fingerprint, 'kind': 'DIALOGUE_SOURCE_TEXT',
            'decision': parsed.model_dump(mode='json')})
        return self.snapshot()

    def local_review_bindings(self) -> dict | None:
        from packages.agent.character_profile_review import profile_context

        candidate = self._candidate
        if not candidate or candidate.structure_review_snapshot or not candidate.story_structure:
            return None
        story = candidate.story_structure
        return {"line_sha256": {d.id: fingerprint(d.model_dump(mode="json")) for d in story.dialogues},
                "profile_sha256": profile_context(story, self._current_source()[0]),
                "profile_locked": self._current_profile_review() is not None}

    def review_missing_excerpt(self, *, expected_fingerprint: str, decision: dict) -> dict:
        from packages.agent.dialogue_source_text_review import (
            MissingExcerptDecision,
            insert_excerpt,
        )

        parsed = MissingExcerptDecision.model_validate(decision)
        candidate = self._reviewable(expected_fingerprint)
        if (self._error or self._generation_attempted or self._current_profile_review() is not None
                or candidate.structure_review_snapshot or candidate.story_structure is None
                or parsed.decision_id in candidate.state.correction_rule_ids):
            raise ValueError("EXCERPT_REQUIRES_ATTRIBUTED_LOCAL_CANDIDATE")
        story = insert_excerpt(candidate.story_structure, self._current_source()[0], parsed)
        state = candidate.state.model_copy(deep=True, update={
            "correction_rule_ids": [*candidate.state.correction_rule_ids, parsed.decision_id]})
        self._candidate = candidate.model_copy(deep=True, update={"story_structure": story, "state": state})
        self._review_receipts.append({"chapter_index": self._chapters[len(self._receipts)],
            "before": expected_fingerprint, "kind": "MISSING_EXCERPT", "decision": parsed.model_dump(mode="json")})
        return self.snapshot()

    def _current_profile_review(self) -> dict | None:
        return next((r["receipt"] for r in self._character_profile_reviews
                     if r["unit_index"] == len(self._receipts)), None)

    def review_character_profiles(self, *, expected_fingerprint: str, review: dict) -> dict:
        candidate = self._reviewable(expected_fingerprint)
        if (self._error or self._generation_attempted or candidate.structure_review_snapshot
                or candidate.story_structure is None or candidate.pending_review_ids
                or candidate.structure_core.pending_review_ids or candidate.structure_core.unresolved
                or len(candidate.dialogue_results) != len(candidate.story_structure.scenes)):
            raise ValueError("PROFILE_REQUIRES_COMPLETE_LOCAL_REVIEW")
        if self._current_profile_review() is not None:
            raise ValueError("PROFILE_ALREADY_REVIEWED")
        self._validate_entity_identity(candidate)
        self._validate_saved_attribution(candidate)
        self._validate_character_profiles(candidate)
        revised, receipt = apply_profile_review(candidate.story_structure, self._current_source()[0], review)
        self._candidate = candidate.model_copy(deep=True, update={"story_structure": revised})
        self._character_profile_reviews.append({"unit_index": len(self._receipts), "receipt": receipt})
        return self.snapshot()

    def _validate_character_profiles(self, candidate: VS1AResult) -> None:
        if candidate.story_structure is None:
            return
        original = candidate.story_structure.model_copy(deep=True)
        original.characters = [c.model_copy(deep=True) for c in candidate.structure_core.structure.characters]
        receipt = self._current_profile_review()
        expected = (replay_profile_review(original, self._current_source()[0], receipt)
                    if receipt is not None else original)
        if expected != candidate.story_structure:
            raise ValueError("UNRECORDED_CHARACTER_PROFILE_CHANGE")

    def review_scene_beat(self, *, expected_fingerprint: str, decision: dict) -> dict:
        from packages.agent.scene_beat_review import SceneBeatDecision, apply_beat_decision

        if expected_fingerprint != self.snapshot()["fingerprint"]:
            raise ValueError("STALE_BEAT_REVIEW")
        if (self._busy or self._error or self._candidate is not None or self._generation_attempted
                or len(self._receipts) != len(self._chapters)):
            raise ValueError("BEAT_REVIEW_REQUIRES_COMPLETE_UNGENERATED_ANALYSIS")
        parsed = SceneBeatDecision.model_validate(decision)
        before = fingerprint(self._accepted.model_dump(mode="json"))
        revised = apply_beat_decision(self._accepted, self._spans, parsed)
        receipt = {"decision": parsed.model_dump(mode="json"), "before_structure_sha256": before,
                   "after_structure_sha256": fingerprint(revised.model_dump(mode="json"))}
        self._accepted = revised
        self._scene_beat_reviews.append(receipt)
        return self.snapshot()

    def accept_current(self, decisions: dict[str, str | None], *, expected_fingerprint: str) -> dict:
        self._require_current_source_policy()
        candidate = self._reviewable(expected_fingerprint)
        self._validate_entity_identity(candidate)
        self._check_source_gate(candidate)
        self._validate_saved_attribution(candidate)
        self._validate_character_profiles(candidate)
        for record in self._entity_identity_reviews:
            if record["unit_index"] == len(self._receipts):
                decision = record["receipt"]["decision"]
                if decisions.get(decision["local_character_id"]) != decision["target_character_id"]:
                    raise ValueError("ENTITY_IDENTITY_DECISION_MISMATCH")
        if (candidate.pending_review_ids or candidate.structure_core.pending_review_ids
                or candidate.structure_core.unresolved or candidate.structure_review_snapshot
                or candidate.story_structure is None):
            raise ValueError("LOCAL_REVIEW_REQUIRED")
        spans, chapter_id = self._current_source()
        merged, maps = reconcile_chapter(
            self._accepted, candidate.story_structure, project_id=self._state.project_id,
            chapter_id=chapter_id, source_spans=spans,
            decisions=decisions,
        )
        receipt = {"chapter_id": chapter_id, "candidate_fingerprint": expected_fingerprint,
                   "decisions": dict(decisions), "id_maps": maps}
        self._accepted = merged
        self._accepted_candidates.append(candidate.model_dump(mode="json"))
        self._receipts.append(receipt)
        self._candidate = None
        self._candidate_base = None
        self._candidate_review_offset = len(self._review_receipts)
        return self.snapshot()

    def checkpoint(self) -> dict:
        """Export an idle analysis/review checkpoint, never in-flight generation.

        Review decisions are replayed on restore. The checksum detects corruption;
        it is not authentication.
        """
        if self._busy or (self._generation_attempted and self._generation_binding is None):
            raise ValueError("CHAPTER_BOUNDARY_REQUIRED")
        payload = {
            "version": 2, "state": self._state.model_dump(mode="json"),
            "spans": [s.model_dump(mode="json") for s in self._spans],
            "max_chapter_chars": self._max_chapter_chars,
            "accepted_candidates": deepcopy(self._accepted_candidates),
            "candidate_base": deepcopy(self._candidate_base),
            "candidate_review_offset": self._candidate_review_offset,
            "snapshot": self.snapshot(),
        }
        if self._generation_attempted:
            payload.update(version=3, generation={"binding": deepcopy(self._generation_binding),
                "result": self.generation_result()})
        if self._split_long_chapters:
            payload.update(version=4, segmentation=UNIT_VERSION,
                           generation=payload.get("generation"))
        if self._scene_metadata_reviews:
            payload.update(version=5, segmentation=UNIT_VERSION if self._split_long_chapters else None,
                           generation=payload.get("generation"))
        if self._entity_identity_reviews:
            payload.update(version=6, segmentation=UNIT_VERSION if self._split_long_chapters else None,
                           generation=payload.get("generation"))
        if self._scene_beat_reviews:
            payload.update(version=7, segmentation=UNIT_VERSION if self._split_long_chapters else None,
                           generation=payload.get("generation"))
        if self._entity_separation_reviews:
            payload.update(version=8, segmentation=UNIT_VERSION if self._split_long_chapters else None,
                           generation=payload.get("generation"))
        if self._scene_partition_reviews:
            payload.update(version=9, segmentation=UNIT_VERSION if self._split_long_chapters else None,
                           generation=payload.get("generation"))
        if self._require_structure_review:
            payload.update(version=10, require_structure_review=True,
                           segmentation=UNIT_VERSION if self._split_long_chapters else None,
                           generation=payload.get("generation"))
        if self._character_profile_reviews:
            payload.update(version=11, require_structure_review=self._require_structure_review,
                           segmentation=UNIT_VERSION if self._split_long_chapters else None,
                           generation=payload.get("generation"))
        if self._source_checks_from_unit is not None:
            payload.update(version=12, require_structure_review=True,
                           source_checks_from_unit=self._source_checks_from_unit,
                           segmentation=UNIT_VERSION if self._split_long_chapters else None,
                           generation=payload.get("generation"))
        return {"payload": payload, "sha256": fingerprint(payload)}

    def generation_result(self) -> dict | None:
        """Return a detached experimental result, never a published artifact."""
        if self._generation_result is None:
            return None
        return TypeAdapter(MultiSceneResult).dump_python(self._generation_result, mode="json")

    def narrative_output_review(self) -> dict | None:
        """Rebuild a read-only review packet, never upgrade generation/publication status."""
        from packages.agent.narrative_output_review import build_output_review

        binding = self._generation_binding or {}
        reviews = binding.get("narrative_reviews", {})
        result = self._generation_result
        if not reviews or result is None or result.candidate is None:
            return None
        outputs = {s.source_scene_id: s for s in result.candidate.screenplay.scenes}
        return {"status": "REQUIRES_CONTENT_REVIEW", "publication_allowed": False,
            "unannotated_scene_ids": [s.id for s in self._accepted.scenes if s.id not in reviews],
            "scenes": [build_output_review(scene,
                [s for s in self._spans if s.id in scene.source_span_ids], reviews[scene.id], outputs[scene.id])
                for scene in self._accepted.scenes if scene.id in reviews]}

    def _restore_generation(self, generation: dict) -> None:
        if (len(self._receipts) != len(self._chapters) or self._candidate is not None
                or set(generation) != {"binding", "result"}):
            raise ValueError("INVALID_GENERATION_CHECKPOINT")
        binding = generation["binding"]
        if (not isinstance(binding, dict) or set(binding) not in (
                {"structure_artifact_id", "target_format"},
                {"structure_artifact_id", "target_format", "narrative_reviews", "narrative_bindings"})
                or not isinstance(binding["target_format"], str) or not binding["target_format"].strip()
                or not isinstance(binding["structure_artifact_id"], str)
                or not binding["structure_artifact_id"].startswith(f"experimental-structure:{self._state.project_id}:")):
            raise ValueError("INVALID_GENERATION_BINDING")
        if "narrative_reviews" in binding:
            from packages.agent.narrative_layer_review import prepare_reviews
            reviews, bindings = prepare_reviews(self._accepted, self._spans,
                binding["target_format"], binding["narrative_reviews"])
            if not reviews or bindings != binding["narrative_bindings"]:
                raise ValueError("NARRATIVE_GENERATION_BINDING_MISMATCH")
        self._enforce_narrative_requirements(binding.get('narrative_reviews'))
        self._generation_binding = deepcopy(binding)
        self._generation_attempted = True
        raw = generation["result"]
        if raw is None:
            if self._error not in {"GENERATION_CANCELLED", "CHAPTER_GENERATION_FAILED"}:
                raise ValueError("MISSING_GENERATION_RESULT")
            return
        result = TypeAdapter(MultiSceneResult).validate_python(raw)
        state = self._state.model_copy(deep=True, update={"phase": Phase.ADAPT, "task": None,
            "lifecycle_status": RunLifecycleStatus.PENDING,
            "structure_artifact_id": binding["structure_artifact_id"]})
        plan = build_multi_scene_plan(self._accepted, self._spans, state=state,
                                      structure_artifact_id=binding["structure_artifact_id"])
        if result.plan != plan or result.logical_calls < 0:
            raise ValueError("GENERATION_PLAN_MISMATCH")
        if result.outcome == "READY_CANDIDATE":
            candidate = result.candidate
            if (candidate is None or candidate.plan != plan
                    or candidate.source_artifact_id != self._state.source_artifact_id
                    or candidate.target_format != binding["target_format"]
                    or candidate.screenplay.project_id != self._state.project_id
                    or candidate.screenplay.id != f"screenplay:{self._state.project_id}:{self._state.run_id}"
                    or result.verified_scene_ids != tuple(item.scene_id for item in plan.scenes)
                    or result.failed_scene_id is not None or result.error_code is not None or self._error):
                raise ValueError("GENERATION_OWNER_MISMATCH")
            if tuple(scene.source_scene_id for scene in candidate.screenplay.scenes) != result.verified_scene_ids:
                raise ValueError("GENERATION_SCENES_MISMATCH")
            for scene in self._accepted.scenes:
                review = binding.get("narrative_reviews", {}).get(scene.id, {})
                if review.get("presentation"):
                    from packages.agent.narrative_layer_review import validate_narrative_review
                    from packages.agent.narrative_presentation import validate_presentation

                    output = next(s for s in candidate.screenplay.scenes if s.source_scene_id == scene.id)
                    validate_presentation(output, validate_narrative_review(scene,
                        [s for s in self._spans if s.id in scene.source_span_ids], review))
            speakers = dict.fromkeys(block.speaker_id for scene in candidate.screenplay.scenes
                                     for block in scene.blocks if block.block_type is ScreenplayBlockType.DIALOGUE)
            books = tuple(derive_rolebook(candidate.screenplay, speaker) for speaker in speakers)
            report = _validate(self._accepted, self._spans, candidate.screenplay, list(candidate.rolebooks))
            if books != candidate.rolebooks or not report.passed or report != candidate.validation:
                raise ValueError("GENERATION_VALIDATION_MISMATCH")
        elif result.candidate is not None or self._error != "CHAPTER_GENERATION_FAILED":
            raise ValueError("FAILED_GENERATION_HAS_CANDIDATE")
        self._generation_result = result

    @classmethod
    def from_checkpoint(cls, checkpoint: dict) -> ChapterAnalysisSession:
        """Revalidate and rebuild identity mappings without any model calls."""
        checkpoint = deepcopy(checkpoint)
        if set(checkpoint) != {"payload", "sha256"}:
            raise ValueError("INVALID_CHECKPOINT")
        payload = checkpoint["payload"]
        if fingerprint(payload) != checkpoint["sha256"]:
            raise ValueError("CHECKPOINT_CHECKSUM_MISMATCH")
        version = payload.get("version")
        keys = {"version", "state", "spans", "max_chapter_chars", "accepted_candidates", "snapshot"}
        if version in (2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12):
            keys |= {"candidate_base", "candidate_review_offset"}
        if version in (3, 4, 5, 6, 7, 8, 9, 10, 11, 12):
            keys.add("generation")
        if version in (4, 5, 6, 7, 8, 9, 10, 11, 12):
            keys.add("segmentation")
            if payload.get("segmentation") not in ((UNIT_VERSION, None) if version >= 5 else (UNIT_VERSION,)):
                raise ValueError("UNSUPPORTED_SEGMENTATION_VERSION")
        if version in (10, 11, 12):
            keys.add("require_structure_review")
            if (type(payload.get("require_structure_review")) is not bool
                    or (version == 10 and payload["require_structure_review"] is not True)):
                raise ValueError("INVALID_STRUCTURE_REVIEW_POLICY")
        if version == 12:
            keys.add('source_checks_from_unit')
            if payload.get('require_structure_review') is not True:
                raise ValueError('SOURCE_CHECKS_REQUIRE_STRUCTURE_FIRST')
        if set(payload) != keys or type(version) is not int or version not in (1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12):
            raise ValueError("UNSUPPORTED_CHECKPOINT")
        restored = cls([SourceSpan.model_validate(s) for s in payload["spans"]],
                       state=AgentState.model_validate(payload["state"]),
                       max_chapter_chars=payload["max_chapter_chars"],
                       split_long_chapters=payload.get("segmentation") == UNIT_VERSION,
                       require_structure_review=payload.get("require_structure_review", False))
        snapshot = payload["snapshot"]
        restored._restoring_checkpoint = True
        if version == 12:
            start = payload['source_checks_from_unit']
            records = snapshot.get('structure_source_reviews')
            if (type(start) is not int or not 0 <= start <= len(snapshot['receipts'])
                    or start >= len(restored._units) or not isinstance(records, list)
                    or any(not isinstance(r, dict) or set(r) != {'unit_index', 'snapshot', 'receipt'}
                           or type(r['unit_index']) is not int
                           or not start <= r['unit_index'] <= len(snapshot['receipts'])
                           or r['unit_index'] >= len(restored._units) for r in records)
                    or [r['unit_index'] for r in records] != sorted({r['unit_index'] for r in records})):
                raise ValueError('INVALID_SOURCE_REVIEW_HISTORY')
            restored._source_checks_from_unit = start
            restored._source_reviews = deepcopy(records)
            current = snapshot.get('structure_source_checks', {}).get('current')
            versions = set()
            if current is not None:
                versions.add(current['report']['version'])
            # Completed units have no current report. Recover the version from
            # the full, source-bound receipt, never from a timestamp or heuristic.
            for record in records:
                matches = []
                for policy in SUPPORTED_VERSIONS:
                    try:
                        replay_source_risks(record['snapshot'], restored._source_scope(record['unit_index']),
                                            record['receipt'], version=policy)
                    except ValueError:
                        continue
                    matches.append(policy)
                if len(matches) != 1:
                    raise ValueError('SOURCE_RISK_RECEIPT_MISMATCH')
                versions.add(matches[0])
            if len(versions) > 1 or versions - set(SUPPORTED_VERSIONS):
                raise ValueError('UNSUPPORTED_OR_MIXED_SOURCE_CHECK_VERSION')
            restored._source_check_version = next(iter(versions), SOURCE_CHECK_VERSION)
            for record in records:
                restored._validate_source_record(record)
        entity_reviews = snapshot.get("entity_identity_reviews", [])
        if (not isinstance(entity_reviews, list) or (version not in (7, 8, 9, 10, 11, 12) and bool(entity_reviews) != (version == 6))
                or any(not isinstance(r, dict) or set(r) != {"unit_index", "receipt"}
                       or type(r["unit_index"]) is not int
                       or not 0 <= r["unit_index"] <= len(snapshot["receipts"])
                       or r["unit_index"] >= len(restored._units) for r in entity_reviews)
                or [r["unit_index"] for r in entity_reviews] != sorted({r["unit_index"] for r in entity_reviews})):
            raise ValueError("INVALID_ENTITY_REVIEW_HISTORY")
        restored._entity_identity_reviews = deepcopy(entity_reviews)
        separations = snapshot.get("entity_separation_reviews", [])
        if (not isinstance(separations, list) or (version not in (9, 10, 11, 12) and bool(separations) != (version == 8))
                or any(not isinstance(r, dict) or set(r) != {"unit_index", "receipt"}
                       or type(r["unit_index"]) is not int
                       or not 0 <= r["unit_index"] <= len(snapshot["receipts"])
                       or r["unit_index"] >= len(restored._units) for r in separations)
                or [r["unit_index"] for r in separations] != sorted({r["unit_index"] for r in separations})
                or {r["unit_index"] for r in separations}.intersection(r["unit_index"] for r in entity_reviews)):
            raise ValueError("INVALID_SEPARATION_HISTORY")
        restored._entity_separation_reviews = deepcopy(separations)
        partitions = snapshot.get("scene_partition_reviews", [])
        if (not isinstance(partitions, list) or (version not in (10, 11, 12) and bool(partitions) != (version == 9))
                or any(not isinstance(r, dict) or set(r) != {"unit_index", "receipt"}
                       or type(r["unit_index"]) is not int
                       or not 0 <= r["unit_index"] <= len(snapshot["receipts"])
                       or r["unit_index"] >= len(restored._units)
                       or not isinstance(r["receipt"], dict) or "before" not in r["receipt"]
                       for r in partitions)
                or [r["unit_index"] for r in partitions] != sorted(r["unit_index"] for r in partitions)):
            raise ValueError("INVALID_PARTITION_HISTORY")
        restored._scene_partition_reviews = deepcopy(partitions)
        metadata_reviews = snapshot.get("scene_metadata_reviews", [])
        if (not isinstance(metadata_reviews, list)
                or (version not in (6, 7, 8, 9, 10, 11, 12) and bool(metadata_reviews) != (version == 5))
                or any(not isinstance(r, dict) or set(r) != {"unit_index", "decision", "before_value"}
                       or type(r["unit_index"]) is not int or r["unit_index"] < 0 for r in metadata_reviews)
                or [r["unit_index"] for r in metadata_reviews] != sorted(r["unit_index"] for r in metadata_reviews)):
            raise ValueError("INVALID_METADATA_REVIEW_HISTORY")

        def replay_metadata():
            for record in metadata_reviews:
                if record["unit_index"] == len(restored._receipts):
                    restored.review_scene_metadata(expected_fingerprint=restored.snapshot()["fingerprint"],
                                                   decision=record["decision"])
                    if restored._scene_metadata_reviews[-1] != record:
                        raise ValueError("INVALID_METADATA_REVIEW_RECEIPT")

        profile_reviews = snapshot.get("character_profile_reviews", [])
        if (not isinstance(profile_reviews, list) or (version != 12 and bool(profile_reviews) != (version == 11))
                or any(not isinstance(r, dict) or set(r) != {"unit_index", "receipt"}
                       or type(r["unit_index"]) is not int
                       or not 0 <= r["unit_index"] <= len(snapshot["receipts"])
                       or r["unit_index"] >= len(restored._units) for r in profile_reviews)
                or [r["unit_index"] for r in profile_reviews] != sorted({r["unit_index"] for r in profile_reviews})):
            raise ValueError("INVALID_PROFILE_REVIEW_HISTORY")

        def replay_profiles():
            for record in profile_reviews:
                if record["unit_index"] == len(restored._receipts):
                    restored.review_character_profiles(expected_fingerprint=restored.snapshot()["fingerprint"],
                                                       review=record["receipt"]["review"])
                    if restored._character_profile_reviews[-1] != record:
                        raise ValueError("INVALID_PROFILE_REVIEW_RECEIPT")

        candidates = payload["accepted_candidates"]
        if len(candidates) != len(snapshot["receipts"]) or len(candidates) > len(restored._chapters):
            raise ValueError("INVALID_CHECKPOINT_RECEIPTS")
        for raw, receipt in zip(candidates, snapshot["receipts"], strict=True):
            restored._candidate = VS1AResult.model_validate(raw)
            if (restored._candidate.state.run_id != restored._state.run_id
                    or restored._candidate.state.project_id != restored._state.project_id
                    or restored._candidate.state.source_artifact_id != restored._state.source_artifact_id):
                raise ValueError("CHECKPOINT_OWNER_MISMATCH")
            has_metadata = any(r["unit_index"] == len(restored._receipts) for r in metadata_reviews)
            has_profiles = any(r["unit_index"] == len(restored._receipts) for r in profile_reviews)
            if has_metadata or has_profiles:
                # Core retains original model metadata; replay explicit overrides
                # rather than trusting the final accepted story or checksum alone.
                original = restored._candidate.model_copy(deep=True)
                if original.story_structure is None:
                    raise ValueError("METADATA_ACCEPTED_STATE_MISMATCH")
                if has_metadata:
                    restored._candidate.story_structure.scenes = [
                        s.model_copy(deep=True) for s in original.structure_core.structure.scenes]
                if has_profiles:
                    restored._candidate.story_structure.characters = [
                        c.model_copy(deep=True) for c in original.structure_core.structure.characters]
                replay_metadata()
                replay_profiles()
                if restored._candidate != original:
                    raise ValueError("METADATA_ACCEPTED_STATE_MISMATCH")
            if (not has_metadata and restored._candidate.story_structure is not None
                  and restored._candidate.story_structure.scenes != restored._candidate.structure_core.structure.scenes):
                raise ValueError("UNRECORDED_SCENE_METADATA_CHANGE")
            restored.accept_current(receipt["decisions"],
                                    expected_fingerprint=restored.snapshot()["fingerprint"])
            actual = restored._receipts[-1]
            if (actual["chapter_id"] != receipt["chapter_id"]
                    or actual["id_maps"] != receipt["id_maps"]):
                raise ValueError("CHECKPOINT_MAPPING_MISMATCH")
            restored._receipts[-1] = deepcopy(receipt)
        restored._attempts = deepcopy(snapshot["attempts"])
        restored._review_receipts = deepcopy(snapshot["review_receipts"])
        restored._context_receipts = deepcopy(snapshot["context_receipts"])
        restored._error = snapshot["error"]
        if version in (2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12):
            offset = payload["candidate_review_offset"]
            if type(offset) is not int or not 0 <= offset <= len(restored._review_receipts):
                raise ValueError("INVALID_REVIEW_OFFSET")
            # Even an accepted/no-candidate boundary retains this cursor. Dropping
            # it preserves the snapshot but changes the next exported checkpoint.
            restored._candidate_review_offset = offset
        if version in (2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12) and payload["candidate_base"] is not None:
            base = VS1AResult.model_validate(payload["candidate_base"])
            restored._validate_review_base(base)
            restored._validate_entity_identity(base)
            offset = payload["candidate_review_offset"]
            decisions = deepcopy(restored._review_receipts[offset:])
            restored._review_receipts = restored._review_receipts[:offset]
            restored._candidate = base
            restored._candidate_base = deepcopy(payload["candidate_base"])
            restored._candidate_review_offset = offset
            for decision in decisions:
                if decision["chapter_index"] != restored._chapters[len(restored._receipts)]:
                    raise ValueError("REVIEW_CHAPTER_MISMATCH")
                expected = restored.snapshot()["fingerprint"]
                if decision["kind"] == "STRUCTURE":
                    # Source review was recorded AFTER these confirmations. Do
                    # not install that later boundary ahead of historical replay.
                    # Receipts were validated above; the rebuilt core must still
                    # match the source boundary at the final gate below.
                    source_records = restored._source_reviews
                    restored._source_reviews = [r for r in source_records
                        if r['unit_index'] != len(restored._receipts)]
                    try:
                        restored.review_structure(expected_fingerprint=restored.snapshot()['fingerprint'],
                            review_id=decision["review_id"], alias=decision["alias"],
                            target_character_id=decision["target_character_id"],
                            mention_decision=decision.get("mention_decision"))
                    finally:
                        restored._source_reviews = source_records
                elif decision["kind"] == "DIALOGUE":
                    correction = decision["correction"]
                    restored.review_dialogue(expected_fingerprint=expected,
                        review_id=decision["review_id"], decision_id=decision["decision_id"],
                        expected_speaker_id=decision["expected_speaker_id"],
                        correction=ReassignSpeakerCorrectionRule.model_validate(correction) if correction else None)
                elif decision['kind'] == 'DIALOGUE_FORM':
                    restored.review_dialogue_form(expected_fingerprint=expected, decision=decision['decision'])
                elif decision['kind'] == 'MISSING_EXCERPT':
                    restored.review_missing_excerpt(expected_fingerprint=expected, decision=decision['decision'])
                elif decision['kind'] == 'DIALOGUE_SOURCE_TEXT':
                    restored.review_dialogue_source_text(expected_fingerprint=expected, decision=decision['decision'])
                else:
                    raise ValueError("INVALID_REVIEW_KIND")
                replayed = restored._review_receipts[-1]
                replayed["before"] = decision["before"]
                if replayed != decision:
                    raise ValueError("INVALID_REVIEW_RECEIPT")
            replay_metadata()
            replay_profiles()
        if restored._scene_metadata_reviews != metadata_reviews:
            raise ValueError("INVALID_METADATA_REVIEW_HISTORY")
        if restored._character_profile_reviews != profile_reviews:
            raise ValueError("INVALID_PROFILE_REVIEW_HISTORY")
        if any(r["unit_index"] == len(restored._receipts) for r in entity_reviews + separations + partitions) and restored._candidate is None:
            raise ValueError("MISSING_ENTITY_REVIEW_CANDIDATE")
        beat_reviews = snapshot.get("scene_beat_reviews", [])
        if not isinstance(beat_reviews, list) or (version not in (8, 9, 10, 11, 12) and bool(beat_reviews) != (version == 7)):
            raise ValueError("INVALID_BEAT_REVIEW_HISTORY")
        saved_error = restored._error
        restored._error = None
        for record in beat_reviews:
            if not isinstance(record, dict) or "decision" not in record:
                raise ValueError("INVALID_BEAT_REVIEW_RECEIPT")
            restored.review_scene_beat(expected_fingerprint=restored.snapshot()["fingerprint"],
                                       decision=record["decision"])
            if restored._scene_beat_reviews[-1] != record:
                raise ValueError("INVALID_BEAT_REVIEW_RECEIPT")
        restored._error = saved_error
        if (restored._source_checks_from_unit is not None and restored._candidate is not None
                and (restored._source_boundary() is not None or restored._candidate.structure_review_snapshot is None)):
            restored._check_source_gate(restored._candidate)
        if version == 3 or (version in (4, 5, 6, 7, 8, 9, 10, 11, 12) and payload["generation"] is not None):
            restored._restore_generation(payload["generation"])
        if restored.snapshot() != snapshot:
            raise ValueError("CHECKPOINT_STATE_MISMATCH")
        restored._restoring_checkpoint = False
        return restored

    def _validate_review_base(self, candidate: VS1AResult) -> None:
        """Bind the pre-decision candidate to this run and local source chapter."""
        if len(self._receipts) >= len(self._chapters):
            raise ValueError("NO_CURRENT_CHAPTER")
        if (candidate.state.run_id != self._state.run_id
                or candidate.state.project_id != self._state.project_id
                or candidate.state.source_artifact_id != self._state.source_artifact_id):
            raise ValueError("CHECKPOINT_OWNER_MISMATCH")
        spans, chapter_id = self._current_source()
        core = candidate.structure_core
        self._validate_saved_attribution(candidate)
        review = candidate.structure_review_snapshot
        if review:
            if (review.source_spans != spans or review.chapter_id != chapter_id
                    or review.project_id != self._state.project_id
                    or review.normalized() != core or candidate.dialogue_results):
                raise ValueError("INVALID_STRUCTURE_REVIEW_BASE")
            story = core.structure
            pending = core.pending_review_ids
        else:
            story = assemble_story_structure(core, candidate.dialogue_results)
            pending = list(dict.fromkeys([*core.pending_review_ids,
                *(item for result in candidate.dialogue_results for item in result.pending_review_ids)]))
        if (story != candidate.story_structure or candidate.pending_review_ids != pending
                or candidate.state.pending_review_ids != pending):
            raise ValueError("INVALID_REVIEW_BASE")
        if (any(scene.chapter_id != chapter_id for scene in story.scenes)
                or [sid for scene in story.scenes for sid in scene.source_span_ids] != [s.id for s in spans]):
            raise ValueError("CHECKPOINT_CHAPTER_SOURCE_MISMATCH")
