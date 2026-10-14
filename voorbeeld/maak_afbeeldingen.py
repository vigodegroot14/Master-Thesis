"""Maak de vier afbeeldingen van het losse voorbeeldmodel.

Start vanuit de projectmap met: python voorbeeld/maak_afbeeldingen.py
De nieuwste berekening in voorbeeld/resultaten wordt gebruikt.
"""

from __future__ import annotations

import argparse
from pathlib import Path
import sys
import xml.etree.ElementTree as ET


EXAMPLE = Path(__file__).resolve().parent
SCRIPTS = EXAMPLE.parent / 'scripts' / 'python' / 'afbeeldingen'
sys.path.insert(0, str(SCRIPTS))

from maak_batch_afbeeldingen import draw_moments, draw_segment_moments, draw_shear  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--resultaten', type=Path, help='Map met voorbeeld_raamwerk_mechanics.xml.')
    parser.add_argument('--uitvoer', type=Path, help='Map voor de vier PNG-bestanden.')
    parser.add_argument('--dpi', type=int, default=200)
    args = parser.parse_args()
    try:
        if not 50 <= args.dpi <= 600:
            raise ValueError('--dpi moet tussen 50 en 600 liggen.')
        runs = [folder for folder in (EXAMPLE / 'resultaten').iterdir()
                if folder.is_dir() and (folder / 'voorbeeld_raamwerk_mechanics.xml').is_file()]
        result_dir = args.resultaten or (max(runs, key=lambda folder: folder.stat().st_mtime) if runs else None)
        if result_dir is None or not result_dir.is_dir():
            raise ValueError('Geen voorbeeldberekening gevonden; geef --resultaten op.')
        xml = result_dir / 'voorbeeld_raamwerk_mechanics.xml'
        model = EXAMPLE / 'invoer' / 'raamwerk_geometrie.json'
        if not xml.is_file() or not model.is_file():
            raise ValueError('Mechanica-XML of voorbeeldgeometrie ontbreekt.')
        output = args.uitvoer or result_dir / 'afbeeldingen'
        output.mkdir(parents=True, exist_ok=True)
        draw_moments(xml, model, output / 'volledig_raamwerk_momenten.png', None, args.dpi)
        draw_shear(xml, model, output / 'volledig_raamwerk_dwarskrachten.png', args.dpi, None)
        draw_segment_moments(xml, model, output / 'segment_momenten.png', args.dpi, .65)
        draw_shear(xml, model, output / 'segment_dwarskrachten.png', args.dpi, .65, segment=True)
        print(f'Vier voorbeeldafbeeldingen staan in: {output.resolve()}')
    except (ValueError, OSError, ET.ParseError, KeyError, ImportError) as error:
        print(f'Fout: {error}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
