/* Rekenkern raamwerk-app: exacte JavaScript-versie van de Python-methode.
   - netwerken 11-64-64-13 (ReLU, StandardScaler in en uit)          -> koppel_nieuwe_netwerken_20261209.py
   - per balklaag eigen gevels + lokaal venster van drie overspanningen -> validatie_ongelijk_drie_20261209.layer_beams
   - koppeling (N optellen, momenten 50/50 of 100%, voet -0,5)         -> koppel_segmenten.couple
   - N-correctie N - 0,25 * N_var_rest                                 -> analyse_n_correctie_20261210.nn_ncorr
   Geen DOM: draait in de browser en in Node (test_raamwerk_app.py vergelijkt elk getal met Python). */
(function (root) {
  'use strict';
  const K = {};
  // Ontwerpbereik (bewust kleiner dan het trainingsbereik): alleen hierbinnen wordt gerekend.
  K.GRENZEN = {
    verdiepingen: [3, 10], beuken: [3, 10], overspanning_m: [3, 10], verdiepingshoogte_m: [2.6, 3.6],
    doorsnede_mm: [200, 1000], belastingbreedte_m: [3, 10], permanent_kn_m2: [1, 8], min_beuken_per_laag: 3,
  };
  K.GEBRUIK = { A: 1.75, B: 2.5, C: 5.0 };
  K.ALPHA = 0.25; K.BETON = 25; K.FACTOR_KOLOM = 1.35;
  K.FCD = 30 / 1.5;   // C30/37
  K.KOLOM_FACTOR = [0.7, 0.9];   // vuistregel A = (0,7 - 0,9) N_d / f_cd
  K.NU_MAX = 1 / K.KOLOM_FACTOR[0];   // nu = N / (A f_cd) boven 1/0,7: kolom kleiner dan de vuistregel
  K.Q_VUISTREGEL = 4.0;   // vuistregels gelden voor veranderlijke belasting <= 4 kN/m2

  function voorspel(net, x) {
    let z = net.inputs.map((n, i) => (x[n] - net.xm[i]) / net.xs[i]);
    const L = net.W.length;
    for (let l = 0; l < L; l++) {
      const W = net.W[l], b = net.b[l], out = new Array(b.length);
      for (let j = 0; j < b.length; j++) {
        let s = b[j];
        for (let i = 0; i < z.length; i++) s += z[i] * W[i][j];
        out[j] = l < L - 1 ? Math.max(0, s) : s;
      }
      z = out;
    }
    return z.map((v, j) => v * net.ys[j] + net.ym[j]);
  }
  const unpack13 = v => [[v[0], v[1], v[2], v[6], v[7]], [v[3], v[4], v[5], v[8], v[9]], [v[10], v[11], v[10], v[12], -v[12]]];
  const mirror = b => [b[2], b[1], b[0], -b[4], -b[3]];

  function layerBeams(predict, spans) {
    const B = spans.length, out = [];
    if (B < 3) throw new Error('minimaal 3 beuken per laag');
    for (let i = 0; i < B; i++) {
      const j = B - 1 - i, d = Math.min(i, j);
      if (d < 2) {
        const seq = i <= j ? spans : spans.slice().reverse();
        const beam = predict([seq[0], seq[1], seq[2]])[d];
        out.push(i <= j ? beam : mirror(beam));
      } else {
        const left = predict([spans[i - 2], spans[i - 1], spans[i]])[2], right = predict([spans[i + 2], spans[i + 1], spans[i]])[2];
        out.push([left[0], (left[1] + right[1]) / 2, right[0], left[3], -right[3]]);
      }
    }
    return out;
  }
  const heeftBalk = (vorm, f, b) => f >= 0 && f < vorm.length && vorm[f][0] <= b && b < vorm[f][1];
  K.segment = (vorm, f, b) => (f === 0 ? 'onder' : (heeftBalk(vorm, f + 1, b) ? 'midden' : 'boven'));
  K.heeftBalk = heeftBalk;
  K.actief = spec => spec.vorm.map(([s, e]) => Array.from({ length: spec.spans.length + 1 }, (_, c) => s <= c && c <= e));

  function couple(beams, H, weights, active) {
    const F = beams.length, B = beams[0].length, Kc = B + 1, z = () => Array.from({ length: F }, () => new Array(Kc).fill(0));
    const ntop = z(), nbot = z(), mtop = z(), mbot = z();
    for (let f = F - 1; f >= 0; f--) {
      for (let k = 0; k < Kc; k++) {
        if (!active[f][k]) continue;
        const above = f + 1 < F && active[f + 1][k];
        const left = k > 0 ? beams[f][k - 1][4] : 0, right = k < B ? -beams[f][k][3] : 0, upper = above ? nbot[f + 1][k] : 0;
        ntop[f][k] = upper + left + right; nbot[f][k] = ntop[f][k] + weights[f][k];
        const beamM = (k > 0 ? beams[f][k - 1][2] : 0) - (k < B ? beams[f][k][0] : 0), residual = -beamM;
        mtop[f][k] = above ? residual / 2 : residual;
        if (above) mbot[f + 1][k] = -(residual / 2);
      }
    }
    for (let k = 0; k < Kc; k++) mbot[0][k] = -0.5 * mtop[0][k];
    const V = mtop.map((row, f) => row.map((m, k) => (m - mbot[f][k]) / H[f]));
    return { N_top: ntop, N_bottom: nbot, M_top: mtop, M_bottom: mbot, V_column: V };
  }

  function nVarRest(spec, f, c) {     // f: 0-based verdieping; som L/2 per gedragen balklaag, minus de grootste
    const per = [];
    for (let j = f; j < spec.vorm.length; j++) {
      let s = 0;
      for (const b of [c - 1, c]) if (heeftBalk(spec.vorm, j, b)) s += spec.spans[b] / 2;
      per.push(s);
    }
    const trib = per.reduce((a, v) => a + v, 0), mx = per.length ? Math.max(...per) : 0;
    return 1.5 * K.GEBRUIK[spec.categorie] * spec.belastingbreedte_m * (trib - mx);
  }

  K.bereken = function (spec, NETS) {
    const F = spec.heights.length, B = spec.spans.length, q = K.GEBRUIK[spec.categorie];
    const beams = Array.from({ length: F }, () => Array.from({ length: B }, () => [0, 0, 0, 0, 0]));
    const inputs = (f, w) => ({ L1_m: w[0], L2_m: w[1], L3_m: w[2], verdiepingshoogte_m: spec.heights[f],
      balkbreedte_m: spec.balk_mm[f][0] / 1000, balkhoogte_m: spec.balk_mm[f][1] / 1000, kolombreedte_m: spec.kolom_mm[f][0] / 1000,
      kolomhoogte_m: spec.kolom_mm[f][1] / 1000, belastingbreedte_m: spec.belastingbreedte_m, gebruiksbelasting_kn_m2: q,
      permanent_totaal_kn_m2: spec.permanent_kn_m2 });
    for (let f = 0; f < F; f++) {
      const [s, e] = spec.vorm[f], per = {};
      for (let b = s; b < e; b++) {
        const kd = K.segment(spec.vorm, f, b);
        if (!per[kd]) per[kd] = layerBeams(w => unpack13(voorspel(NETS[kd], inputs(f, w))), spec.spans.slice(s, e));
        beams[f][b] = per[kd][b - s];
      }
    }
    const active = K.actief(spec);
    const weights = spec.heights.map((H, f) => active[f].map(() => K.BETON * spec.kolom_mm[f][0] / 1000 * spec.kolom_mm[f][1] / 1000 * H * K.FACTOR_KOLOM));
    const nn = couple(beams, spec.heights, weights, active);
    const d = nn.N_bottom.map((row, f) => row.map((n, c) => (n > 0 ? K.ALPHA * nVarRest(spec, f, c) : 0)));
    const corr = { ...nn, N_top: nn.N_top.map((r, f) => r.map((v, c) => v - d[f][c])), N_bottom: nn.N_bottom.map((r, f) => r.map((v, c) => v - d[f][c])) };
    return { beams, NN: nn, NN_Ncorr: corr, active, correctie: d };
  };

  // ---------- controle invoer ----------
  K.controleer = function (spec) {
    const G = K.GRENZEN, fouten = [], opm = [];
    const F = spec.heights.length, B = spec.spans.length;
    const binnen = (v, [lo, hi]) => Number.isFinite(v) && v >= lo - 1e-9 && v <= hi + 1e-9;
    if (!binnen(F, G.verdiepingen)) fouten.push(`Aantal verdiepingen moet ${G.verdiepingen[0]} t/m ${G.verdiepingen[1]} zijn.`);
    if (!binnen(B, G.beuken)) fouten.push(`Aantal beuken moet ${G.beuken[0]} t/m ${G.beuken[1]} zijn.`);
    spec.spans.forEach((L, b) => { if (!binnen(L, G.overspanning_m)) fouten.push(`Beuk ${b + 1}: overspanning moet ${G.overspanning_m[0]} - ${G.overspanning_m[1]} m zijn.`); });
    if (!binnen(spec.belastingbreedte_m, G.belastingbreedte_m)) fouten.push(`Belastingbreedte moet ${G.belastingbreedte_m[0]} - ${G.belastingbreedte_m[1]} m zijn.`);
    if (!binnen(spec.permanent_kn_m2, G.permanent_kn_m2)) fouten.push(`Permanente belasting moet ${G.permanent_kn_m2[0]} - ${G.permanent_kn_m2[1]} kN/m² zijn.`);
    if (!(spec.categorie in K.GEBRUIK)) fouten.push('Kies gebruikscategorie A, B of C.');
    for (let f = 0; f < F; f++) {
      const t = `Verdieping ${f + 1}`;
      if (!binnen(spec.heights[f], G.verdiepingshoogte_m)) fouten.push(`${t}: hoogte moet ${G.verdiepingshoogte_m[0]} - ${G.verdiepingshoogte_m[1]} m zijn.`);
      for (const [naam, v] of [['kolom', spec.kolom_mm[f]], ['balk', spec.balk_mm[f]]])
        v.forEach((x, i) => { if (!binnen(x, G.doorsnede_mm)) fouten.push(`${t}: ${naam}${i ? 'hoogte' : 'breedte'} moet ${G.doorsnede_mm[0]} - ${G.doorsnede_mm[1]} mm zijn.`); });
      const [s, e] = spec.vorm[f];
      if (!(Number.isInteger(s) && Number.isInteger(e) && s >= 0 && e <= B && e - s >= G.min_beuken_per_laag))
        fouten.push(`${t}: minimaal ${G.min_beuken_per_laag} aaneengesloten beuken binnen beuk 1 t/m ${B}.`);
      else if (f === 0 && (s !== 0 || e !== B)) fouten.push('Verdieping 1 moet alle beuken beslaan.');
      else if (f > 0 && (s < spec.vorm[f - 1][0] || e > spec.vorm[f - 1][1])) fouten.push(`${t}: moet binnen de verdieping eronder vallen (trappen alleen naar binnen).`);
    }
    if (!fouten.length) {
      for (let f = 0; f < F; f++) for (let b = spec.vorm[f][0]; b < spec.vorm[f][1]; b++)
        if (K.segment(spec.vorm, f, b) === 'boven' && (heeftBalk(spec.vorm, f + 1, b - 1) || heeftBalk(spec.vorm, f + 1, b + 1)))
          opm.push(`Balklaag ${f + 1}, beuk ${b + 1}: terras naast een hogere gevel. Sneeuwophoping en de doorgaande torenkolom zitten niet in de trainingsdata; alles-in-één-test: momenten hier ~10% onderschat.`);
      if ((K.GEBRUIK[spec.categorie] || 0) > K.Q_VUISTREGEL) opm.push(`Gebruiksbelasting ${K.GEBRUIK[spec.categorie]} kN/m² is hoger dan ${K.Q_VUISTREGEL} kN/m²: de vuistregels voor balk- en kolomafmetingen gelden tot ${K.Q_VUISTREGEL} kN/m², de indicaties zijn hier dus mogelijk te krap.`);
      if (F >= 6) opm.push(`${F} verdiepingen: de netwerken zijn getraind op raamwerken van 4 lagen. Bij 6 of meer lagen kregen buitenkolommen een paar procent te weinig N en de eerste binnenkolom een paar procent te veel.`);
    }
    return { fouten, opmerkingen: opm };
  };

  // ---------- vuistregels (indicatie, geen voorschrift) ----------
  const op50 = v => Math.ceil(v / 50 - 1e-9) * 50, neer50 = v => Math.floor(v / 50 + 1e-9) * 50;
  const klem = (v, lo, hi) => Math.min(hi, Math.max(lo, v));
  K.indicatie = function (spec) {   // vuistregels: balk h = L/12,5 (gevelbeuk) of L/15 (binnenbeuk), b = h/3 - 3h/4; kolom A = (0,7 - 0,9) N_d / f_cd
    const q = K.GEBRUIK[spec.categorie] || 1.75, qEd = 1.2 * spec.permanent_kn_m2 * spec.belastingbreedte_m + 1.5 * q * spec.belastingbreedte_m;
    const F = spec.heights.length, B = spec.spans.length, res = { qEd, q, balk: [], kolom: [] };
    for (let f = 0; f < F; f++) {
      const [s, e] = spec.vorm[f] || [0, B], Ls = spec.spans.slice(s, e).map(v => (Number.isFinite(v) ? v : 0));
      const gevel = Ls.length ? Math.max(Ls[0], Ls[Ls.length - 1]) : 0, binnen = Ls.length > 2 ? Math.max(...Ls.slice(1, -1)) : 0;
      const hGevel = gevel * 1000 / 12.5, hBinnen = binnen * 1000 / 15, hmin = klem(op50(Math.max(hGevel, hBinnen)), 200, 1000);
      const h = spec.balk_mm[f][1], blo = Math.max(200, op50(h / 3)), bhi = Math.max(blo, neer50(0.75 * h));
      res.balk.push({ Lgevel: gevel, Lbinnen: binnen, hGevel, hBinnen, h: [hmin, hmin], b: [blo, bhi] });
    }
    for (let f = 0; f < F; f++) {      // N_d-schatting zwaarste kolom van deze verdieping (belastingvlak L/2 links en rechts)
      let NEd = 0;
      for (let c = 0; c <= B; c++) {
        let n = 0;
        for (let j = f; j < F; j++) {
          for (const b of [c - 1, c]) if (heeftBalk(spec.vorm, j, b)) n += qEd * spec.spans[b] / 2;
          const [s, e] = spec.vorm[j] || [0, B];
          if (s <= c && c <= e) n += 1.2 * K.BETON * spec.kolom_mm[j][0] / 1000 * spec.kolom_mm[j][1] / 1000 * spec.heights[j];
        }
        NEd = Math.max(NEd, n);
      }
      const Amin = K.KOLOM_FACTOR[0] * NEd * 1000 / K.FCD, Amax = K.KOLOM_FACTOR[1] * NEd * 1000 / K.FCD;
      const amin = klem(op50(Math.sqrt(Amin)), 200, 1000), amax = klem(op50(Math.sqrt(Amax)), 200, 1000);
      res.kolom.push({ NEd, Amin, Amax, amin, amax, Akeuze: spec.kolom_mm[f][0] * spec.kolom_mm[f][1] });
    }
    return res;
  };
  K._intern = { voorspel, unpack13, mirror, layerBeams, couple, nVarRest };
  if (typeof module !== 'undefined' && module.exports) module.exports = K; else root.RaamwerkKern = K;
})(typeof self !== 'undefined' ? self : this);
