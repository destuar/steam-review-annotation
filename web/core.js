/* Shared, deterministic study design and descriptive statistics. */
const LABELS = ["Not useful", "Useful"];
const PHASES = ["pilot", "main"];
const fmt = value => Number(value).toLocaleString("en-US");
const esc = value => String(value ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const copy = obj => JSON.parse(JSON.stringify(obj));
const now = () => new Date().toISOString();
const compare = (a,b) => a < b ? -1 : a > b ? 1 : 0;
function random32(seed) {
  let h = 2166136261;
  for (const b of new TextEncoder().encode(seed)) h = Math.imul(h ^ b, 16777619);
  return () => {
    h = (h + 0x6D2B79F5) >>> 0;
    let v = Math.imul(h ^ h >>> 15, h | 1);
    v ^= v + Math.imul(v ^ v >>> 7, v | 61);
    return (v ^ v >>> 14) >>> 0;
  };
}
function indexBelow(n, rng) {
  const limit = 4294967296 - 4294967296 % n;
  let value;
  do { value = rng(); } while(value >= limit);
  return value % n;
}
function shuffle(items, seed) {
  const result = [...items], rng = random32(seed);
  for(let i=result.length-1;i>0;i--) {
    const j=indexBelow(i+1,rng);
    [result[i],result[j]]=[result[j],result[i]];
  }
  return result;
}
function quotas(sizes, n) {
  const total = sizes.reduce((a,b)=>a+b,0);
  if(!Number.isSafeInteger(n) || n<0 || n>total) throw Error("Requested size exceeds the eligible frame.");
  if(!total) return sizes.map(()=>0);
  const q=sizes.map(s=>Math.floor(s*n/total));
  const order=sizes.map((s,i)=>({i,r:(s*n)%total})).sort((a,b)=>b.r-a.r || a.i-b.i);
  const left=n-q.reduce((a,b)=>a+b,0);
  for(let i=0;i<left;i++) q[order[i].i]++;
  return q;
}
// Construct the validation sampling frame before drawing any labels or review texts.
function validationFrame(rows, development) {
  const ids = new Set(development.map(row => row.id));
  const authors = new Set(development.map(row => row.author_group).filter(Boolean));
  const normalized = text => text.normalize("NFKC").toLowerCase().replace(/[\p{P}\p{Z}\s]+/gu, "");
  const wording = new Set(development.map(row => normalized(row.text)));
  const eligible = [];
  for (const row of [...rows].sort((a,b) => compare(a.id,b.id))) {
    const key = normalized(row.text);
    if (ids.has(row.id) || (row.author_group && authors.has(row.author_group)) || wording.has(key)) continue;
    if (row.author_group) authors.add(row.author_group);
    wording.add(key);
    eligible.push(row);
  }
  return eligible;
}
function draw(rows, plan) {
  if(!Number.isSafeInteger(plan.main)||plan.main<1||!Number.isSafeInteger(plan.pilot)||plan.pilot<0||plan.main+plan.pilot>rows.length) throw Error("Pilot and main sizes must fit the corpus.");
  const groups = Array.from({length:plan.design==="stratified"?5:1},()=>[]);
  for(const row of rows) groups[groups.length===1?0:row.band].push(row);
  const sizes = groups.map(g=>g.length);
  const mainQ=quotas(sizes,plan.main), pilotQ=quotas(sizes.map((s,i)=>s-mainQ[i]),plan.pilot);
  const main=[],pilot=[];
  groups.forEach((group,i)=>{
    group.sort((a,b)=>compare(a.id,b.id));
    const mixed=shuffle(group,plan.seed+"|draw|"+i);
    for(let j=0;j<mainQ[i];j++) main.push(mixed[j]);
    for(let j=mainQ[i];j<mainQ[i]+pilotQ[i];j++) pilot.push(mixed[j]);
  });
  return {main:shuffle(main,plan.seed+"|main"),pilot:shuffle(pilot,plan.seed+"|pilot"),sizes,mainQ,pilotQ};
}
function chanceAdjusted(observed, expected) {
  return expected >= 1 || observed===null ? null : (observed-expected)/(1-expected);
}
function stats(triples) {
  const n=triples.length;
  const positive=[0,0,0], pairMatches=[0,0,0], pairs=[[0,1],[0,2],[1,2]];
  let unanimous=0;
  for(const labels of triples) {
    labels.forEach((v,i)=>positive[i]+=v);
    pairs.forEach(([a,b],i)=>pairMatches[i]+=Number(labels[a]===labels[b]));
    unanimous+=Number(labels[0]===labels[1] && labels[1]===labels[2]);
  }
  const positiveRate=n?positive.reduce((a,b)=>a+b,0)/(3*n):null;
  const observed=n?pairMatches.reduce((a,b)=>a+b,0)/(3*n):null;
  const expected=n?positiveRate**2+(1-positiveRate)**2:null;
  const pairwise=pairs.map(([a,b],i)=>{
    const pa=positive[a]/n,pb=positive[b]/n, po=n?pairMatches[i]/n:null;
    return {a,b,agreement:po,cohen_kappa:n?chanceAdjusted(po,pa*pb+(1-pa)*(1-pb)):null};
  });
  return {n,unanimous,observed,expected,fleiss_kappa:n?chanceAdjusted(observed,expected):null,positive,pairwise};
}
function bootstrap(triples, bands, seed, reps=1000) {
  const groups=new Map();
  triples.forEach((v,i)=>{const k=bands[i];if(!groups.has(k))groups.set(k,[]);groups.get(k).push(v[0]+v[1]+v[2]);});
  const rng=random32(seed+"|bootstrap"),ks=[],n=triples.length;
  if(n>=2) for(let rep=0;rep<reps;rep++) {
    let positives=0,matches=0;
    for(const group of groups.values()) for(let i=0;i<group.length;i++) {
      const count=group[indexBelow(group.length,rng)];
      positives+=count;matches+=count===0||count===3?3:1;
    }
    const p=positives/(3*n),k=chanceAdjusted(matches/(3*n),p*p+(1-p)*(1-p));
    if(k!==null)ks.push(k);
  }
  ks.sort((a,b)=>a-b);
  const quantile=p=>{const i=(ks.length-1)*p;return ks[Math.floor(i)]+(ks[Math.ceil(i)]-ks[Math.floor(i)])*(i%1);};
  return {method:"Review-level percentile bootstrap within sampled strata",requested:reps,defined:ks.length,
    interval:ks.length>=.95*reps?[quantile(.025),quantile(.975)]:null};
}
function fileDownload(name, content, type="application/json") {
  const url=URL.createObjectURL(content instanceof Blob?content:new Blob([content],{type}));
  const a=document.createElement("a"); a.href=url; a.download=name; document.body.append(a); a.click(); a.remove();
  setTimeout(()=>URL.revokeObjectURL(url),30000);
}
function asCSV(rows,keys) {
  // Prevent formula interpretation in spreadsheet programs; JSON preserves exact text.
  const cell=x=>{let s=String(x??"");if(/^[\t\r\n ]*[=+@-]/.test(s))s="'"+s;return '"'+s.replaceAll('"','""')+'"';};
  return [keys,...rows.map(r=>keys.map(k=>r[k]))].map(row=>row.map(cell).join(",")).join("\r\n")+"\r\n";
}
function zipFiles(files) {
  const crcTable=Array.from({length:256},(_,i)=>{let c=i;for(let b=0;b<8;b++)c=(c&1)?0xEDB88320^(c>>>1):c>>>1;return c>>>0;});
  const crc=bytes=>{let c=0xFFFFFFFF;for(const b of bytes)c=crcTable[(c^b)&255]^(c>>>8);return(c^0xFFFFFFFF)>>>0;};
  const chunks=[],central=[];let offset=0,centralSize=0;const enc=new TextEncoder();
  for(const [path,value] of Object.entries(files)){
    const name=enc.encode(path),data=enc.encode(value),sum=crc(data);
    const header=new Uint8Array(30+name.length), h=new DataView(header.buffer);
    h.setUint32(0,0x04034b50,true);h.setUint16(4,20,true);h.setUint16(12,33,true);h.setUint32(14,sum,true);
    h.setUint32(18,data.length,true);h.setUint32(22,data.length,true);h.setUint16(26,name.length,true);header.set(name,30);
    chunks.push(header,data);
    const entry=new Uint8Array(46+name.length),e=new DataView(entry.buffer);
    e.setUint32(0,0x02014b50,true);e.setUint16(4,20,true);e.setUint16(6,20,true);e.setUint16(14,33,true);e.setUint32(16,sum,true);
    e.setUint32(20,data.length,true);e.setUint32(24,data.length,true);e.setUint16(28,name.length,true);e.setUint32(42,offset,true);entry.set(name,46);
    central.push(entry);centralSize+=entry.length;offset+=header.length+data.length;
  }
  const end=new Uint8Array(22),e=new DataView(end.buffer);e.setUint32(0,0x06054b50,true);
  e.setUint16(8,central.length,true);e.setUint16(10,central.length,true);e.setUint32(12,centralSize,true);e.setUint32(16,offset,true);
  return new Blob([...chunks,...central,end],{type:"application/zip"});
}
