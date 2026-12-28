const vm=require('node:vm'), fs=require('node:fs'), assert=require('node:assert/strict');
const path=process.argv[2]||'index.html';
const script=fs.readFileSync(path,'utf8').match(/<script>([\s\S]*?)<\/script>/)[1];
const now=Date.parse('2026-01-01T00:30:00Z');
const fixtureFeed='https://telemetry.synthetic.invalid/v2/heartbeat.json';
function harness(response, config={approved:fixtureFeed, configured:fixtureFeed}) {
  const els={}, timers=[], requests=[];
  const ctx={document:{getElementById(id){return els[id]||(els[id]={textContent:'n/a'});}},Date:class extends Date{static now(){return now;}}, AbortController,TextDecoder,Uint8Array,URL,
    location:{search:'?feed='+fixtureFeed}, localStorage:{getItem(){throw Error('storage override forbidden');}},
    fetch:(...args)=>{requests.push(args);return response();},setTimeout:(fn,ms)=>{timers.push({fn,ms});return timers.length;},clearTimeout:()=>{},setInterval:(fn,ms)=>timers.push({fn,ms}),Promise};
  // Synthetic pins injected into the exact script text, never production config.
  const input=config===null?script:script.replace('var APPROVED_PUBLIC_FEED = null;', 'var APPROVED_PUBLIC_FEED = '+JSON.stringify(config.approved)+';')
    .replace('var CONFIGURED_PUBLIC_FEED = null;', 'var CONFIGURED_PUBLIC_FEED = '+JSON.stringify(config.configured)+';');
  vm.runInNewContext(input,ctx);return {els,timers,requests};
}
const settle=()=>new Promise(r=>setImmediate(r));
const good={schema:'szl.commander-bridge.heartbeat.v2',utc:'2026-01-01T00:29:00Z',status:'LIVE',rail_ops_test:{verdict:'GREEN',roundtrip_ms:20}};
const fromChunks=(chunks, onCancel=()=>{}, metadata={})=>Promise.resolve({ok:true,url:fixtureFeed,redirected:false,headers:{get:()=> 'application/json; charset=utf-8'},body:{getReader(){
 let i=0; return {read:()=>Promise.resolve(i<chunks.length?{done:false,value:chunks[i++]}:{done:true}),
 cancel:()=>{onCancel();return Promise.resolve();},releaseLock:()=>{}};
}},...metadata});
const ok=b=>fromChunks([Buffer.from(JSON.stringify(b))]);
function unavailable(h) {
 assert.equal(h.els.badge.textContent,'UNAVAILABLE');
 assert.equal(h.els.v_source.textContent,'UNAVAILABLE');
 assert.equal(h.els.v_age.textContent,'n/a');
 assert.equal(h.els.v_ops.textContent,'n/a');
}
async function test(){
 const defaultOff=harness(()=>ok(good),null);await settle();unavailable(defaultOff);assert.equal(defaultOff.requests.length,0);assert.equal(defaultOff.timers.length,0);
 const rejectedConfigs=[
   {approved:null,configured:fixtureFeed},{approved:fixtureFeed,configured:null},
   {approved:fixtureFeed,configured:'https://other.synthetic.invalid/heartbeat.json'},
   ...['http://telemetry.synthetic.invalid/heartbeat.json','https://user@telemetry.synthetic.invalid/heartbeat.json',
       fixtureFeed+'?secret=synthetic',fixtureFeed+'?',fixtureFeed+'#frag',fixtureFeed+'#','https://telemetry.synthetic.invalid/%68eartbeat.json',
       'https://huggingface.co/datasets/SZLHOLDINGS/commander-bridge/resolve/main/heartbeat.json',
       'https://huggingface.co/datasets/szlholdings/commander-bridge/resolve/main/heartbeat.json',
       'https://hf.co/datasets/SZLHOLDINGS/commander-bridge/resolve/main/heartbeat.json',
       'https://huggingface.co//datasets/SZLHOLDINGS/commander-bridge/resolve/main/heartbeat.json',
       'https://huggingface.co/api/resolve-cache/datasets/SZLHOLDINGS/commander-bridge/fixture/heartbeat.json',
       'https://hf.co/api/resolve-cache/datasets/SZLHOLDINGS/commander-bridge/fixture/heartbeat.json',
       'https://cdn-lfs.huggingface.co/heartbeat.json','https://cas-bridge.xethub.hf.co/heartbeat.json',
       'https://szlholdings-commander-bridge.hf.space/heartbeat.json','https://huggingface.com/heartbeat.json',
       'https://huggingface.net/heartbeat.json','https://huggingface.io/heartbeat.json','https://xethub.com/heartbeat.json',
       'https://huggingface.co./heartbeat.json','https://telemetry.synthetic.invalid./heartbeat.json',
       'https://telemetry.synthetic.invalid//v2/heartbeat.json','https://telemetry.synthetic.invalid/v2/%2Fheartbeat.json',
       'https://telemetry.synthetic.invalid/api/resolve-cache/datasets/SZLHOLDINGS/commander-bridge/fixture/heartbeat.json',
       'https://telemetry.synthetic.invalid:8443/heartbeat.json','https://127.0.0.1/heartbeat.json',
       'https://telemetry.synthetic.invalid/not-heartbeat.json'].map(v=>({approved:v,configured:v}))
 ];
 for(const config of rejectedConfigs){const h=harness(()=>ok(good),config);await settle();unavailable(h);assert.equal(h.requests.length,0);}
 const fresh=harness(()=>ok(good));await settle();assert.equal(fresh.els.badge.textContent,'LIVE');assert.equal(fresh.els.v_source.textContent,'FRESH');
 assert.equal(fresh.requests[0][0],fixtureFeed);assert.equal(fresh.requests[0][1].credentials,'omit');assert.equal(fresh.requests[0][1].redirect,'error');assert.equal(fresh.requests[0][1].referrerPolicy,'no-referrer');
 for(const patch of [{utc:'2026-01-01T00:31:00Z'},{rail_ops_test:{verdict:'RED',roundtrip_ms:1}},{rail_ops_test:{verdict:'GREEN',roundtrip_ms:true}},{utc:'2026-02-30T00:29:00Z'},{schema:'szl.commander-bridge.heartbeat.v1'},{unexpected:'synthetic'},{rail_ops_test:{verdict:'GREEN',roundtrip_ms:2,extra:'synthetic'}},{rail_ops_test:[]},{rail_ops_test:{verdict:'GREEN',roundtrip_ms:null}},{utc:'2026-01-01T00:00:00Z',rail_ops_test:[]}]){
  const h=harness(()=>ok({...good,...patch}));await settle();unavailable(h);
 }
 const boundary=harness(()=>ok({...good,utc:'2026-01-01T00:05:00Z'}));await settle();assert.equal(boundary.els.v_source.textContent,'FRESH');
 const stale=harness(()=>ok({...good,utc:'2026-01-01T00:00:00Z'}));await settle();assert.equal(stale.els.v_source.textContent,'STALE');assert.equal(stale.els.badge.textContent,'UNAVAILABLE');assert.equal(stale.els.v_ops.textContent,'n/a');
 const rawGood=JSON.stringify(good);
 const duplicateTop=rawGood.replace('"status":"LIVE"','"status":"DEGRADED","status":"LIVE"');
 const duplicateNested=rawGood.replace('"verdict":"GREEN"','"verdict":"RED","verdict":"GREEN"');
 const escapedDuplicate=rawGood.replace('"status":"LIVE"','"status":"DEGRADED","\\u0073tatus":"LIVE"');
 for (const raw of [duplicateTop,duplicateNested,escapedDuplicate,rawGood.slice(0,-1)]) {
  const bad=harness(()=>fromChunks([Buffer.from(raw)]));await settle();unavailable(bad);
 }
 const reordered=JSON.stringify({status:good.status,rail_ops_test:{roundtrip_ms:20,verdict:'GREEN'},utc:good.utc,schema:good.schema},null,2);
 const spaced=harness(()=>fromChunks([Buffer.from(reordered.slice(0,8)),Buffer.from(reordered.slice(8))]));await settle();assert.equal(spaced.els.badge.textContent,'LIVE');
 const redNull=harness(()=>ok({...good, status:'DEGRADED',rail_ops_test:{verdict:'RED',roundtrip_ms:null}}));await settle();assert.equal(redNull.els.badge.textContent,'DEGRADED');assert.equal(redNull.els.v_source.textContent,'FRESH');
 for(const status of [401,403,404,429,503]){
  let reads=0;const h=harness(()=>Promise.resolve({url:fixtureFeed,redirected:false,ok:false,status,body:{getReader(){reads++;throw Error('must not read error body');}}}));await settle();unavailable(h);assert.equal(reads,0);
 }
 for(const metadata of [{redirected:true},{redirected:undefined},{url:'https://other.synthetic.invalid/heartbeat.json'},{headers:{get:()=> 'text/html'}}]){
  const h=harness(()=>fromChunks([Buffer.from(rawGood)],()=>{},metadata));await settle();unavailable(h);
 }
 let cancelled=false;const large=harness(()=>fromChunks([Buffer.alloc(3000,32),Buffer.alloc(1100,32)],()=>{cancelled=true;}));await settle();unavailable(large);assert.ok(cancelled);assert.equal(large.requests[0][1].signal.aborted,true);
 const invalidUtf=harness(()=>fromChunks([Uint8Array.from([0xff])]));await settle();unavailable(invalidUtf);
 let calls=0;const h=harness(()=>++calls===1?ok(good):Promise.reject(Error('synthetic')));await settle();
 h.timers.find(x=>x.ms===60000).fn();await settle();unavailable(h);
 const hanging=harness(()=>new Promise(()=>{}));await settle();assert.equal(hanging.requests.length,1);assert.equal(hanging.timers.filter(x=>x.ms===60000).length,0);
 hanging.timers.find(x=>x.ms===15000).fn();await settle();unavailable(hanging);assert.equal(hanging.requests[0][1].signal.aborted,true);assert.equal(hanging.timers.filter(x=>x.ms===60000).length,1);
 let resolveLate;const late=harness(()=>new Promise(r=>{resolveLate=r;}));await settle();late.timers.find(x=>x.ms===15000).fn();await settle();unavailable(late);
 resolveLate(await ok(good));await settle();unavailable(late);
 console.log('dashboard regressions: PASS (no-network synthetic)');
}
test().catch(e=>{console.error(e.message);process.exitCode=1;});
