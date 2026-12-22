// =========================================================================
// MindDeck — 프리셀 (FreeCell)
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
  var overlay = document.getElementById('overlay');
  var elMsg = document.getElementById('status-msg');
  var elGame = document.getElementById('stat-game');
  var elMoves = document.getElementById('stat-moves');
  var elTime = document.getElementById('stat-time');
  var elStreak = document.getElementById('stat-streak');
  var seedInput = document.getElementById('seed-input');

  var state = null;
  var history = [];
  var sel = null;
  var hint = null;
  var drag = null;
  var lastTap = null;
  var autoTimer = null;
  var autoSeq = 0;
  var tickTimer = null;
  var lastCw = 0, lastFanUp = 0, lastFanDown = 0;
  var suppressFlip = false;

  // ---------- 게임 준비 ----------
  function deal(seed, isDaily) {
    stopAuto();
    MD.stopCelebrate();
    if (state && state.moves > 0 && !state.won) MD.resetStreak('freecell');
    var rng = MD.mulberry32(Math.imul(seed, 2654435761) >>> 0);
    var deck = MD.shuffle(MD.makeDeck(1), rng);
    var tab = [];
    for (var c = 0; c < 8; c++) tab.push([]);
    for (var i = 0; i < deck.length; i++) tab[i % 8].push(deck[i]);
    state = {
      seed: seed, daily: !!isDaily, free: [null, null, null, null], found: [0, 0, 0, 0],
      tab: tab, moves: 0, elapsed: 0, won: false, _t0: null
    };
    history = [];
    sel = null; hint = null; lastTap = null;
    MD.hideOverlay(overlay);
    suppressFlip = true;
    render();
    suppressFlip = false;
    MD.sound('deal');
    setDefaultMsg();
    stats();
    if (seedInput) seedInput.value = String(seed);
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
    MD.sound('place');
    if (state.found[0] === 13 && state.found[1] === 13 && state.found[2] === 13 && state.found[3] === 13) {
      win();
    } else {
      render();
      setDefaultMsg();
      maybeAuto();
    }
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
    if (dst.z === 't') return canDropOnCol(cards[0], state.tab[dst.c]);
    if (dst.z === 'f') return cards.length === 1 && state.free[dst.i] === null;
    return false;
  }

  // ---------- 자동 이동(더블클릭 · 원탭) ----------
  // 우선순위: 1) 파운데이션 → 2) 이어 붙일 수 있는 캐스케이드 열 → 3) 빈 열 → 4) 빈 프리셀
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
      var sc = 10 + Math.max(0, 8 - col.length);
      if (sc > bestScore) { bestScore = sc; best = d; }
    }
    if (best !== null) return { z: 't', c: best };
    // 3) 빈 캐스케이드 열 (원래 열이 통째로 비게 되는 이동은 제외)
    if (src.z === 't' && cards.length < state.tab[src.c].length) {
      for (var e = 0; e < 8; e++) {
        if (e === src.c || state.tab[e].length) continue;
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
    restore(history.pop());
    sel = null; hint = null;
    MD.hideOverlay(overlay);
    MD.sound('undo');
    render();
    setDefaultMsg();
    stats();
  }

  // ---------- 힌트 ----------
  function findHint() {
    var best = null;
    function consider(src, dst, score, text) {
      if (!best || score > best.score) best = { src: src, dst: dst, score: score, text: text };
    }
    // 1) 파운데이션으로 올릴 카드
    for (var f = 0; f < 4; f++) {
      var fc = state.free[f];
      if (fc && canFound(fc)) consider({ z: 'f', i: f }, { z: 'b', s: fc.s }, 200 - fc.r, MD.cardText(fc) + ' 카드를 파운데이션으로 올리세요.');
    }
    for (var c = 0; c < 8; c++) {
      var col = state.tab[c];
      if (col.length) {
        var top = col[col.length - 1];
        if (canFound(top)) consider({ z: 't', c: c, i: col.length - 1 }, { z: 'b', s: top.s }, 200 - top.r, MD.cardText(top) + ' 카드를 파운데이션으로 올리세요.');
      }
    }
    if (best) return best;
    // 2) 프리셀 → 캐스케이드
    for (var fs = 0; fs < 4; fs++) {
      var card = state.free[fs];
      if (!card) continue;
      for (var d = 0; d < 8; d++) {
        if (canDropOnCol(card, state.tab[d])) {
          var sc = state.tab[d].length ? 80 : 20;
          consider({ z: 'f', i: fs }, { z: 't', c: d }, sc - d, '프리셀의 ' + MD.cardText(card) + ' 카드를 ' + (d + 1) + '번째 줄로 옮기세요.');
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
          var emptyDest = state.tab[t].length === 0;
          if (emptyDest && i === 0) continue; // 통째로 빈 줄로 옮기는 건 의미 없음
          var score2 = 40;
          if (!emptyDest) score2 += 25;
          if (i > 0) score2 += 8;
          if (i > 0 && state.found[src[i - 1].s] === src[i - 1].r - 1) score2 += 30;
          score2 -= seqLen;
          consider({ z: 't', c: s, i: i }, { z: 't', c: t }, score2, MD.cardText(src[i]) + (seqLen > 1 ? ' 묶음' : ' 카드') + '을 ' + (t + 1) + '번째 줄 ' + (emptyDest ? '(빈 줄)' : '위') + '로 옮기세요.');
        }
      }
    }
    return best;
  }
  function showHint() {
    hint = findHint();
    if (!hint) {
      setMsg('지금 가능한 이동이 없습니다. 되돌리기나 새 게임을 시도해 보세요.');
      MD.toast('가능한 이동을 찾지 못했습니다.');
      render();
      return;
    }
    sel = hint.src;
    render();
    setMsg('힌트: ' + hint.text);
  }

  // ---------- 자동 완성 ----------
  function stopAuto() {
    autoSeq++;
    if (autoTimer) { clearInterval(autoTimer); autoTimer = null; }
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
    if (state.won) return;
    if (!isAutoCompletable()) return;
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
      if (state.found[0] === 13 && state.found[1] === 13 && state.found[2] === 13 && state.found[3] === 13) {
        clearInterval(autoTimer); autoTimer = null;
        win();
      } else {
        MD.sound('place');
        render();
        setMsg('자동 완성 중… (' + moved + '장 정리)');
      }
    }, 85);
  }

  // ---------- 승리 ----------
  function win() {
    stopAuto();
    stopTimer();
    state.won = true;
    sel = null; hint = null;
    render();
    var wonState = state;
    var t = Math.round(state.elapsed);
    MD.recordWin('freecell', { time: t, daily: state.daily, label: state.daily ? '프리셀 · 오늘의 도전' : '프리셀 #' + state.seed });
    var st = MD.getStats().freecell;
    var score = MD.calcScore(t, state.moves);
    setMsg('축하합니다! 게임 #' + state.seed + ' 클리어 — ' + MD.fmtTime(t) + ' · ' + state.moves + '수');
    stats();
    var showModal = function () {
      if (!state || state !== wonState || !state.won) return;
      MD.showOverlay(overlay, {
        icon: '🏆',
        title: '클리어!',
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
          { label: '오늘의 도전', cls: '', onClick: function () { deal(MD.dailyNumber('freecell'), true); } },
          { label: '닫기', cls: 'ghost', onClick: function () { MD.hideOverlay(overlay); } }
        ]
      });
    };
    // 콘페티 + 카드 폭포가 펼쳐진 뒤 결과 모달
    MD.celebrate({ cascade: true, onDone: showModal });
  }

  // ---------- 렌더링 ----------
  function layout() {
    var host = board.parentElement;
    var bw = (host && host.clientWidth) || board.clientWidth || 360;
    var mobile = bw <= 720;
    var gap = mobile ? 2 : 8;
    var r = MD.calcCardWidth(board, 8, gap, 26, 98);
    lastCw = r.cw;
    lastFanUp = Math.round(r.ch * 0.27);
    lastFanDown = lastFanUp;
    board.style.setProperty('--gap', gap + 'px');
    board.style.setProperty('--cw', r.cw + 'px');
    board.style.setProperty('--ch', r.ch + 'px');
    inner.style.padding = r.pad + 'px';
    inner.style.width = (r.pad * 2 + r.cw * 8 + gap * 7) + 'px';
    return r;
  }

  function render() {
    if (!state) return;
    layout();
    var prevRects = suppressFlip ? null : MD.captureRects(inner);

    // 상단 줄: 프리셀 4 + 간격 + 파운데이션 4
    topRow.innerHTML = '';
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
      topRow.appendChild(slot);
    }
    var spacer = document.createElement('div');
    spacer.className = 'top-spacer';
    topRow.appendChild(spacer);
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
      topRow.appendChild(pile);
    }

    // 캐스케이드 8줄
    tabRow.innerHTML = '';
    for (var c = 0; c < 8; c++) {
      var colEl = document.createElement('div');
      colEl.className = 'col' + (state.tab[c].length ? '' : ' empty-col');
      colEl.dataset.z = 't'; colEl.dataset.c = String(c);
      var col = state.tab[c];
      var topPx = 0;
      for (var i = 0; i < col.length; i++) {
        var off = i * lastFanUp;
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
    if (prevRects) MD.playFlip(inner, prevRects, { duration: 190 });
    stats();
  }

  function stats() {
    if (!state) return;
    if (elGame) elGame.textContent = state.daily ? '오늘의 도전 #' + state.seed : '게임 #' + state.seed;
    if (elMoves) elMoves.textContent = String(state.moves);
    if (elTime) elTime.textContent = MD.fmtTime(getElapsed());
    if (elStreak) {
      var st = MD.getStats().freecell;
      elStreak.textContent = (st.wins || 0) + '승 · 연승 ' + (st.streak || 0);
    }
  }
  function setMsg(t) { if (elMsg) elMsg.textContent = t; }
  function setDefaultMsg() {
    if (MD.oneTapOn()) setMsg('카드를 한 번 탭하면 알맞은 곳으로 자동 이동합니다. 직접 옮기려면 끌어다 놓거나 원탭 이동을 끄세요.');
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
  function tapCard(cardEl, src) {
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
    // 원탭 이동: 선택이 없을 때 카드를 한 번만 탭하면 알맞은 목적지로 즉시 이동
    if (oneTap && !sel) {
      hint = null;
      if (autoMove(src)) return;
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

  var DROP_SEL = '#tabRow .col, #topRow .slot-free, #topRow .foundation-pile';
  inner.addEventListener('pointerdown', function (e) {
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
      var offs = cards.map(function (_, i) { return i * lastFanUp; });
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
      // 클릭(탭)
      if (cardEl && src) tapCard(cardEl, src);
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
  document.addEventListener('keydown', function (e) {
    if (e.target && /INPUT|TEXTAREA|SELECT/.test(e.target.tagName)) return;
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'z') { e.preventDefault(); undo(); }
  });

  tickTimer = setInterval(function () { if (state && !state.won) stats(); }, 500);

  // 시작: 오늘의 도전 번호로 시작
  deal(MD.dailyNumber('freecell'), true);

  // 검증용 훅 (?test=1 일 때만)
  if (/[?&]test=1\b/.test(window.location.search)) {
    window.__mdTest = { state: function () { return state; }, win: function () { win(); }, render: function () { render(); } };
  }
})();
