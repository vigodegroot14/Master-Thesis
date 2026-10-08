"""Maak een PNG van de fundamentele momentomhullende uit Technosoft XML.

Gebruik: python plot_momenten.py
Of: python plot_momenten.py "pad/naar/Data Generation_mechanics.xml"
Geometrie: --model "invoer.xml" of --model "raamwerk_geometrie.json".
Benodigd: matplotlib (python -m pip install matplotlib).
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

BASE = Path(__file__).resolve().parent
BLUE, RED, INK = '#1769aa', '#c34436', '#233445'


def geometry(path):
    if path.suffix.lower() == '.json':
        data = json.loads(path.read_text(encoding='utf-8-sig'))
        nodes = {int(k): tuple(map(float, v)) for k, v in data['nodes'].items()}
        bars = {int(k): tuple(map(int, v)) for k, v in data['bars'].items()}
        supports = {int(k): v for k, v in data.get('supports', {}).items()}
    else:
        root = ET.parse(path).getroot()
        nodes = {int(e.attrib['ID']): (float(e.attrib['X']), float(e.attrib['Z']))
                 for e in root.findall('Nodes/Node') if 'ID' in e.attrib}
        bars = {int(e.attrib['ID']): (int(e.attrib['StartNodeID']), int(e.attrib['EndNodeID']))
                for e in root.findall('Bars/Bar') if 'ID' in e.attrib}
        supports = {int(e.attrib['NodeID']): e.attrib['DirectionXZR']
                    for e in root.findall('FixedSupports/FixedSupport') if 'NodeID' in e.attrib}
    if not nodes or not bars:
        raise ValueError(f'{path.name} bevat geen knoopcoordinaten en staven. Geef een invoer-XML met --model.')
    for bid, (start, end) in bars.items():
        if start not in nodes or end not in nodes or math.dist(nodes[start], nodes[end]) == 0:
            raise ValueError(f'Ongeldige geometrie voor staaf {bid}.')
    return nodes, bars, supports


def results(path, nodes, bars, quantity='BendingMoment'):
    root = ET.parse(path).getroot()
    series = {}
    analyses = set()
    for e in root.findall('EnvelopeIntermediateBarResults/IntermediateBarResult'):
        a = e.attrib
        if a.get('LoadCombinationType') != 'Fundamental':
            continue
        bid = int(a['BarID'])
        row = (float(a['LocalXPosition']), float(a[f'Minimum{quantity}']),
               float(a[f'Maximum{quantity}']), a.get(f'LoadCombinationMinimum{quantity}', '?'),
               a.get(f'LoadCombinationMaximum{quantity}', '?'))
        if not all(math.isfinite(v) for v in row[:3]) or row[1] > row[2] + 1e-6:
            raise ValueError(f'Ongeldige {quantity}-resultaten voor staaf {bid}.')
        series.setdefault(bid, []).append(row)
        analyses.add((a.get('GeometricalAnalysis', '?'), a.get('MaterialBehaviour', '?'),
                      a.get('MaterialProperties', '?')))
    if set(series) != set(bars):
        raise ValueError(f'Staafnummers van resultaten en geometrie verschillen. '
                         f'Zonder resultaat: {sorted(set(bars)-set(series))}; '
                         f'zonder geometrie: {sorted(set(series)-set(bars))}.')
    if len(analyses) != 1:
        raise ValueError('Meerdere of geen analysevarianten gevonden; deze mogen niet als een curve worden verbonden.')
    for bid, rows in series.items():
        rows.sort(key=lambda row: row[0])
        length = math.dist(nodes[bars[bid][0]], nodes[bars[bid][1]])
        if len(rows) < 2 or abs(rows[0][0]) > .011 or abs(rows[-1][0] - length) > .011:
            raise ValueError(f'Onvolledig resultaat of afwijkende staaflengte voor staaf {bid}.')
        if any(x[0] < -.011 or x[0] > length + .011 for x in rows):
            raise ValueError(f'Resultaatpositie buiten staaf {bid}.')
    return series, next(iter(analyses))


def extreme(rows, maximum=False):
    index = 2 if maximum else 1
    return (max if maximum else min)(rows, key=lambda row: row[index])


def section_moments(rows, position):
    """Gebruik een exportpunt; interpoleer alleen als het midden niet is uitgevoerd."""
    matches = [row for row in rows if abs(row[0] - position) <= .0051]
    if matches:
        # Bij dubbele stations beide zijden meenemen in de omhullende.
        lo, hi = extreme(matches), extreme(matches, True)
        return (position, lo[1], hi[2], lo[3], hi[4], False)
    for left, right in zip(rows, rows[1:]):
        if left[0] < position < right[0]:
            weight = (position-left[0])/(right[0]-left[0])
            values = [left[i]+weight*(right[i]-left[i]) for i in (1, 2)]
            # Geen bepalende combinatie afleiden uit geinterpoleerde omhullendes.
            return (position, *values, '-', '-', True)
    raise ValueError(f'Geen resultaat beschikbaar op s={position:.3f} m.')


def beam_stations(rows, start, end):
    length = math.dist(start, end)
    positions = (0., length/2, length) if start[0] < end[0] else (length, length/2, 0.)
    return [section_moments(rows, s) for s in positions]


def draw(xml_path, model_path, output, amplitude, dpi):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D
    from matplotlib.offsetbox import AnnotationBbox, TextArea, VPacker

    nodes, bars, supports = geometry(model_path)
    series, analysis = results(xml_path, nodes, bars)
    maximum_abs = max(abs(row[i]) for rows in series.values() for row in rows for i in (1, 2))
    xs, zs = zip(*nodes.values())
    gaps = [b-a for values in (sorted(set(xs)), sorted(set(zs))) for a, b in zip(values, values[1:]) if b-a > 1e-6]
    amplitude = amplitude if amplitude is not None else .27 * min(gaps)
    factor = amplitude / maximum_abs if maximum_abs else 0
    columns = sorted(b for b, (a, c) in bars.items() if abs(nodes[a][0]-nodes[c][0]) < 1e-8)
    beams = sorted(set(bars)-set(columns))
    stations = {bid: beam_stations(series[bid], *(nodes[n] for n in bars[bid])) for bid in beams}
    fig = plt.figure(figsize=(26, 25), facecolor='white')
    grid = fig.add_gridspec(3, 2, height_ratios=[1.45, .95, .65], hspace=.23, wspace=.09)
    ax = fig.add_subplot(grid[0, :])
    fig.suptitle('Momentomhullende | Fundamentele combinaties', x=.055, ha='left', y=.976,
                 fontsize=23, fontweight='bold', color=INK)
    order = {'2nd order': '2e orde', '1st order': '1e orde'}.get(analysis[0], analysis[0])
    fig.text(.055, .948, f'{order}  |  Momenten in kNm  |  Afmetingen in m  |  Minimum en maximum per resultaatpositie',
             fontsize=12, color=INK)

    def point(bid, s, moment=0):
        start, end = (nodes[n] for n in bars[bid])
        length = math.dist(start, end)
        ux, uz = (end[0]-start[0])/length, (end[1]-start[1])/length
        return start[0]+ux*s-uz*moment*factor, start[1]+uz*s+ux*moment*factor

    for bid, rows in sorted(series.items()):
        start, end = (nodes[n] for n in bars[bid])
        ax.plot([start[0], end[0]], [start[1], end[1]], color=INK, lw=1.65, zorder=4)
        low = [point(bid, r[0], r[1]) for r in rows]
        high = [point(bid, r[0], r[2]) for r in rows]
        polygon = low + high[::-1]
        ax.fill(*zip(*polygon), color=BLUE, alpha=.075, lw=0)
        for points, color in [(low, BLUE), (high, RED)]:
            ax.plot(*zip(*points), color=color, lw=1.15, zorder=3)
        for row, p, q in zip(rows, low, high):
            baseline = point(bid, row[0])
            ax.plot([baseline[0],p[0]], [baseline[1],p[1]], color=BLUE, alpha=.23, lw=.45)
            ax.plot([baseline[0],q[0]], [baseline[1],q[1]], color=RED, alpha=.23, lw=.45)
        midpoint = ((start[0]+end[0])/2, (start[1]+end[1])/2)
        ax.annotate(f'S{bid}', midpoint, xytext=(5, 5), textcoords='offset points', fontsize=8,
                    color=INK, zorder=6, bbox=dict(fc='white', ec='none', alpha=.85, pad=1))
    for nid, (x, z) in nodes.items():
        ax.plot(x, z, 'o', ms=2.7, color=INK, zorder=5)
        if supports.get(nid) == '111':
            ax.plot([x-.20,x+.20], [z-.09,z-.09], color=INK, lw=2)
            for dx in [-.16,-.08,0,.08,.16]:
                ax.plot([x+dx,x+dx-.06],[z-.09,z-.23],color=INK,lw=.7)
        elif supports.get(nid) == '100':
            ax.plot(x-.17,z,marker='>',ms=5,color=INK)
            ax.plot([x-.30,x-.30],[z-.15,z+.15],color=INK,lw=.8)
    # Drie aparte vakjes per ligger, binnen de eigen beuk zodat aangrenzende
    # steunpuntswaarden niet over elkaar vallen. De punten blijven op de staafas.
    for bid in beams:
        start, end = (nodes[n] for n in bars[bid])
        left_x, right_x = sorted([start[0], end[0]])
        span = right_x-left_x
        for label, row, label_x in zip(('links', 'midden', 'rechts'), stations[bid],
                                      (left_x+.16*span, left_x+.5*span, left_x+.84*span)):
            anchor = point(bid, row[0])
            mark = '*' if row[5] else ''
            box = VPacker(children=[
                TextArea(f'Balk {bid}', textprops=dict(size=7.4, color=INK, weight='bold')),
                TextArea(f'{label}{mark}', textprops=dict(size=7.4, color=INK)),
                TextArea(f'min {row[1]:.2f}', textprops=dict(size=7.4, color=BLUE)),
                TextArea(f'max {row[2]:.2f}', textprops=dict(size=7.4, color=RED)),
            ], align='center', pad=0, sep=1)
            label_z = (start[1]+end[1])/2 - 1.28
            annotation = AnnotationBbox(box, anchor, xybox=(label_x,label_z),
                                       xycoords='data', boxcoords='data', frameon=True,
                                       bboxprops=dict(fc='white',ec='#d0dce5',lw=.6,alpha=.97),
                                       arrowprops=dict(arrowstyle='-',color='#9caebb',lw=.55),
                                       pad=.3, zorder=8)
            ax.add_artist(annotation)
            ax.plot(*anchor, 'o', ms=2.6, color=INK, zorder=7)

    # Globale extremen boven de grafiek, buiten de liggerlabels.
    summary = []
    for is_max, color in [(False, BLUE), (True, RED)]:
        index = 2 if is_max else 1
        bid, row = (max if is_max else min)(
            ((b, extreme(rows, is_max)) for b, rows in series.items()), key=lambda v: v[1][index])
        p = point(bid, row[0], row[index])
        ax.scatter(*p, s=40, color=color, edgecolors='white', zorder=9)
        summary.append(f"Globaal {'max' if is_max else 'min'}: {row[index]:.2f} kNm (S{bid}, s={row[0]:.2f} m, BC {row[4 if is_max else 3]})")
    fig.text(.055,.925,'   |   '.join(summary),fontsize=11,color=INK)
    ax.set_aspect('equal')
    ax.set_xlim(min(xs)-1.5*amplitude-.5, max(xs)+1.5*amplitude+.5)
    ax.set_ylim(min(zs)-1.8*amplitude-.3, max(zs)+1.8*amplitude+.3)
    ax.set_xticks(sorted(set(xs)))
    ax.set_yticks(sorted(set(zs)))
    ax.set_xlabel('X [m]', fontsize=10)
    ax.set_ylabel('Z [m]', fontsize=10)
    ax.grid(color='#dce3e9', ls=':', lw=.6)
    ax.spines[['top','right']].set_visible(False)
    ax.legend(handles=[Line2D([0],[0],color=BLUE,label='Minimum M'),
                       Line2D([0],[0],color=RED,label='Maximum M'),
                       Line2D([0],[0],color=INK,label='Staafas / staafnummer S')],
              loc='upper center', bbox_to_anchor=(.5,1.065), ncol=3, frameon=False)
    ax.set_title(f'Momentschaal: 100 kNm = {100*factor:.3f} m diagramuitslag',loc='right',fontsize=9,pad=9,color=INK)

    fig.text(.055,.908,'Balklabels: momenten van de horizontale staaf zelf, links / midden (L/2) / rechts. Minimum en maximum in kNm.',fontsize=11,color=INK)

    def make_table(cell, title, rows, headers, widths, minimum_cols, maximum_cols):
        table_ax = fig.add_subplot(cell)
        table_ax.axis('off')
        table_ax.set_title(title,loc='left',fontsize=14,fontweight='bold',color=INK,pad=12)
        table = table_ax.table(cellText=rows, colLabels=headers, cellLoc='center',
                              colWidths=widths, bbox=[0,0,1,1])
        table.auto_set_font_size(False)
        table.set_fontsize(9)
        for (r,c), entry in table.get_celld().items():
            entry.set_edgecolor('white')
            if r == 0:
                entry.set_height(entry.get_height()*1.8)
                entry.set_facecolor(INK); entry.set_text_props(color='white',weight='bold')
            else:
                entry.set_facecolor('#f0f4f7' if r%2 else '#ffffff')
                if c in minimum_cols: entry.set_text_props(color=BLUE,weight='bold')
                if c in maximum_cols: entry.set_text_props(color=RED,weight='bold')

    beam_rows = []
    for bid in beams:
        values = [str(bid)]
        for row in stations[bid]:
            mark = '*' if row[5] else ''
            values.extend([f'{row[1]:.2f}{mark}',row[3],f'{row[2]:.2f}{mark}',row[4]])
        beam_rows.append(values)
    headers = ['Balkstaaf']
    for label in ('Balk links','Veldmidden','Balk rechts'):
        headers.extend([f'{label}\nM min [kNm]','BC min',f'{label}\nM max [kNm]','BC max'])
    make_table(grid[1,:], 'Horizontale balken | Balkmomenten bij linker steunpunt, veldmidden en rechter steunpunt',
               beam_rows, headers, [.055]+[.095,.06,.095,.06]*3, (1,5,9), (3,7,11))

    # De bestaande kolominformatie blijft apart beschikbaar.
    split = (len(columns)+1)//2
    for cell, ids in [(grid[2,0],columns[:split]),(grid[2,1],columns[split:])]:
        if not ids:
            continue
        rows = []
        for bid in ids:
            lo, hi = extreme(series[bid]), extreme(series[bid], True)
            rows.append([str(bid), f'{lo[1]:.2f}', f'{lo[0]:.2f}', lo[3],
                         f'{hi[2]:.2f}', f'{hi[0]:.2f}', hi[4]])
        make_table(cell, 'Kolommen | Extremen per staaf', rows,
                   ['Staaf','M min\n[kNm]','s min\n[m]','BC min','M max\n[kNm]','s max\n[m]','BC max'],
                   [.09,.18,.14,.13,.18,.14,.13], (1,), (4,))
    fig.text(.055,.062,'Veldmoment = moment op L/2, niet noodzakelijk het extremum in het veld. * = lineair geinterpoleerd; bepalende BC dan niet bekend.',fontsize=10,color=INK)
    fig.text(.055,.047,'s = afstand vanaf de startknoop; BC = bepalende belastingcombinatie. Links/rechts volgen de geometrie, ook bij omgekeerde staafrichting.',fontsize=10,color=INK)
    fig.text(.055,.032,'Positief moment: links van de staafrichting start → eind (bij horizontale staven naar rechts: boven de staafas). Geen vervormde geometrie.',fontsize=10,color=INK)
    fig.text(.055,.016,f'Resultaten: {xml_path.name}  |  Geometrie: {model_path.name}',fontsize=9,color='#546473')
    fig.subplots_adjust(left=.055,right=.96,top=.875,bottom=.09)
    output.parent.mkdir(parents=True,exist_ok=True)
    fig.savefig(output,dpi=dpi,facecolor='white')
    plt.close(fig)
    print(f'PNG: {output.resolve()}')
    print(f'{len(bars)} staven; {sum(map(len,series.values()))} resultaatposities; {order}.')


def main():
    parser = argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('xml',nargs='?',type=Path,help='Standaard: nieuwste *_mechanics.xml in Uitvoer.')
    parser.add_argument('--model',type=Path,default=BASE/'raamwerk_geometrie.json')
    parser.add_argument('--output',type=Path,help='Standaard: naast de resultaten-XML.')
    parser.add_argument('--uitslag',type=float,help='Maximale diagramuitslag in modelmeters; standaard automatisch.')
    parser.add_argument('--dpi',type=int,default=200)
    args=parser.parse_args()
    try:
        candidates=list((BASE/'Uitvoer').glob('**/*_mechanics.xml')) + list(BASE.glob('*_mechanics.xml'))
        xml=args.xml or (max(candidates,key=lambda p:p.stat().st_mtime) if candidates else None)
        if xml is None: raise ValueError('Geen *_mechanics.xml gevonden. Geef het XML-pad als argument.')
        if args.uitslag is not None and (not math.isfinite(args.uitslag) or args.uitslag <= 0):
            raise ValueError('--uitslag moet positief en eindig zijn.')
        if not 50 <= args.dpi <= 600: raise ValueError('--dpi moet tussen 50 en 600 liggen.')
        draw(xml,args.model,args.output or xml.with_name(xml.stem+'_momenten_fundamenteel.png'),args.uitslag,args.dpi)
    except (ValueError,OSError,ET.ParseError,KeyError,ImportError) as error:
        print(f'Fout: {error}',file=sys.stderr)
        return 1
    return 0


if __name__=='__main__':
    sys.exit(main())
