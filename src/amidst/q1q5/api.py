"""Q-line route adapter for the existing same-origin workbench, never a server.

The server owns registry pins, session authorization and run bindings. Query
payloads cannot select files or inference inputs. Recorded playback preserves
original domain response bytes/hashes and uses separate, authorized RGB grants.
"""
import hashlib
import json
import os
import re
import secrets
import stat
import threading
from collections import Counter, OrderedDict
from copy import deepcopy
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from functools import partial
from pathlib import Path

from amidst.q1q5.clock_mapping import ClockMappingError
from amidst.q1q5.query_alias import region_catalog
from amidst.q1q5.store import _json, _safe_content, canonical_hash

POST_ROUTES=frozenset({'q1_camera_search','q3_parse','nl_query_parse','q2_session','q2_start_session','q2_poll_session','q2_stop_session','q2_seed_candidates','q2_select_seed','q2_artifact','q_media_grant','q_frames','q_record_response','q_recorded_response','q_manual_seed','q_core_search','q_core_track','q_camera_map','q_candidate_view','q_external_prediction','q_physical_prediction'})
# Recognized error-only paths, not implemented capabilities. Keep them outside
# POST_ROUTES so the UI-support conformance helpers still report missing wiring.
UNAVAILABLE_POST_ROUTES=frozenset()
GET_ROUTES=frozenset({'q_bootstrap'})
ROUTES=POST_ROUTES|UNAVAILABLE_POST_ROUTES|GET_ROUTES
Q_STATIC_FILES=frozenset({
    'query-alias-model.mjs','q-playback.mjs','q-api.mjs','q-validate.mjs','q-time.mjs','q-tokens.mjs','q1-wall-model.mjs','q1-wall-view.mjs',
    'q3-bar-model.mjs','q3-bar-view.mjs','provenance-bar.mjs','q2-session-model.mjs','q2-view.mjs',
    'q2-timeline-model.mjs','q2-timeline-view.mjs','q4-evidence-view.mjs','q5-log-model.mjs','q5-log-view.mjs',
    'review/review-model.mjs','review/review-view.mjs','review/fixtures/expectations.synthetic.json',
    *('fixtures/'+name+'.json' for name in ['q-bootstrap','q1-ready','q1-partial','q1-no-match','q1-out-of-range',
        'q3-parsed','q3-clarification','q3-unsupported','q3-failed','q2-rule','q2-agent','q2-no-support'])})
Q_STATIC_PATHS=frozenset('/workbench-v2/'+name for name in Q_STATIC_FILES)


def static_response(repo,path):
    from amidst.workbench.product_bridge import BinaryResponse
    check(path in Q_STATIC_PATHS,'FORBIDDEN_DATA_SCOPE',403)
    source=Path(repo).resolve()/'frontend/workbench-v2'/path.removeprefix('/workbench-v2/')
    try:raw=regular(source,16777216)
    except (FileNotFoundError,OSError):return BinaryResponse(404,'application/json',(),raw_json({'error_code':'Q_ASSET_NOT_MATERIALIZED'}))
    return BinaryResponse(200,'text/javascript' if path.endswith('.mjs') else 'application/json',(),raw)



class APIError(ValueError):
    def __init__(self, code, status=422, *, time_scope=None):
        self.code, self.status, self.time_scope = code, status, time_scope
        super().__init__(code)

    def body(self):
        body = {'error_code': self.code}
        if self.time_scope is not None:
            body['time_scope'] = self.time_scope
        return body


def check(ok,code='FORBIDDEN_INFERENCE_INPUT',status=422):
    if not ok:raise APIError(code,status)


def _safe_request(value):
    """Reject private inference keys before an asynchronous job can start."""
    try:_safe_content(value)
    except Exception:raise APIError('FORBIDDEN_INFERENCE_INPUT',422) from None
    def visit(item):
        if isinstance(item, dict):
            check(not any(key.lower() in {'gt', 'ground_truth', 'actor', 'actor_id', 'material_id', 'script',
                                             'event_script', 'trajectory', 'renderer_trajectory', 'visibility',
                                             'depth', 'mask', 'private_evaluation', 'production_manifest'}
                          or key.lower().startswith('gt_') for key in item))
            for child in item.values():visit(child)
        elif isinstance(item, list):
            for child in item:visit(child)
    visit(value)


def raw_json(value):return json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=True,allow_nan=False).encode()
def sha(raw):return hashlib.sha256(raw).hexdigest()


RECORDING_TITLE_MAX_CHARS = 80


def _validate_title(title, *, optional=False):
    if optional and title is None:return
    check(isinstance(title,str) and 1<=len(title)<=RECORDING_TITLE_MAX_CHARS
          and bool(title.strip()) and title.isprintable(),'DataIntegrityError',409)


def regular(path,maximum):
    path=Path(path)
    check(path.is_absolute() and path.resolve()==path,'DataIntegrityError',409)
    check(not path.is_symlink() and not any(p.is_symlink() for p in path.parents),'DataIntegrityError',409)
    flags=os.O_RDONLY|getattr(os,'O_NOFOLLOW',0)|getattr(os,'O_BINARY',0)
    try:pre=os.lstat(path)
    except OSError:check(False,'DataIntegrityError',409)
    check(stat.S_ISREG(pre.st_mode) and not stat.S_ISLNK(pre.st_mode),'DataIntegrityError',409)
    try:fd=os.open(path,flags)
    except OSError:check(False,'DataIntegrityError',409)
    try:
        info=os.fstat(fd);check(stat.S_ISREG(info.st_mode) and info.st_size<=maximum,'DataIntegrityError',409)
        try:post=os.lstat(path)
        except OSError:check(False,'DataIntegrityError',409)
        check(stat.S_ISREG(post.st_mode) and not stat.S_ISLNK(post.st_mode) and os.path.samestat(info,pre) and os.path.samestat(info,post),'DataIntegrityError',409)
        data=b''
        while len(data)<=maximum:
            chunk=os.read(fd,min(65536,maximum+1-len(data)))
            if not chunk:break
            data+=chunk
        try:post_read=os.lstat(path)
        except OSError:check(False,'DataIntegrityError',409)
        check(os.path.samestat(info,post_read),'DataIntegrityError',409)
        check(len(data)==info.st_size and len(data)<=maximum,'DataIntegrityError',409);return data
    finally:os.close(fd)


@dataclass(frozen=True)
class QRun:
    bindings: object
    aliases: dict
    aliases_sha256: str
    catalog: dict
    parse_settings: object
    q3_options: dict
    agent_factory: object | None
    source_kind: str
    title: str | None = None
    scene_annotations: tuple = ()
    annotation_set_sha256: str | None = None


class RecordingStore:
    """Explicit private root, append-only files, trusted load pins, no discovery."""
    def __init__(self,root,*,repo_root,max_bytes):
        self.root=Path(root);self.repo=Path(repo_root).resolve();self.max_bytes=max_bytes
        check(self.root.is_absolute() and self.root.resolve()==self.root and self.root.is_dir()
            and not self.root.is_relative_to(self.repo),'DataIntegrityError',409)
        check(type(max_bytes) is int and max_bytes>0,'DataIntegrityError',409)
    def save(self,bundle):
        import shutil
        check(shutil.disk_usage(self.root).free>=8*1024**3,'DISK_SPACE_BELOW_8_GIB',503)
        data=deepcopy(bundle);data['schema_version']='q-demo.api-recording.v1';data['data_origin']='RECORDED'
        data['recorded_at']=datetime.now(UTC).isoformat();data.pop('content_sha256',None);data['content_sha256']=canonical_hash(data)
        raw=raw_json(data);check(len(raw)<=self.max_bytes,'RECORDING_SIZE_LIMIT',409)
        name=secrets.token_hex(16)+'.json';target=self.root/name
        check(not target.exists() and not target.is_symlink() and not self.root.is_symlink(),'DataIntegrityError',409)
        fd=os.open(target,os.O_WRONLY|os.O_CREAT|os.O_EXCL|getattr(os,'O_NOFOLLOW',0),0o600)
        try:
            info=os.fstat(fd)
            try:post=os.lstat(target)
            except OSError:check(False,'DataIntegrityError',409)
            check(stat.S_ISREG(info.st_mode) and not stat.S_ISLNK(post.st_mode) and os.path.samestat(info,post),'DataIntegrityError',409)
            with os.fdopen(fd,'wb') as handle:handle.write(raw);handle.flush();os.fsync(handle.fileno())
        except Exception:
            # Retain incomplete artifact for audit; never remove an existing file.
            raise
        return {'recording_id':name[:-5],'file':name,'file_sha256':sha(raw)},data
    def load(self,pin):
        check(isinstance(pin,dict) and set(pin) in ({'recording_id','file','file_sha256'},{'recording_id','file','file_sha256','title'})
            and re.fullmatch(r'[0-9a-f]{32}',pin['recording_id']) and pin['file']==pin['recording_id']+'.json','DataIntegrityError',409)
        if 'title' in pin:_validate_title(pin['title'])
        raw=regular(self.root/pin['file'],self.max_bytes);check(sha(raw)==pin['file_sha256'],'DataIntegrityError',409)
        data=_json(raw);check(data.get('schema_version')=='q-demo.api-recording.v1' and data.get('data_origin')=='RECORDED'
            and data.get('content_sha256')==canonical_hash(data,exclude=('content_sha256',)),'DataIntegrityError',409)
        return data


def _is_multi_run_clarification(bundle):
    response=bundle['response'];scope=response.get('resolved_scope') or {}
    context=bundle.get('request',{}).get('context',{})
    return (response.get('schema_version') in {'q-demo.q3-parse-response.v1','q-demo.q3-parse-response.v2'}
            and response.get('status')=='NEEDS_CLARIFICATION' and response.get('reason')=='MULTI_RUN_SCOPE_UNRESOLVED'
            and response.get('structured_query') is None and scope.get('run_ids') is None
            and context.get('scene_id')==bundle['scene_id'] and isinstance(context.get('run_ids'),list)
            and len(context['run_ids'])>1 and bundle['run_id'] in context['run_ids'])


class QAPI:
    def __init__(self,runs=(),*,max_responses,max_media_refs,recording_store=None,recordings=(),rgb_api=None,
                 camera_maps=(),camera_display_positions=None,openai_prediction_adapter=None,nl_clients=None,nl_timeout_ms=2500,
                 track_estimator=None):
        check(type(max_responses) is int and max_responses>0 and type(max_media_refs) is int and max_media_refs>0,'DataIntegrityError',409)
        self.runs={};self.rgb_api=rgb_api;self.max_responses=max_responses;self.max_media_refs=max_media_refs
        self.camera_maps={};self.camera_display_positions=deepcopy(camera_display_positions or {})
        self.openai_prediction_adapter=openai_prediction_adapter;self.nl_clients=nl_clients;self.nl_timeout_ms=nl_timeout_ms
        self.track_estimator = track_estimator
        self.recording_store=recording_store;self.recordings={};self.responses={};self.media_refs={};self._frame_refs={};self._active={};self._jobs={};self._recorded_responses={};self._expired=OrderedDict();self._lock=threading.RLock()
        for run in runs:
            _validate_title(run.title,optional=True)
            m=run.bindings.index.manifest;key=(m['scene_id'],m['run_id']);check(key not in self.runs,'DataIntegrityError',409)
            check(canonical_hash(run.aliases,exclude=('content_sha256','stats'))==run.aliases_sha256
                and run.aliases['content_sha256']==run.aliases_sha256,'DataIntegrityError',409)
            check(run.parse_settings.parameter_set_sha256==run.bindings.parameter_sha256
                and run.parse_settings.parameter_set_id==run.bindings.parameter_set['parameter_set_id']
                and {x['camera_id'] for x in m['sampling']['per_camera']}<=set(run.catalog['camera_ids']),'DataIntegrityError',409)
            check(run.catalog['scene_id']==m['scene_id'] and run.catalog['run_id']==m['run_id'],'DataIntegrityError',409)
            b=run.bindings
            owned=replace(b,index=deepcopy(b.index),graphs=deepcopy(b.graphs),parameter_set=deepcopy(b.parameter_set),media_ranges_by_camera=deepcopy(b.media_ranges_by_camera))
            self.runs[key]=replace(run,bindings=owned,aliases=deepcopy(run.aliases),catalog=deepcopy(run.catalog),q3_options=dict(run.q3_options),scene_annotations=deepcopy(run.scene_annotations))
        for pin in recordings:
            check(recording_store is not None,'DataIntegrityError',409);data=recording_store.load(pin)
            self._verify_bundle(data);self.recordings[pin['recording_id']]=(deepcopy(pin),data)
        for doc in camera_maps:
            self._register_camera_map(doc)

    @staticmethod
    def _detected_class_counts(run):
        # Derived display statistics only: read indexed detections, never scene truth.
        supported=set(run.aliases['class_labels']); counts=Counter(); cameras={}
        allowed_cameras={row['camera_id'] for row in run.bindings.index.manifest['sampling']['per_camera']}
        for record in run.bindings.index.records:
            for detection in record['detections'] or ():
                label=detection['class_label']
                check(isinstance(label,str) and label in supported,'DataIntegrityError',409)
                camera_id=record['camera_id']
                check(isinstance(camera_id,str) and camera_id in allowed_cameras,'DataIntegrityError',409)
                counts[label]+=1
                cameras.setdefault(label,set()).add(camera_id)
        return [{'class_label':label,'detection_count':count,
                 'camera_count':len(cameras[label]),'camera_ids':sorted(cameras[label])}
                for label,count in sorted(counts.items(),key=lambda item:(-item[1],item[0]))]

    def bootstrap(self):
        from amidst.q1q5.scene_annotations import bootstrap_annotations
        from amidst.q1q5.openai_gateway import agent_status
        rows=[]
        for (scene,run_id),run in sorted(self.runs.items()):
            m=run.bindings.index.manifest
            agent_ok,agent_reason=agent_status(run)
            rows.append({'scene_id':scene,'scene_revision':m['scene_revision'],'run_id':run_id,'clock_id':m['clock_id'],'camera_ids':sorted(x['camera_id'] for x in m['sampling']['per_camera']),
                'title':run.title,'title_source':'RUN_REGISTRY' if run.title is not None else 'UNTITLED',
                'regions':[{'region_id':r['region_id'],'display_name':r.get('display_name',r['region_id']),'kind':r.get('kind')}
                           for r in (run.bindings.graphs.region.get('regions',[]) if run.bindings.graphs else [])],
                'detected_class_counts':self._detected_class_counts(run),
                'scene_annotations':bootstrap_annotations(run),
                'detection_index_sha256':run.bindings.index_sha256,'parameter_set_id':run.bindings.parameter_set['parameter_set_id'],
                'clock_mapping':dict(run.bindings.clock.document) if run.bindings.clock else None,'source_kind':run.source_kind,
                'region_catalog':region_catalog(run),
                'supported_classes_ref':'supported-classes:'+run.aliases_sha256,'supported_classes':deepcopy(run.aliases),
                'sampling':deepcopy(m['sampling']),'index_score_floor':m['detector']['index_score_floor'],
                'parameter_approval':deepcopy(run.bindings.parameter_set['approval']),
                'parameter_set_sha256':run.bindings.parameter_sha256,'region_graph_sha256':run.bindings.region_graph_sha256,
                'camera_graph_sha256':run.bindings.camera_graph_sha256,'media_scope_sha256':run.bindings.media_scope_sha256,
                'tracking_scope_sha256':run.bindings.graphs.tracking_scope_sha256 if run.bindings.graphs else None,
                'query_defaults':{name:getattr(run.parse_settings,name) for name in ['query_min_score','min_count_per_frame','min_verdict','page_size']},
                'agent_available':agent_ok,'q3_llm_available':run.q3_options.get('provider') is not None,
                **({'agent_unavailable_reason':agent_reason} if agent_reason else {})})
        recorded=[{'recording_id':key,'title':pin.get('title'),'title_source':'RECORDING_INDEX' if pin.get('title') is not None else 'UNTITLED',
            'recorded_at':data['recorded_at'],'source_kind':data['source_kind'],
            'scene_id':data['scene_id'],'run_id':data['run_id'],'response_kind':data['response']['schema_version'],'output_sha256':data['response']['output_sha256']}
            for key,(pin,data) in sorted(self.recordings.items())]
        maps={key:self._camera_map(*key) for key,run in self.runs.items() if run.bindings.graphs}
        maps.update(self.camera_maps)
        adapter=self.openai_prediction_adapter
        enabled=bool(adapter and adapter.enabled)
        return {'schema_version':'q-demo.api-bootstrap.v1','data_origin':'LIVE' if rows else 'RECORDED' if recorded else 'UNAVAILABLE',
            'status':'AVAILABLE' if rows or recorded else 'NOT_READY','reason':None if rows or recorded else 'Q_REGISTRY_NOT_CONFIGURED',
            'runs':rows,'recordings':recorded,'default_switch_mode':'RULE_ONLY','gt_read':False,'identity_verdict':'UNCONFIRMED',
            'camera_maps':[{'scene_id':scene,'run_id':run_id,'layout':doc['layout']} for (scene,run_id),doc in sorted(maps.items())],
            'external_prediction':{'enabled':enabled,'mode':adapter.mode if enabled else 'OFF'}}

    def _register_camera_map(self,doc):
        check(isinstance(doc,dict) and doc.get('schema_version')=='q-demo.camera-map.v1'
              and doc.get('content_sha256')==canonical_hash(doc,exclude=('content_sha256',))
              and doc.get('identity_verdict')=='UNCONFIRMED' and doc.get('physical_navigation')=='UNKNOWN'
              and doc.get('gt_read') is False,'DataIntegrityError',409)
        _safe_content(doc)
        key=(doc.get('scene_id'),doc.get('run_id'));graph=doc.get('graph',{})
        scopes=[data['response'].get('resolved_scope',{}) for _,data in self.recordings.values()
                if (data['scene_id'],data['run_id'])==key]
        if key in self.runs:
            b=self.runs[key].bindings
            scopes.append({'camera_graph_sha256':b.camera_graph_sha256,'region_graph_sha256':b.region_graph_sha256})
        check(any(all(graph.get(field)==scope.get(field) and graph.get(field) is not None
                      for field in ('camera_graph_sha256','region_graph_sha256')) for scope in scopes),'DataIntegrityError',409)
        check(key not in self.camera_maps or self.camera_maps[key]==doc,'DataIntegrityError',409)
        self.camera_maps[key]=deepcopy(doc)

    def _camera_map(self,scene,run_id):
        key=(scene,run_id)
        if key in self.camera_maps:return deepcopy(self.camera_maps[key])
        run=self.runs.get(key);check(run is not None,'Q_RUN_NOT_CONFIGURED',503)
        b=run.bindings;check(b.graphs is not None,'Q_RESOURCE_UNAVAILABLE',503)
        from amidst.q1q5.camera_map import CameraMapError, build_camera_map
        try:
            return build_camera_map(scene_id=scene,run_id=run_id,camera_graph=b.graphs.camera,region_graph=b.graphs.region,
                camera_graph_sha256=b.camera_graph_sha256,region_graph_sha256=b.region_graph_sha256,
                run_camera_ids=[row['camera_id'] for row in b.index.manifest['sampling']['per_camera']],
                tracking_scope=b.graphs.tracking_scope,tracking_scope_sha256=b.graphs.tracking_scope_sha256,
                display_positions=self.camera_display_positions.get(key))
        except CameraMapError as exc:raise APIError(exc.code,409) from None

    def _authorize(self,token,scene,authorize,*,audit=False):
        check(isinstance(token,str) and bool(token) and isinstance(scene,str) and bool(scene),'FORBIDDEN_DATA_SCOPE',403)
        try:authorize(token,scene,audit=audit)
        except Exception:raise APIError('FORBIDDEN_DATA_SCOPE',403) from None

    def _run(self,payload,authorize,*,allow_multi=False):
        scene=payload.get('scene_id');ids=payload.get('run_ids')
        self._authorize(payload.get('session_ref'),scene,authorize)
        check(isinstance(ids,list) and bool(ids) and (allow_multi or len(ids)==1) and all(isinstance(v,str) and v for v in ids) and len(set(ids))==len(ids),'FORBIDDEN_DATA_SCOPE',403)
        check(all((scene,v) in self.runs for v in ids),'Q_RUN_NOT_CONFIGURED',503)
        check((scene,ids[0]) in self.runs,'Q_RUN_NOT_CONFIGURED',503);return self.runs[(scene,ids[0])]

    def _summary(self,run,oid):
        for row in run.bindings.index.records:
            for o in row['detections'] or []:
                if o['observation_id']==oid:return {'observation_id':oid,'frame_ref':row['frame_ref'],'timestamp_us':row['timestamp_us'],
                    'camera_id':row['camera_id'],'class_label':o['class_label'],'bbox_xyxy_px':deepcopy(o['bbox_xyxy_px']),'score':o['score'],'color':deepcopy(o.get('color'))}
        raise APIError('FORBIDDEN_DATA_SCOPE',403)

    def _media_ref(self,token,run,frame):
        b=run.bindings;m=b.index.manifest
        rows=[r for r in b.index.records if r['frame_ref']==frame];check(len(rows)==1,'DataIntegrityError',409);row=rows[0]
        key=(token,frame,b.index_sha256)
        with self._lock:
            if key in self._frame_refs:return self._frame_refs[key]
            self._ensure_media_capacity(1)
            # This stable ID is a lookup reference, never bearer authorization.
            # Resolution requires the issuing session and a fresh scene check.
            ref='media-ref:'+canonical_hash({'frame_ref':frame,'index_sha256':b.index_sha256})
            self.media_refs[(token,ref)]={'scene_id':m['scene_id'],'run_id':m['run_id'],'clock_id':m['clock_id'],'camera_id':row['camera_id'],
                'frame_index':row['frame_index'],'timestamp_us':row['timestamp_us'],'source_rgb_sha256':row['rgb_file_sha256']}
            self._frame_refs[key]=ref;return ref

    def _bundle(self,request,response,run,result=None,*,agent_trace=None,provider_audit=(),parse_receipt_ref=None):
        obs=set()
        if response.get('schema_version') in {'q-demo.q1-response.v1','q-demo.q1-response.v2'}:
            for match in response['results']:
                for segment in match['matched_segments']:obs.update(segment['representative']['observation_ids'])
        if response.get('schema_version')=='q-core.search-response.v1':
            for hit in response.get('hits',[]):
                for basis in hit.get('basis',[]):
                    if basis.get('kind')=='OBJECT':obs.update(basis.get('observation_ids',[]))
        if response.get('schema_version')=='q-core.track-response.v1':
            for sighting in response.get('sightings',[]):obs.update(sighting.get('observation_ids',[]))
        if result:
            obs.update(x['observation_id'] for x in result.seed_candidates)
            for segment in response['timeline']:obs.update(segment.get('observation_ids',[]))
            for e in result.evidence:
                obs.update(o['observation_id'] for o in e['best_observations'])
                if e['entry_observation_id']:obs.add(e['entry_observation_id'])
        with self._lock:
            media={ref:deepcopy(info) for (token,ref),info in self.media_refs.items() if token==request['session_ref']
                and info['scene_id']==request.get('scene_id',run.catalog['scene_id']) and info['run_id']==run.catalog['run_id']}
        bundle={'scene_id':run.catalog['scene_id'],'run_id':run.catalog['run_id'],'source_kind':run.source_kind,
            'request':{k:deepcopy(v) for k,v in request.items() if k!='session_ref'},'request_sha256':canonical_hash(request),'response':deepcopy(response),
            'decisions':result.decisions_bytes.decode() if result else '', 'links':result.links_bytes.decode() if result else '',
            'snapshots':list(deepcopy(result.snapshots)) if result else [],'evidence':list(deepcopy(result.evidence)) if result else [],
            'observations':{oid:self._summary(run,oid) for oid in sorted(obs)},'media_refs':media,
            'agent_trace':deepcopy(agent_trace),'q3_provider_audit':list(deepcopy(provider_audit))}
        if response.get('schema_version') in {'q-core.search-response.v1','q-core.track-response.v1'}:
            b=run.bindings
            bundle['source_bindings']={'detection_index_sha256':b.index_sha256,'parameter_set_sha256':b.parameter_sha256,
                                       'clock_mapping_sha256':b.clock_sha256}
        if parse_receipt_ref is not None:
            parent=self._response((request['session_ref'],parse_receipt_ref))['response']
            bundle['parse_receipt_ref']=parse_receipt_ref;bundle['parse_response']=deepcopy(parent)
        return bundle

    def _verify_bundle(self,bundle):
        _safe_content(bundle);response=bundle['response']
        check(response.get('output_sha256')==canonical_hash(response,exclude=('output_sha256','stats'))
            and response.get('identity_verdict')=='UNCONFIRMED'
            and response.get('provenance',{}).get(''.join(('gt','_read'))) is False,'DataIntegrityError',409)
        if response.get('schema_version') in {'q-demo.q1-response.v2','q-demo.q2-response.v2','q-demo.q3-parse-response.v2'}:
            from amidst.contracts.q_demo import validate
            check(not validate(response,response['schema_version']),'DataIntegrityError',409)
        scope=response.get('resolved_scope') or {}
        multi_parse=_is_multi_run_clarification(bundle)
        if response.get('schema_version') in {'q-core.search-response.v1','q-core.track-response.v1'}:
            check(scope.get('scene_id')==bundle['scene_id'] and scope.get('run_id')==bundle['run_id']
                  and bundle['request'].get('scene_id')==bundle['scene_id']
                  and bundle['request'].get('run_id')==bundle['run_id'],'DataIntegrityError',409)
            pins=bundle.get('source_bindings',{})
            check(set(pins)=={'detection_index_sha256','parameter_set_sha256','clock_mapping_sha256'},'DataIntegrityError',409)
            for field,value in pins.items():
                location_only=(response['schema_version']=='q-core.search-response.v1' and bundle['request'].get('feature') is None)
                check(scope.get(field)==value or (location_only and field=='detection_index_sha256' and scope.get(field) is None),
                      'DataIntegrityError',409)
            run=self.runs.get((bundle['scene_id'],bundle['run_id']))
            if run is not None:
                b=run.bindings
                check(pins=={'detection_index_sha256':b.index_sha256,'parameter_set_sha256':b.parameter_sha256,
                             'clock_mapping_sha256':b.clock_sha256},'DataIntegrityError',409)
        else:
            check(scope.get('scene_id')==bundle['scene_id']
                  and (scope.get('run_ids')==[bundle['run_id']] or multi_parse),'DataIntegrityError',409)
        parent=bundle.get('parse_response');reference=bundle.get('parse_receipt_ref')
        if parent is not None or reference is not None:
            from amidst.contracts.q_demo import validate
            check(isinstance(parent,dict) and parent.get('schema_version')=='q-demo.q3-parse-response.v2'
                  and parent.get('status')=='PARSED' and not validate(parent,'q-demo.q3-parse-response.v2')
                  and parent.get('output_sha256')==reference==canonical_hash(parent,exclude=('output_sha256','stats')),
                  'DataIntegrityError',409)
            expected={k:v for k,v in parent['structured_query'].items() if k!='session_ref'}
            actual=deepcopy(bundle['request'])
            if expected.get('schema_version')=='q-demo.q1-request.v1':actual['cursor']=None
            check(actual==expected and (scope.get('time_range_source') is None
                  or scope['time_range_source']==parent['resolved_scope']['time_range_source']),
                  'DataIntegrityError',409)
        if response['schema_version'] in {'q-demo.q1-response.v2','q-demo.q2-response.v2'}:
            check(scope.get('time_range_source')!='DEFAULT_SELECTED_RUN' or parent is not None,
                  'DataIntegrityError',409)
        if response['schema_version'] in {'q-demo.q2-response.v1','q-demo.q2-response.v2'}:
            check(sha(bundle['decisions'].encode())==response['decisions_sha256'] and sha(bundle['links'].encode())==response['links_sha256'],'DataIntegrityError',409)
            for line in bundle['decisions'].splitlines():
                row=_json(line.encode());check(row['session_id']==response['session_id'] and row['content_sha256']==canonical_hash(row,exclude=('content_sha256','stats')),'DataIntegrityError',409)
        for evidence in bundle['evidence']:check(evidence['evidence_sha256']==canonical_hash(evidence,exclude=('evidence_sha256','stats')),'DataIntegrityError',409)
        trace=bundle.get('agent_trace')
        if trace is not None:check(trace.get('session_id')==response.get('session_id') and trace.get('content_sha256')==canonical_hash(trace,exclude=('content_sha256',)),'DataIntegrityError',409)
        for audit in bundle.get('q3_provider_audit',[]):
            check(isinstance(audit,dict) and set(audit)=={'provider_record','task_validation_errors'}
                and isinstance(audit['provider_record'],dict) and isinstance(audit['task_validation_errors'],list)
                and all(isinstance(error,str) for error in audit['task_validation_errors']),'DataIntegrityError',409)
            record=audit['provider_record']
            check(record.get('content_sha256')==canonical_hash(record,exclude=('content_sha256','stats')),'DataIntegrityError',409)


    # -- bounded memory: oldest-first eviction -------------------------------------------------
    # Responses, jobs and media references only grow with operator actions, so each is capped
    # and the oldest idle entry is dropped when the cap is reached. A dropped reference stays
    # distinguishable (Q_RESPONSE_EXPIRED, HTTP 410) from one that never existed (403) through a
    # small bounded tombstone set. Recordings are frozen data and are never evicted here.
    EXPIRED_MEMORY=16384

    def _remember_expired(self,key):
        self._expired[key]=None
        while len(self._expired)>self.EXPIRED_MEMORY:self._expired.popitem(last=False)

    def _was_expired(self,key):
        return key in self._expired

    def _expired_error(self,key):
        if self._was_expired(key):raise APIError('Q_RESPONSE_EXPIRED',410)

    def _response(self,key):
        """Return a stored bundle, or None. Raises Q_RESPONSE_EXPIRED for an evicted reference."""
        bundle=self.responses.get(key)
        if bundle is None:self._expired_error(('response',)+tuple(key))
        return bundle

    def _ensure_media_capacity(self,count):
        """Caller holds the lock. Drop the oldest media refs to make room for ``count`` new ones."""
        check(count<=self.max_media_refs,'Q_MEDIA_REFERENCE_LIMIT',409)
        over=len(self.media_refs)+count-self.max_media_refs
        if over<=0:return
        for key in list(self.media_refs)[:over]:self._drop_media(key)

    def _drop_media(self,key):
        self.media_refs.pop(key,None);self._remember_expired(('media',)+tuple(key))
        for frame_key in [k for k,ref in self._frame_refs.items() if (k[0],ref)==key]:del self._frame_refs[frame_key]

    def _evict_responses(self):
        """Caller holds the lock. Make room for one more response; running sessions are never evicted."""
        while len(self.responses)>=self.max_responses:
            victim=next((k for k in self.responses if k not in self._active),None)
            check(victim is not None,'Q_RESPONSE_LIMIT',409)
            self._drop_response(victim)

    def _drop_response(self,key):
        bundle=self.responses.pop(key);self._remember_expired(('response',)+tuple(key))
        if key not in self._active and key in self._jobs:
            del self._jobs[key];self._remember_expired(('response',)+tuple(key))
        token=key[0]
        keep={ref for (t,_),other in self.responses.items() if t==token for ref in other.get('media_refs',{})}
        for ref in bundle.get('media_refs',{}):
            if ref not in keep and (token,ref) in self.media_refs:self._drop_media((token,ref))

    def _evict_jobs(self):
        """Caller holds the lock. Make room for one more job; a RUNNING job is never evicted."""
        while len(self._jobs)>=self.max_responses:
            victim=next((k for k in self._jobs if k not in self._active),None)
            check(victim is not None,'Q_JOB_LIMIT',409)
            del self._jobs[victim];self._remember_expired(('response',)+tuple(victim))

    def _save_response(self,token,bundle):
        self._verify_bundle(bundle);ref=bundle['response'].get('session_id') or bundle['response']['output_sha256']
        key=(token,ref)
        with self._lock:
            if key not in self.responses:self._evict_responses()
            if key in self.responses:check(self.responses[key]['response']['output_sha256']==bundle['response']['output_sha256'],'DataIntegrityError',409)
            self.responses[key]=deepcopy(bundle)
        return ref

    def _controller(self,request,run,selected=None,*,parse_receipt_ref=None,default_selected_run=False):
        from amidst.q1q5.q4_evidence import candidate_evidence
        from amidst.q1q5.q5_controller import RuleController
        args={'bindings':run.bindings,'evidence_provider':lambda i,s,r,c:candidate_evidence(i,s,r,**c),'selected_observation_id':selected,
              'parse_receipt_ref':parse_receipt_ref,'default_selected_run':default_selected_run}
        if request['switch_mode']=='AGENT_SEQUENTIAL':
            check(callable(run.agent_factory),'AGENT_ADAPTER_NOT_CONFIGURED',503);return run.agent_factory(request,**args)
        return RuleController(request,**args)

    def _parse_provenance(self,request,reference):
        if reference is None:return False
        check(isinstance(reference,str),'FORBIDDEN_INFERENCE_INPUT')
        bundle=self._response((request.get('session_ref'),reference))
        check(bundle is not None,'FORBIDDEN_DATA_SCOPE',403)
        self._verify_bundle(bundle);parsed=bundle['response']
        expected=parsed.get('structured_query');actual=deepcopy(request)
        if isinstance(expected,dict) and expected.get('schema_version')=='q-demo.q1-request.v1':actual['cursor']=None
        check(parsed.get('schema_version')=='q-demo.q3-parse-response.v2' and parsed.get('status')=='PARSED'
              and expected==actual,'FORBIDDEN_DATA_SCOPE',403)
        return parsed['resolved_scope']['time_range_source']=='DEFAULT_SELECTED_RUN'

    def _unavailable_ui(self,action,payload,authorize):
        """Classify missing UI wiring without returning graph or prediction data."""
        if action=='q_camera_map':
            check(set(payload)=={'session_ref','scene_id','run_id'}
                  and all(isinstance(payload[k],str) and payload[k] for k in ('scene_id','run_id')))
            self._run({'session_ref':payload['session_ref'],'scene_id':payload['scene_id'],
                       'run_ids':[payload['run_id']]},authorize)
        else:
            check(set(payload)=={'session_ref','response_ref','as_of_us'}
                  and isinstance(payload['response_ref'],str) and bool(payload['response_ref']))
            check(type(payload['as_of_us']) is int and payload['as_of_us']>=0)
            token=payload['session_ref'];check(isinstance(token,str) and bool(token),'FORBIDDEN_DATA_SCOPE',403)
            bundle=self._response((token,payload['response_ref']))
            check(bundle is not None and bundle['response'].get('schema_version') in
                  {'q-demo.q2-response.v1','q-demo.q2-response.v2'},'FORBIDDEN_DATA_SCOPE',403)
            self._authorize(token,bundle['scene_id'],authorize)
        raise APIError('Q_RESOURCE_UNAVAILABLE',503)

    def call(self,action,payload,authorize):
        check(action in POST_ROUTES|UNAVAILABLE_POST_ROUTES,'FORBIDDEN_DATA_SCOPE',403);check(isinstance(payload,dict),'FORBIDDEN_INFERENCE_INPUT');_safe_request(payload)
        if action in UNAVAILABLE_POST_ROUTES:return self._unavailable_ui(action,payload,authorize)
        if action=='q_camera_map':
            check(set(payload)=={'session_ref','scene_id','run_id'}
                  and all(isinstance(payload[k],str) and payload[k] for k in ('scene_id','run_id')))
            self._authorize(payload['session_ref'],payload['scene_id'],authorize,audit=False)
            return self._camera_map(payload['scene_id'],payload['run_id'])
        if action=='q3_parse':
            check(isinstance(payload.get('context'),dict),'FORBIDDEN_INFERENCE_INPUT')
            scope=payload['context'];request_scope={'session_ref':payload.get('session_ref'),'scene_id':scope.get('scene_id'),'run_ids':scope.get('run_ids')}
            run=self._run(request_scope,authorize,allow_multi=True)
            from amidst.q1q5.q3_parse import parse_query
            response,audit=parse_query(payload,catalog=run.catalog,settings=run.parse_settings,clock_mapping=run.bindings.clock,**run.q3_options)
            self._save_response(payload['session_ref'],self._bundle(payload,response,run,provider_audit=audit));return response
        if action=='nl_query_parse':
            # N1 (docs/contracts/NL_QUERY_PARSE_V1.md): fills the tag panel only; no query is executed or saved. Keys stay on the server.
            check(set(payload)<={'session_ref','context','text','mode','accept_partial'} and {'context','text'}<=set(payload) and isinstance(payload['context'],dict),'FORBIDDEN_INFERENCE_INPUT')
            scope=payload['context'];run=self._run({'session_ref':payload.get('session_ref'),'scene_id':scope.get('scene_id'),'run_ids':scope.get('run_ids')},authorize,allow_multi=True)
            from amidst.q1q5 import nl_query_parse as nlp
            mode=payload.get('mode','RULES');check(mode in nlp.MODES and type(payload.get('accept_partial', False)) is bool,'FORBIDDEN_INFERENCE_INPUT')
            clients=self.nl_clients if self.nl_clients is not None else nlp.clients_from_environment()
            mapping = run.bindings.clock if len(scope['run_ids']) == 1 else None
            clock_options = {'mapping': mapping, 'accept_partial': payload.get('accept_partial', False)}
            try:
                return nlp.parse_nl_query(payload['text'], nlp.vocabulary_from_catalog(run.catalog), mode=mode,
                                          api=clients.get('API'), local=clients.get('LOCAL'), timeout_ms=self.nl_timeout_ms,
                                          wall_window=partial(nlp.resolve_wall_window, **clock_options),
                                          elapsed_window=partial(nlp.resolve_elapsed_window, **clock_options) if mapping else None)
            except ClockMappingError as exc:
                raise APIError(exc.code, 422, time_scope=getattr(exc, 'time_scope', None)) from None
            except ValueError:raise APIError('FORBIDDEN_INFERENCE_INPUT',422) from None
        if action=='q1_camera_search':
            parse_ref=None
            if 'request' in payload:
                check(set(payload)=={'request','parse_response_ref'} and isinstance(payload['request'],dict))
                parse_ref=payload['parse_response_ref'];payload=payload['request']
            default_time=self._parse_provenance(payload,parse_ref)
            run=self._run(payload,authorize,allow_multi=True);b=run.bindings
            from amidst.q1q5.q1_search import search_cameras
            response=search_cameras(payload,index=b.index,expected_index_sha256=b.index_sha256,aliases=run.aliases,expected_aliases_sha256=run.aliases_sha256,
                clock_mapping=b.clock,parameter_set=b.parameter_set,expected_parameter_sha256=b.parameter_sha256,
                camera_catalog_ids=run.catalog['camera_ids'],graphs=b.graphs,default_selected_run=default_time,
                media_token_for_frame=lambda frame:self._media_ref(payload['session_ref'],run,frame))
            self._save_response(payload['session_ref'],self._bundle(payload,response,run,parse_receipt_ref=parse_ref));return response
        if action=='q2_start_session':
            check({'request','selected_observation_id'}<=set(payload)<={'request','selected_observation_id','parse_response_ref'} and isinstance(payload['request'],dict)
                and (payload['selected_observation_id'] is None or isinstance(payload['selected_observation_id'],str)))
            request=payload['request'];run=self._run(request,authorize)
            parse_ref=payload.get('parse_response_ref');default_time=self._parse_provenance(request,parse_ref)
            controller=self._controller(request,run,payload['selected_observation_id'],parse_receipt_ref=parse_ref,default_selected_run=default_time)
            key=(request['session_ref'],controller.session_id)
            with self._lock:
                if key in self.responses:
                    return {'schema_version':'q-demo.session-job.v1','session_id':controller.session_id,'status':'COMPLETE','response':deepcopy(self.responses[key]['response']),'error_code':None}
                if key in self._jobs:return deepcopy(self._jobs[key]['public'])
                check(not self._active,'Q_JOB_LIMIT',409);self._evict_jobs()
                public={'schema_version':'q-demo.session-job.v1','session_id':controller.session_id,'status':'RUNNING','response':None,'error_code':None}
                generation=controller._generation
                self._jobs[key]={'scene_id':request['scene_id'],'public':public,'generation':generation};self._active[key]=controller
                def execute():
                    try:
                        result=controller.run();bundle=self._bundle(request,result.response,run,result,agent_trace=controller.trace() if hasattr(controller,'trace') else None,parse_receipt_ref=parse_ref)
                        with self._lock:
                            if self._jobs[key]['generation']!=generation or controller._cancelled.is_set():return
                            self._save_response(request['session_ref'],bundle)
                            self._jobs[key]['public'].update(status='COMPLETE',response=deepcopy(result.response))
                    except Exception:
                        with self._lock:
                            if self._jobs[key]['generation']==generation and not controller._cancelled.is_set():
                                self._jobs[key]['public'].update(status='FAILED',error_code='Q_SESSION_FAILED')
                    finally:
                        with self._lock:self._active.pop(key,None)
                threading.Thread(target=execute,name='q-session-worker',daemon=True).start()
                return deepcopy(public)
        if action=='q2_stop_session':
            check(set(payload)=={'session_ref','response_ref'} and isinstance(payload['response_ref'],str))
            key=(payload['session_ref'],payload['response_ref'])
            with self._lock:
                job=self._jobs.get(key);controller=self._active.get(key)
                scene=job['scene_id'] if job is not None else controller.request['scene_id'] if controller else None
                check(scene is not None,'Q_SESSION_NOT_RUNNING',409)
                self._authorize(payload['session_ref'],scene,authorize)
                if job is not None and 'stop_receipt' in job:return deepcopy(job['stop_receipt'])
                check(controller is not None,'Q_SESSION_NOT_RUNNING',409)
                with controller._control_lock:
                    receipt=controller.request_stop()
                    # Snapshot the controller result under the same lock used
                    # for stop and journal commits. Late publication stays rejected.
                    stopped=controller._finish('PARTIAL','USER_STOPPED') if job is not None else None
                if job is not None:
                    job['generation']+=1;job['stop_receipt']=deepcopy(receipt)
                    job['public'].update(status='STOPPED',response=deepcopy(stopped.response),error_code='USER_STOPPED')
                return receipt
        if action=='q2_poll_session':
            check(set(payload)=={'session_ref','response_ref'} and isinstance(payload['response_ref'],str))
            with self._lock:
                key=(payload['session_ref'],payload['response_ref']);entry=self._jobs.get(key)
                if entry is None:self._expired_error(('response',)+key)
                check(entry is not None,'FORBIDDEN_DATA_SCOPE',403)
                self._authorize(payload['session_ref'],entry['scene_id'],authorize);return deepcopy(entry['public'])
        if action in {'q2_session','q2_seed_candidates','q2_select_seed'}:
            selected=None;parse_ref=None
            if action=='q2_select_seed':
                check({'request','selected_observation_id'}<=set(payload)<={'request','selected_observation_id','parse_response_ref'} and isinstance(payload['request'],dict) and isinstance(payload['selected_observation_id'],str))
                selected=payload['selected_observation_id'];parse_ref=payload.get('parse_response_ref');payload=payload['request']
            elif 'request' in payload:
                check(set(payload)=={'request','parse_response_ref'} and isinstance(payload['request'],dict))
                parse_ref=payload['parse_response_ref'];payload=payload['request']
            default_time=self._parse_provenance(payload,parse_ref)
            run=self._run(payload,authorize);controller=self._controller(payload,run,selected,parse_receipt_ref=parse_ref,default_selected_run=default_time)
            if action=='q2_seed_candidates':
                reason=controller._prepare()
                if reason is None:controller._seed_candidates()
                return {'schema_version':'q-demo.seed-candidates.v1','status':'CHOICE_REQUIRED' if len(controller.seeds)>1 else 'AVAILABLE' if controller.seeds else 'UNAVAILABLE',
                    'reason':reason,'request_sha256':canonical_hash(payload),'candidates':deepcopy(controller.seeds),'gt_read':False,'identity_verdict':'UNCONFIRMED'}
            key=(payload['session_ref'],controller.session_id)
            with self._lock:
                if key in self.responses:return deepcopy(self.responses[key]['response'])
                check(key not in self._active,'Q_SESSION_RUNNING',409);self._active[key]=controller
            try:
                result=controller.run()
                bundle=self._bundle(payload,result.response,run,result,agent_trace=controller.trace() if hasattr(controller,'trace') else None,parse_receipt_ref=parse_ref)
                with self._lock:
                    check(not controller._cancelled.is_set(),'USER_STOPPED',409)
                    self._save_response(payload['session_ref'],bundle)
                    return deepcopy(result.response)
            finally:
                with self._lock:self._active.pop(key,None)
        if action=='q_recorded_response':
            check(set(payload)=={'session_ref','recording_id'} and isinstance(payload['recording_id'],str));entry=self.recordings.get(payload['recording_id'])
            check(entry is not None,'FORBIDDEN_DATA_SCOPE',403);_,bundle=entry
            self._authorize(payload['session_ref'],bundle['scene_id'],authorize);self._verify_bundle(bundle)
            live=self.runs.get((bundle['scene_id'],bundle['run_id']))
            if live is not None:
                response = bundle['response']
                scope = response['resolved_scope']
                b = live.bindings
                # _verify_bundle already checks the exact source bindings for core responses.
                if response['schema_version'] not in (
                    'q-core.search-response.v1', 'q-core.track-response.v1',
                ):
                    revision = scope['scene_revision']
                    check(
                        (_is_multi_run_clarification(bundle) and revision is None)
                        or revision == b.index.manifest['scene_revision'],
                        'DataIntegrityError', 409,
                    )
                pins={'detection_index_sha256':b.index_sha256,'parameter_set_sha256':b.parameter_sha256,
                    'clock_mapping_sha256':b.clock_sha256,'region_graph_sha256':b.region_graph_sha256,'camera_graph_sha256':b.camera_graph_sha256}
                check(all(scope.get(key) is None or scope[key]==pin for key,pin in pins.items()),'DataIntegrityError',409)
            with self._lock:
                new=[ref for ref in bundle['media_refs'] if (payload['session_ref'],ref) not in self.media_refs]
                self._ensure_media_capacity(len(new))
                for ref,info in bundle['media_refs'].items():
                    self.media_refs[(payload['session_ref'],ref)]=deepcopy(info)
            self._save_response(payload['session_ref'],bundle);return deepcopy(bundle['response'])
        if action in {'q2_artifact','q_record_response','q_manual_seed'}:
            fields={'session_ref','response_ref'}|({'kind','ref'} if action=='q2_artifact' else {'observation_id'} if action=='q_manual_seed' else set())
            if action=='q_manual_seed' and 'restart_agent' in payload:fields.add('restart_agent')
            check(set(payload)==fields and isinstance(payload['response_ref'],str));key=(payload['session_ref'],payload['response_ref'])
            if action=='q_manual_seed':
                with self._lock:controller=self._active.get(key)
                check(controller is not None,'Q_SESSION_NOT_RUNNING',409)
                self._authorize(payload['session_ref'],controller.request['scene_id'],authorize)
                if 'restart_agent' in payload:controller.request_manual_seed(payload['observation_id'],restart_agent=payload['restart_agent'])
                else:controller.request_manual_seed(payload['observation_id'])
                return {'schema_version':'q-demo.manual-selection.v1','status':'QUEUED','gt_read':False}
            bundle=self._response(key);check(bundle is not None,'FORBIDDEN_DATA_SCOPE',403);self._authorize(payload['session_ref'],bundle['scene_id'],authorize,audit=action=='q_record_response' or payload.get('kind')!='observation')
            if action=='q_record_response':
                check(self.recording_store is not None,'Q_RECORDING_NOT_CONFIGURED',503)
                with self._lock:
                    if key in self._recorded_responses:pin,data=self._recorded_responses[key]
                    else:
                        check(len(self.recordings)<self.max_responses,'Q_RECORDING_LIMIT',409)
                        pin,data=self.recording_store.save(bundle);self.recordings[pin['recording_id']]=(pin,data);self._recorded_responses[key]=(pin,data)
                return {'schema_version':'q-demo.recording-receipt.v1',**pin,'recorded_at':data['recorded_at'],'response_sha256':bundle['response']['output_sha256'],'gt_read':False}
            kind=payload['kind'];ref=payload['ref'];response=bundle['response']
            check(isinstance(kind,str) and isinstance(ref,str),'FORBIDDEN_INFERENCE_INPUT')
            if kind in {'decisions','links'}:
                check(ref==response.get(kind+'_ref'),'FORBIDDEN_DATA_SCOPE',403)
                return {'schema_version':'q-demo.journal.v1','kind':kind,'file_sha256':sha(bundle[kind].encode()),'jsonl':bundle[kind]}
            if kind=='observation':
                check(ref in bundle['observations'],'FORBIDDEN_DATA_SCOPE',403);return deepcopy(bundle['observations'][ref])
            values=bundle['snapshots'] if kind=='snapshot' else bundle['evidence'] if kind=='evidence' else []
            match=[x for x in values if x.get('candidate_snapshot_sha256' if kind=='snapshot' else 'evidence_sha256')==ref]
            # Repeated searches may produce the same content-addressed artifact.
            # Accept identical copies, while conflicting content stays forbidden.
            check(match and all(x==match[0] for x in match[1:]),'FORBIDDEN_DATA_SCOPE',403)
            return deepcopy(match[0])
        if action=='q_media_grant':
            check(set(payload)=={'session_ref','media_token'} and isinstance(payload['media_token'],str));info=self.media_refs.get((payload['session_ref'],payload['media_token']))
            if info is None:self._expired_error(('media',payload['session_ref'],payload['media_token']))
            check(info is not None,'FORBIDDEN_DATA_SCOPE',403);self._authorize(payload['session_ref'],info['scene_id'],authorize)
            return self._frames(payload['session_ref'],info['scene_id'],info['run_id'],info['timestamp_us'],[info['camera_id']],expected=info)
        if action=='q_frames':
            check(set(payload)=={'session_ref','scene_id','run_id','timestamp_us','camera_ids'});self._authorize(payload['session_ref'],payload['scene_id'],authorize)
            run=self.runs.get((payload['scene_id'],payload['run_id']));check(run is not None,'Q_RUN_NOT_CONFIGURED',503)
            check(isinstance(payload['camera_ids'],list) and payload['camera_ids'] and all(isinstance(x,str) for x in payload['camera_ids'])
                and set(payload['camera_ids'])<={x['camera_id'] for x in run.bindings.index.manifest['sampling']['per_camera']},'FORBIDDEN_DATA_SCOPE',403)
            return self._frames(payload['session_ref'],payload['scene_id'],payload['run_id'],payload['timestamp_us'],payload['camera_ids'])
        if action in {'q_candidate_view','q_external_prediction','q_physical_prediction'}:
            check(set(payload)=={'session_ref','response_ref','as_of_us'}
                  and isinstance(payload['response_ref'],str) and bool(payload['response_ref']))
            check(type(payload['as_of_us']) is int and payload['as_of_us']>=0)
            token=payload['session_ref'];check(isinstance(token,str) and bool(token),'FORBIDDEN_DATA_SCOPE',403)
            bundle=self._response((token,payload['response_ref']))
            check(bundle is not None,'FORBIDDEN_DATA_SCOPE',403)
            self._authorize(token,bundle['scene_id'],authorize,audit=False)
            self._verify_bundle(bundle)
            if action=='q_physical_prediction':
                check(bundle['response'].get('schema_version') in {'q-demo.q2-response.v1','q-demo.q2-response.v2'},'FORBIDDEN_DATA_SCOPE',403)
                run=self.runs.get((bundle['scene_id'],bundle['run_id']))
                check(run is not None,'Q_RESOURCE_UNAVAILABLE',503)
                r=bundle['response']
                as_of=payload['as_of_us']
                segments=[s for s in r.get('timeline',[]) if s.get('kind')=='ON_CAMERA' and s.get('range_us',[0])[0]<=as_of]
                check(bool(segments),'Q_RESOURCE_UNAVAILABLE',503)
                segment=segments[-1]
                obs=[bundle['observations'][o] for o in segment.get('observation_ids',[]) if o in bundle.get('observations',{}) and bundle['observations'][o]['timestamp_us']<=as_of]
                check(bool(obs),'Q_RESOURCE_UNAVAILABLE',503)
                boxes=[{'camera_id':o['camera_id'],'source_time_us':o['timestamp_us'],'bbox_xyxy_px':o['bbox_xyxy_px']} for o in obs]
                last_observed_us=max(b['source_time_us'] for b in boxes)
                from amidst.q1q5.physical_prediction import build_blind_curve_response
                display_positions=getattr(self,'camera_display_positions',None)
                if isinstance(display_positions,dict):
                    display_positions=display_positions.get((bundle['scene_id'],bundle['run_id']))or display_positions.get(bundle['scene_id'])
                # Blind-interval curve: INFERRED, LOW confidence, DISPLAY_ONLY (build_blind_curve_response wraps predict_next_cameras).
                return build_blind_curve_response(as_of_us=as_of,camera_graph=run.bindings.graphs.camera,boxes=boxes,
                                                  last_camera_id=segment['camera_id'],last_observed_us=last_observed_us,
                                                  display_positions=display_positions,fail_closed=True)
            if action=='q_candidate_view':
                from amidst.q1q5.candidate_view import candidate_view
                return candidate_view(snapshots=bundle.get('snapshots',[]),decisions_jsonl=bundle.get('decisions',''),
                                      as_of_us=payload['as_of_us'],response_ref=payload['response_ref'])
            return self._external_prediction(bundle,payload)
        if action in {'q_core_search','q_core_track'}:
            run=self._run({'session_ref':payload.get('session_ref'),'scene_id':payload.get('scene_id'),
                           'run_ids':[payload.get('run_id')]},authorize)
            from amidst.q1q5.core_query import CoreRequestError, execute_core_search, execute_core_track
            try:
                if action=='q_core_search':
                    response=execute_core_search(payload,run,media_token_for_frame=lambda frame:self._media_ref(payload['session_ref'],run,frame))
                else:response=execute_core_track(payload,run,physical_prediction_available=True,display_positions=self.camera_display_positions.get((run.catalog['scene_id'],run.catalog['run_id']))or self.camera_display_positions.get(run.catalog['scene_id']))
            except CoreRequestError as exc:raise APIError(exc.code,422) from None
            if action == 'q_core_track' and self.track_estimator is not None:
                response['display_estimate'] = self.track_estimator(run, response)
                response['output_sha256'] = canonical_hash(response, exclude=('output_sha256', 'stats'))
            self._save_response(payload['session_ref'],self._bundle(payload,response,run))
            return response
        raise APIError('FORBIDDEN_DATA_SCOPE',403)

    def _external_prediction(self,bundle,payload):
        from amidst.q1q5.openai_prediction import ExternalPredictionInputError, build_prediction_request, RESULT_SCHEMA_VERSION, UNAVAILABLE_LABEL
        adapter=self.openai_prediction_adapter
        reason='DISABLED'
        if adapter is not None and adapter.enabled:
            check(bundle['response'].get('schema_version') in {'q-demo.q2-response.v1','q-demo.q2-response.v2'},
                  'FORBIDDEN_DATA_SCOPE',403)
            try:
                camera_map=self._camera_map(bundle['scene_id'],bundle['run_id'])
                observed=[{'camera_id':s['camera_id'],'range_us':s['range_us']}
                          for s in bundle['response'].get('timeline',[]) if s.get('kind')=='ON_CAMERA']
                request=build_prediction_request(camera_map=camera_map,observed=observed,as_of_us=payload['as_of_us'])
            except ExternalPredictionInputError:
                reason='REQUEST_NOT_WHITELISTED'
            except APIError as exc:
                if exc.status!=503:raise
                reason='REQUEST_NOT_WHITELISTED'
            else:
                return adapter.predict(session_id=payload['session_ref'],
                    query_id=payload['response_ref']+':'+str(payload['as_of_us']//1000000),request=request)
        return {'schema_version':RESULT_SCHEMA_VERSION,'status':'UNAVAILABLE','reason':reason,'label':UNAVAILABLE_LABEL,
                'fallback':'PHYSICAL_PREDICTION','candidates':[],'request_sha256':None,'source':'NONE','attempts':0,
                'model':adapter.model if adapter is not None else None,'used_for':'DISPLAY_ONLY','scoring_use':False,
                'identity_verdict':'UNCONFIRMED',''.join(('gt','_read')):False}

    def _frames(self,token,scene,run_id,timestamp,cameras,expected=None):
        check(type(timestamp) is int and timestamp>=0);check(self.rgb_api is not None,'Q_RGB_NOT_CONFIGURED',503)
        result=self.rgb_api.call('synced_frames',{'schema_version':'controlled-scene.synced-frames-request.v1','session_ref':token,'scene_id':scene,
            'run_id':run_id,'t_s':timestamp/1000000,'camera_ids':cameras})
        check(result['resolved_scope']['scene_id']==scene and result['resolved_scope']['run_id']==run_id,'DataIntegrityError',409)
        live=self.runs.get((scene,run_id))
        if live is not None:
            m=live.bindings.index.manifest
            check(result['clock_id']==m['clock_id'] and len(result['tiles'])==len(cameras)
                and {tile['camera_id'] for tile in result['tiles']}==set(cameras),'DataIntegrityError',409)
            metadata={x['camera_id']:x for x in m['sampling']['per_camera']}
            for tile in result['tiles']:
                if tile.get('status')!='READY':continue
                camera=tile['camera_id'];check(camera in metadata,'Q_FRAME_NOT_INDEX_BOUND',503)
                frame=timestamp//metadata[camera]['source_frame_interval_us']
                rows=[row for row in live.bindings.index.records if row['camera_id']==camera and row['frame_index']==frame]
                check(len(rows)==1 and tile['frame_index']==frame and tile['file_sha256']==rows[0]['rgb_file_sha256'],'DataIntegrityError',409)
        if expected:
            check(result['clock_id']==expected['clock_id'] and len(result['tiles'])==1,'DataIntegrityError',409);tile=result['tiles'][0]
            check(tile.get('status')=='READY' and tile['camera_id']==expected['camera_id'] and tile['frame_index']==expected['frame_index']
                and tile['file_sha256']==expected['source_rgb_sha256'],'DataIntegrityError',409)
        return result

    def dispatch(self,environ,authorize):
        """Existing Application already validates the loopback Host header."""
        from amidst.workbench.product_bridge import BinaryResponse
        status=200
        try:
            host=environ.get('HTTP_HOST','');origin=environ.get('HTTP_ORIGIN')
            check(origin in {None,'http://'+host} and environ.get('HTTP_SEC_FETCH_SITE')!='cross-site','FORBIDDEN_DATA_SCOPE',403)
            action=environ.get('PATH_INFO','').removeprefix('/api/');method=environ.get('REQUEST_METHOD')
            check(not environ.get('QUERY_STRING'),'FORBIDDEN_INFERENCE_INPUT')
            if method=='GET' and action=='q_bootstrap':data=self.bootstrap()
            else:
                check(method=='POST' and action in POST_ROUTES|UNAVAILABLE_POST_ROUTES,'FORBIDDEN_DATA_SCOPE',403)
                check(environ.get('CONTENT_TYPE','').split(';')[0]=='application/json','FORBIDDEN_INFERENCE_INPUT')
                length=int(environ.get('CONTENT_LENGTH','0'));check(0<length<=65536,'FORBIDDEN_INFERENCE_INPUT')
                raw=environ['wsgi.input'].read(length);check(len(raw)==length,'FORBIDDEN_INFERENCE_INPUT')
                try:payload=_json(raw)
                except ValueError:raise APIError('FORBIDDEN_INFERENCE_INPUT',422) from None
                data=self.call(action,payload,authorize)
            body=raw_json(data)
        except APIError as error:status=error.status;body=raw_json(error.body())
        except (ValueError,TypeError,KeyError,AttributeError) as error:
            code=getattr(error,'code','FORBIDDEN_INFERENCE_INPUT')
            status=403 if code=='FORBIDDEN_DATA_SCOPE' else 409 if code=='DataIntegrityError' else 422
            body=raw_json({'error_code':code if code in {'FORBIDDEN_DATA_SCOPE','DataIntegrityError','FORBIDDEN_INFERENCE_INPUT'} else 'FORBIDDEN_INFERENCE_INPUT'})
        except (OSError,RuntimeError):status=503;body=raw_json({'error_code':'Q_RESOURCE_UNAVAILABLE'})
        return BinaryResponse(status,'application/json; charset=utf-8',(),body)


def from_environment(rgb_api,repo_root):
    """An absent registry is NOT_READY, never an implicit synthetic fallback.

    Private configuration is pinned by a separately supplied file hash. All
    inference documents then pass through the existing read-only JsonRunStore.
    No directories, model downloads, rendering or dataset discovery occur here.
    """
    path=os.environ.get('AMIDST_Q1Q5_REGISTRY');pin=os.environ.get('AMIDST_Q1Q5_REGISTRY_SHA256')
    if not path and not pin:return QAPI(max_responses=128,max_media_refs=4096,rgb_api=rgb_api)
    check(path and pin and re.fullmatch(r'[0-9a-f]{64}',pin),'DataIntegrityError',409)
    raw=regular(Path(path),16777216);check(sha(raw)==pin,'DataIntegrityError',409);config=_json(raw)
    fields={'schema_version','data_root','documents','runs','recording_root','recordings','limits','content_sha256'}
    check(set(config)==fields and config['schema_version']=='q-demo.api-registry.v1'
        and config['content_sha256']==canonical_hash(config,exclude=('content_sha256',)),'DataIntegrityError',409)
    from amidst.q1q5.clock_mapping import ClockMapping
    from amidst.q1q5.graphs import GraphBundle, GraphError, load_graphs
    from amidst.q1q5.q3_parse import ParseSettings
    from amidst.q1q5.q5_controller import RuntimeBindings
    from amidst.q1q5.store import DocumentPin, JsonRunStore
    store=JsonRunStore(Path(config['data_root']),{ref:DocumentPin(**value) for ref,value in config['documents'].items()})
    runs=[]
    for item in config['runs']:
        required={'index_ref','clock_ref','region_ref','camera_ref','parameter_ref','aliases_ref','catalog_ref','parse_settings','media_ranges_by_camera','media_scope_sha256','source_kind'}
        check(required<=set(item)<=required|{'tracking_scope_ref'},'DataIntegrityError',409)
        index=store.load_detection_index(item['index_ref']);clock=ClockMapping(store.load_document(item['clock_ref']))
        r=store.load_document(item['region_ref']);c=store.load_document(item['camera_ref'])
        scope_ref=item.get('tracking_scope_ref');scope=None;scope_pin=None;scope_raw=None
        if scope_ref is not None:
            scope,scope_raw=store.load_document_with_bytes(scope_ref);scope_pin=config['documents'][scope_ref]['file_sha256']
        try:
            graphs=load_graphs(r,c,region_sha256=r['content_sha256'],camera_sha256=c['content_sha256'],
                              tracking_scope=scope,tracking_scope_sha256=scope_pin,tracking_scope_bytes=scope_raw)
        except GraphError as exc:
            # Graph structure/content pins have been validated before the scope
            # availability check. Preserve this missing prerequisite for Q2's
            # UNKNOWN response; corrupted scope bytes/pins still raise.
            if exc.code!='TRACKING_SCOPE_MISSING':raise
            graphs=GraphBundle(r,c)
        ps=store.load_document(item['parameter_ref']);aliases=store.load_document(item['aliases_ref']);catalog_doc=store.load_document(item['catalog_ref'])
        check(catalog_doc.get('schema_version')=='q-demo.parse-catalog.v1','DataIntegrityError',409);catalog={k:v for k,v in catalog_doc.items() if k not in {'schema_version','content_sha256'}}
        b=RuntimeBindings(index,index.manifest['content_sha256'],graphs,r['content_sha256'],c['content_sha256'],clock,clock.content_sha256,ps,ps['content_sha256'],item['media_ranges_by_camera'],item['media_scope_sha256'],tracking_scope_required=True)
        runs.append(QRun(b,aliases,aliases['content_sha256'],catalog,ParseSettings(**item['parse_settings']),{},None,item['source_kind']))
    limits=config['limits'];check(set(limits)=={'max_responses','max_media_refs','max_recording_bytes'},'DataIntegrityError',409)
    recordings=RecordingStore(config['recording_root'],repo_root=repo_root,max_bytes=limits['max_recording_bytes']) if config['recording_root'] is not None else None
    from amidst.q1q5.ollama_runtime import configure_environment
    runs=configure_environment(runs)
    return QAPI(runs,max_responses=limits['max_responses'],max_media_refs=limits['max_media_refs'],recording_store=recordings,recordings=config['recordings'],rgb_api=rgb_api)
