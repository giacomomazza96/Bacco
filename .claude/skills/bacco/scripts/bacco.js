// BACCO browser helpers for Google Maps (IT UI). Inject ONCE per tab with
// javascript_tool after opening https://www.google.com/maps ; then call tiny commands:
//   await B.go('carbonara Testaccio Roma')   // search inside the SPA (keeps B alive)
//   await B.list('carbonara')                // count + rows 0-12 (row format below)
//   B.more(13)                               // next 13 rows (output is cut at ~1000 chars)
//   await B.go('Da Cesare al Casaletto Roma'); await B.rev('carbonara','recenti')  // facts + summary
//   await B.rev('carbonara','bassa')         // lowest-rated, same dish filter
//   await B.where('Piazza Fonteiana Roma')   // origin lat,lng
// Row: name|rating|reviews|price|lat|lng|category|dishInCard|idTail
// If B is undefined (page reloaded), inject again. Keyword counts are leads, not findings.
window.B = (() => {
  const S = ms => new Promise(r => setTimeout(r, ms));
  const vis = () => [...document.querySelectorAll('input[type=text]')].filter(i => i.offsetParent);
  const type = (el, v) => {
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set.call(el, v);
    el.focus(); el.dispatchEvent(new Event('input', { bubbles: true }));
    el.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', code: 'Enter', keyCode: 13, which: 13, bubbles: true }));
  };
  const ll = h => { const a = h.match(/!3d([\d.-]+)!4d([\d.-]+)/) || h.match(/@([\d.-]+),([\d.-]+)/); return a ? [(+a[1]).toFixed(4), (+a[2]).toFixed(4)] : ['', '']; };
  let rows = [];
  async function go(q) { const el = document.querySelector('#searchboxinput, input[name="q"]'); if (!el) return 'no search box: reload maps and re-inject'; type(el, q); await S(3500); return document.title; }
  async function where(q) { await go(q); return ll(location.href).join(','); }
  async function list(dish) {
    const feed = document.querySelector('div[role="feed"]');
    for (let i = 0; i < 15 && feed; i++) { feed.scrollTop = feed.scrollHeight; await S(1200); if (/fine dell'elenco|end of the list/i.test(feed.innerText)) break; }
    const seen = new Set(); rows = [];
    for (const a of document.querySelectorAll('a[href*="/maps/place/"]')) {
      const h = a.href, id = (h.match(/!1s0x[0-9a-f]+:(0x[0-9a-f]+)/) || [])[1];
      if (!id || seen.has(id)) continue; seen.add(id);
      const c = a.closest('div[role="article"]') || a.parentElement, T = c.innerText, m = T.match(/(\d,\d)\(([\d.]+)\)/);
      rows.push([(a.getAttribute('aria-label') || '').slice(0, 26), m ? m[1].replace(',', '.') : '', m ? m[2].replace(/\./g, '') : '',
        ((T.match(/\d+-\d+\s*€/) || [''])[0]).replace(/\s*€/, ''), ...ll(h), ((T.split('\n')[3] || '').split('·')[0]).trim().slice(0, 10),
        new RegExp(dish, 'i').test(T) ? 1 : 0, id.slice(-6)].join('|'));
    }
    return rows.length + '\n' + more(0);
  }
  const more = a => rows.slice(a, a + 13).join('\n');
  async function rev(dish, sort) {
    const out = [];
    if (sort === 'recenti') {
      const t = document.body.innerText;
      const hist = [...document.querySelectorAll('[aria-label*="stelle,"]')].map(e => (e.getAttribute('aria-label').match(/,\s*([\d.]+)/) || ['', ''])[1].replace(/\./g, '')).slice(0, 5);
      out.push(`${document.title.replace(' - Google Maps', '')} | ${(t.match(/\n(\d,\d)\n\(([\d.]+)\)/) || ['', '?', '?']).slice(1).join(' (')}) | 5→1 ${hist} | ${(t.match(/\d+-\d+\s*€/) || ['?'])[0]} | ${(t.match(/(Aperto|Chiuso)[^\n]*/) || ['?'])[0]} | ${ll(location.href)} | ${(location.href.match(/!1s(0x[0-9a-f]+:0x[0-9a-f]+)/) || ['', ''])[1]}`);
    }
    const tab = [...document.querySelectorAll('button[role="tab"]')].find(b => /Recensioni/i.test(b.getAttribute('aria-label') || b.innerText));
    if (tab && tab.getAttribute('aria-selected') !== 'true') { tab.click(); await S(2000); }
    const rbox = () => vis().filter(i => i.name !== 'q' && i.id !== 'searchboxinput')[0];
    if (!rbox()) document.querySelector('button[aria-label="Cerca tra le recensioni"]')?.click();
    for (let i = 0; i < 10 && !rbox(); i++) await S(400);
    const box = rbox();
    if (!box) return out.concat(`${sort}: review search box not found; retry once`).join('\n');
    if (box && box.value !== dish) { type(box, dish); await S(2000); }
    document.querySelector('button[aria-label="Ordina recensioni"]')?.click(); await S(800);
    [...document.querySelectorAll('[role="menuitemradio"],[role="menuitem"]')].find(e => new RegExp(sort, 'i').test(e.innerText))?.click();
    await S(2000);
    let p = document.querySelector('button[aria-label="Ordina recensioni"]');
    while (p && !(p.scrollHeight > p.clientHeight + 50 && /auto|scroll/.test(getComputedStyle(p).overflowY))) p = p.parentElement;
    for (let i = 0; i < 4 && p; i++) { p.scrollTop = p.scrollHeight; await S(1200); }
    const R = [...document.querySelectorAll('[data-review-id]')].filter((e, i, a) => a.findIndex(x => x.dataset.reviewId === e.dataset.reviewId) === i).map(e => {
      const s = e.querySelector('span[role="img"][aria-label]');
      const tx = [...e.querySelectorAll('span')].map(x => x.innerText).sort((a, b) => b.length - a.length)[0] || '';
      const i = tx.search(new RegExp(dish, 'i'));
      return { s: s ? +((s.getAttribute('aria-label').match(/\d/) || [0])[0]) : 0, d: (e.innerText.match(/\n([^\n]*\bfa)\n/) || ['', '?'])[1].replace(/^Ultima modifica: /, ''), t: tx.slice(Math.max(0, i - 60), i + 90).replace(/\s+/g, ' ') };
    });
    if (!R.length) return out.concat(`${sort}: n=0 (filter not applied or no reviews; retry once)`).join('\n');
    const K = { salata: /salat|salty/i, scotta: /scott|overcook|mollicc/i, panna: /panna(?! ?cotta)/i, insipida: /insipid|sciap|poco gust|non sapeva|bland/i,
      uovo: /liquid|frittat|strapazz|scrambl/i, turistica: /turist|tourist/i, cara: /\bcar[oa]\b|prezz|expensive|overpriced/i, attesa: /attes|lent[io]\b|wait/i, top: /miglior|best|perfett|spettacol|eccezional/i };
    const h = [0, 0, 0, 0, 0]; R.forEach(r => r.s && h[r.s - 1]++);
    const ex = (a, n) => a.slice(0, n).map(r => `${r.s}★ ${r.d}: ${r.t.slice(0, 85)}`).join('\n');
    const hit = R.filter(r => new RegExp(dish, 'i').test(r.t)).length;
    if (hit < R.length / 2) return out.concat(`${sort}: dish filter NOT applied (${hit}/${R.length} mention ${dish}); retry once`).join('\n');
    out.push(`${sort} n=${R.length} dish=${hit} avg=${(R.reduce((a, r) => a + r.s, 0) / R.length).toFixed(2)} ★1→5=${h} ${R[0].d}→${R[R.length - 1].d}`);
    out.push('kw ' + Object.entries(K).map(([k, re]) => k + ':' + R.filter(r => re.test(r.t)).length).join(' '));
    out.push(ex(R.filter(r => r.s && r.s <= 2), 3));
    if (sort === 'recenti') out.push(ex(R.filter(r => r.s === 5), 2));
    return out.join('\n');
  }
  return { go, where, list, more, rev };
})();
'B ready'
