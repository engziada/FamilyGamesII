#!/usr/bin/env bash
# Seed the content packs into the Convex backend.
# Usage:
#   npx convex dev        # in one terminal (or set CONVEX_URL)
#   ./scripts/seed_content_packs.sh
# Idempotent: seedItems de-duplicates by content hash.
set -euo pipefail
cd "$(dirname "$0")/.."
for pack in content_packs/*.json; do
  echo "== $pack"
  npx convex run familyContent:seedItems --args "$(cat "$pack" | python3 -c "
import json,sys
p=json.load(sys.stdin)
print(json.dumps({'gameType': p['game_type'], 'category': p['category'], 'source': p.get('source','pack'), 'items': p['items']}, ensure_ascii=False))
")"
done
