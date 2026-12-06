// #25: the drop-down hands the controller focus back to its button when its menu closes.
const assert = require("node:assert/strict"), fs = require("fs"), vm = require("vm"), ts = require("typescript");
const source = fs.readFileSync("src/components/FocusSafeDropdown.tsx", "utf8");
const createElement = (type, props, ...children) => ({ type, props: { ...props, children } });
const React = { createElement, useRef: v => ({ current: v }), useEffect: () => {} };
const ui = { DropdownItem: "DropdownItem" };
const ctx = { exports: {}, window: {}, React, require: n => n === "react" ? React : ui };
vm.runInNewContext(ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.CommonJS, jsx: ts.JsxEmit.React } }).outputText, ctx);
const { FocusSafeDropdown, takeNavFocus } = ctx.exports;

// The wrapper is identified by the drop-down's label, so it can be found again after a redraw.
const tree = FocusSafeDropdown({ label: "Noise reduction", rgOptions: [], selectedOption: "off" });
assert.equal(tree.type, "div");
assert.equal(tree.props["data-bc-dropdown"], "Noise reduction");
assert.equal(tree.props.children[0].type, "DropdownItem");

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
console.log("PASS focus-safe drop-down: stable id, navigation focus and fallback");
