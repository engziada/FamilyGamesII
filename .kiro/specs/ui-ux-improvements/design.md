# Design Document — UI/UX Improvements

## Overview

هذا المستند يصف التصميم التقني لمجموعة إصلاحات الواجهة البصرية والسلوكية لتطبيق **ألعاب العيلة**. التطبيق مبني على Flask + Convex + Bootstrap 5 RTL + Vanilla JS. الإصلاحات العشرة المطلوبة تُعالج مشاكل: رموز تصميم CSS مفقودة، تعارض معرّفات DOM، ظهور عناصر تحكّم المضيف، حالات التحميل على الأزرار، أنماط مضمّنة، بنية `tokens.css`، زر العودة للرئيسية، نافذة تأكيد المغادرة، التمرير التلقائي على الهاتف، وإدارة حالة بطاقات التحقق في `bus_complete`.

---

## Architecture

التطبيق يتبع بنية Client-Server كلاسيكية مع طبقة Convex للحالة المشتركة في الوقت الفعلي:

```
Browser (Vanilla JS)
  ├── base.html         ← shell: CSS links, dark mode toggle, script imports
  ├── index.html        ← landing page: create/join modals
  ├── game.html         ← game page: status bar, game-area, sidebar
  │
  ├── static/css/
  │   ├── tokens.css    ← design tokens (:root variables)
  │   └── style.css     ← component styles (imports tokens)
  │
  └── static/js/
      ├── gameUI.js         ← shared DOM rendering helpers
      ├── gameController.js ← Convex subscription orchestrator
      ├── enhancements.js   ← UX extras (confetti, avatars, shortcuts)
      └── renderers/
          └── busCompleteRenderer.js ← bus_complete game renderer

Flask (app.py)
  └── Renders templates with: player_name, room_id, game_type, is_host, etc.

Convex (convex/)
  └── gameState, rooms, reactions mutations & queries
```

كل الإصلاحات **مقتصرة على Frontend** — لا تغييرات في Flask routes أو Convex schema.

---

## Components and Interfaces

### Component 1: `.dark-mode-toggle` CSS Class (Req 1)

**الملفات المتأثرة:** `base.html`، `style.css`

**المشكلة:** زر `#dark-mode-toggle` يستخدم `style="top: 10px; left: 10px; z-index: 1050; opacity: 0.7;"` مباشرةً.

**الحل:**
1. إزالة خاصية `style` من زر `#dark-mode-toggle` في `base.html`.
2. إضافة فئة `.dark-mode-toggle` على الزر.
3. تعريف الفئة في `style.css`:

```css
.dark-mode-toggle {
  position: fixed;
  top: var(--space-2);       /* 0.5rem ≈ 10px */
  left: var(--space-2);      /* 0.5rem ≈ 10px — RTL: left stays left for this control */
  z-index: var(--z-fixed);   /* 1030 */
  opacity: var(--opacity-subtle, 0.7);
}
```

4. إضافة `--opacity-subtle: 0.7;` في `:root` بـ `tokens.css`.

---

### Component 2: Resolve `#game-status` ID Conflict (Req 2)

**الملفات المتأثرة:** `game.html`، `gameUI.js`

**المشكلة:** يوجد عنصران بنفس المعرّف `game-status`:
- `<span id="game-status">` في شريط الحالة داخل `game.html`
- `#game-status { position: fixed; bottom: 2rem; }` في `style.css` — مخصص للعنصر العائم

`gameUI.updateStatus()` تستهدف `#game-status` وهو يُعيد العنصر العائم بدلاً من نص شريط الحالة.

**الحل:**
1. تغيير `<span id="game-status">` في `game.html` إلى `<span id="status-text">`.
2. تحديث `gameUI.updateStatus()` ليستهدف `#status-text` بدلاً من `#game-status`.
3. العنصر العائم `#game-status` (المُعرَّف بـ CSS فقط) يبقى كما هو — يُعرض بواسطة JS عند الحاجة أو يُضاف ديناميكياً.
4. مراجعة باقي ملفات JS للتأكد من عدم وجود إشارات مكسورة.

**خريطة التغييرات:**

| الملف | قبل | بعد |
|-------|-----|-----|
| `game.html` | `<span id="game-status">` | `<span id="status-text">` |
| `gameUI.js` `updateStatus()` | `getElementById('game-status')` | `getElementById('status-text')` |

---

### Component 3: Host Controls Visibility (Req 3)

**الملفات المتأثرة:** `game.html`، `gameUI.js`، `gameController.js`

**المشكلة:** `#btn-start-game` لا يحتوي على `data-is-host` من الـ template — يعتمد فقط على تعيين JS لاحق، لكن `gameUI.updateStatus()` تقرأه قبل أن يُعيَّن.

**الحل:**

1. **`game.html`** — حقن `data-is-host` من Jinja2:

```html
<button id="btn-start-game"
        data-is-host="{{ 'true' if is_host else 'false' }}"
        class="btn btn-success btn-lg animate__animated animate__pulse animate__infinite">
  <i class="fas fa-play-circle me-2"></i> ابدأ اللعبة
</button>
```

2. **`gameController.js`** `handleStateUpdate()` — تحديث `dataset.isHost` و `dataset.playerCount` في كل تحديث (هذا موجود فعلاً، يُبقى كما هو).

3. **`gameUI.js`** `updateWaitingMessage()` — منطق إظهار `#host-controls` يعتمد على `startBtn.dataset.isHost === 'true'` (صحيح بالفعل، يعمل بعد حقن القيمة الأولية).

4. **`game.html`** Flask route — التأكد من تمرير `is_host` للـ template:

```python
# app.py — في route الـ game page
is_host = (player_name == room_data.get('host'))
return render_template('game.html', ..., is_host=is_host)
```

---

### Component 4: Loading State on Create/Join Buttons (Req 4)

**الملفات المتأثرة:** `index.html` (JavaScript section)

**النمط:** دالة مساعدة `setButtonLoading(btn, isLoading, originalHTML)` تُستخدَم من كلا الزرين:

```javascript
/**
 * Toggle a button into/out of loading state.
 * @param {HTMLButtonElement} btn
 * @param {boolean} loading
 * @param {string} loadingText - Arabic loading text
 * @param {string} originalHTML - Saved original innerHTML
 */
function setButtonLoading(btn, loading, loadingText, originalHTML) {
  if (loading) {
    btn.disabled = true;
    btn.dataset.originalHtml = originalHTML ?? btn.innerHTML;
    btn.innerHTML = `<span class="spinner-border spinner-border-sm me-2" role="status" aria-hidden="true"></span>${loadingText}`;
  } else {
    btn.disabled = false;
    btn.innerHTML = btn.dataset.originalHtml || originalHTML;
    delete btn.dataset.originalHtml;
  }
}
```

**تطبيق على `#btn-create-room`:**

```javascript
document.getElementById('btn-create-room').addEventListener('click', async () => {
  const btn = document.getElementById('btn-create-room');
  const origHtml = btn.innerHTML;
  setButtonLoading(btn, true, 'جاري الإنشاء...');
  try {
    // ... existing create logic ...
  } catch (e) {
    setButtonLoading(btn, false, '', origHtml);
    // show error
  }
  // On success: navigation happens → button state irrelevant
});
```

**تطبيق على `#btn-join-confirm`:**

```javascript
document.getElementById('btn-join-confirm').addEventListener('click', async () => {
  const btn = document.getElementById('btn-join-confirm');
  const origHtml = btn.innerHTML;
  setButtonLoading(btn, true, 'جاري الانضمام...');
  try {
    // ... existing join logic ...
  } catch (e) {
    setButtonLoading(btn, false, '', origHtml);
    // show error
  }
});
```

الحماية من الإرسال المزدوج تأتي من `btn.disabled = true` الذي يمنع أحداث `click` الإضافية.

---

### Component 5: Remove Inline Styles from `game.html` (Req 5)

**الملفات المتأثرة:** `game.html`، `style.css`

**الأنماط المضمّنة المستهدفة:**

| العنصر | الأنماط المضمّنة | الفئة البديلة |
|--------|-----------------|----------------|
| `#room-code-display` | `font-size: clamp(1.5rem, 5vw, 2rem); letter-spacing:6px; cursor:pointer;` | `.room-code-display` |
| `.progress` (timer bar) | `width: clamp(80px, 15vw, 120px); height: 8px;` | `.timer-progress` |

**CSS جديد في `style.css`:**

```css
.room-code-display {
  font-size: clamp(1.5rem, 5vw, 2rem);
  letter-spacing: 6px;
  cursor: pointer;
}

.timer-progress {
  width: clamp(80px, 15vw, 120px);
  height: 8px;
}
```

**التعديلات في `game.html`:**

```html
<!-- قبل -->
<span id="room-code-display" class="fw-bold text-primary"
      style="font-size: clamp(1.5rem, 5vw, 2rem); letter-spacing:6px; cursor:pointer;"
      title="اضغط للنسخ">----</span>

<!-- بعد -->
<span id="room-code-display" class="fw-bold text-primary room-code-display"
      title="اضغط للنسخ">----</span>
```

```html
<!-- قبل -->
<div class="progress" style="width: clamp(80px, 15vw, 120px); height: 8px;">

<!-- بعد -->
<div class="progress timer-progress">
```

---

### Component 6: Fix `:root` Block Structure in `tokens.css` (Req 6)

**الملفات المتأثرة:** `tokens.css`

**المشكلة:** بفحص `tokens.css` الحالي، تبدأ كتلة `:root` بـ `{` مباشرةً بعد `:root` في نفس السطر مع تعليق، وتستمر لصفحات دون إغلاق واضح منفصل. هذا يخلق غموضاً في بعض parsers وأدوات التطوير.

**المطلوب:** كل كتلة `:root` يجب أن:
1. تبدأ بـ `:root {` في سطر مستقل
2. تنتهي بـ `}` في سطر مستقل منفصل
3. لا توجد متغيّرات `--x` خارج نطاق `:root` أو `[data-theme]`

**الفحص:** من قراءة `tokens.css` الحالي، الكتلة الأولى `:root {` تحتوي على تعليقات مدمجة وتُغلق بـ `}` ثم تفتح `:root` ثانية للـ semantic tokens. هذا صحيح نحوياً لكن المتغيّرات بين الكتلتين (مثل `--color-bg-main`, `--color-surface`, `--color-text`, `--color-text-light`) مُعرَّفة داخل التعليقات مدمجة بدون فاصل واضح — تحتاج مراجعة للتأكد من إغلاق صحيح.

**الإصلاح:** إعادة تنسيق `tokens.css` بحيث:
- كل قسم ينتهي بـ `}` في سطر خاص
- إضافة `--opacity-subtle: 0.7;` لـ Requirement 1

---

### Component 7: Contextual Back-to-Home Button (Req 7)

**الملفات المتأثرة:** `gameUI.js` (دالة `showEndGameScreen()`)

**المشكلة:** `showEndGameScreen()` تُصيِّر بالفعل زر `<a href="/">` لكن يجب التأكد من:
1. وجوده بشكل واضح وبارز
2. عدم ظهوره في حالات غير `ended`
3. تكامله مع `#end-countdown`

**الفحص الحالي:** الدالة تُصيِّر هذا HTML:
```html
<a href="/" class="btn btn-primary"><i class="fas fa-home"></i> الرئيسية</a>
<span class="text-muted small" id="end-countdown">...</span>
```

هذا صحيح — Req 7 محقق جزئياً. المطلوب فقط التأكد من:
- الزر يستخدم `<a href="/">` وليس `window.location` مع تأخير
- `#end-countdown` لا يزال موجوداً (✅ موجود)
- الزر لا يظهر في حالات أخرى (✅ لأن `showEndGameScreen()` تُستدعى فقط عند `ended`)

لا تغيير جوهري مطلوب — يُضاف نص أوضح للزر وتحسين بصري:

```javascript
// In showEndGameScreen() — update button text and wrapper
`<div class="d-flex justify-content-center gap-2 mt-3 align-items-center flex-wrap">
  <a href="/" class="btn btn-primary btn-lg">
    <i class="fas fa-home me-2"></i> العودة للرئيسية
  </a>
  <span class="text-muted small" id="end-countdown">
    العودة للرئيسية خلال <strong>5</strong> ثوانٍ...
  </span>
</div>`
```

---

### Component 8: Leave Game Confirmation Dialog (Req 8)

**الملفات المتأثرة:** `gameController.js` (دالة `wireCommonButtons()`)

**الوضع الحالي:** `#btn-leave` يعرض `confirm('هل تريد مغادرة الغرفة؟')` دائماً — لا يفرّق بين الحالات.

**الحل:**

```javascript
// In wireCommonButtons() — replace existing leave handler
const leaveBtn = document.getElementById('btn-leave');
if (leaveBtn) {
  leaveBtn.addEventListener('click', async () => {
    const activeStatuses = ['playing', 'round_active', 'thinking', 'asking', 'buzzed', 'validating', 'scoring'];
    const currentStatus = window.__lastGameState?.status;
    
    const isActiveGame = activeStatuses.includes(currentStatus);
    
    if (isActiveGame) {
      const confirmed = confirm('أنت في منتصف لعبة! المغادرة الآن قد تؤثر على بقية اللاعبين. هل تريد المغادرة؟');
      if (!confirmed) return;
    }
    
    await convex.mutate(api.rooms.leaveRoom, {
      roomId: _roomId,
      playerName: _playerName,
    });
    window.location.href = '/';
  });
}
```

**`beforeunload` handler — إضافة في `wireCommonButtons()`:**

```javascript
// Add beforeunload warning during active game
window.addEventListener('beforeunload', (e) => {
  const activeStatuses = ['playing', 'round_active', 'thinking', 'asking', 'buzzed', 'validating', 'scoring'];
  const currentStatus = window.__lastGameState?.status;
  if (activeStatuses.includes(currentStatus)) {
    e.preventDefault();
    e.returnValue = 'أنت في منتصف لعبة! هل تريد المغادرة؟';
    return e.returnValue;
  }
});
```

---

### Component 9: Auto Scroll-to-Top on Mobile (Req 9)

**الملفات المتأثرة:** `gameController.js` (دالة `handleStateUpdate()`)

**دالة مساعدة جديدة:**

```javascript
/**
 * Scroll to top on mobile devices when game state transitions occur.
 * Respects prefers-reduced-motion.
 * @param {string} newStatus - The new game status.
 * @param {string} oldStatus - The previous game status.
 */
function scrollToTopOnMobile(newStatus, oldStatus) {
  const mobileStatuses = ['playing', 'round_active', 'ended'];
  if (!mobileStatuses.includes(newStatus)) return;
  if (newStatus === oldStatus) return;
  
  const isMobile = window.innerWidth <= 768;
  if (!isMobile) return;
  
  const prefersReducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  const behavior = prefersReducedMotion ? 'instant' : 'smooth';
  
  window.scrollTo({ top: 0, behavior });
}
```

**الاستدعاء في `handleStateUpdate()`:**

```javascript
// In handleStateUpdate(), after status comparison:
const prevStatus = _lastStatus;
_lastStatus = state.status;

scrollToTopOnMobile(state.status, prevStatus);
```

---

### Component 10: Simplified Validation Card State Management (Req 10)

**الملفات المتأثرة:** `busCompleteRenderer.js`

**المشكلة الحالية:** `renderValidation()` يبني HTML كاملاً من الصفر عند كل استدعاء (`area.innerHTML = html`). هذا يُعيد رسم البطاقات بالكامل عند كل تحديث Convex، مما يُسبب تذبذباً بصرياً.

**الحل: State Object + Optimistic Updates**

المبدأ: فصل منطق الحالة عن منطق الرسم:

```javascript
window.busCompleteRenderer = (() => {
  // Single source of truth for validation state
  const _validationState = {
    votes: {},          // { answerKey: { playerName: bool } }
    myVotes: {},        // { answerKey: bool } — optimistic local state
    playerCount: 0,
  };

  /**
   * Apply a local optimistic vote before server confirmation.
   * @param {string} key
   * @param {boolean} isValid
   */
  function applyOptimisticVote(key, isValid) {
    _validationState.myVotes[key] = isValid;
    // Update only the affected card's CSS class — no full re-render
    updateCardUI(key, isValid);
  }

  /**
   * Update a single card's visual state without re-rendering everything.
   * @param {string} key - Answer key (playerName|encodedCat)
   * @param {boolean} isValid
   */
  function updateCardUI(key, isValid) {
    const card = document.querySelector(`[data-answer-key="${key}"]`);
    if (!card) return;
    card.classList.remove('pending', 'valid', 'invalid');
    card.classList.add(isValid ? 'valid' : 'invalid');
    
    // Show vote indicator
    let indicator = card.querySelector('.user-vote-indicator');
    if (!indicator) {
      indicator = document.createElement('div');
      indicator.className = 'user-vote-indicator';
      card.prepend(indicator);
    }
    indicator.className = `user-vote-indicator ${isValid ? 'valid' : 'invalid'}`;
    indicator.textContent = isValid ? '✓' : '✗';
    
    // Disable vote buttons
    card.querySelectorAll('.vote-btn').forEach(btn => { btn.disabled = true; });
  }
  
  // ... rest of renderer
})();
```

**بنية بطاقة التحقق الجديدة (data-answer-key):**

```javascript
// In renderValidation() — add data-answer-key to each card wrapper
`<li class="list-group-item" data-answer-key="${voteKey}">
  ...
  ${canVote && !_validationState.myVotes[voteKey] ? `
  <div class="d-flex gap-2 mt-2">
    <button class="btn btn-sm btn-outline-success vote-btn" data-key="${voteKey}" data-valid="true">✓ صح</button>
    <button class="btn btn-sm btn-outline-danger vote-btn" data-key="${voteKey}" data-valid="false">✗ غلط</button>
  </div>` : ''}
</li>`
```

**Optimistic vote handler:**

```javascript
area.querySelectorAll('.vote-btn').forEach(btn => {
  btn.addEventListener('click', () => {
    const key = btn.dataset.key;
    const isValid = btn.dataset.valid === 'true';
    
    // 1. Apply optimistic update immediately (synchronous)
    applyOptimisticVote(key, isValid);
    
    // 2. Send to server (async — no await needed for UI update)
    convex.mutate(api.games.busComplete.submitValidationVote, {
      roomId, playerName: myName,
      answerKey: key,
      isValid,
    });
  });
});
```

---

## Data Models

لا تغييرات في Convex schema أو Flask models. جميع الإصلاحات تعمل على:

### Client-Side State

```javascript
// gameController.js — existing
window.__lastGameState = state;  // Full Convex game state snapshot

// busCompleteRenderer.js — new
const _validationState = {
  votes: {},     // Server-synced vote counts per answer key
  myVotes: {},   // Optimistic local votes (player's own votes)
  playerCount: 0,
};

// index.html — loading state per button (stored on element)
btn.dataset.originalHtml = '...';  // Saved before loading state
```

### CSS Classes State Machine

```
Validation Card States:
  .pending → .valid    (via optimistic vote OR server update)
  .pending → .invalid  (via optimistic vote OR server update)
  .valid   → .invalid  (server override only — myVotes prevents re-vote)

Button Loading States:
  [enabled, original text] → [disabled, spinner + loading text]
  [disabled, spinner]      → [enabled, original text]  (on complete/error)

Host Controls Visibility:
  display:none (always for non-host)
  display:none (host, playerCount < 2)  → display:block (host, playerCount ≥ 2)
```

---

## Interfaces

### `gameUI.js` — Public API Changes

```javascript
// Modified signature — no change to return type
function updateStatus(status, currentPlayer, myName) {
  const el = document.getElementById('status-text'); // Changed from 'game-status'
  // ...
}
```

### `gameController.js` — New Internal Functions

```javascript
// New helper (private)
function scrollToTopOnMobile(newStatus, oldStatus) { ... }

// Modified wireCommonButtons() — enhanced leave handler with status check
// Modified handleStateUpdate() — calls scrollToTopOnMobile
```

### `busCompleteRenderer.js` — Internal API

```javascript
// New private helpers (not exported)
function applyOptimisticVote(key, isValid) { ... }
function updateCardUI(key, isValid) { ... }

// _validationState reset on each new validation phase render
function resetValidationState(playerCount) {
  _validationState.votes = {};
  _validationState.myVotes = {};
  _validationState.playerCount = playerCount;
}
```

### CSS Class API

```css
/* New utility classes added to style.css */
.dark-mode-toggle { ... }    /* Req 1 */
.room-code-display { ... }   /* Req 5 */
.timer-progress { ... }      /* Req 5 */
```

---

## Error Handling

### Loading State Buttons (Req 4)

```javascript
// Pattern: always restore button in catch block
try {
  setButtonLoading(btn, true, 'جاري...');
  await someAsyncOperation();
  // On success: navigation occurs → button state irrelevant
} catch (e) {
  setButtonLoading(btn, false, '', savedOriginalHtml);
  showErrorMessage(e.message);
}
```

### Optimistic Vote Rollback (Req 10)

إذا فشلت mutation الـ vote على Convex، الـ Convex subscription ستُرجع الحالة الصحيحة في التحديث التالي — مما يُصحح أي optimistic state بشكل تلقائي دون الحاجة لـ rollback يدوي.

### `beforeunload` (Req 8)

```javascript
// Standard cross-browser beforeunload pattern
window.addEventListener('beforeunload', (e) => {
  if (isActiveGameStatus()) {
    e.preventDefault();
    e.returnValue = ''; // Required for Chrome
    return ''; // Required for other browsers
  }
});
```

### Scroll-to-Top Failure (Req 9)

`window.scrollTo` لا يُلقي استثناءات — تستهدف API مدعومة على جميع المتصفحات الحديثة.

---

## Correctness Properties

*A property is a characteristic or behavior that should hold true across all valid executions of a system — essentially, a formal statement about what the system should do. Properties serve as the bridge between human-readable specifications and machine-verifiable correctness guarantees.*

### Property 1: Host Controls Visibility Invariant

*For any* player count N and any `is_host` boolean, the visibility of `#host-controls` must equal (`is_host === true && N >= 2`). Specifically: for non-hosts, `#host-controls` is always hidden regardless of player count; for hosts with fewer than 2 players, it is hidden; for hosts with 2 or more players, it is visible.

**Validates: Requirements 3.3, 3.4, 3.5**

---

### Property 2: Start Button Enabled State Threshold

*For any* player count N and waiting-state game, `#btn-start-game.disabled` must equal `N < 2`. The button is enabled if and only if there are at least 2 players. This threshold invariant must hold for all N ∈ [0, ∞).

**Validates: Requirements 3.4**

---

### Property 3: Loading State Transformation

*For any* click on `#btn-create-room` or `#btn-join-confirm`, immediately after the click handler begins:
- `button.disabled === true`
- `button.innerHTML` contains a spinner element (`spinner-border`)
- No subsequent click on the disabled button triggers the async handler again

**Validates: Requirements 4.1, 4.2, 4.5**

---

### Property 4: Button State Restoration After Async Operation

*For any* async operation result (resolved or rejected) triggered by `#btn-create-room` or `#btn-join-confirm`, after the operation completes or fails:
- `button.disabled === false`
- `button.innerHTML` equals the original HTML saved before the loading state

**Validates: Requirements 4.3, 4.4**

---

### Property 5: No Inline Dimension/Font Styles on Targeted Elements

*For any* element in the set `{#room-code-display, .progress.timer-progress}` in the rendered `game.html`, the element must have no inline `style` attribute containing font-size, letter-spacing, width, or height properties.

**Validates: Requirements 5.1, 5.3, 5.5**

---

### Property 6: Home Button Visibility Scoped to Ended State

*For any* game status value in `{waiting, playing, round_active, thinking, asking, buzzed, validating, scoring}`, the game area must not contain a prominently rendered `<a href="/">` home button. For status `ended`, the game area rendered by `showEndGameScreen()` must contain exactly one `<a href="/">` element with home-navigation intent.

**Validates: Requirements 7.1, 7.2**

---

### Property 7: Leave Confirmation Required During Active Game

*For any* game status in `{playing, round_active, thinking, asking, buzzed, validating, scoring}`, clicking `#btn-leave` must invoke a confirmation dialog before any navigation or room-leave mutation occurs. The mutation and navigation must not execute if confirmation is denied.

**Validates: Requirements 8.1, 8.2, 8.3**

---

### Property 8: Direct Leave for Terminal States

*For any* game status in `{waiting, ended}`, clicking `#btn-leave` must trigger navigation to `/` directly without showing any confirmation dialog.

**Validates: Requirements 8.4**

---

### Property 9: Mobile Scroll-to-Top on Game State Transitions

*For any* viewport width ≤ 768px and any transition into status `{playing, round_active, ended}` from a different prior status, `window.scrollTo` must be called with `{top: 0}`. *For any* viewport width > 768px, `window.scrollTo` must NOT be called on any status transition.

**Validates: Requirements 9.1, 9.2, 9.4**

---

### Property 10: Scroll Animation Respects Reduced Motion

*For any* mobile scroll trigger where `window.matchMedia('(prefers-reduced-motion: reduce)').matches === true`, the `behavior` parameter passed to `window.scrollTo` must be `'instant'` (not `'smooth'`).

**Validates: Requirements 9.3**

---

### Property 11: Optimistic Vote Immediate CSS Update

*For any* vote action (valid or invalid) on any validation card, the card's CSS class must be updated synchronously within the same event-loop microtask as the click handler invocation — before the Convex mutation promise resolves.

**Validates: Requirements 10.2**

---

### Property 12: Voted Card Blocks Re-voting

*For any* player who has already cast a vote on a specific validation card (tracked in `_validationState.myVotes`), the vote buttons on that card must be disabled or absent, preventing any additional vote mutations for the same `answerKey`.

**Validates: Requirements 10.4**

---

### Property 13: Vote Count Display for Multi-Player Games

*For any* game state where player count > 2 and the game is in `validating` status, every rendered validation card must contain both a `.vote-valid` count element and a `.vote-invalid` count element showing the respective vote tallies.

**Validates: Requirements 10.5**

---

## Testing Strategy

### Unit Tests (Example-Based)

- **Req 1/5/6:** Parse `base.html`, `game.html`, `tokens.css` using a DOM/CSS parser — assert absence of targeted inline styles, presence of CSS classes with correct token references.
- **Req 2:** Parse `gameUI.js` — assert `updateStatus()` calls `getElementById('status-text')`; parse `game.html` — assert no `<span id="game-status">` in the status bar.
- **Req 3:** Render `game.html` with Flask test client for host=True and host=False — assert `data-is-host` attribute values.
- **Req 7:** Call `gameUI.showEndGameScreen([...players], 'me')` in a JSDOM environment — assert rendered HTML contains `<a href="/">` and `#end-countdown`.
- **Req 8 (cancel/confirm):** Mock `window.confirm` to return false, click `#btn-leave` — assert no navigation. Mock to return true — assert navigation to `/`.

### Property Tests (Universal Properties)

- **Properties 1–2:** Generate random arrays of player counts [0–10] and boolean is_host values; call `gameUI.updateWaitingMessage()` and `gameUI.updateStatus()`; assert visibility invariants hold for all combinations.
- **Properties 3–4:** Simulate click, await promise settle, assert button state before and after for 50+ random outcomes (resolve vs reject).
- **Property 5:** Parse game.html DOM; for each element in targeted set, assert no inline dimension/font styles.
- **Properties 7–8:** Generate all values from the active/terminal status sets; assert confirmation dialog behavior matches expected for each.
- **Properties 9–10:** Mock `window.innerWidth` across [0, 1600]; mock `matchMedia`; trigger status transitions; assert `scrollTo` call pattern.
- **Properties 11–12:** Simulate vote click on JSDOM; assert synchronous class update before promise resolution; assert re-click is blocked.
- **Property 13:** Generate random player counts > 2 with validation votes; call `renderValidation()`; assert both vote count elements present in all cards.

### Integration Tests

- Test the full game page flow in a headless browser: host creates room, second player joins, start button appears for host only.
- Validate that optimistic vote updates in `bus_complete` are stable across multiple Convex state updates.

---

## Implementation Notes

### الأولويات

1. **Req 2** (تعارض ID) — أعلى أولوية: يُسبب بُگ بصري واضح
2. **Req 3** (host controls) — ثاني أولوية: يمنع المضيف من بدء اللعبة
3. **Req 4** (loading states) — منع double-submit وتحسين UX
4. **Req 8** (leave confirmation) — حماية اللاعبين
5. **Req 1, 5, 6** (CSS cleanup) — code quality
6. **Req 7** (home button) — بسيط، موجود جزئياً
7. **Req 9** (scroll) — mobile UX
8. **Req 10** (bus_complete) — أعقد تقنياً

### قيود مهمة

- **لا تغييرات في Convex schema** — جميع الإصلاحات frontend فقط
- **RTL compatibility** — `left` في `.dark-mode-toggle` مناسب لموضع هذا الزر التزييني تحديداً (corner placement)
- **Bootstrap 5 classes** — استخدام `spinner-border`, `btn-lg`, `d-flex` من Bootstrap
- **`window.__lastGameState`** — المتغير الموجود في `gameController.js` هو مصدر الحالة لـ leave handler

### ملاحظة على tokens.css

الكتلة الأولى `:root` في `tokens.css` الحالي تبدو بدون فاصلة سطر بين `:root {` والتعليق الداخلي وبعض التعريفات مدمجة. هذا صحيح نحوياً (CSS لا يهتم بالمسافات البيضاء) لكنه يُسبب مشاكل في أدوات مثل VS Code CSS linter. الإصلاح هو إعادة تنسيق فقط دون تغيير القيم.
