// Amidst oral-presentation deck. Text and speaker notes live in content.json, styles in assets/deck.css;
// report/slides/build_print.py renders the same two files into the printable PDF deck.
import { Step, Steps, type Page, type SlideMeta, type SlideTransition } from '@open-slide/core';
import type { ReactNode } from 'react';
import './assets/deck.css';
import architecture from './assets/fig9_system_architecture_wide.svg';
import dtArchitectureV2 from './assets/fig_dt_architecture_v2.svg';
import delayPropagation from './assets/fig_delay_propagation.svg';
import worldTrackerMech from './assets/fig_world_tracker_mech.svg';
import paretoN3l from './assets/fig_pareto_n3l.svg';
import decisionFlow from './assets/fig10_decision_flow_wide.svg';
import summary from './assets/fig12_hard_case_summary_wide.svg';
import shotCameraSwitch from './assets/shot_tracking_log.jpg';
import shotEightCameras from './assets/shot_eight_cameras.jpg';
import content from './content.json';

const FIGURES: Record<string, string> = {
  'fig9_system_architecture_wide.svg': architecture,
  'fig_dt_architecture_v2.svg': dtArchitectureV2,
  'fig_delay_propagation.svg': delayPropagation,
  'fig_world_tracker_mech.svg': worldTrackerMech,
  'fig_pareto_n3l.svg': paretoN3l,
  'fig10_decision_flow_wide.svg': decisionFlow,
  'fig12_hard_case_summary_wide.svg': summary,
  'shot_tracking_log.jpg': shotCameraSwitch,
  'shot_eight_cameras.jpg': shotEightCameras,
};

type PageData = {
  layout: string;
  appendix?: boolean;
  kicker: string;
  title: string;
  notes: string;
  subtitle?: string;
  question?: string;
  meta?: string;
  callout?: string;
  caption?: string;
  figure?: string;
  alt?: string;
  bullets?: string[];
  rows?: string[][];
  cards?: { tone: string; heading: string; body: string | string[] }[];
  columns?: string[];
  headline?: string;
  findings?: string[];
  items?: { tone: string; q: string; a: string }[];
  video_label?: string;
  video_hint?: string;
  fields?: string[][];
  stats?: { tone: string; value: string; label: string; detail: string }[];
  paragraphs?: string[];
  screenshot?: string;
  steps?: { heading: string; body: string; label?: string }[];
};

const pagesData = content.pages as PageData[];

/** `**text**` marks the key points of a narrative paragraph. */
function emphasised(text: string): ReactNode[] {
  return text.split('**').map((part, index) => (index % 2 ? <strong key={part}>{part}</strong> : part));
}

function body(page: PageData): ReactNode {
  switch (page.layout) {
    case 'cards':
      return (
        <>
          <div className="am-cards">
            {page.cards?.map((card) => (
              <div key={card.heading} className={`am-card am-tone-${card.tone}`}>
                <h3>{card.heading}</h3>
                {Array.isArray(card.body) ? (
                  <ul>
                    {card.body.map((item) => (
                      <li key={item}>{item}</li>
                    ))}
                  </ul>
                ) : (
                  <p>{card.body}</p>
                )}
              </div>
            ))}
          </div>
          {page.callout ? <div className="am-callout">{page.callout}</div> : null}
        </>
      );
    case 'figure':
      return (
        <div className={page.caption ? 'am-figure am-captioned' : 'am-figure'}>
          <img src={FIGURES[page.figure ?? '']} alt={page.alt} />
          {page.caption ? <div className="am-caption">{page.caption}</div> : null}
        </div>
      );
    case 'design':
      return (
        <div className="am-design">
          <img src={FIGURES[page.figure ?? '']} alt={page.alt} />
          <ul>
            {page.bullets?.map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>
        </div>
      );
    case 'table':
      return (
        <>
          <table className="am-table">
            <tbody>
              {page.rows?.map(([name, meaning]) => (
                <tr key={name}>
                  <th>{name}</th>
                  <td>{meaning}</td>
                </tr>
              ))}
            </tbody>
          </table>
          {page.callout ? <div className="am-callout">{page.callout}</div> : null}
        </>
      );
    case 'stats':
      return (
        <>
        <div className="am-grid">
          <Steps>
            {page.stats?.map((stat) => (
              <Step key={stat.label}>
                <div className={`am-stat am-tone-${stat.tone}`}>
                  <div className="am-value">{stat.value}</div>
                  <div className="am-label">{stat.label}</div>
                  <div className="am-detail">{stat.detail}</div>
                </div>
              </Step>
            ))}
          </Steps>
        </div>
        {page.callout ? <div className="am-callout">{page.callout}</div> : null}
        </>
      );
    case 'scene':
    case 'screenshot':
      return (
        <div className={page.layout === 'scene' ? 'am-scene' : 'am-shot'}>
          <img src={FIGURES[page.screenshot ?? '']} alt={page.alt} />
          {page.caption ? <div className="am-caption">{page.caption}</div> : null}
          <ul>
            {page.bullets?.map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>
        </div>
      );
    case 'steps':
      return (
        <>
          <div className="am-steps">
            {page.steps?.map((step, index) => (
              <div key={step.heading} className="am-step">
                <div className="am-step-number">{step.label ?? index + 1}</div>
                <h3>{step.heading}</h3>
                <p>{step.body}</p>
              </div>
            ))}
          </div>
          {page.callout ? <div className="am-callout">{page.callout}</div> : null}
        </>
      );
    case 'matrix': {
      const plain = page.rows?.[0]?.length === 3;
      return (
        <table className={plain ? 'am-matrix am-plain' : 'am-matrix'}>
          <thead>
            <tr>
              {page.columns?.map((column) => (
                <th key={column}>{column}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {page.rows?.map(([name, approach, status, tone]) => (
              <tr key={name}>
                <th>{name}</th>
                <td>{approach}</td>
                <td>{plain ? status : <span className={`am-tag am-tone-${tone}`}>{status}</span>}</td>
              </tr>
            ))}
          </tbody>
        </table>
      );
    }
    case 'result':
      return (
        <div className="am-result">
          <div className="am-headline">{page.headline}</div>
          <ul className="am-findings">
            {page.findings?.map((finding) => (
              <li key={finding}>{finding}</li>
            ))}
          </ul>
          <div className="am-data-title">實際數據</div>
          <div className="am-minis">
            {page.stats?.map((stat) => (
              <div key={stat.label} className={`am-mini am-tone-${stat.tone}`}>
                <div className="am-mini-value">{stat.value}</div>
                <div className="am-mini-label">{stat.label}</div>
                <div className="am-mini-detail">{stat.detail}</div>
              </div>
            ))}
          </div>
        </div>
      );
    case 'qa':
      return (
        <div className="am-qas">
          {page.items?.map((item) => (
            <div key={item.q} className={`am-qa am-tone-${item.tone}`}>
              <div className="am-q">{item.q}</div>
              <div className="am-a">{item.a}</div>
            </div>
          ))}
        </div>
      );
    case 'video':
      return (
        <div className="am-video">
          <div className="am-video-slot">
            <div className="am-play">▶</div>
            <div className="am-video-name">{page.video_label}</div>
            <div className="am-video-hint">{page.video_hint}</div>
          </div>
          <div className="am-fields">
            {page.fields?.map(([key, value]) => (
              <div key={key} className="am-field">
                <div className="am-field-key">{key}</div>
                <div className="am-field-value">{value}</div>
              </div>
            ))}
          </div>
        </div>
      );
    case 'narrative':
      return (
        <div className="am-narrative">
          {page.paragraphs?.map((paragraph) => (
            <p key={paragraph}>{emphasised(paragraph)}</p>
          ))}
        </div>
      );
    default:
      return <div className="am-question">{page.question}</div>;
  }
}

const mainTotal = pagesData.filter((p) => !p.appendix).length;

function makePage(page: PageData, index: number): Page {
  const cover = page.layout === 'cover' || page.layout === 'divider';
  const label = page.appendix
    ? `附錄 A${pagesData.slice(0, index + 1).filter((p) => p.appendix).length}`
    : `${pagesData.slice(0, index + 1).filter((p) => !p.appendix).length} / ${mainTotal}`;
  const Slide: Page = () => (
    <div className={cover ? 'am-page am-cover' : 'am-page'}>
      <div className="am-kicker">{page.kicker}</div>
      <h1 className="am-title">{page.title}</h1>
      {page.subtitle ? <div className="am-subtitle">{page.subtitle}</div> : null}
      <div className="am-body">{body(page)}</div>
      {page.meta ? <div className="am-meta">{page.meta}</div> : null}
      <div className="am-foot">
        <span>{content.footer}</span>
        <span>{label}</span>
      </div>
    </div>
  );
  return Slide;
}

export const meta: SlideMeta = { title: content.title };

export const transition: SlideTransition = {
  duration: 320,
  enter: {
    keyframes: [
      { opacity: 0, transform: 'translateY(18px)' },
      { opacity: 1, transform: 'translateY(0)' },
    ],
    easing: 'ease-out',
  },
};

export const notes: (string | undefined)[] = pagesData.map((page) => page.notes);

export default pagesData.map(makePage);
