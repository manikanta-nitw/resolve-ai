"use strict";

const $=id=>document.getElementById(id)
const esc=v=>String(v??'').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;')
const money=v=>(v/100).toLocaleString('en-US',{style:'currency',currency:'USD'})
const line=(k,v)=>`<div class="row flex"><span>${esc(k)}</span><span class="mono">${esc(v)}</span></div>`
const btn=(op,text,primary=false)=>`<button data-op="${esc(op)}" class="${primary?'cta':''}">${esc(text)}</button>`
const nice=s=>s.replaceAll('_',' ').toLowerCase().replace(/^./,c=>c.toUpperCase())
const tabs=['Investigate','Approvals','Ledger','Evaluation']
let tab=tabs[0],id='',time=60,report=null,samples=[],enabled=false,busy=false,requests=[]
async function api(path,body){
 const res=await fetch(path,body===undefined?{}:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)})
 const data=await res.json().catch(()=>({}))
 if(!res.ok)throw Error(typeof data.detail==='string'?data.detail:'HTTP '+res.status)
 return data
}
function caseView(){
 const r=report
 return `<div class="grid"><section class="panel"><div class="pad"><h3>Scenario explorer</h3><p>One sample per scenario</p></div>
 ${samples.map(c=>`<button data-op="case:${esc(c.transaction_id)}" class="queue ${c.transaction_id===id?'selected':''}"><span class="flex">${nice(esc(c.scenario))}<b>${money(c.amount_cents)}</b></span><small>${esc(c.transaction_id.slice(0,8))}…</small></button>`).join('')}</section>
 <article class="panel pad"><div class="flex"><h2>Deposit investigation</h2><span class="tag blue">Sandbox</span></div>
 <label>Transaction UUID<input id="tx" value="${esc(id)}"></label>
 <div class="actions">${btn('60','Check at 60s',time===60)}${btn('180','Check at 180s',time===180)}</div>
 <p>Sample telemetry is used for eligible forecasts at 60s.</p>
 <div id="result">${r?`<div class="path"><div class="done"><small>AMOUNT</small><span>${money(r.transaction.amount_cents)}</span></div><div class="done"><small>MESSAGES</small><span>${r.payment_events.length}</span></div><div class="done"><small>LEDGER</small><span>${r.already_credited?'Credited':'Unposted'}</span></div></div>
 <div class="notice"><h3>T+${time}s · ${nice(esc(r.decision))}</h3><p>${esc(r.reason)}</p>
 ${r.ml_prediction?`<p><b>${r.ml_prediction.confidence_percentage}%</b> chance of confirmation by 180s · ${esc(r.ml_prediction.recommendation)}</p>`:''}</div>
 <div class="actions">${r.requires_approval&&time===180?btn('request','Request human approval',true):''}${enabled?btn('opinion','Get paid model opinion'):''}</div>
 ${r.requires_approval&&time===60?'<p>Check at 180s before requesting approval.</p>':''}
 <h3>Investigation brief</h3><div class="actions">${btn('brief','Explain locally')}${enabled?btn('draft','Generate paid AI draft'):''}</div>
 <div id="briefText" role="status"></div><p id="opinion"></p><br><h3>Evidence</h3>${line('Provider',r.transaction.status)}
 ${r.payment_events.map(e=>line('T+'+e.arrival_seconds+'s · '+e.event_status,money(e.amount_cents))).join('')}
 <br><h3>LangGraph trace</h3>${r.investigation_trace.map((s,i)=>line('0'+(i+1),s)).join('')}`:'<p>Select a case and check an observation time.</p>'}</div>
 <p>${enabled?'Optional model available · advisory only':'External model off · local rules and ML active'}</p></article></div>`
}
async function render(){
 const [h,d]=await Promise.all([api('/health'),api('/dashboard')])
 $('health').textContent=h.status
 let html=''
 if(tab===tabs[0])html=caseView()
 if(tab===tabs[1]){
 requests=(await api('/approvals?limit=100')).approvals
 html=requests.map(a=>`<section class="panel pad" style="margin-bottom:14px"><div class="flex"><h3>#${a.approval_id} · ${money(a.amount_cents)}</h3><span class="tag">${esc(a.status)}</span></div>
 <p class="mono">${esc(a.transaction_id)}</p>${line('Customer',a.customer_id)}
 ${(a.evidence?.events||[]).map(e=>line(e[3]+' · '+e[4]+'s',money(e[1])+' '+e[2])).join('')}
 ${a.status==='PENDING'?btn('review:'+a.approval_id,'Review request',true):line(a.reviewer,a.review_comment)}</section>`).join('')||'<div class="panel pad">No requests yet. Check a normal deposit at 180s and request human approval.</div>'
 }
 if(tab===tabs[2]){
 const [l,a]=await Promise.all([api('/ledger/summary'),api('/audit-logs')])
 html=`<div class="grid"><section class="panel pad"><h2>${esc(l.ledger_status)}</h2>${Object.entries(l).map(([k,v])=>line(nice(k),v)).join('')}</section><section class="panel pad"><h2>Latest audit events</h2>${a.logs.map(r=>line(r.action,r.transaction_id)).join('')||'<p>No activity recorded yet.</p>'}</section></div>`
 }
 if(tab===tabs[3]){
 const [m,r]=await Promise.all([api('/model/metrics'),api('/reconciliation?cutoff_seconds=180')])
 html=`<div class="grid"><section class="panel pad"><h3>Held-out synthetic data</h3><h2>${esc(m.model)}</h2>${Object.entries(m).filter(([k])=>k!=='model').map(([k,v])=>line(nice(k),Number(v).toFixed(4))).join('')}</section>
 <section class="panel pad"><h2>Reconciliation at 180s</h2>${Object.entries(r.decisions).map(([k,v])=>line(nice(k),v)+'<div class="rail"><div style="width:'+100*v/r.total_investigated+'%"></div></div>').join('')}</section></div>`
 }
 $('nav').innerHTML=tabs.map(t=>`<button data-op="${t}" class="${t===tab?'active':''}">${t}</button>`).join('')
 $('app').innerHTML=`<div class="flex title"><h1>${tab}</h1>${btn('refresh','Refresh')}</div><div class="metrics">${[['TRANSACTIONS',d.total_transactions],['PAYMENT EVENTS',d.payment_events],['PENDING REVIEW',d.pending_approvals],['POSTED',d.ledger_credits]].map(([k,v])=>`<div><small>${k}</small><strong>${v.toLocaleString('en-US')}</strong></div>`).join('')}</div>`+html
}
async function act(op){
 if(tabs.includes(op)){tab=op;report=null}
 else if(op==='refresh'){
 const s=await api('/lab/samples');samples=s.cases;enabled=s.model_enabled;report=null
 if(!id)id=(samples.find(c=>c.scenario==='DELAYED_CONFIRMATION')||samples[0])?.transaction_id||''
 }else if(op.startsWith('case:')){id=op.slice(5);report=null}
 else if(op==='60'||op==='180'){
 const next=$('tx').value.trim()
 if(!/^[a-f0-9-]{36}$/i.test(next))throw Error('Enter a valid transaction UUID.')
 const r=await api('/investigate/'+next+'?cutoff_seconds='+op,{latency_ms:450,failed_checks:1,retry_count:1,queue_size:100,provider_health:85})
 id=next;report=r.result;time=Number(op)
 }else if(op==='request'){
 if(!report?.requires_approval||time!==180||$('tx').value!==id)throw Error('Check this deposit at 180s.')
 await api('/approvals/request/'+id,{});tab='Approvals';report=null
 }else if(op.startsWith('review:')){
 const a=requests.find(i=>i.approval_id===Number(op.slice(7)))
 $('review').innerHTML=`<h2>Review #${a.approval_id}</h2><p>${esc(a.transaction_id)}</p><p>Approving records a persistent simulated credit of ${money(a.amount_cents)}.</p>
 <label>Reviewer<input id="who" maxlength="100"></label><label>Review note<input id="why" maxlength="500"></label>
 <div class="actions">${btn('APPROVE:'+a.approval_id,'Approve credit',true)}${btn('REJECT:'+a.approval_id,'Reject')}${btn('cancel','Cancel')}</div>`
 $('review').showModal();return
 }else if(op==='cancel'){$('review').close();return}
 else if(/^(APPROVE|REJECT):/.test(op)){
 const [decision,key]=op.split(':'),reviewer=$('who').value.trim(),comment=$('why').value.trim()
 if(reviewer.length<2||comment.length<5){alert('Enter a reviewer (2+ characters) and note (5+ characters).');return}
 $('review').close()
 const r=await api('/approvals/'+key+'/review',{decision,reviewer,comment})
 $('msg').textContent='Request #'+key+' · '+r.status
 }else if(op==='brief'||op==='draft'){
 if(!report||$('tx').value.trim()!==id)throw Error('Run the investigation for this UUID first.')
 const paid=op==='draft'
 if(paid&&!confirm('Send policy and synthetic event observations to OpenAI for a potentially billable draft?'))return
 const node=$('briefText')
 node.textContent='Checking evidence…'
 try{
 const b=await api('/lab/brief/'+id+'?cutoff_seconds='+time+'&external='+paid,{})
 if(b.decision!==report.decision||$('tx').value.trim()!==id)throw Error('Case changed. Investigate again.')
 node.innerHTML=`<div class="notice"><small>${esc(b.source)}</small><p>${esc(b.summary)}</p>
 <ul>${b.evidence.map(x=>'<li>'+esc(x)+'</li>').join('')}</ul>
 <b>Policy guidance</b><p>${esc(b.next_step)}</p><small>Read only · Cannot authorize credit</small></div>`
 }catch(e){node.textContent='';throw e}
 return
 }else if(op==='opinion'){
 if(!confirm('Send synthetic evidence to OpenAI for a potentially billable opinion?'))return
 const r=await api('/lab/opinion/'+id+'?cutoff_seconds='+time,{})
 $('opinion').textContent='Advisory only · '+r.opinion+' · '+(r.agrees?'Matches policy':'Disagrees with policy');return
 }
 await render()
}
async function run(op){
 if(busy)return
 busy=true;document.body.dataset.busy='yes';$('msg').textContent=''
 try{await act(op)}catch(e){$('msg').textContent=e.message+' Refresh before retrying.'}
 finally{busy=false;document.body.dataset.busy='no'}
}
document.addEventListener('click',e=>{const op=e.target.closest('button')?.dataset.op;if(op)run(op)})
document.addEventListener('input',e=>{if(e.target.id==='tx'){report=null;$('result').textContent='Run a fresh check for this ID.'}})
run('refresh')

