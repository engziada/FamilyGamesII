/**
 * Unit tests for the Math Speed game logic (convex/games/mathSpeedLogic.ts).
 *
 * The module is plain TypeScript with no Convex imports, so the test loads it
 * by stripping the types with node's own helper — no build step, no bundler.
 *
 *   npm test
 */
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { stripTypeScriptTypes } from 'node:module';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const here = path.dirname(fileURLToPath(import.meta.url));
const source = readFileSync(
  path.join(here, '..', '..', 'convex', 'games', 'mathSpeedLogic.ts'),
  'utf8'
);
const code = stripTypeScriptTypes(source);
const logic = await import(
  'data:text/javascript;base64,' + Buffer.from(code).toString('base64')
);

const { generateProblem, pointsForAnswer, formatProblem, BASE_POINTS, SPEED_BONUS_MAX } = logic;

/** Small deterministic PRNG so a failing case is reproducible. */
function seeded(seed) {
  let s = seed >>> 0;
  return () => {
    s = (s * 1664525 + 1013904223) >>> 0;
    return s / 4294967296;
  };
}

const BANDS = ['kids', 'juniors', 'family', undefined];

test('every problem is well formed for every age band', () => {
  for (const band of BANDS) {
    const rng = seeded(42);
    for (let i = 0; i < 500; i++) {
      const p = generateProblem(band, rng);
      assert.ok(Number.isInteger(p.a) && Number.isInteger(p.b), `operands must be integers: ${JSON.stringify(p)}`);
      assert.ok(p.a > 0 && p.b > 0, `operands must be positive: ${JSON.stringify(p)}`);
      assert.ok(['+', '-', '×'].includes(p.op), `unknown op: ${p.op}`);
      const expected = p.op === '+' ? p.a + p.b : p.op === '-' ? p.a - p.b : p.a * p.b;
      assert.equal(p.answer, expected, `answer must match ${p.a} ${p.op} ${p.b}`);
      assert.ok(Number.isInteger(p.answer));
    }
  }
});

test('problems stay easy: sums fit the band and subtraction never goes negative', () => {
  for (const band of BANDS) {
    const rng = seeded(7);
    for (let i = 0; i < 500; i++) {
      const p = generateProblem(band, rng);
      assert.ok(p.answer >= 0, `negative answer: ${formatProblem(p)}`);
      if (band === 'kids') {
        assert.notEqual(p.op, '×', 'kids band must not multiply');
        assert.ok(p.a <= 10 && p.b <= 10, `kids operands too big: ${formatProblem(p)}`);
      }
      if (band === 'juniors') {
        assert.ok(p.a <= 20 && p.b <= 20, `juniors operands too big: ${formatProblem(p)}`);
      }
      if (band === 'family' || band === undefined) {
        assert.ok(p.a <= 50 && p.b <= 50, `family operands too big: ${formatProblem(p)}`);
      }
    }
  }
});

test('multiplication uses times-table factors, never 1', () => {
  const rng = seeded(2026);
  let seen = 0;
  for (let i = 0; i < 2000 && seen < 50; i++) {
    const p = generateProblem('family', rng);
    if (p.op !== '×') continue;
    seen++;
    assert.ok(p.a >= 2 && p.a <= 12, `factor out of range: ${p.a}`);
    assert.ok(p.b >= 2 && p.b <= 12, `factor out of range: ${p.b}`);
  }
  assert.ok(seen > 0, 'expected some multiplication problems');
});

test('same seed gives the same problem', () => {
  const first = generateProblem('family', seeded(99));
  const second = generateProblem('family', seeded(99));
  assert.deepEqual(first, second);
});

test('an instant correct answer scores the full speed bonus', () => {
  assert.equal(pointsForAnswer(0, 15), BASE_POINTS + SPEED_BONUS_MAX);
  assert.equal(pointsForAnswer(0, 15), 20);
});

test('an answer at the buzzer scores the base points only', () => {
  assert.equal(pointsForAnswer(15_000, 15), BASE_POINTS);
  assert.equal(pointsForAnswer(15_000, 15), 10);
});

test('points fall as the answer takes longer', () => {
  const limit = 15;
  let previous = Infinity;
  for (let ms = 0; ms <= limit * 1000; ms += 250) {
    const points = pointsForAnswer(ms, limit);
    assert.ok(points <= previous, `points rose at ${ms}ms: ${points} > ${previous}`);
    assert.ok(points >= BASE_POINTS && points <= BASE_POINTS + SPEED_BONUS_MAX, `out of range: ${points}`);
    previous = points;
  }
});

test('half the round gone scores about half the bonus', () => {
  assert.equal(pointsForAnswer(7_500, 15), 15);
});

test('elapsed time outside the round is clamped', () => {
  assert.equal(pointsForAnswer(-500, 15), BASE_POINTS + SPEED_BONUS_MAX);
  assert.equal(pointsForAnswer(60_000, 15), BASE_POINTS);
  assert.equal(pointsForAnswer(0, 0), BASE_POINTS + SPEED_BONUS_MAX);
});

test('speed is worth real points: fast beats slow by a full bonus', () => {
  const fast = pointsForAnswer(1_000, 15);
  const slow = pointsForAnswer(14_000, 15);
  assert.ok(fast - slow >= 8, `speed gap too small: ${fast} vs ${slow}`);
});
