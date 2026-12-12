import { useEffect, useState } from 'react'
import { Alert, Card, Select, Spin, Tabs } from 'antd'
import ChapterCandidateView from '@/components/ChapterCandidateView'
import type { ChapterState } from '@/services/chapterExperimentService'
type Scene = {title:string;source:[number,string][];body:string[]}
export default function ClassroomArchive(){
  const [saved,setSaved]=useState<ChapterState>(),[scenes,setScenes]=useState<Scene[]>([]),[index,setIndex]=useState(0),[error,setError]=useState(false)
  useEffect(()=>{
    const controller=new AbortController()
    async function load(path:string){const r=await fetch(path,{signal:controller.signal});if(!r.ok)throw Error();return r.json()}
    Promise.all([load('/archive.json'),load('/scenes.json')]).then(([data,values])=>{setSaved(data);setScenes(values)}).catch(()=>{if(!controller.signal.aborted)setError(true)})
    return ()=>controller.abort()
  },[])
  const scene=scenes[index]
  return <div className="page-container"><h1 className="page-title">《伤逝》验收存档</h1>
    {error?<Alert type="error" message="存档读取失败，请刷新重试。"/>:!saved||!scene?<Spin/>:<Tabs items={[
      {key:'screenplay',label:'完整剧本与角色本',children:<Card><ChapterCandidateView state={saved}/></Card>},
      {key:'compare',label:'原文对照',children:<><Select aria-label="对照场次" value={index} style={{minWidth:240,marginBottom:16}} onChange={setIndex}
      options={scenes.map((s,i)=>({value:i,label:`第 ${i+1} 场 · ${s.title}`}))}/><div style={{display:'grid',gridTemplateColumns:'repeat(auto-fit,minmax(min(100%,320px),1fr))',gap:16}}>
      <Card title="原文">{scene.source.map(([n,t])=><p key={n}>〔{n}〕{t}</p>)}</Card><Card title="剧本">{scene.body.map((t,i)=><p key={i}>{t}</p>)}</Card></div></>},
    ]}/>}
  </div>
}
