/**
 * Math Speed (حساب سريع) — pure logic.
 *
 * Problems are generated here, on the server, so the answer never has to leave
 * the backend before a player commits to one. Every problem has at least two
 * operations; the level decides how many and how big.
 *
 * Scoring is speed-weighted: a correct answer is worth BASE_POINTS plus a bonus
 * that shrinks the longer the player takes, so the fastest correct answer in a
 * round scores the most.
 *
 * This module has no Convex imports on purpose, so it can be unit-tested with
 * `node --test`.
 */

export type MathLevel = "medium" | "hard" | "expert";

export interface MathProblem {
  /** The expression as the player sees it, e.g. "(7 + 5) × 3". */
  text: string;
  answer: number;
}

export const LEVELS: MathLevel[] = ["medium", "hard", "expert"];
export const DEFAULT_LEVEL: MathLevel = "hard";

/** Points a correct answer is always worth. */
export const BASE_POINTS = 10;
/** Extra points for answering instantly; falls to 0 at the time limit. */
export const SPEED_BONUS_MAX = 10;

type Rng = () => number;
type Builder = (rng: Rng) => MathProblem;

function randInt(min: number, max: number, rng: Rng): number {
  return min + Math.floor(rng() * (max - min + 1));
}

function pick<T>(items: T[], rng: Rng): T {
  return items[Math.floor(rng() * items.length)] ?? items[0];
}

/** Medium — two operations, no division, standard order of operations. */
const MEDIUM: Builder[] = [
  (r) => {
    const a = randInt(5, 40, r);
    const b = randInt(2, 9, r);
    const c = randInt(2, 9, r);
    return { text: `${a} + ${b} × ${c}`, answer: a + b * c };
  },
  (r) => {
    const a = randInt(3, 9, r);
    const b = randInt(3, 9, r);
    const c = randInt(2, Math.max(2, a * b - 1), r);
    return { text: `${a} × ${b} − ${c}`, answer: a * b - c };
  },
  (r) => {
    const a = randInt(3, 9, r);
    const b = randInt(3, 9, r);
    const c = randInt(2, 20, r);
    return { text: `${a} × ${b} + ${c}`, answer: a * b + c };
  },
  (r) => {
    const a = randInt(20, 60, r);
    const b = randInt(5, 25, r);
    const c = randInt(3, a + b - 2, r);
    return { text: `${a} + ${b} − ${c}`, answer: a + b - c };
  },
  (r) => {
    const a = randInt(30, 80, r);
    const b = randInt(5, 25, r);
    const c = randInt(5, 25, r);
    return { text: `${a} − ${b} + ${c}`, answer: a - b + c };
  },
  (r) => {
    const b = randInt(2, 9, r);
    const k = randInt(2, 9, r);
    const c = randInt(2, 20, r);
    return { text: `${b * k} ÷ ${b} + ${c}`, answer: k + c };
  },
];

/** Hard — three operations, division with whole answers, some parentheses. */
const HARD: Builder[] = [
  (r) => {
    const a = randInt(6, 20, r);
    const b = randInt(4, 20, r);
    const c = randInt(3, 9, r);
    const d = randInt(2, (a + b) * c - 1, r);
    return { text: `(${a} + ${b}) × ${c} − ${d}`, answer: (a + b) * c - d };
  },
  (r) => {
    const a = randInt(20, 50, r);
    const b = randInt(Math.max(3, a - 20), a - 5, r);
    const c = randInt(3, 9, r);
    const d = randInt(2, 30, r);
    return { text: `(${a} − ${b}) × ${c} + ${d}`, answer: (a - b) * c + d };
  },
  (r) => {
    const a = randInt(3, 9, r);
    const b = randInt(3, 9, r);
    // c and d stay small enough that c × d is always below a × b.
    const c = randInt(2, Math.max(2, Math.floor((a * b - 1) / 2)), r);
    const d = randInt(2, Math.max(2, Math.floor((a * b - 1) / c)), r);
    return { text: `${a} × ${b} − ${c} × ${d}`, answer: a * b - c * d };
  },
  (r) => {
    const b = randInt(2, 9, r);
    const k = randInt(2, 9, r);
    const c = randInt(2, 9, r);
    const d = randInt(2, 9, r);
    return { text: `${b * k} ÷ ${b} + ${c} × ${d}`, answer: k + c * d };
  },
  (r) => {
    const a = randInt(10, 40, r);
    const b = randInt(2, 9, r);
    const c = randInt(2, 9, r);
    const d = randInt(2, a + b * c - 1, r);
    return { text: `${a} + ${b} × ${c} − ${d}`, answer: a + b * c - d };
  },
  (r) => {
    const c = randInt(2, 9, r);
    const k = randInt(3, 12, r);
    const sum = c * k;
    const a = randInt(1, sum - 1, r);
    const d = randInt(2, 25, r);
    return { text: `(${a} + ${sum - a}) ÷ ${c} + ${d}`, answer: k + d };
  },
  (r) => {
    const c = randInt(2, 9, r);
    const k = randInt(2, 9, r);
    let b = randInt(2, 9, r);
    if (b === c) b = b === 9 ? 2 : b + 1;
    const d = randInt(2, Math.max(2, k * b - 1), r);
    return { text: `${c * k} × ${b} ÷ ${c} − ${d}`, answer: k * b - d };
  },
];

/** Expert — three to four operations, parentheses, division, bigger numbers. */
const EXPERT: Builder[] = [
  (r) => {
    const a = randInt(6, 20, r);
    const b = randInt(6, 20, r);
    const c = randInt(3, 9, r);
    const d = randInt(2, (a + b) * c - 1, r);
    return { text: `(${a} + ${b}) × ${c} − ${d}`, answer: (a + b) * c - d };
  },
  (r) => {
    const a = randInt(4, 12, r);
    const b = randInt(4, 12, r);
    const c = randInt(2, Math.max(2, a * b - 3), r);
    const d = randInt(2, Math.max(2, a * b - c - 1), r);
    return { text: `${a} × ${b} − (${c} + ${d})`, answer: a * b - (c + d) };
  },
  (r) => {
    const a = randInt(25, 60, r);
    const b = randInt(Math.max(3, a - 15), a - 8, r);
    const c = randInt(3, 9, r);
    const d = randInt(2, 30, r);
    return { text: `(${a} − ${b}) × ${c} + ${d}`, answer: (a - b) * c + d };
  },
  (r) => {
    const b = randInt(2, 9, r);
    const k = randInt(3, 12, r);
    const c = randInt(3, 12, r);
    const d = randInt(3, 12, r);
    return { text: `${b * k} ÷ ${b} + ${c} × ${d}`, answer: k + c * d };
  },
  (r) => {
    const a = randInt(2, 9, r);
    const b = randInt(2, 9, r);
    const c = randInt(2, 9, r);
    const d = randInt(2, 9, r);
    const e = randInt(2, a * b + c * d - 1, r);
    return { text: `${a} × ${b} + ${c} × ${d} − ${e}`, answer: a * b + c * d - e };
  },
  (r) => {
    const a = randInt(4, 15, r);
    const b = randInt(4, 15, r);
    const c = randInt(6, 15, r);
    const d = randInt(2, c - 2, r);
    return { text: `(${a} + ${b}) × (${c} − ${d})`, answer: (a + b) * (c - d) };
  },
  (r) => {
    const c = randInt(2, 9, r);
    const k = randInt(3, 12, r);
    const b = randInt(2, 9, r);
    const d = randInt(2, 25, r);
    return { text: `${c * k} × ${b} ÷ ${c} + ${d}`, answer: k * b + d };
  },
];

const BUILDERS: Record<MathLevel, Builder[]> = {
  medium: MEDIUM,
  hard: HARD,
  expert: EXPERT,
};

/** Unknown or missing levels fall back to the default (hard). */
export function normalizeLevel(level?: string | null): MathLevel {
  return LEVELS.includes(level as MathLevel) ? (level as MathLevel) : DEFAULT_LEVEL;
}

/** One problem for the room's level. Always at least two operations. */
export function generateProblem(
  level?: string | null,
  rng: Rng = Math.random
): MathProblem {
  const builders = BUILDERS[normalizeLevel(level)];
  return pick(builders, rng)(rng);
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

/** How many operations a rendered problem contains (2 or more). */
export function operationCount(text: string): number {
  return (text.match(/[+\-−×÷]/g) || []).length;
}
