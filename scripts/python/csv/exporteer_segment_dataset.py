"""Combineer invoerparameters, balkmomenten en steunpuntsdwarskrachten tot een CSV.

Gebruik vanuit de projectmap:
    python scripts/python/csv/exporteer_segment_dataset.py
    python scripts/python/csv/exporteer_segment_dataset.py --results "Uitvoer/berekeningen/<batchmap>"

Een rij per model. Momenten zijn in kNm en dwarskrachten in kN, voor de fundamentele omhullende.
"""

from __future__ import annotations

import argparse
import csv
import math
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

BASE = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(BASE / 'scripts' / 'python' / 'afbeeldingen'))
from maak_batch_afbeeldingen import geometry, results, section_moments  # noqa: E402


def batch_maps(result_dir: Path, model_dir: Path | None) -> tuple[Path, Path]:
    if not result_dir.is_dir():
        raise ValueError(f'Resultatenmap ontbreekt: {result_dir}')
    if model_dir is None:
        parameters = result_dir / 'parameters.csv'
        if not parameters.is_file():
            raise ValueError(f'Parameters ontbreken: {parameters}')
        matches = [file.parent for file in (BASE / 'Uitvoer' / 'invoermodellen').glob('*/parameters.csv')
                   if file.read_bytes() == parameters.read_bytes()]
        if not matches:
            raise ValueError('Geen bijbehorende modelmap gevonden; geef --models op.')
        model_dir = max(matches, key=lambda path: path.stat().st_mtime)
    if not model_dir.is_dir():
        raise ValueError(f'Modelmap ontbreekt: {model_dir}')
    return result_dir, model_dir


def stations(span: float) -> list[tuple[str, int, float, str]]:
    """Rood steunpuntsmoment en blauw veldmoment van S25 en S26."""
    return [
        ('S25_links_M_max_kNm', 25, 0, 'max'),
        ('S25_midden_M_min_kNm', 25, span / 2, 'min'),
        ('S25_rechts_M_max_kNm', 25, span, 'max'),
        ('S26_links_M_max_kNm', 26, 0, 'max'),
        ('S26_midden_M_min_kNm', 26, span / 2, 'min'),
        ('S26_rechts_M_max_kNm', 26, span, 'max'),
    ]


def shear_stations(span: float) -> list[tuple[str, int, float, str]]:
    """Blauw minimum links en rood maximum rechts bij S25 en S26."""
    return [
        ('S25_links_V_min_kN', 25, 0, 'min'),
        ('S25_rechts_V_max_kN', 25, span, 'max'),
        ('S26_links_V_min_kN', 26, 0, 'min'),
        ('S26_rechts_V_max_kN', 26, span, 'max'),
    ]


def extract_results(result_xml: Path, model_xml: Path, span: float, height: float) -> dict[str, str]:
    nodes, bars, _ = geometry(model_xml)
    moment_series, moment_analysis = results(result_xml, nodes, bars)
    shear_series, shear_analysis = results(result_xml, nodes, bars, quantity='ShearForce')
    if moment_analysis != shear_analysis or moment_analysis[0] != '1st order':
        raise ValueError(f'Geen eerste-orde-resultaten in {result_xml.name}.')
    expected = {
        25: ((0, 2*height), (span, 2*height)),
        26: ((span, 2*height), (2*span, 2*height)),
    }
    for bar_id, endpoints in expected.items():
        if bar_id not in bars or any(
            math.dist(nodes[node_id], point) > 1e-6
            for node_id, point in zip(bars[bar_id], endpoints)
        ):
            raise ValueError(f'Geometrie van S{bar_id} wijkt af in {model_xml.name}.')

    values: dict[str, str] = {}
    for label, bar_id, position, kind in stations(span):
        _, minimum, maximum, _, _, _ = section_moments(moment_series[bar_id], position)
        values[label] = f'{minimum if kind == "min" else maximum:.6f}'
    for label, bar_id, position, kind in shear_stations(span):
        _, minimum, maximum, _, _, _ = section_moments(shear_series[bar_id], position)
        values[label] = f'{minimum if kind == "min" else maximum:.6f}'
    return values


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--results', type=Path, help='Map met batch_status.csv en mechanica-XML’s.')
    parser.add_argument('--models', type=Path, help='Map met de bijbehorende gegenereerde model-XML’s.')
    parser.add_argument('--output', type=Path, help='Pad van de te schrijven CSV.')
    args = parser.parse_args()
    try:
        runs = sorted((BASE / 'Uitvoer' / 'berekeningen').glob('*/batch_status.csv'),
                      key=lambda path: path.stat().st_mtime)
        if args.results is None and not runs:
            raise ValueError('Geen batchresultaten gevonden; geef --results op.')
        result_dir, model_dir = batch_maps(args.results or runs[-1].parent, args.models)

        with (result_dir / 'batch_status.csv').open(newline='', encoding='utf-8-sig') as handle:
            status = list(csv.DictReader(handle))
        expected_names = [f'model_{number:04d}' for number in range(1, 11)]
        if [entry['Model'] for entry in status] != expected_names:
            raise ValueError('Batchstatus bevat niet precies model_0001 t/m model_0010.')
        if any(entry['Status'] != 'geslaagd' for entry in status):
            raise ValueError('Niet alle tien berekeningen zijn geslaagd.')

        with (result_dir / 'parameters.csv').open(newline='', encoding='utf-8-sig') as handle:
            reader = csv.DictReader(handle, delimiter=';')
            parameter_fields = reader.fieldnames
            parameters = list(reader)
        if not parameter_fields or [row['model_id'] for row in parameters] != expected_names:
            raise ValueError('parameters.csv komt niet overeen met de tien berekende modellen.')

        moment_fields = [label for label, _, _, _ in stations(1.0)]
        shear_fields = [label for label, _, _, _ in shear_stations(1.0)]
        rows = []
        for parameter_row in parameters:
            name = parameter_row['model_id']
            result_xml = result_dir / 'mechanica_xml' / f'{name}_mechanics.xml'
            model_xml = model_dir / f'{name}.xml'
            if not result_xml.is_file() or not model_xml.is_file():
                raise ValueError(f'XML voor {name} ontbreekt.')
            span = float(parameter_row['overspanning_m'])
            height = float(parameter_row['verdiepingshoogte_m'])
            if not math.isfinite(span) or not math.isfinite(height) or span <= 0 or height <= 0:
                raise ValueError(f'Ongeldige geometrieparameters voor {name}.')
            rows.append({**parameter_row, **extract_results(result_xml, model_xml, span, height)})

        output = args.output or result_dir / 'segment_dataset.csv'
        output.parent.mkdir(parents=True, exist_ok=True)
        with output.open('w', newline='', encoding='utf-8-sig') as handle:
            writer = csv.DictWriter(handle, fieldnames=parameter_fields + moment_fields + shear_fields,
                                    delimiter=';')
            writer.writeheader()
            writer.writerows(rows)
        print(f'{len(rows)} modellen, {len(parameter_fields)} parameterkolommen, '
              f'{len(moment_fields)} momentkolommen, {len(shear_fields)} dwarskrachtkolommen: '
              f'{output.resolve()}')
    except (ValueError, OSError, ET.ParseError, KeyError, ImportError) as error:
        print(f'Fout: {error}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
