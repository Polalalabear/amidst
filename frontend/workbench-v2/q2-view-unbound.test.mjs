// A Q2 recording without a playable source run shows UNKNOWN (never a blank hidden view) and requests no frames.
import test from 'node:test';
import assert from 'node:assert/strict';

class El{
  constructor(tag){this.tag=tag;this.children=[];this.dataset={};this.style={};this.className='';this.textContent='';this.disabled=false;this.classList={add:()=>{},remove:()=>{},toggle:()=>{}};}
  append(...c){this.children.push(...c);}replaceChildren(...c){this.children=[...c];}remove(){}querySelectorAll(){return [];}addEventListener(){}
}
const text=n=>n.textContent+n.children.map(text).join('|');
globalThis.document={createElement:t=>new El(t),createTextNode:t=>({textContent:t,children:[]})};
const {mount}=await import('./q2-view.mjs');

const S=1e6,us=s=>Math.round(s*S);
const q2={schema_version:'q-demo.q2-response.v1',status:'COMPLETE',output_sha256:'a'.repeat(64),decision_source:'RULE_ONLY',fallback_reason:null,
  timeline:[{kind:'ON_CAMERA',camera_id:'A',range_us:[0,us(2)],observation_ids:['o1']}]};
const run={scene_id:'S',run_id:'r',camera_ids:['A'],sampling:{per_camera:[{camera_id:'A',source_frame_interval_us:50000}]},clock_mapping:{source_duration_us:8000000}};

function setup(activeRun){
  const state={task:'q2',q2,seeds:null,tUs:0,artifacts:{},playbackMode:'single',size:4,reviewMode:false,loading:false,selection:null,activeRun};
  const store={getState:()=>state,subscribe:()=>()=>{},dispatch(){}};
  const calls=[],session=new El('div'),timeline=new El('div');let viewReady=0;
  const playback={buffer:{async prepare(){calls.push('prepare');return {get:()=>({status:'MISSING'}),release(){}};},async prefetch(){calls.push('prefetch');}},pending(){},async present(){},viewReady(){viewReady++;}};
  const api={async frames(){calls.push('frames');return {ok:false};},async artifact(){return {ok:false};}};
  const view=mount({store,slots:{session,timeline},api,execute(){},playback});
  return {session,calls,view,viewReady:()=>viewReady};
}
const wrapOf=session=>session.children[0];

test('Q2 recording with no playable run: UNKNOWN note, view committed (not hidden), no frame request',async t=>{
  const rejections=[];const onRej=e=>rejections.push(e);process.on('unhandledRejection',onRej);t.after(()=>process.removeListener('unhandledRejection',onRej));
  const {session,calls,view,viewReady}=setup(null);
  await new Promise(r=>setTimeout(r,10));
  const wrap=wrapOf(session);
  assert.match(text(session),/UNKNOWN · 這筆錄製缺少來源綁定/);
  assert.equal(wrap.dataset.pending,undefined,'committed');
  // The fake element stores inline styles verbatim. Check what the view actually clears.
  assert.equal(wrap.style.cssText,'','commit must clear the hidden pending style');
  assert.ok(viewReady()>=1,"committed");assert.deepEqual(calls,[]);assert.deepEqual(rejections,[]);view.destroy();
});
test('Q2 with a playable run still requests its frames',async()=>{
  const {calls,view}=setup(run);await new Promise(r=>setTimeout(r,10));
  assert.ok(calls.includes('prepare'));view.destroy();
});
