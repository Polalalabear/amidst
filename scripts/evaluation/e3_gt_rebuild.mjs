// #845 / D451 §7.7: rebuild the 16 E3 evaluation-only GT sidecars that the D448 cleanup deleted. SCORING SIDE ONLY: nothing that
// infers, ranks or reconstructs reads these files. Positions come from replaying the repo's E3 routes through the same crowd
// simulation; visibility and boxes from the same groundTruthVisible / projectBox. No rendering, detector, model or API call.
// The rebuilt files are NOT the pinned originals (those carried wall-clock capture times) and say so in their provenance.
//
//   node scripts/evaluation/e3_gt_rebuild.mjs OUT ASSETS E6_ROOT
//
// OUT must not hold gt-boxes yet. ASSETS = local/data/live-assets-20261115 (only cameras.three.json is read). E6_ROOT =
// local/evidence/e6-formal-20261127, whose surviving originals are the control. Needs three
// (npm ci --prefix frontend/live-mode). Nothing is written unless every check passes. Output has no timestamps.
import fs from 'node:fs';
import path from 'node:path';
import {execFileSync} from 'node:child_process';
import {ROOT, read, sha, setup, generate} from './e3_cases/generate.mjs';
import {E3_ROUTES} from './e3_cases/routes.mjs';
import {REAPPEARANCE_ROUTES} from './e3_cases/reappearance_routes.mjs';
import {loadE6} from './e3_cases/e6_routes.mjs';
import {createCrowd} from '../../frontend/live-mode/src/crowd.mjs';
import {createPlayback} from '../../frontend/live-mode/src/recording.mjs';
import {groundTruthVisible} from '../../frontend/live-mode/src/world.mjs';
import {projectBox} from '../../frontend/live-mode/src/person.mjs';

export const KIND = 'REBUILT_NOT_PINNED_ORIGINAL';
const STRIDE = 4;                 // 20 Hz simulation, 5 fps capture
const FLOAT_TOLERANCE = 1e-9;     // control only: browser vs Node V8 may differ in the last bit
const CATALOGS = ['configs/evaluation/e3_live_cases_v1.json', 'configs/evaluation/e3_reappearances_v1.json'];
const E6_FROZEN = 'configs/evaluation/e6_scenarios_frozen_v1.json';
const INPUTS = ['scripts/evaluation/e3_gt_rebuild.mjs', 'scripts/evaluation/e3_cases/generate.mjs',
  'scripts/evaluation/e3_cases/routes.mjs', 'scripts/evaluation/e3_cases/reappearance_routes.mjs',
  'scripts/evaluation/e3_cases/e6_routes.mjs', 'frontend/live-mode/src/crowd.mjs', 'frontend/live-mode/src/recording.mjs',
  'frontend/live-mode/src/script_operator.mjs', 'frontend/live-mode/src/sim.mjs', 'frontend/live-mode/src/world.mjs',
  'frontend/live-mode/src/person.mjs', 'frontend/live-mode/src/n6.mjs',
  'docs/evaluation/R004_A4B4_SCENARIO_V2_3_4ACTOR_DRAFT.json', 'docs/evaluation/R004_SCENE_GEOMETRY_2D_V1.json',
  'configs/evaluation/e6_routes_v1.json', E6_FROZEN, ...CATALOGS];

const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
const fileSha = p => sha(fs.readFileSync(p));

async function captureRows(route, caseId, env) {
  const {runs, world, cams} = env;
  const {data} = await generate(route, caseId, env);
  const run = route.run ?? runs.find(r => r.run_id === route.run_id + '-v2-4actor');
  const crowd = createCrowd(run, {actorId: 'T', segments: world.segments});
  const playback = createPlayback(data, crowd, data.bindings);   // verifies source bindings and every recorded state
  const rows = [], logical = [];   // logical = record.mjs's replay record (every actor, capture clock tick * 200 ms)
  const take = s => {
    if (s.tick % STRIDE) return;
    const tick = s.tick / STRIDE;
    const actors = s.actors.map(a => ({id: a.actor_id, present: a.present, xy: a.present ? [a.x, a.y] : null,
      gt_visible: a.present ? groundTruthVisible(cams, world.blockers, world.root, a.x, a.y) : []}));
    const pauses = key => Object.fromEntries(s.actors.filter(a => !a.is_player).map(a => [a.actor_id, a[key]]));
    logical.push({tick, t_sim: s.t_sim, t_infer_capture_ms: tick * 200, actors, pause_total_i: pauses('pause_total_i'),
      pause_player_i: pauses('pause_player_i'), pause_script_i: pauses('pause_script_i'), active_passes: s.active_passes,
      forced_pairs: s.forced_pairs});
    rows.push({tick, t_sim: tick / 5, actors: actors.map(a => ({...a, gt_boxes: Object.fromEntries(a.gt_visible.map(
      c => [c, projectBox(cams[c].camera, world.root, a.xy[0], a.xy[1], 320, 180)]))}))});
  };
  take(crowd.snapshot());
  while (!playback.done) take(playback.step());
  return {rows, data, logicalSha: sha(JSON.stringify(logical))};
}

// Frozen catalog facts (all fixed before any E3 group ran): decision / diagnostic camera sets, blind gaps and durations.
function catalogCheck(c, rows) {
  const visible = t => rows[t]?.actors.find(a => a.id === 'T')?.gt_visible;
  const bad = [];
  let checked = 0;
  const expect = (ok, what) => { checked++; if (!ok) bad.push(what); };
  expect(rows.length - 1 === Math.round(c.duration_s * 5), `duration ${rows.length - 1}`);
  for (const p of [...c.decision_points, ...(c.diagnostic_events ?? [])]) {
    expect(same(visible(p.tick), p.cameras), `point ${p.type}@${p.tick}`);
    if (p.return_tick !== undefined) {
      expect(same(visible(p.last_visible_tick), p.from_cameras), `from@${p.last_visible_tick}`);
      expect(same(visible(p.return_tick), p.to_cameras), `to@${p.return_tick}`);
      for (let t = p.gap_start_tick; t < p.return_tick; t++) expect(visible(t)?.length === 0, `blind@${t}`);
    }
  }
  for (const g of c.metrics?.gaps ?? []) {
    for (let t = g.start_tick; t < g.end_tick; t++) expect(visible(t)?.length === 0, `gap@${t}`);
    expect(visible(g.end_tick)?.length > 0, `gap_end@${g.end_tick}`);
  }
  return {case_id: c.case_id, checked, mismatched: bad.length, first_mismatches: bad.slice(0, 5)};
}

function controlCheck(frozen, rows) {
  const out = {ticks_original: frozen.ticks.length, ticks_rebuilt: rows.length, identity_or_visibility_mismatches: 0,
    numeric_values_differing: 0, max_abs_difference: 0, exact: false};
  out.exact = same(frozen.ticks.map(t => ({tick: t.tick, actors: t.actors})), rows.map(t => ({tick: t.tick, actors: t.actors})));
  frozen.ticks.forEach((t, k) => t.actors.forEach((a, j) => {
    const b = rows[k]?.actors[j];
    if (!b || rows[k].tick !== t.tick || a.id !== b.id || a.present !== b.present || !same(a.gt_visible, b.gt_visible)) {
      out.identity_or_visibility_mismatches++;
      return;
    }
    const numbers = x => [...(x.xy ?? []), ...a.gt_visible.flatMap(c => x.gt_boxes[c])];
    const mine = numbers(b);
    numbers(a).forEach((v, i) => {
      const d = Math.abs(v - mine[i]);
      if (d !== 0) { out.numeric_values_differing++; out.max_abs_difference = Math.max(out.max_abs_difference, d); }
    });
  }));
  return out;
}

async function main() {
  const [outArg, assets, e6Root] = process.argv.slice(2);
  if (!outArg || !assets || !e6Root) throw new Error('usage: e3_gt_rebuild.mjs OUT ASSETS E6_ROOT');
  const out = path.resolve(outArg);
  if (fs.existsSync(path.join(out, 'gt-boxes'))) throw new Error('OUT_EXISTS');
  const env = setup(assets);

  const control = {}, e6 = loadE6(), pins = Object.fromEntries(read(path.join(ROOT, E6_FROZEN)).formal_cases.map(c => [c.case_id, c.gt_sha256]));
  const recorded = Object.fromEntries(read(path.join(e6Root, 'browser-replay.json')).map(r => [r.case_id, r.replays[0].logical_sha256]));
  for (const [id, pin] of Object.entries(pins)) {
    const file = path.join(e6Root, 'gt-boxes', `${id}.a-log.json`);
    if (fileSha(file) !== pin) throw new Error(`E6_ORIGINAL_PIN_MISMATCH ${id}`);
    const replay = await captureRows(e6.routes[id], id, env);
    const result = {...controlCheck(read(file), replay.rows), logical_replay_sha_match: replay.logicalSha === recorded[id]};
    if (result.ticks_original !== result.ticks_rebuilt || result.identity_or_visibility_mismatches
        || result.max_abs_difference > FLOAT_TOLERANCE) throw new Error(`E6_CONTROL_FAILED ${id} ${JSON.stringify(result)}`);
    control[id] = result;
  }

  const catalog = CATALOGS.flatMap(p => read(path.join(ROOT, p)).cases), checks = [], files = [];
  const routes = {...E3_ROUTES, ...REAPPEARANCE_ROUTES};
  if (!same(catalog.map(c => c.case_id).sort(), Object.keys(routes).sort())) throw new Error('E3_CASE_SET_MISMATCH');
  for (const c of catalog) {
    const id = c.case_id, {rows, data, logicalSha} = await captureRows(routes[id], id, env);
    // Only the reappearance catalog froze a hash of the whole replay; a bit-exact match covers every actor at every tick.
    const check = {...catalogCheck(c, rows),
      logical_replay_sha_match: c.replay_logical_sha256 ? logicalSha === c.replay_logical_sha256 : null};
    if (check.mismatched) throw new Error(`E3_CATALOG_CHECK_FAILED ${JSON.stringify(check)}`);
    checks.push(check);
    files.push([`gt-boxes/${id}.a-log.json`, JSON.stringify({schema_version: 'live-ab.a-log.v1', actor_id: 'T', run_id: data.run_id, case_id: id,
      ticks: rows, provenance: {role: 'EVALUATION_ONLY', kind: KIND, rebuilt_by: 'scripts/evaluation/e3_gt_rebuild.mjs',
        original_pinned_gt_sha256: c.gt_sha256, visibility: 'THREE_BODY_POINT_RAYS_STATIC_WALLS_NOT_ACTOR_OCCLUSION',
        gt_box_kind: 'EXISTING_PROJECTBOX_0_5_X_0_5_X_1_75_M_PROXY_NOT_PIXEL_MASK', image_size_px: [320, 180],
        identity_verdict: 'UNCONFIRMED', physical_verdict: 'UNKNOWN'}})]);
  }

  const sourcePins = Object.fromEntries(Object.entries(read(path.join(ROOT, CATALOGS[0])).source_files).map(([name, pin]) => {
    const file = [path.join(ROOT, name), path.join(assets, name)].find(p => fs.existsSync(p));
    return [name, {pinned_sha256: pin.sha256, current_sha256: file ? fileSha(file) : null, match: !!file && fileSha(file) === pin.sha256}];
  }));
  const verify = {e6_control: {cases: control, exact_cases: Object.values(control).filter(r => r.exact).length,
    total_cases: Object.keys(control).length, max_abs_difference: Math.max(...Object.values(control).map(r => r.max_abs_difference)),
    logical_replay_sha_matches: Object.values(control).filter(r => r.logical_replay_sha_match).length},
    e3_catalog: {cases: checks, checked: checks.reduce((n, c) => n + c.checked, 0), mismatched: 0,
      logical_replay_sha_matched_cases: checks.filter(c => c.logical_replay_sha_match).map(c => c.case_id)}, e3_source_pins: sourcePins};
  files.push(['VERIFY.json', JSON.stringify(verify, null, 1) + '\n']);
  const git = (...args) => execFileSync('git', ['-C', ROOT, ...args], {encoding: 'utf8'}).trim();
  const manifest = {schema_version: 'amidst.e3-gt-rebuild.v1', kind: KIND, identity: 'UNCONFIRMED',
    command: 'node scripts/evaluation/e3_gt_rebuild.mjs local/evidence/e3-gt-rebuilt-20261130 local/data/live-assets-20261115 local/evidence/e6-formal-20261127',
    repo_commit: git('rev-parse', 'HEAD'), tracked_files_clean: git('status', '--porcelain', '--untracked-files=no') === '',
    node: process.version, three: read(path.join(ROOT, 'frontend/live-mode/node_modules/three/package.json')).version,
    inputs: Object.fromEntries(INPUTS.map(p => [p, fileSha(path.join(ROOT, p))])),
    assets: {'local/data/live-assets-20261115/cameras.three.json': fileSha(path.join(assets, 'cameras.three.json'))},
    e6_original_pins_verified: Object.keys(control).length,
    outputs: files.map(([name, text]) => ({path: name, bytes: Buffer.byteLength(text), sha256: sha(text)}))};
  files.push(['MANIFEST.json', JSON.stringify(manifest, null, 1) + '\n']);
  fs.mkdirSync(path.join(out, 'gt-boxes'), {recursive: true});
  for (const [name, text] of files) fs.writeFileSync(path.join(out, name), text, {flag: 'wx'});
  fs.writeFileSync(path.join(out, 'SHA256SUMS'), files.map(([name, text]) => `${sha(text)}  ${name}\n`).sort((a, b) => (a.slice(66) < b.slice(66) ? -1 : 1)).join(''), {flag: 'wx'});
  console.log(JSON.stringify({written: files.length + 1, e6_exact: verify.e6_control.exact_cases, e6_total: verify.e6_control.total_cases,
    e6_max_abs_difference: verify.e6_control.max_abs_difference, e6_logical_sha_matches: verify.e6_control.logical_replay_sha_matches,
    e3_cases: checks.length, e3_facts_checked: verify.e3_catalog.checked,
    e3_logical_sha_matched: verify.e3_catalog.logical_replay_sha_matched_cases,
    manifest_sha256: sha(files.at(-1)[1])}));
}

await main();
