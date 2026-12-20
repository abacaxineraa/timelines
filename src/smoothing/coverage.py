"""Generate disjoint territory estimates from Cliopatria and Natural Earth."""

import csv
import json
from collections import defaultdict
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import urlretrieve
from zipfile import ZipFile

import ijson
import numpy as np
from rasterio.features import rasterize
from rasterio.transform import from_origin
from shapely.geometry import shape

from explorer import DATA


ARCHIVE = 'https://raw.githubusercontent.com/Seshat-Global-History-Databank/cliopatria/main/cliopatria.geojson.zip'
MAP = 'https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_50m_admin_0_countries.geojson'
CONTINENTS = ['Africa', 'Asia', 'Europe', 'North America', 'South America', 'Oceania']
SCALE = 10
WIDTH = 360*SCALE
HEIGHT = 180*SCALE


def cells(geometry):
    west, south, east, north = shape(geometry).bounds
    left = max(0, int((west+180)*SCALE))
    top = max(0, int((90-north)*SCALE))
    width = min(WIDTH, int((east+180)*SCALE)+1)-left
    height = min(HEIGHT, int((90-south)*SCALE)+1)-top
    transform = from_origin(left/SCALE-180, 90-top/SCALE, 1/SCALE, 1/SCALE)
    mask = rasterize([geometry], out_shape=(height, width), transform=transform, dtype='uint8')
    vertical, horizontal = np.nonzero(mask)
    return ((vertical+top)*WIDTH+horizontal+left).astype('int32')


def build(archive, boundaries):
    land = np.zeros(WIDTH*HEIGHT, dtype='uint8')
    for feature in json.loads(Path(boundaries).read_text())['features']:
        continent = feature['properties']['CONTINENT']
        if continent in CONTINENTS:
            land[cells(feature['geometry'])] = CONTINENTS.index(continent)+1
    latitude = np.deg2rad(np.linspace(90, -90, HEIGHT+1))
    weights = -np.diff(np.sin(latitude))*6371.0088**2*2*np.pi/WIDTH
    totals = np.bincount(land, weights=np.repeat(weights, WIDTH))
    events = defaultdict(list)
    names = ['']
    identifiers = {}
    with ZipFile(archive).open('cliopatria.geojson') as stream:
        for index, feature in enumerate(ijson.items(stream, 'features.item', use_float=True)):
            props = feature['properties']
            if props['Type'] != 'POLITY' or not feature['geometry']:
                continue
            name = props['Name'].strip('()')
            code = props['Wikidata'] or name
            if code in ('Q155', 'Q217230'):
                code, name = 'Q155', 'Brazil'
            if code in ('Q15180', 'Q236036'):
                code, name = 'Q15180', 'USSR'
            if code not in identifiers:
                identifiers[code] = len(names)
                names.append(name)
            else:
                names[identifiers[code]] = name
            pixels = cells(feature['geometry'])
            pixels = pixels[land[pixels]>0]
            if pixels.size:
                events[int(props['FromYear'])].append((index, (identifiers[code], pixels)))
                events[int(props['ToYear'])+1].append((index, None))
    codes = [''] + list(identifiers)
    active, previous = {}, {}
    owner = np.zeros_like(land, dtype='int32')
    records = []
    for year in sorted(events):
        for index, record in events.pop(year):
            if record is None:
                active.pop(index, None)
            else:
                active[index] = record
        owner.fill(0)
        for identity, pixels in sorted(active.values(), key=lambda item: -item[1].size):
            owner[pixels] = identity
        occupied = np.flatnonzero(owner)
        values = np.bincount(owner[occupied]*10+land[occupied], weights=weights[occupied//WIDTH])
        current = {key: round(values[key]) for key in np.flatnonzero(values)}
        for key in current.keys() | previous.keys():
            if current.get(key, 0) != previous.get(key, 0):
                identity, region = divmod(key, 10)
                records.append((year, codes[identity], names[identity], CONTINENTS[region-1], current.get(key, 0)))
        previous = current
    with (DATA / 'coverage.csv').open('w', newline='', encoding='utf-8') as stream:
        writer = csv.writer(stream, lineterminator='\n')
        writer.writerow(['year', 'id', 'name', 'continent', 'km2'])
        for index, continent in enumerate(CONTINENTS, 1):
            writer.writerow([-3400, 'land', 'Land', continent, round(totals[index])])
        writer.writerows(records)


if __name__ == '__main__':
    with TemporaryDirectory() as folder:
        build(urlretrieve(ARCHIVE, Path(folder)/'history.zip')[0],
              urlretrieve(MAP, Path(folder)/'land.geojson')[0])