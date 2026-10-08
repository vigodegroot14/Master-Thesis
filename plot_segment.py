"""Plot het segment S25 + S26 + linker helft S27 met zes halve kolommen.

    python plot_segment.py
    python plot_segment.py "pad/naar/Data Generation_mechanics.xml"

Gebruikt plot_momenten.py en raamwerk_geometrie.json uit dezelfde map.
Dit is een uitsnede van de bestaande resultaten, geen nieuwe segmentberekening.
"""
from pathlib import Path
import argparse
import math
import sys
import xml.etree.ElementTree as ET

from plot_momenten import BASE, BLUE, RED, INK, geometry, results, section_moments

# Afstanden langs de oorspronkelijke staaf, vanaf zijn startknoop.
SEGMENT = {
    25: (0., 6.), 26: (0., 6.), 27: (0., 3.),
    2: (1.5, 3.), 3: (0., 1.5),
    10: (1.5, 3.), 11: (0., 1.5),
    14: (1.5, 3.), 15: (0., 1.5),
}
EXPECTED = {
    25: ((0., 6.), (6., 6.)), 26: ((6., 6.), (12., 6.)),
    27: ((12., 6.), (18., 6.)),
    2: ((0., 3.), (0., 6.)), 3: ((0., 6.), (0., 9.)),
    10: ((6., 3.), (6., 6.)), 11: ((6., 6.), (6., 9.)),
    14: ((12., 3.), (12., 6.)), 15: ((12., 6.), (12., 9.)),
}


def clip_rows(rows, start, end):
    """Behoud alle interne stations en voeg de exacte snijvlakken toe."""
    return [section_moments(rows, start)] + [(*r, False) for r in rows if start+.0051 < r[0] < end-.0051] + [section_moments(rows, end)]


def draw(xml, model, output, dpi, amplitude):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D
    from matplotlib.offsetbox import AnnotationBbox, TextArea, VPacker

    nodes, bars, supports = geometry(model)
    series, analysis = results(xml, nodes, bars)
    for bid, expected in EXPECTED.items():
        if bid not in bars or any(math.dist(nodes[n], xy) > 1e-6 for n, xy in zip(bars[bid], expected)):
            raise ValueError(f'S{bid} ligt anders dan in het afgesproken segment. Controleer de geometrie.')
    clipped = {bid: clip_rows(series[bid], *limits) for bid, limits in SEGMENT.items()}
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
    fig.text(.055,.943, f'{order} | S25 + S26 + linker helft S27 | zes halve kolommen bij X = 0, 6 en 12 m', fontsize=12, color=INK)
    fig.text(.055,.919, 'Uitsnede van het volledige raamwerk. Snijvlakken zijn geen nieuwe opleggingen. Momenten [kNm]; afmetingen [m].', fontsize=11, color=INK)

    for bid, rows in clipped.items():
        start, end = SEGMENT[bid]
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
        (25,(0.,3.,6.),('links','midden','rechts'),(.9,3.,5.1)),
        (26,(0.,3.,6.),('links','midden','rechts'),(6.9,9.,11.1)),
        (27,(0.,3.),('links','snede = midden'),(12.85,14.6)),
    ]:
        for s,name,x in zip(positions,names,label_xs):
            label(bid,s,f'S{bid} {name}',(x,5.13))
            beam_points.append((bid,name,s))
    cuts=[(2,1.5),(3,1.5),(10,1.5),(11,1.5),(14,1.5),(15,1.5),(27,3.)]
    for bid,s in cuts:
        x,z=point(bid,s)
        if bid==27:
            ax.plot([x,x],[z-.28,z+.28],ls='--',color=INK,lw=1)
            ax.text(x+.1,z+.3,'snede',fontsize=9,color=INK)
        else:
            ax.plot([x-.28,x+.28],[z,z],ls='--',color=INK,lw=1)
            label(bid,s,f'S{bid} snede',(x+.65, z+.42 if z>6 else z-.42))
    for x in (0.,6.,12.): ax.plot(x,6.,'o',color=INK,ms=5,zorder=6)
    if supports.get(3)=='100':
        ax.plot(-.17,6.,marker='>',ms=8,color=INK)
        ax.plot([-.35,-.35],[5.8,6.2],color=INK,lw=1)
    ax.set_aspect('equal')
    ax.set_xlim(-.8,16.1); ax.set_ylim(3.45,8.65)
    ax.set_xticks([0,3,6,9,12,15]); ax.set_yticks([4.5,6,7.5])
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
        for s in SEGMENT[bid]:
            name='balkknoop' if abs(point(bid,s)[1]-6)<1e-6 else 'snede'
            column_points.append((bid,name,s))
    table(grid[1,1],'Zes halve kolommen | Balkknoop en snijvlak',column_points)
    fig.text(.055,.065,'s = afstand vanaf de oorspronkelijke startknoop; BC = bepalende combinatie. * = interpolatie tussen exportpunten; BC dan onbekend.',fontsize=10,color=INK)
    fig.text(.055,.045,'Bij S27 stopt de uitsnede op het midden van de oorspronkelijke balk. Het rechter steunpunt van S27 valt buiten dit segment.',fontsize=10,color=INK)
    fig.text(.055,.025,f'Resultaten: {xml.name} | Geometrie: {model.name} | Positieve momenten links van de staafrichting start naar eind.',fontsize=9,color=INK)
    fig.subplots_adjust(left=.055,right=.96,top=.875,bottom=.105)
    output.parent.mkdir(parents=True,exist_ok=True)
    fig.savefig(output,dpi=dpi,facecolor='white');plt.close(fig)
    print(f'PNG: {output.resolve()}')


def main():
    parser=argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('xml',nargs='?',type=Path)
    parser.add_argument('--model',type=Path,default=BASE/'raamwerk_geometrie.json')
    parser.add_argument('--output',type=Path)
    parser.add_argument('--dpi',type=int,default=200)
    parser.add_argument('--uitslag',type=float,default=.65,help='Maximale momentuitslag in modelmeters.')
    args=parser.parse_args()
    try:
        candidates=list((BASE/'Uitvoer').glob('**/*_mechanics.xml'))+list(BASE.glob('*_mechanics.xml'))
        xml=args.xml or (max(candidates,key=lambda p:p.stat().st_mtime) if candidates else None)
        if xml is None:raise ValueError('Geen mechanica-XML gevonden; geef het pad als argument.')
        if not 50<=args.dpi<=600:raise ValueError('--dpi moet tussen 50 en 600 liggen.')
        if not math.isfinite(args.uitslag) or args.uitslag<=0:raise ValueError('--uitslag moet positief en eindig zijn.')
        output=args.output or xml.with_name(xml.stem+'_segment_momenten.png')
        draw(xml,args.model,output,args.dpi,args.uitslag)
    except (ValueError,OSError,ET.ParseError,KeyError,ImportError) as error:
        print(f'Fout: {error}',file=sys.stderr);return 1
    return 0


if __name__=='__main__':
    sys.exit(main())
