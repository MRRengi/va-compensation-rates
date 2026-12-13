"""Reads the numbers out of a VA "Veterans disability compensation rates" page (va.gov), current or past.

Same parser as vetkept.com's tools/fetch_va_rates.py: rows are matched by VA's own row labels, values are copied as
printed. Works on the <va-table> pages VA uses now and on the plain <table> pages in older Internet Archive copies,
including the ones that repeat the column headings in every cell.

parse(html) -> {"10": 180.42, "20": 356.66, "30": {"alone": 552.47, ...}, ..., "100": {...}}
"""
import gzip, html as H, re

# (short key, regular expression for VA's row label in lower case), checked in this order
ROWS = [
    ('childSpouse2p', r'1 child,? (and )?spouse,? and 2 parents'),
    ('childSpouse1p', r'1 child,? (and )?spouse,? and 1 parent'),
    ('childSpouse', r'1 child and spouse'),
    ('child2p', r'1 child and 2 parents'),
    ('child1p', r'1 child and 1 parent'),
    ('child', r'child only'),
    ('addChild', r'additional child under age 18'),
    ('addSchool', r'additional child over age 18'),
    ('aa', r'aid and attendance'),
    ('spouse2p', r'^with spouse and 2 parents'),
    ('spouse1p', r'^with spouse and 1 parent'),
    ('spouse', r'^with spouse \(no'),
    ('p2', r'^with 2 parents'),
    ('p1', r'^with 1 parent'),
    ('alone', r'^veteran alone'),
]
KEYS = [k for k, _ in ROWS]


def read(path):
    """Text of a saved page; Internet Archive copies saved gzip-compressed (.gz) are unpacked first."""
    raw = path.read_bytes()
    if raw[:2] == b'\x1f\x8b':
        raw = gzip.decompress(raw)
    return raw.decode('utf-8', 'replace')


def text(s):
    return re.sub(r'\s+', ' ', H.unescape(re.sub(r'<[^>]+>', ' ', s)).replace('\ufeff', ' ')).strip()


def money(s):
    return round(float(s.replace(',', '').replace('$', '')), 2)


def effective(page):
    m = re.search(r'Effective (December 1, \d{4})', text(page))
    return m.group(1) if m else None


def parse(page):
    out = {}
    for table in re.findall(r'<va-table\b.*?</va-table>|<table\b.*?</table>', page, re.S):
        rows = re.findall(r'<va-table-row\b.*?</va-table-row>|<tr\b.*?</tr>', table, re.S)
        cell = r'<span\b[^>]*>(.*?)</span>|<t[dh]\b[^>]*>(.*?)</t[dh]>'
        cells = [[c for c in (text(a or b) for a, b in re.findall(cell, r, re.S)) if c] for r in rows]
        if not cells:
            continue
        head = cells[0]
        # Some older pages repeat the column headings inside every cell (for phones); drop those copies.
        body = [[c for c in row if c not in head] for row in cells[1:]]
        if head and head[0].lower().startswith('disability rating'):   # the 10% and 20% table
            for row in body:
                out[int(row[0].rstrip('%'))] = money(row[1])
            continue
        if not head or not head[0].lower().startswith('dependent status'):
            continue
        ratings = [int(re.match(r'(\d+)%', h).group(1)) for h in head[1:]]
        for row in body:
            label = row[0].lower()
            key = next((k for k, pat in ROWS if re.search(pat, label)), None)
            if not key:
                raise ValueError(f'Unknown row label: {row[0]!r}')
            for rating, value in zip(ratings, row[1:]):
                d = out.setdefault(rating, {})
                v = money(value)
                if key in d and d[key] != v:   # the same added amount is repeated in several tables
                    raise ValueError(f'Conflicting {key} at {rating}%: {d[key]} vs {v}')
                d[key] = v
    for r in range(30, 101, 10):
        missing = [k for k in KEYS if k not in out.get(r, {})]
        if missing:
            raise ValueError(f'{r}%: missing {missing}')
    if 10 not in out or 20 not in out:
        raise ValueError('10% or 20% rate missing')
    return {str(k): out[k] for k in sorted(out)}


def cells(t):
    """[(rating, key, value)] for a parsed table; key '' for 10% and 20%."""
    out = []
    for r, row in t.items():
        if isinstance(row, dict):
            out += [(r, k, row[k]) for k in KEYS if k in row]
        else:
            out.append((r, '', row))
    return out


def diff(a, b):
    """Cells where two parsed tables differ: [(rating, key, a, b)]."""
    da = {(r, k): v for r, k, v in cells(a)}
    db = {(r, k): v for r, k, v in cells(b)}
    return [(r, k, da.get((r, k)), db.get((r, k))) for (r, k) in sorted(set(da) | set(db), key=lambda x: (int(x[0]), x[1]))
            if da.get((r, k)) is None or db.get((r, k)) is None or abs(da[(r, k)] - db[(r, k)]) > 0.001]
