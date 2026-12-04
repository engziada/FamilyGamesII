import { defineSchema, defineTable } from "convex/server";
import { v } from "convex/values";

export default defineSchema({
  /**
   * Game rooms — one record per active room.
   */
  rooms: defineTable({
    gameType: v.string(),
    host: v.string(),
    status: v.union(
      v.literal("waiting"),
      v.literal("playing"),
      v.literal("preparing"),
      v.literal("round_active"),
      v.literal("thinking"),
      v.literal("asking"),
      v.literal("buzzed"),
      v.literal("validating"),
      v.literal("scoring"),
      v.literal("bidding"),
      v.literal("performing"),
      v.literal("ended")
    ),
    settings: v.object({
      rounds: v.optional(v.number()),
      time_limit: v.optional(v.number()),
      teamCount: v.optional(v.number()),
      /** Age band for content filtering: 'kids' | 'juniors' | 'family' (default). */
      ageBand: v.optional(v.string()),
      /** Level for games that generate their own problems: 'medium' | 'hard' | 'expert'. */
      level: v.optional(v.string()),
    }),
    currentPlayer: v.optional(v.string()),
    currentRound: v.optional(v.number()),
    stateVersion: v.number(),
    roomCode: v.optional(v.string()),
    /** Optional persistent family this room belongs to (drives cross-session history). */
    familyId: v.optional(v.id("families")),
    /** Set once the game's final scores have been written to familyScores (prevents double-count). */
    scoresRecorded: v.optional(v.boolean()),
  })
    .index("by_status", ["status"])
    .index("by_gameType", ["gameType"])
    .index("by_roomCode", ["roomCode"]),

  /**
   * Players — one record per player per room.
   */
  players: defineTable({
    roomId: v.id("rooms"),
    name: v.string(),
    isHost: v.boolean(),
    score: v.number(),
    avatar: v.optional(v.string()),
    connected: v.boolean(),
    teamId: v.optional(v.number()),
  })
    .index("by_room", ["roomId"])
    .index("by_room_name", ["roomId", "name"]),

  /**
   * Game state — per-room game-specific state blob.
   * Varies by game type (charades items, trivia questions, riddle data, etc.)
   */
  gameState: defineTable({
    roomId: v.id("rooms"),
    gameType: v.string(),
    /** Generic state blob — each game type stores its own shape */
    state: v.any(),
  }).index("by_room", ["roomId"]),

  /**
   * Game items — content synced from SQLite cache.
   * Trivia questions, charades movies, pictionary words, riddles, characters.
   */
  gameItems: defineTable({
    gameType: v.string(),
    category: v.string(),
    itemData: v.any(),
    contentHash: v.string(),
    lastUsed: v.optional(v.number()),
    useCount: v.number(),
    source: v.optional(v.string()),
    /** Age-band tag: 'kids' | 'easy' | 'medium' | 'hard'. Untagged items suit everyone. */
    difficulty: v.optional(v.string()),
  })
    .index("by_type", ["gameType"])
    .index("by_type_category", ["gameType", "category"])
    .index("by_hash", ["gameType", "contentHash"])
    .index("by_type_lastUsed", ["gameType", "lastUsed"]),

  /**
   * Room item usage — tracks which items a room has seen (anti-repetition).
   */
  roomItemUsage: defineTable({
    roomId: v.id("rooms"),
    itemId: v.id("gameItems"),
    usedAt: v.number(),
  })
    .index("by_room", ["roomId"])
    .index("by_room_item", ["roomId", "itemId"]),

  /**
   * Reactions — ephemeral emoji reactions (TTL-based cleanup).
   */
  reactions: defineTable({
    roomId: v.id("rooms"),
    playerName: v.string(),
    emoji: v.string(),
    createdAt: v.number(),
  }).index("by_room", ["roomId"]),

  /**
   * Families — a persistent household identity across sessions.
   * Created once from a family code; stored on each device (localStorage).
   * Drives cross-session "seen" history so questions never repeat until
   * the pool for that game type + age band is exhausted, then the cycle resets.
   */
  families: defineTable({
    code: v.string(),
    name: v.optional(v.string()),
    createdAt: v.number(),
    lastSeenAt: v.number(),
  }).index("by_code", ["code"]),

  /**
   * Family seen items — which content items a family has already seen,
   * across all rooms and sessions. Cleared per (family, gameType, difficulty)
   * bucket when the pool is exhausted so the cycle restarts.
   */
  /**
   * Family scores — points accumulated per player per game per ISO week,
   * powering the weekly family leaderboard.
   */
  familyScores: defineTable({
    familyId: v.id("families"),
    playerName: v.string(),
    gameType: v.string(),
    points: v.number(),
    weekKey: v.string(),
    updatedAt: v.number(),
  })
    .index("by_family_week", ["familyId", "weekKey"])
    .index("by_family_player_week", ["familyId", "playerName", "weekKey"]),

  familySeenItems: defineTable({
    familyId: v.id("families"),
    itemId: v.id("gameItems"),
    gameType: v.string(),
    seenAt: v.number(),
  })
    .index("by_family", ["familyId"])
    .index("by_family_item", ["familyId", "itemId"])
    .index("by_family_gameType", ["familyId", "gameType"]),
});
