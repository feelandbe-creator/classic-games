// =========================================================================
// Hey, My Brain! — 스도쿠 (Sudoku)
// 쉬움 / 보통 / 어려움 + 오늘의 퍼즐(결정론적 시드 · 유일해 보장)
// 메모(연필) 모드 · 숫자 하이라이트 · 실수 체크 · Undo · 타이머 · 키보드 입력
// =========================================================================
(function () {
  'use strict';
  var MD = window.MD;
  if (!MD) return;

  var gridEl = document.getElementById('sudokuGrid');
  var numpadEl = document.getElementById('numpad');
  var overlay = document.getElementById('overlay');
  var elMsg = document.getElementById('status-msg');
  var elLevel = document.getElementById('stat-level');
  var elTime = document.getElementById('stat-time');
  var elMistakes = document.getElementById('stat-mistakes');
  var elFilled = document.getElementById('stat-filled');
  var elWins = document.getElementById('stat-wins');
  var btnMemo = document.getElementById('btn-memo');
  var btnMistake = document.getElementById('btn-mistake');
  var btnUndo = document.getElementById('btn-undo');
  var btnNew = document.getElementById('btn-new');
  var btnDaily = document.getElementById('btn-daily');
  var btnErase = document.getElementById('btn-erase');
  var btnEasy = document.getElementById('btn-easy');
  var btnMed = document.getElementById('btn-medium');
  var btnHard = document.getElementById('btn-hard');
  var btnHint = document.getElementById('btn-hint');

  var DIFFS = {
    easy: { name: '쉬움', clues: 40 },
    medium: { name: '보통', clues: 32 },
    hard: { name: '어려움', clues: 27 },
    daily: { name: '오늘의 퍼즐', clues: 32 }
  };
  var POP = new Uint8Array(512);
  for (var pi = 0; pi < 512; pi++) { var x = pi, cnt = 0; while (x) { cnt += x & 1; x >>= 1; } POP[pi] = cnt; }

  var PEERS = [];
  (function () {
    for (var i = 0; i < 81; i++) {
      var r = Math.floor(i / 9), c = i % 9, br = Math.floor(r / 3) * 3, bc = Math.floor(c / 3) * 3;
      var arr = [];
      for (var j = 0; j < 81; j++) {
        if (j === i) continue;
        var r2 = Math.floor(j / 9), c2 = j % 9;
        if (r2 === r || c2 === c || (Math.floor(r2 / 3) * 3 === br && Math.floor(c2 / 3) * 3 === bc)) arr.push(j);
      }
      PEERS.push(arr);
    }
  })();

  // ---------- 스도쿠 생성기 (결정론적 · 유일해 검증) ----------
  function boxOf(i) { var r = Math.floor(i / 9), c = i % 9; return Math.floor(r / 3) * 3 + Math.floor(c / 3); }

  function countSolutions(puzzle, limit) {
    var rows = new Int32Array(9), cols = new Int32Array(9), boxes = new Int32Array(9);
    var work = puzzle.slice();
    for (var i = 0; i < 81; i++) {
      var v = work[i];
      if (v) {
        var bit = 1 << (v - 1);
        rows[Math.floor(i / 9)] |= bit; cols[i % 9] |= bit; boxes[boxOf(i)] |= bit;
      }
    }
    var count = 0;
    function bt() {
      if (count >= limit) return;
      var best = -1, bestMask = 0, bestCnt = 10;
      for (var i2 = 0; i2 < 81; i2++) {
        if (work[i2] !== 0) continue;
        var r = Math.floor(i2 / 9), c = i2 % 9, b = boxOf(i2);
        var free = (~(rows[r] | cols[c] | boxes[b])) & 0x1FF;
        var n = POP[free];
        if (n === 0) return;
        if (n < bestCnt) { bestCnt = n; best = i2; bestMask = free; if (n === 1) break; }
      }
      if (best === -1) { count++; return; }
      var r3 = Math.floor(best / 9), c3 = best % 9, b3 = boxOf(best);
      for (var d = 1; d <= 9; d++) {
        var bit2 = 1 << (d - 1);
        if (!(bestMask & bit2)) continue;
        work[best] = d; rows[r3] |= bit2; cols[c3] |= bit2; boxes[b3] |= bit2;
        bt();
        work[best] = 0; rows[r3] &= ~bit2; cols[c3] &= ~bit2; boxes[b3] &= ~bit2;
        if (count >= limit) return;
      }
    }
    bt();
    return count;
  }

  function fillSolution(rng) {
    var grid = new Array(81).fill(0);
    var rows = new Int32Array(9), cols = new Int32Array(9), boxes = new Int32Array(9);
    var cands = [1, 2, 3, 4, 5, 6, 7, 8, 9];
    function bt() {
      var best = -1, bestMask = 0, bestCnt = 10;
      for (var i = 0; i < 81; i++) {
        if (grid[i] !== 0) continue;
        var r = Math.floor(i / 9), c = i % 9, b = boxOf(i);
        var free = (~(rows[r] | cols[c] | boxes[b])) & 0x1FF;
        var n = POP[free];
        if (n === 0) return false;
        if (n < bestCnt) { bestCnt = n; best = i; bestMask = free; if (n === 1) break; }
      }
      if (best === -1) return true;
      var r2 = Math.floor(best / 9), c2 = best % 9, b2 = boxOf(best);
      var list = [];
      for (var d = 1; d <= 9; d++) if (bestMask & (1 << (d - 1))) list.push(d);
      MD.shuffle(list, rng);
      for (var k = 0; k < list.length; k++) {
        var val = list[k], bit = 1 << (val - 1);
        grid[best] = val; rows[r2] |= bit; cols[c2] |= bit; boxes[b2] |= bit;
        if (bt()) return true;
        grid[best] = 0; rows[r2] &= ~bit; cols[c2] &= ~bit; boxes[b2] &= ~bit;
      }
      return false;
    }
    bt();
    return grid;
  }

  function generatePuzzle(seed, targetClues) {
    var rng = MD.mulberry32(seed >>> 0);
    var solution = fillSolution(rng);
    var puzzle = solution.slice();
    var order = [];
    for (var i = 0; i < 81; i++) order.push(i);
    MD.shuffle(order, rng);
    var clues = 81;
    for (var k = 0; k < order.length && clues > targetClues; k++) {
      var idx = order[k];
      if (puzzle[idx] === 0) continue;
      var mirror = 80 - idx;
      var backup = puzzle[idx];
      var mBackup = puzzle[mirror];
      var removedMirror = false;
      puzzle[idx] = 0;
      if (mirror !== idx && puzzle[mirror] !== 0) { puzzle[mirror] = 0; removedMirror = true; }
      if (countSolutions(puzzle, 2) !== 1) {
        puzzle[idx] = backup;
        if (removedMirror) puzzle[mirror] = mBackup;
      } else {
        clues -= removedMirror ? 2 : 1;
      }
    }
    return { puzzle: puzzle, solution: solution, clues: clues };
  }

  // ---------- 상태 ----------
  var state = null;
  var history = [];
  var diffPref = ['easy', 'medium', 'hard'].indexOf(MD.get('sudoku:diff', 'easy')) !== -1 ? MD.get('sudoku:diff', 'easy') : 'easy';
  var tickTimer = null;
  var SAVE_KEY = 'sudoku:save';

  function startGame(mode, seed, dKey) {
    var diff = DIFFS[mode] ? mode : 'easy';
    var isDaily = diff === 'daily';
    var target = DIFFS[diff].clues;
    var gen = generatePuzzle(seed >>> 0, target);
    state = {
      mode: diff, daily: isDaily, dailyKey: isDaily ? (dKey || MD.dateKey()) : null, seed: seed >>> 0,
      puzzle: gen.puzzle, solution: gen.solution, grid: gen.puzzle.slice(),
      notes: new Array(81).fill(0), wrong: new Array(81).fill(false),
      selected: -1, memo: false, mistakeCheck: true, mistakes: 0,
      moves: 0, elapsed: 0, won: false, _t0: null, hint: null, digitDone: {}, lastDigitFx: null
    };
    history = [];
    MD.clearEnded();
    MD.hideOverlay(overlay);
    render();
    setMsg('칸을 선택하고 숫자를 누르거나 키보드로 입력하세요. 메모(연필) 모드로 후보 숫자를 적을 수 있습니다.');
    stats();
    syncButtons();
    persistSave();
  }

  // ---------- 자동 저장·복원 (localStorage · 매 입력 즉시) ----------
  //  · 숫자 입력 · 메모 · 지우기 · 경과 시간 · 실수 횟수 · 난이도/오늘의 도전 여부를 저장
  //  · 새 게임을 시작할 때만 덮어쓰고, 완성(승리)하면 진행 저장을 정리한다.
  function serializeSave() {
    if (!state) return null;
    return {
      v: 1, mode: state.mode, daily: !!state.daily, dailyKey: state.dailyKey || null, seed: state.seed >>> 0,
      puzzle: state.puzzle.slice(), solution: state.solution.slice(), grid: state.grid.slice(),
      notes: state.notes.slice(), wrong: state.wrong.slice(),
      mistakes: state.mistakes, moves: state.moves, elapsed: Math.round(getElapsed() * 10) / 10,
      memo: !!state.memo, mistakeCheck: state.mistakeCheck !== false, digitDone: state.digitDone || {},
      hist: history.slice(-40), savedAt: Date.now()
    };
  }
  function progressInfo() {
    if (!state || state.won) return null;
    var filled = 0;
    for (var i = 0; i < 81; i++) if (state.grid[i]) filled++;
    var label = state.daily ? ((state.dailyKey && state.dailyKey !== MD.dateKey()) ? MD.dateLabel(state.dailyKey) + ' 퍼즐' : '오늘의 퍼즐') : DIFFS[state.mode].name;
    return { title: '스도쿠', note: label + ' · ' + filled + ' / 81칸 · ' + MD.fmtTime(getElapsed()), state: null };
  }
  function persistSave() {
    if (MD.tutorial && MD.tutorial.active()) return; // 배우기 중에는 자동 저장을 건드리지 않습니다(격리)
    if (!state) return;
    if (state.won) { clearSave(); return; }
    try { window.localStorage.setItem('md:' + SAVE_KEY, JSON.stringify(serializeSave())); } catch (e) { /* 저장 불가 환경 무시 */ }
    MD.saveProgressNow('sudoku', progressInfo());
  }
  function clearSave() {
    try { window.localStorage.removeItem('md:' + SAVE_KEY); } catch (e) { /* noop */ }
    MD.clearProgress('sudoku');
  }
  function restoreFromSave(sv) {
    if (!sv || typeof sv !== 'object' || sv.won) return false;
    if (!Array.isArray(sv.puzzle) || sv.puzzle.length !== 81 || !Array.isArray(sv.solution) || sv.solution.length !== 81 || !Array.isArray(sv.grid) || sv.grid.length !== 81) return false;
    var mode = DIFFS[sv.mode] ? sv.mode : 'easy';
    var notes = (Array.isArray(sv.notes) && sv.notes.length === 81) ? sv.notes.map(function (x) { return x >>> 0; }) : new Array(81).fill(0);
    var wrong = (Array.isArray(sv.wrong) && sv.wrong.length === 81) ? sv.wrong.map(function (x) { return !!x; }) : new Array(81).fill(false);
    var grid = sv.grid.map(function (x) { return x || 0; });
    var puzzle = sv.puzzle.map(function (x) { return x || 0; });
    var solution = sv.solution.map(function (x) { return x || 0; });
    state = {
      mode: mode, daily: !!sv.daily, dailyKey: sv.daily ? (sv.dailyKey || null) : null, seed: sv.seed >>> 0,
      puzzle: puzzle, solution: solution, grid: grid, notes: notes, wrong: wrong,
      selected: -1, memo: !!sv.memo, mistakeCheck: sv.mistakeCheck !== false,
      mistakes: sv.mistakes || 0, moves: sv.moves || 0, elapsed: (typeof sv.elapsed === 'number' && sv.elapsed >= 0) ? sv.elapsed : 0,
      won: false, _t0: (sv.elapsed > 0 ? Date.now() : null), hint: null,
      digitDone: (sv.digitDone && typeof sv.digitDone === 'object') ? sv.digitDone : {}, lastDigitFx: null
    };
    history = Array.isArray(sv.hist) ? sv.hist.slice() : [];
    MD.clearEnded();
    MD.hideOverlay(overlay);
    render();
    setMsg('이어서 풀기 — 자동 저장해 둔 퍼즐을 불러왔습니다. 입력·메모·실수 횟수·경과 시간·되돌리기 기록이 그대로 복원되었습니다.');
    stats(); syncButtons();
    return true;
  }

  function getElapsed() { return state ? state.elapsed + (state._t0 ? (Date.now() - state._t0) / 1000 : 0) : 0; }
  function startTimer() { if (!state._t0 && !state.won) state._t0 = Date.now(); }
  function stopTimer() { state.elapsed = getElapsed(); state._t0 = null; }

  function snapshot() {
    return JSON.stringify({
      grid: state.grid, notes: state.notes, wrong: state.wrong,
      mistakes: state.mistakes, moves: state.moves, elapsed: getElapsed()
    });
  }
  function restore(snap) {
    var s = JSON.parse(snap);
    state.grid = s.grid; state.notes = s.notes; state.wrong = s.wrong;
    state.mistakes = s.mistakes; state.moves = s.moves; state.elapsed = s.elapsed;
    state._t0 = (s.elapsed > 0 ? Date.now() : null);
    state.won = false;
  }

  function isGiven(i) { return state.puzzle[i] !== 0; }

  // ---------- 숫자 1~9 완성(9칸 · 남은 개수 0) 피드백 (2026-12-24e) ----------
  //  · 정답으로 9칸을 모두 채운 순간 단 한 번만 — 지웠다 다시 채워도 반복하지 않습니다(state.digitDone).
  function checkDigitComplete(n) {
    if (!state) return 0;
    if (!state.digitDone) state.digitDone = {};
    if (state.digitDone[n]) return 0;
    var placed = 0;
    for (var i = 0; i < 81; i++) {
      if (state.grid[i] !== n) continue;
      if (state.solution[i] !== n) return 0; // 잘못 놓인 n이 섞여 있으면 완성이 아님
      placed++;
    }
    if (placed !== 9) return 0;
    state.digitDone[n] = true;
    return n;
  }
  function digitCompleteFx(n, lastIdx) {
    // ① 보드 위 해당 숫자 9칸 + 숫자 패드 버튼에 짧은 완료 반짝임/파동 (칸마다 살짝 시차)
    var k = 0;
    for (var i = 0; i < 81; i++) {
      if (state.grid[i] !== n) continue;
      var el = gridEl.querySelector('.s-cell[data-i="' + i + '"]');
      if (!el) continue;
      (function (node, order) {
        node.classList.remove('digit-done');
        void node.offsetWidth;
        node.style.setProperty('--done-delay', (order * 40) + 'ms');
        node.classList.add('digit-done');
        setTimeout(function () { node.classList.remove('digit-done'); node.style.removeProperty('--done-delay'); }, 1000 + order * 40);
      })(el, k++);
    }
    var btn = numpadEl ? numpadEl.querySelector('[data-n="' + n + '"]') : null;
    if (btn) {
      btn.classList.remove('digit-done');
      void btn.offsetWidth;
      btn.classList.add('digit-done');
      setTimeout(function () { btn.classList.remove('digit-done'); }, 1100);
    }
    // ② 상승 콤보 완료 음 + 미세 진동 (연달아 완성하면 음정이 한 단계씩 더 올라갑니다: 첫 완성 솔 → 라 → 높은 도…)
    var streak = MD.nextChain ? MD.nextChain('sudoku-digit', 6000) : 1;
    var level = Math.min(10, 3 + streak);
    if (MD.playComboSound) MD.playComboSound(level);
    if (MD.vibrate) MD.vibrate(14);
    // ③ ‘숫자 N 완성!’ 작은 플로팅 배지
    var cellEl = (lastIdx != null) ? gridEl.querySelector('.s-cell[data-i="' + lastIdx + '"]') : null;
    var ctr = (MD.centerOfEl ? (MD.centerOfEl(cellEl) || MD.centerOfEl(gridEl)) : null);
    if (MD.floatBadge) MD.floatBadge('숫자 ' + n + ' 완성!', ctr && ctr.x, ctr && ctr.y, { chain: 2, icon: 'sparkle', ttl: 1400 });
    var note = MD.comboNote ? MD.comboNote(level) : null;
    state.lastDigitFx = { n: n, streak: streak, level: level, freq: note ? note.freq : 0, at: Date.now() };
  }

  function inputNumber(n) {
    if (!state || state.won) return;
    if (!hintExecuting && MD.hintStep && MD.hintStep() > 0) MD.cancelHintFlow();
    state.hint = null;
    var i = state.selected;
    if (i < 0) { MD.toast('먼저 숫자를 넣을 칸을 선택하세요.'); return; }
    if (isGiven(i)) { MD.toast('처음에 주어진 숫자는 바꿀 수 없습니다.'); return; }
    var bit = 1 << (n - 1);
    if (state.memo) {
      if (state.grid[i] !== 0) return;
      history.push(snapshot());
      state.notes[i] ^= bit;
      state.moves++; startTimer();
      render();
      persistSave();
      return;
    }
    history.push(snapshot());
    if (state.grid[i] === n) {
      state.grid[i] = 0; state.wrong[i] = false;
    } else {
      state.grid[i] = n;
      state.notes[i] = 0;
      var p = PEERS[i];
      for (var k = 0; k < p.length; k++) state.notes[p[k]] &= ~bit;
      if (state.mistakeCheck && n !== state.solution[i]) {
        state.wrong[i] = true;
        state.mistakes++;
        setMsg('실수! ' + n + MD.josa(String(n), '은') + ' 이 칸의 정답이 아닙니다. (실수 ' + state.mistakes + '회)');
      } else {
        state.wrong[i] = false;
        setMsg('숫자 ' + n + MD.josa(String(n), '을') + ' 입력했습니다.');
      }
    }
    state.moves++; startTimer();
    var completedDigit = (!state.wrong[i] && state.grid[i] === n) ? checkDigitComplete(n) : 0;
    if (isSolved()) { win(); return; }
    render(); stats();
    if (completedDigit) digitCompleteFx(completedDigit, i);
    persistSave();
  }

  function eraseCell() {
    if (!state || state.won) return;
    if (!hintExecuting && MD.hintStep && MD.hintStep() > 0) MD.cancelHintFlow();
    state.hint = null;
    var i = state.selected;
    if (i < 0) return;
    if (isGiven(i)) { MD.toast('처음에 주어진 숫자는 지울 수 없습니다.'); return; }
    if (state.grid[i] === 0 && state.notes[i] === 0) return;
    history.push(snapshot());
    state.grid[i] = 0; state.notes[i] = 0; state.wrong[i] = false;
    state.moves++;
    render();
    persistSave();
  }

  function undo() {
    if (!state) return;
    if (MD.hintStep && MD.hintStep() > 0) MD.cancelHintFlow();
    state.hint = null;
    if (!history.length) { MD.toast('되돌릴 수 있는 입력이 없습니다.'); return; }
    restore(history.pop());
    MD.hideOverlay(overlay);
    render(); stats();
    setMsg('마지막 입력을 되돌렸습니다.');
    persistSave();
  }

  function isSolved() {
    for (var i = 0; i < 81; i++) if (state.grid[i] !== state.solution[i]) return false;
    return true;
  }

  function win() {
    stopTimer();
    state.won = true; state.selected = -1;
    clearSave();
    render(); stats();
    var wonState = state;
    var t = Math.round(state.elapsed);
    var levelName = DIFFS[state.mode].name;
    var winInfo = MD.recordWin('sudoku', { time: t, mode: state.daily ? 'daily' : state.mode, daily: state.daily, dateKey: state.dailyKey || undefined, label: '스도쿠 · ' + levelName + (state.daily ? '' : ' (' + state.mode + ')'), noHint: !state.hintUsed });
    MD.markClearedSeed('sudoku', state.seed);
    var st = MD.getStats().sudoku;
    var bestKey = state.daily ? 'daily' : state.mode;
    var best = MD.bestSummary(winInfo);
    setMsg('축하합니다! 스도쿠를 완성했습니다 — ' + MD.fmtTime(t) + ' · 실수 ' + state.mistakes + '회');
    var showModal = function () {
      if (!state || state !== wonState || !state.won) return;
      MD.showOverlay(overlay, {
        icon: 'sparkle', title: '스도쿠 완성!',
        text: (state.daily ? MD.dailyTag(state.dailyKey) + ' 퍼즐' : levelName + ' 퍼즐') + '을 모두 채웠습니다.',
        best: best,
        stats: [
          { label: '시간', value: MD.fmtTime(t) },
          { label: '난이도', value: levelName },
          { label: '실수', value: state.mistakes + '회' },
          { label: '이 난이도 최고', value: MD.fmtTime(st.bestTime ? st.bestTime[bestKey] : null) }
        ],
        buttons: MD.endModalButtons(overlay, {
          onNew: function () { startGame(diffPref, newSeed()); },
          onReplay: function () { replaySame(); },
          extra: (function () {
            var ex = [];
            if (state.daily) ex.push({ label: '📤 결과 공유', cls: '', onClick: function () {
              MD.shareDaily({ game: 'sudoku', gameName: '스도쿠', seed: state.seed, time: t, moves: state.moves, movesLabel: '입력', dateKey: state.dailyKey, extra: state.mistakes ? '실수 ' + state.mistakes + '회' : '실수 0회' });
            } });
            return ex;
          })()
        })
      });
      var wasDaily = state.daily;
      MD.markEnded({
        daily: wasDaily,
        onNew: function () { startGame(diffPref, newSeed()); },
        onReplay: function () { replaySame(); }
      });
    };
    // 콘페티가 터진 뒤 결과 모달
    MD.celebrate({ cascade: false, onDone: showModal });
  }

  function newSeed() {
    // 20261225c · 이미 완성한 퍼즐 시드와 겹치지 않는 새 시드
    for (var i = 0; i < 40; i++) { var s = (Math.floor(Math.random() * 0xFFFFFFFF) >>> 0); if (s !== 0 && !MD.seedWasCleared('sudoku', s)) return s; }
    return (Math.floor(Math.random() * 0xFFFFFFFF) >>> 0);
  }
  // '이 게임 한 번 더' — 방금 끝낸 퍼즐과 같은 시드·난이도(오늘의 퍼즐 포함)로 처음부터 다시 풀기
  function replaySame() {
    if (!state) return;
    var md = state.mode, sd = state.seed, dk = state.dailyKey || null;
    startGame(md, sd, dk);
  }
  function startDaily(dKey) {
    var dk = (typeof dKey === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(dKey)) ? dKey : MD.dateKey();
    startGame('daily', MD.dailySeedInt('sudoku', dk), dk);
  }

  // ---------- 렌더링 ----------
  function conflicts() {
    var bad = {};
    var rows = {}, cols = {}, boxes = {};
    for (var i = 0; i < 81; i++) {
      var v = state.grid[i];
      if (!v) continue;
      var r = Math.floor(i / 9), c = i % 9, b = boxOf(i);
      var keys = ['r' + r + ':' + v, 'c' + c + ':' + v, 'b' + b + ':' + v];
      for (var k = 0; k < keys.length; k++) {
        if (!rows[keys[k]]) rows[keys[k]] = [];
        rows[keys[k]].push(i);
      }
    }
    for (var key in rows) {
      if (rows[key].length > 1) rows[key].forEach(function (idx) { bad[idx] = true; });
    }
    return bad;
  }

  function render() {
    if (!state) return;
    var sel = state.selected;
    var selVal = 0;
    if (sel >= 0) selVal = state.grid[sel] || state.puzzle[sel] || 0;
    var selRow = sel >= 0 ? Math.floor(sel / 9) : -1, selCol = sel >= 0 ? sel % 9 : -1, selBox = sel >= 0 ? boxOf(sel) : -1;
    var bad = conflicts();
    var html = '';
    for (var i = 0; i < 81; i++) {
      var r = Math.floor(i / 9), c = i % 9, b = boxOf(i);
      var cls = ['s-cell'];
      if (c % 3 === 2 && c !== 8) cls.push('b-right');
      if (r % 3 === 2 && r !== 8) cls.push('b-bottom');
      if (c === 8) cls.push('no-right');
      if (r === 8) cls.push('no-bottom');
      var val = state.grid[i];
      var given = isGiven(i);
      if (given) cls.push('given');
      else if (val) cls.push('user');
      if (state.mistakeCheck && state.wrong[i]) cls.push('wrong');
      if (i === sel) cls.push('sel');
      else if (sel >= 0) {
        if (r === selRow || c === selCol || b === selBox) cls.push('peer');
        if (selVal && (val || (given ? state.puzzle[i] : 0)) === selVal) cls.push('same');
      }
      if (state.hint && state.hint.i === i) cls.push('hint');
      if (bad[i] && !state.wrong[i]) cls.push('conflict');
      var content = '';
      if (val) content = '<span class="sv">' + val + '</span>';
      else if (state.notes[i]) {
        var notes = state.notes[i];
        content = '<span class="s-notes">';
        for (var n = 1; n <= 9; n++) content += '<span class="' + ((notes & (1 << (n - 1))) ? 'on' : '') + '">' + ((notes & (1 << (n - 1))) ? n : '') + '</span>';
        content += '</span>';
      }
      var aria = '행 ' + (r + 1) + ' 열 ' + (c + 1) + ', ' + (given ? '주어진 숫자 ' + state.puzzle[i] : val ? '입력한 숫자 ' + val : state.notes[i] ? '메모 있음' : '빈칸');
      html += '<button type="button" class="' + cls.join(' ') + '" data-i="' + i + '" aria-label="' + aria + '"' + (i === sel ? ' aria-pressed="true"' : '') + '>' + content + '</button>';
    }
    gridEl.innerHTML = html;
    // 숫자 패드 남은 개수
    if (numpadEl) {
      var counts = [0, 0, 0, 0, 0, 0, 0, 0, 0, 0];
      for (var k = 0; k < 81; k++) if (state.grid[k]) counts[state.grid[k]]++;
      for (var num = 1; num <= 9; num++) {
        var btn = numpadEl.querySelector('[data-n="' + num + '"]');
        if (!btn) continue;
        var left = Math.max(0, 9 - counts[num]);
        var small = btn.querySelector('small');
        if (small) small.textContent = left === 0 ? '완료' : '남은 ' + left;
        btn.classList.toggle('done', left === 0);
        btn.classList.toggle('memo-on', state.memo);
      }
    }
    stats();
    syncButtons();
    scheduleFit();
  }

  // ---------- 한 화면 맞춤: 남는 높이에 맞춰 보드 폭(--s-board-max)을 조정 ----------
  //  · 데스크톱: 보드(왼쪽)가 첫 화면 높이를 넘지 않게, 숫자 패드는 오른쪽 2컬럼으로 나란히.
  //  · 모바일: 상단 툴바 + 9×9 보드 + 1~9 숫자 패드 + 메모/지우기 토글이 엄지 조작 바 위 한 화면에 들어오게.
  var fitRaf = 0;
  function fitLayout() {
    var layout = document.querySelector('.sudoku-layout');
    var card = layout ? layout.querySelector('.sudoku-board-card') : null;
    if (!layout || !card || !gridEl) return;
    layout.style.removeProperty('--s-board-max');
    var vw = window.innerWidth || document.documentElement.clientWidth || 390;
    var vh = window.innerHeight || document.documentElement.clientHeight || 844;
    var mobile = vw <= 720;
    var land = false;
    try { land = !!(window.matchMedia && window.matchMedia('(orientation: landscape) and (max-height: 540px)').matches); } catch (e) {}
    var stacked = mobile && !land; // 세로 모바일만 보드 아래에 숫자 패드가 쏐입니다(가로는 오른쪽 컴팩트 패드).
    var cs = window.getComputedStyle(card);
    var chromeH = (parseFloat(cs.paddingTop) || 0) + (parseFloat(cs.paddingBottom) || 0)
      + (parseFloat(cs.borderTopWidth) || 0) + (parseFloat(cs.borderBottomWidth) || 0);
    var chromeW = (parseFloat(cs.paddingLeft) || 0) + (parseFloat(cs.paddingRight) || 0)
      + (parseFloat(cs.borderLeftWidth) || 0) + (parseFloat(cs.borderRightWidth) || 0);
    var topDoc = card.getBoundingClientRect().top + (window.pageYOffset || document.documentElement.scrollTop || 0);
    var tb = document.getElementById('thumbBar');
    var tbH = 0;
    if (mobile && tb && window.getComputedStyle(tb).display !== 'none') {
      var tbr = tb.getBoundingClientRect();
      if (tbr.height > 0) tbH = tbr.height;
    }
    var side = layout.querySelector('.sudoku-side');
    var panel = side ? side.querySelector('.sudoku-panel') : null;
    var panelH = panel ? panel.offsetHeight : 0;
    var gap = parseFloat(window.getComputedStyle(layout).rowGap) || (mobile ? 6 : 18);
    var availW = layout.clientWidth;
    var limitBottom = vh - tbH - 4;
    var maxGridH = limitBottom - topDoc - chromeH - (stacked ? gap + panelH : 0);
    var maxGridW = availW - chromeW - (land ? 270 : 0);
    var gridMax = Math.floor(Math.min(maxGridW, maxGridH));
    // 너무 작아지면 숫자를 누르기 어려우므로 칸 28px 이상은 유지합니다.
    if (gridMax < 252) gridMax = 252;
    if (gridMax > 494) gridMax = 494; // 기본 최대(보드 520 - 여백)
    layout.style.setProperty('--s-board-max', (gridMax + chromeW) + 'px');
  }
  function scheduleFit() {
    if (fitRaf) return;
    fitRaf = (window.requestAnimationFrame || function (fn) { return setTimeout(fn, 16); })(function () {
      fitRaf = 0;
      fitLayout();
    });
  }

  var TICK = null;
  function stats() {
    if (!state) return;
    if (elLevel) elLevel.textContent = (state.daily && state.dailyKey && state.dailyKey !== MD.dateKey()) ? MD.dateLabel(state.dailyKey) + ' 퍼즐' : DIFFS[state.mode].name;
    if (elTime) elTime.textContent = MD.fmtTime(getElapsed());
    if (elMistakes) elMistakes.textContent = state.mistakes + '회';
    if (elFilled) {
      var filled = 0;
      for (var i = 0; i < 81; i++) if (state.grid[i]) filled++;
      elFilled.textContent = filled + ' / 81';
    }
    if (elWins) elWins.textContent = (MD.getStats().sudoku.wins || 0) + '승';
  }
  function setMsg(t) { if (elMsg) elMsg.textContent = t; }
  function syncButtons() {
    if (btnMemo) btnMemo.setAttribute('aria-pressed', state && state.memo ? 'true' : 'false');
    if (btnMistake) btnMistake.setAttribute('aria-pressed', state && state.mistakeCheck ? 'true' : 'false');
    if (btnEasy) btnEasy.setAttribute('aria-pressed', state && state.mode === 'easy' ? 'true' : 'false');
    if (btnMed) btnMed.setAttribute('aria-pressed', state && state.mode === 'medium' ? 'true' : 'false');
    if (btnHard) btnHard.setAttribute('aria-pressed', state && state.mode === 'hard' ? 'true' : 'false');
    if (btnDaily) btnDaily.setAttribute('aria-pressed', state && state.mode === 'daily' ? 'true' : 'false');
    if (btnUndo) btnUndo.disabled = !history.length;
  }

  function toggleMemo() {
    if (!state) return;
    state.memo = !state.memo;
    render();
    setMsg(state.memo ? '메모(연필) 모드가 켜졌습니다. 후보 숫자를 작게 적을 수 있습니다.' : '메모 모드가 꺼졌습니다. 이제 칸에 정답 숫자를 입력합니다.');
  }
  function toggleMistake() {
    if (!state) return;
    state.mistakeCheck = !state.mistakeCheck;
    for (var i = 0; i < 81; i++) {
      if (!isGiven(i) && state.grid[i] !== 0) state.wrong[i] = state.mistakeCheck && state.grid[i] !== state.solution[i];
    }
    render();
    setMsg(state.mistakeCheck ? '실수 체크가 켜졌습니다. 틀린 숫자는 빨간색으로 표시되고 실수 횟수가 올라갑니다.' : '실수 체크가 꺼졌습니다. 자유롭게 숫자를 시험해 볼 수 있습니다.');
  }

  // ---------- 이유까지 알려주는 전략 힌트 ----------
  function bitDigit(bit) { var d = 1; while (d <= 9) { if (bit & (1 << (d - 1))) return d; d++; } return 0; }
  function computeHint() {
    if (!state || state.won) return null;
    var rows = new Int32Array(9), cols = new Int32Array(9), boxes = new Int32Array(9);
    for (var i = 0; i < 81; i++) {
      var v = state.grid[i];
      if (!v) continue;
      var bit = 1 << (v - 1);
      rows[Math.floor(i / 9)] |= bit; cols[i % 9] |= bit; boxes[boxOf(i)] |= bit;
    }
    var EMPTY = 0x1FF;
    var empties = [];
    var cand = new Int32Array(81);
    for (var j = 0; j < 81; j++) {
      if (state.grid[j] !== 0 || isGiven(j)) continue;
      var mask = (~(rows[Math.floor(j / 9)] | cols[j % 9] | boxes[boxOf(j)])) & EMPTY;
      cand[j] = mask;
      var n = POP[mask];
      if (n > 0) empties.push({ i: j, mask: mask, n: n });
    }
    // 1) 단독 후보 (naked single)
    for (var e = 0; e < empties.length; e++) {
      if (empties[e].n === 1) {
        var d = bitDigit(empties[e].mask);
        var ei = empties[e].i;
        var rc = '행 ' + (Math.floor(ei / 9) + 1) + ', 열 ' + (ei % 9 + 1);
        return { i: ei, num: d, kind: 'naked',
          where: rc + ' 칸(3×3 박스 포함)을 보세요 — 이 칸에 들어갈 수 있는 숫자가 하나뿐입니다.',
          why: '같은 행·열·3×3 박스에 이미 8가지 숫자가 채워져 있어, 남은 숫자는 ' + d + ' 하나뿐이에요. (단독 후보)',
          answer: '이 칸에 ' + d + MD.josa(String(d), '을') + ' 넣으면 됩니다.',
          text: '이 행과 열, 3×3 박스를 소거하면 들어갈 수 있는 숫자가 1개뿐이에요 (단독 후보). ' + d + MD.josa(String(d), '을') + ' 이 칸에 넣어 보세요.' };
      }
    }
    // 2) 숨은 단독 후보 (hidden single): 행 · 열 · 박스
    function checkUnit(cellsIdx, label) {
      for (var d2 = 1; d2 <= 9; d2++) {
        var b2 = 1 << (d2 - 1);
        var found = -1, cnt = 0;
        for (var q = 0; q < cellsIdx.length; q++) {
          var idx = cellsIdx[q];
          if (state.grid[idx] === 0 && !isGiven(idx) && (cand[idx] & b2)) { cnt++; found = idx; }
        }
        if (cnt === 1) return { i: found, num: d2, kind: 'hidden',
          where: label + MD.josa(label, '을') + ' 보세요 — ' + label + '에서 숫자 ' + d2 + MD.josa(String(d2), '이') + ' 들어갈 수 있는 칸은 이곳 하나뿐입니다.',
          why: label + '의 다른 빈칸들은 같은 줄이나 박스에 이미 ' + d2 + MD.josa(String(d2), '이') + ' 있어 들어갈 수 없어요. 그래서 숫자 ' + d2 + MD.josa(String(d2), '은') + ' 이 칸이 정답이 됩니다. (숨은 단독 후보)',
          answer: '이 칸에 ' + d2 + MD.josa(String(d2), '을') + ' 넣으면 됩니다.',
          text: label + '에서 숫자 ' + d2 + MD.josa(String(d2), '이') + ' 들어갈 수 있는 칸이 여기 하나뿐이에요 (숨은 단독 후보).' };
      }
      return null;
    }
    for (var r = 0; r < 9; r++) {
      var rowCells = []; for (var c = 0; c < 9; c++) rowCells.push(r * 9 + c);
      var hr = checkUnit(rowCells, (r + 1) + '번째 행'); if (hr) return hr;
    }
    for (var c2 = 0; c2 < 9; c2++) {
      var colCells = []; for (var r2 = 0; r2 < 9; r2++) colCells.push(r2 * 9 + c2);
      var hc = checkUnit(colCells, (c2 + 1) + '번째 열'); if (hc) return hc;
    }
    for (var b = 0; b < 9; b++) {
      var boxCells = []; var br = Math.floor(b / 3) * 3, bc = (b % 3) * 3;
      for (var rr = 0; rr < 3; rr++) for (var cc = 0; cc < 3; cc++) boxCells.push((br + rr) * 9 + bc + cc);
      var hb = checkUnit(boxCells, '3×3 박스'); if (hb) return hb;
    }
    // 3) 후보가 가장 적은 칸 안내
    if (empties.length) {
      empties.sort(function (a, b2) { return a.n - b2.n; });
      var fi = empties[0].i, fn = empties[0].n;
      return { i: fi, num: 0, kind: 'none',
        where: '후보가 ' + fn + '개로 가장 적은 이 칸(행 ' + (Math.floor(fi / 9) + 1) + ', 열 ' + (fi % 9 + 1) + ')을 보세요.',
        why: '지금은 단독 후보(숫자가 하나만 남은 칸)가 없어요. 이 칸에는 ' + fn + '가지 숫자가 들어갈 수 있습니다.',
        answer: '메모(연필)로 이 칸의 후보 숫자를 적어 두고, 다른 칸을 먼저 정리해 보세요.',
        text: '지금은 단독 후보가 없어요. 후보가 ' + fn + '개로 가장 적은 이 칸부터 메모(연필)로 후보를 적어 보세요.' };
    }
    return null;
  }
  var hintExecuting = false;
  function showHint() {
    if (!state || state.won) return;
    if (MD.hintBlocked && MD.hintBlocked()) { MD.toast('무힌트 챌린지 중에는 힌트를 쓸 수 없어요 — 챌린지를 끄면 다시 사용할 수 있어요.'); return; }
    state.hintUsed = true;
    var h = computeHint();
    if (!h) { var noMsg = '지금은 힌트로 채울 빈칸이 없어요.'; setMsg(noMsg); if (MD.hintBubble) MD.hintBubble(noMsg); return; }
    state.hint = { i: h.i, num: (h.kind === 'naked' || h.kind === 'hidden') ? h.num : 0 };
    if (h.i >= 0) state.selected = h.i;
    render();
    setMsg('힌트 1단계 · ' + h.where);
    MD.hintFlow({
      where: h.where, why: h.why, answer: h.answer,
      onStep: function (step) {
        if (!state || state.won) return;
        state.selected = h.i;
        state.hint = { i: h.i, num: (step >= 1 && h.num) ? h.num : 0 };
        render();
        if (step === 0) setMsg('힌트 1단계 · ' + h.where);
        else if (step === 1) setMsg('힌트 2단계 · ' + h.why);
        else setMsg('힌트 3단계 · ' + h.answer);
      },
      onFinal: function () {
        if (!state || state.won || !h.num) return;
        state.selected = h.i;
        hintExecuting = true;
        inputNumber(h.num);
        hintExecuting = false;
      },
      onClose: function () {
        if (state && !state.won) { state.hint = null; render(); }
      }
    });
  }

  // ---------- 입력 이벤트 ----------
  if (gridEl) gridEl.addEventListener('click', function (e) {
    var cell = e.target.closest ? e.target.closest('.s-cell') : null;
    if (!cell) return;
    if (!hintExecuting && MD.hintStep && MD.hintStep() > 0) MD.cancelHintFlow();
    state.selected = +cell.dataset.i;
    state.hint = null;
    render();
  });

  if (numpadEl) {
    var padHtml = '';
    for (var n = 1; n <= 9; n++) {
      padHtml += '<button type="button" class="numpad-btn" data-n="' + n + '" aria-label="숫자 ' + n + ' 입력"><span>' + n + '</span><small>남은 9</small></button>';
    }
    padHtml += '<button type="button" class="numpad-btn erase" data-erase="1" aria-label="지우기"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M9 4h10a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2H9l-6-8 6-8Z"/><path d="m12 9 5 6M17 9l-5 6"/></svg>지우기</button>';
    numpadEl.innerHTML = padHtml;
    numpadEl.addEventListener('click', function (e) {
      var btn = e.target.closest ? e.target.closest('.numpad-btn') : null;
      if (!btn) return;
      if (btn.dataset.erase) eraseCell();
      else inputNumber(+btn.dataset.n);
    });
  }

  if (btnMemo) btnMemo.addEventListener('click', toggleMemo);
  if (btnMistake) btnMistake.addEventListener('click', toggleMistake);
  if (btnUndo) btnUndo.addEventListener('click', undo);
  if (btnErase) btnErase.addEventListener('click', eraseCell);
  if (btnNew) btnNew.addEventListener('click', function () { startGame(diffPref, newSeed()); });
  if (btnDaily) btnDaily.addEventListener('click', startDaily);
  function setDiff(d) {
    diffPref = d; MD.set('sudoku:diff', d);
    startGame(d, newSeed());
  }
  if (btnEasy) btnEasy.addEventListener('click', function () { setDiff('easy'); });
  if (btnMed) btnMed.addEventListener('click', function () { setDiff('medium'); });
  if (btnHard) btnHard.addEventListener('click', function () { setDiff('hard'); });
  if (btnHint) btnHint.addEventListener('click', showHint);

  document.addEventListener('keydown', function (e) {
    if (!state || state.won) return;
    if (e.target && /INPUT|TEXTAREA|SELECT/.test(e.target.tagName)) return;
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'z') { e.preventDefault(); undo(); return; }
    if (e.ctrlKey || e.metaKey || e.altKey) return;
    if (e.key >= '1' && e.key <= '9') { e.preventDefault(); inputNumber(+e.key); return; }
    if (e.key === 'Backspace' || e.key === 'Delete' || e.key === '0') { e.preventDefault(); eraseCell(); return; }
    if (e.key === 'n' || e.key === 'N') { e.preventDefault(); toggleMemo(); return; }
    if (e.key.indexOf('Arrow') === 0) {
      e.preventDefault();
      var sel = state.selected;
      if (sel < 0) { state.selected = 0; render(); return; }
      var r = Math.floor(sel / 9), c = sel % 9;
      if (e.key === 'ArrowUp') r = (r + 8) % 9;
      else if (e.key === 'ArrowDown') r = (r + 1) % 9;
      else if (e.key === 'ArrowLeft') c = (c + 8) % 9;
      else if (e.key === 'ArrowRight') c = (c + 1) % 9;
      state.selected = r * 9 + c;
      render();
    }
  });

  window.addEventListener('resize', function () { scheduleFit(); });
  window.MD_LAYOUT_REFRESH = function () { fitLayout(); };
  document.addEventListener('click', function (e) {
    var t = e.target && e.target.closest ? e.target.closest('#btn-settings, #opt-bigfont') : null;
    if (t) setTimeout(scheduleFit, 60);
  });
  tickTimer = setInterval(function () { if (state && !state.won) stats(); }, 500);

  // 선택형 챌린지(2026-12-24e): 3분 타임어택 종료·새 퍼즐·이 퍼즐 다시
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

  // 오터치 방지: 입력 3회 이상 진행 중인 판에서 새 퍼즐·오늘의 퍼즐로 넘어갈 때 1회 확인
  MD.setRestartGuard(function () { return (state && !state.won && state.moves >= 3) ? state.moves : 0; });

  // 저장된 진행이 있으면 새로고침·재접속에도 그대로 복원하고, 없을 때만 오늘의 퍼즐로 시작
  var didInit = false;
  var initScene = MD.takeSceneFromQuery('sudoku');
  if (initScene) {
    var okScene = restoreFromSave(initScene.state);
    if (!okScene) startDaily();
    else MD.toast('📌 저장한 장면을 불러왔습니다 — 이어서 풀어 보세요.');
    didInit = true;
  }
  var initShare = MD.shareQuery();
  if (!didInit && initShare.has) {
    var shMode = DIFFS[initShare.mode] ? initShare.mode : (initShare.daily ? 'daily' : diffPref);
    startGame(shMode, initShare.seed, shMode === 'daily' ? (initShare.daily || MD.dateKey()) : null);
    MD.toast('🔗 공유된 문제로 시작했습니다 — 같은 퍼즐에 도전해 보세요.');
    didInit = true;
  }
  if (!didInit) {
    var savedGame = MD.get(SAVE_KEY, null);
    var restoredSaved = false;
    if (savedGame && !savedGame.won) restoredSaved = restoreFromSave(savedGame);
    if (restoredSaved) {
      MD.toast('↩ 저장해 둔 퍼즐을 이어서 엽니다.');
    } else {
      var initDaily = MD.dailyFromQuery();
      if (initDaily && initDaily !== MD.dateKey()) {
        startDaily(initDaily);
        MD.toast('📅 ' + MD.dateLabel(initDaily) + ' 퍼즐 — 그날의 공용 퍼즐을 불러왔습니다.');
      } else {
        var sdToday = MD.dailySeedInt('sudoku');
        if (!MD.isDailyDone('sudoku') && !MD.seedWasCleared('sudoku', sdToday)) {
          startDaily();
        } else {
          // 20261225c · 오늘의 퍼즐을 이미 완성했으면 같은 퍼즐을 다시 열지 않고 새 퍼즐을 시작합니다.
          startGame(diffPref, newSeed());
          MD.toast('오늘의 퍼즐을 이미 완성했어요 — 새 퍼즐을 시작합니다.');
        }
      }
    }
  }

  // 장면 저장 · 공유 링크 제공자 + 페이지를 떠날 때 경과 시간까지 저장
  MD.setSceneProvider(function () {
    if (!state || state.won) return null;
    var filled = 0; for (var i = 0; i < 81; i++) if (state.grid[i]) filled++;
    var label = state.daily ? ((state.dailyKey && state.dailyKey !== MD.dateKey()) ? MD.dateLabel(state.dailyKey) + ' 퍼즐' : '오늘의 퍼즐') : DIFFS[state.mode].name;
    return { game: 'sudoku', title: '스도쿠', note: label + ' · ' + filled + ' / 81칸 · ' + MD.fmtTime(getElapsed()) + ' · 실수 ' + state.mistakes + '회', state: serializeSave() };
  });
  MD.setShareInfo(function () {
    if (!state) return null;
    var modeKey = state.daily ? 'daily' : state.mode;
    var label = state.daily ? ((state.dailyKey && state.dailyKey !== MD.dateKey()) ? MD.dateLabel(state.dailyKey) + ' 퍼즐' : '오늘의 퍼즐') : DIFFS[state.mode].name;
    return { game: 'sudoku', gameName: '스도쿠', seed: state.seed, mode: modeKey, modeLabel: label, daily: !!state.daily, dateKey: state.dailyKey || undefined };
  });
  window.addEventListener('pagehide', function () { if (state && !state.won) persistSave(); });
  document.addEventListener('visibilitychange', function () { if (document.hidden && state && !state.won) persistSave(); });

  // =====================================================================
  // 📖 배우기 — 스도쿠 실전 인터랙티브 튜토리얼 (2026-12-24f)
  //  · 작은 전용 판(대부분 채워진 판)에서 빈칸 채우기·소거법·메모·숫자 완성 피드백을 직접 체험합니다.
  // =====================================================================
  var TUT_SOL = [
    5, 3, 4, 6, 7, 8, 9, 1, 2,
    6, 7, 2, 1, 9, 5, 3, 4, 8,
    1, 9, 8, 3, 4, 2, 5, 6, 7,
    8, 5, 9, 7, 6, 1, 4, 2, 3,
    4, 2, 6, 8, 5, 3, 7, 9, 1,
    7, 1, 3, 9, 2, 4, 8, 5, 6,
    9, 6, 1, 5, 3, 7, 2, 8, 4,
    2, 8, 7, 4, 1, 9, 6, 3, 5,
    3, 4, 5, 2, 8, 6, 1, 7, 9
  ];
  function tutBuildState() {
    var sol = TUT_SOL.slice();
    var puzzle = sol.slice();
    // 빈칸: (0,3)=6 [1단계] · (4,0)=4,(4,5)=3 [2단계 소거법] · (7,0)=2,(7,1)=8,(3,0)=8 [3단계 메모] · (8,8)=9 [4단계 마지막 9]
    [3, 36, 41, 63, 64, 27, 80].forEach(function (i) { puzzle[i] = 0; });
    return {
      mode: 'easy', daily: false, dailyKey: null, seed: 0,
      puzzle: puzzle, solution: sol, grid: puzzle.slice(),
      notes: new Array(81).fill(0), wrong: new Array(81).fill(false),
      selected: -1, memo: false, mistakeCheck: true, mistakes: 0,
      moves: 0, elapsed: 0, won: false, _t0: null, hint: null, digitDone: {}, lastDigitFx: null, tut: true
    };
  }
  var tutSaved = null;
  function tutEnter() {
    if (MD.cancelHintFlow) MD.cancelHintFlow();
    MD.hideOverlay(overlay);
    tutSaved = { state: state, history: history.slice(), hintExecuting: hintExecuting };
    state = tutBuildState();
    history = [];
    render();
    setMsg('배우기 — 반짝이는 칸을 누르고 안내에 따라 숫자를 넣어 보세요.');
    stats(); syncButtons();
  }
  function tutExit() {
    if (tutSaved) { state = tutSaved.state; history = tutSaved.history; tutSaved = null; }
    MD.hideOverlay(overlay);
    render(); stats(); syncButtons();
  }
  function tutRestart() {
    state = tutBuildState(); history = [];
    render(); setMsg('배우기 — 반짝이는 칸을 누르고 안내에 따라 숫자를 넣어 보세요.'); stats(); syncButtons();
  }
  function tutPlayReal() { startGame(diffPref, newSeed()); }
  function tutIs(v) { return !!(state && state.tut && v); }
  function tutCell(i) { return gridEl ? gridEl.querySelector('.s-cell[data-i="' + i + '"]') : null; }
  function tutNum(n) { return numpadEl ? numpadEl.querySelector('.numpad-btn[data-n="' + n + '"]') : null; }

  var tutSteps = [
    {
      tag: '숫자 넣기',
      what: '1번째 줄(가로)을 보세요. 1~9 중 빠진 숫자가 하나예요. 반짝이는 빈칸을 누르고 그 숫자를 넣으세요.',
      why: '스도쿠는 가로 줄·세로 줄·3×3 칸마다 1~9가 한 번씩만 들어가요. 1번째 줄에는 5,3,4,·,7,8,9,1,2가 있으니 빠진 숫자는 6이에요.',
      targetLabel: '빈칸(1번째 줄)',
      phase: function () { return state.selected === 3 ? 2 : 1; },
      pointer: function () { return state.selected === 3 ? '② 숫자 6을 누르세요' : '① 빈칸을 누르세요'; },
      targets: function () {
        if (state.selected !== 3) return tutCell(3);
        return tutNum(6);
      },
      allow: function (el) {
        if (!el || !el.closest) return false;
        if (state.selected !== 3) return !!el.closest('.s-cell[data-i="3"]');
        return !!el.closest('.numpad-btn[data-n="6"]');
      },
      key: function (e) { return state.selected === 3 && e.key === '6'; },
      done: function () { return tutIs(state.grid[3] === 6); },
      wrong: function () {
        if (state.selected !== 3) return '지금은 반짝이는 1번째 줄의 빈칸을 먼저 누르세요.';
        return '1번째 줄에 빠진 숫자는 6이에요. 반짝이는 숫자 6을 누르세요.';
      }
    },
    {
      tag: '숫자 찾기',
      what: '5번째 줄의 왼쪽 빈칸을 누르고, 들어갈 숫자를 넣으세요.',
      why: '가로 줄만 보면 3과 4가 후보인데, 그 칸의 세로 줄과 3×3 칸에 이미 3이 있어요. 3은 들어갈 수 없으니 남은 건 4 하나예요.',
      targetLabel: '빈칸(5번째 줄)',
      phase: function () { return state.selected === 36 ? 2 : 1; },
      pointer: function () { return state.selected === 36 ? '② 숫자 4를 누르세요' : '① 빈칸을 누르세요'; },
      targets: function () {
        if (state.selected !== 36) return tutCell(36);
        return tutNum(4);
      },
      allow: function (el) {
        if (!el || !el.closest) return false;
        if (state.selected !== 36) return !!el.closest('.s-cell[data-i="36"]');
        return !!el.closest('.numpad-btn[data-n="4"]');
      },
      key: function (e) { return state.selected === 36 && e.key === '4'; },
      done: function () { return tutIs(state.grid[36] === 4); },
      wrong: function () {
        if (state.selected !== 36) return '지금은 반짝이는 5번째 줄의 왼쪽 빈칸을 먼저 누르세요.';
        return '이 칸에 들어갈 숫자는 4예요. 3은 세로 줄과 3×3 칸에 이미 있어요. 숫자 4를 누르세요.';
      }
    },
    {
      tag: '메모 켜기',
      what: '8번째 줄의 왼쪽 빈칸을 누르세요. 이어서 아래의 ‘메모’(연필) 단추를 눌러 메모를 켜요.',
      why: '답이 하나로 정해지지 않은 칸은 바로 정하지 말고, 후보 숫자를 메모로 작게 적어 두면 좋아요. 이 칸은 2와 8이 둘 다 가능해서 아직 답을 정할 수 없어요.',
      targetLabel: '빈칸(8번째 줄) → 메모 단추',
      phase: function () { return state.selected === 63 ? 2 : 1; },
      pointer: function () {
        if (state.selected !== 63) return '① 빈칸을 누르세요';
        return state.memo ? '② 메모가 켜졌어요' : '② 메모 단추를 누르세요';
      },
      targets: function () {
        if (state.selected !== 63) return tutCell(63);
        if (!state.memo) return document.getElementById('btn-memo');
        return tutCell(63);
      },
      allow: function (el) {
        if (!el || !el.closest) return false;
        if (state.selected !== 63) return !!el.closest('.s-cell[data-i="63"]');
        if (!state.memo) return !!el.closest('#btn-memo');
        return false;
      },
      done: function () { return tutIs(state.selected === 63 && state.memo === true); },
      wrong: function () {
        if (state.selected !== 63) return '지금은 반짝이는 8번째 줄의 왼쪽 빈칸을 먼저 누르세요.';
        return '이제 반짝이는 ‘메모’(연필) 단추를 누르세요.';
      }
    },
    {
      tag: '후보 적기',
      what: '메모가 켜졌어요. 이제 이 칸에 후보 숫자 2와 8을 차례로 눌러 작게 적으세요.',
      why: '메모로 적어 두면 나중에 숫자를 정할 때 헷갈리지 않아요. 메모를 끄려면 ‘메모’ 단추를 다시 누르면 돼요.',
      targetLabel: '숫자 2와 8',
      phase: function () { return (state.notes[63] & (1 << 1)) ? 2 : 1; },
      pointer: function () { return (state.notes[63] & (1 << 1)) ? '② 숫자 8을 누르세요' : '① 숫자 2를 누르세요'; },
      targets: function () {
        var out = [];
        if (!(state.notes[63] & (1 << 1))) out.push(tutNum(2));
        if (!(state.notes[63] & (1 << 7))) out.push(tutNum(8));
        return out;
      },
      allow: function (el) {
        if (!el || !el.closest) return false;
        if (!state.memo) return false;
        return !!(el.closest('.numpad-btn[data-n="2"]') || el.closest('.numpad-btn[data-n="8"]'));
      },
      key: function (e) {
        if (state.selected !== 63 || !state.memo) return false;
        return e.key === '2' || e.key === '8';
      },
      done: function () { return tutIs((state.notes[63] & ((1 << 1) | (1 << 7))) === ((1 << 1) | (1 << 7))); },
      wrong: function () {
        if (!state.memo) return '메모가 꺼졌어요. 반짝이는 ‘메모’(연필) 단추를 누르세요.';
        return '메모 모드에서 이 칸의 후보 숫자 2와 8을 차례로 누르세요.';
      },
      onDone: function () { state.memo = false; syncButtons(); render(); }
    },
    {
      tag: '숫자 완성',
      what: '마지막으로 오른쪽 아래 빈칸을 누르고 9를 넣으세요.',
      why: '9를 넣으면 판 위의 9 아홉 칸이 모두 채워져요. 그 순간 9칸이 반짝이며 ‘숫자 9 완성!’ 소식이 떠요.',
      targetLabel: '빈칸(오른쪽 아래)',
      phase: function () { return state.selected === 80 ? 2 : 1; },
      pointer: function () { return state.selected === 80 ? '② 숫자 9를 누르세요' : '① 빈칸을 누르세요'; },
      targets: function () {
        if (state.selected !== 80) return tutCell(80);
        return tutNum(9);
      },
      allow: function (el) {
        if (!el || !el.closest) return false;
        if (state.selected !== 80) return !!el.closest('.s-cell[data-i="80"]');
        return !!el.closest('.numpad-btn[data-n="9"]');
      },
      key: function (e) { return state.selected === 80 && e.key === '9'; },
      done: function () { return tutIs(!!(state.digitDone && state.digitDone[9])); },
      wrong: function () {
        if (state.selected !== 80) return '지금은 반짝이는 오른쪽 아래 빈칸을 먼저 누르세요.';
        return '9번째 줄에 빠진 숫자는 9예요. 반짝이는 숫자 9를 누르세요.';
      }
    },
    { final: true, doneText: '가로·세로·3×3 칸에 1~9를 겹치지 않게 채우기, 후보 줄이기, 메모(연필), 숫자 9 완성까지 해 봤어요. 이제 실전 퍼즐에 도전해 보세요!' }
  ];

  MD.tutorial.register({
    game: 'sudoku', steps: tutSteps,
    mount: function () { return gridEl; },
    enter: tutEnter, exit: tutExit, restart: tutRestart, playReal: tutPlayReal
  });
  var btnLearn = document.getElementById('btn-learn');
  if (btnLearn) btnLearn.addEventListener('click', function () { MD.tutorial.toggle(); });

  // 검증용 훅 (?test=1 일 때만)
  if (/[?&]test=1\b/.test(window.location.search)) {
    window.__mdTest = { state: function () { return state; }, hint: function () { return computeHint(); }, showHint: showHint,
      win: function () { if (state && !state.won) win(); },
      saved: function () { return MD.get(SAVE_KEY, null); },
      sceneState: function () { return serializeSave(); },
      replaySame: function () { replaySame(); },
      restoreSave: function (sv) { return restoreFromSave(sv); },
      digitDone: function () { return state ? JSON.parse(JSON.stringify(state.digitDone || {})) : {}; },
      lastDigitFx: function () { return state ? state.lastDigitFx || null : null; } };
  }
})();
