# Implementation Plan: UI/UX Improvements

## Overview

خطة تنفيذ مجموعة إصلاحات الواجهة البصرية والسلوكية لتطبيق ألعاب العيلة. الإصلاحات العشرة مقتصرة على الـ Frontend (Flask templates + Vanilla JS + CSS) دون أي تغييرات في Convex schema أو Flask routes. ترتيب التنفيذ يعكس الأولوية: الأخطاء التشغيلية أولاً، ثم تحسينات الـ UX، ثم إصلاحات الـ code quality.

---

## Tasks

- [x] 1. إصلاح `tokens.css` وإضافة متغيّر `--opacity-subtle`
  - [x] 1.1 مراجعة `tokens.css` والتأكد من إغلاق كل كتلة `:root { }` بقوس مستقل في سطر منفصل
    - فحص الملف وإعادة تنسيقه: كل قسم ينتهي بـ `}` في سطر خاص
    - إضافة `--opacity-subtle: 0.7;` إلى كتلة `:root` الأساسية
    - لا تغيير في قيم المتغيّرات الحالية — تنسيق فقط
    - _Requirements: 6.1, 6.2, 6.3, 1.4_

  - [x] 1.2 كتابة اختبار وحدة لصحة `tokens.css`
    - تحليل الملف نصياً للتحقق من عدم وجود `--` خارج نطاق `:root` أو `[data-theme]`
    - التأكد من وجود `--opacity-subtle` في `:root`
    - _Requirements: 6.2, 6.3_

- [x] 2. إصلاح تعارض معرّف `#game-status` (أعلى أولوية)
  - [x] 2.1 تغيير `<span id="game-status">` في `game.html` إلى `<span id="status-text">`
    - تحديد العنصر في شريط الحالة داخل `game.html` وتغيير المعرّف
    - العنصر العائم `#game-status` في CSS يبقى كما هو
    - _Requirements: 2.1_

  - [x] 2.2 تحديث `gameUI.js` — تغيير `getElementById('game-status')` إلى `getElementById('status-text')` في دالة `updateStatus()`
    - البحث عن كل إشارات `game-status` في `gameUI.js` وتحديث المستهدف
    - مراجعة باقي ملفات JS (`gameController.js`, `enhancements.js`, `busCompleteRenderer.js`) للتأكد من عدم وجود إشارات مكسورة
    - _Requirements: 2.2, 2.4_

  - [x] 2.3 كتابة اختبار وحدة للتحقق من التعارض
    - تحليل `game.html` بـ DOM parser والتأكد من عدم وجود `<span id="game-status">` في شريط الحالة
    - تحليل `gameUI.js` والتأكد من استهداف `getElementById('status-text')`
    - _Requirements: 2.1, 2.2_

- [x] 3. إصلاح ظهور عناصر تحكّم المضيف
  - [x] 3.1 حقن `data-is-host` من Jinja2 في `game.html`
    - إضافة `data-is-host="{{ 'true' if is_host else 'false' }}"` على عنصر `#btn-start-game`
    - التأكد من تمرير متغيّر `is_host` من `app.py` إلى template
    - _Requirements: 3.1, 3.2_

  - [x] 3.2 كتابة اختبار property لثبات ظهور `#host-controls`
    - **Property 1: Host Controls Visibility Invariant**
    - **Validates: Requirements 3.3, 3.4, 3.5**
    - توليد قيم عشوائية لـ `playerCount` [0–10] و`isHost` [true/false]
    - استدعاء `gameUI.updateWaitingMessage()` والتحقق من أن ظهور `#host-controls` يساوي (`isHost === true && playerCount >= 2`) لكل حالة

  - [x] 3.3 كتابة اختبار property لحالة تعطيل زر البدء
    - **Property 2: Start Button Enabled State Threshold**
    - **Validates: Requirements 3.4**
    - توليد قيم عشوائية لـ `playerCount` [0–15]
    - التحقق من أن `#btn-start-game.disabled === (playerCount < 2)` لكل قيمة

- [x] 4. إضافة حالة التحميل على أزرار "أنشئ الغرفة" و"انضم الآن"
  - [x] 4.1 تعريف دالة `setButtonLoading(btn, loading, loadingText, originalHTML)` في `index.html` (JavaScript section)
    - الدالة تُعطّل الزر وتعرض spinner عند `loading=true`
    - تُعيد الزر لحالته الأصلية عند `loading=false` باستخدام `btn.dataset.originalHtml`
    - استخدام `<span class="spinner-border spinner-border-sm me-2">` من Bootstrap 5
    - _Requirements: 4.1, 4.2, 4.5_

  - [x] 4.2 ربط `setButtonLoading` بـ `#btn-create-room` و`#btn-join-confirm`
    - تغليف منطق الإنشاء والانضمام الحالي بـ try/catch
    - استدعاء `setButtonLoading(btn, true, ...)` قبل العملية async
    - استدعاء `setButtonLoading(btn, false, ...)` في كتلة `catch`
    - _Requirements: 4.1, 4.2, 4.3, 4.4_

  - [x] 4.3 كتابة اختبار property لحالة التحميل
    - **Property 3: Loading State Transformation**
    - **Validates: Requirements 4.1, 4.2, 4.5**
    - محاكاة click على `#btn-create-room` في JSDOM والتحقق فوراً من `disabled=true` ووجود `.spinner-border`
    - التحقق من منع ضغطات إضافية أثناء التحميل

  - [x] 4.4 كتابة اختبار property لاستعادة الزر
    - **Property 4: Button State Restoration After Async Operation**
    - **Validates: Requirements 4.3, 4.4**
    - محاكاة 50+ نتيجة async (resolved/rejected) عشوائياً
    - التحقق من أن `button.disabled === false` و`button.innerHTML` يساوي النص الأصلي بعد كل نتيجة

- [x] 5. إزالة الأنماط المضمّنة من `game.html`
  - [x] 5.1 إضافة فئتَي `.room-code-display` و`.timer-progress` إلى `style.css`
    - `.room-code-display`: `font-size: clamp(1.5rem, 5vw, 2rem); letter-spacing: 6px; cursor: pointer;`
    - `.timer-progress`: `width: clamp(80px, 15vw, 120px); height: 8px;`
    - _Requirements: 5.2, 5.4_

  - [x] 5.2 استبدال inline styles في `game.html` بالفئات الجديدة
    - إضافة `class="... room-code-display"` وحذف خاصية `style` من `#room-code-display`
    - إضافة `class="progress timer-progress"` وحذف خاصية `style` من عنصر `.progress` الخاص بشريط التوقيت
    - _Requirements: 5.1, 5.3, 5.5_

  - [x] 5.3 كتابة اختبار property لغياب inline styles
    - **Property 5: No Inline Dimension/Font Styles on Targeted Elements**
    - **Validates: Requirements 5.1, 5.3, 5.5**
    - تحليل `game.html` DOM والتحقق من غياب `font-size`, `letter-spacing`, `width`, `height` من خاصية `style` على العناصر المستهدفة

- [x] 6. إضافة فئة `.dark-mode-toggle` وتحديث `base.html`
  - [x] 6.1 تعريف `.dark-mode-toggle` في `style.css` باستخدام CSS tokens
    - استخدام `var(--space-2)` لـ `top` و`left`
    - استخدام `var(--z-fixed)` لـ `z-index`
    - استخدام `var(--opacity-subtle)` لـ `opacity`
    - _Requirements: 1.2, 1.4_

  - [x] 6.2 تحديث `base.html` — إزالة `style="..."` وإضافة `.dark-mode-toggle` على `#dark-mode-toggle`
    - حذف خاصية `style="top: 10px; left: 10px; z-index: 1050; opacity: 0.7;"`
    - إضافة `class="... dark-mode-toggle"` على الزر
    - _Requirements: 1.1, 1.3_

- [x] 7. Checkpoint — التحقق من صحة CSS والـ DOM
  - Ensure all CSS classes are defined and referenced correctly.
  - Verify no duplicate IDs exist in `game.html` and `base.html`.
  - اسأل المستخدم إن كانت هناك أي تساؤلات.

- [x] 8. زر "العودة للرئيسية" في شاشة نهاية اللعبة
  - [x] 8.1 تحديث `gameUI.showEndGameScreen()` في `gameUI.js` لإضافة زر بارز وعدّاد متكامل
    - استبدال markup الزر الحالي بـ `<a href="/" class="btn btn-primary btn-lg">` مع نص "العودة للرئيسية"
    - تغليف الزر و`#end-countdown` داخل `<div class="d-flex justify-content-center gap-2 mt-3 align-items-center flex-wrap">`
    - الزر يُصيَّر حصراً داخل `showEndGameScreen()` — لا يظهر في حالات أخرى
    - _Requirements: 7.1, 7.2, 7.3, 7.4, 7.5_

  - [x] 8.2 كتابة اختبار property لنطاق ظهور زر الرئيسية
    - **Property 6: Home Button Visibility Scoped to Ended State**
    - **Validates: Requirements 7.1, 7.2**
    - اختبار كل قيم status الممكنة في JSDOM
    - التحقق من أن `<a href="/">` موجود فقط عند `ended` وغائب في بقية الحالات

- [x] 9. نافذة تأكيد مغادرة اللعبة النشطة
  - [x] 9.1 تحديث handler زر `#btn-leave` في `gameController.js`
    - قراءة `window.__lastGameState?.status` لتحديد الحالة النشطة
    - قائمة الحالات النشطة: `['playing', 'round_active', 'thinking', 'asking', 'buzzed', 'validating', 'scoring']`
    - عرض `confirm()` بنص عربي واضح عند الحالات النشطة فقط
    - تنفيذ mutation وانتقال مباشر عند `waiting/ended`
    - _Requirements: 8.1, 8.2, 8.3, 8.4_

  - [x] 9.2 إضافة `beforeunload` handler في `wireCommonButtons()` بـ `gameController.js`
    - الحماية فقط عند حالات `playing` و`round_active`
    - استخدام `e.preventDefault(); e.returnValue = '';` للتوافق مع المتصفحات
    - _Requirements: 8.5_

  - [x] 9.3 كتابة اختبار property لتأكيد المغادرة
    - **Property 7: Leave Confirmation Required During Active Game**
    - **Validates: Requirements 8.1, 8.2, 8.3**
    - محاكاة كل قيم `activeStatuses` مع mock لـ `window.confirm` يُعيد `false`
    - التحقق من عدم تنفيذ mutation أو navigation

  - [x] 9.4 كتابة اختبار property للمغادرة المباشرة
    - **Property 8: Direct Leave for Terminal States**
    - **Validates: Requirements 8.4**
    - اختبار قيم `waiting` و`ended`
    - التحقق من عدم استدعاء `window.confirm` وتنفيذ navigation مباشرة

- [x] 10. التمرير لأعلى تلقائياً على الهاتف
  - [x] 10.1 إضافة دالة `scrollToTopOnMobile(newStatus, oldStatus)` في `gameController.js`
    - الحالات المُشغِّلة: `['playing', 'round_active', 'ended']`
    - الشرط: `window.innerWidth <= 768` وتغيير الحالة (newStatus !== oldStatus)
    - الاحترام: `prefers-reduced-motion` → `behavior: 'instant'` وإلا `behavior: 'smooth'`
    - _Requirements: 9.1, 9.2, 9.3, 9.4_

  - [x] 10.2 استدعاء `scrollToTopOnMobile()` من `handleStateUpdate()` بعد تحديث `_lastStatus`
    - حفظ `prevStatus` قبل التحديث واستدعاء الدالة بعده
    - _Requirements: 9.1, 9.2_

  - [x] 10.3 كتابة اختبار property للتمرير المشروط
    - **Property 9: Mobile Scroll-to-Top on Game State Transitions**
    - **Validates: Requirements 9.1, 9.2, 9.4**
    - mock لـ `window.innerWidth` بقيم [0, 300, 768, 769, 1200]
    - mock لـ `window.scrollTo` وتتبع الاستدعاءات
    - اختبار كل انتقالات الحالة المشغِّلة وغير المشغِّلة

  - [x] 10.4 كتابة اختبار property للتمرير الفوري مع Reduced Motion
    - **Property 10: Scroll Animation Respects Reduced Motion**
    - **Validates: Requirements 9.3**
    - mock لـ `window.matchMedia` بقيم `true/false`
    - التحقق من أن `behavior` يساوي `'instant'` عند `prefers-reduced-motion: reduce`

- [x] 11. Checkpoint — التحقق من عمل زر المغادرة والتمرير
  - Run all unit tests for Req 8 and Req 9.
  - Ensure `window.__lastGameState` is accessible in `gameController.js`.
  - اسأل المستخدم إن كانت هناك أي تساؤلات.

- [x] 12. تبسيط إدارة حالة بطاقة التحقق في `bus_complete`
  - [x] 12.1 إضافة `_validationState` كـ single source of truth في `busCompleteRenderer.js`
    - تعريف كائن `_validationState = { votes: {}, myVotes: {}, playerCount: 0 }` داخل IIFE
    - إضافة دالة `resetValidationState(playerCount)` لإعادة التهيئة عند كل مرحلة تحقق جديدة
    - _Requirements: 10.1_

  - [x] 12.2 إضافة دالتَي `applyOptimisticVote(key, isValid)` و`updateCardUI(key, isValid)`
    - `updateCardUI`: تُحدِّث فئات CSS لبطاقة واحدة بالـ `data-answer-key` المقابل دون إعادة رسم كاملة
    - `applyOptimisticVote`: تُحدِّث `_validationState.myVotes` ثم تستدعي `updateCardUI` مباشرةً (synchronous)
    - إضافة `.user-vote-indicator` مع رمز ✓/✗ على البطاقة
    - تعطيل أزرار التصويت بعد الاختيار
    - _Requirements: 10.2, 10.4_

  - [x] 12.3 تحديث `renderValidation()` لإضافة `data-answer-key` وعرض عدد الأصوات
    - إضافة `data-answer-key="${voteKey}"` على كل `<li>` في قائمة بطاقات التحقق
    - إخفاء أزرار التصويت إذا كان `_validationState.myVotes[voteKey]` موجوداً
    - عرض عدادات أصوات `✓` و`✗` عند `playerCount > 2`
    - _Requirements: 10.1, 10.3, 10.4, 10.5_

  - [x] 12.4 استبدال click handlers القديمة بـ optimistic vote handler
    - تغيير `area.querySelectorAll('.vote-btn')` لاستخدام `applyOptimisticVote` أولاً ثم `convex.mutate` بدون await
    - _Requirements: 10.2_

  - [x] 12.5 كتابة اختبار property للتحديث الفوري للبطاقة
    - **Property 11: Optimistic Vote Immediate CSS Update**
    - **Validates: Requirements 10.2**
    - محاكاة click على زر التصويت في JSDOM
    - التحقق من تحديث فئة CSS للبطاقة قبل resolve وعد الـ convex.mutate promise

  - [x] 12.6 كتابة اختبار property لمنع التصويت المكرر
    - **Property 12: Voted Card Blocks Re-voting**
    - **Validates: Requirements 10.4**
    - تصويت على بطاقة مرة واحدة في JSDOM
    - التحقق من تعطيل أزرار التصويت ومنع استدعاء convex.mutate مرة ثانية

  - [x] 12.7 كتابة اختبار property لعرض عدادات الأصوات
    - **Property 13: Vote Count Display for Multi-Player Games**
    - **Validates: Requirements 10.5**
    - توليد بيانات تصويت عشوائية مع `playerCount > 2`
    - التحقق من وجود `.vote-valid` و`.vote-invalid` في كل بطاقة

- [x] 13. Final Checkpoint — التحقق النهائي
  - Ensure all tests pass, ask the user if questions arise.
  - مراجعة أن كل inline styles المستهدفة محذوفة من `game.html` و`base.html`.
  - التأكد من عدم تعارض معرّفات DOM في أي template.

---

## Notes

- المهام المحددة بـ `*` اختيارية ويمكن تخطيها للوصول لـ MVP أسرع
- كل مهمة تُشير إلى المتطلبات المقابلة لضمان التتبع
- جميع الإصلاحات Frontend فقط — لا تغييرات في Convex schema أو Flask routes
- `window.__lastGameState` موجود في `gameController.js` وهو مصدر الحالة لـ leave handler
- Optimistic vote rollback يتم تلقائياً عند وصول تحديث Convex التالي

## Task Dependency Graph

```json
{
  "waves": [
    { "id": 0, "tasks": ["1.1", "2.1"] },
    { "id": 1, "tasks": ["1.2", "2.2", "3.1", "5.1", "6.1"] },
    { "id": 2, "tasks": ["2.3", "3.2", "3.3", "5.2", "6.2", "4.1"] },
    { "id": 3, "tasks": ["4.2", "5.3", "8.1", "9.1", "9.2", "10.1", "12.1"] },
    { "id": 4, "tasks": ["4.3", "4.4", "8.2", "9.3", "9.4", "10.2", "12.2"] },
    { "id": 5, "tasks": ["10.3", "10.4", "12.3"] },
    { "id": 6, "tasks": ["12.4"] },
    { "id": 7, "tasks": ["12.5", "12.6", "12.7"] }
  ]
}
```
