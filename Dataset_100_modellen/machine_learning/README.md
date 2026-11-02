# Dataset voor het neurale netwerk

`data/segment_dataset_ml.csv` bevat 100 modellen, met eerst 9 numerieke invoerkolommen en daarna de 10 oorspronkelijke uitvoerkolommen. Scheidingsteken: puntkomma. Decimaalteken: punt. Rijvolgorde en alle uitvoerwaarden zijn ongewijzigd.

## Bestandsindeling

| Onderdeel | Functie |
|---|---|
| `data/` | Dataset met waarden in oorspronkelijke eenheden; standaardisatie gebeurt pas tijdens training. |
| `netwerk.py` | Centrale datasetlocatie, kolomschema, CSV-controles en geschaalde voorspellingen. |
| `train.py` | Architectuur instellen, scalers bepalen, vijf folds trainen en definitief trainen op 80 rijen. |
| `predict.py` | Nieuwe CSV verwerken met het opgeslagen netwerk en de bijbehorende scalers. |
| `resultaten/` | Getraind netwerk, trainingsverslag, foutmaten en leercurves. |
| `leercurve_definitief.py` | Definitieve leercurve exporteren of gecontroleerd reconstrueren. |
| `controle_voorbeeld.py` en `controle_voorbeeld/` | Aanvullende vergelijking met een Technosoft-berekening. |
| `visualiseer_netwerk.py`, `visualiseer_proces.py` en `visualisatie/` | Diagrammen, formules en tussenwaarden. |
| `test_netwerk.py` | Controles op invoer, splitsing, schaling en het opgeslagen model. |

De dataset is verplaatst van de hoofdmap van `machine_learning/` naar `data/`. De standaardpaden in de scripts zijn bijgewerkt; de trainings- en voorspelopdrachten blijven gelijk. De datasetinhoud en het opgeslagen netwerk zijn niet gewijzigd.

## Dataset

Bron: `../batches/batch_100_20261014-133609_5f26c9/uitvoer/segment_dataset.csv`.

Invoer:

- Overspanning en verdiepingshoogte in m.
- Balkbreedte, balkhoogte, kolombreedte en kolomhoogte omgerekend van mm naar m.
- Belastingbreedte in m.
- `gebruiksbelasting_kn_m2`: categorie A = 1.75, B = 2.5, C = 5, volgens de opgegeven mapping. De bij C genoemde eenheid kN/m³ is geïnterpreteerd als kN/m².
- `permanent_totaal_kn_m2`: bestaande totale permanente vloerbelasting, bestaande uit vloer-eigengewicht plus overige permanente belasting. Dezelfde vloerbelasting geldt voor de vloeren binnen ieder model.

De gebruiksbelasting en permanente belasting zijn oppervlakbelastingen, nog niet vermenigvuldigd met de belastingbreedte. De permanente vloerbelasting omvat niet apart het eigengewicht van balken en kolommen.

Modelnummer, betonklasse, categorielabel, vloerdikte, afzonderlijk vloer-eigengewicht, overige permanente belasting en permanente lijnbelasting zijn weggelaten.

De zes momenten blijven in kNm en de vier dwarskrachten in kN. Dit is alleen een omzetting van de dataset; de Technosoft-modellen zijn niet opnieuw berekend.

De waarden zijn nog niet gestandaardiseerd. Pas bij training de schaling aan op uitsluitend de trainingsdata en gebruik diezelfde schaling voor validatie, test en voorspellingen.

## Trainen

Voer uit vanuit de hoofdmap van het project:

```powershell
python -m pip install -r Dataset_100_modellen/machine_learning/requirements.txt
python Dataset_100_modellen/machine_learning/train.py
```

Het model is één scikit-learn MLPRegressor met architectuur 9–16–16–10 (602 gewichten en biases), ReLU in de verborgen lagen en lineaire outputs. Adam gebruikt learning rate 0.001, batches van 16 en L2-regularisatie met alpha 0.01. Dit is een eerste vaste architectuur, nog geen geoptimaliseerde keuze.

De vaste seed 42 verdeelt de huidige 100 rijen in 80 ontwikkelmodellen en 20 testmodellen. Binnen de 80 ontwikkelmodellen worden vijf folds gebruikt: telkens 64 trainingsmodellen en 16 validatiemodellen. Input- en outputschaling worden per fold uitsluitend op de 64 trainingsmodellen aangepast. Early stopping kiest de beste validatie-MSE, met maximaal 3000 epochs en geduld van 150 epochs.

De mediaan van de vijf beste epoch-aantallen bepaalt de trainingsduur van het uiteindelijke netwerk. Dat wordt vanaf nul op alle 80 ontwikkelmodellen getraind, met opnieuw passende schaling. Daarna volgt één evaluatie op de 20 testmodellen. Het opgeslagen netwerk is precies dit geëvalueerde model; er is niet opnieuw op de testdata getraind.

CV-scores zijn ontwikkelscores omdat de validatiedata ook het stopmoment bepalen. Ze zijn niet een tweede onafhankelijke test. Er wordt één initialisatie-seed gebruikt; variatie tussen initialisaties is nog niet onderzocht. Een kleine testset geeft onzekere schattingen.

`resultaten/` bevat:

- `netwerk.joblib`: het netwerk, beide scalers, kolomschema en trainingsbereik.
- `training_info.json`: instellingen, pakketversies, dataset-hash en rijtoewijzingen.
- `test_metrics.csv`: MAE, RMSE en R² per output, met een gemiddeldevoorspelling als baseline. MAE en RMSE staan in kNm of kN.
- `test_voorspellingen.csv` en `.png`: werkelijke en voorspelde testwaarden.
- `leercurves.png`: training en validatie per fold.
- `leercurve_definitief.png` en `.csv`: trainings-MSE na iedere epoch van het definitieve netwerk op alle ontwikkelmodellen. De MSE gebruikt gestandaardiseerde outputs, zonder regularisatieterm. Er is geen validatiecurve bij deze definitieve training; de testdata blijven buiten de curve.
- `voorbeeld_invoer.csv`: drie bestaande testgevallen, uitsluitend om het predictiescript te demonstreren.

De verwijzing `bron_csv_regel` telt vanaf 1 inclusief de kopregel en is uitsluitend metadata. Bij gewijzigde datasetinhoud of rijvolgorde geeft opnieuw splitsen niet noodzakelijk dezelfde testmodellen. Bewaar dataset en `training_info.json` samen. Gebruik de bestaande testresultaten niet om vervolgens op diezelfde testset modelinstellingen te optimaliseren.

## Voorspellen

De definitieve leercurve wordt bij training automatisch opgeslagen. Voor een bestaand model kan deze zonder overschrijven van het model worden gereconstrueerd met `python Dataset_100_modellen/machine_learning/leercurve_definitief.py`. Dit script controleert de dataset-hash en vergelijkt alle gereconstrueerde gewichten en biases met het opgeslagen model voordat het de curve exporteert.

Maak een CSV met de negen invoerkolommen en dezelfde eenheden, puntkomma als scheidingsteken en punt als decimaalteken. De kolommen mogen in een andere volgorde staan; het script selecteert ze op naam.

```powershell
python Dataset_100_modellen/machine_learning/predict.py --input Dataset_100_modellen/machine_learning/resultaten/voorbeeld_invoer.csv --output Dataset_100_modellen/machine_learning/resultaten/voorbeeld_voorspellingen.csv
```

De uitvoer bevat de negen inputs en tien voorspellingen in oorspronkelijke eenheden. Alleen vertrouwde, zelf gemaakte joblib-bestanden laden. Voor invoer buiten het trainingsbereik meldt het script een waarschuwing; binnen het bereik is nauwkeurigheid niet automatisch gegarandeerd.

## Controle

Na training:

```powershell
python -m unittest discover -s Dataset_100_modellen/machine_learning -p test_netwerk.py
```

De controles toetsen kolomvolgorde, ongeldige data, dubbele invoer, scheiding van train- en testdata, schaling en het opgeslagen netwerk.

Documentatie van de gebruikte estimator: https://scikit-learn.org/stable/modules/generated/sklearn.neural_network.MLPRegressor.html
