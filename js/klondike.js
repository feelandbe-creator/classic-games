// =========================================================================
// MindDeck — 클론다이크 솔리테어 (Klondike Solitaire)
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
  var sel = null;
  var hint = null;
  var lastTap = null;
  var autoTimer = null;
  var autoSeq = 0;
  var lastCw = 0, lastCh = 0, lastFanUp = 0, lastFanDown = 0;
  var suppressFlip = false;
  var drawPref = MD.get('klondike:draw', 1) === 3 ? 3 : 1;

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
  function klWinningDeal(seed, drawMode) {
    var last = null;
    for (var att = 0; att < 40; att++) {
      var g = klGen(seed, drawMode, att);
      if (!g) continue;
      if (klVerify(g, drawMode)) {
        var tab = g.tab.map(function (col) {
          return col.map(function (code, idx) {
            var r = klCodeRank(code), s = klCodeSuit(code);
            return { id: r + '-' + s, r: r, s: s, faceUp: idx === col.length - 1 };
          });
        });
        var st = g.stock.map(function (code) { var r = klCodeRank(code), s = klCodeSuit(code); return { id: r + '-' + s, r: r, s: s, faceUp: false }; });
        return { tab: tab, stock: st, verified: true };
      }
    }
    // 안전망(거의 도달하지 않음): 기본 셔플 배치
    var rng = MD.mulberry32(Math.imul(seed, 2654435761) >>> 0);
    var deck = MD.shuffle(MD.makeDeck(1), rng);
    var tab2 = [];
    for (var c = 0; c < 7; c++) tab2.push([]);
    for (var c3 = 0; c3 < 7; c3++) {
      for (var k = 0; k <= c3; k++) { var card = deck.pop(); card.faceUp = (k === c3); tab2[c3].push(card); }
    }
    for (var i2 = 0; i2 < deck.length; i2++) deck[i2].faceUp = false;
    return { tab: tab2, stock: deck, verified: false };
  }

  function deal(seed, isDaily) {
    stopAuto();
    MD.stopCelebrate();
    if (state && state.moves > 0 && !state.won) MD.resetStreak('klondike');
    // 100% 풀리는 판 보장: 역산 생성 + 해법 검증을 통과한 판을 기본으로 출제합니다.
    var wd = klWinningDeal(seed, drawPref);
    var tab = wd.tab;
    state = {
      seed: seed, daily: !!isDaily, dealVerified: !!(wd && wd.verified), drawMode: drawPref, stock: wd.stock, waste: [],
      found: [0, 0, 0, 0], tab: tab, moves: 0, elapsed: 0, won: false, _t0: null
    };
    history = []; sel = null; hint = null; lastTap = null;
    MD.clearEnded();
    MD.hideOverlay(overlay);
    suppressFlip = true;
    render();
    suppressFlip = false;
    MD.sound('deal');
    setDefaultMsg(); stats();
    if (seedInput) seedInput.value = String(seed);
    syncDrawButtons();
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
    if (dst.z === 'b') {
      if (cards.length !== 1 || !canFound(cards[0])) return false;
    } else if (dst.z === 't') {
      if (!canDropOnCol(cards[0], state.tab[dst.c])) return false;
    } else return false;

    history.push(snapshot());
    if (src.z === 'waste') state.waste.pop();
    else state.tab[src.c].splice(src.i);
    if (dst.z === 'b') state.found[cards[0].s] = cards[0].r;
    else state.tab[dst.c].push.apply(state.tab[dst.c], cards);
    if (src.z === 't') flipExposed(state.tab[src.c]);

    state.moves++; startTimer(); sel = null; hint = null; lastTap = null;
    MD.sound('place');
    if (state.found[0] === 13 && state.found[1] === 13 && state.found[2] === 13 && state.found[3] === 13) win();
    else { render(); setDefaultMsg(); maybeAuto(); }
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
    if (state.stock.length) {
      var n = Math.min(state.drawMode, state.stock.length);
      for (var i = 0; i < n; i++) {
        var c = state.stock.pop();
        c.faceUp = true;
        state.waste.push(c);
      }
      setMsg(state.drawMode === 3 ? '덱에서 ' + n + '장을 뽑았습니다.' : '덱에서 1장을 뽑았습니다.');
    } else {
      state.stock = state.waste.slice().reverse();
      state.stock.forEach(function (c) { c.faceUp = false; });
      state.waste = [];
      setMsg('버린 카드를 뒤집어 덱으로 되돌렸습니다.');
    }
    startTimer(); state.moves++; sel = null; hint = null;
    MD.sound('draw');
    render(); stats();
  }

  function undo() {
    stopAuto();
    if (!history.length) { MD.toast('되돌릴 수 있는 이동이 없습니다.'); return; }
    restore(history.pop());
    sel = null; hint = null;
    MD.hideOverlay(overlay);
    MD.sound('undo');
    render(); setDefaultMsg(); stats();
  }

  // ---------- 자동 이동(더블클릭 · 원탭) ----------
  // 우선순위: 1) 파운데이션 → 2) 이어 붙일 수 있는 타블로 열 → 3) 빈 타블로 열(킹만)
  function bestAutoDest(src) {
    var cards = sourceCards(src);
    if (!cards.length) return null;
    var card = cards[0];
    if (src.z === 't' && !isValidSeq(state.tab[src.c], src.i)) return null;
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
    function consider(src, dst, score, text) {
      if (!best || score > best.score) best = { src: src, dst: dst, score: score, text: text };
    }
    // 1) 파운데이션
    if (state.waste.length) {
      var wc = state.waste[state.waste.length - 1];
      if (canFound(wc)) consider({ z: 'waste' }, { z: 'b', s: wc.s }, 200 - wc.r, ko(wc) + ' 카드를 홈(파운데이션)으로 바로 올릴 수 있어요.');
    }
    for (var c = 0; c < 7; c++) {
      var col = state.tab[c];
      if (col.length && col[col.length - 1].faceUp) {
        var top = col[col.length - 1];
        if (canFound(top)) consider({ z: 't', c: c, i: col.length - 1 }, { z: 'b', s: top.s }, 200 - top.r, ko(top) + ' 카드를 홈(파운데이션)으로 바로 올릴 수 있어요.');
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
            ? '버린 카드 더미의 ' + ko(wc2) + '를 ' + (d + 1) + '번째 줄 ' + ko(dtop) + ' 위로 올려 줄을 길게 이어요.'
            : '빈 열에는 K만 놓을 수 있어요 — 버린 카드 더미의 ' + ko(wc2) + '로 빈 열을 채워 보세요.';
          consider({ z: 'waste' }, { z: 't', c: d }, dcol.length ? 90 : 30, whyW);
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
          if (emptyDest) why.push('빈 열에 ' + MD.RANK[src[i].r] + '를 옮겨 막힌 줄을 정리할 수 있어요');
          if (!emptyDest && i > 0 && src[i - 1].faceUp) why.push(ko(src[i]) + '를 ' + ko(destCol[destCol.length - 1]) + ' 위로 옮기면 다음 수가 열려요');
          sc -= seqLen;
          var moveTxt = ko(src[i]) + (seqLen > 1 ? ' ' + seqLen + '장 묶음을 ' : ' 카드를 ') + (t + 1) + '번째 줄' + (emptyDest ? '(빈 줄)' : ' ' + ko(destCol[destCol.length - 1]) + ' 위') + '로 옮겨 보세요.';
          consider({ z: 't', c: s, i: i }, { z: 't', c: t }, sc, (why.length ? why.join(', ') + '. ' : '') + moveTxt);
        }
      }
    }
    if (best) return best;
    if (state.stock.length) return { src: { z: 'stock' }, dst: null, text: '덱을 눌러 새 카드를 뽑아 보세요 — 새 카드가 다음 수를 만들어 줍니다.', score: 1 };
    if (state.waste.length) return { src: { z: 'stock' }, dst: null, text: '덱을 눌러 버린 카드를 되돌리세요 — 다시 한 바퀴 돌면 새 길이 보여요.', score: 1 };
    return null;
  }

  function showHint() {
    hint = findHint();
    if (!hint) { var noMsg = '지금 가능한 이동이 없어요. 되돌리거나 새 게임을 시작해 보세요.'; setMsg(noMsg); MD.hintBubble(noMsg); MD.toast('가능한 이동을 찾지 못했습니다.'); render(); return; }
    if (hint.src.z === 'stock') { var stTxt = hint.text; sel = null; hint = null; render(); setMsg('힌트: ' + stTxt); MD.hintBubble(stTxt); return; }
    sel = hint.src; render(); setMsg('힌트: ' + hint.text); MD.hintBubble(hint.text);
  }

  // ---------- 자동 완성 ----------
  function stopAuto() { autoSeq++; if (autoTimer) { clearInterval(autoTimer); autoTimer = null; } }
  function isAutoCompletable() {
    if (state.stock.length || state.waste.length) return false;
    var found = state.found.slice();
    var tab = state.tab.map(function (c) { return c.slice(); });
    var changed = true, guard = 0;
    while (changed && guard++ < 100) {
      changed = false;
      for (var c = 0; c < 7; c++) {
        if (tab[c].length) {
          var top = tab[c][tab[c].length - 1];
          if (top.faceUp && found[top.s] === top.r - 1) { found[top.s] = top.r; tab[c].pop(); changed = true; }
        }
      }
    }
    return found[0] === 13 && found[1] === 13 && found[2] === 13 && found[3] === 13;
  }
  function maybeAuto() {
    if (state.won || !isAutoCompletable()) return;
    setMsg('자동 완성 가능! 카드를 모두 정리합니다…');
    var seq = ++autoSeq;
    setTimeout(function () {
      if (seq !== autoSeq || !state || state.won) return;
      if (isAutoCompletable()) autoComplete();
    }, 500);
  }
  function autoComplete() {
    stopAuto();
    if (state.won) return;
    var moved = 0, snapPushed = false, seq = autoSeq;
    autoTimer = setInterval(function () {
      if (seq !== autoSeq || !state || state.won) { stopAuto(); return; }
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
      if (!best) { clearInterval(autoTimer); autoTimer = null; if (!moved) MD.toast('지금 바로 올릴 수 있는 카드가 없습니다.'); return; }
      if (!snapPushed) { history.push(snapshot()); snapPushed = true; }
      if (best.src.z === 'waste') state.waste.pop(); else { state.tab[best.src.c].pop(); flipExposed(state.tab[best.src.c]); }
      state.found[best.card.s] = best.card.r;
      state.moves++; startTimer(); moved++; sel = null; hint = null;
      if (state.found[0] === 13 && state.found[1] === 13 && state.found[2] === 13 && state.found[3] === 13) {
        clearInterval(autoTimer); autoTimer = null; win();
      } else { MD.sound('place'); render(); setMsg('자동 완성 중… (' + moved + '장 정리)'); }
    }, 85);
  }

  function win() {
    stopAuto(); stopTimer();
    state.won = true; sel = null; hint = null; render();
    var wonState = state;
    var t = Math.round(state.elapsed);
    MD.recordWin('klondike', { time: t, daily: state.daily, label: state.daily ? '클론다이크 · 오늘의 도전' : '클론다이크 #' + state.seed });
    var st = MD.getStats().klondike;
    var score = MD.calcScore(t, state.moves);
    setMsg('축하합니다! 게임 #' + state.seed + ' 클리어 — ' + MD.fmtTime(t) + ' · ' + state.moves + '수');
    stats();
    var showModal = function () {
      if (!state || state !== wonState || !state.won) return;
      MD.showOverlay(overlay, {
        icon: '🏆', title: '클리어!',
        text: (state.daily ? '오늘의 도전' : '게임 #' + state.seed) + '을 해결했습니다.',
        stats: [
          { label: '점수', value: MD.commaNum(score) + '점', cls: 'gold' },
          { label: '시간', value: MD.fmtTime(t) },
          { label: '이동', value: state.moves + '수' },
          { label: '연승', value: st.streak + '승' },
          { label: '최고 기록', value: MD.fmtTime(st.bestTime) }
        ],
        buttons: [
          { label: '새 게임', cls: 'primary', onClick: function () { newRandom(); } },
          { label: '오늘의 도전', cls: '', onClick: function () { deal(MD.dailyNumber('klondike'), true); } },
          { label: '닫기', cls: 'ghost', onClick: function () { MD.hideOverlay(overlay); } }
        ]
      });
      var wasDaily = state.daily;
      MD.markEnded({
        daily: wasDaily,
        onAgain: function () { if (wasDaily) deal(MD.dailyNumber('klondike'), true); else newRandom(); },
        onNormal: function () { newRandom(); }
      });
    };
    MD.celebrate({ cascade: true, onDone: showModal });
  }

  // ---------- 렌더링 ----------
  function layout() {
    var host = board.parentElement;
    var bw = (host && host.clientWidth) || board.clientWidth || 360;
    var mobile = bw <= 720;
    var gap = mobile ? 2 : 8;
    var r = MD.calcCardWidth(board, 7, gap, 42, 106);
    lastCw = r.cw; lastCh = r.ch;
    lastFanUp = Math.round(r.ch * 0.27);
    lastFanDown = Math.round(r.ch * 0.13);
    board.style.setProperty('--gap', gap + 'px');
    board.style.setProperty('--cw', r.cw + 'px');
    board.style.setProperty('--ch', r.ch + 'px');
    inner.style.padding = r.pad + 'px';
    inner.style.width = (r.pad * 2 + r.cw * 7 + gap * 6) + 'px';
  }

  function render() {
    if (!state) return;
    layout();
    var prevRects = suppressFlip ? null : MD.captureRects(inner);
    topRow.innerHTML = '';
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
      var se = document.createElement('span'); se.className = 'stock-empty'; se.textContent = '↻';
      stockPile.appendChild(se);
    }
    if (hint && hint.src && hint.src.z === 'stock') stockPile.classList.add('hint-to');
    topRow.appendChild(stockPile);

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
    topRow.appendChild(wastePile);

    var spacer = document.createElement('div'); spacer.className = 'top-spacer'; topRow.appendChild(spacer);

    // 파운데이션
    for (var s = 0; s < 4; s++) {
      var pile = document.createElement('div');
      pile.className = 'foundation-pile';
      pile.dataset.z = 'b'; pile.dataset.s = String(s);
      pile.setAttribute('role', 'button');
      pile.setAttribute('aria-label', '파운데이션 ' + MD.SUITS[s].name);
      var fslot = document.createElement('div'); fslot.className = 'slot'; fslot.innerHTML = MD.suitSymbol(s) + '<span class="slot-hint">A</span>';
      pile.appendChild(fslot);
      if (state.found[s] > 0) pile.appendChild(MD.createCardEl({ r: state.found[s], s: s }, true));
      if (hint && hint.dst && hint.dst.z === 'b' && hint.dst.s === s) pile.classList.add('hint-to');
      topRow.appendChild(pile);
    }

    // 캐스케이드 7줄
    tabRow.innerHTML = '';
    for (var c = 0; c < 7; c++) {
      var colEl = document.createElement('div');
      colEl.className = 'col' + (state.tab[c].length ? '' : ' empty-col');
      colEl.dataset.z = 't'; colEl.dataset.c = String(c);
      var col = state.tab[c];
      var y = 0;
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
        if (card.faceUp) {
          el.dataset.z = 't'; el.dataset.c = String(c); el.dataset.i = String(i);
          el.setAttribute('aria-label', MD.cardName(card));
          if (sel && sel.z === 't' && sel.c === c && i >= sel.i) el.classList.add('selected');
          if (hint && hint.src && hint.src.z === 't' && hint.src.c === c && i >= hint.src.i) el.classList.add('hint-from');
          if (hint && hint.dst && hint.dst.z === 't' && hint.dst.c === c && i === col.length - 1) el.classList.add('hint-to');
        }
        colEl.appendChild(el);
        y += card.faceUp ? lastFanUp : lastFanDown;
      }
      colEl.style.height = (Math.max(0, y - (col.length ? (col[col.length - 1].faceUp ? lastFanUp : lastFanDown) : 0)) + lastCh + 2) + 'px';
      if (hint && hint.dst && hint.dst.z === 't' && hint.dst.c === c && col.length === 0) colEl.classList.add('hint-to');
      tabRow.appendChild(colEl);
    }
    if (prevRects) MD.playFlip(inner, prevRects, { duration: 190 });
    stats();
  }

  function stats() {
    if (!state) return;
    if (elGame) elGame.textContent = (state.daily ? '오늘의 도전 #' : '게임 #') + state.seed;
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
    if (MD.oneTapOn()) setMsg('카드를 한 번 탭하면 알맞은 곳으로 자동 이동합니다. 덱을 눌러 카드를 뽑고, 직접 옮기려면 끌어다 놓으세요.');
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
    if (a.z === 't') return a.c === b.c && (b.i == null || a.i === b.i);
    if (a.z === 'waste') return true;
    return false;
  }
  function tapSrc(el, src) {
    var key = src.z + ':' + (src.z === 't' ? src.c : '') + ':' + src.i;
    var now = (window.performance && performance.now) ? performance.now() : Date.now();
    var isTop = src.z === 'waste' || src.i === state.tab[src.c].length - 1;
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
      if (autoMove(src)) return;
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

  var DROP_SEL = '#tabRow .col, #topRow .foundation-pile';
  inner.addEventListener('pointerdown', function (e) {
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
      var offs = cards.map(function (_, i) { return i * lastFanUp; });
      var rect = cardEl.getBoundingClientRect();
      var grabX = Math.max(0, Math.min(rect.width, sx - rect.left));
      var grabY = Math.max(0, Math.min(rect.height, sy - rect.top));
      ghost = MD.showGhost(cards, cards.map(function () { return true; }), ev.clientX, ev.clientY, offs, lastCw, lastCh, grabX, grabY);
      if (src.z === 't') {
        for (var i = src.i; i < state.tab[src.c].length; i++) {
          var el = inner.querySelector('.playing-card[data-z="t"][data-c="' + src.c + '"][data-i="' + i + '"]');
          if (el) { el.classList.add('drag-hidden'); hiddenEls.push(el); }
        }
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
      if (cardEl && src) tapSrc(cardEl, src);
      else if (zoneEl) tapZone(zoneEl);
    }
    window.addEventListener('pointermove', onMove);
    window.addEventListener('pointerup', onUp);
    window.addEventListener('pointercancel', onCancel);
  });

  inner.addEventListener('dblclick', function (e) {
    var cardEl = e.target.closest ? e.target.closest('.playing-card') : null;
    if (!cardEl || !cardEl.dataset.z) return;
    var z = cardEl.dataset.z;
    hint = null;
    if (z === 'waste') {
      if (state.waste.length) autoMove({ z: 'waste' });
    } else if (z === 't') {
      var c = +cardEl.dataset.c, i = +cardEl.dataset.i;
      if (i !== state.tab[c].length - 1) return;
      autoMove({ z: 't', c: c, i: i });
    }
  });

  function newRandom() { deal(1 + Math.floor(Math.random() * 1000000), false); }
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
  document.addEventListener('keydown', function (e) {
    if (e.target && /INPUT|TEXTAREA|SELECT/.test(e.target.tagName)) return;
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'z') { e.preventDefault(); undo(); }
    if (e.key === ' ') { e.preventDefault(); drawStock(); }
  });
  setInterval(function () { if (state && !state.won) stats(); }, 500);

  deal(MD.dailyNumber('klondike'), true);

  // 검증용 훅 (?test=1 일 때만)
  if (/[?&]test=1\b/.test(window.location.search)) {
    window.__mdTest = { state: function () { return state; }, win: function () { win(); }, render: function () { render(); },
      verified: function () { return !!(state && state.dealVerified); } };
  }
})();
