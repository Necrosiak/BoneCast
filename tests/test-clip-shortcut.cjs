// #30: the shortcut setting listens to Steam and to the controller directly.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const ts = require('typescript');

const src = fs.readFileSync(path.join(__dirname, '../src/clipShortcut.ts'), 'utf8');
const ctx = { exports: {}, setTimeout, clearTimeout, console, window: {} };
vm.runInNewContext(ts.transpileModule(src, { compilerOptions: {
  module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2020 } }).outputText, ctx);
const { pickChord, captureEither } = ctx.exports;
const plain = v => v && [...v];
const source = (value, ms) => {
  const s = { cancelled: false, cancel: () => { s.cancelled = true; } };
  s.promise = new Promise(ok => { if (ms != null) setTimeout(() => ok(value), ms); });
  return s;
};

test('direct reading only wins when it sees more than Steam', () => {
  assert.deepEqual(plain(pickChord(null, [45])), [45]);
  assert.deepEqual(plain(pickChord([0], [0, 45])), [0, 45]);
  assert.deepEqual(plain(pickChord([99], [45])), [45]);
  assert.deepEqual(plain(pickChord([0], [1])), [0]);
  assert.deepEqual(plain(pickChord([32, 33], [])), [32, 33]);
  assert.equal(pickChord(null, []), null);
});

test('a paddle Steam does not report is saved, and both sources stop', async () => {
  const steam = source(null), direct = source([45], 5);
  assert.deepEqual(plain(await captureEither(steam, direct, 20)), [45]);
  assert.ok(steam.cancelled && direct.cancelled);
});

test('an unavailable source does not end the wait for the other', async () => {
  assert.deepEqual(plain(await captureEither(source([44], 30), source([], 1), 5)), [44]);
  assert.deepEqual(plain(await captureEither(source(null, 1), source([45], 30), 5)), [45]);
  assert.equal(await captureEither(source(null, 1), source([], 1), 5), null);
});
