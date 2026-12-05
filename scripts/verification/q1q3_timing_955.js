"use strict";

const STEP = 200_000;
const LIMIT_MS = 120_000;
const PROTECTED_PORTS = new Set(["8785", "8791", "8795", "8796"]);
const CAMERAS = [
  "CAM_BRANCH", "CAM_ENTRY", "CAM_EXT_CAR", "CAM_EXT_CLEAR",
  "CAM_R101_IN", "CAM_W1", "CAM_W2", "CAM_WIDE",
];
const SAFE_MANIFEST_SHA = "0900d151e4e3360741f51d47f3d1a532db31e69818d1c8b1a325495a48bd413d";
const TASKS = {
  A3: {
    label: "A4-1-8CAM", run_id: "r004-4actor-natural-walk-eightcam-20261114-a4-1",
    text: "找紅衣的人 14:00:10 到 14:00:20", window_us: [10_000_000, 20_000_000],
  },
  B1: {
    label: "B4-1-8CAM", run_id: "r004-4actor-natural-walk-eightcam-20261114-b4-1",
    text: "找紅衣的人 14:10:00 到 14:10:10", window_us: [0, 10_000_000],
  },
};
const ORDERS = {
  "1": [["A3", "manual"], ["B1", "assisted"]],
  "2": [["A3", "assisted"], ["B1", "manual"]],
  "3": [["B1", "manual"], ["A3", "assisted"]],
  "4": [["B1", "assisted"], ["A3", "manual"]],
};

function taskEntryPath(task) {
  const query = new URLSearchParams({run: task.run_id, screen: "case1"});
  return `/workbench-v2/?${query}`;
}

function workbenchUrl(value) {
  const url = new URL(value);
  const local = ["localhost", "127.0.0.1", "[::1]"].includes(url.hostname);
  const params = url.searchParams;
  const taskEntry = ["/workbench-v2", "/workbench-v2/"].includes(url.pathname) &&
    params.size === 2 && params.get("screen") === "case1" &&
    Object.values(TASKS).some(task => task.run_id === params.get("run"));
  if (!local || !["http:", "https:"].includes(url.protocol) || !url.port ||
      PROTECTED_PORTS.has(url.port) || url.username || url.password || url.hash ||
      (url.search && !taskEntry) ||
      !["/", "/workbench-v2", "/workbench-v2/"].includes(url.pathname)) {
    throw new Error("請輸入獨立 loopback 候選位址與埠號，避免使用正式 Demo 埠。");
  }
  url.hostname = "127.0.0.1";
  return new URL("/workbench-v2/", url).href;
}

function evidencePoint(cameraId, seconds, task) {
  const sample = Math.round(seconds * 5);
  if (!CAMERAS.includes(cameraId) || !Number.isFinite(seconds) ||
      Math.abs(seconds * 5 - sample) > 1e-8) return null;
  const stamp = sample * STEP;
  if (stamp < task.window_us[0] || stamp >= task.window_us[1]) return null;
  return {camera_id: cameraId, source_time_us: stamp};
}

function newRecord(meta, now) {
  const order = ORDERS[meta.group];
  if (!order) throw new Error("INVALID_GROUP");
  const attempts = [];
  let started = null;
  let checkedScope = null;
  return {
    current: () => order[attempts.length] ?? null,
    running: () => started !== null,
    start(scope = null) {
      if (started !== null || !this.current()) return false;
      checkedScope = scope;
      started = now();
      return true;
    },
    remainingMs() { return started === null ? LIMIT_MS : Math.max(0, LIMIT_MS - (now() - started)); },
    finish(outcome, evidence = null) {
      if (started === null) return null;
      const [taskId, mode] = this.current();
      const task = TASKS[taskId];
      const elapsed = Math.max(0, now() - started);
      if (elapsed >= LIMIT_MS) {
        outcome = "timeout";
        evidence = null;
      } else if (outcome === "timeout") {
        return null;
      }
      if (!["evidence", "not_found", "timeout", "technical_invalid"].includes(outcome)) return null;
      if (outcome === "evidence" &&
          (!evidence || !evidencePoint(evidence.camera_id, evidence.source_time_us / 1e6, task))) {
        return null;
      }
      const row = {
        task_id: taskId, condition: mode, order: attempts.length + 1,
        run_id: task.run_id, window_us: task.window_us, workbench_entry: taskEntryPath(task),
        preflight: checkedScope,
        elapsed_ms: Math.round(Math.min(LIMIT_MS, elapsed)),
        outcome, evidence: outcome === "evidence" ? evidence : null,
      };
      attempts.push(row);
      started = null;
      return row;
    },
    report() {
      return {
        schema_version: "amidst.q1q3-human-timing.v1", timing_protocol: "M955-v1",
        safe_manifest_sha256: SAFE_MANIFEST_SHA, ...meta,
        limit_ms: LIMIT_MS, attempts: [...attempts],
      };
    },
  };
}

function mount(doc) {
  const byId = id => doc.getElementById(id);
  const status = byId("status");
  let record;
  let candidateUrl;
  let timer;
  const supplied = new URLSearchParams(location.search);
  byId("base").value = supplied.get("candidate") ?? "";
  byId("commit").value = supplied.get("commit") ?? "";
  for (const camera of CAMERAS) byId("camera").add(new Option(camera, camera));

  function progress() {
    byId("active").hidden = true;
    byId("ready").hidden = !record.current();
    byId("finish").hidden = Boolean(record.current());
    if (record.current()) {
      byId("preflight").reset();
      const [id] = record.current();
      const task = TASKS[id];
      byId("workbench").href = new URL(taskEntryPath(task), candidateUrl).href;
      byId("next").textContent = `準備第 ${record.report().attempts.length + 1} 題（${task.label}）。`;
    }
  }

  byId("configure").addEventListener("submit", event => {
    event.preventDefault();
    try {
      const url = workbenchUrl(byId("base").value);
      const commit = byId("commit").value.trim();
      if (!/^[0-9a-f]{40}$/.test(commit)) throw new Error("請輸入完整候選 Git SHA。");
      const random = new Uint8Array(8);
      crypto.getRandomValues(random);
      const participantId = Array.from(random, byte => byte.toString(16).padStart(2, "0")).join("");
      record = newRecord({
        participant_id: participantId, group: byId("group").value,
        workbench_url: url, candidate_commit: commit,
      }, () => performance.now());
      candidateUrl = url;
      byId("setup").hidden = true;
      status.textContent = "";
      progress();
    } catch (error) {
      status.textContent = error.message;
    }
  });

  function stop(outcome, evidence) {
    const result = record.finish(outcome, evidence);
    if (!result) return;
    clearInterval(timer);
    status.textContent = {
      timeout: "已達時限。",
      technical_invalid: "已記錄技術中斷。",
      evidence: "已記錄畫面。",
      not_found: "已記錄找不到。",
    }[result.outcome];
    progress();
  }

  function tick() {
    const remain = record.remainingMs();
    byId("remaining").value = Math.ceil(remain / 1000);
    if (remain === 0) stop("timeout");
  }

  byId("preflight").addEventListener("submit", async event => {
    event.preventDefault();
    const [id, mode] = record.current();
    const task = TASKS[id];
    const selected = byId("observed-run").value;
    const observedClock = byId("observed-clock").value.trim();
    if (selected !== id) {
      status.textContent = "工作台目前選的錄影與本題不符，請重新開啟本題入口再核對。";
      return;
    }
    byId("start").disabled = true;
    let scope;
    try {
      const response = await fetch(`/preflight/${id}`, {cache: "no-store"});
      if (!response.ok) throw new Error("助手無法驗證候選版本或錄影時鐘。");
      scope = await response.json();
      if (new URL(candidateUrl).origin !== scope.candidate_origin ||
          record.report().candidate_commit !== scope.candidate_commit ||
          scope.run_id !== task.run_id || observedClock !== scope.clock_start) {
        throw new Error("候選位址、版本或工作台錄影起點不符。");
      }
      scope.observed_run_id = TASKS[selected].run_id;
      scope.observed_clock_start = observedClock;
    } catch (error) {
      status.textContent = error.message;
      return;
    } finally {
      byId("start").disabled = false;
    }
    if (!record.start(scope)) return;
    byId("ready").hidden = true;
    byId("active").hidden = false;
    byId("source").value = "";
    byId("camera").selectedIndex = 0;
    status.textContent = "";
    byId("prompt").textContent = `${task.label}　${task.text}`;
    byId("rule").textContent = (mode === "manual"
      ? "手動組。只用「查看」逐鏡瀏覽，不使用查找或追蹤。"
      : "輔助組。可從 Spotlight 送出上方原句，再用結果回看畫面。") +
      `兩組皆限錄影起點後 ${task.window_us[0] / 1e6} 秒至 ${task.window_us[1] / 1e6} 秒（不含尾端）。`;
    byId("source").min = task.window_us[0] / 1e6;
    byId("source").max = (task.window_us[1] - STEP) / 1e6;
    tick();
    timer = setInterval(tick, 125);
  });
  byId("evidence").addEventListener("submit", event => {
    event.preventDefault();
    const task = TASKS[record.current()[0]];
    const point = evidencePoint(byId("camera").value, byId("source").valueAsNumber, task);
    if (point) stop("evidence", point);
    else status.textContent = "請填寫本題時窗內的來源時碼，精確到 0.2 秒。";
  });
  byId("miss").addEventListener("click", () => stop("not_found"));
  byId("interrupt").addEventListener("click", () => stop("technical_invalid"));
  byId("download").addEventListener("click", () => {
    const result = record.report();
    const content = new Blob([JSON.stringify(result, null, 2) + "\n"], {type: "application/json"});
    const url = URL.createObjectURL(content);
    const link = doc.createElement("a");
    link.href = url;
    link.download = `q1q3-timing-${result.participant_id}.json`;
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  });
}

if (typeof document !== "undefined") mount(document);
if (typeof module !== "undefined") module.exports = {evidencePoint, newRecord, TASKS, taskEntryPath, workbenchUrl};
