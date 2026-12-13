"""How VA builds its compensation table from the law, and how one year follows from the year before.

38 U.S.C. 1114 sets the basic monthly amount for each rating (10% to 100%).
38 U.S.C. 1115(1) sets the extra amounts for dependents of a veteran rated 100%:
  A  a spouse
  B  a spouse and one child (the notice also prints the amount for each further child, which is K)
  C  one child and no spouse
  K  each child after the first
  D  each dependent parent
  E  a spouse who needs aid and attendance (paid instead of A)
  F  each child aged 18 to 23 in school (paid instead of the child amount)
38 U.S.C. 1115(2): a veteran rated 30% to 90% gets the same share of each 1115(1) amount as the rating, and "The
amounts payable under this paragraph, if not a multiple of $1, shall be rounded down to the nearest dollar."

Each yearly cost-of-living act raises "each of the dollar amounts" under 1114 and 1115(1) "by the same percentage" as
Social Security benefits (section 2(b) and 2(c) of each act). The acts do not say how to round. VA's Federal Register
notices print every raised amount in dollars and cents; rounding to the nearest cent, half a cent up, reproduces every
amount in those notices from the notice of the year before (tests/test_data.py checks this). That is the rule used here.

All arithmetic is in Decimal, so no amount depends on floating point.
"""
from decimal import Decimal as D, ROUND_HALF_UP, ROUND_FLOOR

RATINGS = [str(r) for r in range(10, 101, 10)]
PARTS = 'ABCKDEF'
CENT, DOLLAR = D('0.01'), D('1')


def dec(v):
    return D(str(v))


def cent(v):
    return v.quantize(CENT, rounding=ROUND_HALF_UP)


def components(t):
    """The 1114 and 1115(1) amounts behind a VA table (rating -> row, as returned by vaparse.parse)."""
    h = {k: dec(v) for k, v in t['100'].items()}
    return {'1114': {r: dec(t[r] if not isinstance(t[r], dict) else t[r]['alone']) for r in RATINGS},
            'A': h['spouse'] - h['alone'], 'B': h['childSpouse'] - h['alone'], 'C': h['child'] - h['alone'],
            'K': h['addChild'], 'D': h['p1'] - h['alone'], 'E': h['spouse'] - h['alone'] + h['aa'], 'F': h['addSchool']}


def raise_by(c, pct):
    """Every 1114 and 1115(1) amount raised by pct percent and rounded to the cent."""
    k = 1 + dec(pct) / 100
    out = {'1114': {r: cent(v * k) for r, v in c['1114'].items()}}
    for x in PARTS:
        out[x] = cent(c[x] * k)
    return out


def share(v, rating):
    """38 U.S.C. 1115(2): the rating's share of a 1115(1) amount, rounded down to the dollar."""
    return v if rating == 100 else (v * rating / 100).quantize(DOLLAR, rounding=ROUND_FLOOR)


def table(c):
    """The full VA table that a set of 1114 and 1115(1) amounts gives. Values are Decimal."""
    t = {}
    for r in RATINGS:
        a = c['1114'][r]
        n = int(r)
        if n < 30:
            t[r] = a
            continue
        A, B, C, Dp = (share(c[x], n) for x in 'ABCD')
        t[r] = {'alone': a, 'spouse': a + A, 'spouse1p': a + A + Dp, 'spouse2p': a + A + 2 * Dp,
                'p1': a + Dp, 'p2': a + 2 * Dp, 'aa': share(c['E'], n) - A,
                'child': a + C, 'childSpouse': a + B, 'childSpouse1p': a + B + Dp, 'childSpouse2p': a + B + 2 * Dp,
                'child1p': a + C + Dp, 'child2p': a + C + 2 * Dp,
                'addChild': share(c['K'], n), 'addSchool': share(c['F'], n)}
    return t


def mismatches(expected, printed):
    """Cells where VA's printed table differs from the expected one: [(rating, key, printed, expected)]."""
    out = []
    for r in RATINGS:
        e, p = expected[r], printed[r]
        if not isinstance(e, dict):
            if dec(p) != e:
                out.append((r, '', dec(p), e))
            continue
        for k, v in e.items():
            if dec(p[k]) != v:
                out.append((r, k, dec(p[k]), v))
    return out
