import os
import sqlite3
import subprocess
import sys

import pytest

from scripts.serve_proposal_review import prepare_copy
from tests.test_chapter_quality import saved  # noqa: F401


@pytest.mark.asyncio
async def test_copy_and_resume_target_never_overwrites_original_or_existing_directory(saved, tmp_path):  # noqa: F811
    store, _, _, _, _, _ = saved
    original = store.path.read_bytes()
    target = tmp_path / "new-review"
    database = prepare_copy(store.path, target)
    assert database.is_file()
    # SQLite backup preserves logical records, not the source header change counter.
    with sqlite3.connect(database) as copied, store._connect() as source:
        assert list(copied.iterdump()) == list(source.iterdump())
    copied_bytes = database.read_bytes()
    assert store.path.read_bytes() == original
    with pytest.raises(FileExistsError):
        prepare_copy(store.path, target)
    assert database.read_bytes() == copied_bytes
    if os.name == "posix":  # 0o700 为 POSIX 权限语义，Windows 无该 mode 位
        assert target.stat().st_mode & 0o777 == 0o700


def test_dry_run_never_creates_files(tmp_path):
    target = tmp_path / "review"
    result = subprocess.run([sys.executable, "scripts/serve_proposal_review.py", "--workdir", str(target)],
                            capture_output=True, text=True, check=True)
    assert "DRY_RUN" in result.stdout and not target.exists()
