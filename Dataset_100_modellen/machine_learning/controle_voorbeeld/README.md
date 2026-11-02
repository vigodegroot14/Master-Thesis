# Controlevoorbeeld: netwerk tegenover Technosoft

[vergelijking.md](vergelijking.md) toont de voorspelde en berekende momenten en dwarskrachten voor één aanvullend model. Dit voorbeeld is geen vervanging voor de onafhankelijke testset van twintig modellen.

- `invoer_ml.csv` en `voorspelling_ml.csv`: netwerkinvoer en voorspelling.
- `parameters.csv` en `invoer_xml/`: bijbehorende Technosoft-invoer.
- `uitvoer/mechanics_xml/` en `uitvoer/rww/`: berekende referentiegegevens.
- `uitvoer/afbeeldingen/`: momenten- en dwarskrachtendiagrammen.
- `vergelijking.csv`, `.md` en `.png`: verschillen per output.
- `batch.json` en `batch_status.csv`: herkomst en integriteitsgegevens.

Het netwerk is voor dit voorbeeld niet opnieuw getraind. Lokale sessielocks en herstelbackups worden niet bijgehouden.
