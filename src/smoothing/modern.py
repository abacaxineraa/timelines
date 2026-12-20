"""Refresh the offline atlas inputs from COW and World Development Indicators."""

import csv
from io import BytesIO, StringIO
from urllib.request import urlopen
from zipfile import ZipFile

from explorer import DATA


def download(url):
    with urlopen(url, timeout=90) as response:
        return ZipFile(BytesIO(response.read()))


def membership():
    archive = download('https://correlatesofwar.org/wp-content/uploads/States2024.zip')
    records = archive.read('States2024/statelist2024.csv').decode('utf-8-sig')
    result = {year: set() for year in range(1816, 2025)}
    for row in csv.DictReader(StringIO(records)):
        end = int(row['endyear']) + ((row['endmonth'], row['endday']) == ('12', '31'))
        for year in range(int(row['styear']), end):
            result[year].add(row['stateabb'])
    return result


def indicator(code):
    archive = download(f'https://api.worldbank.org/v2/en/indicator/{code}?downloadformat=csv')
    def table(prefix, skip=0):
        path = next(path for path in archive.namelist() if path.startswith(prefix))
        stream = StringIO(archive.read(path).decode('utf-8-sig'))
        for _ in range(skip):
            next(stream)
        return csv.DictReader(stream)

    regions = {row['Country Code']: row['Region'] for row in table('Metadata_Country_')
               if row['Region']}
    return {row['Country Code']: (row['Country Name'], regions[row['Country Code']], row)
            for row in table('API_', 4) if row['Country Code'] in regions}


GROUPS = {
    'North America': 'CAN USA MEX BLZ GTM SLV HND NIC CRI PAN CUB HTI DOM JAM BHS BRB DMA GRD LCA VCT ATG KNA TTO',
    'South America': 'BRA ARG CHL URY PRY BOL PER ECU COL VEN GUY SUR',
    'Europe': 'GBR IRL ISL NOR SWE FIN DNK NLD BEL LUX FRA ESP PRT AND MCO CHE LIE ITA SMR MLT DEU POL AUT HUN CZE SVK ROU BGR ALB GRC CYP',
    'Balkans': 'SVN HRV BIH MKD SRB MNE XKX',
    'Former USSR': 'RUS UKR BLR MDA EST LVA LTU ARM GEO AZE KAZ UZB TKM KGZ TJK',
    'North Africa and West Asia': 'MAR DZA TUN LBY EGY TUR IRN IRQ SYR LBN JOR ISR SAU YEM KWT BHR QAT ARE OMN',
    'West Africa': 'MRT MLI NER SEN GMB GNB GIN SLE LBR CIV GHA TGO BEN BFA NGA CPV',
    'Central Africa': 'TCD CMR CAF COD COG GAB GNQ STP AGO',
    'East Africa': 'SDN SSD ETH ERI DJI SOM KEN UGA TZA RWA BDI MDG COM MUS SYC',
    'Southern Africa': 'ZAF NAM BWA LSO SWZ ZWE ZMB MWI MOZ',
    'South Asia': 'AFG IND PAK BGD NPL BTN LKA MDV',
    'East Asia': 'CHN MNG PRK KOR JPN',
    'Southeast Asia': 'MMR THA KHM LAO VNM MYS SGP BRN PHL IDN TLS',
    'Oceania': 'AUS NZL PNG VUT SLB KIR TUV FJI TON NRU MHL PLW FSM WSM',
}

TRANSFERS = [
    (1991, 'USSR', GROUPS['Former USSR']),
    (1992, 'Yugoslavia', GROUPS['Balkans']),
    (2006, 'Serbia and Montenegro', 'SRB MNE XKX'),
    (2008, 'SRB', 'XKX'), (1993, 'Czechoslovakia', 'CZE SVK'),
    (2011, 'SDN', 'SSD'), (1993, 'ETH', 'ERI'), (1971, 'PAK', 'BGD'),
    (1965, 'MYS', 'SGP'), (1990, 'ZAF', 'NAM'), (1975, 'AUS', 'PNG'),
    (1962, 'FRA', 'DZA'), (1977, 'FRA', 'DJI'), (1975, 'FRA', 'COM'),
    (1974, 'PRT', 'GNB'), (1975, 'PRT', 'AGO MOZ CPV STP'),
    (1975, 'NLD', 'SUR'), (1962, 'BEL', 'RWA BDI'), (1968, 'ESP', 'GNQ'),
    (1961, 'GBR', 'SLE TZA'), (1962, 'GBR', 'JAM TTO UGA'), (1963, 'GBR', 'KEN'),
    (1964, 'GBR', 'ZMB MWI MLT'), (1965, 'GBR', 'GMB MDV'),
    (1966, 'GBR', 'BWA LSO GUY BRB'), (1968, 'GBR', 'SWZ MUS'),
    (1970, 'GBR', 'FJI'), (1973, 'GBR', 'BHS'), (1974, 'GBR', 'GRD'),
    (1976, 'GBR', 'SYC'), (1978, 'GBR', 'DMA SLB TUV'), (1979, 'GBR', 'LCA VCT KIR'),
    (1981, 'GBR', 'BLZ ATG'), (1983, 'GBR', 'KNA'), (1984, 'GBR', 'BRN'),
]


def owner(code, year):
    for until, predecessor, members in TRANSFERS:
        if year < until and code in members.split():
            return predecessor
    return code


def geographic_series(areas, people):
    codes = {code for members in GROUPS.values() for code in members.split()}
    url = 'https://ourworldindata.org/grapher/population.csv'
    with urlopen(url, timeout=90) as response:
        estimates = csv.DictReader(StringIO(response.read().decode('utf-8-sig')))
        records = [(row['Code'], int(row['Year']), int(row['Population']), '')
                   for row in estimates if row['Code'] in codes and -4000 <= int(row['Year']) < 1960]
    for code in sorted(codes):
        for year in range(1960, 2025):
            records.append((code, year, int(people[code][2][str(year)]), areas[code][2][str(year)]))
    with (DATA / 'geography.csv').open('w', encoding='utf-8', newline='') as stream:
        writer = csv.writer(stream, lineterminator='\n')
        writer.writerow(['code', 'year', 'population', 'surface_km2'])
        writer.writerows(sorted(records))


def build():
    states = membership()
    areas, people = indicator('AG.SRF.TOTL.K2'), indicator('SP.POP.TOTL')
    geographic_series(areas, people)
    regions = {code: group for group, members in GROUPS.items() for code in members.split()}
    if len(regions) != sum(len(members.split()) for members in GROUPS.values()):
        raise ValueError('Duplicate country in regional groups')
    sizes = {code: next(float(areas[code][2][str(year)]) for year in range(2024, 1960, -1)
                        if areas[code][2][str(year)]) for code in regions if code != 'XKX'}
    sizes['CAN'] = 9984670
    sizes['XKX'] = 10887
    sizes['SRB'] -= sizes['XKX']
    records = []
    for year, members in states.items():
        records.append([year, 'count', '', '', '', '', len(members)])
        if year < 1960:
            continue
        totals = {}
        for code, region in regions.items():
            key = owner(code, year)
            name = people[key][0] if key in people else key
            area, population = sizes[code], int(people[code][2][str(year)])
            if code == 'DEU' and year < 1990:
                totals['East Germany'] = [year, 'East Germany', 'East Germany', region, 108333, '', '']
                totals['West Germany'] = [year, 'West Germany', 'West Germany', region, area-108333, '', '']
                key = name = 'Germany (combined)'
                area = 0
            row = totals.setdefault(key, [year, key, name, regions.get(key, region), 0, 0, ''])
            row[4] += area
            row[5] += population
        if abs(sum(row[4] for row in totals.values()) - sum(sizes.values())) > 0.01:
            raise ValueError(f'Area mismatch in {year}')
        records.extend(totals.values())
    with (DATA / 'modern.csv').open('w', encoding='utf-8', newline='') as stream:
        writer = csv.writer(stream, lineterminator='\n')
        writer.writerow(['year', 'id', 'name', 'region', 'area_km2', 'population', 'states'])
        writer.writerows(records)


if __name__ == '__main__':
    build()