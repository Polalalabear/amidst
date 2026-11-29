// Amidst report deck. Text and speaker notes live in content.json, styles in assets/deck.css;
// report/slides/build_print.py renders the same two files into the printable PDF deck.
import { Step, Steps, type Page, type SlideMeta, type SlideTransition } from '@open-slide/core';
import type { ReactNode } from 'react';
import './assets/deck.css';
import architecture from './assets/fig9_system_architecture_wide.svg';
import decisionFlow from './assets/fig10_decision_flow_wide.svg';
import scenarios from './assets/fig11_scenario_types.svg';
import summary from './assets/fig12_hard_case_summary_wide.svg';
import shotCameraSwitch from './assets/shot_camera_switch.jpg';
import shotEightCameras from './assets/shot_eight_cameras.jpg';
import shotEvidenceReview from './assets/shot_evidence_review.jpg';
import shotQuery from './assets/shot_query.jpg';
import shotScene from './assets/shot_scene.jpg';
import content from './content.json';

const FIGURES: Record<string, string> = {
  'fig9_system_architecture_wide.svg': architecture,
  'fig10_decision_flow_wide.svg': decisionFlow,
  'fig11_scenario_types.svg': scenarios,
  'fig12_hard_case_summary_wide.svg': summary,
  'shot_scene.jpg': shotScene,
  'shot_query.jpg': shotQuery,
  'shot_eight_cameras.jpg': shotEightCameras,
  'shot_camera_switch.jpg': shotCameraSwitch,
  'shot_evidence_review.jpg': shotEvidenceReview,
};

type PageData = {
  layout: string;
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
  cards?: { tone: string; heading: string; body: string }[];
  stats?: { tone: string; value: string; label: string; detail: string }[];
  paragraphs?: string[];
  screenshot?: string;
  steps?: { heading: string; body: string }[];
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
                <p>{card.body}</p>
              </div>
            ))}
          </div>
          <div className="am-callout">{page.callout}</div>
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
          <div className="am-callout">{page.callout}</div>
        </>
      );
    case 'stats':
      return (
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
                <div className="am-step-number">{index + 1}</div>
                <h3>{step.heading}</h3>
                <p>{step.body}</p>
              </div>
            ))}
          </div>
          <div className="am-callout">{page.callout}</div>
        </>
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

function makePage(page: PageData, index: number): Page {
  const cover = page.layout === 'cover';
  const Slide: Page = () => (
    <div className={cover ? 'am-page am-cover' : 'am-page'}>
      <div className="am-kicker">{page.kicker}</div>
      <h1 className="am-title">{page.title}</h1>
      {cover ? <div className="am-subtitle">{page.subtitle}</div> : null}
      <div className="am-body">{body(page)}</div>
      {cover ? <div className="am-meta">{page.meta}</div> : null}
      <div className="am-foot">
        <span>{content.footer}</span>
        <span>
          {index + 1} / {pagesData.length}
        </span>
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
