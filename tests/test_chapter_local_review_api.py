"""Local correction must survive the actual HTTP and checkpoint boundary."""
import pytest

from packages.agent.entity_identity_review import replay_entity_identity
from tests.agent.test_dialogue_source_text_review import PunctuationProvider
from tests.agent.test_entity_identity_review import inputs, resolve
from tests.test_chapter_experiment_api import URL, client, command, initialize


class Provider(PunctuationProvider):
    async def generate_json(self, **kwargs):
        raw = await super().generate_json(**kwargs)
        if kwargs["stage"] == "EXTRACT_STRUCTURE":
            raw.characters[0].traits = ["紧张"]
        return raw


def test_correct_reload_and_accept(tmp_path):
    provider = Provider(low_dialogue=True)
    http, store = client(tmp_path, provider)
    source = initialize(http).json()["snapshot"]["source_sha256"]

    def read():
        return http.get(URL, params={"source_sha256": source}).json()

    def apply(name, args, status="SUCCEEDED"):
        rev = read()["revision"]
        response = command(http, source, rev, str(rev), name, args).json()
        assert response["status"] == status
        assert command(http, source, rev, str(rev), name, args).json() == response
        assert response["snapshot"] == read()["snapshot"]
        return read()

    saved = apply("analyze", {})
    line = saved["snapshot"]["candidate"]["story_structure"]["dialogues"][0]
    sid = line["source_span_ids"][0]
    citation = {"span_id": sid, "quote": '苏晚说：“我记住了。”'}
    base = {"reviewer": "HUMAN", "reason": "依据原段逐字检查说话人及原文。"}
    edit = {**base, "decision_id": "edit", "review_id": line["id"], "citations": [citation],
            "expected_line_sha256": saved["local_review"]["line_sha256"][line["id"]]}
    saved = apply("review_dialogue_source_text", {"decision": {**edit, "span_id": sid,
        "start": 5, "end": 10, "text": "我记住了。", "mode": "RESTORE_SOURCE_PUNCTUATION"}})
    assert saved["snapshot"]["candidate"]["pending_review_ids"] == [line["id"]]
    form = {**edit, "decision_id": "form", "target_form": "INNER_VOICE"}
    apply("review_dialogue_form", {"decision": form}, "FAILED")
    form["expected_line_sha256"] = saved["local_review"]["line_sha256"][line["id"]]
    saved = apply("review_dialogue_form", {"decision": form})
    assert not saved["snapshot"]["candidate"]["pending_review_ids"]
    add = {**base, "decision_id": "add", "scene_id": line["scene_id"], "span_id": sid,
           "start": 0, "end": 3, "text": "苏晚说", "speaker_type": "NARRATOR", "speaker_id": None}
    for change in [{"speaker_id": "char:book:0001"}, {"text": "伪造"}, {"end": 999},
                   {"scene_id": "foreign"}, {"span_id": "src:book:1:1"}]:
        apply("review_missing_excerpt", {"decision": {**add, **change}}, "FAILED")
    saved = apply("review_missing_excerpt", {"decision": add})
    apply("review_missing_excerpt", {"decision": {**add, "decision_id": "again"}}, "FAILED")
    saved = apply("review_character_profiles", {"review": {
        "context_fingerprint": saved["local_review"]["profile_sha256"], "decisions": [
            {**base, "character_id": "char:book:0001", "expected_trait": "紧张",
             "action": "REMOVE_FROM_GLOBAL_PROFILE", "citations": [citation]}]}})
    assert saved["local_review"]["profile_locked"]
    apply("review_dialogue_form", {"decision": form}, "FAILED")
    saved = apply("accept", {"decisions": {"char:book:0001": None}})
    story = saved["snapshot"]["accepted_structure"]
    assert not story["characters"][0]["traits"]
    assert [(d["text"], d["speaker_type"]) for d in story["dialogues"]] == [
        ("苏晚说", "NARRATOR"), ("我记住了。", "INNER_VOICE")]
    assert len(provider.calls) == 2
    restored, _ = store.load(project_id="book", run_id="run:book", expected_source_sha256=source)
    assert restored.snapshot() == saved["snapshot"]


def test_distinct_identity_needs_current_issue_and_preserves_confidence():
    snapshot, accepted, spans, decision = inputs()
    snapshot.raw.characters[0].confidence = .4
    decision.target_character_id = None
    with pytest.raises(ValueError, match="EXACT_ISSUE"):
        resolve(snapshot, accepted, spans, decision)
    decision.citations[0].span_id = spans[1].id
    decision.citations[0].quote = spans[1].normalized_text
    updated, receipt = resolve(snapshot, accepted, spans, decision)
    assert receipt["version"] == 2
    assert updated.raw.characters == snapshot.raw.characters
    assert not updated.normalized().pending_review_ids
    assert replay_entity_identity(snapshot, accepted=accepted, source_spans=spans, receipt=receipt) == updated
    snapshot.raw.unresolved[0].candidates = ["另一人"]
    with pytest.raises(ValueError, match="EXACT_ISSUE"):
        resolve(snapshot, accepted, spans, decision)


def test_local_mentions_resolve_individually_with_source_and_no_future_evidence():
    from packages.agent.structure_review import MentionDecision, review_mention

    snapshot, accepted, spans, _ = inputs()
    snapshot.raw.characters[0].aliases = []
    snapshot.raw.scenes[0].cast_mentions.append("陈岳")
    choice = MentionDecision(mention="陈岳", local_character_id="char:p:0001",
                             source_ids=[spans[1].id, spans[2].id], reason="据前文核实本场称呼属于此人。")
    with pytest.raises(ValueError, match="SOURCE_OR_TARGET"):
        review_mention(snapshot, choice, accepted=accepted, sources=spans)
    choice.source_ids = [spans[0].id, spans[1].id]
    updated, citations = review_mention(snapshot, choice, accepted=accepted, sources=spans)
    assert updated.raw.scenes[0].cast_mentions == ["老陈"]
    assert len(citations) == 2 and len(updated.normalized().unresolved) == 1
    assert len(snapshot.raw.scenes[0].cast_mentions) == 2
    choice.mention = "老陈"
    choice.reference_only = True
    final, _ = review_mention(updated, choice, accepted=accepted, sources=spans)
    assert not final.normalized().unresolved and not final.raw.scenes[0].cast_mentions
    assert final.raw.characters == snapshot.raw.characters


async def test_condition_survives_remap_and_http_read(tmp_path):
    from tests.agent.test_required_narrative_review import accept, setup_review

    session, provider, annotation, review = await setup_review()
    session.review_source_checks(expected_fingerprint=session.snapshot()["fingerprint"], review=review)
    assert session.required_generation_reviews() == {}
    await session.continue_current(provider, expected_fingerprint=session.snapshot()["fingerprint"])
    accept(session)
    http, store = client(tmp_path, provider)
    store.save(session, expected_revision=0, request_id="seed")
    s = session.snapshot()
    url = f"/experimental/chapters/{s['project_id']}/{s['run_id']}"
    response = http.get(url, params={"source_sha256": s["source_sha256"]}).json()
    reviews = response["required_generation_reviews"]
    assert next(iter(reviews.values()))["paragraphs"] == annotation["paragraphs"]
    assert session.generation_key("short_drama", {}, reviews)
