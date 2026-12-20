#!/usr/bin/env python3
"""Audit: for each lineage, list workbook bars (>= MINW columns wide, i.e. polities/periods not events)
whose name matches the lineage regex and overlaps its time span. Writes data/workbook_coverage.csv"""
import csv, re, sys
MINW = int(sys.argv[1]) if len(sys.argv) > 1 else 10
skip = {'PHILOSOPHY','THE ARTS','COMPOSERS','GREAT BOOKS','MATHEMATICS AND SCIENCE','18-20 CENT. SCIENCE','WARS AND BATTLES',
        'OTHER EVENTS','SEVEN WONDERS','ESOTERIC TRADITIONS','JUDAISM, ISLAM & SIKHISM','HINDUISM','BUDDHISM'}
bars = [b for b in csv.DictReader(open('data/bars.csv')) if b['section'] not in skip
        and not b['section'].startswith(('RELIGION','EARLY HERESIES')) and int(b['col_end'])-int(b['col_start']) >= MINW]
import os
kf = {}; LIN = list(csv.DictReader(open('data/lineages.csv')))
for r in csv.DictReader(open('data/area_keyframes.csv')): kf.setdefault(r['id'], []).append(float(r['year']))
if os.path.exists('data/lineages_extra.csv'):          # extra polities found in Cliopatria + workbook
    LIN += list(csv.DictReader(open('data/lineages_extra.csv')))
    for r in csv.DictReader(open('data/area_keyframes_extra.csv')): kf.setdefault(r['id'], []).append(float(r['year']))
rows = []
for l in LIN:
    rx = re.compile(l['workbook_regex'], re.I); a, b = min(kf[l['id']]), max(kf[l['id']])
    m = [x for x in bars if rx.search(x['name']) and int(x['end_year']) >= a and int(x['start_year']) <= b]
    names = sorted({x['name'][:50] for x in m})
    rows.append([l['id'], l['label'], len(m), ' | '.join(names[:6])])
with open('data/workbook_coverage.csv', 'w', newline='', encoding='utf-8') as f:
    w = csv.writer(f); w.writerow(['id','label','matching_bars','examples']); w.writerows(rows)
zero = [r[0] for r in rows if r[2] == 0]
print('lineages:', len(rows), '| with >=1 workbook polity bar:', len(rows)-len(zero), '| none:', zero)
for r in rows: print(f"{r[0]:20s} {r[2]:3d}  {r[3][:110]}")
