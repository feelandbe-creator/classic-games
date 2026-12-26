/* ==========================================================================
   Hey, My Brain! — 크로스 섬 (Cross Sums · 숫자 합계 퍼즐)  kakuro.js
   2026-12-26 (v=20261226b) · 퍼즐 뱅크: js/kakuro-puzzles.js (tools/build_kakuro_puzzles.py 로
   유일해·논리 풀이 가능성 사전 검증)
   · 입문 5×5 · 보통 7×7 · 어려움 9×9 / 숫자 패드 1~9 · 지우기 · 메모(후보) · 키보드 입력
   · 합계 초과·중복 즉시 경고 · 3단계 이유 설명 힌트 · 배우기 튜토리얼 · 오늘의 도전 · 자동 저장
   ========================================================================== */
(function () {
  'use strict';
  var MD = window.MD;
  if (!MD) return;

  var gridEl = document.getElementById('kkGrid');
  var numpadEl = document.getElementById('kkNumpad');
  var overlay = document.getElementById('overlay');
  var elMsg = document.getElementById('status-msg');
  var elLevel = document.getElementById('stat-level');
  var elTime = document.getElementById('stat-time');
  var elFilled = document.getElementById('stat-filled');
  var elMistakes = document.getElementById('stat-mistakes');
  var elWins = document.getElementById('stat-wins');
  var btnMemo = document.getElementById('btn-memo');
  var btnUndo = document.getElementById('btn-undo');
  var btnNew = document.getElementById('btn-new');
  var btnDaily = document.getElementById('btn-daily');
  var btnEasy = document.getElementById('btn-easy');
  var btnMed = document.getElementById('btn-medium');
  var btnHard = document.getElementById('btn-hard');
  var btnHint = document.getElementById('btn-hint');

  var DIFFS = { easy: { name: '입문', n: 5 }, medium: { name: '보통', n: 7 }, hard: { name: '어려움', n: 9 } };
  var SAVE_KEY = 'kakuro:save';
  var diffPref = ['easy', 'medium', 'hard'].indexOf(MD.get('kakuro:diff', 'medium')) !== -1 ? MD.get('kakuro:diff', 'medium') : 'medium';

  function bank() { return (window.MD_KAKURO_BANK) || { easy: [], medium: [], hard: [] }; }

  // ---------- 조합 사전(길이 1~8, 합 3~45) — 1~9 중 서로 다른 숫자 ----------
  var COMBOS = {};     // "k:s" → [ [d,...], ... ]
  var COMBOSET = {};   // "k:s" → [ [d,...], ... ] (같음, 이름만)
  (function () {
    for (var mask = 1; mask < 512; mask++) {
      var ds = [], sum = 0;
      for (var d = 1; d <= 9; d++) if (mask & (1 << (d - 1))) { ds.push(d); sum += d; }
      var key = ds.length + ':' + sum;
      (COMBOS[key] = COMBOS[key] || []).push(ds);
    }
  })();

  // ---------- 퍼즐 구조: 검은 칸·구간·단서 ----------
  // pz: { n, black[], sol[] }  →  info: { n, black, sol, across: {cellIdx: sum}, down: {cellIdx: sum}, runs: [{dir, cells:[], sum, clue: idx}] }
  function buildInfo(pz) {
    var n = pz.n, black = pz.black, sol = pz.sol;
    var runs = [], across = {}, down = {};
    function pushRun(dir, cells, clueIdx) {
      if (cells.length < 2) return;
      var s = 0; cells.forEach(function (i) { s += sol[i]; });
      runs.push({ dir: dir, cells: cells, sum: s, clue: clueIdx });
      if (dir === 'a') across[clueIdx] = s; else down[clueIdx] = s;
    }
    for (var r = 0; r < n; r++) {
      var c = 0;
      while (c < n) {
        if (black[r * n + c]) {
          // 오른쪽으로 이어진 흰 칸 구간
          var cells = [], cc = c + 1;
          while (cc < n && !black[r * n + cc]) { cells.push(r * n + cc); cc++; }
          if (cells.length >= 2) pushRun('a', cells, r * n + c);
          c++;
        } else c++;
      }
    }
    for (var c2 = 0; c2 < n; c2++) {
      var r2 = 0;
      while (r2 < n) {
        if (black[r2 * n + c2]) {
          var cells2 = [], rr = r2 + 1;
          while (rr < n && !black[rr * n + c2]) { cells2.push(rr * n + c2); rr++; }
          if (cells2.length >= 2) pushRun('d', cells2, r2 * n + c2);
          r2++;
        } else r2++;
      }
    }
    // 칸 → 구간(가로/세로) 연결
    var cellRuns = {};
    runs.forEach(function (run, ri) { run.cells.forEach(function (i) { (cellRuns[i] = cellRuns[i] || []).push(ri); }); });
    return { n: n, black: black.slice(), sol: sol.slice(), across: across, down: down, runs: runs, cellRuns: cellRuns };
  }

  // 20261226d · 데일리(보통 7×7 뱅크 · 90개 이상) — 날짜 순번에 서로소 간격(step)을 곱해 돌리는 순환이라
  //   연속 90일이 서로 다른 문제입니다(기존 문제 id·순서는 그대로, 보통 뱅크에 medium-09~90 추가).
  function gcdInt(a, b) { while (b) { var t = a % b; a = b; b = t; } return a; }
  function dailyPuzzleIdx(dKey) {
    var list = bank().medium || [];
    var n = list.length;
    if (n <= 1) return 0;
    var dayNo = Math.floor(new Date(dKey + 'T00:00:00Z').getTime() / 86400000);
    var step = 7;
    while (gcdInt(step, n) !== 1) step++;
    return (((dayNo * step + 11) % n) + n) % n;
  }
  function pickPuzzle(mode, seed, dKey) {
    var key = (mode === 'daily') ? 'medium' : mode;
    var list = bank()[key] || [];
    if (!list.length) return null;
    if (mode === 'daily') return list[dailyPuzzleIdx(dKey || MD.dateKey())];
    return list[(seed >>> 0) % list.length];
  }

  // ---------- 상태 ----------
  var state = null;
  var history = [];
  var tickTimer = null;

  function startGame(mode, seed, dKey) {
    var md = DIFFS[mode] ? mode : 'medium';
    var isDaily = (mode === 'daily');
    var pz = pickPuzzle(mode, seed, dKey);
    if (!pz) { setMsg('퍼즐 뱅크를 불러오지 못했습니다.'); return; }
    var info = buildInfo(pz);
    state = {
      mode: md, daily: isDaily, dailyKey: isDaily ? (dKey || MD.dateKey()) : null, seed: seed >>> 0,
      pzId: pz.id || '', n: info.n, black: info.black, sol: info.sol, across: info.across, down: info.down,
      runs: info.runs, cellRuns: info.cellRuns,
      grid: new Array(info.n * info.n).fill(0), notes: new Array(info.n * info.n).fill(0),
      wrong: new Array(info.n * info.n).fill(false),
      selected: -1, memo: false, mistakes: 0, moves: 0, elapsed: 0, won: false, _t0: null,
      hint: null, hintUsed: false, cluePick: null, tut: false
    };
    history = [];
    MD.clearEnded();
    MD.hideOverlay(overlay);
    render();
    setMsg('흰 칸을 누르고 1~9 숫자를 넣어 검은 칸의 합계를 맞추세요. 한 줄 안에서는 같은 숫자를 두 번 쓸 수 없어요.');
    stats(); syncButtons(); persistSave();
  }

  // ---------- 저장·복원 ----------
  function serializeSave() {
    if (!state) return null;
    return {
      v: 1, mode: state.mode, daily: !!state.daily, dailyKey: state.dailyKey || null, seed: state.seed >>> 0, pzId: state.pzId,
      grid: state.grid.slice(), notes: state.notes.slice(), wrong: state.wrong.slice(),
      mistakes: state.mistakes, moves: state.moves, elapsed: Math.round(getElapsed() * 10) / 10, memo: !!state.memo,
      hintUsed: !!state.hintUsed, hist: history.slice(-30), savedAt: Date.now()
    };
  }
  function progressInfo() {
    if (!state || state.won) return null;
    var filled = 0, wh = 0;
    for (var i = 0; i < state.grid.length; i++) { if (!state.black[i]) { wh++; if (state.grid[i]) filled++; } }
    var label = levelLabel();
    return { title: '크로스 섬', note: label + ' · ' + filled + ' / ' + wh + '칸 · ' + MD.fmtTime(getElapsed()), state: null };
  }
  function persistSave() {
    if (MD.tutorial && MD.tutorial.active()) return;
    if (!state) return;
    if (state.won) { clearSave(); return; }
    try { window.localStorage.setItem('md:' + SAVE_KEY, JSON.stringify(serializeSave())); } catch (e) { /* noop */ }
    MD.saveProgressNow('kakuro', progressInfo());
  }
  function clearSave() {
    try { window.localStorage.removeItem('md:' + SAVE_KEY); } catch (e) { /* noop */ }
    MD.clearProgress('kakuro');
  }
  function restoreFromSave(sv) {
    if (!sv || typeof sv !== 'object' || sv.won) return false;
    if (!Array.isArray(sv.grid)) return false;
    // 20261226d · 데일리 저장은 mode='medium' + daily:true 로 남으므로 sv.daily 도 함께 보고 데일리로 복원합니다.
    var mode = (sv.mode === 'daily' || sv.daily) ? 'daily' : (DIFFS[sv.mode] ? sv.mode : 'medium');
    var pz = pickPuzzle(mode, sv.seed >>> 0, sv.daily ? (sv.dailyKey || MD.dateKey()) : undefined);
    if (!pz || (sv.pzId && sv.pzId !== pz.id && pz.id)) {
      // 시드가 시드 규칙과 다르면 저장된 격자 크기로 같은 퍼즐을 찾지 못함 → 새로 시작
      return false;
    }
    var info = buildInfo(pz);
    if (sv.grid.length !== info.n * info.n) return false;
    state = {
      mode: mode, daily: !!sv.daily, dailyKey: sv.daily ? (sv.dailyKey || null) : null, seed: sv.seed >>> 0,
      pzId: pz.id || '', n: info.n, black: info.black, sol: info.sol, across: info.across, down: info.down,
      runs: info.runs, cellRuns: info.cellRuns,
      grid: sv.grid.map(function (x) { return x || 0; }),
      notes: (Array.isArray(sv.notes) && sv.notes.length === info.n * info.n) ? sv.notes.map(function (x) { return x >>> 0; }) : new Array(info.n * info.n).fill(0),
      wrong: (Array.isArray(sv.wrong) && sv.wrong.length === info.n * info.n) ? sv.wrong.map(function (x) { return !!x; }) : new Array(info.n * info.n).fill(false),
      selected: -1, memo: !!sv.memo, mistakes: sv.mistakes || 0, moves: sv.moves || 0,
      elapsed: (typeof sv.elapsed === 'number' && sv.elapsed >= 0) ? sv.elapsed : 0, won: false,
      _t0: (sv.elapsed > 0 ? Date.now() : null), hint: null, hintUsed: !!sv.hintUsed, cluePick: null, tut: false
    };
    history = Array.isArray(sv.hist) ? sv.hist.slice() : [];
    MD.clearEnded();
    MD.hideOverlay(overlay);
    render();
    setMsg('이어서 풀기 — 저장해 둔 크로스 섬을 불러왔습니다.');
    stats(); syncButtons();
    return true;
  }

  function getElapsed() { return state ? state.elapsed + (state._t0 ? (Date.now() - state._t0) / 1000 : 0) : 0; }
  function startTimer() { if (state && !state._t0 && !state.won) state._t0 = Date.now(); }
  function stopTimer() { if (state) { state.elapsed = getElapsed(); state._t0 = null; } }
  function levelLabel() {
    if (!state) return '';
    if (state.daily) return (state.dailyKey && state.dailyKey !== MD.dateKey()) ? MD.dateLabel(state.dailyKey) + ' 도전' : '오늘의 도전';
    return DIFFS[state.mode] ? DIFFS[state.mode].name + ' ' + state.n + '×' + state.n : '';
  }

  // ---------- 규칙 검사: 같은 구간 중복·합계 초과 ----------
  function runStatus(ri) {
    var run = state.runs[ri], vals = [], dups = {}, sum = 0, filled = 0;
    for (var k = 0; k < run.cells.length; k++) {
      var v = state.grid[run.cells[k]];
      if (v) { if (dups[v] != null) { dups[v].push(run.cells[k]); } else dups[v] = [run.cells[k]]; sum += v; filled++; }
    }
    var bad = {};
    for (var d in dups) if (dups[d].length > 1) dups[d].forEach(function (i) { bad[i] = 'dup'; });
    var over = (sum > run.sum);
    var full = (filled === run.cells.length);
    var short = full && (sum !== run.sum);
    return { bad: bad, over: over, full: full, short: short, sum: sum, filled: filled };
  }
  function conflicts() {
    var bad = {};
    if (!state) return bad;
    state.runs.forEach(function (run, ri) {
      var st = runStatus(ri);
      for (var i in st.bad) bad[i] = st.bad[i];
      if (st.over || st.short) run.cells.forEach(function (i) { if (state.grid[i]) bad[i] = st.over ? 'over' : 'short'; });
    });
    return bad;
  }

  // ---------- 렌더 ----------
  function render() {
    if (!state || !gridEl) return;
    applySize();
    var n = state.n, sel = state.selected;
    var bad = conflicts();
    var selRuns = (sel >= 0 && state.cellRuns[sel]) ? state.cellRuns[sel] : [];
    var selVal = sel >= 0 ? state.grid[sel] : 0;
    var html = '';
    for (var i = 0; i < n * n; i++) {
      if (state.black[i]) {
        var a = state.across[i], d = state.down[i];
        var cls = 'kk-clue' + (state.cluePick === i ? ' picked' : '');
        if (selRuns.length && state.runs.some(function (run, k) { return run.clue === i && selRuns.indexOf(k) !== -1; })) cls += ' related';
        html += '<div class="' + cls + '" data-i="' + i + '" role="gridcell" aria-label="단서 칸' + (a || d ? ' 가로 ' + (a || '') + ' 세로 ' + (d || '') : '') + '">' +
          (d ? '<span class="kk-clue-d">' + d + '</span>' : '') + (a ? '<span class="kk-clue-a">' + a + '</span>' : '') + '</div>';
        continue;
      }
      var v = state.grid[i];
      var c2 = ['kk-cell'];
      if (i === sel) c2.push('sel');
      else if (selRuns.length && state.cellRuns[i] && state.cellRuns[i].some(function (ri) { return selRuns.indexOf(ri) !== -1; })) c2.push('peer');
      if (selVal && v === selVal) c2.push('same');
      if (v) c2.push(state.wrong[i] ? 'wrong' : 'user');
      if (bad[i]) c2.push('bad');
      if (state.hint && state.hint.i === i) c2.push('hint');
      if (state.cluePick != null && state.cellRuns[i] && state.runs.some(function (run, k) { return run.clue === state.cluePick && state.cellRuns[i].indexOf(k) !== -1; })) c2.push('run-hi');
      var content = '';
      if (v) content = '<span class="kv">' + v + '</span>';
      else if (state.notes[i]) {
        var nt = '';
        for (var d2 = 1; d2 <= 9; d2++) if (state.notes[i] & (1 << (d2 - 1))) nt += '<i>' + d2 + '</i>';
        content = '<span class="kn">' + nt + '</span>';
      }
      html += '<button type="button" class="' + c2.join(' ') + '" data-i="' + i + '" role="gridcell" aria-label="' + (i + 1) + '번 칸' + (v ? ' 값 ' + v : ' 비어 있음') + '">' + content + '</button>';
    }
    gridEl.innerHTML = html;
    gridEl.style.setProperty('--kk-n', String(n));
  }

  function applySize() {
    if (!gridEl || !state) return;
    var vw = window.innerWidth || document.documentElement.clientWidth || 390;
    var vh = window.innerHeight || document.documentElement.clientHeight || 800;
    var land = MD.landscapeCompact && MD.landscapeCompact();
    var mobile = vw <= 720;
    var n = state.n;
    var gap = 2;
    // 칸 폭 예산: 모바일은 wrap 좌우 여백(6+6)과 격자 카드 여백(12+12)·테두리를 빼고도 넓이가 남도록 vw - 44.
    var availW = land ? (vw - 170) : (mobile ? Math.min(vw - 44, 560) : Math.min(vw - 330, 640));
    var byW = Math.floor((availW - gap * (n - 1)) / n);
    var top = 0;
    try { top = gridEl.getBoundingClientRect().top + (window.scrollY || 0); } catch (e) { top = 0; }
    // 20261226c · 세로 모바일의 높이 예산은 iOS 주소창이 오르내려도 변하지 않는 기기 화면 높이(screen.height)로 계산합니다.
    //  (window.innerHeight로 계산하면 주소창이 접힐 때마다 칸 크기·격자 폭이 다시 계산되어 화면이 좌우로 흔들렸습니다.)
    var sh = vh;
    if (mobile && !land) {
      try {
        var cand = (window.screen && window.screen.height) ? window.screen.height : 0;
        if (cand >= 320) sh = Math.max(cand, vh);
      } catch (eS) { sh = vh; }
    }
    var availH = land ? (vh - 16) : Math.max(220, sh - Math.min(top, sh * 0.5) - (mobile ? 230 : 90));
    var cell = Math.floor(Math.min(byW, (availH - gap * (n - 1)) / n));
    cell = Math.max(mobile ? 30 : 34, Math.min(cell, 64));
    cell = Math.min(cell, byW);   // 어떤 경우에도 가로 폭 예산을 넘으면 안 됨 (9×9 포함 뷰포트 밖 가로 넘침 0)
    gridEl.style.setProperty('--kk-cell', cell + 'px');
    gridEl.dataset.cell = String(cell);
  }

  function stats() {
    if (!state) return;
    if (elLevel) elLevel.textContent = levelLabel();
    if (elTime) elTime.textContent = MD.fmtTime(getElapsed());
    if (elFilled) {
      var f = 0, wh = 0;
      for (var i = 0; i < state.grid.length; i++) if (!state.black[i]) { wh++; if (state.grid[i]) f++; }
      elFilled.textContent = f + ' / ' + wh;
    }
    if (elMistakes) elMistakes.textContent = state.mistakes + '회';
    if (elWins) {
      var st = MD.getStats().kakuro || {};
      var bt = st.bestTime ? st.bestTime[state.daily ? 'daily' : state.mode] : null;
      elWins.textContent = (st.wins || 0) + '승' + (bt != null ? ' · 최고 ' + MD.fmtTime(bt) : '');
    }
  }
  function setMsg(t) { if (elMsg) elMsg.textContent = t; }
  function syncButtons() {
    if (btnUndo) btnUndo.disabled = !history.length;
    if (btnMemo) btnMemo.setAttribute('aria-pressed', String(!!(state && state.memo)));
    if (btnEasy) btnEasy.setAttribute('aria-pressed', String(state && state.mode === 'easy'));
    if (btnMed) btnMed.setAttribute('aria-pressed', String(state && state.mode === 'medium'));
    if (btnHard) btnHard.setAttribute('aria-pressed', String(state && state.mode === 'hard'));
  }

  function snapshot() {
    return JSON.stringify({ grid: state.grid, notes: state.notes, wrong: state.wrong, mistakes: state.mistakes, moves: state.moves, elapsed: getElapsed() });
  }
  function undo() {
    if (!state || state.won) return;
    if (!history.length) { MD.toast('되돌릴 동작이 없습니다.'); return; }
    if (MD.cancelHintFlow) MD.cancelHintFlow();
    var s = JSON.parse(history.pop());
    state.grid = s.grid; state.notes = s.notes; state.wrong = s.wrong;
    state.mistakes = s.mistakes; state.moves = s.moves; state.elapsed = s.elapsed;
    state._t0 = (s.elapsed > 0 ? Date.now() : null);
    state.won = false; state.hint = null;
    MD.sound('undo'); render(); stats(); syncButtons(); persistSave();
    setMsg('한 수 되돌렸습니다.');
  }

  function isWhite(i) { return state && !state.black[i]; }
  function inputNumber(d) {
    if (!state || state.won) return;
    var i = state.selected;
    if (i < 0 || state.black[i]) { MD.toast('먼저 흰 칸을 골라 주세요.'); return; }
    if (MD.hintStep && MD.hintStep() > 0) MD.cancelHintFlow();
    startTimer();
    history.push(snapshot());
    if (history.length > 80) history.shift();
    if (state.memo) {
      state.notes[i] ^= (1 << (d - 1));
      state.moves++;
      setMsg('메모 — ' + (i + 1) + '번 칸 후보에 ' + d + MD.josa(String(d), '을') + ' ' + ((state.notes[i] & (1 << (d - 1))) ? '적었습니다' : '지웠습니다') + '.');
    } else {
      state.grid[i] = d; state.notes[i] = 0;
      state.wrong[i] = (d !== state.sol[i]);
      state.moves++;
      if (state.wrong[i]) {
        state.mistakes++;
        setMsg('실수! ' + d + MD.josa(String(d), '은') + ' 이 칸의 답이 아니에요. 구간의 합과 겹치는 숫자를 다시 살펴보세요. (실수 ' + state.mistakes + '회)');
      } else {
        setMsg('숫자 ' + d + MD.josa(String(d), '을') + ' 넣었습니다.');
      }
    }
    state.hint = null;
    render(); stats(); syncButtons(); persistSave();
    if (isSolved()) win();
  }
  function eraseCell() {
    if (!state || state.won) return;
    var i = state.selected;
    if (i < 0 || state.black[i]) return;
    if (!state.grid[i] && !state.notes[i]) return;
    history.push(snapshot());
    state.grid[i] = 0; state.notes[i] = 0; state.wrong[i] = false; state.moves++;
    render(); stats(); syncButtons(); persistSave();
    setMsg('칸을 지웠습니다.');
  }
  function isSolved() {
    for (var i = 0; i < state.grid.length; i++) {
      if (state.black[i]) continue;
      if (state.grid[i] !== state.sol[i]) return false;
    }
    return true;
  }

  function win() {
    stopTimer();
    state.won = true; state.selected = -1;
    clearSave();
    render(); stats(); syncButtons();
    var t = Math.round(state.elapsed);
    var levelName = levelLabel();
    var winInfo = MD.recordWin('kakuro', { time: t, mode: state.daily ? 'daily' : state.mode, daily: state.daily, dateKey: state.dailyKey || undefined, label: '크로스 섬 · ' + levelName + (state.daily ? '' : ' (' + state.mode + ')'), noHint: !state.hintUsed, moves: state.moves });
    MD.markClearedSeed('kakuro', state.seed);
    if (MD.awardBadge && state.mistakes === 0) MD.awardBadge('kakuro-clear');
    setMsg('축하합니다! 크로스 섬을 완성했습니다 — ' + MD.fmtTime(t) + ' · 실수 ' + state.mistakes + '회');
    var wonState = state;
    var showModal = function () {
      if (!state || state !== wonState || !state.won) return;
      var st = MD.getStats().kakuro || {};
      MD.showOverlay(overlay, {
        icon: 'sparkle', title: '크로스 섬 완성!',
        text: levelName + ' 퍼즐의 모든 칸을 합계에 맞게 채웠습니다.',
        best: MD.bestSummary(winInfo),
        stats: [
          { label: '시간', value: MD.fmtTime(t) },
          { label: '난이도', value: levelName },
          { label: '실수', value: state.mistakes + '회' },
          { label: '이 난이도 최고', value: MD.fmtTime(st.bestTime ? st.bestTime[state.daily ? 'daily' : state.mode] : null) }
        ],
        buttons: MD.endModalButtons(overlay, {
          onNew: function () { startGame(state.daily ? diffPref : state.mode, newSeed()); },
          onReplay: function () { replaySame(); },
          extra: (function () {
            var ex = [];
            if (state.daily) ex.push({ label: '📤 결과 공유', cls: '', onClick: function () {
              MD.shareDaily({ game: 'kakuro', gameName: '크로스 섬', seed: state.seed, time: t, moves: state.moves, movesLabel: '입력', dateKey: state.dailyKey, extra: state.mistakes ? '실수 ' + state.mistakes + '회' : '실수 0회' });
            } });
            return ex;
          })()
        })
      });
      var wasDaily = state.daily;
      MD.markEnded({ daily: wasDaily, onNew: function () { startGame(state.daily ? diffPref : state.mode, newSeed()); }, onReplay: function () { replaySame(); } });
    };
    MD.celebrate({ cascade: false, onDone: showModal });
  }

  function newSeed() {
    for (var i = 0; i < 40; i++) { var s = (Math.floor(Math.random() * 0xFFFFFFFF) >>> 0); if (s !== 0 && !MD.seedWasCleared('kakuro', s)) return s; }
    return (Math.floor(Math.random() * 0xFFFFFFFF) >>> 0);
  }
  function replaySame() { if (!state) return; startGame(state.mode, state.seed, state.dailyKey || null); }
  function startDaily(dKey) {
    var dk = (typeof dKey === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(dKey)) ? dKey : MD.dateKey();
    startGame('daily', MD.dailySeedInt('kakuro', dk), dk);
  }
  function switchDiff(d) { diffPref = d; MD.set('kakuro:diff', d); startGame(d, newSeed()); }

  // ---------- 논리 후보 계산 (조합 후보 소거 — 짧은 구간은 순열까지 반영) ----------
  function permsOf(list) {
    var out = [];
    function rec(arr, cur) {
      if (!arr.length) { out.push(cur.slice()); return; }
      for (var k = 0; k < arr.length; k++) {
        var rest = arr.slice(0, k).concat(arr.slice(k + 1));
        cur.push(arr[k]); rec(rest, cur); cur.pop();
      }
    }
    list.forEach(function (c) { rec(c, []); });
    return out;
  }
  function logicState(st) {
    var n = st.n, black = st.black, runs = st.runs;
    var cand = {}; var fixed = {};
    for (var i = 0; i < n * n; i++) if (!black[i]) cand[i] = [1, 2, 3, 4, 5, 6, 7, 8, 9];
    for (var it = 0; it < 60; it++) {
      var changed = false;
      for (var ri = 0; ri < runs.length; ri++) {
        var run = runs[ri], free = [], usedv = {};
        for (var k = 0; k < run.cells.length; k++) {
          var ci = run.cells[k];
          if (fixed[ci] != null) usedv[fixed[ci]] = 1; else free.push(ci);
        }
        if (!free.length) continue;
        var needSum = run.sum;
        for (var k2 = 0; k2 < run.cells.length; k2++) if (fixed[run.cells[k2]] != null) needSum -= fixed[run.cells[k2]];
        var cs = COMBOS[free.length + ':' + needSum] || [];
        var opts = [];
        if (free.length <= 4) {
          var pl = permsOf(cs);
          for (var p = 0; p < pl.length; p++) {
            var pp = pl[p], ok = true, seen = {};
            for (var q = 0; q < needSum * 0 + pp.length; q++) { /* noop */ }
            for (var q2 = 0; q2 < pp.length; q2++) {
              if (usedv[pp[q2]]) { ok = false; break; }
              if (cand[free[q2]].indexOf(pp[q2]) === -1) { ok = false; break; }
            }
            if (ok) opts.push(pp);
          }
        } else {
          for (var p2 = 0; p2 < cs.length; p2++) {
            var cb = cs[p2], ok2 = true;
            for (var q3 = 0; q3 < cb.length; q3++) if (usedv[cb[q3]]) { ok2 = false; break; }
            if (ok2) opts.push(cb);
          }
        }
        if (!opts.length) return null;
        for (var f = 0; f < free.length; f++) {
          var allow = {};
          for (var o = 0; o < opts.length; o++) {
            if (free.length <= 4) allow[opts[o][f]] = 1;
            else opts[o].forEach(function (d) { allow[d] = 1; });
          }
          var nc = cand[free[f]].filter(function (d) { return allow[d]; });
          if (!nc.length) return null;
          if (nc.length !== cand[free[f]].length) { cand[free[f]] = nc; changed = true; }
          if (nc.length === 1 && fixed[free[f]] == null) { fixed[free[f]] = nc[0]; changed = true; }
        }
      }
      var allFixed = true;
      for (var i3 in cand) if (fixed[i3] == null) { allFixed = false; break; }
      if (allFixed) break;
      if (!changed) break;
    }
    return { cand: cand, fixed: fixed };
  }

  // ---------- 3단계 이유 설명 힌트 ----------
  function computeHint() {
    if (!state || state.won) return null;
    // 현재 입력을 반영한 상태에서 후보 계산 (틀린 입력이 있으면 먼저 짚어 줌)
    for (var i = 0; i < state.grid.length; i++) {
      if (state.black[i]) continue;
      if (state.grid[i] && state.grid[i] !== state.sol[i]) {
        return { kind: 'wrong', i: i, d: state.sol[i], cur: state.grid[i] };
      }
    }
    var st = logicState(state);
    if (st) {
      for (var j = 0; j < state.grid.length; j++) {
        if (state.black[j] || state.grid[j]) continue;
        if (st.cand[j] && st.cand[j].length === 1) return { kind: 'forced', i: j, d: st.cand[j][0] };
      }
    }
    // 논리 전파로 확정이 안 되면: 후보가 가장 적은 빈 칸 (정답 기준 설명)
    var best = -1, bestN = 99;
    if (st) for (var k = 0; k < state.grid.length; k++) {
      if (state.black[k] || state.grid[k]) continue;
      if (st.cand[k] && st.cand[k].length && st.cand[k].length < bestN) { bestN = st.cand[k].length; best = k; }
    }
    if (best < 0) {
      for (var m = 0; m < state.grid.length; m++) if (!state.black[m] && !state.grid[m]) { best = m; break; }
    }
    if (best < 0) return null;
    return { kind: 'pick', i: best, d: state.sol[best], cands: st && st.cand[best] ? st.cand[best] : null };
  }

  function posName(i) {
    var r = Math.floor(i / state.n) + 1, c = (i % state.n) + 1;
    return r + '번째 줄 ' + c + '번째 칸';
  }
  function runText(run) {
    return (run.dir === 'a' ? '가로' : '세로') + ' 합 ' + run.sum + ' · ' + run.cells.length + '칸';
  }
  // ---- 20261226c · 힌트 2단계 이유 문장 ----
  //  · 구간(가로·세로 하나)의 합 규칙과 다른 빈 칸들의 후보(logicState)만 보고,
  //    이 칸에 들어갈 수 있는 숫자를 계산합니다(남은 빈 칸이 여럿이면 합·서로 다른 숫자 규칙을 재귀로 확인).
  function canFillBlanks(lists, idx, remain, mask) {
    if (remain < 0) return false;
    if (idx >= lists.length) return remain === 0;
    var l = lists[idx];
    for (var k = 0; k < l.length; k++) {
      var v = l[k];
      if (mask & (1 << v)) continue;
      if (v > remain) continue;
      if (canFillBlanks(lists, idx + 1, remain - v, mask | (1 << v))) return true;
    }
    return false;
  }
  function runPossible(i, run, st) {
    var others = [], used = 0, usedMask = 0, m, ci;
    for (m = 0; m < run.cells.length; m++) {
      ci = run.cells[m];
      if (ci === i) continue;
      if (state.grid[ci]) { used += state.grid[ci]; usedMask |= (1 << state.grid[ci]); }
      else others.push(ci);
    }
    var candI = (st && st.cand && st.cand[i]) ? st.cand[i] : [1, 2, 3, 4, 5, 6, 7, 8, 9];
    var lists = [];
    for (m = 0; m < others.length; m++) {
      var cc = (st && st.cand && st.cand[others[m]]) ? st.cand[others[m]] : [1, 2, 3, 4, 5, 6, 7, 8, 9];
      var f = [];
      for (var q = 0; q < cc.length; q++) if (!(usedMask & (1 << cc[q]))) f.push(cc[q]);
      lists.push(f);
    }
    lists.sort(function (a, b) { return a.length - b.length; });
    var target = run.sum - used, out = [];
    for (m = 0; m < candI.length; m++) {
      var v = candI[m];
      if (usedMask & (1 << v)) continue;
      if (canFillBlanks(lists, 0, target - v, usedMask | (1 << v))) out.push(v);
    }
    return out;
  }
  function runHead(run) {
    return (run.dir === 'a' ? '가로' : '세로') + ' 합 ' + run.sum + '인 ' + run.cells.length + '칸 구간';
  }
  // 구간 하나의 설명 — sure=true면 d가 확정되는 이유, soft=true면 합의 규칙만 담담하게
  function explainByRun(i, d, run, st, soft) {
    var used = 0, blanks = [], m, ci;
    for (m = 0; m < run.cells.length; m++) {
      ci = run.cells[m];
      if (ci === i) continue;
      if (state.grid[ci]) used += state.grid[ci]; else blanks.push(ci);
    }
    var head = runHead(run);
    var remaining = run.sum - used;
    var lead = head + (used > 0 ? '에서 이미 채운 ' + used + MD.josa(String(used), '을') + ' 빼면' : '에서');
    if (blanks.length === 0) {
      return lead + ' 남는 숫자는 ' + d + MD.josa(String(d), '이에요') + '.';
    }
    if (blanks.length === 1) {
      var other = blanks[0];
      var need = remaining - d;
      var two = lead + ' 이 칸과 ' + posName(other) + '에 들어갈 서로 다른 두 숫자의 합은 ' + remaining + MD.josa(String(remaining), '이에요') + '.';
      if (soft) return two;
      var oc = (st && st.cand && st.cand[other]) ? st.cand[other] : null;
      if (oc && oc.length === 1 && oc[0] === need) {
        return two + ' ' + posName(other) + '에는 ' + need + '만 들어갈 수 있어요.';
      }
      return two + ' 이 구간의 합을 맞추려면 ' + posName(other) + '에는 ' + need + MD.josa(String(need), '이') + ' 들어가야 해요.';
    }
    if (soft) {
      return head + '에 남은 ' + (blanks.length + 1) + '칸을 서로 다른 숫자로 채워야 해요.';
    }
    return head + '의 남은 ' + (blanks.length + 1) + '칸에 서로 다른 숫자를 채워 보면 이 칸에는 ' + d + '만 들어갈 수 있어요.';
  }
  // explainCell → { text, sure, cands }
  //  · sure: 이 문장만으로 d가 확정되는 이유가 설명됨
  //  · cands: 확정 전까지 남는 후보 목록(후보 추천 힌트에서 사용)
  function explainCell(i, d) {
    var rs = state.cellRuns[i] || [];
    if (!rs.length) return { text: '', sure: false, cands: null };
    var st = logicState(state);
    var runs = rs.map(function (ri) { return state.runs[ri]; });
    var poss = runs.map(function (run) { return runPossible(i, run, st); });
    // ① 구간 하나만으로 d가 확정되는 경우
    for (var k = 0; k < runs.length; k++) {
      if (poss[k].length === 1 && poss[k][0] === d) return { text: explainByRun(i, d, runs[k], st, false), sure: true, cands: null };
    }
    // ② 가로·세로 두 구간을 함께 봐야 d가 확정되는 경우
    var inter = poss[0].slice();
    for (var k2 = 1; k2 < poss.length; k2++) inter = inter.filter(function (v) { return poss[k2].indexOf(v) !== -1; });
    if (runs.length >= 2 && inter.length === 1 && inter[0] === d) {
      var parts = runs.map(function (run, ix) {
        var dir = runHead(run) + '에서는 이 칸에 ';
        return dir + poss[ix].join(', ') + ' 중 하나' + MD.josa('하나', '이') + ' 들어갈 수 있어요';
      });
      return { text: parts.join(', ') + '. 두 구간에 모두 들어가는 숫자는 ' + d + '뿐이에요.', sure: true, cands: null };
    }
    // ③ 구간 합 규칙만으로는 d 하나로 확정되지 않음 — 가장 좁은 후보의 구간을 담담하게 설명
    var bestK = 0;
    for (var k3 = 1; k3 < runs.length; k3++) {
      if (poss[k3].length && (poss[bestK].length === 0 || poss[k3].length < poss[bestK].length)) bestK = k3;
    }
    return { text: explainByRun(i, d, runs[bestK], st, true), sure: false, cands: inter.length ? inter : (poss[bestK] || null) };
  }

  var hintExecuting = false;
  function showHint() {
    if (!state || state.won) { MD.toast('판이 끝났습니다 — 새 게임을 시작해 주세요.'); return; }
    if (MD.hintBlocked && MD.hintBlocked()) { MD.toast('무힌트 챌린지 중에는 힌트를 쓸 수 없어요 — 챌린지를 끄면 다시 사용할 수 있어요.'); return; }
    state.hintUsed = true;
    var h = computeHint();
    if (!h) { setMsg('지금은 힌트를 드릴 수 있는 칸이 없어요.'); return; }
    var where, why, answer;
    if (h.kind === 'wrong') {
      where = posName(h.i) + '에 ' + h.cur + MD.josa(String(h.cur), '이') + ' 들어가 있어요 — 다시 보세요.';
      var exW = explainCell(h.i, h.d);
      why = (exW.text ? exW.text + ' ' : '') + '지금 넣은 ' + h.cur + MD.josa(String(h.cur), '은') + ' 구간의 합이나 겹치는 숫자 규칙에 맞지 않아요.';
      answer = '이 칸을 지우고 ' + h.d + MD.josa(String(h.d), '을') + ' 넣으세요.';
    } else if (h.kind === 'forced') {
      where = posName(h.i) + '을 보세요 — 지금 바로 넣을 수 있는 칸이에요.';
      var exF = explainCell(h.i, h.d);
      why = (exF.text ? exF.text + ' ' : '') + '그래서 이 칸은 ' + h.d + MD.josa(String(h.d), '이') + ' 돼요.';
      answer = '이 칸에 ' + h.d + MD.josa(String(h.d), '을') + ' 넣으세요 — 노란 테두리로 강조된 칸입니다.';
    } else {
      where = posName(h.i) + '을 보세요 — 후보가 가장 적은 칸이에요.';
      var exP = explainCell(h.i, h.d);
      var pc = (exP.cands && exP.cands.length) ? exP.cands : ((h.cands && h.cands.length) ? h.cands : null);
      if (exP.sure) why = exP.text + ' 그래서 이 칸은 ' + h.d + MD.josa(String(h.d), '이') + ' 돼요.';
      else why = (exP.text ? exP.text + ' ' : '') + (pc && pc.length > 1 ? '지금 남은 후보는 ' + pc.join(', ') + ' 중 하나예요. ' : '') + '이 칸에 들어갈 숫자는 ' + h.d + MD.josa(String(h.d), '이에요') + '.';
      answer = '이 칸에 ' + h.d + MD.josa(String(h.d), '을') + ' 넣으세요 — 노란 테두리로 강조된 칸입니다.';
    }
    state.hint = { i: h.i, d: h.d, final: false };
    state.selected = h.i;
    MD.sound('select');
    render();
    // 20261226c · 힌트 문장은 #hintBar(힌트 안내바)에만 표시하고 상태 줄(.status-line)에는 같은 문장을 겹쳐 쓰지 않습니다.
    MD.hintFlow({
      where: where, why: why, answer: answer,
      onStep: function (step) {
        if (!state || state.won) return;
        if (state.hint) state.hint = { i: h.i, d: h.d, final: step >= 2 };
        if (step >= 1) state.selected = h.i;
        render();
      }
    });
  }
  function applyHint() {
    if (!state || state.won) return;
    var h = computeHint();
    if (!h) return;
    hintExecuting = true;
    MD.cancelHintFlow && MD.cancelHintFlow();
    state.selected = h.i; state.hint = null; state.memo = false;
    inputNumber(h.d);
    hintExecuting = false;
  }

  // ---------- 입력 이벤트 ----------
  if (gridEl) gridEl.addEventListener('click', function (e) {
    var el = e.target.closest ? e.target.closest('.kk-cell, .kk-clue') : null;
    if (!el || !state || state.won) return;
    if (!hintExecuting && MD.hintStep && MD.hintStep() > 0) MD.cancelHintFlow();
    var i = +el.dataset.i;
    if (state.black[i]) {
      state.cluePick = (state.cluePick === i) ? null : i;
      state.selected = -1;
      if (state.cluePick != null) {
        var a = state.across[i], d = state.down[i];
        setMsg('단서 칸 — ' + (d ? '세로 합 ' + d : '') + (d && a ? ' · ' : '') + (a ? '가로 합 ' + a : '') + ' (반짝이는 칸을 채워요)');
      }
      render();
      return;
    }
    state.selected = i; state.cluePick = null; state.hint = null;
    render();
  });

  if (numpadEl) {
    var padHtml = '';
    for (var n1 = 1; n1 <= 9; n1++) padHtml += '<button type="button" class="numpad-btn" data-n="' + n1 + '" aria-label="숫자 ' + n1 + ' 입력"><span>' + n1 + '</span></button>';
    padHtml += '<button type="button" class="numpad-btn erase" data-erase="1" aria-label="지우기"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M9 4h10a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2H9l-6-8 6-8Z"/><path d="m12 9 5 6M17 9l-5 6"/></svg>지우기</button>';
    numpadEl.innerHTML = padHtml;
    numpadEl.addEventListener('click', function (e) {
      var btn = e.target.closest ? e.target.closest('.numpad-btn') : null;
      if (!btn) return;
      if (btn.dataset.erase) eraseCell(); else inputNumber(+btn.dataset.n);
    });
  }

  function toggleMemo() {
    if (!state) return;
    state.memo = !state.memo;
    syncButtons();
    setMsg(state.memo ? '메모(후보) 모드 — 숫자를 누르면 칸에 작게 후보로 적힙니다.' : '메모를 껐어요 — 숫자를 누르면 정답 칸에 들어갑니다.');
  }
  if (btnMemo) btnMemo.addEventListener('click', toggleMemo);
  if (btnUndo) btnUndo.addEventListener('click', undo);
  if (btnNew) btnNew.addEventListener('click', function () { startGame(state && state.daily ? diffPref : state.mode, newSeed()); });
  if (btnDaily) btnDaily.addEventListener('click', function () { startDaily(); });
  if (btnEasy) btnEasy.addEventListener('click', function () { switchDiff('easy'); });
  if (btnMed) btnMed.addEventListener('click', function () { switchDiff('medium'); });
  if (btnHard) btnHard.addEventListener('click', function () { switchDiff('hard'); });
  if (btnHint) btnHint.addEventListener('click', showHint);

  document.addEventListener('keydown', function (e) {
    if (!state || state.won) return;
    if (e.target && /INPUT|TEXTAREA|SELECT/.test(e.target.tagName)) return;
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'z') { e.preventDefault(); undo(); return; }
    if (e.ctrlKey || e.metaKey || e.altKey) return;
    if (e.key >= '1' && e.key <= '9') {
      if (state.hint && state.hint.final) { applyHint(); return; }
      e.preventDefault(); inputNumber(+e.key); return;
    }
    if (e.key === 'Backspace' || e.key === 'Delete' || e.key === '0') { e.preventDefault(); eraseCell(); return; }
    if (e.key === 'n' || e.key === 'N') { e.preventDefault(); toggleMemo(); return; }
    if (e.key.indexOf('Arrow') === 0) {
      e.preventDefault();
      var n = state.n, sel = state.selected;
      if (sel < 0) { state.selected = 0; render(); return; }
      var r = Math.floor(sel / n), c = sel % n;
      for (var t = 0; t < n * n; t++) {
        if (e.key === 'ArrowUp') r = (r + n - 1) % n;
        else if (e.key === 'ArrowDown') r = (r + 1) % n;
        else if (e.key === 'ArrowLeft') c = (c + n - 1) % n;
        else if (e.key === 'ArrowRight') c = (c + 1) % n;
        var idx = r * n + c;
        if (!state.black[idx]) { state.selected = idx; break; }
      }
      render();
    }
  });

  window.addEventListener('resize', function () { if (state) applySize(); });
  window.MD_LAYOUT_REFRESH = function () { if (state) applySize(); };
  tickTimer = setInterval(function () { if (state && !state.won) stats(); }, 500);

  MD.setChallengeHooks && MD.setChallengeHooks({
    freeze: function () {
      if (!state || state.won) return false;
      stopTimer(); state.won = true; state.selected = -1;
      MD.cancelHintFlow && MD.cancelHintFlow();
      clearSave(); render(); stats();
      return true;
    },
    onNew: function () { startGame(diffPref, newSeed()); },
    onReplay: function () { replaySame(); }
  });
  MD.setRestartGuard(function () { return (state && !state.won && state.moves >= 3) ? state.moves : 0; });

  var didInit = false;
  var initScene = MD.takeSceneFromQuery('kakuro');
  if (initScene) {
    var okScene = restoreFromSave(initScene.state);
    if (!okScene) startDaily();
    else MD.toast('📌 저장한 장면을 불러왔습니다 — 이어서 풀어 보세요.');
    didInit = true;
  }
  var initShare = MD.shareQuery();
  if (!didInit && initShare.has) {
    var shMode = DIFFS[initShare.mode] ? initShare.mode : (initShare.daily ? 'daily' : diffPref);
    startGame(shMode === 'daily' ? 'daily' : shMode, initShare.seed, shMode === 'daily' ? (initShare.daily || MD.dateKey()) : null);
    MD.toast('🔗 공유된 퍼즐로 시작했습니다 — 같은 퍼즐에 도전해 보세요.');
    didInit = true;
  }
  if (!didInit) {
    var savedGame = MD.get(SAVE_KEY, null);
    var restoredSaved = false;
    if (savedGame && !savedGame.won) restoredSaved = restoreFromSave(savedGame);
    if (restoredSaved) MD.toast('↩ 저장해 둔 퍼즐을 이어서 엽니다.');
    else {
      var initDaily = MD.dailyFromQuery();
      if (initDaily && initDaily !== MD.dateKey()) {
        startDaily(initDaily);
        MD.toast('📅 ' + MD.dateLabel(initDaily) + ' 도전 — 그날의 공용 퍼즐을 불러왔습니다.');
      } else {
        var sdToday = MD.dailySeedInt('kakuro');
        if (!MD.isDailyDone('kakuro') && !MD.seedWasCleared('kakuro', sdToday)) startDaily();
        else { startGame(diffPref, newSeed()); MD.toast('오늘의 도전을 이미 완료했어요 — 새 퍼즐을 시작합니다.'); }
      }
    }
  }

  MD.setSceneProvider(function () {
    if (!state || state.won) return null;
    var f = 0, wh = 0;
    for (var i = 0; i < state.grid.length; i++) if (!state.black[i]) { wh++; if (state.grid[i]) f++; }
    return { game: 'kakuro', title: '크로스 섬', note: levelLabel() + ' · ' + f + ' / ' + wh + '칸 · ' + MD.fmtTime(getElapsed()) + ' · 실수 ' + state.mistakes + '회', state: serializeSave() };
  });
  MD.setShareInfo(function () {
    if (!state) return null;
    return { game: 'kakuro', gameName: '크로스 섬', seed: state.seed, mode: state.daily ? 'daily' : state.mode, modeLabel: levelLabel(), daily: !!state.daily, dateKey: state.dailyKey || undefined };
  });
  window.addEventListener('pagehide', function () { if (state && !state.won) persistSave(); });
  document.addEventListener('visibilitychange', function () { if (document.hidden && state && !state.won) persistSave(); });

  // =====================================================================
  // 📖 배우기 — 크로스 섬 실전 튜토리얼 (초보자 눈높이 5단계)
  //  3×3 미니 판: 해답 (1,1)=1 (1,2)=2 (2,1)=3 (2,2)=4
  //  검은 칸: (0,1) 아래 4 · (0,2) 아래 6 · (1,0) 오른쪽 3 · (2,0) 오른쪽 7 · (0,0) 빈 검은 칸
  // =====================================================================
  var TUT_N = 3;
  function tutBuildState() {
    var black = [1, 1, 1, 1, 0, 0, 1, 0, 0];
    var sol = [0, 0, 0, 0, 1, 2, 0, 3, 4];
    var info = buildInfo({ n: TUT_N, black: black, sol: sol });
    return {
      mode: 'easy', daily: false, dailyKey: null, seed: 0, pzId: 'tut', n: TUT_N,
      black: info.black, sol: info.sol, across: info.across, down: info.down, runs: info.runs, cellRuns: info.cellRuns,
      grid: new Array(9).fill(0), notes: new Array(9).fill(0), wrong: new Array(9).fill(false),
      selected: -1, memo: false, mistakes: 0, moves: 0, elapsed: 0, won: false, _t0: null,
      hint: null, hintUsed: false, cluePick: null, tut: true
    };
  }
  var tutSaved = null;
  function tutEnter() {
    if (MD.cancelHintFlow) MD.cancelHintFlow();
    MD.hideOverlay(overlay);
    tutSaved = { state: state, history: history.slice() };
    state = tutBuildState(); history = [];
    render(); setMsg('배우기 — 반짝이는 칸을 누르고 안내에 따라 숫자를 넣어 보세요.');
    stats(); syncButtons();
  }
  function tutExit() {
    if (tutSaved) { state = tutSaved.state; history = tutSaved.history; tutSaved = null; }
    MD.hideOverlay(overlay); render(); stats(); syncButtons();
  }
  function tutRestart() { state = tutBuildState(); history = []; render(); setMsg('배우기 — 반짝이는 칸을 누르고 안내에 따라 숫자를 넣어 보세요.'); stats(); syncButtons(); }
  function tutPlayReal() { startGame(diffPref, newSeed()); }
  function tutIs(v) { return !!(state && state.tut && v); }
  function tutCell(i) { return gridEl ? gridEl.querySelector('.kk-cell[data-i="' + i + '"], .kk-clue[data-i="' + i + '"]') : null; }
  function tutNum(n) { return numpadEl ? numpadEl.querySelector('.numpad-btn[data-n="' + n + '"]') : null; }

  var tutSteps = [
    {
      tag: '단서 칸 읽기',
      what: '검은 단서 칸을 눌러 보세요. 2번째 줄 왼쪽 검은 칸에 적힌 숫자는 그 오른쪽 칸들을 더한 합이에요.',
      why: '크로스 섬은 검은 칸의 숫자가 가로·세로 흰 칸들의 합이 되는 퍼즐이에요. 검은 칸 오른쪽 아래 숫자는 가로 합, 왼쪽 위 숫자는 세로 합이에요. 여기서는 2번째 줄 왼쪽 검은 칸의 가로 합이 3이에요.',
      targetLabel: '검은 단서 칸(2번째 줄 왼쪽)',
      phase: function () { return state.cluePick === 3 ? 2 : 1; },
      pointer: function () { return state.cluePick === 3 ? '② 이제 가로 3이 되는 칸을 채워요' : '① 검은 단서 칸을 누르세요'; },
      targets: function () { return tutCell(3); },
      allow: function (el) { return !!(el && el.closest && el.closest('.kk-clue[data-i="3"]')); },
      done: function () { return tutIs(state.cluePick === 3); },
      wrong: function () { return '지금은 반짝이는 2번째 줄 왼쪽 검은 단서 칸(가로 3)을 먼저 누르세요.'; }
    },
    {
      tag: '유일한 조합 찾기',
      what: '2번째 줄 가운데 흰 칸을 누르고 숫자 1을 넣으세요.',
      why: '가로 합이 3이고 칸이 2개면 1+2만 가능해요(1+1은 같은 숫자를 두 번 쓸 수 없어서 안 돼요). 그런데 세로 합이 4라서 이 칸에는 1이나 3만 들어가요. 두 조건을 함께 보면 이 칸은 1이에요.',
      targetLabel: '흰 칸(2번째 줄 가운데) → 숫자 1',
      phase: function () { return state.selected === 4 ? 2 : 1; },
      pointer: function () { return state.selected === 4 ? '② 숫자 1을 누르세요' : '① 흰 칸을 누르세요'; },
      targets: function () { return state.selected === 4 ? tutNum(1) : tutCell(4); },
      allow: function (el) {
        if (!el || !el.closest) return false;
        if (state.selected !== 4) return !!el.closest('.kk-cell[data-i="4"]');
        return !!el.closest('.numpad-btn[data-n="1"]');
      },
      key: function (e) { return state.selected === 4 && e.key === '1'; },
      done: function () { return tutIs(state.grid[4] === 1); },
      wrong: function () {
        if (state.selected !== 4) return '지금은 반짝이는 2번째 줄 가운데 흰 칸을 먼저 누르세요.';
        return '가로 합 3, 세로 합 4를 함께 보면 이 칸은 1이에요. 반짝이는 숫자 1을 누르세요.';
      }
    },
    {
      tag: '메모 켜기',
      what: '3번째 줄 가운데 흰 칸을 누르고, 아래의 ‘메모’(연필) 단추를 눌러 메모를 켜세요.',
      why: '아직 답이 하나로 정해지지 않은 칸은 후보 숫자를 메모로 작게 적어 두면 좋아요. 이 칸은 세로 합 4라서 3이 유력하지만, 가로 합 7과 맞는지도 함께 봐야 해요.',
      targetLabel: '흰 칸(3번째 줄 가운데) → 메모 단추',
      phase: function () { return state.selected === 7 ? 2 : 1; },
      pointer: function () {
        if (state.selected !== 7) return '① 흰 칸을 누르세요';
        return state.memo ? '② 메모가 켜졌어요' : '② 메모 단추를 누르세요';
      },
      targets: function () {
        if (state.selected !== 7) return tutCell(7);
        if (!state.memo) return document.getElementById('btn-memo');
        return tutCell(7);
      },
      allow: function (el) {
        if (!el || !el.closest) return false;
        if (state.selected !== 7) return !!el.closest('.kk-cell[data-i="7"]');
        if (!state.memo) return !!el.closest('#btn-memo');
        return false;
      },
      done: function () { return tutIs(state.selected === 7 && state.memo === true); },
      wrong: function () {
        if (state.selected !== 7) return '지금은 반짝이는 3번째 줄 가운데 흰 칸을 먼저 누르세요.';
        return '이제 반짝이는 ‘메모’(연필) 단추를 누르세요.';
      }
    },
    {
      tag: '후보 적기',
      what: '메모가 켜졌어요. 이 칸에 후보 숫자 1과 3을 차례로 눌러 작게 적으세요.',
      why: '세로 합 4인 2칸은 1+3만 가능해서, 이 칸 후보는 1과 3이에요. 메모로 적어 두면 나중에 숫자를 정할 때 헷갈리지 않아요.',
      targetLabel: '숫자 1과 3',
      phase: function () { return (state.notes[7] & (1 << 0)) ? 2 : 1; },
      pointer: function () { return (state.notes[7] & (1 << 0)) ? '② 숫자 3을 누르세요' : '① 숫자 1을 누르세요'; },
      targets: function () {
        var out = [];
        if (!(state.notes[7] & (1 << 0))) out.push(tutNum(1));
        if (!(state.notes[7] & (1 << 2))) out.push(tutNum(3));
        return out;
      },
      allow: function (el) {
        if (!el || !el.closest) return false;
        if (!state.memo) return false;
        return !!(el.closest('.numpad-btn[data-n="1"]') || el.closest('.numpad-btn[data-n="3"]'));
      },
      key: function (e) { if (state.selected !== 7 || !state.memo) return false; return e.key === '1' || e.key === '3'; },
      done: function () { return tutIs((state.notes[7] & ((1 << 0) | (1 << 2))) === ((1 << 0) | (1 << 2))); },
      wrong: function () {
        if (!state.memo) return '메모가 꺼졌어요. 반짝이는 ‘메모’(연필) 단추를 누르세요.';
        return '메모 모드에서 이 칸의 후보 숫자 1과 3을 차례로 누르세요.';
      },
      onDone: function () { state.memo = false; syncButtons(); render(); }
    },
    {
      tag: '교차점으로 확정',
      what: '이제 메모를 끄고, 3번째 줄 가운데 칸에 3을 넣으세요. 가로 합 7과 세로 합 4가 모두 3을 가리켜요.',
      why: '세로 합 4는 1+3만 가능하고, 가로 합 7은 3+4만 가능해요. 두 구간이 겹치는 이 칸에 들어갈 수 있는 숫자는 3 하나뿐이에요.',
      targetLabel: '흰 칸(3번째 줄 가운데) → 숫자 3',
      phase: function () { return state.selected === 7 ? 2 : 1; },
      pointer: function () { return state.selected === 7 ? '② 숫자 3을 누르세요' : '① 흰 칸을 누르세요'; },
      targets: function () { return state.selected === 7 ? tutNum(3) : tutCell(7); },
      allow: function (el) {
        if (!el || !el.closest) return false;
        if (state.selected !== 7) return !!el.closest('.kk-cell[data-i="7"]');
        return !!el.closest('.numpad-btn[data-n="3"]');
      },
      key: function (e) { return state.selected === 7 && e.key === '3'; },
      done: function () { return tutIs(state.grid[7] === 3); },
      wrong: function () {
        if (state.selected !== 7) return '지금은 반짝이는 3번째 줄 가운데 흰 칸을 먼저 누르세요.';
        return '가로 합 7과 세로 합 4가 함께 가리키는 숫자는 3이에요. 반짝이는 숫자 3을 누르세요.';
      }
    },
    { final: true, doneText: '단서 칸 읽기, 유일한 조합 찾기, 메모로 후보 적기, 교차점으로 숫자 확정까지 해 봤어요. 이제 실전 크로스 섬에 도전해 보세요!' }
  ];

  MD.tutorial.register({
    game: 'kakuro', steps: tutSteps,
    mount: function () { return gridEl; },
    enter: tutEnter, exit: tutExit, restart: tutRestart, playReal: tutPlayReal
  });
  var btnLearn = document.getElementById('btn-learn');
  if (btnLearn) btnLearn.addEventListener('click', function () { MD.tutorial.toggle(); });

  if (/[?&]test=1\b/.test(window.location.search)) {
    window.__mdTest = {
      state: function () { return state; },
      hint: function () { return computeHint(); },
      showHint: showHint,
      input: function (d) { inputNumber(d); },
      select: function (i) { state.selected = i; render(); },
      win: function () { if (state && !state.won) win(); },
      saved: function () { return MD.get(SAVE_KEY, null); },
      sceneState: function () { return serializeSave(); },
      replaySame: function () { replaySame(); },
      restoreSave: function (sv) { return restoreFromSave(sv); },
      logic: function () { return logicState(state); },
      applyHint: applyHint,
      solve: function () { for (var i = 0; i < state.grid.length; i++) if (!state.black[i]) { state.selected = i; inputNumber(state.sol[i]); } },
      dailyIdx: function (dk) { return dailyPuzzleIdx(dk || MD.dateKey()); },
    };
  }
})();
