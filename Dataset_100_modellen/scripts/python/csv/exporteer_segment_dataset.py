"""Exporteer alle gecontroleerd geslaagde modellen; rapporteer ontbrekende rijen expliciet."""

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
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from batchbeheer import load_batch, plan, atomic_json
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--batch', type=Path, required=True)
    args = parser.parse_args()
    try:
        batch = args.batch.resolve()
        manifest, fields, parameters, _ = load_batch(batch)
        progress = plan(batch)
        successful = set(progress['Success'])
        rejected = list(progress['Retry'])
        rows = []
        for row in parameters:
            name = row['model_id']
            if name not in successful:
                continue
            try:
                values = extract_results(batch / 'uitvoer/mechanics_xml' / f'{name}_mechanics.xml',
                                         batch / 'invoer_xml' / f'{name}.xml',
                                         float(row['overspanning_m']), float(row['verdiepingshoogte_m']))
                rows.append({**row, **values})
            except (ValueError, OSError, ET.ParseError, KeyError) as error:
                rejected.append({'Model': name, 'Reason': str(error)})
        result_fields = [entry[0] for entry in stations(1.) + shear_stations(1.)]
        output = batch / 'uitvoer/segment_dataset.csv'
        temporary = output.with_suffix('.csv.tmp')
        with temporary.open('w', newline='', encoding='utf-8-sig') as handle:
            writer = csv.DictWriter(handle, fieldnames=fields + result_fields, delimiter=';')
            writer.writeheader()
            writer.writerows(rows)
        temporary.replace(output)
        complete = len(rows) == manifest['count']
        atomic_json(batch / 'uitvoer/dataset_status.json', {
            'expected': manifest['count'], 'exported': len(rows), 'complete': complete, 'rejected': rejected})
        print(f'{len(rows)}/{manifest["count"]} rijen: {output}')
        if not complete:
            print('Dataset is nog onvolledig; hervat de batch voor de ontbrekende modellen.')
    except (ValueError, OSError, ET.ParseError, KeyError, ImportError) as error:
        print(f'Fout: {error}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
