"""Writes everything in data/ and errors/errors.csv from the saved sources in source/. No number is typed by hand.

    python scripts/build.py

Reads VA's rate pages (source/va/live/), VA's and SSA's Federal Register notices, the COLA acts and SSA's COLA list,
runs the checks in scripts/check.py, and writes:
  data/<effective date>.csv and .json   one table per effective date
  data/all.csv, data/all.json           every table in one file
  data/cola.csv                         the raise for each effective date and where it comes from
  data/federal-register-amounts.csv     the 38 U.S.C. 1114 and 1115(1) amounts in VA's Federal Register notices
  errors/errors.csv                     cells where VA's printed table breaks its own rule
  errors/corrected.csv                  cells that broke the rule on VA's page and that VA has since corrected
  errors/ERRORS.md                      both lists, written out for people
  sources.csv                           the sources behind each of those files, with read date and hash
"""
import csv, io, json, pathlib, re, sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import check as C
import fedreg as F
import vaparse as P

ROOT = C.ROOT
DATA = ROOT / 'data'

# Names used in the data files for VA's rows, in VA's order. kind "rate" is a full monthly amount for that household;
# kind "add_on" is an amount VA adds to it (see the README).
NAMES = [
    ('alone', 'veteran_alone', 'rate'),
    ('spouse', 'spouse', 'rate'),
    ('spouse1p', 'spouse_and_1_parent', 'rate'),
    ('spouse2p', 'spouse_and_2_parents', 'rate'),
    ('p1', '1_parent', 'rate'),
    ('p2', '2_parents', 'rate'),
    ('child', '1_child', 'rate'),
    ('childSpouse', '1_child_and_spouse', 'rate'),
    ('childSpouse1p', '1_child_spouse_and_1_parent', 'rate'),
    ('childSpouse2p', '1_child_spouse_and_2_parents', 'rate'),
    ('child1p', '1_child_and_1_parent', 'rate'),
    ('child2p', '1_child_and_2_parents', 'rate'),
    ('addChild', 'each_additional_child_under_18', 'add_on'),
    ('addSchool', 'each_additional_child_over_18_in_school', 'add_on'),
    ('aa', 'spouse_aid_and_attendance', 'add_on'),
]
NAME = {k: n for k, n, _ in NAMES}
KIND = {k: kind for k, _, kind in NAMES}

# What each listed error looks like on VA's page. The build stops if the checks find a cell that is not here, or if a
# cell listed here is no longer found.
EXPLAIN = {
    ('2018-12-01', '80', 'child1p'): "Rows shifted: the '1 child and 1 parent' row shows the '1 child and 2 parents' amount.",
    ('2018-12-01', '90', 'child1p'): "Rows shifted: the '1 child and 1 parent' row shows the '1 child and 2 parents' amount.",
    ('2018-12-01', '100', 'child1p'): "Rows shifted: the '1 child and 1 parent' row shows the '1 child and 2 parents' amount.",
    ('2018-12-01', '80', 'child2p'): "Rows shifted: the '1 child and 2 parents' row repeats the '2 parents' (no children) amount.",
    ('2018-12-01', '90', 'child2p'): "Rows shifted: the '1 child and 2 parents' row repeats the '2 parents' (no children) amount.",
    ('2018-12-01', '100', 'child2p'): "Rows shifted: the '1 child and 2 parents' row repeats the '2 parents' (no children) amount.",
    ('2020-12-01', '80', 'spouse2p'): 'Ten cents more than veteran alone plus the spouse amount plus two parent amounts of the same table.',
    ('2022-12-01', '80', 'spouse2p'): 'One dollar more than veteran alone plus the spouse amount plus two parent amounts of the same table.',
}
# Cells that broke the rule on VA's page and that VA has since corrected, with what happened and when. The amounts come
# from the saved pages: the Internet Archive copies show the amount before, VA's live page the amount now. The build
# stops if the checks find a corrected cell that is not here, or if a cell listed here is not found.
CORRECTED = {
    ('2026-12-01', '80', 'p1'): {
        'shown': ('2026-12-02', '2026-12-17'),
        'what': "That was sixty dollars more than veteran alone plus one parent amount of the same table. VA changed the "
                "cell on December 17, 2026, the date in the page's \"Last updated\" line.",
    },
}
PART_NAME = {'A': 'spouse', 'B': 'spouse and 1 child', 'C': '1 child', 'D': 'parent', 'E': 'spouse needing aid and attendance',
             'K': 'each further child', 'F': 'child in school'}
TERMS = {'spouse': 'A', 'spouse1p': 'AD', 'spouse2p': 'ADD', 'p1': 'D', 'p2': 'DD', 'child': 'C', 'childSpouse': 'B',
         'childSpouse1p': 'BD', 'childSpouse2p': 'BDD', 'child1p': 'CD', 'child2p': 'CDD'}


def money(v):
    return f'{v:.2f}'


def arithmetic(comp, rating, key):
    """The rule for one cell, written out with the table's own amounts."""
    n = int(rating)
    a = comp['1114'][rating]
    parts = [f'veteran alone {money(a)}']
    total = a
    for x in TERMS[key]:
        v = C.R.share(comp[x], n)
        how = '' if n == 100 else f' ({n}% of {money(comp[x])}, rounded down)'
        parts.append(f'{PART_NAME[x]} {money(v)}{how}')
        total += v
    return ' + '.join(parts) + f' = {money(total)}'


def write_csv(path, header, rows):
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator='\n')
    w.writerow(header)
    w.writerows(rows)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(buf.getvalue(), encoding='utf-8', newline='\n')


def write_json(path, obj):
    path.write_text(json.dumps(obj, indent=1, ensure_ascii=False) + '\n', encoding='utf-8', newline='\n')


LABEL = {'alone': 'veteran alone', 'spouse': 'with spouse', 'spouse1p': 'with spouse and 1 parent',
         'spouse2p': 'with spouse and 2 parents', 'p1': 'with 1 parent', 'p2': 'with 2 parents', 'child': 'with 1 child only',
         'childSpouse': 'with 1 child and spouse', 'childSpouse1p': 'with 1 child, spouse and 1 parent',
         'childSpouse2p': 'with 1 child, spouse and 2 parents', 'child1p': 'with 1 child and 1 parent',
         'child2p': 'with 1 child and 2 parents'}


def usd(v):
    return f'${v:,.2f}'


WORDS = {n: w for n, w in enumerate('zero one two three four five six seven eight nine ten eleven twelve'.split())}


def day(iso):
    y, m, d = iso.split('-')
    return f"{['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'][int(m) - 1]} {int(d)}, {y}"


def write_errors_md(S, res, error_rows):
    """errors/ERRORS.md: the cells in errors.csv and corrected.csv, written out for people."""
    out = ["# Errors in VA's own compensation rate tables", '',
           "Written by `scripts/build.py` from `errors/errors.csv`. Do not edit by hand.", '',
           "Each cell below is printed on VA's rate page, and each one disagrees with the rest of the same VA table. The",
           "rule is 38 U.S.C. 1115: for 30% to 90%, each amount for a dependent is the rating's share of the 100% amount,",
           "rounded down to the whole dollar, and it is added to the \"veteran alone\" amount. Every other cell of every",
           "table from December 2017 to December 2026 follows that rule to the cent.", '',
           "Each cell is found twice: once from the table's own 100% amounts (\"rule gives\"), and once from the year before",
           "raised by that year's cost-of-living adjustment (\"year before raised\"). Both give the same number every time.",
           "See the README for how the checks work.", '',
           "The data files keep what VA prints, in `monthly_usd`. The number the rule gives is in `consistent_usd`.", '',
           "These are errors on VA's published pages. They do not show what VA paid anyone. For that, the award letter is",
           "the record.", '']
    by_year = {}
    for e in res['errors']:
        by_year.setdefault(e['effective_date'], []).append(e)
    for eff, errs in by_year.items():
        year = C.YEARS[eff]
        out += [f'## The {year} table (effective December 1, {eff[:4]})', '',
                f"VA page: {S['live'][eff]['url']}", '']
        comp = C.R.components(S['tables'][eff])
        for e in errs:
            r, k = e['rating'], e['key']
            out += [f"### {r}%, {LABEL[k]}", '',
                    f"- VA prints: **{usd(e['printed'])}**",
                    f"- Rule gives: **{usd(e['own_rule'])}** ({arithmetic(comp, r, k)})",
                    f"- Year before raised by {S['cola'][eff]['pct']}%: {usd(e['cola_rule'])}",
                    f"- Difference: {usd(e['printed'] - e['own_rule']).replace('$-', '-$')}",
                    f"- What is wrong: {EXPLAIN[(eff, r, k)]}",
                    '- Seen on: ' + '; '.join(
                        (f"va.gov, read {m['seen']}" if m['what'] == 'va.gov'
                         else f"[Internet Archive copy of {m['seen']}]({m['what'].replace('Internet Archive ', '')})")
                        for m in e['seen_on']), '']
    if res['corrected']:
        out += ['## Corrected by VA', '',
                'These cells broke the same rule on VA\'s page, and VA has since corrected them. They are no longer errors.',
                'The data files hold what VA\'s page shows now. `errors/corrected.csv` has the same record.', '']
    for f in res['corrected']:
        eff, r, k = f['effective_date'], f['rating'], f['key']
        c = CORRECTED[(eff, r, k)]
        comp = C.R.components(S['tables'][eff])
        link = lambda m: f"[Internet Archive copy of {m['seen']}]({m['url']})"
        out += [f"### The {C.YEARS[eff]} table, {r}%, {LABEL[k]}", '',
                f"- VA's page showed: **{usd(f['printed_before'])}**, from {day(c['shown'][0]).rsplit(',', 1)[0]} to {day(c['shown'][1])}",
                f"- VA's page shows now: **{usd(f['printed_now'])}**, the amount the rule gives ({arithmetic(comp, r, k)})",
                f"- What happened: {c['what']}",
                f"- VA page: {S['live'][eff]['url']}",
                '- Before: ' + '; '.join(link(m) for m in f['before']),
                f"- Now: va.gov, read {f['live_read']}; " + '; '.join(link(m) for m in f['now']), '']
    out += ['## Sources', '',
            "- VA's rate pages, saved in `source/va/live/`, and Internet Archive copies in `source/va/archive/`.",
            '- 38 U.S.C. 1115, saved in `source/uscode/38-usc-1115.htm`.',
            "- The COLA for each year: SSA's Federal Register notices, in `data/cola.csv`.",
            f"- The {WORDS[len(res['errors'])]} cells are also listed on https://vetkept.com/va-disability-rates-history/ . More on the",
            '  2027 cell VA corrected: https://vetkept.com/va-2027-rate-table-error/ .', '']
    (ROOT / 'errors' / 'ERRORS.md').write_text('\n'.join(out), encoding='utf-8', newline='\n')


def main():
    S = C.load_sources()
    res = C.run(S)
    found = {(e['effective_date'], e['rating'], e['key']) for e in res['errors']}
    if found != set(EXPLAIN):
        raise SystemExit(f'checks found {sorted(found - set(EXPLAIN))} not listed, and listed {sorted(set(EXPLAIN) - found)} not found')
    fixed = {(f['effective_date'], f['rating'], f['key']) for f in res['corrected']}
    if fixed != set(CORRECTED):
        raise SystemExit(f'corrected cells {sorted(fixed - set(CORRECTED))} not listed, and listed {sorted(set(CORRECTED) - fixed)} not found')
    for f in DATA.glob('*'):
        f.unlink()

    rows_all, json_all, error_rows = [], {}, []
    header = ['effective_date', 'rate_year', 'rating', 'dependents', 'kind', 'monthly_usd', 'consistent_usd']
    for eff, t in S['tables'].items():
        year = C.YEARS[eff]
        own = C.R.table(C.R.components(t))
        errs = {(e['rating'], e['key']): e for e in res['errors'] if e['effective_date'] == eff}
        rows = []
        rates, addons, listed = {}, {}, []
        for r in C.R.RATINGS:
            if not isinstance(t[r], dict):
                rows.append([eff, year, r, 'veteran_alone', 'rate', money(t[r]), money(own[r])])
                rates[r] = {'veteran_alone': t[r]}
                continue
            for k, name, kind in NAMES:
                rows.append([eff, year, r, name, kind, money(t[r][k]), money(own[r][k])])
                (rates if kind == 'rate' else addons).setdefault(r, {})[name] = t[r][k]
            for (er, ek), e in sorted(errs.items()):
                if er == r:
                    listed.append({'rating': int(r), 'dependents': NAME[ek], 'va_prints': float(e['printed']),
                                   'rule_gives': float(e['own_rule'])})
        write_csv(DATA / f'{eff}.csv', header, rows)
        meta = S['live'][eff]
        obj = {'effective_date': eff, 'rate_year': year, 'unit': 'US dollars a month',
               'source': {'url': meta['url'], 'read_utc': meta['read_utc']},
               'cola_percent': float(S['cola'][eff]['pct']) if eff in S['cola'] else None,
               'rates': rates, 'add_ons': addons, 'va_table_errors': listed}
        write_json(DATA / f'{eff}.json', obj)
        rows_all += rows
        json_all[eff] = obj
    write_csv(DATA / 'all.csv', header, rows_all)
    write_json(DATA / 'all.json', json_all)

    # the raise for each date
    cola_rows = []
    for eff in S['tables']:
        if eff not in S['cola']:
            continue
        c = S['cola'][eff]
        cola_rows.append([eff, C.YEARS[eff], c['pct'], c['ssa_citation'], c['ssa_url'], c['ssa_list_pct'], c['act'], c['act_url'],
                          c.get('va_notice_citation', ''), c.get('va_notice_url', '')])
    write_csv(DATA / 'cola.csv', ['effective_date', 'rate_year', 'cola_percent', 'ssa_notice', 'ssa_notice_url',
                                  'ssa_cola_list_percent', 'act', 'act_url', 'va_notice', 'va_notice_url'], cola_rows)

    # the statutory amounts in VA's own notices
    fr_rows = []
    for eff, n in sorted(S['va_notices'].items()):
        meta = S['va_notice_meta'][eff]
        for r in C.R.RATINGS:
            fr_rows.append([eff, C.YEARS.get(eff, int(eff[:4]) + 1), f'1114 {r}%', money(n['1114'][r]), meta['citation'], meta['url']])
        for x in 'ABCKDEF':
            label = {'K': '1115(1)(B) and (C), each further child'}.get(x, f'1115(1)({x})')
            fr_rows.append([eff, C.YEARS.get(eff, int(eff[:4]) + 1), label, money(n[x]), meta['citation'], meta['url']])
    write_csv(DATA / 'federal-register-amounts.csv',
              ['effective_date', 'rate_year', 'provision', 'monthly_usd', 'va_notice', 'va_notice_url'], fr_rows)

    # the error list
    for e in res['errors']:
        eff, r, k = e['effective_date'], e['rating'], e['key']
        comp = C.R.components(S['tables'][eff])
        seen = '; '.join(f"{m['what']}, {m['seen']}" for m in e['seen_on'])
        error_rows.append([eff, C.YEARS[eff], r, NAME[k], money(e['printed']), money(e['own_rule']), money(e['cola_rule']),
                           money(e['printed'] - e['own_rule']), arithmetic(comp, r, k), EXPLAIN[(eff, r, k)],
                           S['live'][eff]['url'], seen])
    write_csv(ROOT / 'errors' / 'errors.csv',
              ['effective_date', 'rate_year', 'rating', 'dependents', 'va_prints', 'rule_gives', 'prior_year_raised_gives',
               'difference', 'arithmetic', 'what_is_wrong', 'va_page', 'seen_on'], error_rows)
    fixed_rows = []
    for f in res['corrected']:
        eff, r, k = f['effective_date'], f['rating'], f['key']
        c = CORRECTED[(eff, r, k)]
        fixed_rows.append([eff, C.YEARS[eff], r, NAME[k], money(f['printed_before']), money(f['printed_now']), money(f['rule']),
                           c['shown'][0], c['shown'][1], c['what'], S['live'][eff]['url'],
                           '; '.join(f"Internet Archive {m['url']}, {m['seen']}" for m in f['before']),
                           '; '.join([f"va.gov, {f['live_read']}"] + [f"Internet Archive {m['url']}, {m['seen']}" for m in f['now']])])
    write_csv(ROOT / 'errors' / 'corrected.csv',
              ['effective_date', 'rate_year', 'rating', 'dependents', 'va_printed', 'va_prints_now', 'rule_gives',
               'printed_from', 'printed_until', 'what_happened', 'va_page', 'seen_before', 'seen_now'], fixed_rows)
    write_errors_md(S, res, error_rows)

    # sources behind each file
    src_rows = []
    for rel, meta in sorted(S['manifest'].items()):
        eff = meta['effective_date']
        if rel.startswith('va/'):
            targets = [f'data/{eff}.csv', f'data/{eff}.json']
        elif rel.startswith('federal-register/va-'):
            targets = ['data/federal-register-amounts.csv'] + ([f'data/{eff}.csv'] if eff in S['tables'] else [])
        elif rel.startswith('federal-register/ssa-') or rel.startswith('acts/') or rel.startswith('ssa/'):
            targets = ['data/cola.csv']
        else:
            targets = ['scripts/rules.py']
        for tgt in targets:
            src_rows.append([tgt, meta['what'], meta['url'], meta['read_utc'][:10], meta['sha256'], 'source/' + rel])
    src_rows.sort(key=lambda r: (r[0], r[5]))
    write_csv(ROOT / 'sources.csv', ['file', 'source', 'url', 'read_date', 'sha256', 'saved_copy'], src_rows)
    print(f"wrote {len(S['tables'])} tables, {len(rows_all)} rows, {len(error_rows)} listed errors, "
          f"{len(fixed_rows)} cells corrected by VA")


if __name__ == '__main__':
    main()
