// =========================================================================
// MindDeck — 스도쿠 (Sudoku)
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
      moves: 0, elapsed: 0, won: false, _t0: null, hint: null
    };
    history = [];
    MD.clearEnded();
    MD.hideOverlay(overlay);
    render();
    setMsg('칸을 선택하고 숫자를 누르거나 키보드로 입력하세요. 메모(연필) 모드로 후보 숫자를 적을 수 있습니다.');
    stats();
    syncButtons();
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

  function inputNumber(n) {
    if (!state || state.won) return;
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
        setMsg('실수! ' + n + '은(는) 이 칸의 정답이 아닙니다. (실수 ' + state.mistakes + '회)');
      } else {
        state.wrong[i] = false;
        setMsg('숫자 ' + n + '을(를) 입력했습니다.');
      }
    }
    state.moves++; startTimer();
    if (isSolved()) { win(); return; }
    render(); stats();
  }

  function eraseCell() {
    if (!state || state.won) return;
    state.hint = null;
    var i = state.selected;
    if (i < 0) return;
    if (isGiven(i)) { MD.toast('처음에 주어진 숫자는 지울 수 없습니다.'); return; }
    if (state.grid[i] === 0 && state.notes[i] === 0) return;
    history.push(snapshot());
    state.grid[i] = 0; state.notes[i] = 0; state.wrong[i] = false;
    state.moves++;
    render();
  }

  function undo() {
    if (!state) return;
    state.hint = null;
    if (!history.length) { MD.toast('되돌릴 수 있는 입력이 없습니다.'); return; }
    restore(history.pop());
    MD.hideOverlay(overlay);
    render(); stats();
    setMsg('마지막 입력을 되돌렸습니다.');
  }

  function isSolved() {
    for (var i = 0; i < 81; i++) if (state.grid[i] !== state.solution[i]) return false;
    return true;
  }

  function win() {
    stopTimer();
    state.won = true; state.selected = -1;
    render(); stats();
    var wonState = state;
    var t = Math.round(state.elapsed);
    var levelName = DIFFS[state.mode].name;
    MD.recordWin('sudoku', { time: t, mode: state.daily ? 'daily' : state.mode, daily: state.daily, dateKey: state.dailyKey || undefined, label: '스도쿠 · ' + levelName + (state.daily ? '' : ' (' + state.mode + ')') });
    var st = MD.getStats().sudoku;
    var bestKey = state.daily ? 'daily' : state.mode;
    setMsg('축하합니다! 스도쿠를 완성했습니다 — ' + MD.fmtTime(t) + ' · 실수 ' + state.mistakes + '회');
    var showModal = function () {
      if (!state || state !== wonState || !state.won) return;
      MD.showOverlay(overlay, {
        icon: '🎉', title: '스도쿠 완성!',
        text: (state.daily ? MD.dailyTag(state.dailyKey) + ' 퍼즐' : levelName + ' 퍼즐') + '을 모두 채웠습니다.',
        stats: [
          { label: '시간', value: MD.fmtTime(t) },
          { label: '난이도', value: levelName },
          { label: '실수', value: state.mistakes + '회' },
          { label: '이 난이도 최고', value: MD.fmtTime(st.bestTime ? st.bestTime[bestKey] : null) }
        ],
        buttons: (function () {
          var bs = [
            { label: '새 퍼즐', cls: 'primary', onClick: function () { startGame(diffPref, newSeed()); } },
            { label: '오늘의 퍼즐', cls: '', onClick: startDaily }
          ];
          if (state.daily) bs.push({ label: '📤 결과 공유', cls: '', onClick: function () {
            MD.shareDaily({ game: 'sudoku', gameName: '스도쿠', seed: state.seed, time: t, moves: state.moves, movesLabel: '입력', dateKey: state.dailyKey, extra: state.mistakes ? '실수 ' + state.mistakes + '회' : '실수 0회' });
          } });
          bs.push({ label: '닫기', cls: 'ghost', onClick: function () { MD.hideOverlay(overlay); } });
          return bs;
        })()
      });
      var wasDaily = state.daily;
      MD.markEnded({
        daily: wasDaily,
        onAgain: function () { if (wasDaily) startDaily(); else startGame(diffPref, newSeed()); },
        onNormal: function () { startGame(diffPref, newSeed()); }
      });
    };
    // 콘페티가 터진 뒤 결과 모달
    MD.celebrate({ cascade: false, onDone: showModal });
  }

  function newSeed() { return (Math.floor(Math.random() * 0xFFFFFFFF) >>> 0); }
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
        return { i: empties[e].i, num: d, text: '이 행과 열, 3×3 박스를 소거하면 들어갈 수 있는 숫자가 1개뿐이에요 (단독 후보). ' + d + '을(를) 이 칸에 넣어 보세요.' };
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
        if (cnt === 1) return { i: found, num: d2, text: label + '에서 숫자 ' + d2 + '이(가) 들어갈 수 있는 칸이 여기 하나뿐이에요 (숨은 단독 후보).' };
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
      return { i: empties[0].i, num: 0, text: '지금은 단독 후보가 없어요. 후보가 ' + empties[0].n + '개로 가장 적은 이 칸부터 메모(연필)로 후보를 적어 보세요.' };
    }
    return null;
  }
  function showHint() {
    if (!state || state.won) return;
    var h = computeHint();
    if (!h) { var noMsg = '지금은 힌트로 채울 빈칸이 없어요.'; setMsg(noMsg); if (MD.hintBubble) MD.hintBubble(noMsg); return; }
    state.hint = { i: h.i, num: h.num };
    if (h.i >= 0) state.selected = h.i;
    render();
    setMsg('힌트: ' + h.text);
    if (MD.hintBubble) MD.hintBubble(h.text);
  }

  // ---------- 입력 이벤트 ----------
  if (gridEl) gridEl.addEventListener('click', function (e) {
    var cell = e.target.closest ? e.target.closest('.s-cell') : null;
    if (!cell) return;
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

  // 오터치 방지: 입력 3회 이상 진행 중인 판에서 새 퍼즐·오늘의 퍼즐로 넘어갈 때 1회 확인
  MD.setRestartGuard(function () { return (state && !state.won && state.moves >= 3) ? state.moves : 0; });
  var initDaily = MD.dailyFromQuery();
  if (initDaily && initDaily !== MD.dateKey()) {
    startDaily(initDaily);
    MD.toast('📅 ' + MD.dateLabel(initDaily) + ' 퍼즐 — 그날의 공용 퍼즐을 불러왔습니다.');
  } else {
    startDaily();
  }

  // 검증용 훅 (?test=1 일 때만)
  if (/[?&]test=1\b/.test(window.location.search)) {
    window.__mdTest = { state: function () { return state; }, hint: function () { return computeHint(); }, showHint: showHint,
      win: function () { if (state && !state.won) win(); } };
  }
})();
