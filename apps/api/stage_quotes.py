"""Keep attributed direct speech verbatim, including repeated and continued lines."""
import json
import re
from typing import Literal

from pydantic import BaseModel, Field, create_model


class Attribution(BaseModel):
    kind: Literal['speech', 'relay', 'thought', 'other']
    actor: str = Field(max_length=50)


def quotation_parts(source):
    pairs = {'“': '”', '「': '」', '『': '』', '‘': '’', '"': '"'}
    stack = []
    found = []
    group = 0
    for i, span in enumerate(source):
        text = span['original_text']
        start = 0
        first = len(text) - len(text.lstrip())
        for pos, char in enumerate(text):
            if stack and char == stack[-1]:
                stack.pop()
                if not stack and text[start:pos].strip():
                    found.append((i, start, text[start:pos].strip(),group))
            elif char in pairs:
                if pos == first and len(stack) == 1 and stack[0] == pairs[char]:
                    start = pos + 1
                    continue
                if not stack:
                    group += 1
                    start = pos + 1
                stack.append(pairs[char])
        if stack and text[start:].strip():
            found.append((i, start, text[start:].strip(),group))
    return found


def verse_candidates(spans):
    """Find short verse lines following an explicit singing cue, across unit boundaries."""
    cue = None
    result = {}
    for i,span in enumerate(spans):
        text=span['original_text'].strip()
        if re.search(r'(?:唱|歌)[^。！？：:]{0,12}[：:]$',text):
            cue=' '.join(s['original_text'] for s in spans[max(0,i-1):i+1])[-300:]
        elif cue and 1<len(text)<=60 and not re.search(r'[“”「」]|[。！？][^。！？]+[。！？]',text):
            result[span['id']]=cue
        else:
            cue=None
    return result


async def preserve_quotes(source, roles, blocks, index, provider_factory, verse):
    found = quotation_parts(source)
    introductions={}
    for p,span in enumerate(source):
        if span['id'] in verse:
            anchor=verse[span['id']]
            introductions[p+1]=anchor
            found.append((p,0,span['original_text'],anchor))
    found.sort(key=lambda q:q[:2])
    if not found:
        return blocks, []
    audit = []
    provider = provider_factory()
    try:
        for start in range(0, len(found), 16):
            batch = found[start:start+16]
            refs = [(n, p+1, q) for n,(p,_,q,_) in enumerate(batch,start+1)]
            schema=create_model('SourceVoices',**{f'q{n}':(Attribution,...) for n,_,_ in refs})
            result = await provider.generate_json(stage='FULLTEXT_DRAFT',model_tier='fast',
                prompt_version='spoken-source-attribution@1',response_model=schema,messages=[
                {'role':'system','content':'为给出的每个q编号填写kind和actor。无引号唱词候选依据引入原段判断唱者，若实为后续叙事则归other。speech=说出、唱出、喊出（包括独处自言自语）；relay=在场讲述者引述以前的话，以实际在场说话人为actor；thought=只是在心中想，没有开口；other=单个术语、标题、书面引文或修辞。每号恰好一次。speech和relay一定保留，包括短答、反问、感叹、长篇讲述和连续多段发言。看引号前后提示与前后段，不要机械轮换人物。跨段重复开引号的长对白仍属同一讲述人，其内层引用不另派角色。actor采用人物表中可分配的短姓名或身份，不用代词。'},
                {'role':'user','content':json.dumps({'角色':roles,'上下文':[(i,s['original_text']) for i,s in enumerate(source,1)],'待判':refs,'无引号唱词的引入上下文':introductions},ensure_ascii=False)}])
            for n, _, _ in refs:
                a = getattr(result,f'q{n}')
                if a.kind in ('speech','relay') and a.actor.strip() in ('','他','她','我','待定人物'):
                    raise ValueError('原段：引语缺少可分配的说话人')
                audit.append(dict(number=n,**a.model_dump()))
    finally:
        await provider.close()
    by_id = {s['id']:i for i,s in enumerate(source)}
    spoken = {}
    first_voice={}
    for (p,pos,q,group),a in zip(found,audit):
        if group in first_voice and (isinstance(group,int) or a['kind'] in ('speech','relay')):
            a['kind'],a['actor']=first_voice[group]
        elif a['kind'] in ('speech','relay') or isinstance(group,int):
            first_voice[group]=(a['kind'],a['actor'])
        a.update(source_id=source[p]['id'],offset=pos)

        if a['kind'] in ('speech','relay'):
            spoken.setdefault(p, []).append((pos, {
                'kind': 'dialogue', 'speaker': a['actor'].strip(), 'text': q,
                'source_ids': [source[p]['id']], 'source_quote': q, 'source_offset': pos,
                'stage_turn': 'quoted', 'concern': '', 'reviewed': False,
            }))
    ordered = []
    for b in blocks:
        p = by_id[b['source_ids'][0]]
        if b['kind']=='dialogue' and p in spoken:
            continue
        ordered.append((p,-1,b))
    for p,lines in spoken.items():
        ordered.extend((p,pos,b) for pos,b in lines)
    ordered.sort(key=lambda item:item[:2])
    merged=[dict(b,id=f'{index}:0:{j}') for j,(_,_,b) in enumerate(ordered)]
    return merged, audit
