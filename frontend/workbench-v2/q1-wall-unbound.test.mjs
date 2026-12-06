// A sealed Q1 recording without its source pins stays readable, but its query page never asks /api/q_frames.
import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {playableRunFor,sourceBindingOf} from './q-api.mjs';

class El{
  constructor(tag){this.tag=tag;this.children=[];this.dataset={};this.style={};this.className='';this.textContent='';this.disabled=false;this.classList={add:()=>{},remove:()=>{},toggle:()=>{}};}
  append(...c){this.children.push(...c);}replaceChildren(...c){this.children=[...c];}after(){}remove(){}querySelectorAll(){return [];}
}
const all=(n,f,out=[])=>{if(f(n))out.push(n);for(const c of n.children)all(c,f,out);return out;};
globalThis.document={createElement:t=>new El(t),createTextNode:t=>({textContent:t})};
const {mount}=await import('./q1-wall-view.mjs');

const pins={detection_index_sha256:'d'.repeat(64),parameter_set_sha256:'p'.repeat(64),clock_mapping_sha256:'c'.repeat(64)};
const scopeOf=over=>({scene_id:'S',run_ids:['r'],...pins,...over});
const run={scene_id:'S',run_id:'r',camera_ids:['A'],sampling:{per_camera:[{camera_id:'A',source_frame_interval_us:50000}]},clock_mapping:{source_duration_us:8000000}};

test('playableRunFor: pinned recording gets its run; any missing playback pin or foreign run gets null',()=>{
  const boot={runs:[run]};
  assert.equal(playableRunFor(boot,scopeOf({})),run);
  for(const k of Object.keys(pins))assert.equal(playableRunFor(boot,scopeOf({[k]:null})),null,k);
  assert.equal(playableRunFor(boot,scopeOf({run_ids:['r','x']})),null);
  assert.equal(playableRunFor(boot,scopeOf({run_ids:['other']})),null);
  assert.equal(playableRunFor(boot,scopeOf({}),{playable:false,missing:['x']}),null,'replay verdict wins');
  assert.equal(sourceBindingOf(scopeOf({region_graph_sha256:null})).playable,true);
});

test('wiring: the recording entry point takes its run from playableRunFor, not from scene_id/run_id alone',()=>{
  const app=readFileSync(new URL('./app.mjs',import.meta.url),'utf8');
  const rec=app.slice(app.indexOf('handlers.recording='),app.indexOf('const manualButton'));
  assert.match(rec,/playableRunFor\(/);assert.match(rec,/result\.sourceBinding/);
  assert.doesNotMatch(rec,/runs\.find\(r=>r\.scene_id===/);
});

function mountWall(activeRun){
  const store=(()=>{const state={task:'q1',size:4,page:0,reviewMode:false,loading:false,selection:null,tUs:0,activeRun,
    q1:{status:'READY',results_total:1,returned_count:1,no_match_cameras:[],not_evaluated_cameras:[],output_sha256:'a'.repeat(64),resolved_scope:scopeOf({}),
      results:[{camera_id:'A',rank:1,coverage:{},matched_segments:[{range_us:[0,1000000],matched_frames:1,evaluated_frames:1,representative:{observation_ids:['o'],media_token:'t'.repeat(43)}}]}]}};
    const seen=[];return {getState:()=>state,subscribe:()=>()=>{},dispatch:a=>seen.push(a),seen};})();
  const calls=[],api={async mediaGrant(){return {ok:false};},async frames(){calls.push('frames');return {ok:false};},async artifact(){return {ok:false};},getSession:()=>'s'};
  const root=new El('div'),playback={buffer:{async prepare(){calls.push('prepare');throw new Error('no');},prefetch:async()=>{}},pending(){},present:async()=>{}};
  const view=mount({store,slots:{wall:root},api,execute(){},playback});
  return {root,store,calls,view};
}
test('Q1 recording without a playable run: play buttons are disabled, UNKNOWN is shown, nothing is fetched',async()=>{
  const {root,store,calls,view}=mountWall(null);
  const buttons=all(root,n=>n.tag==='button'&&/播放/.test(n.textContent));
  assert.ok(buttons.length>=2,'both the wall button and the segment button exist');
  assert.ok(buttons.every(b=>b.disabled),'play buttons disabled');
  assert.ok(all(root,n=>/UNKNOWN/.test(n.textContent)&&/來源綁定/.test(n.textContent)).length>=1);
  for(const b of buttons)b.onclick?.();
  await new Promise(r=>setTimeout(r,5));
  assert.deepEqual(calls,[],'no frame request');view.destroy();void store;
});
test('Q1 recording with a playable run keeps its play buttons enabled',()=>{
  const {root,view}=mountWall(run);
  assert.ok(all(root,n=>n.tag==='button'&&/播放/.test(n.textContent)).every(b=>!b.disabled));view.destroy();
});
