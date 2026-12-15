"""Bouwt raamwerk_app.html: één zelfstandig bestand (geen Python of server nodig) met de drie segmentnetwerken
(gewichten + schaalfactoren), de rekenkern (raamwerk_kern.js) en de invoer/diagrammen (raamwerk_ui.js).

python raamwerk_app/maak_raamwerk_app.py      (daarna: python raamwerk_app/test_raamwerk_app.py)
"""
import base64
import hashlib
import json
import sys
from datetime import date
from pathlib import Path

import joblib

HERE = Path(__file__).resolve().parent
SITE = HERE.parents[2]  # hoofdmap repo: GitHub Pages opent daar index.html
sys.path.insert(0, str(HERE.parent))
import koppel_nieuwe_netwerken_20261209 as nw


def exporteer_netten():
    out = {}
    for seg, path in nw.NETS.items():
        b = joblib.load(path); m = b['model']
        assert m.activation == 'relu' and m.out_activation_ == 'identity' and b['epochs'] == 3000 and len(b['outputs']) == 13
        out[seg] = {'inputs': list(b['inputs']), 'outputs': list(b['outputs']), 'xm': b['x_scaler'].mean_.tolist(), 'xs': b['x_scaler'].scale_.tolist(),
                    'ym': b['y_scaler'].mean_.tolist(), 'ys': b['y_scaler'].scale_.tolist(), 'W': [w.tolist() for w in m.coefs_], 'b': [v.tolist() for v in m.intercepts_],
                    'bron': str(Path(path).relative_to(HERE.parent)), 'sha256': hashlib.sha256(Path(path).read_bytes()).hexdigest()[:16]}
    return out


def logos(html):
    """Vervangt de logo-plaatshouders door data-URI's (pagina blijft één bestand)."""
    for key, naam in {'{{LOGO_TUE_WIT}}': 'tue_wit.png', '{{LOGO_PIETERS_WIT}}': 'pieters_wit.png', '{{LOGO_TUE}}': 'tue.png', '{{LOGO_PIETERS}}': 'pieters.png', '{{FAVICON}}': 'favicon.png'}.items():
        assert key in html, key
        html = html.replace(key, 'data:image/png;base64,' + base64.b64encode((HERE / 'logos' / naam).read_bytes()).decode())
    return html


def maak_uitleg(app_sjabloon):
    """uitleg.html: zelfde huisstijl-CSS als de app (overgenomen uit het app-sjabloon)."""
    css = app_sjabloon[app_sjabloon.index('<link rel="preconnect"'):app_sjabloon.index('</style>') + len('</style>')]
    html = (HERE / 'uitleg_sjabloon.html').read_text(encoding='utf-8')
    for key, value in {'{{HUISSTIJL}}': css, '{{DATUM}}': date.today().isoformat()}.items():
        assert html.count(key) == 1, key
        html = html.replace(key, value)
    (HERE / 'uitleg.html').write_text(logos(html), encoding='utf-8')
    print('geschreven:', HERE / 'uitleg.html')


def main():
    netten = exporteer_netten()
    html = (HERE / 'raamwerk_sjabloon.html').read_text(encoding='utf-8')
    maak_uitleg(html)
    for key, value in {'/*KERN*/': (HERE / 'raamwerk_kern.js').read_text(encoding='utf-8'), '/*UI*/': (HERE / 'raamwerk_ui.js').read_text(encoding='utf-8'),
                       '/*NETTEN*/': 'const NETTEN = ' + json.dumps(netten, separators=(',', ':')) + ';', '{{DATUM}}': date.today().isoformat(),
                       '{{BRON}}': ', '.join(f'{s}: {v["bron"]} ({v["sha256"]})' for s, v in netten.items())}.items():
        assert html.count(key) == 1, key
        html = html.replace(key, value)
    (HERE / 'raamwerk_app.html').write_text(logos(html), encoding='utf-8')
    # publicatiekopie voor GitHub Pages: app als index.html, uitleg linkt terug naar ./
    (SITE / 'index.html').write_text(logos(html), encoding='utf-8')
    uitleg = (HERE / 'uitleg.html').read_text(encoding='utf-8')
    (SITE / 'uitleg.html').write_text(uitleg.replace('href="raamwerk_app.html"', 'href="./"'), encoding='utf-8')
    print('geschreven:', HERE / 'raamwerk_app.html', f'{len(html) / 1e3:.0f} kB')


if __name__ == '__main__':
    main()
