// =========================================================================
// Hey, My Brain! — 클론다이크 솔리테어 (Klondike Solitaire)
// 1장 뽑기 / 3장 뽑기 · 클릭 · 더블클릭 · 드래그 · 무제한 Undo · 자동 완성 · 힌트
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
  var overlay = document.getElementById('overlay');
  var elMsg = document.getElementById('status-msg');
  var elGame = document.getElementById('stat-game');
  var elMoves = document.getElementById('stat-moves');
  var elTime = document.getElementById('stat-time');
  var elWins = document.getElementById('stat-wins');
  var seedInput = document.getElementById('seed-input');
  var btnDraw1 = document.getElementById('btn-draw1');
  var btnDraw3 = document.getElementById('btn-draw3');

  var state = null;
  var history = [];
  var SAVE_KEY = 'klondike:save';
  var HIST_SAVE_MAX = 40; // 자동 저장에 함께 넣는 되돌리기 스택 상한(최근 40수)
  var sel = null;
  var hint = null;
  var lastTap = null;
  var autoTimer = null;
  var autoSeq = 0;
  var lastCw = 0, lastCh = 0, lastFanUp = 0, lastFanDown = 0;
  var colFans = [0, 0, 0, 0, 0, 0, 0];
  var suppressFlip = false;
  var drawPref = MD.get('klondike:draw', 1) === 3 ? 3 : 1;
  var lastOneTap = null;
  // 20261225c · 덱 → 버린 더미 뽑기 뒤집기 애니메이션(380ms · 3장 뽑기는 60ms 시차) — 진행 중에는 자동 이동을 잠시 기다립니다.
  var DRAW_FLIP_MS = 380, DRAW_FLIP_STAGGER = 60;
  var drawFxUntil = 0;

  function isRed(s) { return s === 1 || s === 2; }

  // =========================================================================
  // 100% 풀리는 판 보장 — 역산 생성 + 해법 검증 (100% 자체 구현)
  //  완성된 파운데이션에서 카드를 합법적인 역순으로 꺼내 7열+스톡에 분배하고,
  //  기록한 역수순을 뒤집어 실제 게임 규칙으로 끝까지 풀리는지 검증합니다.
  // =========================================================================
  function klCodeRank(code) { return Math.floor(code / 4) + 1; }
  function klCodeSuit(code) { return code % 4; }
  function klGen(seed, drawMode, attempt) {
    var mix = (Math.imul(seed, 2654435761) ^ Math.imul(drawMode, 0x9E3779B1) ^ Math.imul(attempt + 1, 0x85EBCA6B)) >>> 0;
    var rng = MD.mulberry32(mix);
    var targets = MD.shuffle([1, 2, 3, 4, 5, 6, 7], rng);
    var isStock = [];
    for (var i = 0; i < 52; i++) isStock.push(i < 24);
    MD.shuffle(isStock, rng);
    var remainRank = [13, 13, 13, 13];
    var cols = [[], [], [], [], [], [], []];
    var sizes = [0, 0, 0, 0, 0, 0, 0];
    var waste = [], stock = [], ops = [];
    var popped = 0, pending = 0;
    function validTopSeq(col, k) {
      var n = col.length; if (k < 1 || k > n) return false;
      for (var j = n - k; j < n - 1; j++) {
        var a = col[j], b = col[j + 1];
        if (klCodeRank(b) !== klCodeRank(a) - 1) return false;
        if (isRed(klCodeSuit(a)) === isRed(klCodeSuit(b))) return false;
      }
      return true;
    }
    function tryMix() {
      var cands = [];
      for (var b = 0; b < 7; b++) {
        var col = cols[b], n = col.length; if (!n) continue;
        for (var k = 1; k <= n; k++) {
          if (!validTopSeq(col, k)) break;
          var okB;
          if (k === n) okB = klCodeRank(col[0]) === 13;
          else { var below = col[n - k - 1], first = col[n - k]; okB = klCodeRank(below) === klCodeRank(first) + 1 && isRed(klCodeSuit(below)) !== isRed(klCodeSuit(first)); }
          if (!okB) continue;
          for (var a = 0; a < 7; a++) { if (a !== b && sizes[a] + k <= targets[a]) cands.push([b, a, k]); }
        }
      }
      if (!cands.length) return;
      var pick = cands[Math.floor(rng() * cands.length)];
      var B = pick[0], A = pick[1], kk = pick[2];
      var seq = cols[B].splice(cols[B].length - kk);
      for (var q = 0; q < seq.length; q++) cols[A].push(seq[q]);
      sizes[B] -= kk; sizes[A] += kk;
      ops.push({ t: 'T2T', from: B, to: A, k: kk });
    }
    var guard = 0;
    while (popped < 52 && guard++ < 5000) {
      if (rng() < 0.6) tryMix();
      if (popped >= 52) break;
      if (rng() < 0.25) tryMix();
      var nonEmpty = []; for (var s0 = 0; s0 < 4; s0++) if (remainRank[s0] > 0) nonEmpty.push(s0);
      var suit = nonEmpty[Math.floor(rng() * nonEmpty.length)];
      var r = remainRank[suit]--;
      var code = (r - 1) * 4 + suit;
      popped++;
      if (isStock[popped - 1]) {
        waste.push(code); pending++; ops.push({ t: 'F2W', s: suit, r: r });
      } else {
        var avail = []; for (var c = 0; c < 7; c++) if (sizes[c] < targets[c]) avail.push(c);
        var colIdx = avail[Math.floor(rng() * avail.length)];
        cols[colIdx].push(code); sizes[colIdx]++;
        ops.push({ t: 'F2T', s: suit, r: r, col: colIdx });
      }
      if (pending >= drawMode) {
        for (var w0 = 0; w0 < drawMode; w0++) stock.push(waste.pop());
        pending -= drawMode;
        ops.push({ t: 'W2S', n: drawMode });
      }
    }
    if (popped !== 52 || pending !== 0 || waste.length !== 0 || stock.length !== 24) return null;
    for (var c2 = 0; c2 < 7; c2++) if (sizes[c2] !== targets[c2]) return null;
    return { tab: cols, stock: stock, ops: ops };
  }
  function klVerify(g, drawMode) {
    var cols = g.tab.map(function (c) { return c.map(function (code, idx) { return { code: code, faceUp: idx === c.length - 1 }; }); });
    var stock = g.stock.slice();
    var waste = [];
    var found = [0, 0, 0, 0];
    function canFoundK(code) { return found[klCodeSuit(code)] === klCodeRank(code) - 1; }
    function canDropOnColK(code, col) {
      if (!col.length) return klCodeRank(code) === 13;
      var top = col[col.length - 1].code;
      return klCodeRank(top) === klCodeRank(code) + 1 && isRed(klCodeSuit(top)) !== isRed(klCodeSuit(code));
    }
    function flipK(col) { if (col.length && !col[col.length - 1].faceUp) col[col.length - 1].faceUp = true; }
    function validSeqK(cards) {
      for (var i = 0; i < cards.length; i++) if (!cards[i].faceUp) return false;
      for (var j = 0; j < cards.length - 1; j++) {
        var a = cards[j].code, b = cards[j + 1].code;
        if (klCodeRank(b) !== klCodeRank(a) - 1) return false;
        if (isRed(klCodeSuit(a)) === isRed(klCodeSuit(b))) return false;
      }
      return true;
    }
    var ops = g.ops;
    for (var i = ops.length - 1; i >= 0; i--) {
      var op = ops[i];
      if (op.t === 'F2T') {
        var col = cols[op.col];
        if (!col.length) return false;
        var top = col[col.length - 1];
        if (top.code !== (op.r - 1) * 4 + op.s || !top.faceUp || !canFoundK(top.code)) return false;
        col.pop(); found[klCodeSuit(top.code)] = klCodeRank(top.code); flipK(col);
      } else if (op.t === 'T2T') {
        var A = cols[op.to], B = cols[op.from];
        if (A.length < op.k) return false;
        var seq = A.slice(A.length - op.k);
        if (!validSeqK(seq) || !canDropOnColK(seq[0].code, B)) return false;
        A.length -= op.k;
        for (var q = 0; q < seq.length; q++) B.push(seq[q]);
        flipK(A);
      } else if (op.t === 'F2W') {
        if (!waste.length) return false;
        var wc = waste.pop();
        if (wc.code !== (op.r - 1) * 4 + op.s || !wc.faceUp || !canFoundK(wc.code)) return false;
        found[klCodeSuit(wc.code)] = klCodeRank(wc.code);
      } else if (op.t === 'W2S') {
        if (stock.length < op.n) return false;
        for (var z = 0; z < op.n; z++) { var cc = stock.pop(); waste.push({ code: cc, faceUp: true }); }
      }
    }
    return found[0] === 13 && found[1] === 13 && found[2] === 13 && found[3] === 13;
  }
  // 한 시도(att)를 배치로 만들고 해법 검증을 통과하면 반환 (검증 세부는 그대로)
  function klBuildDeal(seed, drawMode, att) {
    var g = klGen(seed, drawMode, att);
    if (!g) return null;
    if (!klVerify(g, drawMode)) return null;
    var tab = g.tab.map(function (col) {
      return col.map(function (code, idx) {
        var r = klCodeRank(code), s = klCodeSuit(code);
        return { id: r + '-' + s, r: r, s: s, faceUp: idx === col.length - 1 };
      });
    });
    // 표준 클론다이크 배치: 왼쪽부터 1장, 2장, … 7장 순으로 늘어서도록 열을 장수 순으로 정렬
    tab.sort(function (a, b) { return a.length - b.length; });
    var st = g.stock.map(function (code) { var r = klCodeRank(code), s = klCodeSuit(code); return { id: r + '-' + s, r: r, s: s, faceUp: false }; });
    return { tab: tab, stock: st, verified: true };
  }
  // 사전 해법 검증을 마친 시드 풀 (1장·3장 뽑기별) — 검증 실패 시엔 반드시 이 풀에서 검증된(verified:true) 판을 돌려줍니다.
  var VERIFIED_POOLS = { 1: [ /* __KL_POOL_1__ */ 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31, 32 ], 3: [ /* __KL_POOL_3__ */ 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31, 32 ] };
  function klWinningDeal(seed, drawMode) {
    for (var att = 0; att < 40; att++) {
      var d = klBuildDeal(seed, drawMode, att);
      if (d) return d;
    }
    // 검증 실패 → 사전 검증된 시드 풀에서 반드시 검증된 판만 제공
    var pool = (drawMode === 3) ? VERIFIED_POOLS[3] : VERIFIED_POOLS[1];
    var start = MD.hashStr('klpool:' + drawMode + ':' + seed) % pool.length;
    for (var pi = 0; pi < pool.length; pi++) {
      var pd = klBuildDeal(pool[(start + pi) % pool.length], drawMode, 0);
      if (pd) return pd;
    }
    return null; // 사전 검증된 풀이므로 도달하지 않습니다.
  }

  function deal(seed, isDaily, dKey) {
    stopAuto();
    MD.stopCelebrate();
    if (MD.cancelHintFlow) MD.cancelHintFlow();
    if (state && state.moves > 0 && !state.won) MD.resetStreak('klondike');
    // 100% 풀리는 판 보장: 해법 검증을 통과한 판만 출제합니다.
    var wd = klWinningDeal(seed, drawPref);
    if (!wd) {
      var kp = (drawPref === 3) ? VERIFIED_POOLS[3] : VERIFIED_POOLS[1]; // 사전 검증된 풀에서만(도달하지 않음)
      for (var kq = 0; kq < kp.length && !wd; kq++) wd = klBuildDeal(kp[kq], drawPref, 0);
    }
    var tab = wd.tab;
    state = {
      seed: seed, daily: !!isDaily, dailyKey: isDaily ? (dKey || MD.dateKey()) : null, dealVerified: !!(wd && wd.verified), drawMode: drawPref, stock: wd.stock, waste: [],
      found: [0, 0, 0, 0], tab: tab, moves: 0, elapsed: 0, won: false, _t0: null
    };
    history = []; sel = null; hint = null; lastTap = null; lastOneTap = null;
    drawFxUntil = 0;
    MD.clearEnded();
    MD.hideOverlay(overlay);
    suppressFlip = true;
    render();
    suppressFlip = false;
    MD.sound('deal');
    setDefaultMsg(); stats();
    if (seedInput) seedInput.value = String(seed);
    syncDrawButtons();
    clearSave(); // 새 판 시작 — 이전 판의 자동 저장을 지웁니다(중단 상태는 다음 수부터 다시 저장).
  }

  // ---------- 장면 저장 · 이어하기 ----------
  function sceneState() {
    if (!state) return null;
    return {
      v: 1, seed: state.seed, daily: !!state.daily, dailyKey: state.dailyKey || null, drawMode: state.drawMode,
      stock: state.stock, waste: state.waste, found: state.found, tab: state.tab,
      moves: state.moves, elapsed: Math.round(getElapsed() * 10) / 10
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
    var label = (state.daily ? MD.dailyTag(state.dailyKey) + ' #' : '게임 #') + state.seed + ' · ' + state.drawMode + '장';
    return { title: '클론다이크', note: label + ' · ' + state.moves + '수 · ' + MD.fmtTime(getElapsed()), state: serializeSave() };
  }
  // 진행 상태를 localStorage(md:klondike:save)에 자동 저장 (+ 홈 '하던 게임 이어하기' 진행 정보)
  function persistSave() {
    if (MD.tutorial && MD.tutorial.active()) return; // 배우기 중에는 자동 저장을 건드리지 않습니다(격리)
    if (!state) return;
    if (state.won) { clearSave(); return; }
    if (state.moves < 1) { clearSave(); return; } // 아직 한 수도 두지 않은 판(되돌리기로 0수로 돌아온 경우 포함)은 저장하지 않습니다.
    try { window.localStorage.setItem('md:' + SAVE_KEY, JSON.stringify(serializeSave())); } catch (e) { /* 저장 불가 환경 무시 */ }
    var pi = progressInfo();
    if (pi) MD.saveProgressNow('klondike', pi); else MD.clearProgress('klondike');
  }
  function clearSave() {
    try { window.localStorage.removeItem('md:' + SAVE_KEY); } catch (e) { /* noop */ }
    MD.clearProgress('klondike');
  }
  function restoreFromObject(o) {
    if (!o || typeof o !== 'object' || !Array.isArray(o.tab) || o.tab.length !== 7 || !Array.isArray(o.stock) || !Array.isArray(o.waste) || !Array.isArray(o.found)) return false;
    function mk(c, forceDown) { return c ? { id: c.r + '-' + c.s, r: c.r, s: c.s, faceUp: forceDown ? false : (c.faceUp !== false) } : null; }
    drawPref = o.drawMode === 3 ? 3 : 1;
    deal(o.seed >>> 0, !!o.daily, o.dailyKey || null);
    state.tab = o.tab.map(function (col) { return (col || []).map(function (c) { return mk(c); }); });
    state.stock = o.stock.map(function (c) { return mk(c, true); });
    state.waste = o.waste.map(function (c) { return mk(c); });
    state.found = o.found.slice(0, 4).map(function (x) { return x || 0; });
    state.moves = o.moves || 0;
    state.elapsed = (typeof o.elapsed === 'number' && o.elapsed >= 0) ? o.elapsed : 0;
    state.won = false; state._t0 = state.elapsed > 0 ? Date.now() : null;
    history = Array.isArray(o.hist) ? o.hist.slice() : [];
    sel = null; hint = null; lastTap = null; lastOneTap = null;
    MD.clearEnded(); MD.hideOverlay(overlay);
    suppressFlip = true; render(); suppressFlip = false; stats(); syncDrawButtons();
    if (seedInput) seedInput.value = String(state.seed);
    persistSave();
    return true;
  }

  function snapshot() {
    return JSON.stringify({
      seed: state.seed, drawMode: state.drawMode, stock: state.stock, waste: state.waste,
      found: state.found, tab: state.tab, moves: state.moves, elapsed: getElapsed(), won: state.won
    });
  }
  function restore(snap) {
    var s = JSON.parse(snap);
    state.seed = s.seed; state.drawMode = s.drawMode; state.stock = s.stock; state.waste = s.waste;
    state.found = s.found; state.tab = s.tab; state.moves = s.moves; state.elapsed = s.elapsed; state.won = s.won;
    state._t0 = (s.elapsed > 0 && !s.won) ? Date.now() : null;
  }
  function getElapsed() { return state ? state.elapsed + (state._t0 ? (Date.now() - state._t0) / 1000 : 0) : 0; }
  function startTimer() { if (!state._t0 && !state.won) state._t0 = Date.now(); }
  function stopTimer() { state.elapsed = getElapsed(); state._t0 = null; }

  function canFound(card) { return state.found[card.s] === card.r - 1; }
  function canDropOnCol(card, col) {
    if (!col.length) return card.r === 13;
    var top = col[col.length - 1];
    if (!top.faceUp) return false;
    return top.r === card.r + 1 && isRed(top.s) !== isRed(card.s);
  }
  function isValidSeq(col, i) {
    if (i < 0 || i >= col.length || !col[i].faceUp) return false;
    for (var k = i; k < col.length - 1; k++) {
      if (!col[k + 1].faceUp) return false;
      if (col[k].r !== col[k + 1].r + 1) return false;
      if (isRed(col[k].s) === isRed(col[k + 1].s)) return false;
    }
    return true;
  }
  function flipExposed(col) {
    var flipped = 0;
    while (col.length && !col[col.length - 1].faceUp) { col[col.length - 1].faceUp = true; flipped++; }
    return flipped;
  }

  function sourceCards(src) {
    if (src.z === 'waste') return state.waste.length ? [state.waste[state.waste.length - 1]] : [];
    if (src.z === 't') return state.tab[src.c].slice(src.i);
    // 기초 더미(파운데이션) 맨 위 카드 — 타블로로 다시 내릴 수 있습니다(표준 클론다이크 규칙)
    if (src.z === 'b') { var fr = state.found[src.s] || 0; return fr > 0 ? [{ id: fr + '-' + src.s, r: fr, s: src.s, faceUp: true }] : []; }
    return [];
  }

  function move(src, dst) {
    if (!src || !dst) return false;
    var cards = sourceCards(src);
    if (!cards.length) return false;
    if (src.z === 't') {
      if (dst.z === 't' && src.c === dst.c) return false;
      if (!isValidSeq(state.tab[src.c], src.i)) return false;
    }
    if (src.z === 'b' && dst.z !== 't') return false; // 파운데이션 카드는 타블로로만 내립니다
    if (dst.z === 'b') {
      if (cards.length !== 1 || !canFound(cards[0])) return false;
    } else if (dst.z === 't') {
      if (!canDropOnCol(cards[0], state.tab[dst.c])) return false;
    } else return false;

    history.push(snapshot());
    if (src.z === 'waste') state.waste.pop();
    else if (src.z === 'b') state.found[src.s] = cards[0].r - 1;
    else state.tab[src.c].splice(src.i);
    if (dst.z === 'b') state.found[cards[0].s] = cards[0].r;
    else state.tab[dst.c].push.apply(state.tab[dst.c], cards);
    if (src.z === 't') flipExposed(state.tab[src.c]);

    state.moves++; startTimer(); sel = null; hint = null; lastTap = null;
    if (MD.cancelHintFlow) MD.cancelHintFlow();
    MD.sound('place');
    if (state.found[0] === 13 && state.found[1] === 13 && state.found[2] === 13 && state.found[3] === 13) win();
    else { render(); if (dst.z === 'b' && MD.autoFoundComboFx) MD.autoFoundComboFx(cards[0].s); setDefaultMsg(); afterMove(); }
    persistSave();
    return true;
  }

  // 드롭 가능 여부 (드래그 하이라이트·스냅 판정용, 상태를 바꾸지 않음)
  function validDrop(src, dst) {
    if (!src || !dst || samePlace(src, dst)) return false;
    var cards = sourceCards(src);
    if (!cards.length) return false;
    if (src.z === 't' && !isValidSeq(state.tab[src.c], src.i)) return false;
    if (dst.z === 'b') return cards.length === 1 && canFound(cards[0]);
    if (dst.z === 't') return canDropOnCol(cards[0], state.tab[dst.c]);
    return false;
  }

  function drawStock() {
    stopAuto();
    if (state.won) return;
    if (!state.stock.length && !state.waste.length) { MD.toast('덱과 버린 카드가 모두 비었습니다.'); return; }
    history.push(snapshot());
    var drawUids = [], stockRect = null;
    if (state.stock.length) {
      // 뽑기 전 덱 카드의 화면 위치 — 뽑힌 카드가 이 자리에서 버린 더미로 날아오며 뒤집힙니다.
      var stockCardEl = inner.querySelector('.stock-pile .playing-card');
      stockRect = stockCardEl ? stockCardEl.getBoundingClientRect() : null;
      var n = Math.min(state.drawMode, state.stock.length);
      for (var i = 0; i < n; i++) {
        var c = state.stock.pop();
        c.faceUp = true;
        state.waste.push(c);
        drawUids.push(c.id);
      }
      setMsg(state.drawMode === 3 ? '덱에서 ' + n + '장을 뽑았습니다.' : '덱에서 1장을 뽑았습니다.');
    } else {
      state.stock = state.waste.slice().reverse();
      state.stock.forEach(function (c) { c.faceUp = false; });
      state.waste = [];
      setMsg('버린 카드를 뒤집어 덱으로 되돌렸습니다.');
    }
    startTimer(); state.moves++; sel = null; hint = null;
    if (MD.cancelHintFlow) MD.cancelHintFlow();
    MD.sound('draw');
    drawFxUntil = 0;
    render();
    if (drawUids.length && stockRect) playDrawFlip(drawUids, stockRect);
    stats();
    afterMove();
    persistSave();
  }

  // 20261225c · 덱에서 버린 더미로 날아오며 뒤집히는 카드(뒷면 → 앞면) — 실패해도 상태에는 영향 없음(순수 연출)
  function playDrawFlip(uids, stockRect) {
    if (!uids || !uids.length || !stockRect || MD.prefersReducedMotion()) return;
    var els = inner.querySelectorAll('.waste-pile .playing-card');
    var picked = [];
    for (var u = 0; u < uids.length; u++) {
      for (var i = 0; i < els.length; i++) {
        if (els[i].dataset.uid === uids[u]) { picked.push({ el: els[i], order: u }); break; }
      }
    }
    if (!picked.length) return;
    for (var k = 0; k < picked.length; k++) {
      var node = picked[k].el;
      var dr = node.getBoundingClientRect();
      if (!dr.width) continue;
      var dx = stockRect.left - dr.left, dy = stockRect.top - dr.top;
      node._drawZ = node.style.zIndex;
      node.style.setProperty('--fd-dx', dx.toFixed(2) + 'px');
      node.style.setProperty('--fd-dy', dy.toFixed(2) + 'px');
      node.style.setProperty('--card-flip-dur', DRAW_FLIP_MS + 'ms');
      node.style.setProperty('--card-flip-delay', (picked[k].order * DRAW_FLIP_STAGGER) + 'ms');
      node.style.zIndex = String(96 + picked[k].order);
      node.classList.add('card-flip-draw');
      var cov = document.createElement('span');
      cov.className = 'card-flip-cover';
      cov.setAttribute('aria-hidden', 'true');
      node.appendChild(cov);
    }
    var total = DRAW_FLIP_MS + (picked.length - 1) * DRAW_FLIP_STAGGER;
    drawFxUntil = Date.now() + total;
    setTimeout(function () {
      for (var k2 = 0; k2 < picked.length; k2++) {
        var n2 = picked[k2].el;
        n2.classList.remove('card-flip-draw');
        var c2 = n2.querySelector('.card-flip-cover');
        if (c2 && c2.parentNode) c2.parentNode.removeChild(c2);
        n2.style.zIndex = n2._drawZ || '';
        n2.style.removeProperty('--fd-dx'); n2.style.removeProperty('--fd-dy');
        n2.style.removeProperty('--card-flip-dur'); n2.style.removeProperty('--card-flip-delay');
        delete n2._drawZ;
      }
    }, total + 60);
  }

  function undo() {
    stopAuto();
    if (!history.length) { MD.toast('되돌릴 수 있는 이동이 없습니다.'); return; }
    if (MD.cancelHintFlow) MD.cancelHintFlow();
    restore(history.pop());
    sel = null; hint = null;
    drawFxUntil = 0;
    MD.hideOverlay(overlay);
    MD.sound('undo');
    render(); setDefaultMsg(); stats();
    persistSave();
  }

  // ---------- 자동 이동(더블클릭 · 원탭) ----------
  // 우선순위: 1) 파운데이션 → 2) 이어 붙일 수 있는 타블로 열 → 3) 빈 타블로 열(킹만)
  function bestAutoDest(src) {
    var cards = sourceCards(src);
    if (!cards.length) return null;
    var card = cards[0];
    if (src.z === 't' && !isValidSeq(state.tab[src.c], src.i)) return null;
    // 파운데이션 위의 카드: 타블로 열(이어 붙일 수 있는 곳, K는 빈 열)로만 내립니다
    if (src.z === 'b') {
      for (var bd = 0; bd < 7; bd++) {
        if (state.tab[bd].length && canDropOnCol(card, state.tab[bd])) return { z: 't', c: bd };
      }
      if (card.r === 13) { for (var be = 0; be < 7; be++) if (!state.tab[be].length) return { z: 't', c: be }; }
      return null;
    }
    // 1) 파운데이션 (한 장만)
    if (cards.length === 1 && canFound(card)) return { z: 'b', s: card.s };
    // 2) 이어 붙일 수 있는 타블로 열 (빈 열 제외, 뒤집힌 카드를 드러내는 수 우선)
    var best = null, bestScore = -1;
    for (var d = 0; d < 7; d++) {
      if (src.z === 't' && d === src.c) continue;
      var col = state.tab[d];
      if (!col.length) continue;
      if (!canDropOnCol(card, col)) continue;
      var sc = 60 - cards.length;
      if (src.z === 't' && src.i > 0 && !state.tab[src.c][src.i - 1].faceUp) sc += 20;
      if (sc > bestScore) { bestScore = sc; best = d; }
    }
    if (best !== null) return { z: 't', c: best };
    // 3) 빈 타블로 열 — K(킹)만, 원래 열이 통째로 비게 되는 이동은 제외
    if (card.r === 13) {
      for (var e = 0; e < 7; e++) {
        if (src.z === 't' && e === src.c) continue;
        if (state.tab[e].length === 0) {
          if (src.z === 't' && src.i === 0) continue;
          return { z: 't', c: e };
        }
      }
    }
    return null;
  }
  function autoMove(src) {
    var dst = bestAutoDest(src);
    if (!dst) return false;
    var card = sourceCards(src)[0];
    if (!move(src, dst)) return false;
    if (!state.won) setMsg(MD.cardText(card) + ' 카드를 ' + (dst.z === 'b' ? '파운데이션으로' : (dst.c + 1) + '번째 줄로') + ' 자동 이동했습니다.');
    return true;
  }

  function findHint() {
    var best = null;
    var ko = function (c) { return MD.SUITS[c.s].name + ' ' + MD.RANK[c.r]; };
    function consider(src, dst, score, why, where, answer) {
      var text = why + ' ' + answer;
      if (!best || score > best.score) best = { src: src, dst: dst, score: score, why: why, where: where, answer: answer, text: text };
    }
    // 1) 파운데이션
    if (state.waste.length) {
      var wc = state.waste[state.waste.length - 1];
      if (canFound(wc)) consider({ z: 'waste' }, { z: 'b', s: wc.s }, 200 - wc.r,
        ko(wc) + ' 카드를 홈(파운데이션)으로 바로 올릴 수 있어요.',
        '버린 카드 더미(웨이스트) 맨 위의 ' + ko(wc) + ' 카드를 보세요.',
        ko(wc) + ' 카드를 파운데이션(홈)으로 올리세요.');
    }
    for (var c = 0; c < 7; c++) {
      var col = state.tab[c];
      if (col.length && col[col.length - 1].faceUp) {
        var top = col[col.length - 1];
        if (canFound(top)) consider({ z: 't', c: c, i: col.length - 1 }, { z: 'b', s: top.s }, 200 - top.r,
          ko(top) + ' 카드를 홈(파운데이션)으로 바로 올릴 수 있어요.',
          (c + 1) + '번째 줄 맨 위의 ' + ko(top) + ' 카드를 보세요.',
          ko(top) + ' 카드를 파운데이션(홈)으로 올리세요.');
      }
    }
    if (best) return best;
    // 2) 버린 카드 → 캐스케이드
    if (state.waste.length) {
      var wc2 = state.waste[state.waste.length - 1];
      for (var d = 0; d < 7; d++) {
        if (canDropOnCol(wc2, state.tab[d])) {
          var dcol = state.tab[d];
          var dtop = dcol.length ? dcol[dcol.length - 1] : null;
          var whyW = dcol.length
            ? '버린 카드 더미의 ' + ko(wc2) + MD.josa(ko(wc2), '을') + ' ' + (d + 1) + '번째 줄 ' + ko(dtop) + ' 위로 올려 줄을 길게 이어요.'
            : '빈 열에는 K만 놓을 수 있어요 — 버린 카드 더미의 ' + ko(wc2) + MD.josa(ko(wc2), '으로') + ' 빈 열을 채워 보세요.';
          consider({ z: 'waste' }, { z: 't', c: d }, dcol.length ? 90 : 30, whyW,
            '버린 카드 더미 맨 위의 ' + ko(wc2) + ' 카드와 ' + (d + 1) + '번째 줄' + (dtop ? ' ' + ko(dtop) + ' 위' : '(빈 줄)') + MD.josa(dtop ? '위' : '(빈 줄)', '을') + ' 보세요.',
            ko(wc2) + ' 카드를 ' + (d + 1) + '번째 줄' + (dcol.length ? ' ' + ko(dtop) + ' 위' : '(빈 줄)') + '로 옮기세요.');
        }
      }
    }
    // 3) 캐스케이드 → 캐스케이드
    for (var s = 0; s < 7; s++) {
      var src = state.tab[s];
      for (var i = 0; i < src.length; i++) {
        if (!src[i].faceUp) continue;
        if (!isValidSeq(src, i)) continue;
        var seqLen = src.length - i;
        for (var t = 0; t < 7; t++) {
          if (t === s) continue;
          if (!canDropOnCol(src[i], state.tab[t])) continue;
          var destCol = state.tab[t];
          var emptyDest = destCol.length === 0;
          if (emptyDest && i === 0) continue;
          var sc = emptyDest ? 25 : 60;
          var why = [];
          if (i > 0 && !src[i - 1].faceUp) { sc += 20; why.push('뒤집힌 카드를 새로 열 수 있는 이동이에요'); }
          if (emptyDest) why.push('빈 열에 ' + MD.RANK[src[i].r] + MD.josa(MD.RANK[src[i].r], '을') + ' 옮겨 막힌 줄을 정리할 수 있어요');
          if (!emptyDest && i > 0 && src[i - 1].faceUp) why.push(ko(src[i]) + MD.josa(ko(src[i]), '을') + ' ' + ko(destCol[destCol.length - 1]) + ' 위로 옮기면 다음 수가 열려요');
          sc -= seqLen;
          var moveTxt = ko(src[i]) + (seqLen > 1 ? ' ' + seqLen + '장 묶음을 ' : ' 카드를 ') + (t + 1) + '번째 줄' + (emptyDest ? '(빈 줄)' : ' ' + ko(destCol[destCol.length - 1]) + ' 위') + '로 옮기세요.';
          consider({ z: 't', c: s, i: i }, { z: 't', c: t }, sc,
            why.length ? why.join(', ') + '.' : '내림차순이면서 빨간색과 검정색이 번갈아 놓인 카드라 이 줄로 옮길 수 있어요.',
            (s + 1) + '번째 줄의 ' + ko(src[i]) + (seqLen > 1 ? '부터 ' + seqLen + '장 묶음' : ' 카드') + MD.josa(seqLen > 1 ? '묶음' : '카드', '과') + ' ' + (t + 1) + '번째 줄' + (emptyDest ? '(빈 줄)' : ' ' + ko(destCol[destCol.length - 1]) + ' 위') + MD.josa(emptyDest ? '(빈 줄)' : '위', '을') + ' 보세요.',
            moveTxt);
        }
      }
    }
    if (best) return best;
    if (state.stock.length) return { src: { z: 'stock' }, dst: null, score: 1,
      where: '왼쪽 위 덱(스톡)을 보세요.',
      why: '덱에 아직 카드가 ' + state.stock.length + '장 남아 있어 새 카드를 뽑을 수 있어요 — 새 카드가 다음 수를 만들어 줍니다.',
      answer: '덱을 눌러 카드를 뽑으세요.',
      text: '덱을 눌러 새 카드를 뽑아 보세요 — 새 카드가 다음 수를 만들어 줍니다.' };
    if (state.waste.length) return { src: { z: 'stock' }, dst: null, score: 1,
      where: '왼쪽 위 빈 덱 자리를 보세요.',
      why: '덱은 비었지만 버린 카드 더미에 카드가 남아 있어 뒤집어 다시 돌릴 수 있어요.',
      answer: '덱을 눌러 버린 카드를 되돌리세요.',
      text: '덱을 눌러 버린 카드를 되돌리세요 — 다시 한 바퀴 돌면 새 길이 보여요.' };
    return null;
  }

  function showHint() {
    if (!state || state.won) return;
    if (MD.hintBlocked && MD.hintBlocked()) { MD.toast('무힌트 챌린지 중에는 힌트를 쓸 수 없어요 — 챌린지를 끄면 다시 사용할 수 있어요.'); return; }
    state.hintUsed = true;
    hint = findHint();
    if (!hint) { var noMsg = '지금 가능한 이동이 없어요. 되돌리거나 새 게임을 시작해 보세요.'; setMsg(noMsg); MD.hintBubble(noMsg); MD.toast('가능한 이동을 찾지 못했습니다.'); render(); return; }
    var h = hint;
    if (h.src.z === 'stock') {
      sel = null; hint = null; render();
      setMsg('힌트 1단계 · ' + h.where);
      MD.hintFlow({
        where: h.where, why: h.why, answer: h.answer,
        onStep: function (step) {
          if (!state || state.won) return;
          if (step === 0) setMsg('힌트 1단계 · ' + h.where);
          else if (step === 1) setMsg('힌트 2단계 · ' + h.why);
          else setMsg('힌트 3단계 · ' + h.answer);
        }
      });
      return;
    }
    sel = h.src; render();
    setMsg('힌트 1단계 · ' + h.where);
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
  function stopAuto() { autoSeq++; if (autoTimer) { clearInterval(autoTimer); autoTimer = null; } }

  // '안전한 카드' 판정 — A·2는 무조건, 그 외에는 반대 색 두 수트의 (숫자-1) 카드가
  // 이미 모두 파운데이션에 올라가 더 이상 타블로 받침으로 쓰일 일이 없는 카드.
  function isSafeFoundation(card) {
    if (!card || state.found[card.s] !== card.r - 1) return false;
    if (card.r <= 2) return true;
    var oppMin = isRed(card.s) ? Math.min(state.found[0], state.found[3]) : Math.min(state.found[1], state.found[2]);
    return oppMin >= card.r - 1;
  }
  function safeCandidates() {
    var out = [];
    if (state.waste.length) {
      var wc = state.waste[state.waste.length - 1];
      if (isSafeFoundation(wc)) out.push({ card: wc, src: { z: 'waste' } });
    }
    for (var c = 0; c < 7; c++) {
      var col = state.tab[c];
      if (!col.length) continue;
      var top = col[col.length - 1];
      if (top.faceUp && isSafeFoundation(top)) out.push({ card: top, src: { z: 't', c: c, i: col.length - 1 } });
    }
    out.sort(function (a, b) { return a.card.r - b.card.r || a.card.s - b.card.s; });
    return out;
  }
  function afterMove() {
    if (!state || state.won) return;
    // 뽑기 뒤집기 연출이 아직 날아가는 중이면, 다 안착한 뒤에 자동 이동을 이어서 시작합니다(모션이 겹쳐 끊기지 않게).
    var waitFx = drawFxUntil - Date.now();
    if (waitFx > 0) {
      var seqFx = autoSeq;
      setTimeout(function () { if (seqFx === autoSeq && state && !state.won) afterMove(); }, waitFx + 30);
      return;
    }
    if (maybeAutoFound()) return;
    maybeAuto();
  }
  function maybeAutoFound() {
    if (state.tut) return false; // 배우기 판에서는 자동 도우미를 멈춥니다
    if (state.won || !MD.autoFoundOn()) return false;
    if (autoTimer) return true;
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
      if (best.src.z === 'waste') state.waste.pop();
      else { state.tab[best.src.c].pop(); flipExposed(state.tab[best.src.c]); }
      state.found[best.card.s] = best.card.r;
      state.moves++; startTimer(); sel = null; hint = null; moved++;
      MD.sound('place');
      if (state.found[0] === 13 && state.found[1] === 13 && state.found[2] === 13 && state.found[3] === 13) { clearInterval(autoTimer); autoTimer = null; win(); return; }
      render();
      setMsg('🪄 ' + MD.cardText(best.card) + ' 카드를 파운데이션으로 자동으로 올렸습니다.');
      if (MD.autoFoundComboFx) MD.autoFoundComboFx(best.card.s);
      persistSave();
    }, MD.AUTO_STEP_MS || 180);
  }

  function noFaceDown() {
    for (var c = 0; c < 7; c++) for (var k = 0; k < state.tab[c].length; k++) if (!state.tab[c][k].faceUp) return false;
    return true;
  }
  // 자동 완성 가능 여부 — 모든 타블로 카드가 앞면이고, 덱을 넘기며 가장 낮은 카드부터 올리면 52장이 모두 정리되는지 시뮬레이션
  function isAutoCompletable() {
    if (!noFaceDown()) return false;
    var found = state.found.slice();
    var tab = state.tab.map(function (c) { return c.slice(); });
    var stock = state.stock.slice();
    var waste = state.waste.slice();
    function all13() { return found[0] === 13 && found[1] === 13 && found[2] === 13 && found[3] === 13; }
    function playAll() {
      var played = false, guard = 0;
      while (guard++ < 200) {
        if (waste.length) {
          var wc = waste[waste.length - 1];
          if (found[wc.s] === wc.r - 1) { waste.pop(); found[wc.s] = wc.r; played = true; continue; }
        }
        for (var c = 0; c < 7; c++) {
          if (tab[c].length) {
            var top = tab[c][tab[c].length - 1];
            if (found[top.s] === top.r - 1) { tab[c].pop(); found[top.s] = top.r; played = true; }
          }
        }
      }
      return played;
    }
    var idle = 0, guard2 = 0;
    while (guard2++ < 5000) {
      if (playAll()) idle = 0;
      if (all13()) return true;
      if (!stock.length && !waste.length) return false;
      if (stock.length) { var n = Math.min(state.drawMode, stock.length); for (var i = 0; i < n; i++) waste.push(stock.pop()); }
      else { stock = waste.slice().reverse(); waste = []; }
      idle++;
      if (idle > 160) return false;
    }
    return false;
  }
  function maybeAuto() {
    if (state.tut) return; // 배우기 판에서는 자동 완성을 멈춥니다
    if (state.won || autoTimer) return;
    if (!MD.autoCompleteOn()) return;
    if (!isAutoCompletable()) return;
    if (MD.autoFoundOn() && safeCandidates().length) return;
    setMsg('자동 완성 가능! 카드를 모두 정리합니다…');
    var seq = ++autoSeq;
    setTimeout(function () {
      if (seq !== autoSeq || !state || state.won || autoTimer) return;
      if (MD.autoCompleteOn() && isAutoCompletable()) autoComplete();
    }, 320);
  }
  // 자동 완성용 뽑기(또는 버린 카드 되돌리기) — 기록·이동 수는 호출부에서 처리
  function autoDrawStep() {
    if (state.stock.length) {
      var n = Math.min(state.drawMode, state.stock.length);
      for (var i = 0; i < n; i++) { var c = state.stock.pop(); c.faceUp = true; state.waste.push(c); }
    } else if (state.waste.length) {
      state.stock = state.waste.slice().reverse();
      state.stock.forEach(function (c) { c.faceUp = false; });
      state.waste = [];
    }
  }
  function autoComplete() {
    stopAuto();
    if (state.won) return;
    var moved = 0, snapPushed = false, seq = autoSeq, idle = 0;
    autoTimer = setInterval(function () {
      if (seq !== autoSeq || !state || state.won) { stopAuto(); return; }
      // 1) 파운데이션으로 올릴 수 있는 카드(가장 낮은 랭크 우선)
      var best = null;
      if (state.waste.length) {
        var wc = state.waste[state.waste.length - 1];
        if (canFound(wc)) best = { card: wc, src: { z: 'waste' } };
      }
      for (var c = 0; c < 7; c++) {
        var col = state.tab[c];
        if (col.length && col[col.length - 1].faceUp) {
          var top = col[col.length - 1];
          if (canFound(top) && (!best || top.r < best.card.r)) best = { card: top, src: { z: 't', c: c, i: col.length - 1 } };
        }
      }
      if (best) {
        if (!snapPushed) { history.push(snapshot()); snapPushed = true; }
        if (best.src.z === 'waste') state.waste.pop();
        else { state.tab[best.src.c].pop(); flipExposed(state.tab[best.src.c]); }
        state.found[best.card.s] = best.card.r;
        state.moves++; startTimer(); moved++; idle = 0; sel = null; hint = null;
        if (state.found[0] === 13 && state.found[1] === 13 && state.found[2] === 13 && state.found[3] === 13) {
          clearInterval(autoTimer); autoTimer = null; win();
        } else { MD.sound('place'); render(); if (MD.autoFoundComboFx) MD.autoFoundComboFx(best.card.s); setMsg('자동 완성 중… (' + moved + '장 정리)'); persistSave(); }
        return;
      }
      // 2) 올릴 카드가 없으면, 모든 타블로 카드가 앞면일 때만 덱을 넘겨 다음 카드를 찾습니다
      if (noFaceDown() && (state.stock.length || state.waste.length)) {
        if (!snapPushed) { history.push(snapshot()); snapPushed = true; }
        autoDrawStep();
        state.moves++; startTimer(); idle++; sel = null; hint = null;
        if (idle > 160) { clearInterval(autoTimer); autoTimer = null; if (!moved) MD.toast('지금 바로 올릴 수 있는 카드가 없습니다.'); return; }
        MD.sound('draw'); render(); stats();
        setMsg('자동 완성 중… 덱을 넘겨 올릴 카드를 찾습니다.');
        persistSave();
        return;
      }
      clearInterval(autoTimer); autoTimer = null;
      if (!moved) MD.toast('지금 바로 올릴 수 있는 카드가 없습니다.');
    }, MD.AUTO_STEP_MS || 180);
  }

  function win() {
    stopAuto(); stopTimer();
    state.won = true; sel = null; hint = null;
    MD.cancelHintFlow && MD.cancelHintFlow();
    clearSave();
    render();
    var wonState = state;
    var t = Math.round(state.elapsed);
    var winInfo = MD.recordWin('klondike', { time: t, mode: String(state.drawMode), daily: state.daily, dateKey: state.dailyKey || undefined, label: state.daily ? '클론다이크 · ' + MD.dailyTag(state.dailyKey) : '클론다이크 #' + state.seed, score: MD.calcScore(t, state.moves), moves: state.moves, noHint: !state.hintUsed });
    MD.markClearedSeed('klondike', state.seed);
    var st = MD.getStats().klondike;
    var score = MD.calcScore(t, state.moves);
    var best = MD.bestSummary(winInfo);
    setMsg('축하합니다! 게임 #' + state.seed + ' 클리어 — ' + MD.fmtTime(t) + ' · ' + state.moves + '수');
    stats();
    var showModal = function () {
      if (!state || state !== wonState || !state.won) return;
      MD.showOverlay(overlay, {
        icon: 'trophy', title: '클리어!',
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
              MD.shareDaily({ game: 'klondike', gameName: '클론다이크', seed: state.seed, time: t, moves: state.moves, movesLabel: '이동', dateKey: state.dailyKey });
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
    var r = MD.calcCardWidth(board, 7, gap, 42, 106);
    lastCw = r.cw; lastCh = r.ch;
    // 인덱스 탭 높이(--hd)가 가리지 않도록 앞면 카드 겹침 간격 = 탭 높이 + 여유. 뒷면 카드는 뒷면 무늬가 보일 만큼만.
    var headH = MD.cardHeadH(r.cw);
    var desiredFan = headH + Math.max(2, Math.round(r.cw * 0.05));
    var fanDown = Math.round(r.ch * 0.13);
    // 전체 판 높이는 화면에 맞춘 고정값 — 카드가 쌓여도 판이 아래로 커지지 않습니다.
    var boardH = MD.cardBoardHeight(board);
    var topBlock = r.ch + Math.round(gap * 1.6);
    var availTab = Math.max(r.ch + 24, boardH - r.pad * 2 - topBlock);
    var fanFloor = MD.cardFanFloor(r.cw);
    for (var li = 0; li < 7; li++) {
      var lcol = (state && state.tab[li]) ? state.tab[li] : [];
      var downs = 0, ups = 0;
      for (var lk = 0; lk < lcol.length - 1; lk++) { if (lcol[lk].faceUp) ups++; else downs += fanDown; }
      var fan = desiredFan;
      if (ups > 0) {
        // 그 열의 카드가 고정된 판의 하단 경계에 닿으면 그 열만 앞면 간격을 점진적으로 좁힙니다.
        var fit = Math.floor((availTab - r.ch - downs) / ups);
        fan = Math.max(fanFloor, Math.min(desiredFan, fit));
      }
      colFans[li] = fan;
    }
    lastFanUp = desiredFan;
    lastFanDown = fanDown;
    board.style.setProperty('--gap', gap + 'px');
    board.style.setProperty('--cw', r.cw + 'px');
    board.style.setProperty('--ch', r.ch + 'px');
    board.style.height = boardH + 'px';
    inner.style.padding = r.pad + 'px';
    inner.style.width = (r.pad * 2 + r.cw * 7 + gap * 6) + 'px';
  }

  // 20261223i · 모바일 가로(landscape · 높이 ≤ 540px) 꽉 채우기 + 좌우 사이드 배치
  //  왼쪽: 덱 + 뽑기(3장 부채꼴 포함) 한 줄, 파운데이션 4개(2×2), 그 아래 되돌리기·새 게임 칩 · 오른쪽: 7개 카드 열
  //  양쪽 여백은 pad 6px 뿐 — 우측 미니 칩 자리 예약(70px) 없이 카드가 화면 폭 전체를 채웁니다.
  //  카드가 max 78px 에 닿으면 남는 가로 폭을 열 간격(gap)으로 나눠 양쪽 끝까지 꽉 채웁니다.
  function landscapeLeftW(cw, gap) {
    var wstep = Math.round(cw * 0.26);
    // 덱 + 간격 + 버린 더미(3장 부채꼴이 오른쪽으로 퍼진 폭까지) / 파운데이션 2×2 중 넓은 쪽
    return Math.max(2 * cw + gap, cw + gap + cw + 2 * wstep);
  }
  function layoutLandscape() {
    var sideGap = 4, pad = 6;
    var vw = window.innerWidth || 844, vh = window.innerHeight || 390;
    var m = MD.calcLandscapeCardWidth(vw, vh, {
      cols: 7, gap: 4, pad: pad, min: 42, max: 78, maxGap: 16, absoluteMax: 98,
      extraW: function (cw, ch, g) { return landscapeLeftW(cw, g) + sideGap; },
      panelH: function (cw, ch, g) { return 3 * ch + 3 * g + 32; }
    });
    var gap = m.gap;
    lastCw = m.cw; lastCh = m.ch;
    var headH = MD.cardHeadH(m.cw);
    var desiredFan = headH + Math.max(2, Math.round(m.cw * 0.05));
    var fanDown = Math.round(m.ch * 0.13);
    var boardH = MD.cardBoardHeight(board);
    var availTab = Math.max(m.ch + 24, boardH - pad * 2);
    var fanFloor = MD.cardFanFloor(m.cw);
    for (var li = 0; li < 7; li++) {
      var lcol = (state && state.tab[li]) ? state.tab[li] : [];
      var downs = 0, ups = 0;
      for (var lk = 0; lk < lcol.length - 1; lk++) { if (lcol[lk].faceUp) ups++; else downs += fanDown; }
      var fan = desiredFan;
      if (ups > 0) fan = Math.max(fanFloor, Math.min(desiredFan, Math.floor((availTab - m.ch - downs) / ups)));
      colFans[li] = fan;
    }
    lastFanUp = desiredFan;
    lastFanDown = fanDown;
    var leftW = landscapeLeftW(m.cw, gap), mainW = m.cw * 7 + gap * 6;
    board.style.setProperty('--gap', gap + 'px');
    board.style.setProperty('--cw', m.cw + 'px');
    board.style.setProperty('--ch', m.ch + 'px');
    board.style.height = boardH + 'px';
    inner.style.padding = pad + 'px';
    inner.style.width = (pad * 2 + leftW + sideGap + mainW) + 'px';
    if (sideLeft) sideLeft.style.width = leftW + 'px';
  }

  function render() {
    if (!state) return;
    layout();
    var land = MD.landscapeCompact ? MD.landscapeCompact() : false;
    var prevRects = suppressFlip ? null : MD.captureRects(inner);
    // 버린 카드 더미의 직전 맨 위 카드 — 새 카드가 날아오는 동안 아래에 깔아 둘 카드(20261225g)
    var prevWasteCard = null;
    var pwOld = inner.querySelector('.waste-pile .playing-card');
    if (pwOld && pwOld.dataset.card) prevWasteCard = pwOld.dataset.card;
    topRow.innerHTML = '';
    if (sideLeft) sideLeft.innerHTML = '';
    // 가로 사이드 배치에서는 덱·버린 더미·파운데이션을 왼쪽 사이드 패널 하나에 모아 놓습니다.
    var topHost = (land && sideLeft) ? sideLeft : topRow;
    // 덱(스톡)
    var stockPile = document.createElement('div');
    stockPile.className = 'stock-pile' + (state.stock.length ? '' : ' empty');
    stockPile.dataset.z = 'stock';
    stockPile.setAttribute('role', 'button');
    stockPile.setAttribute('aria-label', '덱에서 카드 뽑기 (' + state.stock.length + '장 남음)');
    if (state.stock.length) {
      var backCard = MD.createCardEl({ r: 1, s: 0, id: '__stock' }, false);
      stockPile.appendChild(backCard);
      var sb = document.createElement('span'); sb.className = 'stock-badge'; sb.textContent = String(state.stock.length);
      stockPile.appendChild(sb);
    } else {
      var se = document.createElement('span'); se.className = 'stock-empty'; se.innerHTML = MD.icon('refresh', 18);
      stockPile.appendChild(se);
    }
    if (hint && hint.src && hint.src.z === 'stock') stockPile.classList.add('hint-to');
    topHost.appendChild(stockPile);

    // 버린 카드 더미
    var wastePile = document.createElement('div');
    wastePile.className = 'waste-pile';
    wastePile.dataset.z = 'waste';
    wastePile.setAttribute('role', 'button');
    wastePile.setAttribute('aria-label', '버린 카드 더미');
    var wlen = state.waste.length;
    var showCount = Math.min(state.drawMode === 3 ? 3 : 1, wlen);
    for (var wi = wlen - showCount; wi < wlen; wi++) {
      var wc = state.waste[wi];
      var wel = MD.createCardEl(wc, true);
      wel.style.left = ((wi - (wlen - showCount)) * Math.round(lastCw * 0.26)) + 'px';
      wel.style.zIndex = String(wi + 1);
      if (wi === wlen - 1) {
        wel.dataset.z = 'waste'; wel.dataset.i = String(wi);
        if (sel && sel.z === 'waste') wel.classList.add('selected');
        if (hint && hint.src && hint.src.z === 'waste') wel.classList.add('hint-from');
      }
      wastePile.appendChild(wel);
    }
    if (hint && hint.dst && hint.dst.z === 't' && hint.src && hint.src.z === 'waste') wastePile.classList.add('hint-from');
    topHost.appendChild(wastePile);

    if (!land) {
      var spacer = document.createElement('div'); spacer.className = 'top-spacer'; topRow.appendChild(spacer);
    }

    // 파운데이션
    for (var s = 0; s < 4; s++) {
      var pile = document.createElement('div');
      pile.className = 'foundation-pile';
      pile.dataset.z = 'b'; pile.dataset.s = String(s);
      pile.setAttribute('role', 'button');
      pile.setAttribute('aria-label', '파운데이션 ' + MD.SUITS[s].name);
      var fslot = document.createElement('div'); fslot.className = 'slot'; fslot.innerHTML = MD.suitSymbol(s) + '<span class="slot-hint">A</span>';
      pile.appendChild(fslot);
      if (state.found[s] > 0) {
        var fcl = MD.createCardEl({ r: state.found[s], s: s }, true);
        fcl.dataset.z = 'b'; fcl.dataset.s = String(s); fcl.dataset.i = '0';
        fcl.setAttribute('aria-label', '파운데이션 ' + MD.SUITS[s].name + ' ' + MD.RANK[state.found[s]] + ' — 탭하면 타블로로 내려옵니다');
        if (sel && sel.z === 'b' && sel.s === s) fcl.classList.add('selected');
        if (hint && hint.src && hint.src.z === 'b' && hint.src.s === s) fcl.classList.add('hint-from');
        pile.appendChild(fcl);
      }
      if (hint && hint.dst && hint.dst.z === 'b' && hint.dst.s === s) pile.classList.add('hint-to');
      topHost.appendChild(pile);
    }
    // 20261223i · 가로에서는 되돌리기·새 게임 미니 칩을 왼쪽 사이드 패널(파운데이션 아래) 구석으로 옮겨 붙입니다.
    if (MD.mountLandscapeChips) MD.mountLandscapeChips(land ? topHost : null);

    // 캐스케이드 7줄
    tabRow.innerHTML = '';
    for (var c = 0; c < 7; c++) {
      var colEl = document.createElement('div');
      colEl.className = 'col' + (state.tab[c].length ? '' : ' empty-col');
      colEl.dataset.z = 't'; colEl.dataset.c = String(c);
      var col = state.tab[c];
      var y = 0, lastStep = 0;
      if (!col.length) {
        var khint = document.createElement('span');
        khint.className = 'col-hint'; khint.setAttribute('aria-hidden', 'true'); khint.textContent = 'K';
        colEl.appendChild(khint);
      }
      for (var i = 0; i < col.length; i++) {
        var card = col[i];
        var el = MD.createCardEl(card, card.faceUp);
        el.style.top = y + 'px';
        el.style.zIndex = String(i + 1);
        var step = card.faceUp ? colFans[c] : lastFanDown;
        if (card.faceUp) {
          el.dataset.z = 't'; el.dataset.c = String(c); el.dataset.i = String(i);
          el.setAttribute('aria-label', MD.cardName(card));
          if (sel && sel.z === 't' && sel.c === c && i >= sel.i) el.classList.add('selected');
          if (hint && hint.src && hint.src.z === 't' && hint.src.c === c && i >= hint.src.i) el.classList.add('hint-from');
          if (hint && hint.dst && hint.dst.z === 't' && hint.dst.c === c && i === col.length - 1) el.classList.add('hint-to');
        }
        colEl.appendChild(el);
        lastStep = step;
        y += step;
      }
      colEl.style.height = (Math.max(0, y - lastStep) + lastCh + 2) + 'px';
      if (hint && hint.dst && hint.dst.z === 't' && hint.dst.c === c && col.length === 0) colEl.classList.add('hint-to');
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
      // 버린 카드 더미: 직전 맨 위 카드가 지금 더미에 보이지 않으면(1장 뽑기 등) 그 카드를 아래에 깔아 둡니다.
      var wPile = inner.querySelector('.waste-pile');
      var wTop = wPile ? wPile.querySelector('.playing-card[data-z="waste"]') : null;
      if (wPile && wTop && prevWasteCard) {
        var shown = Array.prototype.map.call(wPile.querySelectorAll('.playing-card'), function (e) { return e.dataset.card || ''; });
        if (shown.indexOf(prevWasteCard) === -1) {
          var pp = prevWasteCard.split('-');
          MD.pileUnderlay(wPile, { r: +pp[0], s: +pp[1] }, wTop, wTop);
        }
      }
    }
    stats();
  }

  function stats() {
    if (!state) return;
    if (elGame) elGame.textContent = (state.daily ? MD.dailyTag(state.dailyKey) + ' #' : '게임 #') + state.seed;
    if (elMoves) elMoves.textContent = String(state.moves);
    if (elTime) elTime.textContent = MD.fmtTime(getElapsed());
    if (elWins) {
      var st = MD.getStats().klondike;
      elWins.textContent = (st.wins || 0) + '승 · 연승 ' + (st.streak || 0);
    }
  }
  function setMsg(t) { if (elMsg) elMsg.textContent = t; }
  function setDefaultMsg() {
    if (MD.hideHintBubble) MD.hideHintBubble();
    if (MD.oneTapOn()) setMsg('덱 탭 = 카드 뽑기 · 카드 탭 = 자동 이동');
    else setMsg('덱을 눌러 카드를 뽑고, 카드를 클릭·드래그해 옮기세요. 더블클릭하면 자동으로 이동합니다.');
  }
  function syncDrawButtons() {
    if (btnDraw1) btnDraw1.setAttribute('aria-pressed', state && state.drawMode === 1 ? 'true' : 'false');
    if (btnDraw3) btnDraw3.setAttribute('aria-pressed', state && state.drawMode === 3 ? 'true' : 'false');
  }
  function setDrawMode(n) {
    if (drawPref === n && state && state.drawMode === n) return;
    drawPref = n; MD.set('klondike:draw', n);
    deal(state ? state.seed : MD.dailyNumber('klondike'), state ? state.daily : false);
    MD.toast(n === 3 ? '3장 뽑기 모드로 새 게임을 시작했습니다.' : '1장 뽑기 모드로 새 게임을 시작했습니다.');
  }

  // ---------- 포인터 ----------
  function parseSrc(el) {
    var z = el.dataset.z;
    if (z === 'waste') return { z: 'waste' };
    if (z === 'b') { var s = +el.dataset.s; return state.found[s] > 0 ? { z: 'b', s: s } : null; }
    if (z === 't') {
      var c = +el.dataset.c, i = +el.dataset.i;
      if (!isValidSeq(state.tab[c], i)) return null;
      return { z: 't', c: c, i: i };
    }
    return null;
  }
  function parseDst(el) {
    if (!el) return null;
    var z = el.dataset.z;
    if (z === 't') return { z: 't', c: +el.dataset.c };
    if (z === 'b') return { z: 'b', s: +el.dataset.s };
    if (z === 'stock') return { z: 'stock' };
    return null;
  }
  function samePlace(a, b) {
    if (!a || !b || a.z !== b.z) return false;
    if (a.z === 'waste') return true;
    if (a.z === 'b') return b.z === 'b' && a.s === b.s;
    if (a.z === 't') return a.c === b.c && (b.i == null || a.i === b.i);
    return false;
  }
  function tapSrc(el, src, ev) {
    var key = src.z + ':' + (src.z === 't' ? src.c : '') + ':' + src.i;
    var now = (window.performance && performance.now) ? performance.now() : Date.now();
    var isTop = src.z === 'waste' || src.z === 'b' || src.i === state.tab[src.c].length - 1;
    var oneTap = MD.oneTapOn();
    if (!oneTap && lastTap && lastTap.key === key && now - lastTap.t < 450 && isTop) {
      lastTap = null; hint = null; sel = null;
      if (!autoMove(src)) { render(); setDefaultMsg(); }
      return;
    }
    if (!oneTap) lastTap = { key: key, t: now };
    var dst = parseDst(el);
    if (sel && dst && !samePlace(sel, src)) { if (move(sel, dst)) return; }
    if (sel && samePlace(sel, src)) { sel = null; hint = null; render(); setDefaultMsg(); return; }
    // 원탭 이동: 선택이 없을 때 카드를 한 번만 탭하면 알맞은 목적지로 즉시 이동
    if (oneTap && !sel) {
      hint = null;
      if (autoMove(src)) {
        if (ev) lastOneTap = { x: ev.clientX, y: ev.clientY, t: Date.now() };
        return;
      }
    }
    sel = src; hint = null; MD.sound('select'); render(); setDefaultMsg();
  }
  function tapZone(el) {
    var dst = parseDst(el);
    if (!dst) return;
    if (dst.z === 'stock') { sel = null; drawStock(); return; }
    if (sel) { if (move(sel, dst)) return; sel = null; hint = null; render(); setDefaultMsg(); return; }
    setDefaultMsg();
  }

  var DROP_SEL = '#tabRow .col, .foundation-pile';
  inner.addEventListener('pointerdown', function (e) {
    if (!state || state.won) return; // 끝난 판(승리·시간 초과)은 카드 조작을 받지 않습니다
    if (e.button != null && e.button !== 0 && e.pointerType === 'mouse') return;
    var cardEl = e.target.closest ? e.target.closest('.playing-card') : null;
    var zoneEl = e.target.closest ? e.target.closest('[data-z]') : null;
    if (cardEl && !cardEl.dataset.z) cardEl = null;
    if (!cardEl && !zoneEl) return;
    var src = cardEl ? parseSrc(cardEl) : null;
    // 파운데이션 카드(이동 불가) 클릭은 영역 클릭으로 처리
    if (cardEl && !src && cardEl.dataset.z && (cardEl.dataset.z === 'waste' || cardEl.dataset.z === 't')) cardEl = null;
    var sx = e.clientX, sy = e.clientY;
    var dragging = false, ghost = null, hiddenEls = [];
    var zones = null, hoverEl = null, hoverDst = null;

    function startDrag(ev) {
      var cards = sourceCards(src);
      var fanSrc = (src.z === 't') ? colFans[src.c] : lastFanUp;
      var offs = cards.map(function (_, i) { return i * fanSrc; });
      var rect = cardEl.getBoundingClientRect();
      var grabX = Math.max(0, Math.min(rect.width, sx - rect.left));
      var grabY = Math.max(0, Math.min(rect.height, sy - rect.top));
      ghost = MD.showGhost(cards, cards.map(function () { return true; }), ev.clientX, ev.clientY, offs, lastCw, lastCh, grabX, grabY);
      if (src.z === 't') {
        for (var i = src.i; i < state.tab[src.c].length; i++) {
          var el = inner.querySelector('.playing-card[data-z="t"][data-c="' + src.c + '"][data-i="' + i + '"]');
          if (el) { el.classList.add('drag-hidden'); hiddenEls.push(el); }
        }
      } else if (src.z === 'b') {
        var bel = inner.querySelector('.foundation-pile[data-s="' + src.s + '"] .playing-card');
        if (bel) { bel.classList.add('drag-hidden'); hiddenEls.push(bel); }
      } else {
        var wel = inner.querySelector('.playing-card[data-z="waste"]');
        if (wel) { wel.classList.add('drag-hidden'); hiddenEls.push(wel); }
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
      MD.removeGhost(ghost); ghost = null;
      hiddenEls.forEach(function (el) { el.classList.remove('drag-hidden'); });
      hiddenEls = [];
      MD.clearDropZones(zones);
      zones = null; hoverEl = null;
    }
    function onCancel() { cleanup(); }
    function onUp(ev) {
      var wasDragging = dragging;
      var droppedDst = hoverDst;
      cleanup();
      if (wasDragging) {
        if (src && droppedDst && droppedDst.z !== 'stock' && validDrop(src, droppedDst)) {
          if (move(src, droppedDst)) return;
        }
        var target = MD.closestEl(ev.clientX, ev.clientY, '[data-z]');
        var dst = parseDst(target);
        if (dst && dst.z !== 'stock' && src && validDrop(src, dst)) { if (move(src, dst)) return; }
        MD.sound('invalid');
        setDefaultMsg(); return;
      }
      // 원탭 직후 같은 자리를 다시 누른 것은 더블클릭의 뒤쪽 클릭으로 보고 무시
      if (MD.oneTapOn() && lastOneTap && Date.now() - lastOneTap.t < 380
          && Math.abs(ev.clientX - lastOneTap.x) < 12 && Math.abs(ev.clientY - lastOneTap.y) < 12) return;
      if (cardEl && src) tapSrc(cardEl, src, ev);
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
    hint = null;
    if (z === 'waste') {
      if (state.waste.length) autoMove({ z: 'waste' });
    } else if (z === 'b') {
      autoMove({ z: 'b', s: +cardEl.dataset.s });
    } else if (z === 't') {
      var c = +cardEl.dataset.c, i = +cardEl.dataset.i;
      if (i !== state.tab[c].length - 1) return;
      autoMove({ z: 't', c: c, i: i });
    }
  });

  function newRandom() { deal(1 + Math.floor(Math.random() * 1000000), false); }
  // '이 게임 한 번 더' — 방금 끝낸 판과 같은 시드·모드(뽑기 장수·오늘의 도전 포함)로 초기 배치부터 다시 시작
  function replaySame() {
    if (!state) return;
    var sd = state.seed, dl = !!state.daily, dk = state.dailyKey || null, dm = state.drawMode === 3 ? 3 : 1;
    drawPref = dm;
    deal(sd, dl, dk);
  }
  function goSeed() {
    if (!seedInput) return;
    var n = parseInt(seedInput.value, 10);
    if (!isFinite(n) || n < 1 || n > 1000000) { MD.toast('게임 번호는 1~1,000,000 사이의 숫자로 입력해 주세요.'); return; }
    deal(n, n === MD.dailyNumber('klondike'));
  }
  var btnNew = document.getElementById('btn-new');
  var btnDaily = document.getElementById('btn-daily');
  var btnUndo = document.getElementById('btn-undo');
  var btnHint = document.getElementById('btn-hint');
  var btnAuto = document.getElementById('btn-auto');
  var btnSeed = document.getElementById('btn-seed');
  if (btnNew) btnNew.addEventListener('click', newRandom);
  if (btnDaily) btnDaily.addEventListener('click', function () { deal(MD.dailyNumber('klondike'), true); });
  if (btnUndo) btnUndo.addEventListener('click', undo);
  if (btnHint) btnHint.addEventListener('click', showHint);
  if (btnAuto) btnAuto.addEventListener('click', function () { if (!state.won) autoComplete(); });
  if (btnSeed) btnSeed.addEventListener('click', goSeed);
  if (seedInput) seedInput.addEventListener('keydown', function (e) { if (e.key === 'Enter') { e.preventDefault(); goSeed(); } });
  if (btnDraw1) btnDraw1.addEventListener('click', function () { setDrawMode(1); });
  if (btnDraw3) btnDraw3.addEventListener('click', function () { setDrawMode(3); });
  MD.bindOneTapToggle(document.getElementById('btn-onetap'), function () { if (state && !state.won) { render(); setDefaultMsg(); } });
  MD.bindSoundToggle(document.getElementById('btn-sound'));

  window.addEventListener('resize', function () { if (state) { suppressFlip = true; render(); suppressFlip = false; } });
  window.MD_LAYOUT_REFRESH = function () { if (state) { suppressFlip = true; render(); suppressFlip = false; } };
  document.addEventListener('keydown', function (e) {
    if (e.target && /INPUT|TEXTAREA|SELECT/.test(e.target.tagName)) return;
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'z') { e.preventDefault(); undo(); }
    if (e.key === ' ') { e.preventDefault(); drawStock(); }
  });
  setInterval(function () { if (state && !state.won) stats(); }, 500);

  // 오터치 방지: 이동 3회 이상 진행 중인 판에서 새 게임·오늘의 도전으로 넘어갈 때 1회 확인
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

  MD.setRestartGuard(function () { return (state && !state.won && state.moves >= 3) ? state.moves : 0; });
  // 시작: ① 저장한 장면(?scene=) ② 공유 링크(?seed=&mode=&gen=1) ③ 이어하기(?resume=1) ④ 오늘의 도전
  var didInit = false;
  var initScene = MD.takeSceneFromQuery('klondike');
  if (initScene) {
    if (restoreFromObject(initScene.state)) setMsg('📌 저장한 장면을 불러왔습니다 — 이어서 풀어 보세요.');
    didInit = true;
  }
  var initShare = MD.shareQuery();
  if (!didInit && initShare.has) {
    var shDraw = initShare.mode === '3' ? 3 : (initShare.mode === '1' ? 1 : drawPref);
    drawPref = shDraw;
    var shDailyK = (initShare.mode === 'daily') || !!initShare.daily;
    deal(initShare.seed, shDailyK, initShare.daily || (shDailyK ? MD.dateKey() : null));
    MD.toast('🔗 공유된 판으로 시작했습니다 — 같은 번호의 판에 도전해 보세요.');
    didInit = true;
  }
  if (!didInit && MD.qStr('resume') === '1') {
    var pm = MD.getProgressMap();
    if (pm && pm.klondike && pm.klondike.state && restoreFromObject(pm.klondike.state)) {
      MD.toast('↩ 하던 게임을 이어서 엽니다 — ' + (pm.klondike.note || ''));
      didInit = true;
    }
  }
  // 자동 저장된 중단 상태(md:klondike:save)가 있으면 즉시 이어서 재개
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
      deal(MD.dailyNumber('klondike', initDaily), true, initDaily);
      MD.toast('📅 ' + MD.dateLabel(initDaily) + ' 도전 — 그날의 공용 판을 불러왔습니다.');
    } else if (MD.shouldOpenDaily('klondike')) {
      deal(MD.dailyNumber('klondike'), true);
    } else {
      // 20261225c · 오늘의 도전을 이미 깼으면 같은 판을 다시 열지 않고 새 무작위 판으로 시작합니다(오늘의 도전 버튼으로는 다시 할 수 있음).
      deal(MD.freshSeed('klondike'), false);
      MD.toast('오늘의 도전을 이미 깼어요 — 새 판을 시작합니다.');
    }
  }

  // 막힌 장면 저장 · 공유 링크 제공자
  MD.setSceneProvider(function () {
    if (!state || state.won) return null;
    var label = (state.daily ? MD.dailyTag(state.dailyKey) + ' #' : '게임 #') + state.seed + ' · ' + state.drawMode + '장';
    return { game: 'klondike', title: '클론다이크', note: label + ' · ' + state.moves + '수 · ' + MD.fmtTime(getElapsed()), state: sceneState() };
  });
  MD.setShareInfo(function () {
    if (!state) return null;
    var label = (state.daily ? MD.dailyTag(state.dailyKey) + ' · ' : '') + state.drawMode + '장 뽑기';
    return { game: 'klondike', gameName: '클론다이크', seed: state.seed, mode: String(state.drawMode), modeLabel: label, daily: !!state.daily, dateKey: state.dailyKey || undefined };
  });
  window.addEventListener('pagehide', function () { if (state && !state.won) persistSave(); });
  document.addEventListener('visibilitychange', function () { if (document.hidden && state && !state.won) persistSave(); });

  // =====================================================================
  // 📖 배우기 — 클론다이크 실전 인터랙티브 튜토리얼 (2026-12-24f)
  // =====================================================================
  function tutK(r, s, up) { return { id: r + '-' + s, r: r, s: s, faceUp: up !== false }; }
  function tutBuildState() {
    var tab = [[], [], [], [], [], [], []];
    tab[0] = [tutK(5, 3, false), tutK(1, 0, true)];   // ♣5(뒤집힘) · ♠A
    tab[1] = [tutK(8, 0, true)];                      // ♠8
    tab[2] = [tutK(5, 2, false), tutK(7, 1, true)];   // ♦5(뒤집힘) · ♥7
    tab[3] = [tutK(13, 2, true)];                     // ♦K
    tab[4] = [tutK(7, 3, true)];                      // ♣7
    tab[5] = [tutK(11, 1, true)];                     // ♥J
    tab[6] = [];                                      // 비어 있는 줄 (K 자리)
    return {
      seed: 0, daily: false, dailyKey: null, dealVerified: true, drawMode: 1,
      stock: [tutK(6, 2, false)], waste: [], found: [0, 0, 0, 0], tab: tab,
      moves: 0, elapsed: 0, won: false, _t0: null, tut: true
    };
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
    if (typeof syncDrawButtons === 'function') syncDrawButtons();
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
    if (typeof syncDrawButtons === 'function') syncDrawButtons();
    setDefaultMsg(); stats();
  }
  function tutRestart() {
    state = tutBuildState(); history = []; sel = null; hint = null;
    suppressFlip = true; render(); suppressFlip = false;
    if (typeof syncDrawButtons === 'function') syncDrawButtons();
    setMsg('배우기 — 반짝이는 카드를 차례대로 눌러 보세요.');
    stats();
  }
  function tutPlayReal() { newRandom(); }
  function tutIs(v) { return !!(state && state.tut && v); }
  function tutUpCard(c, i) { return document.querySelector('#tabRow .playing-card[data-z="t"][data-c="' + c + '"][data-i="' + i + '"]'); }

  var tutSteps = [
    {
      tag: '탭하기',
      what: '반짝이는 ♠A 카드를 누르세요. 오른쪽 위 홈칸으로 저절로 올라가요.',
      why: '오른쪽 위 홈칸은 같은 무늬를 A부터 K까지 차례로 쌓는 곳이에요. A를 치우면 그 아래 뒤집혀 있던 카드가 앞면으로 열려요.',
      targetLabel: '♠A 카드',
      phase: function () { return (sel && sel.z === 't' && sel.c === 0) ? 2 : 1; },
      pointer: function () { return (sel && sel.z === 't' && sel.c === 0) ? '② 여기에 놓으세요' : '① ♠A 카드를 누르세요'; },
      targets: function () {
        if (sel && sel.z === 't' && sel.c === 0) return document.querySelector('.foundation-pile[data-s="0"]');
        return tutUpCard(0, 1);
      },
      allow: function (el) {
        if (sel && sel.z === 't' && sel.c === 0) return !!(el && el.closest && el.closest('.foundation-pile'));
        return !!(el && el.closest && el.closest('.playing-card[data-z="t"][data-c="0"][data-i="1"]'));
      },
      done: function () { return tutIs(state.found[0] === 1 && state.tab[0].length === 1 && state.tab[0][0].faceUp); },
      wrong: function () {
        if (sel && sel.z === 't' && sel.c === 0) return '이제 반짝이는 오른쪽 위 홈칸(♠ 자리)을 누르세요.';
        return '지금은 반짝이는 ♠A 카드를 먼저 누르세요.';
      }
    },
    {
      tag: '옮기기',
      what: '3번째 줄의 ♥7을 눌러 ♠8 위로 옮기세요.',
      why: '아랫줄에는 숫자가 하나씩 작아지고 빨강·검정이 번갈아 오는 카드만 올릴 수 있어요. ♥7을 옮기면 그 밑에 뒤집혀 있던 ♦5가 앞면으로 열려요.',
      targetLabel: '♥7 카드',
      phase: function () { return (sel && sel.z === 't' && sel.c === 2) ? 2 : 1; },
      pointer: function () { return (sel && sel.z === 't' && sel.c === 2) ? '② 여기에 놓으세요' : '① ♥7 카드를 누르세요'; },
      targets: function () {
        if (sel && sel.z === 't' && sel.c === 2) return document.querySelector('#tabRow .col[data-c="1"]');
        return tutUpCard(2, 1);
      },
      allow: function (el) {
        if (sel && sel.z === 't' && sel.c === 2) return !!(el && el.closest && el.closest('#tabRow .col[data-c="1"]'));
        return !!(el && el.closest && el.closest('.playing-card[data-z="t"][data-c="2"][data-i="1"]'));
      },
      done: function () { return tutIs(state.tab[1].length === 2 && state.tab[2].length === 1 && state.tab[2][0].faceUp); },
      wrong: function () {
        if (sel && sel.z === 't' && sel.c === 2) return '이제 반짝이는 2번째 줄(♠8이 있는 줄)을 누르세요.';
        return '지금은 반짝이는 ♥7 카드를 먼저 누르세요.';
      }
    },
    {
      tag: '덱에서 뽑기',
      what: '왼쪽 위 덱을 눌러 카드를 한 장 뽑은 뒤, 뽑힌 ♦6을 눌러 5번째 줄 ♣7 위로 옮기세요.',
      why: '덱을 누르면 버린 더미 위로 카드가 한 장 나와요. 그 카드도 아랫줄 규칙(작아지는 숫자·색 번갈아)에 맞으면 줄에 이어 붙일 수 있어요.',
      targetLabel: '덱 / 뽑힌 ♦6 카드',
      phase: function () { return state.waste.length === 0 ? 1 : 2; },
      pointer: function () { return state.waste.length === 0 ? '① 덱을 누르세요' : '② 뽑힌 ♦6 카드를 누르세요'; },
      targets: function () {
        if (state.waste.length === 0) return document.querySelector('.stock-pile');
        return document.querySelector('.waste-pile .playing-card[data-z="waste"]');
      },
      allow: function (el) {
        if (state.waste.length === 0) return !!(el && el.closest && el.closest('.stock-pile'));
        return !!(el && el.closest && el.closest('.waste-pile .playing-card[data-z="waste"]'));
      },
      done: function () { return tutIs(state.tab[4].length === 2 && state.tab[4][1].r === 6 && state.tab[4][1].s === 2); },
      wrong: function () {
        return state.waste.length === 0
          ? '지금은 반짝이는 왼쪽 위 덱을 먼저 누르세요.'
          : '뽑은 ♦6은 5번째 줄 ♣7 위로 갈 수 있어요. 반짝이는 카드를 누르세요.';
      }
    },
    {
      tag: '빈 줄에 놓기',
      what: '4번째 줄의 ♦K를 눌러 비어 있는 7번째 줄로 옮기세요.',
      why: '빈 줄에는 K만 놓을 수 있어요. ♦K를 옮기면 그 위에 Q, J…를 차례로 쌓을 자리가 생겨요. (맨 아래 카드가 K일 때만 빈 줄을 쓸 수 있어요.)',
      targetLabel: '♦K 카드',
      phase: function () { return (sel && sel.z === 't' && sel.c === 3) ? 2 : 1; },
      pointer: function () { return (sel && sel.z === 't' && sel.c === 3) ? '② 여기에 놓으세요' : '① ♦K 카드를 누르세요'; },
      targets: function () {
        if (sel && sel.z === 't' && sel.c === 3) return document.querySelector('#tabRow .col[data-c="6"]');
        return tutUpCard(3, 0);
      },
      allow: function (el) {
        if (sel && sel.z === 't' && sel.c === 3) return !!(el && el.closest && el.closest('#tabRow .col[data-c="6"]'));
        return !!(el && el.closest && el.closest('.playing-card[data-z="t"][data-c="3"][data-i="0"]'));
      },
      done: function () { return tutIs(state.tab[6].length === 1 && state.tab[6][0].r === 13); },
      wrong: function () {
        if (sel && sel.z === 't' && sel.c === 3) return '이제 반짝이는 비어 있는 7번째 줄을 누르세요.';
        return '지금은 반짝이는 ♦K 카드를 먼저 누르세요.';
      }
    },
    { final: true, doneText: 'A를 홈칸에 올리기, 색을 번갈아 내림차순으로 옮기기, 덱에서 뽑아 잇기, 빈 줄에 K 놓기까지 해 봤어요. 이제 실전 한 판을 시작해 보세요!' }
  ];

  MD.tutorial.register({
    game: 'klondike', steps: tutSteps,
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
      verifySeed: function (sd, dm) { return !!klBuildDeal(sd, dm === 3 ? 3 : 1, 0); },
      setState: function (patch) {
        stopAuto();
        function mk(c) { return c ? { id: c.r + '-' + c.s, r: c.r, s: c.s, faceUp: c.faceUp !== false } : null; }
        if (patch.tab) state.tab = patch.tab.map(function (col) { return col.map(mk); });
        if (patch.stock) state.stock = patch.stock.map(function (c) { var x = mk(c); x.faceUp = false; return x; });
        if (patch.waste) state.waste = patch.waste.map(mk);
        if (patch.found) state.found = patch.found.slice();
        state.won = false; history = []; sel = null; hint = null; lastTap = null; lastOneTap = null;
        suppressFlip = true; render(); suppressFlip = false; stats(); return true;
      },
      poke: function () { afterMove(); return true; },
      move: function (src, dst) { return move(src, dst); },
      safeCandidates: function () { return safeCandidates().map(function (c) { return MD.cardName(c.card); }); },
      autoCompletePossible: function () { return isAutoCompletable(); } };
  }
})();
