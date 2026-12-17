// #32: status box at the top of the menu, and the rules of the new Live tab.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const ts = require('typescript');

const read = f => fs.readFileSync(path.join(__dirname, '../src', f), 'utf8');
const ctx = { exports: {} };
vm.runInNewContext(ts.transpileModule(read('liveStatus.ts'), { compilerOptions: {
  module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2020 } }).outputText, ctx);
const { statusCells, activePlatform, healthLevel } = ctx.exports;

const live = { streaming: true, platform: 'twitch', mic: true, mic_muted: false };
const good = { live: true, has_data: true, speed: 1, drop_rate: 0, audio: { game: true, mic: { muted: false, attached: true } } };
const cam = { live: true, settings: { on: true } };
const brief = (s, h, c) => {
  const r = statusCells(s, h, c);
  return [r.stream, r.mic, r.cam].map(x => x.key + ':' + x.level).concat('dot:' + r.dot).join(' ');
};

test('offline, everything is grey, even before the first answer', () => {
  const grey = 'status_offline:off status_na:off status_na:off dot:off';
  assert.equal(brief(null, null, null), grey);
  assert.equal(brief({ streaming: false, mic: false }, null, cam), grey);
});

test('a healthy live is green', () => {
  assert.equal(brief(live, good, cam), 'status_live:ok status_capturing:ok status_capturing:ok dot:ok');
});

test('a microphone or webcam that is not used stays grey, not red', () => {
  assert.equal(brief({ ...live, mic: false }, good, { live: false, settings: { on: false } }),
    'status_live:ok status_unused:off status_unused:off dot:ok');
});

test('red is for a muted microphone and for what should be captured but is not', () => {
  assert.match(brief({ ...live, mic_muted: true }, good, cam), /health_mic_muted:bad/);
  const lost = { ...good, audio: { game: true, mic: { muted: false, attached: false } } };
  assert.match(brief(live, lost, { live: false, settings: { on: true } }), /health_sound_none:bad health_sound_none:bad dot:warn/);
});

test('a webcam unplugged during the live is red until it comes back', () => {
  assert.match(brief(live, good, { ...cam, lost: true }), /health_sound_none:bad dot/);
});

test('the break screen hides the webcam', () => {
  assert.match(brief({ ...live, brb: true, mic_muted: true }, good, cam), /status_hidden:warn/);
});

test('a recording is not called a live, and a reconnection shows', () => {
  assert.match(brief({ ...live, platform: 'record', record_only: true }, good, cam), /^status_recording:ok/);
  assert.equal(brief({ streaming: false, resuming: 'youtube' }, null, null),
    'status_reconnecting:warn status_na:off status_na:off dot:warn');
});

test('the platform list is locked by a live, a recording and a reconnection', () => {
  assert.equal(activePlatform(null), null);
  assert.equal(activePlatform({ streaming: false, resuming: null }), null);
  assert.equal(activePlatform(live), 'twitch');
  assert.equal(activePlatform({ streaming: true, platform: 'record', record_only: true }), 'record');
  assert.equal(activePlatform({ streaming: false, resuming: 'custom' }), 'custom');
  assert.match(read('index.tsx'), /selectedOption=\{platform\} disabled=\{!!active\}/);
});

test('the health level still flags stalls and drops', () => {
  assert.equal(healthLevel(good), 'ok');
  assert.equal(healthLevel({ ...good, stale: true }), 'bad');
  assert.equal(healthLevel({ ...good, drop_rate: 2 }), 'bad');
  assert.equal(healthLevel({ has_data: false }), 'warn');
});

// Every text the menu asks for must exist in the nine built-in languages.
test('every label of the panel exists in every built-in language', () => {
  const js = f => ts.transpileModule(read(f), { compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2020 } }).outputText;
  const i18n = {};
  vm.runInNewContext(js('i18n.ts') + '\nexports.T = T;', { exports: i18n, window: {}, navigator: {},
    require: f => { const e = {}; vm.runInNewContext(js(f + '.ts'), { exports: e }); return e; } });
  const used = new Set([...read('index.tsx').matchAll(/\bt\("([a-z_0-9]+)"/g)].map(m => m[1]));
  for (const m of read('liveStatus.ts').matchAll(/key: (?:[^}]*?)"([a-z_]+)"(?: : "([a-z_]+)")?/g))
    for (const k of m.slice(1)) if (k && k !== 'status_live') used.add(k);
  for (const [locale, dict] of Object.entries(i18n.T))
    for (const key of used) if (!key.endsWith('_')) assert.ok(dict[key], locale + ' ' + key);
});
