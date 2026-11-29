// Browser network guard for scripts/demo_gate.py (#849). The browser tests load this module in place of
// playwright-core (PLAYWRIGHT_CORE_MODULE), so a test (for example the admin page's LIVE status probe)
// cannot reach the running demo or live servers. Three layers, because each covers what the others miss:
//  - page routes refuse and log every request to an origin other than the gate's own servers;
//  - Chrome cannot resolve the protected ports at all, which also stops redirects and WebSockets,
//    neither of which passes through a route;
//  - page.request / context.request run in Node, so they are limited to the allowed origins, without redirects.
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
const ports = need('DEMO_GATE_PROTECTED_PORTS').split(',');

// Matches network URLs whose origin is not one of ``origins`` (data: and blob: are never matched).
export function outsidePattern(origins) {
  const escaped = origins.map(origin => origin.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('|');
  return new RegExp(`^(?!(?:${escaped})/)(?:https?|wss?):`, 'i');
}

export function resolverRules(blockedPorts) {
  const rules = blockedPorts.flatMap(port => ['127.0.0.1', 'localhost', '[::1]'].map(host => `MAP ${host}:${port} ~NOTFOUND`));
  return `--host-resolver-rules=${rules.join(', ')}`;
}

const refuse = (method, url, path) => appendFileSync(log, `BLOCKED ${method} ${url} ${path}\n`);

function guardRequests(api) {
  const send = api.fetch.bind(api);   // get(), post() and the other methods all go through fetch()
  api.fetch = async (target, options = {}) => {
    const text = typeof target === 'string';
    const href = text ? target : target.url();
    const method = String(options.method ?? (text ? 'GET' : target.method())).toUpperCase();
    const url = URL.canParse(href) ? new URL(href) : null;
    if (!url || !allowed.includes(url.origin)) {
      refuse(method, url?.origin ?? 'relative-url', url?.pathname ?? href);
      throw new Error('DEMO_GATE_REFUSED_REQUEST');
    }
    return send(target, {...options, maxRedirects: 0});
  };
}

async function guard(context) {
  guardRequests(context.request);
  await context.route(outsidePattern(allowed), route => {
    const request = route.request(), url = new URL(request.url());
    refuse(request.method(), url.origin, url.pathname);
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
    if (property === 'launch') return async (options = {}) => {
      const browser = await target.launch({...options, args: [...(options.args ?? []), resolverRules(ports)]});
      appendFileSync(log, 'GUARD_ACTIVE\n');
      return guardBrowser(browser);
    };
    if (unguarded.has(property)) return () => { throw new Error('DEMO_GATE_UNGUARDED_BROWSER_ENTRY:' + String(property)); };
    const value = Reflect.get(target, property);
    return typeof value === 'function' ? value.bind(target) : value;
  },
});
