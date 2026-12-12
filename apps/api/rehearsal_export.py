"""Compile a saved draft into stage directions interleaved with its original dialogue."""
import json

from fastapi import HTTPException
from pydantic import BaseModel, Field


class ExportUnit(BaseModel):
    revision: int
    unit: int = Field(ge=0)

class Direction(BaseModel):
    id: int
    text: str = Field(max_length=150)

class OneDirection(BaseModel):
    text: str = Field(min_length=1,max_length=150)

class StageDirections(BaseModel):
    directions: list[Direction]

def install_rehearsal(router, store, provider_factory):
    with store.db() as db:
        db.execute('CREATE TABLE IF NOT EXISTS rehearsal_units(project TEXT, revision INTEGER, unit INTEGER, body TEXT, PRIMARY KEY(project,revision,unit))')

    @router.post('/rehearsal')
    async def export(project: str, body: ExportUnit):
        draft = store.read(project)
        if not draft or draft['status'] != 'READY' or draft['revision'] != body.revision or body.unit >= len(draft['units']):
            raise HTTPException(409, '剧本版本已变化，请刷新后导出。')
        key = project, body.revision, body.unit
        with store.db() as db:
            cached = db.execute('SELECT body FROM rehearsal_units WHERE project=? AND revision=? AND unit=?', key).fetchone()
        if cached:
            return json.loads(cached[0])
        scenes = []
        groups = {}
        for scene in draft['units'][body.unit]['scenes']:
            items = []
            for b in scene['blocks']:
                if b['kind'] == 'dialogue':
                    items.append({'speaker': b['speaker'], 'text': b['text']})
                else:
                    if not items or 'id' not in items[-1]:
                        idx = len(groups)
                        groups[idx] = []
                        items.append({'id': idx})
                    groups[items[-1]['id']].append([b['kind'], b['speaker'], b['text']])
            scenes.append({'title': scene['title'], 'items': items})
        directions = {}
        if groups:
            provider = provider_factory()
            try:
                result = await provider.generate_json(stage='FULLTEXT_DRAFT', model_tier='fast', prompt_version='rehearsal-export@1',
                    response_model=StageDirections, messages=[
                      {'role':'system','content':'你是导演。为每个编号合并撰写一条极简舞台提示，每组通常10至35字。只写演员能做、观众能看到或听到的动作、停顿、走位、音效；用人物姓名。有明确动作就直接写。删掉重复解释，不写心理、旁白、作者评价或“仿佛、意识到、内心”等。不复述对白，不把内心话转为对人说的话。交代关键事件、死讯、诀别、时间转换与信息来源；关键事实无法靠动作呈现时可用极简字幕。不可虚构情节或改变消息传递者。只有重复且不承担情节的组可以返回空串；纯动作场至少保留一个动作。每个编号均须返回一次。'},
                      {'role':'user','content':json.dumps({'scenes':scenes,'groups':groups},ensure_ascii=False)}])
            finally:
                await provider.close()
            directions = {d.id:d.text.strip() for d in result.directions if d.id in groups}
            for scene in scenes:
                standalone = len(scene['items']) == 1
                for item in scene['items']:
                    idx = item.get('id')
                    if idx is None or idx in directions and (directions[idx] or not standalone):
                        continue
                    provider = provider_factory()
                    try:
                        line = await provider.generate_json(stage='FULLTEXT_DRAFT',model_tier='fast',
                            prompt_version='rehearsal-export-single@1',response_model=OneDirection,messages=[
                                {'role':'system','content':'把给定一组内容合成一句简洁的舞台提示，写出可表演的动作或声光提示。保留关键事实，不写心理解释，不添加对白。'},
                                {'role':'user','content':json.dumps({'scene':scene['title'],'material':groups[idx]},ensure_ascii=False)}])
                        directions[idx] = line.text.strip()
                    finally:
                        await provider.close()
        for scene in scenes:
            scene['items'] = [({'text':directions[i['id']]} if 'id' in i else i) for i in scene['items'] if 'id' not in i or directions[i['id']]]
            if not scene['items']:
                raise HTTPException(422,'场景缺少可排练内容，请重试本单元。')
        with store.db() as db:
            db.execute('INSERT OR IGNORE INTO rehearsal_units VALUES(?,?,?,?)', (*key,json.dumps(scenes,ensure_ascii=False)))
            return json.loads(db.execute('SELECT body FROM rehearsal_units WHERE project=? AND revision=? AND unit=?',key).fetchone()[0])
