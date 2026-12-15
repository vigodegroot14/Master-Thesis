/* Invoer, schets, vuistregels, diagrammen en tabellen van de raamwerk-app. Rekenwerk zit in raamwerk_kern.js. */
(function () {
  'use strict';
  const K = window.RaamwerkKern, G = K.GRENZEN, $ = id => document.getElementById(id);
  const KLEUR = { onder: '#8a476e', midden: '#005af8', boven: '#2c9d78' }, MODEL = '#005af8';
  const fmt = (v, d = 1) => (Number.isFinite(v) ? v.toLocaleString('nl-NL', { minimumFractionDigits: d, maximumFractionDigits: d }) : '-');
  const fmtS = (v, d = 1) => (v > 0 ? '+' : '') + fmt(v, d);

  // Startvoorbeeld: het alles-in-één validatieraamwerk.
  const VOORBEELD = {
    F: 6, B: 7, spans: [5.4, 7.2, 6.0, 6.0, 7.2, 4.8, 6.6], heights: [3.6, 3.3, 3.0, 3.0, 2.8, 2.8],
    kolom: [[500, 500], [450, 450], [400, 400], [400, 400], [300, 300], [300, 300]],
    balk: [[400, 700], [400, 700], [350, 600], [350, 600], [300, 550], [300, 500]],
    vorm: [[0, 7], [0, 7], [0, 6], [1, 6], [1, 5], [2, 5]], breedte: 5.0, categorie: 'A', g: 6.17,
  };
  const SLEUTEL = 'raamwerkApp.v1';
  const st = JSON.parse(JSON.stringify(VOORBEELD));
  try { const bewaard = JSON.parse(localStorage.getItem(SLEUTEL) || 'null'); if (bewaard && bewaard.spans) Object.assign(st, bewaard); } catch (e) { /* geen opslag */ }
  const bewaar = () => { try { localStorage.setItem(SLEUTEL, JSON.stringify(st)); } catch (e) { /* geen opslag */ } };
  const spec = () => ({ spans: st.spans.slice(0, st.B), heights: st.heights.slice(0, st.F), kolom_mm: st.kolom.slice(0, st.F), balk_mm: st.balk.slice(0, st.F),
    vorm: st.vorm.slice(0, st.F), belastingbreedte_m: st.breedte, categorie: st.categorie, permanent_kn_m2: st.g });
  let laatste = null;

  function num(el) { const v = parseFloat(String(el.value).replace(',', '.')); return Number.isFinite(v) ? v : NaN; }
  function zetKlasse(el, ok, warn) { el.classList.toggle('err', !ok); el.classList.toggle('warn', ok && !!warn); }

  // ---------- opbouw invoer ----------
  function bouwSpans() {
    const box = $('spans'); box.innerHTML = '';
    for (let b = 0; b < st.B; b++) {
      if (!Number.isFinite(st.spans[b])) st.spans[b] = 6.0;
      const l = document.createElement('label'); l.className = 'f'; l.textContent = `Beuk ${b + 1} (m)`;
      const i = document.createElement('input'); i.type = 'number'; i.min = G.overspanning_m[0]; i.max = G.overspanning_m[1]; i.step = '0.1'; i.value = st.spans[b];
      i.addEventListener('input', () => { st.spans[b] = num(i); bijwerken(); }); i.dataset.rol = 'span'; i.dataset.b = b;
      l.appendChild(i); box.appendChild(l);
    }
  }
  function bouwTabel() {
    const t = $('verdiepingen');
    t.innerHTML = '<tr><th>Verdieping</th><th>Hoogte (m)</th><th>Kolom b × h (mm)</th><th>Balk b × h (mm)</th><th>Van beuk</th><th>t/m beuk</th><th>Beuken in deze laag</th></tr>';
    for (let f = st.F - 1; f >= 0; f--) {
      const tr = document.createElement('tr'); tr.dataset.f = f;
      const veld = (rol, waarde, min, max, step, cb) => {
        const i = document.createElement('input'); i.type = 'number'; i.min = min; i.max = max; i.step = step; i.value = waarde; i.dataset.rol = rol; i.dataset.f = f;
        i.addEventListener('input', () => { cb(num(i)); bijwerken(); }); return i;
      };
      const td = (...els) => { const c = document.createElement('td'); els.forEach(e => c.appendChild(e)); tr.appendChild(c); return c; };
      const hint = rol => { const s = document.createElement('span'); s.className = 'hint'; s.dataset.hint = rol; s.dataset.f = f; return s; };
      const lab = document.createElement('b'); lab.textContent = f + 1; td(lab);
      td(veld('H', st.heights[f], G.verdiepingshoogte_m[0], G.verdiepingshoogte_m[1], '0.05', v => { st.heights[f] = v; }));
      const kc = td(veld('kb', st.kolom[f][0], 200, 1000, '10', v => { st.kolom[f][0] = v; }), document.createTextNode(' × '),
        veld('kh', st.kolom[f][1], 200, 1000, '10', v => { st.kolom[f][1] = v; }), hint('kolom')); kc.className = 'pair';
      const bc = td(veld('bb', st.balk[f][0], 200, 1000, '10', v => { st.balk[f][0] = v; }), document.createTextNode(' × '),
        veld('bh', st.balk[f][1], 200, 1000, '10', v => { st.balk[f][1] = v; }), hint('balk')); bc.className = 'pair';
      td(veld('s', st.vorm[f][0] + 1, 1, st.B, '1', v => { st.vorm[f][0] = v - 1; }));
      td(veld('e', st.vorm[f][1], 1, st.B, '1', v => { st.vorm[f][1] = v; }));
      td(hint('beuken'));
      t.appendChild(tr);
    }
  }
  function pasAantallenAan() {
    const F = Math.round(num($('inF'))), B = Math.round(num($('inB')));
    if (Number.isFinite(B) && B >= G.beuken[0] && B <= G.beuken[1] && B !== st.B) {
      const oud = st.B; st.B = B;
      st.vorm = st.vorm.map(([s, e], f) => (f === 0 || e === oud ? [Math.min(s, B - 3), B] : [Math.min(s, B - 3), Math.min(e, B)]));
      st.vorm[0] = [0, B]; bouwSpans();
    }
    if (Number.isFinite(F) && F >= G.verdiepingen[0] && F <= G.verdiepingen[1] && F !== st.F) {
      for (let f = st.F; f < F; f++) {   // nieuwe verdiepingen: kopie van de bovenste
        const top = st.F - 1; st.heights[f] = st.heights[top]; st.kolom[f] = st.kolom[top].slice(); st.balk[f] = st.balk[top].slice(); st.vorm[f] = st.vorm[top].slice();
      }
      st.F = F;
    }
    bouwTabel(); bijwerken();
  }

  // ---------- afgeleide weergave: kleuren, indicaties, schets, meldingen ----------
  function bijwerken() {
    bewaar();
    const s = spec(), c = K.controleer(s), ind = K.indicatie(s), F = st.F;
    const binnen = (v, [lo, hi]) => Number.isFinite(v) && v >= lo && v <= hi;
    document.querySelectorAll('input[data-rol="span"]').forEach(i => zetKlasse(i, binnen(num(i), G.overspanning_m)));
    zetKlasse($('inBreedte'), binnen(st.breedte, G.belastingbreedte_m)); zetKlasse($('inG'), binnen(st.g, G.permanent_kn_m2));
    zetKlasse($('inF'), binnen(num($('inF')), G.verdiepingen)); zetKlasse($('inB'), binnen(num($('inB')), G.beuken));
    document.querySelectorAll('#verdiepingen input').forEach(i => {
      const f = +i.dataset.f, rol = i.dataset.rol, v = num(i);
      if (rol === 'H') zetKlasse(i, binnen(v, G.verdiepingshoogte_m));
      else if (rol === 's' || rol === 'e') zetKlasse(i, Number.isInteger(v) && v >= 1 && v <= st.B);
      else {
        let warn = false;
        if (rol === 'bh') warn = v < ind.balk[f].h[0];
        if (rol === 'bb') warn = v < ind.balk[f].b[0];
        if (rol === 'kb' || rol === 'kh') warn = st.kolom[f][0] * st.kolom[f][1] < ind.kolom[f].Amin;
        zetKlasse(i, binnen(v, G.doorsnede_mm), warn);
      }
    });
    document.querySelectorAll('#verdiepingen .hint').forEach(h => {
      const f = +h.dataset.f, rol = h.dataset.hint;
      if (rol === 'balk') {
        const bi = ind.balk[f], laag = st.balk[f][1] < bi.h[0] || st.balk[f][0] < bi.b[0];
        h.className = 'hint' + (laag ? ' warn' : '');
        h.textContent = `indicatie: h ≥ ${bi.h[0]} (gevel L/12,5, binnen L/15), b ≈ ${bi.b[0]} - ${bi.b[1]} (h/3 - 3h/4)`;
      } else if (rol === 'kolom') {
        const ki = ind.kolom[f], te = st.kolom[f][0] * st.kolom[f][1] < ki.Amin;
        h.className = 'hint' + (te ? ' warn' : '');
        h.textContent = `indicatie: ≈ ${ki.amin} × ${ki.amin} - ${ki.amax} × ${ki.amax} (N_Ed ≈ ${fmt(ki.NEd, 0)} kN)`;
      } else if (rol === 'beuken') {
        const [a, b] = st.vorm[f]; h.textContent = Number.isInteger(a) && Number.isInteger(b) && b > a ? `${b - a} beuken: ${st.spans.slice(a, b).map(v => fmt(v)).join(' - ')} m` : '';
      }
    });
    $('uitlegIndicatie').innerHTML =
      `Vuistregels voor betonnen raamwerken; ze gelden voor een veranderlijke belasting tot ${fmt(K.Q_VUISTREGEL, 1)} kN/m² (nu ${fmt(ind.q, 2)} kN/m²${ind.q > K.Q_VUISTREGEL ? ', dus hoger: indicaties mogelijk te krap' : ''}). ` +
      `<b>Balkhoogte</b>: L/12,5 voor de gevelbeuken (eerste en laatste beuk van de laag, 1-zijdig ingeklemd) en L/15 voor de binnenbeuken (2-zijdig ingeklemd); de grootste van de twee geldt voor de hele laag, afgerond op 50 mm. ` +
      `<b>Balkbreedte</b>: h/3 tot 3h/4 van de gekozen balkhoogte (minimaal 200 mm). ` +
      `<b>Kolom</b>: A = (0,7 à 0,9) · N<sub>d</sub> / f<sub>cd</sub>, met f<sub>cd</sub> = 20 N/mm² (C30/37) en N<sub>d</sub> geschat voor de zwaarste kolom van die verdieping: q<sub>Ed</sub> = 1,2·g·b + 1,5·q·b = <b>${fmt(ind.qEd)} kN/m</b> over L/2 links en rechts, voor alle gedragen lagen, plus het kolomgewicht. ` +
      `In de kolomtabel staat ν = N / (A·f<sub>cd</sub>); oranje als ν > ${fmt(K.NU_MAX, 2)}, dus als de kolom kleiner is dan A = 0,7·N/f<sub>cd</sub>. ` +
      `Het zijn indicaties voor een realistisch ontwerp; het model rekent met elke maat binnen 200 - 1000 mm.`;
    tekenSchets(s, c.fouten.length === 0);
    const m = $('meldingen'); m.innerHTML = '';
    c.fouten.forEach(t => { const p = document.createElement('p'); p.className = 'err'; p.textContent = t; m.appendChild(p); });
    c.opmerkingen.forEach(t => { const p = document.createElement('p'); p.className = 'warn'; p.textContent = t; m.appendChild(p); });
    $('btnBereken').disabled = c.fouten.length > 0;
    if (laatste) { $('resultaten').classList.add('verouderd'); $('status').textContent = 'Invoer gewijzigd: klik opnieuw op Bereken.'; }
  }

  // ---------- SVG-hulpmiddelen ----------
  const NS = 'http://www.w3.org/2000/svg';
  function el(tag, attrs, parent, text) { const e = document.createElementNS(NS, tag); for (const k in attrs) e.setAttribute(k, attrs[k]); if (text != null) e.textContent = text; if (parent) parent.appendChild(e); return e; }
  function kader(s, extraRechts) {
    const XS = [0], ZS = [0]; s.spans.forEach(v => XS.push(XS[XS.length - 1] + (Number.isFinite(v) ? v : 0))); s.heights.forEach(v => ZS.push(ZS[ZS.length - 1] + (Number.isFinite(v) ? v : 0)));
    const W = XS[XS.length - 1] || 1, Z = ZS[ZS.length - 1] || 1, breed = 1400, L = 150, R = extraRechts, T = 50, Bm = 60, sc = (breed - L - R) / W;
    return { XS, ZS, W, Z, sc, breed, hoog: T + Z * sc + Bm, X: x => L + x * sc, Y: z => T + (Z - z) * sc };
  }

  function tekenSchets(s, geldig) {
    const box = $('schets'); box.innerHTML = '';
    const k = kader(s, 260), svg = el('svg', { viewBox: `0 0 ${k.breed} ${k.hoog}` }, box), F = s.heights.length;
    for (let f = 0; f < F; f++) {
      const [a, b] = s.vorm[f] || [0, 0];
      for (let c = a; c <= b && c < k.XS.length; c++) el('line', { x1: k.X(k.XS[c]), y1: k.Y(k.ZS[f]), x2: k.X(k.XS[c]), y2: k.Y(k.ZS[f + 1]), stroke: '#00257b', 'stroke-width': Math.max(2, (s.kolom_mm[f][0] || 300) / 60) }, svg);
      el('text', { x: k.breed - 250, y: (k.Y(k.ZS[f]) + k.Y(k.ZS[f + 1])) / 2 + 4, 'font-size': 13, fill: '#00257b' }, svg, `verd. ${f + 1}: H ${fmt(s.heights[f], 2)} m, kolom ${s.kolom_mm[f][0]}×${s.kolom_mm[f][1]}`);
    }
    for (let f = 0; f < F; f++) {
      const [a, b] = s.vorm[f] || [0, 0];
      for (let bb = a; bb < b && bb < s.spans.length; bb++) {
        const sg = geldig ? K.segment(s.vorm, f, bb) : 'midden';
        el('line', { x1: k.X(k.XS[bb]), y1: k.Y(k.ZS[f + 1]), x2: k.X(k.XS[bb + 1]), y2: k.Y(k.ZS[f + 1]), stroke: KLEUR[sg], 'stroke-width': Math.max(3, (s.balk_mm[f][1] || 500) / 110) }, svg);
        if (geldig) el('text', { x: k.X((k.XS[bb] + k.XS[bb + 1]) / 2), y: k.Y(k.ZS[f + 1]) - 9, 'font-size': 12, 'text-anchor': 'middle', fill: KLEUR[sg] }, svg, sg);
      }
      if (s.vorm[f]) el('text', { x: k.X(k.XS[s.vorm[f][0]] || 0) - 8, y: k.Y(k.ZS[f + 1]) + 4, 'font-size': 12, 'text-anchor': 'end' }, svg, `balk ${s.balk_mm[f][0]}×${s.balk_mm[f][1]}`);
    }
    const [a0, b0] = s.vorm[0] || [0, s.spans.length];
    for (let c = a0; c <= b0 && c < k.XS.length; c++) el('line', { x1: k.X(k.XS[c]) - 10, y1: k.Y(0) + 2, x2: k.X(k.XS[c]) + 10, y2: k.Y(0) + 2, stroke: '#021646', 'stroke-width': 4 }, svg);
    s.spans.forEach((v, b) => el('text', { x: k.X((k.XS[b] + k.XS[b + 1]) / 2), y: k.Y(0) + 24, 'font-size': 13, 'text-anchor': 'middle' }, svg, `${fmt(v)} m`));
    k.ZS.forEach(z => el('text', { x: 38, y: k.Y(z) + 4, 'font-size': 12, 'text-anchor': 'end', fill: '#787575' }, svg, fmt(z)));
    el('text', { x: k.breed / 2, y: 24, 'font-size': 15, 'text-anchor': 'middle' }, svg, 'Kleur = gebruikt segmentnetwerk: onder / midden / boven (dak of terras)');
  }

  // ---------- diagrammen ----------
  function tekenDiagram(s, r, soort) {
    const k = kader(s, 60), svg = el('svg', { viewBox: `0 0 ${k.breed} ${k.hoog}`, xmlns: NS }), F = s.heights.length, B = s.spans.length;
    el('rect', { x: 0, y: 0, width: k.breed, height: k.hoog, fill: '#fff' }, svg);
    const balkWaarden = (f, b) => r.beams[f][b], kol = r.NN_Ncorr, act = r.active;
    let max = 1e-9;
    for (let f = 0; f < F; f++) {
      for (let b = s.vorm[f][0]; b < s.vorm[f][1]; b++) { const v = balkWaarden(f, b); if (soort === 'M') max = Math.max(max, Math.abs(v[0]), Math.abs(v[1]), Math.abs(v[2])); if (soort === 'V') max = Math.max(max, Math.abs(v[3]), Math.abs(v[4])); }
      for (let c = 0; c <= B; c++) if (act[f][c]) {
        if (soort === 'N') max = Math.max(max, Math.abs(kol.N_bottom[f][c]), Math.abs(kol.N_top[f][c]));
        if (soort === 'M') max = Math.max(max, Math.abs(kol.M_bottom[f][c]), Math.abs(kol.M_top[f][c]));
        if (soort === 'V') max = Math.max(max, Math.abs(kol.V_column[f][c]));
      }
    }
    const amp = 0.3 * Math.min(...s.heights, ...s.spans) * k.sc / max;   // px per eenheid
    const tekst = (x, y, t, anchor = 'middle') => {
      const g = el('g', {}, svg); const w = t.length * 6.6 + 6;
      el('rect', { x: anchor === 'middle' ? x - w / 2 : (anchor === 'end' ? x - w : x), y: y - 10, width: w, height: 14, fill: '#fff', opacity: 0.85 }, g);
      el('text', { x, y: y + 1, 'font-size': 11, 'text-anchor': anchor }, g, t);
    };
    const vlak = (pts, base) => {
      el('polygon', { points: pts.concat(base.slice().reverse()).map(p => p.join(',')).join(' '), fill: MODEL, opacity: 0.13 }, svg);
      el('polyline', { points: pts.map(p => p.join(',')).join(' '), fill: 'none', stroke: MODEL, 'stroke-width': 1.6 }, svg);
    };
    // staafassen
    for (let f = 0; f < F; f++) {
      for (let c = 0; c <= B; c++) if (act[f][c]) el('line', { x1: k.X(k.XS[c]), y1: k.Y(k.ZS[f]), x2: k.X(k.XS[c]), y2: k.Y(k.ZS[f + 1]), stroke: '#b4b9c4', 'stroke-width': 1.2 }, svg);
      for (let b = s.vorm[f][0]; b < s.vorm[f][1]; b++) el('line', { x1: k.X(k.XS[b]), y1: k.Y(k.ZS[f + 1]), x2: k.X(k.XS[b + 1]), y2: k.Y(k.ZS[f + 1]), stroke: '#b4b9c4', 'stroke-width': 1.2, 'stroke-dasharray': soort === 'N' ? '4 3' : '' }, svg);
    }
    // balken (positief omhoog getekend)
    if (soort !== 'N') for (let f = 0; f < F; f++) for (let b = s.vorm[f][0]; b < s.vorm[f][1]; b++) {
      const v = balkWaarden(f, b), x0 = k.X(k.XS[b]), x1 = k.X(k.XS[b + 1]), y = k.Y(k.ZS[f + 1]), pts = [], base = [];
      const n = soort === 'M' ? 30 : 1;
      for (let i = 0; i <= n; i++) {
        const t = i / n, val = soort === 'M' ? v[0] * (1 - t) * (1 - 2 * t) + v[1] * 4 * t * (1 - t) + v[2] * t * (2 * t - 1) : v[3] * (1 - t) + v[4] * t;
        pts.push([x0 + t * (x1 - x0), y - val * amp]); base.push([x0 + t * (x1 - x0), y]);
      }
      vlak(pts, base);
      if (soort === 'M') { tekst(x0 + 4, y - Math.max(0, v[0]) * amp - 6, fmtS(v[0]), 'start'); tekst((x0 + x1) / 2, y - Math.min(0, v[1]) * amp + 14, fmtS(v[1])); tekst(x1 - 4, y - Math.max(0, v[2]) * amp - 6, fmtS(v[2]), 'end'); }
      else { tekst(x0 + 4, y - Math.max(0, v[3]) * amp - 6, fmtS(v[3]), 'start'); tekst(x1 - 4, y - Math.max(0, v[4]) * amp - 6, fmtS(v[4]), 'end'); }
    }
    // kolommen (positief naar links, zoals in de validatiefiguren)
    for (let f = 0; f < F; f++) for (let c = 0; c <= B; c++) if (act[f][c]) {
      const x = k.X(k.XS[c]), y0 = k.Y(k.ZS[f]), y1 = k.Y(k.ZS[f + 1]);
      const [vb, vt] = soort === 'N' ? [-kol.N_bottom[f][c], -kol.N_top[f][c]] : soort === 'M' ? [kol.M_bottom[f][c], kol.M_top[f][c]] : [kol.V_column[f][c], kol.V_column[f][c]];
      vlak([[x - vb * amp, y0], [x - vt * amp, y1]], [[x, y0], [x, y1]]);
      if (soort === 'N') tekst(x + 5, (y0 + y1) / 2 + 4, fmt(-kol.N_bottom[f][c], 0), 'start');
      else if (soort === 'M') { tekst(x + 5, y0 - 8, fmtS(vb), 'start'); tekst(x + 5, y1 + 14, fmtS(vt), 'start'); }
      else tekst(x + 5, (y0 + y1) / 2 + 4, fmtS(vb), 'start');
    }
    const [a0, b0] = s.vorm[0];
    for (let c = a0; c <= b0; c++) el('line', { x1: k.X(k.XS[c]) - 10, y1: k.Y(0) + 2, x2: k.X(k.XS[c]) + 10, y2: k.Y(0) + 2, stroke: '#021646', 'stroke-width': 4 }, svg);
    k.ZS.forEach(z => el('text', { x: 38, y: k.Y(z) + 4, 'font-size': 12, 'text-anchor': 'end', fill: '#787575' }, svg, fmt(z)));
    s.spans.forEach((v, b) => el('text', { x: k.X((k.XS[b] + k.XS[b + 1]) / 2), y: k.Y(0) + 24, 'font-size': 12, 'text-anchor': 'middle', fill: '#787575' }, svg, `${fmt(v)} m`));
    if (soort === 'N') el('text', { x: k.breed / 2, y: 26, 'font-size': 13, 'text-anchor': 'middle', fill: '#787575' }, svg, 'Getal = N onderaan het kolomdeel (kN, druk negatief, met N-correctie). Balknormaalkracht niet beschikbaar uit het model (stippellijn).');
    return svg;
  }

  // ---------- tabellen en csv ----------
  let csv = {};
  function tabel(id, kop, rijen, csvNaam) {
    const t = $(id); t.innerHTML = '';
    const tr = el2('tr', t); kop.forEach(([k, num]) => { const th = el2('th', tr, k); if (num) th.className = 'num'; });
    rijen.forEach(r => { const row = el2('tr', t); r.forEach((v, i) => { const td = el2('td', row, typeof v === 'object' && v ? v.t : v); if (kop[i][1]) td.className = 'num'; if (v && v.c) td.classList.add(v.c); }); });
    csv[csvNaam] = [kop.map(k => k[0]).join(';')].concat(rijen.map(r => r.map(v => (typeof v === 'object' && v ? v.t : String(v))).join(';'))).join('\r\n');
  }
  function el2(tag, parent, text) { const e = document.createElement(tag); if (text != null) e.textContent = text; parent.appendChild(e); return e; }
  function download(naam) { const blob = new Blob(['﻿' + csv[naam]], { type: 'text/csv;charset=utf-8' }); const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = naam; a.click(); URL.revokeObjectURL(a.href); }

  function bereken() {
    const s = spec(), c = K.controleer(s);
    if (c.fouten.length) return;
    const t0 = performance.now(), r = K.bereken(s, NETTEN), ms = performance.now() - t0; laatste = r;
    const box = $('diagrammen'); box.innerHTML = '';
    for (const [soort, titel] of [['N', 'Normaalkracht (kN)'], ['V', 'Dwarskracht (kN)'], ['M', 'Moment (kNm)']]) {
      const d = el2('div', box); d.className = 'diagram';
      const h = el2('h3', d, titel), knop = el2('button', h, 'Opslaan als SVG'); knop.className = 'sec';
      const svg = tekenDiagram(s, r, soort); d.appendChild(svg);
      knop.addEventListener('click', () => { const blob = new Blob([new XMLSerializer().serializeToString(svg)], { type: 'image/svg+xml' }); const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = `diagram_${soort}.svg`; a.click(); });
    }
    const rijenB = [];
    for (let f = s.heights.length - 1; f >= 0; f--) for (let b = s.vorm[f][0]; b < s.vorm[f][1]; b++) {
      const v = r.beams[f][b];
      rijenB.push([f + 1, b + 1, K.segment(s.vorm, f, b), fmt(s.spans[b]), `${s.balk_mm[f][0]}×${s.balk_mm[f][1]}`, fmt(v[0]), fmt(v[1]), fmt(v[2]), fmt(v[3]), fmt(v[4])]);
    }
    tabel('tabBalken', [['Balklaag'], ['Beuk'], ['Segment'], ['L (m)', 1], ['b×h (mm)'], ['M links (kNm)', 1], ['M midden (kNm)', 1], ['M rechts (kNm)', 1], ['V links (kN)', 1], ['V rechts (kN)', 1]], rijenB, 'balken.csv');
    const rijenK = [];
    for (let f = s.heights.length - 1; f >= 0; f--) for (let cc = 0; cc <= s.spans.length; cc++) if (r.active[f][cc]) {
      const kk = r.NN_Ncorr, A = s.kolom_mm[f][0] * s.kolom_mm[f][1], nu = kk.N_bottom[f][cc] * 1000 / (A * K.FCD);
      rijenK.push([f + 1, cc + 1, `${s.kolom_mm[f][0]}×${s.kolom_mm[f][1]}`, fmt(kk.N_top[f][cc]), fmt(kk.N_bottom[f][cc]), fmt(r.NN.N_bottom[f][cc]), fmt(kk.M_bottom[f][cc]), fmt(kk.M_top[f][cc]), fmt(kk.V_column[f][cc]),
        { t: fmt(nu, 2), c: nu > K.NU_MAX ? 'warnc' : '' }]);
    }
    tabel('tabKolommen', [['Verdieping'], ['As'], ['b×h (mm)'], ['N boven (kN)', 1], ['N onder (kN)', 1], ['N onder zonder correctie', 1], ['M onder (kNm)', 1], ['M boven (kNm)', 1], ['V (kN)', 1], ['ν = N/(A·f_cd)', 1]], rijenK, 'kolommen.csv');
    $('resultaten').hidden = false; $('resultaten').classList.remove('verouderd');
    $('status').textContent = `Berekend in ${fmt(ms, 0)} ms. N: druk positief in de tabel; ν > ${fmt(K.NU_MAX, 2)} oranje: kolom kleiner dan de vuistregel A = 0,7·N/f_cd.`;
    $('resultaten').scrollIntoView({ behavior: 'smooth' });
  }

  // ---------- start ----------
  $('inF').value = st.F; $('inB').value = st.B; $('inBreedte').value = st.breedte; $('inCat').value = st.categorie; $('inG').value = st.g;
  $('inF').addEventListener('change', pasAantallenAan); $('inB').addEventListener('change', pasAantallenAan);
  $('inF').addEventListener('input', bijwerken); $('inB').addEventListener('input', bijwerken);
  $('inBreedte').addEventListener('input', () => { st.breedte = num($('inBreedte')); bijwerken(); });
  $('inG').addEventListener('input', () => { st.g = num($('inG')); bijwerken(); });
  $('inCat').addEventListener('change', () => { st.categorie = $('inCat').value; bijwerken(); });
  $('btnBereken').addEventListener('click', bereken);
  function zetInvoer(nieuw) {
    Object.assign(st, JSON.parse(JSON.stringify(nieuw)));
    $('inF').value = st.F; $('inB').value = st.B; $('inBreedte').value = st.breedte; $('inCat').value = st.categorie; $('inG').value = st.g;
    laatste = null; $('resultaten').hidden = true; bouwSpans(); bouwTabel(); bijwerken();
  }
  $('btnExport').addEventListener('click', () => {
    const blob = new Blob([JSON.stringify({ app: 'raamwerk_app', versie: 1, spec: spec(), ui: st }, null, 1)], { type: 'application/json' });
    const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = 'raamwerk_invoer.json'; a.click(); URL.revokeObjectURL(a.href);
  });
  $('inImport').addEventListener('change', e => {
    const f = e.target.files[0]; if (!f) return;
    f.text().then(t => { const d = JSON.parse(t); if (d.ui) zetInvoer(d.ui); else alert('Geen raamwerk-app-bestand.'); e.target.value = ''; });
  });
  $('btnVoorbeeld').addEventListener('click', () => zetInvoer(VOORBEELD));
  $('csvBalken').addEventListener('click', () => download('balken.csv')); $('csvKolommen').addEventListener('click', () => download('kolommen.csv'));
  bouwSpans(); bouwTabel(); bijwerken();
})();
