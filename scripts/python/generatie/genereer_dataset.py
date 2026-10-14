"""Maak willekeurige Technosoft-invoer-XML's vanuit basis_raamwerk.xml.

Gebruik vanuit de projectmap: python scripts/python/generatie/genereer_dataset.py
De XML's en parameters.csv komen in een nieuwe map onder Uitvoer/invoermodellen/.
"""

from __future__ import annotations

import argparse
import csv
from datetime import datetime
from decimal import Decimal
import hashlib
import math
from pathlib import Path
import random
import xml.etree.ElementTree as ET


BASE = Path(__file__).resolve().parents[3]
TEMPLATE = BASE / "bronbestanden" / "basis_raamwerk.xml"
BETONKLASSE = "C30/37"
SOORTELIJK_GEWICHT_KN_M3 = Decimal(25)

OVERSPANNINGEN = tuple(range(3, 11))
VERDIEPINGSHOOGTEN = tuple(Decimal("2.6") + Decimal("0.2") * i for i in range(6))
DOORSNEDEN_MM = tuple(range(200, 1001, 50))
BELASTINGBREEDTEN = tuple(range(3, 11))
OVERIG_PERMANENT = tuple(Decimal("0.5") + Decimal("0.25") * i for i in range(11))
CATEGORIEEN = ("A", "B", "C")


def dec(value: Decimal | int | float, digits: int = 6) -> str:
    """Schrijf getallen met een punt en zonder overbodige nullen voor Technosoft."""
    value = Decimal(str(value)).quantize(Decimal(1).scaleb(-digits))
    result = format(value, "f").rstrip("0").rstrip(".")
    return result if result and result != "-0" else "0"


def torsieconstante(breedte_m: float, hoogte_m: float) -> float:
    """Saint-Venant-torsieconstante voor een volle rechthoek in m^4."""
    lang, kort = sorted((breedte_m, hoogte_m), reverse=True)
    reeks = sum(
        math.tanh(n * math.pi * lang / (2 * kort)) / n**5
        for n in range(1, 100, 2)
    )
    return lang * kort**3 / 3 * (1 - 192 * kort * reeks / (math.pi**5 * lang))


def controleer_basismodel(root: ET.Element) -> None:
    if root.tag != "Technosoft_Structural_Analysis":
        raise ValueError("Het basisbestand is geen Technosoft-model.")
    if root.find("CalculationData") is not None:
        raise ValueError("Het basisbestand bevat weer CalculationData; dat schakelde eerste orde uit.")
    if root.find("GeneralData/General").get("AnalysisType") not in ("0", "FirstOrder"):
        raise ValueError("Het basisbestand is niet ingesteld op eerste orde.")

    nodes = root.findall("Nodes/Node")
    bars = root.findall("Bars/Bar")
    lasten = root.findall("BarLoads/BarLoad")
    if (len(nodes), len(bars), len(lasten)) != (30, 44, 20):
        raise ValueError("Verwacht 30 knopen, 44 staven en 20 permanente balklasten.")
    coordinaten = {n.get("ID"): (Decimal(n.get("X")), Decimal(n.get("Z"))) for n in nodes}
    if len(coordinaten) != 30 or any(x % 6 or z % 3 for x, z in coordinaten.values()):
        raise ValueError("De geometrie is niet het verwachte raster van 6 bij 3 meter.")
    staafsoort = {}
    for bar in bars:
        a = coordinaten[bar.get("StartNodeID")]
        b = coordinaten[bar.get("EndNodeID")]
        if a[0] == b[0] and abs(a[1] - b[1]) == 3:
            staafsoort[bar.get("ID")] = "kolom"
        elif a[1] == b[1] and abs(a[0] - b[0]) == 6:
            staafsoort[bar.get("ID")] = "balk"
        else:
            raise ValueError(f"Onverwachte geometrie voor staaf {bar.get('ID')}.")
    if list(staafsoort.values()).count("kolom") != 24:
        raise ValueError("Verwacht 24 kolomdelen en 20 balken.")
    belaste_staven = [last.get("BarID") for last in lasten]
    if len(set(belaste_staven)) != 20 or set(belaste_staven) != {
        nr for nr, soort in staafsoort.items() if soort == "balk"
    }:
        raise ValueError("Er moet precies één permanente last op iedere balk staan.")
    if any(
        last.get("LoadCaseID") != "1" or last.get("Type") != "QZP"
        or last.get("DistanceStart") not in ("0", "0.")
        or last.get("DistanceEnd") not in ("0", "0.")
        for last in lasten
    ):
        raise ValueError("De permanente lasten wijken af van het verwachte type.")
    if {s.get("ID") for s in root.findall("Sections/Section") if s.get("ID")} != {"1", "2", "3", "4"}:
        raise ValueError("Verwacht de vier profielregels uit het basismodel.")


def pas_doorsnede_aan(section: ET.Element, breedte_mm: int, hoogte_mm: int) -> None:
    b = breedte_mm / 1000
    h = hoogte_mm / 1000
    area = b * h
    section.set("Description", f"B*H {breedte_mm}*{hoogte_mm}")
    for naam, waarde in (
        ("Width", b), ("Height", h), ("Area", area),
        ("AreaWeightCalculation", area),
        ("InertiaY", b * h**3 / 12),
        ("Torsion", torsieconstante(b, h)),
        ("NeutralAxisVertical", h / 2),
    ):
        section.set(naam, dec(waarde, 9))


def pas_model_aan(root: ET.Element, keuze: tuple) -> dict[str, str]:
    L, H, bb, hb, bk, hk, B, goverig, categorie = keuze
    vloer_dikte = Decimal(B) / 30
    vloer_eigengewicht = SOORTELIJK_GEWICHT_KN_M3 * vloer_dikte
    g_totaal = vloer_eigengewicht + goverig
    g_lijn = g_totaal * B

    for grid in root.findall("GridLines/GridLine"):
        index = int(Decimal(grid.get("Xpositie")) / 6)
        grid.set("Xpositie", dec(index * L))
        grid.set("Zend", dec(4 * H))
    for level in root.findall("LevelLines/LevelLine"):
        index = int(Decimal(level.get("Level")) / 3)
        level.set("Level", dec(index * H))
        level.set("Xend", dec(5 * L))
    for node in root.findall("Nodes/Node"):
        node.set("X", dec(Decimal(node.get("X")) / 6 * L))
        node.set("Z", dec(Decimal(node.get("Z")) / 3 * H))

    for material in root.findall("Materials/Material"):
        if material.get("ID"):
            material.set("Description", BETONKLASSE)
    for section in root.findall("Sections/Section"):
        if section.get("ID") in ("1", "2"):
            pas_doorsnede_aan(section, bk, hk)
        elif section.get("ID") in ("3", "4"):
            pas_doorsnede_aan(section, bb, hb)

    root.find("LoadGeneratorGeneralData/LoadGenerator").set("LoadWidth", dec(B))
    root.find("LoadGeneratorGeneralData/LoadGenerator").set("BuildingHeight", dec(4 * H))
    root.find("LoadGeneratorImposedLoadsParameters/ImposedLoads").set("GeneralLoadCategory", categorie)
    for load in root.findall("BarLoads/BarLoad"):
        load.set("LoadStart", "-" + dec(g_lijn))
        load.set("LoadEnd", "-" + dec(g_lijn))

    return {
        "overspanning_m": dec(L),
        "verdiepingshoogte_m": dec(H),
        "balkbreedte_mm": str(bb),
        "balkhoogte_mm": str(hb),
        "kolombreedte_mm": str(bk),
        "kolomhoogte_mm": str(hk),
        "belastingbreedte_m": dec(B),
        "overig_permanent_kn_m2": dec(goverig),
        "gebruikscategorie": categorie,
        "betonklasse": BETONKLASSE,
        "vloerdikte_m": dec(vloer_dikte),
        "vloer_eigengewicht_kn_m2": dec(vloer_eigengewicht),
        "permanent_totaal_kn_m2": dec(g_totaal),
        "permanente_lijnbelasting_kn_m": dec(g_lijn),
    }


def genereer(aantal: int, seed: int, uitvoermap: Path) -> None:
    if aantal < 1:
        raise ValueError("--aantal moet minimaal 1 zijn.")
    basistekst = TEMPLATE.read_bytes()
    basis = ET.fromstring(basistekst)
    controleer_basismodel(basis)

    keuzes = (
        OVERSPANNINGEN, VERDIEPINGSHOOGTEN,
        DOORSNEDEN_MM, DOORSNEDEN_MM, DOORSNEDEN_MM, DOORSNEDEN_MM,
        BELASTINGBREEDTEN, OVERIG_PERMANENT, CATEGORIEEN,
    )
    mogelijk = math.prod(map(len, keuzes))
    if aantal > mogelijk:
        raise ValueError(f"Er zijn maar {mogelijk} unieke combinaties.")
    rng = random.Random(seed)
    gekozen = set()
    rijen = []
    uitvoermap.mkdir(parents=True, exist_ok=False)
    for nummer in range(1, aantal + 1):
        while True:
            keuze = tuple(rng.choice(reeks) for reeks in keuzes)
            if keuze not in gekozen:
                gekozen.add(keuze)
                break
        model_id = f"model_{nummer:04d}"
        root = ET.fromstring(basistekst)
        rij = pas_model_aan(root, keuze)
        rij = {"model_id": model_id, **rij}
        xml = ET.tostring(root, encoding="utf-8")
        (uitvoermap / f"{model_id}.xml").write_bytes(
            b'<?xml version="1.0" encoding="UTF-8" standalone="yes" ?>\r\n' + xml
        )
        rijen.append(rij)

    with (uitvoermap / "parameters.csv").open("w", newline="", encoding="utf-8-sig") as bestand:
        writer = csv.DictWriter(bestand, fieldnames=rijen[0].keys(), delimiter=";")
        writer.writeheader()
        writer.writerows(rijen)
    (uitvoermap / "herkomst.txt").write_text(
        f"Basisbestand: {TEMPLATE.name}\n"
        f"SHA256: {hashlib.sha256(basistekst).hexdigest()}\n"
        f"Seed: {seed}\n"
        f"Aantal modellen: {aantal}\n"
        "Betonklasse: C30/37; analyse: eerste orde; vloer: belastingbreedte/30.\n"
        "Overige permanente belasting: 0.5 t/m 3.0 kN/m2 in stappen van 0.25.\n",
        encoding="utf-8",
    )
    print(f"{aantal} unieke invoer-XML's gemaakt in: {uitvoermap}")
    print(f"Parameters: {uitvoermap / 'parameters.csv'}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--aantal", type=int, default=10)
    parser.add_argument("--seed", type=int, default=20261013)
    parser.add_argument("--uitvoer", type=Path)
    args = parser.parse_args()
    uitvoer = args.uitvoer or BASE / "Uitvoer" / "invoermodellen" / datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    genereer(args.aantal, args.seed, uitvoer)


if __name__ == "__main__":
    main()
