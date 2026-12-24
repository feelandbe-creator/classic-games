// =========================================================================
// MindDeck — 홈 페이지 (게임 카드 하단 요약 + 난이도별 오늘·누적 게임 전적)
// =========================================================================
(function () {
  'use strict';
  var MD = window.MD;
  if (!MD) return;

  var GAME_IDS = MD.GAME_IDS || [];
  var GAME_MODES = MD.GAME_MODES || {};
  var LEGACY_MODE = MD.LEGACY_MODE || 'legacy';
  var LEGACY_LABEL = '이전 기록';

  // ---- 게임 카드 하단 기록 요약 ----
  function bestMin(obj) {
    if (!obj) return null;
    var best = null;
    for (var k in obj) {
      if (typeof obj[k] === 'number' && (best === null || obj[k] < best)) best = obj[k];
    }
    return best;
  }

  function statTextFor(stats, g) {
    var s = stats[g] || {};
    if (g === 'freecell' || g === 'klondike' || g === 'spider' || g === 'mahjong' || g === 'shisensho') {
      return s.wins ? '승리 ' + s.wins + ' · 연승 ' + (s.streak || 0) : '아직 기록 없음';
    }
    if (g === 'gomoku') {
      return (s.wins || s.losses) ? '승리 ' + (s.wins || 0) + ' · 패 ' + (s.losses || 0) : '아직 기록 없음';
    }
    if (g === 'block-puzzle') {
      var bm = MD.get('block-puzzle:best', {}) || {};
      var bs = 0, played = 0, mk;
      for (mk in bm) if (typeof bm[mk] === 'number' && bm[mk] > bs) bs = bm[mk];
      var modes = (stats.byMode && stats.byMode['block-puzzle']) || {};
      for (mk in modes) { var me = modes[mk] || {}; played += (me.wins || 0) + (me.losses || 0); }
      if (!bs && !played) return '아직 기록 없음';
      var bparts = [];
      if (bs) bparts.push('최고 ' + MD.commaNum(bs) + '점');
      if (played) bparts.push(played + '판');
      return bparts.join(' · ');
    }
    var best = bestMin(s.bestTime);
    return s.wins ? '승리 ' + s.wins + ' · 최고 ' + MD.fmtTime(best) : '아직 기록 없음';
  }

  function renderCardStats(stats) {
    Array.prototype.forEach.call(document.querySelectorAll('[data-card-stat]'), function (el) {
      el.textContent = statTextFor(stats, el.getAttribute('data-card-stat'));
    });
  }

  // ---- 난이도별 오늘 · 누적 전적 ----
  function blankRec() { return { wins: 0, losses: 0, bestTime: null }; }

  function readRec(container, game, mode) {
    var e = container && container[game] && container[game][mode];
    if (!e) return blankRec();
    return {
      wins: e.wins || 0,
      losses: e.losses || 0,
      bestTime: (typeof e.bestTime === 'number') ? e.bestTime : null
    };
  }

  function playText(rec, game) {
    var w = rec.wins || 0, l = rec.losses || 0;
    if (w + l === 0) return '';
    if (game === 'block-puzzle') return (w + l) + '판';
    return w + '승' + (l > 0 ? ' ' + l + '패' : '');
  }

  function todayText(rec, game) {
    return playText(rec, game) || '—';
  }

  function allText(rec, game, mode) {
    var parts = [];
    var p = playText(rec, game);
    if (p) parts.push(p);
    if (game === 'block-puzzle') {
      var bm = MD.get('block-puzzle:best', {}) || {};
      var bs = bm[mode];
      if (typeof bs === 'number' && bs > 0) parts.push('최고 ' + MD.commaNum(bs) + '점');
      return parts.length ? parts.join(' · ') : '—';
    }
    var w = rec.wins || 0, l = rec.losses || 0;
    if (l > 0 && w + l > 0) parts.push('승률 ' + Math.round(w / (w + l) * 100) + '%');
    if (rec.bestTime != null) parts.push('최고 ' + MD.fmtTime(rec.bestTime));
    return parts.length ? parts.join(' · ') : '—';
  }

  function totalText(rec, game) {
    var w = rec.wins || 0, l = rec.losses || 0;
    if (game === 'block-puzzle') return (w + l) + '판';
    return w + '승' + (l > 0 ? ' ' + l + '패' : '');
  }

  function sumRecords(container, game) {
    var t = blankRec();
    var modes = container && container[game];
    if (!modes) return t;
    for (var mk in modes) {
      var e = modes[mk] || {};
      t.wins += e.wins || 0;
      t.losses += e.losses || 0;
      if (typeof e.bestTime === 'number' && (t.bestTime == null || e.bestTime < t.bestTime)) t.bestTime = e.bestTime;
    }
    return t;
  }

  function dateHeading() {
    var now = new Date();
    var wd = ['일', '월', '화', '수', '목', '금', '토'][now.getDay()];
    return MD.dateLabel(MD.dateKey(now)) + ' (' + wd + ') 기준';
  }

  function ensureLegacyRow(card, game) {
    var table = card.querySelector('.stat-table');
    if (!table) return null;
    var sel = '[data-stat-row="' + game + ':' + LEGACY_MODE + '"]';
    var row = table.querySelector(sel);
    if (!row) {
      row = document.createElement('div');
      row.className = 'stat-row';
      row.setAttribute('data-stat-row', game + ':' + LEGACY_MODE);
      row.innerHTML = '<span class="sm-mode">' + LEGACY_LABEL + '</span>' +
        '<span class="sm-today" data-stat-cell="' + game + ':' + LEGACY_MODE + ':today">—</span>' +
        '<span class="sm-all" data-stat-cell="' + game + ':' + LEGACY_MODE + ':all">—</span>';
      table.appendChild(row);
    }
    return row;
  }

  function renderStats() {
    var stats = MD.getStats();
    var todayKey = MD.dateKey();
    var byMode = stats.byMode || {};
    var byDay = (stats.byDay && stats.byDay[todayKey]) || {};

    var dateEl = document.getElementById('stats-date');
    if (dateEl) dateEl.textContent = dateHeading();

    GAME_IDS.forEach(function (game) {
      var card = document.querySelector('[data-stat-game="' + game + '"]');
      if (!card) return;

      var modes = GAME_MODES[game] || [];
      modes.forEach(function (m) {
        var row = card.querySelector('[data-stat-row="' + game + ':' + m.id + '"]');
        if (!row) return;
        var today = readRec(byDay, game, m.id);
        var all = readRec(byMode, game, m.id);
        paintRow(row, game, m.id, today, all);
      });

      // 예전 형식에서 옮겨 온 '이전 기록'이 있으면 행을 덧붙여 보여 준다
      var legacyAll = readRec(byMode, game, LEGACY_MODE);
      var hasLegacy = (legacyAll.wins + legacyAll.losses) > 0 || legacyAll.bestTime != null;
      var legacyRow = card.querySelector('[data-stat-row="' + game + ':' + LEGACY_MODE + '"]');
      if (hasLegacy) {
        legacyRow = ensureLegacyRow(card, game);
        paintRow(legacyRow, game, LEGACY_MODE, blankRec(), legacyAll);
      } else if (legacyRow) {
        legacyRow.parentNode.removeChild(legacyRow);
      }

      var totalEl = card.querySelector('[data-stat-total="' + game + '"]');
      if (totalEl) {
        var todayTotal = sumRecords(byDay, game);
        var allTotal = sumRecords(byMode, game);
        totalEl.textContent = '오늘 ' + totalText(todayTotal, game) + ' · 누적 ' + totalText(allTotal, game);
      }
    });
  }

  function paintRow(row, game, mode, today, all) {
    var tEl = row.querySelector('[data-stat-cell="' + game + ':' + mode + ':today"]');
    var aEl = row.querySelector('[data-stat-cell="' + game + ':' + mode + ':all"]');
    var tTxt = todayText(today, game);
    var aTxt = allText(all, game, mode);
    var isBp = game === 'block-puzzle';
    if (tEl) {
      tEl.textContent = tTxt;
      tEl.title = (today.wins + today.losses > 0) ? ('오늘 ' + totalText(today, game)) : '오늘 기록 없음';
    }
    if (aEl) {
      aEl.textContent = aTxt;
      var tip = ['누적 ' + totalText(all, game)];
      if (!isBp && all.losses > 0) tip.push('승률 ' + Math.round(all.wins / (all.wins + all.losses) * 100) + '%');
      if (isBp) {
        var bm = MD.get('block-puzzle:best', {}) || {};
        if (typeof bm[mode] === 'number' && bm[mode] > 0) tip.push('최고 점수 ' + MD.commaNum(bm[mode]) + '점');
      } else if (all.bestTime != null) tip.push('최고 기록 ' + MD.fmtTime(all.bestTime));
      aEl.title = (all.wins + all.losses > 0 || all.bestTime != null) ? tip.join(' · ') : '누적 기록 없음';
    }
    var active = (today.wins + today.losses + all.wins + all.losses) > 0 || all.bestTime != null;
    row.classList.toggle('has-record', active);
    row.classList.toggle('is-empty', !active);
  }

  function renderAll() {
    var stats = MD.getStats();
    renderCardStats(stats);
    renderStats();
    renderSummary(stats);
    renderContinue();
    renderQuick();
  }

  // ---- 3초 만에 바로 한 판 (최상단 히어로 액션 배너) · 연속 달성(스트릭) · 배지 ----
  var QUICK_GAMES = [
    { id: 'freecell', file: 'freecell.html', name: '프리셀', line: '빈칸을 활용해 카드를 정리하는 클래식 카드 게임', icon: 'freecell' },
    { id: 'klondike', file: 'klondike.html', name: '클론다이크', line: '가장 익숙한 7줄 카드 배열 — 1장·3장 뽑기', icon: 'klondike' },
    { id: 'spider', file: 'spider.html', name: '스파이더', line: '1수트부터 4수트까지, 8세트를 완성해요', icon: 'spider' },
    { id: 'sudoku', file: 'sudoku.html', name: '스도쿠', line: '쉬움·보통·어려움 — 이유까지 알려주는 힌트', icon: 'sudoku' },
    { id: 'minesweeper', file: 'minesweeper.html', name: '지뢰찾기', line: '추측 없는 판으로 논리만으로 끝까지', icon: 'minesweeper' },
    { id: 'mahjong', file: 'mahjong.html', name: '마작 솔리테어', line: '거북이·성·피라미드 — 짝을 이어 144패 정리', icon: 'mahjong' },
    { id: 'shisensho', file: 'shisensho.html', name: '사천성', line: '같은 패를 세 번 이하로 꺾어 이어 없애기', icon: 'shisensho' },
    { id: 'gomoku', file: 'gomoku.html', name: '오목', line: 'AI 초급·중급·고급과 한 판, 2인 대전도', icon: 'gomoku' },
    { id: 'block-puzzle', file: 'block-puzzle.html', name: '블록 퍼즐', line: '3조각을 놓아 줄을 지우는 10×10 퍼즐', icon: 'blockpuzzle' }
  ];
  function quickPick() {
    var dk = MD.dateKey();
    var n = MD.dailySeedInt('quick', dk) % QUICK_GAMES.length;
    return QUICK_GAMES[n];
  }
  function renderQuick() {
    var card = document.getElementById('quickCard');
    if (!card) return;
    var ico = document.getElementById('quickIco'), kicker = document.getElementById('quickKicker'), title = document.getElementById('quickTitle');
    var note = document.getElementById('quickNote'), go = document.getElementById('quickGo'), goText = document.getElementById('quickGoText');
    var daily = document.getElementById('quickDaily'), dailyText = document.getElementById('quickDailyText');
    var pick = quickPick();
    var dk = MD.dateKey();
    // 이어서 하던 게임이 있으면 가장 최근 것 하나를 가장 크게
    var pm = (MD.getProgressMap && MD.getProgressMap()) || {};
    var latest = null;
    for (var g in pm) { var p = pm[g]; if (p && (!latest || (p.at || 0) > (latest.at || 0))) latest = p; }
    if (latest) {
      var file = latest.file || (latest.game + '.html');
      card.classList.add('is-continue');
      if (kicker) kicker.textContent = '이어서 하던 게임 — 한 번 누르면 바로 이어집니다';
      if (title) title.textContent = latest.title || (MD.GAME_NAMES[latest.game] || '하던 게임');
      if (note) note.textContent = latest.note ? (latest.note + ' · 멈춘 자리에서 계속') : '멈춘 자리에서 바로 이어서';
      if (go) go.setAttribute('href', file + '?resume=1');
      if (goText) goText.textContent = '이어하기';
      if (ico) ico.innerHTML = MD.icon(GAME_ICON[latest.game] || 'play', 24);
    } else {
      card.classList.remove('is-continue');
      if (kicker) kicker.textContent = '3초 만에 바로 한 판 — 오늘의 추천';
      if (title) title.textContent = pick.name;
      if (note) note.textContent = pick.line;
      if (go) go.setAttribute('href', pick.file);
      if (goText) goText.textContent = '바로 시작';
      if (ico) ico.innerHTML = MD.icon(pick.icon || 'bolt', 24);
    }
    if (daily) daily.setAttribute('href', pick.file + '?daily=' + encodeURIComponent(dk));
    if (dailyText) dailyText.textContent = pick.name + ' 오늘의 도전';
    renderStreakBadges();
  }
  function renderStreakBadges() {
    var cur = MD.currentStreak ? MD.currentStreak() : 0;
    var best = MD.bestStreak ? MD.bestStreak() : 0;
    var earned = MD.earnedBadgeCount ? MD.earnedBadgeCount() : 0;
    var total = (MD.BADGES && MD.BADGES.length) || 12;
    var hs = document.getElementById('homeStreakText'); if (hs) hs.textContent = cur + '일 연속';
    var hb = document.getElementById('homeBadgesText'); if (hb) hb.textContent = earned + ' / ' + total;
    var hsc = document.getElementById('homeStreak'); if (hsc) hsc.title = '오늘의 도전 · 오늘의 3분 한 수 연속 달성 (최고 ' + best + '일)';
    var ss = document.querySelector('#statsStreak span'); if (ss) ss.textContent = cur + '일 연속 (최고 ' + best + '일)';
    var sb = document.getElementById('statsBadgeCount'); if (sb) sb.textContent = '배지 ' + earned + ' / ' + total;
  }

  // ---- 내 전적 요약 (접힌 details 안의 한 줄 요약) ----
  function sumWL(container) {
    var w = 0, l = 0, bp = 0;
    GAME_IDS.forEach(function (g) {
      var modes = container && container[g];
      if (!modes) return;
      for (var mk in modes) {
        var e = modes[mk] || {};
        if (g === 'block-puzzle') { bp += (e.wins || 0) + (e.losses || 0); continue; }
        w += e.wins || 0; l += e.losses || 0;
      }
    });
    return { w: w, l: l, bp: bp };
  }
  function renderSummary(stats) {
    var el = document.getElementById('stats-summary');
    if (!el) return;
    var tk = MD.dateKey();
    var today = sumWL((stats.byDay && stats.byDay[tk]) || {});
    var all = sumWL(stats.byMode || {});
    if (all.w + all.l + all.bp === 0) {
      el.textContent = '첫 한 판을 시작해 보세요';
    } else {
      el.textContent = '오늘 ' + today.w + '승' + (today.l ? ' ' + today.l + '패' : '') + ' · 누적 ' + all.w + '승' + (all.l ? ' ' + all.l + '패' : '') + (all.bp ? ' · 블록 퍼즐 ' + all.bp + '판' : '') + ' · 펼쳐 보기';
    }
  }

  // ---- 하던 게임 이어하기 · 막힌 장면 다시 풀기 ----
  var GAME_ICON = { freecell: 'freecell', klondike: 'klondike', spider: 'spider', sudoku: 'sudoku', minesweeper: 'minesweeper', mahjong: 'mahjong', shisensho: 'shisensho', gomoku: 'gomoku', 'block-puzzle': 'blockpuzzle' };
  function escHtml(s) {
    return String(s == null ? '' : s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
  }
  function fmtAgo(ts) {
    if (!ts) return '';
    var diff = Math.max(0, Date.now() - ts);
    var min = Math.floor(diff / 60000);
    if (min < 1) return '방금 전';
    if (min < 60) return min + '분 전';
    var hr = Math.floor(min / 60);
    if (hr < 24) return hr + '시간 전';
    var d = new Date(ts);
    return (d.getMonth() + 1) + '월 ' + d.getDate() + '일';
  }
  function renderContinue() {
    var grid = document.getElementById('continueGrid');
    var area = document.getElementById('continueArea');
    var head = document.getElementById('progressHead');
    var first = document.getElementById('firstVisit');
    var sceneGrid = document.getElementById('sceneGrid');
    var sceneHead = document.getElementById('sceneHead');
    if (!grid || !area) return;
    var pm = (MD.getProgressMap && MD.getProgressMap()) || {};
    var cards = [];
    GAME_IDS.forEach(function (g) {
      var p = pm[g];
      if (!p) return;
      var file = p.file || (g + '.html');
      cards.push('<article class="continue-card" data-continue-game="' + escHtml(g) + '">' +
        '<span class="cc-ico" aria-hidden="true">' + MD.icon(GAME_ICON[g] || 'gamepad', 20) + '</span>' +
        '<div class="cc-body"><b>' + escHtml(p.title || g) + '</b><span class="cc-note">' + escHtml(p.note || '') + '</span></div>' +
        '<a class="btn small primary cc-go" href="' + escHtml(file) + '?resume=1">' + MD.icon('play', 13) + ' 이어하기</a>' +
        '<button type="button" class="cc-x" data-drop-progress="' + escHtml(g) + '" aria-label="이어하기 지우기">' + MD.icon('close', 13) + '</button></article>');
    });
    grid.innerHTML = cards.join('');
    if (head) head.hidden = cards.length === 0;

    var scenes = (MD.getScenes && MD.getScenes()) || [];
    if (sceneGrid) {
      sceneGrid.innerHTML = scenes.map(function (s) {
        var file = s.file || (s.game ? s.game + '.html' : 'index.html');
        return '<article class="continue-card scene-card" data-scene-id="' + escHtml(s.id) + '">' +
          '<span class="cc-ico" aria-hidden="true">' + MD.icon('pin', 20) + '</span>' +
          '<div class="cc-body"><b>' + escHtml(s.title || '') + ' · 막힌 장면</b><span class="cc-note">' + escHtml(s.note || '') + ' · ' + escHtml(fmtAgo(s.at)) + '</span></div>' +
          '<a class="btn small primary cc-go" href="' + escHtml(file) + '?scene=' + encodeURIComponent(s.id) + '">' + MD.icon('refresh', 13) + ' 다시 도전</a>' +
          '<button type="button" class="cc-x" data-del-scene="' + escHtml(s.id) + '" aria-label="저장한 장면 삭제">' + MD.icon('close', 13) + '</button></article>';
      }).join('');
    }
    if (sceneHead) sceneHead.hidden = scenes.length === 0;
    var hasAny = cards.length > 0 || scenes.length > 0;
    area.hidden = !hasAny;
    if (first) first.hidden = hasAny;
  }

  // ---- 오늘의 도전 메뉴 토글 ----
  (function initDailyMenu() {
    var btn = document.getElementById('btn-today-daily');
    var menu = document.getElementById('todayDailyMenu');
    if (!btn || !menu) return;
    var dk = MD.dateKey();
    Array.prototype.forEach.call(menu.querySelectorAll('.daily-chip'), function (a) {
      a.setAttribute('href', (a.getAttribute('href') || '').replace('TODAY', dk));
    });
    btn.addEventListener('click', function () {
      var open = menu.hidden;
      menu.hidden = !open;
      btn.setAttribute('aria-expanded', open ? 'true' : 'false');
    });
  })();

  // ---- 이어하기·장면·전적 이벤트 ----
  document.addEventListener('click', function (e) {
    var t = e.target && e.target.closest ? e.target.closest('[data-del-scene], [data-drop-progress]') : null;
    if (!t) return;
    if (t.hasAttribute('data-del-scene')) {
      if (window.MD && MD.removeScene) MD.removeScene(t.getAttribute('data-del-scene'));
      if (window.MD && MD.toast) MD.toast('🗑 저장한 장면을 지웠습니다.');
    } else if (t.hasAttribute('data-drop-progress')) {
      if (window.MD && MD.clearProgress) MD.clearProgress(t.getAttribute('data-drop-progress'));
      if (window.MD && MD.toast) MD.toast('이어하기 목록에서 지웠습니다.');
    }
    renderContinue();
    renderSummary(MD.getStats());
  });
  window.addEventListener('md:progress-changed', function () { renderContinue(); renderQuick(); });
  window.addEventListener('md:scenes-changed', function () { renderContinue(); });
  window.addEventListener('md:streak-changed', function () { renderStreakBadges(); });
  window.addEventListener('md:badges-changed', function () { renderStreakBadges(); });

  renderAll();

  // 다른 탭에서 게임을 끝냈거나 뒤로 가기(bfcache)로 돌아왔을 때 최신 기록으로 다시 그린다
  window.addEventListener('pageshow', renderAll);
  window.addEventListener('md:stats-changed', renderAll);
  window.addEventListener('md:stats-restored', renderAll);
  window.addEventListener('storage', function (e) {
    if (e.key === 'md:stats' || e.key === 'md:progress' || e.key === 'md:scenes' || e.key === 'md:streak' || e.key === 'md:badges' || e.key === null) renderAll();
  });
  document.addEventListener('visibilitychange', function () {
    if (!document.hidden) renderAll();
  });
})();
