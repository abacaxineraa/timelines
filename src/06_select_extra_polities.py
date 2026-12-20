#!/usr/bin/env python3
"""Select additional polities from Cliopatria that (a) are named in the workbook (word match + overlapping dates),
(b) are not already represented by a curated lineage (EXCLUDE), (c) are not modern/regime duplicates, (d) are big enough.
Writes data/lineages_extra.csv and data/area_keyframes_extra.csv  (same schema as the curated files).
usage: python3 06_select_extra_polities.py [min_peak_Mkm2=0.5] [--list]"""
import csv, re, sys, unicodedata, collections
MINPEAK = float(next((a for a in sys.argv[1:] if not a.startswith('-')), 0.5)); LISTONLY = '--list' in sys.argv
def norm(s):
    s = unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode().lower()
    return re.sub(r'[^a-z0-9 ]+', ' ', s)
GEN = set("civilization civilisation empire kingdom kingdoms dynasty state states city sultanate caliphate khanate khaganate republic the of and early late first second third i ii iii iv v era period confederacy confederation federation union principality duchy county emirate commonwealth great new old holy north south east west eastern western northern southern upper lower central people peoples".split())
# already represented by curated lineages (see data/lineages.csv) or by the modern-state aggregates
EXCLUDE = re.compile(r"Mongol|Yuan|Horde|Chagatai|Khalkha|T[uü]med|Oirat|Moghul|Nogai|G[oö]kt[uü]rk|Turkic|T[uü]rgesh|Uyghur|Xiongnu|Xianbei|Kushan|Samanid|Ghaznavid|Seljuk|Khwarez|Ilkhan|Timurid|Safavid|Afshar|Qajar|Zand|Pahlavi|Iran|Persia|Achaemenid|Median|Macedon|Seleucid|Parthia|Sasan|Rashidun|Umayyad|Abbasid|Fatimid|Ayyubid|Mamluk|C[oó]rdoba|Almoravid|Almohad|Delhi|Tughlaq|Khalji|Maurya|Gupta|Mughal|Maratha|Xia|Shang|Zhou|Qin|Han Dynasty|Xin Dynasty|Jin|Wei|Wu|Shu|Song|Liao|Sui|Tang|Tibetan Empire|Ming|Qing|China|Kuomintang|Japan|Khmer|Srivijaya|Carthag|Roman|Byzantine|Frank|Holy Roman|Carolingian|Merovingian|Kiev|Poland|Polish|Lithuan|Swed|Dan(ish|mark)|Habsburg|Austri|France|French|German|Ital|Belg|Dutch|Netherlands|Spain|Spanish|Iberian|Portug|Brit|Russia|Soviet|USSR|Ottoman|Turk|Aztec|Inca|United States|Canada|Australia|Brazil|Mexic|Akkad|Ur III|Babylon|Assyri|Hittite|Mitanni|Egypt|Ptolem|Aksum|Mali|Songhai|Oyo|Sokoto|Zulu|Ashanti|Asante|Kingdom of Kush|Kush")
# named explicitly by the user / culturally central: allowed down to 0.15 M km2
PRIORITY = re.compile(r"Maya|Indus|Athen|Sparta|Greek|Thebes|Boeotia|Korea|Joseon|Goryeo|Silla|Baekje|Goguryeo|Gaya|Vietnam|Dai Viet|Champa|Ethiop|Castile|Aragon|Navarre|Le[oó]n|Asturias|Granada|Sibir|Sakha|Teotihuac|Olmec|Tiwanaku|Wari|Chim|Kongo|Benin|Zimbabwe|Kanem|Ghana|Nubia|Makuria|Etrusc|Phoeni|Urartu|Elam|Lyd|Phryg|Israel|Judah|Armenia|Georgia|Bosporan|Dacia|Thrace|Gaul|Wessex|England|Scotland|Ireland|Bulgaria|Serbia|Hungary|Bohemia|Burgundy|Venice|Genoa|Papal|Sicily|Lombard|Vandal|Mapuche|Haudenosaunee|Cahokia|Pueblo|Ryukyu|Kamakura|Ashikaga|Heian|Nara|Asuka|Yamato|Kofun|Ayutthaya|Sukhothai|Pagan|Bagan|Pyu|Mon|Lan Xang|Funan|Chenla|Dvaravati|Brunei|Ternate|Aceh|Mataram|Malacca")
# false word-matches found by review
BLOCK = {"Tibetans","Kingdom of Armenia","Kingdom of England","Commonwealth of England","Sultanate of Brunei","Kingdom of Castile","Kingdom of Lower Burgundy","Lower Burgundy","Upper Burgundy","Principality of Hungary","Old Great Bulgaria","Vandal Kingdom","Lombards","Sur Empire", "Chen Dynasty", "Chu", "Denmark-Norway", "House of Oldenburg", "Grand Principality of Moscow", "Kalmar Union",
         "Emirate of Diriyah", "Palmyrene Empire", "Gallic Empire"}   # Diriyah/Palmyra/Gallic: break-away regions of covered entities
ALIAS = {"Mayan City-States": r"\bMaya", "Indus Valley Civilization": r"Indus", "Greek City-States": r"Greece|Greek|Athens|Sparta|Hellen|Classical|Archaic",
         "Kingdom of Castile": r"Castil", "Crown of Castile": r"Castil", "Crown of Aragon": r"Aragon", "Kingdom of León": r"\bLe[oó]n\b|Asturias",
         "Kingdom of Navarre": r"Navarr", "Emirate of Granada": r"Granada|Nasrid", "Sakha - Early": r"Sakha|Yakut"}
CAP_END = 1850      # new entities are zeroed after this year: later periods are covered by the curated empires / modern aggregates
STRIP = re.compile(r"^\(")          # '(Parent Composite)' rows duplicate their components
skip = {'PHILOSOPHY','THE ARTS','COMPOSERS','GREAT BOOKS','MATHEMATICS AND SCIENCE','18-20 CENT. SCIENCE','WARS AND BATTLES','OTHER EVENTS','SEVEN WONDERS','ESOTERIC TRADITIONS','JUDAISM, ISLAM & SIKHISM','HINDUISM','BUDDHISM'}
bars = [b for b in csv.DictReader(open('data/bars.csv')) if b['section'] not in skip and not b['section'].startswith(('RELIGION','EARLY HERESIES'))
        and int(b['col_end']) - int(b['col_start']) >= 10]
for b in bars:
    b['_t'] = {t for t in norm(b['name']).split() if t not in GEN and len(t) >= 3 and not t.isdigit()}; b['_a'] = int(b['start_year']); b['_b'] = int(b['end_year'])
SEC2GROUP = {'EGYPT':'Egypt & Africa','AFRICA':'Egypt & Africa','MESOPOTAMIA & LEVANT':'Mesopotamia & Levant','ARABIAN PENINSULA':'Mesopotamia & Levant',
  'ANATOLIA & TURKEY':'Mesopotamia & Levant','CENTRAL ASIA':'Iran & Central Asia','WEST ASIA':'Iran & Central Asia','ROME AND PERSIA':'Rome, Greece & Mediterranean',
  'SOUTH ASIA':'India','INDIA':'India','CHINA':'China & East Asia','EAST ASIA':'China & East Asia','SOUTHEAST ASIA':'Southeast Asia','MESOAMERICA':'Americas',
  'SOUTH AMERICA':'Americas','USA':'Americas','CANADA':'Americas','EASTERN EUROPE':'Russia','NORTHERN EUROPE':'Europe','SOUTHERN EUROPE':'Europe','FRANCE':'Europe',
  'WESTERN EUROPE':'Europe','EUROPEAN MONARCHIES':'Europe','UK & IRELAND':'Europe','AUSTRALIA':'Americas'}
rows = list(csv.DictReader(open('data/cliopatria_props.csv', encoding='utf-8')))
by = collections.defaultdict(list)
for r in rows:
    if r['Type'] == 'POLITY': by[r['Name']].append(r)
out = []
for name, rs in by.items():
    pk = max(float(r['Area']) for r in rs) / 1e6; a0 = min(int(r['FromYear']) for r in rs); b0 = max(int(r['ToYear']) for r in rs)
    if (pk < MINPEAK and not (PRIORITY.search(name) and pk >= 0.15)) or STRIP.match(name) or EXCLUDE.search(name) or name in BLOCK or a0 >= 1750: continue
    if name in ALIAS: rx = re.compile(ALIAS[name], re.I)
    ct = {t for t in norm(re.sub(r'\(.*?\)', '', name)).split() if t not in GEN and len(t) >= 3}
    if not ct and name not in ALIAS: continue
    def _ok(b):
        if not (b['_b'] >= a0 - 50 and b['_a'] <= b0 + 50): return False
        if name in ALIAS: return bool(rx.search(b['name']))
        return all(t in b['_t'] or any(x.startswith(t) or (len(x) >= 4 and t.startswith(x)) for x in b['_t']) for t in ct)
    hits = [b for b in bars if _ok(b)]
    if not hits: continue
    best = min(hits, key=lambda b: len(b['_t'] - ct) + 0.0001 * len(b['name']))
    out.append((pk, name, a0, b0, best['name'][:40], best['section'], len(hits), rs, best))
out.sort(reverse=True)
print(len(out), 'candidates >=', MINPEAK)
if LISTONLY:
    for o in out: print(f"{o[0]:5.2f} {o[1][:38]:38s} {o[2]:6d}..{o[3]:5d} <- {o[4]:40s} [{o[5][:14]}] n={o[6]}")
    sys.exit()


# ---------------------------------------------------------------- write extra tables
def slug(n): return "c_" + re.sub(r"[^a-z0-9]+", "_", norm(n)).strip("_")
L, K, unmapped = [], [], set()
for pk, name, a0, b0, bn, sec, n, rs, best in out:
    recs = sorted(rs, key=lambda r: int(r['FromYear']))
    pts = []
    for r in recs:
        f, t, a = int(r['FromYear']), int(r['ToYear']), round(float(r['Area']) / 1e6, 4)
        if f > CAP_END: continue
        t = min(t, CAP_END)
        if pts and f - pts[-1][0] > 1 + (pts[-1][0] != pts[-1][0]) and f - pts[-1][0] > 1 and pts[-1][1] != 0: pts += [(pts[-1][0] + 1, 0.0), (f - 1, 0.0)]
        pts += [(f, a), (t, a)]
    if not pts: continue
    pts.append((pts[-1][0] + 1, 0.0))
    ded = []
    for p in pts:                              # drop interior points that lie on a flat run
        if len(ded) >= 2 and ded[-1][1] == p[1] == ded[-2][1]: ded[-1] = p
        else: ded.append(p)
    g = SEC2GROUP.get(best['section'])
    if g is None: unmapped.add(best['section']); g = "Europe"
    label = re.sub(r"\s+", " ", re.sub(r"\(.*?\)", "", name)).strip()
    peak = max(a for _, a in ded)
    L.append([slug(name), label, g, re.escape(best['name'][:28]), f"Cliopatria v0.2 (Seshat Global History Databank), polygon area; workbook bar: {best['name'][:40]}", "M"] )
    K += [[slug(name), y, a] for y, a in ded]
with open("data/lineages_extra.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f); w.writerow(["id","label","group","workbook_regex","source","confidence"]); w.writerows(L)
with open("data/area_keyframes_extra.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f); w.writerow(["id","year","area_mkm2"]); w.writerows(K)
print("wrote", len(L), "extra lineages;", len(K), "keyframes; unmapped sections:", unmapped)
