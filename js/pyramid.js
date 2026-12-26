// =========================================================================
// Hey, My Brain! — 피라미드 솔리테어 (Pyramid Solitaire)
//  · 28장을 7줄 피라미드(맨 위 1장 → 맨 아래 7장)로 깔고, 남은 24장은 덱(스톡)에 둡니다.
//  · 열린 두 카드의 숫자 합이 13이면 두 장을 함께 없애고, K(13)는 한 장으로 없앱니다.
//    (A=1, J=11, Q=12, K=13 → Q+A, J+2, 10+3, 9+4, 8+5, 7+6, K 단독)
//  · 열린 카드: 아직 남아 있고, 아래 두 칸(왼쪽·오른쪽)이 모두 비어 있는 카드.
//  · 덱은 한 장씩 뽑아 버린 카드 더미(웨이스트) 맨 위 카드와도 짝을 지을 수 있고,
//    덱이 비면 버린 카드 더미를 뒤집어 재활용합니다(기본 2회 · 설정으로 5회).
//  · 피라미드 28장을 모두 없애면 승리 → 카드 폭포 + 팡파레 + 결과 창(새 게임 · 이 게임 한 번 더 · 결과 공유 · 취소).
//  · 100% 자체 코드 · 자체 카드 아트(MD.createCardEl) · 외부 라이브러리/이미지 없음
// =========================================================================
(function () {
  'use strict';
  var MD = window.MD;
  if (!MD) return;

  var board = document.getElementById('board');
  var inner = document.getElementById('boardInner');
  var topRow = document.getElementById('topRow');
  var pyEl = document.getElementById('pyramid');
  var sideLeft = document.getElementById('sideLeft');
  var overlay = document.getElementById('overlay');
  var elMsg = document.getElementById('status-msg');
  var elMode = document.getElementById('stat-mode');
  var elGame = document.getElementById('stat-game');
  var elLeft = document.getElementById('stat-left');
  var elMoves = document.getElementById('stat-moves');
  var elTime = document.getElementById('stat-time');
  var elWins = document.getElementById('stat-wins');
  var btnNew = document.getElementById('btn-new');
  var btnUndo = document.getElementById('btn-undo');
  var btnHint = document.getElementById('btn-hint');
  var btnDaily = document.getElementById('btn-daily');
  var btnCal = document.getElementById('btn-cal');
  var btnRec2 = document.getElementById('btn-rec2');
  var btnRec5 = document.getElementById('btn-rec5');
  var btnSeed = document.getElementById('btn-seed');
  var seedInput = document.getElementById('seed-input');
  if (!board || !pyEl) return;

  var SAVE_KEY = 'pyramid:save';
  var PREFS_KEY = 'pyramid:recycle';
  var MAX_HISTORY = 200;

  var ROW_OF = [], COL_OF = [], ROW_START = [];
  (function () {
    var p = 0;
    for (var r = 0; r < 7; r++) {
      ROW_START.push(p);
      for (var c = 0; c <= r; c++) { ROW_OF[p] = r; COL_OF[p] = c; p++; }
    }
    ROW_START.push(28);
  })();

  function childrenOf(p) {
    var r = ROW_OF[p], c = COL_OF[p];
    if (r >= 6) return [];
    return [ROW_START[r + 1] + c, ROW_START[r + 1] + c + 1];
  }
  function parentsOf(p) {
    var r = ROW_OF[p], c = COL_OF[p], out = [];
    if (r === 0) return out;
    var pr = r - 1;
    if (c - 1 >= 0) out.push(ROW_START[pr] + c - 1);
    if (c <= pr) out.push(ROW_START[pr] + c);
    return out;
  }

  function mkCard(c) { return { r: c.r, s: c.s }; }
  function cardText(c) { return MD.RANK[c.r] + ['♠', '♥', '♦', '♣'][c.s]; }
  function cardKo(c) { return MD.cardKo(c); }

  var state = null;
  var history = [];
  var recyclePref = MD.get(PREFS_KEY, 2) === 5 ? 5 : 2;
  var vanishTimer = 0;

  function newSeed() {
    for (var i = 0; i < 40; i++) {
      var s = (Math.floor(Math.random() * 0x7FFFFFFF) | 1) >>> 0;
      if (!MD.seedWasCleared('pyramid', s)) return s;
    }
    return (Math.floor(Math.random() * 0x7FFFFFFF) | 1) >>> 0;
  }

  function modeLabel(st) {
    if (!st) return '';
    if (st.daily) return (st.dailyKey && st.dailyKey !== MD.dateKey()) ? MD.dateLabel(st.dailyKey) + ' 도전' : '오늘의 도전';
    return '기본 · 재활용 ' + st.recycleLimit + '회';
  }
  function getElapsed() { return state ? (state.elapsed || 0) + (state._t0 ? (Date.now() - state._t0) / 1000 : 0) : 0; }
  function startTimer() { if (state && !state._t0 && !state.over && !state.won) state._t0 = Date.now(); }
  function stopTimer() { if (state) { state.elapsed = getElapsed(); state._t0 = null; } }

  // -----------------------------------------------------------------------
  // 1) 게임 시작 · 나눠 주기
  // -----------------------------------------------------------------------
  function buildDeal(seed, recycleLimit) {
    var deck = MD.makeDeck(1).map(mkCard);
    var rng = MD.mulberry32(seed >>> 0);
    MD.shuffle(deck, rng);
    var pyramid = deck.slice(0, 28);
    var stock = deck.slice(28); // stock[stock.length - 1] 이 맨 위
    return {
      pyramid: pyramid, stock: stock, waste: [],
      recycles: 0, recycleLimit: recycleLimit, moves: 0, elapsed: 0, _t0: null,
      over: false, won: false, sel: null, hint: null, justRemoved: [], justOpened: []
    };
  }
  function resetFx() {
    if (vanishTimer) { clearTimeout(vanishTimer); vanishTimer = 0; }
    if (MD.hideHintBubble) MD.hideHintBubble();
    if (MD.hideOverlay) MD.hideOverlay(overlay);
    MD.clearEnded();
  }
  function newGame(opts) {
    opts = opts || {};
    var seed = opts.seed != null ? ((+opts.seed) >>> 0) : newSeed();
    var lim = opts.recycleLimit === 5 || opts.recycleLimit === 2 ? opts.recycleLimit : recyclePref;
    resetFx();
    state = buildDeal(seed, lim);
    state.seed = seed; state.mode = 'standard'; state.daily = false; state.dailyKey = null;
    history = [];
    layout(); render();
    setMsg('열린 카드 두 장의 합이 13이 되면(또는 K 한 장을) 짝지어 피라미드를 비워 보세요.');
    persistSave();
    MD.sound('deal');
  }
  function startDaily(dKey, opts) {
    opts = opts || {};
    var dk = (typeof dKey === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(dKey)) ? dKey : MD.dateKey();
    var seed = MD.dailySeedInt('pyramid', dk);
    var lim = opts.recycleLimit === 5 ? 5 : recyclePref;
    resetFx();
    state = buildDeal(seed, lim);
    state.seed = seed; state.mode = 'daily'; state.daily = true; state.dailyKey = dk;
    history = [];
    layout(); render();
    setMsg((dk !== MD.dateKey() ? MD.dateLabel(dk) + ' ' : '') + '오늘의 도전 — 날짜로 정해진 같은 카드 배치로 시작합니다.');
    persistSave();
    MD.sound('deal');
  }
  function replaySame(overState) {
    if (!overState) return;
    var wasDaily = !!overState.daily, sd = overState.seed, dk = overState.dailyKey || null, lim = overState.recycleLimit;
    if (wasDaily) startDaily(dk, { recycleLimit: lim });
    else newGame({ seed: sd, recycleLimit: lim });
  }

  // -----------------------------------------------------------------------
  // 2) 자동 저장 · 복원
  // -----------------------------------------------------------------------
  function serializeSave() {
    if (!state) return null;
    return {
      v: 1, mode: state.mode || 'standard', daily: !!state.daily, dailyKey: state.dailyKey || null, seed: state.seed >>> 0,
      recycleLimit: state.recycleLimit, recycles: state.recycles,
      pyramid: state.pyramid.map(function (c) { return c ? { r: c.r, s: c.s } : null; }),
      stock: state.stock.map(function (c) { return { r: c.r, s: c.s }; }),
      waste: state.waste.map(function (c) { return { r: c.r, s: c.s }; }),
      moves: state.moves, elapsed: Math.round(getElapsed() * 10) / 10,
      hist: history.slice(-60), savedAt: Date.now()
    };
  }
  function validCard(c) {
    return c && typeof c === 'object' && (c.r | 0) >= 1 && (c.r | 0) <= 13 && (c.s | 0) >= 0 && (c.s | 0) <= 3 ? { r: c.r | 0, s: c.s | 0 } : null;
  }
  function validCardList(arr) {
    if (!Array.isArray(arr)) return null;
    var out = [];
    for (var i = 0; i < arr.length; i++) { var c = validCard(arr[i]); if (!c) return null; out.push(c); }
    return out;
  }
  function restoreFromSave(sv) {
    if (!sv || typeof sv !== 'object' || sv.over || sv.won) return false;
    if (!Array.isArray(sv.pyramid) || sv.pyramid.length !== 28) return false;
    var pyr = [];
    for (var i = 0; i < 28; i++) {
      if (sv.pyramid[i] == null) { pyr.push(null); continue; }
      var c = validCard(sv.pyramid[i]);
      if (!c) return false;
      pyr.push(c);
    }
    var stock = validCardList(sv.stock), waste = validCardList(sv.waste);
    if (!stock || !waste) return false;
    resetFx();
    var el = (typeof sv.elapsed === 'number' && sv.elapsed >= 0) ? sv.elapsed : 0;
    state = {
      mode: 'standard', daily: !!sv.daily, dailyKey: sv.daily ? (sv.dailyKey || null) : null,
      seed: (sv.seed >>> 0) || 1, recycleLimit: sv.recycleLimit === 5 ? 5 : 2, recycles: Math.max(0, sv.recycles | 0),
      pyramid: pyr, stock: stock, waste: waste,
      moves: Math.max(0, sv.moves | 0), elapsed: el, _t0: el > 0 ? Date.now() : null,
      over: false, won: false, sel: null, hint: null, justRemoved: [], justOpened: []
    };
    history = (Array.isArray(sv.hist) ? sv.hist : []).filter(function (sn) {
      return sn && Array.isArray(sn.pyramid) && sn.pyramid.length === 28 && Array.isArray(sn.stock) && Array.isArray(sn.waste);
    }).slice(-MAX_HISTORY);
    layout(); render();
    return true;
  }
  function progressInfo() {
    if (!state || state.over || state.won) return null;
    var left = totalLeft();
    return { title: '피라미드 솔리테어', note: modeLabel(state) + ' · 남은 카드 ' + left + '장 · ' + MD.fmtTime(getElapsed()), state: null };
  }
  function persistSave() {
    if (MD.tutorial && MD.tutorial.active()) return;
    if (!state) return;
    if (state.over || state.won) { clearSave(); return; }
    try { window.localStorage.setItem('md:' + SAVE_KEY, JSON.stringify(serializeSave())); } catch (e) { /* noop */ }
    MD.saveProgressNow('pyramid', progressInfo());
  }
  function clearSave() {
    try { window.localStorage.removeItem('md:' + SAVE_KEY); } catch (e) { /* noop */ }
    MD.clearProgress('pyramid');
  }

  // -----------------------------------------------------------------------
  // 3) 규칙 — 열린 카드 · 짝 찾기
  // -----------------------------------------------------------------------
  function isOpen(p) {
    if (!state.pyramid[p]) return false;
    var kids = childrenOf(p);
    if (!kids.length) return true;
    return !state.pyramid[kids[0]] && !state.pyramid[kids[1]];
  }
  function openCards() {
    var out = [];
    for (var p = 0; p < 28; p++) if (isOpen(p)) out.push({ z: 'py', p: p, card: state.pyramid[p] });
    if (state.waste.length) out.push({ z: 'w', card: state.waste[state.waste.length - 1] });
    return out;
  }
  function cardAt(sel) {
    if (!sel) return null;
    if (sel.z === 'py') return state.pyramid[sel.p] || null;
    if (sel.z === 'w') return state.waste.length ? state.waste[state.waste.length - 1] : null;
    return null;
  }
  function exposesAfter(p) {
    var ps = parentsOf(p);
    for (var i = 0; i < ps.length; i++) {
      var q = ps[i];
      if (!state.pyramid[q]) continue;
      var kids = childrenOf(q);
      var other = kids[0] === p ? kids[1] : kids[0];
      if (!state.pyramid[other]) return true;
    }
    return false;
  }
  function findMoves() {
    var opens = openCards(), moves = [], i, j;
    for (i = 0; i < opens.length; i++) {
      if (opens[i].card.r === 13) {
        moves.push({ type: 'k', a: opens[i], score: 100 + (opens[i].z === 'py' ? (exposesAfter(opens[i].p) ? 40 : 12) : 6) });
      }
    }
    for (i = 0; i < opens.length; i++) {
      for (j = i + 1; j < opens.length; j++) {
        if (opens[i].card.r + opens[j].card.r !== 13) continue;
        var sc = 50;
        var a = opens[i], b = opens[j];
        if (a.z === 'py') sc += 10 + (exposesAfter(a.p) ? 30 : 0);
        if (b.z === 'py') sc += 10 + (exposesAfter(b.p) ? 30 : 0);
        if (a.z === 'w' || b.z === 'w') sc += 4;
        // 맨 아래줄(더 이상 아무것도 덮지 않는 카드)부터 정리하는 순서 가산
        if (a.z === 'py' && ROW_OF[a.p] === 6) sc += 3;
        if (b.z === 'py' && ROW_OF[b.p] === 6) sc += 3;
        moves.push({ type: 'pair', a: a, b: b, score: sc });
      }
    }
    moves.sort(function (x, y) { return y.score - x.score; });
    return moves;
  }
  function canRecycle() { return state.stock.length === 0 && state.waste.length > 0 && state.recycles < state.recycleLimit; }
  function isStuck() {
    if (!state || state.over || state.won) return false;
    if (state.pyramid.every(function (c) { return !c; })) return false;
    if (findMoves().length) return false;
    if (state.stock.length) return false;
    if (canRecycle()) return false;
    return true;
  }

  function snapshot() {
    return {
      pyramid: state.pyramid.map(function (c) { return c ? { r: c.r, s: c.s } : null; }),
      stock: state.stock.map(function (c) { return { r: c.r, s: c.s }; }),
      waste: state.waste.map(function (c) { return { r: c.r, s: c.s }; }),
      recycles: state.recycles, moves: state.moves, elapsed: getElapsed()
    };
  }
  function pushHistory() {
    history.push(snapshot());
    if (history.length > MAX_HISTORY) history.shift();
  }
  function restoreSnapshot(sn) {
    state.pyramid = sn.pyramid.map(function (c) { return c ? { r: c.r, s: c.s } : null; });
    state.stock = sn.stock.map(function (c) { return { r: c.r, s: c.s }; });
    state.waste = sn.waste.map(function (c) { return { r: c.r, s: c.s }; });
    state.recycles = sn.recycles; state.moves = sn.moves; state.elapsed = sn.elapsed || 0;
    state._t0 = null; state.over = false; state.won = false; state.sel = null; state.hint = null;
    state.justRemoved = []; state.justOpened = [];
  }

  // -----------------------------------------------------------------------
  // 4) 조작 — 짝 없애기 · 덱 뽑기 · 재활용 · 되돌리기
  // -----------------------------------------------------------------------
  function setMsg(t) { if (elMsg) elMsg.textContent = t; }

  function removePair(a, b) {
    if (!state || state.over || state.won) return false;
    var ca = cardAt(a);
    if (!ca) return false;
    if (a.z === 'py' && !isOpen(a.p)) { MD.sound('invalid'); return false; }
    if (a.z === 'w' && !state.waste.length) return false;
    if (b) {
      var cb = cardAt(b);
      if (!cb) return false;
      if (b.z === 'py' && !isOpen(b.p)) { MD.sound('invalid'); return false; }
      if (b.z === 'w' && !state.waste.length) return false;
      if (ca.r + cb.r !== 13) { MD.sound('invalid'); return false; }
    } else if (ca.r !== 13) return false;

    if (MD.hintStep && MD.hintStep() > 0) MD.cancelHintFlow();
    var cb0 = b ? cardAt(b) : null;
    var beforeOpen = {};
    for (var p = 0; p < 28; p++) if (isOpen(p)) beforeOpen[p] = 1;
    pushHistory();
    var removed = [];
    var list = b ? [a, b] : [a];
    for (var i = 0; i < list.length; i++) {
      if (list[i].z === 'py') { state.pyramid[list[i].p] = null; removed.push(list[i].p); }
      else state.waste.pop();
    }
    state.moves++; startTimer(); state.sel = null; state.hint = null;
    state.justRemoved = removed;
    state.justOpened = [];
    for (var q = 0; q < 28; q++) if (state.pyramid[q] && isOpen(q) && !beforeOpen[q]) state.justOpened.push(q);
    MD.sound(b ? 'match' : 'complete');
    if (MD.vibrate) MD.vibrate(12);
    var msg = b ? (cardText(ca) + ' + ' + cardText(cb0) + ' — 합 13, 두 장을 없앴습니다.') : (cardText(ca) + ' — K 한 장을 없앴습니다.');
    if (state.justOpened.length) msg += ' 새로 열린 카드 ' + state.justOpened.length + '장!';
    setMsg(msg);
    render();
    if (vanishTimer) clearTimeout(vanishTimer);
    vanishTimer = setTimeout(function () { vanishTimer = 0; if (state) { state.justRemoved = []; state.justOpened = []; render(); } }, 320);
    if (state.pyramid.every(function (c) { return !c; })) { win(); return true; }
    if (isStuck()) { stuck(); return true; }
    persistSave();
    return true;
  }

  function clickPy(p) {
    if (!state || state.over || state.won) return false;
    var card = state.pyramid[p];
    if (!card) return false;
    if (!isOpen(p)) {
      MD.sound('invalid');
      setMsg(cardText(card) + ' 카드는 아직 아래 카드에 가려져 있어요 — 아래 두 칸을 먼저 비워야 열립니다.');
      if (MD.toast) MD.toast('그 카드는 아직 가려져 있어요 — 아래 두 칸을 먼저 비워 주세요.');
      return false;
    }
    if (MD.hintStep && MD.hintStep() > 0) MD.cancelHintFlow();
    state.hint = null;
    if (!state.sel) {
      if (card.r === 13) return removePair({ z: 'py', p: p }, null);
      state.sel = { z: 'py', p: p }; MD.sound('select');
      setMsg(cardText(card) + ' 선택 — 합이 13이 되는 다른 열린 카드를 누르세요. (13 − ' + card.r + ' = ' + (13 - card.r) + ')');
      render(); return true;
    }
    if (state.sel.z === 'py' && state.sel.p === p) {
      state.sel = null; MD.sound('select'); setMsg('선택을 풀었습니다.'); render(); return true;
    }
    var sc = cardAt(state.sel);
    if (sc && sc.r + card.r === 13) return removePair(state.sel, { z: 'py', p: p });
    // 합이 13이 아니면 새 카드로 선택을 옮깁니다(또는 K면 바로 없앰).
    if (card.r === 13) { state.sel = null; return removePair({ z: 'py', p: p }, null); }
    state.sel = { z: 'py', p: p }; MD.sound('select');
    setMsg(cardText(card) + ' 선택 — 합이 13이 되는 다른 열린 카드를 누르세요. (13 − ' + card.r + ' = ' + (13 - card.r) + ')');
    render(); return true;
  }
  function clickWaste() {
    if (!state || state.over || state.won) return false;
    if (!state.waste.length) return false;
    var card = state.waste[state.waste.length - 1];
    if (MD.hintStep && MD.hintStep() > 0) MD.cancelHintFlow();
    state.hint = null;
    if (!state.sel) {
      if (card.r === 13) return removePair({ z: 'w' }, null);
      state.sel = { z: 'w' }; MD.sound('select');
      setMsg('버린 카드 더미의 ' + cardText(card) + ' 선택 — 합이 13이 되는 열린 카드를 누르세요. (13 − ' + card.r + ' = ' + (13 - card.r) + ')');
      render(); return true;
    }
    if (state.sel.z === 'w') { state.sel = null; MD.sound('select'); setMsg('선택을 풀었습니다.'); render(); return true; }
    var sc = cardAt(state.sel);
    if (sc && sc.r + card.r === 13) return removePair(state.sel, { z: 'w' });
    if (card.r === 13) { state.sel = null; return removePair({ z: 'w' }, null); }
    state.sel = { z: 'w' }; MD.sound('select');
    setMsg('버린 카드 더미의 ' + cardText(card) + ' 선택 — 합이 13이 되는 열린 카드를 누르세요.');
    render(); return true;
  }
  function drawCard() {
    if (!state || state.over || state.won) return false;
    if (MD.hintStep && MD.hintStep() > 0) MD.cancelHintFlow();
    state.hint = null;
    if (state.stock.length) {
      pushHistory();
      var c = state.stock.pop();
      state.waste.push(c);
      state.moves++; startTimer(); state.sel = null;
      MD.sound('draw');
      setMsg('덱에서 ' + pyKo(c) + MD.josa(pyKo(c), '을') + ' 뽑았어요 — 합이 13이 되는 열린 카드를 찾아보세요.');
      render(); persistSave();
      return true;
    }
    if (state.waste.length && state.recycles < state.recycleLimit) {
      pushHistory();
      state.stock = state.waste.slice().reverse();
      state.waste = [];
      state.recycles++; state.moves++; startTimer(); state.sel = null;
      MD.sound('shuffle');
      var remain = state.recycleLimit - state.recycles;
      setMsg('버린 카드 더미를 뒤집어 덱으로 되돌렸습니다. (재활용 ' + state.recycles + ' / ' + state.recycleLimit + '회' + (remain ? ' · ' + remain + '회 남음' : ' · 마지막 재활용') + ')');
      render(); persistSave();
      return true;
    }
    MD.sound('invalid');
    if (!state.waste.length) setMsg('덱이 비어 있어 되돌릴 카드도 없습니다.');
    else setMsg('재활용 횟수를 모두 썼어요 — 지금 없앨 수 있는 짝을 찾아보세요.');
    return false;
  }

  function undo() {
    if (!state) return false;
    if (state.won || state.over) { MD.toast('판이 끝났습니다 — 새 게임을 시작해 주세요.'); return false; }
    if (!history.length) { MD.toast('되돌릴 수 있는 수가 없습니다.'); return false; }
    if (MD.cancelHintFlow && MD.hintStep && MD.hintStep() > 0) MD.cancelHintFlow();
    if (vanishTimer) { clearTimeout(vanishTimer); vanishTimer = 0; }
    var sn = history.pop();
    restoreSnapshot(sn);
    MD.sound('undo');
    setMsg('한 수 되돌렸습니다. (이동 ' + state.moves + '수)');
    render(); persistSave();
    return true;
  }

  // -----------------------------------------------------------------------
  // 5) 승리 · 막힘
  // -----------------------------------------------------------------------
  function win() {
    if (!state || state.won) return;
    stopTimer();
    state.won = true; state.over = true; state.sel = null; state.hint = null;
    if (MD.cancelHintFlow && MD.hintStep && MD.hintStep() > 0) MD.cancelHintFlow();
    var sources = [];
    try {
      Array.prototype.forEach.call(pyEl.querySelectorAll('.py-card .playing-card'), function (el) {
        var r = el.getBoundingClientRect();
        if (r.width > 8) sources.push({ x: r.left + r.width / 2, y: r.top + r.height / 2 });
      });
    } catch (e) { /* noop */ }
    var t = Math.round(getElapsed());
    var score = MD.calcScore(t, state.moves) + 200;
    var winInfo = MD.recordWin('pyramid', {
      time: t, mode: state.daily ? 'daily' : 'standard', daily: !!state.daily, dateKey: state.dailyKey || undefined,
      label: state.daily ? '피라미드 솔리테어 · ' + MD.dailyTag(state.dailyKey) : '피라미드 솔리테어 #' + state.seed,
      score: score, moves: state.moves, noHint: !state.hintUsed
    });
    MD.markClearedSeed('pyramid', state.seed);
    clearSave();
    var st = MD.getStats().pyramid || { streak: 0, bestTime: null };
    var best = MD.bestSummary(winInfo);
    var wonState = state;
    setMsg('축하합니다! 피라미드를 모두 비웠어요 — ' + MD.fmtTime(t) + ' · ' + state.moves + '수');
    render();
    var showModal = function () {
      if (!state || state !== wonState || !state.won) return;
      MD.showOverlay(overlay, {
        icon: 'trophy', title: '클리어!',
        text: (state.daily ? MD.dailyTag(state.dailyKey) : '게임 #' + state.seed) + ' — 피라미드 28장을 모두 없앴습니다.',
        best: best,
        stats: [
          { label: '점수', value: MD.commaNum(score) + '점', cls: 'gold' },
          { label: '시간', value: MD.fmtTime(t) },
          { label: '이동', value: state.moves + '수' },
          { label: '연승', value: (st.streak || 0) + '승' },
          { label: '최고 기록', value: st.bestTime != null ? MD.fmtTime(st.bestTime) : '—' }
        ],
        buttons: MD.endModalButtons(overlay, {
          onNew: function () { newGame({ recycleLimit: recyclePref }); },
          onReplay: function () { if (state === wonState) replaySame(wonState); },
          extra: (function () {
            var ex = [];
            if (wonState.daily || true) ex.push({ label: '📤 결과 공유', cls: '', onClick: function () {
              MD.shareDaily({ game: 'pyramid', gameName: '피라미드 솔리테어', seed: wonState.seed, time: t, moves: wonState.moves, movesLabel: '이동', dateKey: wonState.dailyKey || undefined });
            } });
            return ex;
          })()
        })
      });
      MD.markEnded({
        daily: !!wonState.daily,
        onNew: function () { newGame({ recycleLimit: recyclePref }); },
        onReplay: function () { replaySame(wonState); }
      });
    };
    if (MD.celebrate) MD.celebrate({ cascade: true, sources: sources, onDone: showModal });
    else showModal();
  }
  function stuck() {
    if (!state || state.over) return;
    stopTimer();
    state.over = true; state.sel = null; state.hint = null;
    if (MD.cancelHintFlow && MD.hintStep && MD.hintStep() > 0) MD.cancelHintFlow();
    var t = Math.round(getElapsed());
    var left = totalLeft();
    clearSave();
    MD.markClearedSeed('pyramid', state.seed);
    MD.recordLose('pyramid', {
      time: t, mode: state.daily ? 'daily' : 'standard', daily: !!state.daily, dateKey: state.dailyKey || undefined,
      label: state.daily ? '피라미드 솔리테어 · ' + MD.dailyTag(state.dailyKey) : '피라미드 솔리테어 #' + state.seed
    });
    var overState = state;
    render();
    setMsg('더 이상 없앨 수 있는 짝도, 덱을 돌릴 횟수도 없어 막혔습니다 — 남은 카드 ' + left + '장');
    var againNew = function () { newGame({ recycleLimit: recyclePref }); };
    var againReplay = function () { if (state === overState) replaySame(overState); };
    MD.showOverlay(overlay, {
      icon: 'faceSad', title: '막혔습니다',
      text: '더 이상 없앨 수 있는 짝이 없고, 덱 재활용 횟수도 다 썼습니다.',
      encourage: '되돌리기로 다른 짝을 찾아보거나, ‘이 게임 한 번 더’로 같은 배치에 다시 도전해 보세요.',
      stats: [
        { label: '남은 카드', value: left + '장' },
        { label: '시간', value: MD.fmtTime(t) },
        { label: '이동', value: state.moves + '수' }
      ],
      buttons: MD.endModalButtons(overlay, { onNew: againNew, onReplay: againReplay })
    });
    MD.markEnded({ daily: !!overState.daily, onNew: againNew, onReplay: againReplay });
  }

  // -----------------------------------------------------------------------
  // 6) 3단계 이유 설명 힌트
  // -----------------------------------------------------------------------
  function computeHint() {
    if (!state || state.over || state.won) return null;
    var moves = findMoves();
    if (moves.length) return { kind: 'move', move: moves[0] };
    if (state.stock.length) return { kind: 'draw' };
    if (canRecycle()) return { kind: 'recycle' };
    return null;
  }
  function showHint() {
    if (!state) return;
    if (state.over || state.won) { MD.toast('판이 끝났습니다 — 새 게임을 시작해 주세요.'); return; }
    if (MD.hintBlocked && MD.hintBlocked()) { MD.toast('무힌트 챌린지 중에는 힌트를 쓸 수 없어요 — 챌린지를 끄면 다시 사용할 수 있어요.'); return; }
    state.hintUsed = true;
    var h = computeHint();
    if (!h) { setMsg('지금은 없앨 수 있는 짝도, 뽑을 카드도 없어요.'); if (MD.hintBubble) MD.hintBubble('지금은 없앨 수 있는 짝도, 뽑을 카드도 없어요.'); return; }
    var where, why, answer;
    if (h.kind === 'move') {
      var m = h.move, a = m.a, b = m.b;
      var aName = pyKo(a.card), bName = b ? pyKo(b.card) : null;
      var aPos = a.z === 'py' ? (ROW_OF[a.p] + 1) + '번째 줄 ' + (COL_OF[a.p] + 1) + '번째 카드' : '버린 카드 더미 맨 위 카드';
      if (m.type === 'k') {
        where = aPos + ' ' + aName + MD.josa(aName, '을') + ' 보세요 — K는 한 장만으로 없앨 수 있어요.';
        why = 'K는 숫자가 13이라 다른 카드와 합칠 필요 없이 혼자서 바로 없앨 수 있어요.' + (a.z === 'py' && exposesAfter(a.p) ? ' 게다가 이 K를 없애면 위에 가려져 있던 카드가 새로 열려요.' : ' 보이면 바로 없애 두는 것이 좋아요.');
        answer = aName + ' 카드를 한 번 누르세요 — 노란 테두리로 강조된 카드입니다.';
        state.hint = { cards: [{ z: a.z, p: a.p }], final: false };
      } else {
        where = aPos + ' ' + aName + MD.josa(aName, '과') + ' ' + (b.z === 'py' ? (ROW_OF[b.p] + 1) + '번째 줄 ' + (COL_OF[b.p] + 1) + '번째 카드 ' : '') + bName + MD.josa(bName, '을') + ' 보세요 — 합이 13이에요.';
        var ex = (a.z === 'py' && exposesAfter(a.p)) || (b.z === 'py' && exposesAfter(b.p));
        why = a.card.r + ' + ' + b.card.r + ' = 13이라 두 장을 함께 없앨 수 있어요.' + (ex ? ' 두 장을 없애면 위에 가려져 있던 카드가 새로 열려 다음 짝을 찾기 쉬워져요.' : ' 피라미드 카드는 아래 두 칸이 비어야 열리니, 열린 카드부터 차근차근 정리해요.');
        answer = aName + ' 카드를 누르고 이어서 ' + bName + ' 카드를 누르세요 — 두 카드 모두 노란 테두리로 강조됩니다.';
        state.hint = { cards: [{ z: a.z, p: a.p }, { z: b.z, p: b.p }], final: false };
      }
    } else if (h.kind === 'draw') {
      where = '덱(스톡)을 보세요 — 아직 뽑지 않은 카드가 ' + state.stock.length + '장 남아 있어요.';
      why = '지금 열린 카드 중에는 합이 13이 되는 짝이 없어요. 덱에서 카드를 뽑아 버린 카드 더미 맨 위 카드를 새로 만들면 피라미드 카드와 짝지을 수 있어요.';
      answer = '덱(또는 빈 덱 자리)을 한 번 누르세요 — 노란 테두리로 강조된 덱에서 카드 한 장을 뽑습니다.';
      state.hint = { cards: [{ z: 'stock' }], final: false };
    } else {
      where = '빈 덱 자리를 보세요 — 버린 카드 더미 ' + state.waste.length + '장을 뒤집어 다시 덱으로 돌릴 수 있어요.';
      why = '덱이 비었고 지금 열린 카드 중에도 짝이 없어요. 재활용은 ' + (state.recycleLimit - state.recycles) + '회 남아 있으니, 버린 카드를 다시 덱으로 돌려 카드를 새로 뽑으며 짝을 찾아요.';
      answer = '빈 덱 자리를 한 번 누르세요 — 노란 테두리로 강조된 곳에서 카드 더미를 뒤집습니다.';
      state.hint = { cards: [{ z: 'stock' }], final: false };
    }
    MD.sound('select');
    render();
    setMsg('힌트 1단계 · ' + where);
    MD.hintFlow({
      where: where, why: why, answer: answer,
      onStep: function (step) {
        if (!state || state.over || state.won) return;
        if (state.hint) state.hint = { cards: state.hint.cards, final: step >= 2 };
        render();
        if (step === 0) setMsg('힌트 1단계 · ' + where);
        else if (step === 1) setMsg('힌트 2단계 · ' + why);
        else setMsg('힌트 3단계 · ' + answer);
      },
      onClose: function () { if (state && !state.over && !state.won) { state.hint = null; render(); } }
    });
  }

  // -----------------------------------------------------------------------
  // 7) 렌더링
  // -----------------------------------------------------------------------
  function isHintCard(z, p) {
    if (!state.hint || !state.hint.cards) return false;
    for (var i = 0; i < state.hint.cards.length; i++) {
      var c = state.hint.cards[i];
      if (c.z === z && (z !== 'py' || c.p === p)) return true;
    }
    return false;
  }
  function buildCardEl(card, opts) {
    var el = MD.createCardEl(card, true);
    if (opts && opts.cls) el.classList.add(opts.cls);
    return el;
  }

  function renderTop() {
    if (!topRow) return;
    var land = MD.landscapeCompact && MD.landscapeCompact();
    topRow.innerHTML = '';
    if (sideLeft) sideLeft.innerHTML = '';
    var host = (land && sideLeft) ? sideLeft : topRow;
    var stockEl = document.createElement('div');
    stockEl.className = 'py-stock stock-pile' + (state.stock.length ? '' : ' empty');
    stockEl.dataset.z = 'stock';
    stockEl.setAttribute('role', 'button');
    stockEl.setAttribute('aria-label', '덱 — 카드 뽑기 (' + state.stock.length + '장 남음, 재활용 ' + state.recycles + ' / ' + state.recycleLimit + '회)');
    if (state.stock.length) {
      stockEl.appendChild(MD.createCardEl({ r: 1, s: 0 }, false));
      var sb = document.createElement('span'); sb.className = 'stock-badge'; sb.textContent = String(state.stock.length); stockEl.appendChild(sb);
    } else {
      var se = document.createElement('span'); se.className = 'stock-empty';
      se.innerHTML = MD.icon('refresh', 18) + '<small class="py-rec-left">재활용 ' + Math.max(0, state.recycleLimit - state.recycles) + '회 남음</small>';
      stockEl.appendChild(se);
    }
    if (isHintCard('stock', 0)) stockEl.classList.add('hint-to', 'py-hint-card');
    host.appendChild(stockEl);

    var wasteEl = document.createElement('div');
    wasteEl.className = 'py-waste waste-pile';
    wasteEl.dataset.z = 'waste';
    wasteEl.setAttribute('role', 'button');
    wasteEl.setAttribute('aria-label', '버린 카드 더미' + (state.waste.length ? ' — 맨 위 ' + cardNameOf(state.waste[state.waste.length - 1]) : ' (비어 있음)'));
    var wl = state.waste.length;
    if (wl) {
      var showN = Math.min(3, wl);
      for (var i = wl - showN; i < wl; i++) {
        var wel = MD.createCardEl(state.waste[i], true);
        wel.style.left = ((i - (wl - showN)) * Math.round(lastCw * 0.22)) + 'px';
        wel.style.zIndex = String(i + 1);
        if (i === wl - 1) {
          if (state.sel && state.sel.z === 'w') wel.classList.add('selected');
          if (isHintCard('w', 0)) wel.classList.add('hint-from');
        }
        wasteEl.appendChild(wel);
      }
    } else {
      var we = document.createElement('span'); we.className = 'waste-empty';
      we.innerHTML = MD.icon('draw', 18);
      wasteEl.appendChild(we);
    }
    host.appendChild(wasteEl);
    if (!land) {
      var sp = document.createElement('div'); sp.className = 'top-spacer'; topRow.appendChild(sp);
      var info = document.createElement('div'); info.className = 'py-deck-info';
      info.innerHTML = '<span class="stat-pill tb-core" title="쓴 횟수 / 전체 재활용 횟수">재활용 <b id="pyRecycle">' + state.recycles + ' / ' + state.recycleLimit + '</b>회</span>';
      info.style.position = 'static';
      topRow.appendChild(info);
    }
    if (MD.mountLandscapeChips) MD.mountLandscapeChips(land ? host : null);
  }
  function cardNameOf(c) { return MD.cardName(c); }
  // 20261226b · 조사 맞춤용 카드 이름 (무늬 이름 + 숫자: '하트 7' → '하트 7을', '하트 A' → '하트 A를')
  function pyKo(c) { return MD.SUITS[c.s].name + ' ' + MD.RANK[c.r]; }
  // 20261226b · 남은 카드 = 피라미드 + 덱 + 버린 카드 더미 (도구막대·막힘 안내·장면 메모에서 같은 기준)
  function totalLeft() { return state.pyramid.filter(Boolean).length + state.stock.length + state.waste.length; }

  function renderPyramid() {
    if (!pyEl) return;
    var prev = {};
    Array.prototype.forEach.call(pyEl.querySelectorAll('.py-card'), function (el) { prev[el.dataset.p] = el.getBoundingClientRect(); });
    var cw = lastCw, ch = lastCh, xs = lastXs, ys = lastYs;
    var pw = 6 * xs + cw;
    pyEl.style.width = pw + 'px';
    pyEl.style.height = (6 * ys + ch) + 'px';
    var html = '';
    for (var p = 0; p < 28; p++) {
      var r = ROW_OF[p], c = COL_OF[p];
      var x = (pw - (r * xs + cw)) / 2 + c * xs;
      var y = r * ys;
      var card = state.pyramid[p];
      var cls = 'py-card';
      if (!card) cls += ' py-empty';
      if (card && isOpen(p)) cls += ' py-open';
      if (state.sel && state.sel.z === 'py' && state.sel.p === p) cls += ' selected';
      if (isHintCard('py', p)) cls += ' hint-from py-hint-card';
      if (card && state.justRemoved && state.justRemoved.indexOf(p) !== -1) cls += ' py-vanish';
      if (state.justOpened && state.justOpened.indexOf(p) !== -1) cls += ' py-newly-open';
      var label = card ? cardNameOf(card) + (isOpen(p) ? ' — 열린 카드' : ' — 가려진 카드') : '빈 자리';
      html += '<div class="' + cls + '" data-p="' + p + '" data-r="' + r + '" data-c="' + c + '" style="left:' + x.toFixed(1) + 'px;top:' + (y.toFixed(1)) + 'px;z-index:' + (r + 1) + '">';
      if (card) {
        html += '<div class="playing-card ' + suitClass(card) + (MD.isRed(card.s) ? ' red' : '') + '" role="button" tabindex="' + (isOpen(p) ? '0' : '-1') + '" aria-label="' + label + '" data-card="' + card.r + '-' + card.s + '"></div>';
      } else {
        html += '<div class="py-slot" aria-hidden="true"></div>';
      }
      html += '</div>';
    }
    pyEl.innerHTML = html;
    // 실제 카드 그림은 MD.createCardEl 로 채웁니다(자체 벡터 아트·접근성 라벨 유지).
    Array.prototype.forEach.call(pyEl.querySelectorAll('.py-card'), function (el) {
      var p = +el.dataset.p, card = state.pyramid[p];
      if (!card) return;
      var ph = el.querySelector('.playing-card');
      var real = MD.createCardEl(card, true);
      real.setAttribute('role', 'button');
      real.setAttribute('tabindex', isOpen(p) ? '0' : '-1');
      real.setAttribute('aria-label', cardNameOf(card) + (isOpen(p) ? ' — 열린 카드' : ' — 가려진 카드'));
      if (state.sel && state.sel.z === 'py' && state.sel.p === p) real.classList.add('selected');
      if (isHintCard('py', p)) real.classList.add('hint-from');
      if (!isOpen(p)) real.classList.add('py-covered');
      if (state.justOpened && state.justOpened.indexOf(p) !== -1) real.classList.add('py-pop');
      real.dataset.z = 'py'; real.dataset.p = String(p);
      el.replaceChild(real, ph);
    });
  }
  function suitClass(card) { return ['suit-s', 'suit-h', 'suit-d', 'suit-c'][card.s]; }

  function updateStats() {
    if (!state) return;
    var st = MD.getStats().pyramid || { wins: 0, streak: 0, bestTime: null };
    if (elMode) elMode.textContent = modeLabel(state);
    if (elGame) elGame.textContent = state.daily ? MD.dailyTag(state.dailyKey) : ('게임 #' + state.seed);
    if (elLeft) elLeft.textContent = String(totalLeft());
    if (elMoves) elMoves.textContent = String(state.moves);
    if (elTime) elTime.textContent = MD.fmtTime(getElapsed());
    if (elWins) elWins.textContent = (st.wins || 0) + '승 · 연승 ' + (st.streak || 0);
    if (btnUndo) btnUndo.disabled = !history.length || state.over || state.won;
    if (btnRec2) btnRec2.setAttribute('aria-pressed', recyclePref === 2 ? 'true' : 'false');
    if (btnRec5) btnRec5.setAttribute('aria-pressed', recyclePref === 5 ? 'true' : 'false');
    if (btnDaily) btnDaily.setAttribute('aria-pressed', state.daily ? 'true' : 'false');
  }
  function render() {
    if (!state) return;
    renderTop();
    renderPyramid();
    updateStats();
  }

  // -----------------------------------------------------------------------
  // 8) 레이아웃 — 데스크톱·세로·가로 몰입 뷰
  // -----------------------------------------------------------------------
  var lastCw = 60, lastCh = 84, lastXs = 44, lastYs = 52;
  function layout() {
    if (!state) return;
    var land = MD.landscapeCompact && MD.landscapeCompact();
    var vw = window.innerWidth || document.documentElement.clientWidth || 390;
    if (window.screen && window.screen.width && window.screen.width < vw) vw = window.screen.width;
    var vh = window.innerHeight || document.documentElement.clientHeight || 800;
    var cw, ch, xsRatio = 0.76, ysRatio = 0.60;
    if (land) {
      var padL = 6;
      var sideWGuess = 0;
      // 가로: 왼쪽에 덱·버린 카드 더미(+미니 칩), 오른쪽에 피라미드. 높이에 맞춰 카드 크기를 정합니다.
      cw = Math.floor((vh - padL * 2) / (1.2 * (1 + 6 * ysRatio)));
      cw = Math.max(26, Math.min(cw, 86));
      var sideW = Math.round(cw * 1.9) + 6;
      var maxByW = Math.floor((vw - padL * 2 - sideW - (cw * 0.22 + 14)) / (1 + 6 * xsRatio));
      if (maxByW < cw) cw = Math.max(24, maxByW);
      ch = Math.round(cw * 1.2);
    } else {
      var host = board.parentElement;
      var bw = (host && host.clientWidth) || board.clientWidth || 360;
      var mobile = bw <= 720;
      var availW = Math.min(bw, mobile ? bw : 720) - (mobile ? 8 : 36);
      cw = Math.floor(availW / (1 + 6 * xsRatio));
      cw = Math.min(cw, mobile ? 72 : (MD.bigBoardOn ? (MD.bigBoardOn() ? 110 : 98) : 98));
      // 화면 높이에 맞춰 너무 크지 않게 조정(세로에서 아래 내용이 크게 밀리지 않도록)
      var top = 0;
      try { top = board.getBoundingClientRect().top + (window.pageYOffset || 0); } catch (e) { top = 0; }
      var reserve = mobile ? 150 : 110;
      var availH = Math.max(260, vh - Math.min(top, vh * 0.45) - reserve);
      var fit = Math.floor(availH / (1.4 * (1 + 6 * ysRatio) + 1.35));
      if (fit > 20 && fit < cw) cw = fit;
      cw = Math.max(mobile ? 34 : 46, cw);
      ch = Math.round(cw * 1.4);
    }
    lastCw = cw; lastCh = ch;
    lastXs = Math.round(cw * xsRatio * 100) / 100;
    lastYs = Math.round(ch * ysRatio * 100) / 100;
    var pw = 6 * lastXs + cw;
    board.style.setProperty('--cw', cw + 'px');
    board.style.setProperty('--ch', ch + 'px');
    board.style.setProperty('--py-xs', lastXs + 'px');
    board.style.setProperty('--py-ys', lastYs + 'px');
    if (land) {
      var sideW2 = Math.round(cw * 1.9) + 6;
      inner.style.width = (pw + sideW2 + 12 + 8) + 'px';
      if (sideLeft) sideLeft.style.width = sideW2 + 'px';
      board.style.height = (vh) + 'px';
    } else {
      var topRowH = ch + 10;
      var totalH = topRowH + pw * 0 + (6 * lastYs + ch) + 28;
      inner.style.width = Math.max(pw, Math.min(7 * cw, (board.parentElement ? board.parentElement.clientWidth : pw))) + 'px';
      board.style.height = totalH + 'px';
    }
  }
  var resizeTimer = 0;
  window.addEventListener('resize', function () {
    if (resizeTimer) clearTimeout(resizeTimer);
    resizeTimer = setTimeout(function () { resizeTimer = 0; layout(); render(); }, 60);
  });
  window.MD_LAYOUT_REFRESH = function () { try { layout(); render(); } catch (e) { /* noop */ } };

  // -----------------------------------------------------------------------
  // 9) 입력 — 클릭 · 키보드
  // -----------------------------------------------------------------------
  pyEl.addEventListener('click', function (e) {
    var t = e.target && e.target.closest ? e.target.closest('.py-card') : null;
    if (!t) return;
    clickPy(+t.dataset.p);
  });
  if (topRow) topRow.addEventListener('click', function (e) {
    var st = e.target && e.target.closest ? e.target.closest('.py-stock') : null;
    if (st) { drawCard(); return; }
    var ws = e.target && e.target.closest ? e.target.closest('.py-waste') : null;
    if (ws) { if (state.waste.length) clickWaste(); else drawCard(); }
  });
  if (sideLeft) sideLeft.addEventListener('click', function (e) {
    var st = e.target && e.target.closest ? e.target.closest('.py-stock') : null;
    if (st) { drawCard(); return; }
    var ws = e.target && e.target.closest ? e.target.closest('.py-waste') : null;
    if (ws) { if (state.waste.length) clickWaste(); else drawCard(); }
  });

  if (btnNew) btnNew.addEventListener('click', function () {
    if (MD.isEnded && MD.isEnded()) { newGame({ recycleLimit: recyclePref }); return; }
    newGame({ recycleLimit: recyclePref });
  });
  if (btnUndo) btnUndo.addEventListener('click', undo);
  if (btnHint) btnHint.addEventListener('click', showHint);
  if (btnDaily) btnDaily.addEventListener('click', function () { startDaily(MD.dateKey()); });
  if (btnCal) btnCal.addEventListener('click', function () { MD.openDailyCal('pyramid'); });
  if (btnRec2) btnRec2.addEventListener('click', function () { setRecycle(2); });
  if (btnRec5) btnRec5.addEventListener('click', function () { setRecycle(5); });
  function setRecycle(n) {
    recyclePref = n;
    MD.set(PREFS_KEY, n);
    if (MD.toast) MD.toast('덱 재활용 ' + n + '회 — 같은 판에서 ' + n + '회까지 카드 더미를 되돌릴 수 있습니다.');
    if (state && !state.over && !state.won) { state.recycleLimit = n; render(); persistSave(); }
  }
  MD.setRestartGuard(function () { return (state && !state.over && !state.won && state.moves >= 3) ? state.moves : 0; });

  if (btnSeed && seedInput) btnSeed.addEventListener('click', function () {
    var v = parseInt(seedInput.value, 10);
    if (!isFinite(v) || v < 1 || v > 1000000) { MD.toast('게임 번호는 1~1,000,000 사이의 숫자로 넣어 주세요.'); return; }
    newGame({ seed: v, recycleLimit: recyclePref });
    MD.toast('게임 #' + v + ' — 같은 번호는 항상 같은 카드 배치가 나옵니다.');
    seedInput.value = '';
  });

  MD.bindSoundToggle(document.getElementById('btn-sound'));

  document.addEventListener('keydown', function (e) {
    if (!state) return;
    if (e.target && /INPUT|TEXTAREA|SELECT/.test(e.target.tagName)) return;
    if ((e.ctrlKey || e.metaKey) && e.key && e.key.toLowerCase() === 'z') { e.preventDefault(); undo(); return; }
    if (e.ctrlKey || e.metaKey || e.altKey) return;
    if (e.key === ' ') { e.preventDefault(); drawCard(); return; }
    if (e.key === 'Escape') { state.sel = null; state.hint = null; if (MD.cancelHintFlow) MD.cancelHintFlow(); render(); }
  });

  MD.setChallengeHooks && MD.setChallengeHooks({
    freeze: function () {
      if (!state || state.over || state.won) return false;
      stopTimer(); state.over = true; state.sel = null; state.hint = null;
      if (MD.cancelHintFlow && MD.hintStep && MD.hintStep() > 0) MD.cancelHintFlow();
      clearSave(); render();
      return true;
    },
    onNew: function () { newGame({ recycleLimit: recyclePref }); },
    onReplay: function () { if (state) replaySame(state); }
  });

  // -----------------------------------------------------------------------
  // 10) 시작: 장면 → 공유 → 이어하기 → 날짜 → 자동 저장 복원 → 새 게임
  // -----------------------------------------------------------------------
  var didInit = false;
  var initScene = MD.takeSceneFromQuery('pyramid');
  if (initScene && restoreFromSave(initScene.state)) {
    setMsg('📌 저장한 장면을 불러왔습니다 — 이어서 짝을 찾아보세요.');
    didInit = true;
  }
  var initShare = MD.shareQuery();
  if (!didInit && initShare.has) {
    if (initShare.mode === 'daily' || initShare.daily) startDaily(initShare.daily || MD.dateKey(), {});
    else newGame({ seed: initShare.seed, recycleLimit: /5/.test(String(initShare.mode || '')) ? 5 : recyclePref });
    MD.toast('🔗 공유된 판으로 시작했습니다 — 같은 카드 배치에 도전해 보세요.');
    didInit = true;
  }
  if (!didInit && MD.qStr('resume') === '1') {
    var svR = MD.get(SAVE_KEY, null);
    if (svR && restoreFromSave(svR)) {
      MD.toast('↩ 하던 판을 이어서 엽니다 — ' + (progressInfo() ? progressInfo().note : ''));
      didInit = true;
    }
  }
  if (!didInit) {
    var initDaily = MD.dailyFromQuery();
    if (initDaily) {
      startDaily(initDaily, {});
      if (initDaily !== MD.dateKey()) MD.toast('📅 ' + MD.dateLabel(initDaily) + ' 도전 — 그날의 공용 배치를 불러왔습니다.');
      didInit = true;
    }
  }
  if (!didInit) {
    var saved = MD.get(SAVE_KEY, null);
    if (saved && restoreFromSave(saved)) {
      setMsg('이어서 하기 — 자동 저장해 둔 판을 불러왔습니다. (이동 ' + state.moves + '수 · 남은 카드 ' +
        (state.pyramid.filter(Boolean).length + state.stock.length + state.waste.length) + '장)');
      MD.toast('↩ 저장해 둔 판을 이어서 엽니다.');
    } else {
      newGame({ recycleLimit: recyclePref });
    }
  }

  MD.setSceneProvider(function () {
    if (!state || state.over || state.won) return null;
    return { game: 'pyramid', title: '피라미드 솔리테어', note: modeLabel(state) + ' · 이동 ' + state.moves + '수 · ' + MD.fmtTime(getElapsed()), state: serializeSave() };
  });
  var shareInfoFn = function () {
    if (!state) return null;
    return {
      game: 'pyramid', gameName: '피라미드 솔리테어', seed: state.seed,
      mode: state.daily ? 'daily' : ('standard-r' + state.recycleLimit), modeLabel: modeLabel(state),
      daily: !!state.daily, dateKey: state.dailyKey || undefined
    };
  };
  MD.setShareInfo(shareInfoFn);
  window.addEventListener('pagehide', function () { if (state && !state.over && !state.won) persistSave(); });
  document.addEventListener('visibilitychange', function () { if (document.hidden && state && !state.over && !state.won) persistSave(); });
  window.addEventListener('pageshow', function () { if (state) render(); });

  // =====================================================================
  // 배우기 — 피라미드 솔리테어 실전 인터랙티브 튜토리얼
  //  고정된 작은 배치에서 K 없애기 → 합 13 짝 없애기 → 가려진 카드 열기 → 덱 뽑기
  // =====================================================================
  function tutCard(r, s) { return { r: r, s: s }; }
  function tutBuildState() {
    // 맨 아래줄 7장은 모두 열려 있고, 그중 ♥K·♠6·♥7을 없애면 바로 위 5번째 줄의 A♣이 열립니다.
    //  row5: A♣, (나머지 빈칸)
    //  row6: K♥, ♠6, ♥7, Q♣, 9♣, 10♠, J♦
    var pyr = new Array(28).fill(null);
    pyr[ROW_START[5] + 0] = tutCard(1, 3);
    pyr[ROW_START[6] + 0] = tutCard(13, 1);
    pyr[ROW_START[6] + 1] = tutCard(6, 0);
    pyr[ROW_START[6] + 2] = tutCard(7, 1);
    pyr[ROW_START[6] + 3] = tutCard(12, 3);
    pyr[ROW_START[6] + 4] = tutCard(9, 3);
    pyr[ROW_START[6] + 5] = tutCard(10, 0);
    pyr[ROW_START[6] + 6] = tutCard(11, 2);
    return {
      mode: 'standard', daily: false, dailyKey: null, seed: 0, recycleLimit: 3, recycles: 0,
      pyramid: pyr, stock: [tutCard(6, 3), tutCard(12, 0)], waste: [],
      moves: 0, elapsed: 0, _t0: null, over: false, won: false, sel: null, hint: null,
      justRemoved: [], justOpened: [], tut: true
    };
  }
  function tutCardEl(p) { return pyEl.querySelector('.py-card[data-p="' + p + '"] .playing-card'); }
  function tutStockEl() { return document.querySelector('.py-stock'); }
  var tutSaved = null;
  function tutEnter() {
    if (vanishTimer) { clearTimeout(vanishTimer); vanishTimer = 0; }
    if (MD.hideHintBubble) MD.hideHintBubble();
    if (MD.hideOverlay) MD.hideOverlay(overlay);
    tutSaved = { state: state, history: history.slice() };
    state = tutBuildState();
    history = [];
    layout(); render();
    setMsg('배우기 — 반짝이는 카드를 차례로 눌러 보세요.');
  }
  function tutExit() {
    if (vanishTimer) { clearTimeout(vanishTimer); vanishTimer = 0; }
    if (tutSaved) { state = tutSaved.state; history = tutSaved.history; tutSaved = null; }
    if (overlay) MD.hideOverlay(overlay);
    layout(); render();
  }
  function tutRestart() {
    state = tutBuildState(); history = [];
    layout(); render();
    setMsg('배우기 — 반짝이는 카드를 차례로 눌러 보세요.');
  }
  function tutPlayReal() { newGame({ recycleLimit: recyclePref }); }
  var tutSteps = [
    {
      tag: '탭하기',
      what: '맨 아래줄 왼쪽 끝의 ♥K를 누르세요. K는 한 장만으로 바로 없어져요.',
      why: 'K는 숫자가 13이라 짝 없이 혼자 없앨 수 있어요. 맨 아래줄 카드는 처음부터 모두 열려 있어요.',
      targetLabel: '♥K 카드',
      targets: function () { return tutCardEl(ROW_START[6] + 0); },
      allow: function (el) { return !!(el && el.closest && el.closest('.py-card[data-p="' + (ROW_START[6] + 0) + '"]')); },
      done: function () { return !state.pyramid[ROW_START[6] + 0]; },
      wrong: function () { return '지금은 반짝이는 맨 아래줄 왼쪽 끝의 ♥K 카드를 누르세요.'; }
    },
    {
      tag: '짝 맞추기',
      what: '♠6을 누르고 이어서 ♥7을 누르세요. 두 장을 합하면 13이 돼요.',
      why: '합이 13이 되는 두 장은 짝이 돼 함께 사라져요. 6 + 7 = 13이에요. 두 장 모두 아래 두 칸이 비어 있어 열려 있어요.',
      targetLabel: '♠6 → ♥7',
      phase: function () { var p6 = ROW_START[6] + 1; return !!(state.sel && state.sel.z === 'py' && state.sel.p === p6) ? 2 : 1; },
      pointer: function () { var p6 = ROW_START[6] + 1; return !!(state.sel && state.sel.z === 'py' && state.sel.p === p6) ? '② 짝 카드(♥7)를 누르세요' : '① ♠6 카드를 누르세요'; },
      targets: function () {
        var p6 = ROW_START[6] + 1, p7 = ROW_START[6] + 2;
        var sel6 = !!(state.sel && state.sel.z === 'py' && state.sel.p === p6);
        return (state.pyramid[p6] && !sel6) ? tutCardEl(p6) : tutCardEl(p7);
      },
      allow: function (el) {
        if (!el || !el.closest) return false;
        var p6 = ROW_START[6] + 1, p7 = ROW_START[6] + 2;
        var sel6 = !!(state.sel && state.sel.z === 'py' && state.sel.p === p6);
        if (state.pyramid[p6] && !sel6) return !!el.closest('.py-card[data-p="' + p6 + '"]');
        return !!el.closest('.py-card[data-p="' + p7 + '"]');
      },
      done: function () { return !state.pyramid[ROW_START[6] + 1] && !state.pyramid[ROW_START[6] + 2]; },
      wrong: function () { var p6 = ROW_START[6] + 1; var sel6 = !!(state.sel && state.sel.z === 'py' && state.sel.p === p6); return (state.pyramid[p6] && !sel6) ? '먼저 반짝이는 ♠6 카드를 누르세요.' : '이제 반짝이는 ♥7 카드를 누르세요.'; }
    },
    {
      tag: '열린 카드 고르기',
      what: '이제 가려져 있던 A♣이 열렸어요. 반짝이는 A♣을 누르세요.',
      why: '카드는 바로 아래 두 칸이 모두 비어야 열려요. 방금 ♠6과 ♥7을 없앴더니 그 위에 있던 A♣이 열려 고를 수 있게 됐어요.',
      targetLabel: 'A♣ 카드',
      targets: function () { return tutCardEl(ROW_START[5] + 0); },
      allow: function (el) { return !!(el && el.closest && el.closest('.py-card[data-p="' + (ROW_START[5] + 0) + '"]')); },
      done: function () { return state.sel && state.sel.z === 'py' && state.sel.p === ROW_START[5] + 0; },
      wrong: function () { return '반짝이는 A♣ 카드를 누르세요. 오른쪽 아래에 합이 13이 되는 Q♣이 있어요.'; }
    },
    {
      tag: '짝 맞추기',
      what: '같은 줄 오른쪽의 Q♣을 누르세요. A(1) + Q(12) = 13이라 A♣과 함께 없어져요.',
      why: 'Q는 12, A는 1이라 합이 13이에요. 덱에서 뽑은 카드(버린 더미 맨 위)와도 짝을 지을 수 있으니, 열린 카드와 덱을 함께 살펴보는 게 요령이에요.',
      targetLabel: 'Q♣ 카드',
      targets: function () { return tutCardEl(ROW_START[6] + 3); },
      allow: function (el) { return !!(el && el.closest && el.closest('.py-card[data-p="' + (ROW_START[6] + 3) + '"]')); },
      done: function () { return !state.pyramid[ROW_START[5] + 0] && !state.pyramid[ROW_START[6] + 3]; },
      wrong: function () { return '반짝이는 Q♣ 카드를 눌러 A♣과 함께 없애세요.'; }
    },
    {
      tag: '카드 뽑기',
      what: '열린 카드 중에 합이 13인 짝이 없으면 덱을 누르세요. 덱을 누르면 카드를 한 장 뽑아요.',
      why: '뽑은 카드는 버린 더미 맨 위에 놓이고, 열린 카드와 합이 13이면 짝을 지을 수 있어요. 덱이 비면 버린 더미를 뒤집어 다시 돌릴 수 있어요.',
      targetLabel: '덱',
      targets: function () { return tutStockEl(); },
      allow: function (el) { return !!(el && el.closest && el.closest('.py-stock')); },
      done: function () { return state.waste.length >= 1 && state.stock.length === 1; },
      wrong: function () { return '반짝이는 덱을 눌러 카드를 한 장 뽑으세요.'; }
    },
    { final: true, doneText: 'K 한 장 없애기, 합이 13인 두 장 없애기, 가려진 카드 열기, 덱에서 카드 뽑기까지 해 봤어요. 이제 실전 한 판을 시작해 보세요!' }
  ];
  MD.tutorial.register({
    game: 'pyramid', steps: tutSteps,
    mount: function () { return board; },
    enter: tutEnter, exit: tutExit, restart: tutRestart, playReal: tutPlayReal
  });
  var btnLearn = document.getElementById('btn-learn');
  if (btnLearn) btnLearn.addEventListener('click', function () { MD.tutorial.toggle(); });

  setInterval(function () { if (state && !state.over && !state.won && state._t0 && elTime) elTime.textContent = MD.fmtTime(getElapsed()); }, 500);

  // 검증용 훅 (?test=1 일 때만)
  if (/[?&]test=1\b/.test(window.location.search)) {
    window.__mdTest = {
      state: function () { return state; },
      newGame: function (o) { newGame(o || {}); },
      startDaily: function (dk) { startDaily(dk, {}); },
      clickPy: function (p) { return clickPy(p); },
      clickWaste: function () { return clickWaste(); },
      draw: function () { return drawCard(); },
      undo: function () { return undo(); },
      showHint: showHint,
      computeHint: computeHint,
      hintInfo: function () { return state && state.hint ? { cards: state.hint.cards.slice(), final: !!state.hint.final } : null; },
      win: function () { win(); },
      stuck: function () { stuck(); },
      openCards: function () { return openCards().map(function (o) { return { z: o.z, p: o.p, r: o.card.r, s: o.card.s }; }); },
      moves: function () { return findMoves().map(function (m) { return { type: m.type, a: m.a.z === 'py' ? m.a.p : 'w', b: m.b ? (m.b.z === 'py' ? m.b.p : 'w') : null }; }); },
      isOpen: isOpen,
      saved: function () { return MD.get(SAVE_KEY, null); },
      sceneState: function () { return serializeSave(); },
      restoreSave: function (sv) { return restoreFromSave(sv); },
      shareInfo: function () { return shareInfoFn(); },
      replaySame: function () { replaySame(state); },
      cardEl: function (p) { return !!tutCardEl(p); },
      layoutInfo: function () { return { cw: lastCw, ch: lastCh, xs: lastXs, ys: lastYs }; }
    };
  }
})();
