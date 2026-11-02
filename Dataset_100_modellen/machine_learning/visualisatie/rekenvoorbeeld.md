# Rekenvoorbeeld: neuron 1 van verborgen laag 1

z = som van (geschaalde input × gewicht) + bias.

| Input | Origineel | Gemiddelde | Schaal | Geschaald | Gewicht | Bijdrage |
|---|---:|---:|---:|---:|---:|---:|
| overspanning_m | 6.000000 | 7.025000 | 2.339738 | -0.438083 | -0.037284 | 0.016334 |
| verdiepingshoogte_m | 3.000000 | 3.115000 | 0.322141 | -0.356986 | -0.192558 | 0.068741 |
| balkbreedte_m | 0.400000 | 0.558750 | 0.240023 | -0.661396 | -0.286679 | 0.189608 |
| balkhoogte_m | 0.600000 | 0.585000 | 0.238668 | 0.062849 | 0.035204 | 0.002213 |
| kolombreedte_m | 0.400000 | 0.571250 | 0.250347 | -0.684052 | -0.277663 | 0.189936 |
| kolomhoogte_m | 0.400000 | 0.623750 | 0.246979 | -0.905949 | 0.315475 | -0.285805 |
| belastingbreedte_m | 5.000000 | 6.612500 | 2.299422 | -0.701263 | 0.019347 | -0.013567 |
| gebruiksbelasting_kn_m2 | 1.750000 | 2.856250 | 1.318602 | -0.838957 | 0.268811 | -0.225521 |
| permanent_totaal_kn_m2 | 6.166667 | 7.110417 | 2.086987 | -0.452207 | -0.231077 | 0.104494 |

Som bijdragen = 0.046431957
Bias = -0.266927843
z = -0.220495886
a = max(0, z) = 0.000000000

De handmatig doorgerekende volledige voorwaartse berekening is numeriek gecontroleerd tegen het opgeslagen model (rtol=1e-12, atol=1e-10).

De CSV-bestanden bevatten alle 560 gewichten en alle 42 z-waarden, activaties en biases. De inputrijen bevatten de negen gestandaardiseerde inputs.
