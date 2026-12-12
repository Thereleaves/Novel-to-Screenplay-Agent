"""Explicit experimental commands with durable exclusion and automatic saves.

No automatic next chapter or publication. Generation saves candidates only. Completed
request replay returns its historical result, not the latest run snapshot.
An abrupt process death or failed commit leaves a blocking claim: never silently
repeat a potentially billed model request. This is not exactly-once execution.
"""
from __future__ import annotations

import asyncio
import json

from packages.agent.vs1a import VS1AExecutionError
from packages.domain import ReassignSpeakerCorrectionRule
from packages.infra.llm import LLMProvider, scene_resume_profile
from packages.storage.chapter_checkpoints import ChapterCheckpointStore


class ChapterRuntime:
    def __init__(self, store: ChapterCheckpointStore):
        self.store = store

    async def execute(self, *, project_id: str, run_id: str, source_sha256: str,
                      expected_revision: int, request_id: str, action: str,
                      arguments: dict | None = None, provider: LLMProvider | None = None) -> dict:
        allowed = {
            "analyze": {"retry"}, "continue": {"retry"},
            "review_structure": {"review_id", "alias", "target_character_id", "mention_decision"},
            "review_dialogue": {"review_id", "decision_id", "expected_speaker_id", "correction"},
            "review_dialogue_source_text": {"decision"},
            "review_missing_excerpt": {"decision"},
            "review_dialogue_form": {"decision"},
            "review_scene_metadata": {"decision"},
            "review_character_profiles": {"review"},
            "enable_source_checks": set(),
            "review_source_checks": {"review"},
            "replay_saved_attribution": {"replay"},
            "review_entity_identity": {"decision"},
            "review_entity_separation": {"decision"},
            "review_scene_partition": {"decision"},
            "review_scene_beat": {"decision"},
            "accept": {"decisions"},
            "generate": {"target_format", "retry", "narrative_reviews"},
        }
        # Copy JSON command before the first await; callers cannot mutate a claim.
        args = json.loads(json.dumps(arguments if arguments is not None else {}, allow_nan=False))
        if action not in allowed or not isinstance(args, dict) or not set(args) <= allowed[action]:
            raise ValueError("INVALID_CHAPTER_COMMAND")
        if "retry" in args and type(args["retry"]) is not bool:
            raise ValueError("INVALID_RETRY_FLAG")
        if action == "generate" and (not isinstance(args.get("target_format"), str)
                                      or not args["target_format"].strip() or len(args["target_format"]) > 100):
            raise ValueError("INVALID_TARGET_FORMAT")
        if action in {"analyze", "continue", "generate"} and provider is None:
            raise ValueError("PROVIDER_REQUIRED")
        # Validate persisted input before claiming. Once claimed, reload under
        # exclusion so a concurrent writer cannot supply a stale local session.
        self.store.load(project_id=project_id, run_id=run_id, expected_source_sha256=source_sha256)
        token, replay = self.store.claim(project_id=project_id, run_id=run_id,
            expected_source_sha256=source_sha256, expected_revision=expected_revision,
            request_id=request_id, command={"action": action, "arguments": args})
        if replay is not None:
            return replay
        session, revision = self.store.load(project_id=project_id, run_id=run_id,
                                            expected_source_sha256=source_sha256)
        if revision != expected_revision:
            raise ValueError("CHECKPOINT_REVISION_CONFLICT")
        expected = session.snapshot()["fingerprint"]
        status = "SUCCEEDED"
        try:
            if action == "analyze":
                await session.analyze_next(provider, **args)
            elif action == "continue":
                await session.continue_current(provider, expected_fingerprint=expected, **args)
            elif action == "review_structure":
                session.review_structure(expected_fingerprint=expected, **args)
            elif action == "review_dialogue":
                if args.get("correction") is not None:
                    args["correction"] = ReassignSpeakerCorrectionRule.model_validate(args["correction"])
                session.review_dialogue(expected_fingerprint=expected, **args)
            elif action == "review_scene_metadata":
                session.review_scene_metadata(expected_fingerprint=expected, **args)
            elif action == "review_dialogue_source_text":
                session.review_dialogue_source_text(expected_fingerprint=expected, **args)
            elif action == "review_missing_excerpt":
                session.review_missing_excerpt(expected_fingerprint=expected, **args)
            elif action == "review_dialogue_form":
                session.review_dialogue_form(expected_fingerprint=expected, **args)
            elif action == "review_character_profiles":
                session.review_character_profiles(expected_fingerprint=expected, **args)
            elif action == "enable_source_checks":
                session.enable_source_checks(expected_fingerprint=expected, **args)
            elif action == "review_source_checks":
                session.review_source_checks(expected_fingerprint=expected, **args)
            elif action == "replay_saved_attribution":
                session.replay_saved_attribution(expected_fingerprint=expected, **args)
            elif action == "review_entity_identity":
                session.review_entity_identity(expected_fingerprint=expected, **args)
            elif action == "review_entity_separation":
                session.review_entity_separation(expected_fingerprint=expected, **args)
            elif action == "review_scene_partition":
                session.review_scene_partition(expected_fingerprint=expected, **args)
            elif action == "review_scene_beat":
                session.review_scene_beat(expected_fingerprint=expected, **args)
            elif action == "generate":
                # Opaque adapters get a per-attempt key: never reuse across unknown
                # model configurations. Explicit profiles contain no credentials.
                profile = scene_resume_profile(provider)
                key = session.generation_key(args["target_format"], profile or {"unidentified_attempt": token},
                                             args.get("narrative_reviews"))
                claim = {"project_id": project_id, "run_id": run_id, "source_sha256": source_sha256,
                         "expected_revision": revision, "request_id": request_id, "token": token}
                cached = self.store.scene_candidates(generation_key=key, **claim)
                position = len(cached)

                async def save_scene(candidate):
                    nonlocal position
                    if scene_resume_profile(provider) != profile:
                        raise ValueError("GENERATION_PROFILE_CHANGED")
                    self.store.save_scene(candidate, generation_key=key, position=position, **claim)
                    position += 1

                async def fence(_scene_id):
                    if scene_resume_profile(provider) != profile:
                        raise ValueError("GENERATION_PROFILE_CHANGED")
                    self.store.fence_execution(**claim)

                result = await session.generate_candidate(provider, expected_fingerprint=expected,
                    generation_key=key, resume_candidates=cached, save_scene=save_scene, before_scene=fence, **args)
                if result.outcome != "READY_CANDIDATE":
                    status = "FAILED"
            else:
                session.accept_current(expected_fingerprint=expected, **args)
        except asyncio.CancelledError:
            self.store.finish(session, expected_revision=revision, request_id=request_id,
                              token=token, status="CANCELLED")
            raise
        except (ValueError, TypeError, VS1AExecutionError):
            # Persist the safe session failure code, not source/model exception
            # text. Replay returns the same FAILED receipt without another call.
            status = "FAILED"
        return self.store.finish(session, expected_revision=revision, request_id=request_id,
                                  token=token, status=status)
