"""Maak een 16:9-parameteroverzicht voor presentaties (PNG en SVG)."""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

OUT = Path(__file__).resolve().parents[3] / "documentatie"
OUT.mkdir(exist_ok=True)
plt.rcParams.update({"font.family": "DejaVu Sans", "svg.fonttype": "none"})
fig = plt.figure(figsize=(16, 9), facecolor="#f4f7fb")
ax = fig.add_axes([0, 0, 1, 1])
ax.set(xlim=(0, 16), ylim=(0, 9))
ax.axis("off")
navy, muted, teal = "#172d49", "#52657c", "#007f86"

def text(x, y, value, size=14, color=navy, weight="normal", **kw):
    ax.text(x, y, value, fontsize=size, color=color, weight=weight,
            va="center", **kw)

def card(x, y, w, h):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.12",
                              facecolor="white", edgecolor="#dfe7ef", linewidth=1))

text(.65, 8.35, "Parameters van de dataset", 29, weight="bold")
text(.65, 7.87, "100 unieke modellen  |  Ingestelde bereiken en stapgroottes van de generator", 15, muted)
card(.65, 1.52, 9.05, 5.85)
text(.93, 6.98, "GEVARIEERDE INVOER", 13, teal, "bold")
for x, value in [( .93, "Parameter"), (5.25, "Bereik / waarden"), (7.65, "Stap")]:
    text(x, 6.48, value, 13, muted, "bold")
rows = [
    ("Overspanning", "3–10 m", "1 m"),
    ("Verdiepingshoogte", "2,6–3,6 m", "0,2 m"),
    ("Balkbreedte", "200–1.000 mm", "50 mm"),
    ("Balkhoogte", "200–1.000 mm", "50 mm"),
    ("Kolombreedte", "200–1.000 mm", "50 mm"),
    ("Kolomhoogte", "200–1.000 mm", "50 mm"),
    ("Belastingbreedte B", "3–10 m", "1 m"),
    ("Overige permanente belasting", "0,50–3,00 kN/m²", "0,25 kN/m²"),
    ("Gebruikscategorie", "A, B of C", "Categorisch"),
]
for i, row in enumerate(rows):
    y = 5.98 - i * .48
    ax.plot([.93, 9.4], [y-.235, y-.235], color="#eaf0f5", linewidth=.8)
    for x, value in zip([.93, 5.25, 7.65], row):
        text(x, y, value, 13)

card(10, 5.36, 5.35, 2.01)
text(10.28, 6.98, "VASTE UITGANGSPUNTEN", 13, teal, "bold")
text(10.28, 6.47, "Betonklasse: C30/37", 14)
text(10.28, 6.04, "Soortelijk gewicht: 25 kN/m³", 14)
text(10.28, 5.61, "Analyse: eerste orde", 14)

card(10, 1.52, 5.35, 3.56)
text(10.28, 4.69, "AFGELEIDE INVOER", 13, teal, "bold")
derived = [
    ("Vloerdikte t = B / 30", "0,100–0,333 m  |  stap ≈ 0,033 m"),
    ("Eigengewicht vloer g_v = 25 × t", "2,500–8,333 kN/m²  |  stap ≈ 0,833"),
    ("Totaal permanent g = g_v + g_overig", "3,000–11,333 kN/m²"),
    ("Permanente lijnbelasting q = g × B", "9,000–113,333 kN/m"),
]
for i, (label, value) in enumerate(derived):
    y = 4.16 - i * .68
    text(10.28, y, label, 12.5, weight="bold")
    text(10.28, y-.27, value, 11.5, muted)

text(.65, 1.06, "Steekproef: 100 willekeurige, unieke combinaties; niet alle mogelijke combinaties zijn doorgerekend.", 13, muted)
text(.65, .69, "Grenzen zijn inclusief. Afgeleide bereiken zijn theoretisch; g en q hebben geen uniforme stapgrootte.", 12, muted)
text(.65, .31, "Bron: genereer_dataset.py  •  batch met seed 20261014  •  model_id is alleen een identificatie", 10, muted)
for ext in ("png", "svg"):
    path = OUT / f"parameteroverzicht_100_modellen.{ext}"
    fig.savefig(path, dpi=220, facecolor=fig.get_facecolor())
    print(path)
plt.close(fig)
