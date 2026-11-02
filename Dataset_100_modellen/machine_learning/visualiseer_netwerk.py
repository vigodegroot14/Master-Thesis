"""Teken het opgeslagen netwerk en bereken alle tussenwaarden voor een voorbeeld."""
import csv
import json
import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle
import numpy as np
from netwerk import BASE, INPUTS, OUTPUTS, voorspel


def main():
    out = BASE / "visualisatie"
    out.mkdir(exist_ok=True)
    bundle = joblib.load(BASE / "resultaten/netwerk.joblib")
    model = bundle["model"]
    x = np.array([6, 3, .4, .6, .4, .4, 5, 1.75, 6.166667])
    xs = bundle["x_scaler"].transform(x[None, :])[0]
    z, a = [], [xs]
    for layer, (w, b) in enumerate(zip(model.coefs_, model.intercepts_)):
        z.append(a[-1] @ w + b)
        a.append(np.maximum(0, z[-1]) if layer < 2 else z[-1])
    y = bundle["y_scaler"].inverse_transform(a[-1][None, :])[0]
    np.testing.assert_allclose(y, voorspel(bundle, x[None, :])[0], rtol=1e-12, atol=1e-10)
    sizes = [9, 16, 16, 10]
    assert [w.shape for w in model.coefs_] == [(9, 16), (16, 16), (16, 10)]
    fg, muted = "#172d49", "#52657c"
    colors = ["#dcecf6", "#dcefe9", "#dcefe9", "#f9e8ce"]
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 11, "text.color": fg})
    fig = plt.figure(figsize=(23, 18), facecolor="white")
    fig.text(.04, .965, "Jouw neurale netwerk: 9 → 16 → 16 → 10", fontsize=27, weight="bold")
    fig.text(.04, .935, "560 verbindingen (gewichten) + 42 biases = 602 geleerde parameters | opgeslagen model, geen hertraining", fontsize=13, color=muted)
    ax = fig.add_axes([.025, .335, .95, .575])
    ax.set(xlim=(-3.2, 18.4), ylim=(-.85, 16.5), aspect="equal")
    ax.axis("off")
    xx = [0, 5, 10, 15]
    yy = [np.linspace((15+n-1)/2, (15-n+1)/2, n) for n in sizes]
    for layer in range(3):
        for i in range(sizes[layer]):
            for j in range(sizes[layer+1]):
                ax.plot([xx[layer], xx[layer+1]], [yy[layer][i], yy[layer+1][j]], color="#91a4b8", alpha=.18, lw=.55, zorder=1)
    input_labels = ["Overspanning", "Verdiepingshoogte", "Balkbreedte", "Balkhoogte", "Kolombreedte", "Kolomhoogte", "Belastingbreedte", "Gebruiksbelasting", "Permanent totaal"]
    for layer, n in enumerate(sizes):
        title = ["9 inputs", "Verborgen laag 1", "Verborgen laag 2", "10 outputs"][layer]
        ax.text(xx[layer], 16.1, title, ha="center", fontsize=14, weight="bold")
        ax.text(xx[layer], 15.65, ["gestandaardiseerd", "16 neuronen · ReLU", "16 neuronen · ReLU", "lineair → terugschalen"][layer], ha="center", fontsize=10, color=muted)
        for j, pos in enumerate(yy[layer]):
            ax.add_patch(Circle((xx[layer], pos), .25, facecolor=colors[layer], edgecolor=fg, lw=.8, zorder=3))
            ax.text(xx[layer], pos, str(j+1), ha="center", va="center", fontsize=10, zorder=4)
            if layer == 0:
                unit = "m" if j < 7 else "kN/m²"
                ax.text(-.4, pos, f"{input_labels[j]}\n{x[j]:g} {unit} | x̃ = {xs[j]:.3f}", ha="right", va="center", fontsize=10)
            elif layer < 3:
                ax.text(xx[layer]+.35, pos, f"z = {z[layer-1][j]:.3f}\na = {a[layer][j]:.3f}", va="center", fontsize=9, zorder=5,
                        bbox={"facecolor": "white", "edgecolor": "none", "alpha": .90, "pad": 1})
            else:
                label = OUTPUTS[j].replace("_kNm", "").replace("_kN", "").replace("_", " ")
                unit = "kNm" if j < 6 else "kN"
                ax.text(15.4, pos, f"{label}\nz = {z[2][j]:.3f} → ŷ = {y[j]:.2f} {unit}", va="center", fontsize=10)
    fig.text(.04, .315, "Elke lijn is één gewicht. De bias wordt in elk neuron opgeteld; die is geen extra inputneuron.", fontsize=12, color=muted)
    fig.text(.04, .285, "Van invoer naar voorspelling", fontsize=18, weight="bold")
    formula_blocks = [
        ("1  Schalen", r"$\tilde{x}_i=(x_i-\mu_{x,i})/\sigma_{x,i}$", "i = 1, …, 9; gemiddelden en schalen uit de 80 trainingsmodellen."),
        ("2  Eerste verborgen laag", r"$z^{(1)}_j=\sum_{i=1}^{9}w^{(1)}_{ij}\tilde{x}_i+b^{(1)}_j$", r"$a^{(1)}_j=\max(0,z^{(1)}_j),\quad j=1,\ldots,16$"),
        ("3  Tweede verborgen laag", r"$z^{(2)}_k=\sum_{j=1}^{16}w^{(2)}_{jk}a^{(1)}_j+b^{(2)}_k$", r"$a^{(2)}_k=\max(0,z^{(2)}_k),\quad k=1,\ldots,16$"),
        ("4  Uitvoer en terugschalen", r"$z^{(3)}_r=\sum_{k=1}^{16}w^{(3)}_{kr}a^{(2)}_k+b^{(3)}_r$", r"$\hat{y}_r=\mu_{y,r}+\sigma_{y,r}z^{(3)}_r,\quad r=1,\ldots,10$"),
    ]
    for idx, (title, formula, note) in enumerate(formula_blocks):
        left = .04 + (idx % 2)*.49
        top = .252 - (idx // 2)*.10
        fig.text(left, top, title, fontsize=13, weight="bold")
        fig.text(left, top-.032, formula, fontsize=17)
        fig.text(left, top-.059, note, fontsize=11)
    fig.text(.04, .055, "z = gewogen som vóór activatie   •   a = uitkomst na ReLU   •   w = gewicht   •   b = bias   •   ŷ = voorspelling", fontsize=12)
    fig.text(.04, .032, "Alle z- en a-waarden zijn dimensieloos en horen bij de getoonde voorbeeldinvoer. Afgerond voor weergave; berekening met volledige precisie.", fontsize=11, color=muted)
    fig.savefig(out / "netwerk_9_16_16_10.png", dpi=170)
    fig.savefig(out / "netwerk_9_16_16_10.svg")
    plt.close(fig)
    with (out / "alle_tussenwaarden.csv").open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f, delimiter=";")
        writer.writerow(["laag", "neuron", "naam", "invoer_origineel", "z", "activatie", "bias", "uitvoer_origineel"])
        for i in range(9):
            writer.writerow(["input", i+1, INPUTS[i], x[i], "", xs[i], "", ""])
        for layer in range(3):
            for j in range(sizes[layer+1]):
                writer.writerow([layer+1, j+1, OUTPUTS[j] if layer == 2 else "", "", z[layer][j], a[layer+1][j], model.intercepts_[layer][j], y[j] if layer == 2 else ""])
    with (out / "alle_gewichten.csv").open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f, delimiter=";")
        writer.writerow(["naar_laag", "bron_neuron", "doel_neuron", "gewicht"])
        for layer, w in enumerate(model.coefs_):
            for i, j in np.ndindex(w.shape):
                writer.writerow([layer+1, i+1, j+1, w[i, j]])
    terms = xs * model.coefs_[0][:, 0]
    lines = ["# Rekenvoorbeeld: neuron 1 van verborgen laag 1", "", "z = som van (geschaalde input × gewicht) + bias.", "", "| Input | Origineel | Gemiddelde | Schaal | Geschaald | Gewicht | Bijdrage |", "|---|---:|---:|---:|---:|---:|---:|"]
    for i in range(9):
        lines.append(f"| {INPUTS[i]} | {x[i]:.6f} | {bundle['x_scaler'].mean_[i]:.6f} | {bundle['x_scaler'].scale_[i]:.6f} | {xs[i]:.6f} | {model.coefs_[0][i,0]:.6f} | {terms[i]:.6f} |")
    lines += ["", f"Som bijdragen = {terms.sum():.9f}", f"Bias = {model.intercepts_[0][0]:.9f}", f"z = {z[0][0]:.9f}", f"a = max(0, z) = {a[1][0]:.9f}", "", "De handmatig doorgerekende volledige voorwaartse berekening is numeriek gecontroleerd tegen het opgeslagen model (rtol=1e-12, atol=1e-10).", "", "De CSV-bestanden bevatten alle 560 gewichten en alle 42 z-waarden, activaties en biases. De inputrijen bevatten de negen gestandaardiseerde inputs."]
    (out / "rekenvoorbeeld.md").write_text("\n".join(lines)+"\n", encoding="utf-8")
    print(json.dumps({"output": str(out), "nodes": sum(sizes), "edges": sum(w.size for w in model.coefs_), "z1": z[0][0], "a1": a[1][0], "predictions": y.tolist()}))


if __name__ == "__main__":
    main()
