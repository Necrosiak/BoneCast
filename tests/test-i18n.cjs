const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const vm = require('node:vm');
const ts = require('typescript');

const overlay = require('../defaults/twitch_overlay/overlay_i18n.json');
const compiled = new Map();
function load(file, globals = {}) {
  if (!compiled.has(file)) {
    const source = fs.readFileSync(path.join(__dirname, '../src', file + '.ts'), 'utf8');
    const result = ts.transpileModule(source, {
      compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2020 },
    });
    compiled.set(file, result.outputText);
  }
  const exports = {};
  vm.runInNewContext(compiled.get(file) + (file === 'i18n' ? '\nexports.english = T.en;' : ''), {
    exports, require: relative => load(relative, globals), ...globals,
  });
  return exports;
}

function panel(steam, browser) {
  return load('i18n', {
    window: { LocalizationManager: { m_strLanguage: steam } },
    navigator: { language: browser },
  });
}

test('Steam preference wins and recognizes the CJK language tokens', () => {
  for (const [steam, expected] of Object.entries({
    schinese: 'zh-CN', tchinese: 'zh-TW', japanese: 'ja', koreana: 'ko', german: 'de',
    'zh_Hant_HK': 'zh-TW', 'ja-JP': 'ja',
  })) assert.equal(panel(steam, 'en-US').currentLocale(), expected);
  assert.equal(panel('english', 'zh-TW').currentLocale(), 'en');
});

test('browser fallback preserves Chinese script and region', () => {
  for (const [browser, expected] of Object.entries({
    zh: 'zh-CN', 'zh-CN': 'zh-CN', 'zh-SG': 'zh-CN', 'zh-Hans': 'zh-CN',
    'zh-TW': 'zh-TW', 'zh-HK': 'zh-TW', 'zh-MO': 'zh-TW', 'zh-Hant': 'zh-TW',
    'zh-Hant-CN': 'zh-TW', 'zh-Hans-TW': 'zh-CN', 'ja-JP': 'ja', 'ko-KR': 'ko',
    'pt-BR': 'pt', 'fi-FI': 'en',
  })) assert.equal(panel('unknown', browser).currentLocale(), expected, browser);
});

const placeholders = value => [...value.matchAll(/\{[A-Za-z_]+\}/g)].map(match => match[0]).sort();

function checkCatalog(catalog, english, label) {
  assert.deepEqual(Object.keys(catalog).sort(), Object.keys(english).sort(), label);
  for (const key of Object.keys(english)) {
    assert.ok(catalog[key].trim(), label + ' ' + key);
    assert.deepEqual(placeholders(catalog[key]), placeholders(english[key]), label + ' ' + key);
  }
}

test('CJK catalogs cover every English panel and overlay key and preserve placeholders', () => {
  const { english } = panel('english', 'en-US');
  for (const locale of ['zh-CN', 'zh-TW', 'ja', 'ko']) {
    checkCatalog(load('locales/' + locale).default, english, locale);
    checkCatalog(overlay[locale], overlay.en, locale + ' overlay');
  }
});

test('CJK labels render with literal interpolated channel names', () => {
  for (const [locale, label] of Object.entries({
    'zh-CN': '开始直播', 'zh-TW': '開始直播', ja: '配信を開始', ko: '방송 시작',
  })) {
    const instance = panel(null, locale);
    assert.equal(instance.t('go_live'), label);
    assert.match(instance.t('yt_channel_current', { ch: '@例' }), /@例/);
    assert.equal(instance.t('unknown-key'), 'unknown-key');
  }
});
