import { mutation, internalMutation } from "../_generated/server";
import { v } from "convex/values";
import { pickItems, endGameAndRecordScores } from "../familyContent";
import { scheduleRefillIfLow } from "../contentGenerator";
import { internal } from "../_generated/api";
import { getGameStateForRoom, findPlayer, getPlayersInRoom } from "../helpers";

/**
 * Load a question into the game state.
 */
export const loadQuestion = mutation({
  args: {
    roomId: v.id("rooms"),
    question: v.optional(v.any()),
  },
  handler: async (ctx, args) => {
    const gs = await getGameStateForRoom(ctx, args.roomId);
    if (!gs) throw new Error("حالة اللعبة غير موجودة");

    const room = await ctx.db.get(args.roomId);
    if (!room) return;

    // No question supplied: pick the first one through the family content
    // engine (non-repeating, age-band aware) instead of a hard-coded default.
    let question = args.question;
    if (!question) {
      const [picked] = await pickItems(ctx.db, {
        scheduler: ctx.scheduler,
        gameType: "trivia",
        count: 1,
        ageBand: room.settings?.ageBand,
        familyId: room.familyId,
        roomId: args.roomId,
        excludeCategories: ["العقيدة", "الحديث", "الفقه", "اللغة العربية", "إسلاميات"],
      });
      if (!picked) throw new Error("لا يوجد محتوى متاح");
      const data = picked.itemData as any;
      question = {
        question: data.title || data.question || data.text || "سؤال",
        options: data.options || [],
        answer: data.answer ?? 0,
        category: picked.category || "",
      };
    }

    const state = gs.state as any;
    const timeLimit = state.timeLimit ?? 30;

    await ctx.db.patch(gs._id, {
      state: {
        ...state,
        currentQuestion: question,
        playersAnswered: [],
        playersAnsweredWrong: [],
        questionActive: true,
      },
    });

    await ctx.db.patch(args.roomId, {
      status: "round_active",
      stateVersion: room.stateVersion + 1,
    });

    // Server-side question timer
    await ctx.scheduler.runAfter(timeLimit * 1000, internal.games.trivia.handleQuestionTimeout, {
      roomId: args.roomId,
      expectedVersion: room.stateVersion + 1,
    });
  },
});

/**
 * Submit an answer to the current trivia question.
 * Fix B3-CRITICAL-01: Answer index never exposed in public state.
 * Fix B3-MINOR-01: Visual feedback via return value.
 */
export const submitAnswer = mutation({
  args: {
    roomId: v.id("rooms"),
    playerName: v.string(),
    answerIdx: v.number(),
  },
  handler: async (ctx, args) => {
    const gs = await getGameStateForRoom(ctx, args.roomId);
    if (!gs) return;

    const room = await ctx.db.get(args.roomId);
    if (!room) return;

    const state = gs.state as any;
    if (!state.questionActive) return;
    if (state.playersAnswered.includes(args.playerName)) return;

    const correct = args.answerIdx === state.currentQuestion?.answer;

    if (correct) {
      // Award points
      const player = await findPlayer(ctx, args.roomId, args.playerName);
      if (player) await ctx.db.patch(player._id, { score: player.score + 10 });

      // Disable question
      const questionIndex = state.questionIndex + 1;
      await ctx.db.patch(gs._id, {
        state: {
          ...state,
          questionActive: false,
          playersAnswered: [...state.playersAnswered, args.playerName],
          questionIndex,
          lastResult: {
            player: args.playerName,
            correct: true,
            correctAnswer: state.currentQuestion.options[state.currentQuestion.answer],
          },
        },
      });

      const newVersion = room.stateVersion + 1;
      await ctx.db.patch(args.roomId, { stateVersion: newVersion });

      // Auto-advance after 3s
      await ctx.scheduler.runAfter(3000, internal.games.trivia.autoAdvance, {
        roomId: args.roomId,
        expectedVersion: newVersion,
      });
      return { correct: true };
    }

    // Wrong answer
    const wrongPlayers = [...state.playersAnsweredWrong, args.playerName];
    const allPlayers = await ctx.db
      .query("players")
      .withIndex("by_room", (q) => q.eq("roomId", args.roomId))
      .collect();
    const totalPlayers = allPlayers.length;

    if (wrongPlayers.length >= totalPlayers) {
      // All players answered wrong — advance
      const questionIndex = state.questionIndex + 1;
      await ctx.db.patch(gs._id, {
        state: {
          ...state,
          questionActive: false,
          playersAnsweredWrong: wrongPlayers,
          questionIndex,
          lastResult: {
            player: args.playerName,
            correct: false,
            allWrong: true,
            correctAnswer:
              state.currentQuestion?.options?.[state.currentQuestion?.answer] ??
              null,
          },
        },
      });
      const newVersion = room.stateVersion + 1;
      await ctx.db.patch(args.roomId, { stateVersion: newVersion });

      // Auto-advance after 3s
      await ctx.scheduler.runAfter(3000, internal.games.trivia.autoAdvance, {
        roomId: args.roomId,
        expectedVersion: newVersion,
      });
    } else {
      await ctx.db.patch(gs._id, {
        state: {
          ...state,
          playersAnsweredWrong: wrongPlayers,
          playersAnswered: [...state.playersAnswered, args.playerName],
        },
      });
      await ctx.db.patch(args.roomId, { stateVersion: room.stateVersion + 1 });
      // The version bump above cancels the question timer scheduled for the
      // old version. Re-arm it, otherwise the round stalls when not everyone
      // has answered.
      const timeLimit = state.timeLimit ?? 30;
      await ctx.scheduler.runAfter(timeLimit * 1000, internal.games.trivia.handleQuestionTimeout, {
        roomId: args.roomId,
        expectedVersion: room.stateVersion + 1,
      });
    }

    return { correct: false };
  },
});

/**
 * Server-side question timeout.
 */
export const handleQuestionTimeout = internalMutation({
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
    if (!state.questionActive) return;

    const questionIndex = state.questionIndex + 1;
    await ctx.db.patch(gs._id, {
      state: {
        ...state,
        questionActive: false,
        questionIndex,
        lastResult: {
          timeout: true,
          correctAnswer:
            state.currentQuestion?.options?.[state.currentQuestion?.answer] ??
            null,
        },
      },
    });

    const newVersion = room.stateVersion + 1;
    await ctx.db.patch(args.roomId, { stateVersion: newVersion });

    // Auto-advance after 3s
    await ctx.scheduler.runAfter(3000, internal.games.trivia.autoAdvance, {
      roomId: args.roomId,
      expectedVersion: newVersion,
    });
  },
});

/**
 * Auto-advance: clear lastResult + load next question from gameItems.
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
    const questionIndex = state.questionIndex ?? 0;
    const maxQuestions = state.maxQuestions ?? 10;

    // End game if we've reached max questions
    if (questionIndex >= maxQuestions) {
      await endGameAndRecordScores(ctx, room);
      return;
    }

    // Fetch next question via the family content engine:
    // cross-session non-repetition for families, shuffled, age-band aware.
    const [picked] = await pickItems(ctx.db, {
        scheduler: ctx.scheduler,
      gameType: "trivia",
      count: 1,
      ageBand: room.settings?.ageBand,
      familyId: room.familyId,
      roomId: args.roomId,
      excludeCategories: ["العقيدة", "الحديث", "الفقه", "اللغة العربية", "إسلاميات"],
    });

    if (!picked) {
      // No content available — end game
      await endGameAndRecordScores(ctx, room);
      return;
    }

    // Top up the pool in the background when it runs low (Groq).
    await scheduleRefillIfLow(ctx, {
      gameType: "trivia",
      category: "معلومات عامة",
      difficulty: room.settings?.ageBand === "kids" ? "kids" : "easy",
    });

    // Build question object from itemData
    const data = picked.itemData as any;
    const question = {
      question: data.title || data.question || data.text || "سؤال",
      options: data.options || [],
      answer: data.answer ?? 0,
      category: picked.category || "",
    };


    const timeLimit = state.timeLimit ?? 30;

    await ctx.db.patch(gs._id, {
      state: {
        ...state,
        currentQuestion: question,
        playersAnswered: [],
        playersAnsweredWrong: [],
        questionActive: true,
        lastResult: null,
      },
    });

    const newVersion = room.stateVersion + 1;
    await ctx.db.patch(args.roomId, {
      status: "round_active",
      stateVersion: newVersion,
    });

    // Schedule question timeout
    await ctx.scheduler.runAfter(timeLimit * 1000, internal.games.trivia.handleQuestionTimeout, {
      roomId: args.roomId,
      expectedVersion: newVersion,
    });
  },
});
