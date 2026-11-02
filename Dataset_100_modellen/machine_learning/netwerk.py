"""Gedeelde invoercontrole en voorspelling voor het neurale netwerk."""
import csv
from pathlib import Path

import numpy as np

BASE = Path(__file__).resolve().parent
DATASET = BASE / "data" / "segment_dataset_ml.csv"
INPUTS = [
    "overspanning_m", "verdiepingshoogte_m", "balkbreedte_m", "balkhoogte_m",
    "kolombreedte_m", "kolomhoogte_m", "belastingbreedte_m",
    "gebruiksbelasting_kn_m2", "permanent_totaal_kn_m2",
]
OUTPUTS = [
    "S25_links_M_max_kNm", "S25_midden_M_min_kNm", "S25_rechts_M_max_kNm",
    "S26_links_M_max_kNm", "S26_midden_M_min_kNm", "S26_rechts_M_max_kNm",
    "S25_links_V_min_kN", "S25_rechts_V_max_kN",
    "S26_links_V_min_kN", "S26_rechts_V_max_kN",
]


def lees_csv(path, training=False):
    with Path(path).open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream, delimiter=";")
        fields = reader.fieldnames or []
        required = INPUTS + (OUTPUTS if training else [])
        if len(fields) != len(set(fields)) or not set(required).issubset(fields):
            raise ValueError(f"Ontbrekende of dubbele kolommen; vereist: {required}")
        rows = list(reader)
    if not rows:
        raise ValueError("CSV bevat geen gegevens.")
    try:
        values = np.array([[float(row[key]) for key in required] for row in rows])
    except (TypeError, ValueError) as exc:
        raise ValueError("Alle vereiste waarden moeten numeriek zijn (decimaalpunt).") from exc
    if not np.isfinite(values).all():
        raise ValueError("Ontbrekende of oneindige waarden zijn niet toegestaan.")
    x = values[:, :len(INPUTS)]
    if (x <= 0).any():
        raise ValueError("Alle invoerwaarden moeten positief zijn.")
    if not np.isin(x[:, 7], [1.75, 2.5, 5.0]).all():
        raise ValueError("Gebruiksbelasting moet 1.75, 2.5 of 5 kN/m2 zijn.")
    if training and len(np.unique(x, axis=0)) != len(x):
        raise ValueError("Dubbele invoercombinaties: groepeer deze voor het splitsen.")
    return x, values[:, len(INPUTS):] if training else None


def schrijf_csv(path, headers, rows):
    with Path(path).open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, delimiter=";")
        writer.writerow(headers)
        writer.writerows(rows)


def voorspel(bundle, x):
    if bundle["inputs"] != INPUTS or bundle["outputs"] != OUTPUTS:
        raise ValueError("Model heeft een afwijkend kolomschema.")
    return bundle["y_scaler"].inverse_transform(
        bundle["model"].predict(bundle["x_scaler"].transform(x))
    )
