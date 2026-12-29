/* The search (a village -> the reservoirs that are nearest, or the name of a reservoir), the picture, and the count of visits: only what was done and in which province. */
(function () {
  'use strict';
  const $ = (i) => document.getElementById(i), Q = new URLSearchParams(location.search), q = $('q'), hits = $('hits'), el = (n, p, ...c) => { const e = Object.assign(document.createElement(n), p); e.append(...c); return e; };
  const OURS = (() => { try { const v = Q.get('nosotros'), k = 'adivina:nosotros'; if (v !== null) localStorage.setItem(k, v === '0' ? '0' : '1'); return location.hostname !== 'cesio.es' || localStorage.getItem(k) === '1'; } catch (e) { return location.hostname !== 'cesio.es'; } })();
  const src = (() => {
    const w = Q.get('de'); if (['wa', 'fb', 'tt', 'ig', 'yt', 'g', 'press', 'link'].includes(w)) return w; let h = ''; try { h = new URL(document.referrer).hostname; } catch (e) { return 'direct'; }
    return (Object.entries({ fb: /(^|\.)(facebook\.com|fb\.me)$/, wa: /(^|\.)(whatsapp\.com|wa\.me)$/, tt: /(^|\.)tiktok\.com$/, ig: /(^|\.)instagram\.com$/, yt: /(^|\.)(youtube\.com|youtu\.be)$/, g: /(^|\.)google\.[a-z.]+$/ }).find((e) => e[1].test(h)) || ['link'])[0];
  })();
  const once = new Set(), tell = (ev, how) => { if (once.has(ev)) return; once.add(ev); if (!OURS) { try { navigator.sendBeacon('https://gamekit-api.onrender.com/v1/city/web', new Blob([JSON.stringify({ ev, city: 'embalses', block: window.BLOCK, src, how })], { type: 'text/plain' })); } catch (e) { /* not counted */ } } };
  tell('open');

  // ---------- the search
  const json = (u) => fetch(u).then((r) => { if (!r.ok) throw new Error(u); return r.json(); }), flat = (s) => s.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/[^a-z0-9]+/g, ' ').trim();
  let L = null, B = null, n = 0;
  const lists = () => L = L || Promise.all([json(window.HOME + 'lista.json'), new Promise((ok) => { const s = el('script', { src: '/pueblos/names.js', onload: ok, onerror: ok }); document.head.append(s); }).then(() => { if (window.TownNames) { B = TownNames.book((f) => json('/pueblos/pack/' + f)); return B.list().catch(() => { B = null; }); } })]).then((r) => r[0]).catch((e) => { L = null; throw e; });
  const level = (p) => el('b', { textContent: p + '\u00a0%' });
  const row = (e, under) => { const t = el('span', {}, e[0], el('small', { textContent: under })); return e[1] ? el('a', { href: window.HOME + e[1] + '/' }, t, level(e[4])) : el('p', {}, t, ' ', level(e[4])); };
  const km = (a, b, x, y) => Math.hypot((a - x) * 111.3 * Math.cos((b + y) * Math.PI / 360), (b - y) * 111.3);
  const names = (e) => [e[0], e[6]].map(flat), byName = (all, k) => all.filter((e) => names(e).some((s) => (' ' + s).includes(' ' + k))).sort((a, b) => names(b).some((s) => s === k || s.endsWith(' ' + k)) - names(a).some((s) => s === k || s.endsWith(' ' + k)));
  function around(all, t, text) {
    const near = all.filter((e) => e[2] !== null).map((e) => [km(e[2], e[3], t.lon, t.lat), e]).sort((a, b) => a[0] - b[0]).slice(0, 4), name = TownNames.said(t, text)[0];
    if (/^(07|35|38|51|52)/.test(t.id)) { hits.replaceChildren(el('p', { textContent: 'El boletín del ministerio solo tiene los embalses de la Península.' })); return; }
    hits.replaceChildren(el('p', { textContent: 'Los más cercanos a ' + name + '. No siempre son los que dan agua al pueblo: eso lo sabe tu ayuntamiento.' }), ...near.map(([d, e]) => row(e, 'a unos ' + Math.max(1, Math.round(d)) + ' km'))); tell('win');
  }
  async function find() {
    const me = ++n, text = q.value.trim(), k = flat(text); if (k.length < 2) { hits.replaceChildren(); return; }
    let all, towns = []; try { all = await lists(); if (B) towns = await B.find(text).catch(() => []); } catch (e) { if (me === n) hits.replaceChildren(el('p', { textContent: 'Ahora no se puede buscar. Más abajo están todos.' })); return; }
    if (me !== n) return; tell('play');
    const water = byName(all, k).slice(0, 3), rows = water.map((e) => row(e, e[5] === 'Cuenca' ? 'Cuenca' : 'Embalse'));
    for (const t of towns.filter((t) => !t.near || !water.length).slice(0, 5)) { const w = TownNames.said(t, text); rows.push(el('button', { type: 'button', onclick: () => { q.value = w[0]; around(all, t, text); } }, el('span', {}, w[0], el('small', { textContent: w[1] })), el('span', { textContent: 'ver los cercanos' }))); }
    if (!water.length && towns.length && towns[0].near) rows.unshift(el('p', { textContent: 'No encontramos ese nombre. ¿Es alguno de estos?' }));
    hits.replaceChildren(...(rows.length ? rows : [el('p', { textContent: 'No encontramos ese nombre.' })]));
  }
  // on a phone the answers would fall under the keyboard: the question goes up
  const rise = () => { if (innerWidth < 800 && q.form.getBoundingClientRect().top > 60) { q.form.scrollIntoView({ block: 'start', behavior: 'auto' }); } };
  if (q) { q.addEventListener('focus', () => { setTimeout(rise, 250); }); q.addEventListener('input', rise); q.addEventListener('focus', () => lists().catch(() => { }), { once: true }); q.addEventListener('input', find); q.form.addEventListener('submit', (e) => { e.preventDefault(); const f = hits.querySelector('a,button'); if (f) f.click(); }); }

  // ---------- the picture
  document.addEventListener('click', async (e) => {
    const t = e.target.closest('[data-ev],[data-share],[data-copy]'); if (!t) return;
    if (t.dataset.ev) tell(t.dataset.ev);
    if ('share' in t.dataset) { tell('share'); try { await navigator.share({ title: document.title, url: document.querySelector('[rel=canonical]').href + '?de=link' }); } catch (x) { /* closed */ } }
    if (t.dataset.copy) { tell('share'); try { await navigator.clipboard.writeText(t.dataset.copy); t.textContent = 'Copiada'; } catch (x) { t.textContent = t.dataset.copy; } }
  });
  if (navigator.share) document.querySelectorAll('[data-share]').forEach((b) => { b.hidden = false; });
})();
