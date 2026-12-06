// Same Q requests for Demo/review. Source selection never falls back to fixtures.
import { createEpoch,apiError,errorFromBody,validateBootstrap as legacyBootstrap } from './api.mjs';
import { parseRaw,checkRequest,validateQResponse,contentHash,sha256Hex,noPrivate,freezeDeep,isValidated,checkDecision,responseKind } from './q-validate.mjs';
import { validateClock } from './q-time.mjs';
export const FIXTURE_ORIGIN='SYNTHETIC_FIXTURE';
const files=Object.freeze({q1:['q1-ready','q1-partial','q1-no-match','q1-out-of-range'],q2:['q2-rule','q2-agent','q2-no-support'],q3:['q3-parsed','q3-clarification','q3-unsupported','q3-failed']});
const paths=Object.freeze({q1:'/api/q1_camera_search',q2:'/api/q2_session',q3:'/api/q3_parse'});
const corePaths=Object.freeze({search:'/api/q_core_search',track:'/api/q_core_track'});
const equalRequest=(a,b)=>{const clean=q=>Object.fromEntries(Object.entries(q).filter(([k])=>!['session_ref','origin'].includes(k)));return JSON.stringify(clean(a))===JSON.stringify(clean(b));};
function stable(value){if(Array.isArray(value))return value.map(stable);if(value&&typeof value==='object')return Object.fromEntries(Object.keys(value).sort().map(k=>[k,stable(value[k])]));return value;}
const matches=(a,b)=>equalRequest(stable(a),stable(b));
const need=(ok,code)=>{if(!ok)throw new Error(code);};

export async function validateQBootstrap(input) {
  try {
    const b=typeof input==='string'?parseRaw(input):parseRaw(JSON.stringify(input));
    if(b.schema_version==='controlled-scene.bootstrap.v1'){legacyBootstrap(b);throw new Error('Q_BOOTSTRAP_NOT_AVAILABLE');}
    need(b.schema_version==='q-demo.api-bootstrap.v1'&&b.gt_read===false&&b.identity_verdict==='UNCONFIRMED','BOOTSTRAP_BOUNDARY');
    need(['LIVE','RECORDED','UNAVAILABLE',FIXTURE_ORIGIN].includes(b.data_origin)&&['AVAILABLE','NOT_READY'].includes(b.status),'BOOTSTRAP_STATUS');
    need(b.default_switch_mode==='RULE_ONLY'&&Array.isArray(b.runs)&&Array.isArray(b.recordings),'BOOTSTRAP_FIELDS');noPrivate(b);
    for(const run of b.runs){need(typeof run.scene_id==='string'&&typeof run.run_id==='string'&&Array.isArray(run.camera_ids)&&new Set(run.camera_ids).size===run.camera_ids.length,'BOOTSTRAP_SCOPE');
      if(run.clock_mapping){const c=await validateClock(run.clock_mapping);need(c.ok&&c.data.run_id===run.run_id,'CLOCK_MAPPING_INVALID');}
      need(run.query_defaults&&run.sampling&&Number.isFinite(run.index_score_floor),'QUERY_SETTINGS_MISSING');
      const catalog=run.supported_classes;need(catalog&&await contentHash(catalog,{excludeRoot:['content_sha256','stats']})===catalog.content_sha256,'CLASS_CATALOG_PIN');
    }
    return {ok:true,data:freezeDeep(b)};
  }catch(error){return apiError(error.message);}
}

export function buildQ1(run,session,args={}) {
  const q={schema_version:'q-demo.q1-request.v1',session_ref:session,scene_id:run.scene_id,run_ids:[run.run_id],
    time:{kind:'SOURCE',run_id:run.run_id,range_us:[0,run.clock_mapping.source_duration_us]},
    condition:{class_label:'person',min_count_per_frame:run.query_defaults.min_count_per_frame,color:null,query_min_score:run.query_defaults.query_min_score},
    camera_ids:null,region_ids:null,page_size:run.query_defaults.page_size,cursor:null,origin:'MANUAL',...args};checkRequest('q1',q);return q;
}
export function buildQ2(run,session,seed,args={}) {
  const q={schema_version:'q-demo.q2-request.v1',session_ref:session,scene_id:run.scene_id,run_ids:[run.run_id],
    time:{kind:'SOURCE',run_id:run.run_id,range_us:[0,run.clock_mapping.source_duration_us]},seed,switch_mode:'RULE_ONLY',parameter_set_id:run.parameter_set_id,...args};checkRequest('q2',q);return q;
}
export function buildQ3(run,session,text,parserMode='RULE_ONLY') {
  const q={schema_version:'q-demo.q3-parse-request.v1',session_ref:session,text,locale:'zh-TW',context:{scene_id:run.scene_id,run_ids:[run.run_id],clock_mapping_sha256:run.clock_mapping?.content_sha256??null},parser_mode:parserMode};checkRequest('q3',q);return q;
}

// Archived-response lookup and source playback are separate questions: the sealed response is always readable, but the source video
// plays only when the recording names the pins that bind it to one run. A missing pin means UNKNOWN, never a same-named run.
export const PLAYBACK_PINS=Object.freeze(['detection_index_sha256','parameter_set_sha256','clock_mapping_sha256']);
export function sourceBindingOf(scope){
  const missing=PLAYBACK_PINS.filter(field=>scope?.[field]==null);
  return Object.freeze({playable:missing.length===0&&Boolean(scope?.scene_id)&&Array.isArray(scope?.run_ids)&&scope.run_ids.length===1,missing:Object.freeze(missing)});
}
// The run a replayed recording may play: null unless its pins bind it to exactly one bootstrap run (never a same-named run).
export function playableRunFor(bootstrap,scope,binding=sourceBindingOf(scope)){
  if(!binding?.playable)return null;
  return bootstrap?.runs?.find(r=>r.scene_id===scope.scene_id&&r.run_id===scope.run_ids?.[0])??null;
}
export function createQApi({fetchImpl=globalThis.fetch,source='SERVER',fixtureBase='/workbench-v2/fixtures/',role='research'}={}) {
  need(['SERVER',FIXTURE_ORIGIN].includes(source),'SOURCE_INVALID');
  const epoch=createEpoch(),packs=new Map(),requests=[];let origin=source,session=null,bootstrapData=null,activeJob=null;
  // FORBIDDEN_DATA_SCOPE on a call that carries this page's session means the server forgot the session (it restarted while
  // the page stayed open; sessions live in server memory). Not a GT-isolation refusal: renew once and resend (2026-11-17).
  async function raw(path,payload) {
    try{return await rawOnce(path,payload);}
    catch(error){
      if(error.message!=='FORBIDDEN_DATA_SCOPE'||source===FIXTURE_ORIGIN||!payload||payload.session_ref==null||payload.session_ref!==session||activeJob!=null)throw error;   // a live job is bound to the old session: do not swap it underneath (#578 P3-3)
      const renewed=await createSession();if(!renewed.ok)throw error;
      return rawOnce(path,{...payload,session_ref:session});
    }
  }
  async function rawOnce(path,payload) {
    const options=payload===undefined?{method:'GET',credentials:'same-origin',cache:'no-store'}:{method:'POST',credentials:'same-origin',cache:'no-store',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)};
    const response=await fetchImpl(path,options);const text=await response.text();
    if(!response.ok){let body;try{body=parseRaw(text);}catch{throw new Error('HTTP_'+response.status);}
      const error = new Error(body.error_code??errorFromBody(body,response.status).error?.code??'HTTP_'+response.status);
      error.timeScope = body.time_scope;
      throw error;}
    return text;
  }
  async function pack(name) {
    if(packs.has(name))return packs.get(name);
    need(Object.values(files).flat().includes(name),'FIXTURE_NOT_ALLOWLISTED');
    const doc=parseRaw(await raw(fixtureBase+name+'.json'));
    need(doc.schema_version==='q-demo.ui-fixture.v1'&&doc.data_origin===FIXTURE_ORIGIN&&doc.fixture_id.startsWith('FICT_')&&Array.isArray(doc.cases),'FIXTURE_ORIGIN');
    packs.set(name,freezeDeep(doc));return doc;
  }
  async function bootstrap() {
    try {
      let text;
      if(source===FIXTURE_ORIGIN){const wrapper=parseRaw(await raw(fixtureBase+'q-bootstrap.json'));need(wrapper.data_origin===FIXTURE_ORIGIN,'FIXTURE_ORIGIN');text=wrapper.bootstrap_json;}
      else text=await raw('/api/q_bootstrap');
      const result=await validateQBootstrap(text);if(!result.ok)return result;
      need(source===FIXTURE_ORIGIN?result.data.data_origin===FIXTURE_ORIGIN:result.data.data_origin!==FIXTURE_ORIGIN,'DATA_ORIGIN_MISMATCH');
      bootstrapData=result.data;origin=result.data.data_origin;return result;
    }catch(error){return apiError(error.message);}
  }
  async function createSession() {
    if(source===FIXTURE_ORIGIN){session='FICT_UI_SESSION';return {ok:true,data:{session_ref:session,role}};}
    try{const body=parseRaw(await raw('/api/session',{role}));need(typeof body.session_ref==='string','SESSION_INVALID');session=body.session_ref;return {ok:true,data:freezeDeep(body)};}
    catch(error){return apiError(error.message);}
  }
  async function initialRequest(kind,name=files[kind]?.[0]) {
    need(source===FIXTURE_ORIGIN,'FIXTURE_ONLY');const doc=await pack(name);const q=parseRaw(doc.cases[0].request_json);q.session_ref=session;return q;
  }
  async function bindResponse(kind,request,response,selected) {
    const scope=kind==='q3'?request.context:request;
    const run=bootstrapData?.runs.find(x=>x.scene_id===scope.scene_id&&x.run_id===scope.run_ids[0]);
    need(run,'REQUEST_RUN_NOT_BOOTSTRAPPED');const r=response.resolved_scope;
    need(r.scene_revision===run.scene_revision,'RESPONSE_BINDING');
    for(const [actual,expected] of [[r.parameter_set_sha256,run.parameter_set_sha256],[r.clock_mapping_sha256,run.clock_mapping?.content_sha256??null]])if(actual!==null)need(actual===expected,'RESPONSE_BINDING');
    if(['READY','NO_MATCH','PARTIAL','COMPLETE','NO_SEED','ENDED_BY_LIMIT'].includes(response.status))need(r.parameter_set_sha256===run.parameter_set_sha256&&r.clock_mapping_sha256===(run.clock_mapping?.content_sha256??null),'RESPONSE_BINDING');
    if(kind!=='q3')need(r.detection_index_sha256===run.detection_index_sha256,'RESPONSE_BINDING');
    if(kind==='q1'){
      const normalized=JSON.parse(JSON.stringify(request));delete normalized.origin;delete normalized.cursor;
      const label=normalized.condition.class_label;
      normalized.condition.class_label=Object.entries(run.supported_classes.aliases).find(([key])=>key.toLowerCase()===label.toLowerCase())?.[1]??label;
      const digest=await contentHash({request:normalized,bindings:{index:run.detection_index_sha256,aliases:run.supported_classes.content_sha256,parameters:run.parameter_set_sha256,clock:run.clock_mapping?.content_sha256??null}});
      need(response.query_sha256===digest&&response.query_id==='q1-'+digest.slice(0,16),'QUERY_BINDING');
    }
    if(kind==='q2'){
      need(r.tracking_scope_sha256===(run.tracking_scope_sha256??null),'RESPONSE_BINDING');
      const digest=await contentHash({request:JSON.parse(JSON.stringify(request)),index:run.detection_index_sha256,region:run.region_graph_sha256,camera:run.camera_graph_sha256,
        tracking_scope:run.tracking_scope_sha256??null,clock:run.clock_mapping?.content_sha256??null,parameters:run.parameter_set_sha256,media:run.media_scope_sha256,selected_seed:selected});
      need(response.session_id==='sess-'+digest.slice(0,16),'SESSION_BINDING');
      if(request.switch_mode==='RULE_ONLY')need(!response.agent_attempted&&!response.agent_used&&!response.fallback_used,'RULE_ONLY_FLAGS');
    }
  }
  async function query(kind,request,{selected_observation_id=null}={}) {
    const token=epoch.begin('query');requests.push(freezeDeep(structuredClone(request)));
    try {
      checkRequest(kind,request);let text;
      if(source===FIXTURE_ORIGIN){
        for(const name of files[kind]){const doc=await pack(name);const entry=doc.cases.find(x=>matches(parseRaw(x.request_json),request)&&(kind!=='q2'||(x.selected_observation_id??null)===selected_observation_id));if(entry){text=entry.response_json;break;}}
        need(text,'FIXTURE_REQUEST_NOT_RECORDED');
      }else{
        need(origin==='LIVE','RECORDED_READ_ONLY');
        if(kind==='q2'){
          let job=await startSession(request,selected_observation_id);need(job.ok,job.error?.code??'JOB_FAILED');
          const id=job.data.session_id;activeJob=id;
          try{
            while(job.data.status==='RUNNING'&&epoch.isCurrent('query',token)){
              await new Promise(resolve=>setTimeout(resolve,150));
              job=await pollSession(id);need(job.ok,job.error?.code??'JOB_FAILED');
            }
            if(!epoch.isCurrent('query',token))return apiError('STALE_RESPONSE');
            need(job.data.status==='COMPLETE',job.data.error_code??'JOB_FAILED');text=JSON.stringify(job.data.response);
          }finally{if(activeJob===id)activeJob=null;}
        }else text=await raw(paths[kind],request);
      }
      if(!epoch.isCurrent('query',token))return apiError('STALE_RESPONSE');
      const scope=kind==='q3'?request.context:request;
      const result=await validateQResponse(kind,text,{scene_id:scope.scene_id,run_id:scope.run_ids[0]});
      if(result.ok&&source!==FIXTURE_ORIGIN)await bindResponse(kind,request,result.data,selected_observation_id);
      return epoch.isCurrent('query',token)?result:apiError('STALE_RESPONSE');
    }catch(error){return apiError(error.message);}
  }
  async function coreQuery(kind,request) {
    const token=epoch.begin('query');requests.push(freezeDeep(structuredClone(request)));
    try {
      const expected=kind==='search'?'q-core.search':'q-core.track';
      need(source==='SERVER'&&origin==='LIVE','CORE_LIVE_ONLY');
      need(session&&request?.schema_version===expected+'-request.v1'&&request.session_ref===session,'CORE_REQUEST');
      need(Object.keys(request).every(k=>['schema_version','session_ref','scene_id','run_id','time','region_ids','feature','playback_now_us',...(kind==='track'?['switch_mode','manual_seed']:[])].includes(k)),'CORE_REQUEST_FIELDS');   // F3 #657: track only
      if(kind==='track'&&'switch_mode' in request)need(['RULE_ONLY','AGENT_SEQUENTIAL'].includes(request.switch_mode),'CORE_REQUEST_FIELDS');
      if(kind==='track'&&'manual_seed' in request){
        const seed=request.manual_seed;
        const byTrack=typeof seed?.track_ref==='string'&&seed.track_ref.length>0&&Number.isSafeInteger(seed.at_us)&&seed.at_us>=0&&Object.keys(seed).length===2;
        const byObservation=typeof seed?.observation_id==='string'&&seed.observation_id.length>0&&Object.keys(seed).length===1;
        need(byTrack||byObservation,'CORE_REQUEST_FIELDS');
      }
      noPrivate(request);
      const run=bootstrapData?.runs.find(r=>r.scene_id===request.scene_id&&r.run_id===request.run_id);
      need(run&&run.clock_mapping?.content_sha256&&Array.isArray(request.region_ids)&&request.region_ids.every(x=>typeof x==='string'),'CORE_REQUEST_SCOPE');
      need(request.feature===null||typeof request.feature?.class_label==='string','CORE_REQUEST_FEATURE');
      if(kind==='search')need(request.time?.kind==='WALL'&&Array.isArray(request.time.wall_range)&&request.time.timezone===run.clock_mapping.timezone,'CORE_REQUEST_TIME');
      else need(request.time?.kind==='WALL'||(request.time===null&&Number.isSafeInteger(request.playback_now_us)&&request.playback_now_us>=0),'CORE_REQUEST_TIME');
      const data=parseRaw(await raw(corePaths[kind],request));
      if(!epoch.isCurrent('query',token))return apiError('STALE_RESPONSE');
      need(data.schema_version===expected+'-response.v1'&&data.identity_verdict==='UNCONFIRMED'&&data.provenance?.['g'+'t_read']===false,'CORE_RESPONSE');
      if(kind==='search'){
        need(data.resolved_scope?.scene_id===run.scene_id&&data.resolved_scope?.run_id===run.run_id,'CORE_RESPONSE_SCOPE');
        for(const field of ['region_graph_sha256','camera_graph_sha256'])need(data.resolved_scope[field]===run[field],'CORE_RESPONSE_PINS');
        if(request.feature!==null)need(data.resolved_scope.detection_index_sha256===run.detection_index_sha256,'CORE_RESPONSE_PINS');
      }
      need(data.resolved_time?.clock_mapping_sha256===run.clock_mapping.content_sha256,'CORE_RESPONSE_CLOCK');
      if(kind==='search'){
        const normalized=data.normalized_request;
        need(normalized?.scene_id===request.scene_id&&normalized?.run_id===request.run_id&&JSON.stringify(stable(normalized.time))===JSON.stringify(stable(request.time))&&JSON.stringify(normalized.region_ids)===JSON.stringify(request.region_ids),'CORE_RESPONSE_REQUEST');
        need(Array.isArray(data.hits)&&data.hits.every(h=>run.camera_ids.includes(h.camera_id)),'CORE_RESPONSE_CAMERAS');
      }else{
        need(Number.isSafeInteger(data.as_of_us)&&Array.isArray(data.sightings)&&data.sightings.every(s=>run.camera_ids.includes(s.camera_id)&&s.range_us?.[1]<=data.as_of_us),'CORE_RESPONSE_TIME');
        if(request.time===null)need(data.as_of_us===request.playback_now_us,'CORE_RESPONSE_TIME');
        if(request.manual_seed?.observation_id)need(data.manual_seed?.applied===true&&data.manual_seed.observation_id===request.manual_seed.observation_id,'MANUAL_SEED_UNKNOWN');
      }
      need(data.output_sha256===await contentHash(data,{excludeRoot:['output_sha256','stats']}),'CORE_RESPONSE_HASH');
      noPrivate(data);return {ok:true,data:freezeDeep(data)};
    }catch(error){return apiError(error.message);}
  }
  const coreSearch=request=>coreQuery('search',request);
  const coreTrack=request=>coreQuery('track',request);
  async function fixtureArtifact(response,kind,ref) {
    const responseFiles=files[responseKind(response)];need(responseFiles,'ARTIFACT_RESPONSE_KIND');
    for(const name of responseFiles){const doc=await pack(name);for(const c of doc.cases){const r=parseRaw(c.response_json);if((r.session_id??r.output_sha256)!==(response.session_id??response.output_sha256))continue;
      const a=c.artifacts??{};if(kind==='decisions'||kind==='links')return {jsonl:a[kind]??''};
      const rows=a[kind]??{};if(Object.hasOwn(rows,ref))return parseRaw(rows[ref]);}}
    throw new Error('ARTIFACT_NOT_ISSUED');
  }
  async function artifact(response,kind,ref) {
    try {
      need(isValidated(response),'UNVALIDATED_RESPONSE');
      let data=source===FIXTURE_ORIGIN?await fixtureArtifact(response,kind,ref):parseRaw(await raw('/api/q2_artifact',{session_ref:session,response_ref:response.session_id??response.output_sha256,kind,ref}));
      if(kind==='decisions'||kind==='links'){
        need(ref===response[kind+'_ref']&&typeof data.jsonl==='string'&&await sha256Hex(data.jsonl)===response[kind+'_sha256'],'JOURNAL_PIN');
        if(kind==='decisions'){
          data=data.jsonl.split('\n').filter(Boolean).map(parseRaw);
          for(const [i,row] of data.entries())await checkDecision(row,response.session_id,i,data.slice(0,i));
        }else data=data.jsonl.split('\n').filter(Boolean).map(parseRaw);
      }else if(kind==='snapshot')need(await contentHash(data,{excludeRoot:['candidate_snapshot_sha256','stats'],stripCandidateRefs:true})===ref&&data.candidate_snapshot_sha256===ref,'SNAPSHOT_PIN');
      else if(kind==='evidence')need(await contentHash(data,{excludeRoot:['evidence_sha256','stats']})===ref&&data.evidence_sha256===ref,'EVIDENCE_PIN');
      else if(kind==='observation')need(data.observation_id===ref&&Array.isArray(data.bbox_xyxy_px)&&data.bbox_xyxy_px.length===4&&data.bbox_xyxy_px.every(Number.isFinite),'OBSERVATION_PIN');
      else throw new Error('ARTIFACT_KIND');
      noPrivate(data);return {ok:true,data:freezeDeep(data)};
    }catch(error){return apiError(error.message);}
  }
  async function seedCandidates(request) {
    const token=epoch.begin('query');
    try {
      checkRequest('q2',request);let data;
      if(source===FIXTURE_ORIGIN){
        for(const name of files.q2){const doc=await pack(name);const entry=doc.cases.find(x=>matches(parseRaw(x.request_json),request));if(entry?.seed_candidates_json){data=parseRaw(entry.seed_candidates_json);break;}}
        need(data,'FIXTURE_REQUEST_NOT_RECORDED');
      }else data=parseRaw(await raw('/api/q2_seed_candidates',request));
      if(!epoch.isCurrent('query',token))return apiError('STALE_RESPONSE');
      need(data.schema_version==='q-demo.seed-candidates.v1'&&['CHOICE_REQUIRED','AVAILABLE','UNAVAILABLE'].includes(data.status)&&data.gt_read===false&&data.identity_verdict==='UNCONFIRMED'&&Array.isArray(data.candidates),'SEED_CANDIDATES');
      if(source!==FIXTURE_ORIGIN)need(data.request_sha256===await contentHash(request),'SEED_REQUEST_BINDING');
      need(new Set(data.candidates.map(c=>c.observation_id)).size===data.candidates.length&&data.candidates.every(c=>typeof c.observation_id==='string'&&typeof c.camera_id==='string'&&Number.isSafeInteger(c.timestamp_us)&&c.timestamp_us>=0&&Number.isFinite(c.score)&&c.score>=0&&c.score<=1),'SEED_CANDIDATES');
      noPrivate(data);return epoch.isCurrent('query',token)?{ok:true,data:freezeDeep(data)}:apiError('STALE_RESPONSE');
    }catch(error){return apiError(error.message);}
  }
  async function startSession(request,selected_observation_id=null) {
    try {checkRequest('q2',request);need(source!==FIXTURE_ORIGIN&&origin==='LIVE','LIVE_JOB_ONLY');
      const data=parseRaw(await raw('/api/q2_start_session',{request,selected_observation_id}));
      need(data.schema_version==='q-demo.session-job.v1'&&['RUNNING','COMPLETE','FAILED','STOPPED'].includes(data.status)&&typeof data.session_id==='string','JOB_SCHEMA');
      return {ok:true,data:freezeDeep(data)};
    }catch(error){return apiError(error.message);}
  }
  async function pollSession(response_ref) {
    try {need(source!==FIXTURE_ORIGIN&&origin==='LIVE','LIVE_JOB_ONLY');const data=parseRaw(await raw('/api/q2_poll_session',{session_ref:session,response_ref}));
      need(data.schema_version==='q-demo.session-job.v1'&&data.session_id===response_ref&&['RUNNING','COMPLETE','FAILED','STOPPED'].includes(data.status),'JOB_SCHEMA');
      if(data.status==='COMPLETE'){const checked=await validateQResponse('q2',data.response);if(!checked.ok)return checked;return {ok:true,data:freezeDeep({...data,response:checked.data})};}
      return {ok:true,data:freezeDeep(data)};
    }catch(error){return apiError(error.message);}
  }
  async function stopSession(response_ref=activeJob) {
    try{need(source!==FIXTURE_ORIGIN&&origin==='LIVE'&&typeof response_ref==='string','NO_ACTIVE_JOB');
      const data=parseRaw(await raw('/api/q2_stop_session',{session_ref:session,response_ref}));
      need(data.schema_version==='q-demo.stop-receipt.v1'&&data.session_id===response_ref&&data.reason==='USER_STOPPED'&&data.provider_cancelled===null,'STOP_RECEIPT');
      need(await sha256Hex(data.decisions_jsonl)===data.decisions_sha256&&await sha256Hex(data.links_jsonl)===data.links_sha256,'STOP_JOURNAL_PIN');
      epoch.begin('query');if(activeJob===response_ref)activeJob=null;return {ok:true,data:freezeDeep(data)};
    }catch(error){return apiError(error.message);}
  }
  async function manualSeed(response_ref,observation_id,{restartAgent=false}={}) {
    try {need(source!==FIXTURE_ORIGIN&&origin==='LIVE','LIVE_JOB_ONLY');const data=parseRaw(await raw('/api/q_manual_seed',{session_ref:session,response_ref,observation_id,restart_agent:restartAgent}));
      need(data.schema_version==='q-demo.manual-selection.v1'&&data.status==='QUEUED'&&data.gt_read===false,'MANUAL_SELECTION');return {ok:true,data:freezeDeep(data)};
    }catch(error){return apiError(error.message);}
  }
  async function replay(recording_id) {
    try{need(source!==FIXTURE_ORIGIN&&['LIVE','RECORDED'].includes(origin)&&bootstrapData?.recordings.some(x=>x.recording_id===recording_id),'RECORDED_ONLY');const text=await raw('/api/q_recorded_response',{session_ref:session,recording_id});const value=parseRaw(text);const kind=responseKind(value);const checked=await validateQResponse(kind,text);if(!checked.ok)return checked;const scope=checked.data.resolved_scope,run=bootstrapData?.runs.find(r=>r.scene_id===scope.scene_id&&scope.run_ids?.includes(r.run_id));if(run){need(scope.scene_revision===run.scene_revision,'REPLAY_SOURCE_BINDING');for(const [field,pin] of Object.entries({detection_index_sha256:run.detection_index_sha256,parameter_set_sha256:run.parameter_set_sha256,clock_mapping_sha256:run.clock_mapping?.content_sha256??null,region_graph_sha256:run.region_graph_sha256,camera_graph_sha256:run.camera_graph_sha256}))if(scope[field]!=null)need(scope[field]===pin,'REPLAY_SOURCE_BINDING');}return {...checked,sourceBinding:sourceBindingOf(scope)};}
    catch(error){return apiError(error.message);}
  }
  async function frames(run,timestamp_us,camera_ids) {
    try {
      if(source===FIXTURE_ORIGIN)return {ok:true,data:freezeDeep({data_origin:FIXTURE_ORIGIN,tiles:camera_ids.map(camera_id=>({camera_id,status:'MISSING',reason:'FIXTURE_HAS_NO_RGB',media_url:null}))})};
      const data=parseRaw(await raw('/api/q_frames',{session_ref:session,scene_id:run.scene_id,run_id:run.run_id,timestamp_us,camera_ids}));
      need(data.schema_version==='controlled-scene.synced-frames.v1'&&data.provenance?.['g'+'t_read']===false&&data.identity_verdict==='UNCONFIRMED'&&data.resolved_scope?.scene_id===run.scene_id&&data.resolved_scope?.run_id===run.run_id,'RGB_SCOPE');
      for(const tile of data.tiles){need(camera_ids.includes(tile.camera_id),'RGB_CAMERA');if(tile.media_url)need(/^\/api\/controlled_scene_media\?token=[A-Za-z0-9_-]{43}$/.test(tile.media_url),'MEDIA_URL');}
      return {ok:true,data:freezeDeep(data)};
    }catch(error){return apiError(error.message);}
  }
  // #771: source boxes of the detections a core tracking response named in its sightings (read-only; server refuses any other id).
  async function trackBoxes(run,observation_ids) {
    try {
      if(source===FIXTURE_ORIGIN)return {ok:true,data:freezeDeep({observations:{}})};
      const data=parseRaw(await raw('/api/q_track_boxes',{session_ref:session,scene_id:run.scene_id,run_id:run.run_id,observation_ids}));
      need(data.schema_version==='q-demo.track-boxes.v1'&&data.provenance?.['g'+'t_read']===false&&data.identity_verdict==='UNCONFIRMED'&&data.resolved_scope?.scene_id===run.scene_id&&data.resolved_scope?.run_id===run.run_id,'BOX_SCOPE');
      for(const [id,b] of Object.entries(data.observations)){need(b.observation_id===id&&Array.isArray(b.bbox_xyxy_px)&&b.bbox_xyxy_px.length===4&&b.bbox_xyxy_px.every(Number.isFinite)&&Number.isSafeInteger(b.timestamp_us),'OBSERVATION_PIN');}
      noPrivate(data);return {ok:true,data:freezeDeep(data)};
    }catch(error){return apiError(error.message);}
  }
  async function mediaGrant(media_token) {
    try{need(source!==FIXTURE_ORIGIN,'FIXTURE_HAS_NO_RGB');const data=parseRaw(await raw('/api/q_media_grant',{session_ref:session,media_token}));const tile=data.tiles?.[0];need(tile?.status==='READY'&&/^\/api\/controlled_scene_media\?token=[A-Za-z0-9_-]{43}$/.test(tile.media_url),'MEDIA_URL');return {ok:true,data:freezeDeep(data)};}
    catch(error){return apiError(error.message);}
  }
  // N1 Spotlight (docs/contracts/NL_QUERY_PARSE_V1.md): the server returns the fixed parse shape; this never executes a query.
  async function nlParse(run,text,mode='RULES',{acceptPartial=false}={}) {
    try {
      need(run&&typeof text==='string'&&['API','LOCAL','RULES'].includes(mode),'NL_PARSE_REQUEST');
      const data=parseRaw(await raw('/api/nl_query_parse',{session_ref:session,context:{scene_id:run.scene_id,run_ids:[run.run_id]},text,mode,...(acceptPartial?{accept_partial:true}:{})}));
      need(data.schema_version==='q-demo.nl-query-parse.v1'&&Array.isArray(data.location)&&Array.isArray(data.target)&&Array.isArray(data.unrecognized)&&['API','LOCAL','RULES'].includes(data.parser),'NL_PARSE_SCHEMA');
      return {ok:true,data:freezeDeep(data)};
    }catch(error){return apiError(error.message, undefined, {timeScope:error.timeScope});}
  }
  return Object.freeze({bootstrap,createSession,nlParse,query,coreSearch,coreTrack,artifact,replay,frames,trackBoxes,mediaGrant,initialRequest,seedCandidates,startSession,pollSession,stopSession,manualSeed,activeJob:()=>activeJob,
    getSession:()=>session,getBootstrap:()=>bootstrapData,getOrigin:()=>origin,getRequests:()=>Object.freeze([...requests]),invalidate:()=>epoch.begin('query')});
}
