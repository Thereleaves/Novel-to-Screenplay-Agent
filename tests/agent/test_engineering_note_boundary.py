"""Small development regressions, not held-out prose quality evidence."""
import pytest

from packages.agent.screenplay_content import (
    ScreenplayContentError,
    validate_body_annotations,
    validate_generated_text,
)
from packages.prompts.screenplay_generate_v0_1 import SYSTEM_MESSAGE
from tests.agent.test_screenplay_normalization import _context, _normalize, _raw


@pytest.mark.parametrize('label', ['来源说明', '工程说明', '工程提示', '校验说明', '校验结果', '复核说明'])
def test_generated_engineering_label_rejected(label):
    with pytest.raises(ScreenplayContentError, match='^VS1B_ENGINEERING_NOTE_IN_BODY$'):
        validate_body_annotations(f'【{label}·非口播】文本可能缺失。', cited_texts=[], transformation='PARAPHRASE')


def test_source_quote_exception_requires_whole_text_and_quote_tag():
    text = '【校验结果】仪器正常。'
    validate_body_annotations(text, cited_texts=['纸上写着' + text], transformation='QUOTE')
    for cited, tag in [([text], 'PARAPHRASE'), (['【校验结果】别的结果。'], 'QUOTE'), ([], 'QUOTE')]:
        with pytest.raises(ScreenplayContentError):
            validate_body_annotations(text, cited_texts=cited, transformation=tag)


def test_normal_narrative_and_metadata_reason_not_blocked():
    validate_body_annotations('【回忆说明·非口播】她记起旧事。', cited_texts=[], transformation='PARAPHRASE')
    validate_generated_text('【复核说明】用户确认原文标注。', cited_texts=[], transformation='ADDITION')


@pytest.mark.parametrize('index', [0, 1, -1])
def test_default_normalization_fails_before_quote_repair_and_does_not_mutate(index):
    _, scene, story, spans = _context()
    raw = _raw()
    raw.blocks[index].text = '【工程提示】此处等待人工处理。'
    original = raw.model_dump()
    with pytest.raises(ScreenplayContentError, match='VS1B_ENGINEERING_NOTE_IN_BODY'):
        _normalize(raw, scene, story, spans)
    assert raw.model_dump() == original


def test_default_prompt_does_not_authorize_invented_psychological_actions():
    assert '心理活动映射为动作、停顿或旁白' not in SYSTEM_MESSAGE
    assert '不得仅凭心理活动补出停顿' in SYSTEM_MESSAGE
    assert '不全局替换' in SYSTEM_MESSAGE
    assert '写信人与收信人所在地' in SYSTEM_MESSAGE
