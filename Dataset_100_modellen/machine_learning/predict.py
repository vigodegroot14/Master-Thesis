"""Voorspel tien uitkomsten voor een CSV met negen invoerkolommen."""
import argparse
from pathlib import Path

import joblib
import numpy as np

from netwerk import BASE, INPUTS, OUTPUTS, lees_csv, schrijf_csv, voorspel


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--model", type=Path, default=BASE / "resultaten/netwerk.joblib")
    args = parser.parse_args()
    if args.output.resolve() in (args.input.resolve(), args.model.resolve()):
        parser.error("Uitvoer mag invoer of model niet overschrijven.")
    x, _ = lees_csv(args.input)
    # Laad alleen een vertrouwd joblib-bestand, bijvoorbeeld eigen trainingsuitvoer.
    bundle = joblib.load(args.model)
    outside = ((x < bundle["input_min"]) | (x > bundle["input_max"])).any(axis=1)
    if outside.any():
        print(f"Let op: {outside.sum()} rijen vallen buiten het bereik van de trainingsdata.")
    prediction = voorspel(bundle, x)
    if prediction.shape != (len(x), 10) or not np.isfinite(prediction).all():
        raise ValueError("Model produceert ongeldige voorspellingen.")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    schrijf_csv(args.output, INPUTS + OUTPUTS, np.column_stack([x, prediction]))
    print(f"{len(x)} voorspellingen opgeslagen in {args.output}")


if __name__ == "__main__":
    main()
