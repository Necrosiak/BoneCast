// #25: the drop-down hands the controller focus back to its button when its menu closes.
const assert = require("node:assert/strict"), fs = require("fs"), vm = require("vm"), ts = require("typescript");
const source = fs.readFileSync("src/components/FocusSafeDropdown.tsx", "utf8");
const createElement = (type, props, ...children) => ({ type, props: { ...props, children } });
const React = { createElement, useRef: v => ({ current: v }), useEffect: () => {}, useState: v => [v, () => {}], forwardRef: f => f };
const ui = { Dropdown: "Dropdown", DialogButton: "DialogButton" };
const ctx = { exports: {}, window: {}, React, require: n => n === "react" ? React : ui };
vm.runInNewContext(ts.transpileModule(source, { compilerOptions: { target: ts.ScriptTarget.ES2020, module: ts.ModuleKind.CommonJS, jsx: ts.JsxEmit.React } }).outputText, ctx);
const { FocusSafeDropdown, takeNavFocus } = ctx.exports;

// The wrapper is identified by the drop-down's label, so it can be found again after a redraw.
const tree = FocusSafeDropdown({ label: "Noise reduction", rgOptions: [], selectedOption: "off" });
assert.equal(tree.type, "div");
assert.equal(tree.props["data-bc-dropdown"], "Noise reduction");
const list = tree.props.children.find(c => c?.type === "Dropdown");
assert.ok(list, "Steam's own drop-down keeps handling the menu");
// Steam needs the button's element to place its menu, and its click handler.
const open = () => {}, anchor = () => {};
const button = list.props.renderButton({ onClick: open, role: "combobox", children: "720p" }, anchor);
assert.equal(button.type, "DialogButton");
assert.equal(button.props.ref, anchor);
assert.equal(button.props.onClick, open);
assert.equal(button.props.role, "combobox");

// The focus goes through Steam's navigation tree: the button's node takes it.
const btn = { tag: "button" }, other = { tag: "toggle" };
let taken = null;
const node = (el, kids = []) => ({ m_element: el, m_rgChildren: kids, BTakeFocus() { taken = el; return true; } });
ctx.window.FocusNavController = { GetActiveContext: () => ({ m_LastActiveNavTree: { Root: node(null, [node(other), node(null, [node(btn)])]) } }) };
assert.equal(takeNavFocus(btn), true);
assert.equal(taken, btn);

// Without Steam's navigation API, it reports failure so focus() can be used instead.
ctx.window.FocusNavController = undefined;
assert.equal(takeNavFocus(btn), false);

// Steam may return to the panel without a focused node after removing the
// selected menu item. Restore the drop-down even in that empty-focus state.
let activeTree, focused = null, tick, cleared = false;
const panel = { Root: node(null, [node(btn)]), GetLastFocusedNode: () => focused };
activeTree = panel;
ctx.window.FocusNavController = { GetActiveContext: () => ({ m_LastActiveNavTree: activeTree }) };
const box = { getAttribute: () => 'Resolution', contains: el => el === btn, querySelector: () => btn };
const doc = { querySelectorAll: () => [box], defaultView: {
  setInterval: cb => { tick = cb; return 42; }, clearInterval: id => { assert.equal(id, 42); cleared = true; },
} };
taken = null;
ctx.exports.refocusAfterMenu(doc, 'Resolution');
tick(); // No menu opened: do not steal focus.
assert.equal(taken, null);
activeTree = {}; tick(); // Menu is open.
activeTree = panel; focused = null; tick(); // Menu closes with no focused node.
assert.equal(taken, btn);
assert.equal(cleared, true);

// Reopening replaces the old pending operation; plugin unload releases both
// windows' listeners and timers, so a reload cannot accumulate focus handlers.
const timers = new Map(), listeners = new Map(); let timerId = 0;
function makeDocument() {
  return { querySelectorAll: () => [box],
    addEventListener: (type, cb) => listeners.set(cb, type),
    removeEventListener: (type, cb) => { assert.equal(listeners.get(cb), type); listeners.delete(cb); },
    defaultView: {
      setInterval: cb => { timers.set(++timerId, cb); return timerId; },
      clearInterval: id => timers.delete(id),
    },
  };
}
const qam = makeDocument(), expanded = makeDocument();
React.useEffect = cb => cb();
for (const ownerDocument of [qam, qam, expanded]) {
  React.useRef = () => ({current:{ownerDocument}});
  FocusSafeDropdown({label:'Resolution',rgOptions:[],selectedOption:720});
}
assert.equal(listeners.size, 2);
ctx.exports.refocusAfterMenu(qam, 'Resolution');
ctx.exports.refocusAfterMenu(qam, 'Resolution');
assert.equal(timers.size, 1);
ctx.exports.refocusAfterMenu(expanded, 'Resolution');
assert.equal(timers.size, 2);
ctx.exports.disposeDropdownFocus();
assert.equal(listeners.size, 0);
assert.equal(timers.size, 0);
ctx.exports.disposeDropdownFocus(); // Unloading twice is harmless.
React.useRef = () => ({current:{ownerDocument:qam}});
FocusSafeDropdown({label:'Resolution',rgOptions:[],selectedOption:720});
assert.equal(listeners.size, 1);
ctx.exports.disposeDropdownFocus();
console.log("PASS focus-safe drop-down: stable id, navigation focus and fallback");
