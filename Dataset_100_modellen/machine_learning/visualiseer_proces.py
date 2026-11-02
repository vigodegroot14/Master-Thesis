"""Maak een procesoverzicht van de huidige training en het gebruik van het NN."""
import json
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
from netwerk import BASE


def main():
    info = json.loads((BASE / 'resultaten/training_info.json').read_text())
    epochs = [f['best_epoch'] for f in info['folds']]
    final = info['final_epochs']
    out = BASE / 'visualisatie'
    out.mkdir(exist_ok=True)
    fig, ax = plt.subplots(figsize=(16, 22), facecolor='#f7f9fc')
    fig.subplots_adjust(0, 0, 1, 1)
    ax.set(xlim=(0, 160), ylim=(0, 220))
    ax.axis('off')
    ink, muted = '#18324b', '#506579'
    blue, green, orange = '#e2eef9', '#dff1e9', '#fff0d9'

    def text(x, y, s, size=12, weight='normal', ha='left', color=ink):
        ax.text(x, y, s, fontsize=size, color=color, ha=ha, va='center', weight=weight, linespacing=1.5)

    def box(x, y, w, h, title, body='', fill='white', ts=13, bs=11):
        ax.add_patch(FancyBboxPatch((x,y), w,h, boxstyle='round,pad=0.5,rounding_size=1.2',
                                  facecolor=fill, edgecolor='#ccd7e2', linewidth=.9))
        if body:
            text(x+w/2, y+h-3.7, title, ts, 'bold', 'center')
            text(x+w/2, y+(h-5)/2, body, bs, ha='center')
        else:
            text(x+w/2,y+h/2,title,ts,'bold','center')

    def arrow(x1,y1,x2,y2,color=muted):
        ax.add_patch(FancyArrowPatch((x1,y1),(x2,y2),arrowstyle='-|>',mutation_scale=15,color=color,lw=1.5))

    text(8,212,'Van Technosoft-data naar een getraind neuraal netwerk',23,'bold')
    text(8,207,'Jouw huidige werkwijze • netwerk 9 → 16 → 16 → 10 • batchgrootte 16',12,color=muted)
    text(8,199,'1   DATA VERDELEN',15,'bold')
    box(45,183,70,12,'100 berekende Technosoft-modellen','Per rij: 9 inputs + 10 gewenste outputs',blue)
    arrow(60,183,43,178)
    arrow(104,183,126,178)
    box(9,165,88,13,'80 ontwikkelrijen','Voor kruisvalidatie en definitieve training',blue)
    box(106,165,45,13,'20 testrijen apart','Pas beoordelen na de training',orange,bs=10)

    text(8,157,'2   VIJF FOLDS: VIJF AFZONDERLIJKE TRAININGEN',15,'bold')
    text(8,152,'Verdeel de 80 ontwikkelrijen in groepen A–E van elk 16. Begin elke fold met een nieuw netwerk.',11,color=muted)
    cols = ['A','B','C','D','E']
    for k in range(5):
        y=143-k*6
        text(10,y,f'Fold {k+1}',11,'bold')
        for j, label in enumerate(cols):
            box(29+j*17,y-2.2,15,4.4,label,fill=orange if j==k else green,ts=10)
        text(118,y,f'Beste epoch: {epochs[k]}',11)
    text(10,113,'Groen = trainen (64 rijen)     Oranje = valideren (16 rijen)',11,color=muted)

    text(8,105,'ZO VERLOOPT ÉÉN FOLD',14,'bold')
    box(9,89,40,12,'Startgewichten','Zelfde seed; nieuwe training',blue,bs=10)
    arrow(50,95,58,95)
    box(59,89,92,12,'Schalen op de 64 trainingsrijen','Pas dezelfde input- en outputschaling toe op de 16 validatierijen.',blue,bs=10)
    arrow(105,89,105,85)
    box(9,64,142,20,'Eén epoch: alle 64 trainingsrijen verwerken',
        'Batch 1 (16)  →  update 1   |   Batch 2 (16)  →  update 2\n'
        'Batch 3 (16)  →  update 3   |   Batch 4 (16)  →  update 4\n'
        'Iedere volgende batch gebruikt de bijgewerkte gewichten.',green,bs=11)
    arrow(80,64,80,60)
    box(9,44,142,15,'Daarna: voorspellen op de 16 validatierijen',
        'Meet validatie-MSE. Geen gewichtsupdates. Bewaar de beste netwerkversie.\n'
        'Herhaal epochs; stop na 150 epochs zonder voldoende verbetering of bij epoch 3000.',orange,bs=10)
    # A clearly separated return path marks repetition within the same fold.
    ax.plot([151.8,155,155,151.8],[49,49,75,75],color=muted,lw=1.5)
    arrow(155,75,151.5,75)
    text(153,87,'↻',16)

    box(9,8,142,29,'Wat gebeurt er binnen één trainingsbatch?',
        '16 rijen → voorspellingen met dezelfde huidige gewichten → gezamenlijke verliesfunctie\n'
        '→ backpropagation berekent gradiënten → Adam past gewichten en biases één keer aan\n\n'
        'Neuron: z = som(w × invoer) + b     |     Verborgen lagen: a = max(0, z)\n'
        'Gradiënt = lokale gevoeligheid van het verlies voor een gewicht.',fill='white',bs=11)
    text(8,3,'Pagina 1/2 • De validatieset kiest het beste epoch; alleen trainingsrijen leveren gewichtsupdates.',10,color=muted)
    fig.savefig(out/'proces_1_training.png',dpi=160)
    fig.savefig(out/'proces_1_training.svg')
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(16, 17),facecolor='#f7f9fc')
    fig.subplots_adjust(0,0,1,1)
    ax.set(xlim=(0,160),ylim=(0,170))
    ax.axis('off')
    text(8,162,'Van vijf folds naar één bruikbaar netwerk',23,'bold')
    text(8,156,'Vervolg: trainingsduur kiezen, definitief trainen, testen en voorspellen',12,color=muted)
    text(8,147,'3   TRAININGSDUUR KIEZEN',15,'bold')
    box(9,124,142,18,'Vijf beste epochs → mediaan',
        '  •  '.join(str(e) for e in epochs)+f'   →   {final} epochs\n'
        'Een praktische schatting van de trainingsduur; geen bewezen optimum.',blue,bs=12)
    arrow(80,124,80,118)
    text(8,114,'4   DEFINITIEF NETWERK VANAF NUL TRAINEN',15,'bold')
    box(9,88,142,21,'Alle 80 ontwikkelrijen worden nu trainingsdata',
        'Bepaal nieuwe scalers op deze 80 rijen. Initialiseer een nieuw netwerk.\n'
        f'Per epoch: 5 batches van 16 → 5 updates. Herhaal {final} epochs → {final*5} updates.\n'
        'Neem de gewichten van de laatste epoch. De fold-gewichten worden niet overgenomen.',green,bs=11)
    text(10,82,'Er is hier geen aparte validatiegroep: de trainingsduur is vooraf vastgelegd.',11,color=muted)
    arrow(80,78,80,73)
    text(8,69,'5   EENMALIG BEOORDELEN OP DE 20 TESTRIJEN',15,'bold')
    box(9,47,142,17,'Voorspellingen vergelijken met Technosoft',
        'Gebruik het definitieve netwerk en zijn opgeslagen scalers.\n'
        'Bereken foutmaten en maak testgrafieken. Geen gewichten aanpassen of epoch kiezen.',orange,bs=11)
    arrow(80,47,80,41)
    text(8,37,'6   NIEUWE INVOER GEBRUIKEN',15,'bold')
    box(9,12,142,20,'netwerk.joblib: geleerde gewichten + biases + beide scalers',
        'Nieuwe CSV → inputs schalen → netwerk berekent outputs → outputs terugschalen\n'
        'Laatste laag geeft z op geschaalde schaal: voorspelling ŷ = μy + σy × z\n'
        'μy en σy komen uit de 80 trainingsrijen. Bij voorspellen blijven alle parameters vast.',blue,bs=11)
    text(8,5,'Pagina 2/2 • Trainen verandert gewichten. Valideren kiest. Testen beoordeelt. Voorspellen gebruikt.',10,color=muted)
    fig.savefig(out/'proces_2_definitief.png',dpi=160)
    fig.savefig(out/'proces_2_definitief.svg')
    plt.close(fig)
    print(out)


if __name__ == '__main__':
    main()
