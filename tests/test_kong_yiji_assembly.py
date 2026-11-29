"""Opt-in real-capture integration in a temporary store; no network or original writes."""
import os

import pytest

from packages.agent.chapter_runtime import ChapterRuntime
from packages.infra.llm import DeepSeekProvider
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from scripts import check_kong_yiji_assembly as assembly
from tests.agent.test_vs1a import RecordingFakeProvider

pytestmark = pytest.mark.skipif(os.environ.get('KONG_ASSEMBLY_EVIDENCE') != '1',
                                reason='private captured responses opt-in')


@pytest.mark.asyncio
async def test_seven_scene_offline_integration_metadata_and_recovery(tmp_path, monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError('OFFLINE_INTEGRATION_CANNOT_CONSTRUCT_LIVE_PROVIDER')

    monkeypatch.setattr(DeepSeekProvider, '__init__', forbidden)
    monkeypatch.setattr(assembly, 'OUTPUT', tmp_path / 'private-offline')
    originals = [assembly.SOURCE, *(p for directory in (assembly.EVIDENCE, assembly.PRIOR, assembly.PROBE)
                                   for p in directory.iterdir() if p.is_file())]
    before = {p: assembly.sha(p) for p in originals}
    report = await assembly.execute()
    assert not assembly.OUTPUT.exists()
    assert report['model_calls'] == 0 and report['dialogue_items'] == 37
    assert [s['dialogue_count'] for s in report['scenes']] == [0, 8, 7, 2, 10, 8, 2]
    assert report['exact_ordered_coverage'] and report['source_paragraphs'] == 13
    assert report['scenes'][4]['cast'] == ['掌柜', '我', '短衣主顾']
    assert report['scenes'][0]['time_of_day'] == report['scenes'][4]['time_of_day'] == 'UNKNOWN'
    assert report['scenes'][5]['time_of_day'] == 'UNKNOWN'
    assert report['scenes'][6]['summary'] == '我到现在终于没有见——大约孔乙己的确死了。'
    assert [s['original_prompt_version'] for s in report['scenes']] == [
        'dialogue_attribute@v0.1.4'] * 2 + ['dialogue_attribute@v0.1.3'] * 5
    assert len(report['metadata_reviews']) == 5 and not report['pending_review_ids']
    saved = await assembly.execute(save=True)
    assert saved['revision'] == 6 and saved['sqlite_reopen']
    assert saved['candidate_fingerprint'] == report['candidate_fingerprint']
    db = assembly.OUTPUT / 'chapters.sqlite'
    owner = {'project_id': assembly.PROJECT, 'run_id': assembly.RUN,
             'source_sha256': saved['source_sha256']}
    loaded, revision = ChapterCheckpointStore(db, read_only=True).load(
        project_id=assembly.PROJECT, run_id=assembly.RUN, expected_source_sha256=saved['source_sha256'])
    assert revision == 6 and loaded.snapshot()['accepted_chapters'] == 0
    lines = loaded._candidate.story_structure.dialogues
    assert len([d for d in lines if d.text == '温一碗酒。']) == 2
    assert len([d for d in lines if d.scene_id.endswith(':0007') and '十九个钱' in d.text]) == 2
    assert len([d for d in lines if d.speaker_type.value == 'INNER_VOICE']) == 2
    # Structural imports do not accept the chapter or allow generation.
    unused = RecordingFakeProvider([])
    blocked = await ChapterRuntime(ChapterCheckpointStore(db)).execute(**owner,
        expected_revision=6, request_id='blocked-generate', action='generate',
        provider=unused, arguments={'target_format': 'screenplay'})
    assert blocked['status'] == 'FAILED' and unused.calls == []
    assert blocked['snapshot'] == loaded.snapshot()
    assert not blocked['snapshot']['publication_allowed'] and loaded.generation_result() is None
    final_hash = assembly.sha(db)
    with pytest.raises(FileExistsError):
        await assembly.execute(save=True)
    assert assembly.sha(db) == final_hash
    assert {p: assembly.sha(p) for p in originals} == before
