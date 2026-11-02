# Dataset met 100 modellen

## Onderdelen

- [Machine learning](machine_learning/README.md): numerieke dataset, standaardisatie, training en voorspellingen.
- [Modelresultaten](machine_learning/resultaten/): getraind netwerk, foutmaten, testvoorspellingen en leercurves.
- [Uitleg en visualisaties](machine_learning/visualisatie/README.md): netwerkstructuur en trainingsproces.
- [Parameteroverzicht](documentatie/README.md): bereiken en stapgroottes van de generator.
- [Afstudeerplanning](../documentatie/planning/README.md).

De rest van dit document beschrijft de Technosoft-workflow die de trainingsvoorbeelden levert.

Zelfstandige kopie van de werkende workflow. Deze map bevat de bron-XML, alle scripts en de batches. De oorspronkelijke batch van tien en het losse voorbeeld blijven apart bestaan.

## Starten

Voer vanuit de hoofdmap van het afstudeerproject uit, met Raamwerken gesloten:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\Dataset_100_modellen\scripts\powershell\run_dataset.ps1
```

Het script gebruikt de nieuwste voorbereide batch. Als er nog geen batch bestaat, maakt het er een met 100 unieke parametercombinaties. Het voert daarna achtereenvolgens de berekeningen, CSV-export, datasetoverzichten en controleafbeeldingen uit.

**Dezelfde opdracht hervat dezelfde batch.** Gecontroleerd geslaagde berekeningen en actuele afbeeldingen worden overgeslagen. Met `-Nieuw` begin je expliciet een nieuwe batch.

Benodigd: Windows PowerShell 5.1, Python 3.11 of nieuwer, Matplotlib en de geïnstalleerde Technosoft Raamwerken V6. Python en Matplotlib zijn al beschikbaar op de huidige computer. Op een andere computer installeer je de Python-afhankelijkheden met:

```powershell
python -m pip install -r .\Dataset_100_modellen\requirements.txt
```

## Wat wordt automatisch gemaakt?

1. **Invoer:** standaard 100 verschillende parametercombinaties, 100 XML's en `parameters.csv`. De seed en hashes worden vastgelegd.
2. **Berekening:** de modellen worden één voor één geïmporteerd, berekend en geëxporteerd. De analyse en modelgeometrie worden gecontroleerd.
3. **Dataset:** één rij per gecontroleerd geslaagd model, met 15 invoerkolommen (inclusief modelnummer), zes momenten en vier dwarskrachten. Compleet betekent 100 gegevensrijen plus een kopregel.
4. **Overzichten:** het goedgekeurde overzicht met invoerschema's en subscripts, opgesplitst in tien PNG-pagina's met elk tien modellen.
5. **Controleafbeeldingen:** standaard vier PNG's voor elk van de eerste tien geslaagde modellen: momenten en dwarskrachten van het volledige raamwerk en van het segment. De CSV en overzichtspagina's bevatten alle geslaagde modellen.

De twee balken in de dataset blijven S25 en S26. Hun momentkolommen en dwarskrachtkolommen zijn inhoudelijk gelijk aan die in de batch van tien. De CSV behoudt beschrijvende kolomnamen; de overzichten tonen de korte symbolen zoals M_L1 en V_R2 met subscripts.

## Mappen

```text
Dataset_100_modellen/
├── bronbestanden/
│   └── basis_raamwerk.xml
├── scripts/
│   ├── powershell/
│   │   ├── run_dataset.ps1                 # start de volledige workflow
│   │   ├── runtechnosoft_batch.ps1         # berekenen en hervatten
│   │   └── technosoft_hulpfuncties.ps1     # exportselectie en dialoogafhandeling
│   └── python/
│       ├── batchbeheer.py                 # batchgegevens en integriteitscontrole
│       ├── generatie/genereer_dataset.py
│       ├── afbeeldingen/maak_batch_afbeeldingen.py
│       └── csv/
│           ├── exporteer_segment_dataset.py
│           └── plot_segment_dataset.py
├── tests/
├── requirements.txt
└── batches/
    └── batch_100_<datum-tijd>_<code>/
        ├── invoer_xml/                     # model_0001.xml t/m model_0100.xml
        ├── uitvoer/
        │   ├── mechanics_xml/
        │   ├── rww/
        │   ├── backups/                    # instellingen en uitvoer per poging
        │   ├── afbeeldingen/model_0001/    # vier afbeeldingen per gekozen model
        │   ├── overzichten/                # pagina 001 t/m 010
        │   ├── segment_dataset.csv
        │   └── dataset_status.json
        ├── logs/
        ├── parameters.csv
        ├── batch.json
        ├── batch_status.csv
        ├── workflow_status.json
        └── herkomst.txt
```

Alle gegenereerde batchbestanden blijven lokaal via de `.gitignore` in deze map. Scripts, bronbestand, documentatie en tests kunnen op GitHub worden opgeslagen.

## Opties voor het startscript

Voeg de gewenste opties toe aan de startopdracht hierboven.

| Optie | Gedrag |
|---|---|
| `-Nieuw` | Maak een nieuwe batch; behoud eerdere batches. |
| `-Nieuw -Aantal 100 -Seed 12345` | Maak 100 modellen met een reproduceerbare selectie. Zonder seed wordt een nieuwe willekeurige seed gekozen. |
| `-BatchMap "<volledig pad naar batchmap>"` | Hervat een specifieke bestaande batch. |
| `-AlleenVoorbereiden` | Maak of controleer de invoer, zonder Technosoft te starten. |
| `-GeenAfbeeldingen` | Sla de vier afbeeldingen per model over; CSV en overzichtspagina's blijven aan. |
| `-AantalAfbeeldingen 0` | Maak vier afbeeldingen voor alle geslaagde modellen: bij 100 modellen dus 400 PNG's. |
| `-AantalAfbeeldingen 20` | Maak vier afbeeldingen voor de eerste twintig geslaagde modellen. |
| `-GeenOverzicht` | Sla de PNG-pagina's van de dataset over. |
| `-TimeoutSeconden 1200` | Geef elk model maximaal 20 minuten; standaard is dit 600 seconden. |
| `-TechnosoftExe "<pad naar twrmw.exe>"` | Gebruik een andere Technosoft-installatielocatie. |
| `-PythonExe "<pad naar python.exe>"` | Gebruik een andere Python-installatie. |

Afbeeldingen later toevoegen kan door dezelfde batch opnieuw te starten met andere afbeeldingsopties. De geldige berekeningen worden daarbij overgeslagen.

## Hervatten en fouten

- `batch_status.csv` wordt voor en na iedere modelpoging opgeslagen. Statussen zijn `wacht`, `bezig`, `geslaagd` en `mislukt`; het aantal pogingen en de foutmelding blijven zichtbaar.
- Een model wordt alleen overgeslagen als status, invoerhash, uitvoerhashes en eerste-orde lineair-elastische mechanica kloppen. Een ontbrekend of beschadigd resultaat wordt opnieuw berekend.
- Een normale rekenfout blokkeert de volgende modellen niet. Bij een timeout stopt uitsluitend de door het script gestarte Technosoft-sessie.
- Na de berekeningen bevat de CSV de geslaagde modellen. `dataset_status.json` vermeldt het verwachte en werkelijke aantal rijen. Bij minder dan 100 wordt de batch expliciet als onvolledig gemeld; er worden geen ontbrekende resultaten ingevuld.
- Na een onderbreking of fout start je dezelfde opdracht opnieuw. Een model dat nog `bezig` was, wordt opnieuw geprobeerd. Een wijziging aan de vastgelegde invoer wordt geweigerd; gebruik daarvoor een nieuwe batch.
- Exportinstellingen van Technosoft worden vóór de berekening opgeslagen en bij normaal afsluiten, fouten en timeouts hersteld. Bij geforceerd beëindigen van PowerShell of stroomuitval staat de reservekopie in `uitvoer/backups/`.
- Een exclusieve bestandsvergrendeling voorkomt twee gelijktijdige workflows of berekeningen op dezelfde batch. Laat geen andere batch gelijktijdig dezelfde Technosoft-installatie gebruiken.
- Alleen de bekende herinitialisatiedialoog wordt automatisch bevestigd. Een onverwachte dialoog kan tot een timeout leiden; de fout en uitvoer per poging zijn beschikbaar voor onderzoek.

Afsluitcode `0` betekent klaar, `2` betekent onvolledige dataset en `1` betekent een workflowfout.

## Invoerbereiken

| Grootheid | Bereik / keuzes | Stap |
|---|---|---|
| Overspanning | 3–10 m | 1 m |
| Verdiepingshoogte | 2,6–3,6 m | 0,2 m |
| Balkbreedte en balkhoogte | ieder 200–1000 mm | 50 mm |
| Kolombreedte en kolomhoogte | ieder 200–1000 mm | 50 mm |
| Belastingbreedte | 3–10 m | 1 m |
| Overige permanente vlaklast | 0,5–3,0 kN/m² | 0,25 kN/m² |
| Gebruikscategorie | A, B of C (zonder de aparte vluchtroutecategorie) | categorisch |
| Betonklasse | C30/37 | vast |

Steeds vijf beuken en vier verdiepingen; alle balken hebben dezelfde doorsnede en alle kolommen hebben dezelfde doorsnede. De vloerdikte is belastingbreedte/30, het vloergewicht is 25 × vloerdikte en de permanente lijnlast is (vloergewicht + overige permanente vlaklast) × belastingbreedte. Het dak gebruikt dezelfde permanente vlaklast. Eigengewicht van balken en kolommen en de belastinggenerator blijven volgens het werkende Technosoft-model ingesteld.

## Controles

```powershell
python -m unittest discover -s .\Dataset_100_modellen\tests -v
```

De tests gebruiken tijdelijke, fictieve mechanica en een testprogramma in plaats van Technosoft. Ze controleren unieke invoer, 100 CSV-rijen, de gekozen resultaatposities, paginering, overslaan van actuele afbeeldingen, fouten, timeouts, hervatten en herstellen van instellingen. Dit is een controle van de automatisering; de echte batchberekening vindt plaats wanneer je het startscript uitvoert.
