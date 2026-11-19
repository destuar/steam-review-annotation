// Run with Node. No study records or browser storage are modified.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const core = fs.readFileSync(path.join(__dirname, '../web/core.js'), 'utf8');
const helpers = vm.runInNewContext(core+';({draw,quotas,stats,bootstrap,asCSV})', {TextEncoder});
const same = (a,b) => assert.deepEqual(JSON.parse(JSON.stringify(a)), b);
const rows=Array.from({length:103},(_,i)=>({id:String(i),band:i%5}));
for(const design of ['simple','stratified']) {
  for(const [main,pilot] of [[1,0],[1,102],[100,3],[103,0],[31,12]]) {
    const plan={design,main,pilot,seed:'replication'};
    const a=helpers.draw(rows,plan),b=helpers.draw([...rows].reverse(),plan);
    assert.equal(new Set([...a.main,...a.pilot].map(x=>x.id)).size,main+pilot);
    assert.equal(a.main.length,main);assert.equal(a.pilot.length,pilot);
    assert.equal(JSON.stringify(a),JSON.stringify(b));
  }
}
same(helpers.quotas([0,1,1,2,0],2),[0,1,0,1,0]);
assert.throws(()=>helpers.draw(rows,{main:100,pilot:10}));
const t=[[1,1,1],[0,0,0],[1,0,1],[1,0,0]],s=helpers.stats(t);
assert.ok(Math.abs(s.fleiss_kappa-1/3)<1e-12);
assert.equal(s.unanimous,2);assert.equal(s.observed,2/3);
same(s.positive,[3,1,2]);
assert.equal(s.pairwise[0].cohen_kappa,0.2);
assert.equal(helpers.stats([[0,0,0]]).fleiss_kappa,null);
assert.equal(helpers.stats([[1,1,1],[0,0,0]]).fleiss_kappa,1);
assert.ok(Math.abs(helpers.stats([[1,1,0],[0,0,1]]).fleiss_kappa + 1/3)<1e-12);
assert.equal(helpers.bootstrap([[1,1,1]],[0],'x').interval,null);
assert.equal(helpers.bootstrap([[1,1,1],[1,1,1]],[0,0],'x').defined,0);
const boot=helpers.bootstrap(t,[0,0,0,0],'x');
assert.ok(boot.defined>950&&boot.interval.length===2);
assert.equal(JSON.stringify(boot),JSON.stringify(helpers.bootstrap(t,[0,0,0,0],'x')));
assert.match(helpers.asCSV([{a:'=1+1'}],['a']), /'=1\+1/);
console.log('Sampling, agreement, bootstrap and CSV checks passed.');
