"""Review a generated scene against the same source before publishing it."""
import json
import re
from typing import Literal

from pydantic import BaseModel, Field


class Change(BaseModel):
    line: int = Field(ge=1)
    kind: Literal['action','dialogue','omit']
    actor: str = Field(default='',max_length=35)
    text: str = Field(default='',max_length=90)
    evidence: int = Field(default=0,ge=0)
class Review(BaseModel):
    changes: list[Change]

async def review_scene(scene,source,roles,provider_factory):
    lines=scene['blocks']
    indexed={s['id']:i for i,s in enumerate(source,1)}
    evidence=[(s['id'],part.strip()) for s in source
              for part in re.findall(r'[^。！？；]+[。！？；]*',s['original_text']) if part.strip()]
    provider=provider_factory()
    try:
        result=await provider.generate_json(stage='FULLTEXT_DRAFT',model_tier='fast',prompt_version='stage-table-read@3',response_model=Review,messages=[
            {'role':'system','content':"""担任排练导演，把每条动作当作要演员当场照做的指令。如果看不见也听不到，必须替换成一个表演动作，或者删掉。不能保留“想起、知道、决定、感到、心想、经过思量、仿佛看见、灵魂受到震动”一类心理旁述，禁止要求演员表演抽象比喻。把通知、转述中的关键消息清楚说给观众听。输出有问题行的替换或删减；其余不动。必须修复：作者对人物的评价被放进人物嘴里用第三人称自称、内心被说给本不知情的人、原文没明说的话冒充原话、传信者错位、编造信件或死因、人物刚退场下一句突然在场。问句要让对手听懂，回应要接住对方。两人确有交谈而原文省略措辞时，可以据意写成短促自然的第一人称问答。原文说不记得对方是否说话，就用动作承载，不替对方发言。
实物消息应让台下听懂或看懂，不能只写看了一眼纸条而不交代内容。心理和形容词改成可见动作；同一节拍连续动作多于两条时合并或删除重复动作，留下演员可执行的一拍。通过开场动作和灯区明确不同时空和上场人物。不要掩盖真正要发生的事。结尾的动作与下一次开场要能接上。每次替换的 evidence 必须选能支持这行内容的原句编号，omit用0。删除揣测心情的部分，写动作时只保留演员能主动做的事。不能通过补写小说没有的剧情解决问题。动作要给出主语，actor栏留空；对话的actor是可分配的角色。每个行号最多返回一次。"""},
            {'role':'user','content':json.dumps({'name':scene['title'],'roles':roles,'原句(编号,段号,内容)':[(i,indexed[k],q) for i,(k,q) in enumerate(evidence,1)],'lines':[(i,b['speaker'] or '动作',b['text'],[indexed[k] for k in b['source_ids']]) for i,b in enumerate(lines,1)]},ensure_ascii=False)}])
    finally:await provider.close()
    edits={c.line:c for c in result.changes}
    if len(edits)!=len(result.changes) or any(i>len(lines) for i in edits):raise ValueError('原段校验：修改行号无效')
    revised=[]
    for i,b in enumerate(lines,1):
        change=edits.get(i)
        if change:
            if change.kind=='omit':continue
            if not 1<=change.evidence<=len(evidence): raise ValueError('围读修订引用编号超出范围')
            paragraph,quote=evidence[change.evidence-1]
            if not change.text.strip() or change.kind=='dialogue' and change.actor.strip() in ('','他','她','我','待定人物'):raise ValueError('原段校验：围读缺少内容或角色')
            b=dict(b,kind=change.kind,text=change.text.strip(),speaker=change.actor.strip() if change.kind=='dialogue' else '',source_ids=[paragraph],source_quote=quote)
        revised.append(b)
    if not revised:raise ValueError('原段校验：场内没有可表演内容')
    scene['blocks']=revised
