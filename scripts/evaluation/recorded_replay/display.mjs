import {readFileSync, writeFileSync} from 'node:fs';
import {join, resolve} from 'node:path';
import {pathToFileURL} from 'node:url';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
const source = resolve(process.argv[2]);
const fromProduct = name => import(pathToFileURL(join(source, 'frontend/workbench-v2', name)));
const {stagePlan} = await fromProduct('ui-model.mjs');
const {pickBox} = await fromProduct('ui-target-box.mjs');

const out = process.argv[3];
const read = name => readFileSync(join(out, name), 'utf8');
const docRaw = read('response.json');
const doc = JSON.parse(docRaw);
const cache = new Map(Object.entries(JSON.parse(read('boxes.json'))));
const sources = JSON.parse(read('inputs.json'));
const rgbPins = JSON.parse(read('rgb-pins.json'));
const git = (...args) => execFileSync('git', ['-C', source, ...args], {encoding: 'utf8'}).trim();
if (git('rev-parse', 'HEAD') !== sources.production_source_sha || git('status', '--porcelain', '--untracked-files=no')) {
  throw Error('Product source differs from prediction source');
}
const rows = [];
let lastCam = null;
for (let timestamp = 0; timestamp < sources.duration_us; timestamp += sources.interval_us) {
  const i = timestamp / sources.interval_us;
  const step = stagePlan(doc.single_view, timestamp);
  const selectedBox = step.kind === 'ON_CAMERA' ? pickBox(doc.sightings, cache, step.cam, timestamp) : null;
  const event = doc.association_audit.find(row => row.timestamp_us === timestamp && row.reason === 'DEMO_ASSOCIATION_HYPOTHESIS');
  rows.push({
    tick_index: i, timestamp_us: timestamp, active_camera_id: step.cam,
    locked_camera_id: step.observed ? step.cam : null,
    lock_state: step.kind, presentation_state: step.cam ? 'CURRENT_FRAME' : 'NO_FRAME',
    stale: false, frame_index: step.cam ? i : null,
    frame_rgb_file_sha256: step.cam ? rgbPins[step.cam][i] : null,
    detection_id: selectedBox?.observation_id ?? null, bbox_xyxy: selectedBox?.bbox_xyxy_px ?? null,
    source_frame_ref: selectedBox?.frame_ref ?? null, box_timestamp_us: selectedBox?.timestamp_us ?? null,
    box_camera_id: selectedBox?.camera_id ?? null,
    decision_reason: event?.reason ?? (step.observed && lastCam === null ? 'UNAMBIGUOUS_AUTO_SEED' : null),
    switch_reason: event?.link_kind ?? null, from_track_ref: event?.from_track_ref ?? null,
    to_track_ref: event?.to_track_ref ?? null, from_camera_id: event?.from_camera_id ?? null,
  });
  if (step.observed) lastCam = step.cam;
}
const trace = {
  schema_version: 'amidst-recorded-person-5hz-trace.v1',
  ...sources,
  response_output_sha256: doc.output_sha256,
  response_file_sha256: createHash('sha256').update(docRaw).digest('hex'),
  display_semantics: 'Production stagePlan and pickBox after the requested display frame has settled. Async image transport/transient stale was not exercised.',
  coordinate_convention: 'xyxy source PNG pixel coordinates, x right and y down',
  rows,
};
writeFileSync(join(out, 'trace.json'), JSON.stringify(trace, null, 2) + '\n', {flag: 'wx'});
