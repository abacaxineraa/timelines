"""Build an offline timeline from the project's territory and population data."""

import base64
import csv
import gzip
import hashlib
import json
from pathlib import Path

if __package__:
    from .atlas_data import load_atlas_data
    from .cliopatria import load_cliopatria
else:
    from atlas_data import load_atlas_data
    from cliopatria import load_cliopatria


ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / 'data/csv_data'
CLIOPATRIA = ROOT / 'data/cliopatria_data.geojson'
CLIOPATRIA_ALTERNATE = ROOT / 'data/cliopatria.geojson'


def rows(path):
    with path.open(encoding='utf-8-sig', newline='') as stream:
        yield from csv.DictReader(stream)


def compact(value):
    value = float(f'{value:.5g}')
    return int(value) if value.is_integer() else value


def territory():
    names = {row['id']: row['label'] for suffix in ('', '_extra')
             for row in rows(DATA / f'lineages{suffix}.csv')}
    samples = list(rows(ROOT / 'output/csv/extended_area_stretched_time_series.csv'))
    years = [int(row['year']) for row in samples]
    series = {key: [names[key], [compact(float(row[key])) for row in samples]]
              for key in samples[0] if key in names}
    return years, series


def population(series):
    snapshots = {}
    for row in rows(DATA / 'population_snapshots.csv'):
        year, key = int(row['year']), row['id']
        entries = snapshots.setdefault(year, {})
        low, high = float(row['low_millions']), float(row['high_millions'])
        if key not in series or key in entries or not 0 < low <= high:
            raise ValueError(f'Invalid population entry: {row}')
        entries[key] = [row['label'], low, high]
    return snapshots


def modern():
    years = list(range(1960, 2025))
    areas, people, groups, counts = {}, {}, {}, {}
    for row in rows(DATA / 'modern.csv'):
        year, key = int(row['year']), row['id']
        if key == 'count':
            counts[year] = int(row['states'])
            continue
        groups[key] = row['region']
        for column, series in [('area_km2', areas), ('population', people)]:
            value = float(row[column] or 0)
            if value:
                entry = series.setdefault(key, [row['name'], [0] * len(years)])
                entry[1][year-years[0]] = compact(value / 1_000_000)
    def by_region(series):
        return {key: series[key] for key in sorted(series, key=groups.get)}

    return years, by_region(areas), by_region(people), groups, counts


def cliopatria_allocations(source):
    cache_path = source.with_suffix('.allocations.json.gz')
    instruction = (f'Cliopatria allocation cache is missing or stale. Run '
                   f'python -m src.smoothing.cliopatria_overlap "{source}" "{cache_path}"')
    if not cache_path.exists():
        raise ValueError(instruction)
    digest = hashlib.sha256()
    with source.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(chunk)
    try:
        with gzip.open(cache_path, 'rt', encoding='utf-8') as stream:
            cache = json.load(stream)
    except (OSError, EOFError, json.JSONDecodeError) as error:
        raise ValueError(instruction) from error
    if (not isinstance(cache, dict) or cache.get('version') != 1
            or cache.get('sourceSha256') != digest.hexdigest()
            or not isinstance(cache.get('individual'), dict)
            or not isinstance(cache.get('memberships'), dict)):
        raise ValueError(instruction)
    return cache


def build_explorer(target: Path = ROOT / 'output/explorer.html') -> Path:
    years, series = territory()
    historical_groups = {row['id']: row['group'] for suffix in ('', '_extra')
                         for row in rows(DATA / f'lineages{suffix}.csv')}
    atlas = load_atlas_data(DATA)
    cliopatria_regions = {}
    cliopatria_path = CLIOPATRIA if CLIOPATRIA.exists() else CLIOPATRIA_ALTERNATE
    allocations = cliopatria_allocations(cliopatria_path) if cliopatria_path.exists() else None
    atlas_payload = {
        'cliopatria': load_cliopatria(cliopatria_path, region_assignments=cliopatria_regions) if cliopatria_path.exists() else None,
        'cliopatriaIndividual': allocations['individual'] if allocations else None,
        'cliopatriaMemberships': allocations['memberships'] if allocations else None,
        'cliopatriaRegions': cliopatria_regions,
        'events': [{
            'id': event.id,
            'layer': event.layer,
            'label': event.label,
            'startYear': event.start_year,
            'endYear': event.end_year,
            'regionGroup': event.region_group,
            'sourceSections': event.source_sections,
            'sourceCells': event.source_cells,
        } for event in atlas.events],
        'periodNames': [{
            'lineageId': name.lineage_id,
            'label': name.label,
            'startYear': name.start_year,
            'endYear': name.end_year,
            'sourceCells': name.source_cells,
        } for name in atlas.period_names],
    }
    payload = json.dumps([years, series, population(series), historical_groups, *modern(), atlas_payload],
                         separators=(',', ':'),
                         allow_nan=False).replace('<', r'\u003c')
    template = Path(__file__).with_suffix('.html').read_text(encoding='utf-8')
    fonts = Path(__file__).with_name('fonts')
    for placeholder, filename in (
            ('/*FONT*/', 'source-sans-3-latin-wght.woff2'),
            ('/*BODONI_FONT*/', 'bodoni-moda-latin-wght.woff2'),
            ('/*CINZEL_FONT*/', 'cinzel-variable.ttf'),
            ('/*CONDENSED_FONT*/', 'roboto-condensed-latin-wght.woff2')):
        encoded = base64.b64encode((fonts / filename).read_bytes()).decode('ascii')
        template = template.replace(placeholder, encoded)
    for placeholder, filename in (
            ('/*BODONI_LICENSE*/', 'OFL-Bodoni-Moda.txt'),
            ('/*CINZEL_LICENSE*/', 'OFL-Cinzel.txt'),
            ('/*CONDENSED_LICENSE*/', 'OFL-Roboto-Condensed.txt')):
        license_text = (fonts / filename).read_text(encoding='utf-8')
        template = template.replace(placeholder, json.dumps(license_text))
    target = Path(target)
    target.write_text(template.replace('/*DATA*/', payload), encoding='utf-8')
    return target


if __name__ == '__main__':
    target = build_explorer()
    print(target)