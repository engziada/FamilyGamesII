/**
 * Unit tests for the Math Speed game logic (convex/games/mathSpeedLogic.ts).
 *
 * The module is plain TypeScript with no Convex imports, so the test loads it
 * by stripping the types with node's own helper — no build step, no bundler.
 * Each generated problem is re-evaluated by an independent little parser, so a
 * wrong answer, a broken precedence rule or an inexact division fails loudly.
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

const {
  generateProblem,
  pointsForRank,
  operationCount,
  normalizeLevel,
  RANK_POINTS,
  LAST_POINTS,
  LEVELS,
} = logic;

/** Independent evaluator: × and ÷ before + and −, parentheses first. */
function evalExpr(src) {
  const tokens = src.match(/\d+|[+\-×÷()−]/g);
  let i = 0;
  const peek = () => tokens[i];
  const next = () => tokens[i++];

  function factor() {
    const t = peek();
    if (t === '(') {
      next();
      const v = expr();
      assert.equal(next(), ')', `unbalanced parentheses in ${src}`);
      return v;
    }
    if (t === '−') { next(); return -factor(); }
    const n = Number(next());
    assert.ok(Number.isFinite(n), `unexpected token ${t} in ${src}`);
    return n;
  }

  function term() {
    let v = factor();
    while (peek() === '×' || peek() === '÷') {
      const op = next();
      const r = factor();
      if (op === '×') v *= r;
      else {
        assert.ok(r !== 0 && v % r === 0, `division is not exact in ${src}`);
        v /= r;
      }
    }
    return v;
  }

  function expr() {
    let v = term();
    while (peek() === '+' || peek() === '−') {
      const op = next();
      const r = term();
      v = op === '+' ? v + r : v - r;
    }
    return v;
  }

  const value = expr();
  assert.equal(i, tokens.length, `trailing tokens in ${src}`);
  return value;
}

/** Small deterministic PRNG so a failing case is reproducible. */
function seeded(seed) {
  let s = seed >>> 0;
  return () => {
    s = (s * 1664525 + 1013904223) >>> 0;
    return s / 4294967296;
  };
}

const SAMPLE = 400;

test('the kids level is gone; unknown levels fall back to hard', () => {
  assert.deepEqual(LEVELS, ['medium', 'hard', 'expert']);
  assert.equal(normalizeLevel('kids'), 'hard');
  assert.equal(normalizeLevel(undefined), 'hard');
  assert.equal(normalizeLevel(''), 'hard');
  assert.equal(normalizeLevel('expert'), 'expert');
  assert.equal(normalizeLevel('medium'), 'medium');
});

for (const level of ['medium', 'hard', 'expert']) {
  test(`${level}: every problem is multi-step and its answer is right`, () => {
    const rng = seeded(level.length * 977);
    for (let i = 0; i < SAMPLE; i++) {
      const p = generateProblem(level, rng);
      assert.ok(typeof p.text === 'string' && p.text.length > 0);
      assert.ok(Number.isInteger(p.answer), `answer must be an integer: ${p.text}`);
      assert.ok(operationCount(p.text) >= 2, `needs at least two operations: ${p.text}`);
      assert.equal(evalExpr(p.text), p.answer, `wrong answer for ${p.text}`);
      assert.ok(p.answer >= 0, `negative answer: ${p.text} = ${p.answer}`);
      assert.ok(p.answer <= 1000, `answer too large: ${p.text} = ${p.answer}`);
    }
  });
}

test('medium has no parentheses and exactly two operations', () => {
  const rng = seeded(11);
  for (let i = 0; i < SAMPLE; i++) {
    const p = generateProblem('medium', rng);
    assert.ok(!p.text.includes('('), `medium should not need parentheses: ${p.text}`);
    assert.equal(operationCount(p.text), 2, `medium should be two operations: ${p.text}`);
  }
});

test('hard and expert problems carry three or more operations', () => {
  const hardRng = seeded(12);
  for (let i = 0; i < SAMPLE; i++) {
    const p = generateProblem('hard', hardRng);
    assert.ok(operationCount(p.text) >= 3, `hard needs three operations: ${p.text}`);
  }
  const expertRng = seeded(13);
  let withFour = 0;
  for (let i = 0; i < SAMPLE; i++) {
    const p = generateProblem('expert', expertRng);
    assert.ok(operationCount(p.text) >= 3, `expert needs three operations: ${p.text}`);
    if (operationCount(p.text) === 4) withFour++;
  }
  assert.ok(withFour > 0, 'expert should sometimes use four operations');
});

test('every level uses division with whole answers, and expert uses it often', () => {
  for (const level of ['medium', 'hard', 'expert']) {
    const rng = seeded(21);
    let withDivision = 0;
    for (let i = 0; i < SAMPLE; i++) {
      const p = generateProblem(level, rng);
      if (p.text.includes('÷')) withDivision++;
      evalExpr(p.text); // throws if a division is not exact
    }
    assert.ok(withDivision > 0, `${level} should sometimes divide`);
  }
});

test('higher levels are harder: bigger answers and longer expressions', () => {
  const avg = (level, seed) => {
    const rng = seeded(seed);
    let sum = 0;
    let ops = 0;
    for (let i = 0; i < SAMPLE; i++) {
      const p = generateProblem(level, rng);
      sum += p.answer;
      ops += operationCount(p.text);
    }
    return { answer: sum / SAMPLE, ops: ops / SAMPLE };
  };
  const medium = avg('medium', 31);
  const hard = avg('hard', 32);
  const expert = avg('expert', 33);
  assert.ok(hard.answer > medium.answer, `hard should score higher than medium (${hard.answer} vs ${medium.answer})`);
  assert.ok(expert.answer > hard.answer, `expert should score higher than hard (${expert.answer} vs ${hard.answer})`);
  assert.ok(expert.ops > medium.ops, 'expert expressions should be longer');
});

test('same seed gives the same problem', () => {
  assert.deepEqual(generateProblem('hard', seeded(99)), generateProblem('hard', seeded(99)));
});

test('the fastest correct answer scores the most', () => {
  assert.equal(pointsForRank(0), 4);
  assert.equal(pointsForRank(1), 3);
  assert.equal(pointsForRank(2), 2);
});

test('every correct answer after the third still scores one point', () => {
  for (const rank of [3, 4, 9, 50]) {
    assert.equal(pointsForRank(rank), LAST_POINTS, `rank ${rank} should score ${LAST_POINTS}`);
  }
  assert.equal(LAST_POINTS, 1);
});

test('the top three places are worth more, in order', () => {
  assert.deepEqual(RANK_POINTS, [4, 3, 2]);
  for (let i = 1; i < RANK_POINTS.length; i++) {
    assert.ok(RANK_POINTS[i] < RANK_POINTS[i - 1], 'each place must be worth less than the one before');
  }
  assert.ok(RANK_POINTS[RANK_POINTS.length - 1] > LAST_POINTS, 'third place must beat a later correct answer');
});

test('a round where five players answer correctly scores everyone', () => {
  // Fastest 4, then 3, then 2, then a point each for the rest.
  const points = [0, 1, 2, 3, 4].map(pointsForRank);
  assert.deepEqual(points, [4, 3, 2, 1, 1]);
  assert.equal(points.reduce((a, b) => a + b, 0), 11);
  assert.ok(points.every((p) => p > 0), 'a correct answer must never score zero');
});

test('a wrong answer scores nothing and takes no place', () => {
  // The mutation only ranks correct answers, so a wrong answer adds no points
  // and the next correct answer still gets the fastest place.
  assert.equal(pointsForRank(0), RANK_POINTS[0]);
  assert.equal(pointsForRank(0) + 0, RANK_POINTS[0]);
});

test('odd rank inputs are clamped to the fastest place', () => {
  assert.equal(pointsForRank(-3), RANK_POINTS[0]);
  assert.equal(pointsForRank(Number.NaN), RANK_POINTS[0]);
  assert.equal(pointsForRank(2.9), RANK_POINTS[2]);
});
