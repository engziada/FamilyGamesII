# Family Games II — Project Analysis Report

> Generated: 2026-05-11
> Analyst: Claude Code

---

## 📋 Overview

**Family Games II** (ألعاب العيلة) is a modern Arabic-first multiplayer party games platform with real-time gameplay powered by **Convex** and served via **Flask**. The project supports 8+ game modes with 2-8 players per room, featuring dark mode, RTL layout, animated scoreboards, and AI-powered content validation.

---

## 🏗️ Architecture

```
Browser ←→ Convex (real-time subscriptions + mutations — ALL game logic)
Browser ←→ Flask  (page serving only — no WebSocket, no game state)
```

**Key design decision**: Real-time game logic is **fully decoupled** from the web server. Flask is purely a template renderer that injects `CONVEX_URL` into HTML. All state management, multiplayer sync, and game rules execute in Convex serverless functions.

---

## 📁 Directory Structure

```
FamilyGamesII/
├── app.py                      # Flask entry (3 routes only)
├── config.py                   # Dev/Prod config classes
├── convex/                     # ⭐ CORE — Convex serverless functions (TypeScript)
│   ├── schema.ts               # DB schema (rooms, players, gameState, gameItems, reactions)
│   ├── rooms.ts                # Room CRUD mutations
│   ├── gameState.ts            # Game lifecycle + state queries
│   ├── contentSeeder.ts        # Idempotent content import via HTTP API
│   ├── crons.ts                # Stale room cleanup scheduler
│   ├── cleanup.ts              # Cleanup utilities
│   ├── reactions.ts            # Emoji reaction system
│   ├── helpers.ts              # Shared utilities
│   ├── _generated/             # Auto-generated Convex API client
│   └── games/                  # Game-specific Convex logic (8 files)
│       ├── charades.ts
│       ├── pictionary.ts
│       ├── trivia.ts
│       ├── rapidFire.ts
│       ├── twentyQuestions.ts
│       ├── riddles.ts
│       ├── busComplete.ts
│       └── whoAmI.ts
├── games/                      # ⚠️ LEGACY — Python game models (unused at runtime)
│   ├── base.py                 # BaseGame class
│   ├── registry.py             # Game type → factory mapping
│   ├── charades/models.py
│   ├── pictionary/models.py
│   ├── trivia/models.py
│   ├── rapid_fire/models.py
│   ├── riddles/models.py
│   ├── twenty_questions/models.py
│   └── bus_complete/models.py
├── models/                     # SQLAlchemy models (SQLite)
│   └── game_items.py           # GameItem + RoomItemUsage tables
├── services/                   # Python data layer
│   ├── data_manager.py         # Caching, prefetching, anti-repetition
│   ├── data_service.py         # Fetcher coordination
│   ├── game_room_service.py    # In-memory room CRUD
│   ├── realtime_sync.py        # Public/private state builders
│   └── fetchers/               # Data fetchers
│       ├── base_fetcher.py
│       ├── charades_fetcher.py
│       ├── pictionary_fetcher.py
│       ├── trivia_fetcher.py
│       ├── riddles_fetcher.py
│       └── trivia_categories.py
├── static/
│   ├── css/style.css           # Full CSS: dark mode, animations, mobile RTL
│   ├── js/
│   │   ├── convexClient.js     # Convex SDK singleton
│   │   ├── lobby.js            # Room create/join via Convex mutations
│   │   ├── gameController.js   # Main orchestrator + state subscriptions
│   │   ├── gameUI.js           # Shared DOM helpers (players, scores, end-game)
│   │   ├── timer.js            # Countdown with progress bar
│   │   ├── sound.js            # Sound effects + mute toggle
│   │   ├── reactions.js        # Floating emoji reactions
│   │   ├── enhancements.js     # Confetti, score animations, rules, avatars
│   │   └── renderers/          # 9 game-specific UI renderers
│   └── data/                   # Static JSON + wordlists
│       ├── charades_items.json
│       ├── riddles.json
│       ├── twenty_questions_words.json
│       ├── bus_complete_dictionary.json
│       ├── arabic_wordlist.txt (34K words — Hans Wehr)
│       └── validated_words.json
├── templates/
│   ├── base.html               # Layout + Convex SDK + dark mode toggle
│   ├── index.html              # Game catalog + create/join modals
│   └── game.html               # Game board + sidebar + controls
├── tests/                      # pytest + Playwright
├── pyproject.toml
├── requirements.txt
├── dev-requirements.txt
└── README.md
```

---

## 🎮 Game Modes (8 active)

| Game | Arabic | Type | AI Validation | Python Model | Convex Logic |
|---|---|---|---|---|---|
| **Charades** | بدون كلام | Act & guess | ❌ | ✅ | ✅ |
| **Pictionary** | ارسم وخمّن | Draw & guess | ❌ | ✅ | ✅ |
| **Trivia** | بنك المعلومات | Multiple choice | ✅ (Groq) | ✅ | ✅ |
| **Rapid Fire** | الأسئلة السريعة | Buzz-in speed | ✅ (Groq) | ✅ | ✅ |
| **Twenty Questions** | عشرين سؤال | Yes/No deduction | ❌ | ✅ | ✅ |
| **Riddles** | الألغاز | 3-attempt with hints | ❌ | ✅ | ✅ |
| **Bus Complete** | أتوبيس كومبليت | Category fill race | ✅ (Groq) | ✅ | ✅ |
| **Who Am I?** | من أنا؟ | Character guessing | ❌ | ❌ | ✅ |
| **Meen Yazood?** | مين يزوّد؟ | Trivia variant | ❌ | ❌ | ✅ |

**Disabled**: Pictionary (maintenance mode, toggled in `app.py` GAME_CATALOG).

---

## 🔧 Tech Stack

| Layer | Technology |
|---|---|
| **Backend** | Flask 3.1 (HTTP only), Convex (serverless functions) |
| **Database** | SQLite via SQLAlchemy 2.0 (local), Convex (cloud) |
| **Real-time** | Convex subscriptions (WebSocket under the hood) |
| **Frontend** | Vanilla JS modules, Bootstrap 5 RTL, Animate.css |
| **AI** | Groq API — Llama 3.3 70B (trivia translation + Bus Complete validation) |
| **Package managers** | uv (Python), npm (Node.js/Convex) |
| **Testing** | pytest, Playwright |
| **Deployment** | gunicorn (production WSGI) |

---

## 🔑 Key Findings

### 1. Dual Backend — Legacy vs Active
The project has a **split architecture** with parallel game logic:
- **Python models** (`games/`) — in-memory, use `game_rooms` dict, not used at runtime
- **TypeScript/Convex** (`convex/games/`) — the actual running game logic

The Python layer is **dead code** from the pre-Convex architecture. Flask's `GAME_CATALOG` lists 9 games; `games/registry.py` only lists 7.

### 2. Bus Complete — Most Complex Game
`games/bus_complete/models.py` (724 lines) is the most feature-rich module with:
- Multi-tier validation: Letter → categorized dictionary → validated words → Hans Wehr wordlist → Groq AI
- Player voting system for word validity (majority rules)
- Persistent word validation file (`validated_words.json`)
- Real-time partial submission tracking

### 3. Data Pipeline
- **224 Arabic game items** seeded into Convex via `node scripts/seedContent.mjs`
- Content deduplication by SHA-256 hash in `models/game_items.py`
- Anti-repetition tracking per room via `RoomItemUsage` table
- Auto-refetch threshold: < 10 cached items triggers background fetch

### 4. AI Integration Points
| Use Case | Model | API |
|---|---|---|
| Trivia translation (EN→AR) | Mixtral 8x7b | Groq |
| Bus Complete word validation | Llama 3.3 70B | Groq |

### 5. Content Fetchers
| Fetcher | Source | Fallback |
|---|---|---|
| Charades | elcinema.com (web scraping) | 150+ static items in code |
| Pictionary | None (online placeholder) | Static vocabulary (10 categories) |
| Trivia | OpenTDB + static Egyptian cinema | Groq translation |
| Riddles | Remote JSON endpoint | Local `riddles.json` |

### 6. Frontend Architecture
- **9 renderer modules** — one per game type, loaded dynamically via Jinja2 conditionals
- **gameController.js** manages Convex subscriptions, delegates to renderers
- **Real-time flow**: Convex mutation → subscription callback → `handleStateUpdate()` → `renderer.render()`
- State version tracking prevents stale update rendering
- 5-second auto-redirect after game ends

### 7. UX Features
- Dark mode with system preference detection (T key toggle)
- Confetti celebrations on game end (canvas-confetti)
- Animated score changes (+X fly-up with glow)
- Floating emoji reactions (😂 👏 🔥 😱 ❤️)
- Game rules modal for all games ("كيف تلعب؟")
- Copy room code with clipboard API
- Avatar picker (20 emoji avatars)
- Keyboard shortcuts (T=theme, M=mute, H=help, Esc=close)
- Haptic feedback on mobile (vibrate patterns)
- Toast notifications replacing all browser alerts
- Mobile-optimized: 44px touch targets, swipe-to-dismiss, responsive sidebar reordering

### 8. Test Infrastructure
- `tests/conftest.py` provides fixtures for: Flask app, test client, SocketIO client, game rooms, sample data
- Fixtures exist for: Charades, Trivia, Bus Complete, Rapid Fire games
- Bus Complete tests disable validation (`validate_answers: False`) for test isolation
- Playwright configured in `dev-requirements.txt` but no `.spec.ts` files present

---

## ⚠️ Potential Issues

1. **Orphaned Python game code** — `games/` models are never imported by the running Flask app
2. **Pictionary disabled** — Listed in catalog but marked `disabled: True` with no active Convex logic visible
3. **Test/architecture mismatch** — conftest.py imports `socketio` and `game_rooms` from `app.py`, which no longer exist in the current codebase
4. **No Convex TypeScript compilation pipeline visible** — `convex/` contains `.ts` files but no build step documented
5. **Missing renderer files** — Some referenced renderer JS files may need to exist in `static/js/renderers/` or `static/js/components/`
6. **Web scraping fragility** — `CharadesFetcher` and `PictionaryFetcher` rely on scraping elcinema.com with no structured API
7. **Race condition in Twenty Questions** — `question_count` checked before increment, `MAX_QUESTIONS = 20` allows question 20 but not 21
8. **Bus Complete `player_votes` key structure** — Uses `category|normalized_word` as key, which could collide if category names contain `|`

---

## 📊 Complexity Ranking

| Game | Backend Complexity | Frontend Complexity | Data Source |
|---|---|---|---|
| Bus Complete | 🔴 Very High | 🟠 High | Static + AI |
| Riddles | 🟠 High | 🟡 Medium | Static + API |
| Rapid Fire | 🟠 High | 🟠 High | Static + Groq |
| Trivia | 🟡 Medium | 🟡 Medium | Multi-source |
| Twenty Questions | 🟡 Medium | 🟠 High | Static |
| Charades | 🟢 Low | 🟡 Medium | Static + Scraping |
| Pictionary | 🟢 Low (disabled) | 🟡 Medium | Static |
| Who Am I? | 🟢 Low | 🟡 Medium | Convex only |

---

## 📈 Recent Git Trajectory

```
d5b610c docs: add comprehensive codebase analysis report
34d22dd fix: improve player cleanup, add riddles data service, enhance mobile UX
e89b63b feat: refactor game architecture with service layer and realtime sync
9f90f9a feat: remove four game modes — keep only Charades, Pictionary, Trivia
209405c feat: add three new game modes — Rapid Fire, Twenty Questions, Riddles
```

The project evolved through a significant architecture rewrite: started with many modes, trimmed to 3 core modes, then rebuilt with Convex and expanded to 8+ modes.