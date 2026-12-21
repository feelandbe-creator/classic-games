// =========================================================================
// MindDeck — 게임 공통 유틸리티 (100% 자체 구현 · 외부 라이브러리 없음)
//  · 트럼프 카드 모델 · SVG 수트 심볼 · 시드 난수/셔플
//  · localStorage 기록(승수·연승·최고 기록·최근 기록·데일리 완료)
//  · 토스트 · 결과 오버레이 · 시간 표기 · 드래그 고스트
// =========================================================================
(function () {
  'use strict';

  var SUITS = [
    { k: 'S', name: '스페이드', color: 'black' },
    { k: 'H', name: '하트', color: 'red' },
    { k: 'D', name: '다이아', color: 'red' },
    { k: 'C', name: '클럽', color: 'black' }
  ];
  var RANK = ['', 'A', '2', '3', '4', '5', '6', '7', '8', '9', '10', 'J', 'Q', 'K'];
  var GAME_NAMES = {
    freecell: '프리셀', klondike: '클론다이크', spider: '스파이더',
    sudoku: '스도쿠', minesweeper: '지뢰찾기'
  };

  var SUIT_PATHS = {
    S: 'M12 2.2C9.4 5.7 4 8.8 4 12.9c0 2.7 2.1 4.3 4.3 4.3 1.4 0 2.7-.7 3.3-1.8-.2 2.7-1.3 4.7-3 6.4h6.8c-1.7-1.7-2.8-3.7-3-6.4.6 1.1 1.9 1.8 3.3 1.8 2.2 0 4.3-1.6 4.3-4.3 0-4.1-5.4-7.2-8-10.7Z',
    H: 'M12 20.8S4.6 16.2 2.5 11.8C1 8.3 3.2 4.6 6.9 4.6c2 0 3.7 1 5.1 2.6 1.4-1.6 3.1-2.6 5.1-2.6 3.7 0 5.9 3.7 4.4 7.2-2.1 4.4-9.5 9-9.5 9Z',
    D: 'M12 2.2 20.2 12 12 21.8 3.8 12Z',
    C: 'M12 2.3c-1.9 0-3.4 1.5-3.4 3.4 0 .6.1 1.1.4 1.6-.5-.2-1-.3-1.6-.3-1.9 0-3.4 1.5-3.4 3.4s1.5 3.4 3.4 3.4c1.3 0 2.4-.7 3-1.7-.1 2.6-1.2 4.9-2.8 6.6h8.8c-1.6-1.7-2.7-4-2.8-6.6.6 1 1.7 1.7 3 1.7 1.9 0 3.4-1.5 3.4-3.4s-1.5-3.4-3.4-3.4c-.6 0-1.1.1-1.6.3.3-.5.4-1 .4-1.6 0-1.9-1.5-3.4-3.4-3.4Z'
  };

  function suitSVG(s) {
    var k = typeof s === 'number' ? SUITS[s].k : s;
    return '<svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="' + SUIT_PATHS[k] + '"/></svg>';
  }
  function isRed(s) { return s === 1 || s === 2; }
  function cardName(c) { return RANK[c.r] + SUITS[c.s].k; }
  function cardText(c) { return RANK[c.r] + (c.s === 0 ? '♠' : c.s === 1 ? '♥' : c.s === 2 ? '♦' : '♣'); }

  // 52장 트럼프 덱 (id: 'S1' ... 'C13') — suit 0=스페이드, 1=하트, 2=다이아, 3=클럽
  function makeDeck(copies) {
    copies = copies || 1;
    var deck = [];
    for (var c = 0; c < copies; c++) {
      for (var s = 0; s < 4; s++) {
        for (var r = 1; r <= 13; r++) deck.push({ id: 'ABCD'[s] + r + (c ? '-' + c : ''), r: r, s: s });
      }
    }
    return deck;
  }

  // ---- 시드 난수 (결정론적: 같은 번호 → 같은 판) ----
  function mulberry32(a) {
    a = a >>> 0;
    return function () {
      a = (a + 0x6D2B79F5) >>> 0;
      var t = a;
      t = Math.imul(t ^ (t >>> 15), t | 1);
      t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }
  function hashStr(str) {
    var h = 2166136261 >>> 0;
    for (var i = 0; i < str.length; i++) {
      h ^= str.charCodeAt(i);
      h = Math.imul(h, 16777619) >>> 0;
    }
    return h >>> 0;
  }
  function shuffle(arr, rng) {
    for (var i = arr.length - 1; i > 0; i--) {
      var j = Math.floor(rng() * (i + 1));
      var t = arr[i]; arr[i] = arr[j]; arr[j] = t;
    }
    return arr;
  }

  function pad2(n) { return (n < 10 ? '0' : '') + n; }
  function dateKey(d) {
    d = d || new Date();
    return d.getFullYear() + '-' + pad2(d.getMonth() + 1) + '-' + pad2(d.getDate());
  }
  function prevDateKey(d) {
    var x = d ? new Date(d.getTime()) : new Date();
    x.setDate(x.getDate() - 1);
    return dateKey(x);
  }
  function dateLabel(key) {
    var p = key.split('-');
    return Number(p[1]) + '월 ' + Number(p[2]) + '일';
  }
  function dailyNumber(game, dk) {
    dk = dk || dateKey();
    return (hashStr('minddeck:' + game + ':' + dk) % 1000000) + 1;
  }
  function dailySeedInt(game, dk) {
    dk = dk || dateKey();
    return hashStr('minddeck:' + game + ':' + dk) >>> 0;
  }

  // ---- localStorage 래퍼 ----
  var PREFIX = 'md:';
  function readJSON(key, fallback) {
    try {
      var raw = window.localStorage.getItem(PREFIX + key);
      if (!raw) return fallback;
      var v = JSON.parse(raw);
      return v == null ? fallback : v;
    } catch (e) { return fallback; }
  }
  function writeJSON(key, value) {
    try { window.localStorage.setItem(PREFIX + key, JSON.stringify(value)); } catch (e) { /* 저장 불가 환경 무시 */ }
  }
  function get(key, fallback) { return readJSON(key, fallback); }
  function set(key, value) { writeJSON(key, value); }

  // ---- 통계·기록 ----
  var STATS_KEY = 'stats';
  var RECENT_KEY = 'recent';
  function blankStats() {
    return {
      freecell: { wins: 0, streak: 0, bestStreak: 0, bestTime: null, lastWinDate: '' },
      klondike: { wins: 0, streak: 0, bestStreak: 0, bestTime: null, lastWinDate: '' },
      spider:   { wins: 0, streak: 0, bestStreak: 0, bestTime: null, lastWinDate: '' },
      sudoku:   { wins: 0, bestTime: {} },
      minesweeper: { wins: 0, bestTime: {} },
      daily: {}
    };
  }
  function getStats() {
    var s = readJSON(STATS_KEY, null);
    if (!s || typeof s !== 'object') s = blankStats();
    var b = blankStats();
    for (var k in b) if (s[k] == null) s[k] = b[k];
    return s;
  }
  function saveStats(s) { writeJSON(STATS_KEY, s); }

  // 승리 기록. opts: { time(초), mode(문자열), daily(불리언), dateKey }
  function recordWin(game, opts) {
    opts = opts || {};
    var s = getStats();
    var g = s[game] || (s[game] = { wins: 0 });
    var dk = opts.dateKey || dateKey();
    g.wins = (g.wins || 0) + 1;
    if (game === 'freecell' || game === 'klondike' || game === 'spider') {
      if (g.lastWinDate === dk || g.lastWinDate === prevDateKey(new Date(dk + 'T12:00:00'))) {
        g.streak = (g.streak || 0) + 1;
      } else g.streak = 1;
      g.bestStreak = Math.max(g.bestStreak || 0, g.streak);
      g.lastWinDate = dk;
    }
    if (typeof opts.time === 'number' && opts.time >= 0) {
      if (game === 'sudoku' || game === 'minesweeper') {
        if (!g.bestTime) g.bestTime = {};
        var mk = opts.mode || 'default';
        if (g.bestTime[mk] == null || opts.time < g.bestTime[mk]) g.bestTime[mk] = opts.time;
      } else {
        if (g.bestTime == null || opts.time < g.bestTime) g.bestTime = opts.time;
      }
    }
    if (opts.daily) {
      if (!s.daily) s.daily = {};
      if (!s.daily[dk]) s.daily[dk] = {};
      s.daily[dk][game] = 'win';
    }
    saveStats(s);
    addRecent({ game: game, label: opts.label || GAME_NAMES[game] || game, result: 'win', time: opts.time, date: dk, daily: !!opts.daily });
  }
  function recordLose(game, opts) {
    opts = opts || {};
    var dk = opts.dateKey || dateKey();
    addRecent({ game: game, label: opts.label || GAME_NAMES[game] || game, result: 'lose', time: opts.time, date: dk, daily: !!opts.daily });
  }
  // 진행 중인 판을 버리고 새 게임을 시작할 때 연승 초기화
  function resetStreak(game) {
    var s = getStats();
    if (s[game] && s[game].streak) { s[game].streak = 0; saveStats(s); }
  }
  function addRecent(entry) {
    var list = readJSON(RECENT_KEY, []);
    if (!Array.isArray(list)) list = [];
    entry.ts = Date.now();
    list.unshift(entry);
    if (list.length > 8) list = list.slice(0, 8);
    writeJSON(RECENT_KEY, list);
  }
  function getRecent() {
    var list = readJSON(RECENT_KEY, []);
    return Array.isArray(list) ? list : [];
  }
  function isDailyDone(game, dk) {
    var s = getStats();
    return !!(s.daily && s.daily[dk || dateKey()] && s.daily[dk || dateKey()][game] === 'win');
  }

  // ---- 표시 도우미 ----
  function fmtTime(sec) {
    if (sec == null || isNaN(sec)) return '—';
    sec = Math.max(0, Math.floor(sec));
    var h = Math.floor(sec / 3600), m = Math.floor((sec % 3600) / 60), ss = sec % 60;
    if (h > 0) return h + ':' + pad2(m) + ':' + pad2(ss);
    return pad2(m) + ':' + pad2(ss);
  }
  function toast(msg) {
    var el = document.getElementById('toast');
    if (!el) return;
    el.textContent = msg;
    el.classList.add('show');
    clearTimeout(toast._t);
    toast._t = setTimeout(function () { el.classList.remove('show'); }, 2200);
  }

  // ---- 결과 오버레이 ----
  // opts: { icon, title, text, stats:[{label,value}], buttons:[{label, cls, onClick}] }
  function showOverlay(el, opts) {
    if (!el) return;
    var html = '<div class="overlay-card" role="dialog" aria-modal="true" aria-label="' + (opts.title || '결과') + '">';
    html += '<div class="ov-ico" aria-hidden="true">' + (opts.icon || '🎉') + '</div>';
    html += '<h3>' + (opts.title || '') + '</h3>';
    if (opts.text) html += '<p>' + opts.text + '</p>';
    if (opts.stats && opts.stats.length) {
      html += '<div class="overlay-stats">';
      opts.stats.forEach(function (st) {
        html += '<span class="stat-pill">' + st.label + ' <b>' + st.value + '</b></span>';
      });
      html += '</div>';
    }
    html += '<div class="overlay-actions"></div></div>';
    el.innerHTML = html;
    el.hidden = false;
    var actions = el.querySelector('.overlay-actions');
    (opts.buttons || []).forEach(function (b) {
      var btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'btn ' + (b.cls || '');
      btn.textContent = b.label;
      btn.addEventListener('click', b.onClick);
      actions.appendChild(btn);
    });
  }
  function hideOverlay(el) {
    if (!el) return;
    el.hidden = true;
    el.innerHTML = '';
  }

  // ---- 카드 DOM ----
  function createCardEl(card, faceUp) {
    var el = document.createElement('div');
    el.className = 'playing-card' + (faceUp ? (isRed(card.s) ? ' red' : '') : ' back');
    if (faceUp) {
      el.innerHTML = '<span class="c-tl"><b>' + RANK[card.r] + '</b>' + suitSVG(card.s) + '</span>' +
        '<span class="c-mid">' + suitSVG(card.s) + '</span>';
    }
    el.dataset.card = card.r + '-' + card.s;
    return el;
  }

  function suitSymbol(s) { return '<svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="' + SUIT_PATHS[SUITS[s].k] + '"/></svg>'; }

  // ---- 보드 폭 계산 ----
  // 부모 .game-board 의 바깥(.board-scroll) 폭을 기준으로 카드 한 장의 폭(cw)을 구합니다.
  // (보드는 내용에 맞춰 줄어들기 때문에 보드 자체가 아니라 스크롤 컨테이너의 폭을 잰다)
  function calcCardWidth(board, cols, gap, min, max) {
    var host = (board && board.parentElement) ? board.parentElement : board;
    var bw = host ? host.clientWidth : 0;
    if (!bw) bw = 360;
    // 모바일(<=720px)은 게임판 좌우 패딩을 3px로 최소화해 카드 폭·터치 영역을 최대로 확보
    var pad = bw <= 720 ? 3 : 14;
    var avail = bw - pad * 2;
    // 어떤 화면 폭에서도 열이 잘리거나 가로 스크롤이 생기지 않도록 가용 폭 안에 맞춘다.
    var fit = Math.floor((avail - gap * (cols - 1)) / cols);
    var cw = Math.max(12, Math.min(max, fit));
    return { cw: cw, ch: Math.round(cw * 1.4), pad: pad, bw: bw };
  }

  // ---- 모바일 · 원탭 이동 설정 ----
  // 모바일(폭 <= 720px 또는 터치 기기)에서는 기본 ON, 데스크톱에서는 기본 OFF.
  // 사용자가 '원탭 이동' 단추로 바꾼 값은 localStorage['md:onepoint'] 에 저장된다.
  function isMobileLike() {
    try {
      if (window.matchMedia) {
        if (window.matchMedia('(max-width: 720px)').matches) return true;
        if (window.matchMedia('(pointer: coarse)').matches) return true;
      }
    } catch (e) { /* noop */ }
    return (window.innerWidth || 1024) <= 720;
  }
  function oneTapOn() {
    var v = get('onepoint', null);
    if (v === true || v === 1 || v === '1' || v === 'on') return true;
    if (v === false || v === 0 || v === '0' || v === 'off') return false;
    return isMobileLike();
  }
  function bindOneTapToggle(btn, onChange) {
    if (!btn) return;
    function sync() {
      var on = oneTapOn();
      btn.setAttribute('aria-pressed', on ? 'true' : 'false');
      btn.classList.toggle('on', on);
    }
    btn.addEventListener('click', function () {
      var next = !oneTapOn();
      set('onepoint', next ? '1' : '0');
      sync();
      if (onChange) onChange(next);
      toast(next ? '원탭 이동 켜짐 — 카드를 한 번만 탭하면 알맞은 곳으로 자동 이동합니다.' : '원탭 이동 꺼짐 — 카드를 탭해 선택한 뒤 대상을 탭하세요.');
    });
    sync();
  }

  // ---- 드래그 고스트 (손가락·마우스 공용) ----
  function showGhost(cards, faceUps, x, y, offsets, cw) {
    var ghost = document.createElement('div');
    ghost.className = 'drag-ghost';
    ghost.style.width = cw + 'px';
    for (var i = 0; i < cards.length; i++) {
      var c = createCardEl(cards[i], faceUps[i]);
      c.style.top = (offsets ? offsets[i] : i * 22) + 'px';
      c.style.position = 'absolute';
      ghost.appendChild(c);
    }
    document.body.appendChild(ghost);
    ghost._ox = cw * 0.5; ghost._oy = cw * 0.7;
    moveGhost(ghost, x, y);
    return ghost;
  }
  function moveGhost(ghost, x, y) {
    if (!ghost) return;
    ghost.style.transform = 'translate(' + Math.round(x - ghost._ox) + 'px,' + Math.round(y - ghost._oy) + 'px)';
  }
  function removeGhost(ghost) { if (ghost && ghost.parentNode) ghost.parentNode.removeChild(ghost); }

  function closestEl(x, y, selector) {
    var el = document.elementFromPoint(x, y);
    if (!el || !el.closest) return null;
    return el.closest(selector);
  }

  window.MD = {
    SUITS: SUITS, RANK: RANK, GAME_NAMES: GAME_NAMES,
    suitSVG: suitSVG, suitSymbol: suitSymbol, isRed: isRed, cardName: cardName, cardText: cardText,
    makeDeck: makeDeck, mulberry32: mulberry32, hashStr: hashStr, shuffle: shuffle,
    dateKey: dateKey, prevDateKey: prevDateKey, dateLabel: dateLabel,
    dailyNumber: dailyNumber, dailySeedInt: dailySeedInt,
    get: get, set: set, getStats: getStats, recordWin: recordWin, recordLose: recordLose,
    resetStreak: resetStreak, getRecent: getRecent, isDailyDone: isDailyDone,
    fmtTime: fmtTime, toast: toast, showOverlay: showOverlay, hideOverlay: hideOverlay,
    createCardEl: createCardEl, calcCardWidth: calcCardWidth,
    isMobileLike: isMobileLike, oneTapOn: oneTapOn, bindOneTapToggle: bindOneTapToggle,
    showGhost: showGhost, moveGhost: moveGhost, removeGhost: removeGhost, closestEl: closestEl
  };
})();
