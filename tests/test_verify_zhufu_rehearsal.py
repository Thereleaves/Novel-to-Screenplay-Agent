"""Portable verifier must catch damage even if a local manifest is regenerated."""
import hashlib
import json
import shutil

import pytest

from scripts.prepare_zhufu_rehearsal import OUT
from scripts.verify_zhufu_rehearsal import verify


@pytest.fixture
def package(tmp_path):
    if not (OUT / 'manifest.json').is_file():
        pytest.skip('private rehearsal artifact is not distributed in Git')
    target = tmp_path / 'package'
    shutil.copytree(OUT, target)
    return target


def change(package, name, mutate):
    path = package / name
    data = json.loads(path.read_text())
    mutate(data)
    path.write_text(json.dumps(data, ensure_ascii=False), encoding='utf-8')
    manifest_path = package / 'manifest.json'
    manifest = json.loads(manifest_path.read_text())
    manifest['files'][name] = hashlib.sha256(path.read_bytes()).hexdigest()
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False), encoding='utf-8')


def test_portable_package_checks(package):
    result = verify(package)
    assert result['integrity'] == 'PASS'
    assert result['documents'] == 11
    assert result['spoken_dialogues'] == 70
    assert result['windows_word_verified'] is False


def test_narrative_edit_breaks_projection(package):
    def mutate(docs):
        next(p for p in docs[0]['paragraphs'] if p.get('kind') == 'narrative')['text'] = 'invented action'
    change(package, 'documents.json', mutate)
    with pytest.raises(ValueError, match='FULL_DOCUMENT_PROJECTION'):
        verify(package)


def test_citation_edit_rejected(package):
    change(package, 'projection.json', lambda p: p['appendix'][1].update(source_span_ids=[]))
    with pytest.raises(ValueError, match='CITATIONS_CHANGED'):
        verify(package)


def test_false_human_signoff_rejected(package):
    change(package, 'report.json', lambda r: r.update(human_signoff=True))
    with pytest.raises(ValueError, match='REPORT_OVERCLAIM'):
        verify(package)


def test_unmanifested_file_rejected(package):
    (package / 'extra.txt').write_text('untracked', encoding='utf-8')
    with pytest.raises(ValueError, match='FILE_SET_CHANGED'):
        verify(package)


def test_missing_role_reaction_rejected_with_all_dialogue_intact(package):
    def mutate(docs):
        role = next(d for d in docs if d.get('character_id') == 'char:holdout-zhufu:0003')
        role['paragraphs'] = [p for p in role['paragraphs'] if p['text'] != '祥林嫂脸上显出恐惧。']
    change(package, 'documents.json', mutate)
    with pytest.raises(ValueError, match='ROLE_CONTEXT_CHANGED'):
        verify(package)
