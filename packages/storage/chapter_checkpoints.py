"""Opt-in experimental SQLite checkpoint store, separate from published artifacts.

No production database initialization. ChapterRuntime saves safe transitions and
verified private scenes under durable command claims. Direct session callers must
save explicitly; uncheckpointed work is lost on restart. Request replay and claims
do not guarantee exactly-once external model calls. Files contain source text and
require private storage.
"""
from __future__ import annotations

import json
import sqlite3
import uuid
from pathlib import Path

from packages.agent.chapter_analysis import ChapterAnalysisSession, fingerprint
from packages.agent.single_scene_execution import SingleSceneCandidate


class ChapterCheckpointStore:
    def __init__(self, path: Path, *, read_only: bool = False):
        self.path = Path(path)
        self.read_only = read_only
        if read_only:
            if not self.path.is_file():
                raise ValueError("CHECKPOINT_DATABASE_NOT_FOUND")
            return
        with self._connect() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS chapter_checkpoints (
                project TEXT NOT NULL, run TEXT NOT NULL, revision INTEGER NOT NULL,
                source TEXT NOT NULL, payload TEXT NOT NULL,
                PRIMARY KEY(project, run))""")
            db.execute("""CREATE TABLE IF NOT EXISTS chapter_checkpoint_requests (
                project TEXT NOT NULL, run TEXT NOT NULL, request TEXT NOT NULL,
                digest TEXT NOT NULL, expected INTEGER NOT NULL, revision INTEGER NOT NULL,
                PRIMARY KEY(project, run, request))""")
            db.execute("""CREATE TABLE IF NOT EXISTS chapter_commands (
                project TEXT NOT NULL, run TEXT NOT NULL, request TEXT NOT NULL,
                digest TEXT NOT NULL, token TEXT NOT NULL, status TEXT NOT NULL,
                result TEXT, PRIMARY KEY(project, run, request))""")
            db.execute("""CREATE UNIQUE INDEX IF NOT EXISTS chapter_active_command
                ON chapter_commands(project, run) WHERE status='RUNNING'""")
            db.execute("""CREATE TABLE IF NOT EXISTS chapter_recoveries (
                project TEXT NOT NULL, run TEXT NOT NULL, request TEXT NOT NULL,
                digest TEXT NOT NULL, result TEXT NOT NULL,
                PRIMARY KEY(project, run, request))""")
            db.execute("""CREATE TABLE IF NOT EXISTS chapter_scene_checkpoints (
                project TEXT NOT NULL, run TEXT NOT NULL, generation TEXT NOT NULL,
                position INTEGER NOT NULL, scene TEXT NOT NULL, payload TEXT NOT NULL, digest TEXT NOT NULL,
                PRIMARY KEY(project, run, generation, position),
                UNIQUE(project, run, generation, scene))""")

    def _connect(self):
        if self.read_only:
            return sqlite3.connect(self.path.resolve().as_uri() + "?mode=ro", uri=True, timeout=10)
        return sqlite3.connect(self.path, timeout=10)

    def save(self, session: ChapterAnalysisSession, *, expected_revision: int,
             request_id: str) -> int:
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            return self._save(db, session, expected_revision=expected_revision, request_id=request_id)

    def _save(self, db, session, *, expected_revision, request_id, token=None):
        if type(expected_revision) is not int or expected_revision < 0 or not request_id.strip():
            raise ValueError("INVALID_SAVE_REQUEST")
        checkpoint = session.checkpoint()
        # Rebuild before storing, rather than trusting mutable internal state.
        snapshot = ChapterAnalysisSession.from_checkpoint(checkpoint).snapshot()
        owner = (snapshot["project_id"], snapshot["run_id"])
        digest = fingerprint(checkpoint)
        active = db.execute("SELECT token FROM chapter_commands WHERE project=? AND run=? "
                            "AND status='RUNNING'", owner).fetchone()
        if (active and active[0] != token) or (token and not active):
            raise ValueError("CHAPTER_EXECUTION_BUSY")
        prior = db.execute("SELECT digest, expected, revision FROM chapter_checkpoint_requests "
                           "WHERE project=? AND run=? AND request=?", (*owner, request_id)).fetchone()
        if prior:
            if prior[:2] != (digest, expected_revision):
                raise ValueError("IDEMPOTENCY_CONFLICT")
            return prior[2]
        current = db.execute("SELECT revision, source FROM chapter_checkpoints "
                             "WHERE project=? AND run=?", owner).fetchone()
        if (current[0] if current else 0) != expected_revision:
            raise ValueError("CHECKPOINT_REVISION_CONFLICT")
        if current and current[1] != snapshot["source_sha256"]:
            raise ValueError("CHECKPOINT_SOURCE_MISMATCH")
        revision = expected_revision + 1
        db.execute("INSERT INTO chapter_checkpoints VALUES (?, ?, ?, ?, ?) "
                   "ON CONFLICT(project, run) DO UPDATE SET revision=excluded.revision, "
                   "payload=excluded.payload",
                   (*owner, revision, snapshot["source_sha256"], json.dumps(checkpoint, ensure_ascii=False)))
        db.execute("INSERT INTO chapter_checkpoint_requests VALUES (?, ?, ?, ?, ?, ?)",
                   (*owner, request_id, digest, expected_revision, revision))
        return revision

    def claim(self, *, project_id: str, run_id: str, expected_source_sha256: str,
              expected_revision: int, request_id: str, command: dict) -> tuple[str | None, dict | None]:
        """Durable exclusive claim. Never expires or steals a live/unknown worker.

        After process death RUNNING remains blocked for operator reconciliation;
        no automatic retry can safely promise exactly-once paid model execution.
        """
        if type(expected_revision) is not int or expected_revision < 1 or not request_id.strip():
            raise ValueError("INVALID_COMMAND_REQUEST")
        digest = fingerprint({"source": expected_source_sha256, "revision": expected_revision,
                              "command": command})
        owner = (project_id, run_id)
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            prior = db.execute("SELECT digest, status, result FROM chapter_commands "
                               "WHERE project=? AND run=? AND request=?", (*owner, request_id)).fetchone()
            if prior:
                if prior[0] != digest:
                    raise ValueError("COMMAND_IDEMPOTENCY_CONFLICT")
                if prior[1] == "RUNNING":
                    raise ValueError("CHAPTER_EXECUTION_BUSY")
                return None, json.loads(prior[2])
            if db.execute("SELECT 1 FROM chapter_commands WHERE project=? AND run=? "
                          "AND status='RUNNING'", owner).fetchone():
                raise ValueError("CHAPTER_EXECUTION_BUSY")
            row = db.execute("SELECT revision, source FROM chapter_checkpoints "
                             "WHERE project=? AND run=?", owner).fetchone()
            if row is None or row[0] != expected_revision:
                raise ValueError("CHECKPOINT_REVISION_CONFLICT")
            if row[1] != expected_source_sha256:
                raise ValueError("CHECKPOINT_SOURCE_MISMATCH")
            token = uuid.uuid4().hex
            db.execute("INSERT INTO chapter_commands VALUES (?, ?, ?, ?, ?, 'RUNNING', NULL)",
                       (*owner, request_id, digest, token))
            return token, None

    def finish(self, session: ChapterAnalysisSession, *, expected_revision: int,
               request_id: str, token: str, status: str) -> dict:
        if status not in {"SUCCEEDED", "FAILED", "CANCELLED"}:
            raise ValueError("INVALID_COMMAND_STATUS")
        snapshot = session.snapshot()
        owner = (snapshot["project_id"], snapshot["run_id"])
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT token, status FROM chapter_commands WHERE project=? AND run=? "
                             "AND request=?", (*owner, request_id)).fetchone()
            if row != (token, "RUNNING"):
                raise ValueError("STALE_EXECUTION_TOKEN")
            revision = self._save(db, session, expected_revision=expected_revision,
                                  request_id=f"execution:{token}", token=token)
            result = {"status": status, "revision": revision, "snapshot": snapshot}
            db.execute("UPDATE chapter_commands SET status=?, result=? WHERE project=? AND run=? AND request=?",
                       (status, json.dumps(result, ensure_ascii=False), *owner, request_id))
            return result

    def load(self, *, project_id: str, run_id: str,
             expected_source_sha256: str) -> tuple[ChapterAnalysisSession, int]:
        with self._connect() as db:
            return self._load(db, project_id, run_id, expected_source_sha256)

    def _assert_execution(self, db, *, project_id, run_id, source_sha256,
                          expected_revision, request_id, token):
        row = db.execute("SELECT token, status FROM chapter_commands WHERE project=? AND run=? AND request=?",
                         (project_id, run_id, request_id)).fetchone()
        if row != (token, "RUNNING"):
            raise ValueError("STALE_EXECUTION_TOKEN")
        current = db.execute("SELECT revision, source FROM chapter_checkpoints WHERE project=? AND run=?",
                             (project_id, run_id)).fetchone()
        if current != (expected_revision, source_sha256):
            raise ValueError("CHECKPOINT_REVISION_CONFLICT")

    def fence_execution(self, **claim) -> None:
        with self._connect() as db:
            db.execute("BEGIN")
            self._assert_execution(db, **claim)

    def scene_candidates(self, *, generation_key: str, **claim) -> tuple[SingleSceneCandidate, ...]:
        """Internal only. HTTP never returns partial scene payloads."""
        with self._connect() as db:
            db.execute("BEGIN")
            self._assert_execution(db, **claim)
            return self._scene_candidates(db, claim["project_id"], claim["run_id"], generation_key)

    def _scene_candidates(self, db, project, run, generation):
        # Historical read-only databases must not be migrated just for inspection.
        if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='chapter_scene_checkpoints'").fetchone():
            return ()
        rows = db.execute("SELECT position, scene, payload, digest FROM chapter_scene_checkpoints "
                          "WHERE project=? AND run=? AND generation=? ORDER BY position",
                          (project, run, generation)).fetchall()
        candidates = []
        for index, (position, scene, payload, digest) in enumerate(rows):
            raw = json.loads(payload)
            if (position != index or fingerprint(raw) != digest
                    or raw.get("scene_id") != scene or raw.get("run_id") != run
                    or raw.get("screenplay", {}).get("project_id") != project):
                raise ValueError("SCENE_CHECKPOINT_CORRUPT")
            candidates.append(SingleSceneCandidate.model_validate(raw))
        return tuple(candidates)

    def save_scene(self, candidate: SingleSceneCandidate, *, generation_key: str, position: int, **claim) -> None:
        """Append a verified private scene under the same durable command claim.

        Scene saves deliberately do not advance the public checkpoint revision;
        the owning command remains RUNNING and fences other commands until finish.
        A lost claim/failed transaction must stop execution, never publish or skip.
        """
        candidate = SingleSceneCandidate.model_validate(candidate.model_dump())
        if (candidate.run_id != claim["run_id"] or candidate.screenplay.project_id != claim["project_id"]
                or candidate.structure_artifact_id != f"experimental-structure:{claim['project_id']}:{generation_key}"):
            raise ValueError("SCENE_CHECKPOINT_BINDING_MISMATCH")
        raw = candidate.model_dump(mode="json")
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            self._assert_execution(db, **claim)
            prior = self._scene_candidates(db, claim["project_id"], claim["run_id"], generation_key)
            if type(position) is not int or position != len(prior) or candidate.scene_id in {s.scene_id for s in prior}:
                raise ValueError("SCENE_CHECKPOINT_ORDER_CONFLICT")
            db.execute("INSERT INTO chapter_scene_checkpoints VALUES (?, ?, ?, ?, ?, ?, ?)",
                       (claim["project_id"], claim["run_id"], generation_key, position, candidate.scene_id,
                        json.dumps(raw, ensure_ascii=False), fingerprint(raw)))

    def scene_progress(self, session: ChapterAnalysisSession, *, expected_revision: int,
                       profile: dict | None) -> dict:
        """Counts only, not an authorization to resume or a playable partial artifact."""
        checkpoint = session.checkpoint()["payload"]
        snapshot = checkpoint["snapshot"]
        binding = (checkpoint.get("generation") or {}).get("binding", {})
        target = binding.get("target_format", "short_drama")
        total = len(snapshot["accepted_structure"]["scenes"])
        count = 0
        with self._connect() as db:
            db.execute("BEGIN")
            _, revision = self._load(db, snapshot["project_id"], snapshot["run_id"], snapshot["source_sha256"])
            if revision != expected_revision:
                raise ValueError("CHECKPOINT_REVISION_CONFLICT")
            # After a crash, saved scenes may predate the first generation receipt.
            if profile is not None and snapshot["accepted_chapters"] == snapshot["chapter_count"]:
                reviews = binding.get("narrative_reviews") or session.required_generation_reviews()
                key = session.generation_key(target, profile, reviews or None)
                count = len(self._scene_candidates(db, snapshot["project_id"], snapshot["run_id"], key))
        if count > total:
            raise ValueError("SCENE_CHECKPOINT_CORRUPT")
        return {"profile_known": profile is not None, "cached_scene_count": count,
                "total_scene_count": total, "publication_allowed": False,
                "automatic_retry_allowed": False}

    def _load(self, db, project_id, run_id, expected_source_sha256):
        row = db.execute("SELECT revision, source, payload FROM chapter_checkpoints "
                         "WHERE project=? AND run=?", (project_id, run_id)).fetchone()
        if row is None:
            raise ValueError("CHECKPOINT_NOT_FOUND")
        if row[1] != expected_source_sha256:
            raise ValueError("CHECKPOINT_SOURCE_MISMATCH")
        restored = ChapterAnalysisSession.from_checkpoint(json.loads(row[2]))
        snapshot = restored.snapshot()
        if (snapshot["project_id"], snapshot["run_id"], snapshot["source_sha256"]) != (
                project_id, run_id, expected_source_sha256):
            raise ValueError("CHECKPOINT_OWNER_MISMATCH")
        return restored, row[0]

    def diagnose(self, *, project_id: str, run_id: str, expected_source_sha256: str) -> dict:
        """Read a consistent diagnostic without source text or execution tokens.

        RUNNING means a durable claim exists, not that its worker is alive.
        The fingerprint is an optimistic concurrency guard, not authorization.
        """
        with self._connect() as db:
            db.execute("BEGIN")
            return self._diagnose(db, project_id, run_id, expected_source_sha256)

    def _diagnose(self, db, project_id, run_id, source):
        session, revision = self._load(db, project_id, run_id, source)
        snapshot = session.snapshot()
        active = db.execute("SELECT request, digest FROM chapter_commands "
                            "WHERE project=? AND run=? AND status='RUNNING'",
                            (project_id, run_id)).fetchone()
        result = {
            "project_id": project_id, "run_id": run_id, "source_sha256": source,
            "revision": revision, "checkpoint_fingerprint": snapshot["fingerprint"],
            "checkpoint_status": snapshot["status"], "accepted_chapters": snapshot["accepted_chapters"],
            "active_request": {"request_id": active[0], "command_sha256": active[1]} if active else None,
            "execution_state": "CLAIMED" if active else "IDLE",
            "worker_liveness": "UNKNOWN", "automatic_retry_allowed": False,
        }
        result["fingerprint"] = fingerprint(result)
        return result

    def recover_interrupted(self, *, project_id: str, run_id: str, expected_source_sha256: str,
                            expected_diagnostic_fingerprint: str, recovery_request_id: str,
                            operator: str, reason: str, worker_stopped: bool,
                            accept_unknown_call_outcome: bool) -> dict:
        """Operator-only abandonment, NOT resumption or cancellation of a worker.

        Caller must independently stop/verify the worker and acknowledge that
        external calls may already have been billed. These assertions are audited,
        not programmatically verified. Never expose this method to public HTTP
        without authorization. No Provider call or artifact publication occurs.
        """
        if (worker_stopped is not True or accept_unknown_call_outcome is not True
                or not isinstance(operator, str) or not operator.strip()
                or not isinstance(reason, str) or not reason.strip()
                or not isinstance(recovery_request_id, str) or not recovery_request_id.strip()
                or len(operator) > 200 or len(reason) > 2000):
            raise ValueError("EXPLICIT_RECOVERY_ACKNOWLEDGEMENT_REQUIRED")
        request = {"source": expected_source_sha256, "diagnostic": expected_diagnostic_fingerprint,
                   "operator": operator, "reason": reason, "worker_stopped": True,
                   "accept_unknown_call_outcome": True}
        digest = fingerprint(request)
        owner = (project_id, run_id)
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            prior = db.execute("SELECT digest, result FROM chapter_recoveries "
                               "WHERE project=? AND run=? AND request=?",
                               (*owner, recovery_request_id)).fetchone()
            if prior:
                if prior[0] != digest:
                    raise ValueError("RECOVERY_IDEMPOTENCY_CONFLICT")
                return json.loads(prior[1])
            diagnostic = self._diagnose(db, project_id, run_id, expected_source_sha256)
            if diagnostic["fingerprint"] != expected_diagnostic_fingerprint:
                raise ValueError("STALE_RECOVERY_DIAGNOSTIC")
            if diagnostic["active_request"] is None:
                raise ValueError("NO_ACTIVE_EXECUTION")
            active_request = diagnostic["active_request"]["request_id"]
            token = db.execute("SELECT token FROM chapter_commands WHERE project=? AND run=? AND request=?",
                               (*owner, active_request)).fetchone()[0]
            session, revision = self._load(db, project_id, run_id, expected_source_sha256)
            # Preserve the last durable state. Bump revision to invalidate clients
            # holding pre-recovery revisions; never pretend lost work succeeded.
            new_revision = self._save(db, session, expected_revision=revision,
                                      request_id=f"recovery:{token}", token=token)
            result = {"status": "INTERRUPTED", "revision": new_revision, "snapshot": session.snapshot(),
                      "recovery": {"request_id": recovery_request_id, "interrupted_request_id": active_request,
                                   **request, "external_call_outcome": "UNKNOWN",
                                   "automatic_retry_allowed": False}}
            encoded = json.dumps(result, ensure_ascii=False)
            db.execute("UPDATE chapter_commands SET status='INTERRUPTED', result=? "
                       "WHERE project=? AND run=? AND request=?", (encoded, *owner, active_request))
            db.execute("INSERT INTO chapter_recoveries VALUES (?, ?, ?, ?, ?)",
                       (*owner, recovery_request_id, digest, encoded))
            return result
