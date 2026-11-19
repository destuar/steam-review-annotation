const paths={
 brand:'<path d="m3 6 9-4 9 4-9 4z" fill="currentColor"/><path d="m3 11 9 4 9-4M3 16l9 4 9-4" stroke="currentColor" stroke-width="2.5" fill="none"/>',
 overview:'<rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/>',
 corpus:'<ellipse cx="12" cy="5" rx="8" ry="3"/><path d="M4 5v14c0 4 16 4 16 0V5M4 12c0 4 16 4 16 0"/>',
 setup:'<path d="M4 6h8m5 0h3M4 12h3m5 0h8M4 18h9m5 0h2"/><circle cx="14.5" cy="6" r="2.5"/><circle cx="9.5" cy="12" r="2.5"/><circle cx="15.5" cy="18" r="2.5"/>',
 book:'<path d="M3 5c4-2 7-1 9 1 3-2 6-3 9-1v14c-4-2-6-1-9 1-3-2-6-3-9-1zM12 6v14"/>',
 team:'<circle cx="9" cy="7" r="3"/><path d="M3 20v-2c0-6 12-6 12 0v2M16 4c5 0 5 7 0 7m1 3c4 0 5 3 5 6"/>',
 chart:'<path d="M4 3v17h17M8 15v-4m5 4V6m5 9v-6"/>',
 export:'<path d="M12 3v12m-4-4 4 4 4-4M4 15v5h16v-5"/>',
 layers:'<path d="m3 7 9-4 9 4-9 4zM3 12l9 4 9-4M3 17l9 4 9-4"/>',
 check:'<path d="m4 12 5 5L20 6"/>', lock:'<rect x="5" y="10" width="14" height="11" rx="2"/><path d="M8 10V7a4 4 0 0 1 8 0v3"/>',
 sample:'<path d="M3 5h18l-7 8v6l-4 2v-8z"/>', menu:'<path d="M3 6h18M3 12h18M3 18h18"/>',
 user:'<circle cx="12" cy="8" r="3"/><path d="M5 20c0-8 14-8 14 0"/>', file:'<path d="M5 3h9l5 5v13H5zM14 3v6h5M8 14h8M8 17h6"/>',
 clock:'<circle cx="12" cy="12" r="9"/><path d="M12 6v6l4 2"/>',save:'<path d="M3 4h15l3 3v14H3zM7 4v6h9V4M7 21v-7h10v7"/>',
 folder:'<path d="M3 6h7l2 3h9v11H3z"/>'
};
function icon(name){return '<svg aria-hidden="true" class="icon" viewBox="0 0 24 24">'+(paths[name]??'')+'</svg>';}
const brand='<div class="brand"><span class="brandMark">'+icon("brand")+'</span>Review Workbench</div>';
const defaultBook={question:"Does this review contain feedback a developer could investigate or preserve?",
 positive:"At least one concrete observation about a game feature, problem or player experience could inform a development decision. Positive and negative observations both qualify.",
 negative:"Generic praise, dislike, jokes or unrelated comments with no identifiable observation about the game.",
 rules:"Judge the entire review. One qualifying observation is sufficient, even in a mixed review. Ignore length, tone and the player’s recommendation. For an ambiguous case, choose the best-fitting label and flag it for discussion.",
 examples:"Useful · “Inventory menus reset my filters every time I switch tabs.”\nNot useful · “Great game, I love it.”\nUseful · “I keep fighting the same enemies in every abandoned outpost.”"};
const bookFields=[["question","Coding question"],["positive","Useful · code 1"],["negative","Not useful · code 0"],["rules","Decision rules and edge cases"],["examples","Illustrative examples"]];
function bookView(b){return bookFields.map(([k,n])=>'<div class="definition"><b>'+n+'</b><p class="textblock">'+esc(b[k])+'</p></div>').join('');}
function openDB(){
 return new Promise((resolve,reject)=>{const req=indexedDB.open("review-workbench-v1",1);
 req.onupgradeneeded=()=>{req.result.createObjectStore("records");};req.onsuccess=()=>resolve(req.result);req.onerror=()=>reject(req.error);});
}
async function dbRead(key){const db=await openDB();try{return await new Promise((resolve,reject)=>{const r=db.transaction("records").objectStore("records").get(key);r.onsuccess=()=>resolve(r.result);r.onerror=()=>reject(r.error);});}finally{db.close();}}
// Read older browser-only work once, before the first checkpoint in this checkout.
let checkoutRevision = 0;
async function readWorkspace(key) {
  const saved = await localAction("checkpoint/read", {key});
  checkoutRevision = saved.revision;
  if (saved.data !== null) return saved.data;
  let legacy;
  try { legacy = await dbRead(key); } catch { return null; }
  if (legacy) await saveWorkspace(key, legacy);
  return legacy;
}

async function saveWorkspace(key, data) {
  const result = await localAction("checkpoint/save", {key, expected:checkoutRevision, data});
  checkoutRevision = result.revision;
}

function validVotes(answers, units){
 const ids=new Set(units.map(u=>u.id));
 if(!Array.isArray(answers)||answers.length!==ids.size)throw Error("The return must contain one completed rating per assigned review.");
 for(const a of answers){if(!a||!ids.delete(a.id)||![0,1].includes(a.label)||typeof a.note!=="string"||a.note.length>4000||typeof a.flag!=="boolean"||!Number.isFinite(Date.parse(a.time)))throw Error("Invalid, duplicate or unassigned rating in return file.");}
}
const elapsedDate=x=>new Date(x).toLocaleString();

async function localAction(route, body) {
  let response;
  try {
    response = await fetch("/api/" + route, {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify(body)
    });
  } catch {
    throw Error("The local server did not confirm the request. Restart the same command and check your saved work.");
  }
  const result = await response.json();
  if (!response.ok) throw Error(result.error || "Local server request failed.");
  return result;
}
