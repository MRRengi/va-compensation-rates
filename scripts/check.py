"""Checks every VA table two ways and reports the cells where VA's printed number breaks the rule.

    python scripts/check.py      # prints the report; exit 1 if a mismatch is found that errors/errors.csv does not list

Check 1, the table's own rule: take the 38 U.S.C. 1114 and 1115(1) amounts from the 100% column and the 10% to 100%
"veteran alone" row, rebuild every cell under 38 U.S.C. 1115(2) (the rating's share, rounded down to the dollar), and
compare with VA's printed cell.

Check 2, the year before plus the raise: take the previous year's 1114 and 1115(1) amounts (from VA's Federal Register
notice where there is one, otherwise from VA's previous table), raise each by that year's Social Security COLA and
round to the nearest cent (see scripts/rules.py), rebuild the table the same way and compare with VA's printed cell.

A cell is listed as an error in VA's table only when both checks give the same different number. Anything else, a cell
only one check flags, or a VA notice that disagrees with VA's own table, is reported as unexplained and fails the run.

A cell that an Internet Archive copy shows differently from VA's live page is listed as corrected by VA only when the
live page now shows what both checks give and the archive copy showed something else. Any other difference fails.
"""
import csv, json, pathlib, re, sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import fedreg as F
import rules as R
import vaparse as P

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / 'source'
YEARS = {f'{y - 1}-12-01': y for y in range(2018, 2028)}


def prev(eff):
    return f'{int(eff[:4]) - 1}-12-01'


def archive_view(url):
    """The Internet Archive address for people (without the raw-copy flag)."""
    return url.replace('id_/', '/')


def load_sources():
    manifest = json.loads((SRC / 'sources.json').read_text(encoding='utf-8'))
    S = {'manifest': manifest, 'tables': {}, 'live': {}, 'archives': {}, 'va_notices': {}, 'va_notice_meta': {},
         'cola': {}}
    ssa_list = None
    for rel, meta in sorted(manifest.items()):
        path = SRC / rel
        eff = meta['effective_date']
        if rel.startswith('va/live/'):
            page = P.read(path)
            if P.effective(page) is None or not P.effective(page).endswith(eff[:4]):
                raise SystemExit(f'{rel}: page is not the table effective {eff}')
            S['tables'][eff] = P.parse(page)
            S['live'][eff] = meta
        elif rel.startswith('va/archive/'):
            page = P.read(path)
            S['archives'].setdefault(eff, []).append((rel, meta, P.parse(page), P.effective(page)))
        elif rel.startswith('federal-register/va-'):
            text = path.read_text(encoding='utf-8')
            S['va_notices'][eff] = F.va_notice(text)
            S['va_notice_meta'][eff] = {'citation': meta['what'].replace('VA Federal Register notice ', ''),
                                        'url': meta['url'].replace('/full_text/text/', '/').replace('.txt', ''),
                                        'pct': F.va_notice_pct(text)}
        elif rel.startswith('federal-register/ssa-'):
            year, pct = F.ssa_cola(path.read_text(encoding='utf-8'))
            if f'{year}-12-01' != eff:
                raise SystemExit(f'{rel}: notice is for December {year}, expected {eff}')
            c = S['cola'].setdefault(eff, {})
            c.update({'pct': pct, 'ssa_citation': meta['what'].replace('SSA Federal Register notice ', ''),
                      'ssa_url': meta['url'].replace('/full_text/text/', '/').replace('.txt', '')})
        elif rel.startswith('acts/'):
            text = P.text(path.read_text(encoding='utf-8', errors='replace'))
            if f'December 1, {eff[:4]}' not in text or 'by the same percentage' not in text:
                raise SystemExit(f'{rel}: no "by the same percentage" raise effective December 1, {eff[:4]}')
            law = re.search(r'PLAW-(\d+)publ(\d+)', rel)
            S['cola'].setdefault(eff, {}).update({'act': f'Public Law {law.group(1)}-{law.group(2)}', 'act_url': meta['url']})
        elif rel.startswith('ssa/'):
            text = P.text(P.read(path))
            ssa_list = {f'{y}-12-01': v for y, v in re.findall(r'\b(20[0-9]{2}) (\d+\.\d)\b', text)}
    for eff, c in S['cola'].items():
        c['ssa_list_pct'] = ssa_list.get(eff, '') if ssa_list else ''
        if c['ssa_list_pct'] and str(c['pct']) != c['ssa_list_pct']:
            raise SystemExit(f"{eff}: SSA notice says {c['pct']}%, SSA's COLA list says {c['ssa_list_pct']}%")
        if eff in S['va_notice_meta']:
            m = S['va_notice_meta'][eff]
            if m['pct'] is not None and m['pct'] != c['pct']:
                raise SystemExit(f"{eff}: VA notice says {m['pct']}%, SSA notice says {c['pct']}%")
            c['va_notice_citation'], c['va_notice_url'] = m['citation'], m['url']
    S['tables'] = dict(sorted(S['tables'].items()))
    return S


def run(S):
    """{'years': per-date results, 'errors': listed cells, 'unexplained': problems}"""
    out = {'years': [], 'errors': [], 'corrected': [], 'unexplained': []}
    for eff, t in S['tables'].items():
        y = {'effective_date': eff, 'rate_year': YEARS[eff]}
        own = {(r, k): (p, e) for r, k, p, e in R.mismatches(R.table(R.components(t)), t)}
        y['own_rule'] = sorted(own)
        p_eff = prev(eff)
        if eff in S['cola'] and (p_eff in S['va_notices'] or p_eff in S['tables']):
            base = S['va_notices'][p_eff] if p_eff in S['va_notices'] else R.components(S['tables'][p_eff])
            y['base'] = 'VA Federal Register notice' if p_eff in S['va_notices'] else "VA's table"
            raised = R.raise_by(base, S['cola'][eff]['pct'])
            cola = {(r, k): (p, e) for r, k, p, e in R.mismatches(R.table(raised), t)}
            y['cola_rule'] = sorted(cola)
            if eff in S['va_notices']:   # the raised amounts must also equal VA's notice for this date
                n = S['va_notices'][eff]
                bad = [x for x in 'ABCKDEF' if raised[x] != n[x]] + [r for r in R.RATINGS if raised['1114'][r] != n['1114'][r]]
                if bad:
                    out['unexplained'].append(f'{eff}: raising the year before does not give VA notice amounts {bad}')
        else:
            cola, y['cola_rule'] = None, None
        if eff in S['va_notices']:   # VA's notice and VA's table must agree on the 1114 and 1115(1) amounts
            c, n = R.components(t), S['va_notices'][eff]
            bad = [x for x in 'ABCKDEF' if c[x] != n[x]] + [r for r in R.RATINGS if c['1114'][r] != n['1114'][r]]
            if bad:
                out['unexplained'].append(f'{eff}: VA table and VA notice differ in {bad}')
            y['notice'] = 'agrees'
        for cell in sorted(set(own) | set(cola or {}), key=lambda c: (int(c[0]), c[1])):
            r, k = cell
            if cola is not None and (cell not in own or cell not in cola or own[cell][1] != cola[cell][1]):
                out['unexplained'].append(f'{eff} {r}% {k}: own rule {own.get(cell)}, year before raised {cola.get(cell)}')
                continue
            printed, expected = own[cell]
            seen = [{'what': 'va.gov', 'seen': S['live'][eff]['read_utc'][:10]}]
            for rel, meta, at, _ in S['archives'].get(eff, []):
                v = at[r][k] if isinstance(at[r], dict) else at[r]
                if R.dec(v) == printed:
                    ts = re.search(r'-(\d{14})\.html', rel).group(1)
                    seen.append({'what': f'Internet Archive {archive_view(meta["url"])}',
                                 'seen': f'{ts[:4]}-{ts[4:6]}-{ts[6:8]}'})
            out['errors'].append({'effective_date': eff, 'rating': r, 'key': k, 'printed': printed, 'own_rule': expected,
                                  'cola_rule': cola[cell][1] if cola is not None else None, 'seen_on': seen})
        # archive copies must show the same table as the live page, apart from cells VA has since corrected
        own_table = R.table(R.components(t))
        cola_table = R.table(raised) if cola is not None else None
        fixed = {}
        for rel, meta, at, effective in S['archives'].get(eff, []):
            for r, k, live_v, old_v in P.diff(t, at):
                cell = (r, k)
                rule = own_table[r][k] if k else own_table[r]
                ok = (k and live_v is not None and old_v is not None and cell not in own and R.dec(live_v) == rule
                      and (cola_table is None or cola_table[r][k] == rule) and R.dec(old_v) != rule)
                if not ok:
                    out['unexplained'].append(f'{rel}: differs from the live page in {(r, k, live_v, old_v)}')
                    continue
                f = fixed.setdefault(cell, {'effective_date': eff, 'rating': r, 'key': k, 'printed_before': R.dec(old_v),
                                            'printed_now': R.dec(live_v), 'rule': rule, 'before': [], 'now': []})
                if R.dec(old_v) != f['printed_before']:
                    out['unexplained'].append(f'{rel}: {r}% {k} shows {old_v}, another copy {f["printed_before"]}')
        for cell, f in sorted(fixed.items(), key=lambda c: (int(c[0][0]), c[0][1])):
            r, k = cell
            for rel, meta, at, _ in S['archives'].get(eff, []):
                ts = re.search(r'-(\d{14})\.html', rel).group(1)
                copy = {'url': archive_view(meta['url']), 'seen': f'{ts[:4]}-{ts[4:6]}-{ts[6:8]}'}
                f['before' if R.dec(at[r][k]) == f['printed_before'] else 'now'].append(copy)
            f['live_read'] = S['live'][eff]['read_utc'][:10]
            out['corrected'].append(f)
        out['years'].append(y)
    return out


def listed(name='errors.csv'):
    path = ROOT / 'errors' / name
    if not path.exists():
        return set()
    names = {}
    import build
    for k, n, _ in build.NAMES:
        names[n] = k
    with path.open(encoding='utf-8', newline='') as f:
        return {(row['effective_date'], row['rating'], names[row['dependents']]) for row in csv.DictReader(f)}


def main():
    S = load_sources()
    res = run(S)
    print('effective   year  own rule  year before raised  VA notice')
    for y in res['years']:
        cola = '-' if y['cola_rule'] is None else f"{len(y['cola_rule'])} off ({y['base']})"
        print(f"{y['effective_date']}  {y['rate_year']}  {len(y['own_rule'])} off     {cola:<38} {y.get('notice', 'none')}")
    print()
    for e in res['errors']:
        print(f"{e['effective_date']} {e['rating']}% {e['key']}: VA prints {e['printed']}, rule gives {e['own_rule']}"
              f" ({e['printed'] - e['own_rule']:+}); seen on {len(e['seen_on'])} copies")
    for f in res['corrected']:
        print(f"{f['effective_date']} {f['rating']}% {f['key']}: corrected by VA, printed {f['printed_before']} on "
              f"{len(f['before'])} archive copies, prints {f['printed_now']} now, rule gives {f['rule']}")
    for u in res['unexplained']:
        print('UNEXPLAINED:', u)
    bad = False
    for name, key in (('errors.csv', 'errors'), ('corrected.csv', 'corrected')):
        found = {(e['effective_date'], e['rating'], e['key']) for e in res[key]}
        new, gone = found - listed(name), listed(name) - found
        if new or gone:
            print(f'Not in errors/{name}:', sorted(new), ' Listed but not found:', sorted(gone))
            bad = True
    sys.exit(1 if res['unexplained'] or bad else 0)


if __name__ == '__main__':
    main()
