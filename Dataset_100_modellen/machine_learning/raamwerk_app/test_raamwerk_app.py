"""Vergelijkt de JavaScript-rekenkern (raamwerk_kern.js, via Node) getal voor getal met de Python-methode
(sklearn-netwerken + layer_beams + koppel_segmenten.couple + nn_ncorr) op willekeurige raamwerken binnen het
ontwerpbereik en op het alles-in-één raamwerk.

python raamwerk_app/test_raamwerk_app.py
"""
import json
import random
import subprocess
import sys
from pathlib import Path

import joblib
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import koppel_segmenten as k
import koppel_nieuwe_netwerken_20261209 as nw
import analyse_n_correctie_20261210 as nc
from validatie_ongelijk_drie_20261209 import layer_beams
from maak_raamwerk_app import exporteer_netten

GEBRUIK = {'A': 1.75, 'B': 2.5, 'C': 5.0}
BUNDLES = {s: joblib.load(p) for s, p in nw.NETS.items()}


def segment(vorm, f, b):
    heeft = lambda f, b: 0 <= f < len(vorm) and vorm[f][0] <= b < vorm[f][1]
    return 'onder' if f == 0 else ('midden' if heeft(f + 1, b) else 'boven')


def python_bereken(spec):
    F, B = len(spec['heights']), len(spec['spans']); q = GEBRUIK[spec['categorie']]
    def predict(kd, f, w):
        b = BUNDLES[kd]
        d = {'L1_m': w[0], 'L2_m': w[1], 'L3_m': w[2], 'verdiepingshoogte_m': spec['heights'][f], 'balkbreedte_m': spec['balk_mm'][f][0] / 1000,
             'balkhoogte_m': spec['balk_mm'][f][1] / 1000, 'kolombreedte_m': spec['kolom_mm'][f][0] / 1000, 'kolomhoogte_m': spec['kolom_mm'][f][1] / 1000,
             'belastingbreedte_m': spec['belastingbreedte_m'], 'gebruiksbelasting_kn_m2': q, 'permanent_totaal_kn_m2': spec['permanent_kn_m2']}
        x = np.array([[d[n] for n in b['inputs']]])
        return nw.unpack13(b['y_scaler'].inverse_transform(b['model'].predict(b['x_scaler'].transform(x)))[0])
    beams = np.zeros((F, B, 5))
    for f, (s, e) in enumerate(spec['vorm']):
        per = {}
        for b in range(s, e):
            kd = segment(spec['vorm'], f, b)
            if kd not in per: per[kd] = layer_beams(lambda w, kd=kd, f=f: predict(kd, f, w), spec['spans'][s:e])
            beams[f, b] = per[kd][b - s]
    act = np.array([[s <= c <= e for c in range(B + 1)] for s, e in spec['vorm']])
    H = np.array(spec['heights'])[:, None]
    weight = np.array([[25 * spec['kolom_mm'][f][0] / 1000 * spec['kolom_mm'][f][1] / 1000 * spec['heights'][f] * 1.35] * (B + 1) for f in range(F)])
    r = k.couple(beams, H, weight, act)
    cfg = {'inputs': {'gebruiksbelasting_kn_m2': q, 'belastingbreedte_m': spec['belastingbreedte_m'], 'permanent_totaal_kn_m2': spec['permanent_kn_m2']}}
    present = {(f + 1, b) for f, (s, e) in enumerate(spec['vorm']) for b in range(s, e)}
    rc = nc.nn_ncorr(r, cfg, present, spec['spans'], F, B, 0.25)
    return {'beams': beams, 'N_bottom': rc['N_bottom'], 'N_top': rc['N_top'], 'M_top': r['M_top'], 'M_bottom': r['M_bottom'], 'V_column': r['V_column']}


def willekeurig(rng):
    F, B = rng.randint(3, 10), rng.randint(3, 10)
    vorm = [(0, B)]
    for _ in range(F - 1):
        s, e = vorm[-1]
        if e - s > 3 and rng.random() < .35:
            s2 = rng.randint(s, e - 3); e2 = rng.randint(s2 + 3, e); vorm.append((s2, e2))
        else: vorm.append((s, e))
    mm = lambda: [rng.randint(4, 20) * 50, rng.randint(4, 20) * 50]
    return {'spans': [round(rng.uniform(3, 10), 1) for _ in range(B)], 'heights': [round(rng.uniform(2.6, 3.6), 2) for _ in range(F)],
            'vorm': [list(v) for v in vorm], 'balk_mm': [mm() for _ in range(F)], 'kolom_mm': [mm() for _ in range(F)],
            'belastingbreedte_m': round(rng.uniform(3, 10), 1), 'categorie': rng.choice('ABC'), 'permanent_kn_m2': round(rng.uniform(1, 8), 2)}


def main():
    import validatie_alles_in_een_20261210 as v
    specs = [{'spans': v.SPANS, 'heights': v.HEIGHTS, 'vorm': [list(x) for x in v.VORM], 'balk_mm': [list(x) for x in v.BALKEN], 'kolom_mm': [list(x) for x in v.KOLOMMEN],
              'belastingbreedte_m': 5.0, 'categorie': 'A', 'permanent_kn_m2': 6.1666666667}]
    rng = random.Random(20261210); specs += [willekeurig(rng) for _ in range(40)]
    tmp = HERE / '_test'; tmp.mkdir(exist_ok=True)
    (tmp / 'netten.json').write_text(json.dumps(exporteer_netten()), encoding='utf-8'); (tmp / 'specs.json').write_text(json.dumps(specs), encoding='utf-8')
    js = ("const K=require(process.argv[2]);const fs=require('fs');const N=JSON.parse(fs.readFileSync(process.argv[3]));"
          "const S=JSON.parse(fs.readFileSync(process.argv[4]));const out=S.map(s=>{const c=K.controleer(s);if(c.fouten.length)return {fouten:c.fouten};"
          "const r=K.bereken(s,N);return {beams:r.beams,N_bottom:r.NN_Ncorr.N_bottom,N_top:r.NN_Ncorr.N_top,M_top:r.NN.M_top,M_bottom:r.NN.M_bottom,V_column:r.NN.V_column}});"
          "fs.writeFileSync(process.argv[5],JSON.stringify(out));")
    (tmp / 'run.js').write_text(js, encoding='utf-8')
    subprocess.run(['node', str(tmp / 'run.js'), str(HERE / 'raamwerk_kern.js'), str(tmp / 'netten.json'), str(tmp / 'specs.json'), str(tmp / 'uit.json')], check=True)
    res = json.loads((tmp / 'uit.json').read_text(encoding='utf-8')); worst = 0.
    for i, (spec, r) in enumerate(zip(specs, res)):
        assert 'fouten' not in r, (i, r['fouten'])
        p = python_bereken(spec)
        for key in p:
            a, b = np.asarray(p[key], float), np.asarray(r[key], float)
            err = float(np.max(np.abs(a - b))); worst = max(worst, err)
            assert err < 1e-6, (i, key, err)
    print(f'{len(specs)} raamwerken (alles-in-een + 40 willekeurig, 3-10 verdiepingen, 3-10 beuken): grootste verschil JS - Python {worst:.2e}  -> OK')


if __name__ == '__main__':
    main()
