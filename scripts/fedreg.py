"""Reads the numbers out of the saved Federal Register notices (plain text from federalregister.gov).

va_notice(text) -> the 38 U.S.C. 1114 amounts for 10% to 100% and the 1115(1) amounts A to F, plus K (each further
                   child, printed after the semicolon on the B and C lines), all as Decimal.
ssa_cola(text)  -> (year the increase begins, percentage as Decimal), from SSA's "Cost-of-Living Increase and Other
                   Determinations" notice.
"""
import re
from decimal import Decimal

DOTS = r'\.{2,}\s*\$?'


def amount(s):
    return Decimal(s.replace(',', '').rstrip('.'))


def va_notice(text):
    out = {'1114': {}}
    for r in range(10, 101, 10):
        m = re.search(rf'^\s*{r}{DOTS}([\d,]+\.\d\d)', text, re.M)
        if not m:
            raise ValueError(f'1114 amount for {r}% not found')
        out['1114'][str(r)] = amount(m.group(1))
    for x in 'ABCDEF':
        m = re.search(rf'1115\(1\)\({x}\){DOTS}([\d,]+\.\d\d)(?:;\s*([\d,]+\.\d\d))?', text)
        if not m:
            raise ValueError(f'1115(1)({x}) not found')
        out[x] = amount(m.group(1))
        if x in 'BC':
            k = amount(m.group(2))
            if 'K' in out and out['K'] != k:
                raise ValueError('the B and C lines print different amounts for each further child')
            out['K'] = k
    return out


def ssa_cola(text):
    flat = re.sub(r'\s+', ' ', text)
    m = re.search(r'beginning December (\d{4}),? a cost-of-living benefit increase of (\d+(?:\.\d+)?) percent', flat)
    if not m:
        raise ValueError('COLA sentence not found')
    return int(m.group(1)), Decimal(m.group(2))


def va_notice_pct(text):
    """The percentage VA's own notice says it applied."""
    flat = re.sub(r'\s+', ' ', text)
    m = re.search(r'(\d+(?:\.\d+)?)(?: percent|%) cost-of-living increase', flat)
    return Decimal(m.group(1)) if m else None
