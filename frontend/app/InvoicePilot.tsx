'use client';
import {useState} from 'react';

export default function InvoicePilot({api}:{api:(path:string,method?:string,body?:unknown)=>Promise<any>}) {
 const [cases,setCases]=useState<File>(),[labels,setLabels]=useState<File>();
 const [kind,setKind]=useState('rehearsal'),[independent,confirm]=useState(false),[budget,setBudget]=useState('5');
 const [key,setKey]=useState(''),[report,setReport]=useState<any>(),[busy,setBusy]=useState(false),[error,setError]=useState('');
 function clear(){setKey('');setReport(undefined);setError('')}
 async function run(){
   setBusy(true);setError('');
   try {
     if(key){setReport(await api('/soc/invoice-pilot/'+key+'/score','POST'));return}
     if(!cases||!labels)throw Error('Choose both CSV files.');
     const result=await api('/soc/invoice-pilot/freeze','POST',{cases:await cases.text(),labels:await labels.text(),kind,independent_labels:kind==='pilot'&&independent,budget:Number(budget)});
     setKey(result.study_id);
   }catch(e){setError((e as Error).message)}finally{setBusy(false)}
 }
 function download(){const url=URL.createObjectURL(new Blob([JSON.stringify(report,null,2)],{type:'application/json'}));
   const a=document.createElement('a');a.href=url;a.download='invoice-evaluation.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)}
 return <section className="box"><div className="boxhead"><h2>Invoice pilot</h2></div><div className="vault">
 <p>Choose the two example files in the pilot folder for a synthetic rehearsal. For an independent pilot, collect blind reviewer labels before importing.</p>
 <fieldset disabled={busy}><div className="planform">
 <label>Case records CSV<input type="file" accept=".csv" onChange={e=>{clear();setCases(e.target.files?.[0])}}/></label>
 <label>Reference labels CSV<input type="file" accept=".csv" onChange={e=>{clear();setLabels(e.target.files?.[0])}}/></label>
 <label>Study type<select value={kind} onChange={e=>{clear();setKind(e.target.value);confirm(false)}}><option value="rehearsal">Synthetic rehearsal</option><option value="pilot">Independent pilot</option></select></label>
 <label>Tool budget<input type="number" min="1" max="10" value={budget} onChange={e=>{clear();setBudget(e.target.value)}}/></label>
 </div>{kind==='pilot'&&<label><input type="checkbox" checked={independent} onChange={e=>{clear();confirm(e.target.checked)}}/> An independent reviewer labeled these cases blind.</label>}
 <button className="primary" disabled={!cases||!labels||(kind==='pilot'&&!independent)} onClick={run}>{report?'Refresh timing':key?'Run frozen evaluation':'Freeze import'}</button></fieldset>
 {error&&<p role="alert">{error}</p>}{key&&<p>Frozen study <code>{key}</code></p>}
 {report&&<><h3>{report.manifest.kind==='rehearsal'?'Synthetic rehearsal results':'Pilot results'}</h3><p>{report.total} cases · {report.timing}</p>
 <table><thead><tr><th>Measure</th><th>AgentLock</th><th>Finance-only baseline</th></tr></thead><tbody>
 {Object.entries({caught:'Discrepancies caught',missed:'Discrepancies missed',valid_flagged:'Valid claims flagged',undecided:'Undecided',precision:'Precision',recall:'Recall',coverage:'Coverage'}).map(([k,v])=><tr key={k}><th>{v}</th><td>{report.planner[k]}</td><td>{report.baseline[k]}</td></tr>)}</tbody></table>
 <button onClick={download}>Export report JSON</button><details><summary>Reference labels and planner receipts</summary>{report.cases.map((c:any)=><p key={c.case_id}>{c.case_id} · {c.reference} → {c.planner} · {c.receipts.join(', ')||'No calls'}</p>)}</details></>}
 </div></section>
}
