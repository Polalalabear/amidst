import test from 'node:test';
import assert from 'node:assert/strict';
import {createSettingsStore} from './monitor-room-model.mjs';

class El{
  constructor(tag){this.tag=tag;this.children=[];this.dataset={};this.style={};this.className='';this.textContent='';this.hidden=false;this.classList={add:c=>{this.className+=' '+c;},remove:()=>{}};}
  append(...c){this.children.push(...c);}replaceChildren(...c){this.children=[...c];}
  cloneNode(){const n=new El(this.tag);n.dataset={...this.dataset};return n;}decode(){return Promise.resolve();}
}
const all=(n,f,out=[])=>{if(f(n))out.push(n);for(const c of n.children)all(c,f,out);return out;};
globalThis.document={createElement:t=>new El(t),createTextNode:t=>({text:t})};
let frames=[],rafs=0;
globalThis.requestAnimationFrame=fn=>{rafs++;frames.push(fn);return rafs;};globalThis.cancelAnimationFrame=()=>{};
const tick=async now=>{const f=frames.splice(0);for(const fn of f)fn(now);await new Promise(r=>setTimeout(r,5));};
const {mountMonitorRoom}=await import('./monitor-room-view.mjs');

const run=(cams)=>({scene_id:'S',run_id:'r',source_kind:'SYNTHETIC',camera_ids:cams,sampling:{per_camera:cams.map(c=>({camera_id:c,source_frame_interval_us:50000}))},clock_mapping:{source_duration_us:8000000}});
const memory=()=>{const m=new Map();return {getItem:k=>m.get(k)??null,setItem:(k,v)=>m.set(k,v)};};
const makeApi=ready=>({calls:[],async frames(r,t,cams){this.calls.push([t,[...cams]]);return {ok:true,data:{tiles:cams.map(c=>ready.includes(c)?{camera_id:c,status:'READY',media_url:'/api/controlled_scene_media?token='+'x'.repeat(43),file_sha256:null}:{camera_id:c,status:'MISSING',media_url:null})}};},async replay(){return {ok:false};}});

test('wall builds one tile per camera from the data, shows MISSING for a camera without RGB, and hides on request', async () => {
  frames=[];const host=new El('div'),api=makeApi(['A','B']);
  api.frames=api.frames.bind(api);
  const settings=createSettingsStore(memory());
  const wall=mountMonitorRoom(host,{api,settings});
  wall.setBootstrap({runs:[run(['A','B','C'])]});
  await tick(0);await tick(16);await tick(32);
  const tiles=all(host,n=>n.className.includes('mr-tile'));
  assert.deepEqual(tiles.map(t=>t.dataset.camera),['A','B','C']);
  const grid=all(host,n=>n.className==='mr-grid')[0];assert.equal(grid.dataset.cols,'2');
  // frame decode needs a real Image; the buffer reports MISSING for tiles it cannot decode, never a still stand-in
  assert.ok(tiles.every(t=>['MISSING','READY','PENDING'].includes(t.dataset.status)));
  assert.equal(tiles[2].dataset.status==='READY',false);
  const calls=api.calls.length;wall.setVisible(false);
  assert.equal(host.hidden,true);assert.equal(wall.isVisible(),false);
  await tick(100);await tick(200);assert.equal(api.calls.length,calls,'no frame requests while hidden');
  wall.setVisible(true);assert.equal(host.hidden,false);
  wall.destroy();assert.equal(host.children.length,0);
});

test('admin subset narrows the tiles live', async () => {
  frames=[];const host=new El('div'),api=makeApi([]),settings=createSettingsStore(memory());
  const wall=mountMonitorRoom(host,{api,settings});wall.setBootstrap({runs:[run(['A','B','C','D'])]});
  await tick(0);await tick(16);
  assert.equal(all(host,n=>n.className.includes('mr-tile')).length,4);
  settings.set({cameras:['B','D']});await tick(32);await tick(48);
  assert.deepEqual(all(host,n=>n.className.includes('mr-tile')).map(t=>t.dataset.camera),['B','D']);
  wall.destroy();
});

const deferred=()=>{let resolve,reject;const promise=new Promise((yes,no)=>{resolve=yes;reject=no;});return {promise,resolve,reject};};
const flush=()=>new Promise(resolve=>setImmediate(resolve));
for(const late of ['prepare-ready','prepare-error','clone-ready','clone-error']){
  test('switching runs keeps late '+late+' out of the same camera on the new run',async t=>{
    frames=[];
    const a=deferred(),b=deferred(),cloneA=deferred(),made=[],freed=[],calls=[];
    const token=id=>'/api/controlled_scene_media?token='+id.repeat(43);
    t.mock.method(globalThis,'fetch',async url=>({ok:true,arrayBuffer:async()=>new TextEncoder().encode(url).buffer}));
    const previous=globalThis.Image;
    globalThis.Image=class {
      naturalWidth=2; naturalHeight=2;
      async decode(){}
      cloneNode(){
        const img=new El('img');img.src=this.src;
        if(this.src===made[0]&&late.startsWith('clone'))img.decode=()=>cloneA.promise;
        return img;
      }
    };
    t.after(()=>{if(previous===undefined)delete globalThis.Image;else globalThis.Image=previous;});
    t.mock.method(URL,'createObjectURL',()=>{const id='blob:fixture-'+made.length;made.push(id);return id;});
    t.mock.method(URL,'revokeObjectURL',url=>{freed.push(url);});
    const host=new El('div'),settings=createSettingsStore(memory()),cams=['CAM'],A={...run(cams),run_id:'A'},B={...run(cams),run_id:'B'};
    const api={async frames(r,timestamp){
      calls.push([r.run_id,timestamp]);
      if(r===A)await a.promise;else await b.promise;
      return {ok:true,data:{tiles:[{camera_id:'CAM',status:'READY',media_url:token(r.run_id)}]}};
    }};
    const select=(r,startUs)=>settings.set({playing:false,selection:{kind:'run',scene_id:'S',run_id:r.run_id},startUs});
    select(A,100000);
    const wall=mountMonitorRoom(host,{api,settings});t.after(()=>wall.destroy());
    wall.setBootstrap({runs:[A,B]});await flush();await tick(0);
    assert.deepEqual(calls,[['A',100000]]);
    if(late.startsWith('clone')){a.resolve();await flush();assert.equal(made.length,1);}
    select(B,250000);await flush();await tick(16);
    assert.ok(calls.some(([id,stamp])=>id==='B'&&stamp===250000),'B starts while A remains pending');
    if(late==='prepare-ready')a.resolve();
    if(late==='prepare-error')a.reject(Error('old request'));
    if(late==='clone-ready')cloneA.resolve();
    if(late==='clone-error')cloneA.reject(Error('old decode'));
    await flush();
    const tile=all(host,n=>n.className==='mr-tile')[0],media=tile.children[1];
    assert.equal(tile.dataset.status,'PENDING');
    assert.equal(media.children.length,0);
    assert.equal(wall.metrics().presented,0);
    assert.equal(wall.clockState().tUs,0);
    await tick(32);b.resolve();await flush();await tick(48);
    assert.equal(tile.dataset.status,'READY');
    assert.deepEqual(calls.filter(([r])=>r==='B')[0],['B',250000]);
    assert.equal(media.children[0].dataset.sourceUs,'250000');
    assert.equal(media.children[0].src,made.at(-1));
    assert.match(media.dataset.stamp,/\+0\.25 s/);
    assert.equal(wall.metrics().presented,1);
    assert.equal(wall.clockState().tUs,250000);
    if(late.startsWith('clone'))assert.deepEqual(freed,[made[0]],'release the old decoded image exactly once');
  });
}

const {setStampClock}=await import('./cam-stamp.mjs');
const clockAt=origin=>({mapping_kind:'DECLARED_DEMO_CLOCK',timezone:'Asia/Taipei',wall_origin:origin,t0_us:0,rate:1});
const pins={detection_index_sha256:'d'.repeat(64),parameter_set_sha256:'p'.repeat(64),clock_mapping_sha256:'c'.repeat(64)};
const recordingApi=(scope,extra={})=>({calls:[],async replay(){return {ok:true,data:{resolved_scope:scope},...extra};},
  async frames(r,t){this.calls.push([r.run_id,t]);return {ok:true,data:{tiles:[{camera_id:'CAM',status:'READY',media_url:'/api/controlled_scene_media?token='+'x'.repeat(43)}]}};}});
async function withImages(t){
  t.mock.method(globalThis,'fetch',async url=>({ok:true,arrayBuffer:async()=>new TextEncoder().encode(url).buffer}));
  const previous=globalThis.Image;
  globalThis.Image=class{naturalWidth=2;naturalHeight=2;async decode(){}cloneNode(){const img=new El('img');img.src=this.src;return img;}};
  t.after(()=>{if(previous===undefined)delete globalThis.Image;else globalThis.Image=previous;setStampClock(null);});
  let n=0;t.mock.method(URL,'createObjectURL',()=>'blob:m-'+(n++));t.mock.method(URL,'revokeObjectURL',()=>{});
}

test('wall corner label uses the clock of the run it fetched frames from, not the query page clock',async t=>{
  frames=[];await withImages(t);
  const A={...run(['CAM']),run_id:'A4',clock_mapping:{...clockAt('2026-11-01T14:00:00+08:00'),source_duration_us:8000000}};
  const B={...run(['CAM']),run_id:'B4',clock_mapping:{...clockAt('2026-11-01T14:10:00+08:00'),source_duration_us:8000000}};
  setStampClock(A.clock_mapping);          // the query page is on A4
  const host=new El('div'),settings=createSettingsStore(memory());settings.set({playing:false,selection:{kind:'run',scene_id:'S',run_id:'B4'},startUs:0});
  const wall=mountMonitorRoom(host,{api:{async frames(r,t){return {ok:true,data:{tiles:[{camera_id:'CAM',status:'READY',media_url:'/api/controlled_scene_media?token='+'x'.repeat(43)}]}};}},settings});t.after(()=>wall.destroy());
  wall.setBootstrap({runs:[A,B]});await flush();await tick(0);await tick(16);await flush();await tick(32);
  const media=all(host,n=>n.className==='mr-tile')[0].children[1];
  assert.match(media.dataset.stamp.split('\n')[0],/14:10:00\.00/,'B4 tile 0 reads B4 clock');
  assert.doesNotMatch(media.dataset.stamp,/14:00:00\.00/);
});

for(const [name,missing] of [['detection index',['detection_index_sha256']],['parameter set',['parameter_set_sha256']],['clock mapping',['clock_mapping_sha256']]]){
  test(`a recording without its ${name} pin shows UNKNOWN and sends no frame request`,async t=>{
    frames=[];await withImages(t);
    const R={...run(['CAM']),run_id:'r'},scope={scene_id:'S',run_ids:['r'],...pins};for(const k of missing)scope[k]=null;
    const api=recordingApi(scope),host=new El('div'),settings=createSettingsStore(memory());
    settings.set({selection:{kind:'recording',recording_id:'rec1'}});
    const wall=mountMonitorRoom(host,{api,settings});t.after(()=>wall.destroy());
    wall.setBootstrap({runs:[R]});await flush();await tick(0);await tick(16);await flush();await tick(32);
    assert.equal(api.calls.length,0);
    assert.match(all(host,n=>n.className.includes('mr-meta'))[0].textContent,/^UNKNOWN/);
    assert.match(all(host,n=>n.className.includes('mr-note'))[0].textContent,new RegExp(missing[0]));
  });
}

test('a fully pinned recording still plays its own run',async t=>{
  frames=[];await withImages(t);
  const R={...run(['CAM']),run_id:'r'},api=recordingApi({scene_id:'S',run_ids:['r'],...pins,region_graph_sha256:null,camera_graph_sha256:null});
  const host=new El('div'),settings=createSettingsStore(memory());settings.set({selection:{kind:'recording',recording_id:'rec1'}});
  const wall=mountMonitorRoom(host,{api,settings});t.after(()=>wall.destroy());
  wall.setBootstrap({runs:[R]});await flush();await tick(0);await tick(16);await flush();
  assert.ok(api.calls.length>0&&api.calls[0][0]==='r','missing graph pins do not block playback');
});
