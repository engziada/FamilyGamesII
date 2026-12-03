/**
 * Family content engine — non-repeating, shuffled, age-band-aware item serving.
 *
 * Guarantees:
 * - An item never repeats for a family until every item in that
 *   (gameType, difficulty-bucket) pool has been seen; then the cycle resets.
 * - Order within a batch is shuffled (Fisher-Yates), never table order.
 * - De-dup is by contentHash (gameType + question/title + answer) at seed time.
 * - Age bands: 'kids' serves only kids items; 'juniors' serves kids/easy/medium;
 *   'family' (or no band) serves everything. Untagged items suit everyone.
 */
import { query, mutation, internalMutation } from "./_generated/server";
import { internal } from "./_generated/api";
import { v } from "convex/values";
import { Id, Doc } from "./_generated/dataModel";
import { GenericDatabaseReader, GenericDatabaseWriter } from "./_generated/server";
import { DataModel } from "./_generated/dataModel";

type DBReader = GenericDatabaseReader<DataModel>;
type DBWriter = GenericDatabaseWriter<DataModel> & Pick<DBReader, "query">;

const BAND_DIFFICULTIES: Record<string, string[] | null> = {
  kids: ["kids"],
  juniors: ["kids", "easy", "medium"],
  family: null, // everything
};

function shuffle<T>(arr: T[]): T[] {
  for (let i = arr.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [arr[i], arr[j]] = [arr[j], arr[i]];
  }
  return arr;
}

/** Resolve (or create) a family from its code. Plain helper — safe to call
 *  from any mutation (mutations cannot invoke other mutations). */
export async function ensureFamily(
  db: DBWriter,
  codeRaw: string,
  name?: string
): Promise<Id<"families">> {
  const code = codeRaw.trim();
  const existing = await db
    .query("families")
    .withIndex("by_code", (q) => q.eq("code", code))
    .unique();
  if (existing) {
    await db.patch(existing._id, { lastSeenAt: Date.now() });
    return existing._id;
  }
  return await db.insert("families", {
    code,
    name,
    createdAt: Date.now(),
    lastSeenAt: Date.now(),
  });
}

export const ensureFamilyMutation = mutation({
  args: { code: v.string(), name: v.optional(v.string()) },
  handler: async (ctx, args) => ensureFamily(ctx.db, args.code, args.name),
});

export interface PickOptions {
  gameType: string;
  count: number;
  ageBand?: string;
  familyId?: Id<"families">;
  roomId?: Id<"rooms">;
  category?: string;
  /** Mutation scheduler: when given, a low pool triggers an AI top-up. */
  scheduler?: {
    runAfter: (
      delayMs: number,
      fn: any,
      args: any
    ) => Promise<unknown>;
  };
  /** Categories to exclude from the pool (e.g. religious trivia categories). */
  excludeCategories?: string[];
}

/**
 * Shared picker used by every game flow: unseen-first for the family,
 * shuffled, pool reset on exhaustion, usage recorded. Falls back to
 * shuffled least-recently-used rotation when no family is linked.
 */
/** Normalized question+answer key, matching seedItemsHelper's hash inputs. */
function itemTextKey(item: any): string {
  const d = item.itemData ?? {};
  const title = d.question ?? d.title ?? d.name ?? d.riddle ?? "";
  const answer = d.correct_answer ?? d.answer ?? String(d.is_true ?? "");
  return `${title}|${answer}`.replace(/\s+/g, " ").trim().toLowerCase();
}

/** Religious/Islamic-studies wording. Used to keep such items out of games that
 *  exclude "إسلاميات", even when the item was filed under a general category. */
const RELIGIOUS_RE =
  /القرآن|قرآن|سورة|السورة|السجدات|النبي|نبي |الصحابي|صحابي|الفاروق|الصيام|ميقات|الأحاديث|أحاديث|الحديث الشريف|الخلفاء الراشدين|الحج والعمرة/;

export function isReligiousItem(item: any): boolean {
  const d = item?.itemData ?? {};
  const text = [d.title, d.question, d.text, d.name].filter(Boolean).join(" ");
  return RELIGIOUS_RE.test(text + " ");
}

export async function pickItems(db: DBWriter, opts: PickOptions) {
  const accepted = BAND_DIFFICULTIES[opts.ageBand ?? "family"] ?? null;
  const excluded = new Set(opts.excludeCategories ?? []);
  const all = await db
    .query("gameItems")
    .withIndex("by_type", (q) => q.eq("gameType", opts.gameType))
    .collect();

  // AI top-up: the pool for this game type ran low, ask for fresh items.
  // No-op when GROQ_API_KEY is unset (see contentGenerator).
  if (opts.scheduler && all.length < 15) {
    await opts.scheduler.runAfter(0, internal.contentGenerator.refillPool, {
      gameType: opts.gameType,
      category: opts.category ?? "عام",
      count: 20,
      difficulty: "easy",
    });
  }

  const pool = all.filter((item) => {
    if (opts.category && item.category !== opts.category) return false;
    if (excluded.has(item.category)) return false;
    if (excluded.has("إسلاميات") && isReligiousItem(item)) return false;
    if (accepted === null) return true;
    const d = item.difficulty;
    return d === undefined || accepted.includes(d);
  });

  if (pool.length === 0) return [];

  let unseen = pool;
  if (opts.familyId) {
    const seen = await db
      .query("familySeenItems")
      .withIndex("by_family_gameType", (q) =>
        q.eq("familyId", opts.familyId!).eq("gameType", opts.gameType)
      )
      .collect();
    const seenIds = new Set(seen.map((s) => s.itemId));
    // Also exclude items whose text matches a seen item: the same question
    // can exist as multiple rows (old bank + content packs).
    const seenDocs = await Promise.all(seen.map((s) => db.get(s.itemId)));
    const seenKeys = new Set(
      seenDocs.filter((d) => d !== null).map((d) => itemTextKey(d))
    );
    unseen = pool.filter(
      (item) => !seenIds.has(item._id) && !seenKeys.has(itemTextKey(item))
    );

    if (unseen.length === 0) {
      // Pool exhausted — reset this family's cycle for this game type.
      for (const row of seen) {
        if (pool.some((item) => item._id === row.itemId)) {
          await db.delete(row._id);
        }
      }
      unseen = pool;
    }
  } else if (opts.roomId) {
    // No family: at least avoid repeating inside this room.
    const used = await db
      .query("roomItemUsage")
      .withIndex("by_room", (q) => q.eq("roomId", opts.roomId!))
      .collect();
    const usedIds = new Set(used.map((r) => r.itemId));
    const fresh = pool.filter((item) => !usedIds.has(item._id));
    unseen = fresh.length > 0 ? fresh : pool;
  }

  const picked = shuffle(unseen).slice(0, opts.count);

  const now = Date.now();
  for (const item of picked) {
    await db.patch(item._id, { lastUsed: now, useCount: item.useCount + 1 });
    if (opts.familyId) {
      await db.insert("familySeenItems", {
        familyId: opts.familyId,
        itemId: item._id,
        gameType: opts.gameType,
        seenAt: now,
      });
    }
    if (opts.roomId) {
      await db.insert("roomItemUsage", {
        roomId: opts.roomId,
        itemId: item._id,
        usedAt: now,
      });
    }
  }
  return picked;
}

/** Public mutation wrapper around pickItems (ad-hoc/client use). */
export const getItemsForFamily = mutation({
  args: {
    gameType: v.string(),
    count: v.number(),
    ageBand: v.optional(v.string()),
    familyId: v.optional(v.id("families")),
    category: v.optional(v.string()),
  },
  handler: async (ctx, args) =>
    pickItems(ctx.db, {
        scheduler: ctx.scheduler,
      gameType: args.gameType,
      count: args.count,
      ageBand: args.ageBand,
      familyId: args.familyId,
      category: args.category,
    }),
});

/**
 * Seed items with proper de-dup. Hash covers gameType + question/title +
 * answer so near-identical questions with different answers don't collide
 * (and identical ones do).
 */
export async function seedItemsHelper(
  db: DBWriter,
  args: { gameType: string; category: string; source?: string; items: any[] }
): Promise<number> {
  let added = 0;
  for (const item of args.items) {
    const title = item.question ?? item.title ?? item.name ?? item.riddle ?? "";
    const answer =
      item.correct_answer ?? item.answer ?? String(item.is_true ?? "");
    const contentHash = `${args.gameType}:${title}|${answer}`;
    const dup = await db
      .query("gameItems")
      .withIndex("by_hash", (q) =>
        q.eq("gameType", args.gameType).eq("contentHash", contentHash)
      )
      .first();
    if (dup) continue;
    await db.insert("gameItems", {
      gameType: args.gameType,
      category: args.category,
      itemData: item,
      contentHash,
      useCount: 0,
      source: args.source,
      difficulty: item.difficulty,
    });
    added++;
  }
  return added;
}

export const seedItems = mutation({
  args: {
    gameType: v.string(),
    category: v.string(),
    source: v.optional(v.string()),
    items: v.array(v.any()),
  },
  handler: async (ctx, args) => seedItemsHelper(ctx.db, args),
});

/** Count items left for a game type (used by the refill scheduler). */
export const poolSize = query({
  args: { gameType: v.string() },
  handler: async (ctx, args) => {
    const items = await ctx.db
      .query("gameItems")
      .withIndex("by_type", (q) => q.eq("gameType", args.gameType))
      .collect();
    return items.length;
  },
});

/** Stats for a family's seen history (for debugging / future UI). */
export const familyStats = query({
  args: { familyId: v.id("families") },
  handler: async (ctx, args) => {
    const seen = await ctx.db
      .query("familySeenItems")
      .withIndex("by_family", (q) => q.eq("familyId", args.familyId))
      .collect();
    const byGame: Record<string, number> = {};
    for (const row of seen) {
      byGame[row.gameType] = (byGame[row.gameType] ?? 0) + 1;
    }
    return byGame;
  },
});

export const seedItemsInternal = internalMutation({
  args: {
    gameType: v.string(),
    category: v.string(),
    source: v.optional(v.string()),
    items: v.array(v.any()),
  },
  handler: async (ctx, args) => seedItemsHelper(ctx.db, args),
});

/** ISO week key, e.g. "2026-W49" — leaderboard buckets reset weekly. */
export function weekKeyOf(ts: number): string {
  const d = new Date(ts);
  const day = (d.getDay() + 6) % 7; // Monday = 0
  d.setDate(d.getDate() - day + 3); // Thursday of this week
  const firstThursday = new Date(d.getFullYear(), 0, 4);
  const fDay = (firstThursday.getDay() + 6) % 7;
  firstThursday.setDate(firstThursday.getDate() - fDay + 3);
  const week =
    1 + Math.round((d.getTime() - firstThursday.getTime()) / (7 * 864e5));
  return `${d.getFullYear()}-W${String(week).padStart(2, "0")}`;
}

/**
 * Record a room's final scores into the family leaderboard.
 * Call before the room is closed/deleted.
 */
export async function recordFamilyScores(
  db: DBWriter,
  familyId: Id<"families">,
  gameType: string,
  players: { name: string; score: number }[]
): Promise<void> {
  const week = weekKeyOf(Date.now());
  for (const p of players) {
    if (!p.score || p.score <= 0) continue;
    const existing = await db
      .query("familyScores")
      .withIndex("by_family_player_week", (q) =>
        q.eq("familyId", familyId).eq("playerName", p.name).eq("weekKey", week)
      )
      .collect();
    const row = existing.find(
      (r) => r.gameType === gameType
    );
    if (row) {
      await db.patch(row._id, {
        points: row.points + p.score,
        updatedAt: Date.now(),
      });
    } else {
      await db.insert("familyScores", {
        familyId,
        playerName: p.name,
        gameType,
        points: p.score,
        weekKey: week,
        updatedAt: Date.now(),
      });
    }
  }
}

/**
 * End a game naturally: mark the room ended and record player scores into the
 * family leaderboard exactly once. Safe to call from any mutation; skips
 * recording when the room has no family or scores were already recorded
 * (e.g. a game that ended naturally and is later closed by the host).
 */
export async function endGameAndRecordScores(
  ctx: { db: DBWriter },
  room: Doc<"rooms">
): Promise<void> {
  await ctx.db.patch(room._id, {
    status: "ended",
    stateVersion: room.stateVersion + 1,
  });
  if (room.familyId && !room.scoresRecorded) {
    const players = await ctx.db
      .query("players")
      .withIndex("by_room", (q) => q.eq("roomId", room._id))
      .collect();
    await recordFamilyScores(
      ctx.db,
      room.familyId,
      room.gameType,
      players.map((p) => ({ name: p.name, score: p.score }))
    );
    await ctx.db.patch(room._id, { scoresRecorded: true });
  }
}

/** Weekly leaderboard for a family code: totals + per-game breakdown. */
export const getWeeklyLeaderboard = query({
  args: { familyCode: v.string() },
  handler: async (ctx, args) => {
    const family = await ctx.db
      .query("families")
      .withIndex("by_code", (q) => q.eq("code", args.familyCode.trim()))
      .unique();
    if (!family) return null;
    const week = weekKeyOf(Date.now());
    const rows = await ctx.db
      .query("familyScores")
      .withIndex("by_family_week", (q) =>
        q.eq("familyId", family._id).eq("weekKey", week)
      )
      .collect();
    const totals: Record<string, number> = {};
    const byGame: Record<string, Record<string, number>> = {};
    for (const r of rows) {
      totals[r.playerName] = (totals[r.playerName] ?? 0) + r.points;
      byGame[r.gameType] = byGame[r.gameType] ?? {};
      byGame[r.gameType][r.playerName] =
        (byGame[r.gameType][r.playerName] ?? 0) + r.points;
    }
    const ranking = Object.entries(totals)
      .map(([playerName, points]) => ({ playerName, points }))
      .sort((a, b) => b.points - a.points);
    // Return as arrays: Arabic player names are invalid Convex object keys
    const byGameList = Object.entries(byGame).map(([gameType, players]) => ({
      gameType,
      ranking: Object.entries(players)
        .map(([playerName, points]) => ({ playerName, points }))
        .sort((a, b) => b.points - a.points),
    }));
    return { weekKey: week, familyName: family.name, ranking, byGame: byGameList };
  },
});

/**
 * Normalize a trivia/rapid_fire gameItems row into the question shape the
 * games expect: { question, options, answer, category }.
 * Handles both stored shapes:
 *  - { title, options: [...], answer: index } (current seed shape)
 *  - { question, correct_answer, wrong_answers: [...] } (legacy family-original rows)
 */
export function normalizeQuizQuestion(data: any, category: string) {
  let options: string[] = Array.isArray(data?.options) ? data.options : [];
  let answer = typeof data?.answer === "number" ? data.answer : -1;
  // Rows with options but no answer index (correctAnswer stored as text).
  if (options.length > 0 && answer < 0) {
    const ca = data?.correctAnswer ?? data?.correct_answer;
    const idx = ca != null ? options.indexOf(String(ca)) : -1;
    answer = idx >= 0 ? idx : 0;
  }
  if (options.length === 0 && data?.correct_answer != null) {
    const wrongs: string[] = Array.isArray(data.wrong_answers)
      ? data.wrong_answers.map(String)
      : [];
    const correct = String(data.correct_answer);
    options = [correct, ...wrongs];
    for (let i = options.length - 1; i > 0; i--) {
      const j = Math.floor(Math.random() * (i + 1));
      [options[i], options[j]] = [options[j], options[i]];
    }
    answer = options.indexOf(correct);
  }
  return {
    question: data?.title || data?.question || data?.text || "سؤال",
    options,
    answer,
    category: category || "",
  };
}
