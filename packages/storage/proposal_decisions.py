"""Append-only experimental decisions; transactions fence base revision and work.

No UPDATE/DELETE API. Re-reading rederives the candidate from bound evidence,
including rolebooks/verification; raw hashes alone are not considered sufficient.
"""
import json

from packages.agent.dialogue_proposal import digest
from packages.agent.proposal_decision import build_decision


class ProposalDecisionStore:
    def __init__(self, checkpoints):
        self.checkpoints = checkpoints
        if not checkpoints.read_only:
            with checkpoints._connect() as db:
                db.execute("""CREATE TABLE IF NOT EXISTS proposal_decisions (
                    project TEXT NOT NULL, run TEXT NOT NULL, request TEXT NOT NULL,
                    proposal TEXT NOT NULL, decision TEXT NOT NULL, payload TEXT NOT NULL, digest TEXT NOT NULL,
                    PRIMARY KEY(project, run, request), UNIQUE(project, run, proposal), UNIQUE(decision))""")

    def _load_base(self, db, binding):
        session, revision = self.checkpoints._load(db, binding["project_id"], binding["run_id"], binding["source_sha256"])
        if revision != binding["revision"]:
            raise ValueError("CHECKPOINT_REVISION_CONFLICT")
        return session, revision

    def save(self, record):
        if self.checkpoints.read_only:
            raise ValueError("EXPERIMENT_READ_ONLY")
        receipt, request = record["receipt"], record["request"]
        binding = receipt["parent_binding"]
        owner = (binding["project_id"], binding["run_id"])
        with self.checkpoints._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            session, _ = self._load_base(db, binding)
            if digest(session.generation_result()["candidate"]) != binding["candidate_sha256"]:
                raise ValueError("PROPOSAL_REVIEW_CONTEXT_CONFLICT")
            if db.execute("SELECT 1 FROM chapter_commands WHERE project=? AND run=? AND status='RUNNING'", owner).fetchone():
                raise ValueError("CHAPTER_EXECUTION_BUSY")
            prior = db.execute("SELECT payload, digest FROM proposal_decisions WHERE project=? AND run=? AND request=?",
                               (*owner, request["request_id"])).fetchone()
            if prior:
                if prior[1] != digest(record) or json.loads(prior[0]) != record:
                    raise ValueError("COMMAND_IDEMPOTENCY_CONFLICT")
                return receipt
            if db.execute("SELECT 1 FROM proposal_decisions WHERE project=? AND run=? AND proposal=?",
                          (*owner, receipt["proposal_sha256"])).fetchone():
                raise ValueError("PROPOSAL_ALREADY_DECIDED")
            db.execute("INSERT INTO proposal_decisions VALUES (?, ?, ?, ?, ?, ?, ?)",
                (*owner, request["request_id"], receipt["proposal_sha256"], receipt["decision_id"],
                 json.dumps(record, ensure_ascii=False), digest(record)))
        return receipt

    async def existing(self, *, binding, proposal_sha256):
        with self.checkpoints._connect() as db:
            db.execute("BEGIN")
            session, revision = self._load_base(db, binding)
            if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='proposal_decisions'").fetchone():
                return None
            row = db.execute("SELECT payload, digest, request, decision FROM proposal_decisions "
                "WHERE project=? AND run=? AND proposal=?",
                (binding["project_id"], binding["run_id"], proposal_sha256)).fetchone()
        if row is None:
            return None
        record = json.loads(row[0])
        if (digest(record) != row[1] or record["receipt"]["parent_binding"] != binding
                or record["request"]["request_id"] != row[2] or record["receipt"]["decision_id"] != row[3]
                or record["receipt"]["proposal_sha256"] != proposal_sha256):
            raise ValueError("PROPOSAL_DECISION_CORRUPT")
        rebuilt = await build_decision(session, revision, record["evidence"], record["request"])
        if rebuilt != record:
            raise ValueError("PROPOSAL_DECISION_CORRUPT")
        return rebuilt["receipt"]
