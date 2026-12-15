// Glossary registry and lookup. The glossary workflow adds entries inside each section's block.
// Stages: s1 = first encounter (bold + underlined), s2 = reminder (bold), s3 = quiz rung (gold, opens a short quiz),
// base = quiet support (no visual change). Marks in the page: <dfn data-gloss="s1">term</dfn>, <span data-gloss="s2">term</span>.

const glossaryRegistry = {
    // ---- SECTION 1 TERMS ----
};

// Alternate spellings that should open an existing entry: 'alternateKey' -> 'registryKey'.
const glossaryAliases = {
};
const glossaryAliasLookup = new Map(Object.entries(glossaryAliases));
const glossaryCarrierKeyOverrides = {};

function textToRegistryKey(text) {
    const carrier = text.trim().replace(/\s+/g, ' ');
    if (Object.prototype.hasOwnProperty.call(glossaryCarrierKeyOverrides, carrier)) return glossaryCarrierKeyOverrides[carrier];
    const articles = new Set(['the', 'a', 'an']);
    return text.trim().toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '')
        .replace(/[^a-z0-9\s]/g, '').split(/\s+/).filter(w => w && !articles.has(w))
        .map((w, i) => (i === 0 ? w : w.charAt(0).toUpperCase() + w.slice(1))).join('');
}

function lookupRegistryEntry(rawText) {
    const key = textToRegistryKey(rawText);
    if (glossaryRegistry[key]) return glossaryRegistry[key];
    const alias = glossaryAliasLookup.get(key);
    if (alias && glossaryRegistry[alias]) return glossaryRegistry[alias];
    for (const entry of Object.values(glossaryRegistry)) {
        if ((entry.lookupKeys || []).includes(key)) return entry;
    }
    return null;
}
