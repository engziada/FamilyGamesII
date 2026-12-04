/**
 * Math Speed (حساب سريع) — pure logic.
 *
 * Problems are generated here, on the server, so the answer never has to leave
 * the backend before a player commits to one. Scoring is speed-weighted: a
 * correct answer is worth BASE_POINTS plus a bonus that shrinks the longer the
 * player takes, so the fastest correct answer in a round scores the most.
 *
 * This module has no Convex imports on purpose, so it can be unit-tested with
 * `node --test`.
 */

export type MathOp = "+" | "-" | "×";

export interface MathProblem {
  a: number;
  b: number;
  op: MathOp;
  answer: number;
}

/** Points a correct answer is always worth. */
export const BASE_POINTS = 10;
/** Extra points for answering instantly; falls to 0 at the time limit. */
export const SPEED_BONUS_MAX = 10;

interface Band {
  ops: MathOp[];
  /** Largest operand for + and - problems. */
  addMax: number;
  mulMin: number;
  mulMax: number;
}

/**
 * Easy problems for every age band. "family" is the default and stays within
 * mental-arithmetic range: sums up to 100, times tables up to 12.
 */
const BANDS: Record<string, Band> = {
  kids: { ops: ["+", "-"], addMax: 10, mulMin: 2, mulMax: 5 },
  juniors: { ops: ["+", "-", "×"], addMax: 20, mulMin: 2, mulMax: 9 },
  family: { ops: ["+", "-", "×"], addMax: 50, mulMin: 2, mulMax: 12 },
};

function randInt(min: number, max: number, rng: () => number): number {
  return min + Math.floor(rng() * (max - min + 1));
}

/** One easy problem for the room's age band. */
export function generateProblem(
  ageBand?: string,
  rng: () => number = Math.random
): MathProblem {
  const band = BANDS[ageBand ?? "family"] ?? BANDS.family;
  const op = band.ops[Math.floor(rng() * band.ops.length)] ?? "+";

  if (op === "×") {
    const a = randInt(band.mulMin, band.mulMax, rng);
    const b = randInt(band.mulMin, band.mulMax, rng);
    return { a, b, op, answer: a * b };
  }

  if (op === "-") {
    // Keep the answer positive and the problem non-trivial.
    const a = randInt(2, band.addMax, rng);
    const b = randInt(1, Math.max(1, a - 1), rng);
    return { a, b, op, answer: a - b };
  }

  const a = randInt(1, band.addMax, rng);
  const b = randInt(1, band.addMax, rng);
  return { a, b, op, answer: a + b };
}

/**
 * Points for a correct answer: BASE_POINTS plus up to SPEED_BONUS_MAX for
 * speed. Linear in the fraction of the round still left, so an instant answer
 * scores 20 and one at the buzzer scores 10.
 */
export function pointsForAnswer(elapsedMs: number, timeLimitSec: number): number {
  const limitMs = Math.max(1, timeLimitSec) * 1000;
  const used = Math.max(0, Math.min(limitMs, elapsedMs));
  const remainingFraction = 1 - used / limitMs;
  return BASE_POINTS + Math.round(SPEED_BONUS_MAX * remainingFraction);
}

/** "7 × 8" — used for the between-rounds result line. */
export function formatProblem(p: MathProblem): string {
  return `${p.a} ${p.op} ${p.b}`;
}
