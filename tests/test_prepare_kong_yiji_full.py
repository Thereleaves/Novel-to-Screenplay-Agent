import hashlib
import json
import os
from pathlib import Path

import pytest

from scripts.prepare_kong_yiji_full import END, START, extract, prepare


def fixture_html():
    paragraphs = [START + '。'] + [f'第{i}段。' for i in range(11)] + [END]
    return '<script>"wgRevisionId":2605389</script>' + ''.join(f'<p>{p}</p>' for p in paragraphs)


def test_full_body_boundaries_and_no_model_authorization():
    text, report = prepare(fixture_html() + '<p>版权说明</p>')
    assert len(text.strip().split('\n\n')) == 13
    assert text.endswith(END + '\n') and '版权说明' not in text
    assert report['coverage_exact_order_once']
    assert report['model_calls'] == 0 and not report['paid_execution_authorized']
    assert not report['quality_accepted'] and not report['generation_verified']


def test_remove_page_markers_without_rewriting_words():
    assert extract(fixture_html().replace(START, '\u200b' + START)).startswith(START)


@pytest.mark.parametrize('mutation', [
    lambda s: s.replace('2605389', '2605390'),
    lambda s: s.replace(f'<p>{END}</p>', ''),
    lambda s: s.replace('<p>第1段。</p>', ''),
    lambda s: s + f'<p>{END}</p>',
])
def test_reject_changed_or_partial_body(mutation):
    with pytest.raises(ValueError):
        extract(mutation(fixture_html()))


@pytest.mark.skipif(os.environ.get('KONG_FULL_EVIDENCE') != '1', reason='private full source opt-in')
def test_frozen_full_body_review_coverage_and_checkpoint(tmp_path):
    from packages.agent.chapter_analysis import ChapterAnalysisSession
    from packages.agent.state import AgentState
    from packages.infra.parsing import parse_text
    from packages.storage.chapter_checkpoints import ChapterCheckpointStore

    root = Path(__file__).resolve().parents[1]
    folder = root / 'data/real_acceptance/kong-yiji-full-preflight-20261129'
    text, report = prepare((folder / 'source.html').read_text())
    assert text == (folder / 'source.txt').read_text()
    assert report['non_whitespace_characters'] == 2601
    review = json.loads((root / 'notes/reviews/A_KONG_YIJI_FULL_PREFLIGHT_2026-11-29.json').read_text())
    assert hashlib.sha256(text.encode()).hexdigest() == review['source_sha256']
    assert [p for group in review['source_review_groups'] for p in group['paragraphs']] == list(range(13))
    doc = parse_text(text, filename='chapter-experiment.txt')
    session = ChapterAnalysisSession(doc.spans, state=AgentState(project_id='full-kong',
        run_id='run:full-kong:preflight', source_artifact_id='source:full-kong'),
        max_chapter_chars=6000, split_long_chapters=True)
    path = tmp_path / 'chapters.sqlite'
    ChapterCheckpointStore(path).save(session, expected_revision=0, request_id='offline-import')
    restored, revision = ChapterCheckpointStore(path, read_only=True).load(project_id='full-kong',
        run_id='run:full-kong:preflight', expected_source_sha256=session.snapshot()['source_sha256'])
    assert revision == 1 and restored.snapshot() == session.snapshot()
    assert restored.snapshot()['attempts'] == []
