/**
 * Game UI Module — shared DOM rendering helpers used by all game types.
 */

const gameUI = (() => {
  // Track previous player count for join detection
  let prevPlayerCount = 0;
  
  // Encouraging waiting messages
  const waitingMessages = [
    { text: 'في انتظار اللاعبين...', sub: 'شارك رقم الغرفة مع أصدقائك' },
    { text: 'جاري تجميع الفريق...', sub: 'الصبر من الملل!' },
    { text: 'اللعبة على وشك البدء!', sub: 'استعد للمرح' },
    { text: 'بانتظار انضمام المزيد...', sub: 'كلما زاد число، زاد المرح!' },
    { text: 'لم تأتوا جميعاً بعد!', sub: 'أرسل دعوة لصديق' },
  ];
  let waitingMessageIndex = 0;

  /**
   * Update the player list sidebar.
   * @param {Array} players - Player objects from Convex.
   * @param {string} currentPlayerName - This client's player name.
   */
  function updatePlayerList(players, currentPlayerName) {
    const el = document.getElementById('player-list');
    if (!el) return;

    // Detect player join for celebration
    if (players.length > prevPlayerCount && prevPlayerCount > 0) {
      const newPlayer = players[players.length - 1];
      if (newPlayer && newPlayer.name !== currentPlayerName) {
        announcePlayerJoin(newPlayer.name, newPlayer.avatar);
      }
    }
    prevPlayerCount = players.length;

    el.innerHTML = players
      .map((p) => {
        const isMe = p.name === currentPlayerName;
        const hostBadge = p.isHost ? ' <span class="badge bg-warning text-dark">مضيف</span>' : '';
        const avatar = p.avatar ? `<span class="player-avatar">${p.avatar}</span>` : '';
        const disconnected = p.connected === false ? ' <span class="text-muted">(غير متصل)</span>' : '';
        return `<li class="list-group-item d-flex justify-content-between align-items-center ${isMe ? 'list-group-item-primary' : ''}">
          <span>${avatar} ${p.name}${hostBadge}${disconnected}</span>
          <span class="badge bg-primary rounded-pill">${p.score}</span>
        </li>`;
      })
      .join('');
    
    // Update player dots indicator
    updatePlayerDots(players.length);
    
    // Update waiting message
    updateWaitingMessage(players.length);
  }

  /**
   * Update waiting state message based on player count.
   * @param {number} playerCount - Current player count.
   */
  function updateWaitingMessage(playerCount) {
    const titleEl = document.getElementById('waiting-title');
    const subtitleEl = document.getElementById('waiting-subtitle');
    const hostControls = document.getElementById('host-controls');
    const startBtn = document.getElementById('btn-start-game');
    
    if (titleEl) {
      // Rotate through encouraging messages
      const minPlayers = 2;
      if (playerCount < minPlayers) {
        const needed = minPlayers - playerCount;
        titleEl.textContent = needed === 1 ? 'بانتظار لاعب واحد...' : `بانتظار ${needed} لاعبين...`;
        if (subtitleEl) {
          subtitleEl.textContent = 'شارك رقم الغرفة مع أصدقائك';
        }
      } else {
        // Game is ready to start
        titleEl.textContent = 'اللعبة جاهزة!';
        if (subtitleEl) {
          subtitleEl.textContent = 'بانتظار بدء المضيف...';
        }
      }
    }
    
    // Show/hide host controls
    if (hostControls && startBtn) {
      const isHost = startBtn.dataset.isHost === 'true';
      if (isHost && playerCount >= 2) {
        hostControls.style.display = 'block';
      } else {
        hostControls.style.display = 'none';
      }
    }
  }

  /**
   * Update player count dots indicator.
   * @param {number} count - Current player count.
   */
  function updatePlayerDots(count) {
    const dotsContainer = document.getElementById('player-dots');
    const countText = document.getElementById('player-count-text');
    if (!dotsContainer) return;
    
    const maxDots = 8;
    const displayCount = Math.min(count, maxDots);
    
    dotsContainer.innerHTML = '';
    for (let i = 0; i < maxDots; i++) {
      const dot = document.createElement('div');
      dot.className = `player-dot ${i < displayCount ? 'filled' : 'waiting'}`;
      dot.innerHTML = i < displayCount ? '✓' : '';
      dotsContainer.appendChild(dot);
    }
    
    if (countText) {
      countText.textContent = `${count} ${count === 1 ? 'لاعب' : 'لاعبين'}`;
    }
  }

  /**
   * Announce player join with celebration.
   * @param {string} name - Player name.
   * @param {string} [avatar] - Player avatar emoji.
   */
  function announcePlayerJoin(name, avatar) {
    // Show toast
    const toast = document.createElement('div');
    toast.className = 'player-joined-toast';
    toast.innerHTML = `<span style="font-size: 1.5rem; margin-right: 0.5rem;">${avatar || '👋'}</span> ${name} انضم للعبة!`;
    document.body.appendChild(toast);
    
    // Play confetti
    enhancements?.confettiBurst?.();
    
    // Remove toast after animation
    setTimeout(() => toast.remove(), 2000);
  }

  /**
   * Update the scoreboard (sorted by score desc).
   * @param {Array} players - Player objects.
   */
  function updateScoreboard(players) {
    const el = document.getElementById('scoreboard');
    if (!el) return;

    const sorted = [...players].sort((a, b) => b.score - a.score);
    el.innerHTML = sorted
      .map((p, i) => {
        const medal = i === 0 ? '🥇' : i === 1 ? '🥈' : i === 2 ? '🥉' : '';
        return `<tr>
          <td>${medal} ${p.name}</td>
          <td class="text-center fw-bold">${p.score}</td>
        </tr>`;
      })
      .join('');
  }

  /**
   * Update the game status display.
   * @param {string} status - Room status.
   * @param {string|null} currentPlayer - Active player name.
   * @param {string} myName - This client's name.
   */
  function updateStatus(status, currentPlayer, myName) {
    const el = document.getElementById('status-text');
    if (!el) return;

    const statusMap = {
      waiting: 'في انتظار اللاعبين...',
      playing: currentPlayer === myName ? 'دورك!' : `دور ${currentPlayer}`,
      round_active: currentPlayer === myName ? 'دورك! الوقت يمشي...' : `دور ${currentPlayer}`,
      thinking: 'اللاعب يفكر في كلمة...',
      asking: 'مرحلة الأسئلة',
      buzzed: 'لاعب ضغط الجرس!',
      validating: 'مرحلة التحقق من الإجابات',
      scoring: 'حساب النقاط',
      ended: 'انتهت اللعبة!',
    };

    el.textContent = statusMap[status] || status;

    // Show/hide start button (only for host during waiting phase, with 2+ players)
    const startBtn = document.getElementById('btn-start-game');
    if (startBtn) {
      const isHost = startBtn.dataset.isHost === 'true';
      const playerCount = parseInt(startBtn.dataset.playerCount || '0', 10);
      const canStart = status === 'waiting' && isHost && playerCount >= 2;
      startBtn.style.display = (status === 'waiting' && isHost) ? '' : 'none';
      startBtn.disabled = !canStart;
      if (status === 'waiting' && isHost && playerCount < 2) {
        startBtn.title = 'يجب أن يكون هناك لاعبان على الأقل';
      } else {
        startBtn.title = '';
      }
    }

    // Show/hide close room button (only for host)
    const closeBtn = document.getElementById('btn-close-room');
    if (closeBtn) {
      const isHost = closeBtn.dataset.isHost === 'true';
      closeBtn.style.display = isHost ? '' : 'none';
    }
  }

  /**
   * Update round info display.
   * @param {number} currentRound - Current round number.
   * @param {object} settings - Game settings.
   */
  function updateRoundInfo(currentRound, settings, gameState) {
    const el = document.getElementById('round-info');
    if (!el) return;
    const maxRounds = gameState?.maxRounds || gameState?.maxQuestions || gameState?.maxProblems || settings?.rounds || 10;
    el.textContent = `الجولة ${currentRound || 0} / ${maxRounds}`;
  }

  /**
   * Show/hide the mouth-based game notification banner.
   * @param {boolean} show - Whether to show.
   */
  function showMouthBasedBanner(show) {
    let banner = document.getElementById('mouth-based-banner');
    if (show && !banner) {
      banner = document.createElement('div');
      banner.id = 'mouth-based-banner';
      banner.className = 'alert alert-info text-center mb-3';
      banner.innerHTML = '<i class="fas fa-users"></i> هذه اللعبة تُلعب وجهاً لوجه — اسألوا بعض شفهياً!';
      const container = document.getElementById('game-area') || document.querySelector('.container');
      if (container) container.prepend(banner);
    } else if (!show && banner) {
      banner.remove();
    }
  }

  /**
   * Show the end-game summary screen.
   * @param {Array} players - Final player list with scores.
   * @param {string} myName - This client's name.
   */
  function showEndGameScreen(players, myName) {
    const gameArea = document.getElementById('game-area');
    if (!gameArea) return;

    const sorted = [...players].sort((a, b) => b.score - a.score);
    const winner = sorted[0];
    const isWinner = winner?.name === myName;
    const totalPoints = sorted.reduce((s, p) => s + p.score, 0);

    // Player highlights
    const highlights = [];
    if (winner) highlights.push({ emoji: '🏆', label: 'البطل', name: winner.name });
    if (sorted.length >= 2) highlights.push({ emoji: '🥈', label: 'الوصيف', name: sorted[1].name });
    const mvp = sorted.find(p => p.score > 0 && p.name !== winner?.name);
    if (mvp) highlights.push({ emoji: '⭐', label: 'نجم اللعبة', name: mvp.name });

    gameArea.innerHTML = `
      <div class="text-center py-4 animate__animated animate__fadeIn">
        <h2 class="mb-3">🎉 انتهت اللعبة!</h2>

        <!-- Winner spotlight -->
        <div class="card mx-auto mb-3 border-warning" style="max-width: 420px;">
          <div class="card-body">
            <div class="display-1 mb-2">${winner?.avatar || '🏆'}</div>
            <h4 class="card-title">${isWinner ? 'مبروك! أنت الفائز!' : `الفائز: ${winner?.name}`}</h4>
            <p class="display-4 fw-bold text-primary mb-0">${winner?.score || 0}</p>
            <small class="text-muted">نقطة</small>
          </div>
        </div>

        <!-- Highlights -->
        ${highlights.length > 0 ? `
        <div class="d-flex justify-content-center gap-3 mb-3 flex-wrap">
          ${highlights.map(h => `
            <div class="text-center px-3">
              <div class="fs-3">${h.emoji}</div>
              <div class="fw-bold small">${h.label}</div>
              <div class="text-muted small">${h.name}</div>
            </div>
          `).join('')}
        </div>` : ''}

        <!-- Stats -->
        <div class="d-flex justify-content-center gap-4 mb-3 text-muted small">
          <span><i class="fas fa-users"></i> ${sorted.length} لاعبين</span>
          <span><i class="fas fa-star"></i> ${totalPoints} نقطة إجمالي</span>
        </div>

        <!-- Leaderboard -->
        <div class="card mx-auto" style="max-width: 420px;">
          <div class="card-body p-0">
            <table class="table table-sm mb-0">
              <thead><tr><th>#</th><th>اللاعب</th><th class="text-center">النقاط</th></tr></thead>
              <tbody>
                ${sorted.map((p, i) => `<tr${p.name === myName ? ' class="table-primary"' : ''}>
                  <td>${i === 0 ? '🥇' : i === 1 ? '🥈' : i === 2 ? '🥉' : `${i + 1}`}</td>
                  <td>${p.avatar || ''} ${p.name}</td>
                  <td class="text-center fw-bold">${p.score}</td>
                </tr>`).join('')}
              </tbody>
            </table>
          </div>
        </div>

        <!-- Auto-redirect countdown -->
        <div class="d-flex justify-content-center gap-2 mt-3 align-items-center flex-wrap">
          <a href="/" class="btn btn-primary btn-lg">
            <i class="fas fa-home me-2"></i> العودة للرئيسية
          </a>
          <span class="text-muted small" id="end-countdown">العودة للرئيسية خلال <strong>5</strong> ثوانٍ...</span>
        </div>
      </div>
    `;
  }

  /**
   * Show a toast notification with optional action.
   * @param {string} message - Message text.
   * @param {string} [type='info'] - Type: 'info', 'success', 'error', 'warning'.
   * @param {Object} [options] - Additional options.
   * @param {string} [options.action] - Action text (e.g., "أعد المحاولة").
   * @param {Function} [options.onAction] - Callback when action is clicked.
   * @param {number} [options.duration] - Duration in ms (default 4000 for info, 6000 for error).
   */
  function showToast(message, type = 'info', options = {}) {
    const container = document.getElementById('toast-container') || createToastContainer();
    const colorClass = { info: 'bg-info', success: 'bg-success', error: 'bg-danger', warning: 'bg-warning' }[type] || 'bg-info';
    const icon = { info: 'fa-info-circle', success: 'fa-check-circle', error: 'fa-exclamation-circle', warning: 'fa-exclamation-triangle' }[type] || 'fa-info-circle';

    const actionHtml = options.action
      ? `<button type="button" class="btn btn-sm btn-light ms-2 toast-action">${options.action}</button>`
      : '';

    const toast = document.createElement('div');
    toast.className = `toast show align-items-center text-white ${colorClass} border-0 mb-2`;
    toast.setAttribute('role', type === 'error' ? 'alert' : 'status');
    toast.setAttribute('aria-live', type === 'error' ? 'assertive' : 'polite');
    toast.setAttribute('aria-atomic', 'true');
    toast.innerHTML = `
      <div class="d-flex align-items-center">
        <i class="fas ${icon} me-2"></i>
        <div class="toast-body flex-grow-1">${message}</div>
        ${actionHtml}
        <button type="button" class="btn-close btn-close-white me-2 m-auto" data-bs-dismiss="toast" aria-label="إغلاق"></button>
      </div>
    `;

    if (options.action && options.onAction) {
      const actionBtn = toast.querySelector('.toast-action');
      if (actionBtn) {
        actionBtn.addEventListener('click', () => {
          options.onAction();
          toast.remove();
        });
      }
    }

    container.appendChild(toast);
    const duration = options.duration || (type === 'error' ? 6000 : 4000);
    setTimeout(() => {
      toast.classList.remove('show');
      setTimeout(() => toast.remove(), 300);
    }, duration);
  }

  function createToastContainer() {
    const c = document.createElement('div');
    c.id = 'toast-container';
    c.className = 'position-fixed top-0 end-0 p-3';
    c.style.zIndex = '1100';
    c.setAttribute('aria-live', 'polite');
    c.setAttribute('aria-atomic', 'true');
    document.body.appendChild(c);
    return c;
  }

  return {
    updatePlayerList,
    updateScoreboard,
    updateStatus,
    updateRoundInfo,
    showMouthBasedBanner,
    showEndGameScreen,
    showToast,
    announcePlayerJoin,
    updateWaitingMessage,
  };
})();
