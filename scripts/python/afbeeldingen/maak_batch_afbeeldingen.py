"""Maak vier afbeeldingen voor elk van de tien modellen in een berekende batch.

Gebruik vanuit de projectmap: python scripts/python/afbeeldingen/maak_batch_afbeeldingen.py
De nieuwste geslaagde batch onder Uitvoer/berekeningen wordt gebruikt.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path
import sys
import xml.etree.ElementTree as ET



BASE = Path(__file__).resolve().parents[3]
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


def draw_moments(xml_path, model_path, output, amplitude, dpi):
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

def clip_rows(rows, start, end):
    """Behoud alle interne stations en voeg de exacte snijvlakken toe."""
    return [section_moments(rows, start)] + [(*r, False) for r in rows if start+.0051 < r[0] < end-.0051] + [section_moments(rows, end)]


def segment_geometry(nodes, bars):
    """Bepaal de negen zichtbare staafdelen uit de modelgeometrie."""
    if 25 not in bars or 2 not in bars:
        raise ValueError('De verwachte segmentstaven S25 en S2 ontbreken.')
    span = nodes[bars[25][1]][0] - nodes[bars[25][0]][0]
    height = nodes[bars[2][1]][1] - nodes[bars[2][0]][1]
    if span <= 0 or height <= 0:
        raise ValueError('Ongeldige overspanning of verdiepingshoogte.')
    segment = {
        25: (0., span), 26: (0., span), 27: (0., span/2),
        2: (height/2, height), 3: (0., height/2),
        10: (height/2, height), 11: (0., height/2),
        14: (height/2, height), 15: (0., height/2),
    }
    expected_bars = {
        25: ((0., 2*height), (span, 2*height)),
        26: ((span, 2*height), (2*span, 2*height)),
        27: ((2*span, 2*height), (3*span, 2*height)),
        2: ((0., height), (0., 2*height)),
        3: ((0., 2*height), (0., 3*height)),
        10: ((span, height), (span, 2*height)),
        11: ((span, 2*height), (span, 3*height)),
        14: ((2*span, height), (2*span, 2*height)),
        15: ((2*span, 2*height), (2*span, 3*height)),
    }
    for bid, expected in expected_bars.items():
        if bid not in bars or any(math.dist(nodes[n], xy) > 1e-6 for n, xy in zip(bars[bid], expected)):
            raise ValueError(f'S{bid} ligt anders dan in het afgesproken segment. Controleer de geometrie.')
    return span, height, segment


def draw_segment_moments(xml, model, output, dpi, amplitude):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D
    from matplotlib.offsetbox import AnnotationBbox, TextArea, VPacker

    nodes, bars, supports = geometry(model)
    series, analysis = results(xml, nodes, bars)
    span, height, segment = segment_geometry(nodes, bars)
    clipped = {bid: clip_rows(series[bid], *limits) for bid, limits in segment.items()}
    peak = max(abs(r[i]) for rows in clipped.values() for r in rows for i in (1, 2))
    scale = amplitude / peak if peak else 0.

    def point(bid, s, moment=0.):
        a, b = (nodes[n] for n in bars[bid])
        length = math.dist(a, b)
        ux, uz = (b[0]-a[0])/length, (b[1]-a[1])/length
        return a[0]+ux*s-uz*moment*scale, a[1]+uz*s+ux*moment*scale

    fig = plt.figure(figsize=(22, 16), facecolor='white')
    grid = fig.add_gridspec(2, 2, height_ratios=[1.2, 1], wspace=.10, hspace=.20)
    ax = fig.add_subplot(grid[0, :])
    fig.suptitle('Segment | Momentomhullende fundamentele combinaties', x=.055, ha='left',
                 y=.972, fontsize=21, weight='bold', color=INK)
    order = {'2nd order':'2e orde', '1st order':'1e orde'}.get(analysis[0], analysis[0])
    fig.text(.055,.943, f'{order} | S25 + S26 + linker helft S27 | zes halve kolommen bij X = 0, {span:g} en {2*span:g} m', fontsize=12, color=INK)
    fig.text(.055,.919, 'Uitsnede van het volledige raamwerk. Snijvlakken zijn geen nieuwe opleggingen. Momenten [kNm]; afmetingen [m].', fontsize=11, color=INK)

    for bid, rows in clipped.items():
        start, end = segment[bid]
        a, b = point(bid,start), point(bid,end)
        ax.plot([a[0],b[0]],[a[1],b[1]],color=INK,lw=2,zorder=4)
        lower=[point(bid,r[0],r[1]) for r in rows]
        upper=[point(bid,r[0],r[2]) for r in rows]
        ax.fill(*zip(*(lower+upper[::-1])),color=BLUE,alpha=.08,lw=0)
        for curve,color in [(lower,BLUE),(upper,RED)]:
            ax.plot(*zip(*curve),color=color,lw=1.4,zorder=3)
        for row in rows:
            a=point(bid,row[0])
            for index,color in [(1,BLUE),(2,RED)]:
                b=point(bid,row[0],row[index])
                ax.plot([a[0],b[0]],[a[1],b[1]],color=color,lw=.55,alpha=.3)
        if bid not in (25,26,27):
            mid=point(bid,(start+end)/2)
            ax.annotate(f'S{bid}',mid,xytext=(-18,0),textcoords='offset points',
                        fontsize=10,color=INK,bbox=dict(fc='white',ec='none',pad=1))

    def label(bid, s, title, xybox):
        row=section_moments(series[bid],s)
        star='*' if row[5] else ''
        box=VPacker(children=[
            TextArea(title+star,textprops=dict(size=9,weight='bold',color=INK)),
            TextArea(f'min {row[1]:.2f}',textprops=dict(size=9,color=BLUE)),
            TextArea(f'max {row[2]:.2f}',textprops=dict(size=9,color=RED)),
        ],align='center',pad=0,sep=2)
        ax.add_artist(AnnotationBbox(box,point(bid,s),xybox=xybox,xycoords='data',boxcoords='data',
                      bboxprops=dict(fc='white',ec='#ccd8e1',lw=.6),pad=.4,
                      arrowprops=dict(arrowstyle='-',color='#9baeba',lw=.7),zorder=8))

    beam_points=[]
    for bid, positions, names, label_xs in [
        (25,(0.,span/2,span),('links','midden','rechts'),(.15*span,.5*span,.85*span)),
        (26,(0.,span/2,span),('links','midden','rechts'),(1.15*span,1.5*span,1.85*span)),
        (27,(0.,span/2),('links','snede = midden'),(2.14*span,2.43*span)),
    ]:
        for s,name,x in zip(positions,names,label_xs):
            label(bid,s,f'S{bid} {name}',(x,2*height-.29*height))
            beam_points.append((bid,name,s))
    cuts=[(2,height/2),(3,height/2),(10,height/2),(11,height/2),(14,height/2),(15,height/2),(27,span/2)]
    for bid,s in cuts:
        x,z=point(bid,s)
        if bid==27:
            ax.plot([x,x],[z-.09*height,z+.09*height],ls='--',color=INK,lw=1)
            ax.text(x+.03*span,z+.1*height,'snede',fontsize=9,color=INK)
        else:
            ax.plot([x-.047*span,x+.047*span],[z,z],ls='--',color=INK,lw=1)
            label(bid,s,f'S{bid} snede',(x+.11*span, z+.14*height if z>2*height else z-.14*height))
    for x in (0.,span,2*span): ax.plot(x,2*height,'o',color=INK,ms=5,zorder=6)
    if supports.get(3)=='100':
        ax.plot(-.028*span,2*height,marker='>',ms=8,color=INK)
        ax.plot([-.058*span,-.058*span],[1.93*height,2.07*height],color=INK,lw=1)
    ax.set_aspect('equal')
    ax.set_xlim(-.13*span,2.69*span); ax.set_ylim(1.15*height,2.88*height)
    ax.set_xticks([i*span/2 for i in range(6)]); ax.set_yticks([1.5*height,2*height,2.5*height])
    ax.set_xlabel('X [m]'); ax.set_ylabel('Z [m]')
    ax.grid(ls=':',color='#dbe3ea',lw=.6)
    ax.spines[['top','right']].set_visible(False)
    ax.legend(handles=[Line2D([0],[0],color=BLUE,label='Minimum M'),
                       Line2D([0],[0],color=RED,label='Maximum M'),
                       Line2D([0],[0],color=INK,ls='--',label='Snijvlak')],
              loc='upper center',bbox_to_anchor=(.5,1.13),ncol=3,frameon=False)
    ax.set_title(f'100 kNm = {100*scale:.3f} m diagramuitslag',loc='right',fontsize=9,pad=12)

    def table(cell,title,points):
        tax=fig.add_subplot(cell); tax.axis('off')
        tax.set_title(title,loc='left',fontsize=13,weight='bold',color=INK,pad=12)
        data=[]
        for bid,name,s in points:
            r=section_moments(series[bid],s); star='*' if r[5] else ''
            data.append([f'S{bid}',name,f'{s:.2f}',f'{r[1]:.2f}{star}',r[3],f'{r[2]:.2f}{star}',r[4]])
        height=(len(data)+2)/14
        tab=tax.table(cellText=data,colLabels=['Staaf','Positie','s [m]','M min\n[kNm]','BC min','M max\n[kNm]','BC max'],
                      colWidths=[.08,.24,.10,.17,.12,.17,.12],cellLoc='center',bbox=[0,1-height,1,height])
        tab.auto_set_font_size(False);tab.set_fontsize(9)
        for (r,c),entry in tab.get_celld().items():
            entry.set_edgecolor('white')
            if r==0:
                entry.set_height(entry.get_height()*1.6)
                entry.set_facecolor(INK);entry.set_text_props(color='white',weight='bold')
            else:
                entry.set_facecolor('#eef3f7' if r%2 else 'white')
                if c==3:entry.set_text_props(color=BLUE,weight='bold')
                if c==5:entry.set_text_props(color=RED,weight='bold')
    table(grid[1,0],'Balkmomenten | Uiteinden en oorspronkelijk veldmidden',beam_points)
    column_points=[]
    for bid in (2,3,10,11,14,15):
        for s in segment[bid]:
            name='balkknoop' if abs(point(bid,s)[1]-2*height)<1e-6 else 'snede'
            column_points.append((bid,name,s))
    table(grid[1,1],'Zes halve kolommen | Balkknoop en snijvlak',column_points)
    fig.text(.055,.065,'s = afstand vanaf de oorspronkelijke startknoop; BC = bepalende combinatie. * = interpolatie tussen exportpunten; BC dan onbekend.',fontsize=10,color=INK)
    fig.text(.055,.045,'Bij S27 stopt de uitsnede op het midden van de oorspronkelijke balk. Het rechter steunpunt van S27 valt buiten dit segment.',fontsize=10,color=INK)
    fig.text(.055,.025,f'Resultaten: {xml.name} | Geometrie: {model.name} | Positieve momenten links van de staafrichting start naar eind.',fontsize=9,color=INK)
    fig.subplots_adjust(left=.055,right=.96,top=.875,bottom=.105)
    output.parent.mkdir(parents=True,exist_ok=True)
    fig.savefig(output,dpi=dpi,facecolor='white');plt.close(fig)
    print(f'PNG: {output.resolve()}')

def load_data(xml, model, segment=False):
    nodes,bars,supports=geometry(model)
    series,analysis=results(xml,nodes,bars,quantity='ShearForce')
    if segment:
        span,height,limits=segment_geometry(nodes,bars)
    else:
        span=height=None
        limits={bid:(0.,math.dist(nodes[a],nodes[b])) for bid,(a,b) in bars.items()}
    visible={bid:clip_rows(series[bid],*bounds) for bid,bounds in limits.items()}
    columns=sorted(bid for bid in visible if abs(nodes[bars[bid][0]][0]-nodes[bars[bid][1]][0])<1e-8)
    beams=sorted(set(visible)-set(columns))
    return nodes,bars,supports,visible,limits,columns,beams,analysis,span,height


def draw_shear(xml, model, output, dpi=200, amplitude=None, segment=False):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D
    from matplotlib.offsetbox import AnnotationBbox, TextArea, VPacker
    nodes,bars,supports,series,limits,columns,beams,analysis,span,height=load_data(xml,model,segment)
    amplitude=amplitude if amplitude is not None else (.65 if segment else .75)
    peak=max(abs(r[i]) for rows in series.values() for r in rows for i in (1,2))
    scale=amplitude/peak if peak else 0.

    def point(bid,s,q=0.):
        a,b=(nodes[n] for n in bars[bid]);length=math.dist(a,b)
        ux,uz=(b[0]-a[0])/length,(b[1]-a[1])/length
        return a[0]+ux*s-uz*q*scale,a[1]+uz*s+ux*q*scale

    fig=plt.figure(figsize=(24,14) if segment else (26,21),facecolor='white')
    grid=fig.add_gridspec(2,2,height_ratios=[1.3,1],wspace=.10,hspace=.22)
    ax=fig.add_subplot(grid[0,:])
    title=('Segment | ' if segment else '')+'Dwarskrachtomhullende | Fundamentele combinaties'
    fig.suptitle(title,x=.055,ha='left',y=.973,fontsize=22,weight='bold',color=INK)
    order={'2nd order':'2e orde','1st order':'1e orde'}.get(analysis[0],analysis[0])
    fig.text(.055,.935 if segment else .945,f'{order} | Dwarskrachten [kN] | Balken: steunpunten | Kolommen: extremen over de getoonde lengte',fontsize=12,color=INK)
    if segment:
        fig.text(.055,.912,'S25 + S26 + linker helft S27; zes halve kolommen. Dit is een uitsnede, geen nieuwe berekening.',fontsize=11,color=INK)

    def label(bid,s,title,lo,hi,xybox):
        box=VPacker(children=[TextArea(title,textprops=dict(size=8 if segment else 7,weight='bold',color=INK)),
             TextArea(f'min {lo:.2f}',textprops=dict(size=8 if segment else 7,color=BLUE)),
             TextArea(f'max {hi:.2f}',textprops=dict(size=8 if segment else 7,color=RED))],align='center',pad=0,sep=1)
        ax.add_artist(AnnotationBbox(box,point(bid,s),xybox=xybox,xycoords='data',boxcoords='data',
                      bboxprops=dict(fc='white',ec='#d1dce5',lw=.5,alpha=.97),pad=.3,
                      arrowprops=dict(arrowstyle='-',color='#a3b2bd',lw=.5),zorder=8))

    beam_table=[];column_table=[]
    for bid,rows in series.items():
        lo_s,hi_s=limits[bid];a,b=point(bid,lo_s),point(bid,hi_s)
        ax.plot([a[0],b[0]],[a[1],b[1]],color=INK,lw=1.7,zorder=4)
        lower=[point(bid,r[0],r[1]) for r in rows];upper=[point(bid,r[0],r[2]) for r in rows]
        ax.fill(*zip(*(lower+upper[::-1])),color=BLUE,alpha=.07,lw=0)
        for curve,color in [(lower,BLUE),(upper,RED)]:ax.plot(*zip(*curve),color=color,lw=1.15,zorder=3)
        for r in rows:
            origin=point(bid,r[0])
            for index,color in [(1,BLUE),(2,RED)]:
                tip=point(bid,r[0],r[index])
                ax.plot([origin[0],tip[0]],[origin[1],tip[1]],color=color,alpha=.23,lw=.45)
        if bid in beams:
            # Alleen oorspronkelijke balkuiteinden: de snede midden in S27 is geen steunpunt.
            length=math.dist(*(nodes[n] for n in bars[bid]))
            start_left=nodes[bars[bid][0]][0]<nodes[bars[bid][1]][0]
            values=[f'S{bid}']
            for name,s in [('links',0. if start_left else length),('rechts',length if start_left else 0.)]:
                if not lo_s-.0051<=s<=hi_s+.0051:
                    values.extend(['buiten','-','buiten','-']);continue
                r=section_moments(rows,s)
                x,z=point(bid,s)
                shift=(.175*span if name=='links' else -.175*span) if segment else (1.05 if name=='links' else -1.05)
                label(bid,s,f'Balk {bid} {name}',r[1],r[2],(x+shift,z-(.32*height if segment else .95)))
                values.extend([f'{r[1]:.2f}',r[3],f'{r[2]:.2f}',r[4]])
            beam_table.append((bid,values))
        else:
            low,high=extreme(rows),extreme(rows,True)
            midpoint=(lo_s+hi_s)/2;x,z=point(bid,midpoint)
            # De variatie blijft getekend; we veronderstellen geen constante dwarskracht.
            dx=.12*span if segment else .58
            label_z=z-(.18*height if z<2*height else 0.) if segment else z-.50
            label(bid,midpoint,f'Kolom {bid}',low[1],high[2],(x+dx,label_z))
            column_table.append((bid,[f'S{bid}',f'{low[1]:.2f}',f'{low[0]:.2f}',low[3],
                                         f'{high[2]:.2f}',f'{high[0]:.2f}',high[4]]))
    if segment:
        for bid,s in [(2,height/2),(3,height/2),(10,height/2),(11,height/2),
                      (14,height/2),(15,height/2),(27,span/2)]:
            x,z=point(bid,s)
            ax.plot([x,x] if bid==27 else [x-.04*span,x+.04*span],
                    [z-.08*height,z+.08*height] if bid==27 else [z,z],ls='--',color=INK,lw=1)
        ax.text(2.52*span,2.12*height,'snede S27\ngeen steunpunt',fontsize=9,color=INK)
        ax.set_xlim(-.13*span,2.75*span);ax.set_ylim(1.23*height,2.78*height)
        ax.set_xticks([i*span/2 for i in range(6)]);ax.set_yticks([1.5*height,2*height,2.5*height])
    else:
        xs,zs=zip(*nodes.values())
        ax.set_xlim(min(xs)-1.1,max(xs)+1.8);ax.set_ylim(min(zs)-.8,max(zs)+1.2)
        ax.set_xticks(sorted(set(xs)));ax.set_yticks(sorted(set(zs)))
    for nid,(x,z) in nodes.items():
        if segment and (abs(z-2*height)>1e-6 or
                        not any(abs(x-target)<1e-6 for target in (0,span,2*span))):continue
        ax.plot(x,z,'o',ms=3,color=INK,zorder=5)
        if supports.get(nid)=='111':
            ax.plot([x-.2,x+.2],[z-.09,z-.09],color=INK,lw=2)
        elif supports.get(nid)=='100':
            ax.plot(x-.15,z,marker='>',ms=5,color=INK)
    ax.set_aspect('equal');ax.set_xlabel('X [m]');ax.set_ylabel('Z [m]')
    ax.grid(ls=':',color='#dbe3e9',lw=.6);ax.spines[['top','right']].set_visible(False)
    ax.legend(handles=[Line2D([0],[0],color=BLUE,label='Minimum V'),Line2D([0],[0],color=RED,label='Maximum V')],
              loc='upper center',bbox_to_anchor=(.5,1.10),ncol=2,frameon=False)
    ax.set_title(f'Dwarskrachtschaal: 100 kN = {100*scale:.3f} m uitslag',loc='right',fontsize=9,pad=12)

    def table(cell,title,entries,headers,widths,min_col,max_col):
        tax=fig.add_subplot(cell);tax.axis('off')
        tax.set_title(title,loc='left',fontsize=13,weight='bold',color=INK,pad=12)
        values=[r for _,r in sorted(entries)]
        height=(len(values)+2)/(max(len(beams),len(columns))+2)
        tab=tax.table(cellText=values,colLabels=headers,colWidths=widths,cellLoc='center',bbox=[0,1-height,1,height])
        tab.auto_set_font_size(False);tab.set_fontsize(8 if not segment else 9)
        for (r,c),entry in tab.get_celld().items():
            entry.set_edgecolor('white')
            if r==0:
                entry.set_height(entry.get_height()*1.7);entry.set_facecolor(INK);entry.set_text_props(color='white',weight='bold')
            else:
                entry.set_facecolor('#edf3f7' if r%2 else 'white')
                if c in min_col:entry.set_text_props(color=BLUE,weight='bold')
                if c in max_col:entry.set_text_props(color=RED,weight='bold')
    table(grid[1,0],'Balken | Dwarskracht aan de steunpunten',beam_table,
          ['Balk','Links min\n[kN]','BC','Links max\n[kN]','BC','Rechts min\n[kN]','BC','Rechts max\n[kN]','BC'],
          [.07,.145,.075,.145,.075,.145,.075,.145,.075],(1,5),(3,7))
    table(grid[1,1],'Kolommen | Extremen over '+('de halve kolom' if segment else 'de volledige staaf'),column_table,
          ['Kolom','V min\n[kN]','s min\n[m]','BC min','V max\n[kN]','s max\n[m]','BC max'],
          [.10,.17,.13,.13,.17,.13,.13],(1,),(4,))
    fig.text(.055,.060,'s = afstand vanaf de oorspronkelijke startknoop; BC = bepalende combinatie. Kolomextremen omvatten alle exportpunten in de getoonde lengte.',fontsize=10,color=INK)
    fig.text(.055,.042,'Tekens rechtstreeks uit de XML. Positieve diagramuitslag links van de staafrichting start naar eind. Werkelijke variatie blijft zichtbaar.',fontsize=10,color=INK)
    fig.text(.055,.024,f'Resultaten: {xml.name} | Geometrie: {model.name}',fontsize=9,color=INK)
    fig.subplots_adjust(left=.055,right=.96,top=.875 if segment else .90,bottom=.10)
    output.parent.mkdir(parents=True,exist_ok=True)
    fig.savefig(output,dpi=dpi,facecolor='white');plt.close(fig)
    print(f'PNG: {output.resolve()}')


def batch_paths(results: Path | None, models: Path | None) -> tuple[Path, Path, list[str]]:
    runs = sorted((BASE / 'Uitvoer' / 'berekeningen').glob('*/batch_status.csv'),
                  key=lambda path: path.stat().st_mtime)
    result_dir = results or (runs[-1].parent if runs else None)
    if result_dir is None or not result_dir.is_dir():
        raise ValueError('Geen batchresultaten gevonden; geef --results op.')
    status_file = result_dir / 'batch_status.csv'
    if not status_file.is_file():
        raise ValueError(f'Batchstatus ontbreekt: {status_file}')
    with status_file.open(newline='', encoding='utf-8-sig') as handle:
        statuses = list(csv.DictReader(handle))
    names = [f'model_{number:04d}' for number in range(1, 11)]
    if [row['Model'] for row in statuses] != names:
        raise ValueError('Batchstatus bevat niet precies model_0001 t/m model_0010.')
    failed = [row['Model'] for row in statuses if row['Status'] != 'geslaagd']
    if failed:
        raise ValueError(f'Niet alle berekeningen zijn geslaagd: {", ".join(failed)}')

    if models is None:
        parameters = result_dir / 'parameters.csv'
        if not parameters.is_file():
            raise ValueError('parameters.csv ontbreekt; geef --models op.')
        matches = [file.parent for file in (BASE / 'Uitvoer' / 'invoermodellen').glob('*/parameters.csv')
                   if file.read_bytes() == parameters.read_bytes()]
        if not matches:
            raise ValueError('Geen bijbehorende invoermodellen gevonden; geef --models op.')
        models = max(matches, key=lambda path: path.stat().st_mtime)
    if not models.is_dir():
        raise ValueError(f'Modelmap ontbreekt: {models}')
    for name in names:
        result_xml = result_dir / 'mechanica_xml' / f'{name}_mechanics.xml'
        model_xml = models / f'{name}.xml'
        if not result_xml.is_file() or not model_xml.is_file():
            raise ValueError(f'Mechanica-XML of model-XML ontbreekt voor {name}.')
    return result_dir, models, names


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--results', type=Path, help='Berekeningsmap met batch_status.csv.')
    parser.add_argument('--models', type=Path, help='Bijbehorende map met tien invoer-XML’s.')
    parser.add_argument('--output-dir', type=Path, help='Map voor de afbeeldingen per model.')
    parser.add_argument('--dpi', type=int, default=200)
    parser.add_argument('--uitslag', type=float, default=.65,
                        help='Diagramuitslag voor de twee segmentplots in modelmeters.')
    args = parser.parse_args()
    try:
        if not 50 <= args.dpi <= 600:
            raise ValueError('--dpi moet tussen 50 en 600 liggen.')
        if not math.isfinite(args.uitslag) or args.uitslag <= 0:
            raise ValueError('--uitslag moet positief en eindig zijn.')
        result_dir, model_dir, names = batch_paths(args.results, args.models)
        output_dir = args.output_dir or result_dir / 'afbeeldingen'
        print(f'Resultaten: {result_dir.resolve()}')
        print(f'Invoermodellen: {model_dir.resolve()}')
        for name in names:
            xml = result_dir / 'mechanica_xml' / f'{name}_mechanics.xml'
            model = model_dir / f'{name}.xml'
            output = output_dir / name
            draw_moments(xml, model, output / 'volledig_raamwerk_momenten.png', None, args.dpi)
            draw_shear(xml, model, output / 'volledig_raamwerk_dwarskrachten.png', args.dpi, None)
            draw_segment_moments(xml, model, output / 'segment_momenten.png', args.dpi, args.uitslag)
            draw_shear(xml, model, output / 'segment_dwarskrachten.png', args.dpi,
                       args.uitslag, segment=True)
            print(f'Klaar: {name} (4 afbeeldingen)')
        print(f'40 afbeeldingen staan in: {output_dir.resolve()}')
    except (ValueError, OSError, ET.ParseError, KeyError, ImportError) as error:
        print(f'Fout: {error}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
