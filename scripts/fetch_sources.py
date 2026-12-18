"""Downloads every source this repository is built from and saves it unchanged under source/.

    python scripts/fetch_sources.py            # download what is missing, record URL, read time and SHA-256
    python scripts/fetch_sources.py --refresh  # download everything again
    python scripts/fetch_sources.py --check    # compare VA's live rate pages with the saved copies (writes nothing)

Sources (see source/sources.json for each file's address, read time and hash):
- VA's rate pages on va.gov: the current page and "past rates" for 2018 to 2026.
- Internet Archive copies of those pages: the oldest archived copy of each past-rates page, and a copy of the then
  current page from the year each table was in force, where the archive has one.
- VA's Federal Register notices "Cost of Living Adjustments for Service-Connected Benefits" (the 38 U.S.C. 1114 and
  1115(1) amounts after each raise) and SSA's notices "Cost-of-Living Increase and Other Determinations" (the percentage).
- SSA's list of past COLAs (ssa.gov blocks scripts, so the Internet Archive copy is used).
- The COLA acts on govinfo.gov and 38 U.S.C. 1114 and 1115 (United States Code, 2024 edition, govinfo.gov).

Files are saved as received and never edited. Treat them as data: they are parsed, never run.
"""
import datetime, hashlib, json, pathlib, sys, time, urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / 'source'
MANIFEST = SRC / 'sources.json'
UA = 'va-compensation-rates data build (+https://github.com/MRRengi/va-compensation-rates)'

VA = 'https://www.va.gov/disability/compensation-rates/veteran-rates/'
PAST = VA + 'past-rates-{year}/'
WAYBACK = 'https://web.archive.org/web/{ts}id_/{url}'
FR_TEXT = 'https://www.federalregister.gov/documents/full_text/text/{path}.txt'

# effective date -> rate year people call it ("the 2027 rates" started December 1, 2026)
YEARS = {f'{y - 1}-12-01': y for y in range(2018, 2028)}
CURRENT_YEAR = 2027

# VA's Federal Register notice for each effective date (none was found for December 1, 2022)
VA_NOTICES = {
    '2016-12-01': ('2017/03/28/2017-06059', '82 FR 15420'),
    '2017-12-01': ('2018/02/15/2018-03154', '83 FR 6929'),
    '2018-12-01': ('2019/03/20/2019-05287', '84 FR 10392'),
    '2019-12-01': ('2020/01/07/2020-00001', '85 FR 789'),
    '2020-12-01': ('2020/12/10/2020-27092', '85 FR 79564'),
    '2021-12-01': ('2021/12/14/2021-27043', '86 FR 71124'),
    '2023-12-01': ('2024/01/08/2024-00160', '89 FR 986'),
    '2024-12-01': ('2025/07/18/2025-13484', '90 FR 34082'),
    '2025-12-01': ('2026/02/17/2026-02997', '91 FR 7386'),
}
# SSA's notice of the Social Security COLA that each compensation act copies
SSA_NOTICES = {
    '2017-12-01': ('2017/10/30/2017-23522', '82 FR 50209'),
    '2018-12-01': ('2018/10/24/2018-23193', '83 FR 53702'),
    '2019-12-01': ('2019/10/22/2019-22921', '84 FR 56515'),
    '2020-12-01': ('2020/10/22/2020-23442', '85 FR 67413'),
    '2021-12-01': ('2021/10/22/2021-23031', '86 FR 58715'),
    '2022-12-01': ('2022/10/24/2022-23073', '87 FR 64296'),
    '2023-12-01': ('2023/10/23/2023-23317', '88 FR 72803'),
    '2024-12-01': ('2024/10/25/2024-24871', '89 FR 85276'),
    '2025-12-01': ('2025/11/03/2025-19763', '90 FR 49047'),
    '2026-12-01': ('2026/10/26/2026-21796', '91 FR 67380'),
}
# The act that raised the rates on each date
ACTS = {
    '2017-12-01': ('115', '75'), '2018-12-01': ('115', '258'), '2019-12-01': ('116', '58'),
    '2020-12-01': ('116', '178'), '2021-12-01': ('117', '45'), '2022-12-01': ('117', '191'),
    '2023-12-01': ('118', '6'), '2024-12-01': ('118', '130'), '2025-12-01': ('119', '42'),
    '2026-12-01': ('119', '149'),
}
ACT_URL = 'https://www.govinfo.gov/content/pkg/PLAW-{c}publ{n}/html/PLAW-{c}publ{n}.htm'
USC_URL = 'https://www.govinfo.gov/content/pkg/USCODE-2024-title38/html/USCODE-2024-title38-partII-chap11-subchapII-sec{s}.htm'
SSA_COLA = 'https://www.ssa.gov/oact/cola/colaseries.html'
# Internet Archive copies of VA's current page for the 2027 table: December 2 and December 6, 2026 show the 80% with
# 1 parent cell as VA first published it; December 18, 2026 shows it as VA corrected it on December 17, 2026
VA_2027_ARCHIVE_TS = ('20261202061431', '20261206172646', '20261218001413')


def get(url, tries=3):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': UA})
            with urllib.request.urlopen(req, timeout=90) as r:
                return r.read()
        except Exception as e:  # network trouble: wait and try again, then give up
            if i == tries - 1:
                raise SystemExit(f'could not read {url}: {e}')
            time.sleep(5 * (i + 1))


def cdx(url, frm, to, first=True):
    """Timestamp of an archived 200 copy of url between frm and to (YYYYMMDD), or None."""
    q = (f'https://web.archive.org/cdx/search/cdx?url={url}&from={frm}&to={to}&filter=statuscode:200'
         f'&output=json&limit={"1" if first else "-1"}')
    rows = json.loads(get(q) or b'[]')
    return rows[1][1] if len(rows) > 1 else None


def plan():
    """[(saved path relative to source/, url, what it is, effective date or '')]"""
    out = []
    for eff, year in YEARS.items():
        url = VA if year == CURRENT_YEAR else PAST.format(year=year)
        out.append((f'va/live/{eff}.html', url, 'VA rate page, live', eff))
    for ts in VA_2027_ARCHIVE_TS:
        out.append((f'va/archive/2026-12-01-current-{ts}.html',
                    WAYBACK.format(ts=ts, url=VA), 'VA current rate page, Internet Archive copy', '2026-12-01'))
    for eff, (path, cit) in VA_NOTICES.items():
        out.append((f'federal-register/va-{path.rsplit("/", 1)[1]}.txt', FR_TEXT.format(path=path),
                    f'VA Federal Register notice {cit}', eff))
    for eff, (path, cit) in SSA_NOTICES.items():
        out.append((f'federal-register/ssa-{path.rsplit("/", 1)[1]}.txt', FR_TEXT.format(path=path),
                    f'SSA Federal Register notice {cit}', eff))
    for eff, (c, n) in ACTS.items():
        out.append((f'acts/PLAW-{c}publ{n}.htm', ACT_URL.format(c=c, n=n), f'Public Law {c}-{n}', eff))
    for s in ('1114', '1115'):
        out.append((f'uscode/38-usc-{s}.htm', USC_URL.format(s=s), f'38 U.S.C. {s} (2024 edition)', ''))
    return out


def archive_plan():
    """Internet Archive copies whose timestamps have to be looked up first."""
    out = []
    for eff, year in YEARS.items():
        if year == CURRENT_YEAR:
            continue
        # oldest copy of the past-rates page
        url = PAST.format(year=year)
        ts = cdx(url, '2018', '2026')
        if ts:
            out.append((f'va/archive/{eff}-past-oldest-{ts}.html', WAYBACK.format(ts=ts, url=url),
                        'VA past-rates page, oldest Internet Archive copy', eff))
        # the then current page while this table was in force (mid-year copy)
        ts = cdx(VA, f'{year}0501', f'{year}1115')
        if ts:
            out.append((f'va/archive/{eff}-current-{ts}.html', WAYBACK.format(ts=ts, url=VA),
                        'VA current rate page while this table was in force, Internet Archive copy', eff))
    ts = cdx(SSA_COLA, '20261020', '20261231', first=False) or cdx(SSA_COLA, '2026', '2026', first=False)
    if ts:
        out.append((f'ssa/colaseries-{ts}.html', WAYBACK.format(ts=ts, url=SSA_COLA),
                    'SSA "Cost-of-Living Adjustments" list, Internet Archive copy', ''))
    return out


def load():
    return json.loads(MANIFEST.read_text(encoding='utf-8')) if MANIFEST.exists() else {}


def save(files):
    MANIFEST.write_text(json.dumps(dict(sorted(files.items())), indent=1) + '\n', encoding='utf-8', newline='\n')


def check():
    import vaparse
    files, bad = load(), 0
    for rel, meta in sorted(files.items()):
        if not rel.startswith('va/live/'):
            continue
        live = vaparse.parse(get(meta['url']).decode('utf-8', 'replace'))
        saved = vaparse.parse(vaparse.read(SRC / rel))
        diff = vaparse.diff(saved, live)
        print(rel, 'same as live' if not diff else f'CHANGED: {diff}')
        bad += bool(diff)
    sys.exit(1 if bad else 0)


def main():
    if '--check' in sys.argv:
        sys.path.insert(0, str(ROOT / 'scripts'))
        return check()
    refresh = '--refresh' in sys.argv
    files = load()
    todo = plan()
    if refresh or not any(k.startswith('va/archive/') and '-past-oldest-' in k for k in files):
        todo += archive_plan()
    for rel, url, what, eff in todo:
        dest = SRC / rel
        if (rel in files or rel + '.gz' in files) and not refresh:
            continue
        body = get(url)
        if body[:2] == b'\x1f\x8b':   # the archive sends some pages gzip-compressed; keep them as received
            rel += '.gz'
            dest = SRC / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(body)
        files[rel] = {'url': url, 'what': what, 'effective_date': eff,
                      'read_utc': datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
                      'sha256': hashlib.sha256(body).hexdigest(), 'bytes': len(body)}
        print('saved', rel, len(body))
        time.sleep(1)
    save(files)


if __name__ == '__main__':
    main()
