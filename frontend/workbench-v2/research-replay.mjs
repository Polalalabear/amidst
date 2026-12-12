const DECISION = {RULE_ONLY: 'Baseline', N1_JOINT: '追蹤器聯合判斷', UNKNOWN: '未知'};
const DISPLAY_STATE = {BOX: '有追蹤框', NO_BOX: '無追蹤框', NO_OUTPUT: '無追蹤輸出'};

export function matchesTick(value, scope, tick) {
  return value.case_id === scope.case_id && value.clock_id === scope.clock_id
    && value.tick === tick && value.time_us === tick * scope.tick_us;
}

export function boxPlacement(box, [width, height]) {
  if (!box) return null;
  const [x0, y0, x1, y1] = box;
  const left = Math.max(0, x0), top = Math.max(0, y0);
  const right = Math.min(width, x1), bottom = Math.min(height, y1);
  if (right <= left || bottom <= top) return null;
  return {left: `${100 * left / width}%`, top: `${100 * top / height}%`,
    width: `${100 * (right - left) / width}%`, height: `${100 * (bottom - top) / height}%`};
}

async function api(name, body) {
  const response = await fetch(`/api/${name}`, body === undefined ? {cache: 'no-store'} : {
    method: 'POST', cache: 'no-store', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body),
  });
  if (!response.ok) throw new Error('REPLAY_LOAD_FAILED');
  return response.json();
}

async function decodeFrame(frame) {
  if (frame?.status !== 'READY' || !/^data:image\/jpeg;base64,[A-Za-z0-9+/=]+$/.test(frame.data_url)) return null;
  const image = new Image();
  image.src = frame.data_url;
  try { await image.decode(); }
  catch { return null; }
  return image;
}

function mount(doc, scope, session) {
  const $ = id => doc.getElementById(id);
  const [variant, scrub, previous, next, play] = ['variant', 'tick', 'prev', 'next', 'play'].map($);
  let current = 0, request = 0, pending = false, timer = null;
  const seconds = tick => `${(tick * scope.tick_us / 1e6).toFixed(1)} s`;
  $('scope').textContent = `${scope.case_id} · ${scope.clock_id} · 5 Hz · 合成錄影 · 身分未確認`;
  const error = $('error');
  if (scope.openai !== 'READY') {
    error.textContent = '低延遲 OpenAI 逐格資料未就緒。可查看 N3-L。';
    error.hidden = false;
  }
  for (const [key, arm] of Object.entries(scope.arms)) {
    if (key !== 'b1') variant.add(new Option(arm.label, key));
  }
  variant.value = scope.arms['calibrated-tau0.2'] ? 'calibrated-tau0.2' : 'n3-l';
  scrub.max = scope.ticks - 1;
  for (const control of [variant, scrub, play]) control.disabled = false;

  const paintLane = (element, arm, row, decodedImage) => {
    element.querySelector('h2').textContent = arm.label;
    element.querySelector('.timing').textContent = arm.timing;
    element.querySelector('.state').textContent = row.camera ? (row.box ? '有追蹤框' : '無追蹤框') : '無追蹤輸出';
    element.querySelector('.camera').textContent = row.camera ?? '—';
    const image = element.querySelector('img'), overlay = element.querySelector('.box');
    const empty = element.querySelector('.absence');
    if (decodedImage) {
      decodedImage.alt = row.camera + ' 來源鏡頭';
      image.replaceWith(decodedImage);
    } else {
      image.hidden = true;
      image.removeAttribute('src');
    }
    empty.textContent = row.camera ? '來源畫面缺失' : '此格沒有追蹤輸出';
    empty.hidden = Boolean(decodedImage);
    const placement = decodedImage && boxPlacement(row.box, scope.size);
    overlay.hidden = !placement;
    if (placement) Object.assign(overlay.style, placement);
  };

  function showEvidence(value, key) {
    const list = $('receipt');
    list.replaceChildren();
    const rows = [['時間／格號', `${seconds(value.tick)} · ${value.tick}`], ['身分', '未確認'],
      ['RGB 索引 SHA-256', scope.rgb_index_sha256]];
    for (const kind of ['b1', key]) {
      const row = value.rows[kind], meta = scope.arms[kind];
      rows.push([meta.label, `${row.camera ?? '無鏡頭'} · ${DECISION[row.decision] ?? '未知'}`],
        ['逐格來源 SHA-256', meta.rows_sha256 ?? meta.source_sha256]);
      if (row.camera && value.frames[row.camera]?.status === 'READY') {
        rows.push(['來源畫面 SHA-256', value.frames[row.camera].source_sha256]);
      }
    }
    for (const [key, value] of rows) {
      const dt = doc.createElement('dt'), dd = doc.createElement('dd');
      dt.textContent = key;
      dd.textContent = value;
      list.append(dt, dd);
    }
  }

  function selectTick(tick) {
    pause();
    void seek(tick);
  }

  function showEvents() {
    const list = $('events');
    list.replaceChildren();
    const entries = ['b1', variant.value].flatMap(key => scope.arms[key].changes.map(change => ({...change, key})));
    for (const event of entries.sort((a, b) => a.tick - b.tick)) {
      const item = doc.createElement('li'), button = doc.createElement('button');
      button.type = 'button';
      button.dataset.eventTick = event.tick;
      button.dataset.arm = event.key;
      const state = DISPLAY_STATE[event.kind] ?? (event.camera ? '' : DISPLAY_STATE.NO_OUTPUT);
      const display = [event.camera, state].filter(Boolean).join(' · ');
      button.textContent = `${seconds(event.tick)} · ${scope.arms[event.key].label} · ${display}`;
      button.addEventListener('click', () => selectTick(event.tick));
      item.append(button);
      list.append(item);
    }
  }

  async function seek(tick) {
    const key = variant.value, id = ++request;
    pending = true;
    try {
      const value = await api('q_research_replay', {session_ref: session, case_id: scope.case_id, tick, variant: key});
      if (id !== request) return;
      if (!matchesTick(value, scope, tick) || !value.rows.b1 || !value.rows[key]) throw new Error('REPLAY_CLOCK');
      const lanes = [['baseline', 'b1'], ['comparison', key]];
      const images = await Promise.all(lanes.map(([, arm]) => decodeFrame(value.frames[value.rows[arm].camera])));
      if (id !== request) return;
      lanes.forEach(([id, arm], i) => {
        const lane = $(id);
        paintLane(lane, scope.arms[arm], value.rows[arm], images[i]);
        lane.dataset.tick = tick;
      });
      current = value.tick;
      $('time').textContent = seconds(current);
      $('time').dataset.tick = current;
      scrub.value = current;
      previous.disabled = current === 0;
      next.disabled = current === scope.ticks - 1;
      if (error.dataset.kind === 'runtime') error.hidden = true;
      showEvidence(value, key);
    } catch {
      if (id !== request) return;
      pause();
      error.dataset.kind = 'runtime';
      error.textContent = '無法核對此格的來源，畫面保留上一格。';
      error.hidden = false;
    } finally {
      if (id === request) pending = false;
    }
  }

  function pause() {
    if (timer !== null) clearInterval(timer);
    timer = null;
    play.textContent = '播放';
  }

  play.addEventListener('click', () => {
    if (timer !== null) return pause();
    if (current >= scope.ticks - 1) void seek(0);
    play.textContent = '暫停';
    timer = setInterval(() => {
      if (pending) return;
      if (current >= scope.ticks - 1) pause();
      else void seek(current + 1);
    }, scope.tick_us / 1000);
  });
  scrub.addEventListener('input', () => selectTick(Number(scrub.value)));
  previous.addEventListener('click', () => selectTick(current - 1));
  next.addEventListener('click', () => selectTick(current + 1));
  variant.addEventListener('change', () => { showEvents(); selectTick(current); });
  showEvents();
  void seek(0);
}

async function start(doc) {
  try {
    const bootstrap = await api('q_bootstrap');
    if (!bootstrap.research_replay) throw new Error('REPLAY_DISABLED');
    const {session_ref: session} = await api('session', {role: 'demo'});
    mount(doc, bootstrap.research_replay, session);
  } catch {
    const error = doc.getElementById('error');
    error.textContent = '這個工作台的研究重播未啟用。';
    error.hidden = false;
    doc.getElementById('scope').textContent = '資料未就緒';
  }
}

if (typeof document !== 'undefined') void start(document);
