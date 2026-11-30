// BACCO Maps helpers (IT UI). Inject once per tab; then B.use(...) from `bacco profile <dish>`. Commands: references/browser-recipes.md
window.B = (() => {
  const S = ms => new Promise(r => setTimeout(r, ms));
  const vis = () => [...document.querySelectorAll('input[type=text]')].filter(i => i.offsetParent);
  const type = (el, v) => {
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set.call(el, v);
    el.focus(); el.dispatchEvent(new Event('input', { bubbles: true }));
    el.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', code: 'Enter', keyCode: 13, which: 13, bubbles: true }));
  };
  const ll = h => { const a = h.match(/!3d([\d.-]+)!4d([\d.-]+)/) || h.match(/@([\d.-]+),([\d.-]+)/); return a ? [(+a[1]).toFixed(4), (+a[2]).toFixed(4)] : ['', '']; };
  const esc = s => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
  const N = s => s.normalize('NFD').replace(/[\u0300-\u036f]/g, '');
  const BASE = { cara: '\\bcar[oa]\\b|prezz|expensive|overpriced', porzioni: 'porzion|piccol|scars|small portion', attesa: 'attes|lent[io]\\b|wait',
    sporco: 'sporc|igien|dirty', turistica: 'turist|tourist', top: 'miglior|best|perfett|spettacol|eccezional' };
  let P = { dish: '', re: /$^/, keep: /$^/, kw: {} }, all = new Map(), closed = [], dropped = 0;
  function use(cfg) {
    const terms = [cfg.dish, ...(cfg.synonyms || [])].filter(Boolean);
    const k = (cfg.keep || []).map(x => esc(N(x))).join('|');
    P = { dish: cfg.dish, terms, re: new RegExp(terms.map(x => esc(N(x))).join('|'), 'i'), keep: k ? new RegExp(k, 'i') : /$^/,
      kw: Object.fromEntries(Object.entries({ ...BASE, ...(cfg.kw || {}) }).map(([k, v]) => [k, new RegExp(v, 'i')])) };
    return `B uses "${cfg.dish}" (${terms.length} terms, ${Object.keys(P.kw).length} keywords)`;
  }
  async function go(q) { const el = document.querySelector('#searchboxinput, input[name="q"]'); if (!el) return 'no search box: reload maps and re-inject'; type(el, q); await S(3500); return document.title; }
  async function where(q) { await go(q); return ll(location.href).join(','); }
  async function search(q) {
    await go(q);
    const feed = document.querySelector('div[role="feed"]');
    for (let i = 0; i < 12 && feed; i++) { feed.scrollTop = feed.scrollHeight; await S(1000); if (/fine dell'elenco|end of the list/i.test(feed.innerText)) break; }
    let seen = 0, kept = 0;
    for (const a of document.querySelectorAll('a[href*="/maps/place/"]')) {
      const h = a.href, id = (h.match(/!1s0x[0-9a-f]+:(0x[0-9a-f]+)/) || [])[1];
      if (!id) continue; const tail = id.slice(-6); seen++;
      if (all.has(tail)) continue;
      const c = a.closest('div[role="article"]') || a.parentElement, T = c.innerText, name = a.getAttribute('aria-label') || '';
      if (/Chiuso (definitivamente|temporaneamente)|Permanently closed|Temporarily closed/i.test(T)) { if (!closed.includes(name)) closed.push(name); continue; }
      const cat = ((T.split('\n')[3] || '').split('·')[0]).trim(), dish = P.re.test(N(T)) || P.re.test(N(name));
      if (!dish && !P.keep.test(N(cat))) { dropped++; continue; }
      const m = T.match(/(\d,\d)\(([\d.]+)\)/);
      all.set(tail, [name.slice(0, 30).replace(/\|/g, '/'), m ? m[1].replace(',', '.') : '', m ? m[2].replace(/\./g, '') : '',
        ((T.match(/\d+-\d+\s*€/) || [''])[0]).replace(/\s*€/, ''), ...ll(h), cat.slice(0, 18), dish ? 1 : 0, tail].join('|'));
      kept++;
    }
    return `${q}: seen=${seen} new_kept=${kept} total=${all.size} closed=${closed.length} off_topic=${dropped}`;
  }
  const dump = (a = 0) => [...all.values()].slice(a, a + 40).join('\n');
  // Signed-out Maps shows ~5 reviews; search, sort and topic filters open a sign-in wall, so rev()
  // never clicks them unless mode 'filter' (works only if the user is already signed in to Google).
  async function rev(mode = 'open') {
    const t = document.body.innerText, out = [];
    const hist = [...document.querySelectorAll('[aria-label*="stelle,"]')].map(e => (e.getAttribute('aria-label').match(/,\s*([\d.]+)/) || ['', ''])[1].replace(/\./g, '')).slice(0, 5);
    const hn = hist.map(Number), tot = hn.reduce((a, v) => a + v, 0), avg = tot ? (hn.reduce((a, v, i) => a + v * (5 - i), 0) / tot).toFixed(1) : '?';
    out.push(`${document.title.replace(' - Google Maps', '')} | ${avg} (${tot || '?'}) | 5→1 ${hist} | ${(t.match(/\d+-\d+\s*€/) || ['?'])[0]} | ${(t.match(/(Aperto|Chiuso)[^\n]*/) || ['?'])[0]} | ${ll(location.href)} | ${(location.href.match(/!1s(0x[0-9a-f]+:0x[0-9a-f]+)/) || ['', ''])[1]}`);
    const tab = [...document.querySelectorAll('button[role="tab"]')].find(b => /Recensioni/i.test(b.getAttribute('aria-label') || b.innerText));
    if (!tab) return out.concat('reviews tab not found').join('\n');
    if (tab.getAttribute('aria-selected') !== 'true') { tab.click(); await S(2200); }
    const topics = [...document.querySelectorAll('button[aria-label]')].map(b => b.getAttribute('aria-label').match(/^(.+), citat[oa] in ([\d.]+) recension/)).filter(Boolean).map(m => [m[1], +m[2].replace(/\./g, '')]);
    const dt = topics.filter(([l]) => P.re.test(N(l)));
    let note = '';
    if (mode === 'filter') {
      document.querySelector('button[aria-label="Cerca tra le recensioni"]')?.click(); await S(800);
      const box = vis().filter(i => i.name !== 'q' && i.id !== 'searchboxinput')[0];
      if (box) { type(box, P.dish); await S(2500); }
      if (/Accedi per usare/.test(document.body.innerText)) { document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true })); note = ' (filter needs Google sign-in: unfiltered)'; }
    }
    const first = document.querySelector('[data-review-id]');
    let p = first && first.parentElement;
    while (p && !(p.scrollHeight > p.clientHeight + 50 && /auto|scroll/.test(getComputedStyle(p).overflowY))) p = p.parentElement;
    for (let i = 0; i < 4 && p; i++) { p.scrollTop = p.scrollHeight; await S(1000); }
    const R = [...document.querySelectorAll('[data-review-id]')].filter((e, i, a) => a.findIndex(x => x.dataset.reviewId === e.dataset.reviewId) === i).map(e => {
      const s = e.querySelector('span[role="img"][aria-label]');
      const tx = [...e.querySelectorAll('span')].map(x => x.innerText).sort((a, b) => b.length - a.length)[0] || '';
      const i = Math.max(0, N(tx).search(P.re)), d = P.re.test(N(tx));
      return { s: s ? +((s.getAttribute('aria-label').match(/\d/) || [0])[0]) : 0, d, when: (e.innerText.match(/\n([^\n]*\bfa)\n/) || ['', '?'])[1].replace(/^Ultima modifica: /, ''), t: tx.slice(d ? Math.max(0, i - 60) : 0, d ? i + 90 : 150).replace(/\s+/g, ' ') };
    });
    const st = R.map(r => r.s).filter(Boolean), h = [0, 0, 0, 0, 0]; R.forEach(r => r.s && h[r.s - 1]++);
    const ex = a => a.map(r => `${r.s}★ ${r.when}${r.d ? '' : ' (no dish)'}: ${r.t.slice(0, 85)}`).join('\n');
    out.push(`reviews${note} n=${R.length} dish=${R.filter(r => r.d).length} avg=${(st.reduce((a, v) => a + v, 0) / (st.length || 1)).toFixed(2)} ★1→5=${h} ${R.length ? R[0].when + '→' + R[R.length - 1].when : ''}`);
    out.push(`dish topics: ${dt.map(([l, n]) => `${l} ${n}`).join('; ') || 'none'} | top topics: ${topics.slice(0, 5).map(([l, n]) => `${l} ${n}`).join('; ')}`);
    out.push('kw ' + Object.entries(P.kw).map(([k, re]) => k + ':' + R.filter(r => re.test(r.t)).length).filter(x => !x.endsWith(':0')).join(' '));
    out.push(ex([...R.filter(r => r.s && r.s <= 2), ...R.filter(r => r.s === 5 && r.d).slice(0, 2)].slice(0, 4)));
    return out.join('\n');
  }
  return { use, go, where, search, dump, rev, closed: () => closed.join('; '), reset: () => { all = new Map(); closed = []; dropped = 0; } };
})();
'B ready'
