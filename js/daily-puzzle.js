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

  var GO_TYPE_ORDER = ['block_open3', 'block4', 'make_four', 'win_five'];
  var GO_TYPE_NAME = { block_open3: '열린 3 막기', block4: '4 막기', make_four: '4 만들기', win_five: '5목 완성' };
  var GO_FEEDBACK = {
    block_open3: '오늘은 ‘열린 3 막기’ 수를 찾았습니다!',
    block4: '오늘은 ‘4 막기’ 수를 찾았습니다!',
    make_four: '오늘은 ‘4 만들기’ 수를 찾았습니다!',
    win_five: '오늘은 ‘5목 완성’ 수를 찾았습니다!'
  };
  var GO_EXPLAIN = {
    block_open3: '상대의 열린 3을 막으면서 동시에 내 3줄을 잇는 유일한 자리예요. 다른 쪽 끝을 막으면 내 돌을 키우지 못해 흐름을 빼앗겨요.',
    block4: '상대가 다음 수에 5목을 완성할 수 있는 자리예요. 막을 수 있는 곳은 이 한 곳뿐이에요.',
    make_four: '한 수로 열린 4목(또는 이중 4)을 만들어 다음 수에 반드시 이기는 자리예요.',
    win_five: '바로 5목을 완성하는 유일한 자리예요.'
  };

  function makeGomokuPuzzle(seed, dayNum) {
    var typeReq = GO_TYPE_ORDER[((dayNum % GO_TYPE_ORDER.length) + GO_TYPE_ORDER.length) % GO_TYPE_ORDER.length];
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
  // 3) 문제 만들기 (날짜 시드)
  // =========================================================================
  var dayNum = Math.floor(new Date(DK + 'T00:00:00Z').getTime() / 86400000);
  var sudokuPuzzle = makeSudokuPuzzle(MD.hashStr('daily3:sudoku:' + DK) >>> 0);
  var gomokuPuzzle = makeGomokuPuzzle(MD.hashStr('daily3:gomoku:' + DK) >>> 0, dayNum);

  // =========================================================================
  // 4) 완료 기록
  // =========================================================================
  function getRecords() { var r = MD.get(REC_KEY, {}); return (r && typeof r === 'object') ? r : {}; }
  function saveRecord(tab, payload) {
    var rec = getRecords();
    var dayBefore = rec[DK] && ((rec[DK].sudoku && rec[DK].sudoku.done) || (rec[DK].gomoku && rec[DK].gomoku.done));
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
      try { MD.addBrainXp(20, { reason: '3min', label: tab === 'sudoku' ? '3분 한 수 · 스도쿠' : '3분 한 수 · 오목' }); } catch (eXp) { /* noop */ }
    }
    updateRecordText();
    return rec;
  }
  function streakDays() {
    var rec = getRecords();
    function done(dk) { var r = rec[dk]; return r && ((r.sudoku && r.sudoku.done) || (r.gomoku && r.gomoku.done)); }
    var d = new Date(todayKey() + 'T12:00:00');
    if (!done(MD.dateKey(d))) d.setDate(d.getDate() - 1);
    var n = 0;
    for (var i = 0; i < 400; i++) {
      var k = MD.dateKey(d);
      if (done(k)) { n++; d.setDate(d.getDate() - 1); } else break;
    }
    return n;
  }
  function updateRecordText() {
    var el = document.getElementById('dpRecord');
    if (!el) return;
    var rec = getRecords()[DK] || {};
    var sDone = !!(rec.sudoku && rec.sudoku.done);
    var gDone = !!(rec.gomoku && rec.gomoku.done);
    var sTxt = sDone ? MD.icon('check', 13) : '—';
    var gTxt = gDone ? MD.icon('check', 13) : '—';
    var st = (MD.currentStreak ? MD.currentStreak() : 0) || streakDays();
    el.innerHTML = '<span class="dp-rec-label">' + (IS_TODAY ? '오늘의 완료' : MD.dateLabel(DK) + ' 완료') + '</span>' +
      '<span class="dp-rec-chip' + (sDone ? ' done' : '') + '">' + MD.icon('sudoku', 13) + ' 스도쿠 ' + sTxt + '</span>' +
      '<span class="dp-rec-chip' + (gDone ? ' done' : '') + '">' + MD.icon('stoneBlack', 13) + ' 오목 ' + gTxt + '</span>' +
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
  var panS = document.getElementById('dpPanelSudoku');
  var panG = document.getElementById('dpPanelGomoku');
  function selectTab(which) {
    var s = which !== 'gomoku';
    if (tabS) { tabS.setAttribute('aria-selected', s ? 'true' : 'false'); tabS.classList.toggle('on', s); }
    if (tabG) { tabG.setAttribute('aria-selected', s ? 'false' : 'true'); tabG.classList.toggle('on', !s); }
    if (panS) panS.hidden = !s;
    if (panG) panG.hidden = s;
  }
  if (tabS) tabS.addEventListener('click', function () { selectTab('sudoku'); });
  if (tabG) tabG.addEventListener('click', function () { selectTab('gomoku'); });
  selectTab('sudoku');

  function shareUrl() { return MD.buildGameUrl('daily', { extra: { date: DK } }); }
  var dpShare = document.getElementById('dpShare');
  if (dpShare) dpShare.addEventListener('click', function () {
    var text = 'Hey, My Brain! 오늘의 3분 한 수 (' + MD.dateLabel(DK) + ') — 스도쿠 결정적 한 칸 · 오목 결정적 한 수에 도전해 보세요!\n' + shareUrl();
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
    win_five: function (cn) { return '흑 ' + cn + ' — 바로 5목을 완성하는 유일한 자리예요.'; }
  };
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
  function doneShareText(tab) {
    var isS = tab !== 'gomoku';
    var sum = isS ? sudokuSummary() : gomokuSummary();
    var tries = isS ? sdState.tries : goState.tries;
    return 'Hey, My Brain! 오늘의 3분 한 수 — ' + MD.dateLabel(DK) + ' ' + (isS ? '스도쿠 · 결정적 한 칸' : '오목 · 결정적 한 수') + ' 완료!\n' +
      sum + '\n시도 ' + tries + '회 · ' + shareUrl();
  }
  function openDoneModal(tab) {
    if (!doneModal) return;
    doneTab = tab === 'gomoku' ? 'gomoku' : 'sudoku';
    var isS = doneTab === 'sudoku';
    if (doneBadge) doneBadge.textContent = isS ? '스도쿠 · 결정적 한 칸' : '오목 · 결정적 한 수';
    if (doneSummary) doneSummary.textContent = isS ? sudokuSummary() : gomokuSummary();
    if (doneMeta) doneMeta.textContent = MD.dateLabel(DK) + ' · 시도 ' + (isS ? sdState.tries : goState.tries) + '회' + (IS_TODAY ? ' · 오늘의 문제' : ' · 지난 문제');
    var otherBtn = document.getElementById('dpDoneOther');
    if (otherBtn) otherBtn.textContent = isS ? '오목 문제 풀기' : '스도쿠 문제 풀기';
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
    var next = doneTab === 'sudoku' ? 'gomoku' : 'sudoku';
    MD.closeModal(doneModal);
    selectTab(next);
    try { (document.getElementById(next === 'sudoku' ? 'dpPanelSudoku' : 'dpPanelGomoku')).scrollIntoView({ behavior: 'smooth', block: 'start' }); } catch (eScr) { /* noop */ }
  });

  // 초기화
  renderSudoku();
  renderGomoku();
  updateRecordText();
  // 이미 푼 문제는 기록을 표시
  (function restoreDone() {
    var rec = getRecords()[DK] || {};
    if (rec.sudoku && rec.sudoku.done && sudokuPuzzle) { sdState.done = true; sdState.tries = rec.sudoku.tries || 0; if (sdTriesEl) sdTriesEl.textContent = String(sdState.tries); sdSuccess(true); }
    if (rec.gomoku && rec.gomoku.done && gomokuPuzzle) { goState.done = true; goState.tries = rec.gomoku.tries || 0; if (goTriesEl) goTriesEl.textContent = String(goState.tries); goSuccess(true); }
  })();

  // 검증용 훅 (?test=1)
  if (/[?&]test=1\b/.test(window.location.search)) {
    window.__dpTest = {
      date: function () { return DK; },
      sudoku: function () { return sudokuPuzzle ? { target: sudokuPuzzle.target, digit: sudokuPuzzle.digit, kind: sudokuPuzzle.kind, unit: sudokuPuzzle.unit, clues: sudokuPuzzle.clues, given: sudokuPuzzle.given.slice() } : null; },
      gomoku: function () { return gomokuPuzzle ? { target: gomokuPuzzle.target, type: gomokuPuzzle.type, typeName: gomokuPuzzle.typeName, feedback: gomokuPuzzle.feedback, grid: Array.prototype.slice.call(gomokuPuzzle.grid) } : null; },
      deduce: function () { return sudokuPuzzle ? deduceAll(sudokuPuzzle.given) : []; },
      state: function () { return { sdTries: sdState.tries, sdDone: sdState.done, goTries: goState.tries, goDone: goState.done }; },
      shareUrl: shareUrl,
      shareText: function () { return doneShareText(doneTab); },
      doneOpen: function () { return !!(doneModal && !doneModal.hidden); },
      doneSummary: function () { return doneSummary ? doneSummary.textContent : ''; },
      closeDone: function () { if (doneModal) MD.closeModal(doneModal); },
      selectTab: selectTab,
      records: function () { return getRecords(); },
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
