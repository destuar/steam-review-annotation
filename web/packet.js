/* A rater sees the frozen rubric, shuffled texts and their own saved work. */
const packet = JSON.parse(document.getElementById("assignment-data").textContent);
packet.units=shuffle(packet.units,packet.orderSeed);
const key="packet:"+packet.token;
const root=document.getElementById("app");
let work={revision:0,index:0,answers:{},final:null,created:now()}, durable=true,busy=false;
let message="";
function submission(finalTime) {
 return {type:finalTime?"rwb-return-v1":"rwb-draft-v1",study:packet.study,phase:packet.phase,slot:packet.slot,token:packet.token,version:packet.version,submitted:finalTime,answers:Object.values(work.answers)};
}
function downloadProgress(){
 fileDownload("rater-"+(packet.slot+1)+"-progress.json",JSON.stringify(submission(null),null,2));
}
async function persist(next){
 if(durable){next.revision=work.revision+1;try{await dbWrite(key,next,work.revision);}catch(e){throw e;}}
 work=next;
}
function renderPacket(){
 const u=packet.units[work.index], a=work.answers[u.id]??{}, n=Object.keys(work.answers).length, total=packet.units.length;
 root.innerHTML='<main class="packet"><header class="pktbar">'+brand+'<span class="tag">'+esc(packet.phase==="main"?"Main round":"Pilot round")+' · '+esc(packet.version)+'</span></header><div class="pagehead"><div><h1>'+esc(packet.title)+'</h1><p>Independent assignment for '+esc(packet.name)+'</p></div></div>'+
 (message?'<p class="hint" role="status">'+esc(message)+'</p>':'')+
 (!durable?'<p class="hint">Browser saving is unavailable. Download a progress file before closing this page.</p>':'')+
 '<div class="split"><b>'+fmt(n)+' of '+fmt(total)+' labeled</b><small>'+ (work.final?'Finalized':durable?'Saved on this device':'In memory')+'</small></div><div class="progress"><div style="width:'+100*n/total+'%"></div></div>'+
 (work.final?'<section class="card"><h2>Assignment complete</h2><p class="panelnote">Your final ratings are in this checkout. Once everyone has locked their ratings, commit and push your file on main.</p><pre class="textblock">git add studies/'+esc(packet.study)+'/'+esc(packet.phase)+'/returns/rater-'+(packet.slot+1)+'.json\ngit commit -m "Finalize rater '+(packet.slot+1)+' ratings"\ngit pull --rebase origin main\ngit push origin main</pre></section>':
 '<section class="card"><div class="split"><h2>Review '+fmt(work.index+1)+'</h2><small>of '+fmt(total)+'</small></div><div class="review textblock" tabindex="0">'+esc(u.text)+'</div><details><summary>Read the frozen codebook</summary>'+bookView(packet.book)+'</details><form id="vote"><h3>'+esc(packet.book.question)+'</h3><div class="formgrid sectionGap">'+[1,0].map(v=>'<label class="choice"><input type="radio" name="label" value="'+v+'" required '+(a.label===v?'checked':'')+'> '+LABELS[v]+'</label>').join('')+'</div><p class="panelnote">'+esc(packet.book.rules)+'</p><label class="field">Coding note <small>Optional, up to 4,000 characters</small><textarea name="note" maxlength="4000">'+esc(a.note)+'</textarea></label><label class="choice sectionGap"><input type="checkbox" name="flag" '+(a.flag?'checked':'')+'>Flag for discussion after independent coding</label><div class="actions"><button class="btn primary" type="submit">Save rating</button><button type="button" class="btn" id="previous" '+(work.index===0?'disabled':'')+'>Previous</button><button type="button" class="btn" id="next" '+(work.index===total-1?'disabled':'')+'>Next</button></div></form></section>'+
 '<section class="card"><h2>Assignment files</h2><p class="panelnote">A progress file lets you resume on another device. Finalizing locks your saved ratings.</p><div class="actions"><button class="btn" id="draft">Download progress</button><button class="btn" id="restore">Restore progress</button><button class="btn primary" id="finish" '+(n===total?'':'disabled')+'>Finalize assignment</button><input type="file" accept=".json" id="draftFile" hidden></div></section>')+'</main>';
 const at=id=>document.getElementById(id);
 window.onbeforeunload=null;
 if(work.final)return;
 let dirty=false;at("vote").oninput=()=>dirty=true;
 const run=async fn=>{if(busy)return;busy=true;try{await fn();}catch(e){message=e.message;}finally{busy=false;renderPacket();}};
 const canLeave=()=>!dirty||confirm("Discard the unsaved changes to this review?");
 at("vote").onsubmit=e=>{e.preventDefault();const f=new FormData(e.target);run(async()=>{const next=copy(work);next.answers[u.id]={id:u.id,label:Number(f.get("label")),note:f.get("note"),flag:f.get("flag")==="on",time:now()};
 const unseen=packet.units.findIndex((v,i)=>i>work.index&&!next.answers[v.id]);const any=packet.units.findIndex(v=>!next.answers[v.id]);
 next.index=unseen>=0?unseen:any>=0?any:work.index;await persist(next);message=Object.keys(next.answers).length===total?"All ratings saved. Review them or finalize your assignment.":"Rating saved.";});};
 for(const [id,step] of [["previous",-1],["next",1]])at(id).onclick=()=>{if(canLeave())run(async()=>{await persist({...work,index:work.index+step});message="";});};
 at("draft").onclick=downloadProgress;at("restore").onclick=()=>at("draftFile").click();
 at("draftFile").onchange=e=>run(async()=>{const d=JSON.parse(await e.target.files[0].text());
 if(d.type!=="rwb-draft-v1"||d.token!==packet.token||d.study!==packet.study||d.version!==packet.version||d.phase!==packet.phase||d.slot!==packet.slot||!Array.isArray(d.answers))throw Error("This progress file belongs to a different assignment.");
 const incoming=new Set(d.answers.map(a=>a.id));validVotes(d.answers,packet.units.filter(x=>incoming.has(x.id)));
 const answers={...work.answers};for(const a of d.answers){if(answers[a.id]&&JSON.stringify(answers[a.id])!==JSON.stringify(a))throw Error("Conflicting saved ratings. Open the assignment in a fresh browser to restore this file.");answers[a.id]=a;}
 await persist({...work,answers,index:Math.max(0,packet.units.findIndex(x=>!answers[x.id]))});message="Progress restored.";});
 at("finish").onclick=()=>{if(canLeave()&&confirm("Lock these "+total+" ratings and write your final return to this checkout?"))run(async()=>{validVotes(Object.values(work.answers),packet.units);const finalTime=now();await localAction("final",submission(finalTime));work={...work,final:finalTime};message="Final ratings written to this checkout.";});};
 window.onbeforeunload=e=>{if(dirty){e.preventDefault();e.returnValue="";}};
}
(async()=>{try{const saved=await dbRead(key);if(saved)work=saved;}catch{durable=false;}
 if(packet.previous){work.answers=Object.fromEntries(packet.previous.answers.map(a=>[a.id,a]));work.final=packet.previous.submitted;}
 renderPacket();})();
