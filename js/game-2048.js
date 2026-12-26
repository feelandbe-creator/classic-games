// =========================================================================
// Hey, My Brain! — 2048 (숫자 합치기)
//  · 보드를 위·아래·왼쪽·오른쪽으로 밀어 같은 숫자 타일을 합쳐 2048 타일을 만드는 퍼즐.
//  · 일반 4×4 / 넓은 판 5×5 / 오늘의 도전(날짜 시드 · 4×4).
//  · 조작: PC 방향키 + 터치 스와이프 + 화면 방향 패드(모바일 자동 · 설정으로 켜고 끄기).
//  · 부드러운 타일 슬라이드·합체 애니메이션, 고득점 타일(128~2048) 달성 시 플로팅·사운드,
//    2048 달성 후 계속하기, 코너 전략 기반 3단계 이유 설명 힌트, 되돌리기, 자동 저장.
//  · 100% 자체 코드 · 자체 색·타일 디자인 (외부 라이브러리/이미지 없음)
// =========================================================================
(function () {
  'use strict';
  var MD = window.MD;
  if (!MD) return;

  var layoutEl = document.getElementById('g2048Layout');
  var boardEl = document.getElementById('g2048Board');
  var bgEl = document.getElementById('g2048Bg');
  var tilesEl = document.getElementById('g2048Tiles');
  var padEl = document.getElementById('g2048Pad');
  var cardEl = boardEl ? boardEl.parentElement : null;
  var overlay = document.getElementById('overlay');
  var elMsg = document.getElementById('status-msg');
  var elMode = document.getElementById('stat-mode');
  var elScore = document.getElementById('stat-score');
  var elBest = document.getElementById('stat-best');
  var elTime = document.getElementById('stat-time');
  var btnNew = document.getElementById('btn-new');
  var btnUndo = document.getElementById('btn-undo');
  var btnHint = document.getElementById('btn-hint');
  var btnDaily = document.getElementById('btn-daily');
  var btnCal = document.getElementById('btn-cal');
  var btnNormal = document.getElementById('btn-normal');
  var btnWide = document.getElementById('btn-wide');
  var btnPad = document.getElementById('btn-pad');
  if (!boardEl || !tilesEl) return;

  var SAVE_KEY = 'game-2048:save';
  var BEST_KEY = 'game-2048:best';
  var PREF_KEY = 'game-2048:mode';
  var PAD_KEY = 'game-2048:pad';
  var MAX_HISTORY = 60;
  var TARGET = 2048;
  var MILESTONES = [128, 256, 512, 1024, 2048];

  var MODES = {
    normal: { id: 'normal', name: '일반 4×4', n: 4 },
    wide: { id: 'wide', name: '넓은 판 5×5', n: 5 },
    daily: { id: 'daily', name: '오늘의 도전', n: 4 }
  };
  var MODE_KEYS = ['normal', 'wide'];

  var state = null;
  var history = [];
  var tileEls = {};
  var moveTimer = 0;
  var modePref = MODE_KEYS.indexOf(MD.get(PREF_KEY, 'normal')) !== -1 ? MD.get(PREF_KEY, 'normal') : 'normal';
  var padPref = MD.get(PAD_KEY, null); // null = 자동(모바일만 표시)

  // -----------------------------------------------------------------------
  // 1) 최고 기록 · 모드 이름 · 타이머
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
  function keyOf(st) { return st.daily ? 'daily' : st.mode; }
  function newSeed() {
    for (var i = 0; i < 40; i++) {
      var s = (Math.floor(Math.random() * 0x7FFFFFFF) | 1) >>> 0;
      if (!MD.seedWasCleared('game-2048', s)) return s;
    }
    return (Math.floor(Math.random() * 0x7FFFFFFF) | 1) >>> 0;
  }
  function rand() {
    if (!state) return Math.random();
    if (state.daily || state.seeded) {
      // 결정론적: 시드와 뽑은 횟수로 새 타일 위치·값을 정합니다(같은 날 = 같은 순서).
      var rng = MD.mulberry32((state.seed ^ Math.imul(state.spawned + 1, 0x9E3779B1)) >>> 0);
      // 소비: 위치용 2개, 값용 1개
      var a = rng(), b = rng(), c = rng();
      state._rq = [a, b, c];
      return a;
    }
    return Math.random();
  }
  function nextSpawnSpec(emptyCount) {
    if (!state) return null;
    if (state.daily || state.seeded) {
      var rng = MD.mulberry32((state.seed ^ Math.imul(state.spawned + 1, 0x9E3779B1)) >>> 0);
      var p = rng(), v = rng();
      return { posIdx: Math.floor(p * emptyCount), val: v < 0.9 ? 2 : 4 };
    }
    return { posIdx: Math.floor(Math.random() * emptyCount), val: Math.random() < 0.9 ? 2 : 4 };
  }

  // -----------------------------------------------------------------------
  // 2) 상태 · 타일 모델 · 게임 시작 · 자동 저장
  // -----------------------------------------------------------------------
  function tilesFromGrid(grid, n, startId) {
    var out = [], id = startId || 1;
    for (var i = 0; i < n * n; i++) if (grid[i]) out.push({ id: id++, v: grid[i], r: Math.floor(i / n), c: i % n });
    return { tiles: out, nextId: id };
  }
  function gridFromTiles(tiles, n) {
    var g = new Array(n * n).fill(0);
    for (var i = 0; i < tiles.length; i++) g[tiles[i].r * n + tiles[i].c] = tiles[i].v;
    return g;
  }
  function clearTileDom() {
    tileEls = {};
    if (tilesEl) tilesEl.innerHTML = '';
  }
  function buildBg(n) {
    if (!bgEl) return;
    var html = '';
    for (var i = 0; i < n * n; i++) html += '<i></i>';
    bgEl.innerHTML = html;
    bgEl.style.setProperty('--g-n', n);
  }
  function resetFx() {
    if (moveTimer) { clearTimeout(moveTimer); moveTimer = 0; }
    if (MD.hideHintBubble) MD.hideHintBubble();
    if (MD.hideOverlay) MD.hideOverlay(overlay);
    MD.clearEnded();
  }
  function spawnTileNow() {
    var n = state.n, empty = [];
    var placed = {};
    state.tiles.forEach(function (t) { placed[t.r * n + t.c] = 1; });
    for (var i = 0; i < n * n; i++) if (!placed[i]) empty.push(i);
    if (!empty.length) return null;
    var spec = nextSpawnSpec(empty.length);
    if (!spec) return null;
    var idx = empty[spec.posIdx % empty.length];
    var t = { id: state.nextId++, v: state.tut ? 2 : spec.val, r: Math.floor(idx / n), c: idx % n, isNew: true };
    state.spawned++;
    state.tiles.push(t);
    return t;
  }
  function newGame(opts) {
    opts = opts || {};
    var mode = MODES[opts.mode] ? opts.mode : (opts.daily ? 'daily' : modePref);
    if (mode === 'daily') { startDaily(opts.dailyKey); return; }
    var M = MODES[mode];
    var seed = opts.seed != null ? ((+opts.seed) >>> 0) : newSeed();
    resetFx();
    state = {
      mode: mode, n: M.n, daily: false, dailyKey: null, seed: seed, seeded: opts.seed != null,
      tiles: [], nextId: 1, score: 0, moves: 0, spawned: 0, elapsed: 0, _t0: null,
      won: false, over: false, cont: false, maxSeen: 0, hint: null, hintUsed: false,
      justMerged: [], tut: false
    };
    history = [];
    clearTileDom();
    buildBg(M.n);
    // 시작 타일 2개
    state.tut = false;
    spawnTileNow(); spawnTileNow();
    state.tiles.forEach(function (t) { t.isNew = true; });
    layout(); renderAll();
    setMsg('방향키(또는 스와이프·방향 패드)로 밀어 같은 숫자를 합쳐 2048을 만들어 보세요.');
    persistSave();
    MD.sound('deal');
  }
  function startDaily(dKey) {
    var dk = (typeof dKey === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(dKey)) ? dKey : MD.dateKey();
    var seed = MD.dailySeedInt('game-2048', dk);
    resetFx();
    state = {
      mode: 'daily', n: 4, daily: true, dailyKey: dk, seed: seed, seeded: true,
      tiles: [], nextId: 1, score: 0, moves: 0, spawned: 0, elapsed: 0, _t0: null,
      won: false, over: false, cont: false, maxSeen: 0, hint: null, hintUsed: false,
      justMerged: [], tut: false
    };
    history = [];
    clearTileDom();
    buildBg(4);
    spawnTileNow(); spawnTileNow();
    state.tiles.forEach(function (t) { t.isNew = true; });
    layout(); renderAll();
    setMsg((dk !== MD.dateKey() ? MD.dateLabel(dk) + ' ' : '') + '오늘의 도전 — 날짜로 정해진 같은 타일 순서로 시작합니다.');
    persistSave();
    MD.sound('deal');
  }
  function replaySame(overState) {
    if (!overState) return;
    if (overState.daily) startDaily(overState.dailyKey);
    else newGame({ mode: overState.mode, seed: overState.seed });
  }

  function serializeSave() {
    if (!state) return null;
    return {
      v: 1, mode: state.mode, n: state.n, daily: !!state.daily, dailyKey: state.dailyKey || null, seed: state.seed >>> 0,
      seeded: !!state.seeded, grid: gridFromTiles(state.tiles, state.n),
      score: state.score, moves: state.moves, spawned: state.spawned, elapsed: Math.round(getElapsed() * 10) / 10,
      won: !!state.won, cont: !!state.cont, maxSeen: state.maxSeen || 0, hintUsed: !!state.hintUsed,
      hist: history.slice(-30), savedAt: Date.now()
    };
  }
  function restoreFromSave(sv) {
    if (!sv || typeof sv !== 'object' || sv.over) return false;
    var mode = sv.daily ? 'daily' : (sv.mode === 'wide' ? 'wide' : 'normal');
    var n = MODES[mode].n;
    if (!Array.isArray(sv.grid) || sv.grid.length !== n * n) return false;
    var grid = sv.grid.map(function (x) { var v = x | 0; return (v > 0 && v <= 1 << 20) ? v : 0; });
    resetFx();
    var el = (typeof sv.elapsed === 'number' && sv.elapsed >= 0) ? sv.elapsed : 0;
    var tf = tilesFromGrid(grid, n, 1);
    state = {
      mode: mode, n: n, daily: mode === 'daily', dailyKey: mode === 'daily' ? (sv.dailyKey || null) : null,
      seed: (sv.seed >>> 0) || 1, seeded: mode === 'daily' || !!sv.seeded,
      tiles: tf.tiles, nextId: tf.nextId, score: Math.max(0, sv.score | 0), moves: Math.max(0, sv.moves | 0),
      spawned: Math.max(0, sv.spawned | 0), elapsed: el, _t0: el > 0 ? Date.now() : null,
      won: !!sv.won, over: false, cont: !!sv.cont, maxSeen: Math.max(0, sv.maxSeen | 0),
      hint: null, hintUsed: !!sv.hintUsed, justMerged: [], tut: false
    };
    history = (Array.isArray(sv.hist) ? sv.hist : []).filter(function (sn) {
      return sn && Array.isArray(sn.grid) && sn.grid.length === n * n;
    }).slice(-MAX_HISTORY);
    clearTileDom();
    buildBg(n);
    layout(); renderAll();
    return true;
  }
  function progressInfo() {
    if (!state || state.over) return null;
    return { title: '2048', note: modeLabel(state) + ' · ' + MD.commaNum(state.score) + '점 · ' + MD.fmtTime(getElapsed()), state: null };
  }
  function persistSave() {
    if (MD.tutorial && MD.tutorial.active()) return;
    if (!state) return;
    if (state.over) { clearSave(); return; }
    try { window.localStorage.setItem('md:' + SAVE_KEY, JSON.stringify(serializeSave())); } catch (e) { /* noop */ }
    MD.saveProgressNow('game-2048', progressInfo());
  }
  function clearSave() {
    try { window.localStorage.removeItem('md:' + SAVE_KEY); } catch (e) { /* noop */ }
    MD.clearProgress('game-2048');
  }

  // -----------------------------------------------------------------------
  // 3) 이동 규칙 — 밀기 · 합체 계산
  // -----------------------------------------------------------------------
  function computeMove(dir) {
    var n = state.n, byPos = {};
    state.tiles.forEach(function (t) { byPos[t.r * n + t.c] = t; });
    var newTiles = [], motions = [], merges = [], score = 0, changed = false;
    var lines = [], r, c, k;
    if (dir === 'left' || dir === 'right') {
      for (r = 0; r < n; r++) {
        var seq = [];
        for (k = 0; k < n; k++) { c = dir === 'left' ? k : n - 1 - k; var t = byPos[r * n + c]; if (t) seq.push(t); }
        lines.push({ horiz: true, idx: r, seq: seq });
      }
    } else {
      for (c = 0; c < n; c++) {
        var seq2 = [];
        for (k = 0; k < n; k++) { r = dir === 'up' ? k : n - 1 - k; var t2 = byPos[r * n + c]; if (t2) seq2.push(t2); }
        lines.push({ horiz: false, idx: c, seq: seq2 });
      }
    }
    lines.forEach(function (L) {
      var out = [];
      L.seq.forEach(function (t) {
        var last = out[out.length - 1];
        if (last && !last.merged && last.val === t.v) {
          last.val *= 2; last.merged = true; last.src.push(t); changed = true; score += last.val;
        } else {
          out.push({ val: t.v, merged: false, src: [t] });
        }
      });
      out.forEach(function (o, i) {
        var rr, cc;
        if (L.horiz) { rr = L.idx; cc = dir === 'left' ? i : n - 1 - i; }
        else { cc = L.idx; rr = dir === 'up' ? i : n - 1 - i; }
        if (!o.merged) {
          var t = o.src[0];
          if (t.r !== rr || t.c !== cc) changed = true;
          motions.push({ id: t.id, toR: rr, toC: cc, die: false });
          newTiles.push({ id: t.id, v: o.val, r: rr, c: cc });
        } else {
          o.src.forEach(function (s) { motions.push({ id: s.id, toR: rr, toC: cc, die: true }); });
          var nv = { id: state.nextId++, v: o.val, r: rr, c: cc, merged: true };
          newTiles.push(nv);
          merges.push({ r: rr, c: cc, v: o.val, id: nv.id });
        }
      });
    });
    return { changed: changed, newTiles: newTiles, motions: motions, merges: merges, score: score };
  }
  function hasAdjacentEqual(grid, n) {
    for (var r = 0; r < n; r++) for (var c = 0; c < n; c++) {
      var v = grid[r * n + c]; if (!v) continue;
      if (c + 1 < n && grid[r * n + c + 1] === v) return true;
      if (r + 1 < n && grid[(r + 1) * n + c] === v) return true;
    }
    return false;
  }
  function canMoveAny() {
    var g = gridFromTiles(state.tiles, state.n);
    for (var i = 0; i < g.length; i++) if (!g[i]) return true;
    return hasAdjacentEqual(g, state.n);
  }

  function snapshot() {
    return { grid: gridFromTiles(state.tiles, state.n), score: state.score, moves: state.moves, spawned: state.spawned, won: state.won, cont: state.cont, maxSeen: state.maxSeen || 0, elapsed: getElapsed() };
  }
  function pushHistory() { history.push(snapshot()); if (history.length > MAX_HISTORY) history.shift(); }
  function restoreSnapshot(sn) {
    var tf = tilesFromGrid(sn.grid, state.n, 1);
    state.tiles = tf.tiles; state.nextId = tf.nextId;
    state.score = sn.score; state.moves = sn.moves; state.spawned = sn.spawned;
    state.won = !!sn.won; state.cont = !!sn.cont; state.maxSeen = sn.maxSeen || 0;
    state.elapsed = sn.elapsed || 0; state._t0 = null; state.over = false; state.hint = null; state.justMerged = [];
  }

  function setMsg(t) { if (elMsg) elMsg.textContent = t; }
  function tilePosCenter(r, c) {
    var el = tilesEl.querySelector('.g-tile[data-r="' + r + '"][data-c="' + c + '"]');
    return el ? MD.centerOfEl(el) : null;
  }

  function move(dir) {
    if (!state || state.over) return false;
    if (moveTimer) { clearTimeout(moveTimer); moveTimer = 0; finishPendingVisual(); }
    if (MD.hintStep && MD.hintStep() > 0) MD.cancelHintFlow();
    state.hint = null;
    renderHint();
    var res = computeMove(dir);
    if (!res.changed) {
      MD.sound('invalid');
      var b = boardEl; b.classList.remove('g-shake'); void b.offsetWidth; b.classList.add('g-shake');
      setTimeout(function () { b.classList.remove('g-shake'); }, 220);
      return false;
    }
    pushHistory();
    var dirName = { up: '위쪽', down: '아래쪽', left: '왼쪽', right: '오른쪽' }[dir];
    // 1) 기존 타일들을 목표 위치로 미끄러뜨립니다(합쳐져 사라질 타일은 dying).
    var dying = [];
    res.motions.forEach(function (m) {
      var el = tileEls[m.id];
      if (!el) return;
      el.style.setProperty('--r', m.toR); el.style.setProperty('--c', m.toC);
      // 20261225h · 미끄러진 타일의 좌표 속성도 바로 맞춰 둡니다(저장 복원·접근성 라벨과 일치).
      el.dataset.r = String(m.toR); el.dataset.c = String(m.toC);
      el.setAttribute('aria-label', (m.toR + 1) + '행 ' + (m.toC + 1) + '열 ' + el.dataset.v + ' 타일');
      if (m.die) { el.classList.add('dying', 'lifted'); dying.push({ id: m.id, el: el, r: m.toR, c: m.toC }); }
    });
    state.tiles = res.newTiles;
    state.score += res.score;
    state.moves++;
    startTimer();
    // 2) 합체된 자리와 새 타일: 잠깐(110ms) 뒤에 나타나 팡 터집니다.
    var mergedIds = {};
    res.merges.forEach(function (m) { mergedIds[m.id] = m; });
    var spawn = state.tut ? null : spawnTileNow();
    state.justMerged = res.merges.slice();

    var topMilestone = 0, mergedMax = 0;
    res.merges.forEach(function (m) {
      var c = tilePosCenter(m.r, m.c);
      if (MD.floatBadge && m.v >= 8) MD.floatBadge('+' + m.v, c ? c.x : undefined, c ? c.y : undefined, { cls: m.v >= 128 ? 'gold' : '' });
      if (m.v > mergedMax) mergedMax = m.v;
      if (MILESTONES.indexOf(m.v) !== -1 && m.v > (state.maxSeen || 0)) topMilestone = m.v;
    });
    // 합체 타일·새 타일 DOM 추가 예약
    moveTimer = setTimeout(function () {
      moveTimer = 0;
      finishPendingVisual();
      afterMoveVisual(res, spawn, mergedMax, topMilestone, dirName);
    }, 115);
    // 값·점수 통계는 즉시
    updateStats();
    if (res.merges.length) {
      MD.sound(mergedMax >= 256 ? 'complete' : 'match');
      if (MD.vibrate) MD.vibrate(8);
    } else MD.sound('place');
    var msg = dirName + '으로 밀었습니다.';
    if (res.merges.length) msg += ' 합체 ' + res.merges.length + '쌍 (+' + MD.commaNum(res.score) + '점)';
    if (mergedMax >= 128) msg += ' — ' + mergedMax + ' 타일!';
    setMsg(msg);
    return true;
  }
  var pendingRes = null, pendingSpawn = null;
  function finishPendingVisual() {
    if (!state) return;
    // 예약된 합체 타일·새 타일 DOM 을 만듭니다. (아직 없으면)
    state.tiles.forEach(function (t) {
      if (!tileEls[t.id]) {
        var el = addTileEl(t, t.merged ? 'mergepop' : (t.isNew ? 'new' : ''));
        t.isNew = false; t.merged = false;
      }
    });
    // 사라질 타일(el.dying) 제거
    Array.prototype.forEach.call(tilesEl.querySelectorAll('.g-tile.dying'), function (el) { el.remove(); });
    for (var id in tileEls) { if (tileEls[id] && !tilesEl.contains(tileEls[id])) delete tileEls[id]; }
  }
  function afterMoveVisual(res, spawn, mergedMax, topMilestone, dirName) {
    if (!state) return;
    finishPendingVisual();
    // 고득점 타일 달성 도파민
    if (mergedMax >= 64) {
      var c = null;
      for (var i = 0; i < res.merges.length; i++) if (res.merges[i].v === mergedMax) { c = tilePosCenter(res.merges[i].r, res.merges[i].c); break; }
      if (MD.comboFx && mergedMax >= 128) MD.comboFx({ chain: Math.max(1, Math.log2(mergedMax) - 6), points: mergedMax, x: c ? c.x : undefined, y: c ? c.y : undefined, always: true });
      if (MD.playComboSound && mergedMax >= 256) MD.playComboSound(2);
    }
    if (topMilestone) {
      state.maxSeen = topMilestone;
      if (MD.awardBadge && topMilestone >= 1024) { try { MD.awardBadge('first-win'); } catch (e) { /* noop */ } }
      try { awardTileXp(topMilestone); } catch (eTx) { /* noop */ }
    }
    if (mergedMax > (state.maxSeen || 0) && mergedMax < 2048) state.maxSeen = mergedMax;
    // 2048 달성
    if (!state.won && res.merges.some(function (m) { return m.v >= TARGET; })) {
      state.won = true; state.cont = true; state.maxSeen = Math.max(state.maxSeen || 0, TARGET);
      reached2048();
      return;
    }
    // 게임 종료
    if (!canMoveAny()) { gameOver(); return; }
    persistSave();
  }

  // 20261225h · 2048 높은 타일 달성 두뇌 점수(XP) — 시드마다 타일 등급별 한 번만
  var TILE_XP = { 128: 10, 256: 15, 512: 25, 1024: 40, 2048: 50 };
  function awardTileXp(v) {
    if (!TILE_XP[v] || !MD.addBrainXp || !state) return;
    var m = MD.get('game-2048:tilexp', {});
    if (!m || typeof m !== 'object') m = {};
    var key = String(state.seed != null ? state.seed : 'x');
    var prev = m[key] || 0;
    if (v <= prev) return;
    m[key] = v;
    var ks = Object.keys(m);
    if (ks.length > 80) { ks.sort(); while (ks.length > 80) delete m[ks.shift()]; }
    MD.set('game-2048:tilexp', m);
    MD.addBrainXp(TILE_XP[v], { reason: '2048:tile', game: 'game-2048' });
  }
  function addTileEl(t, cls) {
    if (tileEls[t.id] && tilesEl.contains(tileEls[t.id])) return tileEls[t.id];
    var el = document.createElement('div');
    var v = t.v;
    var tier = MILESTONES.indexOf(v) !== -1 || v < 2048 || v === 2048 ? ('t' + Math.min(v, 2048)) : 'tsuper';
    if (v > 2048) tier = 'tsuper';
    var digits = String(v).length;
    el.className = 'g-tile ' + tier + (digits >= 5 ? ' d5' : digits === 4 ? ' d4' : digits === 3 ? ' d3' : '') + (cls ? ' ' + cls : '');
    el.dataset.id = String(t.id); el.dataset.r = String(t.r); el.dataset.c = String(t.c); el.dataset.v = String(v);
    el.style.setProperty('--r', t.r); el.style.setProperty('--c', t.c);
    el.textContent = String(v);
    el.setAttribute('role', 'gridcell');
    el.setAttribute('aria-label', (t.r + 1) + '행 ' + (t.c + 1) + '열 ' + v + ' 타일');
    tilesEl.appendChild(el);
    tileEls[t.id] = el;
    return el;
  }

  // -----------------------------------------------------------------------
  // 4) 2048 달성 · 게임 종료
  // -----------------------------------------------------------------------
  function reached2048() {
    if (!state) return;
    stopTimer();
    state.hint = null;
    if (MD.cancelHintFlow && MD.hintStep && MD.hintStep() > 0) MD.cancelHintFlow();
    var t = Math.round(getElapsed());
    var st0 = MD.getStats()['game-2048'] || {};
    var winInfo = MD.recordWin('game-2048', {
      time: t, mode: keyOf(state), daily: !!state.daily, dateKey: state.dailyKey || undefined,
      label: state.daily ? '2048 · ' + MD.dailyTag(state.dailyKey) : '2048 ' + modeLabel(state),
      score: state.score, moves: state.moves, noHint: !state.hintUsed
    });
    MD.markClearedSeed('game-2048', state.seed);
    var best = MD.bestSummary(winInfo);
    var wonState = state;
    setMsg('2048 달성! 축하합니다 — 계속하기로 더 큰 타일에 도전할 수 있어요.');
    MD.sound('fanfare');
    if (MD.confetti) MD.confetti({ count: 120 });
    var showModal = function () {
      if (!state || state !== wonState) return;
      MD.showOverlay(overlay, {
        icon: 'trophy', title: '2048 달성!',
        text: (wonState.daily ? MD.dailyTag(wonState.dailyKey) : modeLabel(wonState)) + ' — 2048 타일을 만들었습니다! ' + MD.fmtTime(t) + ' · ' + wonState.moves + '수',
        best: best,
        stats: [
          { label: '점수', value: MD.commaNum(wonState.score) + '점', cls: 'gold' },
          { label: '이동', value: wonState.moves + '수' },
          { label: '시간', value: MD.fmtTime(t) }
        ],
        buttons: [
          { label: '계속하기', cls: 'primary', onClick: function () { continueAfter2048(wonState); } },
          { label: '새 게임', cls: '', onClick: function () { if (state === wonState) newGame({ mode: modePref }); } },
          { label: '이 게임 한 번 더', cls: '', onClick: function () { if (state === wonState) replaySame(wonState); } }
        ]
      });
    };
    setTimeout(showModal, 480);
  }
  function continueAfter2048(wonState) {
    if (!state || state !== wonState) return;
    MD.hideOverlay(overlay);
    state.won = true; state.cont = true; state.over = false;
    if (!state._t0) state._t0 = Date.now();
    setMsg('계속 도전 중 — 더 큰 타일을 만들어 보세요.');
    renderAll();
    persistSave();
  }
  function gameOver() {
    if (!state || state.over) return;
    stopTimer();
    state.over = true; state.hint = null;
    if (MD.cancelHintFlow && MD.hintStep && MD.hintStep() > 0) MD.cancelHintFlow();
    var k = keyOf(state);
    var score = state.score;
    var prevBest = getBest(k);
    var isNewBest = score > prevBest;
    if (isNewBest) setBest(k, score);
    var best = Math.max(prevBest, score);
    var t = Math.round(getElapsed());
    var maxTile = 0;
    state.tiles.forEach(function (x) { if (x.v > maxTile) maxTile = x.v; });
    clearSave();
    MD.markClearedSeed('game-2048', state.seed);
    if (!state.won) {
      MD.recordLose('game-2048', {
        time: t, mode: k, daily: !!state.daily, dateKey: state.daily ? (state.dailyKey || undefined) : undefined,
        label: '2048 · ' + modeLabel(state) + (state.daily ? ' · ' + MD.dailyTag(state.dailyKey) : '')
      });
    }
    var overState = state;
    var wasDaily = !!state.daily;
    renderAll();
    setMsg((isNewBest ? '신기록! ' : '게임 종료 — ') + modeLabel(state) + ' · ' + MD.commaNum(score) + '점 · 최대 ' + maxTile + ' 타일');
    var againNew = function () { newGame({ mode: modePref, seed: newSeed() }); };
    var againReplay = function () { if (state === overState) replaySame(overState); };
    var bestBanner = null;
    if (MD.bestSummary) {
      var scoreInfo = { newScore: isNewBest, scoreDelta: (isNewBest && prevBest > 0) ? (score - prevBest) : 0, firstScore: isNewBest && prevBest <= 0 };
      bestBanner = MD.bestSummary(scoreInfo);
      if (scoreInfo.scoreDelta > 0 && MD.overtakeFx) { try { MD.overtakeFx(scoreInfo, 'game-2048'); } catch (eOv) { /* noop */ } }
    } else if (isNewBest) bestBanner = { label: '새 최고 기록!', text: prevBest > 0 ? ('기존보다 +' + MD.commaNum(score - prevBest) + '점') : '점수 첫 기록' };
    MD.showOverlay(overlay, {
      icon: isNewBest ? 'trophy' : 'flag',
      title: isNewBest ? '신기록!' : '게임 종료',
      text: modeLabel(state) + ' · 더 이상 움직일 수 있는 방향이 없습니다. (최대 ' + maxTile + ' 타일)',
      best: bestBanner,
      encourage: isNewBest ? '아깝다! 이 기세로 이 게임 한 번 더 도전해 보세요 — 최고 기록을 또 넘길 수 있어요.'
        : '아깝다! 가장 큰 타일을 한쪽 구석에 두고 한 방향 위주로 밀면 더 높은 점수를 낼 수 있어요.',
      stats: [
        { label: '점수', value: MD.commaNum(score) + '점', cls: 'gold' },
        { label: '최대 타일', value: String(maxTile) },
        { label: '이동', value: state.moves + '수' },
        { label: '최고', value: MD.commaNum(best) + '점' }
      ],
      buttons: MD.endModalButtons(overlay, { onNew: againNew, onReplay: againReplay })
    });
    MD.markEnded({ daily: wasDaily, onNew: againNew, onReplay: againReplay });
  }

  function undo() {
    if (!state) return false;
    if (state.over) { MD.toast('게임이 끝났습니다 — 새 게임을 시작해 주세요.'); return false; }
    if (!history.length) { MD.toast('되돌릴 수 있는 수가 없습니다.'); return false; }
    if (MD.cancelHintFlow && MD.hintStep && MD.hintStep() > 0) MD.cancelHintFlow();
    if (moveTimer) { clearTimeout(moveTimer); moveTimer = 0; }
    var sn = history.pop();
    restoreSnapshot(sn);
    MD.sound('undo');
    setMsg('한 수 되돌렸습니다. (점수 ' + MD.commaNum(state.score) + '점)');
    renderAll(); persistSave();
    return true;
  }

  // -----------------------------------------------------------------------
  // 5) 3단계 이유 설명 힌트 — 코너(구석) 전략
  // -----------------------------------------------------------------------
  function snakeWeight(n, anchor) {
    // anchor 구석에서 시작하는 뱀 모양 순서 가중치(가장 큰 타일이 구석에 모이도록)
    var w = new Array(n * n).fill(0);
    var order = 0;
    for (var r = 0; r < n; r++) {
      var rr = anchor.indexOf('b') === 0 ? n - 1 - r : r;
      for (var k = 0; k < n; k++) {
        var c = (r % 2 === 0) ? (anchor.indexOf('r') === 1 ? n - 1 - k : k) : (anchor.indexOf('r') === 1 ? k : n - 1 - k);
        w[rr * n + c] = Math.pow(0.52, order);
        order++;
      }
    }
    return w;
  }
  var SNAKE_CACHE = {};
  function getSnake(n, anchor) {
    var k = n + anchor;
    if (!SNAKE_CACHE[k]) SNAKE_CACHE[k] = snakeWeight(n, anchor);
    return SNAKE_CACHE[k];
  }
  function evalDir(dir) {
    var n = state.n;
    var res = computeMove(dir);
    if (!res.changed) return null;
    var g = gridFromTiles(res.newTiles, n);
    // 빈 칸에 새 타일이 하나 생긴다고 보고 가장 작은 2를 놓되, 평가는 빈 칸 수로 완만하게
    var empty = 0, maxV = 0, i;
    for (i = 0; i < g.length; i++) { if (!g[i]) empty++; else if (g[i] > maxV) maxV = g[i]; }
    var bestSnake = 0;
    ['tl', 'tr', 'bl', 'br'].forEach(function (a) {
      var w = getSnake(n, a), s = 0;
      for (var j = 0; j < g.length; j++) s += g[j] * w[j];
      if (s > bestSnake) bestSnake = s;
    });
    var cornerBonus = 0;
    var corners = [g[0], g[n - 1], g[(n - 1) * n], g[n * n - 1]];
    for (i = 0; i < 4; i++) if (corners[i] === maxV && maxV > 0) cornerBonus = maxV * 3;
    var smooth = 0;
    for (var r = 0; r < n; r++) for (var c = 0; c < n; c++) {
      var v = g[r * n + c]; if (!v) continue;
      if (c + 1 < n && g[r * n + c + 1]) smooth -= Math.abs(v - g[r * n + c + 1]) * 0.6;
      if (r + 1 < n && g[(r + 1) * n + c]) smooth -= Math.abs(v - g[(r + 1) * n + c]) * 0.6;
    }
    var ev = res.score * 1.4 + empty * 16 + bestSnake * 0.02 + cornerBonus + smooth;
    return { dir: dir, ev: ev, res: res, empty: empty, merges: res.merges.length, maxV: maxV, corner: cornerBonus > 0 };
  }
  function computeHint() {
    if (!state || state.over) return null;
    var dirs = ['up', 'down', 'left', 'right'], best = null;
    dirs.forEach(function (d) {
      var e = evalDir(d);
      if (e && (!best || e.ev > best.ev)) best = e;
    });
    return best;
  }
  function showHint() {
    if (!state) return;
    if (state.over) { MD.toast('게임이 끝났습니다 — 새 게임을 시작해 주세요.'); return; }
    if (MD.hintBlocked && MD.hintBlocked()) { MD.toast('무힌트 챌린지 중에는 힌트를 쓸 수 없어요 — 챌린지를 끄면 다시 사용할 수 있어요.'); return; }
    state.hintUsed = true;
    var h = computeHint();
    if (!h) { setMsg('지금은 어느 방향으로도 움직일 수 없어요.'); if (MD.hintBubble) MD.hintBubble('지금은 어느 방향으로도 움직일 수 없어요.'); return; }
    var word = { up: '위쪽(↑)', down: '아래쪽(↓)', left: '왼쪽(←)', right: '오른쪽(→)' }[h.dir];
    var where = word + '으로 밀어 보세요 — 힌트가 고른 방향이에요.';
    var whyParts = [];
    var mergedVals = h.res ? h.res.merges.map(function (m) { return m.v; }) : [];
    if (mergedVals.length) whyParts.push('같은 숫자가 만나 ' + mergedVals.map(function (v) { return v + ' 타일'; }).join(', ') + '(이) 만들어져요');
    if (h.corner) whyParts.push('가장 큰 ' + h.maxV + ' 타일이 구석에 그대로 남아요');
    else whyParts.push('가장 큰 ' + h.maxV + ' 타일이 구석 쪽으로 모이도록 줄이 정리돼요');
    whyParts.push('빈 칸이 ' + h.empty + '칸 남아 다음 타일을 놓을 자리가 ' + (h.empty >= state.n ? '넉넉해요' : '조금은 있어요'));
    var why = whyParts.join('. ') + '. 2048은 가장 큰 타일을 한쪽 구석에 두고 한 방향 위주로 미는 것이 핵심이에요.';
    var answer = word + '으로 밀기 — 방향 패드의 버튼을 누르거나 키보드 ' + { up: '↑', down: '↓', left: '←', right: '→' }[h.dir] + '를 누르세요 (스와이프도 돼요). 노란 화살표로 강조된 방향입니다.';
    state.hint = { dir: h.dir, final: false };
    MD.sound('select');
    renderHint();
    setMsg('힌트 1단계 · ' + where);
    MD.hintFlow({
      where: where, why: why, answer: answer,
      onStep: function (step) {
        if (!state || state.over) return;
        if (state.hint) state.hint = { dir: h.dir, final: step >= 2 };
        renderHint();
        if (step === 0) setMsg('힌트 1단계 · ' + where);
        else if (step === 1) setMsg('힌트 2단계 · ' + why);
        else setMsg('힌트 3단계 · ' + answer);
      },
      onClose: function () { if (state && !state.over) { state.hint = null; renderHint(); } }
    });
  }

  // -----------------------------------------------------------------------
  // 6) 렌더링
  // -----------------------------------------------------------------------
  var hintArrowEl = null;
  function ensureHintArrow() {
    if (hintArrowEl) return hintArrowEl;
    hintArrowEl = document.createElement('div');
    hintArrowEl.id = 'g2048HintArrow';
    hintArrowEl.className = 'g2048-hint-arrow';
    hintArrowEl.hidden = true;
    hintArrowEl.setAttribute('aria-hidden', 'true');
    (cardEl || boardEl).appendChild(hintArrowEl);
    return hintArrowEl;
  }
  function renderHint() {
    var h = state && state.hint;
    var el = ensureHintArrow();
    if (h && h.dir) {
      var glyph = { up: '↑', down: '↓', left: '←', right: '→' }[h.dir];
      var word = { up: '위로 밀기', down: '아래로 밀기', left: '왼쪽으로 밀기', right: '오른쪽으로 밀기' }[h.dir];
      el.hidden = false;
      el.className = 'g2048-hint-arrow dir-' + h.dir + (h.final ? ' final' : '');
      el.innerHTML = '<span class="gha-arrow">' + glyph + '</span><span class="gha-text">' + word + '</span>';
    } else { el.hidden = true; el.innerHTML = ''; }
    if (layoutEl) {
      layoutEl.classList.toggle('hint-up', !!(h && h.dir === 'up'));
      layoutEl.classList.toggle('hint-down', !!(h && h.dir === 'down'));
      layoutEl.classList.toggle('hint-left', !!(h && h.dir === 'left'));
      layoutEl.classList.toggle('hint-right', !!(h && h.dir === 'right'));
    }
    Array.prototype.forEach.call(padEl ? padEl.querySelectorAll('.g2048-dir') : [], function (b) {
      b.classList.toggle('hint-dir', !!(h && h.dir === b.dataset.dir));
    });
  }
  function renderAll() {
    if (!state) return;
    clearTileDom();
    state.tiles.forEach(function (t) { addTileEl(t, t.isNew ? 'new' : ''); t.isNew = false; t.merged = false; });
    updateStats();
    renderHint();
  }
  function updateStats() {
    if (!state) return;
    var k = keyOf(state);
    if (elMode) elMode.textContent = modeLabel(state);
    if (elScore) elScore.textContent = MD.commaNum(state.score);
    if (elBest) elBest.textContent = MD.commaNum(Math.max(getBest(k), state.score));
    if (elTime) elTime.textContent = MD.fmtTime(getElapsed());
    if (btnUndo) btnUndo.disabled = !history.length || state.over;
    if (btnNormal) btnNormal.setAttribute('aria-pressed', state.mode === 'normal' ? 'true' : 'false');
    if (btnWide) btnWide.setAttribute('aria-pressed', state.mode === 'wide' ? 'true' : 'false');
    if (btnDaily) btnDaily.setAttribute('aria-pressed', state.daily ? 'true' : 'false');
    syncPad();
  }
  function isMobileLike() { return MD.isMobileLike ? MD.isMobileLike() : (window.innerWidth <= 720); }
  function padWanted() {
    if (state && state.tut) return true;
    if (padPref === true) return true;
    if (padPref === false) return false;
    return isMobileLike();
  }
  function syncPad() {
    if (!padEl) return;
    var show = padWanted();
    padEl.hidden = !show;
    if (btnPad) { btnPad.setAttribute('aria-pressed', show ? 'true' : 'false'); btnPad.classList.toggle('on', show); }
  }

  // -----------------------------------------------------------------------
  // 7) 레이아웃 — 판 크기(칸·간격)를 화면에 맞춥니다
  // -----------------------------------------------------------------------
  var lastCell = 84, lastGap = 10;
  function layout() {
    if (!state) return;
    var n = state.n;
    var land = MD.landscapeCompact && MD.landscapeCompact();
    var vw = window.innerWidth || document.documentElement.clientWidth || 390;
    if (window.screen && window.screen.width && window.screen.width < vw) vw = window.screen.width;
    var vh = window.innerHeight || document.documentElement.clientHeight || 800;
    var gap = n >= 5 ? 8 : 10;
    var cell;
    if (land) {
      var padSide = padWanted() ? 150 : 0;
      cell = Math.floor((vh - 30 - gap * (n - 1)) / n);
      cell = Math.min(cell, Math.floor((vw - 60 - padSide - gap * (n - 1)) / n));
      cell = Math.max(30, Math.min(cell, 88));
    } else {
      var mobile = vw <= 720;
      var maxW = mobile ? Math.min(vw - 24, 440) : Math.min(vw - 60, 520);
      cell = Math.floor((maxW - 16 - gap * (n - 1)) / n);
      cell = Math.min(cell, mobile ? 76 : 96);
      // 화면 높이에 맞춰 조정(아래 방향 패드·상태 줄 공간 확보)
      var top = 0;
      try { top = boardEl.getBoundingClientRect().top + (window.pageYOffset || 0); } catch (e) { top = 0; }
      var padH = padWanted() && mobile ? 160 : 0;
      var availH = Math.max(220, vh - Math.min(top, vh * 0.5) - 130 - padH);
      var fit = Math.floor((availH - 16 - gap * (n - 1)) / n);
      if (fit > 24 && fit < cell) cell = fit;
      cell = Math.max(mobile ? 46 : 64, cell);
    }
    lastCell = cell; lastGap = gap;
    layoutEl.style.setProperty('--g-cell', cell + 'px');
    layoutEl.style.setProperty('--g-gap', gap + 'px');
    layoutEl.style.setProperty('--g-n', n);
    boardEl.style.setProperty('--g-cell', cell + 'px');
    boardEl.style.setProperty('--g-gap', gap + 'px');
    boardEl.style.setProperty('--g-n', n);
    boardEl.setAttribute('data-n', n);
    boardEl.setAttribute('aria-label', '2048 판 ' + n + '×' + n);
  }
  var resizeTimer = 0;
  window.addEventListener('resize', function () {
    if (resizeTimer) clearTimeout(resizeTimer);
    resizeTimer = setTimeout(function () { resizeTimer = 0; layout(); if (state) renderHint(); }, 70);
  });
  window.MD_LAYOUT_REFRESH = function () { try { layout(); if (state) renderHint(); } catch (e) { /* noop */ } };

  // -----------------------------------------------------------------------
  // 8) 입력 — 키보드 · 스와이프 · 방향 패드
  // -----------------------------------------------------------------------
  document.addEventListener('keydown', function (e) {
    if (!state) return;
    if (e.target && /INPUT|TEXTAREA|SELECT/.test(e.target.tagName)) return;
    if ((e.ctrlKey || e.metaKey) && e.key && e.key.toLowerCase() === 'z') { e.preventDefault(); undo(); return; }
    if (e.ctrlKey || e.metaKey || e.altKey) return;
    var dir = { ArrowUp: 'up', ArrowDown: 'down', ArrowLeft: 'left', ArrowRight: 'right', w: 'up', s: 'down', a: 'left', d: 'right', W: 'up', S: 'down', A: 'left', D: 'right' }[e.key];
    if (dir) { e.preventDefault(); move(dir); return; }
    if (e.key === 'Escape') { state.hint = null; if (MD.cancelHintFlow) MD.cancelHintFlow(); renderHint(); }
  });
  var swipe = null;
  boardEl.addEventListener('pointerdown', function (e) {
    if (!state || state.over) return;
    if (e.button != null && e.button !== 0 && e.pointerType === 'mouse') return;
    swipe = { x: e.clientX, y: e.clientY, id: e.pointerId };
    try { boardEl.setPointerCapture(e.pointerId); } catch (e2) { /* noop */ }
  });
  boardEl.addEventListener('pointerup', function (e) {
    if (!swipe) return;
    var dx = e.clientX - swipe.x, dy = e.clientY - swipe.y;
    swipe = null;
    if (Math.max(Math.abs(dx), Math.abs(dy)) < 22) return;
    var dir = Math.abs(dx) > Math.abs(dy) ? (dx < 0 ? 'left' : 'right') : (dy < 0 ? 'up' : 'down');
    move(dir);
  });
  boardEl.addEventListener('pointercancel', function () { swipe = null; });
  if (padEl) padEl.addEventListener('click', function (e) {
    var b = e.target && e.target.closest ? e.target.closest('.g2048-dir') : null;
    if (!b) return;
    move(b.dataset.dir);
  });

  if (btnNew) btnNew.addEventListener('click', function () { newGame({ mode: modePref }); });
  if (btnUndo) btnUndo.addEventListener('click', undo);
  if (btnHint) btnHint.addEventListener('click', showHint);
  if (btnDaily) btnDaily.addEventListener('click', function () { startDaily(MD.dateKey()); });
  if (btnCal) btnCal.addEventListener('click', function () { MD.openDailyCal('game-2048'); });
  if (btnNormal) btnNormal.addEventListener('click', function () { setMode('normal'); });
  if (btnWide) btnWide.addEventListener('click', function () { setMode('wide'); });
  if (btnPad) btnPad.addEventListener('click', function () {
    padPref = !padWanted();
    MD.set(PAD_KEY, padPref ? '1' : '0');
    syncPad(); layout(); renderHint();
    MD.toast(padPref ? '방향 패드 켜짐 — 화면의 화살표 버튼으로 타일을 밀 수 있습니다.' : '방향 패드 꺼짐 — 방향키·스와이프로 조작합니다.');
  });
  function setMode(m) {
    modePref = m; MD.set(PREF_KEY, m);
    newGame({ mode: m });
    MD.toast(MODES[m].name + (m === 'wide' ? ' — 5×5 넓은 판에서 시작합니다.' : ' — 4×4 판에서 시작합니다.'));
  }
  MD.setRestartGuard(function () { return (state && !state.over && state.moves >= 3) ? state.moves : 0; });

  MD.bindSoundToggle(document.getElementById('btn-sound'));

  MD.setChallengeHooks && MD.setChallengeHooks({
    freeze: function () {
      if (!state || state.over) return false;
      stopTimer(); state.over = true; state.hint = null;
      if (MD.cancelHintFlow && MD.hintStep && MD.hintStep() > 0) MD.cancelHintFlow();
      clearSave(); renderAll();
      return true;
    },
    onNew: function () { newGame({ mode: modePref }); },
    onReplay: function () { if (state) replaySame(state); }
  });

  // -----------------------------------------------------------------------
  // 9) 시작: 장면 → 공유 → 이어하기 → 날짜 → 자동 저장 복원 → 새 게임
  // -----------------------------------------------------------------------
  var didInit = false;
  var initScene = MD.takeSceneFromQuery('game-2048');
  if (initScene && restoreFromSave(initScene.state)) { setMsg('📌 저장한 장면을 불러왔습니다 — 이어서 밀어 보세요.'); didInit = true; }
  var initShare = MD.shareQuery();
  if (!didInit && initShare.has) {
    if (initShare.mode === 'daily' || initShare.daily) startDaily(initShare.daily || MD.dateKey());
    else newGame({ mode: initShare.mode === 'wide' ? 'wide' : 'normal', seed: initShare.seed });
    MD.toast('🔗 공유된 판으로 시작했습니다 — 같은 타일 순서에 도전해 보세요.');
    didInit = true;
  }
  if (!didInit && MD.qStr('resume') === '1') {
    var svR = MD.get(SAVE_KEY, null);
    if (svR && restoreFromSave(svR)) { MD.toast('↩ 하던 판을 이어서 엽니다.'); didInit = true; }
  }
  if (!didInit) {
    var initDaily = MD.dailyFromQuery();
    if (initDaily) { startDaily(initDaily); if (initDaily !== MD.dateKey()) MD.toast('📅 ' + MD.dateLabel(initDaily) + ' 도전 — 그날의 타일 순서를 불러왔습니다.'); didInit = true; }
  }
  if (!didInit) {
    var saved = MD.get(SAVE_KEY, null);
    if (saved && restoreFromSave(saved)) {
      setMsg('이어서 하기 — 자동 저장해 둔 판을 불러왔습니다. (점수 ' + MD.commaNum(state.score) + '점 · ' + state.moves + '수)');
      MD.toast('↩ 저장해 둔 판을 이어서 엽니다.');
    } else {
      newGame({ mode: modePref });
    }
  }

  MD.setSceneProvider(function () {
    if (!state || state.over) return null;
    return { game: 'game-2048', title: '2048', note: modeLabel(state) + ' · ' + MD.commaNum(state.score) + '점 · ' + MD.fmtTime(getElapsed()), state: serializeSave() };
  });
  var shareInfoFn = function () {
    if (!state) return null;
    return {
      game: 'game-2048', gameName: '2048', seed: state.seed,
      mode: state.daily ? 'daily' : state.mode, modeLabel: modeLabel(state),
      daily: !!state.daily, dateKey: state.dailyKey || undefined
    };
  };
  MD.setShareInfo(shareInfoFn);
  window.addEventListener('pagehide', function () { if (state && !state.over) persistSave(); });
  document.addEventListener('visibilitychange', function () { if (document.hidden && state && !state.over) persistSave(); });
  window.addEventListener('pageshow', function () { if (state) renderAll(); });
  setInterval(function () { if (state && !state.over && state._t0 && elTime) elTime.textContent = MD.fmtTime(getElapsed()); }, 500);

  // =====================================================================
  // 배우기 — 2048 실전 인터랙티브 튜토리얼 (방향 패드로 네 방향 밀기)
  // =====================================================================
  function tutBuildState() {
    var grid = [2, 2, 4, 4, 2, 2, 4, 4, 0, 0, 0, 0, 0, 0, 0, 0];
    var tf = tilesFromGrid(grid, 4, 1);
    return {
      mode: 'normal', n: 4, daily: false, dailyKey: null, seed: 0, seeded: false,
      tiles: tf.tiles, nextId: tf.nextId, score: 0, moves: 0, spawned: 0, elapsed: 0, _t0: null,
      won: false, over: false, cont: false, maxSeen: 0, hint: null, hintUsed: false, justMerged: [], tut: true
    };
  }
  var tutSaved = null, tutPadWas = null;
  function tutEnter() {
    if (moveTimer) { clearTimeout(moveTimer); moveTimer = 0; }
    if (MD.hideHintBubble) MD.hideHintBubble();
    if (MD.hideOverlay) MD.hideOverlay(overlay);
    tutSaved = { state: state, history: history.slice() };
    state = tutBuildState();
    history = [];
    clearTileDom();
    buildBg(4);
    layout(); renderAll();
    setMsg('배우기 — 반짝이는 방향 버튼을 차례로 눌러 보세요.');
  }
  function tutExit() {
    if (moveTimer) { clearTimeout(moveTimer); moveTimer = 0; }
    if (tutSaved) { state = tutSaved.state; history = tutSaved.history; tutSaved = null; }
    if (overlay) MD.hideOverlay(overlay);
    clearTileDom();
    if (state) { buildBg(state.n); layout(); renderAll(); }
  }
  function tutRestart() {
    state = tutBuildState(); history = [];
    clearTileDom(); buildBg(4); layout(); renderAll();
    setMsg('배우기 — 반짝이는 방향 버튼을 차례로 눌러 보세요.');
  }
  function tutPlayReal() { newGame({ mode: modePref }); }
  function padBtn(dir) { return padEl ? padEl.querySelector('.g2048-dir[data-dir="' + dir + '"]') : null; }
  function gval(r, c) { var g = gridFromTiles(state.tiles, state.n); return g[r * state.n + c]; }
  var tutSteps = [
    {
      tag: '방향 선택',
      what: '방향 패드의 왼쪽(←) 단추를 누르세요.',
      why: '왼쪽으로 밀면 같은 숫자 타일이 서로 만나 하나로 합쳐져요. 2와 2가 만나 4, 4와 4가 만나 8이 돼요. 한 번 밀면 타일은 한 번만 합쳐져요.',
      targetLabel: '왼쪽(←) 단추',
      targets: function () { return padBtn('left'); },
      allow: function (el) { return !!(el && el.closest && el.closest('.g2048-dir[data-dir="left"]')); },
      done: function () { return state.moves >= 1 && gval(0, 0) === 4 && gval(0, 1) === 8; },
      wrong: function () { return '지금은 반짝이는 왼쪽(←) 단추를 누르세요.'; }
    },
    {
      tag: '방향 선택',
      what: '이번엔 위쪽(↑) 단추를 누르세요.',
      why: '위로 밀면 세로줄에서 같은 숫자가 합쳐져요. 방금 왼쪽으로 밀어 만든 4끼리, 8끼리 만나 8과 16이 돼요.',
      targetLabel: '위쪽(↑) 단추',
      targets: function () { return padBtn('up'); },
      allow: function (el) { return !!(el && el.closest && el.closest('.g2048-dir[data-dir="up"]')); },
      done: function () { return state.moves >= 2 && gval(0, 0) === 8 && gval(0, 1) === 16; },
      wrong: function () { return '지금은 반짝이는 위쪽(↑) 단추를 누르세요.'; }
    },
    {
      tag: '방향 선택',
      what: '이번엔 오른쪽(→) 단추를 누르세요.',
      why: '방향을 바꾸면 타일이 그쪽 끝으로 모여요. 실전에서는 한 번 밀 때마다 빈칸에 새 타일(2 또는 4)이 하나 나타나요.',
      targetLabel: '오른쪽(→) 단추',
      targets: function () { return padBtn('right'); },
      allow: function (el) { return !!(el && el.closest && el.closest('.g2048-dir[data-dir="right"]')); },
      done: function () { return state.moves >= 3 && gval(0, 2) === 8 && gval(0, 3) === 16; },
      wrong: function () { return '지금은 반짝이는 오른쪽(→) 단추를 누르세요.'; }
    },
    {
      tag: '방향 선택',
      what: '마지막으로 아래쪽(↓) 단추를 누르세요.',
      why: '가장 큰 타일을 한쪽 구석에 두고 한 방향 위주로 밀면 판이 어지럽지 않아요. 이렇게 계속 밀어 2048 타일을 만들어 보세요.',
      targetLabel: '아래쪽(↓) 단추',
      targets: function () { return padBtn('down'); },
      allow: function (el) { return !!(el && el.closest && el.closest('.g2048-dir[data-dir="down"]')); },
      done: function () { return state.moves >= 4 && gval(3, 2) === 8 && gval(3, 3) === 16; },
      wrong: function () { return '지금은 반짝이는 아래쪽(↓) 단추를 누르세요.'; }
    },
    { final: true, doneText: '네 방향으로 밀기와 같은 숫자 합치기까지 해 봤어요. 이제 실전 한 판을 시작해 보세요!' }
  ];
  MD.tutorial.register({
    game: 'game-2048', steps: tutSteps,
    mount: function () { return boardEl; },
    enter: tutEnter, exit: tutExit, restart: tutRestart, playReal: tutPlayReal
  });
  var btnLearn = document.getElementById('btn-learn');
  if (btnLearn) btnLearn.addEventListener('click', function () { MD.tutorial.toggle(); });

  // 검증용 훅 (?test=1 일 때만)
  if (/[?&]test=1\b/.test(window.location.search)) {
    window.__mdTest = {
      state: function () { return state; },
      grid: function () { return gridFromTiles(state.tiles, state.n); },
      newGame: function (o) { newGame(o || {}); },
      startDaily: function (dk) { startDaily(dk); },
      setBoard: function (arr, opts) {
        opts = opts || {};
        var mode = MODES[opts.mode] ? opts.mode : (state ? (state.daily ? 'daily' : state.mode) : 'normal');
        var n = MODES[mode].n;
        resetFx();
        if (moveTimer) { clearTimeout(moveTimer); moveTimer = 0; }
        var g = new Array(n * n).fill(0);
        for (var i = 0; i < arr.length && i < g.length; i++) g[i] = arr[i] | 0;
        var tf = tilesFromGrid(g, n, 1);
        state = {
          mode: mode, n: n, daily: mode === 'daily', dailyKey: mode === 'daily' ? (opts.dailyKey || MD.dateKey()) : null,
          seed: opts.seed != null ? (opts.seed >>> 0) : 12345, seeded: !!opts.seeded,
          tiles: tf.tiles, nextId: tf.nextId, score: opts.score || 0, moves: opts.moves || 0, spawned: opts.spawned || 0,
          elapsed: opts.elapsed || 0, _t0: null, won: !!opts.won, over: false, cont: false, maxSeen: opts.maxSeen || 0,
          hint: null, hintUsed: false, justMerged: [], tut: !!opts.tut
        };
        history = [];
        clearTileDom(); buildBg(n); layout(); renderAll();
        return true;
      },
      move: function (dir) { return move(dir); },
      undo: function () { return undo(); },
      showHint: showHint,
      computeHint: computeHint,
      hintInfo: function () { return state && state.hint ? { dir: state.hint.dir, final: !!state.hint.final } : null; },
      rotate: function (dir) { return move(dir); },
      gameOver: function () { gameOver(); },
      reach2048: function () { state.won = true; state.cont = true; reached2048(); },
      saved: function () { return MD.get(SAVE_KEY, null); },
      sceneState: function () { return serializeSave(); },
      restoreSave: function (sv) { return restoreFromSave(sv); },
      shareInfo: function () { return shareInfoFn(); },
      best: function () { return getBestMap(); },
      tileCount: function () { return tilesEl.querySelectorAll('.g-tile').length; },
      layoutInfo: function () { return { cell: lastCell, gap: lastGap, n: state ? state.n : 0 }; },
      padVisible: function () { return !!(padEl && !padEl.hidden); }
    };
  }
})();
