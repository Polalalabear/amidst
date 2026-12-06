import assert from 'node:assert/strict';
import { writeFile } from 'node:fs/promises';
import { pathToFileURL } from 'node:url';
import { ownedRuntime } from '../core-preview/owned-runtime.mjs';
import { headlessMode } from '../../../scripts/browser_options.mjs';

const { chromium } = await import(pathToFileURL(process.env.PLAYWRIGHT_CORE_MODULE ?? ownedRuntime().playwrightModule).href);

const root = process.env.UI_QA_OUTPUT;
const base = new URL('/workbench-v2/', process.env.UI_QA_BASE_URL).href;
assert.ok(root, 'UI_QA_OUTPUT must be set');
const browser = await chromium.launch({headless:headlessMode(), executablePath:process.env.CHROME_EXECUTABLE ?? '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'});
const page = await browser.newPage({viewport:{width:1440,height:900}});
const errors = [];
let checks = 0;
page.on('pageerror', error => errors.push(error.message));
const must = (b, label) => { assert.ok(b, label); checks++; };
const response = endpoint => page.waitForResponse(r => r.url().endsWith('/api/' + endpoint) && r.request().method() === 'POST');
const open = async (run, screen) => {
  await page.goto(base + '?run=' + run + '&screen=' + screen);
  await page.locator('#ui-q-' + (screen === 'case2' ? 'track' : 'search')).waitFor({state:'visible'});
  await page.waitForFunction(()=>Boolean(document.querySelector('#ui-run-select')?.value));
};
const spotlight = async text => {
  await page.keyboard.press('Control+k');
  await page.locator('#nl-spot-input').fill(text);
};
try {
  await open('B-05','case2');
  let waiting = response('q_core_track');
  await page.locator('#ui-q-track [data-role=classes] [data-value=person]').click();
  await page.locator('#ui-track-submit').click();
  const original = await (await waiting).json();
  await page.locator('#ui-play').waitFor();
  if ((await page.locator('#ui-play').textContent()).includes('❚')) await page.locator('#ui-play').click();
  const first = original.single_view.find(s=>s.kind==='ON_CAMERA').range_us[0];
  must(Number(await page.locator('#ui-scrub').inputValue()) < first, 'plays before the first lock');
  must((await page.locator('.ui-track-title').textContent()).includes('尚未鎖定'), 'pre-lock uses lock terminology');
  await page.locator('#ui-jump-first').click();
  must(Number(await page.locator('#ui-scrub').inputValue())===first, 'jump is explicit');

  for (const scene of ['A4-1-8CAM','B4-1-8CAM']) {
    await open(scene,'case2');
    const feature = page.locator('#ui-q-track [data-role=classes]');
    const toggle = feature.getByRole('button',{name:/其他類別/});
    await toggle.waitFor({state:'visible'});
    must(await feature.locator('button[data-value]:visible').count()===1, scene+' has one top-level class');
    must(await feature.locator('[data-value=person]').isVisible(), scene+' exposes person');
    await toggle.click();
    must(await feature.locator('button[data-value]:visible').count()>1, scene+' shows other classes on request');
  }

  await open('B-05','case1');
  await spotlight('13:00:00~13:00:10 找人');
  await page.waitForFunction(()=>document.querySelector('#nl-spot-status')?.textContent.includes('13:00:08'));
  must((await page.locator('#nl-spot-status').textContent()).includes('13:00:10'), 'notice shows requested end and data end');
  const overlap = page.getByRole('button',{name:'搜尋可用時段'});
  must(await overlap.isVisible(), 'overlap is opt-in');
  waiting = response('q_core_search');
  await overlap.click();
  const partial = await waiting;
  must(partial.ok()&&partial.request().postDataJSON().time.wall_range[1].includes('13:00:08'),'search uses permitted intersection');

  await open('B4-1','case2');
  await spotlight('14:10:20～14:10:35 追蹤紅衣的人');
  await page.locator('#nl-spot-results [data-kind=track]').waitFor();
  const useAPI=process.env.RECORDED_NL_VERIFY_API === '1';
  if(useAPI) await page.getByRole('combobox',{name:'自然語言解析方式'}).selectOption('API');
  const paid = useAPI ? page.waitForResponse(r => r.url().endsWith('/api/nl_query_parse') && r.request().postDataJSON()?.mode === 'API') : null;
  waiting = response('q_core_track');
  await page.locator('#nl-spot-input').press('Enter');
  if (paid) {
    const doc=await (await paid).json();
    await writeFile(root+'/real-browser-parse.json',JSON.stringify(doc,null,2)+'\n');
    must(doc.parser==='API' && doc.target.includes('red'), 'real API preserves the explicit red filter');
    must(JSON.stringify(doc.time)===JSON.stringify({end:35,start:20}), 'OpenAI parse uses the run clock');
  }
  const execution=await waiting;
  const track=await execution.json();
  must(execution.ok() && execution.request().postDataJSON().feature.color_label==='red','red colour reaches recorded route');
  must(track.resolved_time.source_range_us[0]===20e6 && track.resolved_time.source_range_us[1]===35e6,'tracking starts inside the requested window');
  // Issue #827: the preview and executed query share the selected event clock.
  await open('A4-1-8CAM','case1');
  await spotlight('下午兩點 紅衣人');
  const timeChip = page.locator('#nl-spot-chips [data-kind=time]');
  await timeChip.waitFor();
  must(await timeChip.textContent()==='14:00:00 – 14:00:01','Chinese PM time is previewed on the event clock');
  const detail = await page.locator('#nl-spot-results .nl-spot-result-detail').allTextContents();
  must(detail.length===2 && detail.every(text=>text.includes('14:00:00 – 14:00:01')),'both action rows share the event time');
  await page.screenshot({path:root+'/spotlight-event-time.png'});
  waiting = response('q_core_search');
  const firstFrame = response('q_frames');
  await page.locator('#nl-spot-input').press('Enter');
  const search = await (await waiting).json();
  const firstHit = Math.min(...search.hits.filter(h=>h.target_observed).map(h=>h.source_range_us[0]));
  const wallFrame = (await firstFrame).request().postDataJSON();
  await page.locator('#ui-v1[data-screen=case3] .mr-tile img').first().waitFor();
  must(Number.isFinite(firstHit) && wallFrame.timestamp_us===firstHit &&
    wallFrame.run_id===search.resolved_scope.run_id, 'the current event opens and starts on the first matching frame');
  must((await page.locator('#ui-wall-play').textContent()).includes('❚'), 'matched footage starts playing');
  await page.screenshot({path:root+'/spotlight-search-playback.png'});

  await open('A4-1-8CAM','case1');
  const noMatch = '14:00:00 到 14:00:05 找長頸鹿';
  await spotlight(noMatch);
  await page.locator('#nl-spot-results [data-kind=search]').waitFor();
  waiting = response('q_core_search');
  await page.locator('#nl-spot-results [data-kind=search]').click();
  const miss = await (await waiting).json();
  await page.waitForFunction(()=>document.querySelector('#nl-spot-status')?.textContent.includes('沒有符合條件的結果'));
  must(miss.hits.length===0,'in-range search with no matching feature returns no hits');
  must(await page.locator('#nl-spot-input').inputValue()===noMatch &&
    await page.locator('#nl-spot-input').evaluate(input=>document.activeElement===input),
  'no-match notification keeps the sentence and returns keyboard focus');
  await page.screenshot({path:root+'/spotlight-no-match.png'});

  await open('B4-1-8CAM','case1');
  await spotlight('下午兩點 紅衣人');
  await page.waitForFunction(()=>document.querySelector('#nl-spot-status')?.textContent.includes('查詢 14:00:00'));
  let sentSearch = 0;
  const countSearch = req => { if (req.url().endsWith('/api/q_core_search')) sentSearch++; };
  page.on('request',countSearch);
  waiting = response('nl_query_parse');
  await page.locator('#nl-spot-input').press('Enter');
  const outside = await (await waiting).json();
  await page.waitForFunction(()=>document.querySelector('#nl-spot-status')?.textContent.includes('查詢 14:00:00'));
  must(outside.error_code==='OUT_OF_RANGE' && sentSearch===0 &&
    (await page.locator('#nl-spot-status').textContent()).includes('此段錄影沒有涵蓋查詢時間'),
  'out-of-range time in the current event notifies without running the search');
  must(await page.locator('#nl-spot-input').evaluate(input=>document.activeElement===input),
    'out-of-range keeps focus in search');
  await page.screenshot({path:root+'/spotlight-out-of-range.png'});
  page.off('request',countSearch);

  await open('B4-1-8CAM','case2');
  await spotlight('14:10:00 到 14:10:10 追蹤紅衣的人');
  await page.locator('#nl-spot-results [data-kind=track]').waitFor();
  waiting = response('q_core_track');
  await page.locator('#nl-spot-input').press('Enter');
  const matchedTrack = await (await waiting).json();
  const match = matchedTrack.single_view.find(row=>row.kind==='ON_CAMERA');
  await page.waitForFunction(firstUs=>Number(document.querySelector('#ui-scrub')?.value)>=firstUs &&
    document.querySelector('#ui-play')?.textContent.includes('❚'),match.range_us[0]);
  must(matchedTrack.identity_verdict==='UNCONFIRMED','tracking plays from the first observed, unconfirmed match');
  await page.screenshot({path:root+'/spotlight-track-playback.png'});
  must(errors.length===0,'no page errors');
  await writeFile(root+'/browser-checks.json',JSON.stringify({checks,errors,realAPI:useAPI},null,2)+'\n');
  console.log('BROWSER',checks,'checks passed');
} finally {
  await browser.close();
}
