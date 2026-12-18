# VA disability compensation rates as CSV and JSON, 2018 to 2027

Every monthly VA disability compensation table from December 1, 2017 to December 1, 2026, copied cell by cell from
VA's own rate pages on va.gov, with the cells where VA's printed table contradicts itself listed and explained.

- 10 tables, 122 amounts each: ratings 10% to 100%, every dependent status VA prints, and the add-on amounts.
- Every number is read by a script from a saved copy of VA's page. Nothing is typed by hand.
- Each table is checked two ways: against its own 100% amounts under 38 U.S.C. 1115, and against the year before
  raised by that year's cost-of-living adjustment (COLA). Eight cells fail both checks. They are in
  [`errors/ERRORS.md`](errors/ERRORS.md).
- A ninth cell, in the 2027 table at 80% with one parent, showed $60 too much on VA's page from December 2 to
  December 17, 2026. VA has corrected it. The data has VA's corrected amount, and `errors/ERRORS.md` keeps the record.

For the same numbers as web pages, with a chart and the raise each year, see
[VA disability rates history](https://vetkept.com/va-disability-rates-history/). The 2027 cell VA corrected is explained on
[VA's 2027 rate table error](https://vetkept.com/va-2027-rate-table-error/).

## Which file is which year

VA raises the rates on December 1, and people name the table after the year that follows. The files are named by the
date the table took effect.

| File | Effective | Usually called | COLA |
|---|---|---|---|
| `data/2017-12-01.csv` | December 1, 2017 | 2018 rates | 2.0% |
| `data/2018-12-01.csv` | December 1, 2018 | 2019 rates | 2.8% |
| `data/2019-12-01.csv` | December 1, 2019 | 2020 rates | 1.6% |
| `data/2020-12-01.csv` | December 1, 2020 | 2021 rates | 1.3% |
| `data/2021-12-01.csv` | December 1, 2021 | 2022 rates | 5.9% |
| `data/2022-12-01.csv` | December 1, 2022 | 2023 rates | 8.7% |
| `data/2023-12-01.csv` | December 1, 2023 | 2024 rates | 3.2% |
| `data/2024-12-01.csv` | December 1, 2024 | 2025 rates | 2.5% |
| `data/2025-12-01.csv` | December 1, 2025 | 2026 rates | 2.8% |
| `data/2026-12-01.csv` | December 1, 2026 | 2027 rates | 3.6% |

Each CSV has a JSON twin with the same name.

## Quick start

Take the file you need from [`data/`](data). Nothing has to be installed.

```python
import csv
rows = list(csv.DictReader(open('data/2026-12-01.csv')))
next(r['monthly_usd'] for r in rows if r['rating'] == '70' and r['dependents'] == 'spouse')   # '2032.55'
```

```js
import rates from './data/2026-12-01.json' with { type: 'json' };
rates.rates['70'].spouse;   // 2032.55
```

## Files

| File | What is in it |
|---|---|
| `data/<date>.csv` | one table in long format, one row per amount (122 rows) |
| `data/<date>.json` | the same table, nested by rating, plus the error cells and the source |
| `data/all.csv`, `data/all.json` | all ten tables in one file (1,220 rows) |
| `data/cola.csv` | the raise for each date, with SSA's notice, SSA's COLA list, the act and VA's notice |
| `data/federal-register-amounts.csv` | the 38 U.S.C. 1114 and 1115(1) amounts in VA's Federal Register notices |
| `errors/errors.csv`, `errors/ERRORS.md` | the eight cells where VA's table breaks its own rule |
| `errors/corrected.csv` | cells that broke the rule on VA's page and that VA has since corrected, with dates and archive copies |
| `sources.csv` | every source behind each file: URL, read date, SHA-256 and the saved copy |
| `source/` | the saved sources, byte for byte as received |
| `scripts/` | fetch, build and check scripts (Python standard library only) |

### CSV columns

| Column | Meaning |
|---|---|
| `effective_date` | date the table took effect, `YYYY-12-01` |
| `rate_year` | the year people call it (effective year + 1) |
| `rating` | disability rating, 10 to 100 |
| `dependents` | household, see below |
| `kind` | `rate`: the full monthly amount for that household. `add_on`: an amount added to a rate |
| `monthly_usd` | the amount exactly as VA prints it, in US dollars a month |
| `consistent_usd` | the amount the same table's own 100% amounts give under 38 U.S.C. 1115(2). Equal to `monthly_usd` in every cell except the eight in `errors/errors.csv` |

Use `monthly_usd` if you need VA's page as published. Use `consistent_usd` if you need the amount the rule gives. For
what VA actually paid a person, the award letter is the record.

### Dependent status names

| `dependents` | VA's row | Ratings |
|---|---|---|
| `veteran_alone` | Veteran alone (no dependents) | 10 to 100 |
| `spouse` | With spouse (no parents or children) | 30 to 100 |
| `spouse_and_1_parent` | With spouse and 1 parent (no children) | 30 to 100 |
| `spouse_and_2_parents` | With spouse and 2 parents (no children) | 30 to 100 |
| `1_parent` | With 1 parent (no spouse or children) | 30 to 100 |
| `2_parents` | With 2 parents (no spouse or children) | 30 to 100 |
| `1_child` | Veteran with 1 child only (no spouse or parents) | 30 to 100 |
| `1_child_and_spouse` | With 1 child and spouse (no parents) | 30 to 100 |
| `1_child_spouse_and_1_parent` | With 1 child, spouse, and 1 parent | 30 to 100 |
| `1_child_spouse_and_2_parents` | With 1 child, spouse, and 2 parents | 30 to 100 |
| `1_child_and_1_parent` | With 1 child and 1 parent (no spouse) | 30 to 100 |
| `1_child_and_2_parents` | With 1 child and 2 parents (no spouse) | 30 to 100 |
| `each_additional_child_under_18` (add-on) | Each additional child under age 18 | 30 to 100 |
| `each_additional_child_over_18_in_school` (add-on) | Each additional child over age 18 in a qualifying school program | 30 to 100 |
| `spouse_aid_and_attendance` (add-on) | Spouse receiving Aid and Attendance | 30 to 100 |

VA pays nothing extra for dependents below 30%. A household amount is a `rate` plus any add-ons, for example 70% with
a spouse and three children under 18 is `1_child_and_spouse` + 2 × `each_additional_child_under_18`.

## Errors in VA's own tables

| Table | Cell | VA prints | Rule gives |
|---|---|---|---|
| 2019 | 80%, 1 child and 1 parent | 1,940.69 | 1,831.69 |
| 2019 | 90%, 1 child and 1 parent | 2,181.62 | 2,058.62 |
| 2019 | 100%, 1 child and 1 parent | 3,444.70 | 3,307.91 |
| 2019 | 80%, 1 child and 2 parents | 1,849.69 | 1,940.69 |
| 2019 | 90%, 1 child and 2 parents | 2,079.62 | 2,181.62 |
| 2019 | 100%, 1 child and 2 parents | 3,330.71 | 3,444.70 |
| 2021 | 80%, spouse and 2 parents | 2,043.45 | 2,043.35 |
| 2023 | 80%, spouse and 2 parents | 2,353.15 | 2,352.15 |

The arithmetic for each cell, the explanation and the archived copies that show it are in
[`errors/ERRORS.md`](errors/ERRORS.md) and [`errors/errors.csv`](errors/errors.csv).

Corrected by VA: the 2027 table showed 2,383.83 at 80% with 1 parent from December 2 to December 17, 2026. The rule
gives 2,323.83, and VA's page shows 2,323.83 now. Its "Last updated" line says December 17, 2026. Internet Archive
copies: [before](https://web.archive.org/web/20261206172646/https://www.va.gov/disability/compensation-rates/veteran-rates/),
[after](https://web.archive.org/web/20261218001413/https://www.va.gov/disability/compensation-rates/veteran-rates/).
The record is in [`errors/ERRORS.md`](errors/ERRORS.md) and [`errors/corrected.csv`](errors/corrected.csv).

## How the check works

`python scripts/check.py` prints this report and fails if it finds a cell that `errors/errors.csv` does not list.

**The rule inside one table.** 38 U.S.C. 1114 sets the basic amount for each rating. 38 U.S.C. 1115(1) sets the extra
amounts for a veteran rated 100%: (A) a spouse, (B) a spouse and one child, (C) one child, each further child, (D) each
parent, (E) a spouse who needs aid and attendance, (F) each child in school. For 30% to 90%, 38 U.S.C. 1115(2) pays the
same share of each amount as the rating, and the amounts "shall be rounded down to the nearest dollar." So every cell
of a table follows from its 100% column and its "veteran alone" row. Check 1 rebuilds each table that way and compares.

**The rule from one year to the next.** Each year an act of Congress (Public Laws 115-75 to 119-149) raises "each of the
dollar amounts" under 1114 and 1115(1) "by the same percentage" as Social Security benefits. The acts set no rounding
rule. VA's Federal Register notices print each raised amount to the cent, and rounding to the nearest cent reproduces
every amount in those notices from the notice of the year before, in all seven pairs of years with two notices; rounding down or up does not (the tests check all
three). Check 2 takes the year before (from VA's notice, or VA's table for December 2022, when no notice was found),
raises it by SSA's percentage, rounds to the cent, rebuilds the table under 1115(2) and compares.

A cell counts as an error only when both checks give the same different number. Both checks find the same eight cells
and nothing else. An Internet Archive copy may show a cell differently from VA's page today only if VA's page now shows
what both checks give; that cell is listed as corrected by VA. The tests repeat both checks in JavaScript with whole-cent integer arithmetic.

VA's own notices also agree with VA's tables: in all eight years with a notice, the 1114 and 1115(1) amounts behind
VA's table equal the notice to the cent.

## Sources

- VA, "Current Veterans disability compensation rates" and "Past rates" for 2018 to 2026,
  https://www.va.gov/disability/compensation-rates/veteran-rates/ , read December 13, 2026 (the 2027 page again on
  December 18, 2026).
- Internet Archive copies of those pages: the oldest copy of each past-rates page, and a copy of the then current page
  from the year the table was in force (all years from 2019; for 2027, the copies of December 2, December 6 and
  December 18, 2026). Every copy shows the same table as VA's page today, error cells included, except the 2027 cell VA
  corrected: the copies of December 2 and December 6, 2026 show it as first published.
- VA, "Cost of Living Adjustments for Service-Connected Benefits", Federal Register notices for December 2016 to
  December 2025, except December 2022 (not found in the Federal Register).
- SSA, "Cost-of-Living Increase and Other Determinations", Federal Register notices for 2018 to 2027, and SSA's list of
  past COLAs (ssa.gov/oact/cola/colaseries.html, Internet Archive copy of November 29, 2026).
- The Veterans' Compensation Cost-of-Living Adjustment Acts of 2017 to 2026 (govinfo.gov).
- 38 U.S.C. 1114 and 1115, United States Code 2024 edition (govinfo.gov).

`sources.csv` lists the exact address, read date and SHA-256 of every saved file. The files in `source/` are as
received; some Internet Archive copies came gzip-compressed and are kept that way (`.gz`).

## Checks and updates

```
python scripts/build.py                  # writes data/, errors/errors.csv and sources.csv from source/
python scripts/check.py                  # both checks, with a report
python -m unittest discover -s tests     # reads the saved pages again with a second parser, and more
node --test                              # both checks again in JavaScript
```

The Python tests also compare every Internet Archive copy with VA's page, check each saved file against its hash, and
check the COLA against SSA's notice and SSA's list. CI runs all of this on Python 3.12 and 3.14 and Node 20 and 24, and
fails if `data/` differs from what the build writes.

`python scripts/fetch_sources.py --check` compares VA's live pages with the saved copies. If VA corrects a cell or
publishes a new table, run `python scripts/fetch_sources.py --refresh`, then the build and the tests. The check will
then fail until `errors/errors.csv` and `errors/corrected.csv` match what VA prints.

## Limits

- Basic disability compensation only. Not special monthly compensation (SMC), DIC, pension or the clothing allowance.
- The data is VA's published table. It is not a calculation of what any one person is paid, and it is not legal or
  financial advice. The author is a software developer, not affiliated with VA.
- The "consistent" amounts are arithmetic from VA's own numbers. They are not a VA correction.

## Similar work

- [civic-calc-data/payandbah-open-data-2026](https://github.com/civic-calc-data/payandbah-open-data-2026) has the 2018
  to 2026 tables in wide format with military pay. All 1,098 of its VA cells equal `monthly_usd` here (compared
  December 13, 2026).
- [adamreger/va-disability-rates](https://github.com/adamreger/va-disability-rates) has 2020 to 2026 with scraping and
  validation scripts.

This repository adds the 2027 table, the saved sources and archive copies, and the two checks.

## Licence

Code: [MIT](LICENSE). Data: the amounts are from VA and other US federal sources and are in the public domain in the
United States; what is added here (the layout, the error list, the checks' results) is under
[CC BY 4.0](LICENSE-DATA). Credit: "Maksym Zhuk, VA compensation rates, https://github.com/MRRengi/va-compensation-rates".
[`CITATION.cff`](CITATION.cff) has the same.

Found a wrong number? Please open an issue with the cell and the source you compared it with.
