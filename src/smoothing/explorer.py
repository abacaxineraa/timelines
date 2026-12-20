"""Build an offline timeline from the project's territory and population data."""

import base64
import csv
import json
from pathlib import Path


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


if __name__ == '__main__':
    years, series = territory()
    historical_groups = {row['id']: row['group'] for suffix in ('', '_extra')
                         for row in rows(DATA / f'lineages{suffix}.csv')}
    payload = json.dumps([years, series, population(series), historical_groups, *modern()], separators=(',', ':'),
                         allow_nan=False).replace('<', r'\u003c')
    template = Path(__file__).with_suffix('.html').read_text(encoding='utf-8')
    font = Path(__file__).with_name('fonts') / 'source-sans-3-latin-wght.woff2'
    template = template.replace('/*FONT*/', base64.b64encode(font.read_bytes()).decode('ascii'))
    target = ROOT / 'output/explorer.html'
    target.write_text(template.replace('/*DATA*/', payload), encoding='utf-8')
    print(target)