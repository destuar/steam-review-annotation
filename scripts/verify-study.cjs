// Recreate the draw and pre-adjudication agreement from an exported workspace.
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const crypto = require('node:crypto');
const zlib = require('node:zlib');
const assert = require('node:assert/strict');
const base = path.resolve(__dirname, '..');
const core = fs.readFileSync(path.join(base, 'web/core.js'), 'utf8');
const methods = vm.runInNewContext(core+';({draw,stats,bootstrap,validationFrame})', {TextEncoder});
async function verify(file) {
  if(!file) throw Error('Usage: node scripts/verify-study.cjs path/to/study-backup.json');
  const study = JSON.parse(fs.readFileSync(file, 'utf8'));
  if(study.type !== 'rwb-study-v1' || !study.draw) throw Error('Choose a frozen study backup.');
  const audit = JSON.parse(fs.readFileSync(path.join(base,'data/cleaning-report.json'), 'utf8'));
  const corpus = audit.corpora.find(c=>c.key===study.plan.corpus);
  assert.equal(study.frameFingerprint,corpus.frame_sha256);
  const hash = crypto.createHash('sha256');
  const stream = fs.createReadStream(path.join(base,'data',corpus.file)).pipe(zlib.createGunzip());
  const rows = [];
  const decoder = new TextDecoder('utf-8', {fatal:true});
  let rest = '';
  for await(const chunk of stream) {
    hash.update(chunk);
    const lines = (rest + decoder.decode(chunk,{stream:true})).split('\n');
    rest = lines.pop();
    for(const line of lines) if(line) rows.push(JSON.parse(line));
  }
  rest += decoder.decode();
  if(rest.trim()) rows.push(JSON.parse(rest));
  assert.equal(hash.digest('hex'),corpus.frame_sha256);
  let eligible = rows;
  if (study.plan.excludeStudy) {
    assert.match(study.plan.excludeStudy, /^[a-f0-9-]{36}$/);
    const prior = JSON.parse(fs.readFileSync(path.join(base,'studies',study.plan.excludeStudy,'main/protocol.json')));
    assert.equal(prior.frameFingerprint, study.frameFingerprint);
    eligible = methods.validationFrame(rows, [...prior.draw.main, ...prior.draw.pilot]);
    const idsHash = crypto.createHash('sha256').update(eligible.map(r=>r.id+'\n').join('')).digest('hex');
    assert.equal(study.samplingFrame.ids_sha256, idsHash);
    assert.equal(study.samplingFrame.eligible, eligible.length);
    assert.deepEqual(study.samplingFrame.bands, study.draw.sizes);
  }
  const draw = methods.draw(eligible,study.plan);
  assert.deepEqual(JSON.parse(JSON.stringify(draw)),study.draw);
  const report={study:study.id,frame_sha256:study.frameFingerprint,draw_reproduced:true,rounds:{}};
  for(const phase of ['pilot','main']) {
    const round=study.rounds[phase];
    if(!round || !round.returns.every(Boolean)) continue;
    const ids=draw[phase].map(row=>row.id);
    const maps=round.returns.map((ret,i)=>{
      assert.equal(ret.slot,i);assert.equal(ret.token,round.tokens[i]);assert.equal(ret.study,study.id);
      assert.equal(ret.phase,phase);assert.equal(ret.version,round.version);
      assert.equal(ret.answers.length,ids.length);
      const map=new Map(ret.answers.map(a=>[a.id,a.label]));
      for(const id of ids) assert.ok([0,1].includes(map.get(id)));
      return map;
    });
    const triples=ids.map(id=>maps.map(m=>m.get(id)));
    const strata=draw[phase].map(u=>study.plan.design==='stratified'?u.band:0);
    report.rounds[phase]={...methods.stats(triples),ci:methods.bootstrap(triples,strata,study.plan.seed+'|'+phase)};
  }
  console.log(JSON.stringify(report,null,2));
}
verify(process.argv[2]).catch(e=>{console.error(e.message);process.exitCode=1;});
