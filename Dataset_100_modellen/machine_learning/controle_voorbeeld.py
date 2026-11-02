"""Bereid het besproken voorbeeld voor of vergelijk de berekende resultaten."""
import argparse
import csv
from datetime import datetime, timezone
from decimal import Decimal
import json
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

import joblib
import numpy as np

from netwerk import BASE, INPUTS, OUTPUTS, schrijf_csv, voorspel

SCRIPTS = BASE.parent / "scripts/python"
sys.path[:0] = [str(SCRIPTS), str(SCRIPTS / "generatie"), str(SCRIPTS / "csv")]
from batchbeheer import STATUS_FIELDS, sha256, atomic_json, plan
from genereer_dataset import TEMPLATE, controleer_basismodel, pas_model_aan
from exporteer_segment_dataset import extract_results

BATCH = BASE / "controle_voorbeeld"
X = np.array([[6, 3, .4, .6, .4, .4, 5, 1.75, 6.166667]])


def prepare():
    BATCH.mkdir(exist_ok=False)
    for folder in ("invoer_xml", "logs", "uitvoer/rww", "uitvoer/mechanics_xml",
                   "uitvoer/backups", "uitvoer/afbeeldingen", "uitvoer/overzichten"):
        (BATCH / folder).mkdir(parents=True, exist_ok=True)
    root = ET.fromstring(TEMPLATE.read_bytes())
    controleer_basismodel(root)
    row = {"model_id": "model_0001", **pas_model_aan(
        root, (6, Decimal("3"), 400, 600, 400, 400, 5, Decimal("2"), "A"))}
    assert row["permanent_totaal_kn_m2"] == "6.166667"
    model = BATCH / "invoer_xml/model_0001.xml"
    ET.ElementTree(root).write(model, encoding="utf-8", xml_declaration=True)
    schrijf_csv(BATCH / "parameters.csv", list(row), [row.values()])
    digest = sha256(model)
    with (BATCH / "batch_status.csv").open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=STATUS_FIELDS)
        writer.writeheader()
        writer.writerow(dict.fromkeys(STATUS_FIELDS, "") | {
            "Model": "model_0001", "Status": "wacht", "Attempts": "0", "InputSHA256": digest})
    atomic_json(BATCH / "batch.json", {
        "schema_version": 1, "created_at": datetime.now(timezone.utc).isoformat(),
        "count": 1, "seed": None, "model_ids": ["model_0001"],
        "template_sha256": sha256(TEMPLATE),
        "parameters_sha256": sha256(BATCH / "parameters.csv"),
        "input_sha256": {"model_0001": digest}, "selection": "Handmatig gekozen voorbeeld",
    })
    schrijf_csv(BATCH / "invoer_ml.csv", INPUTS, X)
    prediction = voorspel(joblib.load(BASE / "resultaten/netwerk.joblib"), X)
    schrijf_csv(BATCH / "voorspelling_ml.csv", INPUTS + OUTPUTS, np.column_stack([X, prediction]))
    print(json.dumps(plan(BATCH)))


def compare():
    if not plan(BATCH)["Complete"]:
        raise ValueError("Technosoft-resultaat ontbreekt of is niet gevalideerd.")
    actual = extract_results(BATCH / "uitvoer/mechanics_xml/model_0001_mechanics.xml",
                             BATCH / "invoer_xml/model_0001.xml", 6, 3)
    with (BATCH / "voorspelling_ml.csv").open(encoding="utf-8") as stream:
        prediction = next(csv.DictReader(stream, delimiter=";"))
    rows = []
    for key in OUTPUTS:
        a, p = float(actual[key]), float(prediction[key])
        error = p-a
        rows.append([key, "kNm" if "_M_" in key else "kN", a, p, error, abs(error),
                     100*abs(error)/abs(a) if a else None])
    headers = ["Output", "Eenheid", "Technosoft", "Netwerk", "Verschil_NN_min_TS", "Absolute_fout", "Absolute_fout_pct"]
    schrijf_csv(BATCH / "vergelijking.csv", headers, rows)
    md = "# Vergelijking voorbeeld: neuraal netwerk en Technosoft\n\n"
    md += "Invoer: overspanning 6 m; verdiepingshoogte 3 m; balk 400 × 600 mm; kolom 400 × 400 mm; belastingbreedte 5 m; categorie A (1,75 kN/m²); permanente vloerbelasting 6,166667 kN/m².\n\n"
    md += "Permanent: vloerdikte 5/30 m, vloer-eigengewicht 4,166667 kN/m² en overig permanent 2 kN/m². Beton C30/37, eerste-orde-analyse, dezelfde basisgeometrie en resultaatselectie als de trainingsdataset. De CSV rondt belastingwaarden op zes decimalen af.\n\n"
    md += "Positief verschil betekent netwerk minus Technosoft > 0. Percentage = absolute fout / absolute Technosoft-waarde × 100%.\n\n"
    md += "| Output | Eenheid | Technosoft | Netwerk | Verschil | Absolute fout (%) |\n|---|---|---:|---:|---:|---:|\n"
    for key, unit, a, p, error, absolute, pct in rows:
        md += f"| {key} | {unit} | {a:.2f} | {p:.2f} | {error:+.2f} | {pct:.1f} |\n"
    md += "\nDit is één aanvullend controlevoorbeeld, niet een nieuwe schatting van de algemene modelnauwkeurigheid. Het netwerk is voor deze vergelijking niet opnieuw getraind.\n"
    (BATCH / "vergelijking.md").write_text(md, encoding="utf-8")
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(16, 9))
    ax.axis("off")
    fig.patch.set_facecolor("#f4f7fb")
    fig.text(.06, .92, "Neuraal netwerk versus Technosoft", fontsize=25, weight="bold", color="#172d49")
    fig.text(.06, .86, "L = 6 m  |  H = 3 m  |  balk 400 × 600 mm  |  kolom 400 × 400 mm", fontsize=14)
    fig.text(.06, .82, "Belastingbreedte 5 m  |  gebruik 1,75 kN/m²  |  permanent 6,166667 kN/m²", fontsize=14)
    cells = [[r[0].replace("_kNm", "").replace("_kN", ""), r[1],
              f"{r[2]:.2f}", f"{r[3]:.2f}", f"{r[4]:+.2f}", f"{r[6]:.1f}%"] for r in rows]
    table = ax.table(cellText=cells, colLabels=["Output", "Eenheid", "Technosoft", "Netwerk", "Verschil", "Abs. fout"],
                     colWidths=[.30, .10, .15, .15, .15, .15], cellLoc="right", bbox=[0, .10, 1, .72])
    table.auto_set_font_size(False)
    table.set_fontsize(13)
    for (r, c), cell in table.get_celld().items():
        cell.set_edgecolor("#dfe7ef")
        cell.set_facecolor("#172d49" if r == 0 else ("white" if r % 2 else "#eaf0f5"))
        if r == 0:
            cell.set_text_props(color="white", weight="bold")
        if c in (0, 1):
            cell.set_text_props(ha="left")
    fig.text(.06, .09, "Verschil = netwerk − Technosoft. Absolute fout (%) is relatief aan |Technosoft|.", fontsize=12)
    fig.text(.06, .05, "Eén aanvullend controlevoorbeeld • bestaand netwerk 9–16–16–10 • geen hertraining", fontsize=12, color="#52657c")
    fig.savefig(BATCH / "vergelijking.png", dpi=200, facecolor=fig.get_facecolor())
    plt.close(fig)
    print(md)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("actie", choices=["voorbereiden", "vergelijken"])
    args = parser.parse_args()
    prepare() if args.actie == "voorbereiden" else compare()
