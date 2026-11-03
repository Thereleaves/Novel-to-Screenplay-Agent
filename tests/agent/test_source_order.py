"""Original synthetic source-order examples; no model or persistence access."""

import pytest

from packages.agent.validation import validate_source_order
from packages.domain import CanonicalScreenplay, SourceSpan, StoryStructure

BEFORE = "陈砚从外套口袋取出铜钥匙，轻轻放在信封旁。"
LINE = "钥匙在这里。"
AFTER = "钥匙碰到桌面，发出一声很轻的响动。"
SOURCE = BEFORE + "他说：“" + LINE + "”" + AFTER


def context(paragraphs, entries):
    spans = [
        SourceSpan(
            id=f"src:doc:0:{i}",
            document_id="doc",
            chapter_index=0,
            paragraph_index=i,
            original_text=text,
            normalized_text=text,
        )
        for i, text in enumerate(paragraphs)
    ]
    scene_id = "scene:demo:0001"
    screenplay_id = "screenplay-scene:demo:0001"
    lines, blocks = [], []
    for i, (text, bound, paragraph) in enumerate(entries):
        evidence = [spans[paragraph].id]
        line_id = f"line:{scene_id}:{i + 1:04d}" if bound else None
        if bound:
            lines.append(
                {
                    "id": line_id,
                    "scene_id": scene_id,
                    "text": text,
                    "speaker_id": "char:demo:0001",
                    "speaker_type": "CHARACTER",
                    "source_span_ids": evidence,
                    "evidence_level": "E1",
                    "confidence": 0.9,
                    "review_status": "NOT_REQUIRED",
                }
            )
        blocks.append(
            {
                "id": f"block:{screenplay_id}:{i + 1:04d}",
                "scene_id": screenplay_id,
                "text": text,
                "block_type": "DIALOGUE" if bound else "ACTION",
                "line_id": line_id,
                "speaker_id": "char:demo:0001" if bound else None,
                "source_span_ids": evidence,
                "transformation_type": "QUOTE" if bound else "PARAPHRASE",
            }
        )
    structure = StoryStructure.model_validate(
        {
            "characters": [{"id": "char:demo:0001", "canonical_name": "陈砚"}],
            "dialogues": lines,
            "scenes": [
                {
                    "id": scene_id,
                    "chapter_id": "chapter:demo:0001",
                    "summary": "合成测试",
                    "source_span_ids": [s.id for s in spans],
                    "cast_ids": ["char:demo:0001"],
                    "confidence": 0.9,
                }
            ],
        }
    )
    screenplay = CanonicalScreenplay.model_validate(
        {
            "id": "screenplay:demo:test",
            "project_id": "demo",
            "scenes": [
                {
                    "id": screenplay_id,
                    "source_scene_id": scene_id,
                    "cast_ids": ["char:demo:0001"],
                    "blocks": blocks,
                }
            ],
        }
    )
    return {"source_spans": spans, "structure": structure, "screenplay": screenplay}


def codes(report):
    return [issue.issue_code for issue in report.issues]


@pytest.mark.parametrize("text", [AFTER, BEFORE + AFTER])
def test_action_after_dialogue_moved_ahead_is_rejected_even_when_paraphrase(text):
    data = context([SOURCE], [(text, False, 0), (LINE, True, 0)])
    before = [item.model_dump() for item in [*data["source_spans"], data["screenplay"]]]
    report = validate_source_order(**data)
    assert not report.passed
    issue = report.issues[0]
    assert issue.issue_code == "SOURCE_ORDER_INVERSION"
    assert len(issue.affected_ids) == 2
    assert not issue.repairable
    assert AFTER not in report.model_dump_json()
    assert before == [item.model_dump() for item in [*data["source_spans"], data["screenplay"]]]


def test_correct_split_order_has_no_error_and_explicit_scope_notice():
    report = validate_source_order(
        **context(
            [SOURCE],
            [(BEFORE, False, 0), (LINE, True, 0), (AFTER, False, 0)],
        )
    )
    assert report.passed
    assert codes(report) == ["SOURCE_ORDER_SCOPE_LIMITED"]


def test_inversion_inside_one_action_is_rejected():
    report = validate_source_order(**context([SOURCE], [(AFTER + BEFORE, False, 0)]))
    assert not report.passed
    assert len(report.issues[0].affected_ids) == 1


def test_numeric_source_coordinates_not_input_or_citation_order():
    data = context([BEFORE, AFTER], [(AFTER, False, 1), (BEFORE, False, 0)])
    data["source_spans"].reverse()
    data["structure"].scenes[0].source_span_ids.reverse()
    assert not validate_source_order(**data).passed


@pytest.mark.parametrize(
    "unmatched", ["铜钥匙轻响。", "他走了。", "", "钥匙碰到桌面,发出一声很轻的响动。"]
)
def test_short_paraphrase_or_punctuation_change_is_unknown_not_certified(unmatched):
    # Domain permits no empty text; whitespace still exercises no usable anchor.
    report = validate_source_order(**context([SOURCE], [(unmatched or " ", False, 0)]))
    assert report.passed
    assert "SOURCE_ORDER_PARTIAL" in codes(report)
    assert "SOURCE_ORDER_SCOPE_LIMITED" in codes(report)


@pytest.mark.parametrize("paragraphs", [[SOURCE + SOURCE], [SOURCE, SOURCE]])
def test_repeated_source_abstains_even_if_only_one_paragraph_cited(paragraphs):
    report = validate_source_order(**context(paragraphs, [(AFTER, False, 0), (LINE, True, 0)]))
    assert report.passed
    assert "SOURCE_ORDER_PARTIAL" in codes(report)


def test_uncited_source_cannot_supply_anchor():
    report = validate_source_order(**context([BEFORE, AFTER], [(AFTER, False, 0)]))
    assert report.passed and "SOURCE_ORDER_PARTIAL" in codes(report)


def test_unfinished_action_prefix_is_not_a_complete_sentence_anchor():
    report = validate_source_order(**context([SOURCE], [(AFTER[:-1], False, 0)]))
    assert report.passed and "SOURCE_ORDER_PARTIAL" in codes(report)


def test_substring_inside_negated_or_modified_clause_is_not_an_action_anchor():
    report = validate_source_order(
        **context(
            ["他否认" + AFTER + "他说：“" + LINE + "”"],
            [(LINE, True, 0), (AFTER, False, 0)],
        )
    )
    assert report.passed and "SOURCE_ORDER_PARTIAL" in codes(report)


def test_bound_rewrite_uses_identity_but_warns_about_unchecked_wording():
    data = context([SOURCE], [(LINE, True, 0)])
    block = data["screenplay"].scenes[0].blocks[0]
    block.text = "我把钥匙放这里了。"
    block.transformation_type = "PARAPHRASE"
    report = validate_source_order(**data)
    assert report.passed and "SOURCE_ORDER_PARTIAL" in codes(report)
    assert "Compared 1 exact source anchors" in report.issues[-1].message


def test_whitespace_only_tolerance():
    report = validate_source_order(
        **context([SOURCE], [(" \n" + AFTER, False, 0), (LINE, True, 0)])
    )
    assert not report.passed


def test_heading_is_excluded_not_mistaken_for_narrative_action():
    data = context([SOURCE], [(AFTER, False, 0), (LINE, True, 0)])
    data["screenplay"].scenes[0].blocks[0].block_type = "SCENE_HEADING"
    assert validate_source_order(**data).passed


def test_empty_preflight_has_no_spurious_issues():
    data = context([SOURCE], [])
    data["screenplay"].scenes = []
    assert validate_source_order(**data).issues == []


def test_multiple_documents_abstain_instead_of_guessing_order():
    data = context([BEFORE, AFTER], [(AFTER, False, 1), (BEFORE, False, 0)])
    second = data["source_spans"][1]
    replacement = second.model_copy(update={"document_id": "other", "id": "src:other:0:1"})
    data["source_spans"][1] = replacement
    data["structure"].scenes[0].source_span_ids[1] = replacement.id
    data["screenplay"].scenes[0].blocks[0].source_span_ids = [replacement.id]
    report = validate_source_order(**data)
    assert report.passed and "SOURCE_ORDER_PARTIAL" in codes(report)


CUE = "顾舟抬眼看了看墙上的钟，对韩川说："


@pytest.mark.parametrize(("opening", "closing"), [("“", "”"), ("「", "」"), ("『", "』"), ('"', '"')])
def test_cue_boundary_handles_supported_quote_pairs(opening, closing):
    data = context([CUE + opening + LINE + closing], [(LINE, True, 0), (CUE, False, 0)])
    report = validate_source_order(**data)
    assert not report.passed
    assert "SOURCE_ORDER_INVERSION" in codes(report)


def test_quoted_written_cue_without_canonical_dialogue_is_not_certified():
    source = "纸条上写着：“" + CUE + "”"
    report = validate_source_order(**context([source], [(CUE, False, 0)]))
    assert report.passed and "SOURCE_ORDER_PARTIAL" in codes(report)


@pytest.mark.parametrize("reversed_order", [False, True])
def test_long_exact_cue_prefix_can_anchor_against_unique_canonical_line(reversed_order):
    entries = [(CUE, False, 0), (LINE, True, 0)]
    if reversed_order:
        entries.reverse()
    data = context([CUE + "“" + LINE + "”"], entries)
    before = data["screenplay"].model_dump()
    report = validate_source_order(**data)
    assert report.passed is not reversed_order
    assert "SOURCE_ORDER_PARTIAL" not in codes(report)
    assert ("SOURCE_ORDER_INVERSION" in codes(report)) is reversed_order
    assert before == data["screenplay"].model_dump()


@pytest.mark.parametrize("damage", [
    "missing_quote", "missing_line", "repeated_line", "repeated_cue",
    "uncited_cue", "inside_negation", "short_cue", "gap_before_quote",
    "uncited_line", "other_scene_line",
])
def test_cue_anchor_abstains_without_exact_unique_boundary(damage):
    cue = "他说：" if damage == "short_cue" else CUE
    source = cue + "“" + LINE + "”"
    entries = [(LINE, True, 0), (cue, False, 0)]
    if damage == "missing_quote":
        source = cue + LINE
    elif damage == "missing_line":
        entries = [(cue, False, 0)]
    elif damage == "repeated_line":
        source += LINE
    elif damage == "repeated_cue":
        source += cue
    elif damage == "inside_negation":
        source = "他否认" + source
    elif damage == "gap_before_quote":
        source = cue + "隔了一会儿“" + LINE + "”"
    data = context([source, "无关内容。"], entries)
    if damage == "uncited_cue":
        data["screenplay"].scenes[0].blocks[-1].source_span_ids = ["src:doc:0:1"]
    elif damage == "uncited_line":
        data["structure"].dialogues[0].source_span_ids = ["src:doc:0:1"]
    elif damage == "other_scene_line":
        data["structure"].dialogues[0].scene_id = "scene:demo:0002"
    report = validate_source_order(**data)
    assert report.passed
    assert "SOURCE_ORDER_PARTIAL" in codes(report)
