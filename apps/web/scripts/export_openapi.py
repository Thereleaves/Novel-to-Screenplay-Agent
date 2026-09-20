"""Export the canonical FastAPI OpenAPI schema to stdout."""

from __future__ import annotations

import json
import sys
from importlib import import_module
from pathlib import Path

REPOSITORY_ROOT = Path(__file__).resolve().parents[3]


def main() -> None:
    """Write a deterministic, reviewable OpenAPI document."""

    sys.path.insert(0, str(REPOSITORY_ROOT))
    app = import_module("apps.api.main").app
    json.dump(app.openapi(), sys.stdout, ensure_ascii=False, indent=2, sort_keys=True)
    sys.stdout.write("\n")


if __name__ == "__main__":
    main()
