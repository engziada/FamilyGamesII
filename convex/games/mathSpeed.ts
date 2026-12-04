/**
 * Math Speed (حساب سريع) — everyone sees the same multi-step math problem and
 * races to answer it. Every correct answer scores; the three fastest correct
 * answers in a round score more, in order, so a round is decided by both being
 * right and being quick.
 *
 * Trust model:
 * - Problems are generated on the server (mathSpeedLogic), so the answer is
 *   never in the client's state until the round is over.
 * - Round start is a server timestamp; elapsed time and the order of correct
 *   answers are measured server-side, so a doctored clock or a slow network
 *   cannot buy points or a better rank.
 * - The round closes once every player has answered, or on the round timeout.
 *   Convex serializes mutations, so two near-simultaneous answers cannot take
 *   the same rank.
 */
import { mutation, internalMutation } from "../_generated/server";
import { v } from "convex/values";
import { endGameAndRecordScores } from "../familyContent";
import { internal } from "../_generated/api";
import { getGameStateForRoom, findPlayer, getPlayersInRoom } from "../helpers";
import { generateProblem, pointsForRank } from "./mathSpeedLogic";

/** Seconds per problem when the room did not set a time limit. */
const DEFAULT_TIME_LIMIT = 15;
/** Pause on the result line before the next problem. */
const RESULT_PAUSE_MS = 3000;

/** One correct answer in a round, in the order it arrived. */
interface RoundScorer {
  player: string;
  points: number;
  elapsedMs: number;
  /** 1 for the fastest correct answer, 2 for the next, and so on. */
  rank: number;
}

/**
 * Close the round: publish the result, move to the next problem index and
 * chain the auto-advance. The version bump also cancels the armed timer.
 */
async function closeRound(
  ctx: any,
  room: any,
  gs: any,
  state: any,
  result: {
    problem: string;
    correctAnswer: number;
    scorers: RoundScorer[];
    timeout?: boolean;
  }
) {
  const newVersion = room.stateVersion + 1;
  await ctx.db.patch(gs._id, {
    state: {
      ...state,
      roundActive: false,
      problemIndex: (state.problemIndex ?? 0) + 1,
      lastResult: {
        problem: result.problem,
        correctAnswer: result.correctAnswer,
        scorers: result.scorers,
        timeout: result.timeout ?? false,
      },
    },
  });
  await ctx.db.patch(room._id, { stateVersion: newVersion });

  await ctx.scheduler.runAfter(RESULT_PAUSE_MS, internal.games.mathSpeed.autoAdvance, {
    roomId: room._id,
    expectedVersion: newVersion,
  });

  return newVersion;
}

/** Generate the next problem, arm the round timer, and publish it. */
async function beginProblem(ctx: any, room: any, gs: any, state: any) {
  const problem = generateProblem(state.level);
  const timeLimit = state.timeLimit ?? DEFAULT_TIME_LIMIT;
  const newVersion = room.stateVersion + 1;

  await ctx.db.patch(gs._id, {
    state: {
      ...state,
      currentProblem: problem,
      roundActive: true,
      roundStartedAt: Date.now(),
      roundScorers: [],
      answeredPlayers: [],
      lastResult: null,
    },
  });

  await ctx.db.patch(room._id, {
    status: "round_active",
    stateVersion: newVersion,
  });

  await ctx.scheduler.runAfter(
    timeLimit * 1000,
    internal.games.mathSpeed.handleProblemTimeout,
    { roomId: room._id, expectedVersion: newVersion }
  );

  return problem;
}

/**
 * Host starts the round (first problem, or the next one if the chain stalled).
 */
export const startProblem = mutation({
  args: {
    roomId: v.id("rooms"),
    playerName: v.string(),
  },
  handler: async (ctx, args) => {
    const room = await ctx.db.get(args.roomId);
    if (!room || room.status === "ended") return;
    if (room.host !== args.playerName) return;

    const gs = await getGameStateForRoom(ctx, args.roomId);
    if (!gs) throw new Error("حالة اللعبة غير موجودة");

    const state = gs.state as any;
    // A round already in progress needs no start; anything else may be the
    // first round or a recovery after a stalled auto-advance.
    if (state.roundActive) return;

    const problemIndex = state.problemIndex ?? 0;
    const maxProblems = state.maxProblems ?? 10;
    if (problemIndex >= maxProblems) {
      await endGameAndRecordScores(ctx, room);
      return;
    }

    await beginProblem(ctx, room, gs, state);
  },
});

/**
 * A player submits an answer. Every correct answer scores, more for the three
 * fastest; a wrong answer scores nothing. Either way the player is done for
 * the round, and the round closes once everyone has answered or time is up.
 */
export const submitAnswer = mutation({
  args: {
    roomId: v.id("rooms"),
    playerName: v.string(),
    answer: v.number(),
  },
  handler: async (ctx, args) => {
    const room = await ctx.db.get(args.roomId);
    if (!room) return { accepted: false };

    const gs = await getGameStateForRoom(ctx, args.roomId);
    if (!gs) return { accepted: false };

    const state = gs.state as any;
    if (!state.roundActive || !state.currentProblem) return { accepted: false };
    if (!Number.isFinite(args.answer)) return { accepted: false };
    if ((state.answeredPlayers ?? []).includes(args.playerName)) {
      return { accepted: false };
    }

    const timeLimit = state.timeLimit ?? DEFAULT_TIME_LIMIT;
    const startedAt = state.roundStartedAt ?? Date.now();
    const elapsedMs = Math.max(0, Date.now() - startedAt);
    const correct = args.answer === state.currentProblem.answer;
    const problemText = state.currentProblem.text;
    const correctAnswer = state.currentProblem.answer;
    const answeredPlayers = [...(state.answeredPlayers ?? []), args.playerName];
    const scorers: RoundScorer[] = [...(state.roundScorers ?? [])];

    let points = 0;
    if (correct) {
      // Rank is decided by how many correct answers are already in this round.
      points = pointsForRank(scorers.length);
      const player = await findPlayer(ctx, args.roomId, args.playerName);
      if (player) await ctx.db.patch(player._id, { score: player.score + points });
      scorers.push({
        player: args.playerName,
        points,
        elapsedMs,
        rank: scorers.length + 1,
      });
    }

    const nextState = { ...state, answeredPlayers, roundScorers: scorers };
    const allPlayers = await getPlayersInRoom(ctx, args.roomId);

    // Everyone has had their turn: close the round now instead of waiting for
    // the clock.
    if (answeredPlayers.length >= allPlayers.length) {
      await closeRound(ctx, room, gs, nextState, {
        problem: problemText,
        correctAnswer,
        scorers,
      });
      return { accepted: true, correct, points, elapsedMs };
    }

    const newVersion = room.stateVersion + 1;
    await ctx.db.patch(gs._id, { state: nextState });
    await ctx.db.patch(args.roomId, { stateVersion: newVersion });

    // The version bump above cancels the timer armed for the old version, so
    // re-arm it with the time actually left in the round.
    const remainingMs = Math.max(500, timeLimit * 1000 - elapsedMs);
    await ctx.scheduler.runAfter(
      remainingMs,
      internal.games.mathSpeed.handleProblemTimeout,
      { roomId: args.roomId, expectedVersion: newVersion }
    );

    return { accepted: true, correct, points, elapsedMs };
  },
});

/**
 * Server-side round timeout — closes the round with whoever already answered
 * correctly (they keep the points they were awarded when they answered).
 */
export const handleProblemTimeout = internalMutation({
  args: {
    roomId: v.id("rooms"),
    expectedVersion: v.number(),
  },
  handler: async (ctx, args) => {
    const room = await ctx.db.get(args.roomId);
    if (!room) return;
    if (room.stateVersion !== args.expectedVersion) return;

    const gs = await getGameStateForRoom(ctx, args.roomId);
    if (!gs) return;

    const state = gs.state as any;
    if (!state.roundActive || !state.currentProblem) return;

    await closeRound(ctx, room, gs, state, {
      problem: state.currentProblem.text,
      correctAnswer: state.currentProblem.answer,
      scorers: state.roundScorers ?? [],
      timeout: true,
    });
  },
});

/**
 * Next problem, or end the game once the round count is used up.
 */
export const autoAdvance = internalMutation({
  args: {
    roomId: v.id("rooms"),
    expectedVersion: v.number(),
  },
  handler: async (ctx, args) => {
    const room = await ctx.db.get(args.roomId);
    if (!room) return;
    if (room.stateVersion !== args.expectedVersion) return;
    if (room.status === "ended") return;

    const gs = await getGameStateForRoom(ctx, args.roomId);
    if (!gs) return;

    const state = gs.state as any;
    const problemIndex = state.problemIndex ?? 0;
    const maxProblems = state.maxProblems ?? 10;

    if (problemIndex >= maxProblems) {
      await endGameAndRecordScores(ctx, room);
      return;
    }

    await beginProblem(ctx, room, gs, state);
  },
});
