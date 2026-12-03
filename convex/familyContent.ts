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
import { query, mutation } from "./_generated/server";
import { v } from "convex/values";
import { Id } from "./_generated/dataModel";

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

/** Resolve (or create) a family from its code. */
export const ensureFamily = mutation({
  args: { code: v.string(), name: v.optional(v.string()) },
  handler: async (ctx, args) => {
    const code = args.code.trim();
    const existing = await ctx.db
      .query("families")
      .withIndex("by_code", (q) => q.eq("code", code))
      .unique();
    if (existing) {
      await ctx.db.patch(existing._id, { lastSeenAt: Date.now() });
      return existing._id;
    }
    return await ctx.db.insert("families", {
      code,
      name: args.name,
      createdAt: Date.now(),
      lastSeenAt: Date.now(),
    });
  },
});

/**
 * Serve `count` unseen, shuffled items for a family.
 * Resets the family's seen-history for the bucket when the pool is exhausted.
 * Without a familyId, falls back to shuffled least-recently-used items.
 */
export const getItemsForFamily = mutation({
  args: {
    gameType: v.string(),
    count: v.number(),
    ageBand: v.optional(v.string()),
    familyId: v.optional(v.id("families")),
    category: v.optional(v.string()),
  },
  handler: async (ctx, args) => {
    const accepted = BAND_DIFFICULTIES[args.ageBand ?? "family"] ?? null;
    const all = await ctx.db
      .query("gameItems")
      .withIndex("by_type", (q) => q.eq("gameType", args.gameType))
      .collect();

    const pool = all.filter((item) => {
      if (args.category && item.category !== args.category) return false;
      if (accepted === null) return true;
      const d = item.difficulty;
      return d === undefined || accepted.includes(d);
    });

    if (pool.length === 0) return [];

    let unseen = pool;
    if (args.familyId) {
      const seen = await ctx.db
        .query("familySeenItems")
        .withIndex("by_family_gameType", (q) =>
          q.eq("familyId", args.familyId!).eq("gameType", args.gameType)
        )
        .collect();
      const seenIds = new Set(seen.map((s) => s.itemId));
      unseen = pool.filter((item) => !seenIds.has(item._id));

      if (unseen.length === 0) {
        // Pool exhausted — reset this family's cycle for this game type.
        for (const row of seen) {
          if (pool.some((item) => item._id === row.itemId)) {
            await ctx.db.delete(row._id);
          }
        }
        unseen = pool;
      }
    } else {
      // No family: rotate by least-recently-used so repeats are unlikely.
      unseen = [...pool].sort((a, b) => (a.lastUsed ?? 0) - (b.lastUsed ?? 0));
    }

    const picked = shuffle(unseen).slice(0, args.count);

    const now = Date.now();
    for (const item of picked) {
      await ctx.db.patch(item._id, {
        lastUsed: now,
        useCount: item.useCount + 1,
      });
      if (args.familyId) {
        await ctx.db.insert("familySeenItems", {
          familyId: args.familyId,
          itemId: item._id,
          gameType: args.gameType,
          seenAt: now,
        });
      }
    }
    return picked;
  },
});

/**
 * Seed items with proper de-dup. Hash covers gameType + question/title +
 * answer so near-identical questions with different answers don't collide
 * (and identical ones do).
 */
export const seedItems = mutation({
  args: {
    gameType: v.string(),
    category: v.string(),
    source: v.optional(v.string()),
    items: v.array(v.any()),
  },
  handler: async (ctx, args) => {
    let added = 0;
    for (const item of args.items) {
      const title = item.question ?? item.title ?? item.name ?? item.riddle ?? "";
      const answer =
        item.correct_answer ?? item.answer ?? String(item.is_true ?? "");
      const contentHash = `${args.gameType}:${title}|${answer}`;
      const dup = await ctx.db
        .query("gameItems")
        .withIndex("by_hash", (q) =>
          q.eq("gameType", args.gameType).eq("contentHash", contentHash)
        )
        .first();
      if (dup) continue;
      await ctx.db.insert("gameItems", {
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
