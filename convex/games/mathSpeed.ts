/**
 * Math Speed (حساب سريع) — everyone sees the same easy math problem and races
 * to answer it. The first correct answer wins the round and scores, and the
 * score grows with speed, so a round is never decided by count alone.
 *
 * Trust model:
 * - Problems are generated on the server (mathSpeedLogic), so the answer is
 *   never in the client's state until the round is over.
 * - Round start is a server timestamp; elapsed time is measured server-side,
 *   so a doctored clock or a slow network cannot buy points.
 * - The round closes on the first correct answer. Convex serializes mutations,
 *   so two near-simultaneous correct answers cannot both win.
 */
import { mutation, internalMutation } from "../_generated/server";
import { v } from "convex/values";
import { endGameAndRecordScores } from "../familyContent";
import { internal } from "../_generated/api";
import { getGameStateForRoom, findPlayer, getPlayersInRoom } from "../helpers";
import { generateProblem, formatProblem, pointsForAnswer } from "./mathSpeedLogic";

/** Seconds per problem when the room did not set a time limit. */
const DEFAULT_TIME_LIMIT = 15;
/** Pause on the result line before the next problem. */
const RESULT_PAUSE_MS = 3000;

/** Generate the next problem, arm the round timer, and publish it. */
async function beginProblem(ctx: any, room: any, gs: any, state: any) {
  const problem = generateProblem(room.settings?.ageBand);
  const timeLimit = state.timeLimit ?? DEFAULT_TIME_LIMIT;
  const newVersion = room.stateVersion + 1;

  await ctx.db.patch(gs._id, {
    state: {
      ...state,
      currentProblem: problem,
      roundActive: true,
      roundStartedAt: Date.now(),
      roundWinner: null,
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
 * A player submits an answer. Correct and first wins the round; wrong locks
 * that player out of the rest of the round.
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
    if (state.roundWinner) return { accepted: false };
    if (!Number.isFinite(args.answer)) return { accepted: false };
    if ((state.answeredPlayers ?? []).includes(args.playerName)) {
      return { accepted: false };
    }

    const timeLimit = state.timeLimit ?? DEFAULT_TIME_LIMIT;
    const startedAt = state.roundStartedAt ?? Date.now();
    const elapsedMs = Math.max(0, Date.now() - startedAt);
    const correct = args.answer === state.currentProblem.answer;
    const problemText = formatProblem(state.currentProblem);
    const problemIndex = (state.problemIndex ?? 0) + 1;
    const answeredPlayers = [...(state.answeredPlayers ?? []), args.playerName];

    if (correct) {
      const points = pointsForAnswer(elapsedMs, timeLimit);
      const player = await findPlayer(ctx, args.roomId, args.playerName);
      if (player) await ctx.db.patch(player._id, { score: player.score + points });

      const newVersion = room.stateVersion + 1;
      await ctx.db.patch(gs._id, {
        state: {
          ...state,
          roundActive: false,
          roundWinner: args.playerName,
          answeredPlayers,
          problemIndex,
          lastResult: {
            player: args.playerName,
            points,
            elapsedMs,
            problem: problemText,
            correctAnswer: state.currentProblem.answer,
          },
        },
      });
      await ctx.db.patch(args.roomId, { stateVersion: newVersion });

      await ctx.scheduler.runAfter(RESULT_PAUSE_MS, internal.games.mathSpeed.autoAdvance, {
        roomId: args.roomId,
        expectedVersion: newVersion,
      });

      return { accepted: true, correct: true, points, elapsedMs };
    }

    // Wrong answer. If everyone is now out, the round closes with no points.
    const allPlayers = await getPlayersInRoom(ctx, args.roomId);
    const newVersion = room.stateVersion + 1;

    if (answeredPlayers.length >= allPlayers.length) {
      await ctx.db.patch(gs._id, {
        state: {
          ...state,
          roundActive: false,
          answeredPlayers,
          problemIndex,
          lastResult: {
            noWinner: true,
            problem: problemText,
            correctAnswer: state.currentProblem.answer,
          },
        },
      });
      await ctx.db.patch(args.roomId, { stateVersion: newVersion });

      await ctx.scheduler.runAfter(RESULT_PAUSE_MS, internal.games.mathSpeed.autoAdvance, {
        roomId: args.roomId,
        expectedVersion: newVersion,
      });

      return { accepted: true, correct: false };
    }

    await ctx.db.patch(gs._id, { state: { ...state, answeredPlayers } });
    await ctx.db.patch(args.roomId, { stateVersion: newVersion });

    // The version bump above cancels the timer armed for the old version, so
    // re-arm it with the time actually left in the round.
    const remainingMs = Math.max(500, timeLimit * 1000 - elapsedMs);
    await ctx.scheduler.runAfter(
      remainingMs,
      internal.games.mathSpeed.handleProblemTimeout,
      { roomId: args.roomId, expectedVersion: newVersion }
    );

    return { accepted: true, correct: false };
  },
});

/**
 * Server-side round timeout — nobody answered correctly in time.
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
    if (!state.roundActive || !state.currentProblem || state.roundWinner) return;

    const problemIndex = (state.problemIndex ?? 0) + 1;
    const newVersion = room.stateVersion + 1;

    await ctx.db.patch(gs._id, {
      state: {
        ...state,
        roundActive: false,
        problemIndex,
        lastResult: {
          timeout: true,
          problem: formatProblem(state.currentProblem),
          correctAnswer: state.currentProblem.answer,
        },
      },
    });
    await ctx.db.patch(args.roomId, { stateVersion: newVersion });

    await ctx.scheduler.runAfter(RESULT_PAUSE_MS, internal.games.mathSpeed.autoAdvance, {
      roomId: args.roomId,
      expectedVersion: newVersion,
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
