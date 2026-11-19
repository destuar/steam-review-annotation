const audit=JSON.parse(document.getElementById("audit").textContent);
const practice=JSON.parse(document.getElementById("practice").textContent);
const sections={overview:["Study overview","overview"],corpus:["Corpus profile","corpus"],setup:["Study setup","setup"],book:["Codebook","book"],team:["Rater assignments","team"],reliability:["Agreement","chart"],exports:["Research exports","export"]};
const key="coordinator:"+JSON.parse(document.getElementById("checkout-id").textContent);
let released, state,screen="overview",phase="pilot",frame=null,frameKey=null,busy=false,notice="",formDirty=false,metricsCache=new Map();
const fresh=()=>({type:"rwb-study-v1",id:crypto.randomUUID(),revision:0,created:now(),plan:{title:"Steam review usefulness · LLM gold set",corpus:"starfield",seed:"IST332-2026",main:100,pilot:0,design:"stratified",names:["Diego","Chen","Ninja"],rationale:"Three raters independently evaluate 100 shared reviews. Resolve disputed and flagged cases before comparing a fixed LLM classifier with the human reference."},book:copy(defaultBook),draw:null,rounds:{},log:[]});
const meta=()=>audit.corpora.find(c=>c.key===state.plan.corpus);
const hasDraw=()=>Boolean(state.draw);
const complete=r=>Boolean(r&&r.returns.every(Boolean));
const pct=v=>v===null?"—":(v*100).toFixed(1)+"%";
const kappa=v=>v===null?"Undefined":v.toFixed(3);
const sectionButton=(text,to,primary=false)=>'<button class="btn '+(primary?'primary':'')+'" data-nav="'+to+'">'+text+'</button>';
const btn=(id,title,kind="btn")=>'<button type="button" class="'+kind+'" id="'+id+'">'+title+'</button>';
const actionBtn=(act,title)=>'<button type="button" class="linkbtn" data-nav="'+act+'">'+title+'</button>';
const metric=(i,label,value,sub)=>'<div class="metric"><div class="metricTop"><span class="metricIcon">'+icon(i)+'</span>'+label+'</div><strong>'+value+'</strong><small>'+sub+'</small></div>';
const field=(title,body,wide=false)=>'<label class="field '+(wide?'wide':'')+'">'+title+body+'</label>';
const input=(id,v,more='')=>'<input id="'+id+'" value="'+esc(v)+'" '+more+'>';
const pairsOf=(rows,fun)=>rows.map(fun).join('');
const describeDesign=()=>state.plan.design==="stratified"?"Proportional by playtime":"Simple random";
function currentPhase(){return state.rounds.main?"main":state.rounds.pilot?"pilot":state.plan.pilot?"pilot":"main";}
function stepStatus(){if(!hasDraw())return "Draft";if(!state.rounds.main)return complete(state.rounds.pilot)?"Pilot review":"Pilot coding";if(!complete(state.rounds.main))return "Main coding";return unresolved("main").length?"Adjudication":"Completed";}
function head(title,sub,action=""){return '<div class="pagehead"><div><h1>'+title+'</h1><p>'+sub+'</p></div>'+action+'</div>';}
function tile(i){return '<span class="tile">'+icon(i)+'</span>';}
function row(i,title,sub,action){return '<div class="row"><div class="rowContent">'+tile(i)+'<div><h3>'+title+'</h3><p>'+sub+'</p></div></div>'+action+'</div>';}
function blank(i,title,desc,action){return '<section class="card empty">'+tile(i)+'<h2>'+title+'</h2><p>'+desc+'</p>'+action+'</section>';}
function syncFrozenRoster(study) {
 if (!study.draw || study.id !== released?.id || study.plan.names.every((name,i)=>name===released.plan.names[i])) return false;
 study.plan.names=[...released.plan.names];
 return true;
}
function log(s,event,detail){s.log.push({time:now(),event,detail});}
async function commit(next,event,detail=""){
 next.revision=state.revision+1;log(next,event,detail);
 await dbWrite(key,next,state.revision);state=next;formDirty=false;metricsCache.clear();
}
function toast(s){notice=s;const n=document.getElementById("toast");if(n)n.textContent=s;clearTimeout(toast.timer);toast.timer=setTimeout(()=>{notice="";if(n)n.textContent="";},5500);}
function modal(title,body,actions){const d=document.getElementById("dialog");d.innerHTML='<h2>'+title+'</h2>'+body+'<div class="actions">'+actions+'</div>';d.showModal();const c=d.querySelector("[data-close]");if(c)c.onclick=()=>d.close();}
async function guarded(fn){if(busy)return;busy=true;document.body.setAttribute("aria-busy","true");
 try{await fn();}catch(e){console.error(e);const d=document.getElementById("dialog");if(d?.open)d.close();modal("Action needs attention",'<p>'+esc(e.message||e)+'</p>','<button data-close class="btn">Close</button>');}
 finally{busy=false;document.body.removeAttribute("aria-busy");}}
function nav(to){if(!sections[to])return;if(formDirty&&!confirm("Leave without saving these edits?"))return;formDirty=false;screen=to;notice="";render();window.scrollTo(0,0);}
function frameChart(){const c=meta();return '<section class="card chartcard"><div class="charthead"><h2>Playtime at review</h2><span class="tag">'+esc(c.name)+'</span></div><p class="muted small">Distribution of the eligible sampling frame</p>'+audit.bands.map((b,i)=>'<div class="barrow"><span>'+esc(b)+'</span><div class="track"><div class="fill" style="width:'+c.bands[i]/c.eligible*100+'%"></div></div><output>'+pct(c.bands[i]/c.eligible)+'</output></div>').join('')+'<div class="chartfoot"><span>Source · Steam reviews</span><span>'+fmt(c.eligible)+' reviews</span></div></section>';}
function overview(){
 const c=meta(),p=state.plan;
 const active=currentPhase(),r=state.rounds[active],rc=r?r.returns.filter(Boolean).length:0;
 return head("Study overview",esc(p.title)+" · "+esc(c.name),sectionButton((hasDraw()?icon("team")+" Open assignments":icon("setup")+" Configure study"),hasDraw()?"team":"setup",true))+
 '<div class="metrics">'+metric("corpus","Eligible reviews",fmt(c.eligible),"English-tagged · cleaned")+metric("sample","Main sample",fmt(p.main),(hasDraw()?"Frozen":"Planned")+" · "+fmt(p.pilot)+" in separate pilot")+metric("team","Independent raters","3","Every review coded by all three")+'</div><div class="grid">'+frameChart()+
 '<section class="card"><div class="cardhead"><h2>Study workflow</h2><span class="tag">'+stepStatus()+'</span></div>'+
 row("setup","Sampling plan",describeDesign(),actionBtn("setup",hasDraw()?"View":"Edit"))+
 row("book","Coding protocol",r?esc(r.version)+" frozen":"Draft usefulness codebook",actionBtn("book",r?"View":"Edit"))+
 row("team","Independent coding",r?rc+" of 3 "+active+" returns":"Waiting for sample draw",actionBtn("team","Open"))+
 row("chart","Agreement review",r&&complete(r)?"Ready for inspection":"After three completed returns",actionBtn("reliability","View"))+'</section></div>'+
 '<section class="card sectionGap"><div class="cardhead"><h2>Research team</h2>'+actionBtn("setup","Study settings")+'</div><div class="roster">'+p.names.map((n,i)=>'<div class="person"><span class="initial tone'+i+'">'+String.fromCharCode(65+i)+'</span><div><b>'+esc(n)+'</b><small>Independent rater</small></div></div>').join('')+'</div></section>';
}
function corpus(){
 const c=meta();
 return head("Corpus profile","Eligibility, provenance and cleaning decisions for the selected game.")+
 '<div class="metrics">'+metric("layers","Source rows",fmt(c.counts.source_rows),esc(c.name))+metric("check","Eligible reviews",fmt(c.eligible),"One row per review ID")+metric("user","Reviewer groups",fmt(c.author_groups),"Pseudonymous within corpus")+'</div><div class="grid">'+frameChart()+
 '<section class="card"><h2>Cleaning ledger</h2>'+[["Empty after cleaning",c.counts.empty_text],["Repeated review IDs excluded",c.counts.duplicate_id],["Missing IDs / other language",c.counts.missing_id+c.counts.other_language_tag],["Symbol-only texts retained",c.counts.symbol_only],["Repeated wording beyond first",c.repeated_text_rows_beyond_first]].map(([k,v])=>'<div class="row"><span>'+k+'</span><b>'+fmt(v)+'</b></div>').join('')+'</section></div><section class="card sectionGap"><h2>Source and preparation</h2><p class="panelnote">'+esc(c.source)+' · Steam app '+c.appid+' · Posted '+c.posted_range.join(' to ')+' (UTC)</p>'+
 [audit.text,audit.duplicates,audit.privacy,audit.coverage].map(p=>'<p class="panelnote">'+esc(p)+'</p>').join('')+'<details><summary>Frame fingerprint and collection record</summary><pre class="textblock small">'+esc(JSON.stringify({sha256:c.frame_sha256,collection:c.collection??"Three supplied reviews"},null,2))+'</pre></details>'+btn("cleanReport","Download cleaning report")+'</section>';
}
function settings(){
 const p=state.plan,c=meta(),locked=hasDraw(),dis=locked?'disabled':'',sampleCount=p.main+p.pilot;
 return head("Study setup","Choose the sampling frame and pre-specify how the team will draw and code reviews.")+
 '<form id="planForm"><section class="card"><div class="cardhead"><h2>Sampling plan</h2><span class="tag">'+(locked?"Frozen":"Draft")+'</span></div><div class="formgrid">'+
 field("Study title",input("title",p.title,'maxlength="120" required '+dis),true)+field("Sampling frame",'<select id="dataset" '+dis+'>'+audit.corpora.map(c=>'<option value="'+c.key+'" '+(c.key===p.corpus?'selected':'')+'>'+esc(c.name)+(c.key==="sts2"?" · practice":"")+'</option>').join('')+'</select>')+
 field("Sampling design",'<select id="design" '+dis+'><option value="stratified" '+(p.design==="stratified"?'selected':'')+'>Proportional by playtime</option><option value="simple" '+(p.design==="simple"?'selected':'')+'>Simple random</option></select>')+
 field("Main sample size",input("mainN",p.main,'type="number" min="1" max="'+c.eligible+'" required '+dis))+
 field("Additional pilot size",input("pilotN",p.pilot,'type="number" min="0" max="'+(c.eligible-1)+'" required '+dis))+
 field("Random seed",input("seed",p.seed,'maxlength="120" required '+dis),true)+
 field("Sample-size rationale and decision criteria",'<textarea id="rationale" maxlength="8000" '+dis+' placeholder="Record the precision, class balance or workload assumptions behind the sample size.">'+esc(p.rationale)+'</textarea>',true)+
 '</div><p class="hint">All three raters code the same reviews in different orders. The main sample is drawn first. The pilot uses separate review IDs from the remaining frame.</p></section>'+
 '<section class="card"><h2>Rater names</h2><div class="roster sectionGap">'+p.names.map((n,i)=>field("Rater "+String.fromCharCode(65+i),input("name"+i,n,'required maxlength="60" '+dis))).join('')+'</div></section>'+
 '<section class="card"><h2>Draw preview</h2><div id="allocation"><p class="panelnote">'+fmt(sampleCount)+' unique reviews · '+fmt(sampleCount*3)+' independent ratings · '+esc(c.name)+'</p>'+allocationTable()+'</div>'+
 (locked?'<p class="hint">The sample membership, seed and frame are frozen. Restore the study backup to resume this draw on another device.</p>':
 '<p class="panelnote">The cleaned frame is included in this checkout.</p>'+
 '<div class="actions"><button class="btn" type="submit">Save settings</button>'+btn("freeze",icon("lock")+" Draw and freeze sample","btn primary")+'</div>')+'</section></form>';
}
function allocationTable(p=state.plan){
 const c=audit.corpora.find(c=>c.key===p.corpus),ss=state.draw?.sizes??(p.design==="stratified"?c.bands:[c.eligible]);
 const main=state.draw?.mainQ??quotas(ss,p.main),pilot=state.draw?.pilotQ??quotas(ss.map((v,i)=>v-main[i]),p.pilot);
 return '<div class="tablewrap"><table><thead><tr><th>Stratum</th><th>Frame</th><th>Pilot</th><th>Main</th></tr></thead><tbody>'+ss.map((v,i)=>'<tr><td>'+(p.design==="stratified"?esc(audit.bands[i]):"All reviews")+'</td><td>'+fmt(v)+'</td><td>'+fmt(pilot[i])+'</td><td>'+fmt(main[i])+'</td></tr>').join('')+'</tbody></table></div>';
}
function codebook(){
 const p=currentPhase(),r=state.rounds[p],editable=!hasDraw()||(complete(state.rounds.pilot)&&!state.rounds.main);
 return head("Codebook","Define the coding question, decision rules and examples each rater will receive.")+
 '<section class="card"><div class="cardhead"><h2>'+(!hasDraw()?"Draft protocol":editable?"Main-round draft":"Frozen protocol")+'</h2><span class="tag">'+(editable?"Editable":esc(r.version))+'</span></div>'+
 (editable?'<form id="bookForm"><div class="formgrid">'+bookFields.map(([k,n])=>field(n,'<textarea id="b-'+k+'" required maxlength="10000">'+esc(state.book[k])+'</textarea>',true)).join('')+'</div><div class="actions"><button class="btn primary">Save codebook</button></div></form>':bookView(r.book))+'</section>'+
 (state.rounds.pilot&&editable?'<section class="card"><details><summary>Frozen pilot codebook · P1</summary>'+bookView(state.rounds.pilot.book)+'</details></section>':'')+
 (editable&&hasDraw()?'<section class="card"><h2>Launch the main round</h2><p class="panelnote">After reviewing pilot agreement, save any revisions above. Launching freezes this codebook for all main assignments.</p>'+btn("launchMain","Freeze main codebook","btn primary")+'</section>':'');
}
function roundTabs(){const phases=PHASES.filter(p=>state.rounds[p]);return '<div class="tabs">'+phases.map(p=>'<button class="btn tiny" data-phase="'+p+'" aria-pressed="'+(phase===p)+'">'+(p==="pilot"?"Pilot round":"Main round")+'</button>').join('')+'</div>';}
function team(){
 if(!hasDraw())return head("Rater assignments","Distribute one independent assignment to each researcher.")+blank("team","Assignments open after the draw","Freeze the sampling plan and codebook to create the shared Git assignment.",sectionButton("Configure study","setup",true));
 const r=state.rounds[phase],n=state.draw[phase].length;
 return head("Rater assignments","Each teammate opens their assigned slot from their own Git checkout.")+roundTabs()+
 '<section class="card"><div class="cardhead"><h2>Local assignments</h2><span class="tag">'+esc(r.version)+' · '+fmt(n)+' reviews each</span></div>'+
 state.plan.names.map((name,i)=>row("user",esc(name),r.returns[i]?"Final return received":"Awaiting final return",'<code>python3 run.py --rater '+(/^[a-z][a-z0-9_-]*$/i.test(name)?name.toLowerCase():i+1)+'</code>')).join('')+
 '<p class="hint">When creating a study, write this frozen round to the repository and push it to GitHub. All three raters pull that same commit before coding.</p>'+btn("release","Write frozen round to checkout")+'</section>'+
 '<section class="card"><h2>Collect committed ratings</h2><p class="panelnote">After all three raters finish independently and push their files, pull the latest commits and import the returns from this checkout.</p>'+btn("collect","Import ratings from checkout","btn primary")+'</section>'+
 (complete(r)?sectionButton("Inspect agreement","reliability",true):'');
}
function dataFor(p){const r=state.rounds[p];if(!complete(r))return [];const votes=r.returns.map(v=>new Map(v.answers.map(a=>[a.id,a])));return state.draw[p].map(u=>({u,ratings:votes.map(m=>m.get(u.id))}));}
function needsReview(ratings){return ratings.some(a=>a.flag||a.label!==ratings[0].label);}
function unresolved(p){return dataFor(p).filter(({u,ratings})=>needsReview(ratings)&&!state.rounds[p].decisions[u.id]);}
function agreement(p){
 if(metricsCache.has(p))return metricsCache.get(p);
 const items=dataFor(p),t=items.map(x=>x.ratings.map(a=>a.label)),s=stats(t);
 s.ci=bootstrap(t,items.map(x=>state.plan.design==="stratified"?x.u.band:0),state.plan.seed+"|"+p);
 metricsCache.set(p,s);return s;
}
function reliability(){
 if(!hasDraw())return head("Agreement","Inspect independent ratings before recording consensus decisions.")+blank("chart","Agreement is waiting for ratings","The three raters must finish the same round before its agreement results are available.",sectionButton("Configure study","setup"));
 const r=state.rounds[phase],intro=head("Agreement","Pre-adjudication reliability for three independent raters.")+roundTabs();
 if(!complete(r))return intro+blank("lock","Independent coding in progress",r.returns.filter(Boolean).length+" of 3 final returns received for this round. The first results appear when all three are in.",sectionButton("Open assignments","team"));
 const s=agreement(phase),remaining=unresolved(phase),ci=s.ci.interval;
 return intro+'<div class="metrics">'+metric("chart","Fleiss’ kappa",kappa(s.fleiss_kappa),ci?'95% CI '+ci.map(kappa).join(' to '):'Interval unavailable')+metric("team","Pairwise agreement",pct(s.observed),"Mean across all three pairs")+metric("check","Unanimous reviews",fmt(s.unanimous),fmt(s.n)+" fully rated reviews")+'</div><div class="grid"><section class="card"><h2>Rater pairs</h2><div class="tablewrap"><table><tr><th>Raters</th><th>Agreement</th><th>Cohen’s κ</th></tr>'+s.pairwise.map(v=>'<tr><td>'+esc(state.plan.names[v.a])+' / '+esc(state.plan.names[v.b])+'</td><td>'+pct(v.agreement)+'</td><td>'+kappa(v.cohen_kappa)+'</td></tr>').join('')+'</table></div></section><section class="card"><h2>Label frequencies</h2><table><tr><th>Rater</th><th>Useful</th><th>Not useful</th></tr>'+s.positive.map((v,i)=>'<tr><td>'+esc(state.plan.names[i])+'</td><td>'+fmt(v)+'</td><td>'+fmt(s.n-v)+'</td></tr>').join('')+'</table></section></div>'+
 '<p class="panelnote">Kappa is undefined when chance agreement is 1. The 95% percentile interval resamples whole reviews within sampled strata. '+fmt(s.ci.defined)+' of '+fmt(s.ci.requested)+' replicates were defined. At least 95% must be defined to display an interval. Estimates describe this round’s sample.</p>'+
 '<section class="card"><div class="cardhead"><h2>Adjudication</h2><span class="tag">'+fmt(remaining.length)+' awaiting decision</span></div>'+
 (remaining.length?adjudicationForm(remaining[0]):'<p class="muted">Every disagreement and flagged review has a recorded decision. Unflagged unanimous reviews retain their shared label.</p>')+'</section>'+
 (phase==="pilot"&&!state.rounds.main?sectionButton("Review main codebook","book",true):'');
}
function adjudicationForm({u,ratings}){
 return '<p class="small">Review '+esc(u.id)+'</p><div class="review textblock">'+esc(u.text)+'</div>'+ratings.map((v,i)=>'<div class="row"><div><b>'+esc(state.plan.names[i])+' · '+LABELS[v.label]+'</b><p class="textblock">'+(v.flag?'Flagged for discussion. ':'')+esc(v.note)+'</p></div></div>').join('')+'<form id="decision" data-unit="'+esc(u.id)+'"><div class="formgrid sectionGap">'+field("Consensus label",'<select id="resolution" required><option value="">Choose a label</option><option value="1">Useful</option><option value="0">Not useful</option></select>')+field("Recorded by",input("recorder","",'required maxlength="100"'))+field("Reason for the decision",'<textarea id="reason" required maxlength="4000"></textarea>',true)+'</div><div class="actions"><button class="btn primary">Record decision</button></div></form>';
}
function exportsView(){
 return head("Research exports","Keep a recoverable study copy and a reproducible record of the analysis.")+
 '<div class="guides"><section class="card">'+tile("save")+'<h2 class="sectionGap">Study backup</h2><p class="panelnote">Save the plan, frozen samples, codebooks, returns, decisions and event history. Restore this JSON on another device.</p>'+btn("backup","Download study backup","btn primary")+'</section><section class="card">'+tile("export")+'<h2 class="sectionGap">Research bundle</h2><p class="panelnote">Download the sampling manifest, original ratings for completed rounds, reliability estimates, decisions, consensus labels and methods in one ZIP.</p>'+btn("bundle","Export research ZIP")+'</section></div>'+
 '<section class="card sectionGap"><h2>Workspace management</h2><p class="panelnote">This coordinator workspace saves in this browser. Download a backup before switching studies or clearing browser data. Raters push their own finalized JSON files to the private repository.</p><div class="actions">'+btn("restore","Restore study backup")+btn("newStudy","Start a new study")+'<input type="file" accept=".json" id="restoreFile" hidden></div></section>'+
 '<section class="card"><div class="cardhead"><h2>Study history</h2><span class="tag">'+fmt(state.log.length)+' events</span></div><div class="tablewrap"><table><tr><th>Time</th><th>Event</th><th>Detail</th></tr>'+state.log.slice(-20).reverse().map(e=>'<tr><td>'+esc(elapsedDate(e.time))+'</td><td>'+esc(e.event)+'</td><td class="long">'+esc(e.detail)+'</td></tr>').join('')+'</table></div></section>';
}
function render(){
 if(hasDraw()&&!state.rounds[phase])phase=currentPhase();
 const group=(label,items)=>'<div class="navgroup"><div class="navlabel">'+label+'</div>'+items.map(k=>'<button class="navbtn '+(screen===k?'active':'')+'" data-nav="'+k+'" '+(screen===k?'aria-current="page"':'')+'>'+icon(sections[k][1])+sections[k][0]+'</button>').join('')+'</div>';
 document.getElementById("app").innerHTML='<div class="shell"><aside class="sidebar" aria-label="Study navigation">'+brand+
 group("Workspace",["overview","corpus"])+group("Study design",["setup","book"])+group("Annotation",["team","reliability","exports"])+
 '<div class="sidefoot"><div class="avatar">'+icon("user")+'</div><div><b>Study coordinator</b><span>Three-rater workspace</span></div></div></aside><div><header class="topbar"><button class="mobileMenu" id="menu" aria-label="Open navigation">'+icon("menu")+'</button><span>Workspace</span><span class="crumbSlash">/</span><b>'+sections[screen][0]+'</b><span class="saved">'+icon("save")+' Saved on this device</span></header><main class="content">'+
 ({overview,corpus,setup:settings,book:codebook,team,reliability,exports:exportsView}[screen]())+'</main></div></div>';
 document.querySelectorAll("[data-nav]").forEach(el=>el.onclick=()=>nav(el.dataset.nav));
 document.querySelectorAll("[data-phase]").forEach(el=>el.onclick=()=>{phase=el.dataset.phase;render();});
 document.getElementById("menu").onclick=()=>document.querySelector(".shell").classList.toggle("menuOpen");
 bindControls();
}
const at=id=>document.getElementById(id);
const on=(id,event,cb)=>{const el=at(id);if(el)el.addEventListener(event,cb);};
function getPlan(){
 const form=at("planForm");
 if(!form.reportValidity())throw Error("Complete the required fields in the sampling plan.");
 const names=[0,1,2].map(i=>at("name"+i).value.trim());
 const p={title:at("title").value.trim(),corpus:at("dataset").value,seed:at("seed").value.trim(),main:Number(at("mainN").value),pilot:Number(at("pilotN").value),design:at("design").value,names,rationale:at("rationale").value.trim()};
 verifyPlan(p);return p;
}
function verifyPlan(p){
 const c=audit.corpora.find(a=>a.key===p?.corpus);
 if(!c||!p.title?.trim()||!p.seed?.trim()||typeof p.rationale!=="string"||!["stratified","simple"].includes(p.design)||!Number.isInteger(p.main)||p.main<1||!Number.isInteger(p.pilot)||p.pilot<0||p.main+p.pilot>c.eligible)throw Error("Enter a title, seed and valid sample sizes. The pilot and main total must fit the selected frame.");
 if(!Array.isArray(p.names)||p.names.length!==3||p.names.some(n=>typeof n!=="string"||!n.trim())||new Set(p.names.map(n=>n.toLocaleLowerCase().trim())).size!==3)throw Error("Give each of the three raters a distinct name.");
}
function verifyBook(b){if(!b||bookFields.some(([k])=>typeof b[k]!=="string"||!b[k].trim()||b[k].length>10000))throw Error("Complete each codebook field before freezing the protocol.");}
function makeRound(p,book){return {version:p==="pilot"?"P1":"M1",book:copy(book),frozen:now(),tokens:[0,1,2].map(()=>crypto.randomUUID()),returns:[null,null,null],decisions:{}};}
function saveBackup(){fileDownload("study-"+state.id.slice(0,8)+"-rev"+state.revision+".json",JSON.stringify(state,null,2));}
function parseB64(s){if(Uint8Array.fromBase64)return Uint8Array.fromBase64(s);const t=atob(s),b=new Uint8Array(t.length);for(let i=0;i<t.length;i++)b[i]=t.charCodeAt(i);return b;}
async function loadClean(file,c){
 const bytes=await file.arrayBuffer(),hash=[...new Uint8Array(await crypto.subtle.digest("SHA-256",bytes))].map(b=>b.toString(16).padStart(2,"0")).join("");
 const packed=hash===c.file_sha256;
 if(!packed&&hash!==c.frame_sha256)throw Error("The file fingerprint does not match the supplied "+c.name+" frame. Choose "+c.file+" or its decompressed JSONL.");
 const stream=new Blob([bytes]).stream();
 const reader=(packed?stream.pipeThrough(new DecompressionStream("gzip")):stream).pipeThrough(new TextDecoderStream()).getReader();
 const rows=[];let rest="";
 while(true){const {value,done}=await reader.read();if(done)break;
 const lines=(rest+value).split("\n");rest=lines.pop();for(const line of lines)if(line)rows.push(JSON.parse(line));}
 if(rest.trim())rows.push(JSON.parse(rest));
 if(rows.length!==c.eligible)throw Error("Frame count mismatch.");
 frame=rows;frameKey=c.key;return rows;
}
async function getFrame(p){
 if(p.corpus==="sts2")return practice;
 if(frameKey===p.corpus&&frame)return frame;
 const response=await fetch("/data/starfield.clean.jsonl.gz");
 if(!response.ok)throw Error("Could not read the Starfield frame from this checkout.");
 return loadClean(await response.blob(),audit.corpora[0]);
}
function bindControls(){
 for(const id of ["planForm","bookForm","decision"])on(id,"input",e=>{if(e.target.type!=="file")formDirty=true;});
 window.onbeforeunload=e=>{if(formDirty){e.preventDefault();e.returnValue="";}};
 const refreshAllocation=()=>{
   const p={...state.plan,main:Number(at("mainN").value),pilot:Number(at("pilotN").value),design:at("design").value};
   if(!Number.isInteger(p.main)||p.main<1||!Number.isInteger(p.pilot)||p.pilot<0||p.main+p.pilot>meta().eligible){
     at("allocation").innerHTML='<p class="hint">Enter whole sample sizes that fit this frame to preview the allocation.</p>';return;
   }
   const total=p.main+p.pilot;
   at("allocation").innerHTML='<p class="panelnote">'+fmt(total)+' unique reviews · '+fmt(total*3)+' independent ratings · '+esc(meta().name)+'</p>'+allocationTable(p);
 };
 for(const id of ["mainN","pilotN","design"])on(id,"input",refreshAllocation);
 on("cleanReport","click",()=>fileDownload("cleaning-report.json",JSON.stringify(audit,null,2)));
 on("dataset","change",e=>guarded(async()=>{
   const practiceSelected=e.target.value==="sts2";at("mainN").value=practiceSelected?3:100;at("pilotN").value=0;
   for(const id of ["mainN","pilotN"])at(id).max=practiceSelected?3:audit.corpora[0].eligible;
   const s=copy(state);s.plan=getPlan();await commit(s,"Sampling frame selected",metaFor(s).name);render();
 }));
 on("planForm","submit",e=>{e.preventDefault();guarded(async()=>{if(hasDraw())return;const s=copy(state);s.plan=getPlan();await commit(s,"Sampling settings saved",s.plan.main+" main + "+s.plan.pilot+" pilot");render();toast("Study settings saved");});});
 on("freeze","click",()=>guarded(async()=>{if(hasDraw())return;const plan=getPlan();verifyBook(state.book);
 modal("Freeze this study design?",'<p>'+fmt(plan.main)+' main reviews and '+fmt(plan.pilot)+' separate pilot reviews will be assigned to all three raters. This fixes the sample, seed, roster and '+(plan.pilot?'pilot':'main')+' codebook. A backup downloads after the draw.</p>','<button class="btn" data-close>Keep editing</button>'+btn("confirmFreeze","Freeze and draw","btn primary"));
 at("confirmFreeze").onclick=()=>guarded(async()=>{at("dialog").close();toast("Drawing the sample…");await new Promise(resolve=>setTimeout(resolve,30));const rows=await getFrame(plan),s=copy(state);s.plan=plan;s.draw=draw(rows,plan);
 s.frameFingerprint=metaFor(s).frame_sha256;s.drawnAt=now();phase=plan.pilot?"pilot":"main";s.rounds[phase]=makeRound(phase,s.book);await commit(s,"Sample and protocol frozen",s.rounds[phase].version+" · "+plan.design+" · seed "+plan.seed);nav("team");saveBackup();toast("Sample frozen. Study backup downloaded.");});
 }));
 on("bookForm","submit",e=>{e.preventDefault();guarded(async()=>{const s=copy(state);s.book=Object.fromEntries(bookFields.map(([k])=>[k,at("b-"+k).value.trim()]));verifyBook(s.book);await commit(s,"Draft codebook saved",hasDraw()?"Main draft":"Initial draft");render();toast("Codebook saved");});});
 on("launchMain","click",()=>guarded(async()=>{
   if(bookFields.some(([k])=>at("b-"+k).value.trim()!==state.book[k]))throw Error("Save your codebook edits before launching the main round.");
   if(unresolved("pilot").length)throw Error("Record decisions for flagged and disputed pilot reviews in Agreement before opening the main round.");
   modal("Freeze the main codebook?",'<p>The three main assignments will use these rules and the previously drawn main sample.</p>','<button class="btn" data-close>Keep editing</button>'+btn("confirmMain","Launch main round","btn primary"));
   at("confirmMain").onclick=()=>guarded(async()=>{at("dialog").close();const s=copy(state);s.rounds.main=makeRound("main",s.book);await commit(s,"Main protocol frozen","M1");phase="main";nav("team");saveBackup();});
 }));
 on("release","click",()=>guarded(async()=>{
   const result=await localAction("release",{study:state,phase});
   modal("Frozen round saved",'<p>Commit the active pointer and protocol on the main branch so teammates can pull this round.</p><pre class="textblock">git add studies/active.json '+esc(result.path)+'\ngit commit -m "Release frozen annotation round"\ngit push</pre>','<button class="btn" data-close>Close</button>');
 }));
 on("collect","click",()=>guarded(async()=>{
   const returns=await localAction("returns",{study:state.id,phase});
   const s=copy(state),r=s.rounds[phase];let count=0;
   for(const v of returns){
     verifyReturn(s,phase,v);
     const previous=r.returns[v.slot];
     if(previous){
       if(JSON.stringify(previous)!==JSON.stringify(v))throw Error("A conflicting final return exists for this rater.");
       continue;
     }
     r.returns[v.slot]=v;count++;log(s,"Final return accepted",phase+" · "+s.plan.names[v.slot]);
   }
   if(count)await commit(s,"Git returns imported",count+" new return(s)");
   render();toast(count?count+" final return(s) imported":returns.length?"These returns were already imported.":"No final returns in this checkout yet.");
 }));
 on("decision","submit",e=>{e.preventDefault();guarded(async()=>{const s=copy(state),id=e.target.dataset.unit,by=at("recorder").value.trim(),reason=at("reason").value.trim();if(!by||!reason)throw Error("Record who made the decision and why.");
 if(!unresolved(phase).some(({u})=>u.id===id))throw Error("This review already has a recorded decision.");
 s.rounds[phase].decisions[id]={label:Number(at("resolution").value),by,reason,time:now()};await commit(s,"Consensus decision recorded",phase+" · "+id);render();toast("Consensus saved. Independent ratings preserved.");});});
 on("backup","click",saveBackup);on("bundle","click",()=>guarded(exportBundle));
 on("restore","click",()=>at("restoreFile").click());
 on("restoreFile","change",e=>guarded(async()=>{const f=e.target.files[0];e.target.value="";if(!f)return;const incoming=JSON.parse(await f.text());verifyStudy(incoming);
 modal("Restore this study?",'<p>Open '+esc(incoming.plan.title)+' from the selected backup. Your current workspace will download as a backup before it is replaced.</p>','<button data-close class="btn">Cancel</button>'+btn("confirmRestore","Back up and restore","btn primary"));
 at("confirmRestore").onclick=()=>guarded(async()=>{at("dialog").close();saveBackup();syncFrozenRoster(incoming);await commit(incoming,"Study restored","From revision "+incoming.revision);frame=null;frameKey=null;phase=currentPhase();nav("overview");toast("Study restored");});
 }));
 on("newStudy","click",()=>{modal("Start another study?",'<p>Your current study will download as a backup before a fresh draft opens.</p>','<button data-close class="btn">Cancel</button>'+btn("confirmNew","Back up and start study","btn primary"));
 at("confirmNew").onclick=()=>guarded(async()=>{at("dialog").close();saveBackup();await commit(fresh(),"Study created","New workspace");phase="pilot";nav("setup");});});
}
function metaFor(s){return audit.corpora.find(c=>c.key===s.plan.corpus);}
function verifyReturn(s,p,v){
 const r=s.rounds[p];if(v?.type!=="rwb-return-v1"||v.study!==s.id||v.phase!==p||!Number.isInteger(v.slot)||v.slot<0||v.slot>2||v.token!==r.tokens[v.slot]||v.version!==r.version||!Number.isFinite(Date.parse(v.submitted)))throw Error("This final return does not match the selected study, round, rater and codebook.");
 validVotes(v.answers,s.draw[p]);
}
function verifyStudy(s){
 if(s?.type!=="rwb-study-v1"||typeof s.id!=="string"||!s.id||!s.rounds||!Array.isArray(s.log))throw Error("Choose a Review Workbench study backup.");
 verifyPlan(s.plan);verifyBook(s.book);
 if(!s.draw){if(Object.keys(s.rounds).length)throw Error("Invalid draft backup.");return;}
 if(s.frameFingerprint!==metaFor(s).frame_sha256)throw Error("Backup uses a different corpus snapshot.");
 const units=new Set(),sz=s.plan.design==="stratified"?metaFor(s).bands:[metaFor(s).eligible],mq=quotas(sz,s.plan.main),pq=quotas(sz.map((n,i)=>n-mq[i]),s.plan.pilot);
 for(const [k,v] of [["sizes",sz],["mainQ",mq],["pilotQ",pq]])if(JSON.stringify(s.draw[k])!==JSON.stringify(v))throw Error("Inconsistent sample allocation in backup.");
 for(const p of PHASES){const list=s.draw[p];if(!Array.isArray(list)||list.length!==s.plan[p])throw Error("Sample size mismatch in backup.");
 const bands=Array(sz.length).fill(0);
 for(const u of list){if(typeof u.id!=="string"||!u.id.startsWith(metaFor(s).appid+"-")||!u.text||typeof u.text!=="string"||!Number.isInteger(u.band)||u.band<0||u.band>4||units.has(u.id))throw Error("Invalid or duplicated sample member.");units.add(u.id);bands[sz.length===1?0:u.band]++;}
 if(JSON.stringify(bands)!==JSON.stringify(p==="main"?mq:pq))throw Error("Sample stratum counts do not match plan.");
 const r=s.rounds[p];if(!r)continue;verifyBook(r.book);
 if(r.version!==(p==="main"?"M1":"P1")||!Array.isArray(r.tokens)||r.tokens.length!==3||r.tokens.some(t=>typeof t!=="string")||new Set(r.tokens).size!==3||!Array.isArray(r.returns)||r.returns.length!==3||!r.decisions||typeof r.decisions!=="object")throw Error("Invalid round structure.");
 r.returns.forEach((v,i)=>{if(v){if(v.slot!==i)throw Error("Rater position mismatch.");verifyReturn(s,p,v);}});
 const ids=new Set(list.map(u=>u.id)),voteMaps=complete(r)?r.returns.map(x=>new Map(x.answers.map(a=>[a.id,a]))):[];
 for(const [id,d] of Object.entries(r.decisions))if(!voteMaps.length||!ids.has(id)||!needsReview(voteMaps.map(m=>m.get(id)))||![0,1].includes(d.label)||!d.by?.trim()||!d.reason?.trim()||!Number.isFinite(Date.parse(d.time)))throw Error("Invalid consensus decision.");
 }
 if(s.plan.pilot&&!s.rounds.pilot||!s.plan.pilot&&!s.rounds.main||s.plan.pilot&&s.rounds.main&&!complete(s.rounds.pilot))throw Error("Invalid round sequence in backup.");
}
async function exportBundle(){
 const s=state,c=meta(),json=v=>JSON.stringify(v,null,2),files={},samples=[],ratings=[],decisions=[],analysis=[],rel={},books={draft:s.book};
 for(const p of PHASES){const r=s.rounds[p];if(!s.draw)continue;
 for(const u of s.draw[p]){const i=s.plan.design==="stratified"?u.band:0;
 samples.push({round:p,...u,playtime_band:audit.bands[u.band],frame_n:s.draw.sizes[i],round_n:s.draw[p+"Q"][i],inclusion_probability:s.draw[p+"Q"][i]/s.draw.sizes[i]});}
 if(!r)continue;books[p]={version:r.version,frozen:r.frozen,book:r.book};
 if(!complete(r))continue;rel[p]=agreement(p);
 for(const {u,ratings:v} of dataFor(p)){v.forEach((a,i)=>ratings.push({round:p,codebook:r.version,rater:s.plan.names[i],...a}));
 const d=r.decisions[u.id],review=needsReview(v),final=d?d.label:review?null:v[0].label;
 if(d)decisions.push({round:p,id:u.id,...d});
 analysis.push({round:p,id:u.id,text:u.text,author_group:u.author_group,text_group:u.text_group,playtime_band:audit.bands[u.band],label:final,status:d?"adjudicated":review?"pending":"unanimous",codebook:r.version});}
 }
 files["methods.txt"]=[
 s.plan.title,"Study "+s.id,"Generated "+now(),"Frame: "+c.name+"; SHA-256 "+c.frame_sha256,
 "One unit is one eligible Steam review ID. Sampling design: "+describeDesign()+". Seed: "+s.plan.seed+".",
 "Planned main N="+s.plan.main+"; separate pilot N="+s.plan.pilot+". Rationale: "+(s.plan.rationale||"Not entered."),
 "Review IDs sorted lexicographically within strata. Largest-remainder allocation, ties in stratum order, then seeded Fisher–Yates without replacement. Main allocated first, pilot from residual strata. Manifest inclusion probabilities are marginal for the indicated round. See sampling-code.js for the exact implementation.",
 "The same units go to all three raters, each in a deterministic per-rater order. Packets show text and the frozen codebook. Rater submissions are self-reported independent judgments. File exchange does not authenticate people or prevent coordination.",
 "Agreement uses original binary ratings for complete three-rater rounds. Fleiss kappa uses pooled category marginals; observed agreement is the mean fraction of matching pairs per item. Pairwise Cohen kappas use the two raters’ separate marginals. Undefined statistics are null. Pilot and main are reported separately.",
 "95% percentile interval for Fleiss kappa: 1000 review-level replicates within design strata, seeded by study seed and round. Replicates preserve items’ three ratings. Undefined replicates omitted; interval suppressed below 95% defined or with fewer than two units. Descriptive sample estimates are unweighted; interpret sparse strata, repeated texts, finite sampling fractions and fixed raters when reporting uncertainty.",
 "Unflagged unanimous labels carry forward. All disagreements and flagged items require a separate documented decision. Pending items have a blank consensus label. For model evaluation use only resolved main labels. Group exact-text duplicates and author groups across partitions; inspect near duplicates separately.",
 "Agreement measures consistency among these three researchers. Independent developer judgments are needed to validate usefulness for actual development decisions.",
 "Cleaning and workflow software were prepared with AI assistance. Only human-submitted study ratings enter the results. Text in CSV beginning with formula-like characters is prefixed with an apostrophe for spreadsheet safety. The backup preserves exact text.",
 "Export status: "+stepStatus()+". Original rating tables include only completed rounds. The coordinator backup may contain individual returns for unfinished rounds. Treat the bundle as restricted research data."
 ].join("\n\n");
 files["sampling-code.js"]=new TextDecoder().decode(parseB64(at("core-source").textContent.trim()));
 files["study-backup.json"]=json(s);files["cleaning-report.json"]=json(audit);files["codebooks.json"]=json(books);files["study-events.json"]=json(s.log);files["reliability.json"]=json(rel);
 files["sample-manifest.csv"]=asCSV(samples,["round","id","band","playtime_band","frame_n","round_n","inclusion_probability","playtime_minutes","author_group","text_group","posted","updated","recommended"]);
 files["independent-ratings.csv"]=asCSV(ratings,["round","codebook","id","rater","label","flag","note","time"]);
 files["adjudications.csv"]=asCSV(decisions,["round","id","label","by","reason","time"]);
 files["consensus-labels.csv"]=asCSV(analysis,["round","id","text","author_group","text_group","playtime_band","label","status","codebook"]);
 fileDownload("research-"+s.id.slice(0,8)+"-rev"+s.revision+".zip",zipFiles(files));toast("Research bundle exported");
}
(async()=>{try{
 const response=await fetch("/api/protocol");
 if(!response.ok)throw Error("Could not open the checkout’s frozen protocol.");
 released=await response.json();
 state=await dbRead(key);
 if(!state){
 state=fresh();
 if(released){verifyStudy(released);await commit(released,"Frozen protocol opened","From this checkout");}
 else await commit(copy(state),"Study created","Editable protocol and sampling plan");
 }else{
   verifyStudy(state);
   const updated=copy(state);
   if(syncFrozenRoster(updated))await commit(updated,"Rater names updated","From the frozen checkout roster");
 }
 phase=currentPhase();render();}catch(e){document.getElementById("app").innerHTML='<main class="packet"><h1>Workspace unavailable</h1><p class="hint">'+esc(e.message)+'</p><p>Open in a current browser with IndexedDB enabled. Study backups can be restored from Research exports on a different browser profile.</p></main>';}})();
