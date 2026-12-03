/**
 * Fresh content generation via Groq (Llama) — tops up the item pool when a
 * family's history has drained it, so questions stay fresh forever.
 *
 * Setup: npx convex env set GROQ_API_KEY <key>  (free key: https://console.groq.com)
 * If the key is missing or the API fails, games silently keep using the
 * existing bank — generation is a top-up, never a hard dependency.
 */
import { internalAction } from "./_generated/server";
import { internal } from "./_generated/api";
import { v } from "convex/values";

const GROQ_URL = "https://api.groq.com/openai/v1/chat/completions";
const MODEL = "llama-3.3-70b-versatile";

const PROMPTS: Record<string, string> = {
  trivia: `أسئلة معلومات عامة بالعربية للعائلة المصرية. كل سؤال له 4 اختيارات وإجابة صحيحة واحدة. ركّز على: طبيعة، علوم، تاريخ، جغرافيا، رياضة، أكل. تجنّب الأسئلة الدينية والسياسية.`,
  rapid_fire: `أسئلة سريعة بالعربية بإجابات قصيرة حاسمة. منوّعة: ألوان، أرقام، حيوانات، مهن، بلاد.`,
  true_false: `عبارات صح أو غلط بالعربية، منوّعة وممتعة لكل الأعمار، بدون دين أو سياسة.`,
  charades: `كلمات تمثيلية (أفلام مصرية قديمة وحديثة، مسرحيات، أغانٍ، أفعال، حيوانات) مناسبة للعائلة.`,
  pictionary: `كلمات سهلة الرسم (جماد، حيوان، أكل، مهن) مناسبة للأطفال والعائلة.`,
  riddles: `ألغاز عربية ذكية قصيرة مع الإجابة وبدائل مقبولة وتلميحات.`,
};

const DIFFICULTY_GUIDE: Record<string, string> = {
  kids: "للأطفال 4-7 سنين: بسيطة جداً، مفردات سهلة، مواضيع مألوفة (حيوانات، ألوان، أكل).",
  easy: "سهلة لكل العيلة.",
  medium: "متوسطة الصعوبة للكبار والشباب.",
  hard: "صعبة نسبياً لمحبي التحدي.",
};

function itemShape(gameType: string): string {
  switch (gameType) {
    case "trivia":
    case "rapid_fire":
      return `{"question": "...", "options": ["أ","ب","ج","د"], "answer": 0, "difficulty": "easy"}`;
    case "true_false":
      return `{"question": "عبارة...", "is_true": true, "difficulty": "easy"}`;
    case "charades":
    case "pictionary":
      return `{"name": "...", "difficulty": "kids"}`;
    case "riddles":
      return `{"riddle": "...", "answer": "...", "accepted_answers": ["..."], "hints": ["..."], "difficulty": "kids"}`;
    default:
      return "{}";
  }
}

export const refillPool = internalAction({
  args: {
    gameType: v.string(),
    category: v.string(),
    count: v.number(),
    difficulty: v.optional(v.string()),
  },
  handler: async (ctx, args) => {
    const apiKey = process.env.GROQ_API_KEY;
    if (!apiKey) {
      console.warn("[contentGenerator] GROQ_API_KEY not set — skipping refill");
      return 0;
    }
    const guide = PROMPTS[args.gameType];
    if (!guide) return 0;

    const difficulty = args.difficulty ?? "easy";
    const prompt = `${guide}
${DIFFICULTY_GUIDE[difficulty] ?? DIFFICULTY_GUIDE.easy}
اكتب ${args.count} عنصر جديد ومتنوع. رد بصيغة JSON فقط: مصفوفة من العناصر بالشكل ده:
${itemShape(args.gameType)}
ممنوع أي نص خارج الـ JSON.`;

    try {
      const res = await fetch(GROQ_URL, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${apiKey}`,
        },
        body: JSON.stringify({
          model: MODEL,
          messages: [{ role: "user", content: prompt }],
          temperature: 0.9,
          max_tokens: 3000,
        }),
      });
      if (!res.ok) {
        console.warn(`[contentGenerator] Groq HTTP ${res.status}`);
        return 0;
      }
      const body = await res.json();
      const text: string = body.choices?.[0]?.message?.content ?? "";
      const match = text.match(/\[[\s\S]*\]/);
      if (!match) return 0;
      const items = JSON.parse(match[0]);
      if (!Array.isArray(items) || items.length === 0) return 0;
      for (const item of items) {
        if (!item.difficulty) item.difficulty = difficulty;
      }
      return await ctx.runMutation(internal.familyContent.seedItemsInternal, {
        gameType: args.gameType,
        category: args.category,
        source: `groq:${MODEL}`,
        items,
      });
    } catch (e) {
      console.warn(`[contentGenerator] refill failed: ${e}`);
      return 0;
    }
  },
});

/**
 * Schedule a background refill when the pool for a game type drops below
 * `threshold`. Call from game mutations after picking items. Safe no-op
 * when GROQ_API_KEY is unset.
 */
export async function scheduleRefillIfLow(
  ctx: any,
  opts: { gameType: string; category: string; threshold?: number; difficulty?: string }
) {
  const items = await ctx.db
    .query("gameItems")
    .withIndex("by_type", (q: any) => q.eq("gameType", opts.gameType))
    .collect();
  if (items.length >= (opts.threshold ?? 15)) return;
  await ctx.scheduler.runAfter(0, internal.contentGenerator.refillPool, {
    gameType: opts.gameType,
    category: opts.category,
    count: 20,
    difficulty: opts.difficulty ?? "easy",
  });
}
