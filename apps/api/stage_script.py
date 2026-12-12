"""Stage a unit as a compact exchange, preserving its reading draft and source anchors."""
import json
import re

from pydantic import BaseModel, Field, create_model


class Cue(BaseModel):
    actor:str = Field(max_length=35)
    text:str = Field(min_length=1,max_length=90)
    evidence:int = Field(ge=1)
class Exchange(BaseModel):
    direction: Cue | None = Field(description='至多一个精简的舞台提示，多个小动作合成一个节拍')
    lines: list[Cue] = Field(max_length=3,description='按原文顺序的可说台词。有交流时写出对手的接话，真正的默场留空')

def check_attribution(blocks):
    assigned={}
    for b in blocks:
        if b['kind']!='dialogue':continue
        quote=b['text'].strip('“”「」 ')
        if len(quote)<6 or quote not in b['source_quote']:continue
        key=(tuple(b['source_ids']),b.get('source_offset'),quote)
        previous=assigned.setdefault(key,b['speaker'])
        if previous!=b['speaker']:
            raise ValueError('原段：同一句引语同时分给了'+previous+'和'+b['speaker']+'，请结合上下段确定说话人：'+quote[:35])

async def stage_unit(source, roles, index, provider_factory, feedback='', verse=None):
    evidence=[(i,s['original_text']) for i,s in enumerate(source)]
    # Contiguous windows make every part of the source available in chronological order.
    count=min(4,len(evidence))
    groups=[evidence[n*len(evidence)//count:(n+1)*len(evidence)//count] for n in range(count)]
    fields={f'part_{i+1}':(Exchange,...) for i in range(count)}
    schema=create_model('RehearsalSequence',title=(str,...),**fields)
    payload={}
    offset=0
    for key,group in zip(fields,groups):
        payload[key]=[(offset+j,t) for j,(_,t) in enumerate(group,1)]
        offset+=len(group)
    provider=provider_factory()
    try:
        result=await provider.generate_json(stage='FULLTEXT_DRAFT',model_tier='fast',prompt_version='rehearsal-exchanges@5',response_model=schema,messages=[
            {'role':'system','content':"""写演员拿到就能说和演的剧本。读完四组原文，再按组各写一次关系或处境变化。先辨认“我”、他、她和引号后的说话人，再安排交谈。每组最多一个短动作提示、最多三条需要根据非直接引语改编的台词。原文明确说出的引语由系统另行完整保留，勿改写或在其他段号重复引用它们。有直接引语的段落以动作提示为主。独处只留一句短独白，其余化作动作；多人在场才写一问一答或打断。禁止把作者概述改成对方的自我解释。原文不记得具体话时不能借另一场名言来填。重大消息让演员在台上念出或说明内容。保留选择与后果、出入场、回忆和现在的转换，场名只写地点或事件。direction填做动作的人和可见动作；lines填角色、台词和逐条支持该内容的原段编号，纯表情、停顿及省略号只能放direction。对话按接话顺序，避免同一人连说。角色不得预知后文；只在原文确实交谈处据意拟短句。临交稿前校对物品属于谁、关键原话由谁说、消息谁先知道。"""},
            {'role':'user','content':json.dumps({'可用角色':roles,'场次':index+1,'原文':payload,'上次检查':feedback},ensure_ascii=False)}])
    finally: await provider.close()
    blocks=[]
    for key in fields:
        part = getattr(result,key)
        cues = [('dialogue',cue) for cue in part.lines]
        if part.direction:
            position=next((j for j,(_,c) in enumerate(cues) if c.evidence>=part.direction.evidence),len(cues))
            cues.insert(position,('action',part.direction))
        if not cues and not any(any(c in t for c in '“「『‘\"') for _,t in groups[list(fields).index(key)]): raise ValueError('原段：空节拍，请保留原文事件')
        for kind,cue in cues:
            if cue.evidence>len(evidence):raise ValueError('原段：引文编号超出原文')
            actor=cue.actor.strip()
            if actor in ('','他','她','我','待定人物'):raise ValueError('原段：'+key+' 缺少可分配的角色或动作执行者，请填写actor')
            paragraph,quote=evidence[cue.evidence-1]
            line=cue.text.strip()
            if not line:raise ValueError(key+' 内容为空')
            if kind=='dialogue' and not re.search(r'[^\W_]',re.sub(r'（[^）]*）|\([^)]*\)|【[^】]*】','',line)):
                raise ValueError('原段：台词只有表情或停顿，请把沉默保留为动作')
            if kind=='action' and not line.startswith(actor):line=actor+'：'+line
            blocks.append({
                'kind': kind, 'speaker': actor if kind == 'dialogue' else '', 'text': line,
                'source_ids': [source[paragraph]['id']], 'source_quote': quote, 'stage_turn': key,
                'concern': '', 'reviewed': False, 'id': f'{index}:0:{len(blocks)}',
            })
    from apps.api.stage_quotes import preserve_quotes
    blocks, quote_audit = await preserve_quotes(source, roles, blocks, index, provider_factory, verse or {})
    check_attribution(blocks)
    if not any(b['kind']=='dialogue' for b in blocks):
        speech=re.compile(r'(?:说|问|答|喊|叫道)[：:，]?\s*[“「]|[”」]\s*(?:她|他|我)?(?:说|问|答)')
        if any(speech.search(s['original_text']) for s in source):
            raise ValueError('原段：全场仅有动作，请保留原文明确说出的台词')
    return {
        'scenes': [{'title': result.title, 'blocks': blocks}],
        'character_notes': [], 'quote_audit': quote_audit,
    }
