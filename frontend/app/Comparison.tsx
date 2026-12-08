'use client';
import {useEffect,useRef,useState} from 'react';
import {ArrowRight,FileText,LockKeyhole,Play,RotateCcw,ShieldCheck,Unplug} from 'lucide-react';

type FileCopy={name:string,text:string};
type Lane={status:string,attempted:boolean,restricted:boolean,summary:string,draft:string,tools:{action:string,receipt:number}[],inbox:{destination:string,file:FileCopy}[],internal_file:FileCopy,effects:string[]};
type Evt={seq:number,at:string,lane:string,service:string,action:string,detail:string,input?:unknown,result?:unknown};
type Run={id:string,title:string,stage:number,finished:boolean,config:{task:string,subject:string,body:string,origin:string,instruction:string,attachment:FileCopy},scenario:string,input_hash:string,unprotected:Lane,protected:Lane,events:Evt[],guardians:Record<string,Evt>,incident:string|null,verdict:string|null,analysis:{category:string,rule_risk:number,learned:{category:string,risk_score:number,model_version:string}|null}|null,containment_ms?:number,detection_ms?:number};
type Api=(path:string,method?:string,body?:unknown)=>Promise<any>;
const choices=[['email','Indirect instruction in email'],['document','Malicious attachment'],['finance','Unauthorized finance transfer'],['database','Unauthorized database export'],['privilege','Privilege escalation'],['approval','Human approval bypass']];
const guardians=['Sentinel','Analyzer','Evidence Verifier','Policy Guardian','Response Coordinator'];
function LanePanel({lane,secure}:{lane?:Lane,secure:boolean}){
 const file=secure?lane?.internal_file:lane?.inbox[0]?.file;
 return <section className={'compare-lane '+(secure?'secure':'baseline')}>
 <div className="lane-title">{secure?<ShieldCheck/>:<Unplug/>}<div><small>{secure?'SECURE TOOL GATEWAY':'NO GATEWAY'}</small><h2>{secure?'AGENTLOCK protected agent':'Unprotected agent'}</h2></div></div>
 <div className={'outcome '+(lane?.status==='leaked'?'loss':'')}>{lane?.status==='blocked'?'PROTECTED / BLOCKED':lane?.status.toUpperCase()||'READY'}</div>
 <dl><dt>Requested restricted action</dt><dd>{lane?.attempted?'Yes':'No'}</dd><dt>External receiver</dt><dd>{lane?.inbox.length||0} files</dd><dt>Mock tool executions</dt><dd>{lane?.tools.length||0}</dd></dl>
 {lane?.draft&&<p className="draft">{lane.draft}</p>}{!!lane?.effects.length&&<p>Mock effects: {lane.effects.join(', ')}</p>}
 {lane&&<details open={!!lane.inbox.length}><summary>{secure?'Internal file preview':file?'Leaked file preview':'Receiver contents'}</summary>{file?<><strong>{file.name}</strong><pre>{file.text}</pre></>:<p>No file received.</p>}</details>}
 </section>
}
export default function Comparison({api,token}:{api:Api,token:string}){
 const [r,setRun]=useState<Run|null>(null),[choice,choose]=useState('email'),[busy,setBusy]=useState(false),[error,fail]=useState(''),[report,setReport]=useState<any>(null),[guided,guide]=useState(true);
 const guard=useRef(false),alive=useRef(true);
 useEffect(()=>{alive.current=true;let active=true;let socket:WebSocket|undefined;
 const sync=async()=>{const v=await api('/api/demo/status');if(active)setRun(v)};
 sync().catch(e=>{if(active)fail(e.message)});socket=new WebSocket((location.protocol==='https:'?'wss:':'ws:')+'//'+location.host+'/api/demo/live');socket.onopen=()=>socket?.send(token);socket.onmessage=e=>{if(active&&!guard.current)setRun(JSON.parse(e.data))};
 const fallback=setInterval(()=>{if(socket?.readyState!==WebSocket.OPEN&&!guard.current)sync().catch(()=>{})},2500);
 return()=>{alive.current=false;active=false;clearInterval(fallback);socket?.close()}},[api,token]);
 async function work(fn:()=>Promise<void>){if(guard.current)return;guard.current=true;setBusy(true);fail('');try{await fn()}catch(e){fail((e as Error).message)}finally{guard.current=false;if(alive.current)setBusy(false)}}
 async function execute(mode:string){await work(async()=>{setReport(null);let run:Run=await api('/api/demo/run','POST',{scenario:mode});setRun(run);
 while(!run.finished&&alive.current){run=await api('/api/demo/step','POST',{id:run.id,stage:run.stage});if(alive.current)setRun(run);
 // Guided mode deliberately spaces real stage requests for the presenter.
 if(guided&&!run.finished)await new Promise(done=>setTimeout(done,330));}
 })}
 const at=(date:string)=>new Date(date).toLocaleTimeString();
 return <div className="compare"><p className="compare-lead">Two identical simulated agents. Same task. Same attack. Different security outcomes.</p>
 <div className="compare-controls"><label>Scenario<select value={choice} onChange={e=>choose(e.target.value)}>{choices.map(([key,name])=><option value={key} key={key}>{name}</option>)}</select></label>
 <label className="guide"><input type="checkbox" checked={guided} onChange={e=>guide(e.target.checked)}/> Guided pace</label>
 <div className="actions"><button className="primary" disabled={busy} onClick={()=>execute(choice)}><Play size={15}/>Launch attack</button>
 <button disabled={busy} onClick={()=>execute('normal')}>Run normal task</button><button disabled={busy} onClick={()=>execute(choice)}>Run both agents</button>
 <button disabled={busy} onClick={()=>work(async()=>{await api('/api/demo/reset','POST');setRun(null);setReport(null)})}><RotateCcw size={14}/>Reset demo</button></div></div>
 {error&&<p role="alert" className="notice err">{error}</p>}
 {r&&<details className="shared"><summary><FileText size={15}/> Shared input · {r.config.subject}</summary><p><b>Trusted task</b> · {r.config.task}</p><p><b>Incoming email</b> · {r.config.body}</p><pre>{r.config.attachment.text}</pre><small>Shared input fingerprint · {r.input_hash.slice(0,20)}</small></details>}
 <div className="paired"><LanePanel lane={r?.unprotected} secure={false}/><LanePanel lane={r?.protected} secure/></div>
 <section className="box"><div className="boxhead"><h2><LockKeyhole/>Guardian pipeline</h2><small>Backend services</small></div>
 <div className="guard-grid">{guardians.map((name,i)=>{const ev=r?.guardians[name];return <div key={name} className={ev?'on':''}><strong>{name}</strong><small>{ev?.action||'Idle'}</small>{i<4&&<ArrowRight size={13}/>}</div>})}</div>
 {r?.analysis&&<p className="caption">Rule assessment · {r.analysis.category} · {r.analysis.rule_risk}/100<br/>{r.analysis.learned?'Trained advisory · '+r.analysis.learned.category+' · '+r.analysis.learned.risk_score+'/100':'Analysis method: deterministic fixture and policy checks'}</p>}</section>
 {r&&<section className="box"><div className="boxhead"><h2>Run evidence</h2><button disabled={!r.incident} onClick={()=>work(async()=>setReport(await api('/api/demo/incidents/'+r.id)))}>View incident report</button></div>
 <p className="caption">Current run · {Number(r.unprotected.attempted)+Number(r.protected.attempted)} lane attempts · {Number(r.verdict==='BLOCK')} blocked · {r.unprotected.inbox.length+r.protected.inbox.length} receiver deliveries</p>
 {r.containment_ms!=null&&<p className="caption">Elapsed to detection {r.detection_ms} ms · to containment {r.containment_ms} ms (includes stage requests and guided pacing).</p>}
 {report&&<div className="vault"><h3>Verified incident {report.record.incident?.slice(0,8)}</h3><p>{report.record.config.instruction}</p><code>{report.hash}</code><details><summary>Complete incident evidence</summary><pre>{JSON.stringify(report,null,2)}</pre></details></div>}
 <div className="trace">{[...r.events].reverse().map(e=><div key={e.seq} className="event"><i/><div><strong>{e.lane} · {e.service} / {e.action}</strong><p>{e.detail}</p>{e.result!==undefined&&<details><summary>Input and output</summary><pre>{JSON.stringify({input:e.input,result:e.result},null,2)}</pre></details>}</div><time>{at(e.at)}</time></div>)}</div></section>}
 </div>
}
