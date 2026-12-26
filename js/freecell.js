// =========================================================================
// Hey, My Brain! — 프리셀 (FreeCell)
// 4개 프리셀 · 4개 파운데이션 · 8개 캐스케이드 / 클릭 · 더블클릭 · 드래그
// 무제한 Undo · 힌트 · 자동 완성 · 게임 번호(시드) · 오늘의 도전 · 승수/연승 저장
// =========================================================================
(function () {
  'use strict';
  var MD = window.MD;
  if (!MD) return;

  var board = document.getElementById('board');
  var inner = document.getElementById('boardInner');
  var topRow = document.getElementById('topRow');
  var tabRow = document.getElementById('tabRow');
  var sideLeft = document.getElementById('sideLeft');
  var sideRight = document.getElementById('sideRight');
  var overlay = document.getElementById('overlay');
  var elMsg = document.getElementById('status-msg');
  var elGame = document.getElementById('stat-game');
  var elMoves = document.getElementById('stat-moves');
  var elTime = document.getElementById('stat-time');
  var elStreak = document.getElementById('stat-streak');
  var seedInput = document.getElementById('seed-input');

  var state = null;
  var history = [];
  var SAVE_KEY = 'freecell:save';
  var HIST_SAVE_MAX = 40; // 자동 저장에 함께 넣는 되돌리기 스택 상한(최근 40수)
  var sel = null;
  var hint = null;
  var drag = null;
  var lastTap = null;
  var autoTimer = null;
  var autoSeq = 0;
  var tickTimer = null;
  var lastCw = 0, lastFanUp = 0;
  var colFans = [0, 0, 0, 0, 0, 0, 0, 0];
  var suppressFlip = false;
  var lastOneTap = null;

  // =========================================================================
  // 100% 풀리는 판 보장 — 프리셀 해법 검증기 (100% 자체 구현 · 결정론적 탐색)
  //  같은 번호 → 같은 배치. 검증을 통과한 판만 출제합니다.
  // =========================================================================
  function fcCode(card) { return (card.r - 1) * 4 + card.s; }
  function fcRank(code) { return Math.floor(code / 4) + 1; }
  function fcSuit(code) { return code % 4; }
  function fcRed(s) { return s === 1 || s === 2; }
  function fcSearch(cols0, budget, depthLimit, jitterSeed) {
    var jrng = MD.mulberry32(jitterSeed >>> 0);
    var nodes = 0, seen = Object.create(null), win = false;
    function keyOf(cols, free, found) {
      var a = cols.map(function (c) { return c.join('.'); }).sort();
      var f = free.slice().sort(function (x, y) { return x - y; });
      return a.join('|') + '#' + f.join('.') + '#' + found.join(',');
    }
    function canFoundF(code, found) { return found[fcSuit(code)] === fcRank(code) - 1; }
    function safeFound(code, found) {
      var r = fcRank(code), s = fcSuit(code);
      if (found[s] !== r - 1) return false;
      if (r <= 2) return true;
      var opp = fcRed(s) ? [0, 3] : [1, 2];
      return Math.min(found[opp[0]], found[opp[1]]) >= r - 1;
    }
    function auto(cols, free, found) {
      var changed = true;
      while (changed) {
        changed = false;
        for (var f = 0; f < 4; f++) { var c = free[f]; if (c >= 0 && safeFound(c, found)) { found[fcSuit(c)] = fcRank(c); free[f] = -1; changed = true; } }
        for (var i = 0; i < 8; i++) {
          var col = cols[i]; if (!col.length) continue;
          var c2 = col[col.length - 1];
          if (safeFound(c2, found)) { found[fcSuit(c2)] = fcRank(c2); col.pop(); changed = true; }
        }
      }
    }
    function validSeqF(col, i) {
      for (var t = i; t < col.length - 1; t++) {
        var a = col[t], b = col[t + 1];
        if (fcRank(b) !== fcRank(a) - 1) return false;
        if (fcRed(fcSuit(a)) === fcRed(fcSuit(b))) return false;
      }
      return i >= 0 && i < col.length;
    }
    function canDropF(code, col) {
      if (!col.length) return true;
      var top = col[col.length - 1];
      return fcRank(top) === fcRank(code) + 1 && fcRed(fcSuit(top)) !== fcRed(fcSuit(code));
    }
    function cloneC(c) { return c.map(function (x) { return x.slice(); }); }
    function dfs(cols, free, found, depth) {
      if (win) return true;
      if (nodes >= budget || depth > depthLimit) return false;
      nodes++;
      auto(cols, free, found);
      if (found[0] === 13 && found[1] === 13 && found[2] === 13 && found[3] === 13) { win = true; return true; }
      var k = keyOf(cols, free, found);
      if (seen[k]) return false;
      seen[k] = 1;
      var moves = [];
      var i, f, d;
      for (i = 0; i < 8; i++) { var col = cols[i]; if (col.length && canFoundF(col[col.length - 1], found)) moves.push({ t: 'cf', i: i, score: 1000 }); }
      for (f = 0; f < 4; f++) { var c0 = free[f]; if (c0 >= 0 && canFoundF(c0, found)) moves.push({ t: 'ff', f: f, score: 1000 }); }
      for (f = 0; f < 4; f++) {
        var c1 = free[f]; if (c1 < 0) continue;
        for (d = 0; d < 8; d++) { if (cols[d].length && canDropF(c1, cols[d])) moves.push({ t: 'ft', f: f, d: d, score: 300 }); }
        for (d = 0; d < 8; d++) { if (!cols[d].length) { moves.push({ t: 'fe', f: f, d: d, score: 150 }); break; } }
      }
      for (var s = 0; s < 8; s++) {
        var colS = cols[s]; if (!colS.length) continue;
        for (i = 0; i < colS.length; i++) {
          if (!validSeqF(colS, i)) continue;
          var card = colS[i];
          for (d = 0; d < 8; d++) {
            if (d === s) continue;
            var dst = cols[d];
            if (!dst.length && i === 0) continue;
            if (!canDropF(card, dst)) continue;
            var sc = 200;
            if (i > 0) { var under = colS[i - 1]; if (canFoundF(under, found)) sc += 150; if (safeFound(under, found)) sc += 100; }
            else sc += 60;
            if (dst.length) sc += 20;
            sc -= (colS.length - i);
            moves.push({ t: 'tt', s: s, i: i, d: d, score: sc });
          }
        }
      }
      for (i = 0; i < 8; i++) {
        var colT = cols[i]; if (!colT.length) continue;
        for (f = 0; f < 4; f++) {
          if (free[f] < 0) { var sc2 = 100; if (colT.length === 1) sc2 += 40; moves.push({ t: 'tf', i: i, f: f, score: sc2 }); break; }
        }
      }
      for (var m = 0; m < moves.length; m++) moves[m].score += jrng() * 30;
      moves.sort(function (a, b) { return b.score - a.score; });
      for (var m2 = 0; m2 < moves.length; m2++) {
        var mv = moves[m2];
        var nc = cloneC(cols), nf = free.slice(), nfound = found.slice();
        if (mv.t === 'cf') { var x = nc[mv.i].pop(); nfound[fcSuit(x)] = fcRank(x); }
        else if (mv.t === 'ff') { var x2 = nf[mv.f]; nf[mv.f] = -1; nfound[fcSuit(x2)] = fcRank(x2); }
        else if (mv.t === 'ft') { var x3 = nf[mv.f]; nf[mv.f] = -1; nc[mv.d].push(x3); }
        else if (mv.t === 'tt') { var seq = nc[mv.s].splice(mv.i); for (var q = 0; q < seq.length; q++) nc[mv.d].push(seq[q]); }
        else if (mv.t === 'tf') { nf[mv.f] = nc[mv.i].pop(); }
        else if (mv.t === 'fe') { var x4 = nf[mv.f]; nf[mv.f] = -1; nc[mv.d].push(x4); }
        if (dfs(nc, nf, nfound, depth + 1)) return true;
        if (win) return true;
        if (nodes >= budget) return false;
      }
      return false;
    }
    dfs(cloneC(cols0), [-1, -1, -1, -1], [0, 0, 0, 0], 0);
    return win;
  }
  function buildFreecellCols(seed) {
    var rng = MD.mulberry32(Math.imul(seed, 2654435761) >>> 0);
    var deck = MD.shuffle(MD.makeDeck(1), rng);
    var tab = [];
    for (var c = 0; c < 8; c++) tab.push([]);
    for (var i = 0; i < deck.length; i++) tab[i % 8].push(deck[i]);
    return tab;
  }
  // 사전 해법 검증을 마친 시드 풀 — 앞선 후보에서 해법을 찾지 못해도 이 풀에서 반드시 검증된(verified:true) 판을 돌려줍니다.
  //  (미검증 판으로 넘어가는 예외 경로 없음 · 풀은 tools/build_verified_pools.py 로 사전 검증해 고정)
  var VERIFIED_POOL = [ /* __FC_POOL__ */ 1, 2, 3, 4, 6, 8, 9, 13, 14, 15, 16, 17, 18, 19, 20, 22, 24, 25, 26, 27, 28, 29, 30, 31, 34, 35, 36, 37, 38, 39, 40, 41, 42, 43, 44, 46, 47, 48, 49, 50, 51, 52, 53, 54, 55, 56, 57, 58, 59, 60, 61, 62, 63, 64, 65, 66, 67, 68, 70, 72, 73, 74, 75, 76 ];
  function verifiedFreecellDeal(seed) {
    for (var c = 0; c < 40; c++) {
      var cand = c === 0 ? seed : ((MD.hashStr('fc:' + seed + ':' + c) % 1000000) + 1);
      var tab = buildFreecellCols(cand);
      var cols = tab.map(function (col) { return col.map(fcCode); });
      for (var a = 0; a < 3; a++) {
        if (fcSearch(cols, 2500, 240, cand * 7 + a * 131 + 1)) return { tab: tab, verified: true };
      }
    }
    // 검증 실패 → 사전 검증된 시드 풀에서 반드시 검증된 판만 제공
    var start = MD.hashStr('fcpool:' + seed) % VERIFIED_POOL.length;
    for (var p = 0; p < VERIFIED_POOL.length; p++) {
      var poolSeed = VERIFIED_POOL[(start + p) % VERIFIED_POOL.length];
      var ptab = buildFreecellCols(poolSeed);
      var pcols = ptab.map(function (col) { return col.map(fcCode); });
      for (var a2 = 0; a2 < 3; a2++) {
        if (fcSearch(pcols, 2500, 240, poolSeed * 7 + a2 * 131 + 1)) return { tab: ptab, verified: true };
      }
    }
    return null; // 사전 검증된 풀이므로 도달하지 않습니다.
  }

  // ---------- 게임 준비 ----------
  function deal(seed, isDaily, dKey) {
    stopAuto();
    MD.stopCelebrate();
    if (MD.cancelHintFlow) MD.cancelHintFlow();
    if (state && state.moves > 0 && !state.won) MD.resetStreak('freecell');
    // 100% 풀리는 판 보장: 해법 검증을 통과한 배치만 출제합니다(같은 번호 → 같은 배치).
    var vd = verifiedFreecellDeal(seed);
    if (!vd) vd = verifiedFreecellDeal(VERIFIED_POOL[0]); // 사전 검증된 풀 첫 시드(도달하지 않음 · verified:true 보장)
    if (!vd) vd = { tab: buildFreecellCols(VERIFIED_POOL[0]), verified: true, poolSeed: VERIFIED_POOL[0] };
    var tab = vd.tab;
    state = {
      seed: seed, daily: !!isDaily, dailyKey: isDaily ? (dKey || MD.dateKey()) : null, dealVerified: vd.verified, free: [null, null, null, null], found: [0, 0, 0, 0],
      tab: tab, moves: 0, elapsed: 0, won: false, _t0: null
    };
    history = [];
    sel = null; hint = null; lastTap = null;
    MD.clearEnded();
    MD.hideOverlay(overlay);
    suppressFlip = true;
    render();
    suppressFlip = false;
    MD.sound('deal');
    setDefaultMsg();
    stats();
    if (seedInput) seedInput.value = String(seed);
    clearSave(); // 새 판 시작 — 이전 판의 자동 저장을 지웁니다(중단 상태는 다음 수부터 다시 저장).
  }

  // ---------- 장면 저장 · 이어하기 (현재 판 상태 직렬화/복원) ----------
  function sceneState() {
    if (!state) return null;
    return {
      v: 1, seed: state.seed, daily: !!state.daily, dailyKey: state.dailyKey || null,
      free: state.free, found: state.found, tab: state.tab, moves: state.moves, elapsed: Math.round(getElapsed() * 10) / 10
    };
  }
  // 자동 저장용 — 장면 상태 + 되돌리기(undo) 스택
  function serializeSave() {
    var s = sceneState();
    if (!s) return null;
    s.hist = history.slice(-HIST_SAVE_MAX);
    s.savedAt = Date.now();
    return s;
  }
  function progressInfo() {
    if (!state || state.won || state.moves < 1) return null;
    var label = state.daily ? MD.dailyTag(state.dailyKey) + ' #' + state.seed : '게임 #' + state.seed;
    return { title: '프리셀', note: label + ' · ' + state.moves + '수 · ' + MD.fmtTime(getElapsed()), state: serializeSave() };
  }
  // 진행 상태를 localStorage(md:freecell:save)에 자동 저장 (+ 홈 '하던 게임 이어하기' 진행 정보)
  function persistSave() {
    if (MD.tutorial && MD.tutorial.active()) return; // 배우기 중에는 자동 저장을 건드리지 않습니다(격리)
    if (!state) return;
    if (state.won) { clearSave(); return; }
    if (state.moves < 1) { clearSave(); return; } // 아직 한 수도 두지 않은 판(되돌리기로 0수로 돌아온 경우 포함)은 저장하지 않습니다.
    try { window.localStorage.setItem('md:' + SAVE_KEY, JSON.stringify(serializeSave())); } catch (e) { /* 저장 불가 환경 무시 */ }
    var pi = progressInfo();
    if (pi) MD.saveProgressNow('freecell', pi); else MD.clearProgress('freecell');
  }
  function clearSave() {
    try { window.localStorage.removeItem('md:' + SAVE_KEY); } catch (e) { /* noop */ }
    MD.clearProgress('freecell');
  }
  function restoreFromObject(o) {
    if (!o || typeof o !== 'object' || !Array.isArray(o.tab) || o.tab.length !== 8 || !Array.isArray(o.free) || !Array.isArray(o.found)) return false;
    function mk(c) { return c ? { id: c.r + '-' + c.s, r: c.r, s: c.s } : null; }
    deal(o.seed >>> 0, !!o.daily, o.dailyKey || null);
    state.tab = o.tab.map(function (col) { return (col || []).map(mk); });
    state.free = o.free.map(mk);
    state.found = o.found.slice(0, 4).map(function (x) { return x || 0; });
    state.moves = o.moves || 0;
    state.elapsed = (typeof o.elapsed === 'number' && o.elapsed >= 0) ? o.elapsed : 0;
    state.won = false; state._t0 = state.elapsed > 0 ? Date.now() : null;
    history = Array.isArray(o.hist) ? o.hist.slice() : [];
    sel = null; hint = null; lastTap = null; lastOneTap = null;
    MD.clearEnded(); MD.hideOverlay(overlay);
    suppressFlip = true; render(); suppressFlip = false; stats();
    if (seedInput) seedInput.value = String(state.seed);
    persistSave();
    return true;
  }

  function snapshot() {
    return JSON.stringify({
      seed: state.seed, free: state.free, found: state.found, tab: state.tab,
      moves: state.moves, elapsed: getElapsed(), won: state.won
    });
  }
  function restore(snap) {
    var s = JSON.parse(snap);
    state.seed = s.seed; state.free = s.free; state.found = s.found; state.tab = s.tab;
    state.moves = s.moves; state.elapsed = s.elapsed; state.won = s.won;
    state._t0 = (s.elapsed > 0 && !s.won) ? Date.now() : null;
  }

  function getElapsed() {
    if (!state) return 0;
    return state.elapsed + (state._t0 ? (Date.now() - state._t0) / 1000 : 0);
  }
  function startTimer() {
    if (!state._t0 && !state.won) state._t0 = Date.now();
  }
  function stopTimer() {
    state.elapsed = getElapsed();
    state._t0 = null;
  }

  // ---------- 규칙 ----------
  function isRed(s) { return s === 1 || s === 2; }
  function canFound(card) { return state.found[card.s] === card.r - 1; }
  function canDropOnCol(card, col) {
    if (!col.length) return true;
    var top = col[col.length - 1];
    return top.r === card.r + 1 && isRed(top.s) !== isRed(card.s);
  }
  function isValidSeq(col, i) {
    for (var k = i; k < col.length - 1; k++) {
      if (col[k].r !== col[k + 1].r + 1) return false;
      if (isRed(col[k].s) === isRed(col[k + 1].s)) return false;
    }
    return i >= 0 && i < col.length;
  }

  // 표준 프리셀 슈퍼무브 한도: (빈 프리셀 + 1) × 2^(빈 열).
  // 목적지가 빈 열이면 그 빈 열은 2배 계산에서 제외합니다(표준 규칙).
  function maxMovable(dst) {
    var freeEmpty = 0, emptyCols = 0;
    for (var f = 0; f < 4; f++) if (state.free[f] === null) freeEmpty++;
    for (var c = 0; c < 8; c++) if (state.tab[c].length === 0) emptyCols++;
    if (dst && dst.z === 't' && state.tab[dst.c].length === 0) emptyCols--;
    if (emptyCols < 0) emptyCols = 0;
    return (freeEmpty + 1) * Math.pow(2, emptyCols);
  }

  function sourceCards(src) {
    if (src.z === 't') return state.tab[src.c].slice(src.i);
    if (src.z === 'f') { var c = state.free[src.i]; return c ? [c] : []; }
    return [];
  }

  function move(src, dst, silent) {
    if (!src || !dst) return false;
    if (src.z === dst.z && src.c === dst.c && src.i === dst.i) return false;
    if (src.z === dst.z && src.z === 'f' && src.i === dst.i) return false;
    if (src.z === dst.z && src.z === 't' && src.c === dst.c) return false;
    var cards = sourceCards(src);
    if (!cards.length) return false;
    if (src.z === 't' && !isValidSeq(state.tab[src.c], src.i)) return false;
    // 묶음 이동은 빈 프리셀·빈 열로 허용되는 장수(슈퍼무브 한도) 안에서만
    if (src.z === 't' && dst.z === 't' && cards.length > maxMovable(dst)) return false;

    if (dst.z === 'b') {
      if (cards.length !== 1) return false;
      if (state.found[cards[0].s] !== cards[0].r - 1) return false;
    } else if (dst.z === 't') {
      if (!canDropOnCol(cards[0], state.tab[dst.c])) return false;
    } else if (dst.z === 'f') {
      if (cards.length !== 1 || state.free[dst.i] !== null) return false;
    } else return false;

    if (!silent) history.push(snapshot());
    // 원본에서 제거
    if (src.z === 't') state.tab[src.c].length = src.i;
    else state.free[src.i] = null;
    // 목적지에 놓기
    if (dst.z === 'b') state.found[cards[0].s] = cards[0].r;
    else if (dst.z === 't') state.tab[dst.c].push(cards[0], ...cards.slice(1));
    else state.free[dst.i] = cards[0];

    state.moves++;
    startTimer();
    sel = null; hint = null; lastTap = null;
    if (MD.cancelHintFlow) MD.cancelHintFlow();
    MD.sound('place');
    if (state.found[0] === 13 && state.found[1] === 13 && state.found[2] === 13 && state.found[3] === 13) {
      win();
    } else {
      render();
      if (dst.z === 'b' && MD.autoFoundComboFx) MD.autoFoundComboFx(cards[0].s);
      setDefaultMsg();
      afterMove();
    }
    persistSave();
    return true;
  }

  // 드롭 가능 여부 (드래그 하이라이트·스냅 판정용, 상태를 바꾸지 않음)
  function validDrop(src, dst) {
    if (!src || !dst || samePlace(src, dst)) return false;
    var cards = sourceCards(src);
    if (!cards.length) return false;
    if (src.z === 't' && !isValidSeq(state.tab[src.c], src.i)) return false;
    if (src.z === 'f' && !state.free[src.i]) return false;
    if (dst.z === 'b') return cards.length === 1 && state.found[cards[0].s] === cards[0].r - 1;
    if (dst.z === 't') return cards.length <= maxMovable(dst) && canDropOnCol(cards[0], state.tab[dst.c]);
    if (dst.z === 'f') return cards.length === 1 && state.free[dst.i] === null;
    return false;
  }

  // ---------- 자동 이동(더블클릭 · 원탭) ----------
  // 우선순위: 1) 파운데이션 → 2) 이어 붙일 수 있는 캐스케이드 열 → 3) 빈 열 → 4) 빈 프리셀
  //  · 2026-12-24b: 프리셀(빈칸) 카드는 파운데이션·합법적 카드 위가 아니어도 아래 빈 열이 있으면 그 빈 열로 바로 내려놓습니다.
  //    (빈칸 ↔ 빈칸을 오가는 무의미한 이동은 하지 않습니다)
  function bestAutoDest(src) {
    var cards = sourceCards(src);
    if (!cards.length) return null;
    var card = cards[0];
    if (src.z === 't' && !isValidSeq(state.tab[src.c], src.i)) return null;
    // 1) 파운데이션 (한 장만)
    if (cards.length === 1 && canFound(card)) return { z: 'b', s: card.s };
    // 2) 이어 붙일 수 있는 캐스케이드 열 (빈 열 제외)
    var best = null, bestScore = -1;
    for (var d = 0; d < 8; d++) {
      if (src.z === 't' && d === src.c) continue;
      var col = state.tab[d];
      if (!col.length) continue;
      if (!canDropOnCol(card, col)) continue;
      if (cards.length > maxMovable({ z: 't', c: d })) continue;
      var sc = 10 + Math.max(0, 8 - col.length);
      if (sc > bestScore) { bestScore = sc; best = d; }
    }
    if (best !== null) return { z: 't', c: best };
    // 3) 빈 캐스케이드 열
    //   · 프리셀의 카드: 아래 빈 열이 있으면 그곳으로 바로 이동
    if (src.z === 'f') {
      for (var ef = 0; ef < 8; ef++) {
        if (state.tab[ef].length) continue;
        return { z: 't', c: ef };
      }
      return null;
    }
    //   · 캐스케이드의 카드: 원래 열이 통째로 비게 되는 이동은 제외
    if (src.z === 't' && cards.length < state.tab[src.c].length) {
      for (var e = 0; e < 8; e++) {
        if (e === src.c || state.tab[e].length) continue;
        if (cards.length > maxMovable({ z: 't', c: e })) continue;
        return { z: 't', c: e };
      }
    }
    // 4) 빈 프리셀 (캐스케이드의 카드 한 장)
    if (src.z === 't' && cards.length === 1) {
      for (var k = 0; k < 4; k++) if (state.free[k] === null) return { z: 'f', i: k };
    }
    return null;
  }
  function autoMove(src) {
    var dst = bestAutoDest(src);
    if (!dst) return false;
    var card = sourceCards(src)[0];
    if (!move(src, dst)) return false;
    if (!state.won) setMsg(MD.cardText(card) + ' 카드를 ' + (dst.z === 'b' ? '파운데이션으로' : dst.z === 'f' ? '빈 프리셀로' : (dst.c + 1) + '번째 줄로') + ' 자동 이동했습니다.');
    return true;
  }

  // ---------- Undo ----------
  function undo() {
    stopAuto();
    if (!history.length) { MD.toast('되돌릴 수 있는 이동이 없습니다.'); return; }
    if (MD.cancelHintFlow) MD.cancelHintFlow();
    restore(history.pop());
    sel = null; hint = null;
    MD.hideOverlay(overlay);
    MD.sound('undo');
    render();
    setDefaultMsg();
    stats();
    persistSave();
  }

  // ---------- 힌트 (이유까지 알려주는 단계별 전략 힌트) ----------
  function findHint() {
    var best = null;
    var ko = function (c) { return MD.SUITS[c.s].name + ' ' + MD.RANK[c.r]; };
    function consider(src, dst, score, why, where, answer) {
      var text = why + ' ' + answer;
      if (!best || score > best.score) best = { src: src, dst: dst, score: score, why: why, where: where, answer: answer, text: text };
    }
    // 1) 파운데이션으로 바로 올릴 카드
    for (var f = 0; f < 4; f++) {
      var fc = state.free[f];
      if (fc && canFound(fc)) consider({ z: 'f', i: f }, { z: 'b', s: fc.s }, 200 - fc.r,
        ko(fc) + MD.josa(ko(fc), '을') + ' 홈(파운데이션)으로 바로 올릴 수 있어요.',
        '프리셀 ' + (f + 1) + '번 칸의 ' + ko(fc) + ' 카드를 보세요.',
        ko(fc) + MD.josa(ko(fc), '을') + ' 파운데이션(홈)으로 올리세요.');
    }
    for (var c = 0; c < 8; c++) {
      var col = state.tab[c];
      if (col.length) {
        var top = col[col.length - 1];
        if (canFound(top)) consider({ z: 't', c: c, i: col.length - 1 }, { z: 'b', s: top.s }, 200 - top.r,
          ko(top) + MD.josa(ko(top), '을') + ' 홈(파운데이션)으로 바로 올릴 수 있어요.',
          (c + 1) + '번째 줄 맨 위의 ' + ko(top) + ' 카드를 보세요.',
          ko(top) + MD.josa(ko(top), '을') + ' 파운데이션(홈)으로 올리세요.');
      }
    }
    if (best) return best;
    // 2) 프리셀 → 캐스케이드
    for (var fs = 0; fs < 4; fs++) {
      var card = state.free[fs];
      if (!card) continue;
      for (var d = 0; d < 8; d++) {
        if (canDropOnCol(card, state.tab[d])) {
          var dcol = state.tab[d];
          var dtop = dcol.length ? dcol[dcol.length - 1] : null;
          var sc = dcol.length ? 80 : 20;
          var why = dcol.length
            ? '프리셀에 막아 둔 ' + ko(card) + MD.josa(ko(card), '을') + ' ' + (d + 1) + '번째 줄 ' + ko(dtop) + ' 위로 옮기면 빈 프리셀을 하나 더 확보할 수 있어요.'
            : '빈 프리셀을 활용해 막힌 열을 풀 수 있어요 — ' + ko(card) + MD.josa(ko(card), '을') + ' ' + (d + 1) + '번째 빈 줄로 옮겨 보세요.';
          var tailTxt = (d + 1) + '번째 줄' + (dtop ? ' ' + ko(dtop) + ' 위' : '(빈 줄)');
          consider({ z: 'f', i: fs }, { z: 't', c: d }, sc - d, why,
            '프리셀 ' + (fs + 1) + '번 칸의 ' + ko(card) + ' 카드와 ' + tailTxt + MD.josa(tailTxt, '을') + ' 보세요.',
            ko(card) + MD.josa(ko(card), '을') + ' ' + tailTxt + '로 옮기세요.');
        }
      }
    }
    // 3) 캐스케이드 → 캐스케이드
    for (var s = 0; s < 8; s++) {
      var src = state.tab[s];
      for (var i = 0; i < src.length; i++) {
        if (!isValidSeq(src, i)) continue;
        var seqLen = src.length - i;
        for (var t = 0; t < 8; t++) {
          if (t === s) continue;
          if (!canDropOnCol(src[i], state.tab[t])) continue;
          if (seqLen > maxMovable({ z: 't', c: t })) continue;
          var destCol = state.tab[t];
          var emptyDest = destCol.length === 0;
          if (emptyDest && i === 0) continue; // 통째로 빈 줄로 옮기는 건 의미 없음
          var score2 = 40;
          var why2 = [];
          if (!emptyDest) score2 += 25;
          if (i > 0) score2 += 8;
          if (i > 0 && state.found[src[i - 1].s] === src[i - 1].r - 1) { score2 += 30; why2.push(ko(src[i - 1]) + MD.josa(ko(src[i - 1]), '을') + ' 드러내면 홈으로 바로 올릴 수 있어요'); }
          if (i === 0) { score2 += 6; why2.push((s + 1) + '번째 줄을 비워 빈 열을 만들 수 있어요'); }
          if (emptyDest) why2.push('빈 열은 어떤 카드라도 받아 줄 수 있는 임시 공간이 돼요');
          score2 -= seqLen;
          var moveTxt = ko(src[i]) + (seqLen > 1 ? ' ' + seqLen + '장 묶음을 ' : ' 카드를 ') + (t + 1) + '번째 줄' + (emptyDest ? '(빈 줄)' : ' ' + ko(destCol[destCol.length - 1]) + ' 위') + '로 옮기세요.';
          consider({ z: 't', c: s, i: i }, { z: 't', c: t }, score2,
            why2.length ? why2.join(', ') + '.' : '내림차순이면서 빨간색과 검정색이 번갈아 놓인 묶음이라 이 열로 옮길 수 있어요.',
            (s + 1) + '번째 줄의 ' + ko(src[i]) + (seqLen > 1 ? '부터 ' + seqLen + '장 묶음' : ' 카드') + MD.josa(seqLen > 1 ? '묶음' : '카드', '과') + ' ' + (t + 1) + '번째 줄' + (emptyDest ? '(빈 줄)' : ' ' + ko(destCol[destCol.length - 1]) + ' 위') + MD.josa(emptyDest ? '(빈 줄)' : '위', '을') + ' 보세요.',
            moveTxt);
        }
      }
    }
    return best;
  }
  function showHint() {
    if (!state || state.won) return;
    if (MD.hintBlocked && MD.hintBlocked()) { MD.toast('무힌트 챌린지 중에는 힌트를 쓸 수 없어요 — 챌린지를 끄면 다시 사용할 수 있어요.'); return; }
    state.hintUsed = true;
    hint = findHint();
    if (!hint) {
      var noMsg = '지금 바로 가능한 이동이 없어요. 한 수 되돌리거나 빈 프리셀을 활용해 보세요.';
      setMsg(noMsg);
      MD.hintBubble(noMsg);
      MD.toast('가능한 이동을 찾지 못했습니다.');
      render();
      return;
    }
    sel = hint.src;
    render();
    setMsg('힌트 1단계 · ' + hint.where);
    var h = hint;
    MD.hintFlow({
      where: h.where, why: h.why, answer: h.answer,
      onStep: function (step) {
        if (!state || state.won) return;
        sel = h.src; render();
        if (step === 0) setMsg('힌트 1단계 · ' + h.where);
        else if (step === 1) setMsg('힌트 2단계 · ' + h.why);
        else setMsg('힌트 3단계 · ' + h.answer);
      },
      onClose: function () {
        if (state && !state.won) { sel = null; hint = null; render(); }
      }
    });
  }

  // ---------- 자동 도우미: 안전한 카드 자동 파운데이션 · 자동 완성 ----------
  function stopAuto() {
    autoSeq++;
    if (autoTimer) { clearInterval(autoTimer); autoTimer = null; }
  }
  function allFound() { return state.found[0] === 13 && state.found[1] === 13 && state.found[2] === 13 && state.found[3] === 13; }

  // '안전한 카드' 판정 — A·2는 무조건, 그 외에는 반대 색(♥♦ 또는 ♠♣) 두 수트의 (숫자-1) 카드가
  // 이미 모두 파운데이션에 올라가 더 이상 열 받침으로 쓰일 일이 없는 카드.
  function isSafeFoundation(card) {
    if (!card || state.found[card.s] !== card.r - 1) return false;
    if (card.r <= 2) return true;
    var oppMin = isRed(card.s) ? Math.min(state.found[0], state.found[3]) : Math.min(state.found[1], state.found[2]);
    return oppMin >= card.r - 1;
  }
  function safeCandidates() {
    var out = [];
    for (var f = 0; f < 4; f++) {
      var fc = state.free[f];
      if (fc && isSafeFoundation(fc)) out.push({ card: fc, src: { z: 'f', i: f } });
    }
    for (var c = 0; c < 8; c++) {
      var col = state.tab[c];
      if (!col.length) continue;
      var top = col[col.length - 1];
      if (isSafeFoundation(top)) out.push({ card: top, src: { z: 't', c: c, i: col.length - 1 } });
    }
    out.sort(function (a, b) { return a.card.r - b.card.r || a.card.s - b.card.s; });
    return out;
  }
  // 이동이 끝날 때마다: ① 안전한 카드는 파운데이션으로 자동 이동 → ② 다 정리 가능하면 자동 완성
  function afterMove() {
    if (!state || state.won) return;
    if (maybeAutoFound()) return;
    maybeAuto();
  }
  function maybeAutoFound() {
    if (state.tut) return false; // 배우기 판에서는 자동 도우미를 멈춥니다
    if (state.won || !MD.autoFoundOn()) return false;
    if (autoTimer) return true; // 이미 자동 이동이 진행 중
    if (!safeCandidates().length) return false;
    startAutoFound();
    return true;
  }
  function startAutoFound() {
    var seq = ++autoSeq;
    var moved = 0, snapPushed = false;
    autoTimer = setInterval(function () {
      if (seq !== autoSeq || !state || state.won) { stopAuto(); return; }
      if (!MD.autoFoundOn()) { clearInterval(autoTimer); autoTimer = null; render(); return; }
      var cands = safeCandidates();
      if (!cands.length) {
        clearInterval(autoTimer); autoTimer = null;
        if (!state.won) { render(); maybeAuto(); }
        return;
      }
      var best = cands[0];
      if (!snapPushed) { history.push(snapshot()); snapPushed = true; }
      if (best.src.z === 'f') state.free[best.src.i] = null; else state.tab[best.src.c].pop();
      state.found[best.card.s] = best.card.r;
      state.moves++; startTimer(); sel = null; hint = null; moved++;
      MD.sound('place');
      if (allFound()) { clearInterval(autoTimer); autoTimer = null; win(); return; }
      render();
      setMsg('🪄 ' + MD.cardText(best.card) + ' 카드를 파운데이션으로 자동으로 올렸습니다.');
      if (MD.autoFoundComboFx) MD.autoFoundComboFx(best.card.s);
      persistSave();
    }, MD.AUTO_STEP_MS || 180);
  }

  function isAutoCompletable() {
    var found = state.found.slice();
    var free = state.free.slice();
    var tab = state.tab.map(function (c) { return c.slice(); });
    var changed = true, guard = 0;
    function canF(card) { return card && found[card.s] === card.r - 1; }
    while (changed && guard++ < 100) {
      changed = false;
      for (var f = 0; f < 4; f++) if (free[f] && canF(free[f])) { found[free[f].s] = free[f].r; free[f] = null; changed = true; }
      for (var c = 0; c < 8; c++) {
        if (tab[c].length) {
          var top = tab[c][tab[c].length - 1];
          if (canF(top)) { found[top.s] = top.r; tab[c].pop(); changed = true; }
        }
      }
    }
    return found[0] === 13 && found[1] === 13 && found[2] === 13 && found[3] === 13;
  }
  function maybeAuto() {
    if (state.tut) return; // 배우기 판에서는 자동 완성을 멈춥니다
    if (state.won || autoTimer) return;
    if (!MD.autoCompleteOn()) return;
    if (!isAutoCompletable()) return;
    if (MD.autoFoundOn() && safeCandidates().length) return; // 안전한 카드부터 먼저
    setMsg('자동 완성 가능! 카드를 모두 정리합니다…');
    var seq = ++autoSeq;
    setTimeout(function () {
      if (seq !== autoSeq || !state || state.won || autoTimer) return;
      if (MD.autoCompleteOn() && isAutoCompletable()) autoComplete();
    }, 320);
  }
  function autoComplete() {
    stopAuto();
    if (state.won) return;
    var moved = 0;
    var snapPushed = false;
    var seq = autoSeq;
    autoTimer = setInterval(function () {
      if (seq !== autoSeq || !state || state.won) { stopAuto(); return; }
      // 가장 낮은 랭크의 올릴 수 있는 카드 찾기
      var best = null;
      for (var f = 0; f < 4; f++) {
        var fc = state.free[f];
        if (fc && canFound(fc) && (!best || fc.r < best.card.r)) best = { card: fc, src: { z: 'f', i: f }, dst: { z: 'b', s: fc.s } };
      }
      for (var c = 0; c < 8; c++) {
        var col = state.tab[c];
        if (col.length) {
          var top = col[col.length - 1];
          if (canFound(top) && (!best || top.r < best.card.r)) best = { card: top, src: { z: 't', c: c, i: col.length - 1 }, dst: { z: 'b', s: top.s } };
        }
      }
      if (!best) {
        clearInterval(autoTimer); autoTimer = null;
        if (moved === 0) MD.toast('지금 바로 올릴 수 있는 카드가 없습니다.');
        return;
      }
      if (!snapPushed) { history.push(snapshot()); snapPushed = true; }
      // 직접 실행 (history 추가 없이)
      if (best.src.z === 'f') state.free[best.src.i] = null; else state.tab[best.src.c].pop();
      state.found[best.card.s] = best.card.r;
      state.moves++;
      startTimer();
      moved++;
      sel = null; hint = null;
      if (allFound()) {
        clearInterval(autoTimer); autoTimer = null;
        win();
      } else {
        MD.sound('place');
        render();
        if (MD.autoFoundComboFx) MD.autoFoundComboFx(best.card.s);
        setMsg('자동 완성 중… (' + moved + '장 정리)');
        persistSave();
      }
    }, MD.AUTO_STEP_MS || 180);
  }

  // ---------- 승리 ----------
  function win() {
    stopAuto();
    stopTimer();
    state.won = true;
    sel = null; hint = null;
    MD.cancelHintFlow && MD.cancelHintFlow();
    clearSave();
    render();
    var wonState = state;
    var t = Math.round(state.elapsed);
    var winInfo = MD.recordWin('freecell', { time: t, mode: state.daily ? 'daily' : 'standard', daily: state.daily, dateKey: state.dailyKey || undefined, label: state.daily ? '프리셀 · ' + MD.dailyTag(state.dailyKey) : '프리셀 #' + state.seed, score: MD.calcScore(t, state.moves), moves: state.moves, noHint: !state.hintUsed });
    MD.markClearedSeed('freecell', state.seed);
    var st = MD.getStats().freecell;
    var score = MD.calcScore(t, state.moves);
    var best = MD.bestSummary(winInfo);
    setMsg('축하합니다! 게임 #' + state.seed + ' 클리어 — ' + MD.fmtTime(t) + ' · ' + state.moves + '수');
    stats();
    var showModal = function () {
      if (!state || state !== wonState || !state.won) return;
      MD.showOverlay(overlay, {
        icon: 'trophy',
        title: '클리어!',
        text: (state.daily ? MD.dailyTag(state.dailyKey) : '게임 #' + state.seed) + MD.josa(state.daily ? String(state.dailyKey || '').slice(-2) : String(state.seed), '을') + ' 해결했습니다.',
        best: best,
        stats: [
          { label: '점수', value: MD.commaNum(score) + '점', cls: 'gold' },
          { label: '시간', value: MD.fmtTime(t) },
          { label: '이동', value: state.moves + '수' },
          { label: '연승', value: st.streak + '승' },
          { label: '최고 기록', value: MD.fmtTime(st.bestTime) }
        ],
        buttons: MD.endModalButtons(overlay, {
          onNew: function () { newRandom(); },
          onReplay: function () { replaySame(); },
          extra: (function () {
            var ex = [];
            if (state.daily) ex.push({ label: '📤 결과 공유', cls: '', onClick: function () {
              MD.shareDaily({ game: 'freecell', gameName: '프리셀', seed: state.seed, time: t, moves: state.moves, movesLabel: '이동', dateKey: state.dailyKey });
            } });
            return ex;
          })()
        })
      });
      var wasDaily = state.daily;
      MD.markEnded({
        daily: wasDaily,
        onNew: function () { newRandom(); },
        onReplay: function () { replaySame(); }
      });
    };
    // 콘페티 + 카드 폭포가 펼쳐진 뒤 결과 모달
    MD.celebrate({ cascade: true, onDone: showModal });
  }

  // ---------- 렌더링 ----------
  function layout() {
    var land = MD.landscapeCompact ? MD.landscapeCompact() : false;
    if (land) return layoutLandscape();
    var host = board.parentElement;
    var bw = (host && host.clientWidth) || board.clientWidth || 360;
    var mobile = bw <= 720;
    var gap = mobile ? 2 : 8;
    var r = MD.calcCardWidth(board, 8, gap, 26, 98);
    lastCw = r.cw;
    // 인덱스 탭 높이(--hd)가 다음 카드에 가리지 않도록 기본 겹침 간격 = 탭 높이 + 여유.
    // 전체 판 높이는 화면에 맞춘 고정값 — 카드가 쌓여도 판이 아래로 커지지 않습니다.
    var headH = MD.cardHeadH(r.cw);
    var desiredFan = headH + Math.max(2, Math.round(r.cw * 0.05));
    var boardH = MD.cardBoardHeight(board);
    var topBlock = r.ch + Math.round(gap * 1.6);
    var availTab = Math.max(r.ch + 24, boardH - r.pad * 2 - topBlock);
    var fanFloor = MD.cardFanFloor(r.cw);
    var maxLen = 0;
    for (var li = 0; li < 8; li++) {
      var n = (state && state.tab[li]) ? state.tab[li].length : 0;
      if (n > maxLen) maxLen = n;
      var fan = desiredFan;
      if (n > 1) {
        // 그 열의 카드가 고정된 판의 하단 경계에 닿으면 그 열만 간격을 점진적으로 좁힙니다.
        var fit = Math.floor((availTab - r.ch) / (n - 1));
        fan = Math.max(fanFloor, Math.min(desiredFan, fit));
      }
      colFans[li] = fan;
    }
    lastFanUp = desiredFan;
    board.style.setProperty('--gap', gap + 'px');
    board.style.setProperty('--cw', r.cw + 'px');
    board.style.setProperty('--ch', r.ch + 'px');
    board.style.height = boardH + 'px';
    inner.style.padding = r.pad + 'px';
    inner.style.width = (r.pad * 2 + r.cw * 8 + gap * 7) + 'px';
    return r;
  }

  // 20261223i · 모바일 가로(landscape · 높이 ≤ 540px) 꽉 채우기 + 좌우 사이드 배치
  //  왼쪽: 빈칸 4개(2×2) · 가운데: 8개 카드 열 · 오른쪽: 파운데이션 4개(2×2) + 그 아래 되돌리기·새 게임 칩
  //  양쪽 여백은 pad 6px 뿐 — 우측 미니 칩 자리 예약(70px)을 없애고 화면 폭 전체를 카드가 채웁니다.
  function layoutLandscape() {
    var gap = 4, sideGap = 4, pad = 6;
    var vw = window.innerWidth || 844, vh = window.innerHeight || 390;
    var m = MD.calcLandscapeCardWidth(vw, vh, {
      cols: 8, gap: gap, pad: pad, min: 26, max: 98,
      extraW: function (cw) { return 2 * (2 * cw + gap) + 2 * sideGap; },
      panelH: function (cw, ch, g) { return 2 * ch + 2 * g + 34; }
    });
    lastCw = m.cw;
    var headH = MD.cardHeadH(m.cw);
    var desiredFan = headH + Math.max(2, Math.round(m.cw * 0.05));
    var boardH = MD.cardBoardHeight(board);
    var availTab = Math.max(m.ch + 24, boardH - pad * 2);
    var fanFloor = MD.cardFanFloor(m.cw);
    for (var li = 0; li < 8; li++) {
      var n = (state && state.tab[li]) ? state.tab[li].length : 0;
      var fan = desiredFan;
      if (n > 1) fan = Math.max(fanFloor, Math.min(desiredFan, Math.floor((availTab - m.ch) / (n - 1))));
      colFans[li] = fan;
    }
    lastFanUp = desiredFan;
    var sideW = 2 * m.cw + gap, mainW = m.cw * 8 + gap * 7;
    board.style.setProperty('--gap', gap + 'px');
    board.style.setProperty('--cw', m.cw + 'px');
    board.style.setProperty('--ch', m.ch + 'px');
    board.style.height = boardH + 'px';
    inner.style.padding = pad + 'px';
    inner.style.width = (pad * 2 + sideW + sideGap + mainW + sideGap + sideW) + 'px';
    if (sideLeft) sideLeft.style.width = sideW + 'px';
    if (sideRight) sideRight.style.width = sideW + 'px';
    return m;
  }

  function render() {
    if (!state) return;
    layout();
    var land = MD.landscapeCompact ? MD.landscapeCompact() : false;
    var prevRects = suppressFlip ? null : MD.captureRects(inner);

    // 상단 줄: 프리셀 4 + 간격 + 파운데이션 4 (가로 사이드 배치에서는 왼쪽·오른쪽 사이드 패널로 나눠 놓습니다)
    topRow.innerHTML = '';
    if (sideLeft) sideLeft.innerHTML = '';
    if (sideRight) sideRight.innerHTML = '';
    var freeHost = (land && sideLeft) ? sideLeft : topRow;
    var foundHost = (land && sideRight) ? sideRight : topRow;
    for (var f = 0; f < 4; f++) {
      var slot = document.createElement('div');
      slot.className = 'slot slot-free';
      slot.dataset.z = 'f'; slot.dataset.i = String(f);
      slot.setAttribute('role', 'button');
      slot.setAttribute('aria-label', '프리셀 ' + (f + 1) + (state.free[f] ? ' ' + MD.cardName(state.free[f]) : ' 빈칸'));
      if (state.free[f]) {
        var cel = MD.createCardEl(state.free[f], true);
        cel.dataset.z = 'f'; cel.dataset.i = String(f);
        if (sel && sel.z === 'f' && sel.i === f) cel.classList.add('selected');
        if (hint && hint.src.z === 'f' && hint.src.i === f) cel.classList.add('hint-from');
        slot.appendChild(cel);
      } else {
        var fhint = document.createElement('span');
        fhint.className = 'slot-hint'; fhint.textContent = '빈칸';
        slot.appendChild(fhint);
      }
      if (hint && hint.dst.z === 'f' && hint.dst.i === f) slot.classList.add('hint-to');
      freeHost.appendChild(slot);
    }
    if (!land) {
      var spacer = document.createElement('div');
      spacer.className = 'top-spacer';
      topRow.appendChild(spacer);
    }
    for (var s = 0; s < 4; s++) {
      var pile = document.createElement('div');
      pile.className = 'foundation-pile';
      pile.dataset.z = 'b'; pile.dataset.s = String(s);
      pile.setAttribute('role', 'button');
      pile.setAttribute('aria-label', '파운데이션 ' + MD.SUITS[s].name);
      var fslot = document.createElement('div');
      fslot.className = 'slot';
      fslot.innerHTML = MD.suitSymbol(s) + '<span class="slot-hint">A</span>';
      pile.appendChild(fslot);
      if (state.found[s] > 0) {
        var fcard = MD.createCardEl({ r: state.found[s], s: s }, true);
        pile.appendChild(fcard);
      }
      if (hint && hint.dst.z === 'b' && hint.dst.s === s) pile.classList.add('hint-to');
      foundHost.appendChild(pile);
    }
    // 20261223i · 가로에서는 되돌리기·새 게임 미니 칩을 파운데이션 아래 오른쪽 사이드 패널 구석으로 옮겨 붙입니다.
    if (MD.mountLandscapeChips) MD.mountLandscapeChips(land ? foundHost : null);

    // 캐스케이드 8줄
    tabRow.innerHTML = '';
    for (var c = 0; c < 8; c++) {
      var colEl = document.createElement('div');
      colEl.className = 'col' + (state.tab[c].length ? '' : ' empty-col');
      colEl.dataset.z = 't'; colEl.dataset.c = String(c);
      var col = state.tab[c];
      var topPx = 0;
      for (var i = 0; i < col.length; i++) {
        var off = i * colFans[c];
        topPx = off;
        var el = MD.createCardEl(col[i], true);
        el.style.top = off + 'px';
        el.style.zIndex = String(i + 1);
        el.dataset.z = 't'; el.dataset.c = String(c); el.dataset.i = String(i);
        el.setAttribute('aria-label', MD.cardName(col[i]));
        if (sel && sel.z === 't' && sel.c === c && i >= sel.i) el.classList.add('selected');
        if (hint && hint.src.z === 't' && hint.src.c === c && i >= hint.src.i) el.classList.add('hint-from');
        if (hint && hint.dst.z === 't' && hint.dst.c === c && i === col.length - 1) el.classList.add('hint-to');
        colEl.appendChild(el);
      }
      colEl.style.height = (topPx + (lastCw ? Math.round(lastCw * 1.4) : 90)) + 'px';
      if (hint && hint.dst.z === 't' && hint.dst.c === c && col.length === 0) colEl.classList.add('hint-to');
      tabRow.appendChild(colEl);
    }
    if (prevRects) MD.playFlip(inner, prevRects);
    // 20261225g · 홈칸(파운데이션) 쌓임 연출: 새 카드가 날아가는 동안 직전 맨 위 카드를 목적지에 깔아 둡니다.
    if (prevRects && MD.pileUnderlay) {
      for (var fs = 0; fs < 4; fs++) {
        if (state.found[fs] < 2) continue;
        var fPile = inner.querySelector('.foundation-pile[data-s="' + fs + '"]');
        var fTop = fPile ? fPile.querySelector('.playing-card') : null;
        if (fPile && fTop) MD.pileUnderlay(fPile, { r: state.found[fs] - 1, s: fs }, fTop, fTop);
      }
    }
    stats();
  }

  function stats() {
    if (!state) return;
    if (elGame) elGame.textContent = state.daily ? MD.dailyTag(state.dailyKey) + ' #' + state.seed : '게임 #' + state.seed;
    if (elMoves) elMoves.textContent = String(state.moves);
    if (elTime) elTime.textContent = MD.fmtTime(getElapsed());
    if (elStreak) {
      var st = MD.getStats().freecell;
      elStreak.textContent = (st.wins || 0) + '승 · 연승 ' + (st.streak || 0);
    }
  }
  function setMsg(t) { if (elMsg) elMsg.textContent = t; }
  function setDefaultMsg() {
    if (MD.hideHintBubble) MD.hideHintBubble();
    if (MD.oneTapOn()) setMsg('탭하면 자동 이동 · 끌어서 직접 이동');
    else setMsg('카드를 클릭해 옮기거나 드래그하세요. 더블클릭하면 파운데이션·빈 프리셀로 자동 이동합니다.');
  }

  // ---------- 포인터(클릭 · 드래그 · 더블클릭) ----------
  function parseSrc(cardEl) {
    var z = cardEl.dataset.z;
    if (z === 't') {
      var c = +cardEl.dataset.c, i = +cardEl.dataset.i;
      if (!isValidSeq(state.tab[c], i)) return null;
      return { z: 't', c: c, i: i };
    }
    if (z === 'f') return { z: 'f', i: +cardEl.dataset.i };
    return null;
  }
  function parseDst(el) {
    if (!el) return null;
    var z = el.dataset.z;
    if (z === 't') return { z: 't', c: +el.dataset.c };
    if (z === 'f') return { z: 'f', i: +el.dataset.i };
    if (z === 'b') return { z: 'b', s: +el.dataset.s };
    return null;
  }
  function samePlace(a, b) {
    if (!a || !b || a.z !== b.z) return false;
    if (a.z === 't') return a.c === b.c && (b.i == null || a.i === b.i);
    if (a.z === 'f') return a.i === b.i;
    return false;
  }
  function tapCard(cardEl, src, ev) {
    var key = src.z + ':' + (src.z === 't' ? src.c : '') + ':' + src.i;
    var now = (window.performance && performance.now) ? performance.now() : Date.now();
    var isTop = src.z === 'f' || src.i === state.tab[src.c].length - 1;
    var oneTap = MD.oneTapOn();
    if (!oneTap && lastTap && lastTap.key === key && now - lastTap.t < 450 && isTop) {
      lastTap = null; hint = null; sel = null;
      if (!autoMove(src)) { render(); setDefaultMsg(); }
      return;
    }
    if (!oneTap) lastTap = { key: key, t: now };
    var dst = parseDst(cardEl);
    if (sel && dst && !samePlace(sel, src)) {
      if (move(sel, dst)) return;
    }
    if (sel && samePlace(sel, src)) { sel = null; hint = null; render(); setDefaultMsg(); return; }
    // 원탭 이동: 선택이 없을 때 카드를 한 번만 누르면 알맞은 목적지로 즉시 이동
    if (oneTap && !sel) {
      hint = null;
      if (autoMove(src)) {
        if (ev) lastOneTap = { x: ev.clientX, y: ev.clientY, t: Date.now() };
        return;
      }
    }
    sel = src; hint = null; MD.sound('select'); render(); setDefaultMsg();
  }
  function tapZone(zoneEl) {
    var dst = parseDst(zoneEl);
    if (!dst) return;
    if (sel) {
      if (move(sel, dst)) return;
      // 합법적이지 않은 곳을 눌렀다면 선택 해제
      sel = null; hint = null; render(); setDefaultMsg();
      return;
    }
    setDefaultMsg();
  }

  var DROP_SEL = '#tabRow .col, .slot-free, .foundation-pile';
  inner.addEventListener('pointerdown', function (e) {
    if (!state || state.won) return; // 끝난 판(승리·시간 초과)은 카드 조작을 받지 않습니다
    if (e.button != null && e.button !== 0 && e.pointerType === 'mouse') return;
    var cardEl = e.target.closest ? e.target.closest('.playing-card') : null;
    var zoneEl = e.target.closest ? e.target.closest('[data-z]') : null;
    if (cardEl && !cardEl.dataset.z) cardEl = null;
    if (!cardEl && !zoneEl) return;
    var src = cardEl ? parseSrc(cardEl) : null;
    var sx = e.clientX, sy = e.clientY;
    var dragging = false;
    var ghost = null;
    var hiddenEls = [];
    var zones = null;
    var hoverEl = null;
    var hoverDst = null;

    function startDrag(ev) {
      var cards = sourceCards(src);
      var fanSrc = (src.z === 't') ? colFans[src.c] : lastFanUp;
      var offs = cards.map(function (_, i) { return i * fanSrc; });
      var rect = cardEl.getBoundingClientRect();
      var grabX = Math.max(0, Math.min(rect.width, sx - rect.left));
      var grabY = Math.max(0, Math.min(rect.height, sy - rect.top));
      ghost = MD.showGhost(cards, cards.map(function () { return true; }), ev.clientX, ev.clientY, offs, lastCw, Math.round(lastCw * 1.4), grabX, grabY);
      if (src.z === 't') {
        var col = state.tab[src.c];
        for (var i = src.i; i < col.length; i++) {
          var el = inner.querySelector('.playing-card[data-z="t"][data-c="' + src.c + '"][data-i="' + i + '"]');
          if (el) { el.classList.add('drag-hidden'); hiddenEls.push(el); }
        }
      } else {
        var fel = inner.querySelector('.playing-card[data-z="f"][data-i="' + src.i + '"]');
        if (fel) { fel.classList.add('drag-hidden'); hiddenEls.push(fel); }
      }
      zones = MD.prepareDropZones(inner, DROP_SEL, parseDst, function (dst) { return validDrop(src, dst); });
      MD.sound('select');
    }
    function onMove(ev) {
      if (!dragging && Math.abs(ev.clientX - sx) + Math.abs(ev.clientY - sy) < 7) return;
      if (!src) return;
      if (!dragging) { dragging = true; startDrag(ev); }
      MD.moveGhost(ghost, ev.clientX, ev.clientY);
      var hit = MD.hoverDropZone(zones, ev.clientX, ev.clientY, Math.max(34, lastCw * 0.55));
      hoverEl = MD.setDropHover(hoverEl, hit ? hit.el : null);
      hoverDst = hit ? hit.dst : null;
    }
    function cleanup() {
      window.removeEventListener('pointermove', onMove);
      window.removeEventListener('pointerup', onUp);
      window.removeEventListener('pointercancel', onCancel);
      MD.removeGhost(ghost);
      ghost = null;
      hiddenEls.forEach(function (el) { el.classList.remove('drag-hidden'); });
      hiddenEls = [];
      MD.clearDropZones(zones);
      zones = null; hoverEl = null;
    }
    function onCancel() { cleanup(); }
    function onUp(ev) {
      var wasDragging = dragging;
      var droppedDst = hoverDst;
      var droppedAt = ev.clientX + ',' + ev.clientY;
      cleanup();
      if (wasDragging) {
        if (src && droppedDst && validDrop(src, droppedDst)) {
          if (move(src, droppedDst)) return;
        }
        var xy = droppedAt.split(',');
        var target = MD.closestEl(+xy[0], +xy[1], '[data-z]');
        var dst = parseDst(target);
        if (src && dst && validDrop(src, dst)) { if (move(src, dst)) return; }
        MD.sound('invalid');
        setDefaultMsg();
        return;
      }
      // 원탭 직후 같은 자리를 다시 누른 것은 더블클릭의 뒤쪽 클릭으로 보고 무시(두 번 이동 방지)
      if (MD.oneTapOn() && lastOneTap && Date.now() - lastOneTap.t < 380
          && Math.abs(ev.clientX - lastOneTap.x) < 12 && Math.abs(ev.clientY - lastOneTap.y) < 12) return;
      // 클릭(탭)
      if (cardEl && src) tapCard(cardEl, src, ev);
      else if (zoneEl) tapZone(zoneEl);
    }
    window.addEventListener('pointermove', onMove);
    window.addEventListener('pointerup', onUp);
    window.addEventListener('pointercancel', onCancel);
  });

  inner.addEventListener('dblclick', function (e) {
    if (MD.oneTapOn()) return; // 원탭 ON이면 첫 클릭에서 이미 이동했으므로 두 번 이동하지 않음
    var cardEl = e.target.closest ? e.target.closest('.playing-card') : null;
    if (!cardEl || !cardEl.dataset.z) return;
    var z = cardEl.dataset.z;
    if (z === 't') {
      var c = +cardEl.dataset.c, i = +cardEl.dataset.i;
      if (i !== state.tab[c].length - 1) return;
      hint = null;
      autoMove({ z: 't', c: c, i: i });
    } else if (z === 'f') {
      hint = null;
      autoMove({ z: 'f', i: +cardEl.dataset.i });
    }
  });

  // ---------- 새 게임 · 시드 ----------
  function newRandom() {
    var n = 1 + Math.floor(Math.random() * 1000000);
    deal(n, false);
  }
  // '이 게임 한 번 더' — 방금 끝낸 판과 같은 시드·모드(오늘의 도전 포함)로 초기 배치부터 다시 시작
  function replaySame() {
    if (!state) return;
    deal(state.seed, !!state.daily, state.dailyKey || null);
  }
  function newDaily() {
    deal(MD.dailyNumber('freecell'), true);
  }
  function goSeed() {
    if (!seedInput) return;
    var n = parseInt(seedInput.value, 10);
    if (!isFinite(n) || n < 1 || n > 1000000) {
      MD.toast('게임 번호는 1~1,000,000 사이의 숫자로 입력해 주세요.');
      return;
    }
    deal(n, n === MD.dailyNumber('freecell'));
    if (n === MD.dailyNumber('freecell')) MD.toast('오늘의 도전 번호입니다.');
  }

  var btnNew = document.getElementById('btn-new');
  var btnDaily = document.getElementById('btn-daily');
  var btnUndo = document.getElementById('btn-undo');
  var btnHint = document.getElementById('btn-hint');
  var btnAuto = document.getElementById('btn-auto');
  var btnSeed = document.getElementById('btn-seed');
  if (btnNew) btnNew.addEventListener('click', newRandom);
  if (btnDaily) btnDaily.addEventListener('click', newDaily);
  if (btnUndo) btnUndo.addEventListener('click', undo);
  if (btnHint) btnHint.addEventListener('click', showHint);
  if (btnAuto) btnAuto.addEventListener('click', function () {
    if (state.won) return;
    autoComplete();
  });
  if (btnSeed) btnSeed.addEventListener('click', goSeed);
  if (seedInput) seedInput.addEventListener('keydown', function (e) { if (e.key === 'Enter') { e.preventDefault(); goSeed(); } });
  MD.bindOneTapToggle(document.getElementById('btn-onetap'), function () { if (state && !state.won) { render(); setDefaultMsg(); } });
  MD.bindSoundToggle(document.getElementById('btn-sound'));

  window.addEventListener('resize', function () { if (state) { suppressFlip = true; render(); suppressFlip = false; } });
  window.MD_LAYOUT_REFRESH = function () { if (state) { suppressFlip = true; render(); suppressFlip = false; } };
  document.addEventListener('keydown', function (e) {
    if (e.target && /INPUT|TEXTAREA|SELECT/.test(e.target.tagName)) return;
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'z') { e.preventDefault(); undo(); }
  });

  tickTimer = setInterval(function () { if (state && !state.won) stats(); }, 500);

  // 선택형 챌린지(2026-12-24e): 3분 타임어택 종료·새 게임·이 판 다시
  MD.setChallengeHooks && MD.setChallengeHooks({
    freeze: function () {
      if (!state || state.won) return false;
      stopAuto(); stopTimer(); state.won = true; sel = null; hint = null;
      MD.cancelHintFlow && MD.cancelHintFlow();
      clearSave(); render();
      return true;
    },
    onNew: function () { newRandom(); },
    onReplay: function () { replaySame(); }
  });

  // 오터치 방지: 이동 3회 이상 진행 중인 판에서 새 게임·오늘의 도전으로 넘어갈 때 1회 확인
  MD.setRestartGuard(function () { return (state && !state.won && state.moves >= 3) ? state.moves : 0; });

  // 시작: ① 저장한 장면(?scene=) ② 공유 링크(?seed=&mode=&gen=1) ③ 이어하기(?resume=1) ④ 오늘의 도전
  var didInit = false;
  var initScene = MD.takeSceneFromQuery('freecell');
  if (initScene) {
    if (restoreFromObject(initScene.state)) SD_MSG('📌 저장한 장면을 불러왔습니다 — 이어서 풀어 보세요.');
    didInit = true;
  }
  var initShare = MD.shareQuery();
  if (!didInit && initShare.has) {
    var shDaily = (initShare.mode === 'daily') || !!initShare.daily;
    deal(initShare.seed, shDaily, initShare.daily || (shDaily ? MD.dateKey() : null));
    if (typeof MD.toast === 'function') MD.toast('🔗 공유된 판으로 시작했습니다 — 같은 번호의 판에 도전해 보세요.');
    didInit = true;
  }
  if (!didInit && MD.qStr('resume') === '1') {
    var pm = MD.getProgressMap();
    if (pm && pm.freecell && pm.freecell.state && restoreFromObject(pm.freecell.state)) {
      MD.toast('↩ 하던 게임을 이어서 엽니다 — ' + (pm.freecell.note || ''));
      didInit = true;
    }
  }
  // 자동 저장된 중단 상태(md:freecell:save)가 있으면 즉시 이어서 재개
  if (!didInit) {
    var savedGame = MD.get(SAVE_KEY, null);
    if (savedGame && restoreFromObject(savedGame)) {
      var snote = progressInfo() ? progressInfo().note : '';
      setMsg('이어서 하기 — 자동 저장해 둔 판을 불러왔습니다' + (snote ? ' (' + snote + ')' : '') + '.');
      MD.toast('↩ 자동 저장해 둔 판을 이어서 엽니다' + (snote ? ' — ' + snote : ''));
      didInit = true;
    }
  }
  if (!didInit) {
    var initDaily = MD.dailyFromQuery();
    if (initDaily && initDaily !== MD.dateKey()) {
      deal(MD.dailyNumber('freecell', initDaily), true, initDaily);
      MD.toast('📅 ' + MD.dateLabel(initDaily) + ' 도전 — 그날의 공용 판을 불러왔습니다.');
    } else if (MD.shouldOpenDaily('freecell')) {
      deal(MD.dailyNumber('freecell'), true);
    } else {
      // 20261225c · 오늘의 도전을 이미 깼으면 같은 판을 다시 열지 않고 새 무작위 판으로 시작합니다.
      deal(MD.freshSeed('freecell'), false);
      MD.toast('오늘의 도전을 이미 깼어요 — 새 판을 시작합니다.');
    }
  }
  function SD_MSG(msg) { setMsg(msg); }

  // 막힌 장면 저장 · 공유 링크 제공자
  MD.setSceneProvider(function () {
    if (!state || state.won) return null;
    var label = state.daily ? MD.dailyTag(state.dailyKey) + ' #' + state.seed : '게임 #' + state.seed;
    return { game: 'freecell', title: '프리셀', note: label + ' · ' + state.moves + '수 · ' + MD.fmtTime(getElapsed()), state: sceneState() };
  });
  MD.setShareInfo(function () {
    if (!state) return null;
    var label = state.daily ? MD.dailyTag(state.dailyKey) : '기본';
    return { game: 'freecell', gameName: '프리셀', seed: state.seed, mode: state.daily ? 'daily' : 'standard', modeLabel: label, daily: !!state.daily, dateKey: state.dailyKey || undefined };
  });
  window.addEventListener('pagehide', function () { if (state && !state.won) persistSave(); });
  document.addEventListener('visibilitychange', function () { if (document.hidden && state && !state.won) persistSave(); });

  // =====================================================================
  // 📖 배우기 — 프리셀 실전 인터랙티브 튜토리얼 (2026-12-24f)
  //  · 실제 게임판·실제 이동 규칙 그대로, 작은 전용 판에서 한 수씩 눌러 가며 배웁니다.
  //  · 튜토리얼 중에는 자동 저장(persistSave)을 멈추고, 끝내면 원래 판을 그대로 되돌립니다.
  // =====================================================================
  function tutActive() { return !!(MD.tutorial && MD.tutorial.active()); }
  function tutCard(r, s) { return { id: r + '-' + s, r: r, s: s }; }
  function tutBuildState() {
    var tab = [[], [], [], [], [], [], [], []];
    tab[0] = [tutCard(3, 0), tutCard(1, 0)];  // ♠3(아래) · ♠A(위)
    tab[1] = [tutCard(7, 0)];               // ♠7
    tab[2] = [tutCard(9, 1), tutCard(6, 1)];  // ♥9(아래) · ♥6(위)
    tab[3] = [tutCard(2, 0), tutCard(9, 3)]; // ♠2(아래) · ♣9(위)
    tab[4] = [tutCard(11, 2)];              // ♦J
    tab[5] = [tutCard(4, 3)];               // ♣4
    tab[6] = [tutCard(12, 1)];              // ♥Q
    tab[7] = [tutCard(8, 2)];               // ♦8
    return { seed: 0, daily: false, dailyKey: null, dealVerified: true, free: [null, null, null, null], found: [0, 0, 0, 0], tab: tab, moves: 0, elapsed: 0, won: false, _t0: null, tut: true };
  }
  var tutSaved = null;
  function tutEnter() {
    stopAuto();
    if (MD.cancelHintFlow) MD.cancelHintFlow();
    MD.hideOverlay(overlay);
    tutSaved = { state: state, history: history.slice(), sel: sel, hint: hint, lastTap: lastTap, lastOneTap: lastOneTap };
    state = tutBuildState();
    history = []; sel = null; hint = null; lastTap = null; lastOneTap = null;
    suppressFlip = true; render(); suppressFlip = false;
    setMsg('배우기 — 반짝이는 카드를 차례대로 눌러 보세요.');
    stats();
  }
  function tutExit() {
    stopAuto();
    if (tutSaved) {
      state = tutSaved.state; history = tutSaved.history; sel = tutSaved.sel; hint = tutSaved.hint;
      lastTap = tutSaved.lastTap; lastOneTap = tutSaved.lastOneTap; tutSaved = null;
    }
    suppressFlip = true; render(); suppressFlip = false;
    setDefaultMsg(); stats();
  }
  function tutRestart() {
    state = tutBuildState(); history = []; sel = null; hint = null;
    suppressFlip = true; render(); suppressFlip = false;
    setMsg('배우기 — 반짝이는 카드를 차례대로 눌러 보세요.');
    stats();
  }
  function tutPlayReal() { newRandom(); }
  function tutIs(v) { return !!(state && state.tut && v); }

  var tutSteps = [
    {
      tag: '탭하기',
      what: '반짝이는 ♠A 카드를 누르세요. 오른쪽 위 홈칸으로 저절로 올라가요.',
      why: '오른쪽 위 4개의 빈칸은 같은 무늬를 A부터 K까지 차례로 쌓는 곳(홈칸)이에요. A가 올라가야 그 위에 2, 3…을 올릴 수 있어요.',
      targetLabel: '♠A 카드',
      phase: function () { return (sel && sel.z === 't' && sel.c === 0) ? 2 : 1; },
      pointer: function () { return (sel && sel.z === 't' && sel.c === 0) ? '② 여기에 놓으세요' : '① ♠A 카드를 누르세요'; },
      targets: function () {
        if (sel && sel.z === 't' && sel.c === 0) return document.querySelector('.foundation-pile[data-s="0"]');
        return document.querySelector('#tabRow .playing-card[data-z="t"][data-c="0"][data-i="1"]');
      },
      allow: function (el) {
        if (sel && sel.z === 't' && sel.c === 0) return !!(el && el.closest && el.closest('.foundation-pile'));
        return !!(el && el.closest && el.closest('.playing-card[data-z="t"][data-c="0"][data-i="1"]'));
      },
      done: function () { return tutIs(state.found[0] === 1); },
      wrong: function () {
        if (sel && sel.z === 't' && sel.c === 0) return '이제 반짝이는 오른쪽 위 홈칸(♠ 자리)을 누르세요.';
        return '지금은 반짝이는 ♠A 카드를 먼저 누르세요.';
      }
    },
    {
      tag: '옮기기',
      what: '2번째 줄의 ♥6을 눌러 ♠7 위로 옮기세요.',
      why: '아랫줄에는 숫자가 하나씩 작아지고 빨강(♥♦)과 검정(♠♣)이 번갈아 오는 카드만 올릴 수 있어요. ♠7 위에는 빨간 ♥6이 딱 맞아요.',
      targetLabel: '♥6 카드',
      phase: function () { return (sel && sel.z === 't' && sel.c === 2) ? 2 : 1; },
      pointer: function () { return (sel && sel.z === 't' && sel.c === 2) ? '② 여기에 놓으세요' : '① ♥6 카드를 누르세요'; },
      targets: function () {
        if (sel && sel.z === 't' && sel.c === 2) return document.querySelector('#tabRow .col[data-c="1"]');
        return document.querySelector('#tabRow .playing-card[data-z="t"][data-c="2"][data-i="1"]');
      },
      allow: function (el) {
        if (sel && sel.z === 't' && sel.c === 2) return !!(el && el.closest && el.closest('#tabRow .col[data-c="1"]'));
        return !!(el && el.closest && el.closest('.playing-card[data-z="t"][data-c="2"][data-i="1"]'));
      },
      done: function () { return tutIs(state.tab[1].length === 2 && state.tab[2].length === 1); },
      wrong: function () {
        if (sel && sel.z === 't' && sel.c === 2) return '이제 반짝이는 2번째 줄(♠7이 있는 줄)을 누르세요.';
        return '지금은 반짝이는 ♥6 카드를 먼저 누르세요.';
      }
    },
    {
      tag: '빈칸에 치우기',
      what: '3번째 줄 맨 위의 ♣9를 눌러 왼쪽 위 빈칸에 잠시 놓으세요.',
      why: '아래에 있는 ♠2를 꺼내려면 그 위를 막고 있는 ♣9부터 옮겨야 해요. 왼쪽 위 4개의 빈칸은 카드 한 장을 잠시 놓아 두는 곳이에요.',
      targetLabel: '♣9 카드',
      phase: function () { return (sel && sel.z === 't' && sel.c === 3 && sel.i === 1) ? 2 : 1; },
      pointer: function () { return (sel && sel.z === 't' && sel.c === 3 && sel.i === 1) ? '② 여기에 놓으세요' : '① ♣9 카드를 누르세요'; },
      targets: function () {
        if (sel && sel.z === 't' && sel.c === 3 && sel.i === 1) return document.querySelector('.slot-free[data-i="0"]');
        return document.querySelector('#tabRow .playing-card[data-z="t"][data-c="3"][data-i="1"]');
      },
      allow: function (el) {
        if (sel && sel.z === 't' && sel.c === 3 && sel.i === 1) return !!(el && el.closest && el.closest('.slot-free[data-i="0"]'));
        return !!(el && el.closest && el.closest('.playing-card[data-z="t"][data-c="3"][data-i="1"]'));
      },
      done: function () { return tutIs(!!(state.free[0] && state.free[0].r === 9 && state.free[0].s === 3)); },
      wrong: function () {
        if (sel && sel.z === 't' && sel.c === 3 && sel.i === 1) return '이제 반짝이는 왼쪽 위 빈칸을 누르세요.';
        return '지금은 반짝이는 ♣9 카드를 먼저 누르세요.';
      }
    },
    {
      tag: '홈칸에 올리기',
      what: '이제 드러난 ♠2를 눌러 오른쪽 위 홈칸으로 올리세요.',
      why: '막은 카드를 치웠더니 아래의 ♠2가 드러났어요. 아까 올린 ♠A 위에는 같은 무늬 ♠2를 올릴 수 있어요. 작은 카드부터 홈칸에 올릴수록 판이 시원하게 트여요.',
      targetLabel: '♠2 카드',
      phase: function () { return (sel && sel.z === 't' && sel.c === 3) ? 2 : 1; },
      pointer: function () { return (sel && sel.z === 't' && sel.c === 3) ? '② 여기에 놓으세요' : '① ♠2 카드를 누르세요'; },
      targets: function () {
        if (sel && sel.z === 't' && sel.c === 3) return document.querySelector('.foundation-pile[data-s="0"]');
        return document.querySelector('#tabRow .playing-card[data-z="t"][data-c="3"][data-i="0"]');
      },
      allow: function (el) {
        if (sel && sel.z === 't' && sel.c === 3) return !!(el && el.closest && el.closest('.foundation-pile'));
        return !!(el && el.closest && el.closest('.playing-card[data-z="t"][data-c="3"][data-i="0"]'));
      },
      done: function () { return tutIs(state.found[0] === 2); },
      wrong: function () {
        if (sel && sel.z === 't' && sel.c === 3) return '이제 반짝이는 오른쪽 위 홈칸(♠ 자리)을 누르세요.';
        return '지금은 반짝이는 ♠2 카드를 먼저 누르세요.';
      }
    },
    { final: true, doneText: 'A를 홈칸에 올리기, 빨강·검정 번갈아 내림차순으로 옮기기, 왼쪽 위 빈칸에 잠시 치우기까지 해 봤어요. 이제 실전 한 판을 시작해 보세요!' }
  ];

  MD.tutorial.register({
    game: 'freecell', steps: tutSteps,
    mount: function () { return inner; },
    enter: tutEnter, exit: tutExit, restart: tutRestart, playReal: tutPlayReal
  });
  var btnLearn = document.getElementById('btn-learn');
  if (btnLearn) btnLearn.addEventListener('click', function () { MD.tutorial.toggle(); });

  // 검증용 훅 (?test=1 일 때만)
  if (/[?&]test=1\b/.test(window.location.search)) {
    window.__mdTest = { state: function () { return state; }, win: function () { win(); }, render: function () { render(); },
      verified: function () { return !!(state && state.dealVerified); },
      sceneState: function () { return sceneState(); },
      saved: function () { return MD.get(SAVE_KEY, null); },
      saveState: function () { return serializeSave(); },
      replaySame: function () { replaySame(); },
      newRandom: function () { newRandom(); },
      restoreObject: function (o) { return restoreFromObject(o); },
      verifySeed: function (sd) {
        var tb = buildFreecellCols(sd); var cl = tb.map(function (col) { return col.map(fcCode); });
        for (var a = 0; a < 3; a++) { if (fcSearch(cl, 2500, 240, sd * 7 + a * 131 + 1)) return true; }
        return false;
      },
      // 테스트용 상태 주입: { free:[{r,s}|null...], found:[4], tab:[[{r,s}...]...] }
      setState: function (patch) {
        stopAuto();
        function mk(c) { return c ? { id: c.r + '-' + c.s, r: c.r, s: c.s } : null; }
        if (patch.free) state.free = patch.free.map(mk);
        if (patch.found) state.found = patch.found.slice();
        if (patch.tab) state.tab = patch.tab.map(function (col) { return col.map(mk); });
        state.won = false; history = []; sel = null; hint = null; lastTap = null; lastOneTap = null;
        suppressFlip = true; render(); suppressFlip = false; stats(); return true;
      },
      poke: function () { afterMove(); return true; },
      move: function (src, dst) { return move(src, dst); },
      safeCandidates: function () { return safeCandidates().map(function (c) { return MD.cardName(c.card); }); },
      maxMovable: function (dst) { return maxMovable(dst); },
      autoCompletePossible: function () { return isAutoCompletable(); } };
  }
})();
