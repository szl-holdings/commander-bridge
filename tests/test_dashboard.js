const vm=require('node:vm'), fs=require('node:fs'), assert=require('node:assert/strict');
const path=process.argv[2]||'index.html', base=path.startsWith('baseline/');
const script=fs.readFileSync(path,'utf8').match(/<script>([\s\S]*?)<\/script>/)[1];
const now=Date.parse('2026-01-01T00:30:00Z');
function harness(response) {
  const els={}, timers=[], requests=[];
  const ctx={document:{getElementById(id){return els[id]||(els[id]={textContent:'n/a'});}},Date:class extends Date{static now(){return now;}}, AbortController,TextDecoder,Uint8Array,
    fetch:(...args)=>{requests.push(args);return response();},setTimeout:(fn,ms)=>{timers.push({fn,ms});return timers.length;},clearTimeout:()=>{},setInterval:(fn,ms)=>timers.push({fn,ms}),Promise};
  vm.runInNewContext(script,ctx);return {els,timers,requests};
}
const settle=()=>new Promise(r=>setImmediate(r));
const good={schema:'szl.commander-bridge.heartbeat.v2',utc:'2026-01-01T00:29:00Z',status:'LIVE',rail_ops_test:{verdict:'GREEN',roundtrip_ms:20}};
const fromChunks=(chunks, onCancel=()=>{})=>Promise.resolve({ok:true,body:{getReader(){
 let i=0; return {read:()=>Promise.resolve(i<chunks.length?{done:false,value:chunks[i++]}:{done:true}),
 cancel:()=>{onCancel();return Promise.resolve();},releaseLock:()=>{}};
}}});
const ok=b=>fromChunks([Buffer.from(JSON.stringify(b))]);
async function test(){
 const fresh=harness(()=>ok(good));await settle();assert.equal(fresh.els.badge.textContent,'LIVE');
 for(const patch of [{utc:'2026-01-01T00:31:00Z'},{rail_ops_test:{verdict:'RED',roundtrip_ms:1}},{rail_ops_test:{verdict:'GREEN',roundtrip_ms:true}},{utc:'2026-02-30T00:29:00Z'},{schema:'szl.commander-bridge.heartbeat.v1'},{utc:'2026-01-01T00:00:00Z'},{unexpected:'synthetic'},{rail_ops_test:{verdict:'GREEN',roundtrip_ms:2,extra:'synthetic'}},{rail_ops_test:[]},{rail_ops_test:{verdict:'GREEN',roundtrip_ms:null}}]){
  const h=harness(()=>ok({...good,...patch}));await settle();assert.notEqual(h.els.badge.textContent,'LIVE');
 }
 const rawGood=JSON.stringify(good);
 const duplicateTop=rawGood.replace('"status":"LIVE"','"status":"DEGRADED","status":"LIVE"');
 const duplicateNested=rawGood.replace('"verdict":"GREEN"','"verdict":"RED","verdict":"GREEN"');
 const escapedDuplicate=rawGood.replace('"status":"LIVE"','"status":"DEGRADED","\\u0073tatus":"LIVE"');
 for (const raw of [duplicateTop,duplicateNested,escapedDuplicate,rawGood.slice(0,-1)]) {
  const bad=harness(()=>fromChunks([Buffer.from(raw)]));await settle();assert.notEqual(bad.els.badge.textContent,'LIVE');
 }
 const reordered=JSON.stringify({status:good.status,rail_ops_test:{roundtrip_ms:20,verdict:'GREEN'},utc:good.utc,schema:good.schema},null,2);
 const spaced=harness(()=>fromChunks([Buffer.from(reordered.slice(0,8)),Buffer.from(reordered.slice(8))]));await settle();assert.equal(spaced.els.badge.textContent,'LIVE');
 const redNull=harness(()=>ok({...good, status:'DEGRADED',rail_ops_test:{verdict:'RED',roundtrip_ms:null}}));await settle();assert.equal(redNull.els.badge.textContent,'DEGRADED');
 let cancelled=false;const large=harness(()=>fromChunks([Buffer.alloc(3000,32),Buffer.alloc(1100,32)],()=>{cancelled=true;}));await settle();assert.equal(large.els.badge.textContent,'OFFLINE');assert.ok(cancelled);assert.equal(large.requests[0][1].signal.aborted,true);assert.equal(large.requests[0][1].credentials,'omit');
 let calls=0;const h=harness(()=>++calls===1?ok(good):Promise.reject(Error('synthetic')));await settle();
 h.timers.find(x=>x.ms===60000).fn();await settle();assert.equal(h.els.badge.textContent,'OFFLINE');assert.equal(h.els.v_ops.textContent,'n/a');
 const hanging=harness(()=>new Promise(()=>{}));await settle();assert.equal(hanging.requests.length,1);assert.equal(hanging.timers.filter(x=>x.ms===60000).length,0);
 hanging.timers.find(x=>x.ms===15000).fn();await settle();assert.equal(hanging.els.badge.textContent,'OFFLINE');assert.equal(hanging.timers.filter(x=>x.ms===60000).length,1);
 console.log('dashboard regressions: PASS');
}
test().catch(e=>{console.error(e.message);process.exitCode=1;});
