// =========================================================================
// MindDeck — 홈 페이지 (게임 카드 하단 기록 요약)
// =========================================================================
(function () {
  'use strict';
  var MD = window.MD;
  if (!MD) return;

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

  function statTextFor(g) {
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

  Array.prototype.forEach.call(document.querySelectorAll('[data-card-stat]'), function (el) {
    el.textContent = statTextFor(el.getAttribute('data-card-stat'));
  });
})();
