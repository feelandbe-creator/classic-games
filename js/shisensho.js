// =========================================================================
// Hey, My Brain! — 사천성 (Shisen-Sho)
//  · 전통 마작패 144장(36종 무리 × 4장)을 18×8(가로) 또는 9×16(세로 · 모바일) 격자에 배치
//  · 같은 패 두 장을 2번 이하로 꺾이는 경로(직선 / 1번 꺾임 / 2번 꺾임)로 이으면 제거
//    (외곽 1칸 여백 포함 — 보드 테두리 밖으로도 연결 가능)
//  · 역산(Solvable) 생성: 제거 가능한 쌍을 차례로 비워 나가는 방식으로 100% 풀리는 판만 출제
//  · 꺾은선 빔(SVG) 연출 · 무제한 되돌리기 · 전략 힌트(#hintBubble) · 남은 패 재셔플 · 승리 콘페티
//  · 100% 자체 코드 · 자체 벡터 SVG 타일 · Web Audio(MD.sound) · 외부 이미지/라이브러리 없음
// =========================================================================
(function () {
  'use strict';
  var MD = window.MD;
  if (!MD) return;

  // -----------------------------------------------------------------------
  // 1) 타일 그림 (자체 제작 SVG — 정사각 viewBox 0 0 60 60)
  // -----------------------------------------------------------------------
  var FONT = "'Noto Serif CJK KR','Noto Serif CJK SC','AppleMyungjo','Batang','Songti SC','SimSun',serif";
  var COL = { red: '#c81e3a', green: '#15803d', blue: '#1d4ed8', ink: '#1d2a5e', gold: '#b45309', violet: '#6d28d9' };

  function svgWrap(inner) { return '<svg viewBox="0 0 60 60" aria-hidden="true" focusable="false">' + inner + '</svg>'; }
  function svgText(x, y, size, fill, str) {
    return '<text x="' + x + '" y="' + y + '" text-anchor="middle" font-family="' + FONT +
      '" font-weight="800" font-size="' + size + '" fill="' + fill + '">' + str + '</text>';
  }

  // ---- 만수 (萬子 · Characters 1~9) ----
  var WAN_NUM = ['', '一', '二', '三', '四', '五', '六', '七', '八', '九'];
  function wanFace(n) {
    return svgWrap(
      svgText(30, 27, 25, COL.ink, WAN_NUM[n]) +
      '<rect x="15" y="33" width="30" height="1.6" rx="0.8" fill="' + COL.red + '" opacity=".35"/>' +
      svgText(30, 54, 24, COL.red, '萬')
    );
  }

  // ---- 통수 (筒子 · Dots 1~9) ----
  function dotAt(cx, cy, r, col) {
    return '<circle cx="' + cx + '" cy="' + cy + '" r="' + r + '" fill="' + col + '"/>' +
      '<circle cx="' + cx + '" cy="' + cy + '" r="' + (r * 0.4).toFixed(2) + '" fill="#fffdf5" opacity=".9"/>';
  }
  function dotFace(n) {
    if (n === 1) {
      return svgWrap(
        '<circle cx="30" cy="30" r="17.5" fill="#fffdf5" stroke="' + COL.blue + '" stroke-width="4.6"/>' +
        '<circle cx="30" cy="30" r="10" fill="' + COL.green + '"/>' +
        '<circle cx="30" cy="30" r="4.2" fill="#fffdf5"/>' +
        '<circle cx="30" cy="30" r="1.9" fill="' + COL.red + '"/>'
      );
    }
    var out = [], r = 5.8;
    if (n === 2) { out = [dotAt(30, 17, r, COL.green), dotAt(30, 43, r, COL.blue)]; }
    else if (n === 3) { out = [dotAt(13, 12, r, COL.blue), dotAt(30, 30, r, COL.red), dotAt(47, 48, r, COL.green)]; }
    else if (n === 4) { out = [dotAt(16, 16, r, COL.blue), dotAt(44, 16, r, COL.green), dotAt(16, 44, r, COL.green), dotAt(44, 44, r, COL.blue)]; }
    else if (n === 5) { out = [dotAt(13, 14, r, COL.blue), dotAt(47, 14, r, COL.green), dotAt(30, 30, r, COL.red), dotAt(13, 46, r, COL.green), dotAt(47, 46, r, COL.blue)]; }
    else if (n === 6) { [17, 43].forEach(function (x) { [11, 30, 49].forEach(function (y, ri) { out.push(dotAt(x, y, r, ri === 1 ? COL.red : COL.green)); }); }); }
    else if (n === 7) {
      out.push(dotAt(12, 10, r, COL.green), dotAt(30, 18, r, COL.green), dotAt(48, 26, r, COL.green));
      [41, 51].forEach(function (y) { [15, 45].forEach(function (x) { out.push(dotAt(x, y, r * 0.86, COL.red)); }); });
    } else if (n === 8) {
      [12, 24, 36, 48].forEach(function (x) { out.push(dotAt(x, 17, r * 0.9, COL.blue), dotAt(x, 43, r * 0.9, COL.blue)); });
    } else if (n === 9) {
      var cs = [COL.green, COL.red, COL.blue];
      [11, 30, 49].forEach(function (y, ri) { [12, 30, 48].forEach(function (x) { out.push(dotAt(x, y, r * 0.92, cs[ri])); }); });
    }
    return svgWrap(out.join(''));
  }

  // ---- 삭수 (索子 · Bamboo 1~9) ----
  function bamAt(cx, cy, h, w, col) {
    var gap = Math.max(0.9, w * 0.3), rh = (h - gap * 2) / 3, out = '';
    for (var k = 0; k < 3; k++) {
      out += '<rect x="' + (cx - w / 2).toFixed(2) + '" y="' + (cy - h / 2 + k * (rh + gap)).toFixed(2) +
        '" width="' + w + '" height="' + rh.toFixed(2) + '" rx="' + (w / 2).toFixed(2) + '" fill="' + col + '"/>';
    }
    return out;
  }
  function bamFace(n) {
    if (n === 1) {
      return svgWrap(
        bamAt(30, 35, 34, 8, COL.green) +
        '<path d="M30 17c-5-4-11-5-16-3 4 4 10 6 16 3Z" fill="' + COL.green + '"/>' +
        '<path d="M30 17c5-4 11-5 16-3-4 4-10 6-16 3Z" fill="' + COL.green + '"/>' +
        '<circle cx="30" cy="17" r="2.8" fill="' + COL.red + '"/>'
      );
    }
    var out = [], w = 4.6;
    if (n === 2) { out = [bamAt(30, 16, 18, w, COL.green), bamAt(30, 44, 18, w, COL.green)]; }
    else if (n === 3) { out = [bamAt(30, 12, 16, w, COL.blue), bamAt(16, 45, 16, w, COL.green), bamAt(44, 45, 16, w, COL.green)]; }
    else if (n === 4) { [17, 43].forEach(function (x) { out.push(bamAt(x, 16, 18, w, COL.green), bamAt(x, 44, 18, w, COL.blue)); }); }
    else if (n === 5) { [[14, 15, COL.green], [46, 15, COL.green], [14, 45, COL.green], [46, 45, COL.green], [30, 30, COL.red]].forEach(function (p) { out.push(bamAt(p[0], p[1], 17, w, p[2])); }); }
    else if (n === 6) { [12, 30, 48].forEach(function (x) { out.push(bamAt(x, 16, 18, w, COL.green), bamAt(x, 44, 18, w, COL.blue)); }); }
    else if (n === 7) { out.push(bamAt(30, 10, 12, w, COL.red)); [11, 30, 49].forEach(function (x) { out.push(bamAt(x, 30, 14, w, COL.green), bamAt(x, 49, 14, w, COL.blue)); }); }
    else if (n === 8) { [11, 23, 37, 49].forEach(function (x) { out.push(bamAt(x, 16, 18, 3.9, COL.green), bamAt(x, 44, 18, 3.9, COL.blue)); }); }
    else if (n === 9) { [11, 30, 49].forEach(function (y, ri) { [12, 30, 48].forEach(function (x) { out.push(bamAt(x, y, 14, w, [COL.green, COL.red, COL.blue][ri])); }); }); }
    return svgWrap(out.join(''));
  }

  // ---- 바람 · 삼원 · 화패 · 계절 ---- (60×60)
  function windFace(ch) {
    return svgWrap(
      '<rect x="6" y="6" width="48" height="48" rx="6" fill="none" stroke="' + COL.ink + '" stroke-width="2" opacity=".26"/>' +
      svgText(30, 45, 38, COL.ink, ch)
    );
  }
  function whiteDragonFace() {
    return svgWrap(
      '<rect x="11" y="11" width="38" height="38" rx="5" fill="none" stroke="' + COL.blue + '" stroke-width="4.2"/>' +
      svgText(30, 41, 22, COL.blue, '白')
    );
  }
  function flowerFace(ko, ch, col) {
    return svgWrap(
      '<circle cx="30" cy="32" r="21" fill="' + col + '" opacity=".10"/>' +
      '<circle cx="30" cy="32" r="21" fill="none" stroke="' + col + '" stroke-width="2.2" opacity=".55"/>' +
      svgText(30, 19, 10, col, ko) + svgText(30, 44, 24, col, ch)
    );
  }
  function seasonFace(ko, ch, col) {
    return svgWrap(
      '<rect x="7" y="13" width="46" height="36" rx="7" fill="' + col + '" opacity=".10"/>' +
      '<rect x="7" y="13" width="46" height="36" rx="7" fill="none" stroke="' + col + '" stroke-width="2.2" opacity=".55"/>' +
      svgText(30, 24, ko.length > 1 ? 9 : 10.5, col, ko) + svgText(30, 44, 21, col, ch)
    );
  }

  // ---- 패 종류 목록 (42종 그림 · 36종 짝 무리) ----
  var KINDS = [];
  function addKind(id, group, name, face) { KINDS.push({ id: id, group: group, name: name, face: face }); }
  (function () {
    var n;
    for (n = 1; n <= 9; n++) addKind('wan' + n, 'wan', '만수 ' + n, wanFace(n));
    for (n = 1; n <= 9; n++) addKind('dot' + n, 'dot', '통수 ' + n, dotFace(n));
    for (n = 1; n <= 9; n++) addKind('bam' + n, 'bam', '삭수 ' + n, bamFace(n));
    addKind('wind-e', 'wind', '동풍(東)', windFace('東'));
    addKind('wind-s', 'wind', '남풍(南)', windFace('南'));
    addKind('wind-w', 'wind', '서풍(西)', windFace('西'));
    addKind('wind-n', 'wind', '북풍(北)', windFace('北'));
    addKind('dragon-red', 'dragon', '홍삼(中)', svgWrap(svgText(30, 46, 40, COL.red, '中')));
    addKind('dragon-green', 'dragon', '녹삼(發)', svgWrap(svgText(30, 46, 38, COL.green, '發')));
    addKind('dragon-white', 'dragon', '백삼(白)', whiteDragonFace());
    addKind('flower-mei', 'flower', '화패 매(梅)', flowerFace('매', '梅', COL.red));
    addKind('flower-lan', 'flower', '화패 난(蘭)', flowerFace('난', '蘭', COL.violet));
    addKind('flower-ju', 'flower', '화패 국(菊)', flowerFace('국', '菊', COL.gold));
    addKind('flower-zhu', 'flower', '화패 죽(竹)', flowerFace('죽', '竹', COL.green));
    addKind('season-chun', 'season', '계절 봄(春)', seasonFace('봄', '春', COL.green));
    addKind('season-ha', 'season', '계절 여름(夏)', seasonFace('여름', '夏', COL.red));
    addKind('season-chu', 'season', '계절 가을(秋)', seasonFace('가을', '秋', COL.gold));
    addKind('season-dong', 'season', '계절 겨울(冬)', seasonFace('겨울', '冬', COL.blue));
  })();
  var KIND_BY_ID = {};
  KINDS.forEach(function (k) { KIND_BY_ID[k.id] = k; });
  var NORMAL_IDS = KINDS.filter(function (k) { return k.group !== 'flower' && k.group !== 'season'; }).map(function (k) { return k.id; }); // 34종
  var FLOWER_IDS = ['flower-mei', 'flower-lan', 'flower-ju', 'flower-zhu'];
  var SEASON_IDS = ['season-chun', 'season-ha', 'season-chu', 'season-dong'];

  // 짝 무리 키: 일반 패는 같은 id, 화패·계절패는 같은 무리끼리 짝
  function matchKey(id) {
    var k = KIND_BY_ID[id];
    if (k.group === 'flower') return 'flower';
    if (k.group === 'season') return 'season';
    return id;
  }
  function matchesId(a, b) {
    if (!a || !b) return false;
    if (a === b) return true;
    var ka = KIND_BY_ID[a], kb = KIND_BY_ID[b];
    if (!ka || !kb) return false;
    if (ka.group === 'flower' && kb.group === 'flower') return true;
    if (ka.group === 'season' && kb.group === 'season') return true;
    return false;
  }

  // -----------------------------------------------------------------------
  // 2) 판 모양 (가로 18×8 · 세로 9×16 — 둘 다 144패)
  // -----------------------------------------------------------------------
  var SHAPES = {
    wide: { id: 'wide', cols: 18, rows: 8, name: '가로 18×8' },
    tall: { id: 'tall', cols: 9, rows: 16, name: '세로 9×16' }
  };

  // -----------------------------------------------------------------------
  // 3) 연결 판정 (외곽 1칸 여백 포함 · 2번 이하 꺾임)
  //    패딩 좌표: 0..cols+1 (행) / 0..rows+1 (열). 외곽(0, cols+1, rows+1)은 항상 빈 칸.
  // -----------------------------------------------------------------------
  function makePadded(cols, rows, present) {
    var W = cols + 2, H = rows + 2;
    var g = new Uint8Array(W * H);
    for (var r = 0; r < rows; r++) {
      for (var c = 0; c < cols; c++) {
        if (present[r * cols + c]) g[(r + 1) * W + (c + 1)] = 1;
      }
    }
    return g;
  }
  function clearH(g, W, r, c1, c2) {
    var a = c1 < c2 ? c1 : c2, b = c1 < c2 ? c2 : c1;
    for (var c = a + 1; c < b; c++) if (g[r * W + c]) return false;
    return true;
  }
  function clearV(g, W, c, r1, r2) {
    var a = r1 < r2 ? r1 : r2, b = r1 < r2 ? r2 : r1;
    for (var r = a + 1; r < b; r++) if (g[r * W + c]) return false;
    return true;
  }
  // 끝점(타일) → 끝점(타일) 경로. 꺾임 점 목록 [[r,c], ...] 반환, 연결 불가면 null.
  // 좌표는 패딩 좌표(타일이 있는 칸 포함).
  function connectPath(g, W, H, r1, c1, r2, c2) {
    if (r1 === r2 && c1 === c2) return null;
    // 0번 꺾임 (직선)
    if (r1 === r2 && clearH(g, W, r1, c1, c2)) return [[r1, c1], [r2, c2]];
    if (c1 === c2 && clearV(g, W, c1, r1, r2)) return [[r1, c1], [r2, c2]];
    // 1번 꺾임 — 두 모서리
    if (!g[r1 * W + c2] && clearH(g, W, r1, c1, c2) && clearV(g, W, c2, r1, r2)) {
      return [[r1, c1], [r1, c2], [r2, c2]];
    }
    if (!g[r2 * W + c1] && clearV(g, W, c1, r1, r2) && clearH(g, W, r2, c1, c2)) {
      return [[r1, c1], [r2, c1], [r2, c2]];
    }
    // 2번 꺾임 (세로-가로-세로)
    for (var rr = 0; rr < H; rr++) {
      if (rr === r1 || rr === r2) continue;
      if (g[rr * W + c1] || g[rr * W + c2]) continue;
      if (!clearV(g, W, c1, r1, rr)) continue;
      if (!clearH(g, W, rr, c1, c2)) continue;
      if (!clearV(g, W, c2, rr, r2)) continue;
      return [[r1, c1], [rr, c1], [rr, c2], [r2, c2]];
    }
    // 2번 꺾임 (가로-세로-가로)
    for (var cc = 0; cc < W; cc++) {
      if (cc === c1 || cc === c2) continue;
      if (g[r1 * W + cc] || g[r2 * W + cc]) continue;
      if (!clearH(g, W, r1, c1, cc)) continue;
      if (!clearV(g, W, cc, r1, r2)) continue;
      if (!clearH(g, W, r2, cc, c2)) continue;
      return [[r1, c1], [r1, cc], [r2, cc], [r2, c2]];
    }
    return null;
  }
  function pathTurns(path) { return path ? Math.max(0, path.length - 2) : -1; }

  // 패딩 좌표로 두 타일(인덱스 a, b)의 연결 경로 찾기
  function connectTiles(g, cols, rows, a, b) {
    var W = cols + 2;
    var ra = Math.floor(a / cols), ca = a % cols, rb = Math.floor(b / cols), cb = b % cols;
    return connectPath(g, W, rows + 2, ra + 1, ca + 1, rb + 1, cb + 1);
  }

  // -----------------------------------------------------------------------
  // 4) 100% 풀리는 판 생성 (역산: 제거 가능한 쌍을 무작위로 비워 나간다)
  // -----------------------------------------------------------------------
  function generateOrder(cols, rows, present0, rng, maxChecks) {
    var W = cols + 2, H = rows + 2;
    var g = makePadded(cols, rows, present0);
    var cells = [];
    for (var i = 0; i < present0.length; i++) if (present0[i]) cells.push(i);
    var order = [], checks = 0, lim = maxChecks || 200000;
    while (cells.length) {
      // 부분 셔플: 무작위 순서로 쌍을 살펴보다 연결되는 첫 쌍을 제거
      var n = cells.length;
      for (var s = n - 1; s > 0; s--) {
        var q = Math.floor(rng() * (s + 1));
        var tmp = cells[s]; cells[s] = cells[q]; cells[q] = tmp;
      }
      var found = null;
      for (var a = 0; a < n && !found; a++) {
        var ia = cells[a], ra = Math.floor(ia / cols) + 1, ca = (ia % cols) + 1;
        for (var b = a + 1; b < n; b++) {
          checks++;
          if (checks > lim) return null;
          var ib = cells[b], rb = Math.floor(ib / cols) + 1, cb = (ib % cols) + 1;
          if (connectPath(g, W, H, ra, ca, rb, cb)) { found = [ia, ib]; break; }
        }
      }
      if (!found) return null;
      var i1 = found[0], i2 = found[1];
      g[(Math.floor(i1 / cols) + 1) * W + (i1 % cols) + 1] = 0;
      g[(Math.floor(i2 / cols) + 1) * W + (i2 % cols) + 1] = 0;
      // cells 에서 i1, i2 제거
      cells.splice(cells.indexOf(i1), 1);
      cells.splice(cells.indexOf(i2), 1);
      order.push(found);
    }
    return order;
  }

  // 72쌍의 패 종류: 34종 × 2쌍(4장) + 화패 2쌍 + 계절패 2쌍
  function makePairTypes(rng) {
    var pairs = [];
    NORMAL_IDS.forEach(function (id) { pairs.push([id, id]); pairs.push([id, id]); });
    var fl = MD.shuffle(FLOWER_IDS.slice(), rng);
    pairs.push([fl[0], fl[1]], [fl[2], fl[3]]);
    var se = MD.shuffle(SEASON_IDS.slice(), rng);
    pairs.push([se[0], se[1]], [se[2], se[3]]);
    return MD.shuffle(pairs, rng);
  }

  // 남은 패의 종류 집합에서 짝 목록 만들기 (섞기용)
  function pairTypesFromRemaining(present, kinds, rng) {
    var counts = {}, i;
    for (i = 0; i < kinds.length; i++) if (present[i]) counts[kinds[i]] = (counts[kinds[i]] || 0) + 1;
    var pairs = [], flowers = [], seasons = [];
    for (var id in counts) {
      if (!Object.prototype.hasOwnProperty.call(counts, id)) continue;
      var k = KIND_BY_ID[id];
      var c = counts[id];
      if (k.group === 'flower') { for (var f = 0; f < c; f++) flowers.push(id); }
      else if (k.group === 'season') { for (var s = 0; s < c; s++) seasons.push(id); }
      else { for (var p = 0; p < Math.floor(c / 2); p++) pairs.push([id, id]); }
    }
    MD.shuffle(flowers, rng); MD.shuffle(seasons, rng);
    for (var fi = 0; fi + 1 < flowers.length; fi += 2) pairs.push([flowers[fi], flowers[fi + 1]]);
    for (var si = 0; si + 1 < seasons.length; si += 2) pairs.push([seasons[si], seasons[si + 1]]);
    return MD.shuffle(pairs, rng);
  }

  function seedBase(seed, shapeId) {
    return ((Math.imul(seed, 2654435761) >>> 0) ^ MD.hashStr('shisensho:' + shapeId)) >>> 0;
  }
  // 시드 + 판 모양 → 100% 풀리는 배치 (같은 시드·같은 모양이면 항상 같은 배치)
  function generateBoard(seed, shapeId) {
    var sh = SHAPES[shapeId] || SHAPES.wide;
    var cols = sh.cols, rows = sh.rows, n = cols * rows;
    var all = new Array(n);
    for (var i = 0; i < n; i++) all[i] = true;
    var base = seedBase(seed, shapeId);
    var order = null, rng = null;
    for (var attempt = 0; attempt < 30 && !order; attempt++) {
      rng = MD.mulberry32((base + Math.imul(attempt, 1013904223)) >>> 0);
      order = generateOrder(cols, rows, all, rng, 200000);
    }
    if (!order) return null;
    var pairTypes = makePairTypes(rng);
    var kinds = new Array(n);
    for (var t = 0; t < order.length; t++) {
      kinds[order[t][0]] = pairTypes[t][0];
      kinds[order[t][1]] = pairTypes[t][1];
    }
    return { kinds: kinds, solution: order };
  }

  // -----------------------------------------------------------------------
  // 5) DOM · 상태
  // -----------------------------------------------------------------------
  var board = document.getElementById('ssBoard');
  var scrollEl = document.getElementById('ssScroll');
  var beamSvg = document.getElementById('ssBeam');
  var overlay = document.getElementById('overlay');
  var elMsg = document.getElementById('status-msg');
  var elLive = document.getElementById('stat-live');
  var elGame = document.getElementById('stat-game');
  var elShape = document.getElementById('stat-shape');
  var elLeft = document.getElementById('stat-left');
  var elPairs = document.getElementById('stat-pairs');
  var elTime = document.getElementById('stat-time');
  var elWins = document.getElementById('stat-wins');
  var seedInput = document.getElementById('seed-input');
  var reviewCta = document.getElementById('reviewCta');
  var btnReview = document.getElementById('btn-review');
  // 20261226b · 모바일(≤760px) 선택 패 큰 미리보기 칩 — 첫 패를 고르면 화면 상단 고정 바에 크게 띄웁니다.
  var pickBar = document.getElementById('ssPickBar');
  if (pickBar && pickBar.parentNode !== document.body) document.body.appendChild(pickBar); // 헤더(z=60)보다 위에 고정되도록 body 직속으로 옮깁니다.
  var pickChip = document.getElementById('ssPickChip');
  var pickName = document.getElementById('ssPickName');
  var pickCancel = document.getElementById('ssPickCancel');
  function syncPickBar() {
    if (!pickBar) return;
    var sel = (state && !state.won && !state.tut && state.selected != null && state.present[state.selected]) ? state.selected : null;
    if (sel == null) {
      pickBar.classList.remove('show');
      pickBar.hidden = true;
      pickBar.dataset.kind = '';
      return;
    }
    var kind = KIND_BY_ID[state.kinds[sel]];
    if (!kind) { pickBar.classList.remove('show'); pickBar.hidden = true; return; }
    if (pickBar.dataset.kind !== kind.id) {
      if (pickChip) pickChip.innerHTML = kind.face;
      pickBar.dataset.kind = kind.id;
    }
    if (pickName) pickName.textContent = kind.name + ' 패';
    pickBar.hidden = false;
    pickBar.classList.add('show');
  }

  var state = null;
  var history = [];
  var SAVE_KEY = 'shisensho:save';
  var tileEls = [];
  var popTimers = {};
  var beamTimer = null;
  var layoutTimer = null;
  var tickTimer = null;

  function autoShape() { if (MD.landscapeCompact && MD.landscapeCompact()) return 'wide'; return (window.innerWidth || 1024) <= 720 ? 'tall' : 'wide'; }
  function getElapsed() { return state ? state.elapsed + (state._t0 ? (Date.now() - state._t0) / 1000 : 0) : 0; }
  function startTimer() { if (state && !state._t0 && !state.won) state._t0 = Date.now(); }
  function stopTimer() { if (state) { state.elapsed = getElapsed(); state._t0 = null; } }
  function setMsg(t) { if (elMsg) elMsg.textContent = t; }

  function setDefaultMsg() {
    if (!state) return;
    setMsg('같은 패 두 장을 골라 2번 이하로 꺾이는 길(직선·1번·2번 꺾임)로 이어 주세요. 보드 바깥 여백으로도 연결할 수 있습니다.');
  }

  // ---------- 새 판 ----------
  function deal(seed, isDaily, shapeId, dKey) {
    if (MD.isReviewOpen && MD.isReviewOpen()) MD.closeReview();
    MD.stopCelebrate();
    MD.clearEnded();
    if (MD.cancelHintFlow) MD.cancelHintFlow();
    var sid = SHAPES[shapeId] ? shapeId : (state && SHAPES[state.shape] ? state.shape : autoShape());
    var sh = SHAPES[sid];
    var gen = generateBoard(seed, sid);
    if (!gen) { MD.toast('패 배치를 만들지 못했습니다. 새 게임을 눌러 주세요.'); return; }
    if (state && state.moves > 0 && !state.won) MD.resetStreak('shisensho');
    var n = sh.cols * sh.rows;
    state = {
      seed: seed, daily: !!isDaily, dailyKey: isDaily ? (dKey || MD.dateKey()) : null, shape: sid, cols: sh.cols, rows: sh.rows,
      kinds: gen.kinds, initialKinds: gen.kinds.slice(), present: new Array(n),
      solution: gen.solution.slice(),
      remaining: n, moves: 0, elapsed: 0, _t0: null, won: false,
      selected: null, hint: null, pairs: [], started: false
    };
    for (var i = 0; i < n; i++) state.present[i] = true;
    history = [];
    if (reviewCta) reviewCta.hidden = true;
    clearPopTimers();
    clearBeam(); clearPreview();
    MD.hideOverlay(overlay);
    buildBoard();
    MD.sound('deal');
    setDefaultMsg();
    stats();
    if (seedInput) seedInput.value = String(seed);
    clearSave(); // 새 판 시작 — 이전 판의 자동 저장을 지웁니다(중단 상태는 다음 쌍 제거부터 다시 저장).
  }

  // ---------- 장면 저장 · 이어하기 ----------
  function sceneState() {
    if (!state) return null;
    return {
      v: 1, seed: state.seed, daily: !!state.daily, dailyKey: state.dailyKey || null, shape: state.shape,
      kinds: state.kinds.slice(), present: state.present.slice(), solution: state.solution.map(function (p) { return [p[0], p[1]]; }),
      remaining: state.remaining, moves: state.moves, elapsed: Math.round(getElapsed() * 10) / 10
    };
  }
  // 자동 저장용 — 장면 상태 + 되돌리기(undo) 스택
  function serializeSave() {
    var s = sceneState();
    if (!s) return null;
    s.hist = history.slice(-80);
    s.savedAt = Date.now();
    return s;
  }
  function progressInfo() {
    if (!state || state.won || state.moves < 1) return null;
    var label = (state.daily ? MD.dailyTag(state.dailyKey) + ' #' : '게임 #') + state.seed + ' · ' + SHAPES[state.shape].name;
    return { title: '사천성', note: label + ' · ' + state.remaining + '패 남음 · ' + state.moves + '쌍 제거 · ' + MD.fmtTime(getElapsed()), state: serializeSave() };
  }
  // 진행 상태를 localStorage(md:shisensho:save)에 자동 저장 (+ 홈 '하던 게임 이어하기' 진행 정보)
  function persistSave() {
    if (MD.tutorial && MD.tutorial.active()) return; // 배우기 중에는 자동 저장을 건드리지 않습니다(격리)
    if (!state) return;
    if (state.won) { clearSave(); return; }
    if (state.moves < 1) { clearSave(); return; } // 아직 한 쌍도 제거하지 않은 판(되돌리기로 0수로 돌아온 경우 포함)은 저장하지 않습니다.
    try { window.localStorage.setItem('md:' + SAVE_KEY, JSON.stringify(serializeSave())); } catch (e) { /* 저장 불가 환경 무시 */ }
    var pi = progressInfo();
    if (pi) MD.saveProgressNow('shisensho', pi); else MD.clearProgress('shisensho');
  }
  function clearSave() {
    try { window.localStorage.removeItem('md:' + SAVE_KEY); } catch (e) { /* noop */ }
    MD.clearProgress('shisensho');
  }
  function restoreFromObject(o) {
    if (!o || typeof o !== 'object' || !SHAPES[o.shape] || !Array.isArray(o.kinds) || !Array.isArray(o.present)) return false;
    deal(o.seed >>> 0, !!o.daily, o.shape, o.dailyKey || null);
    var n = state.cols * state.rows;
    if (o.kinds.length !== n || o.present.length !== n) return false;
    state.kinds = o.kinds.slice();
    state.present = o.present.map(function (x) { return !!x; });
    if (Array.isArray(o.solution)) state.solution = o.solution.map(function (p) { return [p[0], p[1]]; });
    state.remaining = (typeof o.remaining === 'number') ? o.remaining : state.present.filter(function (x) { return x; }).length;
    state.moves = o.moves || 0;
    state.elapsed = (typeof o.elapsed === 'number' && o.elapsed >= 0) ? o.elapsed : 0;
    state._t0 = state.elapsed > 0 ? Date.now() : null;
    state.won = false; state.selected = null; state.hint = null;
    history = Array.isArray(o.hist) ? o.hist.slice() : [];
    clearPreview(); clearBeam();
    for (var i = 0; i < n; i++) {
      var el = tileEls[i];
      if (!el) continue;
      setFace(i);
      restoreTile(i);
      if (!state.present[i]) { el.classList.remove('sel', 'hint'); el.classList.add('ss-gone'); }
      else el.classList.remove('ss-gone');
    }
    if (reviewCta) reviewCta.hidden = state.remaining > 0 && state.pairs.length > 0;
    MD.clearEnded(); MD.hideOverlay(overlay);
    refresh();
    if (seedInput) seedInput.value = String(state.seed);
    persistSave();
    return true;
  }

  function clearPopTimers() {
    for (var k in popTimers) {
      if (Object.prototype.hasOwnProperty.call(popTimers, k) && popTimers[k]) clearTimeout(popTimers[k]);
    }
    popTimers = {};
  }

  function tileLabel(i) {
    return KIND_BY_ID[state.kinds[i]].name + ' 패';
  }

  // ---------- 패판 DOM ----------
  function buildBoard() {
    if (!board) return;
    board.innerHTML = '';
    if (beamSvg) board.appendChild(beamSvg);
    tileEls = [];
    var n = state.cols * state.rows;
    var frag = document.createDocumentFragment();
    for (var i = 0; i < n; i++) {
      var el = document.createElement('button');
      el.type = 'button';
      el.className = 'ss-tile';
      el.dataset.i = String(i);
      el.dataset.kind = state.kinds[i];
      var face = document.createElement('span');
      face.className = 'ss-face';
      face.innerHTML = KIND_BY_ID[state.kinds[i]].face;
      el.appendChild(face);
      tileEls.push(el);
      frag.appendChild(el);
    }
    board.appendChild(frag);
    board.dataset.shape = state.shape;
    board.dataset.count = String(n);
    board.dataset.cols = String(state.cols);
    board.dataset.rows = String(state.rows);
    layout();
    refresh();
  }

  function setFace(i) {
    var el = tileEls[i];
    if (!el) return;
    var face = el.querySelector('.ss-face');
    if (face) face.innerHTML = KIND_BY_ID[state.kinds[i]].face;
    el.dataset.kind = state.kinds[i];
  }

  // 반응형 타일 크기·좌표 계산 — 여백 0.5칸씩(총 1칸)만 두고 화면 폭/높이에 꽉 차게
  function layout() {
    if (!state || !board) return;
    var avail = scrollEl ? scrollEl.clientWidth : 360;
    if (!avail) avail = 360;
    var mobile = (window.innerWidth || 1024) <= 720;
    var cols = state.cols, rows = state.rows;
    var pad = mobile ? 2 : 10;
    var fitW = Math.floor((avail - pad * 2) / (cols + 1));
    var topPx = 0;
    try { topPx = scrollEl.getBoundingClientRect().top + (window.pageYOffset || window.scrollY || 0); } catch (e) { topPx = 0; }
    var vh = window.innerHeight || 800;
    if (!topPx || topPx < 0 || topPx > vh * 0.55) topPx = mobile ? 168 : 200;
    var availH = Math.max(220, vh - topPx - (mobile ? 12 : 26));
    if (MD.landscapeCompact && MD.landscapeCompact()) availH = Math.max(120, vh - 10);
    var fitH = Math.floor(availH / (rows + 1));
    var maxTw = mobile ? 44 : ((MD.bigBoardOn && MD.bigBoardOn()) ? 66 : 56);
    var tw = Math.max(14, Math.min(maxTw, fitW, fitH));
    // 20261226b · 모바일 터치: 패가 32px보다 작으면(작은 폰에서 28px) 누르기 어려워 최소 32px로 키웁니다.
    if (mobile) tw = Math.max(tw, Math.min(32, fitW));
    var W = (cols + 1) * tw, H = (rows + 1) * tw;
    var m = Math.round(tw * 0.5);
    board.style.setProperty('--tw', tw + 'px');
    board.style.width = W + 'px';
    board.style.height = H + 'px';
    board.dataset.tw = String(tw);
    var n = cols * rows;
    for (var i = 0; i < n; i++) {
      var el = tileEls[i];
      if (!el) continue;
      el.style.left = (m + (i % cols) * tw) + 'px';
      el.style.top = (m + Math.floor(i / cols) * tw) + 'px';
    }
    state.tw = tw;
    state.bw = W; state.bh = H;
    if (beamSvg) {
      beamSvg.setAttribute('viewBox', '0 0 ' + W + ' ' + H);
      beamSvg.setAttribute('width', W); beamSvg.setAttribute('height', H);
    }
  }

  // 패딩 좌표 → 보드 픽셀 좌표
  function pointXY(pr, pc) {
    var tw = state.tw, W = state.bw, H = state.bh;
    var x = pc <= 0 ? Math.round(W * 0.03) : (pc >= state.cols + 1 ? W - Math.round(W * 0.03) : pc * tw);
    var y = pr <= 0 ? Math.round(H * 0.03) : (pr >= state.rows + 1 ? H - Math.round(H * 0.03) : pr * tw);
    return [x, y];
  }

  // ---------- 상태 → 화면 동기화 ----------
  function refresh() {
    if (!state) return;
    var n = state.cols * state.rows;
    var g = makePadded(state.cols, state.rows, state.present);
    // 짝 무리별로 묶어 연결 가능한 쌍만 검사 (최대 6쌍/무리)
    var groups = {};
    var i;
    for (i = 0; i < n; i++) {
      if (!state.present[i]) continue;
      var key = matchKey(state.kinds[i]);
      (groups[key] || (groups[key] = [])).push(i);
    }
    var pairs = [];
    for (var gk in groups) {
      if (!Object.prototype.hasOwnProperty.call(groups, gk)) continue;
      var arr = groups[gk];
      for (var a = 0; a < arr.length; a++) {
        for (var b = a + 1; b < arr.length; b++) {
          var path = connectTiles(g, state.cols, state.rows, arr[a], arr[b]);
          if (path) pairs.push({ a: arr[a], b: arr[b], path: path, turns: pathTurns(path) });
        }
      }
    }
    state.pairs = pairs;

    var sel = state.selected;
    for (i = 0; i < n; i++) {
      var el = tileEls[i];
      if (!el || !state.present[i]) continue;
      el.classList.toggle('sel', sel === i);
      el.classList.toggle('hint', !!state.hint && (state.hint[0] === i || state.hint[1] === i));
      el.setAttribute('aria-pressed', sel === i ? 'true' : 'false');
      el.setAttribute('aria-label', tileLabel(i));
    }
    syncPickBar();
    stats();
  }

  function stats() {
    if (!state) return;
    if (elGame) elGame.textContent = state.daily ? MD.dailyTag(state.dailyKey) + ' #' + state.seed : '게임 #' + state.seed;
    if (elShape) elShape.textContent = SHAPES[state.shape].name + ' · ' + state.remaining + '패';
    if (elLeft) elLeft.textContent = String(state.remaining);
    if (elPairs) elPairs.textContent = String(state.pairs.length);
    if (elTime) elTime.textContent = MD.fmtTime(getElapsed());
    if (elLive) elLive.textContent = '남은 패 ' + state.remaining + '장 · 지금 이을 수 있는 쌍 ' + state.pairs.length + '쌍';
    if (elWins) {
      var st = MD.getStats().shisensho;
      elWins.textContent = (st.wins || 0) + '승 · 연승 ' + (st.streak || 0);
    }
  }

  // ---------- 꺾은선 빔 · 힌트 미리보기 경로 (SVG) ----------
  function pointsAttr(path) {
    var pts = [];
    for (var i = 0; i < path.length; i++) {
      var xy = pointXY(path[i][0], path[i][1]);
      pts.push(xy[0] + ',' + xy[1]);
    }
    return pts.join(' ');
  }
  function drawBeam(path, turns) {
    if (!beamSvg || !state) return;
    var pts = pointsAttr(path);
    var first = pointXY(path[0][0], path[0][1]);
    var lastP = path[path.length - 1];
    var last = pointXY(lastP[0], lastP[1]);
    var r = Math.max(3, Math.round(state.tw * 0.13));
    beamSvg.innerHTML =
      '<polyline class="ss-beam-glow" points="' + pts + '"/>' +
      '<polyline class="ss-beam-line" points="' + pts + '"/>' +
      '<circle class="ss-beam-dot" cx="' + first[0] + '" cy="' + first[1] + '" r="' + r + '"/>' +
      '<circle class="ss-beam-dot" cx="' + last[0] + '" cy="' + last[1] + '" r="' + r + '"/>';
    beamSvg.dataset.turns = String(turns);
    beamSvg.classList.remove('on');
    void beamSvg.getBoundingClientRect();
    beamSvg.classList.add('on');
    if (beamTimer) clearTimeout(beamTimer);
    beamTimer = setTimeout(function () { beamTimer = null; clearBeam(); }, 520);
  }
  function clearBeam() {
    if (beamTimer) { clearTimeout(beamTimer); beamTimer = null; }
    if (beamSvg) { beamSvg.innerHTML = ''; beamSvg.classList.remove('on'); }
  }
  function drawPreview(path) {
    if (!beamSvg || !state || !path) return;
    var old = beamSvg.querySelector('.ss-path-preview');
    if (old && old.parentNode) old.parentNode.removeChild(old);
    var pts = pointsAttr(path);
    var ns = 'http://www.w3.org/2000/svg';
    var pl = document.createElementNS(ns, 'polyline');
    pl.setAttribute('points', pts);
    pl.setAttribute('class', 'ss-path-preview');
    beamSvg.appendChild(pl);
  }
  function clearPreview() {
    if (!beamSvg) return;
    var old = beamSvg.querySelector('.ss-path-preview');
    if (old && old.parentNode) old.parentNode.removeChild(old);
  }

  // ---------- 제거 · 되돌리기 ----------
  function popTile(i) {
    var el = tileEls[i];
    if (!el) return;
    if (popTimers[i]) clearTimeout(popTimers[i]);
    el.classList.remove('sel', 'hint', 'ss-pop', 'ss-gone', 'ss-shake');
    el.classList.add('ss-pop');
    popTimers[i] = setTimeout(function () {
      popTimers[i] = null;
      if (state && !state.present[i]) { el.classList.remove('ss-pop'); el.classList.add('ss-gone'); }
    }, 300);
  }
  function restoreTile(i) {
    var el = tileEls[i];
    if (!el) return;
    if (popTimers[i]) { clearTimeout(popTimers[i]); popTimers[i] = null; }
    el.classList.remove('ss-pop', 'ss-gone', 'ss-shake');
  }

  function removePair(a, b, path) {
    startTimer();
    var turns = pathTurns(path);
    history.push({ type: 'pair', a: a, b: b });
    state.present[a] = false;
    state.present[b] = false;
    state.remaining -= 2;
    state.moves++;
    state.selected = null;
    state.hint = null;
    MD.cancelHintFlow && MD.cancelHintFlow();
    clearPreview();
    drawBeam(path, turns);
    popTile(a); popTile(b);
    MD.sound('match');
    refresh();
    persistSave();
    // 연속 제거 콤보(2026-12-24e): 2.4초 안에 연달아 짝을 없애면 2콤보·3콤보… 음정 상승 + 플로팅 배지
    var chain = (MD.nextChain && state.remaining > 0) ? MD.nextChain('shisensho-combo', 2400) : 1;
    if (chain >= 2 && MD.comboFx) {
      var ctr = MD.centerOfEl ? MD.centerOfEl(tileEls[a] || tileEls[b]) : null;
      MD.comboFx({ chain: chain, x: ctr && ctr.x, y: ctr && ctr.y, text: chain + '콤보!' });
    }
    if (state.remaining === 0) { win(); return; }
    if (state.pairs.length === 0) {
      setMsg('아깝다! 막혔습니다 — 💡 힌트로 확인하거나 🔀 섞기로 남은 패를 다시 풀 수 있는 배치로 바꿔 보세요.');
      MD.toast('아깝다! 지금 이을 수 있는 쌍이 없습니다 — 🔀 섞기 또는 ↶ 되돌리기로 다시 도전해 보세요.');
      if (reviewCta) reviewCta.hidden = false;
    } else {
      if (reviewCta) reviewCta.hidden = true;
      setMsg('같은 패를 ' + (turns === 0 ? '직선' : turns + '번 꺾임') + '으로 이어 지웠습니다 — 남은 패 ' + state.remaining + '장 · 이을 수 있는 쌍 ' + state.pairs.length + '쌍.');
    }
  }

  function undo() {
    if (!state) return;
    if (state.won) return;
    if (!history.length) { MD.toast('되돌릴 수 있는 동작이 없습니다.'); return; }
    var rec = history.pop();
    state.selected = null;
    state.hint = null;
    MD.cancelHintFlow && MD.cancelHintFlow();
    if (reviewCta) reviewCta.hidden = true;
    clearPreview();
    if (rec.type === 'pair') {
      state.present[rec.a] = true;
      state.present[rec.b] = true;
      state.remaining += 2;
      state.moves = Math.max(0, state.moves - 1);
      restoreTile(rec.a);
      restoreTile(rec.b);
      MD.sound('undo');
      setMsg('방금 제거한 두 패를 되돌렸습니다.');
    } else if (rec.type === 'shuffle') {
      state.kinds = rec.kinds.slice();
      state.solution = rec.solution.slice();
      for (var i = 0; i < state.kinds.length; i++) if (state.present[i]) setFace(i);
      MD.sound('undo');
      setMsg('섞기 전 패 배치로 되돌렸습니다.');
    }
    refresh();
    persistSave();
  }

  // ---------- 힌트 (연결 꺾임 수 + 전략 이유 말풍선) ----------
  function showHint() {
    if (!state || state.won) return;
    if (MD.hintBlocked && MD.hintBlocked()) { MD.toast('무힌트 챌린지 중에는 힌트를 쓸 수 없어요 — 챌린지를 끄면 다시 사용할 수 있어요.'); return; }
    state.hintUsed = true;
    if (!state.pairs.length) {
      MD.sound('invalid');
      var noMsg = '지금 바로 이을 수 있는 쌍이 없어요 — 🔀 섞기로 남은 패를 다시 배치해 보세요.';
      setMsg(noMsg);
      MD.hintFlow({
        where: '남은 패를 둘러보세요 — 지금은 2번 이하로 꺾어 이을 수 있는 쌍이 없어요.',
        why: noMsg,
        answer: '🔀 섞기로 남은 패를 다시 배치해 보세요.'
      });
      MD.toast('이을 수 있는 쌍이 없습니다 — 🔀 섞기를 사용해 보세요.');
      return;
    }
    var pairs = state.pairs.slice();
    pairs.sort(function (p, q) { return p.turns - q.turns; });
    var cand = pairs.slice(0, 14);
    // 각 후보를 실제로 지워 봤을 때 이을 수 있는 쌍이 가장 많이 늘어나는 수를 우선
    var best = cand[0], bestScore = -1e9, bestAfter = 0;
    for (var c = 0; c < cand.length; c++) {
      var p = cand[c];
      var before = state.pairs.length;
      state.present[p.a] = false; state.present[p.b] = false;
      var g2 = makePadded(state.cols, state.rows, state.present);
      var after = 0;
      var groups = {};
      for (var i = 0; i < state.present.length; i++) {
        if (!state.present[i]) continue;
        var key = matchKey(state.kinds[i]);
        (groups[key] || (groups[key] = [])).push(i);
      }
      for (var gk in groups) {
        if (!Object.prototype.hasOwnProperty.call(groups, gk)) continue;
        var arr = groups[gk];
        for (var x = 0; x < arr.length; x++) for (var y = x + 1; y < arr.length; y++) {
          if (connectTiles(g2, state.cols, state.rows, arr[x], arr[y])) after++;
        }
      }
      state.present[p.a] = true; state.present[p.b] = true;
      var sc = -p.turns * 10000 + (after - before) * 40 + after * 2;
      if (sc > bestScore) { bestScore = sc; best = p; bestAfter = after; }
    }
    state.hint = [best.a, best.b];
    state.selected = null;
    syncPickBar();
    MD.sound('select');
    drawPreview(best.path);
    var name = KIND_BY_ID[state.kinds[best.a]].name;
    var reason;
    if (best.turns === 0) reason = '직선(0번 꺾임)으로 바로 지워 막힌 길을 여는 쌍이에요.';
    else if (best.turns === 1) reason = '1번 꺾임으로 바로 지워 막힌 길을 여는 쌍이에요.';
    else reason = '2번 꺾임으로 이어져요 — 지금 이을 수 있는 쌍 중 가장 좋은 수예요.';
    var what = name + (KIND_BY_ID[state.kinds[best.a]].id === KIND_BY_ID[state.kinds[best.b]].id ? ' 두 패' : ' · ' + KIND_BY_ID[state.kinds[best.b]].name + ' (같은 무리)');
    var where = '반짝이는 두 패(' + what + ')와 점선으로 표시된 연결 경로를 보세요.';
    var why = reason + (bestAfter > 0 ? ' 지우면 이을 수 있는 쌍이 ' + bestAfter + '쌍으로 늘어나요.' : '');
    var answer = what + '를 차례로 눌러 제거하세요.';
    setMsg('힌트 1단계 · ' + where);
    MD.hintFlow({
      where: where, why: why, answer: answer,
      onStep: function (step) {
        if (!state || state.won) return;
        state.hint = [best.a, best.b]; drawPreview(best.path); refresh();
        if (step === 0) setMsg('힌트 1단계 · ' + where);
        else if (step === 1) setMsg('힌트 2단계 · ' + what + ' — ' + why);
        else setMsg('힌트 3단계 · ' + answer + ' (' + what + ')');
      },
      onClose: function () { if (state && !state.won) { state.hint = null; clearPreview(); refresh(); } }
    });
  }

  // ---------- 섞기 (남은 패만 다시 배치 — 항상 풀 수 있는 배치로) ----------
  function shuffleRemaining() {
    if (!state || state.won) return;
    if (state.remaining <= 2) { MD.toast('남은 패가 거의 없어 섞을 필요가 없습니다.'); return; }
    startTimer();
    var prevKinds = state.kinds.slice();
    var prevSolution = state.solution.slice();
    var present = state.present;
    var base = (seedBase(state.seed, state.shape) + Math.imul(state.moves + 1, 2246822519)) >>> 0;
    var order = null, rng = null;
    for (var att = 0; att < 40 && !order; att++) {
      rng = MD.mulberry32((base + Math.imul(att, 1013904223)) >>> 0);
      order = generateOrder(state.cols, state.rows, present, rng, 120000);
    }
    if (!order) {
      MD.sound('invalid');
      MD.toast('지금은 섞을 수 없습니다 — ↶ 되돌리기로 이전 상태로 돌아가 보세요.');
      return;
    }
    var pairs = pairTypesFromRemaining(present, state.kinds, rng);
    var kinds = state.kinds.slice();
    for (var t = 0; t < order.length; t++) {
      kinds[order[t][0]] = pairs[t][0];
      kinds[order[t][1]] = pairs[t][1];
    }
    history.push({ type: 'shuffle', kinds: prevKinds, solution: prevSolution, nextKinds: kinds.slice(), nextSolution: order.slice() });
    state.kinds = kinds;
    state.solution = order.slice();
    state.selected = null;
    state.hint = null;
    clearPreview();
    for (var i = 0; i < kinds.length; i++) if (present[i]) setFace(i);
    MD.sound('deal');
    refresh();
    persistSave();
    if (reviewCta) reviewCta.hidden = true;
    setMsg('남은 패 ' + state.remaining + '장을 다시 섞었습니다 — 풀 수 있는 배치로 재구성했습니다.');
  }

  // ---------- 🔍 한 판 되짚기 (복기) — 수순 타임라인 · 고립된 죽은 짝 ----------
  var reviewView = null;
  function pairsForSnapSS(present, kinds, cols, rows) {
    var n = cols * rows, i;
    var g = makePadded(cols, rows, present);
    var groups = {};
    for (i = 0; i < n; i++) {
      if (!present[i]) continue;
      var key = matchKey(kinds[i]);
      (groups[key] || (groups[key] = [])).push(i);
    }
    var cnt = 0;
    for (var gk in groups) {
      if (!Object.prototype.hasOwnProperty.call(groups, gk)) continue;
      var arr = groups[gk];
      for (var a = 0; a < arr.length; a++) for (var b = a + 1; b < arr.length; b++) {
        if (connectTiles(g, cols, rows, arr[a], arr[b])) cnt++;
      }
    }
    return cnt;
  }
  function buildReviewSnapsSS() {
    var n = state.cols * state.rows, i, h;
    var present = new Array(n), kinds = (state.initialKinds || state.kinds).slice();
    for (i = 0; i < n; i++) present[i] = true;
    var snaps = [{ present: present.slice(), kinds: kinds.slice(), move: null, pairsN: 0 }];
    for (h = 0; h < history.length; h++) {
      var rec = history[h];
      if (rec.type === 'pair') {
        present[rec.a] = false; present[rec.b] = false;
        snaps.push({ present: present.slice(), kinds: kinds.slice(), move: { type: 'pair', a: rec.a, b: rec.b }, pairsN: 0 });
      } else if (rec.type === 'shuffle') {
        if (rec.nextKinds) kinds = rec.nextKinds.slice();
        snaps.push({ present: present.slice(), kinds: kinds.slice(), move: { type: 'shuffle' }, pairsN: 0 });
      }
    }
    return snaps;
  }
  function analyzeDeadGroupSS() {
    var n = state.cols * state.rows, present = state.present, i, k;
    var groups = {};
    for (i = 0; i < n; i++) if (present[i]) {
      var key = matchKey(state.kinds[i]);
      (groups[key] || (groups[key] = [])).push(i);
    }
    var keys = Object.keys(groups);
    if (!keys.length) return null;
    keys.sort(function (a, b) {
      var ca = groups[a].length, cb = groups[b].length;
      if ((ca === 2) !== (cb === 2)) return ca === 2 ? -1 : 1;
      return 0;
    });
    var gk = keys[0], tiles = groups[gk];
    var label = (gk === 'flower') ? '화패' : (gk === 'season' ? '계절패' : KIND_BY_ID[gk].name);
    // 한 장만 더 비우면 이어지는 막고 있는 패 찾기 (공개 정보만으로 계산)
    var blockerNames = [];
    if (tiles.length >= 2) {
      var a = tiles[0], b = tiles[1];
      for (k = 0; k < n && blockerNames.length < 3; k++) {
        if (!present[k] || k === a || k === b) continue;
        present[k] = false;
        var g2 = makePadded(state.cols, state.rows, present);
        var can = !!connectTiles(g2, state.cols, state.rows, a, b);
        present[k] = true;
        if (can) { var bn = KIND_BY_ID[state.kinds[k]].name; if (blockerNames.indexOf(bn) === -1) blockerNames.push(bn); }
      }
    }
    return { group: gk, name: label, tiles: tiles, blockerNames: blockerNames };
  }
  function paintFaceKindSS(i, kindId) {
    var el = tileEls[i];
    if (!el || el.dataset.kind === kindId) return;
    var face = el.querySelector('.ss-face');
    if (face) face.innerHTML = KIND_BY_ID[kindId].face;
    el.dataset.kind = kindId;
  }
  function pathTurnsLabel(path) {
    var t = pathTurns(path);
    return t === 0 ? '직선' : (t === 1 ? '1번 꺾임' : '2번 꺾임');
  }
  function renderReviewShisensho(step) {
    var rv = reviewView;
    if (!rv) return '';
    var snap = rv.snaps[step], n = state.cols * state.rows, i;
    for (i = 0; i < n; i++) {
      var el = tileEls[i];
      if (!el) continue;
      el.classList.remove('rev-step', 'rev-blunder', 'rev-dead', 'sel', 'hint', 'ss-pop');
      if (!snap.present[i]) { el.classList.add('ss-gone'); continue; }
      el.classList.remove('ss-gone');
      paintFaceKindSS(i, snap.kinds[i]);
      el.setAttribute('aria-label', KIND_BY_ID[snap.kinds[i]].name + ' 패 · 복기');
    }
    clearPreview();
    var mv = snap.move, turnsTxt = '';
    if (mv && mv.type === 'pair') {
      // 이 수에서 지운 두 패는 방금 제거된 상태로 보이게 남겨 둔다(복기용 표시)
      if (tileEls[mv.a]) tileEls[mv.a].classList.remove('ss-gone');
      if (tileEls[mv.b]) tileEls[mv.b].classList.remove('ss-gone');
      if (tileEls[mv.a]) tileEls[mv.a].classList.add('rev-step');
      if (tileEls[mv.b]) tileEls[mv.b].classList.add('rev-step');
      if (step === rv.culprit && rv.dead) {
        if (tileEls[mv.a]) tileEls[mv.a].classList.add('rev-blunder');
        if (tileEls[mv.b]) tileEls[mv.b].classList.add('rev-blunder');
      }
      if (step >= 1) {
        var g = makePadded(state.cols, state.rows, rv.snaps[step - 1].present);
        var path = connectTiles(g, state.cols, state.rows, mv.a, mv.b);
        if (path) { drawPreview(path); turnsTxt = pathTurnsLabel(path) + '으로 '; }
      }
    }
    if (rv.dead && step === rv.total) {
      for (i = 0; i < rv.dead.tiles.length; i++) {
        var di = rv.dead.tiles[i];
        if (tileEls[di] && snap.present[di]) tileEls[di].classList.add('rev-dead');
      }
    }
    if (step === 0) return '처음 배치 — 다음 ▶ 버튼으로 첫 수부터 한 수씩 되짚어 볼 수 있어요.';
    var left = 0;
    for (i = 0; i < snap.present.length; i++) if (snap.present[i]) left++;
    if (!mv) return '';
    if (mv.type === 'shuffle') return step + '번째 수: 남은 패 ' + left + '장을 다시 섞었어요 — 이 배치에서 이을 수 있는 쌍 ' + snap.pairsN + '쌍.';
    var nameA = KIND_BY_ID[snap.kinds[mv.a]].name, nameB = KIND_BY_ID[snap.kinds[mv.b]].name;
    var what = nameA === nameB ? nameA + ' 두 장' : nameA + ' · ' + nameB;
    var note = step + '번째 수: ' + what + '을 ' + turnsTxt + '제거 — 남은 패 ' + left + '장, 이을 수 있는 쌍 ' + snap.pairsN + '쌍.';
    if (step === rv.culprit && rv.dead) {
      note += ' ⚠ 이 수에서 같은 ' + rv.dead.name + ' 두 장을 먼저 지워 남은 ' + rv.dead.name + ' 두 장이 고립됐어요.';
      if (rv.dead.blockerNames.length) note += ' ' + rv.dead.blockerNames.join('·') + ' 패 쪽 길을 먼저 비웠어야 해요.';
      else note += ' 남은 패들 사이 길을 먼저 열었어야 해요.';
    } else if (step === rv.total && rv.dead) {
      note += ' ⚠ 막힘 — 남은 ' + rv.dead.name + ' 두 장은 이제 이을 수 없는 죽은 짝이에요.';
    } else if (step === rv.total && state.won) {
      note += ' 🏆 144패를 모두 이어 없앴습니다!';
    } else if (snap.pairsN === 0 && left > 0) {
      note += ' 이 시점에 이을 수 있는 쌍이 0쌍이에요.';
    }
    return note;
  }
  function closeReviewShisensho() {
    reviewView = null;
    if (!state) return;
    var n = state.cols * state.rows, i;
    for (i = 0; i < n; i++) {
      var el = tileEls[i];
      if (!el) continue;
      el.classList.remove('rev-step', 'rev-blunder', 'rev-dead', 'sel', 'hint', 'ss-pop');
      if (!state.present[i]) { el.classList.add('ss-gone'); continue; }
      el.classList.remove('ss-gone');
      paintFaceKindSS(i, state.kinds[i]);
    }
    clearPreview();
    refresh();
    if (state.won) MD.showEndBanner();
  }
  function openReviewShisensho() {
    if (!state || !history.length) { MD.toast('되짚어 볼 수 있는 수가 아직 없어요.'); return; }
    clearPopTimers();
    clearBeam();
    MD.hideOverlay(overlay);
    MD.hideEndBanner();
    var snaps = buildReviewSnapsSS();
    var total = snaps.length - 1, q;
    var isStuck = !state.won && state.remaining > 0 && state.pairs.length === 0;
    var dead = isStuck ? analyzeDeadGroupSS() : null;
    var culprit = -1, s;
    if (dead) {
      for (s = total; s >= 1; s--) {
        var mv = snaps[s].move;
        if (mv && mv.type === 'pair' && matchKey(snaps[s - 1].kinds[mv.a]) === dead.group) { culprit = s; break; }
      }
      if (culprit < 0) culprit = total;
    }
    for (q = 0; q <= total; q++) snaps[q].pairsN = pairsForSnapSS(snaps[q].present, snaps[q].kinds, state.cols, state.rows);
    reviewView = { snaps: snaps, total: total, culprit: culprit, dead: dead, isStuck: isStuck };
    var summary;
    if (dead) {
      summary = culprit + '번째 수에서 같은 ' + dead.name + ' 두 장을 먼저 지워 남은 ' + dead.name + ' 두 장이 고립됐어요';
      if (dead.blockerNames.length) summary += ' — 그때 ' + dead.blockerNames.join('·') + ' 패 쪽 길을 먼저 비웠어야 해요.';
      else summary += ' — 남은 패들 사이 길을 먼저 열었어야 해요.';
    } else if (state.won) {
      summary = '144패를 모두 이어 없앴습니다 — 총 ' + total + '번째 수까지 막힘 없이 끝낸 한 판이에요.';
    } else {
      summary = '수순을 되짚어 보며 어디서 짝이 막혔는지 확인해 보세요.';
    }
    var points = [];
    if (dead) { points.push({ step: culprit, label: '고립 시작' }); points.push({ step: total, label: '막힘' }); }
    else if (state.won) points.push({ step: total, label: '클리어' });
    MD.openReview({
      total: total, start: dead ? culprit : total, unit: '수', summary: summary, points: points,
      onStep: function (step) { return renderReviewShisensho(step); },
      onClose: function () { closeReviewShisensho(); }
    });
  }

  // ---------- 승리 ----------
  function win() {
    if (!state || state.won) return;
    if (reviewCta) reviewCta.hidden = true;
    stopTimer();
    state.won = true;
    state.selected = null;
    state.hint = null;
    MD.cancelHintFlow && MD.cancelHintFlow();
    clearSave();
    clearPreview();
    refresh();
    var wonState = state;
    var t = Math.round(state.elapsed);
    var wasDaily = state.daily;
    var winInfo = MD.recordWin('shisensho', {
      time: t, mode: state.daily ? 'daily' : 'standard', daily: state.daily, dateKey: state.dailyKey || undefined,
      label: state.daily ? '사천성 · ' + MD.dailyTag(state.dailyKey) : '사천성 #' + state.seed + ' · ' + SHAPES[state.shape].name,
      score: MD.calcScore(t, state.moves), moves: state.moves, noHint: !state.hintUsed
    });
    MD.markClearedSeed('shisensho', state.seed);
    var st = MD.getStats().shisensho;
    var score = MD.calcScore(t, state.moves);
    var best = MD.bestSummary(winInfo);
    setMsg('축하합니다! ' + SHAPES[state.shape].name + ' 판 144패를 모두 제거했습니다 — ' + MD.fmtTime(t) + ' · ' + state.moves + '회');
    stats();
    var showModal = function () {
      if (!state || state !== wonState || !state.won) return;
      MD.showOverlay(overlay, {
        icon: 'trophy',
        title: '클리어!',
        text: (wasDaily ? MD.dailyTag(state.dailyKey) + ' #' + state.seed : '게임 #' + state.seed) + ' · ' + SHAPES[state.shape].name +
          ' 판의 144패를 모두 이어 없앴습니다.',
        best: best,
        stats: [
          { label: '점수', value: MD.commaNum(score) + '점', cls: 'gold' },
          { label: '시간', value: MD.fmtTime(t) },
          { label: '제거', value: state.moves + '쌍' },
          { label: '연승', value: (st.streak || 0) + '승' },
          { label: '최고 기록', value: MD.fmtTime(st.bestTime) }
        ],
        buttons: MD.endModalButtons(overlay, {
          onNew: function () { newRandom(); },
          onReplay: function () { replaySame(); },
          extra: (function () {
            var ex = [];
            if (history.length) ex.push({ label: '🔍 한 판 되짚기', cls: '', onClick: function () { openReviewShisensho(); } });
            if (wasDaily) ex.push({ label: '📤 결과 공유', cls: '', onClick: function () {
              MD.shareDaily({ game: 'shisensho', gameName: '사천성', seed: state.seed, time: t, moves: state.moves, movesLabel: '제거', dateKey: state.dailyKey, extra: state.moves + '쌍' });
            } });
            return ex;
          })()
        })
      });
      MD.markEnded({
        daily: wasDaily,
        onNew: function () { newRandom(); },
        onReplay: function () { replaySame(); },
        onReview: function () { openReviewShisensho(); }
      });
    };
    MD.celebrate({ cascade: false, onDone: showModal });
  }

  // ---------- 패 클릭 ----------
  function shakeTile(el) {
    if (!el) return;
    el.classList.remove('ss-shake');
    void el.offsetWidth;
    el.classList.add('ss-shake');
    setTimeout(function () { el.classList.remove('ss-shake'); }, 280);
  }

  function onTile(i) {
    if (!state || state.won || !state.present[i]) return;
    if (MD.hideHintBubble) MD.hideHintBubble();
    clearBeam();
    clearPreview();
    var el = tileEls[i];
    var kind = KIND_BY_ID[state.kinds[i]];
    startTimer();
    state.hint = null;
    if (state.selected === i) {
      state.selected = null;
      MD.sound('select');
      setMsg(kind.name + ' 선택을 취소했습니다.');
      refresh();
      return;
    }
    if (state.selected == null) {
      state.selected = i;
      MD.sound('tile');
      refresh();
      setMsg(kind.name + ' 선택 — 같은 패 한 장을 고르세요.');
      return;
    }
    var a = state.selected;
    if (!matchesId(state.kinds[a], state.kinds[i])) {
      state.selected = i;
      MD.sound('select');
      refresh();
      setMsg('같은 패가 아니어서 ' + kind.name + ' 패를 새로 선택했습니다 — 앞서 고른 패는 ' + KIND_BY_ID[state.kinds[a]].name + '였습니다.');
      return;
    }
    var g = makePadded(state.cols, state.rows, state.present);
    var path = connectTiles(g, state.cols, state.rows, a, i);
    if (!path) {
      MD.sound('invalid');
      shakeTile(el);
      setMsg(kind.name + ' 두 패는 같은 패이지만 2번 이하로 꺾는 길이 막혀 있어요 — 다른 패를 먼저 지워 길을 열어 보세요.');
      refresh();
      return;
    }
    removePair(a, i, path);
  }

  // ---------- 새 게임 · 시드 ----------
  function newRandom() {
    var n = 1 + Math.floor(Math.random() * 1000000);
    deal(n, false, autoShape());
  }
  function newDaily() { deal(MD.dailyNumber('shisensho'), true, autoShape()); }
  // '이 게임 한 번 더' — 방금 끝낸 판과 같은 시드·모양(오늘의 도전 포함)으로 초기 배치부터 다시 시작
  function replaySame() {
    if (!state) return;
    var sd = state.seed, dl = !!state.daily, sh = state.shape, dk = state.dailyKey || null;
    deal(sd, dl, sh, dk);
  }
  function goSeed() {
    if (!seedInput) return;
    var n = parseInt(seedInput.value, 10);
    if (!isFinite(n) || n < 1 || n > 1000000) {
      MD.toast('게임 번호는 1~1,000,000 사이의 숫자로 입력해 주세요.');
      return;
    }
    deal(n, n === MD.dailyNumber('shisensho'), autoShape());
    if (n === MD.dailyNumber('shisensho')) MD.toast('오늘의 도전 번호입니다.');
  }

  // ---------- 이벤트 연결 ----------
  if (board) {
    board.addEventListener('click', function (e) {
      var el = e.target.closest ? e.target.closest('.ss-tile') : null;
      if (!el) return;
      onTile(+el.dataset.i);
    });
  }
  var btnNew = document.getElementById('btn-new');
  var btnDaily = document.getElementById('btn-daily');
  var btnUndo = document.getElementById('btn-undo');
  var btnHint = document.getElementById('btn-hint');
  var btnShuffle = document.getElementById('btn-shuffle');
  var btnSeed = document.getElementById('btn-seed');
  if (btnNew) btnNew.addEventListener('click', newRandom);
  if (btnDaily) btnDaily.addEventListener('click', newDaily);
  if (btnUndo) btnUndo.addEventListener('click', undo);
  if (btnHint) btnHint.addEventListener('click', showHint);
  if (btnShuffle) btnShuffle.addEventListener('click', shuffleRemaining);
  if (btnSeed) btnSeed.addEventListener('click', goSeed);
  if (btnReview) btnReview.addEventListener('click', openReviewShisensho);
  if (pickCancel) pickCancel.addEventListener('click', function () {
    if (!state || state.won) return;
    state.selected = null;
    MD.sound('select');
    setMsg('선택을 취소했습니다.');
    refresh();
  });
  if (seedInput) seedInput.addEventListener('keydown', function (e) { if (e.key === 'Enter') { e.preventDefault(); goSeed(); } });
  MD.bindSoundToggle(document.getElementById('btn-sound'));

  window.addEventListener('resize', function () {
    if (!state) return;
    if (layoutTimer) clearTimeout(layoutTimer);
    layoutTimer = setTimeout(function () {
      layoutTimer = null;
      if (!state) return;
      var want = autoShape();
      if (want !== state.shape && state.moves === 0 && !state.won) { deal(state.seed, state.daily, want); return; }
      layout();
    }, 120);
  });
  document.addEventListener('keydown', function (e) {
    if (e.target && /INPUT|TEXTAREA|SELECT/.test(e.target.tagName)) return;
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'z') { e.preventDefault(); undo(); return; }
    if (e.key === 'Escape' && state && state.selected != null) { state.selected = null; clearPreview(); refresh(); }
  });

  tickTimer = setInterval(function () { if (state && state._t0 && !state.won && elTime) elTime.textContent = MD.fmtTime(getElapsed()); }, 500);

  // 선택형 챌린지(2026-12-24e): 3분 타임어택 종료·새 게임·이 판 다시
  MD.setChallengeHooks && MD.setChallengeHooks({
    freeze: function () {
      if (!state || state.won) return false;
      stopTimer(); state.won = true; state.selected = null; state.hint = null;
      MD.cancelHintFlow && MD.cancelHintFlow();
      if (reviewCta) reviewCta.hidden = true;
      clearSave(); clearPreview(); refresh();
      return true;
    },
    onNew: function () { newRandom(); },
    onReplay: function () { replaySame(); }
  });

  // 오터치 방지: 패 제거 3회 이상 진행 중인 판에서 새 게임·오늘의 도전으로 넘어갈 때 1회 확인
  MD.setRestartGuard(function () { return (state && !state.won && state.moves >= 3) ? state.moves : 0; });
  // 시작: ① 저장한 장면(?scene=) ② 공유 링크(?seed=&mode=&gen=1) ③ 이어하기(?resume=1) ④ 오늘의 도전
  var didInit = false;
  var initScene = MD.takeSceneFromQuery('shisensho');
  if (initScene) {
    if (restoreFromObject(initScene.state)) setMsg('📌 저장한 장면을 불러왔습니다 — 이어서 풀어 보세요.');
    didInit = true;
  }
  var initShare = MD.shareQuery();
  if (!didInit && initShare.has) {
    var shShape = SHAPES[initShare.mode] ? initShare.mode : autoShape();
    var shDaily = !!initShare.daily;
    deal(initShare.seed, shDaily, shShape, initShare.daily || null);
    MD.toast('🔗 공유된 판으로 시작했습니다 — 같은 번호의 판에 도전해 보세요.');
    didInit = true;
  }
  if (!didInit && MD.qStr('resume') === '1') {
    var pm = MD.getProgressMap();
    if (pm && pm.shisensho && pm.shisensho.state && restoreFromObject(pm.shisensho.state)) {
      MD.toast('↩ 하던 게임을 이어서 엽니다 — ' + (pm.shisensho.note || ''));
      didInit = true;
    }
  }
  // 자동 저장된 중단 상태(md:shisensho:save)가 있으면 즉시 이어서 재개
  if (!didInit) {
    var savedGame = MD.get(SAVE_KEY, null);
    if (savedGame && restoreFromObject(savedGame)) {
      var snote = progressInfo() ? progressInfo().note : '';
      setMsg('이어서 하기 — 자동 저장해 둔 판을 불러왔습니다' + (snote ? ' (' + snote + ')' : '') + '.');
      MD.toast('↩ 자동 저장해 둔 판을 이어서 엽니다' + (snote ? ' — ' + snote : ''));
      didInit = true;
    }
  }
  if (!didInit) {
    var initDaily = MD.dailyFromQuery();
    if (initDaily && initDaily !== MD.dateKey()) {
      deal(MD.dailyNumber('shisensho', initDaily), true, autoShape(), initDaily);
      MD.toast('📅 ' + MD.dateLabel(initDaily) + ' 도전 — 그날의 공용 판을 불러왔습니다.');
    } else if (MD.shouldOpenDaily('shisensho')) {
      deal(MD.dailyNumber('shisensho'), true, autoShape());
    } else {
      // 20261225c · 오늘의 도전을 이미 깼으면 같은 판을 다시 열지 않고 새 무작위 판으로 시작합니다.
      deal(MD.freshSeed('shisensho'), false, autoShape());
      MD.toast('오늘의 도전을 이미 깼어요 — 새 판을 시작합니다.');
    }
  }

  // 막힌 장면 저장 · 공유 링크 제공자
  MD.setSceneProvider(function () {
    if (!state || state.won) return null;
    var label = (state.daily ? MD.dailyTag(state.dailyKey) + ' #' : '게임 #') + state.seed + ' · ' + SHAPES[state.shape].name;
    return { game: 'shisensho', title: '사천성', note: label + ' · ' + state.remaining + '패 남음 · ' + state.moves + '쌍 제거 · ' + MD.fmtTime(getElapsed()), state: sceneState() };
  });
  MD.setShareInfo(function () {
    if (!state) return null;
    var label = (state.daily ? MD.dailyTag(state.dailyKey) + ' · ' : '') + SHAPES[state.shape].name;
    return { game: 'shisensho', gameName: '사천성', seed: state.seed, mode: state.shape, modeLabel: label, daily: !!state.daily, dateKey: state.dailyKey || undefined };
  });
  window.addEventListener('pagehide', function () { if (state && !state.won) persistSave(); });
  document.addEventListener('visibilitychange', function () { if (document.hidden && state && !state.won) persistSave(); });

  // =====================================================================
  // 📖 배우기 — 사천성 실전 인터랙티브 튜토리얼 (2026-12-24f)
  //  · 6×4 작은 판에서 바로 붙은 짝 → 2번 꺾임 연결 → 3번 이상 꺾임(막힘) 체험 →
  //    길을 열어 짝 지우기 순으로 체험합니다.
  // =====================================================================
  var TUT_KINDS = [
    'wan1', 'wan1', 'dot5', 'bam3', 'dot4', 'wan1',
    'dot2', 'bam5', 'bam5', 'dot4', 'dot2', 'wind-e',
    'wan1', 'wan1', 'wan1', 'wan1', 'wan1', 'wind-e',
    'wan4', 'wan4', 'dot5', 'bam3', 'bam7', 'bam7'
  ];
  var TUT_PRESENT = [
    1, 1, 1, 1, 1, 0,
    1, 1, 1, 1, 1, 1,
    0, 0, 0, 0, 0, 1,
    1, 1, 1, 1, 1, 1
  ];
  function tutBuildState() {
    var kinds = TUT_KINDS.slice();
    var present = TUT_PRESENT.map(function (x) { return !!x; });
    var rem = 0;
    for (var i = 0; i < present.length; i++) if (present[i]) rem++;
    return {
      seed: 0, daily: false, dailyKey: null, shape: 'tutorial', cols: 6, rows: 4,
      kinds: kinds, initialKinds: kinds.slice(), present: present, solution: [],
      remaining: rem, moves: 0, elapsed: 0, _t0: null, won: false,
      selected: null, hint: null, pairs: [], started: false, tut: true
    };
  }
  function tutPaintGone() {
    var n = state.cols * state.rows;
    for (var i = 0; i < n; i++) {
      var el = tileEls[i];
      if (!el) continue;
      setFace(i);
      restoreTile(i);
      if (!state.present[i]) { el.classList.remove('sel', 'hint'); el.classList.add('ss-gone'); }
      else el.classList.remove('ss-gone');
    }
  }
  var tutSaved = null;
  var tutTried = false;
  function tutEnter() {
    if (MD.isReviewOpen && MD.isReviewOpen()) MD.closeReview();
    if (MD.cancelHintFlow) MD.cancelHintFlow();
    MD.hideOverlay(overlay);
    clearPopTimers(); clearBeam(); clearPreview();
    tutSaved = { state: state, history: history.slice() };
    state = tutBuildState();
    history = []; tutTried = false;
    buildBoard();
    tutPaintGone();
    refresh();
    setMsg('배우기 — 반짝이는 패를 차례대로 눌러 보세요.');
    stats();
  }
  function tutExit() {
    clearPopTimers(); clearBeam(); clearPreview();
    if (tutSaved) { state = tutSaved.state; history = tutSaved.history; tutSaved = null; }
    MD.hideOverlay(overlay);
    buildBoard();
    tutPaintGone();
    refresh();
    setDefaultMsg(); stats();
    // 배우기 카드가 사라진 뒤 화면 높이를 다시 재어 원래 판 크기(tw)로 되돌립니다.
    setTimeout(function () { if (state && !state.tut) layout(); }, 0);
  }
  function tutRestart() {
    clearPopTimers(); clearBeam(); clearPreview();
    state = tutBuildState(); history = []; tutTried = false;
    buildBoard(); tutPaintGone(); refresh();
    setMsg('배우기 — 반짝이는 패를 차례대로 눌러 보세요.');
    stats();
  }
  function tutPlayReal() { newRandom(); }
  function tutIs(v) { return !!(state && state.tut && v); }
  function tutTile(i) { return board ? board.querySelector('.ss-tile[data-i="' + i + '"]') : null; }

  var tutSteps = [
    {
      tag: '짝 맞추기',
      what: '바로 옆에 붙어 있는 만수 1 두 장(1번째 줄 맨 왼쪽)을 차례로 눌러 지우세요.',
      why: '사천성은 같은 패 두 장을 2번 이하로 꺾이는 길(직선·1번 꺾임·2번 꺾임)로 이으면 지울 수 있어요. 옆에 붙어 있으면 사이에 아무것도 없어 곧바로 직선으로 이어져요.',
      targetLabel: '만수 1 패',
      phase: function () { return state.selected === 0 ? 2 : 1; },
      pointer: function () { return state.selected === 0 ? '② 옆의 만수 1 패를 누르세요' : '① 만수 1 패를 누르세요'; },
      targets: function () {
        if (state.selected === 0) return tutTile(1);
        return tutTile(0);
      },
      allow: function (el) {
        if (!el || !el.closest) return false;
        if (state.selected === 0) return !!el.closest('.ss-tile[data-i="1"]');
        return !!el.closest('.ss-tile[data-i="0"]');
      },
      done: function () { return tutIs(!state.present[0] && !state.present[1]); },
      wrong: function () {
        if (state.selected === 0) return '이제 반짝이는 바로 옆 만수 1 패를 눌러 두 패를 지우세요.';
        return '지금은 반짝이는 1번째 줄 맨 왼쪽의 만수 1 패를 먼저 누르세요.';
      }
    },
    {
      tag: '2번 꺾어 잇기',
      what: '2번째 줄 양 끝의 통수 2 두 패를 차례로 눌러 지우세요.',
      why: '두 패 사이를 다른 패들이 가로로 막고 있어서 직선으로는 못 이어요. 그렇지만 빈칸이 뻥 뚫린 3번째 줄로 내려갔다가 올라오면 딱 2번 꺾이는 길로 이어져요.',
      targetLabel: '통수 2 패',
      phase: function () { return state.selected === 6 ? 2 : 1; },
      pointer: function () { return state.selected === 6 ? '② 맨 오른쪽 통수 2 패를 누르세요' : '① 맨 왼쪽 통수 2 패를 누르세요'; },
      targets: function () {
        if (state.selected === 6) return tutTile(10);
        return tutTile(6);
      },
      allow: function (el) {
        if (!el || !el.closest) return false;
        if (state.selected === 6) return !!el.closest('.ss-tile[data-i="10"]');
        return !!el.closest('.ss-tile[data-i="6"]');
      },
      done: function () { return tutIs(!state.present[6] && !state.present[10]); },
      wrong: function () {
        if (state.selected === 6) return '이제 반짝이는 2번째 줄 맨 오른쪽의 통수 2 패를 누르세요. 3번째 줄로 돌아가면 2번 꺾임으로 이어져요.';
        return '지금은 반짝이는 2번째 줄 맨 왼쪽의 통수 2 패를 먼저 누르세요.';
      }
    },
    {
      tag: '막힌 짝 확인',
      what: '1번째 줄 가운데의 삭수 3 패를 누르고, 이어서 4번째 줄 가운데의 같은 삭수 3 패를 누르세요. 이어지지 않는다는 안내가 나올 거예요.',
      why: '두 삭수 3 패는 세로로 곧게 이어져 있지만 사이를 다른 패(통수 4)가 막고 있어요. 돌아가려 해도 3번 이상 꺾어야 해서 지울 수 없어요. 사천성은 2번 꺾임까지만 길로 인정해요.',
      targetLabel: '가운데 삭수 3 패',
      phase: function () { return state.selected === 3 ? 2 : 1; },
      pointer: function () { return state.selected === 3 ? '② 4번째 줄 삭수 3 패를 눌러 보세요' : '① 1번째 줄 삭수 3 패를 누르세요'; },
      targets: function () {
        if (state.selected === 3) return tutTile(21);
        return tutTile(3);
      },
      probe: function (el) {
        if (!el || !el.closest) return false;
        return !!(el.closest('.ss-tile[data-i="3"]') || el.closest('.ss-tile[data-i="21"]'));
      },
      onProbe: function (el) {
        if (!el || !el.closest) return;
        if (el.closest('.ss-tile[data-i="21"]') && state.selected === 3) tutTried = true;
      },
      allow: function () { return false; },
      done: function () { return tutIs(tutTried === true); },
      wrong: function () {
        if (state.selected === 3) return '이제 반짝이는 4번째 줄 가운데의 삭수 3 패를 누르세요. 길이 막혀 있다는 안내가 나와요.';
        return '지금은 반짝이는 1번째 줄 가운데의 삭수 3 패를 먼저 누르세요.';
      }
    },
    {
      tag: '막은 패부터 치우기',
      what: '길을 막고 있는 통수 4 두 패를 먼저 지우세요. 2번째 줄 가운데 패를 누르고, 이어서 1번째 줄 오른쪽 패를 누르면 돼요.',
      why: '길을 막은 중간 패를 먼저 치우면, 세로로 곧게 이어지던 삭수 3 두 패가 이제 직선으로 이어져 지울 수 있어요. 막혔을 때는 이렇게 ‘가운데를 막은 패부터’ 치우는 게 사천성의 기본 요령이에요.',
      targetLabel: '통수 4 패',
      phase: function () { return state.selected === 9 ? 2 : 1; },
      pointer: function () { return state.selected === 9 ? '② 1번째 줄 오른쪽 통수 4 패를 누르세요' : '① 2번째 줄 가운데 통수 4 패를 누르세요'; },
      targets: function () {
        if (state.selected === 9) return tutTile(4);
        return tutTile(9);
      },
      allow: function (el) {
        if (!el || !el.closest) return false;
        if (state.selected === 9) return !!el.closest('.ss-tile[data-i="4"]');
        return !!el.closest('.ss-tile[data-i="9"]');
      },
      enter: function () { if (state.selected != null) { state.selected = null; refresh(); } },
      done: function () { return tutIs(!state.present[9] && !state.present[4]); },
      wrong: function () {
        if (state.selected === 9) return '이제 반짝이는 1번째 줄 오른쪽의 통수 4 패를 눌러 지우세요. 2번 꺾임 길로 이어져요.';
        return '지금은 반짝이는 2번째 줄 가운데의 통수 4 패를 먼저 누르세요. 길을 막은 패를 먼저 치워요.';
      }
    },
    {
      tag: '길 열린 짝 지우기',
      what: '길이 열렸어요. 이제 1번째 줄 가운데의 삭수 3 패를 누르고, 이어서 4번째 줄 가운데의 삭수 3 패를 눌러 지우세요.',
      why: '사이를 막던 통수 4 패가 사라져 이제 세로로 곧게 이어져요. 사천성은 같은 패 두 장을 2번 이하로 꺾이는 길로 이으면 지울 수 있어요. 이제는 꺾지 않고 직선으로 이어져요.',
      targetLabel: '가운데 삭수 3 패',
      phase: function () { return state.selected === 3 ? 2 : 1; },
      pointer: function () { return state.selected === 3 ? '② 4번째 줄 삭수 3 패를 누르세요' : '① 1번째 줄 삭수 3 패를 누르세요'; },
      targets: function () {
        if (state.selected === 3) return tutTile(21);
        return tutTile(3);
      },
      allow: function (el) {
        if (!el || !el.closest) return false;
        if (state.selected === 3) return !!el.closest('.ss-tile[data-i="21"]');
        return !!el.closest('.ss-tile[data-i="3"]');
      },
      enter: function () { if (state.selected != null) { state.selected = null; refresh(); } },
      done: function () { return tutIs(!state.present[3] && !state.present[21]); },
      wrong: function () {
        if (state.selected === 3) return '이제 반짝이는 4번째 줄 가운데의 삭수 3 패를 눌러 지우세요. 이제는 직선으로 이어져요.';
        return '지금은 반짝이는 1번째 줄 가운데의 삭수 3 패를 먼저 누르세요.';
      }
    },
    { final: true, doneText: '붙은 짝 지우기, 2번 꺾어 이어지는 길 찾기, 3번 이상 꺾이면 막힌다는 점, 막은 패부터 치우기까지 해 봤어요. 이제 실전 한 판을 시작해 보세요!' }
  ];

  MD.tutorial.register({
    game: 'shisensho', steps: tutSteps,
    mount: function () { return board; },
    enter: tutEnter, exit: tutExit, restart: tutRestart, playReal: tutPlayReal
  });
  SHAPES.tutorial = { id: 'tutorial', cols: 6, rows: 4, name: '배우기 판' };
  var btnLearn = document.getElementById('btn-learn');
  if (btnLearn) btnLearn.addEventListener('click', function () { MD.tutorial.toggle(); });

  // 검증용 훅 (?test=1 일 때만)
  if (/[?&]test=1\b/.test(window.location.search)) {
    window.__mdTest = {
      state: function () { return state; },
      deal: function (seed, shapeId, daily) { deal(seed, !!daily, shapeId || state.shape); },
      sceneState: function () { return sceneState(); },
      restoreObject: function (o) { return restoreFromObject(o); },
      pairs: function () { return state ? state.pairs.map(function (p) { return { a: p.a, b: p.b, turns: p.turns }; }) : []; },
      kinds: function () { return state ? state.kinds.slice() : []; },
      connect: function (a, b) {
        if (!state) return -1;
        var g = makePadded(state.cols, state.rows, state.present);
        return pathTurns(connectTiles(g, state.cols, state.rows, a, b));
      },
      // 해법 순서가 지금 판에서도 유효한지 순수 로직으로 검증
      verifySolution: function () {
        if (!state) return -1;
        var g = makePadded(state.cols, state.rows, state.present);
        var W = state.cols + 2, H = state.rows + 2;
        var sim = state.present.slice();
        var ok = 0;
        for (var k = 0; k < state.solution.length; k++) {
          var a = state.solution[k][0], b = state.solution[k][1];
          if (!sim[a] || !sim[b]) continue;
          if (!matchesId(state.kinds[a], state.kinds[b])) return -1;
          var ra = Math.floor(a / state.cols) + 1, ca = (a % state.cols) + 1;
          var rb = Math.floor(b / state.cols) + 1, cb = (b % state.cols) + 1;
          if (!connectPath(g, W, H, ra, ca, rb, cb)) return -1;
          g[ra * W + ca] = 0; g[rb * W + cb] = 0;
          sim[a] = false; sim[b] = false;
          ok++;
        }
        for (var i = 0; i < sim.length; i++) if (sim[i]) return -1;
        return ok;
      },
      // 해법 순서대로 실제 제거(화면·연출 포함) → 마지막에 승리 처리
      solve: function () {
        if (!state || state.won) return 0;
        var count = 0;
        for (var k = 0; k < state.solution.length && state.remaining > 0; k++) {
          var a = state.solution[k][0], b = state.solution[k][1];
          if (!state.present[a] || !state.present[b]) continue;
          if (!matchesId(state.kinds[a], state.kinds[b])) break;
          var g = makePadded(state.cols, state.rows, state.present);
          var path = connectTiles(g, state.cols, state.rows, a, b);
          if (!path) break;
          removePair(a, b, path);
          count++;
          if (state.won) break;
        }
        return count;
      },
      undo: function () { undo(); },
      shuffle: function () { shuffleRemaining(); },
      hint: function () { showHint(); },
      removePair: function (a, b) {
        if (!state || state.won) return false;
        if (!state.present[a] || !state.present[b]) return false;
        if (!matchesId(state.kinds[a], state.kinds[b])) return false;
        var g = makePadded(state.cols, state.rows, state.present);
        var path = connectTiles(g, state.cols, state.rows, a, b);
        if (!path) return false;
        removePair(a, b, path);
        return true;
      },
      openReview: function () { openReviewShisensho(); },
      closeReview: function () { if (MD.isReviewOpen()) MD.closeReview(); },
      reviewInfo: function () {
        return reviewView ? { total: reviewView.total, culprit: reviewView.culprit, dead: reviewView.dead, isStuck: reviewView.isStuck,
          pairsN: reviewView.snaps.map(function (s) { return s.pairsN; }) } : null;
      },
      ctaVisible: function () { return !!(reviewCta && !reviewCta.hidden); },
      // 테스트용: 자연 상태에서는 드문 '막힘' 상태를 4장 2×2 대각 배치로 재현한다.
      // (타일 종류는 실제 배치의 다중집합을 그대로 유지해 복기 화면이 실제 판처럼 보이게 한다)
      forceStuck: function () {
        if (!state) return null;
        var cols = state.cols, n = cols * state.rows;
        var kinds = state.kinds.slice();
        // 20261225a · 어느 날짜의 판에서도 동작하도록, 대각 배치에 쓸 2×2 칸을 판 전체에서 찾는다.
        // (idx[0]·idx[3] = k0, idx[1]·idx[2] = k1, 나머지 두 칸은 k0·k1과 다른 종류 + 같은 종류 4장 확보)
        var idx = null, k0 = 0, k1 = 0;
        for (var r0 = 1; r0 < state.rows - 1 && !idx; r0++) {
          for (var c0 = 1; c0 < cols - 1 && !idx; c0++) {
            var cand = [r0 * cols + c0, r0 * cols + c0 + 1, (r0 + 1) * cols + c0, (r0 + 1) * cols + c0 + 1];
            var ka = matchKey(kinds[cand[0]]), kb = matchKey(kinds[cand[1]]);
            if (ka === kb) continue;
            var kc = matchKey(kinds[cand[2]]), kd = matchKey(kinds[cand[3]]);
            if (kc === ka || kc === kb || kd === ka || kd === kb) continue;
            idx = cand; k0 = kinds[cand[0]]; k1 = kinds[cand[1]];
          }
        }
        if (!idx) return null;
        var keep = {}, k;
        for (k = 0; k < idx.length; k++) keep[idx[k]] = true;
        var removed = [];
        for (k = 0; k < n; k++) if (!keep[k]) removed.push(k);
        function poolOf(kindId, exclude) {
          var out = [];
          for (var i = 0; i < n; i++) if (!exclude[i] && kinds[i] === kindId) out.push(i);
          return out;
        }
        var excl = {}; excl[idx[0]] = 1; excl[idx[1]] = 1; excl[idx[2]] = 1; excl[idx[3]] = 1;
        var p0 = poolOf(k0, excl), p1 = poolOf(k1, excl);
        if (p0.length < 3 || p1.length < 3) return null;
        // idx[3] 에 k0 을, idx[2] 에 k1 을 넣고 남는 종류는 밖의 같은 종류 타일과 맞바꾼다
        var old3 = kinds[idx[3]]; kinds[p0[0]] = old3; kinds[idx[3]] = k0;
        var old2 = kinds[idx[2]]; kinds[p1[0]] = old2; kinds[idx[2]] = k1;
        state.kinds = kinds;
        state.initialKinds = kinds.slice();
        for (k = 0; k < n; k++) state.present[k] = !!keep[k];
        // 10번째 수(인덱스 18·19)에 k0 두 장을 먼저 지운 것으로 기록 → 고립 시작 지점
        var culpritTiles = [];
        for (k = 0; k < removed.length; k++) if (matchKey(kinds[removed[k]]) === matchKey(k0)) culpritTiles.push(removed[k]);
        if (culpritTiles.length >= 2) {
          var t1 = culpritTiles[0], t2 = culpritTiles[1];
          var pos1 = removed.indexOf(t1), pos2 = removed.indexOf(t2);
          var tmp = removed[18]; removed[18] = t1; removed[pos1] = tmp;
          var p2b = removed.indexOf(t2); tmp = removed[19]; removed[19] = t2; removed[p2b] = tmp;
        }
        history = [];
        for (k = 0; k + 1 < removed.length; k += 2) history.push({ type: 'pair', a: removed[k], b: removed[k + 1] });
        state.remaining = idx.length; state.moves = history.length; state.won = false;
        state.selected = null; state.hint = null;
        clearBeam(); clearPreview(); clearPopTimers();
        MD.hideOverlay(overlay);
        for (var i = 0; i < n; i++) {
          var el = tileEls[i];
          if (!el) continue;
          el.classList.remove('rev-step', 'rev-blunder', 'rev-dead', 'sel', 'hint', 'ss-pop', 'ss-gone');
          if (!state.present[i]) { el.classList.add('ss-gone'); continue; }
          paintFaceKindSS(i, state.kinds[i]);
        }
        refresh();
        if (reviewCta) reviewCta.hidden = state.pairs.length > 0;
        return { pairs: state.pairs.length, remaining: state.remaining, idx: idx };
      }
    };
  }
})();
