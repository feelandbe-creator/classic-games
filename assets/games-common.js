// =========================================================================
// MindDeck — 게임 공통 유틸리티 (100% 자체 구현 · 외부 라이브러리 없음)
//  · 트럼프 카드 모델 · SVG 수트 심볼 · 자체 미니멀 코트 엠블럼
//  · 시드 난수/셔플 · localStorage 기록(승수·연승·최고 기록·최근 기록·데일리 완료)
//  · 토스트 · 결과 오버레이 · 시간 표기 · 점수 계산
//  · 드래그 고스트(60fps 추적 · scale(1.03) · 깊은 그림자) · 드롭 스냅 하이라이트
//  · FLIP 날아가는 이동 애니메이션 · 카드 뒤집힘 공개 애니메이션
//  · Web Audio 효과음 합성(음소거 토글) · 승리 콘페티 + 카드 폭포(canvas)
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
    sudoku: '스도쿠', minesweeper: '지뢰찾기', mahjong: '마작 솔리테어',
    shisensho: '사천성', gomoku: '오목'
  };

  var SUIT_PATHS = {
    S: 'M12 2.2C9.4 5.7 4 8.8 4 12.9c0 2.7 2.1 4.3 4.3 4.3 1.4 0 2.7-.7 3.3-1.8-.2 2.7-1.3 4.7-3 6.4h6.8c-1.7-1.7-2.8-3.7-3-6.4.6 1.1 1.9 1.8 3.3 1.8 2.2 0 4.3-1.6 4.3-4.3 0-4.1-5.4-7.2-8-10.7Z',
    H: 'M12 20.8S4.6 16.2 2.5 11.8C1 8.3 3.2 4.6 6.9 4.6c2 0 3.7 1 5.1 2.6 1.3-1.6 3.1-2.6 5.1-2.6 3.7 0 5.9 3.7 4.4 7.2-2.1 4.4-9.5 9-9.5 9Z',
    D: 'M12 2.2 20.2 12 12 21.8 3.8 12Z',
    C: 'M12 2.3c-1.9 0-3.4 1.5-3.4 3.4 0 .6.1 1.1.4 1.6-.5-.2-1-.3-1.6-.3-1.9 0-3.4 1.5-3.4 3.4s1.5 3.4 3.4 3.4c1.3 0 2.4-.7 3-1.7-.1 2.6-1.2 4.9-2.8 6.6h8.8c-1.6-1.7-2.7-4-2.8-6.6.6 1 1.7 1.7 3 1.7 1.9 0 3.4-1.5 3.4-3.4s-1.5-3.4-3.4-3.4c-.6 0-1.1.1-1.6.3.3-.5.4-1 .4-1.6 0-1.9-1.5-3.4-3.4-3.4Z'
  };

  // J/Q/K 코트 카드 — 외부 이미지 없이 직접 그린 미니멀 벡터 엠블럼
  var COURT_EMBLEM = {
    11: '<svg viewBox="0 0 48 56" fill="currentColor" aria-hidden="true">' +
        '<path d="M24 7.5c5.8 4.8 9 11.4 8.2 20.5-4.6-1.6-8.2-4.8-10.4-9.4-1.6 4.6-4.4 8-8.8 10.2-.2-8.6 3-16.4 11-21.3Z"/>' +
        '<path d="M27.6 30.8c2.6.6 4.6 2 6.2 4.4-3.4 1.4-7 1.6-10.8.4l4.6-4.8Z" opacity=".72"/>' +
        '<text x="24" y="51" text-anchor="middle" font-family="Georgia,\'Times New Roman\',serif" font-weight="800" font-size="19">J</text>' +
        '</svg>',
    12: '<svg viewBox="0 0 48 56" fill="currentColor" aria-hidden="true">' +
        '<path d="M24 8.2c2.3-3.4 7.4-2.4 7.4 2 0 3.4-4.6 6.4-7.4 9.6-2.8-3.2-7.4-6.2-7.4-9.6 0-4.4 5.1-5.4 7.4-2Z"/>' +
        '<path d="M9 26.2c4.2 4 9.7 5.6 15 5.6s10.8-1.6 15-5.6l-2.6 10.6H11.6L9 26.2Z"/>' +
        '<circle cx="9.6" cy="24.8" r="2.2"/><circle cx="38.4" cy="24.8" r="2.2"/>' +
        '<text x="24" y="51.5" text-anchor="middle" font-family="Georgia,\'Times New Roman\',serif" font-weight="800" font-size="19">Q</text>' +
        '</svg>',
    13: '<svg viewBox="0 0 48 56" fill="currentColor" aria-hidden="true">' +
        '<path d="M8.6 25.4 9.9 14.8l6.7 6.2L24 9.2l7.4 11.8 6.7-6.2 1.3 10.6-4.6 3.3H13.2l-4.6-3.3Z"/>' +
        '<circle cx="9.9" cy="13.4" r="2.4"/><circle cx="24" cy="7.8" r="2.6"/><circle cx="38.1" cy="13.4" r="2.4"/>' +
        '<path d="M13.4 31h21.2l-1.6 4.2H15l-1.6-4.2Z" opacity=".78"/>' +
        '<text x="24" y="51.5" text-anchor="middle" font-family="Georgia,\'Times New Roman\',serif" font-weight="800" font-size="19">K</text>' +
        '</svg>'
  };

  function suitSVG(s) {
    var k = typeof s === 'number' ? SUITS[s].k : s;
    return '<svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="' + SUIT_PATHS[k] + '"/></svg>';
  }
  function isRed(s) { return s === 1 || s === 2; }
  function cardName(c) { return RANK[c.r] + SUITS[c.s].k; }
  function cardText(c) { return RANK[c.r] + (c.s === 0 ? '♠' : c.s === 1 ? '♥' : c.s === 2 ? '♦' : '♣'); }

  // 52장 트럼프 덱 (id: '1-0' ... '13-3') — suit 0=스페이드, 1=하트, 2=다이아, 3=클럽
  function makeDeck(copies) {
    copies = copies || 1;
    var deck = [];
    for (var c = 0; c < copies; c++) {
      for (var s = 0; s < 4; s++) {
        for (var r = 1; r <= 13; r++) deck.push({ id: r + '-' + s + (c ? '-' + c : ''), r: r, s: s });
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
  var DAY_KEEP = 21; // 일자별 전적 보관 일수(오늘 화면용 · 누적은 byMode에 계속 보관)
  var GAME_IDS = ['freecell', 'klondike', 'spider', 'sudoku', 'minesweeper', 'mahjong', 'shisensho', 'gomoku'];
  // 게임별 난이도·모드 구분 (홈 '게임 전적'과 게임 내 기록이 같은 기준을 쓴다)
  var GAME_MODES = {
    freecell: [ { id: 'standard', name: '기본' }, { id: 'daily', name: '오늘의 도전' } ],
    klondike: [ { id: '1', name: '1장' }, { id: '3', name: '3장' } ],
    spider: [ { id: '1', name: '1무늬' }, { id: '2', name: '2무늬' }, { id: '4', name: '4무늬' } ],
    sudoku: [ { id: 'easy', name: '쉬움' }, { id: 'medium', name: '보통' }, { id: 'hard', name: '어려움' } ],
    minesweeper: [ { id: 'beginner', name: '초급' }, { id: 'intermediate', name: '중급' }, { id: 'expert', name: '고급' } ],
    mahjong: [ { id: 'turtle', name: '거북이' }, { id: 'fortress', name: '성' }, { id: 'pyramid', name: '피라미드' } ],
    shisensho: [ { id: 'standard', name: '기본' }, { id: 'daily', name: '오늘의 도전' } ],
    gomoku: [ { id: 'easy', name: 'AI 초급' }, { id: 'medium', name: 'AI 중급' }, { id: 'expert', name: 'AI 고급' } ]
  };
  var LEGACY_MODE = 'legacy';
  function blankModeEntry() { return { wins: 0, losses: 0, bestTime: null }; }
  // opts.mode/daily를 게임별 난이도(모드) 키 하나로 정규화한다.
  function normalizeMode(game, opts) {
    opts = opts || {};
    var mode = opts.mode == null ? null : String(opts.mode);
    if (game === 'freecell' || game === 'shisensho') {
      if (mode === 'daily' || mode === 'standard') return mode;
      return opts.daily ? 'daily' : 'standard';
    }
    if (game === 'klondike') return mode === '3' ? '3' : '1';
    if (game === 'spider') return (mode === '2' || mode === '4') ? mode : '1';
    if (game === 'sudoku') {
      if (mode === 'daily') return 'medium'; // 오늘의 퍼즐(힌트 32개)은 보통 난이도와 같다
      return (mode === 'easy' || mode === 'hard') ? mode : 'medium';
    }
    if (game === 'minesweeper') return (mode === 'intermediate' || mode === 'expert') ? mode : 'beginner';
    if (game === 'mahjong') return (mode === 'fortress' || mode === 'pyramid') ? mode : 'turtle';
    if (game === 'gomoku') return (mode === 'easy' || mode === 'expert') ? mode : 'medium';
    return mode || 'default';
  }
  function touchMode(container, game, mode) {
    if (!container[game]) container[game] = {};
    if (!container[game][mode]) container[game][mode] = blankModeEntry();
    return container[game][mode];
  }
  function bumpMode(entry, result, time) {
    if (result === 'lose') { entry.losses = (entry.losses || 0) + 1; return; }
    entry.wins = (entry.wins || 0) + 1;
    if (typeof time === 'number' && time >= 0 && (entry.bestTime == null || time < entry.bestTime)) entry.bestTime = time;
  }
  function pruneByDay(s) {
    if (!s.byDay) return;
    var keys = Object.keys(s.byDay).sort();
    while (keys.length > DAY_KEEP) delete s.byDay[keys.shift()];
  }
  // 예전 형식(md:stats의 게임별 합계만 있던 기록)을 모드별 전적과 호환한다.
  // 모드를 알 수 없는 예전 승리·패배는 LEGACY_MODE('이전 기록')로 보존해 합계에서 유실되지 않게 한다.
  function migrateModes(s) {
    var changed = false;
    if (!s.byMode || typeof s.byMode !== 'object') { s.byMode = {}; changed = true; }
    if (!s.byDay || typeof s.byDay !== 'object') { s.byDay = {}; changed = true; }
    GAME_IDS.forEach(function (game) {
      var g = s[game] || {};
      var mm = s.byMode[game] || (s.byMode[game] = {});
      var modeWins = 0, modeLosses = 0;
      for (var mk in mm) {
        if (mk === LEGACY_MODE) continue;
        modeWins += mm[mk].wins || 0;
        modeLosses += mm[mk].losses || 0;
      }
      var legacyWins = Math.max(0, (g.wins || 0) - modeWins);
      var legacyLosses = Math.max(0, (g.losses || 0) - modeLosses);
      // 예전 sudoku·minesweeper 최고 기록(난이도별 객체)을 모드별 최고 기록으로 옮겨 둔다.
      // 예전 기록에는 모드별 승수가 없으므로, 승수가 남아 있는 모드에만 모드 최고 기록으로 붙이고
      // 나머지는 아래 '이전 기록'(legacy) 행의 최고 기록으로만 보존한다.
      if (g.bestTime && typeof g.bestTime === 'object') {
        for (var bk in g.bestTime) {
          var tm = (game === 'sudoku' && bk === 'daily') ? 'medium' : bk;
          var bt = g.bestTime[bk];
          if (typeof bt !== 'number') continue;
          var tEntry = mm[tm];
          if (tEntry && (tEntry.wins || 0) > 0) {
            if (tEntry.bestTime == null || bt < tEntry.bestTime) { tEntry.bestTime = bt; changed = true; }
          } else if (!legacyWins && !legacyLosses) {
            tEntry = mm[tm] || (mm[tm] = blankModeEntry());
            if (tEntry.bestTime == null || bt < tEntry.bestTime) { tEntry.bestTime = bt; changed = true; }
          }
        }
      }
      if (legacyWins || legacyLosses) {
        var lg = mm[LEGACY_MODE] || (mm[LEGACY_MODE] = blankModeEntry());
        var lBest = (typeof g.bestTime === 'number') ? g.bestTime : null;
        if (g.bestTime && typeof g.bestTime === 'object') {
          for (var bk2 in g.bestTime) {
            if (typeof g.bestTime[bk2] === 'number' && (lBest == null || g.bestTime[bk2] < lBest)) lBest = g.bestTime[bk2];
          }
        }
        if (lg.wins !== legacyWins || lg.losses !== legacyLosses || lBest !== lg.bestTime) {
          lg.wins = legacyWins; lg.losses = legacyLosses; lg.bestTime = lBest; changed = true;
        }
      } else if (mm[LEGACY_MODE]) {
        delete mm[LEGACY_MODE]; changed = true;
      }
    });
    return changed;
  }
  function blankStats() {
    return {
      freecell: { wins: 0, streak: 0, bestStreak: 0, bestTime: null, lastWinDate: '' },
      klondike: { wins: 0, streak: 0, bestStreak: 0, bestTime: null, lastWinDate: '' },
      spider:   { wins: 0, streak: 0, bestStreak: 0, bestTime: null, lastWinDate: '' },
      sudoku:   { wins: 0, bestTime: {} },
      minesweeper: { wins: 0, bestTime: {} },
      mahjong: { wins: 0, streak: 0, bestStreak: 0, bestTime: null, lastWinDate: '' },
      shisensho: { wins: 0, streak: 0, bestStreak: 0, bestTime: null, lastWinDate: '' },
      gomoku: { wins: 0, losses: 0, streak: 0, bestStreak: 0, bestTime: null, lastWinDate: '' },
      byMode: {},
      byDay: {},
      daily: {}
    };
  }
  function getStats() {
    var s = readJSON(STATS_KEY, null);
    if (!s || typeof s !== 'object') s = blankStats();
    var b = blankStats();
    for (var k in b) if (s[k] == null) s[k] = b[k];
    if (migrateModes(s)) saveStats(s);
    return s;
  }
  function saveStats(s) { writeJSON(STATS_KEY, s); }

  // 승리 기록. opts: { time(초), mode(문자열), daily(불리언), dateKey, label }
  function recordWin(game, opts) {
    opts = opts || {};
    var s = getStats();
    var g = s[game] || (s[game] = { wins: 0 });
    var dk = opts.dateKey || dateKey();
    var mode = normalizeMode(game, opts);
    g.wins = (g.wins || 0) + 1;
    if (game === 'freecell' || game === 'klondike' || game === 'spider' || game === 'mahjong' || game === 'shisensho' || game === 'gomoku') {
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
    // 난이도(모드)별 누적 · 오늘 전적
    bumpMode(touchMode(s.byMode, game, mode), 'win', opts.time);
    if (!s.byDay[dk]) s.byDay[dk] = {};
    bumpMode(touchMode(s.byDay[dk], game, mode), 'win', opts.time);
    pruneByDay(s);
    if (opts.daily) {
      if (!s.daily) s.daily = {};
      if (!s.daily[dk]) s.daily[dk] = {};
      s.daily[dk][game] = 'win';
    }
    saveStats(s);
    addRecent({ game: game, mode: mode, label: opts.label || GAME_NAMES[game] || game, result: 'win', time: opts.time, date: dk, daily: !!opts.daily });
    notifyStatsChanged();
  }
  function recordLose(game, opts) {
    opts = opts || {};
    var dk = opts.dateKey || dateKey();
    var s = getStats();
    var g = s[game] || (s[game] = { wins: 0 });
    var mode = normalizeMode(game, opts);
    g.losses = (g.losses || 0) + 1;
    if (g.streak) g.streak = 0; // 패배 시 연승 초기화
    bumpMode(touchMode(s.byMode, game, mode), 'lose', opts.time);
    if (!s.byDay[dk]) s.byDay[dk] = {};
    bumpMode(touchMode(s.byDay[dk], game, mode), 'lose', opts.time);
    pruneByDay(s);
    saveStats(s);
    addRecent({ game: game, mode: mode, label: opts.label || GAME_NAMES[game] || game, result: 'lose', time: opts.time, date: dk, daily: !!opts.daily });
    notifyStatsChanged();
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

  // ---- 게임 페이지 전적 블록 (게임판 아래 · 규칙/FAQ 위) ----
  //  · 게임 한 판이 끝나 기록이 바뀌면 notifyStatsChanged()가 즉시 다시 그린다(새로고침 불필요).
  function gsReadRec(container, game, mode) {
    var e = container && container[game] && container[game][mode];
    if (!e) return blankModeEntry();
    return { wins: e.wins || 0, losses: e.losses || 0, bestTime: (typeof e.bestTime === 'number') ? e.bestTime : null };
  }
  function gsPlayText(rec) {
    var w = rec.wins || 0, l = rec.losses || 0;
    if (w + l === 0) return '';
    return w + '승' + (l > 0 ? ' ' + l + '패' : '');
  }
  function gsAllText(rec) {
    var parts = [];
    var p = gsPlayText(rec);
    if (p) parts.push(p);
    var w = rec.wins || 0, l = rec.losses || 0;
    if (l > 0 && w + l > 0) parts.push('승률 ' + Math.round(w / (w + l) * 100) + '%');
    if (rec.bestTime != null) parts.push('최고 ' + fmtTime(rec.bestTime));
    return parts.length ? parts.join(' · ') : '—';
  }
  function gsTotalText(rec) {
    var w = rec.wins || 0, l = rec.losses || 0;
    return w + '승' + (l > 0 ? ' ' + l + '패' : '');
  }
  function gsSum(container, game) {
    var t = blankModeEntry();
    var modes = container && container[game];
    if (!modes) return t;
    for (var mk in modes) {
      var e = modes[mk] || {};
      t.wins += e.wins || 0; t.losses += e.losses || 0;
      if (typeof e.bestTime === 'number' && (t.bestTime == null || e.bestTime < t.bestTime)) t.bestTime = e.bestTime;
    }
    return t;
  }
  function gsPaintRow(row, mode, today, all) {
    var tEl = row.querySelector('[data-gs-cell="' + mode + ':today"]');
    var aEl = row.querySelector('[data-gs-cell="' + mode + ':all"]');
    if (tEl) {
      tEl.textContent = gsPlayText(today) || '—';
      tEl.title = (today.wins + today.losses > 0) ? ('오늘 ' + gsTotalText(today)) : '오늘 기록 없음';
    }
    if (aEl) {
      aEl.textContent = gsAllText(all);
      var tip = ['누적 ' + gsTotalText(all)];
      if (all.losses > 0) tip.push('승률 ' + Math.round(all.wins / (all.wins + all.losses) * 100) + '%');
      if (all.bestTime != null) tip.push('최고 기록 ' + fmtTime(all.bestTime));
      aEl.title = (all.wins + all.losses > 0 || all.bestTime != null) ? tip.join(' · ') : '누적 기록 없음';
    }
    var active = (today.wins + today.losses + all.wins + all.losses) > 0 || all.bestTime != null;
    row.classList.toggle('has-record', active);
    row.classList.toggle('is-empty', !active);
  }
  function renderGameStats() {
    var box = document.querySelector('[data-game-stats]');
    if (!box) return;
    var game = box.getAttribute('data-game-stats');
    if (!GAME_MODES[game]) return;
    var s = getStats();
    var dk = dateKey();
    var now = new Date();
    var byMode = s.byMode || {};
    var byDay = (s.byDay && s.byDay[dk]) || {};
    var dateEl = box.querySelector('[data-gs-date]');
    if (dateEl) dateEl.textContent = dateLabel(dk) + ' (' + ['일', '월', '화', '수', '목', '금', '토'][now.getDay()] + ') 기준';
    GAME_MODES[game].forEach(function (m) {
      var row = box.querySelector('[data-gs-row="' + m.id + '"]');
      if (!row) return;
      gsPaintRow(row, m.id, gsReadRec(byDay, game, m.id), gsReadRec(byMode, game, m.id));
    });
    var legacyAll = gsReadRec(byMode, game, LEGACY_MODE);
    var hasLegacy = (legacyAll.wins + legacyAll.losses) > 0 || legacyAll.bestTime != null;
    var legacyRow = box.querySelector('[data-gs-row="' + LEGACY_MODE + '"]');
    if (hasLegacy) {
      if (!legacyRow) {
        var table = box.querySelector('.gs-table');
        if (table) {
          legacyRow = document.createElement('div');
          legacyRow.className = 'gs-row';
          legacyRow.setAttribute('data-gs-row', LEGACY_MODE);
          legacyRow.innerHTML = '<span class="gs-mode">이전 기록</span>' +
            '<span class="gs-today" data-gs-cell="' + LEGACY_MODE + ':today">—</span>' +
            '<span class="gs-all" data-gs-cell="' + LEGACY_MODE + ':all">—</span>';
          table.appendChild(legacyRow);
        }
      }
      if (legacyRow) gsPaintRow(legacyRow, LEGACY_MODE, blankModeEntry(), legacyAll);
    } else if (legacyRow) {
      legacyRow.parentNode.removeChild(legacyRow);
    }
    var totalEl = box.querySelector('[data-gs-total]');
    if (totalEl) {
      totalEl.textContent = '오늘 ' + gsTotalText(gsSum(byDay, game)) + ' · 누적 ' + gsTotalText(gsSum(byMode, game));
    }
  }
  function notifyStatsChanged() {
    try { renderGameStats(); } catch (e) { /* noop */ }
    try { window.dispatchEvent(new CustomEvent('md:stats-changed')); } catch (e2) { /* noop */ }
  }

  // ---- 표시 도우미 ----
  function fmtTime(sec) {
    if (sec == null || isNaN(sec)) return '—';
    sec = Math.max(0, Math.floor(sec));
    var h = Math.floor(sec / 3600), m = Math.floor((sec % 3600) / 60), ss = sec % 60;
    if (h > 0) return h + ':' + pad2(m) + ':' + pad2(ss);
    return pad2(m) + ':' + pad2(ss);
  }
  function commaNum(n) { return String(Math.round(n)).replace(/\B(?=(\d{3})+(?!\d))/g, ','); }
  // 승리 점수 (시간·이동 횟수 기반, 0~10,000)
  function calcScore(sec, moves) {
    var t = Math.max(0, Math.round(sec || 0));
    var m = Math.max(0, Math.round(moves || 0));
    return Math.max(0, 10000 - t * 4 - m * 20);
  }
  function toast(msg) {
    var el = document.getElementById('toast');
    if (!el) return;
    el.textContent = msg;
    el.classList.add('show');
    clearTimeout(toast._t);
    toast._t = setTimeout(function () { el.classList.remove('show'); }, 2200);
  }

  // ---- 전략 힌트 말풍선 (왜 이 수가 좋은지 한 줄 이유) ----
  function hideHintBubble() {
    var el = document.getElementById('hintBubble');
    if (el) el.classList.remove('show');
  }
  function hintBubble(text) {
    if (!text) return;
    var el = document.getElementById('hintBubble');
    if (!el) {
      el = document.createElement('div');
      el.id = 'hintBubble';
      el.className = 'hint-bubble';
      el.setAttribute('role', 'status');
      el.setAttribute('aria-live', 'polite');
      el.innerHTML = '<span class="hb-ico" aria-hidden="true">💡</span><span class="hb-text"></span>';
      document.body.appendChild(el);
    }
    var t = el.querySelector('.hb-text');
    if (t) t.textContent = text;
    el.classList.add('show');
    clearTimeout(hintBubble._t);
    hintBubble._t = setTimeout(function () { el.classList.remove('show'); }, 9500);
  }

  // =========================================================================
  // 환경 설정 — 큰 글씨 모드 · 테이블 테마 4종 · 집중 사운드(Web Audio 합성)
  // =========================================================================
  var TABLE_THEMES = ['green', 'navy', 'wood', 'white'];
  var TABLE_THEME_LABEL = { green: '클래식 그린', navy: '미드나잇 네이비', wood: '원목 우드', white: '미니멀 화이트' };
  function bigFontOn() {
    var v = get('bigfont', null);
    return v === true || v === 1 || v === '1' || v === 'on';
  }
  function applyBigFont() {
    document.documentElement.dataset.bigfont = bigFontOn() ? 'on' : 'off';
  }
  function setBigFont(on) {
    set('bigfont', !!on);
    applyBigFont();
  }
  function tableTheme() {
    var v = get('table-theme', 'green');
    return TABLE_THEMES.indexOf(v) !== -1 ? v : 'green';
  }
  function setTableTheme(v) {
    if (TABLE_THEMES.indexOf(v) === -1) v = 'green';
    set('table-theme', v);
    document.documentElement.dataset.tableTheme = v;
  }
  var AMBIENT_MODES = ['off', 'rain', 'noise'];
  var ambientMode = (function () {
    var v = get('ambient', 'off');
    return AMBIENT_MODES.indexOf(v) !== -1 ? v : 'off';
  })();
  var ambientNodes = null;
  var ambientStarting = false;
  function ambientModeName() { return ambientMode; }
  function ambientActive() { return !!ambientNodes; }
  function stopAmbient() {
    if (ambientNodes) {
      try { ambientNodes.src.stop(); } catch (e) { /* noop */ }
      try { if (ambientNodes.extra) ambientNodes.extra.stop(); } catch (e2) { /* noop */ }
      try { ambientNodes.gain.disconnect(); } catch (e3) { /* noop */ }
      ambientNodes = null;
    }
  }
  function buildAmbient(ctx, mode) {
    var len = Math.floor(ctx.sampleRate * 4);
    var buf = ctx.createBuffer(1, len, ctx.sampleRate);
    var d = buf.getChannelData(0);
    var i;
    if (mode === 'rain') {
      for (i = 0; i < len; i++) d[i] = Math.random() * 2 - 1;
    } else {
      var last = 0;
      for (i = 0; i < len; i++) { var w = Math.random() * 2 - 1; last = (last + 0.02 * w) / 1.02; d[i] = last * 3.2; }
    }
    var src = ctx.createBufferSource();
    src.buffer = buf; src.loop = true;
    var gain = ctx.createGain();
    var t0 = ctx.currentTime;
    var target = mode === 'rain' ? 0.085 : 0.16;
    gain.gain.setValueAtTime(0.0001, t0);
    gain.gain.exponentialRampToValueAtTime(target, t0 + 1.4);
    var extra = null;
    if (mode === 'rain') {
      var hp = ctx.createBiquadFilter(); hp.type = 'highpass'; hp.frequency.value = 680;
      var lp = ctx.createBiquadFilter(); lp.type = 'lowpass'; lp.frequency.value = 5200; lp.Q.value = 0.4;
      var pk = ctx.createBiquadFilter(); pk.type = 'peaking'; pk.frequency.value = 1500; pk.Q.value = 0.7; pk.gain.value = 5;
      src.connect(hp); hp.connect(lp); lp.connect(pk); pk.connect(gain);
      // 아주 느린 세기 변화(LFO)로 빗소리가 살아 있게
      extra = ctx.createOscillator(); extra.type = 'sine'; extra.frequency.value = 0.12;
      var lfoG = ctx.createGain(); lfoG.gain.value = 0.016;
      extra.connect(lfoG); lfoG.connect(gain.gain); extra.start(t0);
    } else {
      var lp2 = ctx.createBiquadFilter(); lp2.type = 'lowpass'; lp2.frequency.value = 430; lp2.Q.value = 0.4;
      src.connect(lp2); lp2.connect(gain);
    }
    gain.connect(ctx.destination);
    src.start(t0);
    return { src: src, gain: gain, extra: extra };
  }
  function startAmbient(mode) {
    stopAmbient();
    if (mode === 'off' || !soundUnlocked) return;
    var ctx = getSoundCtx();
    if (!ctx) return;
    // 사용자 상호작용 직후 건드리면 일부 브라우저는 잠깐 pending 상태 → 다음 틱에 재확인
    if (ctx.state === 'suspended') { try { ctx.resume(); } catch (e) { /* noop */ } }
    try { ambientNodes = buildAmbient(ctx, mode); } catch (e2) { ambientNodes = null; }
  }
  function setAmbient(mode) {
    if (AMBIENT_MODES.indexOf(mode) === -1) mode = 'off';
    ambientMode = mode;
    set('ambient', mode);
    if (mode === 'off') stopAmbient();
    else startAmbient(mode);
    ambientStarting = false;
  }
  // ---- 자동 도우미 설정 (프리셀·클론다이크) ----
  // 안전한 카드 자동 파운데이션 이동 / 자동 완성 자동 시작 — 둘 다 기본 ON.
  function autoFoundOn() {
    var v = get('autofound', null);
    return !(v === false || v === 0 || v === '0' || v === 'off');
  }
  function setAutoFound(on) { set('autofound', !!on); }
  function autoCompleteOn() {
    var v = get('autocomplete', null);
    return !(v === false || v === 0 || v === '0' || v === 'off');
  }
  function setAutoComplete(on) { set('autocomplete', !!on); }
  function syncSettingsUI() {
    var bf = document.getElementById('opt-bigfont');
    if (bf) { bf.setAttribute('aria-pressed', bigFontOn() ? 'true' : 'false'); bf.classList.toggle('on', bigFontOn()); }
    var af = document.getElementById('opt-autofound');
    if (af) { af.setAttribute('aria-pressed', autoFoundOn() ? 'true' : 'false'); af.classList.toggle('on', autoFoundOn()); }
    var ac = document.getElementById('opt-autocomplete');
    if (ac) { ac.setAttribute('aria-pressed', autoCompleteOn() ? 'true' : 'false'); ac.classList.toggle('on', autoCompleteOn()); }
    Array.prototype.forEach.call(document.querySelectorAll('.theme-swatch'), function (b) {
      b.setAttribute('aria-checked', b.getAttribute('data-table-theme') === tableTheme() ? 'true' : 'false');
    });
    Array.prototype.forEach.call(document.querySelectorAll('.ambient-opt'), function (b) {
      b.setAttribute('aria-checked', b.getAttribute('data-ambient') === ambientMode ? 'true' : 'false');
    });
  }
  function initGameSettings() {
    var btn = document.getElementById('btn-settings');
    var pop = document.getElementById('settingsPop');
    function closePop() { if (pop) pop.hidden = true; if (btn) btn.setAttribute('aria-expanded', 'false'); }
    function placePop() {
      if (!btn || !pop || pop.hidden) return;
      var r = btn.getBoundingClientRect();
      var vw = window.innerWidth || document.documentElement.clientWidth;
      var vh = window.innerHeight || document.documentElement.clientHeight;
      var w = Math.min(340, vw - 16);
      var left = r.right - w;
      if (left < 8) left = 8;
      if (left + w > vw - 8) left = vw - 8 - w;
      pop.style.width = w + 'px';
      pop.style.left = Math.round(left) + 'px';
      pop.style.right = 'auto';
      var top = r.bottom + 6;
      pop.style.top = Math.round(top) + 'px';
      var ph = pop.offsetHeight || 0;
      if (ph && top + ph > vh - 8) pop.style.top = Math.max(8, Math.round(vh - 8 - ph)) + 'px';
    }
    if (btn && pop) {
      btn.addEventListener('click', function (e) {
        e.stopPropagation();
        var open = pop.hidden;
        pop.hidden = !open;
        btn.setAttribute('aria-expanded', open ? 'true' : 'false');
        placePop();
        syncSettingsUI();
      });
      window.addEventListener('scroll', placePop, { passive: true });
      window.addEventListener('resize', placePop);
      document.addEventListener('click', function (ev) {
        if (!pop.hidden && !pop.contains(ev.target) && ev.target !== btn && !btn.contains(ev.target)) closePop();
      });
      document.addEventListener('keydown', function (ev) { if (ev.key === 'Escape' && !pop.hidden) closePop(); });
    }
    var bf = document.getElementById('opt-bigfont');
    if (bf) bf.addEventListener('click', function () {
      var next = !bigFontOn();
      setBigFont(next);
      syncSettingsUI();
      if (typeof window.MD_LAYOUT_REFRESH === 'function') window.MD_LAYOUT_REFRESH();
      toast(next ? '큰 글씨 모드 켜짐 — 카드·숫자·패 글씨를 더 크고 굵게 보여 줍니다.' : '큰 글씨 모드 꺼짐.');
    });
    var af = document.getElementById('opt-autofound');
    if (af) af.addEventListener('click', function () {
      var next = !autoFoundOn();
      setAutoFound(next);
      syncSettingsUI();
      toast(next ? '🪄 안전한 카드 자동 올리기 켜짐 — A·2 등 안전한 카드는 파운데이션으로 자동으로 올라갑니다.' : '안전한 카드 자동 올리기 꺼짐.');
    });
    var ac = document.getElementById('opt-autocomplete');
    if (ac) ac.addEventListener('click', function () {
      var next = !autoCompleteOn();
      setAutoComplete(next);
      syncSettingsUI();
      toast(next ? '⚡ 자동 완성 자동 시작 켜짐 — 정리할 수 있게 되면 자동으로 완성합니다.' : '자동 완성 자동 시작 꺼짐.');
    });
    Array.prototype.forEach.call(document.querySelectorAll('.theme-swatch'), function (b) {
      b.addEventListener('click', function () {
        var v = b.getAttribute('data-table-theme');
        setTableTheme(v);
        syncSettingsUI();
        toast('테이블 테마: ' + (TABLE_THEME_LABEL[v] || v));
      });
    });
    Array.prototype.forEach.call(document.querySelectorAll('.ambient-opt'), function (b) {
      b.addEventListener('click', function () {
        var m = b.getAttribute('data-ambient');
        setAmbient(m);
        syncSettingsUI();
        toast(m === 'off' ? '집중 사운드를 껐습니다.' : (m === 'rain' ? '🌧️ 빗소리 집중 사운드를 켰습니다.' : '🔥 화이트노이즈 집중 사운드를 켰습니다.'));
      });
    });
    syncSettingsUI();
  }

  // ---- 결과 오버레이 ----
  // opts: { icon, title, text, stats:[{label,value,cls}], buttons:[{label, cls, onClick}] }
  function showOverlay(el, opts) {
    if (!el) return;
    var html = '<div class="overlay-card" role="dialog" aria-modal="true" aria-label="' + (opts.title || '결과') + '">';
    html += '<div class="ov-ico" aria-hidden="true">' + (opts.icon || '🎉') + '</div>';
    html += '<h3>' + (opts.title || '') + '</h3>';
    if (opts.text) html += '<p>' + opts.text + '</p>';
    if (opts.stats && opts.stats.length) {
      html += '<div class="overlay-stats">';
      opts.stats.forEach(function (st) {
        html += '<span class="stat-pill' + (st.cls ? ' ' + st.cls : '') + '">' + st.label + ' <b>' + st.value + '</b></span>';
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
    // 게임 종료 후 결과 모달을 닫으면 보드 위에 '한 게임 더' 배너를 띄운다
    if (endPending && endedFlag) {
      endPending = false;
      renderEndBanner();
    }
  }

  // =========================================================================
  // 게임 종료 후 '🔄 한 게임 더' 배너 + 상단 새 게임 버튼 강조 (공통 컴포넌트)
  //  · 각 게임은 종료(승리·패배) 직후 MD.markEnded({ daily, onAgain, onNormal }) 를 호출
  //  · 결과 모달의 '닫기'로 MD.hideOverlay() 가 불리면 보드 영역에 배너가 나타난다
  //  · 새 게임을 시작할 때 각 게임은 MD.clearEnded() 를 호출해 배너·강조를 해제한다
  // =========================================================================
  var endedFlag = false;
  var endPending = false;
  var endedOpts = null;
  var endBannerEl = null;

  function endBannerHost() {
    return document.querySelector('.board-wrap') || document.querySelector('.sudoku-board-card') ||
      document.querySelector('.go-wrap') || document.querySelector('.ss-wrap') || document.body;
  }
  function ensureEndBanner() {
    var el = document.getElementById('endBanner');
    if (el) { endBannerEl = el; return el; }
    el = document.createElement('div');
    el.id = 'endBanner';
    el.className = 'end-banner';
    el.hidden = true;
    el.setAttribute('role', 'region');
    el.setAttribute('aria-label', '게임 종료 — 한 게임 더');
    el.innerHTML =
      '<div class="eb-card">' +
        '<div class="eb-ico" aria-hidden="true">🏁</div>' +
        '<p class="eb-kicker">게임 종료</p>' +
        '<p class="eb-text">새 판을 바로 시작할까요?</p>' +
        '<div class="eb-actions">' +
          '<button type="button" class="btn primary eb-again" id="btn-again">🔄 한 게임 더</button>' +
          '<button type="button" class="btn eb-normal" id="btn-again-normal" hidden>일반 새 게임</button>' +
          '<button type="button" class="btn ghost eb-dismiss" id="btn-again-close" aria-label="배너 닫기">✕</button>' +
        '</div>' +
      '</div>';
    endBannerHost().appendChild(el);
    var again = el.querySelector('#btn-again');
    var normal = el.querySelector('#btn-again-normal');
    var close = el.querySelector('#btn-again-close');
    if (again) again.addEventListener('click', function () {
      var cb = endedOpts && endedOpts.onAgain;
      hideEndBanner();
      if (cb) cb();
    });
    if (normal) normal.addEventListener('click', function () {
      var cb = endedOpts && endedOpts.onNormal;
      hideEndBanner();
      if (cb) cb();
    });
    if (close) close.addEventListener('click', function () { hideEndBanner(); });
    endBannerEl = el;
    return el;
  }
  function renderEndBanner() {
    if (!endedFlag) return;
    var el = ensureEndBanner();
    var opts = endedOpts || {};
    var normal = el.querySelector('#btn-again-normal');
    if (normal) normal.hidden = !(opts.daily && opts.onNormal);
    el.hidden = false;
    el.classList.remove('show');
    void el.offsetWidth;
    el.classList.add('show');
    el.dataset.daily = opts.daily ? '1' : '0';
    // 배너 카드가 화면 밖으로 밀려 있으면 화면 가운데로 보이게 보정
    setTimeout(function () {
      if (el.hidden) return;
      var card = el.querySelector('.eb-card');
      if (!card) return;
      var r = card.getBoundingClientRect();
      var vh = window.innerHeight || 800;
      if (r.top < 8 || r.bottom > vh - 8) {
        try { card.scrollIntoView({ block: 'center', behavior: 'auto' }); } catch (e) { /* noop */ }
      }
    }, 20);
  }
  function hideEndBanner() {
    var el = endBannerEl || document.getElementById('endBanner');
    if (el) { el.hidden = true; el.classList.remove('show'); }
  }
  function syncEndedUi() {
    var ids = ['btn-new', 'ms-face'];
    for (var i = 0; i < ids.length; i++) {
      var b = document.getElementById(ids[i]);
      if (!b) continue;
      b.classList.toggle('ended-pulse', !!endedFlag);
      b.setAttribute('data-ended', endedFlag ? '1' : '0');
    }
    document.body.classList.toggle('game-ended', !!endedFlag);
  }
  // 게임 종료(승리/패배) 직후 호출 — 모달을 닫으면 배너가 뜨고, 새 게임 버튼이 강조된다
  function markEnded(opts) {
    endedOpts = opts || {};
    endedFlag = true;
    syncEndedUi();
    var ov = document.getElementById('overlay');
    if (ov && !ov.hidden) { endPending = true; }
    else { endPending = false; renderEndBanner(); }
  }
  // 새 게임 시작 시 호출 — 배너·강조·대기 상태를 모두 해제
  function clearEnded() {
    endedFlag = false;
    endPending = false;
    endedOpts = null;
    hideEndBanner();
    syncEndedUi();
  }
  function isEnded() { return !!endedFlag; }

  // ---- 카드 DOM ----
  // 앞면 카드: 윗줄 인덱스(.c-tl.card-head — 숫자와 무늬를 가로로 나란히 K♠ · 10♦)
  //            + 가운데 큰 무늬/코트 엠블럼 + 오른쪽 아래 뒤집힌 인덱스(.c-br)
  // 겹쳐 쌓인 카드도 윗줄 인덱스 띠(--hd)가 다음 카드에 가리지 않도록 게임판이 겹침 간격을 잡습니다.
  function createCardEl(card, faceUp) {
    var el = document.createElement('div');
    el.className = 'playing-card' + (faceUp ? (isRed(card.s) ? ' red' : '') : ' back');
    if (faceUp) {
      var r = card.r;
      el.classList.add(r === 1 ? 'rank-ace' : (r >= 11 ? 'rank-court' : 'rank-pip'));
      var corner = '<span class="c-corner %CLS%"><b>' + RANK[r] + '</b><i>' + suitSVG(card.s) + '</i></span>';
      var mid = r >= 11
        ? '<span class="c-mid court-emblem">' + COURT_EMBLEM[r] + '</span>'
        : '<span class="c-mid">' + suitSVG(card.s) + '</span>';
      el.innerHTML = corner.replace('%CLS%', 'c-tl card-head') + corner.replace('%CLS%', 'c-br') + mid;
    }
    el.dataset.card = card.r + '-' + card.s;
    el.dataset.uid = card.id || (card.r + '-' + card.s);
    return el;
  }

  function suitSymbol(s) { return '<svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="' + SUIT_PATHS[SUITS[s].k] + '"/></svg>'; }

  // ---- 카드 윗줄 인덱스 띠 높이(px) ----
  // CSS 의 --hd(calc(var(--cw) * 0.44 / 큰 글씨 0.48))와 같은 값입니다.
  // 게임들이 겹침 간격을 이 높이보다 크게 잡아, 쌓인 카드의 숫자·무늬가 절대 가려지지 않게 합니다.
  function cardHeadFactor() { return bigFontOn() ? 0.48 : 0.44; }
  function cardHeadH(cw) { return Math.round(cw * cardHeadFactor()); }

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

  // ---- 원탭(1-Tap) 이동 설정 ----
  // 2026-12-23부터 모바일·데스크톱 모두 기본 ON. 카드를 한 번 누르면 알맞은 곳으로 즉시 이동합니다.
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
    return true; // 기본값: 데스크톱·모바일 모두 원탭 이동 ON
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

  // =========================================================================
  // 효과음 (Web Audio API 합성 · 외부 오디오 파일 없음)
  // =========================================================================
  var soundCtx = null;
  var soundNoise = null;
  var soundUnlocked = false;
  function unlockSound() {
    var was = soundUnlocked;
    soundUnlocked = true;
    if (!was && ambientMode !== 'off' && !ambientNodes) startAmbient(ambientMode);
  }
  try {
    document.addEventListener('pointerdown', unlockSound, { capture: true, passive: true });
    document.addEventListener('keydown', unlockSound, { capture: true });
    document.addEventListener('touchstart', unlockSound, { capture: true, passive: true });
  } catch (e) { /* noop */ }

  function soundEnabled() {
    var v = get('sound', null);
    if (v === null) return true; // 기본: 켜짐
    return !(v === false || v === 0 || v === '0' || v === 'off');
  }
  function setSoundEnabled(on) { set('sound', !!on); }
  function getSoundCtx() {
    var C = window.AudioContext || window.webkitAudioContext;
    if (!C) return null;
    if (!soundCtx) {
      try { soundCtx = new C(); } catch (e) { return null; }
    }
    if (soundCtx.state === 'suspended') { try { soundCtx.resume(); } catch (e) { /* noop */ } }
    return soundCtx;
  }
  function getNoise(ctx) {
    if (soundNoise && soundNoise.sampleRate === ctx.sampleRate) return soundNoise;
    var len = Math.floor(ctx.sampleRate * 0.5);
    var buf = ctx.createBuffer(1, len, ctx.sampleRate);
    var d = buf.getChannelData(0);
    for (var i = 0; i < len; i++) d[i] = Math.random() * 2 - 1;
    soundNoise = buf;
    return buf;
  }
  function envGain(ctx, t0, vol, attack, decay) {
    var g = ctx.createGain();
    var a = Math.max(0.003, attack || 0.005);
    g.gain.setValueAtTime(0.0001, t0);
    g.gain.exponentialRampToValueAtTime(Math.max(0.0003, vol), t0 + a);
    g.gain.exponentialRampToValueAtTime(0.0001, t0 + a + Math.max(0.02, decay));
    g.connect(ctx.destination);
    return g;
  }
  function tone(ctx, o) {
    var osc = ctx.createOscillator();
    var a = Math.max(0.003, o.attack || 0.005);
    osc.type = o.type || 'triangle';
    osc.frequency.setValueAtTime(o.f, o.t0);
    if (o.to) osc.frequency.exponentialRampToValueAtTime(o.to, o.t0 + a + o.dur);
    osc.connect(envGain(ctx, o.t0, o.vol || 0.08, o.attack, o.dur));
    osc.start(o.t0);
    osc.stop(o.t0 + a + o.dur + 0.06);
  }
  function noiseHit(ctx, o) {
    var src = ctx.createBufferSource();
    src.buffer = getNoise(ctx);
    src.loop = true;
    var flt = ctx.createBiquadFilter();
    var a = Math.max(0.003, o.attack || 0.004);
    flt.type = o.type || 'bandpass';
    flt.frequency.setValueAtTime(o.f, o.t0);
    if (o.to) flt.frequency.exponentialRampToValueAtTime(o.to, o.t0 + a + o.dur);
    flt.Q.value = o.q || 0.9;
    src.connect(flt);
    flt.connect(envGain(ctx, o.t0, o.vol || 0.1, o.attack, o.dur));
    src.start(o.t0);
    src.stop(o.t0 + a + o.dur + 0.08);
  }
  function playSound(name) {
    if (!soundEnabled() || !soundUnlocked) return;
    var ctx = getSoundCtx();
    if (!ctx) return;
    try {
      var t = ctx.currentTime + 0.005;
      if (name === 'select') {
        tone(ctx, { f: 640, to: 820, dur: 0.04, type: 'triangle', vol: 0.045, t0: t });
      } else if (name === 'place' || name === 'move') {
        noiseHit(ctx, { f: 1900, to: 650, dur: 0.075, vol: 0.10, t0: t, q: 0.9 });
        tone(ctx, { f: 185, to: 125, dur: 0.055, type: 'sine', vol: 0.08, t0: t });
      } else if (name === 'flip' || name === 'draw') {
        noiseHit(ctx, { f: 900, to: 3300, dur: 0.085, vol: 0.085, t0: t, q: 1.2 });
      } else if (name === 'deal') {
        for (var i = 0; i < 4; i++) noiseHit(ctx, { f: 1100 + i * 260, to: 2700, dur: 0.055, vol: 0.05, t0: t + i * 0.045 });
      } else if (name === 'tile') {
        // 마작패 집기 — 단단한 나무·상아 '딸깍'
        noiseHit(ctx, { f: 2300, to: 900, dur: 0.045, vol: 0.085, t0: t, q: 1.3 });
        tone(ctx, { f: 430, to: 270, dur: 0.05, type: 'sine', vol: 0.07, t0: t });
      } else if (name === 'match') {
        // 짝 맞춰 사라질 때 — 맑은 '톡' 팝
        noiseHit(ctx, { f: 2600, to: 1200, dur: 0.05, vol: 0.07, t0: t, q: 1.1 });
        tone(ctx, { f: 760, to: 1180, dur: 0.09, type: 'triangle', vol: 0.075, t0: t });
        tone(ctx, { f: 1520, dur: 0.09, type: 'sine', vol: 0.03, t0: t + 0.03 });
      } else if (name === 'stone') {
        // 바둑알 놓는 소리 — 찰진 '딱' (나무 판 위 돌 부딪힘)
        noiseHit(ctx, { f: 3400, to: 1300, dur: 0.03, vol: 0.10, t0: t, q: 1.6 });
        tone(ctx, { f: 560, to: 290, dur: 0.055, type: 'triangle', vol: 0.085, t0: t });
        tone(ctx, { f: 195, to: 130, dur: 0.07, type: 'sine', vol: 0.07, t0: t + 0.004 });
        noiseHit(ctx, { f: 1200, to: 700, dur: 0.05, vol: 0.035, t0: t + 0.012, q: 0.8 });
      } else if (name === 'undo') {
        tone(ctx, { f: 540, to: 320, dur: 0.085, type: 'triangle', vol: 0.06, t0: t });
        noiseHit(ctx, { f: 1500, to: 480, dur: 0.055, vol: 0.045, t0: t });
      } else if (name === 'invalid') {
        tone(ctx, { f: 150, to: 105, dur: 0.1, type: 'square', vol: 0.035, t0: t });
      } else if (name === 'complete') {
        [659.25, 783.99, 1046.5].forEach(function (f, i) {
          tone(ctx, { f: f, dur: 0.16, type: 'triangle', vol: 0.075, t0: t + i * 0.07 });
        });
      } else if (name === 'win') {
        var notes = [523.25, 659.25, 783.99, 1046.5, 1318.51, 1567.98];
        notes.forEach(function (f, i) {
          tone(ctx, { f: f, dur: 0.26, type: 'triangle', vol: 0.085, t0: t + i * 0.085 });
          tone(ctx, { f: f / 2, dur: 0.28, type: 'sine', vol: 0.04, t0: t + i * 0.085 });
        });
        noiseHit(ctx, { f: 6200, to: 9000, dur: 0.45, vol: 0.024, type: 'highpass', t0: t + 0.22 });
      }
    } catch (e) { /* 오디오 실패는 조용히 무시 */ }
  }
  function bindSoundToggle(btn) {
    if (!btn) return;
    function sync() {
      var on = soundEnabled();
      btn.setAttribute('aria-pressed', on ? 'true' : 'false');
      btn.textContent = on ? '🔊' : '🔇';
      btn.setAttribute('aria-label', on ? '효과음 끄기' : '효과음 켜기');
      btn.title = on ? '효과음 끄기' : '효과음 켜기';
      btn.classList.toggle('muted', !on);
    }
    btn.addEventListener('click', function () {
      var next = !soundEnabled();
      setSoundEnabled(next);
      sync();
      if (next) playSound('select');
      toast(next ? '효과음을 켰습니다.' : '효과음을 껐습니다.');
    });
    sync();
  }

  // =========================================================================
  // 드래그 고스트 — 60fps 추적 · scale(1.03) · 깊은 그림자
  // =========================================================================
  function applyGhost(g) {
    g.style.transform = 'translate3d(' + (g._x - g._ox).toFixed(2) + 'px,' + (g._y - g._oy).toFixed(2) + 'px,0) scale(1.03)';
  }
  function showGhost(cards, faceUps, x, y, offsets, cw, ch, grabX, grabY) {
    var ghost = document.createElement('div');
    ghost.className = 'drag-ghost lifted';
    var chh = ch || Math.round(cw * 1.4);
    ghost.style.width = cw + 'px';
    ghost.style.setProperty('--cw', cw + 'px');
    ghost.style.setProperty('--ch', chh + 'px');
    for (var i = 0; i < cards.length; i++) {
      var c = createCardEl(cards[i], faceUps[i]);
      c.style.top = (offsets ? offsets[i] : i * 22) + 'px';
      c.style.position = 'absolute';
      c.style.left = '0';
      if (i === 0) c.classList.add('ghost-lead');
      ghost.appendChild(c);
    }
    document.body.appendChild(ghost);
    ghost._ox = (grabX == null) ? cw * 0.5 : grabX;
    ghost._oy = (grabY == null) ? Math.min(cw * 0.7, chh * 0.5) : grabY;
    ghost._x = x; ghost._y = y;
    ghost._tx = x; ghost._ty = y;
    ghost._raf = 0;
    applyGhost(ghost);
    return ghost;
  }
  function moveGhost(ghost, x, y) {
    if (!ghost) return;
    ghost._tx = x; ghost._ty = y;
    if (ghost._raf) return;
    function step() {
      ghost._raf = 0;
      var dx = ghost._tx - ghost._x, dy = ghost._ty - ghost._y;
      if (Math.abs(dx) < 0.12 && Math.abs(dy) < 0.12) {
        ghost._x = ghost._tx; ghost._y = ghost._ty;
        applyGhost(ghost);
        return;
      }
      ghost._x += dx * 0.55;
      ghost._y += dy * 0.55;
      applyGhost(ghost);
      ghost._raf = requestAnimationFrame(step);
    }
    ghost._raf = requestAnimationFrame(step);
  }
  function removeGhost(ghost) {
    if (!ghost) return;
    if (ghost._raf) { cancelAnimationFrame(ghost._raf); ghost._raf = 0; }
    if (ghost.parentNode) ghost.parentNode.removeChild(ghost);
  }

  // ---- 드롭 대상 스냅 하이라이트 ----
  // selector 영역 중 현재 src 에 합법적인 곳에 .drop-ok, 포인터에 가장 가까운 곳에 .drop-hover
  function prepareDropZones(root, selector, parseFn, isValidFn) {
    var zones = [];
    if (!root) return zones;
    var els = root.querySelectorAll(selector);
    for (var i = 0; i < els.length; i++) {
      var el = els[i];
      var dst = parseFn(el);
      if (!dst) continue;
      if (isValidFn && !isValidFn(dst)) continue;
      var r = el.getBoundingClientRect();
      if (r.width <= 0 || r.height <= 0) continue;
      zones.push({ el: el, dst: dst, rect: r, left: r.left, top: r.top, right: r.right, bottom: r.bottom, w: r.width, h: r.height });
      el.classList.add('drop-ok');
    }
    return zones;
  }
  function hoverDropZone(zones, x, y, limit) {
    if (!zones || !zones.length) return null;
    var best = null, bestD0 = 1e9;
    var lim = limit || 40;
    for (var i = 0; i < zones.length; i++) {
      var z = zones[i];
      var padX = Math.max(10, z.w * 0.45);
      var padY = Math.min(26, Math.max(12, z.h * 0.28));
      var dx0 = Math.max(z.left - x, 0, x - z.right);
      var dy0 = Math.max(z.top - y, 0, y - z.bottom);
      var dx1 = Math.max(z.left - padX - x, 0, x - (z.right + padX));
      var dy1 = Math.max(z.top - padY - y, 0, y - (z.bottom + padY));
      var over = Math.sqrt(dx1 * dx1 + dy1 * dy1);
      if (over > lim) continue;
      // 실제 영역과의 거리를 우선하되, 여유 히트박스 거리도 약하게 반영
      var d0 = Math.sqrt(dx0 * dx0 + dy0 * dy0 * 0.55) + over * 0.2;
      if (d0 < bestD0) { bestD0 = d0; best = z; }
    }
    return best;
  }
  function clearDropZones(zones) {
    if (!zones) return;
    for (var i = 0; i < zones.length; i++) zones[i].el.classList.remove('drop-ok', 'drop-hover');
  }
  function setDropHover(prevEl, nextEl) {
    if (prevEl === nextEl) return nextEl;
    if (prevEl) prevEl.classList.remove('drop-hover');
    if (nextEl) nextEl.classList.add('drop-hover');
    return nextEl;
  }

  function closestEl(x, y, selector) {
    var el = document.elementFromPoint(x, y);
    if (!el || !el.closest) return null;
    return el.closest(selector);
  }

  // =========================================================================
  // FLIP — 스르륵 날아가는 이동 애니메이션 (약 190ms)
  // =========================================================================
  function prefersReducedMotion() {
    try { return !!(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches); }
    catch (e) { return false; }
  }
  // 렌더링 직전에 현재 카드 위치를 기록
  function captureRects(root) {
    var map = {};
    if (!root) return map;
    var els = root.querySelectorAll('.playing-card[data-uid]');
    for (var i = 0; i < els.length; i++) {
      var el = els[i];
      var r = el.getBoundingClientRect();
      map[el.dataset.uid] = { x: r.left, y: r.top, back: el.classList.contains('back') };
    }
    return map;
  }
  // 렌더링 직후에 이전 위치 → 새 위치로 부드럽게 이동
  function playFlip(root, prev, opts) {
    if (!root || !prev || prefersReducedMotion()) return 0;
    opts = opts || {};
    var dur = opts.duration || 190;
    var easing = opts.easing || 'cubic-bezier(0.22, 0.8, 0.26, 1)';
    var els = root.querySelectorAll('.playing-card[data-uid]');
    var moves = [];
    for (var i = 0; i < els.length; i++) {
      var el = els[i];
      var p = prev[el.dataset.uid];
      if (!p) continue;
      // 뒤집혀서 앞면이 된 카드: 펼침 애니메이션
      if (p.back && !el.classList.contains('back')) {
        el.classList.add('card-reveal');
        (function (node) { setTimeout(function () { node.classList.remove('card-reveal'); }, 320); })(el);
      }
      var r = el.getBoundingClientRect();
      var dx = p.x - r.left, dy = p.y - r.top;
      if (Math.abs(dx) < 1.2 && Math.abs(dy) < 1.2) continue;
      moves.push({ el: el, dx: dx, dy: dy });
    }
    if (!moves.length) return 0;
    for (var m = 0; m < moves.length; m++) {
      var node = moves[m].el;
      node._flipZ = node.style.zIndex;
      node.classList.add('flipping');
      node.style.transition = 'none';
      node.style.transform = 'translate3d(' + moves[m].dx.toFixed(2) + 'px,' + moves[m].dy.toFixed(2) + 'px,0)';
      node.style.zIndex = String(40 + m);
    }
    void root.offsetWidth; // 강제 리플로우
    requestAnimationFrame(function () {
      for (var m2 = 0; m2 < moves.length; m2++) {
        var node2 = moves[m2].el;
        if (!node2.parentNode) continue;
        node2.style.transition = 'transform ' + dur + 'ms ' + easing;
        node2.style.transform = 'translate3d(0,0,0)';
      }
    });
    setTimeout(function () {
      for (var m3 = 0; m3 < moves.length; m3++) {
        var node3 = moves[m3].el;
        node3.classList.remove('flipping');
        node3.style.transition = '';
        node3.style.transform = '';
        node3.style.zIndex = node3._flipZ || '';
      }
    }, dur + 70);
    return moves.length;
  }

  // =========================================================================
  // 승리 세리머니 — 콘페티 + 카드 폭포 (canvas, 100% 자체 코드)
  // =========================================================================
  var fxState = null;
  var FX_COLORS = ['#f94144', '#f3722c', '#f8961e', '#f9c74f', '#90be6d', '#43aa8b', '#4cc9f0', '#4361ee', '#c084fc', '#f472b6', '#fde047', '#34d399'];

  function finishFx() {
    if (!fxState) return;
    cancelAnimationFrame(fxState.raf);
    if (fxState.canvas && fxState.canvas.parentNode) fxState.canvas.parentNode.removeChild(fxState.canvas);
    document.body.classList.remove('fx-on');
    fxState = null;
  }
  function stopCelebrate() { finishFx(); }
  function fxActive() { return !!fxState; }

  function startFx(opts) {
    opts = opts || {};
    var reduced = prefersReducedMotion();
    if (reduced) {
      if (opts.onDone) { var cbR = opts.onDone; opts.onDone = null; cbR(); }
      return false;
    }
    finishFx();

    var canvas = document.createElement('canvas');
    canvas.className = 'fx-canvas';
    canvas.setAttribute('aria-hidden', 'true');
    document.body.appendChild(canvas);
    document.body.classList.add('fx-on');
    var ctx = canvas.getContext('2d');
    if (!ctx) { finishFx(); if (opts.onDone) opts.onDone(); return false; }

    var dpr = Math.min(window.devicePixelRatio || 1, 2);
    var W = Math.max(320, window.innerWidth || 1024);
    var H = Math.max(320, window.innerHeight || 768);
    canvas.width = Math.floor(W * dpr);
    canvas.height = Math.floor(H * dpr);
    canvas.style.width = W + 'px';
    canvas.style.height = H + 'px';
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

    var cascade = opts.cascade !== false;
    var t0 = (window.performance && performance.now) ? performance.now() : Date.now();
    var winDur = opts.duration != null ? opts.duration : (cascade ? 1950 : 1250);
    var endAt = t0 + winDur;
    var onDone = opts.onDone || null;
    var pieces = [];
    var cards = [];

    function addPiece(x, y, vx, vy, extra) {
      var p = {
        x: x, y: y, vx: vx, vy: vy,
        w: 5 + Math.random() * 6, h: 8 + Math.random() * 8,
        rot: Math.random() * Math.PI * 2, vr: (Math.random() - 0.5) * 0.35,
        color: FX_COLORS[Math.floor(Math.random() * FX_COLORS.length)],
        shape: Math.random() < 0.28 ? 'circle' : (Math.random() < 0.38 ? 'ribbon' : 'rect'),
        life: 0, ttl: 1.6 + Math.random() * 1.1,
        sway: 0.6 + Math.random() * 1.4, ph: Math.random() * Math.PI * 2
      };
      if (extra) for (var k in extra) p[k] = extra[k];
      pieces.push(p);
    }
    function cannon(ox, oy, ang, n, power) {
      for (var i = 0; i < n; i++) {
        var a = ang + (Math.random() - 0.5) * 0.55;
        var sp = power * (0.55 + Math.random() * 0.65);
        addPiece(ox, oy, Math.cos(a) * sp, Math.sin(a) * sp);
      }
    }
    var count = opts.count || 170;
    if (opts.burst) {
      // 한가운데서 사방으로 터지는 작은 축하
      cannon(W * 0.5, H * 0.42, -Math.PI / 2, Math.round(count * 0.5), 520);
      cannon(W * 0.5, H * 0.42, Math.PI / 2, Math.round(count * 0.5), 420);
    } else {
      cannon(W * 0.06, H * 0.78, -Math.PI / 3.1, Math.round(count * 0.34), 760);
      cannon(W * 0.94, H * 0.78, -Math.PI + Math.PI / 3.1, Math.round(count * 0.34), 760);
      for (var ri = 0; ri < Math.round(count * 0.4); ri++) {
        addPiece(Math.random() * W, -20 - Math.random() * H * 0.25,
          (Math.random() - 0.5) * 90, 120 + Math.random() * 160, { ttl: 1.9 + Math.random() * 0.9 });
      }
    }

    // ---- 카드 폭포 ----
    var cardW = 46, cardH = 64;
    var firstCard = document.querySelector('#board .playing-card');
    if (firstCard) {
      var cr = firstCard.getBoundingClientRect();
      if (cr.width > 20) { cardW = Math.max(30, Math.min(64, cr.width * 0.92)); cardH = cardW * 1.4; }
    } else if (W < 500) { cardW = 34; cardH = 48; }

    var sources = opts.sources;
    if (!sources) {
      sources = [];
      if (cascade) {
        var srcEls = document.querySelectorAll('#topRow .foundation-pile, #topRow .sp-sets .set-slot.filled');
        for (var si = 0; si < srcEls.length; si++) {
          var rr = srcEls[si].getBoundingClientRect();
          if (rr.width > 0 && rr.height > 0) sources.push({ x: rr.left + rr.width / 2, y: rr.top + rr.height / 2 });
        }
        if (!sources.length) sources.push({ x: W / 2, y: H * 0.3 });
      }
    }
    var deck = makeDeck(1);
    var spawnEvery = cascade ? 26 : 1e9;
    var nextSpawn = t0 + 120;
    var spawnIdx = 0;
    var cardSeq = 0;
    var totalCascade = cascade ? 52 : 0;
    var floorY = H - 10;

    function spawnCard() {
      var src = sources[spawnIdx % sources.length];
      spawnIdx++;
      var card = deck[cardSeq % deck.length];
      cardSeq++;
      var dir = (spawnIdx % 2 === 0) ? 1 : -1;
      cards.push({
        x: src.x + (Math.random() - 0.5) * 10,
        y: src.y + (Math.random() - 0.5) * 8,
        vx: dir * (60 + Math.random() * 170),
        vy: -(360 + Math.random() * 260),
        rot: (Math.random() - 0.5) * 0.8,
        vr: dir * (2.2 + Math.random() * 3.2),
        card: card, bounced: 0, rest: false
      });
    }
    function rrPath(c, x, y, w, h, r) {
      c.beginPath();
      c.moveTo(x + r, y);
      c.arcTo(x + w, y, x + w, y + h, r);
      c.arcTo(x + w, y + h, x, y + h, r);
      c.arcTo(x, y + h, x, y, r);
      c.arcTo(x, y, x + w, y, r);
      c.closePath();
    }
    function drawCard(cd, alpha) {
      ctx.save();
      ctx.globalAlpha = alpha;
      ctx.translate(cd.x, cd.y);
      ctx.rotate(cd.rot);
      ctx.shadowColor = 'rgba(0,0,0,0.28)';
      ctx.shadowBlur = 8;
      ctx.shadowOffsetY = 3;
      ctx.fillStyle = '#fffdf7';
      rrPath(ctx, -cardW / 2, -cardH / 2, cardW, cardH, cardW * 0.1);
      ctx.fill();
      ctx.shadowColor = 'transparent';
      ctx.strokeStyle = 'rgba(15,23,42,0.25)';
      ctx.lineWidth = 1;
      rrPath(ctx, -cardW / 2, -cardH / 2, cardW, cardH, cardW * 0.1);
      ctx.stroke();
      var red = cd.card.s === 1 || cd.card.s === 2;
      ctx.fillStyle = red ? '#c81e3a' : '#172033';
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      ctx.font = '800 ' + Math.round(cardW * 0.42) + 'px system-ui, -apple-system, sans-serif';
      ctx.fillText(RANK[cd.card.r], 0, -cardH * 0.16);
      ctx.font = Math.round(cardW * 0.5) + 'px system-ui, -apple-system, sans-serif';
      ctx.fillText(['♠', '♥', '♦', '♣'][cd.card.s], 0, cardH * 0.22);
      ctx.restore();
    }

    fxState = { canvas: canvas, raf: 0 };
    var lastT = t0;
    function frame(t) {
      if (!fxState) return;
      var dt = Math.min(0.05, Math.max(0, (t - lastT) / 1000));
      lastT = t;
      ctx.clearRect(0, 0, W, H);

      // 카드 생성 (홈 셀에서 차례로 튀어 오름)
      while (cascade && t >= nextSpawn && cardSeq < totalCascade) {
        spawnCard();
        nextSpawn += spawnEvery;
      }

      // 카드 물리 + 그리기
      var remain = endAt - t;
      var cardAlpha = remain < 420 ? Math.max(0, remain / 420) : 1;
      for (var ci = 0; ci < cards.length; ci++) {
        var cd = cards[ci];
        if (!cd.rest) {
          cd.vy += 1500 * dt;
          cd.x += cd.vx * dt;
          cd.y += cd.vy * dt;
          cd.rot += cd.vr * dt;
          if (cd.x < cardW * 0.5) { cd.x = cardW * 0.5; cd.vx = Math.abs(cd.vx) * 0.75; }
          if (cd.x > W - cardW * 0.5) { cd.x = W - cardW * 0.5; cd.vx = -Math.abs(cd.vx) * 0.75; }
          if (cd.y > floorY - cardH / 2 && cd.vy > 0) {
            cd.y = floorY - cardH / 2;
            cd.vy = -cd.vy * 0.56;
            cd.vx *= 0.9;
            cd.vr = -cd.vr * 0.6;
            cd.bounced++;
            if (Math.abs(cd.vy) < 70 || cd.bounced > 6) { cd.rest = true; cd.vx = 0; cd.vy = 0; }
          }
        } else {
          cd.vr *= 0.9;
          cd.rot += cd.vr * dt;
        }
        drawCard(cd, cardAlpha);
      }
      ctx.globalAlpha = 1;

      // 색종이 꽃가루
      for (var pi = pieces.length - 1; pi >= 0; pi--) {
        var p = pieces[pi];
        p.life += dt;
        if (p.life > p.ttl) { pieces.splice(pi, 1); continue; }
        p.vy += 520 * dt;
        p.vx *= (1 - 0.9 * dt);
        p.vy *= (1 - 0.25 * dt);
        p.x += p.vx * dt + Math.sin(p.life * 5 * p.sway + p.ph) * 18 * dt;
        p.y += p.vy * dt;
        p.rot += p.vr * (1 + Math.abs(p.vx) * 0.002);
        var fade = (p.ttl - p.life) < 0.35 ? Math.max(0, (p.ttl - p.life) / 0.35) : 1;
        ctx.save();
        ctx.globalAlpha = fade;
        ctx.translate(p.x, p.y);
        ctx.rotate(p.rot);
        ctx.fillStyle = p.color;
        if (p.shape === 'circle') {
          ctx.beginPath();
          ctx.arc(0, 0, p.w * 0.55, 0, Math.PI * 2);
          ctx.fill();
        } else if (p.shape === 'ribbon') {
          ctx.fillRect(-p.w * 0.35, -p.h * 0.9, p.w * 0.7, p.h * 1.8);
        } else {
          var sq = Math.abs(Math.cos(p.rot * 1.7));
          ctx.fillRect(-p.w / 2, -p.h / 2, p.w, p.h * (0.25 + 0.75 * sq));
        }
        ctx.restore();
      }

      // 결과 모달 콜백 (카드 폭포가 펼쳐진 뒤)
      if (onDone && t >= endAt) {
        var cb = onDone;
        onDone = null;
        try { cb(); } catch (e) { /* noop */ }
      }
      // 폭포 시간이 끝나면 카드 정리(서서히 사라진 뒤)
      if (t >= endAt) cards.length = 0;
      // 다 정리되면 캔버스 제거
      if (t > endAt + 800 && !cards.length && !pieces.length) {
        finishFx();
        return;
      }
      if (t > endAt + (winDur > 0 ? 700 : 2200)) { finishFx(); return; }
      fxState.raf = requestAnimationFrame(frame);
    }
    if (opts.winSound !== false) playSound('win');
    fxState.raf = requestAnimationFrame(frame);
    return true;
  }

  // 카드 게임 승리: 콘페티 + 카드 폭포 → onDone (결과 모달)
  function celebrate(opts) {
    opts = opts || {};
    var o = {};
    for (var k in opts) o[k] = opts[k];
    if (o.cascade == null) o.cascade = true;
    if (o.duration == null) o.duration = o.cascade ? 1950 : 1250;
    return startFx(o);
  }
  // 작은 축하(세트 완성 등): 짧은 콘페티만
  function confetti(opts) {
    opts = opts || {};
    var o = {
      cascade: false, count: opts.count || 70, duration: 0,
      winSound: false, burst: true, onDone: null
    };
    return startFx(o);
  }

  // 초기 적용: 큰 글씨 모드 · 테이블 테마
  try { applyBigFont(); document.documentElement.dataset.tableTheme = tableTheme(); } catch (e) { /* noop */ }
  // 게임 페이지 전적 블록 첫 렌더 + 뒤로 가기 복귀 시 갱신
  try { renderGameStats(); } catch (eGs) { /* noop */ }
  window.addEventListener('pageshow', function () { try { renderGameStats(); } catch (eGs2) { /* noop */ } });
  // 설정 팝오버가 있는 페이지에서 자동 연결 (defer 스크립트: DOM 준비 완료)
  try { if (document.getElementById('btn-settings')) initGameSettings(); } catch (e2) { /* noop */ }

  window.MD = {
    SUITS: SUITS, RANK: RANK, GAME_NAMES: GAME_NAMES,
    bigFontOn: bigFontOn, setBigFont: setBigFont,
    tableTheme: tableTheme, setTableTheme: setTableTheme, TABLE_THEMES: TABLE_THEMES,
    ambientMode: ambientModeName, ambientActive: ambientActive, setAmbient: setAmbient,
    hintBubble: hintBubble, hideHintBubble: hideHintBubble,
    cardKo: function (c) { return SUITS[c.s].name + ' ' + RANK[c.r]; },
    suitSVG: suitSVG, suitSymbol: suitSymbol, isRed: isRed, cardName: cardName, cardText: cardText,
    makeDeck: makeDeck, mulberry32: mulberry32, hashStr: hashStr, shuffle: shuffle,
    dateKey: dateKey, prevDateKey: prevDateKey, dateLabel: dateLabel,
    dailyNumber: dailyNumber, dailySeedInt: dailySeedInt,
    get: get, set: set, getStats: getStats, recordWin: recordWin, recordLose: recordLose,
    resetStreak: resetStreak, getRecent: getRecent, isDailyDone: isDailyDone,
    GAME_IDS: GAME_IDS, GAME_MODES: GAME_MODES, LEGACY_MODE: LEGACY_MODE, normalizeMode: normalizeMode,
    renderGameStats: renderGameStats,
    fmtTime: fmtTime, commaNum: commaNum, calcScore: calcScore,
    toast: toast, showOverlay: showOverlay, hideOverlay: hideOverlay,
    createCardEl: createCardEl, calcCardWidth: calcCardWidth,
    cardHeadH: cardHeadH, cardHeadFactor: cardHeadFactor,
    autoFoundOn: autoFoundOn, setAutoFound: setAutoFound, autoCompleteOn: autoCompleteOn, setAutoComplete: setAutoComplete,
    isMobileLike: isMobileLike, oneTapOn: oneTapOn, bindOneTapToggle: bindOneTapToggle,
    showGhost: showGhost, moveGhost: moveGhost, removeGhost: removeGhost,
    prepareDropZones: prepareDropZones, hoverDropZone: hoverDropZone,
    clearDropZones: clearDropZones, setDropHover: setDropHover,
    closestEl: closestEl,
    captureRects: captureRects, playFlip: playFlip, prefersReducedMotion: prefersReducedMotion,
    sound: playSound, soundEnabled: soundEnabled, bindSoundToggle: bindSoundToggle,
    celebrate: celebrate, confetti: confetti, stopCelebrate: stopCelebrate, fxActive: fxActive,
    markEnded: markEnded, clearEnded: clearEnded, isEnded: isEnded, hideEndBanner: hideEndBanner
  };
})();
