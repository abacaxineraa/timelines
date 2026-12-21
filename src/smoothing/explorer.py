"""Build an offline timeline from the project's territory and population data."""

import base64
import csv
import json
from pathlib import Path

if __package__:
    from .atlas_data import load_atlas_data
else:
    from atlas_data import load_atlas_data


ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / 'data/csv_data'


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


def build_explorer(target: Path = ROOT / 'output/explorer.html') -> Path:
    years, series = territory()
    historical_groups = {row['id']: row['group'] for suffix in ('', '_extra')
                         for row in rows(DATA / f'lineages{suffix}.csv')}
    atlas = load_atlas_data(DATA)
    atlas_payload = {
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
            ('/*CONDENSED_FONT*/', 'roboto-condensed-latin-wght.woff2')):
        encoded = base64.b64encode((fonts / filename).read_bytes()).decode('ascii')
        template = template.replace(placeholder, encoded)
    for placeholder, filename in (
            ('/*BODONI_LICENSE*/', 'OFL-Bodoni-Moda.txt'),
            ('/*CONDENSED_LICENSE*/', 'OFL-Roboto-Condensed.txt')):
        license_text = (fonts / filename).read_text(encoding='utf-8')
        template = template.replace(placeholder, json.dumps(license_text))
    target = Path(target)
    target.write_text(template.replace('/*DATA*/', payload), encoding='utf-8')
    return target


if __name__ == '__main__':
    target = build_explorer()
    print(target)