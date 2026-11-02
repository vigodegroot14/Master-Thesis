# Master Thesis: segmentmodellen voor betonnen raamwerken

Dit project onderzoekt neurale netwerken die momenten en dwarskrachten van raamwerksegmenten voorspellen op basis van automatisch gegenereerde Technosoft-berekeningen. De huidige basis bestaat uit een dataset van 100 modellen en één getraind netwerk met architectuur 9–16–16–10. Het koppelen van dak-, midden- en funderingssegmenten aan complete raamwerken is een volgende onderzoeksstap.

## Wegwijzer

| Onderdeel | Locatie |
|---|---|
| Actieve workflow: 100 modellen genereren en berekenen | [Dataset_100_modellen](Dataset_100_modellen/README.md) |
| ML-data, standaardisatie, training en voorspellen | [machine_learning](Dataset_100_modellen/machine_learning/README.md) |
| Foutmaten en testvoorspellingen | [resultaten](Dataset_100_modellen/machine_learning/resultaten/) |
| Netwerkdiagram en uitleg van het trainingsproces | [visualisaties](Dataset_100_modellen/machine_learning/visualisatie/README.md) |
| Parameters en bereiken van de dataset | [datasetdocumentatie](Dataset_100_modellen/documentatie/README.md) |
| Herziene afstudeerplanning | [planning](documentatie/planning/README.md) |
| Oorspronkelijk voorbeeld met één model | [voorbeeld](voorbeeld/README.md) |

Het huidige netwerk is een onderzoeksbaseline. De testfouten zijn nog aanzienlijk; één goed controlevoorbeeld bewijst geen algemene nauwkeurigheid. Architectuurvergelijking, gevoeligheidsanalyse en koppeling van segmenten zijn nog geen afgeronde resultaten.

Scripts, de compacte ML-dataset, het opgeslagen netwerk, meetresultaten, uitlegfiguren en de definitieve planning worden bijgehouden. Tijdelijke uitvoer, lokale dependencies, caches en Technosoft-backups blijven lokaal. De eerder bijgehouden 100-modeldataset blijft beschikbaar onder `Dataset_100_modellen/batches/`.

## Oorspronkelijke workflow met tien modellen

Dit project maakt tien varianten van een raamwerk, berekent ze met Technosoft Raamwerken en exporteert de momenten en dwarskrachten naar afbeeldingen en een dataset. Voer de opdrachten hieronder uit vanuit de projectmap.

Voor de zelfstandige workflow met 100 modellen en automatisch hervatten: zie [Dataset_100_modellen](Dataset_100_modellen/README.md). De stappen hieronder blijven het bestaande werkproces voor tien modellen beschrijven.

## Mappen

- `bronbestanden/basis_raamwerk.xml`: basismodel voor de batchgenerator.
- `scripts/powershell/`: Technosoft-batchscript.
- `scripts/python/generatie/`: generator van de tien invoer-XML's.
- `scripts/python/csv/`: export en afbeelding van de dataset-CSV.
- `scripts/python/afbeeldingen/`: één batchscript dat vier afbeeldingen per model maakt.
- `Uitvoer/invoermodellen/`: per generatie tien model-XML's en `parameters.csv`.
- `Uitvoer/berekeningen/`: per berekening de submappen `rww/`, `mechanica_xml/` en `backups/`, plus status, dataset-CSV en afbeeldingen.
- `voorbeeld/`: het oude werkproces voor één model, met een eigen [uitleg](voorbeeld/README.md).

`Uitvoer/` en `voorbeeld/resultaten/` staan in `.gitignore`.

## Batchworkflow

1. **Maak tien invoermodellen.** Iedere run krijgt een eigen map onder `Uitvoer/invoermodellen/`.

   ```powershell
   python .\scripts\python\generatie\genereer_dataset.py
   ```

2. **Bereken de tien modellen.** Sluit Raamwerken voordat je dit script start. Het gebruikt standaard de nieuwste map met invoermodellen en verwerkt `model_0001.xml` tot en met `model_0010.xml` achter elkaar. De resultaten en `batch_status.csv` komen in een nieuwe map onder `Uitvoer/berekeningen/`.

   ```powershell
   powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\powershell\runtechnosoft_batch.ps1
   ```

3. **Maak de dataset en afbeeldingen.** Deze scripts gebruiken standaard de nieuwste berekende batch. De CSV bevat één rij per model: invoerparameters, zes momenten van S25 en S26 (rode steunpuntmaxima en blauwe veldminima) en vier dwarskrachten bij de steunpunten (links blauw minimum, rechts rood maximum).

   ```powershell
   python .\scripts\python\csv\exporteer_segment_dataset.py
   python .\scripts\python\afbeeldingen\maak_batch_afbeeldingen.py
   python .\scripts\python\csv\plot_segment_dataset.py
   ```

   De uitvoer bevat `segment_dataset.csv`, `segment_dataset_overzicht.png` en per model vier PNG's onder `afbeeldingen/model_XXXX/`: momenten en dwarskrachten van zowel het hele raamwerk als het segment.

   Het datasetoverzicht bevat generieke schema's voor geometrie, doorsneden en belastingen, plus de posities van de geselecteerde momenten en dwarskrachten. Symbolen zoals M_L1, M_V1 en V_R2 staan met subscripts in de schema's en tabelkoppen. De CSV behoudt de beschrijvende kolomnamen.

Als je niet de nieuwste generatie of berekening wilt gebruiken, geef dan `-InputDirectory` aan het PowerShell-script. `exporteer_segment_dataset.py` en `maak_batch_afbeeldingen.py` accepteren `--results` en eventueel `--models`; bij `plot_segment_dataset.py` kun je het CSV-pad als argument opgeven. Gebruik `--help` bij een Python-script voor de beschikbare opties.
