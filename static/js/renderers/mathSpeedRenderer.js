/**
 * Math Speed Renderer — one multi-step problem per round, everyone races to
 * answer. Every correct answer scores; the three fastest correct answers score
 * more, in order.
 *
 * The problem arrives as text without its answer (the backend strips it), and
 * the answer is graded server-side, so the client only ever sends a number.
 * The host picks the level, the number of problems and the seconds per problem
 * when the room is created; they are shown here so everyone knows the setup.
 */

/* global convex, api, timer, sound, gameUI */

window.mathSpeedRenderer = (() => {
  // Problem index currently drawn, and the one the countdown is running for.
  let _drawnIndex = -1;
  let _timerIndex = -1;

  const LEVEL_NAMES = { medium: 'متوسط', hard: 'صعب', expert: 'خبير' };

  function setupLine(gs) {
    const level = LEVEL_NAMES[gs.level] || 'صعب';
    return `المستوى: ${level} • ${gs.maxProblems || 10} سؤال • ${gs.timeLimit || 15} ثانية للسؤال`;
  }

  function render(state, myName, roomId) {
    const gs = state.state;
    if (!gs) return;
    const area = document.getElementById('game-area');
    if (!area) return;

    if (gs.lastResult) {
      renderResult(area, gs.lastResult);
      return;
    }

    if (!gs.roundActive || !gs.currentProblem) {
      renderIdle(area, state, gs, myName, roomId);
      return;
    }

    renderProblem(area, state, gs, myName, roomId);
  }

  /** Between rounds: the answer, and everyone who scored, fastest first. */
  function renderResult(area, lr) {
    _drawnIndex = -1;
    const scorers = lr.scorers || [];
    const title = lr.timeout
      ? 'انتهى الوقت! ⏰'
      : scorers.length === 0
        ? 'محدش جاوب صح 😅'
        : `${scorers[0].player} كان الأسرع! 🎉`;
    const rows = scorers
      .map((s) => `
          <li class="list-group-item d-flex justify-content-between align-items-center">
            <span>${s.player}</span>
            <span>
              <span class="badge bg-success">+${s.points}</span>
              <span class="text-muted small ms-2">${(s.elapsedMs / 1000).toFixed(1)} ث</span>
            </span>
          </li>`)
      .join('');
    const list = rows
      ? `<ul class="list-group list-group-flush mt-3 mx-auto" style="max-width: 420px;">${rows}</ul>`
      : '';
    area.innerHTML = `
      <div class="text-center py-4 animate__animated animate__fadeIn">
        <h4 class="mb-3">${title}</h4>
        <p class="fs-5 mb-2" dir="ltr">${lr.problem || ''} = <strong>${lr.correctAnswer}</strong></p>
        ${list}
      </div>`;
  }

  /** No live problem: host starts the round, everyone else waits. */
  function renderIdle(area, state, gs, myName, roomId) {
    const isHost = state.host === myName;
    const index = gs.problemIndex || 0;
    const max = gs.maxProblems || 10;

    if (!isHost) {
      if (_drawnIndex !== -2) {
        _drawnIndex = -2;
        area.innerHTML = `
          <div class="text-center py-4">
            <h5 class="mb-3">السؤال ${index + 1} / ${max}</h5>
            <p class="text-muted">في انتظار المضيف يبدأ السؤال...</p>
            <p class="text-muted small mb-0">${setupLine(gs)}</p>
          </div>`;
      }
      return;
    }

    if (_drawnIndex === -3) return;
    _drawnIndex = -3;
    area.innerHTML = `
      <div class="text-center py-4">
        <h5 class="mb-3">السؤال ${index + 1} / ${max}</h5>
        <button id="btn-start-math-round" class="btn btn-primary btn-lg mt-2">
          <i class="fas fa-calculator me-2"></i> ابدأ السؤال
        </button>
        <p class="text-muted small mt-3 mb-1">${setupLine(gs)}</p>
        <p class="text-muted small">كل إجابة صح بتاخد نقاط — والأسرع ٣ بياخدوا أكتر</p>
      </div>`;

    document.getElementById('btn-start-math-round')?.addEventListener('click', async (e) => {
      const btn = e.currentTarget;
      btn.disabled = true;
      await convex.mutate(api.games.mathSpeed.startProblem, { roomId, playerName: myName });
    });
  }

  /** The live problem: countdown, input, submit. */
  function renderProblem(area, state, gs, myName, roomId) {
    const p = gs.currentProblem;
    const index = gs.problemIndex || 0;
    const max = gs.maxProblems || 10;
    const answered = (gs.answeredPlayers || []).includes(myName);
    const total = state.players.length;
    const answeredCount = (gs.answeredPlayers || []).length;

    // Countdown once per problem.
    if (index !== _timerIndex) {
      _timerIndex = index;
      timer.start(gs.timeLimit || 15, { onComplete: () => sound.play('timeout') });
    }

    // Build the round UI once; later updates only touch the status line, so
    // the input keeps whatever the player has typed.
    if (index !== _drawnIndex) {
      _drawnIndex = index;
      area.innerHTML = `
        <div class="text-center py-3">
          <h5 class="mb-3">السؤال ${index + 1} / ${max}</h5>
          <div class="card mx-auto" style="max-width: 520px;">
            <div class="card-body">
              <div class="display-4 fw-bold mb-4" dir="ltr">${p.text} = ?</div>
              <div class="input-group input-group-lg mx-auto" style="max-width: 320px;">
                <input id="math-answer" type="text" inputmode="numeric" autocomplete="off"
                       class="form-control text-center" placeholder="؟" aria-label="الإجابة">
                <button id="math-submit" class="btn btn-primary">
                  <i class="fas fa-paper-plane"></i> إرسال
                </button>
              </div>
              <p id="math-status" class="text-muted small mt-3 mb-0"></p>
            </div>
          </div>
        </div>`;

      const input = document.getElementById('math-answer');
      const btn = document.getElementById('math-submit');
      const send = () => submitAnswer(roomId, myName, input, btn);
      btn?.addEventListener('click', send);
      input?.addEventListener('keydown', (ev) => {
        if (ev.key === 'Enter') { ev.preventDefault(); send(); }
      });
      input?.focus();
    }

    const input = document.getElementById('math-answer');
    const btn = document.getElementById('math-submit');
    const status = document.getElementById('math-status');

    if (answered && input && btn) {
      input.disabled = true;
      btn.disabled = true;
    }
    if (status) {
      status.textContent = answered
        ? `تم إرسال إجابتك — ${answeredCount} من ${total} جاوبوا. استنى باقي اللاعبين...`
        : `${answeredCount} من ${total} جاوبوا. كل إجابة صح بتاخد نقاط — والأسرع ٣ بياخدوا أكتر.`;
    }
  }

  async function submitAnswer(roomId, myName, input, btn) {
    if (!input || !btn) return;
    const raw = (input.value || '').trim();
    if (raw === '') { input.focus(); return; }
    const value = Number(raw);
    if (!Number.isFinite(value)) { input.focus(); return; }

    input.disabled = true;
    btn.disabled = true;
    try {
      const res = await convex.mutate(api.games.mathSpeed.submitAnswer, {
        roomId,
        playerName: myName,
        answer: value,
      });
      if (res && res.accepted && res.correct) sound.play('correct');
      if (res && !res.accepted) {
        // Round already closed (someone was faster, or time ran out).
        input.disabled = true;
        btn.disabled = true;
      }
    } catch (err) {
      input.disabled = false;
      btn.disabled = false;
      if (typeof gameUI !== 'undefined') {
        gameUI.showToast('مش عارفين نسجل الإجابة، جرّب تاني', 'error');
      }
    }
  }

  return { render };
})();
