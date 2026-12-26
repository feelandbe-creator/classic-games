// =========================================================================
// Hey, My Brain! — 오늘의 3분 한 수 (매일 바뀌는 짧은 퍼즐)
//  · 스도쿠 '결정적 한 칸 찾기' — 지금 바로 확정할 수 있는 단 하나의 칸 + 발견한 논리 피드백
//  · 오목 '결정적 한 수 찾기' — 흑 차례, 상대 위협 막기/내 4·5목 완성의 유일한 자리
//  · 날짜 시드로 결정론(같은 날 = 같은 문제) · 완료 기록은 localStorage · 링크 공유(?date=&gen=1)
//  100% 자체 구현 · 외부 라이브러리 없음
// =========================================================================
(function () {
  'use strict';
  var MD = window.MD;
  if (!MD) return;

  var SIZE = 15, EMPTY = 0, BLACK = 1, WHITE = 2;
  var COL_LETTERS = 'ABCDEFGHIJKLMNO';
  function coordName(r, c) { return COL_LETTERS.charAt(c) + (r + 1); }
  function todayKey() { return MD.dateKey(); }

  function resolveDate() {
    var dk = MD.qStr('date');
    if (dk && /^\d{4}-\d{2}-\d{2}$/.test(dk) && dk <= MD.dateKey()) {
      var d = new Date(dk + 'T12:00:00');
      if (!isNaN(d.getTime()) && MD.dateKey(d) === dk) return dk;
    }
    return MD.dateKey();
  }
  var DK = resolveDate();
  var IS_TODAY = DK === todayKey();
  var REC_KEY = 'daily3';

  // =========================================================================
  // 1) 스도쿠 — 결정적 한 칸 찾기
  // =========================================================================
  var POP = new Uint8Array(512);
  for (var pi = 0; pi < 512; pi++) { var px = pi, pc = 0; while (px) { pc += px & 1; px >>= 1; } POP[pi] = pc; }
  function boxOf(i) { var r = Math.floor(i / 9), c = i % 9; return Math.floor(r / 3) * 3 + Math.floor(c / 3); }

  function countSolutions(puzzle, limit) {
    var rows = new Int32Array(9), cols = new Int32Array(9), boxes = new Int32Array(9);
    var work = puzzle.slice();
    for (var i = 0; i < 81; i++) {
      var v = work[i];
      if (v) { var bit = 1 << (v - 1); rows[Math.floor(i / 9)] |= bit; cols[i % 9] |= bit; boxes[boxOf(i)] |= bit; }
    }
    var count = 0;
    function bt() {
      if (count >= limit) return;
      var best = -1, bestMask = 0, bestCnt = 10;
      for (var i2 = 0; i2 < 81; i2++) {
        if (work[i2] !== 0) continue;
        var free = (~(rows[Math.floor(i2 / 9)] | cols[i2 % 9] | boxes[boxOf(i2)])) & 0x1FF;
        var n = POP[free];
        if (n === 0) return;
        if (n < bestCnt) { bestCnt = n; best = i2; bestMask = free; if (n === 1) break; }
      }
      if (best === -1) { count++; return; }
      var r3 = Math.floor(best / 9), c3 = best % 9, b3 = boxOf(best);
      for (var d = 1; d <= 9; d++) {
        var bit2 = 1 << (d - 1);
        if (!(bestMask & bit2)) continue;
        work[best] = d; rows[r3] |= bit2; cols[c3] |= bit2; boxes[b3] |= bit2;
        bt();
        work[best] = 0; rows[r3] &= ~bit2; cols[c3] &= ~bit2; boxes[b3] &= ~bit2;
        if (count >= limit) return;
      }
    }
    bt();
    return count;
  }
  function fillSolution(rng) {
    var grid = new Array(81).fill(0);
    var rows = new Int32Array(9), cols = new Int32Array(9), boxes = new Int32Array(9);
    function bt() {
      var best = -1, bestMask = 0, bestCnt = 10;
      for (var i = 0; i < 81; i++) {
        if (grid[i] !== 0) continue;
        var free = (~(rows[Math.floor(i / 9)] | cols[i % 9] | boxes[boxOf(i)])) & 0x1FF;
        var n = POP[free];
        if (n === 0) return false;
        if (n < bestCnt) { bestCnt = n; best = i; bestMask = free; if (n === 1) break; }
      }
      if (best === -1) return true;
      var r2 = Math.floor(best / 9), c2 = best % 9, b2 = boxOf(best);
      var list = [];
      for (var d = 1; d <= 9; d++) if (bestMask & (1 << (d - 1))) list.push(d);
      MD.shuffle(list, rng);
      for (var k = 0; k < list.length; k++) {
        var val = list[k], bit = 1 << (val - 1);
        grid[best] = val; rows[r2] |= bit; cols[c2] |= bit; boxes[b2] |= bit;
        if (bt()) return true;
        grid[best] = 0; rows[r2] &= ~bit; cols[c2] &= ~bit; boxes[b2] &= ~bit;
      }
      return false;
    }
    bt();
    return grid;
  }
  function candidatesOf(grid) {
    var rows = new Int32Array(9), cols = new Int32Array(9), boxes = new Int32Array(9);
    for (var i = 0; i < 81; i++) {
      var v = grid[i];
      if (v) { var b = 1 << (v - 1); rows[Math.floor(i / 9)] |= b; cols[i % 9] |= b; boxes[boxOf(i)] |= b; }
    }
    var cand = new Int32Array(81);
    for (var j = 0; j < 81; j++) {
      if (grid[j]) { cand[j] = 0; continue; }
      cand[j] = (~(rows[Math.floor(j / 9)] | cols[j % 9] | boxes[boxOf(j)])) & 0x1FF;
    }
    return cand;
  }
  // 지금 숫자만으로 '바로 확정'할 수 있는 칸 목록 (단독 후보 · 숨은 단독 후보)
  function deduceAll(grid) {
    var cand = candidatesOf(grid), out = [], seen = {};
    for (var i = 0; i < 81; i++) {
      if (grid[i]) continue;
      if (POP[cand[i]] === 1) {
        var d = 1; while (!(cand[i] & (1 << (d - 1)))) d++;
        out.push({ i: i, digit: d, kind: 'naked', unit: '행 ' + (Math.floor(i / 9) + 1) + ' · 열 ' + (i % 9 + 1) + ' · 3×3 박스' });
        seen[i] = true;
      }
    }
    function unitCheck(cells, label) {
      for (var d = 1; d <= 9; d++) {
        var bit = 1 << (d - 1), found = -1, cnt = 0;
        for (var k = 0; k < cells.length; k++) {
          var idx = cells[k];
          if (!grid[idx] && (cand[idx] & bit)) { cnt++; found = idx; }
        }
        if (cnt === 1 && !seen[found]) {
          out.push({ i: found, digit: d, kind: 'hidden', unit: label });
          seen[found] = true;
        }
      }
    }
    for (var r = 0; r < 9; r++) { var rc = []; for (var c = 0; c < 9; c++) rc.push(r * 9 + c); unitCheck(rc, (r + 1) + '번째 행'); }
    for (var c2 = 0; c2 < 9; c2++) { var cc = []; for (var r2 = 0; r2 < 9; r2++) cc.push(r2 * 9 + c2); unitCheck(cc, (c2 + 1) + '번째 열'); }
    for (var b = 0; b < 9; b++) {
      var bc = [], br = Math.floor(b / 3) * 3, bcc = (b % 3) * 3;
      for (var rr = 0; rr < 3; rr++) for (var q = 0; q < 3; q++) bc.push((br + rr) * 9 + bcc + q);
      unitCheck(bc, '3×3 박스 ' + (b + 1));
    }
    return out;
  }
  // '결정적 한 칸' 문제 생성:
  //  1) 표준 랜덤 제거로 유일해 퍼즐을 만들고
  //  2) 지금 바로 확정할 수 있는 칸이 '정확히 1개'가 되도록 지역 탐색 — 추론 칸은 주어진 숫자로 되돌리고, 가끔 빈칸을 더 늘린다
  function makeSudokuPuzzle(seed) {
    var minClues = 27, maxClues = 46;
    for (var attempt = 0; attempt < 400; attempt++) {
      var rng = MD.mulberry32((seed + Math.imul(attempt + 1, 2654435761)) >>> 0);
      var solution = fillSolution(rng);
      var puzzle = solution.slice();
      var order = []; for (var i = 0; i < 81; i++) order.push(i);
      MD.shuffle(order, rng);
      var clues = 81;
      for (var k = 0; k < order.length && clues > 30; k++) {
        var idx = order[k]; if (!puzzle[idx]) continue;
        var bk = puzzle[idx]; puzzle[idx] = 0;
        if (countSolutions(puzzle, 2) !== 1) puzzle[idx] = bk; else clues--;
      }
      var steps = 0;
      while (steps++ < 300) {
        var ded = deduceAll(puzzle);
        if (ded.length === 1 && clues >= minClues && clues <= maxClues && solution[ded[0].i] === ded[0].digit) {
          return { given: puzzle.slice(), solution: solution, target: ded[0].i, digit: ded[0].digit, kind: ded[0].kind, unit: ded[0].unit, clues: clues };
        }
        if (ded.length > 1) {
          var pick = ded[Math.floor(rng() * ded.length)];
          if (puzzle[pick.i] === 0) { puzzle[pick.i] = solution[pick.i]; clues++; }
          if (clues > maxClues || rng() < 0.25) {
            for (var tries = 0; tries < 12; tries++) {
              var ri = Math.floor(rng() * 81);
              if (puzzle[ri] === 0) continue;
              var bk2 = puzzle[ri]; puzzle[ri] = 0;
              if (countSolutions(puzzle, 2) === 1) { clues--; break; }
              puzzle[ri] = bk2;
            }
          }
        } else {
          var moved = false;
          for (var tries2 = 0; tries2 < 30; tries2++) {
            var ri2 = Math.floor(rng() * 81);
            if (puzzle[ri2] === 0) continue;
            var bk3 = puzzle[ri2]; puzzle[ri2] = 0;
            if (countSolutions(puzzle, 2) === 1) { clues--; moved = true; break; }
            puzzle[ri2] = bk3;
          }
          if (!moved) break;
        }
      }
    }
    return null;
  }

  // =========================================================================
  // 2) 오목 — 결정적 한 수 찾기 (패턴 평가 엔진 · 100% 자체 구현)
  // =========================================================================
  var DIRS = [[0, 1], [1, 0], [1, 1], [1, -1]];
  function inB(r, c) { return r >= 0 && r < SIZE && c >= 0 && c < SIZE; }
  function windowStr(grid, r, c, dr, dc, p) {
    var s = '';
    for (var k = -4; k <= 4; k++) {
      if (k === 0) { s += 'X'; continue; }
      var rr = r + dr * k, cc = c + dc * k;
      if (!inB(rr, cc)) { s += '#'; continue; }
      var v = grid[rr * SIZE + cc];
      s += v === EMPTY ? '.' : (v === p ? 'X' : 'O');
    }
    return s;
  }
  function wHasFive(s) { return s.indexOf('XXXXX') !== -1; }
  function wHasOpen4(s) { return s.indexOf('.XXXX.') !== -1; }
  function wHasFour(s) {
    for (var i = 0; i + 5 <= s.length; i++) {
      var w = s.substr(i, 5), x = 0, ok = true;
      for (var j = 0; j < 5; j++) {
        var ch = w.charAt(j);
        if (ch === 'X') x++;
        else if (ch !== '.') { ok = false; break; }
      }
      if (ok && x === 4) return true;
    }
    return false;
  }
  function wCanOpen4(s) {
    for (var i = 0; i < s.length; i++) {
      if (s.charAt(i) !== '.') continue;
      var t = s.substring(0, i) + 'X' + s.substring(i + 1);
      if (t.indexOf('.XXXX.') !== -1) return true;
    }
    return false;
  }
  function wCanFour(s) {
    for (var i = 0; i < s.length; i++) {
      if (s.charAt(i) !== '.') continue;
      var t = s.substring(0, i) + 'X' + s.substring(i + 1);
      if (wHasFour(t)) return true;
    }
    return false;
  }
  function wHasThree(s) {
    for (var i = 0; i + 5 <= s.length; i++) {
      var w = s.substr(i, 5), x = 0, ok = true;
      for (var j = 0; j < 5; j++) {
        var ch = w.charAt(j);
        if (ch === 'X') x++;
        else if (ch !== '.') { ok = false; break; }
      }
      if (ok && x === 3) return true;
    }
    return false;
  }
  function analyzeMove(grid, r, c, p) {
    var res = { five: 0, open4: 0, four: 0, open3: 0, three: 0, two: 0, score: 0 };
    if (!inB(r, c) || grid[r * SIZE + c] !== EMPTY) return res;
    for (var k = 0; k < 4; k++) {
      var s = windowStr(grid, r, c, DIRS[k][0], DIRS[k][1], p);
      if (wHasFive(s)) res.five++;
      else if (wHasOpen4(s)) res.open4++;
      else if (wHasFour(s)) res.four++;
      else if (wCanOpen4(s)) res.open3++;
      else if (wCanFour(s)) res.three++;
      else if (wHasThree(s)) res.two++;
    }
    res.score = res.five * 10000000 + res.open4 * 120000 + res.four * 15000 + res.open3 * 9000 + res.three * 900 + res.two * 120;
    return res;
  }
  function isWinThreat(a) { return a.open4 > 0 || a.four >= 2; }

  // 후보 검증: 유형별로 '결정적인 한 수'가 정말 유일한지 확인
  function verifyGomoku(grid, tr, tc, type) {
    var target = tr * SIZE + tc;
    var blackWins = [], whiteWins = [], wFours = [], bThreats = [];
    for (var i = 0; i < SIZE * SIZE; i++) {
      if (grid[i] !== EMPTY) continue;
      var r = Math.floor(i / SIZE), c = i % SIZE;
      var m = analyzeMove(grid, r, c, BLACK);
      var t = analyzeMove(grid, r, c, WHITE);
      if (m.five > 0) blackWins.push(i);
      if (t.five > 0) whiteWins.push(i);
      if (t.open4 > 0 || t.four > 0) wFours.push(i);
      if (isWinThreat(m)) bThreats.push(i);
    }
    if (type === 'block4') {
      // 상대(백)가 5목을 완성할 수 있는 자리가 정확히 target 하나
      if (blackWins.length) return null;
      if (whiteWins.length !== 1 || whiteWins[0] !== target) return null;
      return { ok: true };
    }
    if (type === 'make_four') {
      if (blackWins.length || whiteWins.length) return null;
      if (wFours.length) return null;
      if (bThreats.length !== 1 || bThreats[0] !== target) return null;
      return { ok: true };
    }
    if (type === 'block_open3') {
      // 상대(백)가 4줄을 만드는 자리(열린 3의 양 끝)가 정확히 2곳이고, 그중 내 3줄을 함께 잇는 곳은 target 하나
      if (blackWins.length || whiteWins.length) return null;
      if (wFours.length !== 2 || wFours.indexOf(target) === -1) return null;
      for (var k = 0; k < wFours.length; k++) {
        var idx = wFours[k];
        var mm = analyzeMove(grid, Math.floor(idx / SIZE), idx % SIZE, BLACK);
        var own = (mm.open3 > 0 || mm.four > 0 || mm.three > 0);
        if (idx === target) { if (!own) return null; }
        else if (own) return null;
      }
      return { ok: true };
    }
    return null;
  }
  // 5목 완성형은 blackWins 검사를 따로 한다
  function verifyWinFive(grid, tr, tc) {
    var target = tr * SIZE + tc, blackWins = [], whiteWins = [];
    for (var i = 0; i < SIZE * SIZE; i++) {
      if (grid[i] !== EMPTY) continue;
      var r = Math.floor(i / SIZE), c = i % SIZE;
      if (analyzeMove(grid, r, c, BLACK).five > 0) blackWins.push(i);
      if (analyzeMove(grid, r, c, WHITE).five > 0) whiteWins.push(i);
    }
    if (whiteWins.length) return null;
    if (blackWins.length !== 1 || blackWins[0] !== target) return null;
    return { ok: true };
  }

  var GO_TYPE_ORDER = ['block_open3', 'block4', 'make_four', 'win_five', 'vcf2', 'vcf3'];
  var GO_TYPE_NAME = { block_open3: '열린 3 막기', block4: '4 막기', make_four: '4 만들기', win_five: '5목 완성', vcf2: '필승 2수', vcf3: '필승 3수' };
  var GO_FEEDBACK = {
    block_open3: '오늘은 ‘열린 3 막기’ 수를 찾았습니다!',
    block4: '오늘은 ‘4 막기’ 수를 찾았습니다!',
    make_four: '오늘은 ‘4 만들기’ 수를 찾았습니다!',
    win_five: '오늘은 ‘5목 완성’ 수를 찾았습니다!',
    vcf2: '오늘은 ‘필승 2수’ 수를 찾았습니다!',
    vcf3: '오늘은 ‘필승 3수’ 수를 찾았습니다!'
  };
  var GO_EXPLAIN = {
    block_open3: '상대의 열린 3을 막으면서 동시에 내 3줄을 잇는 유일한 자리예요. 다른 쪽 끝을 막으면 내 돌을 키우지 못해 흐름을 빼앗겨요.',
    block4: '상대가 다음 수에 5목을 완성할 수 있는 자리예요. 막을 수 있는 곳은 이 한 곳뿐이에요.',
    make_four: '한 수로 열린 4목(또는 이중 4)을 만들어 다음 수에 반드시 이기는 자리예요.',
    win_five: '바로 5목을 완성하는 유일한 자리예요.',
    vcf2: '이 수로 열린 4(또는 이중 4)가 만들어져요. 상대는 한 곳만 막을 수 있어서 다음 수에 남은 곳에서 5목이 완성됩니다 — 2수 필승.',
    vcf3: '이 수로 4목을 만들어 상대가 막을 곳을 강제한 뒤, 다음 수에 열린 4가 완성되어 어느 쪽을 막아도 5목이 됩니다 — 3수 필승.'
  };

  // ---- 20261226d · 묘수/필승 1~3수 확장: 강제 승리(VCF) 탐색 엔진 ----
  //  · fivePoints(grid, p): p 가 다음 수에 5목을 완성할 수 있는 빈 칸 목록(4목 위협 자리)
  //  · vcfNode/vcfAfter: 흑이 ‘4목 위협’으로 상대의 막을 곳을 강제해 가며 n수 안에 이기는지 탐색
  //  · vcfWinningMoves: 지금 흑 차례에서 n수 안에 이기는 첫 수 목록 → 정답 유일성 검증에 사용
  function hasStoneNear(grid, r, c) {
    for (var dr = -2; dr <= 2; dr++) for (var dc = -2; dc <= 2; dc++) {
      var rr = r + dr, cc = c + dc;
      if ((dr || dc) && inB(rr, cc) && grid[rr * SIZE + cc] !== EMPTY) return true;
    }
    return false;
  }
  function makesFiveAt(grid, r, c, p) {
    for (var k = 0; k < 4; k++) {
      var dr = DIRS[k][0], dc = DIRS[k][1], n = 1, s, rr, cc;
      for (s = 1; s < 5; s++) { rr = r + dr * s; cc = c + dc * s; if (inB(rr, cc) && grid[rr * SIZE + cc] === p) n++; else break; }
      for (s = 1; s < 5; s++) { rr = r - dr * s; cc = c - dc * s; if (inB(rr, cc) && grid[rr * SIZE + cc] === p) n++; else break; }
      if (n >= 5) return true;
    }
    return false;
  }
  function fivePoints(grid, p) {
    var out = [], i, r, c;
    for (i = 0; i < SIZE * SIZE; i++) {
      if (grid[i] !== EMPTY) continue;
      r = Math.floor(i / SIZE); c = i % SIZE;
      if (!hasStoneNear(grid, r, c)) continue;
      if (makesFiveAt(grid, r, c, p)) out.push(i);
    }
    return out;
  }
  function nearMoves(grid) {
    var out = [], i, r, c;
    for (i = 0; i < SIZE * SIZE; i++) {
      if (grid[i] !== EMPTY) continue;
      r = Math.floor(i / SIZE); c = i % SIZE;
      if (hasStoneNear(grid, r, c)) out.push(i);
    }
    return out;
  }
  function goSeqText(seq) {
    var out = [];
    for (var i = 0; i < seq.length; i++) {
      var r = Math.floor(seq[i].idx / SIZE), c = seq[i].idx % SIZE;
      out.push((seq[i].p === BLACK ? '흑 ' : '백 ') + coordName(r, c) + (i === seq.length - 1 ? '(5목)' : (seq[i].p === WHITE ? '(막기)' : '')));
    }
    return out.join(' → ');
  }
  // 흑이 m 에 둔 뒤(이 수 포함) n수 안에 강제 승리하는지 — 수순과 함께 반환
  function vcfAfter(grid, m, n) {
    var g2 = grid.slice(); g2[m] = BLACK;
    if (fivePoints(g2, WHITE).length) return null; // 백이 먼저 5목을 만들 수 있으면 실패
    var bp = fivePoints(g2, BLACK);
    if (bp.length >= 2 && n >= 2) {
      return { move: m, depth: 2, seq: [{ p: BLACK, idx: m }, { p: WHITE, idx: bp[1] }, { p: BLACK, idx: bp[0] }] };
    }
    if (bp.length === 1 && n >= 3) {
      var g3 = g2.slice(); g3[bp[0]] = WHITE; // 백은 유일한 5목 자리를 막는 수밖에 없음
      var sub = vcfNode(g3, n - 1);
      if (sub) return { move: m, depth: sub.depth + 1, seq: [{ p: BLACK, idx: m }, { p: WHITE, idx: bp[0] }].concat(sub.seq) };
    }
    return null;
  }
  // 흑 차례 — n수 안에 강제 승리
  function vcfNode(grid, n) {
    var bwin = fivePoints(grid, BLACK);
    if (bwin.length) return { move: bwin[0], depth: 1, seq: [{ p: BLACK, idx: bwin[0] }] };
    if (n <= 1) return null;
    var wwin = fivePoints(grid, WHITE);
    if (wwin.length > 1) return null;
    var cands = wwin.length === 1 ? [wwin[0]] : nearMoves(grid); // 백의 즉승 자리가 있으면 그 자리를 막는 수만 후보
    for (var i = 0; i < cands.length; i++) {
      var r = vcfAfter(grid, cands[i], n);
      if (r) return r;
    }
    return null;
  }
  // 흑 차례에서 n수 안에 이기는 첫 수 목록 (정답이 유일한지 검증)
  function vcfWinningMoves(grid, n) {
    var out = [];
    if (fivePoints(grid, BLACK).length) return out; // 이미 바로 5목을 만드는 수가 있으면 필승 퍼즐로 쓰지 않음
    var wwin = fivePoints(grid, WHITE);
    if (wwin.length > 1) return out;
    var cands = wwin.length === 1 ? [wwin[0]] : nearMoves(grid);
    for (var i = 0; i < cands.length; i++) {
      var r = vcfAfter(grid, cands[i], n);
      if (r) out.push(r);
    }
    return out;
  }
  function goFillDistractors(grid, rng, cr, cc, dirs, count) {
    var placed = 0, guard = 0;
    while (placed < count && guard++ < 160) {
      var rr = 2 + Math.floor(rng() * 11), cc2 = 2 + Math.floor(rng() * 11);
      if (grid[rr * SIZE + cc2] !== EMPTY) continue;
      var near = false;
      for (var di = 0; di < dirs.length && !near; di++) {
        var dd = dirs[di];
        for (var kk = -5; kk <= 5; kk++) {
          var pr = cr + dd[0] * kk, pc = cc + dd[1] * kk;
          if (Math.abs(pr - rr) <= 2 && Math.abs(pc - cc2) <= 2) { near = true; break; }
        }
      }
      if (near) continue;
      grid[rr * SIZE + cc2] = (rng() < 0.5) ? BLACK : WHITE;
      placed++;
    }
    return grid;
  }
  // 필승 2수: 한 수로 열린 4(또는 이중 4)를 만드는 유일한 자리 — 상대가 한 곳만 막아도 다음 수에 5목
  function makeGomokuVcf2(seed) {
    var templates = [[-2, -1, 1], [-1, 1, 2], [-3, -1, 1], [-2, 1, 2]];
    for (var attempt = 0; attempt < 600; attempt++) {
      var rng = MD.mulberry32((seed + Math.imul(attempt + 7, 40503)) >>> 0);
      var grid = new Uint8Array(SIZE * SIZE);
      var d = DIRS[Math.floor(rng() * 4)], dr = d[0], dc = d[1];
      var cr = 4 + Math.floor(rng() * 7), cc = 4 + Math.floor(rng() * 7);
      var tpl = templates[Math.floor(rng() * templates.length)];
      var ok = true, k;
      for (k = 0; k < tpl.length; k++) {
        var r = cr + dr * tpl[k], c = cc + dc * tpl[k];
        if (!inB(r, c) || grid[r * SIZE + c] !== EMPTY) { ok = false; break; }
        grid[r * SIZE + c] = BLACK;
      }
      if (!ok) continue;
      goFillDistractors(grid, rng, cr, cc, [d], 2 + Math.floor(rng() * 4));
      if (fivePoints(grid, WHITE).length || fivePoints(grid, BLACK).length) continue;
      var wins = vcfWinningMoves(grid, 2);
      if (wins.length !== 1 || wins[0].depth !== 2 || wins[0].move !== cr * SIZE + cc) continue;
      return { grid: grid, target: { r: cr, c: cc }, type: 'vcf2', depth: 2, seq: wins[0].seq, typeName: GO_TYPE_NAME.vcf2,
        feedback: GO_FEEDBACK.vcf2,
        explain: '이 수로 열린 4(또는 이중 4)가 만들어져요. 상대는 한 곳만 막을 수 있어서, 다음 수에 남은 곳에서 5목이 완성됩니다 — 2수 필승. (예상 진행: ' + goSeqText(wins[0].seq) + ')' };
    }
    return null;
  }
  // 필승 3수: 4목으로 막을 곳을 강제 → 다음 수에 열린 4 → 5목. (교차하는 두 줄을 이용)
  function makeGomokuVcf3(seed) {
    for (var attempt = 0; attempt < 800; attempt++) {
      var rng = MD.mulberry32((seed + Math.imul(attempt + 11, 40503)) >>> 0);
      var grid = new Uint8Array(SIZE * SIZE);
      var iA = Math.floor(rng() * 4);
      var iB = (iA + 1 + Math.floor(rng() * 3)) % 4;
      var dA = DIRS[iA], dB = DIRS[iB];
      var cr = 5 + Math.floor(rng() * 5), cc = 5 + Math.floor(rng() * 5);
      var ok = true, k;
      function setC(r, c, p) { if (!inB(r, c) || grid[r * SIZE + c] !== EMPTY) { ok = false; return; } grid[r * SIZE + c] = p; }
      // A선: 중심(0) 기준 -1,-2,-3 흑 → 중심에 두면 -3..0 4목. 한쪽 끝(-4 또는 +1)을 백으로 막아 위협 자리를 하나만 남김
      for (k = 1; k <= 3; k++) setC(cr - dA[0] * k, cc - dA[1] * k, BLACK);
      var blockNeg = rng() < 0.5;
      if (blockNeg) setC(cr - dA[0] * 4, cc - dA[1] * 4, WHITE); else setC(cr + dA[0], cc + dA[1], WHITE);
      // B선: 중심(0)=첫 수, +1,+2 흑 → 중심 뒤 +3에 두면 0..3 열린 4 (양 끝 -1, +4 는 비어 있어야)
      setC(cr + dB[0], cc + dB[1], BLACK);
      setC(cr + dB[0] * 2, cc + dB[1] * 2, BLACK);
      if (!ok) continue;
      if (!inB(cr - dB[0], cc - dB[1]) || !inB(cr + dB[0] * 4, cc + dB[1] * 4)) continue;
      if (grid[(cr - dB[0]) * SIZE + (cc - dB[1])] !== EMPTY || grid[(cr + dB[0] * 4) * SIZE + (cc + dB[1] * 4)] !== EMPTY) continue;
      goFillDistractors(grid, rng, cr, cc, [dA, dB], 2 + Math.floor(rng() * 4));
      if (fivePoints(grid, WHITE).length || fivePoints(grid, BLACK).length) continue;
      var wins = vcfWinningMoves(grid, 3);
      if (wins.length !== 1 || wins[0].depth !== 3 || wins[0].move !== cr * SIZE + cc) continue;
      if (vcfWinningMoves(grid, 2).length) continue;
      return { grid: grid, target: { r: cr, c: cc }, type: 'vcf3', depth: 3, seq: wins[0].seq, typeName: GO_TYPE_NAME.vcf3,
        feedback: GO_FEEDBACK.vcf3,
        explain: '먼저 이 수로 4목을 만들어 상대가 막을 곳을 강제해요. 상대가 막고 나면 다음 수에 열린 4가 완성되어, 어느 쪽을 막아도 5목이 됩니다 — 3수 필승. (예상 진행: ' + goSeqText(wins[0].seq) + ')' };
    }
    return null;
  }

  function makeGomokuPuzzle(seed, dayNum) {
    var typeReq = GO_TYPE_ORDER[((dayNum % GO_TYPE_ORDER.length) + GO_TYPE_ORDER.length) % GO_TYPE_ORDER.length];
    if (typeReq === 'vcf2') return makeGomokuVcf2(seed);
    if (typeReq === 'vcf3') return makeGomokuVcf3(seed);
    for (var attempt = 0; attempt < 400; attempt++) {
      var rng = MD.mulberry32((seed + Math.imul(attempt, 40503)) >>> 0);
      var grid = new Uint8Array(SIZE * SIZE);
      var d = DIRS[Math.floor(rng() * 4)];
      var dr = d[0], dc = d[1];
      var cr = 4 + Math.floor(rng() * 7), cc = 4 + Math.floor(rng() * 7);
      var tr = 0, tc = 0, okLine = true;
      function put(r, c, p) { if (!inB(r, c)) { okLine = false; return; } grid[r * SIZE + c] = p; }
      if (typeReq === 'block4') {
        for (var k = 0; k < 4; k++) put(cr + dr * k, cc + dc * k, WHITE);
        put(cr - dr, cc - dc, BLACK);
        tr = cr + dr * 4; tc = cc + dc * 4;
      } else if (typeReq === 'win_five') {
        for (var k1 = 0; k1 < 4; k1++) put(cr + dr * k1, cc + dc * k1, BLACK);
        put(cr - dr, cc - dc, WHITE);
        tr = cr + dr * 4; tc = cc + dc * 4;
      } else if (typeReq === 'make_four') {
        put(cr, cc, BLACK); put(cr + dr * 2, cc + dc * 2, BLACK); put(cr + dr * 3, cc + dc * 3, BLACK);
        tr = cr + dr; tc = cc + dc;
      } else { // block_open3
        for (var k2 = 1; k2 <= 3; k2++) put(cr + dr * k2, cc + dc * k2, WHITE);
        put(cr - dr, cc - dc, BLACK);
        put(cr - dr * 2, cc - dc * 2, BLACK);
        tr = cr; tc = cc;
        if (!inB(cr + dr * 4, cc + dc * 4)) okLine = false;
      }
      if (!okLine || !inB(tr, tc) || grid[tr * SIZE + tc] !== EMPTY) continue;
      // 방해되지 않는 자리에 자연스러운 배경 돌 몇 개
      var fillers = 3 + Math.floor(rng() * 5), placed = 0, guard = 0;
      while (placed < fillers && guard++ < 120) {
        var rr = 2 + Math.floor(rng() * 11), cc2 = 2 + Math.floor(rng() * 11);
        if (grid[rr * SIZE + cc2] !== EMPTY) continue;
        var near = false;
        for (var kk = -3; kk <= 5; kk++) {
          var pr2 = cr + dr * kk, pc2 = cc + dc * kk;
          if (Math.abs(pr2 - rr) <= 2 && Math.abs(pc2 - cc2) <= 2) { near = true; break; }
        }
        if (near) continue;
        grid[rr * SIZE + cc2] = (rng() < 0.5) ? BLACK : WHITE;
        placed++;
      }
      var res = (typeReq === 'win_five') ? verifyWinFive(grid, tr, tc) : verifyGomoku(grid, tr, tc, typeReq);
      if (!res) continue;
      return { grid: grid, target: { r: tr, c: tc }, type: typeReq, typeName: GO_TYPE_NAME[typeReq], feedback: GO_FEEDBACK[typeReq], explain: GO_EXPLAIN[typeReq] };
    }
    return null;
  }

  // =========================================================================
  // 2b) 사천성 — 빠른 3분 짝 맞추기 (20261226d)
  //  · 6×4 격자(24칸)에서 2쌍(4칸)을 미리 비운 20칸 = 10쌍을 찾아 지웁니다.
  //  · 역산 생성: 가득 찬 판에서 이을 수 있는 쌍을 차례로 비워 가는 순서를 거꾸로 채워 100% 풀리는 배치만 날짜 시드로 만듭니다.
  //  · 같은 패 두 장을 2번 이하로 꺾어(보드 바깥 여백 포함) 이으면 제거 — 왜 그 길로 이어지는지(직선·한 번 꺾임·두 번 꺾임)를 한국어로 알려 줍니다.
  // =========================================================================
  var SS_COLS = 6, SS_ROWS = 4, SS_PRECLEAR = 2;
  var SS_FONT = "'Noto Serif CJK KR','Noto Serif CJK SC','AppleMyungjo','Batang','Songti SC',serif";
  var SS_WAN = ['', '一', '二', '三', '四', '五', '六', '七', '八', '九'];
  function ssSvg(inner) { return '<svg viewBox="0 0 60 60" aria-hidden="true" focusable="false">' + inner + '</svg>'; }
  function ssText(x, y, size, fill, str) {
    return '<text x="' + x + '" y="' + y + '" text-anchor="middle" font-family="' + SS_FONT + '" font-weight="800" font-size="' + size + '" fill="' + fill + '">' + str + '</text>';
  }
  var SS_KINDS = [];
  (function () {
    var i;
    for (i = 1; i <= 9; i++) SS_KINDS.push({ id: 'wan' + i, name: '만수 ' + i, face: ssSvg(ssText(30, 27, 24, '#c81e3a', SS_WAN[i]) + ssText(30, 53, 24, '#1d2a5e', '萬')) });
    SS_KINDS.push({ id: 'wind-e', name: '동풍(東)', face: ssSvg(ssText(30, 45, 40, '#1d2a5e', '東')) });
    SS_KINDS.push({ id: 'wind-s', name: '남풍(南)', face: ssSvg(ssText(30, 45, 40, '#1d2a5e', '南')) });
    SS_KINDS.push({ id: 'wind-w', name: '서풍(西)', face: ssSvg(ssText(30, 45, 40, '#1d2a5e', '西')) });
    SS_KINDS.push({ id: 'wind-n', name: '북풍(北)', face: ssSvg(ssText(30, 45, 40, '#1d2a5e', '北')) });
    SS_KINDS.push({ id: 'dragon-red', name: '홍삼(中)', face: ssSvg(ssText(30, 46, 40, '#c81e3a', '中')) });
    SS_KINDS.push({ id: 'dragon-green', name: '녹삼(發)', face: ssSvg(ssText(30, 46, 38, '#15803d', '發')) });
    SS_KINDS.push({ id: 'dragon-white', name: '백삼(白)', face: ssSvg('<rect x="12" y="12" width="36" height="36" rx="4" fill="none" stroke="#1d4ed8" stroke-width="3"/><rect x="21" y="21" width="18" height="18" rx="2" fill="none" stroke="#1d4ed8" stroke-width="2.4"/>') });
  })();
  var SS_KIND_BY = {};
  SS_KINDS.forEach(function (k) { SS_KIND_BY[k.id] = k; });

  // 연결 판정(외곽 1칸 여백 포함 · 2번 이하 꺾임) — 사천성 본게임과 같은 규칙을 이 페이지 전용으로 자체 구현
  function ssPad(present) {
    var W = SS_COLS + 2, H = SS_ROWS + 2, g = new Uint8Array(W * H);
    for (var r = 0; r < SS_ROWS; r++) for (var c = 0; c < SS_COLS; c++) if (present[r * SS_COLS + c]) g[(r + 1) * W + (c + 1)] = 1;
    return g;
  }
  function ssClearH(g, W, r, c1, c2) {
    var a = c1 < c2 ? c1 : c2, b = c1 < c2 ? c2 : c1;
    for (var c = a + 1; c < b; c++) if (g[r * W + c]) return false;
    return true;
  }
  function ssClearV(g, W, c, r1, r2) {
    var a = r1 < r2 ? r1 : r2, b = r1 < r2 ? r2 : r1;
    for (var r = a + 1; r < b; r++) if (g[r * W + c]) return false;
    return true;
  }
  function ssConnect(g, W, H, r1, c1, r2, c2) {
    if (r1 === r2 && c1 === c2) return null;
    if (r1 === r2 && ssClearH(g, W, r1, c1, c2)) return [[r1, c1], [r2, c2]];
    if (c1 === c2 && ssClearV(g, W, c1, r1, r2)) return [[r1, c1], [r2, c2]];
    if (!g[r1 * W + c2] && ssClearH(g, W, r1, c1, c2) && ssClearV(g, W, c2, r1, r2)) return [[r1, c1], [r1, c2], [r2, c2]];
    if (!g[r2 * W + c1] && ssClearV(g, W, c1, r1, r2) && ssClearH(g, W, r2, c1, c2)) return [[r1, c1], [r2, c1], [r2, c2]];
    for (var rr = 0; rr < H; rr++) {
      if (rr === r1 || rr === r2) continue;
      if (g[rr * W + c1] || g[rr * W + c2]) continue;
      if (!ssClearV(g, W, c1, r1, rr) || !ssClearH(g, W, rr, c1, c2) || !ssClearV(g, W, c2, rr, r2)) continue;
      return [[r1, c1], [rr, c1], [rr, c2], [r2, c2]];
    }
    for (var cc = 0; cc < W; cc++) {
      if (cc === c1 || cc === c2) continue;
      if (g[r1 * W + cc] || g[r2 * W + cc]) continue;
      if (!ssClearH(g, W, r1, c1, cc) || !ssClearV(g, W, cc, r1, r2) || !ssClearH(g, W, r2, cc, c2)) continue;
      return [[r1, c1], [r1, cc], [r2, cc], [r2, c2]];
    }
    return null;
  }
  function ssPathOf(present, a, b) {
    var W = SS_COLS + 2, H = SS_ROWS + 2, g = ssPad(present);
    return ssConnect(g, W, H, Math.floor(a / SS_COLS) + 1, (a % SS_COLS) + 1, Math.floor(b / SS_COLS) + 1, (b % SS_COLS) + 1);
  }
  // 역산 제거 순서: 가득 찬 판에서 이을 수 있는 쌍을 무작위로 골라 비워 나간다
  function ssRemovalOrder(present0, rng) {
    var g = ssPad(present0), W = SS_COLS + 2, H = SS_ROWS + 2;
    var cells = [];
    for (var i = 0; i < present0.length; i++) if (present0[i]) cells.push(i);
    var order = [];
    while (cells.length) {
      var n = cells.length, s, q, tmp;
      for (s = n - 1; s > 0; s--) { q = Math.floor(rng() * (s + 1)); tmp = cells[s]; cells[s] = cells[q]; cells[q] = tmp; }
      var found = null;
      for (var a = 0; a < n && !found; a++) {
        var ia = cells[a], ra = Math.floor(ia / SS_COLS) + 1, ca = (ia % SS_COLS) + 1;
        for (var b = a + 1; b < n; b++) {
          var ib = cells[b];
          if (ssConnect(g, W, H, ra, ca, Math.floor(ib / SS_COLS) + 1, (ib % SS_COLS) + 1)) { found = [ia, ib]; break; }
        }
      }
      if (!found) return null;
      var i1 = found[0], i2 = found[1];
      g[(Math.floor(i1 / SS_COLS) + 1) * W + ((i1 % SS_COLS) + 1)] = 0;
      g[(Math.floor(i2 / SS_COLS) + 1) * W + ((i2 % SS_COLS) + 1)] = 0;
      cells.splice(cells.indexOf(i1), 1); cells.splice(cells.indexOf(i2), 1);
      order.push(found);
    }
    return order;
  }
  function makeShisenshoPuzzle(seed) {
    var n = SS_COLS * SS_ROWS, i, k;
    for (var attempt = 0; attempt < 60; attempt++) {
      var rng = MD.mulberry32((seed + Math.imul(attempt + 1, 2654435761)) >>> 0);
      var all = new Array(n); for (i = 0; i < n; i++) all[i] = true;
      var order = ssRemovalOrder(all, rng);
      if (!order || order.length !== n / 2) continue;
      var present = new Array(n); for (i = 0; i < n; i++) present[i] = true;
      for (k = 0; k < SS_PRECLEAR; k++) { present[order[k][0]] = false; present[order[k][1]] = false; }
      var rest = order.slice(SS_PRECLEAR);
      var pool = SS_KINDS.map(function (kk) { return kk.id; });
      MD.shuffle(pool, rng);
      var tileKind = new Array(n);
      for (k = 0; k < rest.length; k++) { tileKind[rest[k][0]] = pool[k]; tileKind[rest[k][1]] = pool[k]; }
      // 해법 재검증: 남은 순서대로 모두 이을 수 있는지
      var sim = present.slice(), ok = true;
      for (k = 0; k < rest.length && ok; k++) {
        var a = rest[k][0], b = rest[k][1];
        if (!ssPathOf(sim, a, b)) ok = false;
        else { sim[a] = false; sim[b] = false; }
      }
      if (!ok) continue;
      return { present: present, tileKind: tileKind, solution: rest, pairs: rest.length };
    }
    return null;
  }
  // 왜 그 길로 이어지는지 한국어 설명
  function ssTurnsOf(path) { return path ? Math.max(0, path.length - 2) : -1; }
  function ssOutside(path) {
    for (var i = 1; i < path.length - 1; i++) {
      var r = path[i][0], c = path[i][1];
      if (r === 0 || r === SS_ROWS + 1 || c === 0 || c === SS_COLS + 1) return true;
    }
    return false;
  }
  function ssReason(a, b, path) {
    var ra = Math.floor(a / SS_COLS), ca = a % SS_COLS, rb = Math.floor(b / SS_COLS), cb = b % SS_COLS;
    var turns = ssTurnsOf(path), outside = ssOutside(path);
    if (turns === 0) {
      if (ra === rb) return '같은 가로줄에 있고 사이가 비어 있어 곧장(직선) 이어져요.';
      return '같은 세로줄에 있고 사이가 비어 있어 곧장(직선) 이어져요.';
    }
    if (turns === 1) {
      if (ra === rb) {
        var lo = Math.min(ca, cb), hi = Math.max(ca, cb), blk = 0;
        for (var c = lo + 1; c < hi; c++) if (ssPresentNow[ra * SS_COLS + c]) blk++;
        var row = path[1][0] - 1;
        return '같은 가로줄이지만 사이를 ' + blk + '개 패가 막고 있어서, ' + (row < ra ? '위쪽' : '아래쪽') + ' 빈 줄로 한 번 꺾어 지나가면 이어져요.';
      }
      if (ca === cb) {
        var lo2 = Math.min(ra, rb), hi2 = Math.max(ra, rb), blk2 = 0;
        for (var r = lo2 + 1; r < hi2; r++) if (ssPresentNow[r * SS_COLS + ca]) blk2++;
        var col = path[1][1] - 1;
        return '같은 세로줄이지만 사이를 ' + blk2 + '개 패가 막고 있어서, ' + (col < ca ? '왼쪽' : '오른쪽') + ' 빈 줄로 한 번 꺾어 지나가면 이어져요.';
      }
      return 'ㄱ자 모양으로 한 번 꺾어 이어져요 — 가로로 한 번, 세로로 한 번 지나는 길이 모두 비어 있어요.';
    }
    if (outside) return '두 번 꺾어 이어져요 — 보드 바깥 여백을 돌아가는 길이 열려 있어요.';
    return '두 번 꺾어 이어져요 — 사이가 막혀 있어 빈 줄을 따라 지그재그로 지나가면 이어져요.';
  }

  // =========================================================================
  // 3) 문제 만들기 (날짜 시드)
  // =========================================================================
  var dayNum = Math.floor(new Date(DK + 'T00:00:00Z').getTime() / 86400000);
  var sudokuPuzzle = makeSudokuPuzzle(MD.hashStr('daily3:sudoku:' + DK) >>> 0);
  var gomokuPuzzle = makeGomokuPuzzle(MD.hashStr('daily3:gomoku:' + DK) >>> 0, dayNum);
  var ssPuzzle = makeShisenshoPuzzle(MD.hashStr('daily3:shisensho:' + DK) >>> 0);

  // =========================================================================
  // 4) 완료 기록
  // =========================================================================
  function getRecords() { var r = MD.get(REC_KEY, {}); return (r && typeof r === 'object') ? r : {}; }
  var DP_TABS = ['sudoku', 'gomoku', 'shisensho'];
  function dayDoneRec(r) { return !!(r && ((r.sudoku && r.sudoku.done) || (r.gomoku && r.gomoku.done) || (r.shisensho && r.shisensho.done))); }
  function saveRecord(tab, payload) {
    var rec = getRecords();
    var dayBefore = dayDoneRec(rec[DK]);
    var tabBefore = !!(rec[DK] && rec[DK][tab] && rec[DK][tab].done);
    if (!rec[DK]) rec[DK] = {};
    rec[DK][tab] = payload;
    MD.set(REC_KEY, rec);
    // 연속 달성(스트릭) · 배지 (2026-12-24e) — 그날 처음 문제를 풀었을 때만
    if (!dayBefore) {
      if (MD.markStreak) MD.markStreak('3min', DK);
      if (MD.awardBadge) MD.awardBadge('daily3');
    }
    // 20261225h · 오늘의 3분 한 수를 풀 때마다 두뇌 점수(XP) — 같은 문제를 다시 풀어도 중복 지급 없음
    if (!tabBefore && payload && payload.done && MD.addBrainXp) {
      var xpLabel = tab === 'sudoku' ? '3분 한 수 · 스도쿠' : (tab === 'gomoku' ? '3분 한 수 · 오목' : '3분 한 수 · 사천성');
      try { MD.addBrainXp(20, { reason: '3min', label: xpLabel }); } catch (eXp) { /* noop */ }
    }
    updateRecordText();
    return rec;
  }
  function streakDays() {
    var rec = getRecords();
    var d = new Date(todayKey() + 'T12:00:00');
    if (!dayDoneRec(rec[MD.dateKey(d)])) d.setDate(d.getDate() - 1);
    var n = 0;
    for (var i = 0; i < 400; i++) {
      var k = MD.dateKey(d);
      if (dayDoneRec(rec[k])) { n++; d.setDate(d.getDate() - 1); } else break;
    }
    return n;
  }
  function updateRecordText() {
    var el = document.getElementById('dpRecord');
    if (!el) return;
    var rec = getRecords()[DK] || {};
    var sDone = !!(rec.sudoku && rec.sudoku.done);
    var gDone = !!(rec.gomoku && rec.gomoku.done);
    var ssDone = !!(rec.shisensho && rec.shisensho.done);
    var sTxt = sDone ? MD.icon('check', 13) : '—';
    var gTxt = gDone ? MD.icon('check', 13) : '—';
    var ssTxt = ssDone ? MD.icon('check', 13) : '—';
    var st = (MD.currentStreak ? MD.currentStreak() : 0) || streakDays();
    el.innerHTML = '<span class="dp-rec-label">' + (IS_TODAY ? '오늘의 완료' : MD.dateLabel(DK) + ' 완료') + '</span>' +
      '<span class="dp-rec-chip' + (sDone ? ' done' : '') + '">' + MD.icon('sudoku', 13) + ' 스도쿠 ' + sTxt + '</span>' +
      '<span class="dp-rec-chip' + (gDone ? ' done' : '') + '">' + MD.icon('stoneBlack', 13) + ' 오목 ' + gTxt + '</span>' +
      '<span class="dp-rec-chip' + (ssDone ? ' done' : '') + '">' + MD.icon('shisensho', 13) + ' 사천성 ' + ssTxt + '</span>' +
      '<span class="dp-rec-chip streak' + (st > 0 ? ' done' : '') + '">' + MD.icon('flame', 13) + ' 연속 ' + st + '일</span>';
  }

  // =========================================================================
  // 5) 화면 — 스도쿠
  // =========================================================================
  var sdBoard = document.getElementById('dpSudokuBoard');
  var sdResult = document.getElementById('dpSudokuResult');
  var sdMsg = document.getElementById('dpSudokuMsg');
  var sdTech = document.getElementById('dpSudokuTechnique');
  var sdTriesEl = document.getElementById('dpSudokuTries');
  var sdState = { tries: 0, done: false };

  function renderSudoku() {
    if (!sdBoard || !sudokuPuzzle) return;
    var html = '';
    for (var i = 0; i < 81; i++) {
      var r = Math.floor(i / 9), c = i % 9;
      var v = sudokuPuzzle.given[i];
      var cls = ['dp-s-cell'];
      if (c % 3 === 2 && c !== 8) cls.push('b-right');
      if (r % 3 === 2 && r !== 8) cls.push('b-bottom');
      if (v) cls.push('given');
      else cls.push('empty');
      var txt = v ? String(v) : '';
      var aria = '행 ' + (r + 1) + ' 열 ' + (c + 1) + ', ' + (v ? '주어진 숫자 ' + v : '빈칸');
      html += '<button type="button" class="' + cls.join(' ') + '" data-i="' + i + '" aria-label="' + aria + '">' + txt + '</button>';
    }
    sdBoard.innerHTML = html;
  }
  function sdShowResult(kind, digit, unit, i) {
    if (!sdResult) return;
    var head = kind === 'naked' ? '오늘은 ‘단독 후보’를 발견했습니다!' : '오늘은 ‘숨은 단독 후보’를 발견했습니다!';
    var row = Math.floor(i / 9) + 1, col = i % 9 + 1;
    var why = kind === 'naked'
      ? '행 ' + row + ', 열 ' + col + ' 칸은 같은 행·열·3×3 박스에 이미 8가지 숫자가 차 있어 들어갈 수 있는 숫자가 ' + digit + ' 하나뿐이에요.'
      : (unit || '한 행·열·박스') + '에서 숫자 ' + digit + MD.josa(String(digit), '이') + ' 들어갈 수 있는 칸은 이곳 하나뿐이에요. 다른 빈칸은 같은 줄·박스에 이미 ' + digit + MD.josa(String(digit), '이') + ' 있어 들어갈 수 없어요.';
    sdResult.hidden = false;
    sdResult.className = 'dp-result ok';
    sdResult.innerHTML = '<b>정답! ' + head + '</b><span>' + why + ' (정답 숫자 ' + digit + ')</span>';
  }
  function sdWrong(i) {
    if (!sdBoard || !sudokuPuzzle) return;
    sdState.tries++;
    if (sdTriesEl) sdTriesEl.textContent = String(sdState.tries);
    var el = sdBoard.querySelector('.dp-s-cell[data-i="' + i + '"]');
    if (el) { el.classList.remove('wrong'); void el.offsetWidth; el.classList.add('wrong'); setTimeout(function () { el.classList.remove('wrong'); }, 520); }
    var cand = candidatesOf(sudokuPuzzle.given)[i];
    var n = POP[cand];
    if (sdMsg) sdMsg.textContent = '아직 확정할 수 없는 칸이에요 — 이 칸에 들어갈 수 있는 후보가 ' + (n > 1 ? n + '가지' : n + '가지(확정!)') + '예요. 행·열·3×3 박스에서 숫자가 하나만 남는 칸을 찾아보세요.';
  }
  function sdSuccess(silent) {
    if (!sdState.done) { sdState.tries++; if (sdTriesEl) sdTriesEl.textContent = String(sdState.tries); }
    sdState.done = true;
    var el = sdBoard.querySelector('.dp-s-cell[data-i="' + sudokuPuzzle.target + '"]');
    if (el) { el.classList.remove('empty'); el.classList.add('ok', 'revealed'); el.textContent = String(sudokuPuzzle.digit); }
    if (sdTech) sdTech.textContent = sudokuPuzzle.kind === 'naked' ? '단독 후보' : '숨은 단독 후보';
    if (sdMsg) sdMsg.textContent = '맞습니다! ' + (sudokuPuzzle.kind === 'naked' ? '단독 후보' : '숨은 단독 후보') + '로 확정된 칸이에요.';
    sdShowResult(sudokuPuzzle.kind, sudokuPuzzle.digit, sudokuPuzzle.unit, sudokuPuzzle.target);
    saveRecord('sudoku', { done: true, kind: sudokuPuzzle.kind, tries: sdState.tries });
    if (!silent) {
      MD.sound && MD.sound('win');
      MD.toast('🔢 오늘의 스도쿠 문제를 풀었습니다!');
      openDoneModal('sudoku');
    }
  }
  if (sdBoard) sdBoard.addEventListener('click', function (e) {
    var b = e.target.closest ? e.target.closest('.dp-s-cell') : null;
    if (!b || sdState.done || !sudokuPuzzle) return;
    var i = +b.dataset.i;
    if (sudokuPuzzle.given[i]) return;
    if (i === sudokuPuzzle.target) sdSuccess(); else sdWrong(i);
  });

  // =========================================================================
  // 6) 화면 — 오목
  // =========================================================================
  var goBoard = document.getElementById('dpGoBoard');
  var goResult = document.getElementById('dpGomokuResult');
  var goMsg = document.getElementById('dpGomokuMsg');
  var goTypeEl = document.getElementById('dpGomokuType');
  var goTriesEl = document.getElementById('dpGomokuTries');
  var goState = { tries: 0, done: false };

  function renderGomoku() {
    if (!goBoard || !gomokuPuzzle) return;
    var html = '';
    for (var r = 0; r < SIZE; r++) {
      for (var c = 0; c < SIZE; c++) {
        var v = gomokuPuzzle.grid[r * SIZE + c];
        var cls = ['dp-go-pt'];
        if (v === BLACK) cls.push('black');
        if (v === WHITE) cls.push('white');
        html += '<button type="button" class="' + cls.join(' ') + '" data-r="' + r + '" data-c="' + c + '" aria-label="' + coordName(r, c) + (v ? (v === BLACK ? ' 흑돌' : ' 백돌') : ' 빈 교차점') + '"></button>';
      }
    }
    goBoard.innerHTML = html;
  }
  function goSuccess(silent) {
    if (!goState.done) { goState.tries++; if (goTriesEl) goTriesEl.textContent = String(goState.tries); }
    goState.done = true;
    var t = gomokuPuzzle.target;
    var el = goBoard.querySelector('.dp-go-pt[data-r="' + t.r + '"][data-c="' + t.c + '"]');
    if (el) { el.classList.add('black', 'win'); }
    // 필승 2·3수: 예상 진행(상대의 막기 → 다음 수 …)을 판 위에 함께 보여 줍니다.
    if (gomokuPuzzle.seq && gomokuPuzzle.seq.length > 1) {
      for (var si = 1; si < gomokuPuzzle.seq.length; si++) {
        var sm = gomokuPuzzle.seq[si];
        var sr = Math.floor(sm.idx / SIZE), sc = sm.idx % SIZE;
        var se = goBoard.querySelector('.dp-go-pt[data-r="' + sr + '"][data-c="' + sc + '"]');
        if (!se) continue;
        se.classList.add(sm.p === BLACK ? 'black' : 'white');
        if (si === gomokuPuzzle.seq.length - 1) se.classList.add('win'); else se.classList.add('pv');
        se.setAttribute('aria-label', coordName(sr, sc) + (sm.p === BLACK ? ' 흑돌(예상 진행)' : ' 백돌(막기)'));
      }
    }
    if (goTypeEl) goTypeEl.textContent = gomokuPuzzle.typeName;
    if (goMsg) goMsg.textContent = '정답! ' + coordName(t.r, t.c) + ' — ' + gomokuPuzzle.typeName + ' 자리예요.';
    if (goResult) {
      goResult.hidden = false;
      goResult.className = 'dp-result ok';
      goResult.innerHTML = '<b>' + gomokuPuzzle.feedback + '</b><span>' + coordName(t.r, t.c) + ' — ' + gomokuPuzzle.explain + '</span>';
    }
    saveRecord('gomoku', { done: true, type: gomokuPuzzle.type, tries: goState.tries });
    if (!silent) {
      MD.sound && MD.sound('win');
      MD.toast('⚫ 오늘의 오목 문제를 풀었습니다!');
      openDoneModal('gomoku');
    }
  }
  function goWrong(el) {
    if (!el) return;
    goState.tries++;
    if (goTriesEl) goTriesEl.textContent = String(goState.tries);
    el.classList.remove('wrong'); void el.offsetWidth; el.classList.add('wrong');
    setTimeout(function () { el.classList.remove('wrong'); }, 520);
    if (goMsg) goMsg.textContent = '아직 결정적인 한 수가 아니에요 — 상대(백)와 내(흑) 돌이 이어지는 줄을 다시 살펴보세요.';
  }
  if (goBoard) goBoard.addEventListener('click', function (e) {
    var b = e.target.closest ? e.target.closest('.dp-go-pt') : null;
    if (!b || goState.done || !gomokuPuzzle) return;
    var r = +b.dataset.r, c = +b.dataset.c;
    if (gomokuPuzzle.grid[r * SIZE + c] !== EMPTY) return;
    if (r === gomokuPuzzle.target.r && c === gomokuPuzzle.target.c) goSuccess(); else goWrong(b);
  });

  // =========================================================================
  // 6b) 화면 — 사천성 (빠른 3분 짝 맞추기 · 20261226d)
  // =========================================================================
  var ssBoardEl = document.getElementById('dpSsBoard');
  var ssResult = document.getElementById('dpSsResult');
  var ssMsg = document.getElementById('dpSsMsg');
  var ssLeftEl = document.getElementById('dpSsLeft');
  var ssTimeEl = document.getElementById('dpSsTime');
  var ssTriesEl = document.getElementById('dpSsTries');
  var ssHintsEl = document.getElementById('dpSsHints');
  var ssHintBtn = document.getElementById('dpSsHint');
  var ssPresentNow = null;
  var ssState = { sel: -1, tries: 0, hints: 0, done: false, left: 0, t0: 0, elapsed: 0, turns: { 0: 0, 1: 0, 2: 0 }, timer: null };

  function ssFmt(sec) { sec = Math.max(0, Math.round(sec)); return Math.floor(sec / 60) + ':' + (sec % 60 < 10 ? '0' : '') + (sec % 60); }
  function ssClock() {
    if (ssState.done || !ssState.t0) return ssState.elapsed;
    return ssState.elapsed + Math.floor((Date.now() - ssState.t0) / 1000);
  }
  function ssPaintStatus() {
    if (ssLeftEl) ssLeftEl.textContent = String(ssState.done ? 0 : ssState.left);
    if (ssTimeEl) ssTimeEl.textContent = ssFmt(ssClock());
    if (ssTriesEl) ssTriesEl.textContent = String(ssState.tries);
    if (ssHintsEl) ssHintsEl.textContent = String(ssState.hints);
  }
  function ssStartClock() {
    if (ssState.t0 || ssState.done) return;
    ssState.t0 = Date.now();
    if (!ssState.timer) ssState.timer = setInterval(function () { if (ssState.done) { clearInterval(ssState.timer); ssState.timer = null; return; } ssPaintStatus(); }, 500);
  }
  function ssInitRuntime() {
    if (ssBoardEl) Array.prototype.forEach.call(ssBoardEl.querySelectorAll('.dp-ss-tile'), function (el) { el.classList.remove('sel', 'hint', 'gone', 'wrong'); });
    if (!ssPuzzle) return;
    ssPresentNow = ssPuzzle.present.slice();
    ssState.sel = -1; ssState.tries = 0; ssState.hints = 0; ssState.done = false;
    ssState.left = ssPuzzle.pairs; ssState.t0 = 0; ssState.elapsed = 0; ssState.turns = { 0: 0, 1: 0, 2: 0 };
    if (ssState.timer) { clearInterval(ssState.timer); ssState.timer = null; }
    ssPaintStatus();
  }
  function ssRender() {
    if (!ssBoardEl || !ssPuzzle) return;
    var html = '';
    for (var i = 0; i < SS_COLS * SS_ROWS; i++) {
      var r = Math.floor(i / SS_COLS), c = i % SS_COLS;
      var on = !!(ssPresentNow && ssPresentNow[i]);
      var kind = ssPuzzle.tileKind[i];
      var kdef = kind ? SS_KIND_BY[kind] : null;
      var cls = ['dp-ss-tile'];
      if (!on) cls.push('gone');
      html += '<button type="button" class="' + cls.join(' ') + '" data-i="' + i + '"' + (on ? '' : ' disabled') +
        ' aria-label="' + (on ? '행 ' + (r + 1) + ' 열 ' + (c + 1) + ' ' + (kdef ? kdef.name : '패') : '빈 칸') + '">' +
        (on && kdef ? kdef.face : '') + '</button>';
    }
    ssBoardEl.innerHTML = html;
  }
  function ssTileEl(i) { return ssBoardEl ? ssBoardEl.querySelector('.dp-ss-tile[data-i="' + i + '"]') : null; }
  function ssClearMarks() { if (!ssBoardEl) return; Array.prototype.forEach.call(ssBoardEl.querySelectorAll('.dp-ss-tile.hint'), function (el) { el.classList.remove('hint'); }); }
  function ssSummaryText() {
    var tr = ssState.turns || {};
    return (ssPuzzle ? ssPuzzle.pairs : 10) + '쌍 모두 찾기 — ' + ssFmt(ssState.elapsed) + ' 완성 · 직선 ' + (tr[0] || 0) + '쌍 · 한 번 꺾임 ' + (tr[1] || 0) + '쌍 · 두 번 꺾임 ' + (tr[2] || 0) + '쌍.';
  }
  function ssClick(i) {
    if (!ssPresentNow || ssState.done) return;
    if (!ssPresentNow[i]) return;
    ssClearMarks();
    if (ssState.sel === i) { ssState.sel = -1; var e0 = ssTileEl(i); if (e0) e0.classList.remove('sel'); if (ssMsg) ssMsg.textContent = '선택을 취소했어요 — 같은 패 두 장을 다시 골라 보세요.'; return; }
    ssStartClock();
    if (ssState.sel < 0) {
      ssState.sel = i;
      var e1 = ssTileEl(i); if (e1) e1.classList.add('sel');
      if (ssMsg) ssMsg.textContent = '첫 번째 패를 골랐어요 — 같은 패를 하나 더 골라 보세요.';
      ssPaintStatus(); return;
    }
    var a = ssState.sel, b = i;
    var ea = ssTileEl(a); if (ea) ea.classList.remove('sel');
    ssState.sel = -1;
    if (ssPuzzle.tileKind[a] !== ssPuzzle.tileKind[b]) {
      ssState.tries++;
      var eb = ssTileEl(b); if (eb) { eb.classList.remove('wrong'); void eb.offsetWidth; eb.classList.add('wrong'); }
      if (ssMsg) ssMsg.textContent = '다른 패예요 — 같은 그림의 패 두 장을 골라야 지울 수 있어요.';
      ssPaintStatus(); return;
    }
    var path = ssPathOf(ssPresentNow, a, b);
    if (!path) {
      ssState.tries++;
      var eb2 = ssTileEl(b); if (eb2) { eb2.classList.remove('wrong'); void eb2.offsetWidth; eb2.classList.add('wrong'); }
      var msg;
      if (Math.floor(a / SS_COLS) === Math.floor(b / SS_COLS)) {
        var row = Math.floor(a / SS_COLS), lo = Math.min(a % SS_COLS, b % SS_COLS), hi = Math.max(a % SS_COLS, b % SS_COLS), blk = 0;
        for (var cc = lo + 1; cc < hi; cc++) if (ssPresentNow[row * SS_COLS + cc]) blk++;
        msg = '같은 패지만 같은 가로줄 사이를 막고 있는 패가 ' + blk + '개 있어서 곧장 못 지워요 — 막은 패를 먼저 치우면 직선으로 이어져요.';
      } else if (a % SS_COLS === b % SS_COLS) {
        var col = a % SS_COLS, lo2 = Math.min(Math.floor(a / SS_COLS), Math.floor(b / SS_COLS)), hi2 = Math.max(Math.floor(a / SS_COLS), Math.floor(b / SS_COLS)), blk2 = 0;
        for (var rr2 = lo2 + 1; rr2 < hi2; rr2++) if (ssPresentNow[rr2 * SS_COLS + col]) blk2++;
        msg = '같은 패지만 같은 세로줄 사이를 막고 있는 패가 ' + blk2 + '개 있어서 곧장 못 지워요 — 막은 패를 먼저 치우거나 바깥 여백으로 돌아가 보세요.';
      } else {
        msg = '같은 패지만 지금은 두 번 이하로 꺾어 이을 길이 없어요 — 주변을 막은 패를 먼저 치우거나 바깥 여백으로 돌아가는 길을 찾아보세요.';
      }
      if (ssMsg) ssMsg.textContent = msg;
      ssPaintStatus(); return;
    }
    // 이어졌다 → 제거 + 왜 이 길로 이어지는지 설명
    ssState.tries++;
    var turns = ssTurnsOf(path);
    ssState.turns[turns] = (ssState.turns[turns] || 0) + 1;
    var reason = ssReason(a, b, path);
    var kname = SS_KIND_BY[ssPuzzle.tileKind[a]].name;
    ssPresentNow[a] = false; ssPresentNow[b] = false;
    ssState.left--;
    var ta = ssTileEl(a), tb = ssTileEl(b);
    [ta, tb].forEach(function (el) { if (el) { el.classList.add('gone'); el.disabled = true; el.classList.remove('sel'); el.innerHTML = ''; } });
    if (ssMsg) ssMsg.textContent = kname + ' 두 장을 지웠어요 — ' + reason;
    ssPaintStatus();
    if (ssState.left === 0) ssSuccess(false);
  }
  function ssFindPair() {
    if (!ssPresentNow) return null;
    var k, a, b, path, i, j;
    for (k = 0; k < ssPuzzle.solution.length; k++) { // 해법 순서에서 아직 남은 첫 쌍
      a = ssPuzzle.solution[k][0]; b = ssPuzzle.solution[k][1];
      if (ssPresentNow[a] && ssPresentNow[b]) { path = ssPathOf(ssPresentNow, a, b); if (path) return { a: a, b: b, path: path }; }
    }
    for (i = 0; i < SS_COLS * SS_ROWS; i++) {
      if (!ssPresentNow[i]) continue;
      for (j = i + 1; j < SS_COLS * SS_ROWS; j++) {
        if (!ssPresentNow[j] || ssPuzzle.tileKind[j] !== ssPuzzle.tileKind[i]) continue;
        path = ssPathOf(ssPresentNow, i, j);
        if (path) return { a: i, b: j, path: path };
      }
    }
    return null;
  }
  function ssShowHint() {
    if (!ssPresentNow || ssState.done) return;
    var p = ssFindPair();
    if (!p) { if (ssMsg) ssMsg.textContent = '지금은 이을 수 있는 쌍이 없어요.'; return; }
    ssClearMarks();
    var ea = ssTileEl(p.a), eb = ssTileEl(p.b);
    if (ea) ea.classList.add('hint');
    if (eb) eb.classList.add('hint');
    ssState.hints++;
    ssStartClock();
    var kn = SS_KIND_BY[ssPuzzle.tileKind[p.a]].name;
    if (ssMsg) ssMsg.textContent = '힌트: 반짝이는 ' + kn + ' 두 패를 보세요 — ' + ssReason(p.a, p.b, p.path) + ' (시도 횟수에는 넣지 않아요)';
    ssPaintStatus();
  }
  function ssSuccess(silent) {
    ssState.done = true;
    if (ssState.t0) { ssState.elapsed = ssClock(); ssState.t0 = 0; }
    if (ssState.timer) { clearInterval(ssState.timer); ssState.timer = null; }
    if (ssState.sel >= 0) { var e = ssTileEl(ssState.sel); if (e) e.classList.remove('sel'); ssState.sel = -1; }
    if (ssResult) {
      ssResult.hidden = false;
      ssResult.className = 'dp-result ok';
      ssResult.innerHTML = '<b>오늘의 사천성 완료! ' + ssPuzzle.pairs + '쌍을 모두 찾았어요</b><span>' + ssSummaryText() + '</span>';
    }
    if (ssMsg) ssMsg.textContent = '맞습니다! 남은 패 없이 모두 이었어요 — 3분 목표를 ' + (ssState.elapsed <= 180 ? '지켰어요.' : '넘겼지만 끝까지 완주했어요.');
    ssPaintStatus();
    if (!silent) {
      saveRecord('shisensho', { done: true, time: Math.max(0, Math.round(ssState.elapsed)), tries: ssState.tries, hints: ssState.hints,
        turns: { s: ssState.turns[0] || 0, o: ssState.turns[1] || 0, t: ssState.turns[2] || 0 } });
      MD.sound && MD.sound('win');
      MD.toast('🀄 오늘의 사천성 문제를 풀었습니다!');
      openDoneModal('shisensho');
    }
  }
  function ssRestore(rec) {
    // 이미 푼 날: 판을 모두 지운 모습으로 복원 + 결과 상자 표시
    ssState.done = true;
    ssState.elapsed = rec.time || 0;
    ssState.tries = rec.tries || 0; ssState.hints = rec.hints || 0;
    ssState.turns = { 0: (rec.turns && rec.turns.s) || 0, 1: (rec.turns && rec.turns.o) || 0, 2: (rec.turns && rec.turns.t) || 0 };
    ssState.left = 0; ssState.sel = -1; ssState.t0 = 0;
    if (ssPresentNow) for (var i = 0; i < ssPresentNow.length; i++) ssPresentNow[i] = false;
    ssRender();
    if (ssResult) {
      ssResult.hidden = false;
      ssResult.className = 'dp-result ok';
      ssResult.innerHTML = '<b>오늘의 사천성 완료! ' + ssPuzzle.pairs + '쌍을 모두 찾았어요</b><span>' + ssSummaryText() + '</span>';
    }
    if (ssMsg) ssMsg.textContent = '오늘의 사천성은 이미 완료했어요 — 내일 새 짝이 열립니다.';
    ssPaintStatus();
  }
  function ssSolve() {
    if (!ssPuzzle || ssState.done) return false;
    var guard = 0;
    while (ssState.left > 0 && guard++ < 40) {
      var found = null;
      for (var k = 0; k < ssPuzzle.solution.length; k++) {
        var a = ssPuzzle.solution[k][0], b = ssPuzzle.solution[k][1];
        if (ssPresentNow[a] && ssPresentNow[b] && ssPathOf(ssPresentNow, a, b)) { found = [a, b]; break; }
      }
      if (!found) { var p = ssFindPair(); if (!p) return false; found = [p.a, p.b]; }
      ssState.sel = -1;
      ssClick(found[0]); if (ssState.done) break;
      ssClick(found[1]);
    }
    return ssState.done;
  }
  if (ssBoardEl) ssBoardEl.addEventListener('click', function (e) {
    var b = e.target.closest ? e.target.closest('.dp-ss-tile') : null;
    if (!b || b.disabled) return;
    ssClick(+b.dataset.i);
  });
  if (ssHintBtn) ssHintBtn.addEventListener('click', ssShowHint);

  // =========================================================================
  // 7) 날짜 표시 · 탭 · 공유
  // =========================================================================
  var dpDate = document.getElementById('dpDate');
  if (dpDate) {
    var d = new Date(DK + 'T12:00:00');
    var wd = ['일', '월', '화', '수', '목', '금', '토'][d.getDay()];
    dpDate.textContent = MD.dateLabel(DK) + ' (' + wd + ')' + (IS_TODAY ? ' · 오늘의 문제' : ' · 지난 문제');
  }
  var tabS = document.getElementById('dpTabSudoku');
  var tabG = document.getElementById('dpTabGomoku');
  var tabSS = document.getElementById('dpTabShisensho');
  var panS = document.getElementById('dpPanelSudoku');
  var panG = document.getElementById('dpPanelGomoku');
  var panSS = document.getElementById('dpPanelShisensho');
  function selectTab(which) {
    var w = (which === 'gomoku' || which === 'shisensho') ? which : 'sudoku';
    if (tabS) { tabS.setAttribute('aria-selected', w === 'sudoku' ? 'true' : 'false'); tabS.classList.toggle('on', w === 'sudoku'); }
    if (tabG) { tabG.setAttribute('aria-selected', w === 'gomoku' ? 'true' : 'false'); tabG.classList.toggle('on', w === 'gomoku'); }
    if (tabSS) { tabSS.setAttribute('aria-selected', w === 'shisensho' ? 'true' : 'false'); tabSS.classList.toggle('on', w === 'shisensho'); }
    if (panS) panS.hidden = w !== 'sudoku';
    if (panG) panG.hidden = w !== 'gomoku';
    if (panSS) panSS.hidden = w !== 'shisensho';
  }
  if (tabS) tabS.addEventListener('click', function () { selectTab('sudoku'); });
  if (tabG) tabG.addEventListener('click', function () { selectTab('gomoku'); });
  if (tabSS) tabSS.addEventListener('click', function () { selectTab('shisensho'); });
  selectTab('sudoku');

  function shareUrl() { return MD.buildGameUrl('daily', { extra: { date: DK } }); }
  var dpShare = document.getElementById('dpShare');
  if (dpShare) dpShare.addEventListener('click', function () {
    var text = 'Hey, My Brain! 오늘의 3분 한 수 (' + MD.dateLabel(DK) + ') — 스도쿠 결정적 한 칸 · 오목 결정적 한 수 · 사천성 짝 맞추기에 도전해 보세요!\n' + shareUrl();
    MD.copyText(text).then(function (ok) {
      MD.toast(ok ? '🔗 오늘의 문제 링크를 복사했습니다 — 친구에게 붙여넣어 보내 보세요.' : '링크를 복사하지 못했어요.\n' + text);
    });
  });

  // =========================================================================
  // 8) 완료 모달 — 오늘의 문제 핵심 풀이 1줄 요약 + 결과 공유(공유 시트/클립보드) · 20261226b
  // =========================================================================
  var doneModal = document.getElementById('dpDoneModal');
  var doneBadge = document.getElementById('dpDoneBadge');
  var doneSummary = document.getElementById('dpDoneSummary');
  var doneMeta = document.getElementById('dpDoneMeta');
  var doneTab = 'sudoku';
  var GO_DONE_SUM = {
    block_open3: function (cn) { return '흑 ' + cn + ' — 상대의 열린 3을 막으면서 내 3줄을 잇는 유일한 자리예요.'; },
    block4: function (cn) { return '흑 ' + cn + ' — 상대가 다음 수에 5목을 완성할 수 있는 자리, 막을 곳은 이 한 곳뿐이에요.'; },
    make_four: function (cn) { return '흑 ' + cn + ' — 한 수로 열린 4목(또는 이중 4)을 만들어 다음 수에 반드시 이기는 자리예요.'; },
    win_five: function (cn) { return '흑 ' + cn + ' — 바로 5목을 완성하는 유일한 자리예요.'; },
    vcf2: function (cn) { return '흑 ' + cn + ' — 열린 4(또는 이중 4)를 만들어 다음 수에 5목, 2수 필승의 첫 수예요.'; },
    vcf3: function (cn) { return '흑 ' + cn + ' — 4목으로 막을 곳을 강제한 뒤 열린 4로 잇는 3수 필승의 첫 수예요.'; }
  };
  function shisenshoSummary() {
    if (!ssPuzzle) return '';
    var tr = ssState.turns || {};
    return ssPuzzle.pairs + '쌍 모두 찾기 — ' + ssFmt(ssState.elapsed) + ' · 직선 ' + (tr[0] || 0) + '쌍 · 한 번 꺾임 ' + (tr[1] || 0) + '쌍 · 두 번 꺾임 ' + (tr[2] || 0) + '쌍.';
  }
  var DONE_BADGE = { sudoku: '스도쿠 · 결정적 한 칸', gomoku: '오목 · 결정적 한 수', shisensho: '사천성 · 빠른 3분 짝 맞추기' };
  var DONE_OTHER = { sudoku: '오목 문제 풀기', gomoku: '사천성 문제 풀기', shisensho: '스도쿠 문제 풀기' };
  function dpNormalizeTab(t) { return (t === 'gomoku' || t === 'shisensho') ? t : 'sudoku'; }
  function sudokuSummary() {
    if (!sudokuPuzzle) return '';
    var i = sudokuPuzzle.target, row = Math.floor(i / 9) + 1, col = i % 9 + 1, d = sudokuPuzzle.digit;
    if (sudokuPuzzle.kind === 'naked') return '행 ' + row + ', 열 ' + col + ' 칸에 들어갈 숫자는 ' + d + ' 하나뿐 — 같은 행·열·3×3 박스에 이미 다른 숫자가 8개 차 있어요.';
    return (sudokuPuzzle.unit || '한 행·열·박스') + '에서 ' + d + MD.josa(String(d), '이') + ' 들어갈 칸은 행 ' + row + ', 열 ' + col + ' 한 곳뿐 — 다른 빈칸은 같은 줄·박스에 ' + d + MD.josa(String(d), '이') + ' 이미 있어요.';
  }
  function gomokuSummary() {
    if (!gomokuPuzzle) return '';
    var t = gomokuPuzzle.target, cn = coordName(t.r, t.c);
    var fn = GO_DONE_SUM[gomokuPuzzle.type];
    return fn ? fn(cn) : (cn + ' — ' + gomokuPuzzle.typeName + ' 자리예요.');
  }
  function dpTabSummary(tab) {
    if (tab === 'gomoku') return gomokuSummary();
    if (tab === 'shisensho') return shisenshoSummary();
    return sudokuSummary();
  }
  function dpTabTries(tab) {
    if (tab === 'gomoku') return goState.tries;
    if (tab === 'shisensho') return ssState.tries;
    return sdState.tries;
  }
  function doneShareText(tab) {
    var t = dpNormalizeTab(tab);
    var sum = dpTabSummary(t);
    var extra = t === 'shisensho' ? (' · 힌트 ' + ssState.hints + '회') : '';
    return 'Hey, My Brain! 오늘의 3분 한 수 — ' + MD.dateLabel(DK) + ' ' + DONE_BADGE[t] + ' 완료!\n' +
      sum + '\n시도 ' + dpTabTries(t) + '회' + extra + ' · ' + shareUrl();
  }
  function openDoneModal(tab) {
    if (!doneModal) return;
    doneTab = dpNormalizeTab(tab);
    if (doneBadge) doneBadge.textContent = DONE_BADGE[doneTab];
    if (doneSummary) doneSummary.textContent = dpTabSummary(doneTab);
    if (doneMeta) doneMeta.textContent = MD.dateLabel(DK) + ' · 시도 ' + dpTabTries(doneTab) + '회' + (doneTab === 'shisensho' ? ' · 힌트 ' + ssState.hints + '회' : '') + (IS_TODAY ? ' · 오늘의 문제' : ' · 지난 문제');
    var otherBtn = document.getElementById('dpDoneOther');
    if (otherBtn) otherBtn.textContent = DONE_OTHER[doneTab];
    MD.openModal(doneModal);
  }
  var doneClose = document.getElementById('dpDoneClose');
  if (doneClose) doneClose.addEventListener('click', function () { MD.closeModal(doneModal); });
  if (doneModal) doneModal.addEventListener('click', function (e) { if (e.target === doneModal) MD.closeModal(doneModal); });
  document.addEventListener('keydown', function (e) { if (e.key === 'Escape' && doneModal && !doneModal.hidden) MD.closeModal(doneModal); });
  var doneCopy = document.getElementById('dpDoneCopy');
  if (doneCopy) doneCopy.addEventListener('click', function () {
    var text = doneShareText(doneTab);
    MD.copyText(text).then(function (ok) {
      MD.toast(ok ? '📋 오늘의 결과를 복사했습니다 — 카톡·메시지에 붙여넣어 보내 보세요.' : '복사하지 못했어요.\n' + text);
    });
  });
  var doneShare = document.getElementById('dpDoneShare');
  if (doneShare) doneShare.addEventListener('click', function () {
    var text = doneShareText(doneTab);
    MD.shareWithApp(text, { title: 'Hey, My Brain! 오늘의 3분 한 수' }).then(function (how) {
      if (how === 'shared') MD.toast('📤 결과를 공유했습니다.');
      else if (how === 'copied') MD.toast('📋 결과를 복사했어요 — 카톡·메시지에 붙여넣어 보내 보세요.');
      else if (how === 'failed') MD.toast('공유하지 못했어요.\n' + text);
    });
  });
  var doneOther = document.getElementById('dpDoneOther');
  if (doneOther) doneOther.addEventListener('click', function () {
    var next = DONE_NEXT[doneTab] || 'sudoku';
    MD.closeModal(doneModal);
    selectTab(next);
    try { (document.getElementById(next === 'sudoku' ? 'dpPanelSudoku' : (next === 'gomoku' ? 'dpPanelGomoku' : 'dpPanelShisensho'))).scrollIntoView({ behavior: 'smooth', block: 'start' }); } catch (eScr) { /* noop */ }
  });
  var DONE_NEXT = { sudoku: 'gomoku', gomoku: 'shisensho', shisensho: 'sudoku' };

  // 초기화
  renderSudoku();
  renderGomoku();
  ssInitRuntime();
  ssRender();
  updateRecordText();
  // 이미 푼 문제는 기록을 표시
  (function restoreDone() {
    var rec = getRecords()[DK] || {};
    if (rec.sudoku && rec.sudoku.done && sudokuPuzzle) { sdState.done = true; sdState.tries = rec.sudoku.tries || 0; if (sdTriesEl) sdTriesEl.textContent = String(sdState.tries); sdSuccess(true); }
    if (rec.gomoku && rec.gomoku.done && gomokuPuzzle) { goState.done = true; goState.tries = rec.gomoku.tries || 0; if (goTriesEl) goTriesEl.textContent = String(goState.tries); goSuccess(true); }
    if (rec.shisensho && rec.shisensho.done && ssPuzzle) ssRestore(rec.shisensho);
  })();

  // 검증용 훅 (?test=1)
  if (/[?&]test=1\b/.test(window.location.search)) {
    window.__dpTest = {
      date: function () { return DK; },
      sudoku: function () { return sudokuPuzzle ? { target: sudokuPuzzle.target, digit: sudokuPuzzle.digit, kind: sudokuPuzzle.kind, unit: sudokuPuzzle.unit, clues: sudokuPuzzle.clues, given: sudokuPuzzle.given.slice() } : null; },
      gomoku: function () { return gomokuPuzzle ? { target: gomokuPuzzle.target, type: gomokuPuzzle.type, typeName: gomokuPuzzle.typeName, feedback: gomokuPuzzle.feedback, explain: gomokuPuzzle.explain, depth: gomokuPuzzle.depth || 1, seq: gomokuPuzzle.seq || null, grid: Array.prototype.slice.call(gomokuPuzzle.grid) } : null; },
      deduce: function () { return sudokuPuzzle ? deduceAll(sudokuPuzzle.given) : []; },
      shisensho: function () { return ssPuzzle ? { pairs: ssPuzzle.pairs, present: ssPresentNow ? ssPresentNow.slice() : ssPuzzle.present.slice(), tileKind: ssPuzzle.tileKind.slice(), solution: ssPuzzle.solution.map(function (p) { return [p[0], p[1]]; }) } : null; },
      ssState: function () { return { sel: ssState.sel, tries: ssState.tries, hints: ssState.hints, done: ssState.done, left: ssState.left, elapsed: ssState.elapsed, turns: { s: ssState.turns[0] || 0, o: ssState.turns[1] || 0, t: ssState.turns[2] || 0 } }; },
      ssHint: ssShowHint,
      ssFindPair: function () { var p = ssFindPair(); return p ? { a: p.a, b: p.b, turns: ssTurnsOf(p.path), reason: ssReason(p.a, p.b, p.path) } : null; },
      ssPath: function (a, b) { var p = ssPathOf(ssPresentNow, a, b); return p ? { turns: ssTurnsOf(p), reason: ssReason(a, b, p) } : null; },
      ssSolve: ssSolve,
      state: function () { return { sdTries: sdState.tries, sdDone: sdState.done, goTries: goState.tries, goDone: goState.done, ssTries: ssState.tries, ssDone: ssState.done, ssHints: ssState.hints }; },
      shareUrl: shareUrl,
      shareText: function () { return doneShareText(doneTab); },
      doneOpen: function () { return !!(doneModal && !doneModal.hidden); },
      doneSummary: function () { return doneSummary ? doneSummary.textContent : ''; },
      closeDone: function () { if (doneModal) MD.closeModal(doneModal); },
      selectTab: selectTab,
      records: function () { return getRecords(); },
      vcfCheck: function () {
        // 필승 2·3수 퍼즐 검증: 같은 깊이에서 이기는 첫 수가 정답 하나뿐인지 다시 계산
        if (!gomokuPuzzle || !gomokuPuzzle.grid) return null;
        var g = new Uint8Array(gomokuPuzzle.grid);
        var d = gomokuPuzzle.depth || 1;
        var w = vcfWinningMoves(g, d);
        var w2 = d > 2 ? vcfWinningMoves(g, d - 1) : [];
        return { n: w.length, move: w.length ? w[0].move : -1, target: gomokuPuzzle.target.r * SIZE + gomokuPuzzle.target.c, depth: w.length ? w[0].depth : 0,
          fewer: w2.length, blackFive: fivePoints(g, BLACK).length, whiteFive: fivePoints(g, WHITE).length };
      },
      _probeVcf: function (seed, type, n) {
        var t0 = (window.performance && performance.now) ? performance.now() : Date.now(), ok = 0, cnt = n || 5, out = [];
        for (var i = 0; i < cnt; i++) {
          var sd = (seed + Math.imul(i + 1, 2654435761)) >>> 0;
          var r = type === 'vcf3' ? makeGomokuVcf3(sd) : makeGomokuVcf2(sd);
          if (r) { ok++; if (out.length < 2) out.push({ type: r.type, depth: r.depth, target: coordName(r.target.r, r.target.c), seq: goSeqText(r.seq), explain: r.explain }); }
        }
        return { ok: ok, n: cnt, ms: Math.round(((window.performance && performance.now) ? performance.now() : Date.now()) - t0), out: out };
      },
      _probe2: function (seed) {
        var t0 = (window.performance && performance.now) ? performance.now() : Date.now();
        var rng = MD.mulberry32(seed >>> 0);
        var solution = fillSolution(rng);
        var puzzle = solution.slice();
        var order = []; for (var i = 0; i < 81; i++) order.push(i);
        MD.shuffle(order, rng);
        var clues = 81, maxClues = 42, minClues = 27;
        // 1) 표준 랜덤 제거로 기준 퍼즐(유일해 보장)
        for (var k = 0; k < order.length && clues > Math.max(minClues, 30); k++) {
          var idx = order[k]; if (!puzzle[idx]) continue;
          var b = puzzle[idx]; puzzle[idx] = 0;
          if (countSolutions(puzzle, 2) !== 1) puzzle[idx] = b; else clues--;
        }
        // 2) 단일 추론 칸이 정확히 1개가 되도록 지역 탐색: 후보 칸을 채워 되돌리거나 빈칸을 늘린다
        var steps = 0, blanks = []; for (var i2 = 0; i2 < 81; i2++) blanks.push(i2);
        while (steps++ < 300) {
          var ded = deduceAll(puzzle);
          if (ded.length === 1 && clues >= minClues && clues <= maxClues) {
            return { clues: clues, kind: ded[0].kind, steps: steps, ms: Math.round(((window.performance && performance.now) ? performance.now() : Date.now()) - t0) };
          }
          if (ded.length > 1) {
            // 추론 칸 중 하나를 주어진 숫자로 되돌린다(유일해는 유지됨)
            var pick = ded[Math.floor(rng() * ded.length)];
            if (puzzle[pick.i] === 0) { puzzle[pick.i] = solution[pick.i]; clues++; }
            // 가끔 다른 빈칸을 하나 더 비운다
            if (clues > maxClues || rng() < 0.25) {
              for (var tries = 0; tries < 12; tries++) {
                var ri = Math.floor(rng() * 81);
                if (puzzle[ri] === 0) continue;
                var bk = puzzle[ri]; puzzle[ri] = 0;
                if (countSolutions(puzzle, 2) === 1) { clues--; break; }
                puzzle[ri] = bk;
              }
            }
          } else { // ded.length === 0
            var moved = false;
            for (var tries2 = 0; tries2 < 30; tries2++) {
              var ri2 = Math.floor(rng() * 81);
              if (puzzle[ri2] === 0) continue;
              var bk2 = puzzle[ri2]; puzzle[ri2] = 0;
              if (countSolutions(puzzle, 2) === 1) { clues--; moved = true; break; }
              puzzle[ri2] = bk2;
            }
            if (!moved) break;
          }
        }
        return { clues: clues, kind: 'fail', steps: steps, ms: Math.round(((window.performance && performance.now) ? performance.now() : Date.now()) - t0) };
      },
      _probe: function (seed) {
        var rng = MD.mulberry32(seed >>> 0);
        var solution = fillSolution(rng);
        var puzzle = solution.slice();
        var order = []; for (var i = 0; i < 81; i++) order.push(i);
        MD.shuffle(order, rng);
        var clues = 81, out = [];
        for (var k = 0; k < order.length && clues > 22; k++) {
          var idx = order[k]; if (!puzzle[idx]) continue;
          var b = puzzle[idx]; puzzle[idx] = 0;
          if (countSolutions(puzzle, 2) !== 1) { puzzle[idx] = b; continue; }
          clues--;
          var d = deduceAll(puzzle);
          out.push(clues + ':' + d.length + (d.length === 1 ? d[0].kind.charAt(0) : ''));
        }
        return out.join(' ');
      }
    };
  }
})();
