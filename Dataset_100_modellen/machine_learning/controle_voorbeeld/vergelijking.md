# Vergelijking voorbeeld: neuraal netwerk en Technosoft

Invoer: overspanning 6 m; verdiepingshoogte 3 m; balk 400 × 600 mm; kolom 400 × 400 mm; belastingbreedte 5 m; categorie A (1,75 kN/m²); permanente vloerbelasting 6,166667 kN/m².

Permanent: vloerdikte 5/30 m, vloer-eigengewicht 4,166667 kN/m² en overig permanent 2 kN/m². Beton C30/37, eerste-orde-analyse, dezelfde basisgeometrie en resultaatselectie als de trainingsdataset. De CSV rondt belastingwaarden op zes decimalen af.

Positief verschil betekent netwerk minus Technosoft > 0. Percentage = absolute fout / absolute Technosoft-waarde × 100%.

| Output | Eenheid | Technosoft | Netwerk | Verschil | Absolute fout (%) |
|---|---|---:|---:|---:|---:|
| S25_links_M_max_kNm | kNm | 130.83 | 134.15 | +3.32 | 2.5 |
| S25_midden_M_min_kNm | kNm | -110.62 | -105.79 | +4.83 | 4.4 |
| S25_rechts_M_max_kNm | kNm | 180.91 | 177.90 | -3.01 | 1.7 |
| S26_links_M_max_kNm | kNm | 178.13 | 176.67 | -1.46 | 0.8 |
| S26_midden_M_min_kNm | kNm | -94.95 | -88.88 | +6.07 | 6.4 |
| S26_rechts_M_max_kNm | kNm | 177.97 | 173.71 | -4.26 | 2.4 |
| S25_links_V_min_kN | kN | -166.27 | -167.30 | -1.03 | 0.6 |
| S25_rechts_V_max_kN | kN | 181.26 | 184.31 | +3.05 | 1.7 |
| S26_links_V_min_kN | kN | -175.26 | -171.74 | +3.52 | 2.0 |
| S26_rechts_V_max_kN | kN | 175.18 | 175.27 | +0.09 | 0.1 |

Dit is één aanvullend controlevoorbeeld, niet een nieuwe schatting van de algemene modelnauwkeurigheid. Het netwerk is voor deze vergelijking niet opnieuw getraind.
