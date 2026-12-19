// #32: the panel's own controls keep the behaviour of Steam's.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const ts = require('typescript');

const createElement = (type, props, ...children) => ({ type, props: { ...props, children } });
const React = { createElement, Fragment: 'Fragment' };
const ui = { DialogButton: 'DialogButton', SliderField: 'SteamSlider', TextField: 'SteamText', PanelSection: 'SteamSection' };
const ctx = { exports: {}, React, require: n => n === 'react' ? { useState: v => [v, () => {}] }
  : n === '@decky/ui' ? ui : n === './Styled' ? { TWITCH: '#9146ff', focusHalo: () => ({}) } : { IcChevron: 'IcChevron' } };
vm.runInNewContext(ts.transpileModule(fs.readFileSync(path.join(__dirname, '../src/components/Kit.tsx'), 'utf8'),
  { compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2020, jsx: ts.JsxEmit.React } }).outputText, ctx);
const { ToggleField, Fold, SliderField, TextField, Kit, splitValue } = ctx.exports;
const render = el => typeof el?.type === 'function' ? render(el.type({ ...el.props })) : el;
const all = (el, type, out = []) => {
  if (Array.isArray(el)) { el.forEach(e => all(e, type, out)); return out; }
  el = render(el);
  if (!el || typeof el !== 'object') return out;
  if (el.type === type) out.push(el);
  return all([].concat(el.props?.children ?? []), type, out);
};

test('a toggle asks for the opposite value and tells its state', () => {
  for (const checked of [true, false]) {
    const asked = [];
    const [btn] = all(ToggleField({ label: 'x', checked, onChange: v => asked.push(v) }), 'DialogButton');
    assert.equal(btn.props['aria-checked'], checked);
    btn.props.onClick();
    assert.deepEqual(asked, [!checked]);
  }
});

test('folded settings are not mounted until they are opened', () => {
  const body = createElement('settings', {});
  assert.equal(all(Fold({ title: 'T', open: false, onToggle() {}, children: body }), 'settings').length, 0);
  assert.equal(all(Fold({ title: 'T', open: true, onToggle() {}, children: body }), 'settings').length, 1);
});

test('slider and text field still hand everything to Steam', () => {
  const onChange = () => {};
  const [slider] = all(SliderField({ label: 'Game 100 %', value: 5, min: 0, max: 9, step: 1, showValue: false, onChange }), 'SteamSlider');
  for (const [k, v] of Object.entries({ value: 5, min: 0, max: 9, step: 1, showValue: false, onChange })) assert.equal(slider.props[k], v, k);
  const [input] = all(TextField({ label: 'Key', value: 'v', bIsPassword: true, onChange }), 'SteamText');
  assert.equal(input.props.bIsPassword, true);
  assert.equal(input.props.onChange, onChange);
});

test('a slider label is split only when it ends with its value', () => {
  const s = l => [...splitValue(l)];
  assert.deepEqual(s('Débit vidéo 4500 kbps'), ['Débit vidéo', '4500 kbps']);
  assert.deepEqual(s('Jeu 100 %'), ['Jeu', '100 %']);
  assert.deepEqual(s('Opacity: 62%'), ['Opacity', '62%']);
  assert.deepEqual(s('不透明度：62%'), ['不透明度', '62%']);
  assert.deepEqual(s('音量62%'), ['音量62%', '']);
  assert.deepEqual(s('No number'), ['No number', '']);
});

test('the style sheet survives Steam dropping a class', () => {
  const css = all(Kit({ children: [] }), 'style')[0].props.children.join('');
  assert.doesNotMatch(css, /undefined|null/);
});

test('a slider may shrink to its card instead of keeping Steam\'s fixed width', () => {
  ui.gamepadDialogClasses = { Field: 'F', FieldChildrenWithIcon: 'Row', FieldChildrenInner: 'Inner', FieldLabelRow: 'LabelRow', FieldLabel: 'Label' };
  const css = [].concat(all(Kit({ children: null }), 'style')[0].props.children).join('');
  delete ui.gamepadDialogClasses;
  assert.match(css, /\.bc-slider \.F\.F\.F \.Row \{ min-width: 0 !important; max-width: 100%; width: 100%;/);
  assert.match(css, /\.bc-slider \.F\.F\.F \.Inner \{ min-width: 0 !important;/);
});

test('accessibility: tabs say which one is open, Steam contrast and motion options count', () => {
  const src = f => fs.readFileSync(path.join(__dirname, '../src', f), 'utf8');
  assert.match(src('index.tsx'), /role="tab" aria-selected=\{!!active\}/);
  assert.match(src('index.tsx'), /role="tablist"/);
  assert.match(src('components/Kit.tsx'), /prefers-contrast: more[\s\S]*prefers-reduced-motion: reduce/);
  assert.match(src('components/Icons.tsx'), /<C aria-hidden="true"/);
});

test('a Steam class with two names still gives valid rules, and the slider keeps our colour', () => {
  ui.gamepadDialogClasses = { Field: 'Aa- Bb-' };
  const [style] = all(Kit({ children: null }), 'style');
  delete ui.gamepadDialogClasses;
  const css = [].concat(style.props.children).join('');
  assert.match(css, /\.Aa-\.Aa-/);
  assert.doesNotMatch(css, /Bb-/);
  assert.match(css, /\.bc-slider \.SliderTrack\.SliderTrack \{ --left-track-color: #9146ff/);
});

test('up and down keep the column in every row', () => {
  for (const f of ['index.tsx', 'ExpandedFrame.tsx']) {
    const src = fs.readFileSync(path.join(__dirname, '../src', f), 'utf8');
    for (const m of src.matchAll(/flow-children="row"/g))
      assert.match(src.slice(m.index, m.index + 120), /MAINTAIN_X/, f);
  }
});
