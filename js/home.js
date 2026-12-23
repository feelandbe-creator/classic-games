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

  function playText(rec) {
    var w = rec.wins || 0, l = rec.losses || 0;
    if (w + l === 0) return '';
    return w + '승' + (l > 0 ? ' ' + l + '패' : '');
  }

  function todayText(rec) {
    return playText(rec) || '—';
  }

  function allText(rec) {
    var parts = [];
    var p = playText(rec);
    if (p) parts.push(p);
    var w = rec.wins || 0, l = rec.losses || 0;
    if (l > 0 && w + l > 0) parts.push('승률 ' + Math.round(w / (w + l) * 100) + '%');
    if (rec.bestTime != null) parts.push('최고 ' + MD.fmtTime(rec.bestTime));
    return parts.length ? parts.join(' · ') : '—';
  }

  function totalText(rec) {
    var w = rec.wins || 0, l = rec.losses || 0;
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
        totalEl.textContent = '오늘 ' + totalText(todayTotal) + ' · 누적 ' + totalText(allTotal);
      }
    });
  }

  function paintRow(row, game, mode, today, all) {
    var tEl = row.querySelector('[data-stat-cell="' + game + ':' + mode + ':today"]');
    var aEl = row.querySelector('[data-stat-cell="' + game + ':' + mode + ':all"]');
    var tTxt = todayText(today);
    var aTxt = allText(all);
    if (tEl) {
      tEl.textContent = tTxt;
      tEl.title = (today.wins + today.losses > 0) ? ('오늘 ' + totalText(today)) : '오늘 기록 없음';
    }
    if (aEl) {
      aEl.textContent = aTxt;
      var tip = ['누적 ' + totalText(all)];
      if (all.losses > 0) tip.push('승률 ' + Math.round(all.wins / (all.wins + all.losses) * 100) + '%');
      if (all.bestTime != null) tip.push('최고 기록 ' + MD.fmtTime(all.bestTime));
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
  }

  renderAll();

  // 다른 탭에서 게임을 끝냈거나 뒤로 가기(bfcache)로 돌아왔을 때 최신 기록으로 다시 그린다
  window.addEventListener('pageshow', renderAll);
  window.addEventListener('md:stats-changed', renderAll);
  window.addEventListener('md:stats-restored', renderAll);
  window.addEventListener('storage', function (e) {
    if (e.key === 'md:stats' || e.key === null) renderAll();
  });
  document.addEventListener('visibilitychange', function () {
    if (!document.hidden) renderAll();
  });
})();
