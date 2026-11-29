# Amidst Q1–Q5 Presentation Slides (`report/slides/`)

Built with [open-slide](https://github.com/open-slide/open-slide) (MIT) on a 1920×1080 canvas.
`@open-slide/cli` is pinned to exact version `2.0.0` (no `^` or `~`).

## Deck Outline (`slides/amidst-q1q5/index.tsx`)

1. **Problem & Motivation** — Multi-camera tracking & decision switching (`UNCONFIRMED` identity boundary)
2. **Q1–Q5 System Architecture & Provenance / GT Isolation** — Structured UI query (NL paused per D152) & strict GT isolation
3. **E3 & E5 Results** — Exact preserved verdicts (E3 not supported; E5 H8a/H8b/H8d not supported, H8c inconclusive)
4. **Latency Bottleneck & AO-L Zero-Latency Diagnostic** — 52.7% EXPIRED calls & verified PR `#737` approximation (`57.4%`, `+32.6 pp`, `27/68` DP)
5. **E7 Local Models (D416) & E8 r1 Exploratory Preview** — E7 (`laya_text` / `laya_typed` vs B1, EXPIRED `9.2%` / `8.3%`) & E8 r1 (28 segments, design-main-group H2 not tested per D424; L2 exploratory `INCONCLUSIVE`, **探索性；獨立複核 #782（#810）待審查合併；laya B／C 重播待跑**)
6. **E6 Pre-registered Formal Results (Fig 8)** — P1 `INCONCLUSIVE`, P2 `NOT_SUPPORTED`（改良後仍未證實優於現有規則）, D406 敏感度（偏離 X10）, dual cost (D413)
7. **Live Demo Showcase** — `frontend/workbench-v2/` (Ports `8785` / `8791`), default B1 rule (D416; `#675` blocked), identity `UNCONFIRMED`
8. **Limitations, Reproducibility & Future Work** — E6 R9 (X2 vs X12/X13), E8 r1 next steps (`#782` recheck, laya B/C confirmation replay), shared figures

All slides use `SlideTransition` objects (with `duration`), `<Steps>` / `<Step>` progressive reveals, and export both `export const notes: string[]` (for `@open-slide/core` speaker view) and `export const speakerNotes`. Figures are shared from `report/figures/`.

## Interactive Preview vs. PDF Export

- **Interactive web presenter (open-slide):** `@open-slide/core@2.0.0` CLI provides `dev`, `build`, `preview`, and `sync:skills`; interactive PDF/PPTX export is triggered from the open-slide web UI (`npm run dev`).
- **Deterministic headless Chrome PDF export (committed in this repo):** `report/slides/slides_print.html` mirrors all 8 slides of `index.tsx` at exact 16:9 (`1920px × 1080px`, `@page { size: 1920px 1080px; margin: 0; }`) with embedded shared `../figures/fig*.svg` assets, and is exported headlessly to `report/slides/amidst_q1q5_slides.pdf`:

```bash
chrome --headless=new --disable-gpu --no-pdf-header-footer \
  --print-to-pdf=report/slides/amidst_q1q5_slides.pdf report/slides/slides_print.html
```

```bash
cd report/slides
npm install
npm run dev      # Live presenter view (speaker notes & timer; export via web UI)
npm run build    # Build static HTML deck
```
