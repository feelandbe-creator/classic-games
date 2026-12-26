// =========================================================================
// Hey, My Brain! — 마작 솔리테어 (Mahjong Solitaire)
//  · 전통 마작패 144장 (만수·통수·삭수 27종 ×4 + 바람 4종 ×4 + 삼원 3종 ×4 + 화패 4 + 계절 4)
//  · 클래식 레이아웃 3종: 거북이(Turtle) · 성(Fortress) · 피라미드(Pyramid)
//  · 역산(제거 순서를 그대로 실행해 비우는) 방식으로 100% 풀리는 패 배치만 생성
//  · 무제한 되돌리기 · 힌트 · 남은 패 재셔플(풀 수 있는 배치 보장) · 열린 패 강조
//  · 100% 자체 코드 · 자체 벡터 SVG 타일 · Web Audio(MD.sound) · 외부 이미지/라이브러리 없음
// =========================================================================
(function () {
  'use strict';
  var MD = window.MD;
  if (!MD) return;

  // -----------------------------------------------------------------------
  // 1) 타일 그림 (자체 제작 SVG — viewBox 0 0 60 80)
  // -----------------------------------------------------------------------
  var FONT = "'Noto Serif CJK KR','Noto Serif CJK SC','AppleMyungjo','Batang','Songti SC','SimSun',serif";
  var COL = { red: '#c81e3a', green: '#15803d', blue: '#1d4ed8', ink: '#1d2a5e', gold: '#b45309', violet: '#6d28d9' };

  function svgWrap(inner) { return '<svg viewBox="0 0 60 80" aria-hidden="true" focusable="false">' + inner + '</svg>'; }
  function svgText(x, y, size, fill, str) {
    return '<text x="' + x + '" y="' + y + '" text-anchor="middle" font-family="' + FONT +
      '" font-weight="800" font-size="' + size + '" fill="' + fill + '">' + str + '</text>';
  }

  // ---- 만수 (萬子 · Characters 1~9) ----
  var WAN_NUM = ['', '一', '二', '三', '四', '五', '六', '七', '八', '九'];
  function wanFace(n) {
    return svgWrap(
      svgText(30, 36, 34, COL.ink, WAN_NUM[n]) +
      '<rect x="16" y="45" width="28" height="1.6" rx="0.8" fill="' + COL.red + '" opacity=".35"/>' +
      svgText(30, 71, 31, COL.red, '萬')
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
        '<circle cx="30" cy="40" r="19.5" fill="#fffdf5" stroke="' + COL.blue + '" stroke-width="5"/>' +
        '<circle cx="30" cy="40" r="11" fill="' + COL.green + '"/>' +
        '<circle cx="30" cy="40" r="4.6" fill="#fffdf5"/>' +
        '<circle cx="30" cy="40" r="2" fill="' + COL.red + '"/>'
      );
    }
    var out = [], r = 6.4;
    if (n === 2) { out = [dotAt(30, 24, r, COL.green), dotAt(30, 56, r, COL.blue)]; }
    else if (n === 3) { out = [dotAt(15, 18, r, COL.blue), dotAt(30, 40, r, COL.red), dotAt(45, 62, r, COL.green)]; }
    else if (n === 4) { out = [dotAt(17, 22, r, COL.blue), dotAt(43, 22, r, COL.green), dotAt(17, 58, r, COL.green), dotAt(43, 58, r, COL.blue)]; }
    else if (n === 5) { out = [dotAt(15, 20, r, COL.blue), dotAt(45, 20, r, COL.green), dotAt(30, 40, r, COL.red), dotAt(15, 60, r, COL.green), dotAt(45, 60, r, COL.blue)]; }
    else if (n === 6) {
      [16, 40, 64].forEach(function (y, ri) { [18, 42].forEach(function (x) { out.push(dotAt(x, y, r, ri === 0 ? COL.green : COL.red)); }); });
    } else if (n === 7) {
      out.push(dotAt(15, 14, r, COL.green), dotAt(30, 22, r, COL.green), dotAt(45, 30, r, COL.green));
      [46, 64].forEach(function (y) { [18, 42].forEach(function (x) { out.push(dotAt(x, y, r, COL.red)); }); });
    } else if (n === 8) {
      [12, 24, 36, 48].forEach(function (x) { out.push(dotAt(x, 24, r, COL.blue), dotAt(x, 56, r, COL.blue)); });
    } else if (n === 9) {
      var cs = [COL.green, COL.red, COL.blue];
      [16, 40, 64].forEach(function (y, ri) { [15, 30, 45].forEach(function (x) { out.push(dotAt(x, y, r, cs[ri])); }); });
    }
    return svgWrap(out.join(''));
  }

  // ---- 삭수 (索子 · Bamboo 1~9) ----
  function bamAt(cx, cy, h, w, col) {
    var gap = Math.max(1.1, w * 0.3), rh = (h - gap * 2) / 3, out = '';
    for (var k = 0; k < 3; k++) {
      out += '<rect x="' + (cx - w / 2).toFixed(2) + '" y="' + (cy - h / 2 + k * (rh + gap)).toFixed(2) +
        '" width="' + w + '" height="' + rh.toFixed(2) + '" rx="' + (w / 2) + '" fill="' + col + '"/>';
    }
    return out;
  }
  function bamFace(n) {
    if (n === 1) {
      return svgWrap(
        bamAt(30, 47, 44, 10, COL.green) +
        '<path d="M30 24c-6-5-14-6-20-4 5 5 12 8 20 4Z" fill="' + COL.green + '"/>' +
        '<path d="M30 24c6-5 14-6 20-4-5 5-12 8-20 4Z" fill="' + COL.green + '"/>' +
        '<circle cx="30" cy="24" r="3.4" fill="' + COL.red + '"/>'
      );
    }
    var out = [], w = 5.4;
    if (n === 2) { out = [bamAt(30, 22, 24, w, COL.green), bamAt(30, 58, 24, w, COL.green)]; }
    else if (n === 3) { out = [bamAt(30, 18, 22, w, COL.blue), bamAt(18, 58, 22, w, COL.green), bamAt(42, 58, 22, w, COL.green)]; }
    else if (n === 4) { [18, 42].forEach(function (x) { out.push(bamAt(x, 22, 24, w, COL.green), bamAt(x, 58, 24, w, COL.blue)); }); }
    else if (n === 5) {
      [[16, 20, COL.green], [44, 20, COL.green], [16, 60, COL.green], [44, 60, COL.green], [30, 40, COL.red]].forEach(function (p) {
        out.push(bamAt(p[0], p[1], 22, w, p[2]));
      });
    } else if (n === 6) { [14, 30, 46].forEach(function (x) { out.push(bamAt(x, 22, 24, w, COL.green), bamAt(x, 58, 24, w, COL.blue)); }); }
    else if (n === 7) {
      out.push(bamAt(30, 14, 16, w, COL.red));
      [14, 30, 46].forEach(function (x) { out.push(bamAt(x, 40, 18, w, COL.green), bamAt(x, 66, 18, w, COL.blue)); });
    } else if (n === 8) { [12, 24, 36, 48].forEach(function (x) { out.push(bamAt(x, 22, 24, 4.6, COL.green), bamAt(x, 58, 24, 4.6, COL.blue)); }); }
    else if (n === 9) {
      [14, 40, 66].forEach(function (y, ri) {
        [15, 30, 45].forEach(function (x) { out.push(bamAt(x, y, 18, w, [COL.green, COL.red, COL.blue][ri])); });
      });
    }
    return svgWrap(out.join(''));
  }

  // ---- 바람패 · 삼원패 · 화패 · 계절패 ----
  function windFace(ch) {
    return svgWrap(
      '<rect x="7" y="7" width="46" height="66" rx="7" fill="none" stroke="' + COL.ink + '" stroke-width="2" opacity=".28"/>' +
      svgText(30, 59, 44, COL.ink, ch)
    );
  }
  function whiteDragonFace() {
    return svgWrap(
      '<rect x="12" y="12" width="36" height="56" rx="5" fill="none" stroke="' + COL.blue + '" stroke-width="4.6"/>' +
      svgText(30, 51, 25, COL.blue, '白')
    );
  }
  function flowerFace(ko, ch, col) {
    return svgWrap(
      '<circle cx="30" cy="43" r="23" fill="' + col + '" opacity=".10"/>' +
      '<circle cx="30" cy="43" r="23" fill="none" stroke="' + col + '" stroke-width="2.2" opacity=".55"/>' +
      svgText(30, 30, 11, col, ko) + svgText(30, 60, 27, col, ch)
    );
  }
  function seasonFace(ko, ch, col) {
    return svgWrap(
      '<rect x="8" y="20" width="44" height="46" rx="8" fill="' + col + '" opacity=".10"/>' +
      '<rect x="8" y="20" width="44" height="46" rx="8" fill="none" stroke="' + col + '" stroke-width="2.2" opacity=".55"/>' +
      svgText(30, 33, ko.length > 1 ? 9.5 : 11, col, ko) + svgText(30, 61, 26, col, ch)
    );
  }

  // ---- 패 종류 목록 (42종) ----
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
    addKind('dragon-red', 'dragon', '홍삼(中)', svgWrap(svgText(30, 60, 46, COL.red, '中')));
    addKind('dragon-green', 'dragon', '녹삼(發)', svgWrap(svgText(30, 60, 44, COL.green, '發')));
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

  function matches(a, b) {
    if (!a || !b) return false;
    if (a.id === b.id) return true;
    if (a.group === 'flower' && b.group === 'flower') return true;
    if (a.group === 'season' && b.group === 'season') return true;
    return false;
  }

  // -----------------------------------------------------------------------
  // 2) 클래식 레이아웃 (반 타일 단위 좌표 · 각 패는 [x, x+2) × [y, y+2) 차지)
  //    Run = [층(z), y, 시작 x, 장수] — 모두 144패
  // -----------------------------------------------------------------------
  var LAYOUTS = {
    turtle: {
      id: 'turtle', name: '거북이', en: 'Turtle',
      desc: '전통 144패 거북이 판 — 아래 87패 위에 6×6, 4×4, 2×2 탑과 꼭대기 1패',
      runs: [
        [0, 0, 2, 12], [0, 2, 6, 8], [0, 4, 4, 10], [0, 6, 2, 12],
        [0, 8, 2, 12], [0, 10, 4, 10], [0, 12, 6, 8], [0, 14, 2, 12],
        [0, 7, 0, 1], [0, 7, 26, 2],
        [1, 2, 8, 6], [1, 4, 8, 6], [1, 6, 8, 6], [1, 8, 8, 6], [1, 10, 8, 6], [1, 12, 8, 6],
        [2, 4, 10, 4], [2, 6, 10, 4], [2, 8, 10, 4], [2, 10, 10, 4],
        [3, 6, 12, 2], [3, 8, 12, 2],
        [4, 7, 13, 1]
      ]
    },
    fortress: {
      id: 'fortress', name: '성', en: 'Fortress',
      desc: '12×8 아래층(96패) 위에 8×6 성벽(48패)이 올라간 단정한 성 모양',
      runs: [
        [0, 0, 0, 12], [0, 2, 0, 12], [0, 4, 0, 12], [0, 6, 0, 12],
        [0, 8, 0, 12], [0, 10, 0, 12], [0, 12, 0, 12], [0, 14, 0, 12],
        [1, 2, 4, 8], [1, 4, 4, 8], [1, 6, 4, 8], [1, 8, 4, 8], [1, 10, 4, 8], [1, 12, 4, 8]
      ]
    },
    pyramid: {
      id: 'pyramid', name: '피라미드', en: 'Pyramid',
      desc: '9×8, 7×6, 5×4, 3×2 계단 위에 반 칸 어긋난 2×2 꼭대기 — 5층 피라미드',
      runs: [
        [0, 0, 0, 9], [0, 2, 0, 9], [0, 4, 0, 9], [0, 6, 0, 9], [0, 8, 0, 9], [0, 10, 0, 9], [0, 12, 0, 9], [0, 14, 0, 9],
        [1, 2, 2, 7], [1, 4, 2, 7], [1, 6, 2, 7], [1, 8, 2, 7], [1, 10, 2, 7], [1, 12, 2, 7],
        [2, 4, 4, 5], [2, 6, 4, 5], [2, 8, 4, 5], [2, 10, 4, 5],
        [3, 6, 6, 3], [3, 8, 6, 3],
        [4, 6, 7, 2], [4, 8, 7, 2]
      ]
    }
  };
  var LAYOUT_IDS = ['turtle', 'fortress', 'pyramid'];

  // 레이아웃별 좌표·인접 관계 계산 (캐시)
  var layoutCache = {};
  function getLayout(id) {
    if (layoutCache[id]) return layoutCache[id];
    var def = LAYOUTS[id];
    var slots = [];
    def.runs.forEach(function (r) {
      var z = r[0], y = r[1], x = r[2], n = r[3];
      for (var k = 0; k < n; k++) slots.push({ x: x + k * 2, y: y, z: z });
    });
    var n = slots.length;
    var above = [], left = [], right = [];
    var maxX = 0, maxY = 0, zmax = 0;
    for (var i = 0; i < n; i++) { above.push([]); left.push([]); right.push([]); }
    for (var a = 0; a < n; a++) {
      var A = slots[a];
      if (A.x + 2 > maxX) maxX = A.x + 2;
      if (A.y + 2 > maxY) maxY = A.y + 2;
      if (A.z > zmax) zmax = A.z;
      for (var b = 0; b < n; b++) {
        if (a === b) continue;
        var B = slots[b];
        if (B.z > A.z && Math.abs(B.x - A.x) < 2 && Math.abs(B.y - A.y) < 2) above[a].push(b);
        else if (B.z === A.z && Math.abs(B.y - A.y) < 2) {
          if (B.x === A.x - 2) left[a].push(b);
          else if (B.x === A.x + 2) right[a].push(b);
        }
      }
    }
    var data = { id: id, def: def, slots: slots, above: above, left: left, right: right, cols: maxX / 2, rows: maxY / 2, zmax: zmax };
    layoutCache[id] = data;
    return data;
  }

  // -----------------------------------------------------------------------
  // 3) 규칙 — 열린 패 판정 · 역산 풀이(해법 순서 찾기)
  // -----------------------------------------------------------------------
  function isFreeIn(i, present, lay) {
    if (!present[i]) return false;
    var k, ab = lay.above[i];
    for (k = 0; k < ab.length; k++) if (present[ab[k]]) return false; // 위에 덮인 패
    var L = lay.left[i], R = lay.right[i], anyL = false, anyR = false;
    for (k = 0; k < L.length; k++) if (present[L[k]]) { anyL = true; break; }
    if (!anyL) return true; // 왼쪽이 열림
    for (k = 0; k < R.length; k++) if (present[R[k]]) { anyR = true; break; }
    return !anyR; // 왼쪽이 막혔으면 오른쪽이 열려 있어야 함
  }

  // 풀 수 있는 제거 순서 찾기(역산 생성의 핵심).
  // 비어 있지 않은 모든 패를 "짝 종류를 아직 정하지 않은 패"로 보고,
  // 실제로 제거 가능한 두 패(열린 패 두 장)를 무작위 순서로 하나씩 비워 나간다.
  // 찾은 제거 순서를 그대로 실행하면 반드시 144패가 모두 비워진다 → 그 순서에 맞춰
  // 패 종류를 배정하면 100% 풀리는 배치가 된다. 막히면 백트래킹으로 다른 수를 시도한다.
  function findRemovalOrder(present0, lay, rng, budget) {
    var n = present0.length;
    var present = present0.slice();
    var order = [];
    var nodes = 0;
    var remaining0 = 0, i;
    for (i = 0; i < n; i++) if (present[i]) remaining0++;

    function dfs(remaining) {
      if (remaining === 0) return true;
      if (++nodes > budget) return false;
      var free = [];
      for (var t = 0; t < n; t++) if (present[t] && isFreeIn(t, present, lay)) free.push(t);
      if (free.length < 2) return false;
      var pairs = [];
      for (var a = 0; a < free.length; a++)
        for (var b = a + 1; b < free.length; b++) pairs.push([free[a], free[b]]);
      for (var p = pairs.length - 1; p > 0; p--) { // Fisher-Yates (시드 rng)
        var q = Math.floor(rng() * (p + 1));
        var tmp = pairs[p]; pairs[p] = pairs[q]; pairs[q] = tmp;
      }
      for (var idx = 0; idx < pairs.length; idx++) {
        var i1 = pairs[idx][0], i2 = pairs[idx][1];
        present[i1] = false; present[i2] = false;
        order.push([i1, i2]);
        if (dfs(remaining - 2)) return true;
        order.pop();
        present[i1] = true; present[i2] = true;
        if (nodes > budget) return false;
      }
      return false;
    }
    return dfs(remaining0) ? order : null;
  }

  // 72쌍의 패 종류 목록: 34종 × 2쌍(4장) + 화패 2쌍 + 계절패 2쌍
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
    MD.shuffle(flowers, rng);
    MD.shuffle(seasons, rng);
    for (var fi = 0; fi + 1 < flowers.length; fi += 2) pairs.push([flowers[fi], flowers[fi + 1]]);
    for (var si = 0; si + 1 < seasons.length; si += 2) pairs.push([seasons[si], seasons[si + 1]]);
    return MD.shuffle(pairs, rng);
  }

  function seedBase(seed, layoutId) {
    return ((Math.imul(seed, 2654435761) >>> 0) ^ MD.hashStr('mahjong:' + layoutId)) >>> 0;
  }
  // 시드 + 레이아웃 → 풀리는 배치 (같은 시드·레이아웃이면 항상 같은 패 배치)
  function generateBoard(seed, layoutId) {
    var lay = getLayout(layoutId);
    var n = lay.slots.length;
    var all = new Array(n);
    for (var i = 0; i < n; i++) all[i] = true;
    var base = seedBase(seed, layoutId);
    var order = null, rng = null;
    for (var attempt = 0; attempt < 80 && !order; attempt++) {
      rng = MD.mulberry32((base + Math.imul(attempt, 1013904223)) >>> 0);
      order = findRemovalOrder(all, lay, rng, 4000);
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
  // 4) DOM · 상태
  // -----------------------------------------------------------------------
  var board = document.getElementById('mjBoard');
  var scrollEl = document.getElementById('mjScroll');
  var overlay = document.getElementById('overlay');
  var elMsg = document.getElementById('status-msg');
  var elLive = document.getElementById('stat-live');
  var elGame = document.getElementById('stat-game');
  var elLayout = document.getElementById('stat-layout');
  var elLeft = document.getElementById('stat-left');
  var elPairs = document.getElementById('stat-pairs');
  var elTime = document.getElementById('stat-time');
  var elWins = document.getElementById('stat-wins');
  var seedInput = document.getElementById('seed-input');
  var reviewCta = document.getElementById('reviewCta');
  var btnReview = document.getElementById('btn-review');

  var state = null;
  var history = [];
  var SAVE_KEY = 'mahjong:save';
  var tileEls = [];
  var popTimers = {};
  var tickTimer = null;

  var savedLayout = MD.get('mahjong:layout', null);
  var layoutPref = LAYOUTS[savedLayout] ? savedLayout : 'turtle';
  var hlPref = MD.get('mahjong:hl', null);
  var hlOn = (hlPref === null) ? true : !!hlPref;
  var samePref = MD.get('mahjong:same', null);
  var sameOn = (samePref === null) ? true : !!samePref;

  function getElapsed() { return state ? state.elapsed + (state._t0 ? (Date.now() - state._t0) / 1000 : 0) : 0; }
  function startTimer() { if (state && !state._t0 && !state.won) state._t0 = Date.now(); }
  function stopTimer() { if (state) { state.elapsed = getElapsed(); state._t0 = null; } }
  function setMsg(t) { if (elMsg) elMsg.textContent = t; }

  function setDefaultMsg() {
    if (!state) return;
    setMsg('열린 패 두 장을 골라 같은 패를 맞추세요. 밝게 빛나는 패가 지금 고를 수 있는 열린 패입니다.');
  }

  // ---------- 새 판 ----------
  function deal(seed, isDaily, layoutId, dKey) {
    if (MD.isReviewOpen && MD.isReviewOpen()) MD.closeReview();
    MD.stopCelebrate();
    if (MD.cancelHintFlow) MD.cancelHintFlow();
    var lid = LAYOUTS[layoutId] ? layoutId : layoutPref;
    layoutPref = lid;
    var lay = getLayout(lid);
    var gen = generateBoard(seed, lid);
    if (!gen) { MD.toast('패 배치를 만들지 못했습니다. 새 게임을 눌러 주세요.'); return; }
    if (state && state.moves > 0 && !state.won) MD.resetStreak('mahjong');
    var n = lay.slots.length;
    state = {
      seed: seed, daily: !!isDaily, dailyKey: isDaily ? (dKey || MD.dateKey()) : null, layout: lid,
      lay: lay, slots: lay.slots,
      kinds: gen.kinds, initialKinds: gen.kinds.slice(), present: new Array(n),
      solution: gen.solution.slice(),
      remaining: n, moves: 0, elapsed: 0, _t0: null, won: false,
      selected: null, hint: null, freeFlags: new Array(n), pairs: [],
      started: false
    };
    for (var i = 0; i < n; i++) state.present[i] = true;
    history = [];
    if (reviewCta) reviewCta.hidden = true;
    clearPopTimers();
    MD.clearEnded();
    MD.hideOverlay(overlay);
    buildBoard();
    MD.sound('deal');
    setDefaultMsg();
    stats();
    syncButtons();
    if (seedInput) seedInput.value = String(seed);
    clearSave(); // 새 판 시작 — 이전 판의 자동 저장을 지웁니다(중단 상태는 다음 매치부터 다시 저장).
  }

  // ---------- 장면 저장 · 이어하기 ----------
  function sceneState() {
    if (!state) return null;
    return {
      v: 1, seed: state.seed, daily: !!state.daily, dailyKey: state.dailyKey || null, layout: state.layout,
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
    var label = (state.daily ? MD.dailyTag(state.dailyKey) + ' #' : '게임 #') + state.seed + ' · ' + LAYOUTS[state.layout].name;
    return { title: '마작 솔리테어', note: label + ' · ' + state.remaining + '패 남음 · ' + state.moves + '매치 · ' + MD.fmtTime(getElapsed()), state: serializeSave() };
  }
  // 진행 상태를 localStorage(md:mahjong:save)에 자동 저장 (+ 홈 '하던 게임 이어하기' 진행 정보)
  function persistSave() {
    if (MD.tutorial && MD.tutorial.active()) return; // 배우기 중에는 자동 저장을 건드리지 않습니다(격리)
    if (!state) return;
    if (state.won) { clearSave(); return; }
    if (state.moves < 1) { clearSave(); return; } // 아직 한 번도 맞추지 않은 판(되돌리기로 0수로 돌아온 경우 포함)은 저장하지 않습니다.
    try { window.localStorage.setItem('md:' + SAVE_KEY, JSON.stringify(serializeSave())); } catch (e) { /* 저장 불가 환경 무시 */ }
    var pi = progressInfo();
    if (pi) MD.saveProgressNow('mahjong', pi); else MD.clearProgress('mahjong');
  }
  function clearSave() {
    try { window.localStorage.removeItem('md:' + SAVE_KEY); } catch (e) { /* noop */ }
    MD.clearProgress('mahjong');
  }
  function restoreFromObject(o) {
    if (!o || typeof o !== 'object' || !LAYOUTS[o.layout] || !Array.isArray(o.kinds) || !Array.isArray(o.present)) return false;
    deal(o.seed >>> 0, !!o.daily, o.layout, o.dailyKey || null);
    var n = state.slots.length;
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
    for (var i = 0; i < n; i++) {
      var el = tileEls[i];
      if (!el) continue;
      setFace(i);
      restoreTile(i);
      if (!state.present[i]) {
        el.classList.remove('free', 'locked', 'sel', 'same', 'hint');
        el.classList.add('mj-gone');
      } else {
        el.classList.remove('mj-gone');
      }
    }
    if (reviewCta) reviewCta.hidden = state.remaining > 0 && state.pairs.length > 0;
    MD.clearEnded(); MD.hideOverlay(overlay);
    refresh();
    if (seedInput) seedInput.value = String(state.seed);
    persistSave();
    return true;
  }

  function clearPopTimers() {
    for (var k in popTimers) { if (Object.prototype.hasOwnProperty.call(popTimers, k) && popTimers[k]) clearTimeout(popTimers[k]); }
    popTimers = {};
  }

  function tileLabel(i, free) {
    return KIND_BY_ID[state.kinds[i]].name + ' 패 · ' + (free ? '열림' : '막힘');
  }

  // ---------- 패판 DOM ----------
  function buildBoard() {
    if (!board) return;
    board.innerHTML = '';
    tileEls = [];
    var n = state.slots.length;
    var frag = document.createDocumentFragment();
    for (var i = 0; i < n; i++) {
      var s = state.slots[i];
      var el = document.createElement('button');
      el.type = 'button';
      el.className = 'mj-tile';
      el.dataset.i = String(i);
      el.dataset.z = String(s.z);
      el.dataset.kind = state.kinds[i];
      el.style.zIndex = String(s.z * 1000 + s.y * 4 + s.x + 10);
      var face = document.createElement('span');
      face.className = 'mj-face';
      face.innerHTML = KIND_BY_ID[state.kinds[i]].face;
      el.appendChild(face);
      tileEls.push(el);
      frag.appendChild(el);
    }
    board.appendChild(frag);
    board.dataset.layout = state.layout;
    board.dataset.count = String(n);
    board.dataset.cols = String(state.lay.cols);
    board.dataset.rows = String(state.lay.rows);
    board.dataset.zmax = String(state.lay.zmax);
    board.classList.toggle('hl', hlOn);
    layout();
    refresh();
  }

  function setFace(i) {
    var el = tileEls[i];
    if (!el) return;
    var face = el.querySelector('.mj-face');
    if (face) face.innerHTML = KIND_BY_ID[state.kinds[i]].face;
    el.dataset.kind = state.kinds[i];
  }

  // 반응형 타일 크기·좌표 계산
  function layout() {
    if (!state || !board) return;
    var avail = scrollEl ? scrollEl.clientWidth : 360;
    if (!avail) avail = 360;
    var mobile = (window.innerWidth || 1024) <= 720;
    var lay = state.lay;
    var cols = lay.cols, rows = lay.rows, zmax = lay.zmax;
    var pad = mobile ? 4 : 10;
    var ratio = 1.32;
    var bevelFactor = 0.085;
    var fitW = Math.floor((avail - pad * 2) / (cols + zmax * bevelFactor + 0.03));
    var maxTw = mobile ? 40 : ((MD.bigBoardOn && MD.bigBoardOn()) ? 66 : 58);
    var land = MD.landscapeCompact && MD.landscapeCompact();
    var availH = land ? Math.max(120, ((scrollEl && scrollEl.clientHeight) || window.innerHeight || 800) - 30)
      : ((window.innerHeight || 800) - 285);
    var fitH = Math.floor(availH / (rows * ratio + zmax * bevelFactor));
    fitH = Math.max(20, fitH);
    var tw = Math.max(15, Math.min(maxTw, fitW, fitH));
    var th = Math.round(tw * ratio);
    var bevel = Math.max(1, Math.round(tw * bevelFactor));
    var off = pad + zmax * bevel;
    var W = Math.round(off + cols * tw + pad);
    var H = Math.round(off + rows * th + pad);
    board.style.setProperty('--tw', tw + 'px');
    board.style.setProperty('--th', th + 'px');
    board.style.setProperty('--b', bevel + 'px');
    board.style.width = W + 'px';
    board.style.height = H + 'px';
    board.dataset.tw = String(tw);
    board.dataset.th = String(th);
    for (var k = 0; k < state.slots.length; k++) {
      var sl = state.slots[k], el = tileEls[k];
      if (!el) continue;
      el.style.left = (off + (sl.x / 2) * tw - sl.z * bevel) + 'px';
      el.style.top = (off + (sl.y / 2) * th - sl.z * bevel) + 'px';
    }
    state.tw = tw; state.th = th;
  }

  // ---------- 상태 → 화면 동기화 ----------
  function refresh() {
    if (!state) return;
    var n = state.slots.length;
    var present = state.present, lay = state.lay;
    var freeFlags = new Array(n);
    var freeList = [];
    var i;
    for (i = 0; i < n; i++) {
      if (!present[i]) { freeFlags[i] = false; continue; }
      var f = isFreeIn(i, present, lay);
      freeFlags[i] = f;
      if (f) freeList.push(i);
    }
    // 가능한 쌍
    var pairs = [];
    for (var a = 0; a < freeList.length; a++) {
      var ia = freeList[a], ka = KIND_BY_ID[state.kinds[ia]];
      for (var b = a + 1; b < freeList.length; b++) {
        var ib = freeList[b];
        if (matches(ka, KIND_BY_ID[state.kinds[ib]])) pairs.push([ia, ib]);
      }
    }
    state.freeFlags = freeFlags;
    state.pairs = pairs;

    // 선택한 패와 같은 짝(열린 패) 표시
    var sameSet = {};
    var sel = state.selected;
    if (sel != null && sameOn) {
      for (var p = 0; p < pairs.length; p++) {
        if (pairs[p][0] === sel) sameSet[pairs[p][1]] = true;
        else if (pairs[p][1] === sel) sameSet[pairs[p][0]] = true;
      }
    }
    state.sameSet = sameSet;

    for (i = 0; i < n; i++) {
      var el = tileEls[i];
      if (!el || !present[i]) continue;
      el.classList.toggle('free', !!freeFlags[i]);
      el.classList.toggle('locked', !freeFlags[i]);
      el.classList.toggle('sel', sel === i);
      el.classList.toggle('same', !!sameSet[i]);
      el.classList.toggle('hint', !!state.hint && (state.hint[0] === i || state.hint[1] === i));
      el.dataset.free = freeFlags[i] ? '1' : '0';
      el.setAttribute('aria-pressed', sel === i ? 'true' : 'false');
      el.setAttribute('aria-label', tileLabel(i, freeFlags[i]));
    }
    stats();
  }

  function stats() {
    if (!state) return;
    if (elGame) elGame.textContent = state.daily ? MD.dailyTag(state.dailyKey) + ' #' + state.seed : '게임 #' + state.seed;
    if (elLayout) elLayout.textContent = LAYOUTS[state.layout].name + ' · ' + state.remaining + '패';
    if (elLeft) elLeft.textContent = String(state.remaining);
    if (elPairs) elPairs.textContent = String(state.pairs.length);
    if (elTime) elTime.textContent = MD.fmtTime(getElapsed());
    if (elLive) elLive.textContent = '남은 패 ' + state.remaining + '장 · 가능한 쌍 ' + state.pairs.length + '쌍';
    if (elWins) {
      var st = MD.getStats().mahjong;
      elWins.textContent = (st.wins || 0) + '승 · 연승 ' + (st.streak || 0);
    }
  }

  function syncButtons() {
    LAYOUT_IDS.forEach(function (id) {
      var b = document.getElementById('btn-lay-' + id);
      if (b) b.setAttribute('aria-pressed', state && state.layout === id ? 'true' : 'false');
    });
    var hl = document.getElementById('btn-hl');
    if (hl) { hl.setAttribute('aria-pressed', hlOn ? 'true' : 'false'); hl.classList.toggle('on', hlOn); }
    var sm = document.getElementById('btn-same');
    if (sm) { sm.setAttribute('aria-pressed', sameOn ? 'true' : 'false'); sm.classList.toggle('on', sameOn); }
    if (board) board.classList.toggle('hl', hlOn);
  }

  // ---------- 제거 · 되돌리기 ----------
  function popTile(i) {
    var el = tileEls[i];
    if (!el) return;
    if (popTimers[i]) clearTimeout(popTimers[i]);
    el.classList.remove('free', 'locked', 'sel', 'same', 'hint', 'mj-gone', 'mj-shake');
    el.classList.add('mj-pop');
    popTimers[i] = setTimeout(function () {
      popTimers[i] = null;
      if (state && !state.present[i]) { el.classList.remove('mj-pop'); el.classList.add('mj-gone'); }
    }, 300);
  }

  function restoreTile(i) {
    var el = tileEls[i];
    if (!el) return;
    if (popTimers[i]) { clearTimeout(popTimers[i]); popTimers[i] = null; }
    el.classList.remove('mj-pop', 'mj-gone', 'mj-shake');
  }

  function removePair(a, b) {
    startTimer();
    history.push({ type: 'pair', a: a, b: b });
    state.present[a] = false;
    state.present[b] = false;
    state.remaining -= 2;
    state.moves++;
    state.selected = null;
    state.hint = null;
    MD.cancelHintFlow && MD.cancelHintFlow();
    popTile(a); popTile(b);
    MD.sound('match');
    refresh();
    persistSave();
    // 연속 제거 콤보(2026-12-24e): 2.4초 안에 연달아 짝을 맞추면 2콤보·3콤보… 음정 상승 + 플로팅 배지
    var chain = (MD.nextChain && state.remaining > 0) ? MD.nextChain('mahjong-combo', 2400) : 1;
    if (chain >= 2 && MD.comboFx) {
      var ctr = MD.centerOfEl ? MD.centerOfEl(tileEls[a] || tileEls[b]) : null;
      MD.comboFx({ chain: chain, x: ctr && ctr.x, y: ctr && ctr.y, text: chain + '콤보!' });
    }
    if (state.remaining === 0) { win(); return; }
    if (state.pairs.length === 0) {
      setMsg('아깝다! 막혔습니다 — 💡 힌트로 확인하거나 🔀 섞기로 남은 패를 다시 풀 수 있는 배치로 바꿔 보세요.');
      MD.toast('아깝다! 가능한 쌍이 없습니다 — 🔀 섞기 또는 ↶ 되돌리기로 다시 도전해 보세요.');
      if (reviewCta) reviewCta.hidden = false;
    } else {
      if (reviewCta) reviewCta.hidden = true;
      setMsg('짝을 맞췄습니다 — 남은 패 ' + state.remaining + '장 · 가능한 쌍 ' + state.pairs.length + '쌍.');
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

  // ---------- 힌트 (단계별 전략 힌트) ----------
  function showHint() {
    if (!state || state.won) return;
    if (MD.hintBlocked && MD.hintBlocked()) { MD.toast('무힌트 챌린지 중에는 힌트를 쓸 수 없어요 — 챌린지를 끄면 다시 사용할 수 있어요.'); return; }
    state.hintUsed = true;
    if (!state.pairs.length) {
      MD.sound('invalid');
      var noMsg = '지금 바로 맞출 수 있는 쌍이 없어요 — 🔀 섞기로 남은 패를 다시 배치해 보세요.';
      setMsg(noMsg);
      MD.hintFlow({
        where: '남은 패를 둘러보세요 — 지금은 열린 패 중에 짝이 되는 두 장이 없어요.',
        why: noMsg,
        answer: '🔀 섞기로 남은 패를 다시 배치해 보세요.'
      });
      MD.toast('가능한 쌍이 없습니다 — 🔀 섞기를 사용해 보세요.');
      return;
    }
    var best = state.pairs[0], bestScore = -1e9;
    for (var p = 0; p < state.pairs.length; p++) {
      var a = state.pairs[p][0], b = state.pairs[p][1];
      // 위층 패를 우선 추천
      var sc = (state.slots[a].z + state.slots[b].z) * 10 + (state.slots[a].y + state.slots[b].y) * 0.01;
      if (sc > bestScore) { bestScore = sc; best = state.pairs[p]; }
    }
    state.hint = [best[0], best[1]];
    state.selected = null;
    MD.sound('select');
    var ka = KIND_BY_ID[state.kinds[best[0]]], kb = KIND_BY_ID[state.kinds[best[1]]];
    var what = ka.id === kb.id ? ka.name + ' 두 패' : ka.name + ' · ' + kb.name + ' (같은 무리)';
    var reason = '윗층을 누르고 있거나 좌우가 열려 다음 패들을 풀어주는 우선 패예요.';
    var where = '반짝이는 두 패(' + what + ')를 보세요.';
    var answer = '두 패를 차례로 눌러 제거하세요.';
    setMsg('힌트 1단계 · ' + where);
    MD.hintFlow({
      where: where, why: reason, answer: answer,
      onStep: function (step) {
        if (!state || state.won) return;
        state.hint = [best[0], best[1]]; refresh();
        if (step === 0) setMsg('힌트 1단계 · ' + where);
        else if (step === 1) setMsg('힌트 2단계 · ' + what + ' 제거가 우선 — ' + reason);
        else setMsg('힌트 3단계 · ' + answer + ' (' + what + ')');
      },
      onClose: function () { if (state && !state.won) { state.hint = null; refresh(); } }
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
    var base = (seedBase(state.seed, state.layout) + Math.imul(state.moves + 1, 2246822519)) >>> 0;
    var order = null, rng = null;
    for (var att = 0; att < 80 && !order; att++) {
      rng = MD.mulberry32((base + Math.imul(att, 1013904223)) >>> 0);
      order = findRemovalOrder(present, state.lay, rng, 4000);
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
    for (var i = 0; i < kinds.length; i++) if (present[i]) setFace(i);
    MD.sound('deal');
    refresh();
    persistSave();
    if (reviewCta) reviewCta.hidden = true;
    setMsg('남은 패 ' + state.remaining + '장을 다시 섞었습니다 — 풀 수 있는 배치로 재구성했습니다.');
  }

  // ---------- 🔍 한 판 되짚기 (복기) — 수순 타임라인 · 고립된 죽은 짝 ----------
  var reviewView = null;
  function groupKeyOf(kindId) {
    var k = KIND_BY_ID[kindId];
    return (k.group === 'flower' || k.group === 'season') ? k.group : kindId;
  }
  function groupLabelOf(g) {
    if (g === 'flower') return '화패';
    if (g === 'season') return '계절패';
    return KIND_BY_ID[g] ? KIND_BY_ID[g].name : g;
  }
  function pairsForSnap(present, kinds, lay) {
    var n = present.length, freeList = [], i;
    for (i = 0; i < n; i++) if (present[i] && isFreeIn(i, present, lay)) freeList.push(i);
    var out = [];
    for (var a = 0; a < freeList.length; a++) {
      var ka = KIND_BY_ID[kinds[freeList[a]]];
      for (var b = a + 1; b < freeList.length; b++) {
        if (matches(ka, KIND_BY_ID[kinds[freeList[b]]])) out.push([freeList[a], freeList[b]]);
      }
    }
    return out;
  }
  function buildReviewSnaps() {
    var n = state.slots.length, i, h;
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
  // 지금 막힌 상태의 ‘죽은 짝’과 그 패를 막고 있는 패를 찾는다
  function analyzeDeadGroup() {
    var n = state.slots.length, present = state.present, lay = state.lay, i;
    var groups = {};
    for (i = 0; i < n; i++) if (present[i]) {
      var g = groupKeyOf(state.kinds[i]);
      (groups[g] || (groups[g] = [])).push(i);
    }
    var keys = Object.keys(groups);
    if (!keys.length) return null;
    keys.sort(function (a, b) {
      var ca = groups[a].length, cb = groups[b].length;
      if ((ca === 2) !== (cb === 2)) return ca === 2 ? -1 : 1;
      var za = Math.max.apply(null, groups[a].map(function (x) { return lay.slots[x].z; }));
      var zb = Math.max.apply(null, groups[b].map(function (x) { return lay.slots[x].z; }));
      return zb - za;
    });
    var g = keys[0], tiles = groups[g];
    var blockers = [], coveredPair = false;
    for (var a = 0; a < tiles.length && a < 2; a++) {
      var t = tiles[a], k;
      for (k = 0; k < lay.above[t].length; k++) if (present[lay.above[t][k]]) blockers.push(lay.above[t][k]);
      if (tiles.length === 2) {
        var other = tiles[1 - a];
        if (lay.above[t].indexOf(other) !== -1 || lay.above[other].indexOf(t) !== -1) coveredPair = true;
      }
      if (!isFreeIn(t, present, lay)) {
        var L = [], R = [];
        for (k = 0; k < lay.left[t].length; k++) if (present[lay.left[t][k]]) L.push(lay.left[t][k]);
        for (k = 0; k < lay.right[t].length; k++) if (present[lay.right[t][k]]) R.push(lay.right[t][k]);
        if (L.length && R.length) { blockers.push(L[0]); blockers.push(R[0]); }
      }
    }
    var seen = {}, uniq = [];
    for (i = 0; i < blockers.length; i++) {
      var b = blockers[i];
      if (!seen[b] && tiles.indexOf(b) === -1) { seen[b] = 1; uniq.push(b); }
    }
    var blockerNames = [];
    for (i = 0; i < uniq.length && blockerNames.length < 3; i++) { var bn0 = KIND_BY_ID[state.kinds[uniq[i]]].name; if (blockerNames.indexOf(bn0) === -1) blockerNames.push(bn0); }
    return { group: g, name: groupLabelOf(g), tiles: tiles, coveredPair: coveredPair, blockerNames: blockerNames };
  }
  function paintFaceKind(i, kindId) {
    var el = tileEls[i];
    if (!el || el.dataset.kind === kindId) return;
    var face = el.querySelector('.mj-face');
    if (face) face.innerHTML = KIND_BY_ID[kindId].face;
    el.dataset.kind = kindId;
  }
  function renderReviewMahjong(step) {
    var rv = reviewView;
    if (!rv) return '';
    var snap = rv.snaps[step], n = state.slots.length, i;
    for (i = 0; i < n; i++) {
      var el = tileEls[i];
      if (!el) continue;
      el.classList.remove('rev-step', 'rev-blunder', 'rev-dead', 'sel', 'same', 'hint', 'free', 'locked', 'mj-pop');
      if (!snap.present[i]) { el.classList.add('mj-gone'); continue; }
      el.classList.remove('mj-gone');
      paintFaceKind(i, snap.kinds[i]);
      var free = isFreeIn(i, snap.present, state.lay);
      el.classList.add(free ? 'free' : 'locked');
      el.dataset.free = free ? '1' : '0';
      el.setAttribute('aria-label', KIND_BY_ID[snap.kinds[i]].name + ' 패 · 복기');
    }
    var mv = snap.move;
    if (mv && mv.type === 'pair') {
      // 이 수에서 지운 두 패는 방금 제거된 상태로 보이게 남겨 둔다(복기용 표시)
      if (tileEls[mv.a]) { tileEls[mv.a].classList.remove('mj-gone', 'free', 'locked'); tileEls[mv.a].classList.add('rev-step'); }
      if (tileEls[mv.b]) { tileEls[mv.b].classList.remove('mj-gone', 'free', 'locked'); tileEls[mv.b].classList.add('rev-step'); }
      if (step === rv.culprit && rv.dead) {
        if (tileEls[mv.a]) tileEls[mv.a].classList.add('rev-blunder');
        if (tileEls[mv.b]) tileEls[mv.b].classList.add('rev-blunder');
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
    if (mv.type === 'shuffle') return step + '번째 수: 남은 패 ' + left + '장을 다시 섞었어요 — 이 배치에서 가능한 쌍 ' + snap.pairsN + '쌍.';
    var nameA = KIND_BY_ID[snap.kinds[mv.a]].name, nameB = KIND_BY_ID[snap.kinds[mv.b]].name;
    var what = nameA === nameB ? nameA + ' 두 장' : nameA + ' · ' + nameB;
    var note = step + '번째 수: ' + what + ' 제거 — 남은 패 ' + left + '장, 가능한 쌍 ' + snap.pairsN + '쌍.';
    if (step === rv.culprit && rv.dead) {
      note += ' ⚠ 이 수에서 ' + rv.dead.name + ' 두 장을 먼저 없애 남은 ' + rv.dead.name + ' 두 장이 고립됐어요.';
      if (rv.dead.coveredPair) note += ' 남은 두 장은 위아래로 겹쳐 서로를 꺼낼 수 없는 죽은 짝이에요.';
      else if (rv.dead.blockerNames.length) note += ' 남은 두 장은 ' + rv.dead.blockerNames.join('·') + ' 패에 막혀 있어요. 그때 다른 패를 먼저 비웠어야 해요.';
    } else if (step === rv.total && rv.dead) {
      note += ' ⚠ 막힘 — 남은 ' + rv.dead.name + ' 두 장은 이제 맞출 수 없는 죽은 짝이에요.';
    } else if (step === rv.total && state.won) {
      note += ' 🏆 144패를 모두 정리했습니다!';
    } else if (snap.pairsN === 0 && left > 0) {
      note += ' 이 시점에 가능한 쌍이 0쌍이에요.';
    }
    return note;
  }
  function closeReviewMahjong() {
    reviewView = null;
    if (!state) return;
    var n = state.slots.length, i;
    for (i = 0; i < n; i++) {
      var el = tileEls[i];
      if (!el) continue;
      el.classList.remove('rev-step', 'rev-blunder', 'rev-dead', 'free', 'locked', 'sel', 'same', 'hint', 'mj-pop');
      if (!state.present[i]) { el.classList.add('mj-gone'); continue; }
      el.classList.remove('mj-gone');
      paintFaceKind(i, state.kinds[i]);
    }
    refresh();
    if (state.won) MD.showEndBanner();
  }
  function openReviewMahjong() {
    if (!state || !history.length) { MD.toast('되짚어 볼 수 있는 수가 아직 없어요.'); return; }
    clearPopTimers();
    MD.hideOverlay(overlay);
    MD.hideEndBanner();
    var snaps = buildReviewSnaps();
    var total = snaps.length - 1, q;
    var isStuck = !state.won && state.remaining > 0 && state.pairs.length === 0;
    var dead = isStuck ? analyzeDeadGroup() : null;
    var culprit = -1, s;
    if (dead) {
      for (s = total; s >= 1; s--) {
        var mv = snaps[s].move;
        if (mv && mv.type === 'pair' && groupKeyOf(snaps[s - 1].kinds[mv.a]) === dead.group) { culprit = s; break; }
      }
      if (culprit < 0) culprit = total;
    }
    for (q = 0; q <= total; q++) snaps[q].pairsN = pairsForSnap(snaps[q].present, snaps[q].kinds, state.lay).length;
    reviewView = { snaps: snaps, total: total, culprit: culprit, dead: dead, isStuck: isStuck };
    var summary;
    if (dead) {
      summary = culprit + '번째 수에서 ' + dead.name + ' 두 장을 먼저 맞춰 없애 남은 ' + dead.name + ' 두 장이 고립됐어요';
      if (dead.coveredPair) summary += ' — 남은 두 장이 위아래로 겹쳐 서로를 꺼낼 수 없는 죽은 짝이 됐어요.';
      else if (dead.blockerNames.length) summary += ' — ' + dead.blockerNames.join('·') + ' 패에 막혀 지금은 꺼낼 수 없어요. 그때 다른 패를 먼저 비웠어야 해요.';
      else summary += '.';
    } else if (state.won) {
      summary = '144패를 모두 정리했습니다 — 총 ' + total + '번째 수까지 막힘 없이 끝낸 한 판이에요.';
    } else {
      summary = '수순을 되짚어 보며 어디서 짝이 막혔는지 확인해 보세요.';
    }
    var points = [];
    if (dead) { points.push({ step: culprit, label: '고립 시작' }); points.push({ step: total, label: '막힘' }); }
    else if (state.won) points.push({ step: total, label: '클리어' });
    MD.openReview({
      total: total, start: dead ? culprit : total, unit: '수', summary: summary, points: points,
      onStep: function (step) { return renderReviewMahjong(step); },
      onClose: function () { closeReviewMahjong(); }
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
    refresh();
    var wonState = state;
    var t = Math.round(state.elapsed);
    var winInfo = MD.recordWin('mahjong', {
      time: t, mode: state.layout, daily: state.daily, dateKey: state.dailyKey || undefined,
      label: state.daily ? '마작 솔리테어 · ' + MD.dailyTag(state.dailyKey) : '마작 솔리테어 #' + state.seed + ' · ' + LAYOUTS[state.layout].name,
      score: MD.calcScore(t, state.moves), moves: state.moves, noHint: !state.hintUsed
    });
    MD.markClearedSeed('mahjong', state.seed);
    var st = MD.getStats().mahjong;
    var score = MD.calcScore(t, state.moves);
    var best = MD.bestSummary(winInfo);
    setMsg('축하합니다! ' + LAYOUTS[state.layout].name + ' 판 144패를 모두 제거했습니다 — ' + MD.fmtTime(t) + ' · ' + state.moves + '매치');
    stats();
    var showModal = function () {
      if (!state || state !== wonState || !state.won) return;
      MD.showOverlay(overlay, {
        icon: 'trophy',
        title: '클리어!',
        text: (state.daily ? MD.dailyTag(state.dailyKey) + ' #' + state.seed : '게임 #' + state.seed) + ' · ' + LAYOUTS[state.layout].name +
          ' 판의 144패를 모두 제거했습니다.',
        best: best,
        stats: [
          { label: '점수', value: MD.commaNum(score) + '점', cls: 'gold' },
          { label: '시간', value: MD.fmtTime(t) },
          { label: '매치', value: state.moves + '회' },
          { label: '연승', value: (st.streak || 0) + '승' },
          { label: '최고 기록', value: MD.fmtTime(st.bestTime) }
        ],
        buttons: MD.endModalButtons(overlay, {
          onNew: function () { newRandom(); },
          onReplay: function () { replaySame(); },
          extra: (function () {
            var ex = [];
            if (history.length) ex.push({ label: '🔍 한 판 되짚기', cls: '', onClick: function () { openReviewMahjong(); } });
            if (state.daily) ex.push({ label: '📤 결과 공유', cls: '', onClick: function () {
              MD.shareDaily({ game: 'mahjong', gameName: '마작 솔리테어', seed: state.seed, time: t, moves: state.moves, movesLabel: '매치', dateKey: state.dailyKey, extra: LAYOUTS[state.layout].name + ' 판' });
            } });
            return ex;
          })()
        })
      });
      var wasDaily = state.daily;
      MD.markEnded({
        daily: wasDaily,
        onNew: function () { newRandom(); },
        onReplay: function () { replaySame(); },
        onReview: function () { openReviewMahjong(); }
      });
    };
    MD.celebrate({ cascade: false, onDone: showModal });
  }

  // ---------- 패 클릭 ----------
  function shakeTile(el) {
    if (!el) return;
    el.classList.remove('mj-shake');
    void el.offsetWidth;
    el.classList.add('mj-shake');
    setTimeout(function () { el.classList.remove('mj-shake'); }, 280);
  }

  function onTile(i) {
    if (!state || state.won || !state.present[i]) return;
    if (MD.hideHintBubble) MD.hideHintBubble();
    var el = tileEls[i];
    var kind = KIND_BY_ID[state.kinds[i]];
    startTimer();
    state.hint = null;
    if (!state.freeFlags[i]) {
      MD.sound('invalid');
      shakeTile(el);
      setMsg(kind.name + ' 패는 아직 막혀 있습니다 — 위에 덮인 패나 양옆의 패를 먼저 제거하세요.');
      refresh();
      return;
    }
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
      var sameN = Object.keys(state.sameSet || {}).length;
      if (sameOn && sameN > 0) setMsg(kind.name + ' 선택 — 같은 패 ' + sameN + '장이 열려 있습니다. 초록빛 패 중 하나를 고르세요.');
      else setMsg(kind.name + ' 선택 — 같은 패를 고르세요.');
      return;
    }
    var a = state.selected;
    if (matches(KIND_BY_ID[state.kinds[a]], kind)) {
      removePair(a, i);
    } else {
      state.selected = i;
      MD.sound('select');
      refresh();
      var sameN2 = Object.keys(state.sameSet || {}).length;
      setMsg('짝이 맞지 않아 ' + kind.name + ' 패를 새로 선택했습니다' + (sameOn && sameN2 > 0 ? ' — 같은 패 ' + sameN2 + '장이 열려 있습니다.' : '.'));
    }
  }

  // ---------- 새 게임 · 시드 · 레이아웃 ----------
  function newRandom() {
    var n = 1 + Math.floor(Math.random() * 1000000);
    deal(n, false);
  }
  function newDaily() { deal(MD.dailyNumber('mahjong'), true); }
  // '이 게임 한 번 더' — 방금 끝낸 판과 같은 시드·레이아웃(오늘의 도전 포함)으로 초기 배치부터 다시 시작
  function replaySame() {
    if (!state) return;
    var sd = state.seed, dl = !!state.daily, ly = state.layout, dk = state.dailyKey || null;
    if (LAYOUTS[ly]) layoutPref = ly;
    deal(sd, dl, ly, dk);
  }
  function goSeed() {
    if (!seedInput) return;
    var n = parseInt(seedInput.value, 10);
    if (!isFinite(n) || n < 1 || n > 1000000) {
      MD.toast('게임 번호는 1~1,000,000 사이의 숫자로 입력해 주세요.');
      return;
    }
    deal(n, n === MD.dailyNumber('mahjong'));
    if (n === MD.dailyNumber('mahjong')) MD.toast('오늘의 도전 번호입니다.');
  }
  function setLayout(id) {
    if (!LAYOUTS[id]) return;
    layoutPref = id;
    MD.set('mahjong:layout', id);
    var seed = state ? state.seed : MD.dailyNumber('mahjong');
    var daily = state ? state.daily : true;
    deal(seed, daily, id);
    MD.toast(LAYOUTS[id].name + ' 레이아웃 — 같은 번호 #' + seed + '로 새 판을 시작합니다.');
  }

  // ---------- 이벤트 연결 ----------
  if (board) {
    board.addEventListener('click', function (e) {
      var el = e.target.closest ? e.target.closest('.mj-tile') : null;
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
  var btnHl = document.getElementById('btn-hl');
  var btnSame = document.getElementById('btn-same');
  if (btnNew) btnNew.addEventListener('click', newRandom);
  if (btnDaily) btnDaily.addEventListener('click', newDaily);
  if (btnUndo) btnUndo.addEventListener('click', undo);
  if (btnHint) btnHint.addEventListener('click', showHint);
  if (btnShuffle) btnShuffle.addEventListener('click', shuffleRemaining);
  if (btnSeed) btnSeed.addEventListener('click', goSeed);
  if (seedInput) seedInput.addEventListener('keydown', function (e) { if (e.key === 'Enter') { e.preventDefault(); goSeed(); } });
  LAYOUT_IDS.forEach(function (id) {
    var b = document.getElementById('btn-lay-' + id);
    if (b) b.addEventListener('click', function () { setLayout(id); });
  });
  if (btnHl) btnHl.addEventListener('click', function () {
    hlOn = !hlOn;
    MD.set('mahjong:hl', hlOn);
    syncButtons();
    MD.toast(hlOn ? '열린 패 강조 켜짐 — 지금 고를 수 있는 패만 밝게 표시합니다.' : '열린 패 강조 꺼짐 — 모든 패를 같은 밝기로 표시합니다.');
  });
  if (btnSame) btnSame.addEventListener('click', function () {
    sameOn = !sameOn;
    MD.set('mahjong:same', sameOn);
    syncButtons();
    refresh();
    MD.toast(sameOn ? '같은 패 표시 켜짐 — 패를 고르면 짝이 되는 열린 패를 표시합니다.' : '같은 패 표시 꺼짐.');
  });
  if (btnReview) btnReview.addEventListener('click', openReviewMahjong);
  MD.bindSoundToggle(document.getElementById('btn-sound'));

  window.addEventListener('resize', function () { if (state) layout(); });
  document.addEventListener('keydown', function (e) {
    if (e.target && /INPUT|TEXTAREA|SELECT/.test(e.target.tagName)) return;
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'z') { e.preventDefault(); undo(); return; }
    if (e.key === 'Escape' && state && state.selected != null) { state.selected = null; refresh(); }
  });

  tickTimer = setInterval(function () { if (state && state._t0 && !state.won && elTime) elTime.textContent = MD.fmtTime(getElapsed()); }, 500);

  // 선택형 챌린지(2026-12-24e): 3분 타임어택 종료·새 게임·이 판 다시
  MD.setChallengeHooks && MD.setChallengeHooks({
    freeze: function () {
      if (!state || state.won) return false;
      stopTimer(); state.won = true; state.selected = null; state.hint = null;
      MD.cancelHintFlow && MD.cancelHintFlow();
      if (reviewCta) reviewCta.hidden = true;
      clearSave(); refresh();
      return true;
    },
    onNew: function () { newRandom(); },
    onReplay: function () { replaySame(); }
  });

  // 오터치 방지: 짝 맞춤 3회 이상 진행 중인 판에서 새 게임·오늘의 도전으로 넘어갈 때 1회 확인
  MD.setRestartGuard(function () { return (state && !state.won && state.moves >= 3) ? state.moves : 0; });
  // 시작: ① 저장한 장면(?scene=) ② 공유 링크(?seed=&mode=&gen=1) ③ 이어하기(?resume=1) ④ 오늘의 도전
  var didInit = false;
  var initScene = MD.takeSceneFromQuery('mahjong');
  if (initScene) {
    if (restoreFromObject(initScene.state)) setMsg('📌 저장한 장면을 불러왔습니다 — 이어서 풀어 보세요.');
    didInit = true;
  }
  var initShare = MD.shareQuery();
  if (!didInit && initShare.has) {
    var shLayout = LAYOUTS[initShare.mode] ? initShare.mode : layoutPref;
    var shDailyK = (initShare.mode === 'daily') || !!initShare.daily;
    deal(initShare.seed, (initShare.daily ? true : false), shLayout, initShare.daily || null);
    MD.toast('🔗 공유된 판으로 시작했습니다 — 같은 번호의 판에 도전해 보세요.');
    didInit = true;
  }
  if (!didInit && MD.qStr('resume') === '1') {
    var pm = MD.getProgressMap();
    if (pm && pm.mahjong && pm.mahjong.state && restoreFromObject(pm.mahjong.state)) {
      MD.toast('↩ 하던 게임을 이어서 엽니다 — ' + (pm.mahjong.note || ''));
      didInit = true;
    }
  }
  // 자동 저장된 중단 상태(md:mahjong:save)가 있으면 즉시 이어서 재개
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
      deal(MD.dailyNumber('mahjong', initDaily), true, layoutPref, initDaily);
      MD.toast('📅 ' + MD.dateLabel(initDaily) + ' 도전 — 그날의 공용 판을 불러왔습니다.');
    } else if (MD.shouldOpenDaily('mahjong')) {
      deal(MD.dailyNumber('mahjong'), true, layoutPref);
    } else {
      // 20261225c · 오늘의 도전을 이미 깼으면 같은 판을 다시 열지 않고 새 무작위 판으로 시작합니다.
      deal(MD.freshSeed('mahjong'), false, layoutPref);
      MD.toast('오늘의 도전을 이미 깼어요 — 새 판을 시작합니다.');
    }
  }

  // 막힌 장면 저장 · 공유 링크 제공자
  MD.setSceneProvider(function () {
    if (!state || state.won) return null;
    var label = (state.daily ? MD.dailyTag(state.dailyKey) + ' #' : '게임 #') + state.seed + ' · ' + LAYOUTS[state.layout].name;
    return { game: 'mahjong', title: '마작 솔리테어', note: label + ' · ' + state.remaining + '패 남음 · ' + state.moves + '매치 · ' + MD.fmtTime(getElapsed()), state: sceneState() };
  });
  MD.setShareInfo(function () {
    if (!state) return null;
    var label = (state.daily ? MD.dailyTag(state.dailyKey) + ' · ' : '') + LAYOUTS[state.layout].name + ' 판';
    return { game: 'mahjong', gameName: '마작 솔리테어', seed: state.seed, mode: state.layout, modeLabel: label, daily: !!state.daily, dateKey: state.dailyKey || undefined };
  });
  window.addEventListener('pagehide', function () { if (state && !state.won) persistSave(); });
  document.addEventListener('visibilitychange', function () { if (document.hidden && state && !state.won) persistSave(); });

  // =====================================================================
  // 📖 배우기 — 마작 솔리테어 실전 인터랙티브 튜토리얼 (2026-12-24f)
  //  · 12패짜리 작은 전용 판(양옆 열림·위에 덮인 패·화패/계절패 짝)에서 한 패씩 눌러 가며 배웁니다.
  // =====================================================================
  var TUT_KINDS = ['wan1', 'dot2', 'bam3', 'dot2', 'bam3', 'wan1',
    'flower-mei', 'season-chun', 'season-ha', 'flower-lan',
    'season-chu', 'season-dong'];
  var TUT_SLOTS = [
    { x: 0, y: 0, z: 0 }, { x: 2, y: 0, z: 0 }, { x: 4, y: 0, z: 0 }, { x: 6, y: 0, z: 0 }, { x: 8, y: 0, z: 0 }, { x: 10, y: 0, z: 0 },
    { x: 0, y: 2, z: 0 }, { x: 2, y: 2, z: 0 }, { x: 4, y: 2, z: 0 }, { x: 6, y: 2, z: 0 },
    { x: 2, y: 2, z: 1 }, { x: 4, y: 2, z: 1 }
  ];
  function tutBuildLay() {
    var slots = TUT_SLOTS.map(function (s) { return { x: s.x, y: s.y, z: s.z }; });
    var n = slots.length, above = [], left = [], right = [], maxX = 0, maxY = 0, zmax = 0, a, b;
    for (a = 0; a < n; a++) { above.push([]); left.push([]); right.push([]); }
    for (a = 0; a < n; a++) {
      var A = slots[a];
      if (A.x + 2 > maxX) maxX = A.x + 2;
      if (A.y + 2 > maxY) maxY = A.y + 2;
      if (A.z > zmax) zmax = A.z;
      for (b = 0; b < n; b++) {
        if (a === b) continue;
        var B = slots[b];
        if (B.z > A.z && Math.abs(B.x - A.x) < 2 && Math.abs(B.y - A.y) < 2) above[a].push(b);
        else if (B.z === A.z && Math.abs(B.y - A.y) < 2) {
          if (B.x === A.x - 2) left[a].push(b);
          else if (B.x === A.x + 2) right[a].push(b);
        }
      }
    }
    return { id: 'tutorial', def: null, slots: slots, above: above, left: left, right: right, cols: maxX / 2, rows: maxY / 2, zmax: zmax };
  }
  function tutBuildState() {
    var lay = tutBuildLay();
    var n = lay.slots.length;
    var present = [];
    for (var i = 0; i < n; i++) present.push(true);
    return {
      seed: 0, daily: false, dailyKey: null, layout: 'tutorial', lay: lay, slots: lay.slots,
      kinds: TUT_KINDS.slice(), initialKinds: TUT_KINDS.slice(), present: present, solution: [],
      remaining: n, moves: 0, elapsed: 0, _t0: null, won: false,
      selected: null, hint: null, freeFlags: new Array(n), pairs: [], started: false, tut: true
    };
  }
  var tutSaved = null;
  var tutProbed = false;
  function tutEnter() {
    if (MD.isReviewOpen && MD.isReviewOpen()) MD.closeReview();
    if (MD.cancelHintFlow) MD.cancelHintFlow();
    MD.hideOverlay(overlay);
    clearPopTimers();
    tutSaved = { state: state, history: history.slice() };
    state = tutBuildState();
    history = []; tutProbed = false;
    buildBoard();
    setMsg('배우기 — 반짝이는 패를 차례대로 눌러 보세요.');
    stats(); syncButtons();
  }
  function tutExit() {
    clearPopTimers();
    if (tutSaved) { state = tutSaved.state; history = tutSaved.history; tutSaved = null; }
    MD.hideOverlay(overlay);
    buildBoard();
    setDefaultMsg(); stats(); syncButtons();
  }
  function tutRestart() {
    clearPopTimers();
    state = tutBuildState(); history = []; tutProbed = false;
    buildBoard();
    setMsg('배우기 — 반짝이는 패를 차례대로 눌러 보세요.');
    stats(); syncButtons();
  }
  function tutPlayReal() { newRandom(); }
  function tutIs(v) { return !!(state && state.tut && v); }
  function tutTile(i) { return board ? board.querySelector('.mj-tile[data-i="' + i + '"]') : null; }

  var tutSteps = [
    {
      tag: '패 고르기',
      what: '왼쪽 끝의 만수 1 패를 누르세요. 양옆 중 한쪽이 비어 있어 고를 수 있는 패(열린 패)예요.',
      why: '마작은 양옆 중 한쪽이 비어 있는 패만 고를 수 있어요. 왼쪽 끝에 있는 만수 1 패는 왼쪽이 비어 있어서 지금 고를 수 있답니다. (밝게 빛나는 패가 고를 수 있는 패예요.)',
      targetLabel: '왼쪽 끝 만수 1 패',
      targets: function () { return tutTile(0); },
      allow: function (el) { return !!(el && el.closest && el.closest('.mj-tile[data-i="0"]')); },
      done: function () { return tutIs(state.selected === 0); },
      wrong: '지금은 반짝이는 왼쪽 끝 만수 1 패를 누르세요. 양옆 중 한쪽이 비어 있는 패만 고를 수 있어요.'
    },
    {
      tag: '짝 맞추기',
      what: '이제 오른쪽 끝의 만수 1 패를 누르세요. 같은 그림 두 장이 한 쌍이 되어 사라져요.',
      why: '같은 그림의 패 두 장을 차례로 누르면 짝이 되어 없어져요. 오른쪽 끝의 만수 1 패도 오른쪽이 비어 있어 고를 수 있어요.',
      targetLabel: '오른쪽 끝 만수 1 패',
      targets: function () { return tutTile(5); },
      allow: function (el) { return !!(el && el.closest && el.closest('.mj-tile[data-i="5"]')); },
      done: function () { return tutIs(!state.present[0] && !state.present[5]); },
      wrong: '지금은 반짝이는 오른쪽 끝 만수 1 패를 눌러 같은 그림 짝을 지우세요.'
    },
    {
      tag: '막힌 패 눌러 보기',
      what: '가운데 삭수 3 패를 한번 눌러 보세요. 아무 일도 일어나지 않고 패가 흔들려요.',
      why: '가운데 삭수 3 패는 왼쪽(통수 2)과 오른쪽(통수 2)이 모두 다른 패로 막혀 있어요. 마작은 양옆 중 한쪽이라도 비어 있어야 고를 수 있어요.',
      targetLabel: '막힌 삭수 3 패',
      pointer: '눌러서 확인해 보세요',
      targets: function () { return tutTile(2); },
      probe: function (el) { return !!(el && el.closest && el.closest('.mj-tile[data-i="2"]')); },
      onProbe: function () { tutProbed = true; },
      allow: function () { return false; },
      done: function () { return tutIs(tutProbed === true); },
      wrong: '지금은 반짝이는 가운데 삭수 3 패를 눌러 보세요. 양옆이 막힌 패는 고를 수 없다는 걸 직접 확인해 봐요.'
    },
    {
      tag: '짝 맞추기',
      what: '아래쪽 위층의 계절 가을 패를 누르고, 이어서 계절 겨울 패를 누르세요. 두 패가 짝이에요.',
      why: '아래층 패 위에 다른 패가 덮여 있으면 위층 패를 먼저 치워야 해요. 계절패(봄·여름·가을·겨울)는 그림이 달라도 계절패끼리 짝이 돼요.',
      targetLabel: '계절 가을 패 → 계절 겨울 패',
      phase: function () { return state.selected === 10 ? 2 : 1; },
      pointer: function () { return state.selected === 10 ? '② 계절 겨울 패를 누르세요' : '① 계절 가을 패를 누르세요'; },
      targets: function () {
        if (state.selected === 10) return tutTile(11);
        return tutTile(10);
      },
      allow: function (el) {
        if (!el || !el.closest) return false;
        if (state.selected === 10) return !!el.closest('.mj-tile[data-i="11"]');
        return !!el.closest('.mj-tile[data-i="10"]');
      },
      done: function () { return tutIs(!state.present[10] && !state.present[11]); },
      wrong: function () {
        if (state.selected === 10) return '이제 반짝이는 계절 겨울 패를 누르세요. 그림은 달라도 같은 계절 무리라 짝이 돼요.';
        return '지금은 반짝이는 위층의 계절 가을 패를 먼저 누르세요. 아래층 패를 열려면 덮고 있는 위층 패부터 치워야 해요.';
      }
    },
    {
      tag: '짝 맞추기',
      what: '아래쪽 양 끝의 꽃패 매(梅)와 난(蘭)을 차례로 눌러 지우세요.',
      why: '꽃패(매·난·국·죽)는 그림이 달라도 꽃패끼리 짝이 돼요. 양 끝 꽃패를 치우면 그 사이에 있던 계절 봄·여름 패도 양옆이 트여 고를 수 있게 돼요.',
      targetLabel: '화패 매(梅) → 화패 난(蘭)',
      phase: function () { return state.selected === 6 ? 2 : 1; },
      pointer: function () { return state.selected === 6 ? '② 꽃패 난(蘭)을 누르세요' : '① 꽃패 매(梅)를 누르세요'; },
      targets: function () {
        if (state.selected === 6) return tutTile(9);
        return tutTile(6);
      },
      allow: function (el) {
        if (!el || !el.closest) return false;
        if (state.selected === 6) return !!el.closest('.mj-tile[data-i="9"]');
        return !!el.closest('.mj-tile[data-i="6"]');
      },
      done: function () { return tutIs(!state.present[6] && !state.present[9]); },
      wrong: function () {
        if (state.selected === 6) return '이제 반짝이는 꽃패 난(蘭)을 누르세요. 그림은 달라도 같은 꽃 무리라 짝이 돼요.';
        return '지금은 반짝이는 꽃패 매(梅)를 먼저 누르세요.';
      }
    },
    { final: true, doneText: '고를 수 있는 패 고르기, 같은 그림 짝 지우기, 막힌 패는 고를 수 없다는 점, 위층 패 먼저 치우기, 계절패·꽃패는 같은 무리끼리 짝이 된다는 점까지 해 봤어요. 이제 실전 한 판을 시작해 보세요!' }
  ];

  MD.tutorial.register({
    game: 'mahjong', steps: tutSteps,
    mount: function () { return board; },
    enter: tutEnter, exit: tutExit, restart: tutRestart, playReal: tutPlayReal
  });
  LAYOUTS.tutorial = { id: 'tutorial', name: '배우기 판', en: 'Tutorial', desc: '배우기용 작은 판', runs: [] };
  var btnLearn = document.getElementById('btn-learn');
  if (btnLearn) btnLearn.addEventListener('click', function () { MD.tutorial.toggle(); });

  // 검증용 훅 (?test=1 일 때만)
  if (/[?&]test=1\b/.test(window.location.search)) {
    window.__mdTest = {
      state: function () { return state; },
      deal: function (seed, layoutId, daily) { deal(seed, !!daily, layoutId); },
      sceneState: function () { return sceneState(); },
      restoreObject: function (o) { return restoreFromObject(o); },
      pairs: function () { return state ? state.pairs : []; },
      kinds: function () { return state ? state.kinds.slice() : []; },
      // 해법 순서가 지금 판에서도 유효한지 순수 로직으로 검증 (제거 가능한 쌍 수 반환, 실패 시 -1)
      verifySolution: function () {
        if (!state) return -1;
        var present = state.present.slice();
        var ok = 0, k;
        for (k = 0; k < state.solution.length; k++) {
          var a = state.solution[k][0], b = state.solution[k][1];
          if (!present[a] || !present[b]) continue;
          if (!isFreeIn(a, present, state.lay) || !isFreeIn(b, present, state.lay)) return -1;
          if (!matches(KIND_BY_ID[state.kinds[a]], KIND_BY_ID[state.kinds[b]])) return -1;
          present[a] = false; present[b] = false; ok++;
        }
        for (k = 0; k < present.length; k++) if (present[k]) return -1;
        return ok;
      },
      // 해법 순서대로 실제 제거(화면·애니메이션 포함) → 마지막에 승리 처리
      solve: function () {
        if (!state || state.won) return 0;
        var count = 0;
        for (var k = 0; k < state.solution.length && state.remaining > 0; k++) {
          var a = state.solution[k][0], b = state.solution[k][1];
          if (!state.present[a] || !state.present[b]) continue;
          if (!isFreeIn(a, state.present, state.lay) || !isFreeIn(b, state.present, state.lay)) break;
          if (!matches(KIND_BY_ID[state.kinds[a]], KIND_BY_ID[state.kinds[b]])) break;
          removePair(a, b);
          count++;
          if (state.won) break;
        }
        return count;
      },
      undo: function () { undo(); },
      shuffle: function () { shuffleRemaining(); },
      removePair: function (a, b) {
        if (!state || state.won) return false;
        if (!state.present[a] || !state.present[b]) return false;
        if (!isFreeIn(a, state.present, state.lay) || !isFreeIn(b, state.present, state.lay)) return false;
        if (!matches(KIND_BY_ID[state.kinds[a]], KIND_BY_ID[state.kinds[b]])) return false;
        removePair(a, b);
        return true;
      },
      openReview: function () { openReviewMahjong(); },
      closeReview: function () { if (MD.isReviewOpen()) MD.closeReview(); },
      reviewInfo: function () {
        return reviewView ? { total: reviewView.total, culprit: reviewView.culprit, dead: reviewView.dead, isStuck: reviewView.isStuck,
          pairsN: reviewView.snaps.map(function (s) { return s.pairsN; }) } : null;
      },
      ctaVisible: function () { return !!(reviewCta && !reviewCta.hidden); }
    };
  }
})();
