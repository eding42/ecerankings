// Offline tests for sorting the ranking table by trend movement.
// Run: node --test tests/frontend/trend-sort.test.mjs
// site/core/rank.js is an ES module under a non-module package scope, so load it
// through a data: URL instead of a plain import.

import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import path from 'node:path';
import vm from 'node:vm';
import * as history from '../../site/core/rank-history.js';

const here = path.dirname(fileURLToPath(import.meta.url));
const root = path.join(here, '..', '..');
const siteDir = path.join(root, 'site');
const src = readFileSync(path.join(siteDir, 'core', 'rank.js'), 'utf8');
const R = await import('data:text/javascript,' + encodeURIComponent(src));

const rows = [
  { id: 'a', rank: 1, name: 'Alpha' },
  { id: 'b', rank: 2, name: 'Beta' },
  { id: 'c', rank: 3, name: 'Gamma' },
  { id: 'd', rank: 4, name: 'Delta' },
  { id: 'e', rank: 5, name: 'Epsilon' },
];

test('net movement is initial rank minus final rank; null endpoints have no delta', () => {
  assert.equal(R.netRankMovement([{ year: 2016, rank: 30 }, { year: 2025, rank: 15 }]), 15);
  assert.equal(R.netRankMovement([{ year: 2016, rank: 10 }, { year: 2025, rank: 30 }]), -20);
  assert.equal(R.netRankMovement([{ year: 2016, rank: 7 }, { year: 2025, rank: 7 }]), 0);
  // Only the endpoints matter, not the path taken between them.
  assert.equal(R.netRankMovement([
    { year: 2016, rank: 4 }, { year: 2020, rank: 40 }, { year: 2025, rank: 2 },
  ]), 2);
  assert.equal(R.netRankMovement([{ year: 2016, rank: null }, { year: 2025, rank: 2 }]), null);
  assert.equal(R.netRankMovement([{ year: 2016, rank: 4 }, { year: 2025, rank: null }]), null);
  assert.equal(R.netRankMovement([{ year: 2020, rank: 4 }]), null);
  assert.equal(R.netRankMovement([]), null);
  assert.equal(R.netRankMovement(undefined), null);
});

test('the Trend header cycles score order, most improved, then least improved', () => {
  assert.equal(R.nextTrendSort('score'), 'improved');
  assert.equal(R.nextTrendSort('improved'), 'declined');
  assert.equal(R.nextTrendSort('declined'), 'score');
  assert.equal(R.nextTrendSort('unknown'), 'score');
});

test('most improved puts the largest gain first, with ties in score order and missing trends last', () => {
  const moved = new Map([
    ['a', 2], ['b', 15], ['c', 0], ['d', null], ['e', -20],
  ]);
  const sorted = R.sortRowsByTrend(rows, 'improved', (r) => moved.get(r.id));
  assert.deepEqual(sorted.map((r) => r.id), ['b', 'a', 'c', 'e', 'd']);
  // The original score order is untouched.
  assert.deepEqual(rows.map((r) => r.id), ['a', 'b', 'c', 'd', 'e']);
});

test('least improved puts the largest drop first, with ties in score order and missing trends last', () => {
  const moved = new Map([
    ['a', -2], ['b', 15], ['c', 0], ['d', -20], ['e', null],
  ]);
  const sorted = R.sortRowsByTrend(rows, 'declined', (r) => moved.get(r.id));
  assert.deepEqual(sorted.map((r) => r.id), ['d', 'a', 'c', 'b', 'e']);
});

test('equal movements fall back to score rank, including when every trend is missing', () => {
  const tied = [
    { id: 'b', rank: 2 }, { id: 'a', rank: 1 }, { id: 'c', rank: 3 },
  ];
  assert.deepEqual(
    R.sortRowsByTrend(tied, 'improved', () => 4).map((r) => r.id),
    ['a', 'b', 'c'],
  );
  assert.deepEqual(
    R.sortRowsByTrend(tied, 'declined', () => 4).map((r) => r.id),
    ['a', 'b', 'c'],
  );
  assert.deepEqual(
    R.sortRowsByTrend(tied, 'improved', () => null).map((r) => r.id),
    ['a', 'b', 'c'],
  );
});

test('score mode leaves the default ranking order alone', () => {
  const sorted = R.sortRowsByTrend(rows, 'score', () => NaN);
  assert.deepEqual(sorted.map((r) => r.id), ['a', 'b', 'c', 'd', 'e']);
});

test('comparison windows stay disjoint and exclude partial years', () => {
  assert.equal(R.trendWindows({ from: 2025, to: 2026 }, 2025), null);
  for (let completeYears = 2; completeYears <= 10; completeYears++) {
    const length = completeYears < 4 ? 1 : completeYears < 6 ? 2 : 3;
    const last = 2015 + completeYears;
    assert.deepEqual(R.trendWindows({ from: 2016, to: 2026 }, last), {
      early: { from: 2016, to: 2015 + length },
      late: { from: last - length + 1, to: last },
    });
  }
});

test('both windows rank only the same top 100 schools, including in the world view', () => {
  const sel = { from: 2016, to: 2025, region: 'world', areas: ['x'] };
  const schools = Array.from({ length: 102 }, (_, index) => ({ id: String(index) }));
  const data = new Map([['x', [
    { i: '0', y: 2016, p: 1, a: 1 }, { i: '0', y: 2018, p: 1, a: 4 },
    { i: '0', y: 2023, p: 1, a: 3 },
    { i: '1', y: 2016, p: 1, a: 4 }, { i: '1', y: 2025, p: 1, a: 4 },
    { i: '2', y: 2025, p: 1, a: 1 },
    { i: '100', y: 2018, p: 1, a: 100 }, { i: '101', y: 2023, p: 1, a: 100 },
  ]]]);
  const result = R.compareTrendRanks(sel, data, {}, schools, R.trendWindows(sel, 2025));
  assert.equal(result.size, 100);
  assert.deepEqual(result.get('0'), { early: 1, late: 2 });
  assert.deepEqual(result.get('1'), { early: 2, late: 1 });
  assert.deepEqual(result.get('2'), { early: null, late: 3 });
  assert.equal(result.has('100'), false);
});

test('the table engine filters and sorts through the shared trend helpers', () => {
  const mainSource = readFileSync(path.join(siteDir, 'core', 'engine.js'), 'utf8');
  const context = vm.createContext({
    ...history, ...R, console, setTimeout, clearTimeout,
    document: { readyState: 'loading', addEventListener() {} },
  });
  const script = mainSource
    .replace(/^import [\s\S]*? from '[^']+';$/gm, '')
    .replace(/^export (async function|function|const|let|var)\s+/gm, '$1 ')
    .replace(/^export \{[\s\S]*?\};?\s*$/gm, '');
  vm.runInContext(script, context);
  const app = vm.runInContext('app', context);

  const data = new Map([['x', [
    { i: 'a', n: 'Alpha', y: 2020, p: 1, a: 1 },
    { i: 'b', n: 'Beta', y: 2020, p: 1, a: 3 },
    { i: 'c', n: 'Gamma', y: 2020, p: 1, a: 2 },
    { i: 'a', n: 'Alpha', y: 2022, p: 1, a: 3 },
    { i: 'c', n: 'Gamma', y: 2022, p: 1, a: 2 },
    { i: 'b', n: 'Beta', y: 2022, p: 1, a: 1 },
    { i: 'b', n: 'Beta', y: 2021, p: 1, a: 1 },
  ]]]);
  const sel = { from: 2020, to: 2023, region: 'world', areas: ['x'] };
  const rankings = R.computeRankings(sel, data, {
    a: { name: 'Alpha', country: 'US' },
    b: { name: 'Beta', country: 'US' },
    c: { name: 'Gamma', country: 'US' },
  });
  app.result = {
    sel, data, rows: rankings, windows: R.trendWindows(sel, 2023)
  };

  app.sort = 'improved';
  assert.deepEqual(vm.runInContext('filteredRows()', context).map((r) => r.id), ['a', 'c', 'b']);
  app.sort = 'declined';
  assert.deepEqual(vm.runInContext('filteredRows()', context).map((r) => r.id), ['b', 'c', 'a']);
  app.sort = 'score';
  assert.deepEqual(vm.runInContext('filteredRows()', context).map((r) => r.id), rankings.map((r) => r.id));
});

test('engine and every sister site expose the Trend sort control', () => {
  for (const rel of ['index.html', 'biology/index.html', 'earth-space/index.html']) {
    const html = readFileSync(path.join(siteDir, rel), 'utf8');
    assert.match(html, /class="[^"]*trend-cell[^"]*"\s+aria-sort="none"/, rel);
    assert.match(html, /<button[^>]+data-sort="trend"/, rel);
  }
  const engineJs = readFileSync(path.join(siteDir, 'core', 'engine.js'), 'utf8');
  assert.match(engineJs, /sortRowsByTrend/, 'engine.js uses the shared trend sort');
  assert.match(engineJs, /nextTrendSort/, 'engine.js cycles the trend sort');
  assert.match(engineJs, /aria-sort/, 'engine.js reports the sort state');
  for (const rel of ['main.js', 'biology/main.js', 'earth-space/main.js']) {
    const js = readFileSync(path.join(siteDir, rel), 'utf8');
    assert.match(js, /initRankingsApp/, `${rel} boots the shared engine`);
  }
  for (const rel of ['index.html', 'biology/index.html', 'earth-space/index.html']) {
    const html = readFileSync(path.join(siteDir, rel), 'utf8');
    assert.match(html, /data-sort="trend"/, `${rel} has the trend sort control`);
  }
});
