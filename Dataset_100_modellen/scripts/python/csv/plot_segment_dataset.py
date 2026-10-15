"""Maak het goedgekeurde datasetoverzicht in pagina's van maximaal tien modellen."""

from __future__ import annotations

import argparse
import csv
from pathlib import Path
import sys

BASE = Path(__file__).resolve().parents[3]


SECTIONS = [
    ('Geometrie en materiaal', [
        ('model_id', 'Model'),
        ('overspanning_m', 'Overspanning\n[m]'),
        ('verdiepingshoogte_m', 'Verdiepingshoogte\n[m]'),
        ('balkbreedte_mm', 'Balkbreedte\n[mm]'),
        ('balkhoogte_mm', 'Balkhoogte\n[mm]'),
        ('kolombreedte_mm', 'Kolombreedte\n[mm]'),
        ('kolomhoogte_mm', 'Kolomhoogte\n[mm]'),
        ('betonklasse', 'Betonklasse'),
    ]),
    ('Belastingen en vloer', [
        ('model_id', 'Model'),
        ('belastingbreedte_m', 'Belastingbreedte\n[m]'),
        ('overig_permanent_kn_m2', 'Overig permanent\n[kN/m²]'),
        ('gebruikscategorie', 'Gebruiks-\ncategorie'),
        ('vloerdikte_m', 'Vloerdikte\n[m]'),
        ('vloer_eigengewicht_kn_m2', 'Vloer eigengewicht\n[kN/m²]'),
        ('permanent_totaal_kn_m2', 'Permanent totaal\n[kN/m²]'),
        ('permanente_lijnbelasting_kn_m', 'Permanente lijnlast\n[kN/m]'),
    ]),
    ('Geselecteerde segmentmomenten | fundamentele omhullende', [
        ('model_id', 'Model'),
        ('S25_links_M_max_kNm', 'S25 links\nM max [kNm]'),
        ('S25_midden_M_min_kNm', 'S25 midden\nM min [kNm]'),
        ('S25_rechts_M_max_kNm', 'S25 rechts\nM max [kNm]'),
        ('S26_links_M_max_kNm', 'S26 links\nM max [kNm]'),
        ('S26_midden_M_min_kNm', 'S26 midden\nM min [kNm]'),
        ('S26_rechts_M_max_kNm', 'S26 rechts\nM max [kNm]'),
    ]),
    ('Dwarskrachten bij de steunpunten | fundamentele omhullende', [
        ('model_id', 'Model'),
        ('S25_links_V_min_kN', 'S25 links\nV min [kN]'),
        ('S25_rechts_V_max_kN', 'S25 rechts\nV max [kN]'),
        ('S26_links_V_min_kN', 'S26 links\nV min [kN]'),
        ('S26_rechts_V_max_kN', 'S26 rechts\nV max [kN]'),
    ]),
]


def draw(csv_path: Path, output: Path, selected_rows=None, page_label='', dpi=220) -> None:
    """Teken de generieke leeswijzer en de bijbehorende modeltabellen."""
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.patches import Rectangle

    with csv_path.open(newline='', encoding='utf-8-sig') as handle:
        rows = list(csv.DictReader(handle, delimiter=';'))
    if selected_rows is not None:
        rows = selected_rows
    if not rows:
        raise ValueError('De CSV bevat geen modellen.')
    required = {field for _, columns in SECTIONS for field, _ in columns}
    missing = required - rows[0].keys()
    if missing:
        raise ValueError(f'Kolommen ontbreken: {", ".join(sorted(missing))}')

    INK, GREY, LIGHT = '#1d3445', '#677d8b', '#dce5ea'
    TEAL, RED, BLUE = '#168477', '#bf493e', '#226eb2'
    PAPER, PALE = '#ffffff', '#f3f7f9'
    plt.rcParams.update({'font.family': 'DejaVu Sans', 'mathtext.fontset': 'dejavusans',
                         'font.size': 11, 'text.color': INK, 'axes.labelcolor': INK})
    fig = plt.figure(figsize=(18, 30), facecolor=PAPER)


    def text(x, y, value, size=11, color=INK, weight='normal', **kwargs):
        return fig.text(x, y, value, fontsize=size, color=color, weight=weight, **kwargs)


    def rule(y, color=LIGHT):
        fig.add_artist(plt.Line2D([.045, .955], [y, y], transform=fig.transFigure, color=color, lw=.8))


    def section(y, number, title, note):
        text(.045, y, number, size=12, color=TEAL, weight='bold')
        text(.078, y, title, size=18, weight='bold')
        text(.955, y, note, size=9.5, color=GREY, ha='right')
        rule(y-.009)


    def ax_at(bounds):
        ax = fig.add_axes(bounds)
        ax.axis('off')
        return ax


    def dim(ax, a, b, label, offset=(0, 0), rotation=0, size=12):
        ax.annotate('', b, a, arrowprops=dict(arrowstyle='<->', color=GREY, lw=.85,
                                             shrinkA=0, shrinkB=0, mutation_scale=9))
        ax.text((a[0]+b[0])/2+offset[0], (a[1]+b[1])/2+offset[1], label,
                ha='center', va='center', rotation=rotation, fontsize=size, color=INK,
                bbox=dict(fc=PAPER, ec='none', pad=2))


    def cut(ax, x, y, vertical=False):
        if vertical:
            ax.plot([x-.025, x+.025], [y-.05, y+.05], lw=1, color=GREY)
            ax.plot([x+.01, x+.06], [y-.05, y+.05], lw=1, color=GREY)
        else:
            ax.plot([x-.04, x+.04], [y-.02, y+.02], lw=1, color=GREY)
            ax.plot([x-.04, x+.04], [y+.02, y+.06], lw=1, color=GREY)


    def frame(ax, names_y=.48):
        ax.set_xlim(-.24, 2.70)
        ax.set_ylim(-.57, .67)
        for x in (0, 1, 2):
            ax.plot([x, x], [-.24, .24], color=INK, lw=2.1, zorder=2)
            cut(ax, x, -.24)
            cut(ax, x, .24)
        ax.plot([0, 2], [0, 0], color=INK, lw=2.8, zorder=2)
        ax.plot([2, 2.5], [0, 0], color='#aab9c2', lw=2.8, zorder=2)
        cut(ax, 2.5, 0, vertical=True)
        for x, label in ((.5, 'BALK 1 · S25'), (1.5, 'BALK 2 · S26'), (2.25, '½ S27')):
            ax.text(x, names_y, label, ha='center', color=GREY, fontsize=9, weight='bold')


    text(.045, .976, 'Het segment als leeswijzer', size=28, weight='bold')
    text(.045, .961, 'Invoer en geselecteerde resultaten van de dataset', size=13, color=GREY)
    text(.955, .962, f'{page_label} · {len(rows)} modellen · eerste orde · lineair elastisch', size=9, color=GREY, ha='right')

    section(.935, '01', 'Invoer', 'Dezelfde symbolen staan in de tabellen. De schema’s zijn niet op schaal.')

    text(.045, .912, 'Segmentgeometrie en permanente lijnlast', size=12, weight='bold')
    geo = ax_at([.045, .812, .565, .095])
    frame(geo, names_y=-.12)
    geo.set_ylim(-.62, .70)
    for i in range(15):
        x = .09 + i*2.32/14
        geo.annotate('', (x, .035), (x, .40), arrowprops=dict(arrowstyle='-|>', lw=.9,
                                                           color=TEAL, mutation_scale=9))
    geo.plot([.09, 2.41], [.40, .40], color=TEAL, lw=.9)
    geo.text(1.25, .56, r'$w_g = B\,g_{tot}$', color=TEAL, ha='center', fontsize=16)
    for a, b, label in ((0, 1, r'$L$'), (1, 2, r'$L$'), (2, 2.5, r'$L/2$')):
        for x in (a, b):
            geo.plot([x, x], [-.31, -.45], color=LIGHT, lw=.8)
        dim(geo, (a, -.43), (b, -.43), label)
    dim(geo, (-.17, 0), (-.17, .24), r'$H/2$', offset=(-.025, 0), rotation=90, size=10)
    dim(geo, (-.17, -.24), (-.17, 0), r'$H/2$', offset=(-.025, 0), rotation=90, size=10)
    geo.text(1.25, -.60, 'L = overspanning     H = verdiepingshoogte', ha='center', fontsize=9.5, color=GREY)

    text(.65, .912, 'Balkdoorsnede', size=12, weight='bold')
    text(.82, .912, 'Kolomdoorsnede', size=12, weight='bold')
    for x, suffix in ((.65, 'b'), (.82, 'k')):
        ax = ax_at([x, .827, .135, .075])
        ax.set_xlim(-.18, 1)
        ax.set_ylim(-.3, 1.05)
        ax.set_aspect('equal')
        ax.add_patch(Rectangle((.05, .08), .52, .75, fc='#e8f1f0', ec=INK, lw=1.6))
        dim(ax, (.05, -.08), (.57, -.08), rf'$b_{suffix}$', offset=(0, -.015), size=14)
        dim(ax, (.76, .08), (.76, .83), rf'$h_{suffix}$', offset=(.025, 0), size=14)
    text(.65, .814, r'$b$ = breedte · $h$ = hoogte  [mm]', size=10, color=GREY)
    text(.65, .801, 'Betonklasse geldt voor balken en kolommen.', size=9, color=GREY)

    text(.045, .784, 'Belastingbreedte · bovenaanzicht', size=12, weight='bold')
    plan = ax_at([.045, .708, .255, .066])
    plan.set_xlim(-.1, 1.1)
    plan.set_ylim(-.05, 1.08)
    plan.add_patch(Rectangle((.02, .17), .70, .60, fc='#edf5f2', ec='none'))
    for y in (.17, .77):
        plan.plot([.02, .72], [y, y], color=INK, lw=2.3)
        plan.text(.36, y+(.09 if y>.5 else -.12), 'raamwerk', color=GREY, fontsize=9, ha='center')
    dim(plan, (.88, .17), (.88, .77), '$B$', offset=(.04, 0), size=15)
    plan.text(.36, .46, 'vloer', color=TEAL, ha='center', fontsize=11)

    text(.34, .784, 'Vloer · doorsnede', size=12, weight='bold')
    floor = ax_at([.34, .708, .25, .066])
    floor.set_xlim(-.08, 1.12)
    floor.set_ylim(-.05, 1.08)
    floor.add_patch(Rectangle((.02, .29), .73, .20, fc='#e5edf1', ec=INK, lw=1.2))
    floor.plot([.02, .75], [.53, .53], color=TEAL, lw=2)
    for x in (.12, .32, .52, .70):
        floor.annotate('', (x, .56), (x, .83), arrowprops=dict(arrowstyle='-|>', color=TEAL, lw=.9))
    floor.text(.37, .96, r'$g_o$  overige permanente belasting', ha='center', fontsize=9.5, color=TEAL)
    floor.text(.37, .13, r'$g_v$  eigengewicht vloer', ha='center', fontsize=10, color=GREY)
    dim(floor, (.91, .29), (.91, .49), '$t$', offset=(.065, 0), size=15)

    text(.65, .784, 'Van vlaklast naar lijnlast', size=12, weight='bold')
    text(.65, .760, r'$g_{tot}=g_v+g_o$', size=17, color=TEAL)
    text(.65, .741, r'$w_g=B\,g_{tot}$', size=17, color=TEAL)
    text(.65, .720, 'Gebruikscategorie A, B of C bepaalt de', size=10, color=GREY)
    text(.65, .707, 'veranderlijke belasting via Technosoft.', size=10, color=GREY)


    def table(bounds, columns, results=False):
        ax = ax_at(bounds)
        body = []
        for row in rows:
            vals = []
            for field, _ in columns:
                value = row[field]
                if field not in ('model_id', 'betonklasse', 'gebruikscategorie'):
                    number = float(value)
                    value = f'{number:.2f}' if results else f'{number:.3f}'.rstrip('0').rstrip('.')
                vals.append(value)
            body.append(vals)
        first = .14
        widths = [first] + [(1-first)/(len(columns)-1)]*(len(columns)-1)
        tab = ax.table(cellText=body, colLabels=[label for _, label in columns],
                       colWidths=widths, cellLoc='center', bbox=[0, 0, 1, 1])
        tab.auto_set_font_size(False)
        tab.set_fontsize(9.6)
        for (r, c), cell in tab.get_celld().items():
            cell.set_edgecolor('white')
            cell.set_linewidth(.8)
            if r == 0:
                cell.set_facecolor(INK)
                cell.set_text_props(color='white', weight='bold', fontsize=10.5)
                cell.set_height(cell.get_height()*1.45)
            else:
                cell.set_facecolor(PALE if r % 2 else 'white')
                if c == 0:
                    cell.set_text_props(color=INK, fontsize=9.3, weight='bold')
                elif results:
                    cell.set_text_props(color=BLUE if '_min_' in columns[c][0] else RED,
                                        weight='bold', fontsize=10)


    text(.045, .683, 'Geometrie en materiaal', size=12, weight='bold')
    table([.045, .568, .91, .105], [
        ('model_id', 'Model'), ('overspanning_m', '$L$\n[m]'),
        ('verdiepingshoogte_m', '$H$\n[m]'), ('balkbreedte_mm', '$b_b$\n[mm]'),
        ('balkhoogte_mm', '$h_b$\n[mm]'), ('kolombreedte_mm', '$b_k$\n[mm]'),
        ('kolomhoogte_mm', '$h_k$\n[mm]'), ('betonklasse', 'Betonklasse')])
    text(.045, .551, 'Belastingen en vloer', size=12, weight='bold')
    table([.045, .436, .91, .105], [
        ('model_id', 'Model'), ('belastingbreedte_m', '$B$\n[m]'),
        ('overig_permanent_kn_m2', '$g_o$\n[kN/m²]'), ('gebruikscategorie', 'Gebruiks-\ncategorie'),
        ('vloerdikte_m', '$t$\n[m]'), ('vloer_eigengewicht_kn_m2', '$g_v$\n[kN/m²]'),
        ('permanent_totaal_kn_m2', '$g_{tot}$\n[kN/m²]'),
        ('permanente_lijnbelasting_kn_m', '$w_g$\n[kN/m]')])

    section(.410, '02', 'Uitvoer', 'Fundamentele omhullende · rood = maximum · blauw = minimum')
    text(.045, .389, '1 = S25     2 = S26     L = links     R = rechts     V = veldmidden', size=10, color=GREY)


    def result_diagram(bounds, quantity):
        ax = ax_at(bounds)
        frame(ax, names_y=.55)
        ax.set_ylim(-.55, .70)
        def callout(x, tx, y, label, color):
            ax.annotate(label, (x, 0), (tx, y), color=color, ha='center', va='center',
                        fontsize=17, bbox=dict(fc='white', ec='none', pad=2.5),
                        arrowprops=dict(arrowstyle='-', color=color, lw=.95,
                                        shrinkA=3, shrinkB=3), zorder=5)
            ax.plot(x, 0, marker='o', color=color, ms=4.5, zorder=4)
        if quantity == 'M':
            for x, tx, label in ((0, .09, '$M_{L1}$'), (1, .83, '$M_{R1}$'),
                                 (1, 1.17, '$M_{L2}$'), (2, 1.91, '$M_{R2}$')):
                callout(x, tx, .30, label, RED)
            for x, label in ((.5, '$M_{V1}$'), (1.5, '$M_{V2}$')):
                callout(x, x, -.35, label, BLUE)
        else:
            for x, tx, label, color in ((0, .09, '$V_{L1}$', BLUE),
                                        (1, .83, '$V_{R1}$', RED),
                                        (1, 1.17, '$V_{L2}$', BLUE),
                                        (2, 1.91, '$V_{R2}$', RED)):
                callout(x, tx, .30, label, color)
            ax.text(1, -.40, 'De twee labels bij de middenknoop horen elk bij hun eigen balkuiteinde.',
                    ha='center', fontsize=9, color=GREY)
        return ax


    text(.045, .369, 'Momenten', size=13, weight='bold')
    result_diagram([.15, .295, .75, .072], 'M')
    table([.045, .195, .91, .092], [
        ('model_id', 'Model'), ('S25_links_M_max_kNm', '$M_{L1}$\n[kNm]'),
        ('S25_midden_M_min_kNm', '$M_{V1}$\n[kNm]'), ('S25_rechts_M_max_kNm', '$M_{R1}$\n[kNm]'),
        ('S26_links_M_max_kNm', '$M_{L2}$\n[kNm]'), ('S26_midden_M_min_kNm', '$M_{V2}$\n[kNm]'),
        ('S26_rechts_M_max_kNm', '$M_{R2}$\n[kNm]')], results=True)

    text(.045, .176, 'Dwarskrachten', size=13, weight='bold')
    result_diagram([.15, .107, .75, .066], 'V')
    table([.045, .015, .91, .085], [
        ('model_id', 'Model'), ('S25_links_V_min_kN', '$V_{L1}$\n[kN]'),
        ('S25_rechts_V_max_kN', '$V_{R1}$\n[kN]'), ('S26_links_V_min_kN', '$V_{L2}$\n[kN]'),
        ('S26_rechts_V_max_kN', '$V_{R2}$\n[kN]')], results=True)

    text(.045, .006, 'Leeswijzer voor alle modellen · snijvlakken zijn geen nieuwe opleggingen · getallen alleen in de tabellen',
         size=8, color=GREY)
    text(.955, .006, 'Weergave afgerond; CSV behoudt oorspronkelijke precisie.', size=8, color=GREY, ha='right')

    output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output, dpi=dpi, facecolor='white')
    plt.close(fig)
    print(f'PNG: {output.resolve()}')


def main() -> int:
    import json
    import math
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from batchbeheer import sha256, atomic_json
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--batch', required=True, type=Path)
    parser.add_argument('--pagina-grootte', type=int, default=10)
    parser.add_argument('--dpi', type=int, default=220)
    args = parser.parse_args()
    try:
        if not 1 <= args.pagina_grootte <= 10 or not 50 <= args.dpi <= 600:
            raise ValueError('Pagina-grootte moet 1..10 zijn en dpi 50..600.')
        csv_path = args.batch / 'uitvoer/segment_dataset.csv'
        output = args.batch / 'uitvoer/overzichten'
        output.mkdir(parents=True, exist_ok=True)
        with csv_path.open(newline='', encoding='utf-8-sig') as handle:
            rows = list(csv.DictReader(handle, delimiter=';'))
        page_count = math.ceil(len(rows) / args.pagina_grootte)
        signature = {'csv': sha256(csv_path), 'script': sha256(Path(__file__)),
                     'page_size': args.pagina_grootte, 'dpi': args.dpi}
        state_file = output / 'overzichten_status.json'
        names = [f'segment_dataset_overzicht_{i:03d}.png' for i in range(1, page_count + 1)]
        old = {}
        try:
            old = json.loads(state_file.read_text(encoding='utf-8'))
            if old['signature'] == signature and set(old['files']) == set(names) and all(
                    sha256(output / name) == old['files'][name] for name in names):
                print(f'{page_count} overzichtspagina(s) al actueel.')
                return 0
        except (OSError, ValueError, KeyError):
            pass
        for index, name in enumerate(names):
            start = index * args.pagina_grootte
            draw(csv_path, output / name, rows[start:start + args.pagina_grootte],
                 f'Pagina {index + 1}/{page_count}', args.dpi)
        # Alleen eerder door dit script geregistreerde pagina's opruimen.
        import re
        for name in old.get('files', {}):
            if name not in names and re.fullmatch(r'segment_dataset_overzicht_[0-9]{3,5}\.png', name):
                (output / name).unlink(missing_ok=True)
        atomic_json(state_file, {'signature': signature, 'files': {name: sha256(output / name) for name in names}})
        print(f'{page_count} pagina(s), {len(rows)} modellen in {output}')
    except (ValueError, OSError, KeyError, ImportError) as error:
        print(f'Fout: {error}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
