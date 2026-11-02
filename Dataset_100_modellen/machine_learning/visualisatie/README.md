# Uitleg van het neurale netwerk

| Bestand | Inhoud |
|---|---|
| [netwerk_9_16_16_10.png](netwerk_9_16_16_10.png) | Alle neuronen en verbindingen, formules en tussenwaarden voor het 6 m-voorbeeld. |
| [proces_1_training.png](proces_1_training.png) | Datasplitsing, folds, batches, epochs en backpropagation. |
| [proces_2_definitief.png](proces_2_definitief.png) | Trainingsduur kiezen, definitief trainen, testen en voorspellen. |
| [rekenvoorbeeld.md](rekenvoorbeeld.md) | Volledige berekening van één neuron. |
| [alle_tussenwaarden.csv](alle_tussenwaarden.csv) | Geschaalde inputs, z-waarden, activaties, biases en outputs van het voorbeeld. |
| [alle_gewichten.csv](alle_gewichten.csv) | De 560 gewichten per verbinding. |

De drie afbeeldingen zijn ook beschikbaar als SVG. Z-waarden en activaties veranderen met de invoer; gewichten en biases blijven bij voorspellen gelijk.

Opnieuw maken vanuit de projectmap:

```powershell
py -3.11 Dataset_100_modellen/machine_learning/visualiseer_netwerk.py
py -3.11 Dataset_100_modellen/machine_learning/visualiseer_proces.py
```

De scripts gebruiken het opgeslagen netwerk en trainingsverslag in `../resultaten/`.
