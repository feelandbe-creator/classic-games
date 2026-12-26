// =========================================================================
// Hey, My Brain! — 블록 퍼즐 (Block Puzzle)
//  · 차분한 10×10(넓은 판 12×12) 격자에 주어진 블록 조각 3개를 채워
//    가로 1줄(10칸) 또는 세로 1줄(10칸)을 꽉 채우면 그 줄이 지워집니다.
//  · 3조각을 모두 놓으면 새 3조각 세트가 나오고, 남은 조각 중 어떤 것도
//    놓을 수 없으면 게임이 끝납니다(최종 점수 · 최고 기록 · 새 게임 / 이 게임 한 번 더 / 취소).
//  · 모드: 일반(10×10) / 넓은 판(12×12) / 도전(큰 블록 비중↑) / 오늘의 도전(날짜 시드)
//  · 조작: 드래그 앤 드롭(터치·마우스, 손가락 위로 살짝 떠서 끌기) +
//    조각 선택 후 보드 칸 클릭(탭) 배치 · 반투명 미리보기(고스트) ·
//    줄 완성 예정 하이라이트 · 되돌리기 · 3단계 설명 힌트 ·
//    자동 저장·복원 · 장면 저장 · 같은 판 공유 · 톡톡 마림바 사운드
//  · 100% 자체 코드·디자인 (떨어지는 블록·회전·시간 압박 없음 · 타사 명칭·
//    색상 체계·그래픽 미사용) · 외부 라이브러리/이미지 없음
// =========================================================================
(function () {
  'use strict';
  var MD = window.MD;
  if (!MD) return;

  var boardEl = document.getElementById('bpBoard');
  var cellsEl = document.getElementById('bpCells');
  var pvEl = document.getElementById('bpPreview');
  var trayEl = document.getElementById('bpTray');
  var overlay = document.getElementById('overlay');
  var wrapEl = document.querySelector('.bp-layout');
  var elMsg = document.getElementById('status-msg');
  var elMode = document.getElementById('stat-mode');
  var elScore = document.getElementById('stat-score');
  var elLines = document.getElementById('stat-lines');
  var elBest = document.getElementById('stat-best');
  var btnNew = document.getElementById('btn-new');
  var btnUndo = document.getElementById('btn-undo');
  var btnHint = document.getElementById('btn-hint');
  var btnDaily = document.getElementById('btn-daily');
  var btnClassic = document.getElementById('btn-mode-classic');
  var btnWide = document.getElementById('btn-mode-wide');
  var btnChallenge = document.getElementById('btn-mode-challenge');
  if (!boardEl || !cellsEl || !trayEl) return;

  var SAVE_KEY = 'block-puzzle:save';
  var BEST_KEY = 'block-puzzle:best';
  var PREFS_KEY = 'block-puzzle:mode';
  var CLEAR_MS = 340;
  var MAX_HISTORY = 80;
  var COLORS = 7;

  var MODES = {
    classic: { id: 'classic', name: '일반 10×10', size: 10 },
    wide: { id: 'wide', name: '넓은 판 12×12', size: 12 },
    challenge: { id: 'challenge', name: '도전', size: 10 },
    daily: { id: 'daily', name: '오늘의 도전', size: 10 }
  };
  var MODE_KEYS = ['classic', 'wide', 'challenge'];

  // -----------------------------------------------------------------------
  // 1) 조각 도감 — 100% 자체 제작 폴리노미노(회전 포함 25종)
  //    · 타사 게임의 고유 조각 명칭·색상 체계를 쓰지 않습니다(색은 조각과 무관하게 배정).
  // -----------------------------------------------------------------------
  function normCells(cells) {
    var mr = Infinity, mc = Infinity;
    cells.forEach(function (p) { if (p[0] < mr) mr = p[0]; if (p[1] < mc) mc = p[1]; });
    return cells.map(function (p) { return [p[0] - mr, p[1] - mc]; })
      .sort(function (a, b) { return a[0] - b[0] || a[1] - b[1]; });
  }
  function rotLeft(cells) { return cells.map(function (p) { return [p[1], -p[0]]; }); }
  function cellsKey(cells) { return cells.map(function (p) { return p[0] + ',' + p[1]; }).join(';'); }

  var BASE_SHAPES = [
    { id: 'dot', name: '한 칸', cells: [[0, 0]], w: { classic: 5, wide: 4, challenge: 1.5 } },
    { id: 'h2', name: '두 칸 막대', cells: [[0, 0], [0, 1]], w: { classic: 8, wide: 7, challenge: 3 } },
    { id: 'h3', name: '세 칸 막대', cells: [[0, 0], [0, 1], [0, 2]], w: { classic: 7, wide: 7, challenge: 4 } },
    { id: 'h4', name: '네 칸 막대', cells: [[0, 0], [0, 1], [0, 2], [0, 3]], w: { classic: 4, wide: 4.5, challenge: 5 } },
    { id: 'h5', name: '다섯 칸 막대', cells: [[0, 0], [0, 1], [0, 2], [0, 3], [0, 4]], w: { classic: 1.5, wide: 2.5, challenge: 4.5 } },
    { id: 'sq2', name: '2×2 정사각형', cells: [[0, 0], [0, 1], [1, 0], [1, 1]], w: { classic: 7, wide: 6.5, challenge: 6 } },
    { id: 'sq3', name: '3×3 정사각형', cells: [[0, 0], [0, 1], [0, 2], [1, 0], [1, 1], [1, 2], [2, 0], [2, 1], [2, 2]], w: { classic: 1.5, wide: 2.5, challenge: 4.5 } },
    { id: 'L3', name: '꺾인 세 칸', cells: [[0, 0], [1, 0], [1, 1]], w: { classic: 3.5, wide: 3.5, challenge: 3 } },
    { id: 'L4', name: '꺾인 네 칸 (L자)', cells: [[0, 0], [1, 0], [2, 0], [2, 1]], w: { classic: 2, wide: 2.5, challenge: 5 } },
    { id: 'T4', name: 'T자 네 칸', cells: [[0, 0], [0, 1], [0, 2], [1, 1]], w: { classic: 2, wide: 2.5, challenge: 5 } },
    { id: 'rect23', name: '2×3 직사각형', cells: [[0, 0], [0, 1], [0, 2], [1, 0], [1, 1], [1, 2]], w: { classic: 1.5, wide: 2, challenge: 5 } }
  ];
  var SHAPES = [];
  var SHAPE_BY_ID = {};
  BASE_SHAPES.forEach(function (b) {
    var seen = {};
    var cur = normCells(b.cells);
    var rots = [];
    for (var k = 0; k < 4; k++) {
      var key = cellsKey(cur);
      if (!seen[key]) { seen[key] = true; rots.push(cur); }
      cur = normCells(rotLeft(cur));
    }
    rots.forEach(function (cells, ri) {
      var rows = 0, cols = 0;
      cells.forEach(function (p) { if (p[0] + 1 > rows) rows = p[0] + 1; if (p[1] + 1 > cols) cols = p[1] + 1; });
      var sh = {
        idx: SHAPES.length, baseId: b.id, id: b.id + '_' + ri, name: b.name, cells: cells,
        rows: rows, cols: cols, size: cells.length,
        w: { classic: b.w.classic / rots.length, wide: b.w.wide / rots.length, challenge: b.w.challenge / rots.length }
      };
      SHAPES.push(sh);
      SHAPE_BY_ID[sh.id] = sh;
    });
  });
  var SMALL_IDS = SHAPES.filter(function (s) { return s.size <= 3; }).map(function (s) { return s.id; });

  // -----------------------------------------------------------------------
  // 2) 상태 · 결정론적 조각 생성
  // -----------------------------------------------------------------------
  var state = null;
  var history = [];
  var preview = null;       // { slot, r, c, valid }
  var clearTimer = 0;
  var justTimer = 0;
  var drag = null;
  var suppressClickUntil = 0;
  var modePref = MODE_KEYS.indexOf(MD.get(PREFS_KEY, 'classic')) !== -1 ? MD.get(PREFS_KEY, 'classic') : 'classic';

  function shapeOf(pc) { return pc ? SHAPE_BY_ID[pc.shapeId] : null; }
  function newSeed() {
    // 20261225c · 이미 끝낸(게임 오버) 시드와 겹치지 않는 새 시드
    for (var i = 0; i < 40; i++) { var s = (Math.floor(Math.random() * 0x7FFFFFFF) | 1) >>> 0; if (!MD.seedWasCleared('block-puzzle', s)) return s; }
    return (Math.floor(Math.random() * 0x7FFFFFFF) | 1) >>> 0;
  }

  function setRng(seed, setIndex) {
    return MD.mulberry32((seed ^ Math.imul(setIndex + 1, 0x9E3779B1)) >>> 0);
  }
  function pickShape(rng, wMode) {
    var total = 0, i;
    for (i = 0; i < SHAPES.length; i++) total += SHAPES[i].w[wMode];
    var x = rng() * total;
    for (i = 0; i < SHAPES.length; i++) {
      x -= SHAPES[i].w[wMode];
      if (x <= 0) return SHAPES[i];
    }
    return SHAPES[SHAPES.length - 1];
  }
  // 한 세트(3조각)를 시드·세트 번호로 결정론적으로 만든다 → 같은 시드 = 같은 조각 순서
  function generateSet(wMode, seed, setIndex) {
    var rng = setRng(seed >>> 0, setIndex);
    var out = [];
    for (var i = 0; i < 3; i++) {
      var sh = pickShape(rng, wMode);
      out.push({ shapeId: sh.id, color: 1 + Math.floor(rng() * COLORS) });
    }
    // 일반·넓은 판·오늘의 도전: 한 세트가 모두 6칸 이상 큰 조각이면 세 번째를 작은 조각으로 바꿔 숨통을 틔운다.
    if (wMode !== 'challenge') {
      var allBig = out.every(function (pc) { return SHAPE_BY_ID[pc.shapeId].size >= 6; });
      if (allBig) {
        var sid = SMALL_IDS[Math.floor(rng() * SMALL_IDS.length)];
        out[2] = { shapeId: sid, color: 1 + Math.floor(rng() * COLORS) };
      }
    }
    return out;
  }

  // -----------------------------------------------------------------------
  // 3) 보드 규칙 (배치 · 줄 완성 · 점수)
  // -----------------------------------------------------------------------
  function canPlaceAt(shape, board, n, r, c) {
    if (r < 0 || c < 0 || r + shape.rows > n || c + shape.cols > n) return false;
    for (var k = 0; k < shape.cells.length; k++) {
      var rr = r + shape.cells[k][0], cc = c + shape.cells[k][1];
      if (board[rr * n + cc]) return false;
    }
    return true;
  }
  function anyPlacement(shape, board, n) {
    for (var r = 0; r <= n - shape.rows; r++) {
      for (var c = 0; c <= n - shape.cols; c++) {
        if (canPlaceAt(shape, board, n, r, c)) return { r: r, c: c };
      }
    }
    return null;
  }
  function anyPieceFits(board, pieces, n) {
    for (var i = 0; i < 3; i++) {
      if (pieces[i] && anyPlacement(shapeOf(pieces[i]), board, n)) return true;
    }
    return false;
  }
  function fullLines(board, n) {
    var rows = [], cols = [], r, c, ok;
    for (r = 0; r < n; r++) {
      ok = true;
      for (c = 0; c < n; c++) if (!board[r * n + c]) { ok = false; break; }
      if (ok) rows.push(r);
    }
    for (c = 0; c < n; c++) {
      ok = true;
      for (r = 0; r < n; r++) if (!board[r * n + c]) { ok = false; break; }
      if (ok) cols.push(c);
    }
    return { rows: rows, cols: cols };
  }
  function linesCells(rows, cols, n) {
    var set = {}, list = [], r, c, i;
    for (i = 0; i < rows.length; i++) { for (c = 0; c < n; c++) set[rows[i] * n + c] = 1; }
    for (i = 0; i < cols.length; i++) { for (r = 0; r < n; r++) set[r * n + cols[i]] = 1; }
    for (var k in set) list.push(+k);
    return list;
  }
  // 줄 점수: 1줄 100 · 2줄 300 · 3줄 600 · 4줄 1000 (동시 2줄 이상 ‘콤보 보너스’ 포함)
  function lineScore(L) { return 100 * L + (L >= 2 ? 50 * L * (L - 1) : 0); }
  function pieceCells(shape, r, c, n) {
    var out = [];
    for (var k = 0; k < shape.cells.length; k++) {
      var rr = r + shape.cells[k][0], cc = c + shape.cells[k][1];
      if (rr >= 0 && rr < n && cc >= 0 && cc < n) out.push(rr * n + cc);
    }
    return out;
  }

  // -----------------------------------------------------------------------
  // 4) 최고 기록 · 모드 이름 · 시간
  // -----------------------------------------------------------------------
  function getBestMap() { var m = MD.get(BEST_KEY, {}); return (m && typeof m === 'object') ? m : {}; }
  function getBest(modeKey) { var v = getBestMap()[modeKey]; return (typeof v === 'number' && v > 0) ? v : 0; }
  function setBest(modeKey, score) {
    var m = getBestMap();
    if (!(m[modeKey] >= score)) { m[modeKey] = score; MD.set(BEST_KEY, m); }
  }
  function modeLabel(st) {
    if (!st) return '';
    if (st.daily) return (st.dailyKey && st.dailyKey !== MD.dateKey()) ? MD.dateLabel(st.dailyKey) + ' 도전' : '오늘의 도전';
    return MODES[st.mode] ? MODES[st.mode].name : '';
  }
  function getElapsed() { return state ? (state.elapsed || 0) + (state._t0 ? (Date.now() - state._t0) / 1000 : 0) : 0; }
  function startTimer() { if (state && !state._t0 && !state.over) state._t0 = Date.now(); }
  function stopTimer() { if (state) { state.elapsed = getElapsed(); state._t0 = null; } }

  // -----------------------------------------------------------------------
  // 5) 게임 시작 · 세트 보충 · 자동 저장
  // -----------------------------------------------------------------------
  function newGame(opts) {
    opts = opts || {};
    var mode = MODES[opts.mode] ? opts.mode : (opts.daily ? 'daily' : modePref);
    if (mode === 'daily') { startDaily(opts.dailyKey); return; }
    var M = MODES[mode];
    var seed = opts.seed != null ? (opts.seed >>> 0) : newSeed();
    if (clearTimer) { clearTimeout(clearTimer); clearTimer = 0; }
    if (MD.hideHintBubble) MD.hideHintBubble();
    if (MD.hideOverlay) MD.hideOverlay(overlay);
    MD.clearEnded();
    state = {
      mode: mode, size: M.size, daily: false, dailyKey: null, seed: seed,
      board: new Array(M.size * M.size).fill(0), pieces: [null, null, null],
      setIndex: 0, score: 0, lines: 0, moves: 0, placed: 0, combo: 0,
      elapsed: 0, _t0: null, over: false, selected: -1, hint: null,
      clearing: null, pending: null, just: []
    };
    history = [];
    preview = null;
    drag = null;
    drawNextSet(true);
    layout();
    renderAll();
    setMsg('보드 아래 조각을 끌어다 놓거나, 조각을 고른 뒤 보드 칸을 눌러 놓으세요. 한 줄이 꽉 차면 지워집니다.');
    persistSave();
    MD.sound('deal');
  }
  function startDaily(dKey) {
    var dk = (typeof dKey === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(dKey)) ? dKey : MD.dateKey();
    var seed = MD.dailySeedInt('block-puzzle', dk);
    var size = MODES.daily.size;
    if (clearTimer) { clearTimeout(clearTimer); clearTimer = 0; }
    if (MD.hideHintBubble) MD.hideHintBubble();
    if (MD.hideOverlay) MD.hideOverlay(overlay);
    MD.clearEnded();
    state = {
      mode: 'daily', size: size, daily: true, dailyKey: dk, seed: seed,
      board: new Array(size * size).fill(0), pieces: [null, null, null],
      setIndex: 0, score: 0, lines: 0, moves: 0, placed: 0, combo: 0,
      elapsed: 0, _t0: null, over: false, selected: -1, hint: null,
      clearing: null, pending: null, just: []
    };
    history = [];
    preview = null;
    drag = null;
    drawNextSet(true);
    layout();
    renderAll();
    setMsg((dk !== MD.dateKey() ? MD.dateLabel(dk) + ' ' : '') + '오늘의 도전 — 날짜로 정해진 같은 조각 순서로 시작합니다.');
    persistSave();
    MD.sound('deal');
  }
  function drawNextSet(first) {
    var wMode = (state.mode === 'daily' || state.mode === 'classic') ? 'classic' : state.mode;
    state.pieces = generateSet(wMode, state.seed, state.setIndex);
    state.setIndex++;
    state.selected = -1;
    if (!first) MD.sound('select');
  }

  function serializeSave() {
    if (!state) return null;
    return {
      v: 1, mode: state.mode, daily: !!state.daily, dailyKey: state.dailyKey || null, seed: state.seed >>> 0, size: state.size,
      board: state.board.slice(),
      pieces: state.pieces.map(function (p) { return p ? { shapeId: p.shapeId, color: p.color } : null; }),
      setIndex: state.setIndex, score: state.score, lines: state.lines, moves: state.moves, placed: state.placed,
      combo: state.combo, elapsed: Math.round(getElapsed() * 10) / 10,
      hist: history.slice(-MAX_HISTORY), savedAt: Date.now()
    };
  }
  function validPieces(arr) {
    if (!Array.isArray(arr) || arr.length !== 3) return null;
    var out = [];
    for (var i = 0; i < 3; i++) {
      var p = arr[i];
      if (p == null) { out.push(null); continue; }
      if (typeof p !== 'object' || !SHAPE_BY_ID[p.shapeId]) return null;
      var c = p.color | 0;
      if (c < 1 || c > COLORS) c = 1;
      out.push({ shapeId: p.shapeId, color: c });
    }
    return out;
  }
  function restoreFromSave(sv) {
    if (!sv || typeof sv !== 'object' || sv.over) return false;
    var mode = MODES[sv.mode] ? sv.mode : 'classic';
    if (mode === 'daily' && !sv.daily) mode = 'classic';
    var size = MODES[mode].size;
    if (!Array.isArray(sv.board) || sv.board.length !== size * size) return false;
    var pieces = validPieces(sv.pieces);
    if (!pieces) return false;
    var board = sv.board.map(function (x) { var v = x | 0; return (v >= 0 && v <= COLORS) ? v : 0; });
    if (clearTimer) { clearTimeout(clearTimer); clearTimer = 0; }
    if (MD.hideHintBubble) MD.hideHintBubble();
    if (MD.hideOverlay) MD.hideOverlay(overlay);
    MD.clearEnded();
    var elapsed = (typeof sv.elapsed === 'number' && sv.elapsed >= 0) ? sv.elapsed : 0;
    state = {
      mode: mode, size: size, daily: !!sv.daily && mode === 'daily', dailyKey: (!!sv.daily && mode === 'daily') ? (sv.dailyKey || null) : null,
      seed: (sv.seed >>> 0) || 1, board: board, pieces: pieces,
      setIndex: (sv.setIndex | 0) > 0 ? (sv.setIndex | 0) : 1,
      score: Math.max(0, sv.score | 0), lines: Math.max(0, sv.lines | 0), moves: Math.max(0, sv.moves | 0),
      placed: Math.max(0, sv.placed | 0), combo: Math.max(0, sv.combo | 0),
      elapsed: elapsed, _t0: elapsed > 0 ? Date.now() : null, over: false, selected: -1, hint: null,
      clearing: null, pending: null, just: []
    };
    history = (Array.isArray(sv.hist) ? sv.hist : []).filter(function (sn) { return sn && Array.isArray(sn.board) && sn.board.length === size * size && Array.isArray(sn.pieces); }).slice(-MAX_HISTORY);
    preview = null;
    drag = null;
    layout();
    renderAll();
    return true;
  }
  function progressInfo() {
    if (!state || state.over) return null;
    return {
      title: '블록 퍼즐',
      note: modeLabel(state) + ' · ' + MD.commaNum(state.score) + '점 · ' + state.lines + '줄 · ' + MD.fmtTime(getElapsed()),
      state: null
    };
  }
  function persistSave() {
    if (MD.tutorial && MD.tutorial.active()) return; // 배우기 중에는 자동 저장을 건드리지 않습니다(격리)
    if (!state) return;
    if (state.over) { clearSave(); return; }
    try { window.localStorage.setItem('md:' + SAVE_KEY, JSON.stringify(serializeSave())); } catch (e) { /* 저장 불가 환경 무시 */ }
    MD.saveProgressNow('block-puzzle', progressInfo());
  }
  function clearSave() {
    try { window.localStorage.removeItem('md:' + SAVE_KEY); } catch (e) { /* noop */ }
    MD.clearProgress('block-puzzle');
  }

  // -----------------------------------------------------------------------
  // 6) 배치 · 줄 지우기 · 게임 종료
  // -----------------------------------------------------------------------
  function snapshot() {
    return {
      board: state.board.slice(),
      pieces: state.pieces.map(function (p) { return p ? { shapeId: p.shapeId, color: p.color } : null; }),
      score: state.score, lines: state.lines, moves: state.moves, placed: state.placed,
      combo: state.combo, setIndex: state.setIndex, elapsed: getElapsed()
    };
  }
  function pushHistory() {
    history.push(snapshot());
    if (history.length > MAX_HISTORY) history.shift();
  }
  function restoreSnapshot(sn) {
    state.board = sn.board.slice();
    state.pieces = sn.pieces.map(function (p) { return p ? { shapeId: p.shapeId, color: p.color } : null; });
    state.score = sn.score; state.lines = sn.lines; state.moves = sn.moves; state.placed = sn.placed;
    state.combo = sn.combo; state.setIndex = sn.setIndex;
    state.elapsed = sn.elapsed || 0; state._t0 = null; state.over = false;
  }

  function tryPlace(slot, r, c) {
    if (!state || state.over || state.clearing) return false;
    var pc = state.pieces[slot];
    if (!pc) return false;
    var sh = shapeOf(pc), n = state.size;
    if (!canPlaceAt(sh, state.board, n, r, c)) {
      if (r >= 0 && c >= 0 && r < n && c < n) {
        MD.sound('invalid');
        MD.toast('그 자리에는 조각이 들어가지 않아요 — 이미 블록이 있거나 판 밖으로 넘칩니다.');
      }
      return false;
    }
    if (MD.hintStep && MD.hintStep() > 0) MD.cancelHintFlow();
    state.hint = null;
    pushHistory();
    var cells = pieceCells(sh, r, c, n);
    for (var k = 0; k < cells.length; k++) state.board[cells[k]] = pc.color;
    state.pieces[slot] = null;
    state.selected = -1;
    preview = null;
    state.moves++;
    state.placed++;
    startTimer();
    state.score += sh.size;
    state.just = cells;
    var fl = fullLines(state.board, n);
    var L = fl.rows.length + fl.cols.length;
    if (L > 0) {
      state.combo = (state.combo || 0) + 1;
      var basePts = lineScore(L);
      var comboBonus = (state.combo >= 2) ? 50 * (state.combo - 1) : 0;
      var total = basePts + comboBonus;
      var cc = linesCells(fl.rows, fl.cols, n);
      state.pending = { L: L, base: basePts, comboBonus: comboBonus, points: total };
      state.clearing = { cells: cc, rows: fl.rows, cols: fl.cols };
      // 콤보 연출(2026-12-24e): 연속 콤보일수록 음정이 올라가고, 보드 위에 '+300 · 3콤보!' 배지가 떠오릅니다.
      var comboPos = null;
      if (MD.centerOfEl && cc.length) {
        var midCell = document.querySelector('#bpCells .bp-cell[data-i="' + cc[Math.floor(cc.length / 2)] + '"]');
        comboPos = MD.centerOfEl(midCell);
      }
      var clearMsg;
      if (L >= 2) clearMsg = L + '줄 동시 클리어! 콤보 보너스 포함 +' + MD.commaNum(total) + '점';
      else clearMsg = '줄을 완성했습니다! +' + MD.commaNum(total) + '점' + (comboBonus ? ' (연속 콤보 +' + comboBonus + ')' : '');
      if (state.combo >= 2) clearMsg += ' · ' + state.combo + '콤보!';
      setMsg(clearMsg);
      if (state.combo >= 2) {
        if (MD.comboFx) MD.comboFx({ chain: state.combo, points: total, x: comboPos && comboPos.x, y: comboPos && comboPos.y, always: true });
        else MD.sound('combo');
      } else {
        MD.sound(L >= 2 ? 'combo' : 'clear');
        if (MD.comboFx) MD.comboFx({ chain: 1, points: total, x: comboPos && comboPos.x, y: comboPos && comboPos.y, always: true });
      }
      if (L >= 4 && MD.awardBadge) MD.awardBadge('quad-line');
      renderAll();
      clearTimer = setTimeout(finishClear, CLEAR_MS);
      return true;
    }
    state.combo = 0;
    setMsg(sh.name + ' 조각을 놓았습니다. (+' + sh.size + '점)');
    MD.sound('place');
    if (allUsed()) drawNextSet(false);
    renderAll();
    if (!state.over && !checkOver()) persistSave();
    setTimeout(function () { if (state) { state.just = []; renderBoard(); } }, 220);
    return true;
  }
  function allUsed() {
    return !state.pieces[0] && !state.pieces[1] && !state.pieces[2];
  }
  function finishClear() {
    clearTimer = 0;
    if (!state || !state.clearing) return;
    var cl = state.clearing, pd = state.pending;
    if (pd) {
      for (var i = 0; i < cl.cells.length; i++) state.board[cl.cells[i]] = 0;
      state.lines += pd.L;
      state.score += pd.points;
    }
    state.clearing = null;
    state.pending = null;
    state.just = [];
    if (allUsed()) drawNextSet(false);
    renderAll();
    if (!checkOver()) persistSave();
  }
  // 남은 조각 중 어떤 것도 놓을 수 없으면 게임 종료
  function checkOver() {
    if (state && state.tut) return false; // 배우기 판에서는 게임 종료를 막습니다
    if (!state || state.over || state.clearing) return false;
    if (!anyPieceFits(state.board, state.pieces, state.size)) { gameOver(); return true; }
    return false;
  }
  // '이 게임 한 번 더' — 방금 끝낸 판과 같은 모드·시드(오늘의 도전 포함)로 처음부터 다시 시작
  function replaySame(overState) {
    if (!overState) return;
    var wasDaily = !!overState.daily, modeKey = overState.mode, sd = overState.seed, dk = overState.dailyKey || null;
    if (wasDaily) startDaily(dk);
    else newGame({ mode: modeKey, seed: sd });
  }
  function gameOver() {
    if (!state || state.over) return;
    stopTimer();
    state.over = true;
    state.selected = -1;
    state.hint = null;
    preview = null;
    if (MD.cancelHintFlow && MD.hintStep && MD.hintStep() > 0) MD.cancelHintFlow();
    var modeKey = state.daily ? 'daily' : state.mode;
    var score = state.score;
    var prevBest = getBest(modeKey);
    var isNewBest = score > prevBest;
    if (isNewBest) setBest(modeKey, score);
    var best = Math.max(prevBest, score);
    var t = Math.round(getElapsed());
    clearSave();
    MD.markClearedSeed('block-puzzle', state.seed);
    MD.recordLose('block-puzzle', {
      time: t, mode: modeKey, daily: !!state.daily, dateKey: state.daily ? (state.dailyKey || undefined) : undefined,
      label: '블록 퍼즐 · ' + modeLabel(state) + (state.daily ? ' · ' + MD.dailyTag(state.dailyKey) : '')
    });
    renderAll();
    setMsg((isNewBest ? '신기록! ' : '게임 종료 — ') + modeLabel(state) + ' · ' + MD.commaNum(score) + '점 · ' + state.lines + '줄');
    var prevBestScore = prevBest;
    var overState = state;
    var wasDaily = !!state.daily;
    var dailyKey = state.dailyKey;
    var againNew = function () { newGame({ mode: modePref, seed: newSeed() }); };
    var againReplay = function () { if (state === overState) replaySame(overState); };
    var bestBanner = null;
    if (MD.bestSummary) {
      var scoreInfo = { newScore: isNewBest, scoreDelta: (isNewBest && prevBestScore > 0) ? (score - prevBestScore) : 0, firstScore: isNewBest && prevBestScore <= 0 };
      bestBanner = MD.bestSummary(scoreInfo);
      if (scoreInfo.scoreDelta > 0 && MD.overtakeFx) { try { MD.overtakeFx(scoreInfo, 'block-puzzle'); } catch (eOv) { /* noop */ } }
    } else if (isNewBest) {
      bestBanner = { label: '새 최고 기록!', text: prevBestScore > 0 ? ('기존보다 +' + MD.commaNum(score - prevBestScore) + '점') : '점수 첫 기록' };
    }
    var encourage = isNewBest
      ? '아깝다! 이 기세로 이 게임 한 번 더 도전해 보세요 — 최고 기록을 또 넘길 수 있어요.'
      : '아깝다! 조금만 더 하면 더 높은 점수를 낼 수 있었어요 — 이 게임 한 번 더로 같은 판에 다시 도전해 보세요.';
    MD.showOverlay(overlay, {
      icon: isNewBest ? 'trophy' : 'flag',
      title: isNewBest ? '신기록!' : '게임 종료',
      text: modeLabel(state) + ' · ' + (isNewBest ? '최고 점수 ' + MD.commaNum(score) + '점을 새로 세웠습니다.' : '더 놓을 수 있는 조각이 없어 한 판이 끝났습니다.'),
      best: bestBanner,
      encourage: encourage,
      stats: [
        { label: '점수', value: MD.commaNum(score) + '점', cls: 'gold' },
        { label: '지운 줄', value: state.lines + '줄' },
        { label: '놓은 조각', value: state.moves + '개' },
        { label: '최고', value: MD.commaNum(best) + '점' }
      ],
      buttons: MD.endModalButtons(overlay, {
        onNew: function () { if (state === overState) againNew(); },
        onReplay: function () { if (state === overState) replaySame(overState); }
      })
    });
    MD.markEnded({
      daily: wasDaily,
      onNew: againNew,
      onReplay: againReplay
    });
  }

  function undo() {
    if (!state) return;
    if (state.over) { MD.toast('게임이 끝났습니다 — 새 게임을 시작해 주세요.'); return; }
    if (state.clearing) { MD.toast('줄이 지워진 뒤에 되돌릴 수 있습니다.'); return; }
    if (!history.length) { MD.toast('되돌릴 수 있는 수가 없습니다.'); return; }
    if (MD.cancelHintFlow && MD.hintStep && MD.hintStep() > 0) MD.cancelHintFlow();
    var sn = history.pop();
    restoreSnapshot(sn);
    state.selected = -1;
    state.hint = null;
    state.just = [];
    preview = null;
    MD.sound('undo');
    setMsg('마지막 수를 되돌렸습니다. (점수 ' + MD.commaNum(state.score) + '점)');
    renderAll();
    persistSave();
  }

  // -----------------------------------------------------------------------
  // 7) 선택 · 3단계 설명 힌트
  // -----------------------------------------------------------------------
  function toggleSelect(slot) {
    if (!state || state.over || state.clearing) return;
    if (!state.pieces[slot]) return;
    if (MD.cancelHintFlow && MD.hintStep && MD.hintStep() > 0) MD.cancelHintFlow();
    state.hint = null;
    if (state.selected === slot) {
      state.selected = -1;
      preview = null;
      MD.sound('select');
      setMsg('조각 선택을 풀었습니다.');
    } else {
      state.selected = slot;
      preview = null;
      MD.sound('select');
      setMsg(['첫 번째', '두 번째', '세 번째'][slot] + ' 조각(' + shapeOf(state.pieces[slot]).name + ')을 선택했습니다 — 보드의 빈 칸을 눌러 놓거나, 조각을 끌어다 놓으세요.');
    }
    renderBoard();
    renderTray();
    renderPreview();
  }

  function computeHint() {
    if (!state || state.over || state.clearing) return null;
    var n = state.size;
    var best = null;
    for (var s = 0; s < 3; s++) {
      var pc = state.pieces[s];
      if (!pc) continue;
      var sh = shapeOf(pc);
      for (var r = 0; r <= n - sh.rows; r++) {
        for (var c = 0; c <= n - sh.cols; c++) {
          if (!canPlaceAt(sh, state.board, n, r, c)) continue;
          var sim = state.board.slice();
          var k;
          for (k = 0; k < sh.cells.length; k++) sim[(r + sh.cells[k][0]) * n + (c + sh.cells[k][1])] = pc.color;
          var fl = fullLines(sim, n);
          var L = fl.rows.length + fl.cols.length;
          var ev = 0;
          if (L > 0) ev += 100000 + L * 10000 + (L >= 2 ? 2000 : 0);
          // 줄을 거의 채우는 자리(잠재력): 채워진 칸이 많을수록 제곱으로 이득
          var potential = 0, rr, cc;
          for (rr = 0; rr < n; rr++) {
            var cnt = 0;
            for (cc = 0; cc < n; cc++) if (sim[rr * n + cc]) cnt++;
            if (cnt < n) potential += cnt * cnt;
          }
          for (cc = 0; cc < n; cc++) {
            var cnt2 = 0;
            for (rr = 0; rr < n; rr++) if (sim[rr * n + cc]) cnt2++;
            if (cnt2 < n) potential += cnt2 * cnt2;
          }
          ev += potential * 2;
          // 기존 블록과 맞닿는 면(외따로 놓지 않게)
          var contact = 0;
          for (k = 0; k < sh.cells.length; k++) {
            var cr = r + sh.cells[k][0], cq = c + sh.cells[k][1];
            if (cr > 0 && state.board[(cr - 1) * n + cq]) contact++;
            if (cr + 1 < n && state.board[(cr + 1) * n + cq]) contact++;
            if (cq > 0 && state.board[cr * n + cq - 1]) contact++;
            if (cq + 1 < n && state.board[cr * n + cq + 1]) contact++;
          }
          ev += contact * 6;
          ev -= r * 0.05;
          if (!best || ev > best.evalScore) {
            best = {
              slot: s, r: r, c: c, shapeId: sh.id, shapeName: sh.name,
              cells: pieceCells(sh, r, c, n), lines: L, rows: fl.rows, cols: fl.cols, evalScore: ev, size: sh.size
            };
          }
        }
      }
    }
    return best;
  }
  function posName(r, c) { return (r + 1) + '행 ' + (c + 1) + '열'; }
  function showHint() {
    if (!state) return;
    if (state.over) { MD.toast('게임이 끝났습니다 — 새 게임을 시작해 주세요.'); return; }
    if (state.clearing) { MD.toast('줄이 지워진 뒤에 힌트를 볼 수 있습니다.'); return; }
    if (MD.hintBlocked && MD.hintBlocked()) { MD.toast('무힌트 챌린지 중에는 힌트를 쓸 수 없어요 — 챌린지를 끄면 다시 사용할 수 있어요.'); return; }
    state.hintUsed = true;
    var h = computeHint();
    if (!h) {
      var noMsg = '지금은 어느 조각도 놓을 수 없어요.';
      setMsg(noMsg);
      if (MD.hintBubble) MD.hintBubble(noMsg);
      return;
    }
    var slotName = ['첫 번째', '두 번째', '세 번째'][h.slot];
    var pos = posName(h.r, h.c);
    var where = slotName + ' 조각(' + h.shapeName + ')을 보세요 — 보드 ' + pos + '부터 놓을 수 있는 자리예요.';
    var why;
    if (h.lines > 0) {
      var ln = [];
      h.rows.forEach(function (r) { ln.push((r + 1) + '행 가로줄'); });
      h.cols.forEach(function (c) { ln.push((c + 1) + '열 세로줄'); });
      why = '이 자리에 놓으면 ' + ln.join(', ') + '이 꽉 차서 ' + h.lines + '줄이 한 번에 지워집니다' +
        (h.lines >= 2 ? ' — 동시 클리어 콤보 보너스 ' + MD.commaNum(lineScore(h.lines)) + '점까지 붙어요.' : ' (+' + lineScore(1) + '점).');
    } else {
      why = '지금 바로 지울 수 있는 줄은 없지만, 가장 많이 채워진 줄에 이어 놓아 다음 조각으로 줄을 완성하기 가장 쉬운 자리예요.';
    }
    var answer = '보드 ' + pos + '에 ' + slotName + ' 조각을 놓으세요 — 노란 테두리로 강조된 칸입니다.';
    state.selected = h.slot;
    state.hint = { slot: h.slot, r: h.r, c: h.c, cells: h.cells, final: false };
    preview = null;
    MD.sound('select');
    renderAll();
    setMsg('힌트 1단계 · ' + where);
    MD.hintFlow({
      where: where, why: why, answer: answer,
      onStep: function (step) {
        if (!state || state.over) return;
        state.selected = h.slot;
        state.hint = { slot: h.slot, r: h.r, c: h.c, cells: h.cells, final: step >= 2 };
        renderAll();
        if (step === 0) setMsg('힌트 1단계 · ' + where);
        else if (step === 1) setMsg('힌트 2단계 · ' + why);
        else setMsg('힌트 3단계 · ' + answer);
      },
      onClose: function () {
        if (state && !state.over) { state.hint = null; renderAll(); }
      }
    });
  }

  // -----------------------------------------------------------------------
  // 8) 렌더링
  // -----------------------------------------------------------------------
  function setMsg(t) { if (elMsg) elMsg.textContent = t; }

  function renderBoard() {
    if (!state) return;
    var n = state.size, i;
    var clearSet = {};
    if (state.clearing) for (i = 0; i < state.clearing.cells.length; i++) clearSet[state.clearing.cells[i]] = 1;
    var justSet = {};
    if (state.just && state.just.length) for (i = 0; i < state.just.length; i++) justSet[state.just[i]] = 1;
    var hintSet = {};
    if (state.hint && state.hint.final) for (i = 0; i < state.hint.cells.length; i++) hintSet[state.hint.cells[i]] = 1;
    var html = '';
    for (i = 0; i < n * n; i++) {
      var v = state.board[i];
      var cls = 'bp-cell';
      if (v) cls += ' filled bp-c' + v;
      if (justSet[i]) cls += ' pop';
      if (clearSet[i]) cls += ' clearing';
      if (hintSet[i]) cls += ' bp-hint';
      html += '<div class="' + cls + '" data-i="' + i + '"></div>';
    }
    cellsEl.innerHTML = html;
    boardEl.style.setProperty('--bp-n', n);
    boardEl.setAttribute('data-n', n);
    boardEl.setAttribute('aria-label', '블록 퍼즐 ' + n + '×' + n + ' 판');
    var pv = '';
    for (i = 0; i < n * n; i++) pv += '<div class="bp-pv" data-p="' + i + '"></div>';
    if (pvEl) {
      pvEl.innerHTML = pv;
      pvEl.style.setProperty('--bp-n', n);
    }
    renderPreview();
  }

  function clearPreview() {
    if (!preview) return;
    preview = null;
    renderPreview();
  }
  function setPreview(slot, r, c) {
    if (!state || !state.pieces[slot]) { clearPreview(); return; }
    var sh = shapeOf(state.pieces[slot]);
    preview = { slot: slot, r: r, c: c, valid: canPlaceAt(sh, state.board, state.size, r, c) };
    renderPreview();
  }
  function renderPreview() {
    if (!pvEl || !state) return;
    var n = state.size, i;
    var pvs = pvEl.children;
    for (i = 0; i < pvs.length; i++) pvs[i].className = 'bp-pv';
    var p = preview;
    if (!p || state.over || state.clearing) return;
    var pc = state.pieces[p.slot];
    if (!pc) return;
    var sh = shapeOf(pc);
    var lineSet = null;
    if (p.valid) {
      var sim = state.board.slice();
      for (i = 0; i < sh.cells.length; i++) sim[(p.r + sh.cells[i][0]) * n + (p.c + sh.cells[i][1])] = pc.color;
      var fl = fullLines(sim, n);
      if (fl.rows.length || fl.cols.length) {
        var cc = linesCells(fl.rows, fl.cols, n);
        lineSet = {};
        for (i = 0; i < cc.length; i++) lineSet[cc[i]] = 1;
      }
    }
    for (i = 0; i < sh.cells.length; i++) {
      var rr = p.r + sh.cells[i][0], cq = p.c + sh.cells[i][1];
      if (rr < 0 || rr >= n || cq < 0 || cq >= n) continue;
      var idx = rr * n + cq;
      var el = pvs[idx];
      if (!el) continue;
      el.className = 'bp-pv ' + (p.valid ? ('on bp-c' + pc.color + (lineSet && lineSet[idx] ? ' line' : '')) : 'bad');
    }
    if (lineSet) {
      for (var k in lineSet) {
        var e2 = pvs[+k];
        if (e2 && e2.className.indexOf(' on ') === -1) e2.className = 'bp-pv line';
      }
    }
  }

  function renderTray() {
    if (!state) return;
    var html = '';
    for (var s = 0; s < 3; s++) {
      var pc = state.pieces[s];
      if (!pc) {
        html += '<button type="button" class="bp-piece empty" data-slot="' + s + '" disabled aria-label="' + (s + 1) + '번째 조각 자리 (비어 있음)"></button>';
        continue;
      }
      var sh = shapeOf(pc);
      var cls = 'bp-piece' + (state.selected === s ? ' sel' : '') + (state.hint && state.hint.slot === s ? ' hint-piece' : '') + (drag && drag.moved && drag.slot === s ? ' dragging' : '');
      var inner = '';
      for (var k = 0; k < sh.cells.length; k++) {
        inner += '<i class="bp-pb bp-c' + pc.color + '" style="grid-row:' + (sh.cells[k][0] + 1) + ';grid-column:' + (sh.cells[k][1] + 1) + '"></i>';
      }
      html += '<button type="button" class="' + cls + '" data-slot="' + s + '" data-shape="' + sh.id + '" aria-pressed="' + (state.selected === s ? 'true' : 'false') +
        '" aria-label="' + (s + 1) + '번째 조각: ' + sh.name + ' (' + sh.rows + '×' + sh.cols + ')">' +
        '<span class="bp-pgrid" style="--pc:' + sh.cols + ';--pr:' + sh.rows + '">' + inner + '</span></button>';
    }
    trayEl.innerHTML = html;
  }

  function updateStats() {
    if (!state) return;
    var modeKey = state.daily ? 'daily' : state.mode;
    if (elMode) elMode.textContent = modeLabel(state);
    if (elScore) elScore.textContent = MD.commaNum(state.score);
    if (elLines) elLines.textContent = String(state.lines);
    if (elBest) elBest.textContent = '최고 ' + MD.commaNum(Math.max(getBest(modeKey), state.score)) + '점';
    if (btnUndo) btnUndo.disabled = !history.length || state.over;
    if (btnClassic) btnClassic.setAttribute('aria-pressed', state.mode === 'classic' ? 'true' : 'false');
    if (btnWide) btnWide.setAttribute('aria-pressed', state.mode === 'wide' ? 'true' : 'false');
    if (btnChallenge) btnChallenge.setAttribute('aria-pressed', state.mode === 'challenge' ? 'true' : 'false');
    if (btnDaily) btnDaily.setAttribute('aria-pressed', state.mode === 'daily' ? 'true' : 'false');
  }
  function renderAll() {
    renderBoard();
    renderTray();
    updateStats();
  }

  // -----------------------------------------------------------------------
  // 9) 레이아웃 — 화면 크기·가로 몰입 뷰에 맞춰 칸 크기(--bp-cell)를 정한다
  // -----------------------------------------------------------------------
  function layout() {
    if (!state || !wrapEl) return;
    var n = state.size;
    var land = MD.landscapeCompact && MD.landscapeCompact();
    var vw = window.innerWidth || document.documentElement.clientWidth || 390;
    if (window.screen && window.screen.width && window.screen.width < vw) vw = window.screen.width; // 넘침으로 넓어진 레이아웃 뷰포트 보정
    var vh = window.innerHeight || document.documentElement.clientHeight || 800;
    var gap = n >= 12 ? 2 : 3;
    var cell = 44;
    if (land) {
      // 가로 몰입 뷰: 높이에 맞추고 조각대는 오른쪽 세로
      cell = Math.floor((vh - 16 - 14 - gap * (n - 1)) / n);
      cell = Math.max(18, Math.min(cell, 48));
    } else {
      var mobile = vw <= 720;
      var maxW = mobile ? Math.min(vw - 12, 420) : Math.min(wrapEl.clientWidth || 520, 520);
      var chrome = mobile ? 18 : 26; // 카드 여백·테두리 + 판 여백(모바일은 더 좁음)
      var availCell = Math.floor((maxW - chrome - gap * (n - 1)) / n);
      cell = Math.min(48, availCell);
      var top = wrapEl.getBoundingClientRect().top + (window.pageYOffset || 0);
      var thumb = 0;
      var tb = document.getElementById('thumbBar');
      if (mobile && tb && window.getComputedStyle(tb).display !== 'none') {
        var tr = tb.getBoundingClientRect();
        if (tr.height > 0) thumb = tr.height;
      }
      var tguess = Math.max(12, Math.round(cell * 0.52));
      var trayH = tguess * 3 + 30;
      var reserve = thumb + trayH + 70;
      var fitH = Math.floor((vh - top - reserve - 26 - gap * (n - 1)) / n);
      if (fitH > 0 && fitH < cell) cell = fitH;
      cell = Math.max(mobile ? 22 : 28, Math.min(cell, 48));
    }
    var tcell = land ? Math.max(9, Math.round(cell * 0.4)) : Math.max(12, Math.round(cell * 0.52));
    wrapEl.style.setProperty('--bp-cell', cell + 'px');
    wrapEl.style.setProperty('--bp-gap', gap + 'px');
    wrapEl.style.setProperty('--bp-tcell', tcell + 'px');
    boardEl.style.setProperty('--bp-n', n);
    if (pvEl) pvEl.style.setProperty('--bp-n', n);
  }
  var resizeTimer = 0;
  window.addEventListener('resize', function () {
    if (resizeTimer) clearTimeout(resizeTimer);
    resizeTimer = setTimeout(function () { resizeTimer = 0; layout(); }, 80);
  });
  window.MD_LAYOUT_REFRESH = function () { try { layout(); } catch (e) { /* noop */ } };

  // -----------------------------------------------------------------------
  // 10) 조작 — 드래그 앤 드롭 · 클릭(탭) 배치 · 미리보기
  // -----------------------------------------------------------------------
  function boardMetrics() {
    var rect = boardEl.getBoundingClientRect();
    var cs = window.getComputedStyle(boardEl);
    var pad = parseFloat(cs.paddingLeft) || 0;
    var cell = parseFloat(wrapEl ? wrapEl.style.getPropertyValue('--bp-cell') : 0) || 36;
    var gap = parseFloat(wrapEl ? wrapEl.style.getPropertyValue('--bp-gap') : 0) || 3;
    return { rect: rect, pad: pad, cell: cell, gap: gap, step: cell + gap };
  }
  function originFromPoint(x, y, lift) {
    if (!state) return null;
    var m = boardMetrics();
    var ax = x - m.rect.left - m.pad;
    var ay = y - lift - m.rect.top - m.pad;
    var c = Math.floor(ax / m.step), r = Math.floor(ay / m.step);
    if (r < 0 || c < 0 || r >= state.size || c >= state.size) return null;
    if (ax < 0 || ay < 0) return null;
    return { r: r, c: c };
  }

  trayEl.addEventListener('pointerdown', function (e) {
    if (!state || state.over || state.clearing) return;
    if (e.button != null && e.button !== 0 && e.pointerType === 'mouse') return;
    var btn = e.target && e.target.closest ? e.target.closest('.bp-piece') : null;
    if (!btn || btn.disabled) return;
    var slot = +btn.dataset.slot;
    if (!state.pieces[slot]) return;
    drag = { pointerId: e.pointerId, slot: slot, startX: e.clientX, startY: e.clientY, moved: false, touch: e.pointerType === 'touch', lift: 0, ghost: null, ghostW: 0, ghostH: 0 };
  });
  function removeGhost() {
    if (drag && drag.ghost && drag.ghost.parentNode) drag.ghost.parentNode.removeChild(drag.ghost);
    if (drag) drag.ghost = null;
    var old = document.getElementById('bpGhost');
    if (old && old.parentNode) old.parentNode.removeChild(old);
  }
  function startDrag() {
    if (!drag || !state) return;
    var pc = state.pieces[drag.slot];
    if (!pc) return;
    var sh = shapeOf(pc);
    var m = boardMetrics();
    drag.lift = Math.round(m.cell * (drag.touch ? 1.9 : 1.1));
    drag.ghostW = sh.cols * m.cell + (sh.cols - 1) * m.gap;
    drag.ghostH = sh.rows * m.cell + (sh.rows - 1) * m.gap;
    var g = document.createElement('div');
    g.className = 'bp-ghost';
    g.id = 'bpGhost';
    g.setAttribute('aria-hidden', 'true');
    g.style.setProperty('--bp-cell', m.cell + 'px');
    g.style.setProperty('--bp-gap', m.gap + 'px');
    g.style.setProperty('--pc', String(sh.cols));
    g.style.width = drag.ghostW + 'px';
    g.style.height = drag.ghostH + 'px';
    var inner = '';
    for (var k = 0; k < sh.cells.length; k++) {
      inner += '<i class="bp-gb bp-c' + pc.color + '" style="grid-row:' + (sh.cells[k][0] + 1) + ';grid-column:' + (sh.cells[k][1] + 1) + '"></i>';
    }
    g.innerHTML = inner;
    document.body.appendChild(g);
    drag.ghost = g;
    MD.sound('select');
    renderTray();
  }
  function updateDrag(e) {
    if (!drag) return;
    var m = boardMetrics();
    if (!drag.lift) drag.lift = Math.round(m.cell * (drag.touch ? 1.9 : 1.1));
    var pos = originFromPoint(e.clientX, e.clientY, drag.lift);
    if (pos) setPreview(drag.slot, pos.r, pos.c);
    else clearPreview();
    if (drag.ghost) {
      if (pos) {
        // 보드 위에서는 놓일 칸에 그대로 겹쳐 보이게 맞춥니다(미리보기와 같은 위치).
        drag.ghost.style.left = (m.rect.left + m.pad + pos.c * m.step) + 'px';
        drag.ghost.style.top = (m.rect.top + m.pad + pos.r * m.step) + 'px';
      } else {
        // 보드 밖에서는 손가락·커서 위로 살짝 떠서 가리지 않습니다.
        drag.ghost.style.left = (e.clientX - drag.ghostW / 2) + 'px';
        drag.ghost.style.top = (e.clientY - drag.lift - drag.ghostH) + 'px';
      }
    }
  }
  window.addEventListener('pointermove', function (e) {
    if (!drag || drag.pointerId !== e.pointerId) return;
    var dx = e.clientX - drag.startX, dy = e.clientY - drag.startY;
    if (!drag.moved && (Math.abs(dx) + Math.abs(dy)) > 6) {
      drag.moved = true;
      startDrag();
    }
    if (drag && drag.moved) {
      if (e.cancelable) e.preventDefault();
      updateDrag(e);
    }
  });
  window.addEventListener('pointerup', function (e) {
    if (!drag || drag.pointerId !== e.pointerId) return;
    var d = drag;
    if (!d.moved) { drag = null; return; }
    drag = null;
    suppressClickUntil = Date.now() + 350;
    var pos = originFromPoint(e.clientX, e.clientY, d.lift);
    removeGhost();
    clearPreview();
    renderTray();
    if (pos && state && !state.over && !state.clearing) {
      var ok = tryPlace(d.slot, pos.r, pos.c);
      if (!ok) renderAll();
    } else if (state && !state.over) {
      setMsg('보드 안의 빈 칸에 조각을 놓아 주세요.');
      renderAll();
    }
  });
  window.addEventListener('pointercancel', function (e) {
    if (drag && drag.pointerId === e.pointerId) {
      removeGhost();
      drag = null;
      clearPreview();
      renderTray();
    }
  });

  trayEl.addEventListener('click', function (e) {
    if (Date.now() < suppressClickUntil) return;
    var btn = e.target && e.target.closest ? e.target.closest('.bp-piece') : null;
    if (!btn || btn.disabled) return;
    toggleSelect(+btn.dataset.slot);
  });

  boardEl.addEventListener('click', function (e) {
    if (!state || state.over || state.clearing) return;
    if (Date.now() < suppressClickUntil) return;
    var cellEl = e.target && e.target.closest ? e.target.closest('.bp-cell') : null;
    if (!cellEl) return;
    if (state.selected < 0) {
      MD.sound('invalid');
      setMsg('아래 조각을 먼저 고르거나, 조각을 보드로 끌어다 놓으세요.');
      return;
    }
    var idx = +cellEl.dataset.i;
    var r = Math.floor(idx / state.size), c = idx % state.size;
    tryPlace(state.selected, r, c);
  });
  boardEl.addEventListener('pointermove', function (e) {
    if (!state || state.over || state.clearing || state.selected < 0) return;
    if (drag && drag.moved) return;
    if (e.pointerType === 'touch') return;
    var pos = originFromPoint(e.clientX, e.clientY, 0);
    if (pos) setPreview(state.selected, pos.r, pos.c);
    else clearPreview();
  });
  boardEl.addEventListener('pointerleave', function () {
    if (!(drag && drag.moved)) clearPreview();
  });

  // -----------------------------------------------------------------------
  // 11) 버튼 · 키보드
  // -----------------------------------------------------------------------
  if (btnNew) btnNew.addEventListener('click', function () {
    var nextMode = state && !state.daily && MODES[state.mode] ? state.mode : modePref;
    newGame({ mode: nextMode, seed: newSeed() });
  });
  if (btnUndo) btnUndo.addEventListener('click', undo);
  if (btnHint) btnHint.addEventListener('click', showHint);
  if (btnDaily) btnDaily.addEventListener('click', function () { startDaily(); });
  function setMode(mode) {
    modePref = mode;
    MD.set(PREFS_KEY, mode);
    newGame({ mode: mode, seed: newSeed() });
    MD.toast(MODES[mode].name + (mode === 'challenge' ? ' — 큰 블록 조각이 더 자주 나옵니다.' : mode === 'wide' ? ' — 12×12 넓은 판에서 시작합니다.' : ' — 10×10 판에서 시작합니다.'));
  }
  if (btnClassic) btnClassic.addEventListener('click', function () { setMode('classic'); });
  if (btnWide) btnWide.addEventListener('click', function () { setMode('wide'); });
  if (btnChallenge) btnChallenge.addEventListener('click', function () { setMode('challenge'); });
  MD.bindSoundToggle(document.getElementById('btn-sound'));

  document.addEventListener('keydown', function (e) {
    if (!state) return;
    if (e.target && /INPUT|TEXTAREA|SELECT/.test(e.target.tagName)) return;
    if ((e.ctrlKey || e.metaKey) && e.key && e.key.toLowerCase() === 'z') { e.preventDefault(); undo(); return; }
    if (e.ctrlKey || e.metaKey || e.altKey) return;
    if (e.key === '1' || e.key === '2' || e.key === '3') {
      var s = +e.key - 1;
      if (state.pieces[s]) { e.preventDefault(); toggleSelect(s); }
      return;
    }
    if (e.key === 'Escape' && state.selected >= 0) {
      e.preventDefault();
      state.selected = -1; state.hint = null; preview = null;
      renderAll();
    }
  });

  // 선택형 챌린지(2026-12-24e): 3분 타임어택 종료·새 게임·이 판 다시
  MD.setChallengeHooks && MD.setChallengeHooks({
    freeze: function () {
      if (!state || state.over) return false;
      stopTimer(); state.over = true; state.selected = -1; state.hint = null; preview = null;
      if (MD.cancelHintFlow && MD.hintStep && MD.hintStep() > 0) MD.cancelHintFlow();
      clearSave(); renderAll();
      return true;
    },
    onNew: function () { newGame({ mode: modePref, seed: newSeed() }); },
    onReplay: function () { if (state) replaySame(state); }
  });

  // 오터치 방지: 3조각 이상 놓은 진행 중인 판에서 새 게임·오늘의 도전으로 넘어갈 때 1회 확인
  MD.setRestartGuard(function () { return (state && !state.over && state.moves >= 3) ? state.moves : 0; });

  // -----------------------------------------------------------------------
  // 12) 시작: ① 저장한 장면(?scene=) ② 공유 링크(?seed=&mode=&gen=1)
  //          ③ 이어하기(?resume=1) ④ 날짜 지정(?daily=) ⑤ 자동 저장 복원 ⑥ 새 게임
  // -----------------------------------------------------------------------
  var didInit = false;
  var initScene = MD.takeSceneFromQuery('block-puzzle');
  if (initScene) {
    if (restoreFromSave(initScene.state)) {
      setMsg('📌 저장한 장면을 불러왔습니다 — 이어서 놓아 보세요.');
      didInit = true;
    }
  }
  var initShare = MD.shareQuery();
  if (!didInit && initShare.has) {
    var shMode = MODES[initShare.mode] ? initShare.mode : 'classic';
    if (shMode === 'daily' || initShare.daily) {
      startDaily(initShare.daily || (shMode === 'daily' ? MD.dateKey() : null));
    } else {
      newGame({ mode: shMode, seed: initShare.seed });
    }
    MD.toast('🔗 공유된 판으로 시작했습니다 — 같은 조각 순서에 도전해 보세요.');
    didInit = true;
  }
  if (!didInit && MD.qStr('resume') === '1') {
    var sv = MD.get(SAVE_KEY, null);
    if (sv && restoreFromSave(sv)) {
      MD.toast('↩ 하던 판을 이어서 엽니다 — ' + (progressInfo() ? progressInfo().note : ''));
      didInit = true;
    }
  }
  if (!didInit) {
    var initDaily = MD.dailyFromQuery();
    if (initDaily) {
      startDaily(initDaily);
      if (initDaily !== MD.dateKey()) MD.toast('📅 ' + MD.dateLabel(initDaily) + ' 도전 — 그날의 공용 조각 순서를 불러왔습니다.');
      didInit = true;
    }
  }
  if (!didInit) {
    var saved = MD.get(SAVE_KEY, null);
    if (saved && !saved.over && restoreFromSave(saved)) {
      setMsg('이어서 놓기 — 자동 저장해 둔 판을 불러왔습니다. (점수 ' + MD.commaNum(state.score) + '점 · ' + state.lines + '줄)');
      MD.toast('↩ 저장해 둔 판을 이어서 엽니다.');
    } else {
      newGame({ mode: modePref, seed: newSeed() });
    }
  }

  // 막힌 장면 저장 · 공유 링크 제공자 + 페이지를 떠날 때 자동 저장
  MD.setSceneProvider(function () {
    if (!state || state.over) return null;
    return {
      game: 'block-puzzle', title: '블록 퍼즐',
      note: modeLabel(state) + ' · ' + MD.commaNum(state.score) + '점 · ' + state.lines + '줄 · ' + MD.fmtTime(getElapsed()),
      state: serializeSave()
    };
  });
  var shareInfoFn = function () {
    if (!state) return null;
    var key = state.daily ? 'daily' : state.mode;
    var label = modeLabel(state);
    return { game: 'block-puzzle', gameName: '블록 퍼즐', seed: state.seed, mode: key, modeLabel: label, daily: !!state.daily, dateKey: state.dailyKey || undefined };
  };
  MD.setShareInfo(shareInfoFn);
  window.addEventListener('pagehide', function () { if (state && !state.over) persistSave(); });
  document.addEventListener('visibilitychange', function () { if (document.hidden && state && !state.over) persistSave(); });

  // =====================================================================
  // 📖 배우기 — 블록 퍼즐 실전 인터랙티브 튜토리얼 (2026-12-24f)
  //  · 10×10 판에서 조각 고르기 → 가로 1줄 지우기 → 가로·세로 3줄 동시 콤보 → 큰 조각 자리 남기기.
  // =====================================================================
  function tutBuildState() {
    var board = new Array(100).fill(0);
    var r, c;
    for (r = 0; r <= 5; r++) { board[r * 10 + 8] = 4; board[r * 10 + 9] = 5; }
    for (c = 0; c <= 3; c++) board[6 * 10 + c] = 1;
    board[6 * 10 + 8] = 4; board[6 * 10 + 9] = 5;
    for (c = 0; c <= 6; c++) board[7 * 10 + c] = 2;
    board[7 * 10 + 8] = 4; board[7 * 10 + 9] = 5;
    for (c = 0; c <= 7; c++) board[8 * 10 + c] = 3;
    for (c = 0; c <= 6; c++) board[9 * 10 + c] = 6;
    return {
      mode: 'classic', size: 10, daily: false, dailyKey: null, seed: 0, board: board,
      pieces: [{ shapeId: 'dot_0', color: 7 }, { shapeId: 'h3_0', color: 2 }, { shapeId: 'sq2_0', color: 3 }],
      setIndex: 1, score: 0, lines: 0, moves: 0, placed: 0, combo: 0,
      elapsed: 0, _t0: null, over: false, selected: -1, hint: null,
      clearing: null, pending: null, just: [], tut: true
    };
  }
  var tutSaved = null;
  function tutEnter() {
    if (clearTimer) { clearTimeout(clearTimer); clearTimer = 0; }
    if (justTimer) { clearTimeout(justTimer); justTimer = 0; }
    if (MD.hideHintBubble) MD.hideHintBubble();
    if (MD.hideOverlay) MD.hideOverlay(overlay);
    tutSaved = { state: state, history: history.slice() };
    state = tutBuildState();
    history = []; preview = null; drag = null;
    layout(); renderAll();
    setMsg('배우기 — 반짝이는 조각을 차례로 눌러 보세요.');
  }
  function tutExit() {
    if (clearTimer) { clearTimeout(clearTimer); clearTimer = 0; }
    if (justTimer) { clearTimeout(justTimer); justTimer = 0; }
    if (tutSaved) { state = tutSaved.state; history = tutSaved.history; tutSaved = null; }
    MD.hideOverlay(overlay);
    preview = null; drag = null;
    layout(); renderAll();
  }
  function tutRestart() {
    if (clearTimer) { clearTimeout(clearTimer); clearTimer = 0; }
    state = tutBuildState(); history = []; preview = null;
    layout(); renderAll();
    setMsg('배우기 — 반짝이는 조각을 차례로 눌러 보세요.');
  }
  function tutPlayReal() { newGame({ mode: modePref, seed: newSeed() }); }
  function tutIs(v) { return !!(state && state.tut && v); }
  function tutPiece(slot) { return trayEl ? trayEl.querySelector('.bp-piece[data-slot="' + slot + '"]') : null; }
  function tutCell(i) { return cellsEl ? cellsEl.querySelector('.bp-cell[data-i="' + i + '"]') : null; }

  var tutSteps = [
    {
      tag: '조각 놓기',
      what: '아래 조각대의 첫 번째 조각(한 칸 블록)을 누르고, 보드의 반짝이는 빈칸을 누르세요.',
      why: '조각을 누르면 선택되고, 이어서 보드의 빈칸을 누르면 그 자리에 놓여요. (조각을 손가락이나 마우스로 끌어다 놓아도 돼요.) 한 줄이 가로나 세로로 꽉 차면 그 줄이 지워져요.',
      targetLabel: '한 칸 조각',
      phase: function () { return state.selected === 0 ? 2 : 1; },
      pointer: function () { return state.selected === 0 ? '② 빈칸을 누르세요' : '① 조각을 누르세요'; },
      targets: function () {
        if (state.selected !== 0) return tutPiece(0);
        return tutCell(52);
      },
      allow: function (el) {
        if (!el || !el.closest) return false;
        if (state.selected !== 0) return !!el.closest('.bp-piece[data-slot="0"]');
        return !!el.closest('.bp-cell[data-i="52"]');
      },
      done: function () { return tutIs(!state.pieces[0] && state.board[52] !== 0); },
      wrong: function () {
        if (state.selected !== 0) return '지금은 반짝이는 첫 번째 조각(한 칸 블록)을 먼저 누르세요.';
        return '이제 반짝이는 보드의 빈칸을 눌러 조각을 놓으세요.';
      }
    },
    {
      tag: '줄 지우기',
      what: '두 번째 조각(가로 세 칸 막대)을 누르고, 맨 아래 줄의 오른쪽 빈 세 칸에 놓으세요. 가로 1줄이 지워져요.',
      why: '맨 아래 줄은 왼쪽 7칸이 이미 채워져 있어요. 오른쪽 빈 세 칸에 막대를 놓으면 줄이 꽉 차서 지워져요. 점수는 이렇게 줄을 완성해서 얻어요.',
      targetLabel: '가로 세 칸 막대',
      phase: function () { return state.selected === 1 ? 2 : 1; },
      pointer: function () { return state.selected === 1 ? '② 오른쪽 빈칸을 누르세요' : '① 막대 조각을 누르세요'; },
      targets: function () {
        if (state.selected !== 1) return tutPiece(1);
        return tutCell(97);
      },
      allow: function (el) {
        if (!el || !el.closest) return false;
        if (state.selected !== 1) return !!el.closest('.bp-piece[data-slot="1"]');
        return !!el.closest('.bp-cell[data-i="97"]');
      },
      done: function () { return tutIs(!state.pieces[1] && state.lines >= 1 && !state.clearing); },
      wrong: function () {
        if (state.selected !== 1) return '지금은 반짝이는 두 번째 조각(가로 세 칸 막대)을 먼저 누르세요.';
        return '이제 반짝이는 맨 아래 줄의 오른쪽 빈칸을 눌러 막대를 놓으세요. 맨 아래 줄이 완성돼 지워져요.';
      }
    },
    {
      tag: '한 번에 3줄',
      what: '세 번째 조각(2×2 정사각형)을 누르고, 오른쪽 아래 모서리에 놓으세요.',
      why: '이번엔 가로 1줄과 세로 2줄이 동시에 꽉 차서 한 번에 3줄이 지워져요. 가로·세로를 함께 노리면 점수가 훨씬 커져요.',
      targetLabel: '2×2 정사각형',
      phase: function () { return state.selected === 2 ? 2 : 1; },
      pointer: function () { return state.selected === 2 ? '② 오른쪽 아래 모서리를 누르세요' : '① 정사각형 조각을 누르세요'; },
      targets: function () {
        if (state.selected !== 2) return tutPiece(2);
        return tutCell(88);
      },
      allow: function (el) {
        if (!el || !el.closest) return false;
        if (state.selected !== 2) return !!el.closest('.bp-piece[data-slot="2"]');
        return !!el.closest('.bp-cell[data-i="88"]');
      },
      done: function () { return tutIs(!state.pieces[2] && state.lines >= 4 && !state.clearing); },
      onDone: function () {
        // 다음 단계(큰 조각 자리 남기기)를 위해 새 조각 세트를 지정합니다.
        state.pieces = [{ shapeId: 'sq3_0', color: 4 }, { shapeId: 'h2_0', color: 5 }, { shapeId: 'L3_0', color: 6 }];
        state.selected = -1; state.just = []; state.combo = 0;
        renderAll();
      },
      wrong: function () {
        if (state.selected !== 2) return '지금은 반짝이는 세 번째 조각(2×2 정사각형)을 먼저 누르세요.';
        return '이제 반짝이는 오른쪽 아래 모서리 칸을 눌러 2×2 조각을 놓으세요. 3줄이 한 번에 지워져요.';
      }
    },
    {
      tag: '큰 조각 대비',
      what: '큰 3×3 정사각형 조각이 나왔어요. 첫 번째 조각을 누르고, 왼쪽 위 맨 윗줄 왼쪽 끝에 놓으세요.',
      why: '큰 조각은 9칸이 한 번에 필요해서 자리가 좁으면 아예 놓을 수 없어요. 판 한쪽(왼쪽 위)에 넓은 빈 공간을 미리 남겨 두면 큰 조각이 나와도 막히지 않아요.',
      targetLabel: '3×3 정사각형',
      phase: function () { return state.selected === 0 ? 2 : 1; },
      pointer: function () { return state.selected === 0 ? '② 왼쪽 위 맨 윗줄 끝을 누르세요' : '① 3×3 조각을 누르세요'; },
      targets: function () {
        if (state.selected !== 0) return tutPiece(0);
        return tutCell(0);
      },
      allow: function (el) {
        if (!el || !el.closest) return false;
        if (state.selected !== 0) return !!el.closest('.bp-piece[data-slot="0"]');
        return !!el.closest('.bp-cell[data-i="0"]');
      },
      done: function () { return tutIs(!state.pieces[0] && state.board[0] !== 0 && state.board[11] !== 0 && state.board[22] !== 0); },
      wrong: function () {
        if (state.selected !== 0) return '지금은 반짝이는 3×3 큰 조각을 먼저 누르세요.';
        return '이제 반짝이는 왼쪽 위 맨 윗줄 왼쪽 끝 칸을 눌러 큰 조각을 놓으세요.';
      }
    },
    { final: true, doneText: '조각 고르기·놓기, 가로 1줄 지우기, 가로·세로 3줄을 한 번에 지우기, 큰 조각을 위한 빈 공간 남기기까지 해 봤어요. 이제 실전 한 판을 시작해 보세요!' }
  ];

  MD.tutorial.register({
    game: 'block-puzzle', steps: tutSteps,
    mount: function () { return cellsEl; },
    enter: tutEnter, exit: tutExit, restart: tutRestart, playReal: tutPlayReal
  });
  var btnLearn = document.getElementById('btn-learn');
  if (btnLearn) btnLearn.addEventListener('click', function () { MD.tutorial.toggle(); });

  // 검증용 훅 (?test=1 일 때만)
  if (/[?&]test=1\b/.test(window.location.search)) {
    window.__mdTest = {
      state: function () { return state; },
      shapes: function () { return SHAPES.map(function (s) { return { id: s.id, name: s.name, rows: s.rows, cols: s.cols, size: s.size }; }); },
      newGame: function (opts) { newGame(opts || {}); },
      startDaily: function (dk) { startDaily(dk); },
      setBoard: function (board, pieces, opts) {
        opts = opts || {};
        var mode = MODES[opts.mode] ? opts.mode : 'classic';
        var size = MODES[mode].size;
        if (clearTimer) { clearTimeout(clearTimer); clearTimer = 0; }
        if (MD.hideHintBubble) MD.hideHintBubble();
        if (MD.hideOverlay) MD.hideOverlay(overlay);
        MD.clearEnded();
        var b = new Array(size * size).fill(0);
        for (var i = 0; i < board.length && i < b.length; i++) b[i] = board[i] | 0;
        state = {
          mode: mode, size: size, daily: mode === 'daily', dailyKey: (mode === 'daily') ? (opts.dailyKey || MD.dateKey()) : null,
          seed: opts.seed != null ? (opts.seed >>> 0) : 12345, board: b, pieces: validPieces(pieces) || [null, null, null],
          setIndex: opts.setIndex != null ? opts.setIndex : 1,
          score: opts.score || 0, lines: opts.lines || 0, moves: opts.moves || 0, placed: opts.placed || 0, combo: opts.combo || 0,
          elapsed: opts.elapsed || 0, _t0: null, over: false, selected: -1, hint: null, clearing: null, pending: null, just: []
        };
        history = [];
        preview = null;
        drag = null;
        layout();
        renderAll();
      },
      place: function (slot, r, c) { return tryPlace(slot, r, c); },
      select: function (slot) { toggleSelect(slot); },
      undo: function () { undo(); },
      showHint: showHint,
      computeHint: computeHint,
      hintInfo: function () { return state && state.hint ? { slot: state.hint.slot, r: state.hint.r, c: state.hint.c, final: !!state.hint.final, cells: state.hint.cells.slice() } : null; },
      previewInfo: function () { return preview ? { slot: preview.slot, r: preview.r, c: preview.c, valid: !!preview.valid } : null; },
      lift: function () { var m = boardMetrics(); return { mouse: Math.round(m.cell * 1.1), touch: Math.round(m.cell * 1.9), cell: m.cell, gap: m.gap }; },
      cellCenter: function (r, c) {
        var m = boardMetrics();
        return { x: m.rect.left + m.pad + c * m.step + m.cell / 2, y: m.rect.top + m.pad + r * m.step + m.cell / 2 };
      },
      slotCenter: function (slot) {
        var el = trayEl.querySelector('.bp-piece[data-slot="' + slot + '"]');
        if (!el) return null;
        var r = el.getBoundingClientRect();
        return { x: r.left + r.width / 2, y: r.top + r.height / 2 };
      },
      gameOver: function () { gameOver(); },
      saved: function () { return MD.get(SAVE_KEY, null); },
      sceneState: function () { return serializeSave(); },
      restoreSave: function (sv) { return restoreFromSave(sv); },
      shareInfo: function () { return shareInfoFn(); },
      best: function () { return getBestMap(); },
      lineScore: function (L) { return lineScore(L); },
      clearMs: CLEAR_MS
    };
  }
})();
