import hashlib
import os
from pathlib import Path

import pytest

from scripts.prepare_natural_10k import END, START, audit, extract, main


def test_extract_only_body():
    html = f'<p>navigation</p><p>{START}。</p><p>甲说：<b>“回来。”</b></p><p>{END}</p><p>date</p>'
    assert extract(html) == f'{START}。\n\n甲说：“回来。”\n\n{END}\n'


@pytest.mark.parametrize('html', ['', f'<p>{START}</p>', f'<p>{END}</p><p>{START}</p>',
                                  f'<p>{START}</p><p>{START}</p><p>{END}</p>'])
def test_source_boundary_failure(html):
    with pytest.raises(ValueError, match='SOURCE_BOUNDARIES_CHANGED'):
        extract(html)


def test_full_ordered_coverage_and_no_generation_claim():
    result = audit('甲走到门前，停下。\n\n' * 1300)
    assert result['ten_thousand_non_whitespace_characters']
    assert len(result['analysis_units']) >= 2
    assert result['coverage_exact_order_once']
    assert not result['generation_verified']
    assert not result['paid_execution_authorized']
    assert result['model_calls'] == 0


def test_unclosed_quote_not_silently_cut():
    result = audit('“' + '甲' * 6100)
    assert result['blocking_error'] == 'CHAPTER_QUOTE_BOUNDARY_AMBIGUOUS'
    assert result['status'] == 'BLOCKED_INPUT_PREFLIGHT'
    assert result['analysis_units'] == []
    assert not result['coverage_exact_order_once']


def test_existing_output_stops_before_network(tmp_path, monkeypatch):
    import scripts.prepare_natural_10k as module

    def forbidden(*args, **kwargs):
        raise AssertionError('must not fetch')

    monkeypatch.setattr(module, 'urlopen', forbidden)
    with pytest.raises(SystemExit):
        main(['--fetch', '--output', str(tmp_path)])


def test_original_section_headings_preserved():
    html = f'<h2>目录</h2><h2 id="一"><span></span>一</h2><p>{START}。</p><h2>二</h2><p>{END}</p>'
    assert extract(html) == f'一\n\n{START}。\n\n二\n\n{END}\n'


def test_blocked_input_is_saved_with_failure_exit(tmp_path):
    source = tmp_path / 'input.txt'
    source.write_text('“' + '甲' * 6100, encoding='utf-8')
    output = tmp_path / 'evidence'
    assert main(['--source', str(source), '--output', str(output)]) == 2
    assert (output / 'source.txt').read_bytes() == source.read_bytes()
    assert 'BLOCKED_INPUT_PREFLIGHT' in (output / 'preflight.json').read_text()


@pytest.mark.skipif(os.environ.get('NATURAL_10K_EVIDENCE') != '1', reason='private literary source required')
def test_exact_literary_full_source_and_checkpoint_roundtrip(tmp_path):
    from packages.agent.chapter_analysis import ChapterAnalysisSession
    from packages.agent.state import AgentState
    from packages.infra.parsing import parse_text
    from packages.storage.chapter_checkpoints import ChapterCheckpointStore

    root = Path(__file__).resolve().parents[1]
    raw = (root / 'data/real_acceptance/natural-10k-guduzhe-preflight-20261126/source.txt').read_bytes()
    assert hashlib.sha256(raw).hexdigest() == '74e77b212ff7f53dae6689b60584d28712d08296a607ee83e19dcae2fbd86800'
    text = raw.decode('utf-8')
    result = audit(text)
    assert result['blocking_error'] is None
    assert result['paragraphs'] == 152
    assert result['cjk_unified_ideographs'] == 10237
    assert len(result['analysis_units']) == 3
    assert result['coverage_exact_order_once']
    document = parse_text(text, filename='chapter-experiment.txt')
    session = ChapterAnalysisSession(document.spans, state=AgentState(
        project_id='natural-10k', run_id='run:natural-10k', source_artifact_id='source:literary'),
        max_chapter_chars=6000, split_long_chapters=True)
    store = ChapterCheckpointStore(tmp_path / 'chapters.sqlite')
    store.save(session, expected_revision=0, request_id='offline-import')
    restored, revision = ChapterCheckpointStore(tmp_path / 'chapters.sqlite', read_only=True).load(
        project_id='natural-10k', run_id='run:natural-10k', expected_source_sha256=session.snapshot()['source_sha256'])
    assert revision == 1
    assert restored.snapshot() == session.snapshot()
    assert restored.snapshot()['attempts'] == []
