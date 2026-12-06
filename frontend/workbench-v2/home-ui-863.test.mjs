import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';

const read = f => readFile(new URL('./' + f, import.meta.url), 'utf8');

test('#863 search box neither shows nor switches the parser; the admin setting decides it', async () => {
  const view = await read('nl-spotlight-view.mjs');
  assert.doesNotMatch(view, /解析方式|el\('select'|selectedMode|MODE_NAME|PARSER_MODES/);
  assert.match(view, /const chosenMode = \(\) => getMode\(\);/);
  assert.match(view, /const source = run\(\), mode = chosenMode\(\);/);
  assert.match(view, /const result = await call\(source, text, mode, options\);/);
  const shell = await read('ui-shell.mjs');
  assert.match(shell, /getMode: \(\) => settings\.nlParser/);
  assert.match(shell, /logEvent\('自然語言解析 · ' \+ result\.parser, 'OBSERVED'\)/);
  assert.match(await read('admin-ui.mjs'), /nlParser/);
});

test('#863 cover 後台, admin side brand and front brand have ≥44 px hit targets', async () => {
  const css = await read('ui.css');
  assert.match(css, /\.ui-cover-bar\{padding:40px 56px 0\}/);
  assert.match(css, /\.ui-cover-bar \.ui-admin-link\{[^}]*min-height:44px/);
  assert.match(css, /\.ui-side \.ui-side-brand\{[^}]*min-height:52px/);
  assert.match(css, /\.ui-brand\{display:inline-flex;[^}]*min-height:44px/);
  assert.match(css, /:focus-visible\{outline:2px solid var\(--accent\)/);
});

test('#863 cover subtitle spells 數位孿生', async () => {
  const shell = await read('ui-shell.mjs');
  assert.ok(shell.includes('Agentic 驅動之智慧監控數位孿生系統'));
  assert.ok(!shell.includes('數位學生'));
});
