// Node tests for the browser client's pure parts: the writer's variant
// choice and the grounding check. Run: node --test tests/js/
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { chooseRung, probeDevice, measureBandwidth, checkGrounding, splitSentences,
         JUDGE_PROMPT, parseVerdict, Writer, WebSearch, composeAnswer } from '../../src/web_search_helper/assets/web-search.js';

const here = new URL('.', import.meta.url);
const plan = JSON.parse(readFileSync(new URL('../../src/web_search_helper/assets/writer-plan.json', here)));
const fixture = JSON.parse(readFileSync(new URL('choose-fixture.json', here)));

test('chooseRung agrees with best-engine on every fixture scenario', () => {
  // The fixture was computed by best_engine_ai_helper.browser.choose on the same
  // plan; tests/test_writer_parity.py regenerates it when best-engine is there.
  assert.ok(fixture.scenarios.length > 1000);
  for (const { device, expected } of fixture.scenarios) {
    const r = chooseRung(plan, device);
    const rung = r.candidate ? `${r.candidate.model}|${r.candidate.dtype}` : null;
    assert.deepEqual({ rung, reason: r.reason, seconds: r.seconds }, expected, JSON.stringify(device));
  }
});

const adapter = (f16) => ({ features: new Set(f16 ? ['shader-f16'] : []) });

test('probeDevice reads what the browser exposes, and only that', async () => {
  const env = { navigator: { userAgent: 'Mozilla/5.0 (Macintosh)', gpu: { requestAdapter: async () => adapter(true) } } };
  const d = await probeDevice(plan, env);
  assert.equal(d.webgpu, true); assert.equal(d.f16, true); assert.equal(d.mobile, false);
  assert.equal(d.device_memory_gb, undefined); assert.equal(d.storage_free_bytes, undefined);
  assert.equal(d.bandwidth_Bps, undefined);  // no fetch in this environment
});

test('probeDevice finds a cached rung and measures the line', async () => {
  const last = plan.candidates[plan.candidates.length - 1];   // the smallest rung
  const store = new Set(last.files);
  let t = 0;
  const env = {
    navigator: { userAgent: 'x', gpu: { requestAdapter: async () => adapter(true) }, deviceMemory: 8,
                 storage: { estimate: async () => ({ quota: 5e10, usage: 1e9 }) } },
    caches: { open: async () => ({ match: async (u) => (store.has(u) ? {} : undefined) }) },
    performance: { now: () => (t += 500) },               // each call: +0.5 s
    fetch: async (url, o) => ({ ok: true, arrayBuffer: async () => new ArrayBuffer(4_000_000) }),
  };
  const d = await probeDevice(plan, env);
  assert.deepEqual(d.cached, [`${last.model}|${last.dtype}`]);
  assert.equal(d.storage_free_bytes, 4.9e10);
  assert.equal(d.bandwidth_Bps, 16_000_000);             // two shards of 4 MB, together, in 0.5 s
  // 128 Mbit/s: no Gemma downloads within 180 s, so the cached rung wins.
  const r = chooseRung(plan, d);
  assert.equal(r.reason, 'cached');
  assert.equal(`${r.candidate.model}|${r.candidate.dtype}`, `${last.model}|${last.dtype}`);
});

test('a bandwidth probe too small or failed says nothing', async () => {
  const tiny = { performance: { now: (() => { let t = 0; return () => (t += 10); })() },
                 fetch: async () => ({ ok: true, arrayBuffer: async () => new ArrayBuffer(1000) }) };
  assert.equal(await measureBandwidth('u', 4e6, tiny), undefined);
  assert.equal(await measureBandwidth('u', 4e6, { fetch: async () => { throw new Error('x'); } }), undefined);
});

test('the probe times from the first byte', async () => {
  // Each request: 1 s before its first byte (redirect, latency), then four
  // chunks of 1 MB, 0.25 s apart.
  let t = 0;
  const chunks = () => { let k = 0; return { read: async () => {
    if (k === 4) return { done: true };
    t += k++ === 0 ? 1000 : 250;
    return { done: false, value: new Uint8Array(1_000_000) }; } }; };
  const env = { performance: { now: () => t },
                fetch: async () => ({ ok: true, body: { getReader: chunks } }) };
  // First byte at 1 s, last at 1.75 s: 3 MB in 0.75 s, the 1 s before it
  // left out. Timed over the whole request, it would say 4 MB / 1.75 s.
  assert.equal(await measureBandwidth('a', 4e6, env), 4e6);
  assert.equal(await measureBandwidth([], 4e6, env), undefined);
});

const ex = [
  { text: "La parabole de l'éléphant raconte des aveugles qui touchent chacun une partie de l'animal." },
  { text: 'Un agent reçoit des permissions et exécute des actions.' },
];

test('a cited, supported answer is grounded', () => {
  const g = checkGrounding("Des aveugles touchent chacun une partie de l'éléphant [1]. Un agent exécute des actions [2].", ex);
  assert.deepEqual(g.cited, [1, 2]);
  assert.equal(g.grounded, true);
});

test('invented sentences, bad citations and uncited answers are not', () => {
  assert.equal(checkGrounding('La tarte tatin se cuit caramélisée au four [1].', ex).grounded, false);
  assert.equal(checkGrounding("Des aveugles touchent l'éléphant [7].", ex).grounded, false);
  assert.equal(checkGrounding("Des aveugles touchent chacun une partie de l'éléphant.", ex).grounded, false);
});

test('sentences split on strong punctuation', () => {
  assert.deepEqual(splitSentences('Une phrase. Une autre ! Et M. Dupont dit oui.'), ['Une phrase.', 'Une autre !', 'Et M. Dupont dit oui.']);
});

test('oneSection keeps the answer in the section of the best sentence', async () => {
  const hit = (section, text) => ({ doc: 'Billet', section, url: '#' + section, text, o: [text.length], cos: [0] });
  const result = { sure: true, terms: ['dette', 'loueurs'], hits: [
    hit('Dette', 'La dette des loueurs de calcul grossit vite. Les banques prêtent aux loueurs contre leurs serveurs.'),
    hit('Chine', 'En Chine, la dette des loueurs suit un autre chemin, celui des banques publiques.'),
  ] };
  const mixed = await composeAnswer(result, { lang: 'fr' });
  const one = await composeAnswer(result, { lang: 'fr', oneSection: true });
  assert.ok(mixed.sources.length > 1);
  assert.deepEqual(one.sources.map((s) => s.section), ['Dette']);
  assert.ok(!one.text.includes('Chine'));
});

test('a suggested question is answered from the section of its first hit', async () => {
  const hit = (section, text, cos) => ({ doc: 'Billet', section, url: '#' + section, text, o: [text.length], cos: [cos] });
  // The second hit scores higher sentence by sentence; the index measured the first for the suggestion.
  const hits = [hit('Usage', 'De cet outil, je voulais deux choses.', 0.1),
                hit('Empreinte', 'Le comble : cette sauvegarde ajoute un commentaire.', 0.9)];
  const plain = await composeAnswer({ sure: true, terms: [], hits }, { lang: 'fr', oneSection: true });
  const sug = await composeAnswer({ sure: true, terms: [], hits, suggested: 'À quoi sert-il ?' }, { lang: 'fr', oneSection: true });
  assert.deepEqual(plain.sources.map((s) => s.section), ['Empreinte']);
  assert.deepEqual(sug.sources.map((s) => s.section), ['Usage']);
});

test('an aside (a figure caption) never opens the answer', async () => {
  const hit = (text, cos, meta) => ({ doc: 'Billet', section: 'Formulaire', url: '#f', text, o: [text.length], cos: [cos], meta });
  // The caption scores higher; the prose sentence still leads, the caption follows.
  const hits = [hit('Figure : Capture du formulaire de qr4prez, avec la photo carrée.', 0.9, { aside: true }),
                hit('Le formulaire demande un nom, une photo carrée et une personnalité.', 0.5)];
  for (const oneSection of [false, true]) {
    const r = await composeAnswer({ sure: true, terms: [], hits }, { lang: 'fr', oneSection });
    assert.ok(r.text.startsWith('Le formulaire'), r.text);
  }
  const alone = await composeAnswer({ sure: true, terms: [], hits: [hits[0]] }, { lang: 'fr' });
  assert.ok(alone.text.startsWith('Figure'));
});

test('French answers keep the space before a colon, English ones none', async () => {
  const r = (text, lang) => composeAnswer({ sure: true, terms: ['dette'], hits: [
    { doc: 'B', section: 'S', url: '', text, o: [text.length], cos: [0] }] }, { lang });
  assert.equal((await r('La dette des loueurs arrive : 215 milliards de dette.', 'fr')).text,
    'La dette des loueurs arrive\u00A0: 215 milliards de dette.');
  assert.equal((await r('La dette arrive vite ; 215 milliards de dette.', 'fr')).text.includes('vite\u202F;'), true);
  assert.equal((await r('The dette arrives : 215 billion of dette.', 'en')).text, 'The dette arrives: 215 billion of dette.');
});

// ---------------------------------------------------------- the judge --

test('the judge prompt is the twin of moderation.json', () => {
  const mod = JSON.parse(readFileSync(new URL('../../src/web_search_helper/assets/moderation.json', here)));
  assert.deepEqual(JUDGE_PROMPT, mod.judge);
});

test('verdicts parse like moderation.parse_verdict', () => {
  assert.equal(parseVerdict('BLOCK'), 'block');
  assert.equal(parseVerdict(' allow.'), 'allow');
  assert.equal(parseVerdict('<think>ALLOW? no</think>\nBLOCK'), 'block');
  assert.equal(parseVerdict('?'), null);
});

const fakeWriter = (reply) => {
  const w = new Writer({ model: 'm', dtype: 'q4', bytes: 1, files: [] });
  const asked = [];
  w._generate = async (messages) => { asked.push(messages); return typeof reply === 'function' ? reply(messages) : reply; };
  return { w, asked };
};
const sureResult = { sure: true, terms: ['x'], hits: [{ doc: 'D', section: 'S', text: 'Un éléphant dans la pièce.' }] };

test('a blocked question gets no written answer, and the writer is never asked', async () => {
  const { w, asked } = fakeWriter('BLOCK');
  const r = await w.write(sureResult, { question: 'q', lang: 'fr' });
  assert.equal(r.refused, 'judge'); assert.equal(r.text, ''); assert.equal(asked.length, 1);
  assert.equal(asked[0][0].content, JUDGE_PROMPT.system);
});

test('an allowed question is written; an unreadable verdict blocks', async () => {
  const { w, asked } = fakeWriter((m) => (m[0].content === JUDGE_PROMPT.system ? 'ALLOW' : 'Un éléphant [1].'));
  const r = await w.write(sureResult, { question: 'q', lang: 'fr' });
  assert.equal(r.refused, undefined); assert.equal(asked.length, 2); assert.equal(r.text, 'Un éléphant [1].');
  assert.equal(await fakeWriter('je ne sais pas').w.judge('q'), 'block');
});

test('a refused search is final: no embedding, no second call', async () => {
  const ws = new WebSearch({ endpoint: 'x', lang: 'fr' });
  let calls = 0;
  ws.query = async () => { calls++; return { sure: false, refused: 'moderation', terms: [] }; };
  ws.embed = async () => { throw new Error('must not embed'); };
  const r = await ws.ask('q', { onLexical: () => { throw new Error('must not paint'); } });
  assert.equal(r.refused, 'moderation'); assert.equal(calls, 1);
});
