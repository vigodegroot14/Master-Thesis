"""Exporteer de MSE per epoch van de definitieve training, of reconstrueer deze."""
import hashlib
import json

import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from sklearn.metrics import mean_squared_error

from netwerk import BASE, DATASET, lees_csv, schrijf_csv


def exporteer_leercurve(history, out, aantal):
    """MSE na elke volledige epoch, zonder regularisatieterm of testdata."""
    h = np.asarray(history)
    schrijf_csv(out / "leercurve_definitief.csv", ["epoch", "training_mse_geschaald"], history)
    fig, ax = plt.subplots(figsize=(11, 6))
    ax.plot(h[:, 0], h[:, 1], color="#176b91", linewidth=1.7, label=f"Training op {aantal} modellen")
    ax.scatter(h[-1, 0], h[-1, 1], color="#176b91", zorder=3)
    ax.axvline(h[-1, 0], color="gray", linestyle="--", linewidth=1)
    ax.set(xlabel="Epoch (één doorgang door alle trainingsrijen)",
           ylabel="MSE van gestandaardiseerde outputs (logaritmische schaal)",
           title=f"Definitief netwerk: training op {aantal} modellen",
           yscale="log")
    ax.grid(True, alpha=.2)
    ax.legend()
    fig.text(.12, .055, f"Einde: epoch {int(h[-1, 0])} | trainings-MSE = {h[-1, 1]:.6f}", fontsize=11)
    fig.text(.12, .02, "Geen validatiecurve: alle ontwikkelrijen worden gebruikt voor training. Testdata blijven buiten deze curve.", fontsize=9)
    fig.tight_layout(rect=(0, .10, 1, 1))
    fig.savefig(out / "leercurve_definitief.png", dpi=180)
    plt.close(fig)


def main():
    # Reconstruct only the final fit; never overwrite the saved model.
    from train import nieuw_model
    out = BASE / "resultaten"
    data = DATASET
    info = json.loads((out / "training_info.json").read_text(encoding="utf-8"))
    if hashlib.sha256(data.read_bytes()).hexdigest() != info["dataset_sha256"]:
        raise ValueError("Dataset wijkt af van de oorspronkelijke training.")
    bundle = joblib.load(out / "netwerk.joblib")
    x, y = lees_csv(data, training=True)
    dev = np.asarray(info["development_csv_lines"]) - 2
    xt = bundle["x_scaler"].transform(x[dev])
    yt = bundle["y_scaler"].transform(y[dev])
    model = nieuw_model(info["seed"])
    history = []
    for epoch in range(1, info["final_epochs"] + 1):
        model.partial_fit(xt, yt)
        history.append([epoch, mean_squared_error(yt, model.predict(xt))])
    for actual, saved in zip(model.coefs_ + model.intercepts_,
                             bundle["model"].coefs_ + bundle["model"].intercepts_):
        np.testing.assert_allclose(actual, saved, rtol=1e-12, atol=1e-12)
    exporteer_leercurve(history, out, len(dev))
    print(f"Reconstructie gecontroleerd tegen alle opgeslagen gewichten en biases. {len(history)} epochs.")
    print(f"MSE eerste epoch: {history[0][1]:.6f}; laatste epoch: {history[-1][1]:.6f}")
    print(out / "leercurve_definitief.png")


if __name__ == "__main__":
    main()
