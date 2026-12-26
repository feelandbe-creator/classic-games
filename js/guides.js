// =========================================================================
// Hey, My Brain! — 인터랙티브 공략 (직접 눌러 보는 데모 보드 4종)
//  ① 프리셀 슈퍼무브  ② 스도쿠 메모(연필)  ③ 사천성 바깥 여백 연결  ④ 오목 3-3 금수
// =========================================================================
(function () {
  'use strict';

  // -------------------------------------------------------------------------
  // ① 프리셀 — (빈 프리셀 + 1) × 2^(빈 열)
  // -------------------------------------------------------------------------
  (function freecellDemo() {
    var root = document.getElementById('gdBoard-freecell');
    if (!root) return;
    var slots = Array.prototype.slice.call(root.querySelectorAll('[data-fc-free]'));
    var emptyCol = document.getElementById('gdFcEmptyCol');
    var stackEl = document.getElementById('gdFcStack');
    var dstEl = document.getElementById('gdFcDst');
    var formulaEl = document.getElementById('gdFcFormula');
    var live = document.getElementById('gdLive-freecell');
    var occupied = [true, true, true, true]; // 프리셀 4칸이 모두 차 있음(최악)
    var moved = false;

    function freeEmpty() { var n = 0; for (var i = 0; i < 4; i++) if (!occupied[i]) n++; return n; }
    function emptyCols() { return (emptyCol && emptyCol.checked) ? 1 : 0; }
    // 목적지가 빈 열이면 그 열은 2배 계산에서 빠집니다.
    function maxMovable(dstIsEmptyCol) {
      var ec = emptyCols() - (dstIsEmptyCol ? 1 : 0);
      if (ec < 0) ec = 0;
      return (freeEmpty() + 1) * Math.pow(2, ec);
    }
    function paint() {
      slots.forEach(function (b, i) {
        b.classList.toggle('filled', occupied[i]);
        b.innerHTML = occupied[i] ? '<span class="gd-mini-card blk">♠</span>' : '';
        b.setAttribute('aria-label', '프리셀 ' + (i + 1) + (occupied[i] ? ' · 카드 있음' : ' · 빈칸'));
      });
      var limit = maxMovable(false);
      if (formulaEl) {
        formulaEl.innerHTML = '빈 프리셀 <b>' + freeEmpty() + '</b>칸 · 빈 열 <b>' + emptyCols() + '</b>개 → 한 번에 최대 <b>' + limit + '장</b> (' + (freeEmpty() + 1) + ' × 2^' + emptyCols() + ')';
      }
      if (!moved) {
        if (live) live.textContent = limit >= 3
          ? '지금은 3장을 한 번에 옮길 수 있어요. ♠8 ♥7 ♣6 묶음을 눌러 보세요!'
          : '지금은 ' + limit + '장까지밖에 한 번에 못 옮겨요. 프리셀을 눌러 비우거나 빈 열을 만들어 보세요.';
      }
    }
    function tryMove() {
      var dstEmpty = !!emptyCols() && !moved; // 목적지를 빈 열로 쓸 때
      var limit = maxMovable(dstEmpty);
      if (moved) { // 되돌리기
        moved = false; dstEl.innerHTML = '<span class="gd-slot-note" id="gdFcDstNote">비어 있음</span>';
        dstEl.classList.remove('has-stack');
        paint();
        return;
      }
      if (limit >= 3) {
        moved = true;
        dstEl.innerHTML = '<span class="gd-c blk">♠8</span><span class="gd-c red">♥7</span><span class="gd-c blk">♣6</span>';
        dstEl.classList.add('has-stack');
        if (live) live.textContent = '성공! 빈 프리셀 ' + freeEmpty() + '칸' + (dstEmpty ? '과 빈 열' : '') + ' 덕분에 한도가 ' + limit + '장 — 3장 묶음(♠8 ♥7 ♣6)을 한 번에 옮겼어요.';
      } else {
        stackEl.classList.remove('shake'); void stackEl.offsetWidth; stackEl.classList.add('shake');
        if (live) live.textContent = '한 번에 최대 ' + limit + '장까지예요. 3장 묶음(♠8 ♥7 ♣6)은 한 번에 못 옮겨요 — 빈 프리셀을 1칸 이상 비우거나, 빈 열을 만들면 한도가 늘어나요.';
      }
    }
    slots.forEach(function (b, i) {
      b.addEventListener('click', function () {
        occupied[i] = !occupied[i];
        moved = false; dstEl.innerHTML = '<span class="gd-slot-note" id="gdFcDstNote">비어 있음</span>'; dstEl.classList.remove('has-stack');
        paint();
      });
    });
    if (emptyCol) emptyCol.addEventListener('change', function () { moved = false; dstEl.innerHTML = '<span class="gd-slot-note" id="gdFcDstNote">비어 있음</span>'; dstEl.classList.remove('has-stack'); paint(); });
    if (stackEl) {
      stackEl.addEventListener('click', tryMove);
      stackEl.addEventListener('keydown', function (e) { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); tryMove(); } });
    }
    paint();
  })();

  // -------------------------------------------------------------------------
  // ② 스도쿠 — 메모(연필) 모드
  // -------------------------------------------------------------------------
  (function sudokuDemo() {
    var gridEl = document.getElementById('gdSudokuGrid');
    if (!gridEl) return;
    var padEl = document.getElementById('gdSudokuPad');
    var memoBtn = document.getElementById('gdSudokuMemo');
    var resetBtn = document.getElementById('gdSudokuReset');
    var live = document.getElementById('gdLive-sudoku');
    // 가운데 칸(40)을 후보 메모로 풀어 보는 작은 예제 (일부만 표시)
    var givens = {
      0: 5, 1: 3, 4: 7, 7: 6,
      9: 6, 12: 1, 13: 9, 14: 5,
      18: 8, 20: 9, 22: 6, 24: 3,
      27: 2, 28: 4, 31: 8,
      36: 9, 38: 2,
      45: 4, 46: 2, 48: 1, 50: 6,
      54: 8, 57: 4, 59: 5,
      63: 7, 66: 8, 68: 3, 70: 2,
      72: 6, 75: 5, 78: 7
    };
    var target = 40; // 가운데 빈칸
    var notes = 0; // 후보 비트마스크
    var value = 0;
    var memoOn = true;
    var answer = 5; // 이 데모 칸의 정답(편의상 5로 지정)

    function paint() {
      var html = '';
      for (var i = 0; i < 81; i++) {
        var r = Math.floor(i / 9), c = i % 9;
        var cls = ['gd-s-cell'];
        if (c % 3 === 2 && c !== 8) cls.push('b-right');
        if (r % 3 === 2 && r !== 8) cls.push('b-bottom');
        var content = '';
        if (givens[i]) { cls.push('given'); content = String(givens[i]); }
        else if (i === target) {
          cls.push('edit');
          if (value) content = '<span class="sv">' + value + '</span>';
          else if (notes) {
            var s = '<span class="s-notes">';
            for (var n = 1; n <= 9; n++) s += '<span class="' + ((notes & (1 << (n - 1))) ? 'on' : '') + '">' + ((notes & (1 << (n - 1))) ? n : '') + '</span>';
            content = s + '</span>';
          }
        }
        html += '<button type="button" class="' + cls.join(' ') + '" data-i="' + i + '"' + (i === target ? ' aria-label="편집할 가운데 빈칸"' : ' disabled') + '>' + content + '</button>';
      }
      gridEl.innerHTML = html;
    }
    function paintPad() {
      if (!padEl) return;
      var html = '';
      for (var n = 1; n <= 9; n++) html += '<button type="button" class="gd-pad-btn" data-n="' + n + '">' + n + '</button>';
      padEl.innerHTML = html;
    }
    function syncMemo() {
      if (memoBtn) { memoBtn.setAttribute('aria-pressed', memoOn ? 'true' : 'false'); memoBtn.classList.toggle('on', memoOn); }
      if (live) live.textContent = memoOn
        ? '메모(연필) 모드가 켜졌어요. 숫자를 누르면 작은 후보 숫자가 켜지고, 다시 누르면 꺼집니다.'
        : '메모 모드가 꺼졌어요. 이제 숫자를 누르면 칸에 정답 숫자로 들어갑니다.';
    }
    if (padEl) padEl.addEventListener('click', function (e) {
      var b = e.target.closest ? e.target.closest('.gd-pad-btn') : null;
      if (!b) return;
      var n = +b.dataset.n;
      if (value) { if (live) live.textContent = '이미 정답 숫자가 들어가 있어요. ‘다시 세우기’로 처음부터 해 보세요.'; return; }
      if (memoOn) {
        notes ^= (1 << (n - 1));
        if (live) live.textContent = '메모 모드: ' + n + MD.josa(String(n), '을') + ' 후보에 ' + ((notes & (1 << (n - 1))) ? '켜' : '꺼') + '습니다. 여러 후보를 한 칸에 적어 두고, 정답이 보이면 메모 모드를 끄고 숫자를 넣어 보세요.';
      } else if (n === answer) {
        value = n; notes = 0;
        if (live) live.textContent = '정답! 정답 숫자 ' + n + MD.josa(String(n), '을') + ' 넣으면 이 칸 메모가 지워지고, 같은 행·열·3×3 박스의 메모에서도 ' + n + MD.josa(String(n), '이') + ' 자동으로 지워집니다.';
      } else {
        if (live) live.textContent = n + MD.josa(String(n), '은') + ' 이 칸의 정답이 아니에요. 메모(연필) 모드로 돌아가 후보를 정리해 보세요.';
      }
      paint();
    });
    if (memoBtn) memoBtn.addEventListener('click', function () { memoOn = !memoOn; syncMemo(); });
    if (resetBtn) resetBtn.addEventListener('click', function () { notes = 0; value = 0; memoOn = true; paint(); syncMemo(); });
    paintPad();
    paint();
    syncMemo();
  })();

  // -------------------------------------------------------------------------
  // ③ 사천성 — 보드 바깥 외곽 1칸 여백 연결
  // -------------------------------------------------------------------------
  (function shisenshoDemo() {
    var gridEl = document.getElementById('gdShisenshoGrid');
    if (!gridEl) return;
    var svg = document.getElementById('gdSsSvg');
    var marginBtn = document.getElementById('gdSsMargin');
    var tryBtn = document.getElementById('gdSsTry');
    var live = document.getElementById('gdLive-shisensho');
    var cols = 6, rows = 4;
    var marginOn = true;
    var kinds = ['一', '二', '三', '四', '五', '六', '七', '八', '九', '中', '發', '白'];
    var tiles = [];
    for (var r = 0; r < rows; r++) for (var c = 0; c < cols; c++) tiles.push(kinds[(r * 3 + c * 2) % kinds.length]);
    // 같은 패 두 장: (r=1, c=0)과 (r=1, c=5) — 사이가 막혀 있음
    tiles[1 * cols + 0] = '中'; tiles[1 * cols + 5] = '中';
    // 가운데는 다른 패로 막아 직선·1번 꺾임 불가
    var a = { r: 1, c: 0 }, b = { r: 1, c: 5 };
    function paint() {
      var html = '';
      for (var i = 0; i < cols * rows; i++) {
        var r2 = Math.floor(i / cols), c2 = i % cols;
        var isA = (r2 === a.r && c2 === a.c), isB = (r2 === b.r && c2 === b.c);
        html += '<button type="button" class="gd-ss-tile' + (isA || isB ? ' pair' : '') + '" data-i="' + i + '" aria-label="' + tiles[i] + ' 패' + (isA || isB ? ' (연결할 짝)' : '') + '">' + tiles[i] + '</button>';
      }
      gridEl.innerHTML = html;
      if (svg) svg.innerHTML = '';
    }
    function syncMargin() {
      if (marginBtn) { marginBtn.setAttribute('aria-pressed', marginOn ? 'true' : 'false'); marginBtn.classList.toggle('on', marginOn); }
    }
    // viewBox 0 0 8 6: 보드는 (1,1)~(6,4), 바깥 한 칸이 외곽 여백
    function drawPath(margin) {
      if (!svg) return;
      var x1 = a.c + 1.5, y1 = a.r + 1.5, x2 = b.c + 1.5, y2 = b.r + 1.5;
      if (margin) {
        var pts = [[x1, y1], [x1, 0.5], [x2, 0.5], [x2, y2]];
        svg.innerHTML = '<polyline class="gd-path" points="' + pts.map(function (p) { return p[0] + ',' + p[1]; }).join(' ') + '" />' +
          '<circle class="gd-path-dot" cx="' + x1 + '" cy="' + y1 + '" r="0.13"/><circle class="gd-path-dot" cx="' + x2 + '" cy="' + y2 + '" r="0.13"/>';
      } else {
        svg.innerHTML = '<text x="4" y="3" text-anchor="middle" font-size="0.42" fill="#b91c1c">여백 없이 이을 길이 없어요 (3번 이상 꺾임)</text>';
      }
    }
    function attempt() {
      if (marginOn) {
        drawPath(true);
        if (live) live.textContent = '연결 성공! 보드 바깥 외곽 1칸 여백을 길로 써서 위쪽으로 돌아가면 — 위→오른쪽→아래로 2번만 꺾여 연결됩니다. (외곽 여백은 언제나 빈 길)';
      } else {
        drawPath(false);
        if (live) live.textContent = '여백을 쓰지 못하면 두 패 사이가 모두 다른 패로 막혀 있어요. 보드 안에서만 돌면 3번 이상 꺾여야 해서 연결할 수 없습니다.';
      }
    }
    if (marginBtn) marginBtn.addEventListener('click', function () { marginOn = !marginOn; syncMargin(); paint(); attempt(); });
    if (tryBtn) tryBtn.addEventListener('click', attempt);
    if (gridEl) gridEl.addEventListener('click', function (e) {
      var b2 = e.target.closest ? e.target.closest('.gd-ss-tile') : null;
      if (!b2) return;
      var i = +b2.dataset.i;
      if (i === a.r * cols + a.c || i === b.r * cols + b.c) attempt();
      else if (live) live.textContent = '같은 ‘中’ 패 두 장(반짝이는 패)을 눌러 연결해 보세요.';
    });
    paint();
    syncMargin();
    attempt();
  })();

  // -------------------------------------------------------------------------
  // ④ 오목 — 3-3(이중 삼) 금수와 자유 오목
  // -------------------------------------------------------------------------
  (function gomokuDemo() {
    var gridEl = document.getElementById('gdGomokuGrid');
    if (!gridEl) return;
    var renjuBtn = document.getElementById('gdGoRenju');
    var resetBtn = document.getElementById('gdGoReset');
    var live = document.getElementById('gdLive-gomoku');
    var N = 9, center = 4;
    var renjuOn = true;
    var base = { '4,2': 1, '4,3': 1, '2,4': 1, '3,4': 1 }; // 흑의 가로 2·세로 2 — 가운데(4,4)가 3-3
    var placed = {};
    function syncRenju() {
      if (renjuBtn) { renjuBtn.setAttribute('aria-pressed', renjuOn ? 'true' : 'false'); renjuBtn.classList.toggle('on', renjuOn); }
    }
    function stoneAt(r, c) {
      if (placed[r + ',' + c] != null) return placed[r + ',' + c];
      return base[r + ',' + c] || 0;
    }
    function paint() {
      var html = '';
      for (var r = 0; r < N; r++) {
        for (var c = 0; c < N; c++) {
          var v = stoneAt(r, c);
          var cls = ['gd-go-pt'];
          if (v === 1) cls.push('black');
          if (r === center && c === center && !v) cls.push('target');
          html += '<button type="button" class="' + cls.join(' ') + '" data-r="' + r + '" data-c="' + c + '" aria-label="' + r + ',' + c + (v ? ' 흑돌' : ' 빈 교차점') + '"></button>';
        }
      }
      gridEl.innerHTML = html;
    }
    function reset() {
      placed = {};
      paint();
      if (live) live.textContent = renjuOn
        ? '가운데 교차점(●)에 흑을 두면 가로와 세로에 열린 3이 두 개(3-3) 만들어져요. 금수(렌주룰)가 켜져 있으면 둘 수 없습니다.'
        : '금수(렌주룰)가 꺼져 있는 자유 오목이에요. 가운데 교차점(●)을 눌러 보세요.';
    }
    if (gridEl) gridEl.addEventListener('click', function (e) {
      var b = e.target.closest ? e.target.closest('.gd-go-pt') : null;
      if (!b) return;
      var r = +b.dataset.r, c = +b.dataset.c;
      if (stoneAt(r, c)) return;
      if (r === center && c === center) {
        if (renjuOn) {
          b.classList.remove('shake'); void b.offsetWidth; b.classList.add('shake');
          if (live) live.textContent = '금수예요 — 렌주룰에서 흑은 3-3(이중 삼) 자리에 둘 수 없습니다. 한 수로 열린 3을 두 개 만들기 때문이에요. (자유 오목에서는 둘 수 있어요 — 금수(렌주룰)를 꺼 보세요.)';
        } else {
          placed[center + ',' + center] = 1;
          paint();
          if (live) live.textContent = '자유 오목에서는 3-3도 둘 수 있어요 — 가로·세로로 열린 3 두 개를 만들었습니다. 렌주룰을 켜면 이 자리가 금수가 됩니다.';
        }
      } else if (live) {
        live.textContent = '가운데 강조된 교차점(●)을 눌러 보세요 — 그 자리가 3-3(이중 삼) 모양입니다.';
      }
    });
    if (renjuBtn) renjuBtn.addEventListener('click', function () { renjuOn = !renjuOn; syncRenju(); reset(); });
    if (resetBtn) resetBtn.addEventListener('click', reset);
    syncRenju();
    reset();
  })();
})();
