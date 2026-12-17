// #34: the crop option is only offered on screens taller than 16:9.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const ts = require('typescript');

const src = fs.readFileSync(path.join(__dirname, '../src/index.tsx'), 'utf8').replace(/\r\n/g, '\n');
const code = src.slice(src.indexOf('const tallerThan16by9'), src.indexOf('function StreamSettings('));
const ctx = {};
vm.runInNewContext(ts.transpileModule(code + '\ntall = tallerThan16by9;', { compilerOptions: { module: ts.ModuleKind.CommonJS } }).outputText, ctx);
const tall = ctx.tall;

test('16:9 and wider screens do not get the option', () => {
  // 1500×843 is what Steam reports for a 1920×1080 screen with a 1.28 scale.
  for (const s of [[1920, 1080], [1500, 843], [1280, 720], [3840, 2160], [1366, 768], [1360, 768], [2560, 1080], [3440, 1440]])
    assert.equal(tall(...s), false, s.join('x'));
});
test('16:10 and 4:3 screens get it', () => {
  for (const s of [[1280, 800], [1000, 625], [2560, 1600], [1024, 768]]) assert.equal(tall(...s), true, s.join('x'));
});
test('an unreadable size does not hide it', () => {
  for (const s of [[0, 0], [1, 1]]) assert.equal(tall(...s), null, s.join('x'));
});
test('an option already on stays visible so it can be turned off', () => {
  assert.match(src, /tall !== false \|\| !!st\.crop_16_9/);
});
