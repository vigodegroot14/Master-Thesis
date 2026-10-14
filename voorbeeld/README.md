# Los voorbeeldmodel

Deze map bevat het oorspronkelijke werkproces voor één raamwerk, apart van de batchdataset.

- `invoer/voorbeeld_raamwerk.xml`: eigen kopie van het basismodel voor de losse berekening.
- `invoer/raamwerk_geometrie.json`: geometrie voor de voorbeeldafbeeldingen.
- `runtechnosoft_voorbeeld.ps1`: berekent alleen de voorbeeld-XML en schrijft een nieuwe map onder `resultaten/`.
- `maak_afbeeldingen.py`: maakt vier PNG's bij de nieuwste voorbeeldberekening.
- `resultaten/`: historische en toekomstige voorbeeldresultaten. Deze map staat in `.gitignore`.

Start vanuit de projectmap, met Raamwerken gesloten:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\voorbeeld\runtechnosoft_voorbeeld.ps1
python .\voorbeeld\maak_afbeeldingen.py
```

De tekenfuncties staan in `scripts/python/afbeeldingen/maak_batch_afbeeldingen.py`, zodat het voorbeeld en de batch dezelfde plots maken. De batchgenerator gebruikt `bronbestanden/basis_raamwerk.xml`; wijzigingen aan de voorbeeld-XML veranderen de batchinvoer dus niet.
