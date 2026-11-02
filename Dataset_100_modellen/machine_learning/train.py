"""Train één 9-16-16-10-netwerk met een vaste, onafhankelijke testset."""
import argparse
import copy
import hashlib
import json
import platform
from pathlib import Path

import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import sklearn
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import KFold, train_test_split
from sklearn.neural_network import MLPRegressor
from sklearn.preprocessing import StandardScaler

from netwerk import BASE, DATASET, INPUTS, OUTPUTS, lees_csv, schrijf_csv, voorspel
from leercurve_definitief import exporteer_leercurve


def nieuw_model(seed):
    return MLPRegressor(
        hidden_layer_sizes=(16, 16), activation="relu", solver="adam",
        alpha=0.01, batch_size=16, learning_rate_init=0.001,
        shuffle=True, random_state=seed, early_stopping=False,
    )


def fold_train(x, y, train_idx, val_idx, seed, max_epochs, patience):
    sx, sy = StandardScaler().fit(x[train_idx]), StandardScaler().fit(y[train_idx])
    xt, yt = sx.transform(x[train_idx]), sy.transform(y[train_idx])
    xv, yv = sx.transform(x[val_idx]), sy.transform(y[val_idx])
    model = nieuw_model(seed)
    best_loss, best_epoch, best_model = float("inf"), 0, None
    history = []
    for epoch in range(1, max_epochs + 1):
        model.partial_fit(xt, yt)
        loss = mean_squared_error(yv, model.predict(xv))
        history.append([epoch, mean_squared_error(yt, model.predict(xt)), loss])
        if loss < best_loss - 1e-6:
            best_loss, best_epoch, best_model = loss, epoch, copy.deepcopy(model)
        if epoch - best_epoch >= patience:
            break
    prediction = sy.inverse_transform(best_model.predict(xv))
    return best_epoch, best_loss, prediction, history


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=DATASET)
    parser.add_argument("--output", type=Path, default=BASE / "resultaten")
    parser.add_argument("--max-epochs", type=int, default=3000)
    parser.add_argument("--patience", type=int, default=150)
    args = parser.parse_args()
    if args.max_epochs < 1 or args.patience < 1:
        parser.error("max-epochs en patience moeten positief zijn.")
    x, y = lees_csv(args.data, training=True)
    if len(x) < 50:
        raise ValueError("Minimaal 50 rijen vereist voor deze 80/20-split met 5 folds.")
    out = args.output
    out.mkdir(parents=True, exist_ok=True)
    seed = 42
    dev, test = train_test_split(np.arange(len(x)), test_size=0.2, random_state=seed)
    folds, histories, epochs, cv_predictions = [], [], [], np.empty_like(y[dev])
    for fold, (tr, va) in enumerate(KFold(5, shuffle=True, random_state=seed).split(dev), 1):
        epoch, loss, prediction, history = fold_train(
            x[dev], y[dev], tr, va, seed, args.max_epochs, args.patience)
        epochs.append(epoch)
        cv_predictions[va] = prediction
        histories.append(history)
        folds.append({
            "fold": fold, "best_epoch": epoch, "validation_scaled_mse": loss,
            "train_csv_lines": (dev[tr] + 2).tolist(),
            "validation_csv_lines": (dev[va] + 2).tolist(),
        })
        print(f"Fold {fold}: beste epoch {epoch}, validatie-MSE {loss:.4f}", flush=True)
    # Epoch count is chosen solely on development folds, then refit all 80%.
    final_epochs = int(np.median(epochs))
    sx, sy = StandardScaler().fit(x[dev]), StandardScaler().fit(y[dev])
    model = nieuw_model(seed)
    xt, yt = sx.transform(x[dev]), sy.transform(y[dev])
    final_history = []
    for epoch in range(1, final_epochs + 1):
        model.partial_fit(xt, yt)
        final_history.append([epoch, mean_squared_error(yt, model.predict(xt))])
    exporteer_leercurve(final_history, out, len(dev))
    bundle = {
        "model": model, "x_scaler": sx, "y_scaler": sy,
        "inputs": INPUTS, "outputs": OUTPUTS,
        "input_min": x[dev].min(axis=0), "input_max": x[dev].max(axis=0),
        "sklearn_version": sklearn.__version__,
    }
    joblib.dump(bundle, out / "netwerk.joblib")
    prediction = voorspel(bundle, x[test])
    restored = voorspel(joblib.load(out / "netwerk.joblib"), x[test])
    np.testing.assert_allclose(prediction, restored, rtol=0, atol=0)
    baseline = np.tile(y[dev].mean(axis=0), (len(test), 1))
    metrics = []
    for j, name in enumerate(OUTPUTS):
        actual, pred = y[test, j], prediction[:, j]
        metrics.append([
            name, "kNm" if "_M_" in name else "kN",
            mean_absolute_error(actual, pred),
            np.sqrt(mean_squared_error(actual, pred)),
            r2_score(actual, pred),
            mean_absolute_error(actual, baseline[:, j]),
            r2_score(actual, baseline[:, j]),
            mean_absolute_error(y[dev, j], cv_predictions[:, j]),
        ])
    schrijf_csv(out / "test_metrics.csv",
                ["output", "eenheid", "MAE", "RMSE", "R2", "baseline_MAE", "baseline_R2", "CV_MAE"], metrics)
    schrijf_csv(out / "test_voorspellingen.csv",
                ["bron_csv_regel"] + [f"{k}_{suffix}" for k in OUTPUTS for suffix in ("werkelijk", "voorspeld")],
                [[int(test[i])+2] + [v for pair in zip(y[test[i]], prediction[i]) for v in pair] for i in range(len(test))])
    report = {
        "dataset_sha256": hashlib.sha256(args.data.read_bytes()).hexdigest(),
        "rows": len(x), "seed": seed, "architecture": [9, 16, 16, 10],
        "parameters": int(sum(w.size for w in model.coefs_) + sum(b.size for b in model.intercepts_)),
        "final_epochs": final_epochs, "max_epochs": args.max_epochs, "patience": args.patience,
        "development_csv_lines": (dev+2).tolist(), "test_csv_lines": (test+2).tolist(),
        "folds": folds, "python": platform.python_version(), "sklearn": sklearn.__version__,
        "numpy": np.__version__, "joblib": joblib.__version__,
        "mean_test_R2": float(r2_score(y[test], prediction)),
        "mean_baseline_R2": float(r2_score(y[test], baseline)),
        "note": "CV-scores zijn gebruikt voor early stopping en dus ontwikkelscores; testset is onafhankelijk. Geen architectuurselectie uitgevoerd.",
    }
    (out / "training_info.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    fig, axes = plt.subplots(2, 5, figsize=(17, 7))
    for j, ax in enumerate(axes.flat):
        a, p = y[test, j], prediction[:, j]
        lo, hi = min(a.min(), p.min()), max(a.max(), p.max())
        ax.scatter(a, p, s=22, alpha=.8)
        ax.plot([lo, hi], [lo, hi], "--", color="gray")
        unit = metrics[j][1]
        ax.set(title=OUTPUTS[j].replace("_kNm", "").replace("_kN", ""),
               xlabel=f"Technosoft ({unit})", ylabel=f"Voorspelling ({unit})")
        ax.set_aspect("equal", adjustable="box")
    fig.suptitle(f"Testset: {len(test)} modellen — netwerk 9–16–16–10")
    fig.tight_layout()
    fig.savefig(out / "test_voorspellingen.png", dpi=170)
    plt.close(fig)
    fig, axes = plt.subplots(1, 5, figsize=(17, 3.5))
    for i, (ax, history) in enumerate(zip(axes, histories)):
        h = np.array(history)
        ax.plot(h[:, 0], h[:, 1], label="Training")
        ax.plot(h[:, 0], h[:, 2], label="Validatie")
        ax.axvline(epochs[i], color="gray", linestyle="--")
        ax.set(title=f"Fold {i+1}", xlabel="Epoch", ylabel="MSE (geschaald)", yscale="log")
        ax.legend()
    fig.tight_layout()
    fig.savefig(out / "leercurves.png", dpi=170)
    plt.close(fig)
    schrijf_csv(out / "voorbeeld_invoer.csv", INPUTS, x[test[:3]])
    print(f"Test R2 gemiddeld: {report['mean_test_R2']:.3f}; baseline: {report['mean_baseline_R2']:.3f}")
    print(f"Opgeslagen in {out}")


if __name__ == "__main__":
    main()
