/* ==========================================================================
   Hey, My Brain! — 기억력 카드 짝 맞추기 (memory.js)
   2026-12-26 (v=20261226b) · 자체 제작 트럼프 카드 SVG + 해금형 카드 뒷면 5종 사용
   · 4×3(12장·6쌍) 쉬움 / 4×4(16장·8쌍) 보통 / 6×4(24장·12쌍) 어려움
   · 뒤집기 3D(rotateY) · 맞추면 반짝임+콤보 · 틀리면 잠깐 보여준 뒤 다시 뒤집기(입력 잠금)
   · 3단계 이유 설명 힌트 · 배우기 튜토리얼 · 오늘의 도전 · 자동 저장 · 판 번호 공유
   ========================================================================== */
(function () {
  'use strict';
  var MD = window.MD;
  if (!MD) return;

  var boardEl = document.getElementById('memBoard');
  var overlay = document.getElementById('overlay');
  var elMsg = document.getElementById('status-msg');
  var elLevel = document.getElementById('stat-level');
  var elTime = document.getElementById('stat-time');
  var elPairs = document.getElementById('stat-pairs');
  var elMoves = document.getElementById('stat-moves');
  var elBest = document.getElementById('stat-best');
  var elCombo = document.getElementById('stat-combo');
  var btnNew = document.getElementById('btn-new');
  var btnHint = document.getElementById('btn-hint');
  var btnUndo = document.getElementById('btn-undo');
  var btnDaily = document.getElementById('btn-daily');
  var btnEasy = document.getElementById('btn-easy');
  var btnMed = document.getElementById('btn-medium');
  var btnHard = document.getElementById('btn-hard');

  var DIFFS = {
    easy: { id: 'easy', name: '쉬움', cols: 4, rows: 3, pairs: 6 },
    normal: { id: 'normal', name: '보통', cols: 4, rows: 4, pairs: 8 },
    hard: { id: 'hard', name: '어려움', cols: 6, rows: 4, pairs: 12 }
  };
  var SAVE_KEY = 'memory:save';
  var diffPref = ['easy', 'normal', 'hard'].indexOf(MD.get('memory:diff', 'normal')) !== -1 ? MD.get('memory:diff', 'normal') : 'normal';

  var state = null;
  var history = [];
  var tickTimer = null;
  var flipTimer = 0;

  function cardKo(c) { return MD.SUITS[c.s].name + ' ' + MD.RANK[c.r]; }
  function sameCard(a, b) { return a && b && a.r === b.r && a.s === b.s; }
  function diffOf(mode) { return DIFFS[mode] || DIFFS.normal; }

  // ---------- 판 만들기 (시드 결정론) ----------
  function buildCards(seed, diff) {
    var rng = MD.mulberry32((seed >>> 0) ^ 0x9e3779b9);
    var deck = MD.makeDeck();
    MD.shuffle(deck, rng);
    var picked = deck.slice(0, diff.pairs);
    var cards = [];
    picked.forEach(function (c, k) { cards.push({ r: c.r, s: c.s, pair: k }); cards.push({ r: c.r, s: c.s, pair: k }); });
    MD.shuffle(cards, rng);
    return cards;
  }

  function startGame(mode, seed, dKey) {
    var md = DIFFS[mode] ? mode : 'normal';
    var diff = diffOf(md);
    var isDaily = (mode === 'daily');
    if (isDaily) diff = DIFFS.normal;
    var n = diff.cols * diff.rows;
    state = {
      mode: md, daily: isDaily, dailyKey: isDaily ? (dKey || MD.dateKey()) : null, seed: seed >>> 0,
      cols: diff.cols, rows: diff.rows, pairs: diff.pairs,
      cards: buildCards(seed >>> 0, diff),
      open: [], matched: new Array(n).fill(false), seen: new Array(n).fill(false),
      moves: 0, pairsFound: 0, combo: 0, bestCombo: 0, elapsed: 0, won: false, _t0: null,
      lock: false, hint: null, hintUsed: false, lastPair: null, tut: false
    };
    history = [];
    MD.clearEnded();
    MD.hideOverlay(overlay);
    render();
    setMsg('카드를 두 장씩 뒤집어 같은 짝을 찾으세요. 한 번 본 카드는 기억해 두면 다음에 바로 맞힐 수 있어요.');
    stats(); syncButtons(); persistSave();
  }

  // ---------- 저장·복원 ----------
  function serializeSave() {
    if (!state) return null;
    return {
      v: 1, mode: state.mode, daily: !!state.daily, dailyKey: state.dailyKey || null, seed: state.seed >>> 0,
      cols: state.cols, rows: state.rows, pairs: state.pairs, cards: state.cards,
      matched: state.matched.slice(), seen: state.seen.slice(), moves: state.moves, pairsFound: state.pairsFound,
      bestCombo: state.bestCombo, elapsed: Math.round(getElapsed() * 10) / 10, hintUsed: !!state.hintUsed, savedAt: Date.now()
    };
  }
  function progressInfo() {
    if (!state || state.won) return null;
    var label = state.daily ? ((state.dailyKey && state.dailyKey !== MD.dateKey()) ? MD.dateLabel(state.dailyKey) + ' 도전' : '오늘의 도전') : diffOf(state.mode).name;
    return { title: '기억력 짝 맞추기', note: label + ' · ' + state.pairsFound + ' / ' + state.pairs + '쌍 · ' + MD.fmtTime(getElapsed()), state: null };
  }
  function persistSave() {
    if (MD.tutorial && MD.tutorial.active()) return;
    if (!state) return;
    if (state.won) { clearSave(); return; }
    try { window.localStorage.setItem('md:' + SAVE_KEY, JSON.stringify(serializeSave())); } catch (e) { /* noop */ }
    MD.saveProgressNow('memory', progressInfo());
  }
  function clearSave() {
    try { window.localStorage.removeItem('md:' + SAVE_KEY); } catch (e) { /* noop */ }
    MD.clearProgress('memory');
  }
  function restoreFromSave(sv) {
    if (!sv || typeof sv !== 'object' || sv.won) return false;
    if (!Array.isArray(sv.cards) || !sv.cards.length || !Array.isArray(sv.matched) || sv.matched.length !== sv.cards.length) return false;
    var mode = sv.mode === 'daily' ? 'daily' : (DIFFS[sv.mode] ? sv.mode : 'normal');
    state = {
      mode: mode, daily: !!sv.daily, dailyKey: sv.daily ? (sv.dailyKey || null) : null, seed: sv.seed >>> 0,
      cols: sv.cols || 4, rows: sv.rows || 4, pairs: sv.pairs || Math.floor(sv.cards.length / 2), cards: sv.cards,
      open: [], matched: sv.matched.map(function (x) { return !!x; }), seen: Array.isArray(sv.seen) && sv.seen.length === sv.cards.length ? sv.seen.map(function (x) { return !!x; }) : new Array(sv.cards.length).fill(false),
      moves: sv.moves || 0, pairsFound: sv.pairsFound || 0, combo: 0, bestCombo: sv.bestCombo || 0,
      elapsed: (typeof sv.elapsed === 'number' && sv.elapsed >= 0) ? sv.elapsed : 0, won: false,
      _t0: (sv.elapsed > 0 ? Date.now() : null), lock: false, hint: null, hintUsed: !!sv.hintUsed, lastPair: null, tut: false
    };
    history = [];
    MD.clearEnded(); MD.hideOverlay(overlay);
    render(); setMsg('이어서 하기 — 저장해 둔 판을 불러왔습니다. 맞힌 짝과 뒤집기 기록이 그대로 복원되었습니다.');
    stats(); syncButtons();
    return true;
  }

  function getElapsed() { return state ? state.elapsed + (state._t0 ? (Date.now() - state._t0) / 1000 : 0) : 0; }
  function startTimer() { if (state && !state._t0 && !state.won) state._t0 = Date.now(); }
  function stopTimer() { if (state) { state.elapsed = getElapsed(); state._t0 = null; } }

  // ---------- 크기 계산 ----------
  function cardSize() {
    var vw = window.innerWidth || document.documentElement.clientWidth || 390;
    var vh = window.innerHeight || document.documentElement.clientHeight || 800;
    var land = MD.landscapeCompact && MD.landscapeCompact();
    var mobile = vw <= 720;
    var cols = state ? state.cols : 4, rows = state ? state.rows : 4;
    var gap = mobile ? 6 : 10;
    var availW, availH;
    if (land) {
      availW = vw - 190; availH = vh - 20;
      gap = 5;
    } else {
      var nowrap = boardEl ? boardEl.clientWidth : 0;
      availW = mobile ? (vw - 24) : Math.min(Math.max(nowrap || (vw - 80), 320), 900);
      var top = 0;
      try { top = boardEl.getBoundingClientRect().top + (window.scrollY || 0); } catch (e) { top = 0; }
      availH = Math.max(200, vh - Math.min(top, vh * 0.55) - (mobile ? 200 : 130));
      if (MD.bigBoardOn && MD.bigBoardOn() && !mobile) { availW = Math.min(availW + 120, 1000); }
    }
    var cwW = Math.floor((availW - gap * (cols - 1)) / cols);
    var cwH = Math.floor((((availH - gap * (rows - 1)) / rows)) / 1.4);
    var cw = Math.max(34, Math.min(mobile ? 92 : 128, cwW, cwH));
    return { cw: cw, ch: Math.round(cw * 1.4), gap: gap, land: land };
  }

  function applySize() {
    if (!boardEl || !state) return;
    var s = cardSize();
    boardEl.style.setProperty('--cw', s.cw + 'px');
    boardEl.style.setProperty('--ch', s.ch + 'px');
    boardEl.style.setProperty('--mem-gap', s.gap + 'px');
    boardEl.style.setProperty('--mem-cols', String(state.cols));
    boardEl.dataset.cw = String(s.cw);
  }

  // ---------- 렌더 ----------
  function render() {
    if (!state || !boardEl) return;
    applySize();
    var html = '';
    for (var i = 0; i < state.cards.length; i++) {
      var c = state.cards[i];
      var open = state.matched[i] || state.open.indexOf(i) !== -1;
      var cls = 'mem-card' + (open ? ' open' : '') + (state.matched[i] ? ' matched' : '');
      if (state.hint && state.hint.cards.indexOf(i) !== -1) cls += ' hint';
      if (state.lastPair && state.lastPair.indexOf(i) !== -1 && state.matched[i]) cls += ' just-matched';
      // 20261226d · 접근성 — 뒤집혀 있는(비공개) 카드의 앞면 무늬·숫자는 aria-hidden 으로 접근성 트리에서 숨겨,
      //   스크린 리더가 공개된 카드의 앞면만 읽도록 합니다(버튼 이름은 '뒤집힘'/'열림'+카드 이름 그대로).
      html += '<button type="button" class="' + cls + '" data-i="' + i + '" aria-label="' + (open ? cardKo(c) + ' 카드 (열림)' : (i + 1) + '번 칸 카드 (뒤집힘)') + '"' + (state.matched[i] ? ' disabled' : '') + '>' +
        '<span class="mem-inner"' + (open ? '' : ' aria-hidden="true"') + '>' +
        '<span class="mem-face mem-back" aria-hidden="true"><span class="playing-card back"></span></span>' +
        '<span class="mem-face mem-front"' + (open ? '' : ' aria-hidden="true"') + '>' + MD.createCardEl({ r: c.r, s: c.s }, true).outerHTML + '</span>' +
        '</span></button>';
    }
    boardEl.innerHTML = html;
  }

  function stats() {
    if (!state) return;
    var label = state.daily ? ((state.dailyKey && state.dailyKey !== MD.dateKey()) ? MD.dateLabel(state.dailyKey) + ' 도전' : '오늘의 도전') : diffOf(state.mode).name;
    if (elLevel) elLevel.textContent = label;
    if (elTime) elTime.textContent = MD.fmtTime(getElapsed());
    if (elPairs) elPairs.textContent = state.pairsFound + ' / ' + state.pairs;
    if (elMoves) elMoves.textContent = String(state.moves);
    if (elCombo) elCombo.textContent = String(state.combo);
    if (elBest) {
      var st = MD.getStats().memory || {};
      var bt = st.bestTime && st.bestTime[state.daily ? 'daily' : state.mode];
      elBest.textContent = bt != null ? MD.fmtTime(bt) : '—';
    }
  }
  function setMsg(t) { if (elMsg) elMsg.textContent = t; }
  function syncButtons() {
    if (btnUndo) btnUndo.disabled = !history.length;
    if (btnEasy) btnEasy.setAttribute('aria-pressed', String(state && state.mode === 'easy'));
    if (btnMed) btnMed.setAttribute('aria-pressed', String(state && state.mode === 'normal'));
    if (btnHard) btnHard.setAttribute('aria-pressed', String(state && state.mode === 'hard'));
  }

  // ---------- 뒤집기 ----------
  function snapshot() {
    return JSON.stringify({ matched: state.matched, seen: state.seen, moves: state.moves, pairsFound: state.pairsFound, bestCombo: state.bestCombo, elapsed: getElapsed() });
  }
  function undo() {
    if (!state || state.won || state.lock) return;
    if (!history.length) { MD.toast('되돌릴 수 있는 동작이 없습니다.'); return; }
    var s = JSON.parse(history.pop());
    state.matched = s.matched.map(Boolean); state.seen = s.seen.map(Boolean);
    state.moves = s.moves; state.pairsFound = s.pairsFound; state.bestCombo = s.bestCombo;
    state.elapsed = s.elapsed; state._t0 = (s.elapsed > 0 ? Date.now() : null);
    state.open = []; state.combo = 0; state.hint = null; state.lastPair = null; state.won = false;
    if (MD.cancelHintFlow) MD.cancelHintFlow();
    MD.sound('undo'); render(); stats(); syncButtons(); persistSave();
    setMsg('한 수 되돌렸습니다.');
  }

  function flipBack() {
    if (!state) return;
    state.open.forEach(function (i) { /* seen stays true */ });
    state.open = []; state.lock = false; state.combo = 0;
    render(); stats();
  }

  function evaluate() {
    var a = state.open[0], b = state.open[1];
    var ca = state.cards[a], cb = state.cards[b];
    if (sameCard(ca, cb)) {
      state.matched[a] = true; state.matched[b] = true;
      state.open = []; state.pairsFound++; state.combo++;
      if (state.combo > state.bestCombo) state.bestCombo = state.combo;
      state.lastPair = [a, b];
      MD.sound('match'); if (MD.vibrate) MD.vibrate(10);
      render(); stats(); syncButtons(); persistSave();
      if (state.combo >= 2) {
        setMsg('짝 맞춤! ' + state.combo + '연속 콤보예요 — ' + cardKo(ca) + ' 짝을 찾았습니다. 쌍 ' + state.pairsFound + ' / ' + state.pairs);
        MD.toast('🔥 ' + state.combo + '연속 콤보!', { icon: 'bolt' });
      } else {
        setMsg('짝 맞춤! ' + cardKo(ca) + ' 짝을 찾았습니다. (쌍 ' + state.pairsFound + ' / ' + state.pairs + ')');
      }
      if (state.pairsFound >= state.pairs) { win(); return; }
    } else {
      state.lock = true;
      state.combo = 0;
      setMsg(cardKo(ca) + ' 카드와 ' + cardKo(cb) + ' 카드는 다른 짝이에요 — 위치를 기억해 두세요.');
      render(); stats();
      clearTimeout(flipTimer);
      flipTimer = setTimeout(function () { flipBack(); setMsg('다시 뒤집혔어요. 방금 본 두 카드의 위치를 기억해 보세요.'); }, 820);
    }
  }
  function onFlip(i) {
    if (!state || state.won || state.lock) return;
    if (state.matched[i] || state.open.indexOf(i) !== -1) return;
    if (MD.hintStep && MD.hintStep() > 0) MD.cancelHintFlow();
    startTimer();
    history.push(snapshot());
    if (history.length > 80) history.shift();
    state.hint = null;
    state.lastPair = null;
    state.open.push(i); state.seen[i] = true; state.moves++;
    MD.sound('select');
    render(); stats();
    if (state.open.length === 2) evaluate(); else { setMsg(cardKo(state.cards[i]) + ' 카드를 열었어요. 같은 짝 카드를 한 장 더 골라 보세요.'); persistSave(); }
  }

  // ---------- 승리 ----------
  function win() {
    stopTimer();
    state.won = true; state.open = []; state.lock = false; state.hint = null;
    clearSave();
    var t = Math.round(state.elapsed);
    var levelName = state.daily ? ((state.dailyKey && state.dailyKey !== MD.dateKey()) ? MD.dateLabel(state.dailyKey) + ' 도전' : '오늘의 도전') : diffOf(state.mode).name;
    var winInfo = MD.recordWin('memory', { time: t, mode: state.daily ? 'daily' : state.mode, daily: state.daily, dateKey: state.dailyKey || undefined, label: '기억력 짝 맞추기 · ' + levelName + (state.daily ? '' : ' (' + state.mode + ')'), noHint: !state.hintUsed, moves: state.moves });
    MD.markClearedSeed('memory', state.seed);
    render(); stats(); syncButtons();
    setMsg('축하합니다! ' + levelName + ' 판의 짝을 모두 맞췄습니다 — ' + MD.fmtTime(t) + ' · 뒤집기 ' + state.moves + '회');
    var wonState = state;
    var showModal = function () {
      if (!state || state !== wonState || !state.won) return;
      MD.showOverlay(overlay, {
        icon: 'sparkle', title: '모든 짝을 맞췄어요!',
        text: levelName + ' 판 ' + state.pairs + '쌍을 모두 맞췄습니다. 최고 연속 콤보 ' + state.bestCombo + '회.',
        best: MD.bestSummary(winInfo),
        stats: [
          { label: '시간', value: MD.fmtTime(t) },
          { label: '난이도', value: levelName },
          { label: '뒤집기', value: state.moves + '회' },
          { label: '최고 콤보', value: state.bestCombo + '연속' }
        ],
        buttons: MD.endModalButtons(overlay, {
          onNew: function () { startGame(state.daily ? diffPref : state.mode, newSeed()); },
          onReplay: function () { replaySame(); },
          extra: (function () {
            var ex = [];
            if (state.daily) ex.push({ label: '📤 결과 공유', cls: '', onClick: function () {
              MD.shareDaily({ game: 'memory', gameName: '기억력 짝 맞추기', seed: state.seed, time: t, moves: state.moves, movesLabel: '뒤집기', dateKey: state.dailyKey, extra: '콤보 ' + state.bestCombo + '연속' });
            } });
            return ex;
          })()
        })
      });
      var wasDaily = state.daily;
      MD.markEnded({ daily: wasDaily, onNew: function () { startGame(state.daily ? diffPref : state.mode, newSeed()); }, onReplay: function () { replaySame(); } });
    };
    MD.celebrate({ cascade: false, onDone: showModal });
  }

  function newSeed() {
    for (var i = 0; i < 40; i++) { var s = (Math.floor(Math.random() * 0xFFFFFFFF) >>> 0); if (s !== 0 && !MD.seedWasCleared('memory', s)) return s; }
    return (Math.floor(Math.random() * 0xFFFFFFFF) >>> 0);
  }
  function replaySame() {
    if (!state) return;
    startGame(state.mode, state.seed, state.dailyKey || null);
  }
  function startDaily(dKey) {
    var dk = (typeof dKey === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(dKey)) ? dKey : MD.dateKey();
    startGame('daily', MD.dailySeedInt('memory', dk), dk);
  }
  function switchDiff(d) {
    diffPref = d; MD.set('memory:diff', d);
    startGame(d, newSeed());
  }

  // ---------- 3단계 이유 설명 힌트 ----------
  function computeHint() {
    if (!state || state.won) return null;
    var n = state.cards.length;
    // 1) 이미 한 번 열어 본 카드 중 짝이 둘 다 기억나는 경우
    var known = {};
    for (var i = 0; i < n; i++) {
      if (state.matched[i] || !state.seen[i]) continue;
      var k = state.cards[i].r + '-' + state.cards[i].s;
      if (known[k] == null) known[k] = i;
      else if (known[k] !== i) return { kind: 'known', a: known[k], b: i };
    }
    // 2) 아직 안 열어 본 카드 둘 (같은 짝)
    var first = {};
    for (var j = 0; j < n; j++) {
      if (state.matched[j]) continue;
      var kk = state.cards[j].r + '-' + state.cards[j].s;
      if (first[kk] == null) first[kk] = j;
      else if (state.seen[j] || state.seen[first[kk]]) {
        // 한 장은 열어 본 카드, 한 장은 처음 보는 카드 → 그 카드를 기억하고 있으면 짝을 짓기 쉬움
        return { kind: 'known', a: first[kk], b: j };
      }
    }
    for (var m = 0; m < n; m++) {
      if (state.matched[m]) continue;
      var k3 = state.cards[m].r + '-' + state.cards[m].s;
      if (first[k3] == null) first[k3] = m;
      else if (first[k3] !== m) return { kind: 'new', a: first[k3], b: m };
    }
    return null;
  }

  var hintExecuting = false;
  function showHint() {
    if (!state || state.won) { MD.toast('판이 끝났습니다 — 새 게임을 시작해 주세요.'); return; }
    if (state.lock) { MD.toast('카드를 다시 뒤집는 중입니다 — 잠깐 뒤에 눌러 주세요.'); return; }
    if (MD.hintBlocked && MD.hintBlocked()) { MD.toast('무힌트 챌린지 중에는 힌트를 쓸 수 없어요 — 챌린지를 끄면 다시 사용할 수 있어요.'); return; }
    state.hintUsed = true;
    var h = computeHint();
    if (!h) { setMsg('지금은 맞힐 수 있는 짝을 찾지 못했어요.'); return; }
    var ca = state.cards[h.a], cb = state.cards[h.b];
    var posA = (h.a + 1) + '번 칸', posB = (h.b + 1) + '번 칸';
    var where, why, answer;
    if (h.kind === 'known') {
      where = '반짝이는 두 카드 — ' + posA + '과 ' + posB + '을 보세요.';
      why = '아까 열었던 ' + cardKo(ca) + ' 카드와 같은 짝(' + cardKo(cb) + ')이 ' + posB + '에 있어요. 두 장을 차례로 뒤집으면 짝이 맞아요.';
      answer = posA + ' 카드를 누르고, 이어서 ' + posB + ' 카드를 누르세요 — 두 카드 모두 반짝이고 있어요.';
    } else {
      where = '반짝이는 두 카드 — ' + posA + '과 ' + posB + '을 보세요.';
      why = '아직 둘 다 열어 보지 않은 카드인데, ' + posA + '과 ' + posB + '이 같은 ' + cardKo(ca) + ' 짝이에요. 하나를 뒤집어 기억한 뒤 짝을 맞히면 돼요.';
      answer = posA + ' 카드를 누르고, 이어서 ' + posB + ' 카드를 누르세요 — 두 카드 모두 반짝이고 있어요.';
    }
    state.hint = { cards: [h.a, h.b], final: false };
    MD.sound('select');
    render();
    // 20261226c · 힌트 문장은 #hintBar(힌트 안내바)에만 표시하고 상태 줄(.status-line)에는 같은 문장을 겹쳐 쓰지 않습니다.
    MD.hintFlow({
      where: where, why: why, answer: answer,
      onStep: function (step) {
        if (!state || state.won) return;
        if (state.hint) state.hint = { cards: [h.a, h.b], final: step >= 2 };
        render();
      }
    });
  }
  function applyHint() {
    var h = computeHint();
    if (!h || !state) return;
    hintExecuting = true;
    MD.cancelHintFlow && MD.cancelHintFlow();
    var a = h.a, b = h.b;
    state.open = [a, b]; state.seen[a] = true; state.seen[b] = true; state.hint = null;
    state.moves += 2;
    if (!state._t0) state._t0 = Date.now();
    evaluate();
    hintExecuting = false;
  }

  // ---------- 입력 이벤트 ----------
  if (boardEl) boardEl.addEventListener('click', function (e) {
    var b = e.target.closest ? e.target.closest('.mem-card') : null;
    if (!b) return;
    var i = +b.dataset.i;
    if (state && state.hint && state.hint.final) { applyHint(); return; }
    onFlip(i);
  });

  if (btnNew) btnNew.addEventListener('click', function () { startGame(state && state.daily ? diffPref : (diffPref), newSeed()); });
  if (btnUndo) btnUndo.addEventListener('click', undo);
  if (btnHint) btnHint.addEventListener('click', showHint);
  if (btnDaily) btnDaily.addEventListener('click', function () { startDaily(); });
  if (btnEasy) btnEasy.addEventListener('click', function () { switchDiff('easy'); });
  if (btnMed) btnMed.addEventListener('click', function () { switchDiff('normal'); });
  if (btnHard) btnHard.addEventListener('click', function () { switchDiff('hard'); });

  document.addEventListener('keydown', function (e) {
    if (!state || state.won) return;
    if (e.target && /INPUT|TEXTAREA|SELECT/.test(e.target.tagName)) return;
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'z') { e.preventDefault(); undo(); return; }
    if (e.ctrlKey || e.metaKey || e.altKey) return;
    if (e.key >= '1' && e.key <= '9') {
      var idx = +e.key - 1;
      if (idx < state.cards.length) { e.preventDefault(); onFlip(idx); }
    }
  });

  window.addEventListener('resize', function () { if (state) { applySize(); } });
  window.MD_LAYOUT_REFRESH = function () { if (state) applySize(); };
  tickTimer = setInterval(function () { if (state && !state.won) stats(); }, 500);

  MD.setChallengeHooks && MD.setChallengeHooks({
    freeze: function () {
      if (!state || state.won) return false;
      stopTimer(); state.won = true;
      MD.cancelHintFlow && MD.cancelHintFlow();
      clearSave(); render(); stats();
      return true;
    },
    onNew: function () { startGame(diffPref, newSeed()); },
    onReplay: function () { replaySame(); }
  });
  MD.setRestartGuard(function () { return (state && !state.won && state.moves >= 3) ? state.moves : 0; });

  // ---------- 시작 ----------
  var didInit = false;
  var initScene = MD.takeSceneFromQuery('memory');
  if (initScene) {
    var okScene = restoreFromSave(initScene.state);
    if (!okScene) startDaily();
    else MD.toast('📌 저장한 장면을 불러왔습니다 — 이어서 해 보세요.');
    didInit = true;
  }
  var initShare = MD.shareQuery();
  if (!didInit && initShare.has) {
    var shMode = DIFFS[initShare.mode] ? initShare.mode : (initShare.daily ? 'daily' : diffPref);
    startGame(shMode === 'daily' ? 'daily' : shMode, initShare.seed, shMode === 'daily' ? (initShare.daily || MD.dateKey()) : null);
    MD.toast('🔗 공유된 판으로 시작했습니다 — 같은 판에 도전해 보세요.');
    didInit = true;
  }
  if (!didInit) {
    var savedGame = MD.get(SAVE_KEY, null);
    var restoredSaved = false;
    if (savedGame && !savedGame.won) restoredSaved = restoreFromSave(savedGame);
    if (restoredSaved) {
      MD.toast('↩ 저장해 둔 판을 이어서 엽니다.');
    } else {
      var initDaily = MD.dailyFromQuery();
      if (initDaily && initDaily !== MD.dateKey()) {
        startDaily(initDaily);
        MD.toast('📅 ' + MD.dateLabel(initDaily) + ' 도전 — 그날의 공용 판을 불러왔습니다.');
      } else {
        var sdToday = MD.dailySeedInt('memory');
        if (!MD.isDailyDone('memory') && !MD.seedWasCleared('memory', sdToday)) startDaily();
        else {
          startGame(diffPref, newSeed());
          MD.toast('오늘의 도전을 이미 완료했어요 — 새 판을 시작합니다.');
        }
      }
    }
  }

  MD.setSceneProvider(function () {
    if (!state || state.won) return null;
    var label = state.daily ? ((state.dailyKey && state.dailyKey !== MD.dateKey()) ? MD.dateLabel(state.dailyKey) + ' 도전' : '오늘의 도전') : diffOf(state.mode).name;
    return { game: 'memory', title: '기억력 짝 맞추기', note: label + ' · ' + state.pairsFound + ' / ' + state.pairs + '쌍 · ' + MD.fmtTime(getElapsed()), state: serializeSave() };
  });
  MD.setShareInfo(function () {
    if (!state) return null;
    var modeKey = state.daily ? 'daily' : state.mode;
    var label = state.daily ? ((state.dailyKey && state.dailyKey !== MD.dateKey()) ? MD.dateLabel(state.dailyKey) + ' 도전' : '오늘의 도전') : diffOf(state.mode).name;
    return { game: 'memory', gameName: '기억력 짝 맞추기', seed: state.seed, mode: modeKey, modeLabel: label, daily: !!state.daily, dateKey: state.dailyKey || undefined };
  });
  window.addEventListener('pagehide', function () { if (state && !state.won) persistSave(); });
  document.addEventListener('visibilitychange', function () { if (document.hidden && state && !state.won) persistSave(); });

  // =====================================================================
  // 📖 배우기 — 기억력 짝 맞추기 실전 튜토리얼 (초보자 눈높이 4단계)
  // =====================================================================
  var TUT_CARDS = [
    { r: 7, s: 1 }, { r: 12, s: 0 }, { r: 3, s: 2 }, { r: 7, s: 1 },
    { r: 1, s: 3 }, { r: 12, s: 0 }, { r: 5, s: 1 }, { r: 1, s: 3 }
  ];
  function tutBuildState() {
    var cards = TUT_CARDS.map(function (c, k) { return { r: c.r, s: c.s, pair: k }; });
    return {
      mode: 'normal', daily: false, dailyKey: null, seed: 0, cols: 4, rows: 2, pairs: 4, cards: cards,
      open: [], matched: new Array(8).fill(false), seen: new Array(8).fill(false),
      moves: 0, pairsFound: 0, combo: 0, bestCombo: 0, elapsed: 0, won: false, _t0: null,
      lock: false, hint: null, hintUsed: false, lastPair: null, tut: true
    };
  }
  var tutSaved = null;
  function tutEnter() {
    if (MD.cancelHintFlow) MD.cancelHintFlow();
    MD.hideOverlay(overlay);
    tutSaved = { state: state, history: history.slice() };
    state = tutBuildState(); history = [];
    render(); setMsg('배우기 — 반짝이는 카드를 눌러 두 장씩 뒤집어 보세요.');
    stats(); syncButtons();
  }
  function tutExit() {
    if (tutSaved) { state = tutSaved.state; history = tutSaved.history; tutSaved = null; }
    MD.hideOverlay(overlay); render(); stats(); syncButtons();
  }
  function tutRestart() { state = tutBuildState(); history = []; render(); setMsg('배우기 — 반짝이는 카드를 눌러 두 장씩 뒤집어 보세요.'); stats(); syncButtons(); }
  function tutPlayReal() { startGame(diffPref, newSeed()); }
  function tutIs(v) { return !!(state && state.tut && v); }
  function tutCard(i) { return boardEl ? boardEl.querySelector('.mem-card[data-i="' + i + '"]') : null; }

  var tutSteps = [
    {
      tag: '첫 카드 뒤집기',
      what: '반짝이는 왼쪽 위 카드(1번 칸)를 눌러 뒤집어 보세요. 카드가 뒤집히며 무늬와 숫자가 보여요.',
      why: '기억력 짝 맞추기는 카드를 두 장씩 뒤집어 같은 카드 두 장을 찾는 놀이예요. 먼저 어떤 카드인지 한 장 열어 봐요.',
      targetLabel: '1번 칸 카드',
      phase: function () { return state.open.length ? 2 : 1; },
      pointer: function () { return state.open.length ? '② 이제 같은 짝 카드를 찾으세요' : '① 1번 칸 카드를 누르세요'; },
      targets: function () { return state.open.length ? tutCard(0) : tutCard(0); },
      allow: function (el) { return !!(el && el.closest && el.closest('.mem-card[data-i="0"]')); },
      key: function (e) { return e.key === '1'; },
      done: function () { return tutIs(state.seen[0] === true || state.matched[0]); },
      wrong: function () { return '지금은 반짝이는 1번 칸 카드를 먼저 누르세요.'; }
    },
    {
      tag: '짝 카드 찾기',
      what: '1번 칸에서 본 카드와 같은 카드를 찾아 뒤집으세요. 이 판에서는 오른쪽 위 카드(4번 칸)가 같은 짝이에요.',
      why: '1번 칸 카드와 4번 칸 카드는 같은 하트 7이에요. 두 장이 모두 열려 있으면 짝이 맞아 반짝이며 사라져요.',
      targetLabel: '4번 칸 카드',
      phase: function () { return state.open.indexOf(0) !== -1 && state.open.length === 1 ? 2 : 1; },
      pointer: function () { return state.open.indexOf(0) !== -1 ? '② 4번 칸 카드를 누르세요' : '① 1번 칸 카드를 누르세요'; },
      targets: function () { return tutCard(state.open.indexOf(0) !== -1 ? 3 : 0); },
      allow: function (el) {
        if (!el || !el.closest) return false;
        if (state.open.indexOf(0) !== -1) return !!el.closest('.mem-card[data-i="3"]');
        return !!el.closest('.mem-card[data-i="0"]');
      },
      key: function (e) {
        if (state.open.indexOf(0) !== -1) return e.key === '4';
        return e.key === '1';
      },
      done: function () { return tutIs(state.matched[0] && state.matched[3]); },
      wrong: function () {
        if (state.open.indexOf(0) === -1) return '지금은 1번 칸 카드를 먼저 누르세요.';
        return '4번 칸 카드가 1번 칸 카드와 같은 짝이에요. 반짝이는 카드를 누르세요.';
      }
    },
    {
      tag: '다른 카드 기억하기',
      what: '이번에는 서로 다른 카드 두 장을 뒤집어 보세요. 2번 칸 카드(스페이드 Q)를 누르고, 이어서 7번 칸 카드(하트 5)를 누르세요.',
      why: '짝이 아닌 두 카드는 잠깐 보여준 뒤 다시 뒤집혀요. 이때 어떤 카드가 어디에 있었는지 기억해 두면 다음에 짝을 맞힐 수 있어요.',
      targetLabel: '2번 칸 → 7번 칸',
      phase: function () { return state.open.indexOf(1) !== -1 ? 2 : 1; },
      pointer: function () { return state.open.indexOf(1) !== -1 ? '② 이어서 7번 칸 카드를 누르세요' : '① 2번 칸 카드를 누르세요'; },
      targets: function () { return tutCard(state.open.indexOf(1) !== -1 ? 6 : 1); },
      allow: function (el) {
        if (!el || !el.closest) return false;
        if (state.open.indexOf(1) !== -1) return !!el.closest('.mem-card[data-i="6"]');
        return !!el.closest('.mem-card[data-i="1"]');
      },
      key: function (e) {
        if (state.open.indexOf(1) !== -1) return e.key === '7';
        return e.key === '2';
      },
      done: function () { return tutIs(state.seen[1] && state.seen[6] && state.lock !== undefined && state.open.length === 0); },
      wrong: function () {
        if (state.open.indexOf(1) === -1) return '지금은 반짝이는 2번 칸 카드를 먼저 누르세요.';
        return '이어서 7번 칸 카드를 누르세요 — 서로 다른 카드라서 잠깐 보인 뒤 다시 뒤집혀요.';
      },
      onDone: function () { state.lock = false; state.open = []; render(); }
    },
    {
      tag: '기억으로 짝 맞히기',
      what: '방금 본 카드의 짝을 기억으로 맞혀 보세요. 2번 칸에서 본 스페이드 Q와 같은 짝 — 6번 칸 카드를 눌러 보세요.',
      why: '아까 2번 칸에서 스페이드 Q를 보았죠? 같은 스페이드 Q는 6번 칸에 있었어요. 기억을 떠올려 6번 칸 카드를 누르면 짝이 완성돼요.',
      targetLabel: '6번 칸 카드',
      phase: function () { return state.open.indexOf(1) !== -1 ? 2 : 1; },
      pointer: function () { return state.open.indexOf(1) !== -1 ? '② 6번 칸 카드를 누르세요' : '① 2번 칸 카드를 누르세요'; },
      targets: function () { return tutCard(state.open.indexOf(1) !== -1 ? 5 : 1); },
      allow: function (el) {
        if (!el || !el.closest) return false;
        if (state.open.indexOf(1) !== -1) return !!el.closest('.mem-card[data-i="5"]');
        return !!el.closest('.mem-card[data-i="1"]');
      },
      key: function (e) {
        if (state.open.indexOf(1) !== -1) return e.key === '6';
        return e.key === '2';
      },
      done: function () { return tutIs(state.matched[1] && state.matched[5]); },
      wrong: function () {
        if (state.open.indexOf(1) === -1) return '지금은 2번 칸 카드를 먼저 누르세요.';
        return '6번 칸 카드가 2번 칸 카드와 같은 짝이에요. 반짝이는 카드를 누르세요.';
      }
    },
    { final: true, doneText: '두 장 뒤집어 같은 짝 찾기, 다른 카드 기억하기, 기억으로 짝 맞히기까지 해 봤어요. 이제 실전 판에 도전해 보세요!' }
  ];

  MD.tutorial.register({
    game: 'memory', steps: tutSteps,
    mount: function () { return boardEl; },
    enter: tutEnter, exit: tutExit, restart: tutRestart, playReal: tutPlayReal
  });
  var btnLearn = document.getElementById('btn-learn');
  if (btnLearn) btnLearn.addEventListener('click', function () { MD.tutorial.toggle(); });

  if (/[?&]test=1\b/.test(window.location.search)) {
    window.__mdTest = {
      state: function () { return state; },
      hint: function () { return computeHint(); },
      showHint: showHint,
      flip: function (i) { onFlip(i); },
      win: function () { if (state && !state.won) win(); },
      saved: function () { return MD.get(SAVE_KEY, null); },
      sceneState: function () { return serializeSave(); },
      replaySame: function () { replaySame(); },
      restoreSave: function (sv) { return restoreFromSave(sv); },
      applyHint: applyHint
    };
  }
})();
