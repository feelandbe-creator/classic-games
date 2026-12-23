// =========================================================================
// MindDeck — 지뢰찾기 (Minesweeper)
// 초급(9×9·10) · 중급(16×16·40) · 고급(30×16·99)
// 첫 클릭 안전 보장 · 우클릭 깃발 · 모바일 깃발 모드 · 타이머 · 남은 지뢰
// =========================================================================
(function () {
  'use strict';
  var MD = window.MD;
  if (!MD) return;

  var msScroll = document.getElementById('msScroll');
  var msBoard = document.getElementById('msBoard');
  var overlay = document.getElementById('overlay');
  var elMsg = document.getElementById('status-msg');
  var elLevel = document.getElementById('stat-level');
  var elMines = document.getElementById('stat-mines');
  var elTime = document.getElementById('stat-time');
  var elWins = document.getElementById('stat-wins');
  var btnFlag = document.getElementById('btn-flag');
  var faceBtn = document.getElementById('ms-face');
  var btnBeginner = document.getElementById('btn-beginner');
  var btnInter = document.getElementById('btn-intermediate');
  var btnExpert = document.getElementById('btn-expert');
  var btnHint = document.getElementById('btn-hint');

  var MODES = {
    beginner: { name: '초급', w: 9, h: 9, mines: 10, maxCell: 42 },
    intermediate: { name: '중급', w: 16, h: 16, mines: 40, maxCell: 36 },
    expert: { name: '고급', w: 30, h: 16, mines: 99, maxCell: 32 }
  };
  var MINE_SVG = '<svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><circle cx="12" cy="12" r="5"/><rect x="11" y="2" width="2" height="20" rx="1"/><rect x="2" y="11" width="20" height="2" rx="1"/><rect x="11" y="2" width="2" height="20" rx="1" transform="rotate(45 12 12)"/><rect x="11" y="2" width="2" height="20" rx="1" transform="rotate(-45 12 12)"/><circle cx="10.2" cy="10.2" r="1.3" fill="#fff" opacity=".75"/></svg>';
  var FLAG_SVG = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M6 21V4"/><path d="M6 4h11l-2.5 4L17 12H6" fill="currentColor"/><path d="M3.5 21h9"/></svg>';

  var modePref = MODES[MD.get('minesweeper:mode', 'beginner')] ? MD.get('minesweeper:mode', 'beginner') : 'beginner';
  var state = null;
  var tickTimer = null;

  function getElapsed() { return state ? state.elapsed + (state._t0 ? (Date.now() - state._t0) / 1000 : 0) : 0; }
  function stopTimer() { if (state) { state.elapsed = getElapsed(); state._t0 = null; } }

  function newGame(modeKey) {
    if (MODES[modeKey]) modePref = modeKey;
    var cfg = MODES[modePref];
    var cells = [];
    for (var i = 0; i < cfg.w * cfg.h; i++) cells.push({ mine: false, adj: 0, revealed: false, flagged: false });
    state = {
      mode: modePref, w: cfg.w, h: cfg.h, mines: cfg.mines, cells: cells,
      started: false, over: false, won: false, flags: 0, revealedCount: 0,
      exploded: -1, elapsed: 0, _t0: null, flagMode: state ? state.flagMode : false, hint: -1
    };
    MD.clearEnded();
    MD.hideOverlay(overlay);
    render();
    stats();
    if (isRotated()) setMsg('고급 30×16 보드를 세로 화면에 맞게 16열 × 30행 세로 배치로 자동 회전했습니다. 첫 칸을 누르면 지뢰가 배치됩니다(첫 클릭 안전).');
    else setMsg('첫 칸을 누르면 지뢰가 배치됩니다. 첫 클릭(주변 8칸 포함)은 항상 안전합니다.');
    syncButtons();
  }

  // 모바일(폭 <= 720px) 또는 세로 화면에서는 고급(30×16)을 16열 × 30행 세로 배치로 자동 회전
  function isMobileView() {
    if (window.innerWidth <= 720) return true;
    try { if (window.matchMedia && window.matchMedia('(max-width: 720px)').matches) return true; } catch (e) { /* noop */ }
    return false;
  }
  function isRotated() {
    if (!state || state.mode !== 'expert') return false;
    return isMobileView() || window.innerHeight > window.innerWidth;
  }

  function neighbors(idx) {
    var w = state.w, h = state.h;
    var r = Math.floor(idx / w), c = idx % w;
    var out = [];
    for (var dr = -1; dr <= 1; dr++) {
      for (var dc = -1; dc <= 1; dc++) {
        if (!dr && !dc) continue;
        var nr = r + dr, nc = c + dc;
        if (nr < 0 || nr >= h || nc < 0 || nc >= w) continue;
        out.push(nr * w + nc);
      }
    }
    return out;
  }

  function placeMines(safeIdx) {
    var total = state.w * state.h;
    var banned = {};
    banned[safeIdx] = true;
    neighbors(safeIdx).forEach(function (n) { banned[n] = true; });
    var pool = [];
    for (var i = 0; i < total; i++) if (!banned[i]) pool.push(i);
    if (pool.length < state.mines) {
      // 안전 칸이 너무 좁은 극단적 상황: 첫 칸만 제외
      pool = [];
      for (var j = 0; j < total; j++) if (j !== safeIdx) pool.push(j);
    }
    MD.shuffle(pool, Math.random);
    for (var k = 0; k < state.mines; k++) state.cells[pool[k]].mine = true;
    for (var m = 0; m < total; m++) {
      if (state.cells[m].mine) continue;
      var cnt = 0;
      neighbors(m).forEach(function (nb) { if (state.cells[nb].mine) cnt++; });
      state.cells[m].adj = cnt;
    }
  }

  function reveal(idx) {
    if (!state || state.over) return;
    state.hint = -1;
    var cell = state.cells[idx];
    if (!cell || cell.flagged || cell.revealed) return;
    if (!state.started) {
      placeMines(idx);
      state.started = true;
      state._t0 = Date.now();
    }
    if (cell.mine) {
      cell.revealed = true;
      state.exploded = idx;
      lose();
      return;
    }
    // 0 주변 빈 칸은 연쇄 공개 (BFS)
    var queue = [idx];
    while (queue.length) {
      var cur = queue.shift();
      var cc = state.cells[cur];
      if (cc.revealed || cc.flagged || cc.mine) continue;
      cc.revealed = true;
      state.revealedCount++;
      if (cc.adj === 0) {
        var nbs = neighbors(cur);
        for (var i = 0; i < nbs.length; i++) {
          var nb = state.cells[nbs[i]];
          if (!nb.revealed && !nb.flagged && !nb.mine) queue.push(nbs[i]);
        }
      }
    }
    if (state.revealedCount >= state.w * state.h - state.mines) { win(); return; }
    render(); stats();
  }

  function toggleFlag(idx) {
    if (!state || state.over) return;
    state.hint = -1;
    var cell = state.cells[idx];
    if (!cell || cell.revealed) return;
    cell.flagged = !cell.flagged;
    state.flags += cell.flagged ? 1 : -1;
    render(); stats();
  }

  function chord(idx) {
    if (!state || state.over) return;
    state.hint = -1;
    var cell = state.cells[idx];
    if (!cell.revealed || cell.adj === 0) return;
    var nbs = neighbors(idx);
    var flagged = 0;
    nbs.forEach(function (n) { if (state.cells[n].flagged) flagged++; });
    if (flagged !== cell.adj) return;
    for (var i = 0; i < nbs.length; i++) {
      var nb = state.cells[nbs[i]];
      if (!nb.flagged && !nb.revealed) { reveal(nbs[i]); if (state.over) return; }
    }
  }

  function win() {
    stopTimer();
    state.over = true; state.won = true;
    for (var i = 0; i < state.cells.length; i++) {
      var c = state.cells[i];
      if (c.mine && !c.flagged) { c.flagged = true; state.flags++; }
    }
    render(); stats();
    var wonState = state;
    var t = Math.round(state.elapsed);
    var cfg = MODES[state.mode];
    MD.recordWin('minesweeper', { time: t, mode: state.mode, label: '지뢰찾기 · ' + cfg.name });
    var st = MD.getStats().minesweeper;
    setMsg('축하합니다! ' + cfg.name + ' 지뢰찾기를 클리어했습니다 — ' + MD.fmtTime(t));
    var showModal = function () {
      if (!state || state !== wonState || !state.won) return;
      MD.showOverlay(overlay, {
        icon: '🎉', title: '클리어!',
        text: cfg.name + ' (' + cfg.w + '×' + cfg.h + ' · 지뢰 ' + cfg.mines + '개)를 모두 찾았습니다.',
        stats: [
          { label: '시간', value: MD.fmtTime(t) },
          { label: '난이도', value: cfg.name },
          { label: '최고 기록', value: MD.fmtTime(st.bestTime ? st.bestTime[state.mode] : null) }
        ],
        buttons: [
          { label: '다시 도전', cls: 'primary', onClick: function () { newGame(state.mode); } },
          { label: '닫기', cls: 'ghost', onClick: function () { MD.hideOverlay(overlay); } }
        ]
      });
      MD.markEnded({ daily: false, onAgain: function () { newGame(state.mode); } });
    };
    // 콘페티가 터진 뒤 결과 모달
    MD.celebrate({ cascade: false, onDone: showModal });
  }

  function lose() {
    stopTimer();
    state.over = true;
    for (var i = 0; i < state.cells.length; i++) {
      if (state.cells[i].mine) state.cells[i].revealed = true;
    }
    render(); stats();
    var t = Math.round(state.elapsed);
    var cfg = MODES[state.mode];
    MD.recordLose('minesweeper', { time: t, mode: state.mode, label: '지뢰찾기 · ' + cfg.name });
    setMsg('펑! 지뢰를 밟았습니다. 다시 도전해 보세요.');
    MD.showOverlay(overlay, {
      icon: '💥', title: '지뢰를 밟았습니다',
      text: cfg.name + ' · ' + MD.fmtTime(t) + ' 만에 폭발했습니다.',
      stats: [
        { label: '시간', value: MD.fmtTime(t) },
        { label: '연 칸', value: state.revealedCount + '칸' }
      ],
      buttons: [
        { label: '다시 도전', cls: 'primary', onClick: function () { newGame(state.mode); } },
        { label: '닫기', cls: 'ghost', onClick: function () { MD.hideOverlay(overlay); } }
      ]
    });
    MD.markEnded({ daily: false, onAgain: function () { newGame(state.mode); } });
  }

  // ---------- 렌더링 ----------
  function layout() {
    var avail = msScroll ? msScroll.clientWidth : 360;
    if (!avail) avail = 360;
    var gap = 2;
    var mobile = isMobileView();
    var rot = isRotated();
    var cols = rot ? state.h : state.w; // 고급 세로 회전: 16열 × 30행
    // ms-scroll 안쪽 여분: 모바일(셸 2 + 테두리 1 + 보드 3)*2 = 12px, 데스크톱(셸 10 + 테두리 1 + 보드 6)*2 = 34px
    var chrome = mobile ? 12 : 34;
    var inner = Math.max(120, avail - chrome);
    var cell = Math.floor((inner - gap * (cols - 1)) / cols);
    var minCell = rot ? 16 : 16;
    cell = Math.max(minCell, Math.min(MODES[state.mode].maxCell, cell));
    msBoard.style.setProperty('--cell', cell + 'px');
    msBoard.style.gridTemplateColumns = 'repeat(' + cols + ', var(--cell))';
    msBoard.dataset.orient = rot ? 'rotated' : 'normal';
    msBoard.dataset.cols = String(cols);
    msBoard.dataset.rows = String(rot ? state.w : state.h);
  }

  function render() {
    if (!state) return;
    layout();
    var rot = isRotated();
    var html = '';
    for (var pos = 0; pos < state.cells.length; pos++) {
      // 세로 회전 시 화면(16열 × 30행)의 (행 dr, 열 dc) → 논리 보드(30열 × 16행)의 (행 dc, 열 dr)
      var i = pos;
      if (rot) {
        var dr = Math.floor(pos / state.h), dc = pos % state.h;
        i = dc * state.w + dr;
      }
      var c = state.cells[i];
      var cls = ['ms-cell'];
      var content = '';
      var aria = '행 ' + (Math.floor(i / state.w) + 1) + ' 열 ' + (i % state.w + 1);
      if (c.revealed) {
        cls.push('revealed');
        if (c.mine) {
          cls.push('mine');
          if (i === state.exploded) cls.push('exploded');
          content = MINE_SVG;
        } else if (c.adj > 0) {
          cls.push('n' + c.adj);
          content = String(c.adj);
        }
        aria += c.mine ? ' 지뢰' : (c.adj ? ' 주변 지뢰 ' + c.adj : ' 빈칸');
      } else {
        if (state.hint === i) cls.push('hint');
        if (c.flagged) {
          cls.push('flag');
          content = FLAG_SVG;
          aria += ' 깃발';
        } else {
          aria += ' 닫힌 칸';
          if (state.over && !state.won && c.mine) { cls.push('wrong-flag'); content = MINE_SVG; }
        }
      }
      html += '<button type="button" class="' + cls.join(' ') + '" data-i="' + i + '" aria-label="' + aria + '">' + content + '</button>';
    }
    msBoard.innerHTML = html;
    if (faceBtn) faceBtn.textContent = state.over ? (state.won ? '😎' : '😵') : '🙂';
  }

  function stats() {
    if (!state) return;
    var cfg = MODES[state.mode];
    if (elLevel) elLevel.textContent = cfg.name + ' ' + (isRotated() ? state.h + '×' + state.w + ' 세로' : cfg.w + '×' + cfg.h);
    if (elMines) elMines.textContent = String(state.mines - state.flags);
    if (elTime) elTime.textContent = MD.fmtTime(getElapsed());
    if (elWins) {
      var st = MD.getStats().minesweeper;
      elWins.textContent = (st.wins || 0) + '승 · 최고 ' + MD.fmtTime(st.bestTime ? st.bestTime[state.mode] : null);
    }
  }
  function setMsg(t) { if (elMsg) elMsg.textContent = t; }
  function syncButtons() {
    if (btnFlag) btnFlag.setAttribute('aria-pressed', state && state.flagMode ? 'true' : 'false');
    if (btnBeginner) btnBeginner.setAttribute('aria-pressed', state && state.mode === 'beginner' ? 'true' : 'false');
    if (btnInter) btnInter.setAttribute('aria-pressed', state && state.mode === 'intermediate' ? 'true' : 'false');
    if (btnExpert) btnExpert.setAttribute('aria-pressed', state && state.mode === 'expert' ? 'true' : 'false');
  }

  // ---------- 이유까지 알려주는 전략 힌트 ----------
  function computeHint() {
    if (!state) return null;
    if (state.over) return { idx: -1, text: '게임이 끝났어요 — 새 게임을 시작하면 다시 도와드릴게요.' };
    if (!state.started) {
      var mid = Math.floor(state.h / 2) * state.w + Math.floor(state.w / 2);
      return { idx: mid, text: '첫 클릭은 항상 안전해요. 아무 칸이나 눌러도 지뢰가 나오지 않아요.' };
    }
    var i, k;
    // 1) 주변 깃발 수가 숫자와 일치 → 남은 닫힌 칸은 모두 안전 확정
    for (i = 0; i < state.cells.length; i++) {
      var c = state.cells[i];
      if (!c.revealed || c.adj === 0) continue;
      var nbs = neighbors(i);
      var flags = 0, hidden = [];
      for (k = 0; k < nbs.length; k++) { var nb = state.cells[nbs[k]]; if (nb.flagged) flags++; else if (!nb.revealed) hidden.push(nbs[k]); }
      if (flags === c.adj && hidden.length) {
        var safeIdx = hidden[0];
        for (k = 0; k < hidden.length; k++) { if (!state.cells[hidden[k]].mine) { safeIdx = hidden[k]; break; } }
        return { idx: safeIdx, text: '주변 숫자의 깃발 수와 남은 빈 칸이 일치해 안전이 확정된 칸이에요. (주변 지뢰 ' + c.adj + ' · 깃발 ' + flags + '개)' };
      }
    }
    // 2) 남은 닫힌 칸 수 = 지뢰−깃발 → 모두 지뢰 확정
    for (i = 0; i < state.cells.length; i++) {
      var c2 = state.cells[i];
      if (!c2.revealed || c2.adj === 0) continue;
      var nbs2 = neighbors(i);
      var flags2 = 0, hidden2 = [];
      for (k = 0; k < nbs2.length; k++) { var nb2 = state.cells[nbs2[k]]; if (nb2.flagged) flags2++; else if (!nb2.revealed) hidden2.push(nbs2[k]); }
      if (flags2 < c2.adj && hidden2.length && hidden2.length === c2.adj - flags2) {
        return { idx: hidden2[0], text: '주변 숫자와 깃발 수로 보아 이 칸은 지뢰가 확실해요. 깃발을 꽂아 표시해 두세요. (주변 지뢰 ' + c2.adj + ' · 깃발 ' + flags2 + '개)' };
      }
    }
    // 3) 확정 추리가 안 되면 지뢰가 아닌 칸을 안내
    for (i = 0; i < state.cells.length; i++) {
      var c3 = state.cells[i];
      if (!c3.revealed && !c3.flagged && !c3.mine) return { idx: i, text: '주변 숫자만으로는 아직 확정할 수 없어요. 이 칸은 지뢰가 아니니 열어서 새 단서를 얻어 보세요.' };
    }
    // 4) 남은 닫힌 칸이 모두 지뢰
    for (i = 0; i < state.cells.length; i++) {
      var c4 = state.cells[i];
      if (!c4.revealed && !c4.flagged) return { idx: i, text: '남은 칸은 모두 지뢰예요 — 깃발을 꽂아 표시해 두세요.' };
    }
    return null;
  }
  function showHint() {
    if (!state) return;
    var h = computeHint();
    if (!h) { var noMsg = '지금은 알려드릴 수 있는 칸이 없어요.'; setMsg(noMsg); if (MD.hintBubble) MD.hintBubble(noMsg); return; }
    state.hint = h.idx;
    render();
    setMsg('힌트: ' + h.text);
    if (MD.hintBubble) MD.hintBubble(h.text);
  }

  // ---------- 이벤트 ----------
  // 모바일 터치 길게 누르기(450ms) = 깃발 꽂기/빼기 — 깃발 모드로 전환하지 않아도 바로 깃발을 쓸 수 있습니다.
  var holdTimer = null, holdIdx = -1, holdStart = null, holdFlagAt = 0;
  function clearHold() {
    if (holdTimer) { clearTimeout(holdTimer); holdTimer = null; }
    holdIdx = -1; holdStart = null;
    Array.prototype.forEach.call(msBoard ? msBoard.querySelectorAll('.ms-cell.ms-holding') : [], function (el) { el.classList.remove('ms-holding'); });
  }
  if (msBoard) {
    msBoard.addEventListener('pointerdown', function (e) {
      var b = e.target.closest ? e.target.closest('.ms-cell') : null;
      if (!b || !state || state.over || state.flagMode) return;
      if (e.pointerType !== 'touch' && e.pointerType !== 'pen') return;
      holdFlagAt = 0;
      clearHold();
      holdIdx = +b.dataset.i;
      holdStart = { x: e.clientX, y: e.clientY };
      b.classList.add('ms-holding');
      holdTimer = setTimeout(function () {
        holdTimer = null;
        if (!state || state.over || holdIdx < 0) return;
        var idx = holdIdx;
        var cell = state.cells[idx];
        if (!cell || cell.revealed) return;
        holdFlagAt = Date.now();
        toggleFlag(idx);
        if (navigator.vibrate) { try { navigator.vibrate(18); } catch (e2) { /* noop */ } }
        setMsg((state.cells[idx].flagged ? '🚩 깃발을 꽂았습니다.' : '깃발을 해제했습니다.') + ' 길게 누르기로 언제든 깃발을 꽂고 뺄 수 있어요.');
        MD.toast(state.cells[idx].flagged ? '🚩 깃발 꽂음 (길게 누르기)' : '깃발 해제');
      }, 450);
    });
    msBoard.addEventListener('pointermove', function (e) {
      if (!holdStart) return;
      if (Math.abs(e.clientX - holdStart.x) > 12 || Math.abs(e.clientY - holdStart.y) > 12) clearHold();
    });
    msBoard.addEventListener('pointerup', clearHold);
    msBoard.addEventListener('pointercancel', clearHold);
    msBoard.addEventListener('pointerleave', clearHold);
    msBoard.addEventListener('click', function (e) {
      var b = e.target.closest ? e.target.closest('.ms-cell') : null;
      if (!b) return;
      if (holdFlagAt && Date.now() - holdFlagAt < 900) { holdFlagAt = 0; return; }
      var i = +b.dataset.i;
      if (state.flagMode) toggleFlag(i);
      else reveal(i);
    });
    msBoard.addEventListener('contextmenu', function (e) {
      var b = e.target.closest ? e.target.closest('.ms-cell') : null;
      if (!b) return;
      e.preventDefault();
      toggleFlag(+b.dataset.i);
    });
    msBoard.addEventListener('dblclick', function (e) {
      var b = e.target.closest ? e.target.closest('.ms-cell') : null;
      if (!b) return;
      chord(+b.dataset.i);
    });
  }
  if (btnFlag) btnFlag.addEventListener('click', function () {
    if (!state) return;
    state.flagMode = !state.flagMode;
    syncButtons();
    render();
    setMsg(state.flagMode ? '깃발 모드가 켜졌습니다. 칸을 누르면 깃발이 꽂히고, 다시 누르면 해제됩니다. (길게 누르기는 모드와 상관없이 깃발)' : '깃발 모드가 꺼졌습니다. 칸을 누르면 열립니다. (스마트폰은 길게 누르기, PC는 우클릭으로도 깃발)');
    MD.toast(state.flagMode ? '🚩 깃발 모드 ON — 칸을 누르면 깃발을 꽂습니다.' : '깃발 모드 OFF — 칸을 누르면 엽니다. 길게 누르기로 깃발.');
  });
  if (faceBtn) faceBtn.addEventListener('click', function () { if (state) newGame(state.mode); });
  if (btnBeginner) btnBeginner.addEventListener('click', function () { newGame('beginner'); MD.set('minesweeper:mode', 'beginner'); });
  if (btnInter) btnInter.addEventListener('click', function () { newGame('intermediate'); MD.set('minesweeper:mode', 'intermediate'); });
  if (btnExpert) btnExpert.addEventListener('click', function () { newGame('expert'); MD.set('minesweeper:mode', 'expert'); });
  if (btnHint) btnHint.addEventListener('click', showHint);

  window.addEventListener('resize', function () { if (state) render(); });
  tickTimer = setInterval(function () { if (state && state.started && !state.over) stats(); }, 500);

  // 오터치 방지: 3회 이상 진행 중인 판에서 새 게임(🙂/난이도)으로 넘어갈 때 1회 확인
  MD.setRestartGuard(function () {
    if (!state || state.over || !state.started) return 0;
    return (state.revealedCount + state.flags >= 3) ? (state.revealedCount + state.flags) : 0;
  });
  newGame(modePref);

  // 검증용 훅 (?test=1 일 때만)
  if (/[?&]test=1\b/.test(window.location.search)) {
    window.__mdTest = { state: function () { return state; }, hint: computeHint, showHint: showHint,
      win: function () { if (state && !state.over) win(); },
      lose: function () { if (state && !state.over) { state.started = true; if (!state._t0) state._t0 = Date.now(); lose(); } } };
  }
})();
