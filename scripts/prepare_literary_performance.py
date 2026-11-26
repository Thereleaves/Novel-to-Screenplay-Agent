"""Prepare an explicit, offline performance adaptation, never edit the candidate."""
import hashlib
import json
from pathlib import Path


def prepare():
    base = Path(__file__).resolve().parents[1] / 'data/real_acceptance/literary-kong-yiji-cast-review-20261126'
    parent = base / 'reading-state-v2.json'
    digest = hashlib.sha256(parent.read_bytes()).hexdigest()
    if digest != 'd8fcc43e9efc816f12671edbb257d158a04d69ce7b2b40b2439939015771a922':
        raise ValueError('PARENT_CHANGED')
    state = json.loads(parent.read_text())
    choices = [
        ('孔乙己向小伙计问话。', '惯常掌柜背景不作为现场动作；不能谈天的判断不直接演出。', '有一回对我说道'),
        ('小伙计略略点一点头。', '叙述者改用角色称呼；他说由下一角色标签表达。', '我略略点一点头。他说'),
        (None, '不作为对白；轻视可参考后续不理会，但不声称完整传达讨饭一样的人的评价。', '我想，讨饭一样的人，也配考我么？'),
        ('小伙计回过脸去，不再理会孔乙己。孔乙己等了许久，语气恳切。', '只保留原文已有动作、等待与语气。', '便回过脸去，不再理会。孔乙己等了许久，很恳切的说道'),
        (None, '等级差距与茴香豆不上账的具体事实未由动作完整传达；正文暂省略，不能认定完整保真。', '我暗想我和掌柜的等级还很远呢，而且我们掌柜也从不将茴香豆上帐'),
        ('小伙计懒懒地回答。', '使用原文语气指导；又好笑又不耐烦仅供演员理解，不添加冷笑或翻白眼。', '又好笑，又不耐烦，懒懒的答他道'),
        ('孔乙己显出极高兴的样子，用两个指头的长指甲敲着柜台，点头。', '保留原文已有表情与动作。', '孔乙己显出极高兴的样子，将两个指头的长指甲敲着柜台，点头说'),
        ('小伙计努着嘴走远。孔乙己刚用指甲蘸了酒，正要在柜上写字，随后叹一口气，露出惋惜的神色。', '保留离开、蘸酒、准备写字、叹气；不把想写字改成已写成，不额外添加动作。', '我愈不耐烦了，努着嘴走远。孔乙己刚用指甲蘸了酒，想在柜上写字，见我毫不热心，便又叹一口气，显出极惋惜的样子。'),
    ]
    blocks = state['generation_result']['candidate']['screenplay']['scenes'][0]['blocks']
    actions = []
    for block, (text, note, quote) in zip([b for b in blocks if b['block_type'] == 'ACTION'], choices, strict=True):
        sid = block['source_span_ids'][0]
        source = next(s for s in state['source_spans'] if s['id'] == sid)
        if quote not in source.get('normalized_text', source['original_text']):
            raise ValueError('SOURCE_QUOTE_CHANGED')
        actions.append({'block_id': block['id'], 'scene_id': block['scene_id'], 'before': block['text'],
                        'text': text, 'note': note, 'citations': [{'span_id': sid, 'quote': quote}]})
    state['performance_review'] = {
        **{k: state['snapshot'][k] for k in ['project_id', 'run_id', 'source_sha256']},
        'revision': state['revision'], 'reviewer': 'AGENT',
        'reason': '第一人称动作改为角色称呼；对白不改；心理信息不擅自转为画外音，未传达内容在附录披露。待用户内容验收。',
        'roles': [{'character_id': 'char:literary-kong-yiji:0002', 'original_name': '我',
                   'label': '小伙计', 'reason': '本次经用户确认的叙述者表演称呼，不另建角色。'}],
        'actions': actions,
    }
    with (base / 'performance-state-v1.json').open('x') as handle:
        json.dump(state, handle, ensure_ascii=False, indent=2)


if __name__ == '__main__':
    prepare()
