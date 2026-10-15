"""Voorbereiding, bestandscontrole en hervatplanning van zelfstandige batches."""
from __future__ import annotations

import argparse
import contextlib
import csv
from datetime import datetime, timezone
import hashlib
import io
import json
from pathlib import Path
import random
import sys
import uuid
import xml.etree.ElementTree as ET

BASE = Path(__file__).resolve().parents[2]
STATUS_FIELDS = ['Model', 'Status', 'Attempts', 'ExitCode', 'Fout', 'InputSHA256',
                 'RWWSHA256', 'MechanicsSHA256', 'StartedAt', 'FinishedAt']


def sha256(path: Path) -> str:
    with path.open('rb') as handle:
        return hashlib.file_digest(handle, 'sha256').hexdigest()


def atomic_json(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + '.tmp')
    temporary.write_text(json.dumps(value, indent=2, ensure_ascii=False), encoding='utf-8')
    temporary.replace(path)


def create_batch(count: int = 100, seed: int | None = None, destination: Path | None = None) -> Path:
    if not 1 <= count <= 9999:
        raise ValueError('Aantal moet tussen 1 en 9999 liggen.')
    sys.path.insert(0, str(Path(__file__).parent / 'generatie'))
    from genereer_dataset import genereer, TEMPLATE
    seed = seed if seed is not None else random.SystemRandom().randrange(2**32)
    batch = destination or BASE / 'batches' / (
        f'batch_{count}_' + datetime.now().strftime('%Y%m%d-%H%M%S') + '_' + uuid.uuid4().hex[:6])
    batch = batch.resolve()
    batch.mkdir(parents=True, exist_ok=False)
    # batch.json wordt als laatste geschreven: een onderbroken voorbereiding is geen geldige batch.
    with contextlib.redirect_stdout(io.StringIO()):
        genereer(count, seed, batch / 'invoer_xml')
    (batch / 'invoer_xml' / 'parameters.csv').replace(batch / 'parameters.csv')
    (batch / 'invoer_xml' / 'herkomst.txt').replace(batch / 'herkomst.txt')
    for folder in ('mechanics_xml', 'rww', 'backups', 'afbeeldingen', 'overzichten'):
        (batch / 'uitvoer' / folder).mkdir(parents=True)
    (batch / 'logs').mkdir()
    names = [f'model_{n:04d}' for n in range(1, count + 1)]
    hashes = {name: sha256(batch / 'invoer_xml' / f'{name}.xml') for name in names}
    with (batch / 'batch_status.csv').open('w', newline='', encoding='utf-8-sig') as handle:
        writer = csv.DictWriter(handle, fieldnames=STATUS_FIELDS)
        writer.writeheader()
        writer.writerows(dict.fromkeys(STATUS_FIELDS, '') | {
            'Model': name, 'Status': 'wacht', 'Attempts': '0', 'InputSHA256': hashes[name]
        } for name in names)
    atomic_json(batch / 'batch.json', {
        'schema_version': 1, 'created_at': datetime.now(timezone.utc).isoformat(),
        'count': count, 'seed': seed, 'model_ids': names,
        'template_sha256': sha256(TEMPLATE), 'parameters_sha256': sha256(batch / 'parameters.csv'),
        'input_sha256': hashes,
    })
    return batch


def load_batch(batch: Path):
    batch = batch.resolve()
    manifest = json.loads((batch / 'batch.json').read_text(encoding='utf-8-sig'))
    count = manifest['count']
    if manifest.get('schema_version') != 1 or not isinstance(count, int) or not 1 <= count <= 9999:
        raise ValueError('Ongeldig batchmanifest.')
    names = [f'model_{i:04d}' for i in range(1, count + 1)]
    if manifest['model_ids'] != names:
        raise ValueError('Modelnummers in batch.json zijn niet opeenvolgend.')
    if sha256(batch / 'parameters.csv') != manifest['parameters_sha256']:
        raise ValueError('parameters.csv is gewijzigd; hervatten met gewijzigde invoer is niet toegestaan.')
    with (batch / 'parameters.csv').open(newline='', encoding='utf-8-sig') as handle:
        reader = csv.DictReader(handle, delimiter=';')
        fields, parameters = reader.fieldnames, list(reader)
    if [row['model_id'] for row in parameters] != names:
        raise ValueError('Parameters en batchmanifest bevatten verschillende modellen.')
    combinations = {tuple(row[f] for f in fields if f != 'model_id') for row in parameters}
    if len(combinations) != count:
        raise ValueError('De batch bevat dubbele parametercombinaties.')
    if sorted(p.stem for p in (batch / 'invoer_xml').glob('*.xml')) != names:
        raise ValueError('Invoer-XML-bestanden komen niet overeen met batch.json.')
    for name in names:
        if sha256(batch / 'invoer_xml' / f'{name}.xml') != manifest['input_sha256'][name]:
            raise ValueError(f'Invoer-XML van {name} is gewijzigd; maak hiervoor een nieuwe batch.')
    with (batch / 'batch_status.csv').open(newline='', encoding='utf-8-sig') as handle:
        status = list(csv.DictReader(handle))
    if [row['Model'] for row in status] != names:
        raise ValueError('Batchstatus komt niet overeen met batch.json.')
    return manifest, fields, parameters, status


def validate_result(batch: Path, name: str, result_xml: Path) -> None:
    sys.path.insert(0, str(Path(__file__).parent / 'afbeeldingen'))
    from maak_batch_afbeeldingen import geometry, results, segment_geometry
    manifest = json.loads((batch / 'batch.json').read_text(encoding='utf-8-sig'))
    if name not in manifest['model_ids']:
        raise ValueError(f'Onbekend model: {name}')
    model_xml = batch / 'invoer_xml' / f'{name}.xml'
    if sha256(model_xml) != manifest['input_sha256'][name]:
        raise ValueError(f'Invoer gewijzigd: {name}')
    nodes, bars, _ = geometry(model_xml)
    segment_geometry(nodes, bars)
    for quantity in ('BendingMoment', 'ShearForce'):
        _, analysis = results(result_xml, nodes, bars, quantity=quantity)
        if analysis != ('1st order', 'Linear elastic', 'Mechanical'):
            raise ValueError(f'Afwijkende analyse voor {name}: {analysis}')


def plan(batch: Path) -> dict:
    manifest, _, _, statuses = load_batch(batch)
    complete, retry = [], []
    for row in statuses:
        name = row['Model']
        reason = 'Nog niet geslaagd.'
        if row['Status'] == 'geslaagd':
            try:
                if row['InputSHA256'] != manifest['input_sha256'][name]:
                    raise ValueError('Resultaat hoort bij andere invoer.')
                for path, key in ((batch / 'uitvoer/rww' / f'{name}.rww', 'RWWSHA256'),
                                  (batch / 'uitvoer/mechanics_xml' / f'{name}_mechanics.xml', 'MechanicsSHA256')):
                    if path.stat().st_size == 0 or sha256(path) != row[key]:
                        raise ValueError(f'Bestand is gewijzigd of leeg: {path.name}')
                validate_result(batch, name, batch / 'uitvoer/mechanics_xml' / f'{name}_mechanics.xml')
                complete.append(name)
                continue
            except (ValueError, OSError, KeyError, ET.ParseError) as error:
                reason = str(error)
        retry.append({'Model': name, 'Reason': reason})
    return {'Batch': str(batch.resolve()), 'Count': manifest['count'],
            'Success': complete, 'Retry': retry, 'Complete': len(complete) == manifest['count']}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest='command', required=True)
    new = subs.add_parser('nieuw')
    new.add_argument('--aantal', type=int, default=100)
    new.add_argument('--seed', type=int)
    new.add_argument('--batch', type=Path)
    check = subs.add_parser('plan')
    check.add_argument('--batch', required=True, type=Path)
    result = subs.add_parser('controleer-resultaat')
    result.add_argument('--batch', required=True, type=Path)
    result.add_argument('--model', required=True)
    result.add_argument('--bestand', required=True, type=Path)
    args = parser.parse_args()
    try:
        if args.command == 'nieuw':
            print(create_batch(args.aantal, args.seed, args.batch))
        elif args.command == 'plan':
            print(json.dumps(plan(args.batch)))
        else:
            validate_result(args.batch, args.model, args.bestand)
    except Exception as error:
        print(f'Fout: {error}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
