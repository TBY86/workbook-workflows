// Loads the real glossary.js (and fuse.min.js when present) in a sandbox and
// reports how each carrier text resolves: exact key, alias, fuzzy, or none.
// Usage: node glossaryProbe.js <glossary.js> <fuse.min.js|-> < carriers.json
'use strict';
const fs = require('fs'), vm = require('vm');
const [glossaryPath, fusePath] = process.argv.slice(2);
const noop = () => {};
const el = () => ({ addEventListener: noop, setAttribute: noop, appendChild: noop, classList: { add: noop, remove: noop, contains: () => false }, style: {}, querySelectorAll: () => [], querySelector: () => null });
const ctx = { console: { log: noop, warn: noop, info: noop, error: noop, debug: noop }, setTimeout: noop, clearTimeout: noop,
  localStorage: { getItem: () => null, setItem: noop, removeItem: noop }, sessionStorage: { getItem: () => null, setItem: noop },
  document: Object.assign(el(), { readyState: 'loading', createElement: el, body: el(), documentElement: el(), getElementById: () => null }),
  matchMedia: () => ({ matches: false, addEventListener: noop }), location: { search: '', hash: '' } };
ctx.window = ctx; ctx.self = ctx; ctx.globalThis = ctx;
vm.createContext(ctx);
if (fusePath && fusePath !== '-' && fs.existsSync(fusePath)) vm.runInContext(fs.readFileSync(fusePath, 'utf8'), ctx, { filename: 'fuse.min.js' });
else vm.runInContext('class Fuse { constructor(){} search(){ return []; } }', ctx);
const src = fs.readFileSync(glossaryPath, 'utf8').replace(/^(const|let) (glossaryRegistry|glossaryAliasLookup|glossaryFuse|glossaryKeys|quizRegistry)\b/gm, 'var $2');
vm.runInContext(src, ctx, { filename: 'glossary.js' });
const reg = ctx.glossaryRegistry || {};
const carriers = JSON.parse(fs.readFileSync(0, 'utf8'));
const out = carriers.map(c => {
  const text = c.text;
  const key = ctx.textToRegistryKey(text);
  let how = 'none', resolved = null;
  if (reg[key]) { how = 'exact'; resolved = key; }
  else if (typeof ctx.lookupRegistryEntry === 'function') {
    const e = ctx.lookupRegistryEntry(text);
    if (e) { resolved = Object.keys(reg).find(k => reg[k] === e) || '?';
      const alias = ctx.glossaryAliasLookup && ctx.glossaryAliasLookup.get(key);
      how = alias ? 'alias' : 'fuzzy'; }
  }
  return Object.assign({}, c, { key, how, resolved, label: resolved && reg[resolved] ? reg[resolved].termLabel : null });
});
process.stdout.write(JSON.stringify({ registryKeys: Object.keys(reg).length, carriers: out }));
