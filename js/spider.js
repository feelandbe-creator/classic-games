// =========================================================================
// Hey, My Brain! — 스파이더 솔리테어 (Spider Solitaire)
// 1수트(쉬움) · 2수트(보통) · 4수트(어려움) / 클릭 · 드래그 · Undo · 힌트 · 자동 세트 제거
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
  var elMode = document.getElementById('stat-mode');
  var elMoves = document.getElementById('stat-moves');
  var elTime = document.getElementById('stat-time');
  var elSets = document.getElementById('stat-sets');
  var elWins = document.getElementById('stat-wins');
  var seedInput = document.getElementById('seed-input');
  var btnSuit1 = document.getElementById('btn-suit1');
  var btnSuit2 = document.getElementById('btn-suit2');
  var btnSuit4 = document.getElementById('btn-suit4');

  var SEL = window.MD || {};
  var state = null;
  var history = [];
  var SAVE_KEY = 'spider:save';
  var HIST_SAVE_MAX = 40; // 자동 저장에 함께 넣는 되돌리기 스택 상한(최근 40수)
  var suppressDealAnim = false; // 자동 저장 복원 시 초기 배분 애니메이션을 건너뜁니다
  var sel = null;
  var hint = null;
  var lastTap = null;
  var lastCw = 0, lastCh = 0, lastFanUp = 0, lastFanDown = 0;
  var colFans = [0, 0, 0, 0, 0, 0, 0, 0, 0, 0];
  var suppressFlip = false;
  var lastOneTap = null;
  var pendingSetFlights = [];
  var uidSeq = 0; // 복원·배우기 판에서도 카드마다 고유한 data-uid 를 만들기 위한 일련번호(20261225c)
  // 덱 나누기 '촤라락' 순차 배급 애니메이션 상태
  var dealing = false;
  var dealTimers = [];
  var DEAL_FLY_MS = 340;       // 카드 한 장이 날아 안착하는 시간(320~360ms)
  var DEAL_STAGGER_MS = 60;    // 1열→10열 순차 시차(55~75ms)
  // K→A 13장 완성 2단계 연출(20261225g)
  //   ① 착지 — 마지막 카드(더미)가 목표 줄 아래로 날아와 K~A 13장이 한 줄로 완성된 모습을 잠시 보여 줍니다.
  //   ② 걷어가기 — 그 다음 완성된 13장이 완성 슬롯으로 차례로 날아갑니다.
  var SET_LAND_MS = 320;              // ① 착지 확인 시간(250~350ms)
  var SET_SWEEP_STAGGER_MS = 14;      // ② 걷어가기 카드 간 시차
  var setSweepBusy = false;           // 2단계 연출 동안 입력을 잠급니다
  var setSweepTimers = [];
  var INITIAL_FLY_MS = 340;    // 새 게임 초기 54장 배분 — 카드 한 장 비행(320~360ms)
  var INITIAL_STAGGER_MS = 16; // 초기 54장은 1→10열 라운드 로빈으로 16ms 간격 → 전체 약 1.2초에 시원하게 펼침
  var suitPref = [1, 2, 4].indexOf(MD.get('spider:suits', 1)) !== -1 ? MD.get('spider:suits', 1) : 1;
  var SUIT_NAMES = { 1: '1수트 (쉬움)', 2: '2수트 (보통)', 4: '4수트 (어려움)' };

  function makeSpiderDeck(suits, rng) {
    var deck = [];
    var suitList;
    var copies;
    if (suits === 1) { suitList = [0]; copies = 8; }
    else if (suits === 2) { suitList = [0, 1]; copies = 4; }
    else { suitList = [0, 1, 2, 3]; copies = 2; }
    for (var c = 0; c < copies; c++) {
      for (var si = 0; si < suitList.length; si++) {
        for (var r = 1; r <= 13; r++) {
          deck.push({ id: 'ABCD'[suitList[si]] + r + '-' + c, r: r, s: suitList[si], faceUp: false });
        }
      }
    }
    return MD.shuffle(deck, rng);
  }

  function spSuitOfRun(suits) {
    var out = [];
    if (suits === 1) { for (var i = 0; i < 8; i++) out.push(0); }
    else if (suits === 2) { for (var i2 = 0; i2 < 4; i2++) out.push(0); for (var i3 = 0; i3 < 4; i3++) out.push(1); }
    else { for (var i4 = 0; i4 < 8; i4++) out.push(i4 % 4); }
    return out;
  }
  function spCardRank(code) { return (code % 13) + 1; }

  // =========================================================================
  // 100% 풀리는 판 보장 — 역산 분배 + 해법 검증 (100% 자체 구현)
  //  완성된 8세트(각 K→A)를 되돌려 놓고, 합법적인 역수순으로 카드를 흩어 놓은 뒤
  //  기록한 역수순을 뒤집어 실제 게임 규칙으로 끝까지 풀리는지 검증합니다.
  // =========================================================================
  function spGen(seed, suits, attempt) {
    var mix = (Math.imul(seed, 2654435761) ^ Math.imul(suits * 97 + attempt * 7919 + 1, 0x9E3779B1)) >>> 0;
    var rng = MD.mulberry32(mix);
    // 수트 배정은 판 구조와 무관하므로(조각은 항상 한 세트=한 수트) 무늬를 고르게 섮어 배정합니다.
    var suitOfRun;
    if (suits === 1) suitOfRun = [0, 0, 0, 0, 0, 0, 0, 0];
    else if (suits === 2) suitOfRun = MD.shuffle([0, 0, 0, 0, 1, 1, 1, 1], rng);
    else suitOfRun = MD.shuffle([0, 0, 1, 1, 2, 2, 3, 3], rng);
    var T = [11, 11, 11, 11, 10, 10, 10, 10, 10, 10];
    var cols = [[], [], [], [], [], [], [], [], [], []];
    var sizes = [0, 0, 0, 0, 0, 0, 0, 0, 0, 0];
    var ops = [];
    var order = MD.shuffle([0, 1, 2, 3, 4, 5, 6, 7], rng);
    for (var oi = 0; oi < 8; oi++) {
      var run = order[oi];
      var last = (oi === 7);
      var avail = []; for (var c = 0; c < 10; c++) if (T[c] - sizes[c] >= 1) avail.push(c);
      if (!avail.length) return null;
      var pickCol;
      if (last) {
        var one = avail.filter(function (x) { return T[x] - sizes[x] === 1; });
        if (!one.length) return null;
        pickCol = one[0];
      } else {
        var nonEmpty = avail.filter(function (x) { return sizes[x] > 0; });
        pickCol = (nonEmpty.length && rng() < 0.65) ? nonEmpty[Math.floor(rng() * nonEmpty.length)] : avail[Math.floor(rng() * avail.length)];
      }
      var c0 = pickCol;
      for (var rr = 13; rr >= 1; rr--) cols[c0].push(run * 13 + (rr - 1));
      sizes[c0] += 13;
      ops.push({ t: 'UNREMOVE', col: c0, run: run });
      for (var pi = 0; pi < 12; pi++) {
        var others = []; for (var d = 0; d < 10; d++) { if (d !== c0 && T[d] - sizes[d] >= 1) others.push(d); }
        if (!others.length) return null;
        var dest = others[Math.floor(rng() * others.length)];
        var card = cols[c0].pop(); cols[dest].push(card);
        sizes[c0]--; sizes[dest]++;
        ops.push({ t: 'T2T', from: c0, to: dest, k: 1 });
      }
    }
    for (var z = 0; z < 10; z++) if (sizes[z] !== T[z]) return null;
    var stock = [];
    for (var rd = 0; rd < 5; rd++) {
      for (var cc = 9; cc >= 0; cc--) stock.push(cols[cc].pop());
      ops.push({ t: 'RDEAL' });
    }
    for (var z2 = 0; z2 < 10; z2++) if (cols[z2].length !== (z2 < 4 ? 6 : 5)) return null;
    return { cols: cols, stock: stock, ops: ops, suitOfRun: suitOfRun };
  }
  function spVerify(gen) {
    var suitOfRun = gen.suitOfRun;
    function rank(code) { return (code % 13) + 1; }
    function suit(code) { return suitOfRun[Math.floor(code / 13)]; }
    var cols = gen.cols.map(function (col) { return col.map(function (code, idx) { return { code: code, faceUp: idx === col.length - 1 }; }); });
    var stock = gen.stock.slice();
    var completed = [];
    function flip(col) { while (col.length && !col[col.length - 1].faceUp) col[col.length - 1].faceUp = true; }
    function isComplete(col) {
      var n = col.length; if (n < 13) return false;
      var s0 = suit(col[n - 1].code);
      for (var k = n - 13; k < n; k++) {
        if (!col[k].faceUp || suit(col[k].code) !== s0 || rank(col[k].code) !== 13 - (k - (n - 13))) return false;
      }
      return true;
    }
    function checkSets() {
      for (var pass = 0; pass < 10; pass++) {
        var any = false;
        for (var c = 0; c < 10; c++) {
          if (isComplete(cols[c])) { var s = suit(cols[c][cols[c].length - 1].code); cols[c].length -= 13; completed.push(s); flip(cols[c]); any = true; }
        }
        if (!any) break;
      }
    }
    function canDrop(card, col) { if (!col.length) return true; var t = col[col.length - 1]; return t.faceUp && rank(t.code) === rank(card.code) + 1; }
    function validSeq(cards) {
      for (var i = 0; i < cards.length; i++) if (!cards[i].faceUp) return false;
      for (var j = 0; j < cards.length - 1; j++) {
        if (suit(cards[j].code) !== suit(cards[j + 1].code) || rank(cards[j].code) !== rank(cards[j + 1].code) + 1) return false;
      }
      return true;
    }
    var ops = gen.ops;
    for (var i = ops.length - 1; i >= 0; i--) {
      var op = ops[i];
      if (op.t === 'RDEAL') {
        for (var c = 0; c < 10; c++) if (!cols[c].length) return false;
        for (var c2 = 0; c2 < 10; c2++) { if (!stock.length) return false; cols[c2].push({ code: stock.pop(), faceUp: true }); }
        checkSets();
      } else if (op.t === 'T2T') {
        var A = cols[op.to], B = cols[op.from];
        if (A.length < op.k) return false;
        var seq = A.slice(A.length - op.k);
        if (!validSeq(seq) || !canDrop(seq[0], B)) return false;
        A.length -= op.k;
        for (var q = 0; q < seq.length; q++) B.push(seq[q]);
        flip(A);
        checkSets();
      }
    }
    for (var c3 = 0; c3 < 10; c3++) if (cols[c3].length) return false;
    return completed.length === 8;
  }
  // 한 시도(att)를 배치로 만들고 해법 검증을 통과하면 반환
  function spBuildDeal(seed, suits, att) {
    function toCard(code, faceUp, sor) {
      var r = spCardRank(code), run = Math.floor(code / 13), s = sor[run];
      // 20261225c · 카드마다 겹치지 않는 고유 id — 같은 숫자·무늬가 여러 벌(2·4수트, 8세트) 있어도
      //   FLIP(captureRects→playFlip) 이 카드를 잘못 짝지어 "카드가 새로 깔리는 듯한" 애니메이션이 나오지 않게 합니다.
      return { id: 'ABCD'[s] + r + '-run' + run, r: r, s: s, faceUp: !!faceUp };
    }
    function balanced(cols, sor) {
      if (suits === 1) return true;
      var cnt = {};
      for (var c = 0; c < cols.length; c++) {
        for (var k = 0; k < cols[c].length; k++) { var st = sor[Math.floor(cols[c][k] / 13)]; cnt[st] = (cnt[st] || 0) + 1; }
      }
      var keys = Object.keys(cnt);
      if (keys.length < suits) return false;
      var minC = 999;
      for (var t = 0; t < keys.length; t++) if (cnt[keys[t]] < minC) minC = cnt[keys[t]];
      return suits === 2 ? minC >= 14 : minC >= 7;
    }
    var g = spGen(seed, suits, att);
    if (!g) return null;
    if (!balanced(g.cols, g.suitOfRun)) return null;
    if (!spVerify(g)) return null;
    var tab = g.cols.map(function (col) { return col.map(function (code, idx) { return toCard(code, idx === col.length - 1, g.suitOfRun); }); });
    var stock = g.stock.map(function (code) { return toCard(code, false, g.suitOfRun); });
    return { tab: tab, stock: stock, ops: g.ops, verified: true };
  }
  // 사전 해법 검증을 마친 시드 풀(1·2·4수트) — 검증에 실패하면 반드시 이 풀에서 검증된(verified:true) 판을 돌려줍니다.
  var VERIFIED_POOLS = { 1: [ /* __SP_POOL_1__ */ 1, 2, 3, 4, 5, 6, 7, 8, 9, 11, 13, 14, 15, 16, 17, 18, 19, 21, 22, 23, 24, 25, 26, 27 ], 2: [ /* __SP_POOL_2__ */ 1, 2, 3, 4, 6, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 22, 25, 26, 27, 28, 29, 31 ], 4: [ /* __SP_POOL_4__ */ 1, 9, 14, 21, 22, 27, 31, 33, 34, 38, 39, 42, 52, 53, 59, 60, 63, 67, 69, 70, 73, 76, 80, 92 ] };
  function spWinningDeal(seed, suits) {
    for (var att = 0; att < 200; att++) {
      var d = spBuildDeal(seed, suits, att);
      if (d) return d;
    }
    // 검증 실패 → 사전 검증된 시드 풀에서 반드시 검증된 판만 제공
    var pool = VERIFIED_POOLS[suits] || VERIFIED_POOLS[1];
    var start = MD.hashStr('sppool:' + suits + ':' + seed) % pool.length;
    for (var pi = 0; pi < pool.length; pi++) {
      var pd = spBuildDeal(pool[(start + pi) % pool.length], suits, 0);
      if (pd) return pd;
    }
    return null; // 사전 검증된 풀이므로 도달하지 않습니다.
  }

  function deal(seed, isDaily, dKey) {
    MD.stopCelebrate();
    if (MD.cancelHintFlow) MD.cancelHintFlow();
    if (state && state.moves > 0 && !state.won) MD.resetStreak('spider');
    // 100% 풀리는 판 보장: 역산 분배 + 해법 검증을 통과한 판만 출제합니다.
    var wd = spWinningDeal(seed, suitPref);
    if (!wd) {
      var spp = VERIFIED_POOLS[suitPref] || VERIFIED_POOLS[1]; // 사전 검증된 풀에서만(도달하지 않음)
      for (var spq = 0; spq < spp.length && !wd; spq++) wd = spBuildDeal(spp[spq], suitPref, 0);
    }
    var tab = wd.tab;
    var stock = wd.stock;
    state = {
      seed: seed, daily: !!isDaily, dailyKey: isDaily ? (dKey || MD.dateKey()) : null, dealVerified: !!(wd && wd.verified), suits: suitPref, stock: stock, tab: tab,
      completed: [], moves: 0, elapsed: 0, won: false, _t0: null, ops: wd.ops
    };
    history = []; sel = null; hint = null; lastTap = null; lastOneTap = null;
    clearSetSweep();
    MD.clearEnded();
    MD.hideOverlay(overlay);
    suppressFlip = true;
    render();
    suppressFlip = false;
    MD.sound('deal');
    startInitialDealAnimation();
    setDefaultMsg(); stats(); syncSuitButtons();
    if (seedInput) seedInput.value = String(seed);
    clearSave(); // 새 판 시작 — 이전 판의 자동 저장을 지웁니다(중단 상태는 다음 수부터 다시 저장).
  }

  // ---------- 장면 저장 · 이어하기 ----------
  function sceneState() {
    if (!state) return null;
    return {
      v: 1, seed: state.seed, daily: !!state.daily, dailyKey: state.dailyKey || null, suits: state.suits,
      stock: state.stock, tab: state.tab, completed: state.completed.slice(),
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
    var label = (state.daily ? MD.dailyTag(state.dailyKey) + ' #' : '게임 #') + state.seed + ' · ' + SUIT_NAMES[state.suits] + ' ' + state.suits + '수트';
    return { title: '스파이더', note: label + ' · ' + state.moves + '수 · ' + MD.fmtTime(getElapsed()), state: serializeSave() };
  }
  // 진행 상태를 localStorage(md:spider:save)에 자동 저장 (+ 홈 '하던 게임 이어하기' 진행 정보)
  function persistSave() {
    if (MD.tutorial && MD.tutorial.active()) return; // 배우기 중에는 자동 저장을 건드리지 않습니다(격리)
    if (!state) return;
    if (state.won) { clearSave(); return; }
    if (state.moves < 1) { clearSave(); return; } // 아직 한 수도 두지 않은 판(되돌리기로 0수로 돌아온 경우 포함)은 저장하지 않습니다.
    try { window.localStorage.setItem('md:' + SAVE_KEY, JSON.stringify(serializeSave())); } catch (e) { /* 저장 불가 환경 무시 */ }
    var pi = progressInfo();
    if (pi) MD.saveProgressNow('spider', pi); else MD.clearProgress('spider');
  }
  function clearSave() {
    try { window.localStorage.removeItem('md:' + SAVE_KEY); } catch (e) { /* noop */ }
    MD.clearProgress('spider');
  }
  function restoreFromObject(o) {
    if (!o || typeof o !== 'object' || !Array.isArray(o.tab) || o.tab.length !== 10 || !Array.isArray(o.stock) || !Array.isArray(o.completed)) return false;
    // 20261225c · 자동 저장 복원 시 카드 id 가 겹쳐(같은 숫자·무늬 복사본이 모두 '-s') 탭할 때맏 수십 장이
    //   잘못된 출발 위치에서 날아오면 '카드가 새로 깔리는 듯 돌아오는' 버그가 있었습니다. 복원 카드마다 고유 id 를 부여합니다.
    function mk(c, forceDown) { return c ? { id: 'ABCD'[c.s] + c.r + '-r' + (++uidSeq), r: c.r, s: c.s, faceUp: forceDown ? false : (c.faceUp !== false) } : null; }
    suitPref = (o.suits === 2 || o.suits === 4) ? o.suits : 1;
    clearDealAnimation();
    clearSetSweep();
    suppressDealAnim = true;
    deal(o.seed >>> 0, !!o.daily, o.dailyKey || null);
    suppressDealAnim = false;
    state.tab = o.tab.map(function (col) { return (col || []).map(function (c) { return mk(c); }); });
    state.stock = o.stock.map(function (c) { return mk(c, true); });
    state.completed = o.completed.slice();
    state.moves = o.moves || 0;
    state.elapsed = (typeof o.elapsed === 'number' && o.elapsed >= 0) ? o.elapsed : 0;
    state.won = false; state._t0 = state.elapsed > 0 ? Date.now() : null;
    history = Array.isArray(o.hist) ? o.hist.slice() : [];
    sel = null; hint = null; lastTap = null; lastOneTap = null;
    MD.clearEnded(); MD.hideOverlay(overlay);
    suppressFlip = true; render(); suppressFlip = false; stats(); syncSuitButtons();
    if (seedInput) seedInput.value = String(state.seed);
    persistSave();
    return true;
  }

  function snapshot() {
    return JSON.stringify({
      seed: state.seed, suits: state.suits, stock: state.stock, tab: state.tab,
      completed: state.completed, moves: state.moves, elapsed: getElapsed(), won: state.won
    });
  }
  function restore(snap) {
    var s = JSON.parse(snap);
    state.seed = s.seed; state.suits = s.suits; state.stock = s.stock; state.tab = s.tab;
    state.completed = s.completed; state.moves = s.moves; state.elapsed = s.elapsed; state.won = s.won;
    state._t0 = (s.elapsed > 0 && !s.won) ? Date.now() : null;
  }
  function getElapsed() { return state ? state.elapsed + (state._t0 ? (Date.now() - state._t0) / 1000 : 0) : 0; }
  function startTimer() { if (!state._t0 && !state.won) state._t0 = Date.now(); }
  function stopTimer() { state.elapsed = getElapsed(); state._t0 = null; }

  function canDropOnCol(card, col) {
    if (!col.length) return true;
    var top = col[col.length - 1];
    return top.faceUp && top.r === card.r + 1;
  }
  function isValidSeq(col, i) {
    if (i < 0 || i >= col.length || !col[i].faceUp) return false;
    for (var k = i; k < col.length - 1; k++) {
      if (!col[k + 1].faceUp) return false;
      if (col[k].s !== col[k + 1].s) return false;
      if (col[k].r !== col[k + 1].r + 1) return false;
    }
    return true;
  }
  function flipExposed(col) {
    while (col.length && !col[col.length - 1].faceUp) col[col.length - 1].faceUp = true;
  }
  function isCompleteRun(col) {
    var n = col.length;
    if (n < 13) return false;
    for (var k = n - 13; k < n; k++) {
      if (!col[k].faceUp) return false;
      if (col[k].s !== col[n - 1].s) return false;
      if (col[k].r !== 13 - (k - (n - 13))) return false; // K .. A (13장)
    }
    return true;
  }
  function checkCompleteSets() {
    return removeCompleteSets();
  }
  // 세트 완성 콤보(2026-12-24e): 세트를 연달아 완성하면 2콤보·3콤보… 음정 상승 + 플로팅 배지
  function setComboFx(removed) {
    var chain = MD.nextChain ? MD.nextChain('spider-set', 6000) : 1;
    var p = MD.centerOfSelector ? MD.centerOfSelector('.sp-sets .set-slot.filled') : null;
    if (chain >= 2) {
      MD.comboFx({ chain: chain, x: p && p.x, y: p && p.y, text: chain + '세트 콤보!' });
    } else if (MD.floatBadge) {
      MD.floatBadge(removed > 1 ? removed + '세트 완성!' : '세트 완성!', p && p.x, p && p.y, { chain: 1, ttl: 1100 });
    }
  }
  // 완성 2단계 연출 타이머 정리(새 게임·복원·배우기 진입 등)
  function clearSetSweep() {
    for (var i = 0; i < setSweepTimers.length; i++) clearTimeout(setSweepTimers[i]);
    setSweepTimers = [];
    setSweepBusy = false;
    pendingSetFlights = [];
  }
  // 지금 K→A 13장이 한 줄로 완성된 열 목록( 상태는 아직 그대로 둡니다 )
  function completeColumns() {
    var out = [];
    for (var c = 0; c < 10; c++) if (isCompleteRun(state.tab[c])) out.push(c);
    return out;
  }
  // 덱 나누기 후 10장이 다 날아 꽂힐 때까지의 시간(착지 기준)
  function dealAnimMs(n) { return (n - 1) * DEAL_STAGGER_MS + DEAL_FLY_MS + 80; }

  function removeCompleteSets(starts) {
    var removed = 0;
    for (var pass = 0; pass < 10; pass++) {
      var any = false;
      for (var c = 0; c < 10; c++) {
        var col = state.tab[c];
        if (isCompleteRun(col)) {
          var suit = col[col.length - 1].s;
          // 완성 슬롯으로 날아가는 연출용 — 지우기 전에 13장( K..A )을 기록해 둡니다.
          var runCards = col.slice(col.length - 13).map(function (cd) { return { r: cd.r, s: cd.s }; });
          col.length -= 13;
          state.completed.push(suit);
          var fl = { col: c, suit: suit, cards: runCards, slot: state.completed.length - 1, fan: colFans[c] || lastFanUp || 0 };
          // ① 착지 때의 열 위치 — 걷어가기 출발점입니다(열이 줄어든 뒤 다시 재지 않습니다).
          if (starts && starts[c]) fl.start = starts[c];
          pendingSetFlights.push(fl);
          flipExposed(col);
          removed++; any = true;
        }
      }
      if (!any) break;
    }
    return removed;
  }

  // K→A 완성 2단계 연출: ① 완성된 13장을 잠시 보여 주고(착지) → ② 완성 슬롯으로 걷어 갑니다.
  //  · 그동안 setSweepBusy 로 카드 조작·덱 나누기·되돌리기를 잠급니다.
  function startSetSweepLanding(cols, delayMs) {
    setSweepBusy = true;
    var land = (typeof delayMs === 'number' && delayMs >= 0) ? delayMs : SET_LAND_MS;
    setMsg(cols.length > 1 ? cols.length + '개 줄에서 K→A 13장이 완성됐어요! 잠시 뒤 완성 슬롯으로 걷어 갑니다…' : 'K→A 13장 완성! 잠시 뒤 완성 슬롯으로 걷어 갑니다…');
    setSweepTimers.push(setTimeout(function () {
      if (!state) { setSweepBusy = false; return; }
      var starts = {};
      for (var i = 0; i < cols.length; i++) {
        var colEl = tabRow.querySelector('.col[data-c="' + cols[i] + '"]');
        if (colEl) { var rr = colEl.getBoundingClientRect(); if (rr && rr.width) starts[cols[i]] = { left: rr.left, top: rr.top }; }
      }
      var removed = removeCompleteSets(starts);
      var wonNow = state.completed.length >= 8;
      MD.sound('complete');
      if (removed) { MD.confetti({ count: 90 }); setComboFx(removed); }
      setMsg(removed + '세트를 완성했습니다! (' + state.completed.length + ' / 8)');
      render(); stats();
      if (!wonNow) persistSave();
      var sweepMs = (MD.FLIP_MS || 720) + 13 * SET_SWEEP_STAGGER_MS + 160;
      setSweepTimers.push(setTimeout(function () {
        setSweepBusy = false;
        if (!state) return;
        if (wonNow) win();
      }, sweepMs));
    }, land));
  }

  function move(src, dst, opts) {
    if (!src || !dst || dst.z !== 't') return false;
    if (src.c === dst.c) return false;
    if (setSweepBusy) return false; // 완성 세트 걷어가기 연출 중에는 다음 수를 받지 않습니다(중복 입력 잠금)
    var col = state.tab[src.c];
    if (!isValidSeq(col, src.i)) return false;
    var cards = col.slice(src.i);
    if (!canDropOnCol(cards[0], state.tab[dst.c])) return false;
    var instant = !!(opts && opts.instant) || (MD.prefersReducedMotion && MD.prefersReducedMotion());

    history.push(snapshot());
    col.length = src.i;
    state.tab[dst.c].push.apply(state.tab[dst.c], cards);
    flipExposed(col);
    state.moves++; startTimer(); sel = null; hint = null; lastTap = null;
    if (MD.cancelHintFlow) MD.cancelHintFlow();
    MD.sound('place');
    if (instant) {
      var removedI = checkCompleteSets();
      if (removedI) setMsg(removedI + '세트를 완성했습니다! (' + state.completed.length + ' / 8)');
      if (state.completed.length >= 8) { win(); return true; }
      if (removedI) { MD.sound('complete'); MD.confetti({ count: 90 }); }
      render();
      if (removedI) setComboFx(removedI);
      if (!removedI) setDefaultMsg();
      persistSave();
      return true;
    }
    // ① 착지: 옮긴 카드(또는 카드 더미)가 목표 줄 아래로 날아가 K→A 13장이 한 줄로 완성된 모습을 먼저 보여 줍니다.
    render(); stats();
    var comp = completeColumns();
    if (!comp.length) { setDefaultMsg(); persistSave(); return true; }
    persistSave();
    // ② 걷어가기: 잠시 뒤 완성 슬롯으로 13장이 날아갑니다.
    startSetSweepLanding(comp, SET_LAND_MS);
    return true;
  }

  // 드롭 가능 여부 (드래그 하이라이트·스냅 판정용, 상태를 바꾸지 않음)
  function validDrop(src, dst) {
    if (!src || !dst || dst.z !== 't' || samePlace(src, dst)) return false;
    var col = state.tab[src.c];
    if (!isValidSeq(col, src.i)) return false;
    var cards = col.slice(src.i);
    return canDropOnCol(cards[0], state.tab[dst.c]);
  }

  // 배급 애니메이션 도중이거나 다시 그릴 때(되돌리기·새 게임·회전·리사이즈) 안전하게 정리합니다.
  function clearDealAnimation() {
    for (var i = 0; i < dealTimers.length; i++) clearTimeout(dealTimers[i]);
    dealTimers = [];
    var els = tabRow.querySelectorAll('.playing-card.deal-fly');
    for (var k = 0; k < els.length; k++) {
      var el = els[k];
      el.classList.remove('deal-fly');
      el.style.transition = '';
      el.style.transform = '';
      el.style.opacity = '';
      if (el._dealZ != null) { el.style.zIndex = el._dealZ; el._dealZ = null; }
      el.removeAttribute('data-deal-delay');
      el.removeAttribute('data-deal-dur');
    }
    dealing = false;
  }

  // 새 게임 시작: 54장이 상단 덱 위치에서 출발해 1→10열 라운드 로빈(왼쪽에서 오른쪽으로 행마다)으로 샤라락 날아 꽂힙니다.
  //  · 각 카드 출발 지연 16ms(54장 전체 약 1.2초) · 비행 340ms · 앞면 10장은 안착 순서에 맞춰 '톡톡' 배분음
  //  · 배분 중에는 dealing = true 로 카드 조작·덱 클릭을 잠급니다.
  function startInitialDealAnimation() {
    if (suppressDealAnim) return;
    if (MD.prefersReducedMotion()) return;
    var stockEl = inner.querySelector('.sp-stock');
    if (!stockEl) return;
    var stockRect = stockEl.getBoundingClientRect();
    if (!stockRect || !stockRect.width) return;
    var items = [];
    for (var c = 0; c < 10; c++) {
      var colEl = tabRow.querySelector('.col[data-c="' + c + '"]');
      if (!colEl) continue;
      var els = colEl.querySelectorAll('.playing-card');
      for (var i = 0; i < els.length; i++) {
        items.push({ el: els[i], order: i * 10 + c, c: c, i: i, faceUp: !els[i].classList.contains('back') });
      }
    }
    if (!items.length) return;
    items.sort(function (a, b) { return a.order - b.order; });
    dealing = true;
    var dur = INITIAL_FLY_MS, stagger = INITIAL_STAGGER_MS;
    var ease = MD.FLIP_EASE || 'cubic-bezier(0.3, 0.55, 0.22, 1)';
    for (var k = 0; k < items.length; k++) {
      var node = items[k].el;
      var dr = node.getBoundingClientRect();
      var dx = stockRect.left + stockRect.width * 0.08 - dr.left;
      var dy = stockRect.top - dr.top;
      var rot = -16 + items[k].c * 2.2;
      node._dealZ = node.style.zIndex;
      node.classList.add('deal-fly');
      node.dataset.dealDelay = String(items[k].order * stagger);
      node.dataset.dealDur = String(dur);
      node.style.zIndex = String(200 + items[k].order);
      node.style.transition = 'none';
      node.style.transform = 'translate3d(' + dx.toFixed(2) + 'px,' + dy.toFixed(2) + 'px,0) rotate(' + rot.toFixed(1) + 'deg) scale(0.72)';
      node.style.opacity = '0';
    }
    void inner.offsetWidth; // 강제 리플로우 — 출발 위치를 먼저 그린 뒤 전환을 겁니다.
    for (var k2 = 0; k2 < items.length; k2++) {
      var node2 = items[k2].el, it = items[k2];
      var delay = it.order * stagger;
      node2.style.transition = 'transform ' + dur + 'ms ' + ease + ' ' + delay + 'ms, opacity ' + Math.round(dur * 0.5) + 'ms ease ' + delay + 'ms';
      node2.style.transform = 'translate3d(0,0,0) rotate(0deg) scale(1)';
      node2.style.opacity = '1';
    }
    // 앞면 카드 10장(마지막 라운드)은 안착 순서대로 부드러운 '톡톡' 배분음
    for (var k3 = 0; k3 < items.length; k3++) {
      if (!items[k3].faceUp) continue;
      (function (ord) {
        dealTimers.push(setTimeout(function () { MD.sound('dealcard'); }, ord * stagger + 30));
      })(items[k3].order);
    }
    dealTimers.push(setTimeout(function () { clearDealAnimation(); }, (items.length - 1) * stagger + dur + 100));
  }

  function startDealAnimation(dealt, stockRect) {
    if (!dealt || !dealt.length || !stockRect || MD.prefersReducedMotion()) return;
    var items = [];
    for (var i = 0; i < dealt.length; i++) {
      var d = dealt[i];
      var colEl = tabRow.querySelector('.col[data-c="' + d.c + '"]');
      if (!colEl) continue;
      var cards = colEl.querySelectorAll('.playing-card[data-z="t"]');
      var el = cards.length ? cards[cards.length - 1] : null;
      if (!el) continue;
      if (el.dataset.i !== String(d.index)) continue;
      if (el.dataset.card !== d.r + '-' + d.s) continue; // 세트로 빠진 카드는 건너뜀
      items.push({ el: el, order: i });
    }
    if (!items.length) return;
    dealing = true;
    var dur = DEAL_FLY_MS, stagger = DEAL_STAGGER_MS;
    var ease = MD.FLIP_EASE || 'cubic-bezier(0.3, 0.55, 0.22, 1)';
    // 1) 좌상단 덱 위치에서 각 열의 도착 위치로 출발점을 잡습니다(살짝 기울고 작게).
    for (var k = 0; k < items.length; k++) {
      var node = items[k].el, order = items[k].order;
      var dr = node.getBoundingClientRect();
      var dx = stockRect.left - dr.left;
      var dy = stockRect.top - dr.top;
      node._dealZ = node.style.zIndex;
      node.classList.add('deal-fly');
      node.dataset.dealDelay = String(order * stagger);
      node.dataset.dealDur = String(dur);
      node.style.zIndex = String(200 + order);
      node.style.transition = 'none';
      node.style.transform = 'translate3d(' + dx.toFixed(2) + 'px,' + dy.toFixed(2) + 'px,0) rotate(' + (-12 + (order * 2.2)).toFixed(1) + 'deg) scale(0.74)';
      node.style.opacity = '0';
    }
    void inner.offsetWidth; // 강제 리플로우 — 출발 위치를 먼저 그린 뒤 전환을 겁니다.
    // 2) 60ms 시차를 두고 1열 → 10열 순서로 도착 위치까지 촤라락 날아갑니다.
    for (var k2 = 0; k2 < items.length; k2++) {
      var node2 = items[k2].el, order2 = items[k2].order;
      var delay = order2 * stagger;
      node2.style.transition = 'transform ' + dur + 'ms ' + ease + ' ' + delay + 'ms, opacity ' + Math.round(dur * 0.5) + 'ms ease ' + delay + 'ms';
      node2.style.transform = 'translate3d(0,0,0) rotate(0deg) scale(1)';
      node2.style.opacity = '1';
      (function (idx) {
        dealTimers.push(setTimeout(function () { MD.sound('dealcard'); }, idx * stagger + 20));
      })(order2);
    }
    dealTimers.push(setTimeout(function () { clearDealAnimation(); }, (items.length - 1) * stagger + dur + 100));
  }

  function dealStock(opts) {
    var animate = !(opts && opts.animate === false) && !MD.prefersReducedMotion();
    if ((dealing && animate) || setSweepBusy) return; // 촤라락 배급·세트 걷어가기 연출 중 중복 탭 무시
    if (state.won) return;
    if (!state.stock.length) { MD.toast('덱에 남은 카드가 없습니다.'); return; }
    for (var i = 0; i < 10; i++) {
      if (!state.tab[i].length) { MD.toast('빈 줄이 있으면 새 카드를 나눌 수 없습니다. 빈 줄을 먼저 채우세요.'); return; }
    }
    // 덱(좌상단)의 현재 화면 위치 — 카드가 이 자리에서 각 열로 날아갑니다. (가로 사이드 배치에서는 왼쪽 사이드 덱)
    var stockEl = inner.querySelector('.sp-stock');
    var stockRect = stockEl ? stockEl.getBoundingClientRect() : null;
    history.push(snapshot());
    var n = Math.min(10, state.stock.length);
    var dealt = [];
    for (var c = 0; c < n; c++) {
      var card = state.stock.pop();
      card.faceUp = true;
      state.tab[c].push(card);
      dealt.push({ c: c, r: card.r, s: card.s, index: state.tab[c].length - 1 });
    }
    state.moves++; startTimer(); sel = null; hint = null;
    if (MD.cancelHintFlow) MD.cancelHintFlow();
    MD.sound('draw');
    var compD = completeColumns();
    if (animate && compD.length) {
      // ① 착지: 나눈 카드가 각 줄에 날아 꽂혀 K→A 13장이 완성된 모습을 보여 준 뒤 → ② 걷어가기
      render(); stats();
      setMsg('10줄에 새 카드를 1장씩 나눴습니다. 덱에 ' + state.stock.length + '장 남았습니다.');
      if (state.stock.length === 0) MD.toast('마지막 덱까지 나눴습니다.');
      startDealAnimation(dealt, stockRect);
      persistSave();
      startSetSweepLanding(compD, dealAnimMs(dealt.length));
      return;
    }
    var removed = checkCompleteSets();
    if (state.completed.length >= 8) { win(); return; }
    if (removed) { MD.sound('complete'); MD.confetti({ count: 90 }); }
    render(); stats();
    if (removed) setComboFx(removed);
    setMsg(removed ? removed + '세트를 완성했습니다! (' + state.completed.length + ' / 8)' : '10줄에 새 카드를 1장씩 나눴습니다. 덱에 ' + state.stock.length + '장 남았습니다.');
    if (state.stock.length === 0) MD.toast('마지막 덱까지 나눴습니다.');
    if (animate) startDealAnimation(dealt, stockRect);
    persistSave();
  }

  function undo() {
    if (setSweepBusy) { MD.toast('세트를 걷어 가는 중입니다…'); return; }
    if (!history.length) { MD.toast('되돌릴 수 있는 이동이 없습니다.'); return; }
    if (MD.cancelHintFlow) MD.cancelHintFlow();
    restore(history.pop());
    sel = null; hint = null;
    MD.hideOverlay(overlay);
    MD.sound('undo');
    render(); setDefaultMsg(); stats();
    persistSave();
  }

  // ---------- 자동 이동(더블클릭 · 원탭) ----------
  // 같은 수트로 이어 붙이는 수 우선 → 이어 붙일 수 있는 열 → 빈 열(통째로 옮기는 것은 제외)
  function bestAutoDest(src) {
    if (!src || src.z !== 't') return null;
    var col = state.tab[src.c];
    if (!isValidSeq(col, src.i)) return null;
    var cards = col.slice(src.i);
    var card = cards[0];
    var best = -1, bestScore = -1e9;
    for (var d = 0; d < 10; d++) {
      if (d === src.c) continue;
      var dest = state.tab[d];
      if (!canDropOnCol(card, dest)) continue;
      var emptyDest = dest.length === 0;
      if (emptyDest && src.i === 0) continue;
      var sc = 0;
      if (!emptyDest) {
        sc += 20;
        if (dest[dest.length - 1].s === card.s) sc += 50; // 같은 수트 우선
        if (isCompleteRun(dest.concat(cards))) sc += 200; // 세트 완성
      }
      if (src.i > 0 && !col[src.i - 1].faceUp) sc += 30; // 뒤집힌 카드 공개
      sc -= cards.length;
      if (sc > bestScore) { bestScore = sc; best = d; }
    }
    if (best === -1) return null;
    return { z: 't', c: best };
  }
  function autoMove(src) {
    var dst = bestAutoDest(src);
    if (!dst) return false;
    var cards = state.tab[src.c].slice(src.i);
    if (!move(src, dst)) return false;
    if (setSweepBusy) return true; // K→A 완성: 착지 → 걷어가기 안내 문구를 유지합니다
    if (!state.won) setMsg(MD.cardText(cards[0]) + (cards.length > 1 ? ' ' + cards.length + '장 묶음을 ' : ' 카드를 ') + (dst.c + 1) + '번째 줄로 자동 이동했습니다.');
    return true;
  }

  function findHint() {
    var best = null;
    var ko = function (c) { return MD.SUITS[c.s].name + ' ' + MD.RANK[c.r]; };
    function consider(src, dst, score, why, where, answer) {
      var text = why + ' ' + answer;
      if (!best || score > best.score) best = { src: src, dst: dst, score: score, why: why, where: where, answer: answer, text: text };
    }
    // 20261226b · 힌트 품질 개선
    //  · 같은 무늬로 잇기(45) · 뒤집힌 카드 열기(30) · 빈 열 만들기(25) · K→A 세트 완성(200)처럼
    //    실제로 도움이 되는 수를 우선하고, 도움 안 되는 이동(다른 무늬 자리로 옮겨 왕복만 하게 되는 수)은
    //    큰 감점을 줘 뒤로 미룹니다.
    //  · 도움이 되는 수가 없으면 덱 나누기(새 카드 열기)를 먼저 추천합니다.
    for (var c = 0; c < 10; c++) {
      var col = state.tab[c];
      for (var i = 0; i < col.length; i++) {
        if (!col[i].faceUp) continue;
        if (!isValidSeq(col, i)) continue;
        var seq = col.slice(i);
        for (var d = 0; d < 10; d++) {
          if (d === c) continue;
          if (!canDropOnCol(seq[0], state.tab[d])) continue;
          var dest = state.tab[d];
          var emptyDest = dest.length === 0;
          if (emptyDest && i === 0) continue;
          var sc = 0;
          var why = [];
          var helpful = false;
          var reveals = i > 0 && !col[i - 1].faceUp;
          if (!emptyDest) {
            var dtop = dest[dest.length - 1];
            if (dtop.s === seq[0].s) { sc += 45; helpful = true; why.push('같은 무늬끼리 이어져 한 번에 옮길 수 있는 줄이 길어져요'); }
            else { sc -= 12; } // 다른 무늬 자리 — 보통은 왕복만 하게 되는 수
            var combined = dest.concat(seq);
            if (isCompleteRun(combined)) { sc += 200; helpful = true; why.push('K부터 A까지 한 세트를 완성하는 수예요'); }
          }
          if (reveals) { sc += 30; helpful = true; why.push('뒤집힌 카드를 여는 이동이에요'); }
          if (i === 0) { sc += 25; helpful = true; why.push((c + 1) + '번째 줄을 비워 빈 열을 확보해요'); }
          if (emptyDest) {
            if (!reveals) sc -= 8; // 빈 열로의 이동은 그 자체로는 진전이 아님(뒤집힌 카드를 열 때만 도움)
            why.push('빈 열은 어떤 카드든 받아 주는 자리예요');
          }
          if (!helpful) sc -= 20;
          sc -= seq.length;
          var tailTxt = (d + 1) + '번째 줄' + (emptyDest ? '(빈 줄)' : ' ' + ko(dest[dest.length - 1]) + ' 위');
          var moveTxt = ko(seq[0]) + (seq.length > 1 ? ' ' + seq.length + '장 묶음을 ' : ' 카드를 ') + tailTxt + '로 옮기세요.';
          consider({ z: 't', c: c, i: i }, { z: 't', c: d }, sc,
            why.length ? why.join(', ') + '.' : '놓여 있는 카드보다 정확히 1 높은 카드 위로만 옮길 수 있어요.',
            (c + 1) + '번째 줄의 ' + ko(seq[0]) + (seq.length > 1 ? '부터 ' + seq.length + '장 묶음' : ' 카드') + MD.josa(seq.length > 1 ? '묶음' : '카드', '과') + ' ' + tailTxt + MD.josa(emptyDest ? '(빈 줄)' : '위', '을') + ' 보세요.',
            moveTxt);
        }
      }
    }
    var hasEmpty = state.tab.some(function (col) { return col.length === 0; });
    if (best && best.score > 0) return best;
    if (state.stock.length && !hasEmpty) return { src: { z: 'stock' }, dst: null, score: 1,
      where: '왼쪽 위 덱(스톡)을 보세요.',
      why: '지금 바로 이어 줄 수 있는 수가 없으니 덱을 눌러 10줄에 새 카드를 1장씩 나눠 줄 수 있어요.',
      answer: '덱을 눌러 카드를 10줄에 1장씩 나누세요.',
      text: '빈 열이 없으니 덱을 눌러 10줄에 새 카드를 1장씩 나눠 주세요.' };
    if (best) return best; // 도움 되는 수가 없고 덱도 못 나눌 때 — 남은 이동이라도 안내
    return null;
  }

  function showHint() {
    if (dealing || setSweepBusy) return;
    if (!state || state.won) return;
    if (MD.hintBlocked && MD.hintBlocked()) { MD.toast('무힌트 챌린지 중에는 힌트를 쓸 수 없어요 — 챌린지를 끄면 다시 사용할 수 있어요.'); return; }
    state.hintUsed = true;
    hint = findHint();
    if (!hint) { var noMsg = '지금 바로 옮길 수 있는 이동이 없어요. 한 수 되돌리거나 새 게임을 시도해 보세요.'; setMsg(noMsg); MD.hintBubble(noMsg); MD.toast('가능한 이동을 찾지 못했습니다.'); render(); return; }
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

  function win() {
    stopTimer();
    state.won = true; sel = null; hint = null;
    MD.cancelHintFlow && MD.cancelHintFlow();
    clearSave();
    MD.hideOverlay(overlay);
    render();
    var wonState = state;
    var t = Math.round(state.elapsed);
    var winInfo = MD.recordWin('spider', { time: t, daily: state.daily, dateKey: state.dailyKey || undefined, mode: String(state.suits), label: '스파이더 ' + state.suits + '수트' + (state.daily ? ' · ' + MD.dailyTag(state.dailyKey) : ' #' + state.seed), score: MD.calcScore(t, state.moves), moves: state.moves, noHint: !state.hintUsed });
    MD.markClearedSeed('spider', state.seed);
    var st = MD.getStats().spider;
    var score = MD.calcScore(t, state.moves);
    var best = MD.bestSummary(winInfo);
    setMsg('축하합니다! 8세트를 모두 완성했습니다 — ' + MD.fmtTime(t) + ' · ' + state.moves + '수');
    stats();
    var showModal = function () {
      if (!state || state !== wonState || !state.won) return;
      MD.showOverlay(overlay, {
        icon: 'spider', title: '8세트 완성!',
        text: (state.daily ? MD.dailyTag(state.dailyKey) + ' ' : '') + SUIT_NAMES[state.suits] + ' 게임을 클리어했습니다.',
        best: best,
        stats: [
          { label: '점수', value: MD.commaNum(score) + '점', cls: 'gold' },
          { label: '시간', value: MD.fmtTime(t) },
          { label: '이동', value: state.moves + '수' },
          { label: '연승', value: st.streak + '승' }
        ],
        buttons: MD.endModalButtons(overlay, {
          onNew: function () { newRandom(); },
          onReplay: function () { replaySame(); },
          extra: (function () {
            var ex = [];
            if (state.daily) ex.push({ label: '📤 결과 공유', cls: '', onClick: function () {
              MD.shareDaily({ game: 'spider', gameName: '스파이더', seed: state.seed, time: t, moves: state.moves, movesLabel: '이동', dateKey: state.dailyKey, extra: SUIT_NAMES[state.suits] + ' ' + state.suits + '수트' });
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
    var gap = mobile ? 2 : 6;
    var r = MD.calcCardWidth(board, 10, gap, 34, 88);
    lastCw = r.cw; lastCh = r.ch;
    // 뒷면 카드는 뒷면 무늬가 보일 만큼만, 앞면 카드는 인덱스 탭(--hd) 높이+여유 이상 띄워 숫자·무늬가 가리지 않게.
    var headH = MD.cardHeadH(r.cw);
    var desiredFan = headH + Math.max(2, Math.round(r.cw * 0.05));
    var fanDown = Math.round(r.ch * 0.14);
    // 전체 판 높이는 화면에 맞춘 고정값 — 카드가 쌓여도 판이 아래로 커지지 않습니다.
    var boardH = MD.cardBoardHeight(board);
    var topBlock = r.ch + Math.round(gap * 1.6);
    var availTab = Math.max(r.ch + 24, boardH - r.pad * 2 - topBlock);
    var fanFloor = MD.cardFanFloor(r.cw);
    for (var li = 0; li < 10; li++) {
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
    inner.style.width = (r.pad * 2 + r.cw * 10 + gap * 9) + 'px';
  }

  // 20261223i · 모바일 가로(landscape · 높이 ≤ 540px) 꽉 채우기 + 좌우 사이드 배치
  //  왼쪽: 덱 + 완성 슬롯 8칸(2×4) + 그 아래 되돌리기·새 게임 칩 · 오른쪽: 10개 카드 열
  //  양쪽 여백은 pad 6px 뿐 — 우측 미니 칩 자리 예약(70px) 없이 카드가 화면 폭 전체를 채웁니다.
  function landscapeLeftW(cw, gap) {
    // 덱 한 장 폭 / 완성 슬롯 2열(0.82×cw 두 장 + 간격) 중 넓은 쪽 + 칩 버튼 행이 들어갈 8px
    return Math.max(cw, Math.round(0.82 * cw * 2 + gap)) + 8;
  }
  function layoutLandscape() {
    var gap = 4, sideGap = 4, pad = 6;
    var vw = window.innerWidth || 844, vh = window.innerHeight || 390;
    var m = MD.calcLandscapeCardWidth(vw, vh, {
      cols: 10, gap: gap, pad: pad, min: 34, max: 88,
      extraW: function (cw) { return landscapeLeftW(cw, gap) + sideGap; }
    });
    lastCw = m.cw; lastCh = m.ch;
    var headH = MD.cardHeadH(m.cw);
    var desiredFan = headH + Math.max(2, Math.round(m.cw * 0.05));
    var fanDown = Math.round(m.ch * 0.14);
    var boardH = MD.cardBoardHeight(board);
    var availTab = Math.max(m.ch + 24, boardH - pad * 2);
    var fanFloor = MD.cardFanFloor(m.cw);
    for (var li = 0; li < 10; li++) {
      var lcol = (state && state.tab[li]) ? state.tab[li] : [];
      var downs = 0, ups = 0;
      for (var lk = 0; lk < lcol.length - 1; lk++) { if (lcol[lk].faceUp) ups++; else downs += fanDown; }
      var fan = desiredFan;
      if (ups > 0) fan = Math.max(fanFloor, Math.min(desiredFan, Math.floor((availTab - m.ch - downs) / ups)));
      colFans[li] = fan;
    }
    lastFanUp = desiredFan;
    lastFanDown = fanDown;
    var leftW = landscapeLeftW(m.cw, gap), mainW = m.cw * 10 + gap * 9;
    board.style.setProperty('--gap', gap + 'px');
    board.style.setProperty('--cw', m.cw + 'px');
    board.style.setProperty('--ch', m.ch + 'px');
    board.style.height = boardH + 'px';
    inner.style.padding = pad + 'px';
    inner.style.width = (pad * 2 + leftW + sideGap + mainW) + 'px';
    if (sideLeft) sideLeft.style.width = leftW + 'px';
    return m;
  }

  function render() {
    if (!state) return;
    clearDealAnimation();
    layout();
    var land = MD.landscapeCompact ? MD.landscapeCompact() : false;
    var prevRects = suppressFlip ? null : MD.captureRects(inner);
    topRow.innerHTML = '';
    if (sideLeft) sideLeft.innerHTML = '';
    // 가로 사이드 배치에서는 덱과 완성 슬롯을 왼쪽 사이드 패널에 세로로 쌓습니다.
    var topHost = (land && sideLeft) ? sideLeft : topRow;
    // 덱
    var stockPile = document.createElement('div');
    stockPile.id = 'stockBtn';
    stockPile.className = 'sp-stock' + (state.stock.length ? '' : ' empty');
    stockPile.dataset.z = 'stock';
    stockPile.setAttribute('role', 'button');
    stockPile.setAttribute('aria-label', '새 카드 나누기 (' + state.stock.length + '장 남음)');
    if (state.stock.length) {
      var dealsLeft = Math.ceil(state.stock.length / 10);
      for (var k = 0; k < Math.min(3, dealsLeft); k++) {
        var bc = MD.createCardEl({ r: 1, s: 0, id: '__stock' + k }, false);
        bc.style.left = (k * 3) + 'px'; bc.style.top = (k * -2) + 'px'; bc.style.zIndex = String(k + 1);
        bc.style.display = 'block';
        stockPile.appendChild(bc);
      }
      var sb = document.createElement('span'); sb.className = 'stock-badge'; sb.textContent = String(dealsLeft);
      stockPile.appendChild(sb);
    }
    if (hint && hint.src && hint.src.z === 'stock') stockPile.classList.add('hint-to');
    topHost.appendChild(stockPile);

    // 완성 세트 슬롯 8개
    var sets = document.createElement('div');
    sets.className = 'sp-sets';
    sets.setAttribute('aria-label', '완성한 세트 ' + state.completed.length + ' / 8');
    for (var s = 0; s < 8; s++) {
      var slot = document.createElement('div');
      slot.className = 'set-slot';
      if (s < state.completed.length) {
        var su = state.completed[s];
        slot.classList.add('filled', MD.isRed(su) ? 'red' : 'black');
        slot.innerHTML = MD.suitSymbol(su);
      } else {
        slot.textContent = '·';
      }
      sets.appendChild(slot);
    }
    topHost.appendChild(sets);
    // 20261223i · 가로에서는 되돌리기·새 게임 미니 칩을 왼쪽 사이드 패널(완성 슬롯 아래) 구석으로 옮겨 붙입니다.
    if (MD.mountLandscapeChips) MD.mountLandscapeChips(land ? topHost : null);

    // 캐스케이드 10줄
    tabRow.innerHTML = '';
    for (var c = 0; c < 10; c++) {
      var colEl = document.createElement('div');
      colEl.className = 'col' + (state.tab[c].length ? '' : ' empty-col');
      colEl.dataset.z = 't'; colEl.dataset.c = String(c);
      var col = state.tab[c];
      var y = 0, lastOff = 0;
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
        lastOff = step;
        y += step;
      }
      colEl.style.height = (col.length ? (y - lastOff + lastCh + 2) : lastCh) + 'px';
      if (hint && hint.dst && hint.dst.z === 't' && hint.dst.c === c && col.length === 0) colEl.classList.add('hint-to');
      tabRow.appendChild(colEl);
    }
    if (prevRects) MD.playFlip(inner, prevRects);
    if (pendingSetFlights.length) {
      var flights = pendingSetFlights;
      pendingSetFlights = [];
      animateSetFlights(flights);
    }
    stats();
  }

  // 세트 완성( K~A 13장 같은 무늬 ) → 완성 슬롯으로 카드들이 차례로 날아갑니다.
  function animateSetFlights(flights) {
    if (!flights.length || MD.prefersReducedMotion()) return;
    var dur = MD.FLIP_MS || 360;
    var ease = MD.FLIP_EASE || 'cubic-bezier(0.22, 0.85, 0.32, 1)';
    var slots = inner.querySelectorAll('.sp-sets .set-slot');
    flights.forEach(function (fl) {
      var colEl = tabRow.querySelector('.col[data-c="' + fl.col + '"]');
      // ① 착지 순간에 기록해 둔 시작 위치(없으면 지금 열 위치로 대체)
      var cr = fl.start ? { left: fl.start.left, top: fl.start.top } : (colEl ? colEl.getBoundingClientRect() : null);
      if (!cr) return;
      var fan = fl.fan || lastFanUp || 0;
      var sr = slots[fl.slot] ? slots[fl.slot].getBoundingClientRect() : null;
      var tx, ty;
      if (sr && sr.width > 0) { tx = sr.left + sr.width / 2 - lastCw / 2; ty = sr.top + sr.height / 2 - lastCh / 2; }
      else { var tr = (inner.querySelector('.sp-sets') || inner).getBoundingClientRect(); tx = tr.left + tr.width / 2 - lastCw / 2; ty = tr.top + Math.max(0, (tr.height - lastCh) / 2); }
      for (var i = 0; i < fl.cards.length; i++) {
        var cd = fl.cards[i];
        var el = MD.createCardEl({ r: cd.r, s: cd.s }, true);
        el.classList.add('set-fly');
        el.setAttribute('aria-hidden', 'true');
        var sy = cr.top + i * fan;
        el.style.position = 'fixed';
        el.style.left = cr.left + 'px';
        el.style.top = sy + 'px';
        el.style.width = lastCw + 'px';
        el.style.height = lastCh + 'px';
        el.style.setProperty('--cw', lastCw + 'px');
        el.style.setProperty('--ch', lastCh + 'px');
        el.style.margin = '0';
        el.style.zIndex = String(900 + i);
        el.style.pointerEvents = 'none';
        document.body.appendChild(el);
        (function (node, idx, dx, dy) {
          var delay = idx * 14;
          node.style.transition = 'none';
          node.style.transform = 'translate3d(0,0,0) scale(1)';
          requestAnimationFrame(function () {
            requestAnimationFrame(function () {
              node.style.transition = 'transform ' + dur + 'ms ' + ease + ' ' + delay + 'ms, opacity ' + dur + 'ms ease ' + delay + 'ms';
              node.style.transform = 'translate3d(' + dx.toFixed(2) + 'px,' + dy.toFixed(2) + 'px,0) scale(0.42)';
              node.style.opacity = '0.25';
            });
          });
          setTimeout(function () { if (node.parentNode) node.parentNode.removeChild(node); }, dur + delay + 140);
        })(el, i, tx - cr.left, ty - sy);
      }
    });
  }

  function stats() {
    if (!state) return;
    if (elGame) elGame.textContent = (state.daily ? MD.dailyTag(state.dailyKey) + ' #' : '게임 #') + state.seed;
    if (elMode) elMode.textContent = SUIT_NAMES[state.suits];
    if (elMoves) elMoves.textContent = String(state.moves);
    if (elTime) elTime.textContent = MD.fmtTime(getElapsed());
    if (elSets) elSets.textContent = state.completed.length + ' / 8';
    if (elWins) {
      var st = MD.getStats().spider;
      elWins.textContent = (st.wins || 0) + '승 · 연승 ' + (st.streak || 0);
    }
  }
  function setMsg(t) { if (elMsg) elMsg.textContent = t; }
  function setDefaultMsg() {
    if (MD.hideHintBubble) MD.hideHintBubble();
    if (MD.oneTapOn()) setMsg('덱 탭 = 10줄에 1장씩 나누기 · 카드 탭 = 자동 이동');
    else setMsg('같은 수트의 내림차순 묶음만 옮길 수 있습니다. 덱을 누르면 10줄에 카드를 1장씩 나눠 줍니다.');
  }
  function syncSuitButtons() {
    if (btnSuit1) btnSuit1.setAttribute('aria-pressed', state && state.suits === 1 ? 'true' : 'false');
    if (btnSuit2) btnSuit2.setAttribute('aria-pressed', state && state.suits === 2 ? 'true' : 'false');
    if (btnSuit4) btnSuit4.setAttribute('aria-pressed', state && state.suits === 4 ? 'true' : 'false');
  }
  function setSuits(n) {
    if (suitPref === n && state && state.suits === n) return;
    suitPref = n; MD.set('spider:suits', n);
    deal(state ? state.seed : MD.dailyNumber('spider'), state ? state.daily : false);
    MD.toast(SUIT_NAMES[n] + '로 새 게임을 시작했습니다.');
  }

  // ---------- 포인터 ----------
  function parseSrc(el) {
    var z = el.dataset.z;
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
    if (z === 'stock') return { z: 'stock' };
    return null;
  }
  function samePlace(a, b) {
    if (!a || !b || a.z !== b.z || a.z !== 't') return false;
    return a.c === b.c && (b.i == null || a.i === b.i);
  }
  function tapSrc(el, src, ev) {
    var key = src.z + ':' + src.c + ':' + src.i;
    var now = (window.performance && performance.now) ? performance.now() : Date.now();
    var oneTap = MD.oneTapOn();
    if (!oneTap && lastTap && lastTap.key === key && now - lastTap.t < 400) {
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
    if (dst.z === 'stock') { sel = null; dealStock(); return; }
    if (sel) { if (move(sel, dst)) return; sel = null; hint = null; render(); setDefaultMsg(); return; }
    setDefaultMsg();
  }

  var DROP_SEL = '#tabRow .col';
  inner.addEventListener('pointerdown', function (e) {
    if (dealing || setSweepBusy) return; // 덱 나누기 촤라락·세트 걷어가기 연출 중에는 카드 조작을 잠시 잠급니다.
    if (!state || state.won) return; // 끝난 판(승리·시간 초과)은 카드 조작을 받지 않습니다
    if (e.button != null && e.button !== 0 && e.pointerType === 'mouse') return;
    var cardEl = e.target.closest ? e.target.closest('.playing-card') : null;
    var zoneEl = e.target.closest ? e.target.closest('[data-z]') : null;
    if (cardEl && !cardEl.dataset.z) cardEl = null;
    if (!cardEl && !zoneEl) return;
    var src = cardEl ? parseSrc(cardEl) : null;
    if (cardEl && !src && cardEl.dataset.z === 't') cardEl = null;
    var sx = e.clientX, sy = e.clientY;
    var dragging = false, ghost = null, hiddenEls = [];
    var zones = null, hoverEl = null, hoverDst = null;

    function startDrag(ev) {
      var cards = state.tab[src.c].slice(src.i);
      var offs = cards.map(function (_, i) { return i * colFans[src.c]; });
      var rect = cardEl.getBoundingClientRect();
      var grabX = Math.max(0, Math.min(rect.width, sx - rect.left));
      var grabY = Math.max(0, Math.min(rect.height, sy - rect.top));
      ghost = MD.showGhost(cards, cards.map(function () { return true; }), ev.clientX, ev.clientY, offs, lastCw, lastCh, grabX, grabY);
      for (var i = src.i; i < state.tab[src.c].length; i++) {
        var el = inner.querySelector('.playing-card[data-z="t"][data-c="' + src.c + '"][data-i="' + i + '"]');
        if (el) { el.classList.add('drag-hidden'); hiddenEls.push(el); }
      }
      zones = MD.prepareDropZones(inner, DROP_SEL, parseDst, function (dst) { return validDrop(src, dst); });
      MD.sound('select');
    }
    function onMove(ev) {
      if (!dragging && Math.abs(ev.clientX - sx) + Math.abs(ev.clientY - sy) < 7) return;
      if (!src) return;
      if (!dragging) { dragging = true; startDrag(ev); }
      MD.moveGhost(ghost, ev.clientX, ev.clientY);
      var hit = MD.hoverDropZone(zones, ev.clientX, ev.clientY, Math.max(30, lastCw * 0.55));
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
        if (droppedDst && droppedDst.z === 't' && src && validDrop(src, droppedDst)) { if (move(src, droppedDst)) return; }
        var target = MD.closestEl(ev.clientX, ev.clientY, '[data-z]');
        var dst = parseDst(target);
        if (dst && dst.z === 't' && src && validDrop(src, dst)) { if (move(src, dst)) return; }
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
    if (dealing || setSweepBusy) return;
    if (MD.oneTapOn()) return; // 원탭 ON이면 첫 클릭에서 이미 이동했으므로 두 번 이동하지 않음
    var cardEl = e.target.closest ? e.target.closest('.playing-card') : null;
    if (!cardEl || cardEl.dataset.z !== 't') return;
    var c = +cardEl.dataset.c, i = +cardEl.dataset.i;
    if (!isValidSeq(state.tab[c], i)) return;
    hint = null;
    autoMove({ z: 't', c: c, i: i });
  });

  function newRandom() { deal(1 + Math.floor(Math.random() * 1000000), false); }
  // '이 게임 한 번 더' — 방금 끝낸 판과 같은 시드·모드(수트 수·오늘의 도전 포함)로 초기 배치부터 다시 시작
  function replaySame() {
    if (!state) return;
    var sd = state.seed, dl = !!state.daily, dk = state.dailyKey || null, su = state.suits;
    suitPref = (su === 2 || su === 4) ? su : 1;
    deal(sd, dl, dk);
  }
  function goSeed() {
    if (!seedInput) return;
    var n = parseInt(seedInput.value, 10);
    if (!isFinite(n) || n < 1 || n > 1000000) { MD.toast('게임 번호는 1~1,000,000 사이의 숫자로 입력해 주세요.'); return; }
    deal(n, n === MD.dailyNumber('spider'));
  }
  var btnNew = document.getElementById('btn-new');
  var btnDaily = document.getElementById('btn-daily');
  var btnUndo = document.getElementById('btn-undo');
  var btnHint = document.getElementById('btn-hint');
  var btnSeed = document.getElementById('btn-seed');
  if (btnNew) btnNew.addEventListener('click', newRandom);
  if (btnDaily) btnDaily.addEventListener('click', function () { deal(MD.dailyNumber('spider'), true); });
  if (btnUndo) btnUndo.addEventListener('click', undo);
  if (btnHint) btnHint.addEventListener('click', showHint);
  if (btnSeed) btnSeed.addEventListener('click', goSeed);
  if (seedInput) seedInput.addEventListener('keydown', function (e) { if (e.key === 'Enter') { e.preventDefault(); goSeed(); } });
  if (btnSuit1) btnSuit1.addEventListener('click', function () { setSuits(1); });
  if (btnSuit2) btnSuit2.addEventListener('click', function () { setSuits(2); });
  if (btnSuit4) btnSuit4.addEventListener('click', function () { setSuits(4); });
  MD.bindOneTapToggle(document.getElementById('btn-onetap'), function () { if (state && !state.won) { render(); setDefaultMsg(); } });
  MD.bindSoundToggle(document.getElementById('btn-sound'));

  window.addEventListener('resize', function () { if (state) { suppressFlip = true; render(); suppressFlip = false; } });
  window.MD_LAYOUT_REFRESH = function () { if (state) { suppressFlip = true; render(); suppressFlip = false; } };
  document.addEventListener('keydown', function (e) {
    if (e.target && /INPUT|TEXTAREA|SELECT/.test(e.target.tagName)) return;
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'z') { e.preventDefault(); undo(); }
  });
  setInterval(function () { if (state && !state.won) stats(); }, 500);

  // 선택형 챌린지(2026-12-24e): 3분 타임어택 종료·새 게임·이 판 다시
  MD.setChallengeHooks && MD.setChallengeHooks({
    freeze: function () {
      if (!state || state.won) return false;
      clearDealAnimation(); clearSetSweep(); stopTimer(); state.won = true; sel = null; hint = null;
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
  var initScene = MD.takeSceneFromQuery('spider');
  if (initScene) {
    if (restoreFromObject(initScene.state)) setMsg('📌 저장한 장면을 불러왔습니다 — 이어서 풀어 보세요.');
    didInit = true;
  }
  var initShare = MD.shareQuery();
  if (!didInit && initShare.has) {
    var shSuits = (initShare.mode === '2' || initShare.mode === '4') ? +initShare.mode : (initShare.mode === '1' ? 1 : suitPref);
    suitPref = shSuits;
    var shDailyK = (initShare.mode === 'daily') || !!initShare.daily;
    deal(initShare.seed, shDailyK, initShare.daily || (shDailyK ? MD.dateKey() : null));
    MD.toast('🔗 공유된 판으로 시작했습니다 — 같은 번호의 판에 도전해 보세요.');
    didInit = true;
  }
  if (!didInit && MD.qStr('resume') === '1') {
    var pm = MD.getProgressMap();
    if (pm && pm.spider && pm.spider.state && restoreFromObject(pm.spider.state)) {
      MD.toast('↩ 하던 게임을 이어서 엽니다 — ' + (pm.spider.note || ''));
      didInit = true;
    }
  }
  // 자동 저장된 중단 상태(md:spider:save)가 있으면 즉시 이어서 재개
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
      deal(MD.dailyNumber('spider', initDaily), true, initDaily);
      MD.toast('📅 ' + MD.dateLabel(initDaily) + ' 도전 — 그날의 공용 판을 불러왔습니다.');
    } else if (MD.shouldOpenDaily('spider')) {
      deal(MD.dailyNumber('spider'), true);
    } else {
      // 20261225c · 오늘의 도전을 이미 깼으면 같은 판을 다시 열지 않고 새 무작위 판으로 시작합니다.
      deal(MD.freshSeed('spider'), false);
      MD.toast('오늘의 도전을 이미 깼어요 — 새 판을 시작합니다.');
    }
  }

  // 막힌 장면 저장 · 공유 링크 제공자
  MD.setSceneProvider(function () {
    if (!state || state.won) return null;
    var label = (state.daily ? MD.dailyTag(state.dailyKey) + ' #' : '게임 #') + state.seed + ' · ' + SUIT_NAMES[state.suits] + ' ' + state.suits + '수트';
    return { game: 'spider', title: '스파이더', note: label + ' · ' + state.moves + '수 · ' + MD.fmtTime(getElapsed()), state: sceneState() };
  });
  MD.setShareInfo(function () {
    if (!state) return null;
    var label = (state.daily ? MD.dailyTag(state.dailyKey) + ' · ' : '') + SUIT_NAMES[state.suits] + ' ' + state.suits + '수트';
    return { game: 'spider', gameName: '스파이더', seed: state.seed, mode: String(state.suits), modeLabel: label, daily: !!state.daily, dateKey: state.dailyKey || undefined };
  });
  window.addEventListener('pagehide', function () { if (state && !state.won) persistSave(); });
  document.addEventListener('visibilitychange', function () { if (document.hidden && state && !state.won) persistSave(); });

  // =====================================================================
  // 📖 배우기 — 스파이더 실전 인터랙티브 튜토리얼 (2026-12-24f)
  // =====================================================================
  function tutS(r, s, up) { return { id: 'ABCD'[s] + r + '-tut' + (++uidSeq), r: r, s: s, faceUp: up !== false }; }
  function tutBuildState() {
    var tab = [[], [], [], [], [], [], [], [], [], []];
    tab[0] = [tutS(7, 0, true)];                                   // ♠7
    tab[1] = [tutS(4, 1, false), tutS(6, 0, true)];                 // ♥4(뒤집힘) · ♠6
    tab[2] = [tutS(2, 0, false), tutS(10, 1, true), tutS(9, 1, true), tutS(8, 1, true)]; // ♠2(뒤집힘) · ♥10♥9♥8
    tab[3] = [tutS(11, 0, true)];                                   // ♠J
    tab[4] = [tutS(5, 2, false), tutS(13, 3, true), tutS(12, 3, true), tutS(11, 3, true), tutS(10, 3, true), tutS(9, 3, true),
      tutS(8, 3, true), tutS(7, 3, true), tutS(6, 3, true), tutS(5, 3, true), tutS(4, 3, true), tutS(3, 3, true), tutS(2, 3, true)]; // ♦5(뒤집힘) · ♣K..♣2
    tab[5] = [tutS(4, 0, false), tutS(1, 3, true)];                 // ♠4(뒤집힘) · ♣A
    tab[6] = [tutS(3, 2, true)];                                    // ♦3
    tab[7] = [tutS(4, 2, true)];                                    // ♦4
    tab[8] = [tutS(6, 2, true)];                                    // ♦6
    tab[9] = [tutS(5, 1, true)];                                    // ♥5
    var stock = [tutS(2, 2, false), tutS(3, 2, false), tutS(2, 3, false), tutS(3, 3, false), tutS(8, 2, false),
      tutS(8, 3, false), tutS(9, 2, false), tutS(9, 3, false), tutS(10, 2, false), tutS(10, 3, false)];
    return {
      seed: 0, daily: false, dailyKey: null, dealVerified: true, suits: 1,
      stock: stock, tab: tab, completed: [], moves: 0, elapsed: 0, won: false, _t0: null, tut: true
    };
  }
  var tutSaved = null;
  function tutEnter() {
    if (typeof clearDealAnimation === 'function') clearDealAnimation();
    clearSetSweep();
    if (MD.cancelHintFlow) MD.cancelHintFlow();
    MD.hideOverlay(overlay);
    tutSaved = { state: state, history: history.slice(), sel: sel, hint: hint, lastTap: lastTap, lastOneTap: lastOneTap };
    state = tutBuildState();
    history = []; sel = null; hint = null; lastTap = null; lastOneTap = null;
    suppressFlip = true; render(); suppressFlip = false;
    if (typeof syncSuitButtons === 'function') syncSuitButtons();
    setMsg('배우기 — 반짝이는 카드를 차례대로 눌러 보세요.');
    stats();
  }
  function tutExit() {
    if (typeof clearDealAnimation === 'function') clearDealAnimation();
    clearSetSweep();
    if (tutSaved) {
      state = tutSaved.state; history = tutSaved.history; sel = tutSaved.sel; hint = tutSaved.hint;
      lastTap = tutSaved.lastTap; lastOneTap = tutSaved.lastOneTap; tutSaved = null;
    }
    suppressFlip = true; render(); suppressFlip = false;
    if (typeof syncSuitButtons === 'function') syncSuitButtons();
    setDefaultMsg(); stats();
  }
  function tutRestart() {
    if (typeof clearDealAnimation === 'function') clearDealAnimation();
    clearSetSweep();
    state = tutBuildState(); history = []; sel = null; hint = null;
    suppressFlip = true; render(); suppressFlip = false;
    setMsg('배우기 — 반짝이는 카드를 차례대로 눌러 보세요.');
    stats();
  }
  function tutPlayReal() { newRandom(); }
  function tutIs(v) { return !!(state && state.tut && v); }
  function tutUpCard(c, i) { return document.querySelector('#tabRow .playing-card[data-z="t"][data-c="' + c + '"][data-i="' + i + '"]'); }

  var tutSteps = [
    {
      tag: '옮기기',
      what: '2번째 줄 맨 위의 ♠6을 눌러 1번째 줄 ♠7 아래로 옮기세요.',
      why: '스파이더는 무늬가 달라도 숫자가 하나씩 작아지면 다른 카드 아래로 옮길 수 있어요. ♠7 아래에는 ♠6이 딱 맞아요.',
      targetLabel: '♠6 카드',
      phase: function () { return (sel && sel.z === 't' && sel.c === 1) ? 2 : 1; },
      pointer: function () { return (sel && sel.z === 't' && sel.c === 1) ? '② 여기에 놓으세요' : '① ♠6 카드를 누르세요'; },
      targets: function () {
        if (sel && sel.z === 't' && sel.c === 1) return document.querySelector('#tabRow .col[data-c="0"]');
        return tutUpCard(1, 1);
      },
      allow: function (el) {
        if (sel && sel.z === 't' && sel.c === 1) return !!(el && el.closest && el.closest('#tabRow .col[data-c="0"]'));
        return !!(el && el.closest && el.closest('.playing-card[data-z="t"][data-c="1"][data-i="1"]'));
      },
      done: function () { return tutIs(state.tab[0].length === 2 && state.tab[0][1].r === 6 && state.tab[1].length === 1 && state.tab[1][0].faceUp); },
      wrong: function () {
        if (sel && sel.z === 't' && sel.c === 1) return '이제 반짝이는 1번째 줄(♠7이 있는 줄)을 누르세요.';
        return '지금은 반짝이는 ♠6 카드를 먼저 누르세요.';
      }
    },
    {
      tag: '묶음 옮기기',
      what: '3번째 줄의 ♥10을 누르세요. 같은 무늬로 이어진 ♥10♥9♥8 세 장이 4번째 줄 ♠J 위로 한꺼번에 옮겨져요.',
      why: '같은 무늬로 내림차순(10, 9, 8…)으로 이어진 카드는 맨 위 카드를 누를 때 묶음째 움직여요. 무늬가 섞이면 맨 위 한 장만 움직여요. (♥10 카드의 윗부분을 누르세요.)',
      targetLabel: '♥10 카드',
      phase: function () { return (sel && sel.z === 't' && sel.c === 2) ? 2 : 1; },
      pointer: function () { return (sel && sel.z === 't' && sel.c === 2) ? '② 여기에 놓으세요' : '① ♥10 카드를 누르세요'; },
      targets: function () {
        if (sel && sel.z === 't' && sel.c === 2) return document.querySelector('#tabRow .col[data-c="3"]');
        return tutUpCard(2, 1);
      },
      allow: function (el) {
        if (sel && sel.z === 't' && sel.c === 2) return !!(el && el.closest && el.closest('#tabRow .col[data-c="3"]'));
        return !!(el && el.closest && el.closest('.playing-card[data-z="t"][data-c="2"][data-i="1"]'));
      },
      done: function () { return tutIs(state.tab[3].length === 4 && state.tab[3][1].r === 10 && state.tab[2].length === 1 && state.tab[2][0].faceUp); },
      wrong: function () {
        if (sel && sel.z === 't' && sel.c === 2) return '이제 반짝이는 4번째 줄(♠J가 있는 줄)을 누르세요.';
        return '지금은 반짝이는 ♥10 카드를 먼저 누르세요. ♥10 카드의 윗부분(숫자가 보이는 곳)이에요.';
      }
    },
    {
      tag: '세트 완성',
      what: '6번째 줄의 ♣A를 눌러 5번째 줄 ♣2 아래로 옮기세요. ♣K부터 ♣A까지 13장이 모이면 세트가 완성돼요.',
      why: '같은 무늬 K→A 13장이 한 줄로 완성되면 완성 칸으로 날아가 사라져요. 이렇게 8세트(♠♥♦♣ 각 2세트)를 모으면 이겨요.',
      targetLabel: '♣A 카드',
      phase: function () { return (sel && sel.z === 't' && sel.c === 5) ? 2 : 1; },
      pointer: function () { return (sel && sel.z === 't' && sel.c === 5) ? '② 여기에 놓으세요' : '① ♣A 카드를 누르세요'; },
      targets: function () {
        if (sel && sel.z === 't' && sel.c === 5) return document.querySelector('#tabRow .col[data-c="4"]');
        return tutUpCard(5, 1);
      },
      allow: function (el) {
        if (sel && sel.z === 't' && sel.c === 5) return !!(el && el.closest && el.closest('#tabRow .col[data-c="4"]'));
        return !!(el && el.closest && el.closest('.playing-card[data-z="t"][data-c="5"][data-i="1"]'));
      },
      done: function () { return tutIs(state.completed.length === 1); },
      wrong: function () {
        if (sel && sel.z === 't' && sel.c === 5) return '이제 반짝이는 5번째 줄(♣2가 있는 줄)을 누르세요.';
        return '지금은 반짝이는 ♣A 카드를 먼저 누르세요.';
      }
    },
    {
      tag: '덱 나누기',
      what: '왼쪽 위 덱을 눌러 10개 줄에 카드를 1장씩 나눠 받으세요.',
      why: '옮길 곳이 없을 때 덱을 누르면 모든 줄에 카드를 1장씩(총 10장) 받아 새 길이 열려요. 단, 빈 줄이 하나라도 있으면 나눌 수 없어요.',
      targetLabel: '덱',
      targets: function () { return document.querySelector('.sp-stock'); },
      allow: function (el) { return !!(el && el.closest && el.closest('.sp-stock')); },
      done: function () { return tutIs(state.stock.length === 0 && state.completed.length === 1); },
      wrong: '지금은 반짝이는 왼쪽 위 덱을 눌러 10장을 나누어 받으세요.'
    },
    { final: true, doneText: '내림차순으로 옮기기, 같은 무늬 묶음 통째로 옮기기, K→A 13장 세트 완성, 덱에서 10장 나눠 받기까지 해 봤어요. 이제 실전 한 판을 시작해 보세요!' }
  ];

  MD.tutorial.register({
    game: 'spider', steps: tutSteps,
    mount: function () { return inner; },
    enter: tutEnter, exit: tutExit, restart: tutRestart, playReal: tutPlayReal
  });
  var btnLearn = document.getElementById('btn-learn');
  if (btnLearn) btnLearn.addEventListener('click', function () { MD.tutorial.toggle(); });

  // 검증용 훅 (?test=1 일 때만)
  function runSolution() {
    if (!state || !state.ops || state.won) return -1;
    var ops = state.ops;
    for (var i = ops.length - 1; i >= 0; i--) {
      var op = ops[i];
      if (op.t === 'RDEAL') {
        if (state.stock.length < 10) return -2;
        dealStock({ animate: false });
      } else if (op.t === 'T2T') {
        var col = state.tab[op.to];
        if (col.length < op.k) return -3;
        if (!move({ z: 't', c: op.to, i: col.length - op.k }, { z: 't', c: op.from }, { instant: true })) return -4;
      }
      if (state.won || state.completed.length >= 8) return state.completed.length;
    }
    return state.completed.length;
  }
  if (/[?&]test=1\b/.test(window.location.search)) {
    window.__mdTest = { state: function () { return state; }, win: function () { win(); }, render: function () { render(); },
      verified: function () { return !!(state && state.dealVerified); },
      sceneState: function () { return sceneState(); },
      saved: function () { return MD.get(SAVE_KEY, null); },
      saveState: function () { return serializeSave(); },
      replaySame: function () { replaySame(); },
      newRandom: function () { newRandom(); },
      restoreObject: function (o) { return restoreFromObject(o); },
      verifySeed: function (sd, su) { var s = (su === 2 || su === 4) ? su : 1; return !!spBuildDeal(sd, s, 0); },
      solution: function () { return runSolution(); },
      // 테스트용 상태 주입: { tab:[[{r,s,faceUp}...]...], stock:[{r,s}], completed:[suit...] }
      setState: function (patch) {
        function mk(c) { return { id: 'ABCD'[c.s] + c.r + '-t' + (++uidSeq), r: c.r, s: c.s, faceUp: c.faceUp !== false }; }
        if (patch.tab) state.tab = patch.tab.map(function (col) { return col.map(mk); });
        if (patch.stock) state.stock = patch.stock.map(function (c) { var x = mk(c); x.faceUp = false; return x; });
        if (patch.completed) state.completed = patch.completed.slice();
        clearSetSweep();
        state.won = false; history = []; sel = null; hint = null; lastTap = null; lastOneTap = null;
        suppressFlip = true; render(); suppressFlip = false; stats(); return true;
      },
      move: function (src, dst, opts) { return move(src, dst, opts || { instant: true }); },
      dealStock: function (opts) { dealStock(opts); return true; },
      dealing: function () { return dealing; },
      setSweeping: function () { return setSweepBusy; },
      completeColumns: function () { return completeColumns(); } };
  }
})();
