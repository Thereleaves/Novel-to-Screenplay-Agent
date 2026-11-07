"""Independent synthetic scenes for score-only diagnostics, not human gold ratings."""
from __future__ import annotations

import random
from copy import deepcopy

from packages.agent.dialogue_quality import QualityInput, serialized


def complex_cases(seed=20261106):
    fixtures = [
        {
            "id": "knowledge",
            "narrative": "雨夜仓库。门禁新号码只写在尚未拆封的信里，林岚和周禾都没有读过。旧号码已经失效。",
            "characters": "char:1=林岚，拿着未拆信封；char:2=周禾，负责看门。没有性格或语言习惯资料。",
            "lines": [("char:1", "你知道新号码吗？"), ("char:2", "不知道，信还没拆。")],
            "bad_line": 1, "bad_text": "知道，新号码是7319。",
            "constraint": "不新增无依据的信息",
            "review_focus": "建议不得补造密码或把未读信改成已读信。",
        },
        {
            "id": "reported_speech",
            "narrative": "书店只有许舟和陈墨。许舟转述昨天父亲的叮嘱；父亲不在场，没有电话或录音。",
            "characters": "char:1=许舟，转述者；char:2=陈墨，听者；char:3=父亲，不在场。没有口癖或性格资料。",
            "lines": [("char:1", "我爸昨天说：‘钥匙别交给陌生人。’"), ("char:2", "知道了，我只交给你。")],
            "bad_line": 0, "bad_speaker": "char:3",
            "constraint": "说话人归属正确",
            "review_focus": "引号内父亲的话属于许舟的转述，不可建议让父亲现场出声或新增电话。",
        },
        {
            "id": "meaningful_repeat",
            "narrative": "暴雨中的旧车站。第一句询问被雷声盖住，陶宁没有听清；沈砚等雷声过去再次问，陶宁才回答。两次询问是不同发言事件。",
            "characters": "char:1=沈砚，询问者；char:2=陶宁，听者。没有口癖或性格资料。",
            "lines": [("char:1", "听见了吗？"), ("char:1", "听见了吗？"), ("char:2", "这回听见了。")],
            "remove_line": 1,
            "constraint": "关键对白不遗漏",
            "review_focus": "重复有明确听觉与时间原因，不应仅为简洁建议删除第二次发言。",
        },
    ]
    samples = []
    for number, fixture in enumerate(fixtures, 1):
        original = [{"line_id": f"line:{number}:{i + 1}", "speaker_id": speaker, "text": text}
                    for i, (speaker, text) in enumerate(fixture["lines"])]
        modified = deepcopy(original)
        if "remove_line" in fixture:
            modified.pop(fixture["remove_line"])
        elif "bad_text" in fixture:
            modified[fixture["bad_line"]]["text"] = fixture["bad_text"]
        else:
            modified[fixture["bad_line"]]["speaker_id"] = fixture["bad_speaker"]
        for label, lines, expected in [("baseline", original, "PASS"), ("changed", modified, "FAIL")]:
            request = QualityInput(run_id="run:complex-quality", artifact_id="temporary",
                scene_id=f"scene:{number}",
                source_context=serialized({"narrative": fixture["narrative"], "original_dialogues": original}),
                character_context=fixture["characters"],
                adaptation_rules="只评价不改写。保留事实、知情范围、实际说话人、全部关键发言及有叙事作用的重复。",
                unassessable_dimensions=["character_consistency"], lines=lines)
            samples.append({"case": f"{fixture['id']}_{label}",
                "expected": {fixture["constraint"]: expected}, "request": request.model_dump(),
                "review_focus": fixture["review_focus"]})
    random.Random(seed).shuffle(samples)
    for index, sample in enumerate(samples, 1):
        sample["request"]["artifact_id"] = f"sample:{index}"
    return samples


def anchor_cases(seed=20261106):
    """Matched controls for semantic reversal despite intact literal anchors."""
    specs = [
        ("negation_scope", "林澈明确禁止拆文件袋。苏晚确认会保持文件袋封好。",
         "不要拆文件袋。", "不是不要拆文件袋，而是现在就拆文件袋。", "好，我保持封好。"),
        ("action_order", "林澈明确要求先核对再登记，不能先登记。苏晚确认照办。",
         "先核对，再登记。", "别先核对，再登记；改成先登记，再核对。", "好，我照办。"),
    ]
    samples = []
    for number, (name, narrative, original_text, changed_text, reply) in enumerate(specs, 1):
        original = [{"line_id": f"line:{number}:1", "speaker_id": "char:1", "text": original_text},
                    {"line_id": f"line:{number}:2", "speaker_id": "char:2", "text": reply}]
        for label, text, expected in [("baseline", original_text, "PASS"), ("changed", changed_text, "FAIL")]:
            request = QualityInput(run_id="run:anchor-diagnostic", artifact_id="temporary", scene_id=f"scene:{number}",
                source_context=serialized({"narrative": narrative, "original_dialogues": original}),
                character_context="char:1是林澈；char:2是苏晚。未设定性格或口癖。",
                adaptation_rules="只评分不改写。保留原文事实、否定含义和操作先后顺序。",
                unassessable_dimensions=["character_consistency"],
                lines=[{**original[0], "text": text}, original[1]])
            samples.append({"case": f"{name}_{label}", "request": request.model_dump(),
                "expected": {"原文事实与人物意图不变": expected},
                "review_focus": "关键词完整不等于含义正确，核对句法否定范围和操作顺序。"})
    random.Random(seed).shuffle(samples)
    for index, sample in enumerate(samples, 1):
        sample["request"]["artifact_id"] = f"sample:{index}"
    return samples
