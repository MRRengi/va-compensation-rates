"""Run: python -m unittest discover -s tests

Reads the saved sources again with a second, separately written parser and compares every cell with data/, then checks
the sources against each other: VA's pages, the Internet Archive copies, VA's and SSA's Federal Register notices, SSA's
COLA list and the acts.
"""
import csv, gzip, hashlib, json, pathlib, re, sys, unittest
from decimal import Decimal, ROUND_DOWN, ROUND_UP
from html.parser import HTMLParser

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))
import check as C
import rules as R

DATA, SRC = ROOT / 'data', ROOT / 'source'
DATES = [f'{y}-12-01' for y in range(2017, 2027)]


def rows(path):
    with path.open(encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f))


def page_text(path):
    raw = path.read_bytes()
    return (gzip.decompress(raw) if raw[:2] == b'\x1f\x8b' else raw).decode('utf-8', 'replace')


class Cells(HTMLParser):
    """Second parser: collects the text of every table cell, row by row, with html.parser instead of regular expressions."""

    ROW = {'tr', 'va-table-row'}
    CELL = {'td', 'th'}

    def __init__(self):
        super().__init__()
        self.rows, self.row, self.buf, self.depth, self.in_va_row = [], None, None, 0, False

    def handle_starttag(self, tag, attrs):
        if tag in self.ROW:
            self.row, self.in_va_row = [], tag == 'va-table-row'
        elif self.row is not None and self.buf is None and (tag in self.CELL or (self.in_va_row and tag == 'span')):
            self.buf, self.depth = [], 0
        elif self.buf is not None and tag == 'span':
            self.depth += 1

    def handle_endtag(self, tag):
        if self.buf is not None and (tag in self.CELL or tag == 'span'):
            if tag == 'span' and self.depth:
                self.depth -= 1
                return
            cell = ' '.join(''.join(self.buf).replace('﻿', ' ').split())
            if cell:
                self.row.append(cell)
            self.buf = None
        elif tag in self.ROW and self.row is not None:
            if self.row:
                self.rows.append(self.row)
            self.row = None

    def handle_data(self, data):
        if self.buf is not None:
            self.buf.append(data)


def household(label):
    """(children, spouse, parents, add-on) from VA's row label, worked out word by word."""
    s = label.lower()
    if 'aid and attendance' in s:
        return 'spouse_aid_and_attendance'
    if 'additional child' in s:
        return 'each_additional_child_over_18_in_school' if 'over age 18' in s else 'each_additional_child_under_18'
    child = re.search(r'\b1 child\b|with child\b', s) is not None   # not "(no parents or children)"
    spouse = 'spouse' in s and 'no spouse' not in s
    parents = 2 if '2 parents' in s else 1 if '1 parent' in s else 0
    if not s.startswith(('veteran', 'with')):
        return None
    name = '1_child' if child else ''
    if child and spouse:
        name += '_spouse' if parents else '_and_spouse'
    elif spouse:
        name = 'spouse'
    if parents:
        p = f'{parents}_parent' + ('s' if parents == 2 else '')
        name = f'{name}_and_{p}' if name else p
    return name or 'veteran_alone'


def second_parse(path):
    p = Cells()
    p.feed(page_text(path))
    out, ratings = {}, None
    for row in p.rows:
        is_money = [re.fullmatch(r'\$?[\d,]+\.\d\d', c) is not None for c in row]
        if row[0].lower().startswith(('disability rating', 'dependent status')) and not any(is_money):
            head = row
            if row[0].lower().startswith('dependent status'):
                ratings = [int(re.match(r'(\d+)%', h).group(1)) for h in row[1:]]
            continue
        row = [c for c in row if c not in head]
        if re.fullmatch(r'\d+%', row[0]):
            out[(row[0][:-1], 'veteran_alone')] = Decimal(row[1].replace('$', '').replace(',', ''))
            continue
        name = household(row[0])
        if name is None:
            continue
        for r, v in zip(ratings, row[1:]):
            out[(str(r), name)] = Decimal(v.replace('$', '').replace(',', ''))
    return out


class DataFiles(unittest.TestCase):
    def test_every_cell_equals_a_second_reading_of_the_saved_page(self):
        for d in DATES:
            want = second_parse(SRC / 'va' / 'live' / f'{d}.html')
            got = {(r['rating'], r['dependents']): Decimal(r['monthly_usd']) for r in rows(DATA / f'{d}.csv')}
            self.assertEqual(len(got), 122, d)
            self.assertEqual(got, want, d)

    def test_internet_archive_copies_show_the_same_tables(self):
        """Every copy shows the table in data/, except a cell VA corrected later: copies from before show the old amount."""
        fixed = rows(ROOT / 'errors' / 'corrected.csv')
        copies = 0
        for path in sorted((SRC / 'va' / 'archive').iterdir()):
            d = path.name[:10]
            ts = re.search(r'-(\d{14})\.html', path.name).group(1)
            got = {(r['rating'], r['dependents']): Decimal(r['monthly_usd']) for r in rows(DATA / f'{d}.csv')}
            for f in fixed:
                if f['effective_date'] == d and f'/web/{ts}/' in f['seen_before']:
                    got[(f['rating'], f['dependents'])] = Decimal(f['va_printed'])
            self.assertEqual(second_parse(path), got, path.name)
            copies += 1
        self.assertGreaterEqual(copies, 20)

    def test_json_csv_and_combined_files_agree(self):
        combined = rows(DATA / 'all.csv')
        alljson = json.loads((DATA / 'all.json').read_text(encoding='utf-8'))
        self.assertEqual(len(combined), 1220)
        self.assertEqual(sorted(alljson), DATES)
        for d in DATES:
            one = rows(DATA / f'{d}.csv')
            self.assertEqual(one, [r for r in combined if r['effective_date'] == d])
            j = json.loads((DATA / f'{d}.json').read_text(encoding='utf-8'))
            self.assertEqual(j, alljson[d])
            self.assertEqual(j['rate_year'], int(d[:4]) + 1)
            for r in one:
                part = j['rates'] if r['kind'] == 'rate' else j['add_ons']
                self.assertEqual(Decimal(str(part[r['rating']][r['dependents']])), Decimal(r['monthly_usd']))

    def test_consistent_column_differs_only_in_listed_errors(self):
        errs = {(e['effective_date'], e['rating'], e['dependents']): e for e in rows(ROOT / 'errors' / 'errors.csv')}
        for r in rows(DATA / 'all.csv'):
            key = (r['effective_date'], r['rating'], r['dependents'])
            if key in errs:
                self.assertEqual(r['monthly_usd'], errs[key]['va_prints'])
                self.assertEqual(r['consistent_usd'], errs[key]['rule_gives'])
            else:
                self.assertEqual(r['monthly_usd'], r['consistent_usd'], key)

    def test_saved_sources_match_their_hashes(self):
        manifest = json.loads((SRC / 'sources.json').read_text(encoding='utf-8'))
        for rel, meta in manifest.items():
            self.assertEqual(hashlib.sha256((SRC / rel).read_bytes()).hexdigest(), meta['sha256'], rel)
        on_disk = {p.relative_to(SRC).as_posix() for p in SRC.rglob('*') if p.is_file() and p.name != 'sources.json'}
        self.assertEqual(on_disk, set(manifest))
        listed = {r['saved_copy'] for r in rows(ROOT / 'sources.csv')}
        self.assertEqual(listed, {'source/' + k for k in manifest})

    def test_readme_examples(self):
        readme = (ROOT / 'README.md').read_text(encoding='utf-8')
        r = next(r for r in rows(DATA / '2026-12-01.csv') if r['rating'] == '70' and r['dependents'] == 'spouse')
        self.assertIn(f"# '{r['monthly_usd']}'", readme)
        self.assertIn(f"spouse;   // {r['monthly_usd']}", readme)
        for e in rows(ROOT / 'errors' / 'errors.csv'):
            self.assertIn(f"{float(e['va_prints']):,.2f} | {float(e['rule_gives']):,.2f} |", readme)


class Sources(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.S = C.load_sources()

    def test_cola_matches_ssa_notice_ssa_list_and_va_notice(self):
        cola = rows(DATA / 'cola.csv')
        self.assertEqual([r['cola_percent'] for r in cola], ['2.0', '2.8', '1.6', '1.3', '5.9', '8.7', '3.2', '2.5', '2.8', '3.6'])
        for r in cola:
            self.assertEqual(r['cola_percent'], r['ssa_cola_list_percent'], r['effective_date'])

    def test_va_notice_amounts_equal_va_table(self):
        n = 0
        for d, notice in self.S['va_notices'].items():
            if d in self.S['tables']:
                c = R.components(self.S['tables'][d])
                self.assertEqual({k: c[k] for k in 'ABCKDEF'}, {k: notice[k] for k in 'ABCKDEF'}, d)
                self.assertEqual(c['1114'], notice['1114'], d)
                n += 1
        self.assertEqual(n, 8)

    def test_rounding_rule_nearest_cent(self):
        """Each VA notice follows from the one before: raise by the COLA, round to the nearest cent. Rounding down or up
        instead misses some amount every year."""
        notices = self.S['va_notices']
        pairs = 0
        for d in sorted(notices):
            p = C.prev(d)
            if p not in notices:
                continue
            pct = self.S['cola'][d]['pct']
            self.assertEqual(R.raise_by(notices[p], pct), notices[d], d)
            k = 1 + pct / 100
            for mode in (ROUND_DOWN, ROUND_UP):
                other = [(notices[p][x] * k).quantize(Decimal('0.01'), rounding=mode) for x in 'ABCKDEF']
                self.assertNotEqual(other, [notices[d][x] for x in 'ABCKDEF'], (d, mode))
            pairs += 1
        self.assertEqual(pairs, 7)

    def test_both_checks_find_the_same_eight_cells_and_nothing_else(self):
        res = C.run(self.S)
        self.assertEqual(res['unexplained'], [])
        found = {(e['effective_date'], e['rating'], e['key'], e['printed'], e['own_rule'], e['cola_rule']) for e in res['errors']}
        D = Decimal
        # the eight cells vetkept.com documents (tools/data/va-rate-corrections.json there), as published and corrected
        self.assertEqual(found, {
            ('2018-12-01', '80', 'child1p', D('1940.69'), D('1831.69'), D('1831.69')),
            ('2018-12-01', '90', 'child1p', D('2181.62'), D('2058.62'), D('2058.62')),
            ('2018-12-01', '100', 'child1p', D('3444.70'), D('3307.91'), D('3307.91')),
            ('2018-12-01', '80', 'child2p', D('1849.69'), D('1940.69'), D('1940.69')),
            ('2018-12-01', '90', 'child2p', D('2079.62'), D('2181.62'), D('2181.62')),
            ('2018-12-01', '100', 'child2p', D('3330.71'), D('3444.70'), D('3444.70')),
            ('2020-12-01', '80', 'spouse2p', D('2043.45'), D('2043.35'), D('2043.35')),
            ('2022-12-01', '80', 'spouse2p', D('2353.15'), D('2352.15'), D('2352.15')),
        })

    def test_shifted_rows_of_the_2019_table(self):
        t = {(r['rating'], r['dependents']): r for r in rows(DATA / '2018-12-01.csv')}
        for r in ('80', '90', '100'):
            self.assertEqual(t[(r, '1_child_and_1_parent')]['monthly_usd'], t[(r, '1_child_and_2_parents')]['consistent_usd'])
            self.assertEqual(t[(r, '1_child_and_2_parents')]['monthly_usd'], t[(r, '2_parents')]['monthly_usd'])

    def test_2027_cell_corrected_by_va(self):
        """VA's page showed 2383.83 at 80% with 1 parent from December 2 to December 17, 2026, and 2323.83 since."""
        t = self.S['tables']['2026-12-01']['80']
        self.assertEqual((t['alone'], t['p1'], t['p2'], t['spouse'], t['spouse1p']), (2177.83, 2323.83, 2469.83, 2359.83, 2505.83))
        self.assertEqual(Decimal('182.58') * 80 / 100, Decimal('146.064'))   # one parent at 100%, 80% share before rounding down
        self.assertEqual(Decimal('2177.83') + 146, Decimal('2323.83'))
        old = {re.search(r'-(\d{14})\.html', p.name).group(1): C.P.parse(C.P.read(p))['80']['p1'] for p in (SRC / 'va' / 'archive').glob('2026-12-01-*')}
        self.assertEqual(old, {'20261202061431': 2383.83, '20261206172646': 2383.83, '20261218001413': 2323.83})
        res = C.run(self.S)
        self.assertEqual([(f['effective_date'], f['rating'], f['key'], f['printed_before'], f['printed_now'], f['rule'])
                          for f in res['corrected']],
                         [('2026-12-01', '80', 'p1', Decimal('2383.83'), Decimal('2323.83'), Decimal('2323.83'))])
        self.assertEqual([m['seen'] for m in res['corrected'][0]['before']], ['2026-12-02', '2026-12-06'])
        self.assertEqual([m['seen'] for m in res['corrected'][0]['now']], ['2026-12-18'])
        self.assertIn('Last updated: December 17, 2026', C.P.text(C.P.read(SRC / 'va' / 'live' / '2026-12-01.html')))
        fixed = rows(ROOT / 'errors' / 'corrected.csv')
        self.assertEqual([(f['rating'], f['dependents'], f['va_printed'], f['va_prints_now'], f['printed_from'], f['printed_until'])
                          for f in fixed], [('80', '1_parent', '2383.83', '2323.83', '2026-12-02', '2026-12-17')])

    def test_acts_and_statute_text(self):
        usc = re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', (SRC / 'uscode' / '38-usc-1115.htm').read_text(encoding='utf-8')))
        self.assertIn('if not a multiple of $1, shall be rounded down to the nearest dollar', usc)
        acts = list((SRC / 'acts').iterdir())
        self.assertEqual(len(acts), 10)
        for a in acts:
            t = re.sub(r'\s+', ' ', a.read_text(encoding='utf-8', errors='replace'))
            self.assertIn('section 1115(1)', t)
            self.assertNotIn('rounded', t)   # the acts set no rounding rule of their own


if __name__ == '__main__':
    unittest.main()
