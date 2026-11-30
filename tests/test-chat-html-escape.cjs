// #11: chat text and third-party emote data cannot inject markup in the WebKit overlay.
const test = require("node:test");
const assert = require("node:assert");
const fs = require("fs");
const path = require("path");

const html = fs.readFileSync(path.join(__dirname, "../defaults/twitch_overlay/chat.html"), "utf8");
const grab = (name) => {
  const start = html.indexOf(`function ${name}(`);
  let depth = 0, i = html.indexOf("{", start);
  for (; i < html.length; i++) {
    if (html[i] === "{") depth++;
    else if (html[i] === "}" && --depth === 0) break;
  }
  return html.slice(start, i + 1);
};
const CFG = { thirdParty: true };
const emoteMap = new Map();
const api = new Function("CFG", "emoteMap",
  [grab("esc"), grab("safeUrl"), grab("addEmote"), grab("renderText")].join("\n")
  + "\nreturn { esc, safeUrl, addEmote, renderText };")(CFG, emoteMap);
const { esc, safeUrl, addEmote, renderText } = api;

test("quotes are escaped for attributes", () => {
  assert.strictEqual(esc(`a"b'<c>&`), "a&quot;b&#39;&lt;c&gt;&amp;");
});

test("only https images are accepted", () => {
  assert.strictEqual(safeUrl("javascript:alert(1)"), "");
  assert.strictEqual(safeUrl("http://x/a.png"), "");
  assert.strictEqual(safeUrl("https://cdn.7tv.app/emote/1/1x.webp"), "https://cdn.7tv.app/emote/1/1x.webp");
});

test("a hostile emote name or url stays inside its attribute", () => {
  addEmote(`x"onerror="alert(1)`, `https://e/a.png"onerror="alert(1)`);
  addEmote("bad", "javascript:alert(1)");
  const out = renderText(`x"onerror="alert(1) bad`, "");
  assert.ok(!/"onerror="/.test(out), out);
  assert.ok(!out.includes("javascript:"), out);
});

test("a hostile native emote id is not turned into an image", () => {
  const out = renderText("Kappa", `1"onerror="x:0-4`);
  assert.ok(!out.includes("<img"), out);
});
