# Novel-to-Screenplay-Agent
a simple agent generate screenplay from novel

The current P0 milestone converts one novel chapter into traceable story structure, a
canonical screenplay, and derived rolebooks using a contract-first workflow.

## Development

Python 3.11 or newer is required.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -e '.[dev]'
.venv/bin/python -m pytest
.venv/bin/python -m ruff check .
```

Domain Schema v0.1 is exported from `packages.domain`. It is the shared Python contract
for prompts/fixtures, API payloads, and frontend-generated types. See
`packages/domain/README.md` for examples.

## Git workflow

`main` should be protected and remain runnable. Work on a focused feature branch, open a
pull request, request at least one review, and merge only after relevant checks pass.
Shared-contract changes must state their B/C/D impact and update dependent fixtures and
generated types in the same integration cycle.
