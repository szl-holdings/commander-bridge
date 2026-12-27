const vm=require('node:vm'), fs=require('node:fs'), assert=require('node:assert/strict');
const path=process.argv[2]||'index.html', base=path.startsWith('baseline/');
const script=fs.readFileSync(path,'utf8').match(/<script>([\s\S]*?)<\/script>/)[1];
const now=Date.parse('2026-01-01T00:30:00Z');
function harness(response) {
  const els={}, timers=[], requests=[];
  const ctx={document:{getElementById(id){return els[id]||(els[id]={textContent:'n/a'});}},Date:class extends Date{static now(){return now;}}, AbortController,
    fetch:(...args)=>{requests.push(args);return response();},setTimeout:(fn,ms)=>{timers.push({fn,ms});return timers.length;},clearTimeout:()=>{},setInterval:(fn,ms)=>timers.push({fn,ms}),Promise};
  vm.runInNewContext(script,ctx);return {els,timers,requests};
}
const settle=()=>new Promise(r=>setImmediate(r));
const good={schema:'szl.commander-bridge.heartbeat.v2',utc:'2026-01-01T00:29:00Z',status:'LIVE',rail_ops_test:{verdict:'GREEN',roundtrip_ms:20}};
const ok=b=>Promise.resolve({ok:true,json:()=>Promise.resolve(b)});
async function test(){
 const fresh=harness(()=>ok(good));await settle();assert.equal(fresh.els.badge.textContent,'LIVE');
 for(const patch of [{utc:'2026-01-01T00:31:00Z'},{rail_ops_test:{verdict:'RED',roundtrip_ms:1}},{rail_ops_test:{verdict:'GREEN',roundtrip_ms:true}},{utc:'2026-02-30T00:29:00Z'},{schema:'szl.commander-bridge.heartbeat.v1'},{utc:'2026-01-01T00:00:00Z'}]){
  const h=harness(()=>ok({...good,...patch}));await settle();assert.notEqual(h.els.badge.textContent,'LIVE');
 }
 let calls=0;const h=harness(()=>++calls===1?ok(good):Promise.reject(Error('synthetic')));await settle();
 h.timers.find(x=>x.ms===60000).fn();await settle();assert.equal(h.els.badge.textContent,'OFFLINE');assert.equal(h.els.v_ops.textContent,'n/a');
 const hanging=harness(()=>new Promise(()=>{}));await settle();assert.equal(hanging.requests.length,1);assert.equal(hanging.timers.filter(x=>x.ms===60000).length,0);
 hanging.timers.find(x=>x.ms===15000).fn();await settle();assert.equal(hanging.els.badge.textContent,'OFFLINE');assert.equal(hanging.timers.filter(x=>x.ms===60000).length,1);
 console.log('dashboard regressions: PASS');
}
test().catch(e=>{console.error(e.message);process.exitCode=1;});
