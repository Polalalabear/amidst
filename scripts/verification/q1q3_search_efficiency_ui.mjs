// Offline measurement of the Workbench V2 Spotlight and form model.
import {readFileSync} from 'node:fs';

import {
  buildCoreSearchRequest, buildCoreTrackRequest,
} from '../../frontend/workbench-v2/core-search-track-model.mjs';
import {
  createSpotlight, planFromParse, spotlightPlaybackStart,
} from '../../frontend/workbench-v2/nl-spotlight-model.mjs';
import {
  recordingWindow, trackWindow, validateSearchForm, validateTrackForm, wallClockText,
} from '../../frontend/workbench-v2/ui-model.mjs';

function buildRequest(run, kind, form) {
  const menus = {
    regions: run.region_graph.regions.map(region => ({value: region.region_id})),
    classes: run.supported_classes.class_labels,
    colors: run.supported_classes.color_vocabulary.labels,
  };
  const validation = kind === 'track' ? validateTrackForm(form) : validateSearchForm(form);
  if (!validation.ok) throw new Error(validation.code);
  if (kind === 'search') return buildCoreSearchRequest(run, null, form, menus);

  const window = trackWindow(form.start, form.end, run.clock_mapping);
  if (!window.ok) throw new Error(window.code);
  return buildCoreTrackRequest(run, null, {...form, start: window.start, end: window.end}, menus, 0);
}

async function toSpotlightRequest(run, parsed) {
  let plan = null;
  let request = null;
  const spotlight = createSpotlight({
    parseFinal: async () => ({parse: parsed, parser: 'RULES'}),
    apply: (parse, _result, {kind}) => {
      plan = planFromParse(parse, run, null, kind);
      // applyParsedQuery in ui-shell.mjs. Model a fresh query form with its
      // initial empty feature. No DOM, network, prior selections, or playback.
      const window = plan.start && plan.end ? plan : !parse.time ? recordingWindow(run.clock_mapping) : null;
      if (!window) throw new Error('CLOCK_MAPPING_MISSING');
      const classLabel = plan.classLabel || (parse.time && !plan.regionIds.length ? 'person' : '');
      request = buildRequest(run, plan.kind, {
        start: window.start,
        end: window.end,
        regionIds: plan.regionIds,
        classLabel,
        colorLabel: plan.colorLabel,
      });
    },
    schedule: () => {}, // The final Enter path does not require a debounce preview.
  });
  spotlight.open();
  spotlight.setText('offline fixed parse');
  const ok = await spotlight.submit();
  return {plan, request, error: ok ? null : spotlight.state.error};
}

function toStructuredRequest(run, intent) {
  const [start, end] = intent.window_us.map(us => wallClockText(run.clock_mapping, us, {fractional: true}));
  return buildRequest(run, intent.kind, {
    start, end,
    regionIds: intent.region_ids,
    classLabel: intent.class_label ?? '',
    colorLabel: intent.color ?? '',
  });
}

const {action, run, parsed, intent, kind, response} = JSON.parse(readFileSync(0, 'utf8'));
if (action === 'project') {
  const spotlight = parsed ? await toSpotlightRequest(run, parsed) : null;
  const structured = intent ? toStructuredRequest(run, intent) : null;
  process.stdout.write(JSON.stringify({spotlight, structured}));
} else if (action === 'playback') {
  const startUs = spotlightPlaybackStart(kind, response);
  process.stdout.write(JSON.stringify({start_us: startUs}));
} else {
  throw new Error('UNKNOWN_EVALUATION_ACTION');
}
