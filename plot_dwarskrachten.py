"""Fundamentele dwarskrachtomhullende als PNG: python plot_dwarskrachten.py.

Balken: minimum/maximum aan beide steunpunten.
Kolommen: minimum/maximum over alle exportposities van de getoonde lengte.
Gebruikt plot_momenten.py, plot_segment.py en raamwerk_geometrie.json.
"""
from pathlib import Path
import argparse
import math
import sys
import xml.etree.ElementTree as ET
from plot_momenten import BASE, BLUE, RED, INK, geometry, results, section_moments, extreme
from plot_segment import SEGMENT, EXPECTED, clip_rows


def load_data(xml, model, segment=False):
    nodes,bars,supports=geometry(model)
    series,analysis=results(xml,nodes,bars,quantity='ShearForce')
    if segment:
        for bid,coords in EXPECTED.items():
            if bid not in bars or any(math.dist(nodes[n],p)>1e-6 for n,p in zip(bars[bid],coords)):
                raise ValueError(f'Geometrie van S{bid} wijkt af van het afgesproken segment.')
        limits=dict(SEGMENT)
    else:
        limits={bid:(0.,math.dist(nodes[a],nodes[b])) for bid,(a,b) in bars.items()}
    visible={bid:clip_rows(series[bid],*bounds) for bid,bounds in limits.items()}
    columns=sorted(bid for bid in visible if abs(nodes[bars[bid][0]][0]-nodes[bars[bid][1]][0])<1e-8)
    beams=sorted(set(visible)-set(columns))
    return nodes,bars,supports,visible,limits,columns,beams,analysis


def draw(xml, model, output, dpi=200, amplitude=None, segment=False):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D
    from matplotlib.offsetbox import AnnotationBbox, TextArea, VPacker
    nodes,bars,supports,series,limits,columns,beams,analysis=load_data(xml,model,segment)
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
                shift=(1.05 if name=='links' else -1.05)
                label(bid,s,f'Balk {bid} {name}',r[1],r[2],(x+shift,z-.95))
                values.extend([f'{r[1]:.2f}',r[3],f'{r[2]:.2f}',r[4]])
            beam_table.append((bid,values))
        else:
            low,high=extreme(rows),extreme(rows,True)
            midpoint=(lo_s+hi_s)/2;x,z=point(bid,midpoint)
            # De variatie blijft getekend; we veronderstellen geen constante dwarskracht.
            dx=.7 if segment else .58
            label_z=z-(.55 if z<6 else 0.) if segment else z-.50
            label(bid,midpoint,f'Kolom {bid}',low[1],high[2],(x+dx,label_z))
            column_table.append((bid,[f'S{bid}',f'{low[1]:.2f}',f'{low[0]:.2f}',low[3],
                                         f'{high[2]:.2f}',f'{high[0]:.2f}',high[4]]))
    if segment:
        for bid,s in [(2,1.5),(3,1.5),(10,1.5),(11,1.5),(14,1.5),(15,1.5),(27,3.)]:
            x,z=point(bid,s)
            ax.plot([x,x] if bid==27 else [x-.25,x+.25],
                    [z-.25,z+.25] if bid==27 else [z,z],ls='--',color=INK,lw=1)
        ax.text(15.1,6.35,'snede S27\ngeen steunpunt',fontsize=9,color=INK)
        ax.set_xlim(-.8,16.5);ax.set_ylim(3.7,8.35)
        ax.set_xticks([0,3,6,9,12,15]);ax.set_yticks([4.5,6,7.5])
    else:
        xs,zs=zip(*nodes.values())
        ax.set_xlim(min(xs)-1.1,max(xs)+1.8);ax.set_ylim(min(zs)-.8,max(zs)+1.2)
        ax.set_xticks(sorted(set(xs)));ax.set_yticks(sorted(set(zs)))
    for nid,(x,z) in nodes.items():
        if segment and (z!=6 or x not in (0,6,12)):continue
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


def main(segment=False):
    parser=argparse.ArgumentParser(description='Dwarskrachtomhullende van '+('het segment' if segment else 'het volledige raamwerk'))
    parser.add_argument('xml',nargs='?',type=Path)
    parser.add_argument('--model',type=Path,default=BASE/'raamwerk_geometrie.json')
    parser.add_argument('--output',type=Path)
    parser.add_argument('--dpi',type=int,default=200)
    parser.add_argument('--uitslag',type=float)
    args=parser.parse_args()
    try:
        candidates=list((BASE/'Uitvoer').glob('**/*_mechanics.xml'))+list(BASE.glob('*_mechanics.xml'))
        xml=args.xml or (max(candidates,key=lambda p:p.stat().st_mtime) if candidates else None)
        if xml is None:raise ValueError('Geen mechanica-XML gevonden; geef het pad als argument.')
        if not 50<=args.dpi<=600:raise ValueError('--dpi moet tussen 50 en 600 liggen.')
        if args.uitslag is not None and (not math.isfinite(args.uitslag) or args.uitslag<=0):raise ValueError('--uitslag moet positief en eindig zijn.')
        suffix='_segment_dwarskrachten.png' if segment else '_dwarskrachten_fundamenteel.png'
        draw(xml,args.model,args.output or xml.with_name(xml.stem+suffix),args.dpi,args.uitslag,segment)
    except (ValueError,OSError,ET.ParseError,KeyError,ImportError) as error:
        print(f'Fout: {error}',file=sys.stderr);return 1
    return 0


if __name__=='__main__':
    sys.exit(main())
