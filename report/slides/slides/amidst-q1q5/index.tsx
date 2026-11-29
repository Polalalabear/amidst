import type { Page, SlideMeta } from '@open-slide/core';
import { Step, Steps } from '@open-slide/core';

type SlideTransition = {
  type: 'fade' | 'slide-left' | 'slide-up' | 'morph';
  duration: number;
};

type AnnotatedPage = Page & {
  slideId: string;
  transition: SlideTransition;
  notes: string;
};

const canvasStyle: React.CSSProperties = {
  width: '100%',
  height: '100%',
  background: '#0b1120',
  color: '#f8fafc',
  padding: '64px 80px',
  boxSizing: 'border-box',
  fontFamily: 'Inter, Noto Sans TC, system-ui, sans-serif',
  display: 'flex',
  flexDirection: 'column',
  justifyContent: 'space-between',
};

const badgeStyle: React.CSSProperties = {
  display: 'inline-block',
  padding: '6px 14px',
  borderRadius: 999,
  background: 'rgba(56, 189, 248, 0.16)',
  color: '#38bdf8',
  fontSize: 20,
  fontWeight: 600,
  letterSpacing: '0.04em',
};

const cardStyle: React.CSSProperties = {
  background: 'rgba(30, 41, 59, 0.78)',
  border: '1px solid rgba(148, 163, 184, 0.25)',
  borderRadius: 18,
  padding: '24px 28px',
};

const footerStyle: React.CSSProperties = {
  display: 'flex',
  justifyContent: 'space-between',
  fontSize: 18,
  color: '#94a3b8',
  borderTop: '1px solid rgba(148, 163, 184, 0.2)',
  paddingTop: 14,
};

/* -------------------------------------------------------------------------- */
/* Slide 1: Problem & Motivation                                              */
/* -------------------------------------------------------------------------- */
const Slide01Problem: AnnotatedPage = () => (
  <div style={canvasStyle}>
    <div>
      <span style={badgeStyle}>AMIDST Q1–Q5 · MULTI-CAMERA TRACKING &amp; HANDOFF</span>
      <h1 style={{ fontSize: 64, margin: '24px 0 16px', lineHeight: 1.12 }}>
        Traceable Multi-Camera Tracking &amp; Decision Switching
      </h1>
      <p style={{ fontSize: 28, color: '#cbd5e1', maxWidth: 1380 }}>
        When a target leaves a camera field of view or enters a blind zone, operators need
        auditable camera handoffs — not unverified guesses.
      </p>
      <Steps>
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', gap: 24, marginTop: 36 }}>
          <Step index={1}>
            <div style={cardStyle}>
              <h3 style={{ fontSize: 26, color: '#38bdf8', marginTop: 0 }}>1. Cross-Camera Ambiguity</h3>
              <p style={{ fontSize: 22, color: '#e2e8f0' }}>
                Appearance-similar distractors, occlusions, and blind zones cause wrong-target locks
                and missed reappearances.
              </p>
            </div>
          </Step>
          <Step index={2}>
            <div style={cardStyle}>
              <h3 style={{ fontSize: 26, color: '#fbbf24', marginTop: 0 }}>2. Rule vs. Agent Trade-off</h3>
              <p style={{ fontSize: 22, color: '#e2e8f0' }}>
                Can LLM / VLM agents improve camera switching over deterministic rules under strict
                real-time latency constraints?
              </p>
            </div>
          </Step>
          <Step index={3}>
            <div style={cardStyle}>
              <h3 style={{ fontSize: 26, color: '#34d399', marginTop: 0 }}>3. Evidence-First Engineering</h3>
              <p style={{ fontSize: 22, color: '#e2e8f0' }}>
                Every decision binds to source frames, clocks, hashes, and explicit uncertainty —
                identity remains <strong>UNCONFIRMED</strong>.
              </p>
            </div>
          </Step>
        </div>
      </Steps>
    </div>
    <div style={footerStyle}>
      <span>Amidst Q1–Q5 Research Report (#734 / #730 / D422)</span>
      <span>Identity: UNCONFIRMED | Slide 1 / 8</span>
    </div>
  </div>
);
Slide01Problem.slideId = '01-problem-motivation';
Slide01Problem.transition = { type: 'fade', duration: 400 };
Slide01Problem.notes =
  'Introduce the core operational problem: multi-camera tracking across blind zones and look-alike distractors. Emphasize our engineering boundary: visual appearance matching only (identity is always UNCONFIRMED), with full provenance back to source footage.';

/* -------------------------------------------------------------------------- */
/* Slide 2: Q1-Q5 System Architecture & Provenance / GT Isolation             */
/* -------------------------------------------------------------------------- */
const Slide02Architecture: AnnotatedPage = () => (
  <div style={canvasStyle}>
    <div>
      <span style={badgeStyle}>SYSTEM ARCHITECTURE &amp; DATA GOVERNANCE</span>
      <h2 style={{ fontSize: 52, margin: '18px 0 24px' }}>
        Q1–Q5 Pipeline, Provenance Chain &amp; Strict GT Isolation
      </h2>
      <Steps>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(5, 1fr)', gap: 16 }}>
          <Step index={1}>
            <div style={cardStyle}>
              <strong style={{ color: '#38bdf8', fontSize: 24 }}>Q1</strong>
              <p style={{ fontSize: 20 }}>Filter cameras by selected condition</p>
            </div>
          </Step>
          <Step index={2}>
            <div style={cardStyle}>
              <strong style={{ color: '#38bdf8', fontSize: 24 }}>Q2</strong>
              <p style={{ fontSize: 20 }}>Locate matching person in footage</p>
            </div>
          </Step>
          <Step index={3}>
            <div style={cardStyle}>
              <strong style={{ color: '#38bdf8', fontSize: 24 }}>Q3</strong>
              <p style={{ fontSize: 20 }}>Structured UI query (NL paused, D152)</p>
            </div>
          </Step>
          <Step index={4}>
            <div style={cardStyle}>
              <strong style={{ color: '#38bdf8', fontSize: 24 }}>Q4</strong>
              <p style={{ fontSize: 20 }}>Judge whether frame holds target</p>
            </div>
          </Step>
          <Step index={5}>
            <div style={cardStyle}>
              <strong style={{ color: '#38bdf8', fontSize: 24 }}>Q5</strong>
              <p style={{ fontSize: 20 }}>Decide camera switch on exit</p>
            </div>
          </Step>
        </div>
        <Step index={6}>
          <div style={{ ...cardStyle, marginTop: 28, borderColor: 'rgba(52, 211, 153, 0.45)' }}>
            <h3 style={{ fontSize: 24, color: '#34d399', margin: '0 0 10px' }}>
              Non-Negotiable Isolation &amp; Provenance Rules
            </h3>
            <ul style={{ fontSize: 21, lineHeight: 1.55, margin: 0 }}>
              <li>Ground Truth, renderer trajectories, visibility, and depth are strictly scoring-side only.</li>
              <li>Source observations, projections, inferences, <code>MISSING</code>, and <code>UNKNOWN</code> stay distinct.</li>
              <li>Frozen datapack MANIFEST SHA-256: <code>4eee05ba92ac954d4916f3000bd0d7c011297a75253ffe860605e74bca881b98</code>.</li>
            </ul>
          </div>
        </Step>
      </Steps>
    </div>
    <div style={footerStyle}>
      <span>Baseline: r004 A4-1 (50s) &amp; B4-1 (42s) + E3 16 hard segments + E6 12 families</span>
      <span>Identity: UNCONFIRMED | Slide 2 / 8</span>
    </div>
  </div>
);
Slide02Architecture.slideId = '02-architecture-provenance';
Slide02Architecture.transition = { type: 'slide-left', duration: 400 };
Slide02Architecture.notes =
  'Walk through Q1 through Q5 step by step. Highlight that Q3 uses a structured UI query (free-form NL prototype paused per D152), and stress GT isolation: inference and ranking never touch GT trajectories, depth, or visibility.';

/* -------------------------------------------------------------------------- */
/* Slide 3: E3 & E5 Results (Exact Preserved Verdicts)                        */
/* -------------------------------------------------------------------------- */
const Slide03E3E5Results: AnnotatedPage = () => (
  <div style={canvasStyle}>
    <div>
      <span style={badgeStyle}>FROZEN EVALUATION RESULTS (UNCHANGED VERDICTS)</span>
      <h2 style={{ fontSize: 48, margin: '14px 0 18px' }}>
        E3 (Attached) &amp; E5 (Open Agent AO / AO-L vs. B1 Rule)
      </h2>
      <div style={{ display: 'grid', gridTemplateColumns: '1.35fr 1fr', gap: 28, alignItems: 'center' }}>
        <div style={{ background: '#ffffff', borderRadius: 16, padding: 14 }}>
          <img
            src="../../../figures/fig1_e3_e5_summary.svg"
            alt="E3 and E5 frozen evaluation summary chart"
            style={{ width: '100%', height: 'auto', display: 'block' }}
          />
        </div>
        <Steps>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
            <Step index={1}>
              <div style={cardStyle}>
                <strong style={{ color: '#f87171', fontSize: 22 }}>E3 (Attached Integration): Not Supported</strong>
                <p style={{ fontSize: 19, margin: '6px 0 0', color: '#cbd5e1' }}>
                  Pre-registered hypothesis not supported on the 16 hard E3 segments.
                </p>
              </div>
            </Step>
            <Step index={2}>
              <div style={cardStyle}>
                <strong style={{ color: '#f87171', fontSize: 22 }}>E5 H8a &amp; H8b (AO offline, K=3): Not Supported</strong>
                <p style={{ fontSize: 19, margin: '6px 0 0', color: '#cbd5e1' }}>
                  Wrong-target +129.1s [55.2, 193.1]; blind-lock +65.5s [39.7, 91.3]; McNemar p=0.019 favors B1.
                </p>
              </div>
            </Step>
            <Step index={3}>
              <div style={cardStyle}>
                <strong style={{ color: '#fbbf24', fontSize: 22 }}>E5 H8c (Top-1 Reappearance): Inconclusive</strong>
                <p style={{ fontSize: 19, margin: '6px 0 0', color: '#cbd5e1' }}>
                  AO 34/111 (0.306) vs B1 11/37 (0.297), diff +0.009 [-0.157, +0.172] includes 0.
                </p>
              </div>
            </Step>
            <Step index={4}>
              <div style={cardStyle}>
                <strong style={{ color: '#f87171', fontSize: 22 }}>E5 H8d (AO-L simlive, K=1): Not Supported</strong>
                <p style={{ fontSize: 19, margin: '6px 0 0', color: '#cbd5e1' }}>
                  Correct rate diff -0.511 [-0.617, -0.420]; McNemar p=4.8e-7 favors B1 (0 vs 22).
                </p>
              </div>
            </Step>
          </div>
        </Steps>
      </div>
    </div>
    <div style={footerStyle}>
      <span>Source: docs/operations/E5_REPORT_20261123.md (verdicts preserved verbatim)</span>
      <span>Identity: UNCONFIRMED | Slide 3 / 8</span>
    </div>
  </div>
);
Slide03E3E5Results.slideId = '03-e3-e5-results';
Slide03E3E5Results.transition = { type: 'slide-left', duration: 400 };
Slide03E3E5Results.notes =
  'Present the exact pre-registered verdicts without altering wording: E3 is not supported; in E5, H8a (primary), H8b (blind lock), and H8d (AO-L simlive K=1) are all Not Supported, while H8c (top-1 reappearance) is Inconclusive. Scope applies strictly to this A-open design on the 16 E3 segments.';

/* -------------------------------------------------------------------------- */
/* Slide 4: Latency Bottleneck & AO-L Zero-Latency Diagnostic                 */
/* -------------------------------------------------------------------------- */
const Slide04LatencyDiagnostic: AnnotatedPage = () => (
  <div style={canvasStyle}>
    <div>
      <span style={badgeStyle}>LATENCY BOTTLENECK &amp; DIAGNOSTIC APPROXIMATION (#737)</span>
      <h2 style={{ fontSize: 48, margin: '14px 0 18px' }}>
        Why AO-L Dropped to 24.8%: 52.7% Expired Calls
      </h2>
      <div style={{ display: 'grid', gridTemplateColumns: '1.4fr 1fr', gap: 28, alignItems: 'center' }}>
        <div style={{ background: '#ffffff', borderRadius: 16, padding: 14 }}>
          <img
            src="../../../figures/fig3_latency_breakdown.svg"
            alt="Latency breakdown and AO-L zero-latency diagnostic chart"
            style={{ width: '100%', height: 'auto', display: 'block' }}
          />
        </div>
        <Steps>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
            <Step index={1}>
              <div style={cardStyle}>
                <h3 style={{ fontSize: 23, color: '#fb923c', margin: '0 0 8px' }}>Observed SimLive Expiry</h3>
                <p style={{ fontSize: 20, margin: 0 }}>
                  AO-L median/p95 latency reached <strong>4,784 / 10,524 ms</strong>; 98 of 186 calls
                  (<strong>52.7%</strong>) arrived too late (EXPIRED), leaving 510.6 s in LOST state.
                </p>
              </div>
            </Step>
            <Step index={2}>
              <div style={{ ...cardStyle, borderColor: 'rgba(45, 212, 191, 0.5)' }}>
                <h3 style={{ fontSize: 23, color: '#2dd4bf', margin: '0 0 8px' }}>
                  Zero-Latency Diagnostic (APPROXIMATION, PR #737)
                </h3>
                <p style={{ fontSize: 19, margin: 0, color: '#cbd5e1' }}>
                  Re-scoring existing AO-L answers at query time yields <strong>57.4%</strong> follow
                  rate (<strong>+32.6 pp</strong>, 27/68 DP, wrong-target 135.6 s, blind-lock 80.8 s;
                  calibration Δ −0.0107: 0.2374 replayed vs 0.2481 recorded). Clearly labeled{' '}
                  <strong>approximation</strong> (tracker divergence not re-simulated; source PR{' '}
                  <code>#737 @ 2201f978</code>).
                </p>
              </div>
            </Step>
          </div>
        </Steps>
      </div>
    </div>
    <div style={footerStyle}>
      <span>Approximation only (#737 @ 2201f978) | E8 r1 L4 latency: laya 41/44 ms, Qwen 7B 1057/1201 ms</span>
      <span>Identity: UNCONFIRMED | Slide 4 / 8</span>
    </div>
  </div>
);
Slide04LatencyDiagnostic.slideId = '04-latency-diagnostic';
Slide04LatencyDiagnostic.transition = { type: 'morph', duration: 450 };
Slide04LatencyDiagnostic.notes =
  'Explain the AO-L simlive drop: 52.7% of calls expired because API round-trip latency (p50 4.8s, p95 10.5s) exceeded target motion windows. Report the verified PR #737 (2201f978) zero-latency approximation: 57.41% follow rate (+32.60 pp vs 24.81% actual), 27/68 DP (39.71%), wrong-target 135.6s, blind-lock 80.8s, calibration delta -0.0107. Stress that it is an approximation (re-scoring existing answers at query time without re-simulating tracker state). Also note E8 r1 exploratory L4 latencies: laya_typed@L2 p50 41ms / p95 44ms and Qwen 7B@L3 p50 1057ms / p95 1201ms (Colab GPU != local demo).';

/* -------------------------------------------------------------------------- */
/* Slide 5: E7 Local Models (D416 / #767) & E8 r1 Exploratory Preview         */
/* -------------------------------------------------------------------------- */
const Slide05E7LocalModels: AnnotatedPage = () => (
  <div style={canvasStyle}>
    <div>
      <span style={badgeStyle}>E7 D416 (#767) · E8 r1 EXPLORATORY (#780 / #804 @ f29d5bc2)</span>
      <h2 style={{ fontSize: 42, margin: '10px 0 12px' }}>
        E7 &amp; E8 r1 Local Models vs. B1: 這個題目設計下，本機模型輸給規則
      </h2>
      <div style={{ display: 'grid', gridTemplateColumns: '1.35fr 1fr', gap: 22, alignItems: 'start' }}>
        <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
          <div style={{ background: '#ffffff', borderRadius: 14, padding: 10 }}>
            <img
              src="../../../figures/fig2_five_way_comparison.svg"
              alt="Five-way comparison chart with E7 D416 laya bars and AO-L zero-latency approx"
              style={{ width: '100%', height: 'auto', maxHeight: 315, objectFit: 'contain', display: 'block' }}
            />
          </div>
          <div style={{ ...cardStyle, padding: '12px 16px' }}>
            <div style={{ fontSize: 15, color: '#94a3b8', marginBottom: 4 }}>
              E7 16 段（825.6 s；#767 <code>7224614486</code> &amp; <code>7220740583</code>）· laya_text EXPIRED 55/601 (9.2%) / laya_typed 50/602 (8.3%), fallback 0
            </div>
            <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 15.5, color: '#e2e8f0' }}>
              <thead>
                <tr style={{ borderBottom: '1px solid rgba(148,163,184,0.35)', color: '#38bdf8' }}>
                  <th style={{ textAlign: 'left', padding: '3px 6px' }}>組別 (E7)</th>
                  <th style={{ textAlign: 'right', padding: '3px 6px' }}>錯鏡 s</th>
                  <th style={{ textAlign: 'right', padding: '3px 6px' }}>鏡對人錯 s</th>
                  <th style={{ textAlign: 'right', padding: '3px 6px' }}>錯人 s</th>
                  <th style={{ textAlign: 'right', padding: '3px 6px' }}>失聯 s</th>
                  <th style={{ textAlign: 'right', padding: '3px 6px' }}>盲區鎖 s</th>
                  <th style={{ textAlign: 'right', padding: '3px 6px' }}>跟對率</th>
                  <th style={{ textAlign: 'right', padding: '3px 6px' }}>DP</th>
                </tr>
              </thead>
              <tbody>
                <tr>
                  <td style={{ padding: '3px 6px', fontWeight: 700, color: '#60a5fa' }}>B1 規則</td>
                  <td style={{ textAlign: 'right', padding: '3px 6px' }}>73.8</td>
                  <td style={{ textAlign: 'right', padding: '3px 6px' }}>40.2</td>
                  <td style={{ textAlign: 'right', padding: '3px 6px' }}>114.0</td>
                  <td style={{ textAlign: 'right', padding: '3px 6px' }}>85.0</td>
                  <td style={{ textAlign: 'right', padding: '3px 6px' }}>109.4</td>
                  <td style={{ textAlign: 'right', padding: '3px 6px', fontWeight: 700 }}>0.759</td>
                  <td style={{ textAlign: 'right', padding: '3px 6px' }}>28/68</td>
                </tr>
                <tr>
                  <td style={{ padding: '3px 6px' }}>AOL</td>
                  <td style={{ textAlign: 'right', padding: '3px 6px' }}>91.0</td>
                  <td style={{ textAlign: 'right', padding: '3px 6px' }}>19.2</td>
                  <td style={{ textAlign: 'right', padding: '3px 6px' }}>110.2</td>
                  <td style={{ textAlign: 'right', padding: '3px 6px', color: '#fb923c', fontWeight: 700 }}>510.6</td>
                  <td style={{ textAlign: 'right', padding: '3px 6px' }}>31.8</td>
                  <td style={{ textAlign: 'right', padding: '3px 6px' }}>0.248</td>
                  <td style={{ textAlign: 'right', padding: '3px 6px' }}>6/68</td>
                </tr>
                <tr>
                  <td style={{ padding: '3px 6px', color: '#c084fc' }}>laya_text</td>
                  <td style={{ textAlign: 'right', padding: '3px 6px', fontWeight: 700 }}>280.8</td>
                  <td style={{ textAlign: 'right', padding: '3px 6px' }}>94.4</td>
                  <td style={{ textAlign: 'right', padding: '3px 6px' }}>375.2</td>
                  <td style={{ textAlign: 'right', padding: '3px 6px' }}>43.6</td>
                  <td style={{ textAlign: 'right', padding: '3px 6px' }}>169.0</td>
                  <td style={{ textAlign: 'right', padding: '3px 6px' }}>0.493</td>
                  <td style={{ textAlign: 'right', padding: '3px 6px' }}>8/68</td>
                </tr>
                <tr>
                  <td style={{ padding: '3px 6px', color: '#c084fc' }}>laya_typed</td>
                  <td style={{ textAlign: 'right', padding: '3px 6px', fontWeight: 700 }}>254.0</td>
                  <td style={{ textAlign: 'right', padding: '3px 6px' }}>69.8</td>
                  <td style={{ textAlign: 'right', padding: '3px 6px' }}>323.8</td>
                  <td style={{ textAlign: 'right', padding: '3px 6px' }}>55.4</td>
                  <td style={{ textAlign: 'right', padding: '3px 6px' }}>180.8</td>
                  <td style={{ textAlign: 'right', padding: '3px 6px' }}>0.541</td>
                  <td style={{ textAlign: 'right', padding: '3px 6px' }}>12/68</td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
        <Steps>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
            <Step index={1}>
              <div style={cardStyle}>
                <h3 style={{ fontSize: 20, color: '#c084fc', margin: '0 0 6px' }}>E7 失敗機制拆解（#767 核對）</h3>
                <ul style={{ fontSize: 16.5, lineHeight: 1.48, margin: 0, paddingLeft: 20, color: '#e2e8f0' }}>
                  <li>laya 多出錯誤 <strong>79%／86%</strong> 是錯鏡頭；平面清單缺顏色、上一位置、連通與圖片（5,223 筆 <code>image_paths</code> 全空）。</li>
                  <li><strong>72%／65%</strong> SELECT 選清單第 1 候選；AOL 錯人與盲區鎖低是因 98/186 EXPIRED（510.6 s 失聯）。</li>
                </ul>
              </div>
            </Step>
            <Step index={2}>
              <div style={{ ...cardStyle, borderColor: 'rgba(251, 191, 36, 0.5)' }}>
                <h3 style={{ fontSize: 20, color: '#fbbf24', margin: '0 0 6px' }}>
                  E8 r1 公平對照（探索性；獨立複核 #782（#810）待審查合併；laya B／C 重播待跑）
                </h3>
                <ul style={{ fontSize: 16.5, lineHeight: 1.48, margin: 0, paddingLeft: 20, color: '#e2e8f0' }}>
                  <li><strong>單點 (n=116)：</strong>設計主組 <code>laya_typed@L1</code> 55/116（D424，NO_SEED 計錯）；未套該規則時 <code>laya_typed@L2</code> 57/116 (S2 adj p=1.0) vs <code>NEAREST_RED</code> 56/116、B1 54/116；<code>Qwen 7B@L3</code> 54/116、L4 50/116；H1a–d 全 <code>INCONCLUSIVE</code>。</li>
                  <li><strong>閉迴路 (28 段, 5,450 ticks)：</strong>設計主組 <code>laya_typed@L1</code> 的 H2 <strong>未檢定</strong>（D424）；L2（探索性）<code>INCONCLUSIVE</code>（16 家族平均 −11.81 pp, adj p=0.9750）；B1 <strong>75.34%</strong> (錯人 130.2 s) vs <code>B1+laya_typed@L2</code> <strong>53.89%</strong> (錯人 431.0 s, 錯鏡 312.4 s)。</li>
                  <li><strong>D416 / D422：</strong>Demo 維持純規則 B1；Colab Pro GPU 延遲 ≠ 本機 demo 延遲。</li>
                </ul>
              </div>
            </Step>
          </div>
        </Steps>
      </div>
    </div>
    <div style={footerStyle}>
      <span>E7 D416 (#767) | E8 r1 (#804 @ f29d5bc2): 探索性；獨立複核 #782（#810）待審查合併；laya B／C 重播待跑</span>
      <span>Identity: UNCONFIRMED | Slide 5 / 8</span>
    </div>
  </div>
);
Slide05E7LocalModels.slideId = '05-e7-local-models';
Slide05E7LocalModels.transition = { type: 'slide-left', duration: 400 };
Slide05E7LocalModels.notes =
  'Present E7 D416 verified numbers from #767 (16 segments, 825.6 s visible): B1 0.759 (28/68 DP) vs laya_text 0.493 (EXPIRED 55/601 = 9.2%, 0 fallback) and laya_typed 0.541 (EXPIRED 50/602 = 8.3%, 0 fallback). Then present E8 r1 exploratory results from #804 (f29d5bc2): label explicitly as 探索性；獨立複核 #782（#810）待審查合併；laya B／C 重播待跑. Part 1 (n=116): per D424 the design main group is laya_typed@L1 at 55/116 (NO_SEED counted as wrong); the #785 scorer pick laya_typed@L2 57/116 vs NEAREST_RED 56/116 omits that rule. H1a-d INCONCLUSIVE. Part 2 (28 segments, 5,450 ticks): design-main-group H2 is NOT TESTED (no L1 closed loop); the exploratory L2 closed loop is INCONCLUSIVE (16-family mean -11.81 pp, wrong-target +300.8s, blind-lock +81.8s, adj p=0.9750; B1 75.34% vs laya_typed@L2 53.89%). Use exact wording: 這個題目設計下，本機模型輸給規則. Demo stays B1 only.';

/* -------------------------------------------------------------------------- */
/* Slide 6: E6 Pre-registered Formal Results                                  */
/* -------------------------------------------------------------------------- */
const Slide06E6Followup: AnnotatedPage = () => (
  <div style={canvasStyle}>
    <div>
      <span style={badgeStyle}>E6 FORMAL RESULTS (#732 / #754) · M=12, N_dp=48</span>
      <h2 style={{ fontSize: 44, margin: '12px 0 14px' }}>
        E6 正式結果：P1 INCONCLUSIVE、P2 NOT_SUPPORTED
      </h2>
      <div style={{ display: 'grid', gridTemplateColumns: '1.35fr 1fr', gap: 24, alignItems: 'start' }}>
        <div style={{ background: '#ffffff', borderRadius: 14, padding: 12 }}>
          <img
            src="../../../figures/fig8_e6_formal_results.svg"
            alt="Fig 8: E6 formal results for primary arms and exploratory ablations"
            style={{ width: '100%', height: 'auto', display: 'block' }}
          />
          <div style={{ fontSize: 14.5, color: '#334155', marginTop: 8, lineHeight: 1.45 }}>
            <strong>方向註記：</strong>差值＝Agent 組 − B1，+WP/+BlindFL 較差、−Follow/−DP 較差，B1 較好。
            來源：<code>docs/evaluation/E6_EXECUTION_RECORD_V1.md</code> 第二部（SHA-256 <code>d995bad3e9310bba0bd7fde977ed5e0d28257b8293dc6ce1e0c90cb4a470cb7a</code>）。
          </div>
        </div>
        <Steps>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
            <Step index={1}>
              <div style={cardStyle}>
                <h3 style={{ fontSize: 20, color: '#38bdf8', margin: '0 0 6px' }}>主要假設（Holm；SELECTED_AGENT = DEANCHOR_HIST_SUM）</h3>
                <ul style={{ fontSize: 16.5, lineHeight: 1.48, margin: 0, paddingLeft: 18, color: '#e2e8f0' }}>
                  <li><strong>P1（DEANCHOR − AO_ORIG）：</strong>ΔWP −3.600 s、ΔFollow −0.013、ΔDP −0.021、ΔBlindFL −0.400 s（p_h=0.75, p_neg=1.0）→ <strong>INCONCLUSIVE</strong>（「無法判斷」不等於「無差異」）。</li>
                  <li><strong>P2（DEANCHOR_HIST_SUM − B1）：</strong>ΔWP +4.067 s、ΔFollow −0.131、ΔDP −0.333、ΔBlindFL +22.867 s（p_h=0.9990, p_neg=0.0098）→ <strong>NOT_SUPPORTED</strong>（<strong>改良後仍未證實優於現有規則</strong>）。</li>
                </ul>
              </div>
            </Step>
            <Step index={2}>
              <div style={cardStyle}>
                <h3 style={{ fontSize: 20, color: '#fbbf24', margin: '0 0 6px' }}>敏感度（偏離 X10）與探索性消融</h3>
                <ul style={{ fontSize: 16.5, lineHeight: 1.48, margin: 0, paddingLeft: 18, color: '#e2e8f0' }}>
                  <li><strong>D406 敏感度（偏離 X10）：</strong><code>AO_ORIG（敏感度，偏離 X10）</code> follow 0.618 / WP 24.4 / blindFL 31.5 / DP 0.375；P1/P2 判定不變。</li>
                  <li><strong>探索性消融（不進 Holm）：</strong><code>NO_IMAGE</code> DP 0.438、<code>NO_SPATIAL</code> DP 0.354；<code>SIMLIVE_K1</code> 未執行（D403）。</li>
                </ul>
              </div>
            </Step>
            <Step index={3}>
              <div style={{ ...cardStyle, borderColor: 'rgba(52, 211, 153, 0.45)' }}>
                <h3 style={{ fontSize: 20, color: '#34d399', margin: '0 0 6px' }}>未執行項與費用並列（D413）</h3>
                <ul style={{ fontSize: 16.5, lineHeight: 1.48, margin: 0, paddingLeft: 18, color: '#e2e8f0' }}>
                  <li><code>single_dp_acc</code>：<strong>未執行（X12，#765）</strong>（不得寫為 n=0）；S3／S4：<strong>未計算（X13，#765，P1/P2 不受影響）</strong>。</li>
                  <li><strong>ApiGuard 估計：</strong>E6 新增 USD 32.57（累計 70.74）｜<strong>平台對帳：</strong>累計 USD 48.22（D413，取代估計；剩餘 41.78）；E6 單獨平台費用 <code>UNKNOWN</code>。</li>
                </ul>
              </div>
            </Step>
          </div>
        </Steps>
      </div>
    </div>
    <div style={footerStyle}>
      <span>E6 formal (M=12, N_dp=48, SKEW_SENSITIVITY_FLAG=false) | E3/E5 verdicts unchanged</span>
      <span>Identity: UNCONFIRMED | Slide 6 / 8</span>
    </div>
  </div>
);
Slide06E6Followup.slideId = '06-e6-followup';
Slide06E6Followup.transition = { type: 'slide-up', duration: 400 };
Slide06E6Followup.notes =
  'Walk through E6 formal results (Fig 8; M=12, N_dp=48, SELECTED_AGENT=DEANCHOR_HIST_SUM). P1 (DEANCHOR - AO_ORIG) is INCONCLUSIVE — emphasize that inconclusive does NOT mean no difference. P2 (DEANCHOR_HIST_SUM - B1) is NOT_SUPPORTED; explicitly clarify direction (Agent - B1: positive WP/BlindFL and negative Follow/DP mean B1 is better), so 改良後仍未證實優於現有規則. Note D406 sensitivity (偏離 X10) leaves P1/P2 unchanged, exploratory ablations (NO_IMAGE, NO_SPATIAL) are not in Holm, single_dp_acc is 未執行 (X12, #765, never n=0) and S3/S4 are 未計算 (X13, #765). Report dual cost: ApiGuard estimate E6 added USD 32.57 (cumulative 70.74) superseded by platform reconciliation cumulative USD 48.22 (D413, remaining 41.78); E6-only platform cost is UNKNOWN.';

/* -------------------------------------------------------------------------- */
/* Slide 7: Live Demo Showcase                                                */
/* -------------------------------------------------------------------------- */
const Slide07LiveDemo: AnnotatedPage = () => (
  <div style={canvasStyle}>
    <div>
      <span style={badgeStyle}>LIVE WORKBENCH SHOWCASE (D416: DEFAULT = B1 RULE)</span>
      <h2 style={{ fontSize: 50, margin: '18px 0 24px' }}>
        Interactive Q1–Q5 Workbench (Ports 8785 / 8791)
      </h2>
      <Steps>
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 28 }}>
          <Step index={1}>
            <div style={cardStyle}>
              <h3 style={{ fontSize: 26, color: '#34d399', marginTop: 0 }}>Baseline Demo (:8785)</h3>
              <ul style={{ fontSize: 21, lineHeight: 1.6, color: '#e2e8f0' }}>
                <li>Pinned to frozen baseline commit via <code>local/demo-pin.json</code>.</li>
                <li>Replays r004 A4-1 (50s) &amp; B4-1 (42s) across graph v3 cameras with B1 rule.</li>
                <li>Every prediction links to source frame hash, timestamp, and camera ID.</li>
              </ul>
            </div>
          </Step>
          <Step index={2}>
            <div style={cardStyle}>
              <h3 style={{ fontSize: 26, color: '#38bdf8', marginTop: 0 }}>Workbench v2 (:8791)</h3>
              <ul style={{ fontSize: 21, lineHeight: 1.6, color: '#e2e8f0' }}>
                <li><strong>D416 / D422:</strong> LIVE demo defaults to deterministic <strong>B1 rule only</strong> (<code>#675</code> live Agent option remains <code>blocked</code>).</li>
                <li>Explicit UI badges for <code>UNCONFIRMED</code> identity and <code>UNKNOWN</code> clearance.</li>
                <li>No silent fallback: timeouts, expiries, and missing detections are surfaced directly.</li>
              </ul>
            </div>
          </Step>
        </div>
      </Steps>
    </div>
    <div style={footerStyle}>
      <span>frontend/workbench-v2/ | D416: Demo default = B1 rule (#675 Agent option blocked)</span>
      <span>Identity: UNCONFIRMED | Slide 7 / 8</span>
    </div>
  </div>
);
Slide07LiveDemo.slideId = '07-live-demo';
Slide07LiveDemo.transition = { type: 'slide-left', duration: 400 };
Slide07LiveDemo.notes =
  'Transition into the live demo on port 8785 (pinned baseline) and port 8791 (frontend/workbench-v2/). Emphasize D416/D422: the LIVE demo uses the deterministic B1 rule by default, and the #675 Agent toggle remains blocked. Point out the evidence drawer showing frame provenance and the persistent UNCONFIRMED identity badge.';

/* -------------------------------------------------------------------------- */
/* Slide 8: Limitations, Reproducibility & Future Work                        */
/* -------------------------------------------------------------------------- */
const Slide08LimitationsFuture: AnnotatedPage = () => (
  <div style={canvasStyle}>
    <div>
      <span style={badgeStyle}>LIMITATIONS, REPRODUCIBILITY &amp; NEXT STEPS</span>
      <h2 style={{ fontSize: 46, margin: '14px 0 20px' }}>
        Honest Boundaries (E6 R9 / E7 D416 / E8 r1) &amp; Reproducible Artifacts
      </h2>
      <Steps>
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 24 }}>
          <Step index={1}>
            <div style={cardStyle}>
              <h3 style={{ fontSize: 23, color: '#f87171', marginTop: 0 }}>Key Limitations (R9 &amp; Scope)</h3>
              <ul style={{ fontSize: 18, lineHeight: 1.52, color: '#e2e8f0' }}>
                <li><strong>分層缺失（與未執行分開）：</strong><code>TRUE_DEPARTURE</code> 樣本中無此分層，不報數字（X2）。</li>
                <li><strong>未執行／未計算：</strong>單次配對 <code>single_dp_acc</code> 未執行（X12，#765，不寫 n=0）；S3／S4 未計算（X13，#765），P1／P2 不受影響。</li>
                <li><strong>檢定力與種子：</strong>M=12 檢定力有限（P1「無法判斷」不等於「無差異」）；X8 S04／S07 無種子，配對差依構造為 0 拉向 0。</li>
                <li><strong>硬體與邊界：</strong>合成場景；外觀比對身分一律 <code>UNCONFIRMED</code>；Colab Pro GPU latency != local demo latency。</li>
              </ul>
            </div>
          </Step>
          <Step index={2}>
            <div style={cardStyle}>
              <h3 style={{ fontSize: 23, color: '#34d399', marginTop: 0 }}>Reproducibility &amp; Future Work</h3>
              <ul style={{ fontSize: 18, lineHeight: 1.52, color: '#e2e8f0' }}>
                <li>Figures (Fig 1–3, Fig 8) are rendered programmatically from committed <code>e6_formal_input.json</code> (values transcribed from committed evaluation records on <code>main</code>) and shared across slides, A0 poster, and paper (#659).</li>
                <li><strong>費用透明：</strong>ApiGuard 估計 E6 新增 USD 32.57（累計 70.74）；平台對帳累計 USD 48.22（D413，取代估計），E6 單獨平台費用 <code>UNKNOWN</code>。</li>
                <li><strong>下一步：</strong>E8 r1（#780）<strong>探索性；獨立複核 #782（#810）待審查合併；laya B／C 重播待跑</strong>（測試跨鏡確認策略）；#765（X12/X13）；Demo 維持規則 B1。</li>
              </ul>
            </div>
          </Step>
        </div>
      </Steps>
    </div>
    <div style={footerStyle}>
      <span>Datapack MANIFEST SHA-256: 4eee05ba92ac954d4916f3000bd0d7c011297a75253ffe860605e74bca881b98</span>
      <span>Identity: UNCONFIRMED | Slide 8 / 8</span>
    </div>
  </div>
);
Slide08LimitationsFuture.slideId = '08-limitations-future';
Slide08LimitationsFuture.transition = { type: 'fade', duration: 400 };
Slide08LimitationsFuture.notes =
  'Close with honest E6 R9, E7 D416, and E8 r1 boundaries: clearly separate TRUE_DEPARTURE (樣本中無此分層，不報數字（X2）) from unexecuted/uncomputed items (單次配對未執行 X12 #765; S3/S4 未計算 X13 #765, P1/P2 unaffected). Highlight M=12 statistical power, X8 S04/S07 no-seed zero pairs, dual cost display (48.22 reconciliation supersedes 70.74 estimate, E6-only UNKNOWN), E8 r1 next steps (merging the #782/#810 independent recheck and the laya B/C confirmation replay), and UNCONFIRMED identity.';

export const meta: SlideMeta = {
  title: 'Amidst Q1–Q5 Research Report',
  theme: 'dark',
  transition: { type: 'slide-left', duration: 400 },
};

export const slides: AnnotatedPage[] = [
  Slide01Problem,
  Slide02Architecture,
  Slide03E3E5Results,
  Slide04LatencyDiagnostic,
  Slide05E7LocalModels,
  Slide06E6Followup,
  Slide07LiveDemo,
  Slide08LimitationsFuture,
];

export const notes: string[] = slides.map((slide) => slide.notes);

export const speakerNotes: Record<string, string> = Object.fromEntries(
  slides.map((slide) => [slide.slideId, slide.notes]),
);

export default slides satisfies Page[];
