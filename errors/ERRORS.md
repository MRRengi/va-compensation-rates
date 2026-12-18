# Errors in VA's own compensation rate tables

Written by `scripts/build.py` from `errors/errors.csv`. Do not edit by hand.

Each cell below is printed on VA's rate page, and each one disagrees with the rest of the same VA table. The
rule is 38 U.S.C. 1115: for 30% to 90%, each amount for a dependent is the rating's share of the 100% amount,
rounded down to the whole dollar, and it is added to the "veteran alone" amount. Every other cell of every
table from December 2017 to December 2026 follows that rule to the cent.

Each cell is found twice: once from the table's own 100% amounts ("rule gives"), and once from the year before
raised by that year's cost-of-living adjustment ("year before raised"). Both give the same number every time.
See the README for how the checks work.

The data files keep what VA prints, in `monthly_usd`. The number the rule gives is in `consistent_usd`.

These are errors on VA's published pages. They do not show what VA paid anyone. For that, the award letter is
the record.

## The 2019 table (effective December 1, 2018)

VA page: https://www.va.gov/disability/compensation-rates/veteran-rates/past-rates-2019/

### 80%, with 1 child and 1 parent

- VA prints: **$1,940.69**
- Rule gives: **$1,831.69** (veteran alone 1631.69 + 1 child 91.00 (80% of 113.99, rounded down) + parent 109.00 (80% of 136.79, rounded down) = 1831.69)
- Year before raised by 2.8%: $1,831.69
- Difference: $109.00
- What is wrong: Rows shifted: the '1 child and 1 parent' row shows the '1 child and 2 parents' amount.
- Seen on: va.gov, read 2026-12-13; [Internet Archive copy of 2019-10-19](https://web.archive.org/web/20191019204616/https://www.va.gov/disability/compensation-rates/veteran-rates/); [Internet Archive copy of 2020-09-19](https://web.archive.org/web/20200919144537/https://www.va.gov/disability/compensation-rates/veteran-rates/past-rates-2019/)

### 80%, with 1 child and 2 parents

- VA prints: **$1,849.69**
- Rule gives: **$1,940.69** (veteran alone 1631.69 + 1 child 91.00 (80% of 113.99, rounded down) + parent 109.00 (80% of 136.79, rounded down) + parent 109.00 (80% of 136.79, rounded down) = 1940.69)
- Year before raised by 2.8%: $1,940.69
- Difference: -$91.00
- What is wrong: Rows shifted: the '1 child and 2 parents' row repeats the '2 parents' (no children) amount.
- Seen on: va.gov, read 2026-12-13; [Internet Archive copy of 2019-10-19](https://web.archive.org/web/20191019204616/https://www.va.gov/disability/compensation-rates/veteran-rates/); [Internet Archive copy of 2020-09-19](https://web.archive.org/web/20200919144537/https://www.va.gov/disability/compensation-rates/veteran-rates/past-rates-2019/)

### 90%, with 1 child and 1 parent

- VA prints: **$2,181.62**
- Rule gives: **$2,058.62** (veteran alone 1833.62 + 1 child 102.00 (90% of 113.99, rounded down) + parent 123.00 (90% of 136.79, rounded down) = 2058.62)
- Year before raised by 2.8%: $2,058.62
- Difference: $123.00
- What is wrong: Rows shifted: the '1 child and 1 parent' row shows the '1 child and 2 parents' amount.
- Seen on: va.gov, read 2026-12-13; [Internet Archive copy of 2019-10-19](https://web.archive.org/web/20191019204616/https://www.va.gov/disability/compensation-rates/veteran-rates/); [Internet Archive copy of 2020-09-19](https://web.archive.org/web/20200919144537/https://www.va.gov/disability/compensation-rates/veteran-rates/past-rates-2019/)

### 90%, with 1 child and 2 parents

- VA prints: **$2,079.62**
- Rule gives: **$2,181.62** (veteran alone 1833.62 + 1 child 102.00 (90% of 113.99, rounded down) + parent 123.00 (90% of 136.79, rounded down) + parent 123.00 (90% of 136.79, rounded down) = 2181.62)
- Year before raised by 2.8%: $2,181.62
- Difference: -$102.00
- What is wrong: Rows shifted: the '1 child and 2 parents' row repeats the '2 parents' (no children) amount.
- Seen on: va.gov, read 2026-12-13; [Internet Archive copy of 2019-10-19](https://web.archive.org/web/20191019204616/https://www.va.gov/disability/compensation-rates/veteran-rates/); [Internet Archive copy of 2020-09-19](https://web.archive.org/web/20200919144537/https://www.va.gov/disability/compensation-rates/veteran-rates/past-rates-2019/)

### 100%, with 1 child and 1 parent

- VA prints: **$3,444.70**
- Rule gives: **$3,307.91** (veteran alone 3057.13 + 1 child 113.99 + parent 136.79 = 3307.91)
- Year before raised by 2.8%: $3,307.91
- Difference: $136.79
- What is wrong: Rows shifted: the '1 child and 1 parent' row shows the '1 child and 2 parents' amount.
- Seen on: va.gov, read 2026-12-13; [Internet Archive copy of 2019-10-19](https://web.archive.org/web/20191019204616/https://www.va.gov/disability/compensation-rates/veteran-rates/); [Internet Archive copy of 2020-09-19](https://web.archive.org/web/20200919144537/https://www.va.gov/disability/compensation-rates/veteran-rates/past-rates-2019/)

### 100%, with 1 child and 2 parents

- VA prints: **$3,330.71**
- Rule gives: **$3,444.70** (veteran alone 3057.13 + 1 child 113.99 + parent 136.79 + parent 136.79 = 3444.70)
- Year before raised by 2.8%: $3,444.70
- Difference: -$113.99
- What is wrong: Rows shifted: the '1 child and 2 parents' row repeats the '2 parents' (no children) amount.
- Seen on: va.gov, read 2026-12-13; [Internet Archive copy of 2019-10-19](https://web.archive.org/web/20191019204616/https://www.va.gov/disability/compensation-rates/veteran-rates/); [Internet Archive copy of 2020-09-19](https://web.archive.org/web/20200919144537/https://www.va.gov/disability/compensation-rates/veteran-rates/past-rates-2019/)

## The 2021 table (effective December 1, 2020)

VA page: https://www.va.gov/disability/compensation-rates/veteran-rates/past-rates-2021/

### 80%, with spouse and 2 parents

- VA prints: **$2,043.45**
- Rule gives: **$2,043.35** (veteran alone 1679.35 + spouse 140.00 (80% of 175.43, rounded down) + parent 112.00 (80% of 140.79, rounded down) + parent 112.00 (80% of 140.79, rounded down) = 2043.35)
- Year before raised by 1.3%: $2,043.35
- Difference: $0.10
- What is wrong: Ten cents more than veteran alone plus the spouse amount plus two parent amounts of the same table.
- Seen on: va.gov, read 2026-12-13; [Internet Archive copy of 2021-05-04](https://web.archive.org/web/20210504131609/https://www.va.gov/disability/compensation-rates/veteran-rates/); [Internet Archive copy of 2021-12-20](https://web.archive.org/web/20211220140433/https://www.va.gov/disability/compensation-rates/veteran-rates/past-rates-2021/)

## The 2023 table (effective December 1, 2022)

VA page: https://www.va.gov/disability/compensation-rates/veteran-rates/past-rates-2023/

### 80%, with spouse and 2 parents

- VA prints: **$2,353.15**
- Rule gives: **$2,352.15** (veteran alone 1933.15 + spouse 161.00 (80% of 201.94, rounded down) + parent 129.00 (80% of 162.07, rounded down) + parent 129.00 (80% of 162.07, rounded down) = 2352.15)
- Year before raised by 8.7%: $2,352.15
- Difference: $1.00
- What is wrong: One dollar more than veteran alone plus the spouse amount plus two parent amounts of the same table.
- Seen on: va.gov, read 2026-12-13; [Internet Archive copy of 2023-05-14](https://web.archive.org/web/20230514202602/https://www.va.gov/disability/compensation-rates/veteran-rates/); [Internet Archive copy of 2023-12-03](https://web.archive.org/web/20231203004047/https://www.va.gov/disability/compensation-rates/veteran-rates/past-rates-2023/)

## Corrected by VA

These cells broke the same rule on VA's page, and VA has since corrected them. They are no longer errors.
The data files hold what VA's page shows now. `errors/corrected.csv` has the same record.

### The 2027 table, 80%, with 1 parent

- VA's page showed: **$2,383.83**, from December 2 to December 17, 2026
- VA's page shows now: **$2,323.83**, the amount the rule gives (veteran alone 2177.83 + parent 146.00 (80% of 182.58, rounded down) = 2323.83)
- What happened: That was sixty dollars more than veteran alone plus one parent amount of the same table. VA changed the cell on December 17, 2026, the date in the page's "Last updated" line.
- VA page: https://www.va.gov/disability/compensation-rates/veteran-rates/
- Before: [Internet Archive copy of 2026-12-02](https://web.archive.org/web/20261202061431/https://www.va.gov/disability/compensation-rates/veteran-rates/); [Internet Archive copy of 2026-12-06](https://web.archive.org/web/20261206172646/https://www.va.gov/disability/compensation-rates/veteran-rates/)
- Now: va.gov, read 2026-12-18; [Internet Archive copy of 2026-12-18](https://web.archive.org/web/20261218001413/https://www.va.gov/disability/compensation-rates/veteran-rates/)

## Sources

- VA's rate pages, saved in `source/va/live/`, and Internet Archive copies in `source/va/archive/`.
- 38 U.S.C. 1115, saved in `source/uscode/38-usc-1115.htm`.
- The COLA for each year: SSA's Federal Register notices, in `data/cola.csv`.
- The eight cells are also listed on https://vetkept.com/va-disability-rates-history/ . More on the
  2027 cell VA corrected: https://vetkept.com/va-2027-rate-table-error/ .
