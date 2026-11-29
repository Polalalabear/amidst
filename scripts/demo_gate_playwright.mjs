// Browser network guard for scripts/demo_gate.py (#849). The browser tests load this module in place of
// playwright-core (PLAYWRIGHT_CORE_MODULE). Every request to an origin other than the gate's own servers is
// refused and logged, so a test page (for example the admin page's LIVE status probe) cannot reach the
// running demo or live servers.
import {appendFileSync} from 'node:fs';
import {pathToFileURL} from 'node:url';

const need = name => {
  const value = process.env[name];
  if (!value) throw new Error('DEMO_GATE_ENV_MISSING:' + name);
  return value;
};
const real = await import(pathToFileURL(need('DEMO_GATE_PLAYWRIGHT')).href);
const log = need('DEMO_GATE_NETWORK_LOG');
const allowed = need('DEMO_GATE_ALLOWED_ORIGINS').split(',');

// Matches network URLs whose origin is not one of ``origins`` (data: and blob: are never matched).
export function outsidePattern(origins) {
  const escaped = origins.map(origin => origin.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('|');
  return new RegExp(`^(?!(?:${escaped})/)(?:https?|wss?):`, 'i');
}

async function guard(context) {
  await context.route(outsidePattern(allowed), route => {
    const request = route.request(), url = new URL(request.url());
    appendFileSync(log, `BLOCKED ${request.method()} ${url.origin} ${url.pathname}\n`);
    return route.abort('connectionrefused');
  });
}

function guardBrowser(browser) {
  const newContext = browser.newContext.bind(browser);
  browser.newContext = async options => {
    const context = await newContext({...options, serviceWorkers: 'block'});
    await guard(context);
    return context;
  };
  // Replaced as well, so a page can never be created in an unguarded context.
  browser.newPage = async options => {
    const context = await browser.newContext(options);
    const page = await context.newPage();
    page.once('close', () => context.close().catch(() => {}));
    return page;
  };
  return browser;
}

const unguarded = new Set(['launchPersistentContext', 'launchServer', 'connect', 'connectOverCDP']);
export const chromium = new Proxy(real.chromium, {
  get(target, property) {
    if (property === 'launch') return async (...args) => {
      const browser = await target.launch(...args);
      appendFileSync(log, 'GUARD_ACTIVE\n');
      return guardBrowser(browser);
    };
    if (unguarded.has(property)) return () => { throw new Error('DEMO_GATE_UNGUARDED_BROWSER_ENTRY:' + String(property)); };
    const value = Reflect.get(target, property);
    return typeof value === 'function' ? value.bind(target) : value;
  },
});
