// Run: node --test
// A second implementation of both checks, in whole cents with BigInt, reading only the files in data/ and errors/.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';

const read = (p) => readFileSync(new URL(`../${p}`, import.meta.url), 'utf8');

function parseCsv(text) {
  const rows = [];
  for (const line of text.trim().split('\n')) {
    const cells = [];
    let cur = '', quoted = false;
    for (let i = 0; i < line.length; i++) {
      const ch = line[i];
      if (quoted) {
        if (ch === '"' && line[i + 1] === '"') { cur += '"'; i++; }
        else if (ch === '"') quoted = false;
        else cur += ch;
      } else if (ch === '"') quoted = true;
      else if (ch === ',') { cells.push(cur); cur = ''; }
      else cur += ch;
    }
    cells.push(cur);
    rows.push(cells);
  }
  const [head, ...body] = rows;
  return body.map((r) => Object.fromEntries(head.map((h, i) => [h, r[i]])));
}

const cents = (s) => {
  const [d, c = ''] = s.split('.');
  return BigInt(d) * 100n + BigInt((c + '00').slice(0, 2));
};
const usd = (c) => `${c / 100n}.${String(c % 100n).padStart(2, '0')}`;

const all = parseCsv(read('data/all.csv'));
const errors = parseCsv(read('errors/errors.csv'));
const cola = Object.fromEntries(parseCsv(read('data/cola.csv')).map((r) => [r.effective_date, r.cola_percent]));
const notices = {};
for (const r of parseCsv(read('data/federal-register-amounts.csv'))) {
  (notices[r.effective_date] ??= {})[r.provision] = cents(r.monthly_usd);
}

const tables = {};
for (const r of all) (tables[r.effective_date] ??= {})[`${r.rating}|${r.dependents}`] = cents(r.monthly_usd);
const dates = Object.keys(tables).sort();
const RATINGS = [10, 20, 30, 40, 50, 60, 70, 80, 90, 100];

// The statutory amounts behind a table: 1114 for each rating, 1115(1) A to F and K from the 100% column.
function parts(t) {
  const at = (k) => t[`100|${k}`];
  const alone = at('veteran_alone');
  return {
    basic: Object.fromEntries(RATINGS.map((r) => [r, t[`${r}|veteran_alone`]])),
    A: at('spouse') - alone, B: at('1_child_and_spouse') - alone, C: at('1_child') - alone, D: at('1_parent') - alone,
    K: at('each_additional_child_under_18'), F: at('each_additional_child_over_18_in_school'),
    E: at('spouse') - alone + at('spouse_aid_and_attendance'),
  };
}
function fromNotice(n) {
  return {
    basic: Object.fromEntries(RATINGS.map((r) => [r, n[`1114 ${r}%`]])),
    A: n['1115(1)(A)'], B: n['1115(1)(B)'], C: n['1115(1)(C)'], D: n['1115(1)(D)'], E: n['1115(1)(E)'], F: n['1115(1)(F)'],
    K: n['1115(1)(B) and (C), each further child'],
  };
}
// 38 U.S.C. 1115(2): the rating's share, rounded down to the whole dollar.
const share = (amount, r) => (r === 100 ? amount : ((amount * BigInt(r)) / 10000n) * 100n);
// Raise by a percentage given to one decimal place and round to the nearest cent, half a cent up.
function raise(p, pct) {
  const tenths = BigInt(Math.round(Number(pct) * 10));
  const up = (c) => (c * (1000n + tenths) + 500n) / 1000n;
  const out = { basic: {} };
  for (const r of RATINGS) out.basic[r] = up(p.basic[r]);
  for (const k of 'ABCDEFK') out[k] = up(p[k]);
  return out;
}
function build(p) {
  const t = {};
  for (const r of RATINGS) {
    const a = p.basic[r];
    t[`${r}|veteran_alone`] = a;
    if (r < 30) continue;
    const [A, B, C, D] = ['A', 'B', 'C', 'D'].map((k) => share(p[k], r));
    Object.assign(t, {
      [`${r}|spouse`]: a + A, [`${r}|spouse_and_1_parent`]: a + A + D, [`${r}|spouse_and_2_parents`]: a + A + 2n * D,
      [`${r}|1_parent`]: a + D, [`${r}|2_parents`]: a + 2n * D,
      [`${r}|1_child`]: a + C, [`${r}|1_child_and_spouse`]: a + B, [`${r}|1_child_spouse_and_1_parent`]: a + B + D,
      [`${r}|1_child_spouse_and_2_parents`]: a + B + 2n * D, [`${r}|1_child_and_1_parent`]: a + C + D,
      [`${r}|1_child_and_2_parents`]: a + C + 2n * D,
      [`${r}|each_additional_child_under_18`]: share(p.K, r), [`${r}|each_additional_child_over_18_in_school`]: share(p.F, r),
      [`${r}|spouse_aid_and_attendance`]: share(p.E, r) - A,
    });
  }
  return t;
}
const off = (expected, printed) => Object.keys(printed).filter((k) => expected[k] !== printed[k]).sort();

test('each table has 122 cells', () => {
  assert.equal(dates.length, 10);
  for (const d of dates) assert.equal(Object.keys(tables[d]).length, 122);
});

test("own rule and the year before plus the raise flag exactly the cells in errors.csv", () => {
  const found = [];
  for (const d of dates) {
    const own = off(build(parts(tables[d])), tables[d]);
    const prev = `${Number(d.slice(0, 4)) - 1}-12-01`;
    const base = notices[prev] ? fromNotice(notices[prev]) : parts(tables[prev]);
    const expected = build(raise(base, cola[d]));
    assert.deepEqual(off(expected, tables[d]), own, d);
    const ownTable = build(parts(tables[d]));
    for (const k of own) {
      assert.equal(expected[k], ownTable[k], `${d} ${k}`);
      found.push(`${d}|${k}|${usd(tables[d][k])}|${usd(ownTable[k])}`);
    }
  }
  const listed = errors.map((e) => `${e.effective_date}|${e.rating}|${e.dependents}|${e.va_prints}|${e.rule_gives}`);
  assert.deepEqual(found.sort(), listed.sort());
  assert.equal(found.length, 8);
});

test("VA's notices: each follows from the one before, and each equals VA's table", () => {
  for (const d of Object.keys(notices).sort()) {
    const n = fromNotice(notices[d]);
    if (tables[d]) assert.deepEqual(parts(tables[d]), n, d);
    const prev = `${Number(d.slice(0, 4)) - 1}-12-01`;
    if (notices[prev]) assert.deepEqual(raise(fromNotice(notices[prev]), cola[d]), n, d);
  }
});

test('the 2027 cell VA corrected: 80% with 1 parent', () => {
  const t = tables['2026-12-01'];
  assert.equal(usd(t['80|1_parent']), '2323.83');
  assert.equal(usd(t['80|veteran_alone'] + share(t['100|1_parent'] - t['100|veteran_alone'], 80)), '2323.83');
  assert.equal(usd(t['80|2_parents'] - t['80|veteran_alone']), '292.00');
  const fixed = parseCsv(read('errors/corrected.csv'));
  assert.deepEqual(fixed.map((f) => [f.effective_date, f.rating, f.dependents, f.va_printed, f.va_prints_now, f.rule_gives]),
    [['2026-12-01', '80', '1_parent', '2383.83', '2323.83', '2323.83']]);
  for (const f of fixed) {
    const rule = build(parts(tables[f.effective_date]))[`${f.rating}|${f.dependents}`];
    assert.equal(usd(rule), f.va_prints_now);
    assert.equal(usd(tables[f.effective_date][`${f.rating}|${f.dependents}`]), f.va_prints_now);
    assert.notEqual(cents(f.va_printed), rule);
  }
});
