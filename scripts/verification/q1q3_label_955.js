"use strict";

const labels = ["POSITIVE", "NEGATIVE", "UNKNOWN", "MISSING"];
const byId = id => document.getElementById(id);

async function main() {
  const response = await fetch("/catalog", {cache: "no-store"});
  if (!response.ok) throw new Error("無法載入合成畫格清冊。");
  const catalog = await response.json();
  const frames = catalog.frames;
  const key = "am955-blind-" + catalog.safe_manifest_sha256;
  const buttons = Array.from(document.querySelectorAll("[data-label]"));
  let position = 0;
  let saved = JSON.parse(localStorage.getItem(key) ?? "null");
  if (!saved) {
    const random = new Uint8Array(8);
    crypto.getRandomValues(random);
    const reviewer = Array.from(random, byte => byte.toString(16).padStart(2, "0")).join("");
    saved = {reviewer_id: reviewer, safe_manifest_sha256: catalog.safe_manifest_sha256, labels: {}};
  }

  function persist() {
    localStorage.setItem(key, JSON.stringify(saved));
  }

  let ready = null;
  let imageRequest = 0;
  let imageUrl = null;
  async function showFrame(index) {
    position = Math.min(frames.length - 1, Math.max(0, index));
    const request = ++imageRequest;
    const frame = frames[position];
    const image = byId("frame");
    if (imageUrl) {
      URL.revokeObjectURL(imageUrl);
      imageUrl = null;
    }
    ready = null;
    image.hidden = true;
    buttons.forEach(button => { button.disabled = true; });
    byId("progress").textContent = `第 ${position + 1} / ${frames.length} 格｜已標 ${Object.keys(saved.labels).length} 格`;
    byId("frame-key").textContent = `${frame.task_id}　${frame.camera_id}　來源秒數 ${(frame.source_time_us / 1e6).toFixed(1)}`;
    byId("status").textContent = `目前標記 ${saved.labels[position] ?? "未標"}`;
    try {
      const response = await fetch(`/frames/${position}`, {cache: "no-store"});
      if (!response.ok) throw new Error("FRAME_UNAVAILABLE");
      const blob = await response.blob();
      if (request !== imageRequest) return;
      imageUrl = URL.createObjectURL(blob);
      image.src = imageUrl;
      await image.decode();
      if (request !== imageRequest) return;
      ready = "image";
      image.hidden = false;
    } catch {
      if (request !== imageRequest) return;
      ready = "missing";
      byId("status").textContent = "來源畫格無法載入，請標記缺失或請主持人核對。";
    }
    buttons.forEach(button => {
      button.disabled = ready === "image" ? button.dataset.label === "MISSING" :
        button.dataset.label !== "MISSING";
    });
  }

  function mark(label) {
    if (!ready || (ready === "missing") !== (label === "MISSING")) return;
    saved.labels[position] = label;
    persist();
    if (position + 1 < frames.length) showFrame(position + 1);
    else showFrame(position);
  }

  buttons.forEach(button => button.addEventListener("click", () => mark(button.dataset.label)));
  document.addEventListener("keydown", event => {
    if (event.repeat || event.ctrlKey || event.metaKey || event.altKey || event.shiftKey ||
        !/^[1-4]$/.test(event.key) || event.target?.tagName === "INPUT") return;
    mark(labels[Number(event.key) - 1]);
  });
  byId("previous").addEventListener("click", () => showFrame(position - 1));
  byId("next").addEventListener("click", () => showFrame(position + 1));
  byId("next-blank").addEventListener("click", () => {
    const blank = frames.findIndex((_, i) => !(i in saved.labels));
    if (blank >= 0) showFrame(blank);
  });
  byId("resume").addEventListener("change", async event => {
    try {
      const loaded = JSON.parse(await event.target.files[0].text());
      if (loaded.safe_manifest_sha256 !== catalog.safe_manifest_sha256 ||
          !/^[a-f0-9]{16}$/.test(loaded.reviewer_id) || !loaded.labels ||
          typeof loaded.labels !== "object" || Array.isArray(loaded.labels) ||
          !Object.entries(loaded.labels).every(([i, value]) =>
            /^(0|[1-9][0-9]*)$/.test(i) && Number(i) < frames.length && labels.includes(value))) {
        throw new Error("WRONG_LABEL_BACKUP");
      }
      saved = {reviewer_id: loaded.reviewer_id, safe_manifest_sha256: loaded.safe_manifest_sha256,
        labels: loaded.labels};
      persist();
      const blank = frames.findIndex((_, i) => !(i in saved.labels));
      showFrame(Math.max(0, blank));
    } catch {
      byId("status").textContent = "標註備份與本次凍結清冊不符。";
    }
  });
  byId("export").addEventListener("click", () => {
    const rows = Object.entries(saved.labels).map(([index, label]) => ({
      ...frames[Number(index)], label,
    }));
    const receipt = new Blob([JSON.stringify({...saved, rows}, null, 2) + "\n"],
      {type: "application/json"});
    const url = URL.createObjectURL(receipt);
    const link = document.createElement("a");
    link.href = url;
    link.download = `q1q3-blind-${saved.reviewer_id}.json`;
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  });
  byId("label-controls").hidden = false;
  byId("load-status").hidden = true;
  const blank = frames.findIndex((_, i) => !(i in saved.labels));
  showFrame(Math.max(0, blank));
}

main().catch(error => { byId("load-status").textContent = error.message; });
