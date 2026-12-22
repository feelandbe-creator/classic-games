// =========================================================================
// MindDeck — 홈 페이지 (오늘의 데일리 챌린지 · 내 기록 · 최근 플레이)
// =========================================================================
(function () {
  'use strict';
  var MD = window.MD;
  if (!MD) return;

  function $(sel) { return document.querySelector(sel); }
  function $all(sel) { return Array.prototype.slice.call(document.querySelectorAll(sel)); }

  var today = MD.dateKey();
  var now = new Date();
  var weekdays = ['일요일', '월요일', '화요일', '수요일', '목요일', '금요일', '토요일'];
  var elDate = $('#daily-date');
  if (elDate) elDate.textContent = (now.getMonth() + 1) + '월 ' + now.getDate() + '일 (' + weekdays[now.getDay()] + ')';

  // ---- 오늘의 번호 · 완료 표시 ----
  ['freecell', 'klondike', 'spider', 'sudoku', 'mahjong', 'shisensho', 'gomoku'].forEach(function (g) {
    var numEl = document.querySelector('[data-daily-num="' + g + '"]');
    if (numEl) {
      if (g === 'sudoku') numEl.textContent = '오늘의 퍼즐';
      else numEl.textContent = '#' + MD.dailyNumber(g);
    }
    var link = document.querySelector('[data-daily-link="' + g + '"]');
    if (link && MD.isDailyDone(g, today)) {
      link.classList.add('done');
      var small = link.querySelector('small');
      if (small && small.textContent.indexOf('✓') !== 0) small.textContent = '✓ 완료 · ' + small.textContent;
    }
  });

  // ---- 기록 요약 ----
  var stats = MD.getStats();
  function bestMin(obj) {
    if (!obj) return null;
    var best = null;
    for (var k in obj) {
      if (typeof obj[k] === 'number' && (best === null || obj[k] < best)) best = obj[k];
    }
    return best;
  }

  function summaryFor(g) {
    var s = stats[g] || {};
    if (g === 'freecell' || g === 'klondike' || g === 'spider' || g === 'mahjong' || g === 'shisensho') {
      return {
        wins: s.wins || 0,
        html: '승리 <b>' + (s.wins || 0) + '</b> · 연승 <b>' + (s.streak || 0) + '</b> · 최고 <b>' + MD.fmtTime(s.bestTime) + '</b>',
        foot: (s.wins ? '승리 ' + s.wins + ' · 연승 ' + (s.streak || 0) : '아직 기록 없음')
      };
    }
    if (g === 'gomoku') {
      return {
        wins: s.wins || 0,
        html: '승리 <b>' + (s.wins || 0) + '</b> · 패 <b>' + (s.losses || 0) + '</b> · 최고 기록 <b>' + MD.fmtTime(s.bestTime) + '</b>',
        foot: (s.wins || s.losses ? '승리 ' + (s.wins || 0) + ' · 패 ' + (s.losses || 0) : '아직 기록 없음')
      };
    }
    var best = bestMin(s.bestTime);
    return {
      wins: s.wins || 0,
      html: '승리 <b>' + (s.wins || 0) + '</b> · 최고 기록 <b>' + MD.fmtTime(best) + '</b>',
      foot: (s.wins ? '승리 ' + s.wins + ' · 최고 ' + MD.fmtTime(best) : '아직 기록 없음')
    };
  }

  var recordsGrid = $('#recordsGrid');
  if (recordsGrid) {
    var recHtml = '';
    var names = { freecell: '프리셀', klondike: '클론다이크', spider: '스파이더', sudoku: '스도쿠', minesweeper: '지뢰찾기', mahjong: '마작 솔리테어', shisensho: '사천성', gomoku: '오목' };
    ['freecell', 'klondike', 'spider', 'sudoku', 'minesweeper', 'mahjong', 'shisensho', 'gomoku'].forEach(function (g) {
      var sm = summaryFor(g);
      recHtml += '<div class="record-card"><h4>' + names[g] + '</h4><div class="rc-stats">' + sm.html + '</div></div>';
    });
    recordsGrid.innerHTML = recHtml;
  }

  $all('[data-card-stat]').forEach(function (el) {
    var g = el.getAttribute('data-card-stat');
    el.textContent = summaryFor(g).foot;
  });

  // ---- 최근 플레이 ----
  var recentList = $('#recentList');
  if (recentList) {
    var list = MD.getRecent();
    if (!list.length) {
      recentList.innerHTML = '<div class="empty-state">아직 플레이 기록이 없습니다. 위에서 게임을 골라 첫 승리를 기록해 보세요.</div>';
    } else {
      var html = '<div class="section-head" style="margin:14px 0 0"><div><h2 style="font-size:17px">최근 플레이</h2></div></div>';
      list.forEach(function (r) {
        var res = r.result === 'win' ? '<span class="ri-res win">승리</span>' : '<span class="ri-res lose">패배</span>';
        var time = (typeof r.time === 'number') ? '<span>시간 ' + MD.fmtTime(r.time) + '</span>' : '';
        var dlab = r.date ? MD.dateLabel(r.date) : '';
        if (r.date === today) dlab = '오늘';
        else if (r.date === MD.prevDateKey()) dlab = '어제';
        html += '<div class="recent-item"><span class="ri-game">' + (r.label || '') + '</span>' + res + time + '<span class="ri-date">' + dlab + '</span></div>';
      });
      recentList.innerHTML = html;
    }
  }
})();
