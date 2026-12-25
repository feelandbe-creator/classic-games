// =========================================================================
// Hey, My Brain! — 홈 페이지 (게임 카드 하단 요약 · 지금 바로 한 판 · 막힌 장면 · 업데이트)
//  · 2026-12-24i: 홈의 ‘하던 게임 이어하기’ 박스와 ‘내 전적’ 박스 제거.
//    이어하기는 게임 페이지에 들어가면 자동 저장(md:<game>:save)에서 바로 복원됩니다.
// =========================================================================
(function () {
  'use strict';
  var MD = window.MD;
  if (!MD) return;

  var GAME_IDS = MD.GAME_IDS || [];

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
    if (g === 'freecell' || g === 'klondike' || g === 'spider' || g === 'pyramid' || g === 'mahjong' || g === 'shisensho') {
      return s.wins ? '승리 ' + s.wins + ' · 연승 ' + (s.streak || 0) : '아직 기록 없음';
    }
    if (g === 'gomoku') {
      return (s.wins || s.losses) ? '승리 ' + (s.wins || 0) + ' · 패 ' + (s.losses || 0) : '아직 기록 없음';
    }
    if (g === 'block-puzzle' || g === 'game-2048') {
      var bm = MD.get(g + ':best', {}) || {};
      var bs = 0, played = 0, mk;
      for (mk in bm) if (typeof bm[mk] === 'number' && bm[mk] > bs) bs = bm[mk];
      var modes = (stats.byMode && stats.byMode[g]) || {};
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

  function renderAll() {
    var stats = MD.getStats();
    renderCardStats(stats);
    renderScenes();
    renderQuick();
  }

  // ---- 지금 바로 한 판 (오늘의 추천) · 연속 달성(스트릭) · 배지 ----
  var QUICK_GAMES = [
    { id: 'freecell', file: 'freecell.html', name: '프리셀', line: '빈칸을 활용해 카드를 정리하는 클래식 카드 게임', icon: 'freecell' },
    { id: 'klondike', file: 'klondike.html', name: '클론다이크', line: '가장 익숙한 7줄 카드 배열 — 1장·3장 뽑기', icon: 'klondike' },
    { id: 'spider', file: 'spider.html', name: '스파이더', line: '1수트부터 4수트까지, 8세트를 완성해요', icon: 'spider' },
    { id: 'sudoku', file: 'sudoku.html', name: '스도쿠', line: '쉬움·보통·어려움 — 이유까지 알려주는 힌트', icon: 'sudoku' },
    { id: 'minesweeper', file: 'minesweeper.html', name: '지뢰찾기', line: '추측 없는 판으로 논리만으로 끝까지', icon: 'minesweeper' },
    { id: 'mahjong', file: 'mahjong.html', name: '마작 솔리테어', line: '거북이·성·피라미드 — 짝을 이어 144패 정리', icon: 'mahjong' },
    { id: 'shisensho', file: 'shisensho.html', name: '사천성', line: '같은 패를 두 번 이하로 꺾어 이어 없애요', icon: 'shisensho' },
    { id: 'gomoku', file: 'gomoku.html', name: '오목', line: 'AI 초급·중급·고급과 한 판, 2인 대전도', icon: 'gomoku' },
    { id: 'block-puzzle', file: 'block-puzzle.html', name: '블록 퍼즐', line: '3조각을 놓아 줄을 지우는 10×10 퍼즐', icon: 'blockpuzzle' },
    { id: 'pyramid', file: 'pyramid.html', name: '피라미드 솔리테어', line: '합이 13이 되는 두 장(또는 K 한 장)을 없애요', icon: 'pyramid' },
    { id: 'nonogram', file: 'nonogram.html', name: '노노그램', line: '숫자 단서로 숨은 픽셀 그림을 완성해요', icon: 'nonogram' },
    { id: 'game-2048', file: 'game-2048.html', name: '2048', line: '밀어서 같은 숫자를 합쳐 2048까지', icon: 'game2048' }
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
    card.classList.remove('is-continue');
    if (kicker) kicker.textContent = '지금 바로 한 판 — 오늘의 추천';
    if (title) title.textContent = pick.name;
    if (note) note.textContent = pick.line;
    if (go) go.setAttribute('href', pick.file);
    if (goText) goText.textContent = '바로 시작';
    if (ico) ico.innerHTML = MD.icon(pick.icon || 'bolt', 24);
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
    // 20261225h · 두뇌 점수·티어 칩
    if (MD.brainInfo) {
      var bi = MD.brainInfo();
      var ht = document.getElementById('homeTierText'); if (ht) ht.textContent = bi.name + ' 티어';
      var ts = document.getElementById('homeTierScore'); if (ts) ts.textContent = (MD.commaNum ? MD.commaNum(bi.xp) : bi.xp) + '점';
      var tb = document.getElementById('homeTierBar'); if (tb) tb.style.width = (bi.pct || 0) + '%';
      var htc = document.getElementById('homeTier');
      if (htc) {
        htc.dataset.tier = bi.id;
        htc.setAttribute('aria-label', '두뇌 점수 ' + bi.xp + '점, ' + bi.name + ' 티어' + (bi.next ? ', ' + bi.next + '까지 ' + bi.remaining + '점' : '') + ' — 내 배지·티어 보기');
        htc.title = '두뇌 점수 ' + bi.xp + '점 · ' + (bi.next ? bi.next + '까지 ' + bi.remaining + '점' : '최고 티어');
      }
    }
  }

  // ---- 막힌 장면 다시 풀기 (저장해 둔 장면만) ----
  var GAME_ICON = { freecell: 'freecell', klondike: 'klondike', spider: 'spider', pyramid: 'pyramid', sudoku: 'sudoku', minesweeper: 'minesweeper', mahjong: 'mahjong', shisensho: 'shisensho', gomoku: 'gomoku', 'block-puzzle': 'blockpuzzle', nonogram: 'nonogram', 'game-2048': 'game2048' };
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
  function renderScenes() {
    var area = document.getElementById('sceneArea');
    var sceneGrid = document.getElementById('sceneGrid');
    var sceneHead = document.getElementById('sceneHead');
    var first = document.getElementById('firstVisit');
    if (!area || !sceneGrid) return;
    var scenes = (MD.getScenes && MD.getScenes()) || [];
    sceneGrid.innerHTML = scenes.map(function (s) {
      var file = s.file || (s.game ? s.game + '.html' : 'index.html');
      return '<article class="continue-card scene-card" data-scene-id="' + escHtml(s.id) + '">' +
        '<span class="cc-ico" aria-hidden="true">' + MD.icon('pin', 20) + '</span>' +
        '<div class="cc-body"><b>' + escHtml(s.title || '') + ' · 막힌 장면</b><span class="cc-note">' + escHtml(s.note || '') + ' · ' + escHtml(fmtAgo(s.at)) + '</span></div>' +
        '<a class="btn small primary cc-go" href="' + escHtml(file) + '?scene=' + encodeURIComponent(s.id) + '">' + MD.icon('refresh', 13) + ' 다시 도전</a>' +
        '<button type="button" class="cc-x" data-del-scene="' + escHtml(s.id) + '" aria-label="저장한 장면 삭제">' + MD.icon('close', 13) + '</button></article>';
    }).join('');
    if (sceneHead) sceneHead.hidden = scenes.length === 0;
    area.hidden = scenes.length === 0;
    if (first) first.hidden = scenes.length > 0;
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

  // ---- 저장한 장면 삭제 이벤트 ----
  document.addEventListener('click', function (e) {
    var t = e.target && e.target.closest ? e.target.closest('[data-del-scene]') : null;
    if (!t) return;
    if (window.MD && MD.removeScene) MD.removeScene(t.getAttribute('data-del-scene'));
    if (window.MD && MD.toast) MD.toast('🗑 저장한 장면을 지웠습니다.');
    renderScenes();
  });
  window.addEventListener('md:progress-changed', function () { renderQuick(); });
  window.addEventListener('md:scenes-changed', function () { renderScenes(); });
  window.addEventListener('md:streak-changed', function () { renderStreakBadges(); });
  window.addEventListener('md:badges-changed', function () { renderStreakBadges(); });
  window.addEventListener('md:brain-changed', function () { renderStreakBadges(); });

  renderAll();

  // 다른 탭에서 게임을 끝냈거나 뒤로 가기(bfcache)로 돌아왔을 때 최신 기록으로 다시 그린다
  window.addEventListener('pageshow', renderAll);
  window.addEventListener('md:stats-changed', renderAll);
  window.addEventListener('md:stats-restored', renderAll);
  window.addEventListener('storage', function (e) {
    if (e.key === 'md:stats' || e.key === 'md:scenes' || e.key === 'md:streak' || e.key === 'md:badges' || e.key === 'md:brain' || e.key === null) renderAll();
  });
  document.addEventListener('visibilitychange', function () {
    if (!document.hidden) renderAll();
  });
})();
