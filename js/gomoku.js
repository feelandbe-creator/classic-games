// =========================================================================
// Hey, My Brain! — 오목 (Gomoku)
//  · 표준 15×15 바둑판(화점 5개) · AI 대전(초급·중급·고급) · 2인 로컬 대전
//  · 흑/백 선택(기본: 플레이어 흑 선공) · 렌주룰 금수 옵션(흑 3-3 · 4-4 · 장목 금지)
//  · 100% 자체 구현 AI 엔진: 패턴 가중치 평가(5목·열린 4·막힌 4·열린 3·막힌 3·열린 2)
//    + 위협 차단(승리/4목/열린 3) + 2~3수 미니맥스(후보수 정렬) · 연산 50~150ms
//  · 원목 바둑판 질감(테마 4종·다크 모드) · 입체 흑돌·백돌 · 마지막 착수 표시 점
//  · 찰진 바둑알 소리(MD.sound('stone')) · 무르기 · 전략 힌트(#hintBubble) · 5목 줄 하이라이트
//  · 승리 콘페티(MD.celebrate) + 결과 모달 · 100% 자체 코드 · 외부 이미지/라이브러리 없음
// =========================================================================
(function () {
  'use strict';
  var MD = window.MD;
  if (!MD) return;

  var SIZE = 15, EMPTY = 0, BLACK = 1, WHITE = 2;
  var DIRS = [[0, 1], [1, 0], [1, 1], [1, -1]];
  var COL_LETTERS = 'ABCDEFGHIJKLMNO';
  var LEVELS = {
    easy: { id: 'easy', name: '초급' },
    medium: { id: 'medium', name: '중급' },
    expert: { id: 'expert', name: '고급' }
  };

  function inB(r, c) { return r >= 0 && r < SIZE && c >= 0 && c < SIZE; }
  function coordName(r, c) { return COL_LETTERS.charAt(c) + (r + 1); }
  function stoneName(p) { return p === BLACK ? '흑' : (p === WHITE ? '백' : ''); }

  // -----------------------------------------------------------------------
  // 1) 패턴 평가 엔진 (100% 자체 구현)
  //    가운데에 내 돌을 놓은 9칸 창(center = X, 빈칸 = '.', 상대 = 'O', 밖 = '#')
  // -----------------------------------------------------------------------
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
    // 5칸 창에 내 돌 4 + 빈칸 1 (상대·경계 없음) → 한 수 뒤 5목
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
    // 빈칸 하나를 채워 '.XXXX.'(열린 4)가 되는가 → 열린 3
    for (var i = 0; i < s.length; i++) {
      if (s.charAt(i) !== '.') continue;
      var t = s.substring(0, i) + 'X' + s.substring(i + 1);
      if (t.indexOf('.XXXX.') !== -1) return true;
    }
    return false;
  }
  function wCanFour(s) {
    // 빈칸 하나를 채워 4목(다음 수 5목)이 되는가 → 3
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
  function emptyPattern() { return { five: 0, open4: 0, four: 0, open3: 0, three: 0, two: 0, score: 0 }; }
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
  function isDoubleThreat(a) { return a.open3 >= 2 || (a.four >= 1 && a.open3 >= 1); }
  function isStrong(a) { return isWinThreat(a) || isDoubleThreat(a); }
  function isBoardEmpty(grid) {
    for (var i = 0; i < grid.length; i++) if (grid[i]) return false;
    return true;
  }
  function candidateMoves(grid) {
    var mark = new Uint8Array(SIZE * SIZE), any = false, i, r, c, dr, dc, rr, cc;
    for (i = 0; i < grid.length; i++) {
      if (!grid[i]) continue;
      any = true;
      r = Math.floor(i / SIZE); c = i % SIZE;
      for (dr = -2; dr <= 2; dr++) {
        for (dc = -2; dc <= 2; dc++) {
          if (!dr && !dc) continue;
          rr = r + dr; cc = c + dc;
          if (rr < 0 || rr >= SIZE || cc < 0 || cc >= SIZE) continue;
          mark[rr * SIZE + cc] = 1;
        }
      }
    }
    var out = [];
    if (!any) return [[7, 7]];
    for (i = 0; i < mark.length; i++) if (mark[i] && !grid[i]) out.push([Math.floor(i / SIZE), i % SIZE]);
    return out;
  }

  // ---- 렌주룰(흑 금수) 판정 -------------------------------------------------
  // grid[r][c] 가 빈 칸일 때 흑이 (r,c)에 두는 수가 3-3 · 4-4 · 장목이면 forbidden
  function make11(grid, r, c, dr, dc, p) {
    var s = '';
    for (var k = -5; k <= 5; k++) {
      if (k === 0) { s += 'X'; continue; }
      var rr = r + dr * k, cc = c + dc * k;
      if (!inB(rr, cc)) { s += '#'; continue; }
      var v = grid[rr * SIZE + cc];
      s += v === EMPTY ? '.' : (v === p ? 'X' : 'O');
    }
    return s;
  }
  function runThrough(s, idx) {
    var n = 1, i = idx - 1, j = idx + 1;
    while (i >= 0 && s.charAt(i) === 'X') { n++; i--; }
    while (j < s.length && s.charAt(j) === 'X') { n++; j++; }
    return n;
  }
  function renjuCheck(grid, r, c) {
    // 흑 전용. grid 에는 아직 돌이 없어야 한다.
    var tmp = new Uint8Array(grid);
    tmp[r * SIZE + c] = BLACK;
    var overline = false, five = false, k;
    for (k = 0; k < 4; k++) {
      var s0 = make11(grid, r, c, DIRS[k][0], DIRS[k][1], BLACK);
      var len = runThrough(s0, 5);
      if (len === 5) five = true;
      else if (len >= 6) overline = true;
    }
    if (five && !overline) return { forbidden: false, five: true, reason: '' };
    if (overline) return { forbidden: true, five: false, reason: '장목(6목 이상)' };
    var fours = 0, threes = 0;
    for (k = 0; k < 4; k++) {
      var s = make11(grid, r, c, DIRS[k][0], DIRS[k][1], BLACK);
      var hasFour = false, hasOpen3 = false;
      for (var i = 0; i < s.length; i++) {
        if (s.charAt(i) !== '.') continue;
        var t = s.substring(0, i) + 'X' + s.substring(i + 1);
        if (!hasFour) {
          for (var w = 0; w + 5 <= t.length; w++) {
            if (t.substr(w, 5) !== 'XXXXX') continue;
            var before = w > 0 ? t.charAt(w - 1) : '#';
            var after = w + 5 < t.length ? t.charAt(w + 5) : '#';
            if (before !== 'X' && after !== 'X') { hasFour = true; break; }
          }
        }
        if (!hasOpen3 && t.indexOf('.XXXX.') !== -1) {
          for (var p2 = 0; p2 + 6 <= t.length; p2++) {
            if (t.substr(p2, 6) === '.XXXX.' && p2 + 1 <= 5 && 5 <= p2 + 4) { hasOpen3 = true; break; }
          }
        }
      }
      if (hasFour) fours++;
      if (hasOpen3) threes++;
    }
    if (fours >= 2) return { forbidden: true, five: false, reason: '4-4(이중 사)' };
    if (threes >= 2) return { forbidden: true, five: false, reason: '3-3(이중 삼)' };
    return { forbidden: false, five: false, reason: '' };
  }

  // ---- AI 착수 선택 ---------------------------------------------------------
  function scoreList(grid, p, opp, cand) {
    var list = [];
    for (var i = 0; i < cand.length; i++) {
      var r = cand[i][0], c = cand[i][1];
      var m = analyzeMove(grid, r, c, p);
      var t = analyzeMove(grid, r, c, opp);
      list.push({ r: r, c: c, m: m, t: t, ms: m.score, ts: t.score, heur: m.score + t.score * 0.95 });
    }
    return list;
  }
  function pickBest(list, fn) {
    var best = list[0], bv = -Infinity;
    for (var i = 0; i < list.length; i++) {
      var v = fn(list[i]);
      if (v > bv) { bv = v; best = list[i]; }
    }
    return best;
  }
  function filterLegal(list, grid, p, renju) {
    if (!renju || p !== BLACK) return list;
    var ok = [];
    for (var i = 0; i < list.length; i++) {
      if (!renjuCheck(grid, list[i].r, list[i].c).forbidden) ok.push(list[i]);
    }
    if (ok.length) return ok;
    // 모두 금수인 예외적 상황: 점수가 낮은 빈 칸 하나를 고른다
    var out = [];
    for (var r = 0; r < SIZE; r++) {
      for (var c = 0; c < SIZE; c++) {
        if (grid[r * SIZE + c]) continue;
        var m = analyzeMove(grid, r, c, p), t = analyzeMove(grid, r, c, 3 - p);
        out.push({ r: r, c: c, m: m, t: t, ms: m.score, ts: t.score, heur: m.score + t.score });
      }
    }
    out.sort(function (a, b) { return a.heur - b.heur; });
    return out.length ? [out[0]] : list;
  }
  function chooseMove(grid, p, level, renju) {
    var opp = 3 - p;
    if (isBoardEmpty(grid)) return renju && p === BLACK && renjuCheck(grid, 7, 7).forbidden ? { r: 7, c: 8 } : { r: 7, c: 7 };
    var cand = candidateMoves(grid);
    var list = scoreList(grid, p, opp, cand);
    list = filterLegal(list, grid, p, renju);

    // 1) 지금 바로 5목을 완성하는 수
    var wins = list.filter(function (x) { return x.m.five > 0; });
    if (wins.length) { var w = pickBest(wins, function (x) { return x.ms; }); return { r: w.r, c: w.c }; }
    // 2) 상대의 5목 완성 차단
    var oppWins = list.filter(function (x) { return x.t.five > 0; });
    if (oppWins.length) {
      if (level === 'easy' && Math.random() < 0.3) {
        // 초급은 가끔 상대의 5목을 놓친다
      } else {
        var b = pickBest(oppWins, function (x) { return x.ts + x.ms * 0.9; });
        return { r: b.r, c: b.c };
      }
    }
    if (level === 'easy') {
      // 초급: 공격 위주·낮은 수비 가중치·약간의 무작위성
      var noisy = list.map(function (x) {
        return { x: x, v: x.ms + x.ts * 0.3 + Math.random() * Math.max(420, x.ms * 0.65 + 250) };
      });
      noisy.sort(function (a, b2) { return b2.v - a.v; });
      return { r: noisy[0].x.r, c: noisy[0].x.c };
    }
    // 3) 내 즉승 위협(열린 4 · 이중 4) → 다음 수에 반드시 이긴다
    var myWinT = list.filter(function (x) { return isWinThreat(x.m); });
    if (myWinT.length) { var s1 = pickBest(myWinT, function (x) { return x.ms + x.ts * 0.2; }); return { r: s1.r, c: s1.c }; }
    // 4) 내 4목(상대의 응수를 강요하는 선수)
    var myFour = list.filter(function (x) { return x.m.four > 0; });
    if (myFour.length) { var c1 = pickBest(myFour, function (x) { return x.ms + x.ts * 0.4; }); return { r: c1.r, c: c1.c }; }
    // 5) 상대 즉승 위협(열린 4 · 이중 4) 차단
    var oppWinT = list.filter(function (x) { return isWinThreat(x.t); });
    if (oppWinT.length) {
      var bestOppBlock = pickBest(oppWinT, function (x) { return x.ts + x.ms * 0.55; });
      return { r: bestOppBlock.r, c: bestOppBlock.c };
    }
    // 6) 내 이중 열린 3(이중 위협)
    var myDouble = list.filter(function (x) { return isDoubleThreat(x.m); });
    if (myDouble.length) { var d1 = pickBest(myDouble, function (x) { return x.ms + x.ts * 0.3; }); return { r: d1.r, c: d1.c }; }
    // 7) 상대 이중 위협 차단
    var oppDouble = list.filter(function (x) { return isDoubleThreat(x.t); });
    if (oppDouble.length) {
      var d2 = pickBest(oppDouble, function (x) { return x.ts + x.ms * 0.55; });
      return { r: d2.r, c: d2.c };
    }
    // 8) 상대 4목 위협 차단
    var oppFour = list.filter(function (x) { return x.t.four > 0; });
    if (oppFour.length) {
      var blk = pickBest(oppFour, function (x) { return x.ts + x.ms * 0.5; });
      return { r: blk.r, c: blk.c };
    }
    // 9) 내 열린 3 만들기 — 상대의 열린 3 예비 동작을 막는 것보다 선수가 좋다
    var myOpen3 = list.filter(function (x) { return x.m.open3 > 0; });
    if (myOpen3.length) { var a1 = pickBest(myOpen3, function (x) { return x.ms + x.ts * 0.7; }); return { r: a1.r, c: a1.c }; }
    // 10) 상대 열린 3 위협(상대가 열린 2를 가지고 있음) → 가장 큰 자리를 먼저 막는다
    var oppOpen3 = list.filter(function (x) { return x.t.open3 > 0; });
    if (oppOpen3.length) {
      var blk3 = pickBest(oppOpen3, function (x) { return x.ts + x.ms * 0.6; });
      return { r: blk3.r, c: blk3.c };
    }
    // 8) 중급: 1수 휴리스틱 (+ 중앙 가중)
    function centerBias(x) { return -(Math.abs(x.r - 7) + Math.abs(x.c - 7)) * 4; }
    if (level !== 'expert') {
      var b2 = pickBest(list, function (x) { return x.heur + centerBias(x) + (x.m.four > 0 ? 20000 : 0); });
      return { r: b2.r, c: b2.c };
    }
    // 9) 고급: 상위 후보 10개로 3수 미니맥스(내 수 → 상대 최선 응수 → 내 후속 최선)
    list.sort(function (a, b3) { return (b3.heur + centerBias(b3)) - (a.heur + centerBias(a)); });
    var top = list.slice(0, 10);
    var best = top[0], bestVal = -Infinity;
    for (var ti = 0; ti < top.length; ti++) {
      var x0 = top[ti];
      grid[x0.r * SIZE + x0.c] = p;
      var oc = candidateMoves(grid);
      var oppBest = -1, oppBestCell = null;
      for (var oi = 0; oi < oc.length; oi++) {
        var om = analyzeMove(grid, oc[oi][0], oc[oi][1], opp);
        if (om.score > oppBest) { oppBest = om.score; oppBestCell = oc[oi]; }
      }
      var my2 = 0;
      if (oppBestCell) {
        grid[oppBestCell[0] * SIZE + oppBestCell[1]] = opp;
        var mc = candidateMoves(grid);
        for (var mi = 0; mi < mc.length; mi++) {
          var mm = analyzeMove(grid, mc[mi][0], mc[mi][1], p);
          if (mm.score > my2) my2 = mm.score;
        }
        grid[oppBestCell[0] * SIZE + oppBestCell[1]] = EMPTY;
      }
      grid[x0.r * SIZE + x0.c] = EMPTY;
      var val = x0.ms * 0.9 + my2 * 0.34 - oppBest * 1.08 + centerBias(x0) * 0.5;
      if (val > bestVal) { bestVal = val; best = x0; }
    }
    return { r: best.r, c: best.c };
  }

  function findWin(grid, r, c, p) {
    for (var k = 0; k < 4; k++) {
      var dr = DIRS[k][0], dc = DIRS[k][1];
      var cells = [[r, c]];
      var i;
      for (i = 1; inB(r + dr * i, c + dc * i) && grid[(r + dr * i) * SIZE + c + dc * i] === p; i++) cells.push([r + dr * i, c + dc * i]);
      for (i = 1; inB(r - dr * i, c - dc * i) && grid[(r - dr * i) * SIZE + c - dc * i] === p; i++) cells.unshift([r - dr * i, c - dc * i]);
      if (cells.length >= 5) return cells;
    }
    return null;
  }

  // -----------------------------------------------------------------------
  // 1-2) 🔍 한 판 되짚기 (복기) — 기록된 수순을 기존 평가 엔진으로 다시 계산
  //      · 내 수마다 ‘최선 대안(중급 1수 평가)’과 실제 수의 형세 차이를 계산해 가장 크게 기운 1~2수를 패착으로
  //      · 놓친 승리 수 / 상대 즉승 자리 허용 여부도 함께 표시
  // -----------------------------------------------------------------------
  var review = null;
  function positionScoreAfter(grid, r, c, p) {
    grid[r * SIZE + c] = p;
    var cand = candidateMoves(grid);
    var opp = 3 - p, bestOpp = 0, bestMe = 0;
    for (var i = 0; i < cand.length; i++) {
      var a = analyzeMove(grid, cand[i][0], cand[i][1], p);
      if (a.score > bestMe) bestMe = a.score;
      var b = analyzeMove(grid, cand[i][0], cand[i][1], opp);
      if (b.score > bestOpp) bestOpp = b.score;
    }
    grid[r * SIZE + c] = EMPTY;
    return bestMe * 0.5 - bestOpp * 1.05;
  }
  function analyzeHistoryForReview() {
    var hist = state.history, N = hist.length;
    var grid = new Uint8Array(SIZE * SIZE);
    var cands = [];
    for (var i = 0; i < N; i++) {
      var mv = hist[i], p = mv.p, opp = 3 - p;
      var consider = state.mode === 'two' || p === state.playerColor;
      if (consider) {
        var best = chooseMove(grid, p, 'medium', state.renju);
        if (best && (best.r !== mv.r || best.c !== mv.c)) {
          var bestA = analyzeMove(grid, best.r, best.c, p);
          var actualA = analyzeMove(grid, mv.r, mv.c, p);
          var reason = hintReason(grid, best.r, best.c, p);
          var actualScore = positionScoreAfter(grid, mv.r, mv.c, p);
          var bestScore = positionScoreAfter(grid, best.r, best.c, p);
          var loss = bestScore - actualScore;
          grid[mv.r * SIZE + mv.c] = p;
          var oppCand = candidateMoves(grid), oppFive = false;
          for (var k = 0; k < oppCand.length; k++) {
            if (analyzeMove(grid, oppCand[k][0], oppCand[k][1], opp).five > 0) { oppFive = true; break; }
          }
          grid[mv.r * SIZE + mv.c] = EMPTY;
          if (loss > 0) {
            cands.push({ step: i + 1, r: mv.r, c: mv.c, p: p, alt: { r: best.r, c: best.c }, loss: loss,
              missedWin: bestA.five > 0 && !actualA.five, oppFive: oppFive, reason: reason });
          }
        }
      }
      grid[mv.r * SIZE + mv.c] = p;
    }
    cands.sort(function (a, b) { return b.loss - a.loss; });
    var blunders = [];
    for (var q = 0; q < cands.length && blunders.length < 2; q++) {
      var cd = cands[q];
      if (cd.loss < 1500 && !cd.missedWin && !cd.oppFive) continue;
      blunders.push(cd);
    }
    blunders.sort(function (a, b) { return a.step - b.step; });
    return blunders;
  }
  function openReview() {
    if (!state || !state.over || !state.history || state.history.length < 2) {
      MD.toast('대국이 끝난 뒤에 한 판을 되짚어 볼 수 있어요.');
      return;
    }
    if (aiTimer) { clearTimeout(aiTimer); aiTimer = null; }
    MD.hideOverlay(overlay);
    MD.hideEndBanner();
    var hist = state.history, N = hist.length;
    var blunders = analyzeHistoryForReview();
    var byStep = {};
    blunders.forEach(function (b) { byStep[b.step] = b; });
    review = { grid: state.grid, last: state.lastMove, win: state.winLine, blunders: blunders, byStep: byStep };
    var b0 = blunders[0];
    var summary;
    if (b0) {
      summary = (b0.missedWin ? '놓친 승리 수: ' : '가장 크게 기운 패착: ') + b0.step + '번째 수 ' + coordName(b0.r, b0.c) + ' (' + stoneName(b0.p) + ') → 대신 ' + coordName(b0.alt.r, b0.alt.c) + MD.josa(coordName(b0.alt.r, b0.alt.c), '이') + ' 좋았어요.';
      if (b0.oppFive) summary += ' 이 수 뒤 상대가 바로 이길 수 있는 자리가 생겼어요. (' + b0.reason + ')';
    } else {
      summary = '패착으로 짚을 만큼 크게 기운 수는 없어요 — 흐름을 지키며 둔 한 판입니다.';
    }
    var points = blunders.map(function (b) { return { step: b.step, label: b.missedWin ? '놓친 승리' : '패착' }; });
    MD.openReview({
      total: N, start: b0 ? b0.step : N, unit: '수', summary: summary, points: points,
      onStep: function (step) { return renderReviewAt(step); },
      onClose: function () { closeReviewState(); }
    });
  }
  function closeReviewState() {
    if (!review) return;
    state.grid = review.grid; state.lastMove = review.last; state.winLine = review.win;
    review = null;
    render();
    if (state.over) MD.showEndBanner();
  }
  function renderReviewAt(step) {
    var hist = state.history, N = hist.length;
    var g = new Uint8Array(SIZE * SIZE);
    for (var i = 0; i < step; i++) { var m = hist[i]; g[m.r * SIZE + m.c] = m.p; }
    state.grid = g;
    state.lastMove = step > 0 ? { r: hist[step - 1].r, c: hist[step - 1].c } : null;
    state.winLine = (step === N) ? review.win : [];
    state.hint = null; state.preview = null;
    render();
    var b = review.byStep[step];
    if (b) {
      var pe = pointEls[b.r * SIZE + b.c]; if (pe) pe.classList.add('rev-blunder');
      var ae = pointEls[b.alt.r * SIZE + b.alt.c]; if (ae) ae.classList.add('rev-alt');
    }
    var note;
    if (step === 0) note = '시작 전 빈 판 — 다음 ▶ 버튼으로 첫 수부터 되짚어 볼 수 있어요.';
    else {
      var mv = hist[step - 1];
      note = step + '번째 수: ' + stoneName(mv.p) + ' ' + coordName(mv.r, mv.c);
      if (b) {
        note += ' — ' + (b.missedWin ? '놓친 승리 수! ' : '패착! ') + '빨간 테두리가 둔 자리, 초록 점선이 대안 ' + coordName(b.alt.r, b.alt.c) + ' — ' + b.reason;
        if (b.oppFive) note += ' 이 수 뒤 상대가 바로 이길 수 있는 자리가 생겼어요.';
      } else if (step === N && state.winner) {
        note += ' — ' + (state.winner === 0 ? '무승부로 대국 종료.' : stoneName(state.winner) + ' 5목 완성!');
      }
    }
    return note;
  }

  // 힌트 이유 한 줄
  function hintReason(grid, r, c, p) {
    var opp = 3 - p;
    var m = analyzeMove(grid, r, c, p);
    var t = analyzeMove(grid, r, c, opp);
    if (m.five) return '여기에 두면 5목이 완성돼 바로 이기는 자리예요.';
    if (t.five) {
      if (m.four || m.open3) return '상대의 5목 완성을 막으면서 동시에 내 ' + (m.four ? '4줄' : '3줄') + '을 잇는 자리예요.';
      return '상대가 다음 수에 5목을 완성하려 해요 — 지금 막아야 하는 자리예요.';
    }
    if (isWinThreat(m)) return '열린 4목(또는 이중 4)을 만들어 다음 수에 반드시 이기는 자리예요.';
    if (m.four) return '4목을 만들어 상대의 응수를 강요하는 자리예요.';
    if (isWinThreat(t)) return '상대의 열린 4목·이중 4 위협을 막아야 하는 자리예요.';
    if (isDoubleThreat(m)) return '이중 위협(열린 3 두 줄·4목+열린 3)을 만들어 승리로 이어 가는 자리예요.';
    if (isDoubleThreat(t)) return '상대의 이중 위협을 막아야 하는 자리예요.';
    if (t.four) return '상대의 4목 위협을 미리 막는 자리예요.';
    if (t.open3) {
      if (m.open3) return '상대의 열린 3을 막으면서 동시에 내 3줄을 잇는 자리예요.';
      return '상대의 열린 3을 막아야 하는 자리예요.';
    }
    if (m.open3) return '열린 3을 만들어 다음 수에 열린 4목으로 이어 가는 자리예요.';
    if (m.four) return '4목을 만들어 상대의 응수를 강요하는 자리예요.';
    if (m.three) return '3줄을 만들며 상대의 흐름을 막는 자리예요.';
    return '내 2·3줄을 키우며 상대의 흐름을 막는 자리예요.';
  }

  // -----------------------------------------------------------------------
  // 2) DOM · 상태
  // -----------------------------------------------------------------------
  var goWrap = document.getElementById('goWrap');
  var goFrame = document.getElementById('goFrame');
  var goBoard = document.getElementById('goBoard');
  var goPoints = document.getElementById('goPoints');
  var goLines = document.getElementById('goLines');
  var overlay = document.getElementById('overlay');
  var elMsg = document.getElementById('status-msg');
  var elMode = document.getElementById('stat-mode');
  var elMoves = document.getElementById('stat-moves');
  var elTime = document.getElementById('stat-time');
  var elWins = document.getElementById('stat-wins');
  var coordTop = document.getElementById('goCoordTop');
  var coordBottom = document.getElementById('goCoordBottom');
  var coordLeft = document.getElementById('goCoordLeft');
  var coordRight = document.getElementById('goCoordRight');

  var state = null;
  var pointEls = [];
  var aiTimer = null;
  var layoutTimer = null;
  var tickTimer = null;

  var SAVE_KEY = 'gomoku:save';
  var modePref = MD.get('gomoku:mode', 'ai') === 'two' ? 'two' : 'ai';
  var levelPref = LEVELS[MD.get('gomoku:level', 'medium')] ? MD.get('gomoku:level', 'medium') : 'medium';
  var colorPref = MD.get('gomoku:color', BLACK) === WHITE ? WHITE : BLACK;
  var renjuPref = !!MD.get('gomoku:renju', false);
  var coordsPref = MD.get('gomoku:coords', null);
  var coordsOn = (coordsPref === null) ? true : !!coordsPref;
  var twoTapPref = MD.get('gomoku:twotap', null);
  var twoTapOn = (twoTapPref === null) ? false : !!twoTapPref;

  function getElapsed() { return state ? state.elapsed + (state._t0 ? (Date.now() - state._t0) / 1000 : 0) : 0; }
  function startTimer() { if (state && !state._t0 && !state.over) state._t0 = Date.now(); }
  function stopTimer() { if (state) { state.elapsed = getElapsed(); state._t0 = null; } }
  function setMsg(t) { if (elMsg) elMsg.textContent = t; }
  function setDefaultMsg() {
    if (!state) return;
    if (state.mode === 'two') setMsg('흑부터 번갈아 두는 2인 대전입니다. 가로·세로·대각선으로 5목을 먼저 완성하면 이깁니다.');
    else if (state.turn === state.playerColor) setMsg('내 차례입니다 — 15×15 교차점을 눌러 돌을 놓으세요. (상대 AI: ' + LEVELS[state.level].name + ')');
    else setMsg('AI가 생각 중입니다…');
  }

  // ---------- 좌표 · 격자 SVG ----------
  function buildCoords() {
    var top = '', bot = '', left = '', right = '';
    for (var i = 0; i < SIZE; i++) {
      var ch = COL_LETTERS.charAt(i), num = String(i + 1);
      top += '<span>' + ch + '</span>';
      bot += '<span>' + ch + '</span>';
      left += '<span>' + num + '</span>';
      right += '<span>' + num + '</span>';
    }
    if (coordTop) coordTop.innerHTML = top;
    if (coordBottom) coordBottom.innerHTML = bot;
    if (coordLeft) coordLeft.innerHTML = left;
    if (coordRight) coordRight.innerHTML = right;
  }
  function buildLines() {
    if (!goLines) return;
    var html = '';
    for (var i = 0; i < SIZE; i++) {
      var p = 0.5 + i;
      html += '<line x1="0.5" y1="' + p + '" x2="14.5" y2="' + p + '"/>';
      html += '<line x1="' + p + '" y1="0.5" x2="' + p + '" y2="14.5"/>';
    }
    // 화점 5개 (귀 4 + 천원)
    var stars = [[3, 3], [3, 11], [11, 3], [11, 11], [7, 7]];
    for (var s = 0; s < stars.length; s++) {
      html += '<circle class="go-star" cx="' + (stars[s][1] + 0.5) + '" cy="' + (stars[s][0] + 0.5) + '" r="0.17"/>';
    }
    goLines.innerHTML = html;
  }
  function buildPoints() {
    if (!goPoints) return;
    pointEls = [];
    var html = '';
    for (var r = 0; r < SIZE; r++) {
      for (var c = 0; c < SIZE; c++) {
        html += '<button type="button" class="go-pt" data-r="' + r + '" data-c="' + c + '" aria-label="' + coordName(r, c) + ' 빈 교차점"><span class="go-stone"></span></button>';
      }
    }
    goPoints.innerHTML = html;
    pointEls = Array.prototype.slice.call(goPoints.querySelectorAll('.go-pt'));
  }

  // ---------- 새 게임 ----------
  function newGame(opts) {
    opts = opts || {};
    if (MD.isReviewOpen && MD.isReviewOpen()) MD.closeReview();
    MD.stopCelebrate();
    MD.clearEnded();
    if (aiTimer) { clearTimeout(aiTimer); aiTimer = null; }
    if (state && state.moves > 0 && !state.over) MD.resetStreak('gomoku');
    if (opts.mode) modePref = opts.mode === 'two' ? 'two' : 'ai';
    if (opts.level && LEVELS[opts.level]) levelPref = opts.level;
    if (opts.color) colorPref = opts.color === WHITE ? WHITE : BLACK;
    if (opts.daily != null) dailyMode = !!opts.daily;
    var dKey = opts.dailyKey || null;
    if (opts.mode || opts.level || opts.color || opts.daily != null) {
      MD.set('gomoku:mode', modePref);
      MD.set('gomoku:level', levelPref);
      MD.set('gomoku:color', colorPref);
    }
    var playerColor = modePref === 'two' ? BLACK : colorPref;
    state = {
      mode: modePref, level: levelPref, playerColor: playerColor, renju: renjuPref,
      daily: !!dailyMode, dailyKey: dailyMode ? (dKey || MD.dateKey()) : null, seed: (opts.seed != null ? (opts.seed >>> 0) : MD.freshSeed('gomoku', 1000000)), grid: new Uint8Array(SIZE * SIZE),
      turn: BLACK, history: [], lastMove: null,
      moves: 0, elapsed: 0, _t0: null, over: false, winner: 0, winLine: [],
      thinking: false, hint: null, preview: null, aiMs: 0
    };
    dailyMode = false;
    MD.cancelHintFlow && MD.cancelHintFlow();
    MD.hideOverlay(overlay);
    MD.hideHintBubble && MD.hideHintBubble();
    render();
    syncButtons();
    stats();
    setDefaultMsg();
    clearSave(); // 새 대국 시작 — 이전 대국의 자동 저장을 지웁니다(중단 상태는 첫 수부터 다시 저장).
    if (state.mode === 'ai' && state.playerColor === WHITE) scheduleAi();
  }
  var dailyMode = false;

  // ---------- 장면 저장 · 이어하기 ----------
  function sceneState() {
    if (!state) return null;
    return {
      v: 1, seed: state.seed, mode: state.mode, level: state.level, playerColor: state.playerColor, renju: !!state.renju,
      daily: !!state.daily, dailyKey: state.dailyKey || null, grid: Array.prototype.slice.call(state.grid),
      turn: state.turn, history: state.history.map(function (m) { return [m.r, m.c, m.p]; }),
      lastMove: state.lastMove ? { r: state.lastMove.r, c: state.lastMove.c } : null,
      moves: state.moves, elapsed: Math.round(getElapsed() * 10) / 10
    };
  }
  // 자동 저장용 — 장면 상태(수순 history = 무르기·복기 기록 포함) + 저장 시각
  function serializeSave() {
    var s = sceneState();
    if (!s) return null;
    s.savedAt = Date.now();
    return s;
  }
  function progressInfo() {
    if (!state || state.over || state.moves < 1) return null;
    var label = state.mode === 'two' ? '2인 대전' : 'AI ' + LEVELS[state.level].name;
    return { title: '오목', note: label + ' · ' + state.moves + '수 · ' + MD.fmtTime(getElapsed()), state: serializeSave() };
  }
  // 진행 상태를 localStorage(md:gomoku:save)에 자동 저장 (+ 홈 '하던 게임 이어하기' 진행 정보)
  function persistSave() {
    if (MD.tutorial && MD.tutorial.active()) return; // 배우기 중에는 자동 저장을 건드리지 않습니다(격리)
    if (!state) return;
    if (state.over) { clearSave(); return; }
    if (state.moves < 1) { clearSave(); return; } // 아직 한 수도 두지 않은 대국(무르기로 0수로 돌아온 경우 포함)은 저장하지 않습니다.
    try { window.localStorage.setItem('md:' + SAVE_KEY, JSON.stringify(serializeSave())); } catch (e) { /* 저장 불가 환경 무시 */ }
    var pi = progressInfo();
    if (pi) MD.saveProgressNow('gomoku', pi); else MD.clearProgress('gomoku');
  }
  function clearSave() {
    try { window.localStorage.removeItem('md:' + SAVE_KEY); } catch (e) { /* noop */ }
    MD.clearProgress('gomoku');
  }
  function restoreFromObject(o) {
    if (!o || typeof o !== 'object' || !Array.isArray(o.grid) || o.grid.length !== SIZE * SIZE) return false;
    if (aiTimer) { clearTimeout(aiTimer); aiTimer = null; }
    MD.stopCelebrate();
    var md = o.mode === 'two' ? 'two' : 'ai';
    var lv = LEVELS[o.level] ? o.level : levelPref;
    state = {
      mode: md, level: lv, playerColor: md === 'two' ? BLACK : (o.playerColor === WHITE ? WHITE : BLACK),
      renju: !!o.renju, daily: !!o.daily, dailyKey: o.daily ? (o.dailyKey || null) : null,
      seed: (o.seed != null ? (o.seed >>> 0) : 1), grid: new Uint8Array(o.grid),
      turn: o.turn === WHITE ? WHITE : BLACK,
      history: Array.isArray(o.history) ? o.history.map(function (m) { return { r: m[0] != null ? m[0] : m.r, c: m[1] != null ? m[1] : m.c, p: m[2] != null ? m[2] : m.p }; }) : [],
      lastMove: o.lastMove ? { r: o.lastMove.r, c: o.lastMove.c } : null,
      moves: o.moves || 0, elapsed: (typeof o.elapsed === 'number' && o.elapsed >= 0) ? o.elapsed : 0,
      _t0: (typeof o.elapsed === 'number' && o.elapsed > 0) ? Date.now() : null,
      over: false, winner: 0, winLine: [], thinking: false, hint: null, preview: null, aiMs: 0
    };
    MD.hideOverlay(overlay); MD.clearEnded();
    render(); syncButtons(); stats(); setDefaultMsg();
    persistSave();
    if (state.mode === 'ai' && state.turn !== state.playerColor) scheduleAi();
    return true;
  }

  function startDaily(dKey) {
    var dk = (typeof dKey === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(dKey)) ? dKey : null;
    newGame({ mode: 'ai', level: 'medium', color: BLACK, daily: true, dailyKey: dk });
  }

  // ---------- 반응형 크기 ----------
  function layout() {
    if (!state || !goFrame) return;
    var avail = goWrap ? goWrap.clientWidth : 360;
    if (!avail) avail = 360;
    var mobile = (window.innerWidth || 1024) <= 720;
    var pad = mobile ? 2 : 10;
    var labelW = coordsOn ? (mobile ? 14 : 22) : 0;
    var fitW = Math.floor((avail - pad * 2 - labelW) / SIZE);
    var topPx = 0;
    try { topPx = goWrap.getBoundingClientRect().top + (window.pageYOffset || window.scrollY || 0); } catch (e) { topPx = 0; }
    var vh = window.innerHeight || 800;
    if (!topPx || topPx < 0 || topPx > vh * 0.55) topPx = mobile ? 158 : 196;
    var extraH = (mobile ? 0 : 1) * 16 + (coordsOn ? (mobile ? 16 : 34) : 0) + (mobile ? 6 : 20);
    var land = MD.landscapeCompact && MD.landscapeCompact();
    var fitH;
    if (land) {
      // 가로 몰입 뷰: 좌표 라벨(위·아래)과 프레임 여백까지 포함해 화면 높이에 꼭 맞춥니다.
      var extraC = coordsOn ? 1.5 : 0.2;
      fitH = Math.floor((vh - 14) / (SIZE + extraC));
    } else {
      fitH = Math.floor((vh - topPx - extraH) / SIZE);
    }
    var maxCell = land ? 26 : (mobile ? 26 : ((MD.bigBoardOn && MD.bigBoardOn()) ? 46 : 40));
    var minCell = land ? 12 : (mobile ? 12 : 34);
    var cell = Math.max(minCell, Math.min(maxCell, fitW, fitH));
    goFrame.style.setProperty('--cell', cell + 'px');
    goFrame.dataset.cell = String(cell);
    goFrame.classList.toggle('no-coords', !coordsOn);
    layoutPoints(cell);
  }
  function layoutPoints(cell) {
    if (!goBoard) return;
    goBoard.style.width = (cell * SIZE) + 'px';
    goBoard.style.height = (cell * SIZE) + 'px';
    for (var i = 0; i < pointEls.length; i++) {
      var el = pointEls[i];
      el.style.left = ((i % SIZE) * cell) + 'px';
      el.style.top = (Math.floor(i / SIZE) * cell) + 'px';
      el.style.width = cell + 'px';
      el.style.height = cell + 'px';
    }
  }

  // ---------- 화면 그리기 ----------
  function render() {
    if (!state) return;
    layout();
    var winSet = {};
    if (state.winLine && state.winLine.length) {
      for (var w = 0; w < state.winLine.length; w++) winSet[state.winLine[w][0] * SIZE + state.winLine[w][1]] = true;
    }
    for (var i = 0; i < pointEls.length; i++) {
      var el = pointEls[i], r = Math.floor(i / SIZE), c = i % SIZE;
      var p = state.grid[i];
      var cls = 'go-pt';
      if (p) cls += p === BLACK ? ' black' : ' white';
      if (state.lastMove && state.lastMove.r * SIZE + state.lastMove.c === i) cls += ' last';
      if (winSet[i]) cls += ' win';
      if (state.hint && state.hint.r * SIZE + state.hint.c === i) cls += ' hint';
      if (!p && state.preview && state.preview.r === r && state.preview.c === c) cls += ' preview';
      el.className = cls;
      var stone = el.firstElementChild;
      if (p) {
        if (!stone) { stone = document.createElement('span'); stone.className = 'go-stone'; el.appendChild(stone); }
        stone.className = 'go-stone ' + (p === BLACK ? 'black' : 'white');
      } else if (stone) {
        el.removeChild(stone);
      }
      el.setAttribute('aria-label', coordName(r, c) + (p ? ' · ' + stoneName(p) + '돌' : ' · 빈 교차점'));
      el.setAttribute('aria-pressed', p ? 'true' : 'false');
    }
    stats();
  }
  function turnLabel() {
    if (!state) return '';
    if (state.over) return '대국 종료';
    if (state.thinking) return 'AI 생각 중…';
    return (state.turn === BLACK ? '흑' : '백') + ' 차례';
  }
  function stats() {
    if (!state) return;
    if (elMode) {
      var label = state.mode === 'two' ? '2인 대전' : ('AI ' + LEVELS[state.level].name + (state.playerColor === WHITE ? ' · 백 후공' : ' · 흑 선공'));
      if (state.daily) label = MD.dailyTag(state.dailyKey) + ' · ' + label;
      elMode.textContent = label + ' · ' + turnLabel();
    }
    if (elMoves) elMoves.textContent = String(state.moves);
    if (elTime) elTime.textContent = MD.fmtTime(getElapsed());
    if (elWins) {
      var st = MD.getStats().gomoku || {};
      elWins.textContent = (st.wins || 0) + '승 ' + (st.losses || 0) + '패';
    }
  }
  function syncButtons() {
    var ids = [['btn-mode-ai', state && state.mode === 'ai'], ['btn-mode-two', state && state.mode === 'two'],
      ['btn-lv-easy', state && state.level === 'easy'], ['btn-lv-medium', state && state.level === 'medium'], ['btn-lv-expert', state && state.level === 'expert'],
      ['btn-color-black', state && state.playerColor === BLACK], ['btn-color-white', state && state.playerColor === WHITE]];
    ids.forEach(function (it) {
      var b = document.getElementById(it[0]);
      if (b) b.setAttribute('aria-pressed', it[1] ? 'true' : 'false');
    });
    var rj = document.getElementById('btn-renju'); if (rj) { rj.setAttribute('aria-pressed', renjuPref ? 'true' : 'false'); rj.classList.toggle('on', renjuPref); }
    var co = document.getElementById('btn-coords'); if (co) { co.setAttribute('aria-pressed', coordsOn ? 'true' : 'false'); co.classList.toggle('on', coordsOn); }
    var tt = document.getElementById('btn-twotap'); if (tt) { tt.setAttribute('aria-pressed', twoTapOn ? 'true' : 'false'); tt.classList.toggle('on', twoTapOn); }
    if (goFrame) goFrame.classList.toggle('no-coords', !coordsOn);
    var lvSeg = document.getElementById('lvSeg'); if (lvSeg) lvSeg.classList.toggle('dim', state && state.mode === 'two');
  }

  // ---------- 착수 · 승리 ----------
  function applyMove(r, c, p) {
    state.grid[r * SIZE + c] = p;
    state.history.push({ r: r, c: c, p: p });
    state.moves++;
    state.lastMove = { r: r, c: c };
    state.hint = null;
    state.preview = null;
    MD.cancelHintFlow && MD.cancelHintFlow();
    MD.sound('stone');
    var line = findWin(state.grid, r, c, p);
    state.turn = 3 - p;
    render();
    if (line) { finish(p, line); return true; }
    if (state.moves >= SIZE * SIZE) { finish(0, []); return true; }
    persistSave();
    return false;
  }

  function scheduleAi() {
    if (!state || state.over || state.mode !== 'ai') return;
    var myState = state;
    state.thinking = true;
    state.aiT0 = (window.performance && performance.now) ? performance.now() : Date.now();
    render();
    if (aiTimer) clearTimeout(aiTimer);
    aiTimer = setTimeout(function () {
      aiTimer = null;
      if (!state || state !== myState || state.over || !state.thinking) return;
      if (state.mode !== 'ai' || state.turn === state.playerColor) { state.thinking = false; render(); return; }
      var p = state.turn;
      var mv = chooseMove(state.grid, p, state.level, state.renju);
      state.thinking = false;
      state.aiMs = Math.round(((window.performance && performance.now) ? performance.now() : Date.now()) - state.aiT0);
      if (!mv) { render(); return; }
      var ended = applyMove(mv.r, mv.c, p);
      if (!ended) { setDefaultMsg(); render(); }
    }, 40);
  }

  function onPoint(r, c) {
    if (!state || state.over) return;
    if (state.thinking) { MD.toast('AI가 생각 중입니다…'); return; }
    if (state.mode === 'ai' && state.turn !== state.playerColor) return;
    if (state.grid[r * SIZE + c]) { MD.sound('invalid'); return; }
    if (MD.hideHintBubble) MD.hideHintBubble();
    if (state.renju && state.turn === BLACK) {
      var rc = renjuCheck(state.grid, r, c);
      if (rc.forbidden) {
        MD.sound('invalid');
        var pe = pointEls[r * SIZE + c];
        if (pe) { pe.classList.remove('go-shake'); void pe.offsetWidth; pe.classList.add('go-shake'); setTimeout(function () { pe.classList.remove('go-shake'); }, 300); }
        setMsg('금수입니다 — 렌주룰에서 흑은 ' + rc.reason + ' 자리에 둘 수 없습니다. 다른 자리를 골라 주세요.');
        MD.toast('금수(' + rc.reason + ') — 흑은 이 자리에 둘 수 없습니다.');
        return;
      }
    }
    if (twoTapOn) {
      if (!state.preview || state.preview.r !== r || state.preview.c !== c) {
        state.preview = { r: r, c: c };
        state.hint = null;
        MD.sound('select');
        render();
        setMsg(coordName(r, c) + ' 미리보기 — 같은 자리를 한 번 더 누르면 착수합니다.');
        return;
      }
      state.preview = null;
    }
    state.hint = null;
    startTimer();
    var p = state.turn;
    var ended = applyMove(r, c, p);
    if (!ended) {
      if (state.mode === 'ai' && state.turn !== state.playerColor) scheduleAi();
      setDefaultMsg();
      render();
    }
  }

  function undo() {
    if (!state) return;
    if (state.over) { MD.toast('대국이 끝났습니다 — 새 게임을 시작해 주세요.'); return; }
    if (!state.history.length) { MD.toast('되돌릴 수 있는 수가 없습니다.'); return; }
    if (aiTimer) { clearTimeout(aiTimer); aiTimer = null; }
    state.thinking = false;
    state.hint = null;
    state.preview = null;
    if (state.mode === 'two') {
      var m = state.history.pop();
      state.grid[m.r * SIZE + m.c] = EMPTY;
      state.moves = Math.max(0, state.moves - 1);
      state.turn = m.p;
    } else {
      var removed = 0;
      while (state.history.length && removed < 2) {
        var m2 = state.history.pop();
        state.grid[m2.r * SIZE + m2.c] = EMPTY;
        state.moves = Math.max(0, state.moves - 1);
        removed++;
        if (m2.p === state.playerColor) break;
      }
      if (!state.history.length && state.playerColor === WHITE) {
        state.lastMove = null;
        state.turn = BLACK;
        MD.sound('undo');
        setMsg('무르기 — 첫 수를 되돌렸습니다. AI가 다시 시작합니다.');
        render();
        persistSave();
        scheduleAi();
        return;
      }
      state.turn = state.playerColor;
    }
    var last = state.history.length ? state.history[state.history.length - 1] : null;
    state.lastMove = last ? { r: last.r, c: last.c } : null;
    MD.sound('undo');
    setMsg('무르기 — 방금 둔 수를 되돌렸습니다.' + (state.mode === 'ai' ? ' (내 수와 AI 수를 함께)' : ''));
    render();
    persistSave();
  }

  function showHint() {
    if (!state || state.over) {
      if (state && state.over) MD.toast('대국이 끝났습니다 — 새 게임을 시작해 주세요.');
      return;
    }
    if (MD.hintBlocked && MD.hintBlocked()) { MD.toast('무힌트 챌린지 중에는 힌트를 쓸 수 없어요 — 챌린지를 끄면 다시 사용할 수 있어요.'); return; }
    state.hintUsed = true;
    if (state.thinking || (state.mode === 'ai' && state.turn !== state.playerColor)) {
      MD.sound('invalid');
      MD.toast('AI가 응수한 뒤에 힌트를 볼 수 있습니다.');
      return;
    }
    if (state.grid[7 * SIZE + 7] === EMPTY && isBoardEmpty(state.grid)) {
      state.hint = { r: 7, c: 7 };
      state.preview = null;
      MD.sound('select');
      var r0 = '첫 수는 중앙(천원, H8)이 가장 좋아요 — 사방으로 길을 열어 주는 자리예요.';
      var where0 = '천원(가운데 교차점, H8)을 보세요.';
      setMsg('힌트 1단계 · ' + where0);
      MD.hintFlow({
        where: where0, why: r0, answer: '중앙 H8에 ' + (state.turn === BLACK ? '흑' : '백') + '돌을 놓으세요.',
        onStep: function (step) {
          if (!state || state.over) return;
          state.hint = { r: 7, c: 7 }; render();
          if (step === 0) setMsg('힌트 1단계 · ' + where0);
          else if (step === 1) setMsg('힌트 2단계 · H8(천원) — ' + r0);
          else setMsg('힌트 3단계 · 중앙 H8에 돌을 놓으세요.');
        },
        onClose: function () { if (state && !state.over) { state.hint = null; render(); } }
      });
      render();
      return;
    }
    var mv = chooseMove(state.grid, state.turn, 'expert', state.renju);
    if (!mv) return;
    state.hint = { r: mv.r, c: mv.c };
    state.preview = null;
    MD.sound('select');
    var reason = hintReason(state.grid, mv.r, mv.c, state.turn);
    var cn = coordName(mv.r, mv.c);
    var where = cn + ' 교차점(청록색 고리를 두른 자리)을 보세요.';
    var answer = cn + '에 ' + (state.turn === BLACK ? '흑' : '백') + '돌을 놓으세요.';
    setMsg('힌트 1단계 · ' + where);
    MD.hintFlow({
      where: where, why: reason, answer: answer,
      onStep: function (step) {
        if (!state || state.over) return;
        state.hint = { r: mv.r, c: mv.c }; render();
        if (step === 0) setMsg('힌트 1단계 · ' + where);
        else if (step === 1) setMsg('힌트 2단계 · ' + cn + ' — ' + reason);
        else setMsg('힌트 3단계 · ' + answer);
      },
      onClose: function () { if (state && !state.over) { state.hint = null; render(); } }
    });
    render();
  }

  function finish(winner, line) {
    if (!state || state.over) return;
    stopTimer();
    state.over = true;
    state.winner = winner;
    state.winLine = line || [];
    state.hint = null;
    state.preview = null;
    state.thinking = false;
    MD.cancelHintFlow && MD.cancelHintFlow();
    clearSave();
    MD.markClearedSeed('gomoku', state.seed);
    var p = state.playerColor;
    var t = Math.round(state.elapsed);
    var wasDaily = state.daily;
    var isAi = state.mode === 'ai';
    var humanWin = winner !== 0 && (!isAi || winner === p);
    render();
    // 기록
    var winInfo = null;
    if (isAi && winner !== 0) {
      if (humanWin) winInfo = MD.recordWin('gomoku', { time: t, mode: state.level, daily: wasDaily, dateKey: wasDaily ? (state.dailyKey || undefined) : undefined, label: '오목 · AI ' + LEVELS[state.level].name + (wasDaily ? ' · ' + MD.dailyTag(state.dailyKey) : ''), score: MD.calcScore(t, state.moves), moves: state.moves, noHint: !state.hintUsed });
      else MD.recordLose('gomoku', { time: t, mode: state.level, label: '오목 · AI ' + LEVELS[state.level].name + (wasDaily ? ' · 오늘의 대결' : '') });
    }
    var st = MD.getStats().gomoku || {};
    var score = winner === 0 ? 0 : MD.calcScore(t, state.moves);
    var best = MD.bestSummary(winInfo);
    var icon, title, text, encourage = '';
    if (winner === 0) {
      icon = 'draw'; title = '무승부'; text = '225칸을 모두 채웠지만 5목이 나오지 않았습니다.';
      setMsg('무승부 — 판이 가득 찼습니다.');
    } else if (!isAi) {
      icon = winner === BLACK ? 'stoneBlack' : 'stoneWhite'; title = stoneName(winner) + ' 승리!';
      text = '5목을 완성했습니다 — ' + MD.fmtTime(t) + ' · ' + state.moves + '수';
      setMsg('축하합니다! ' + stoneName(winner) + MD.josa(stoneName(winner), '이') + ' 5목을 완성했습니다 — ' + MD.fmtTime(t) + ' · ' + state.moves + '수');
    } else if (humanWin) {
      icon = 'trophy'; title = '승리!';
      text = 'AI ' + LEVELS[state.level].name + MD.josa(LEVELS[state.level].name, '을') + ' 상대로 5목을 완성했습니다.';
      setMsg('축하합니다! AI ' + LEVELS[state.level].name + MD.josa(LEVELS[state.level].name, '을') + ' 이겼습니다 — ' + MD.fmtTime(t) + ' · ' + state.moves + '수');
    } else {
      icon = 'faceSad'; title = '아쉽게 패배';
      text = 'AI ' + LEVELS[state.level].name + MD.josa(LEVELS[state.level].name, '이') + ' 5목을 먼저 완성했습니다. 무르기·힌트로 다시 도전해 보세요.';
      encourage = '아깝다! 조금만 더 하면 이길 수 있었어요 — 이 게임 한 번 더로 같은 판에 다시 도전해 보세요.';
      setMsg('아쉽게 패배했습니다 — AI가 5목을 먼저 완성했습니다. 무르기·힌트로 다시 도전해 보세요.');
    }
    stats();
    var showModal = function () {
      if (!state || state.over !== true || state.winner !== winner) return;
      MD.showOverlay(overlay, {
        icon: icon, title: title, text: text,
        best: best,
        encourage: encourage || undefined,
        stats: [
          { label: '수', value: state.moves + '수' },
          { label: '시간', value: MD.fmtTime(t) },
          { label: '점수', value: MD.commaNum(score) + '점', cls: 'gold' },
          { label: isAi ? '전적' : '모드', value: isAi ? ((st.wins || 0) + '승 ' + (st.losses || 0) + '패') : '2인 대전' }
        ],
        buttons: MD.endModalButtons(overlay, {
          onNew: function () { newRandom(); },
          onReplay: function () { replaySame(); },
          extra: (function () {
            var ex = [];
            if (state && state.history && state.history.length >= 2) ex.push({ label: '🔍 한 판 되짚기', cls: '', onClick: function () { openReview(); } });
            if (humanWin && wasDaily) ex.push({ label: '📤 결과 공유', cls: '', onClick: function () {
              MD.shareDaily({ game: 'gomoku', gameName: '오목', seed: null, time: t, moves: state.moves, movesLabel: '수', dateKey: state.dailyKey, extra: 'AI ' + LEVELS[state.level].name + ' 격파' });
            } });
            return ex;
          })()
        })
      });
      MD.markEnded({
        daily: wasDaily,
        onNew: function () { newRandom(); },
        onReplay: function () { replaySame(); },
        onReview: function () { openReview(); }
      });
    };
    if (humanWin) MD.celebrate({ cascade: false, onDone: showModal });
    else showModal();
  }

  // ---------- 새 게임 버튼 ----------
  function newRandom() {
    newGame({ mode: modePref, level: levelPref, color: colorPref, daily: false });
  }
  // '이 게임 한 번 더' — 방금 끝낸 대국과 같은 모드·난이도·선공 색·렌주룰·시드(오늘의 대결 포함)로 처음부터 다시
  function replaySame() {
    if (!state) return;
    var md = state.mode, lv = state.level, pc = state.mode === 'two' ? BLACK : state.playerColor;
    var dl = !!state.daily, dk = state.dailyKey || null, sd = state.seed, rj = !!state.renju;
    if (rj !== renjuPref) { renjuPref = rj; MD.set('gomoku:renju', rj); }
    newGame({ mode: md, level: lv, color: pc, daily: dl, dailyKey: dk, seed: sd });
  }

  // ---------- 이벤트 ----------
  if (goPoints) {
    goPoints.addEventListener('click', function (e) {
      var b = e.target.closest ? e.target.closest('.go-pt') : null;
      if (!b) return;
      onPoint(+b.dataset.r, +b.dataset.c);
    });
  }
  function bindSeg(id, fn) {
    var b = document.getElementById(id);
    if (b) b.addEventListener('click', fn);
  }
  bindSeg('btn-mode-ai', function () { newGame({ mode: 'ai', level: levelPref, color: colorPref }); MD.toast('AI 대전 — ' + LEVELS[levelPref].name + (colorPref === WHITE ? ' · 내가 백(후공)' : ' · 내가 흑(선공)')); });
  bindSeg('btn-mode-two', function () { newGame({ mode: 'two' }); MD.toast('2인 대전 — 흑부터 번갈아 둡니다.'); });
  bindSeg('btn-lv-easy', function () { newGame({ mode: 'ai', level: 'easy' }); MD.toast('AI 초급과 새 대국을 시작합니다.'); });
  bindSeg('btn-lv-medium', function () { newGame({ mode: 'ai', level: 'medium' }); MD.toast('AI 중급과 새 대국을 시작합니다.'); });
  bindSeg('btn-lv-expert', function () { newGame({ mode: 'ai', level: 'expert' }); MD.toast('AI 고급과 새 대국을 시작합니다.'); });
  bindSeg('btn-color-black', function () { newGame({ mode: 'ai', level: levelPref, color: BLACK }); MD.toast('흑 선공 — 내가 먼저 둡니다.'); });
  bindSeg('btn-color-white', function () { newGame({ mode: 'ai', level: levelPref, color: WHITE }); MD.toast('백 후공 — AI(흑)가 먼저 둡니다.'); });
  var btnNew = document.getElementById('btn-new');
  var btnDaily = document.getElementById('btn-daily');
  var btnUndo = document.getElementById('btn-undo');
  var btnHint = document.getElementById('btn-hint');
  var btnRenju = document.getElementById('btn-renju');
  var btnCoords = document.getElementById('btn-coords');
  var btnTwoTap = document.getElementById('btn-twotap');
  if (btnNew) btnNew.addEventListener('click', newRandom);
  if (btnDaily) btnDaily.addEventListener('click', startDaily);
  if (btnUndo) btnUndo.addEventListener('click', undo);
  if (btnHint) btnHint.addEventListener('click', showHint);
  if (btnRenju) btnRenju.addEventListener('click', function () {
    renjuPref = !renjuPref;
    MD.set('gomoku:renju', renjuPref);
    if (state) state.renju = renjuPref;
    syncButtons();
    MD.toast(renjuPref ? '렌주룰 금수 ON — 흑은 3-3(이중 삼)·4-4(이중 사)·장목(6목 이상)을 둘 수 없습니다.' : '렌주룰 금수 OFF — 자유 오목(일반 오목) 규칙으로 둡니다.');
  });
  if (btnCoords) btnCoords.addEventListener('click', function () {
    coordsOn = !coordsOn;
    MD.set('gomoku:coords', coordsOn);
    syncButtons();
    render();
    MD.toast(coordsOn ? '좌표 표시 ON — A~O · 1~15 좌표를 보여 줍니다.' : '좌표 표시 OFF.');
  });
  if (btnTwoTap) btnTwoTap.addEventListener('click', function () {
    twoTapOn = !twoTapOn;
    MD.set('gomoku:twotap', twoTapOn);
    if (state) state.preview = null;
    syncButtons();
    render();
    MD.toast(twoTapOn ? '두 번 탭 확인 ON — 한 번 누르면 미리보기, 같은 자리를 다시 누르면 착수합니다.' : '두 번 탭 확인 OFF — 한 번 누르면 바로 착수합니다.');
  });
  MD.bindSoundToggle(document.getElementById('btn-sound'));

  window.addEventListener('resize', function () {
    if (!state) return;
    if (layoutTimer) clearTimeout(layoutTimer);
    layoutTimer = setTimeout(function () { layoutTimer = null; if (state) layout(); }, 100);
  });
  document.addEventListener('keydown', function (e) {
    if (e.target && /INPUT|TEXTAREA|SELECT/.test(e.target.tagName)) return;
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'z') { e.preventDefault(); undo(); return; }
    if (e.key === 'Escape' && state && state.preview) { state.preview = null; render(); }
  });
  tickTimer = setInterval(function () { if (state && state._t0 && !state.over && elTime) elTime.textContent = MD.fmtTime(getElapsed()); }, 500);

  // 초기화
  buildCoords();
  buildLines();
  buildPoints();
  // 선택형 챌린지(2026-12-24e): 3분 타임어택 종료·새 대국·이 판 다시
  MD.setChallengeHooks && MD.setChallengeHooks({
    freeze: function () {
      if (!state || state.over) return false;
      stopTimer(); state.over = true; state.winner = 0; state.winLine = [];
      state.hint = null; state.preview = null; state.thinking = false;
      MD.cancelHintFlow && MD.cancelHintFlow();
      clearSave(); render();
      return true;
    },
    onNew: function () { newRandom(); },
    onReplay: function () { replaySame(); }
  });

  // 오터치 방지: 3수 이상 진행 중인 대국에서 새 게임·오늘의 대결로 넘어갈 때 1회 확인
  MD.setRestartGuard(function () { return (state && !state.over && state.moves >= 3) ? state.moves : 0; });
  // 시작: ① 저장한 장면(?scene=) ② 공유 링크(?seed=&mode=&rules=&moves=&gen=1) ③ 이어하기(?resume=1) ④ 오늘의 대결·새 대국
  var didInit = false;
  var initScene = MD.takeSceneFromQuery('gomoku');
  if (initScene) {
    if (restoreFromObject(initScene.state)) setMsg('📌 저장한 장면을 불러왔습니다 — 이어서 두세요.');
    didInit = true;
  }
  var initShare = MD.shareQuery();
  if (!didInit && initShare.has) {
    var rules = (initShare.rules || '').split('-');
    var shRenju = rules.indexOf('renju') !== -1;
    var shWhite = rules.indexOf('white') !== -1;
    var shMode = initShare.mode === 'two' ? 'two' : 'ai';
    var shLevel = LEVELS[initShare.mode] ? initShare.mode : levelPref;
    var mvStr = MD.qStr('moves') || '';
    var hist = [];
    if (mvStr) {
      mvStr.split('.').forEach(function (tok, idx) {
        var v = parseInt(tok, 36);
        if (isFinite(v) && v >= 0 && v < SIZE * SIZE) hist.push([Math.floor(v / SIZE), v % SIZE, idx % 2 === 0 ? BLACK : WHITE]);
      });
    }
    var sg = new Uint8Array(SIZE * SIZE);
    hist.forEach(function (h) { sg[h[0] * SIZE + h[1]] = h[2]; });
    var lastM = hist.length ? { r: hist[hist.length - 1][0], c: hist[hist.length - 1][1] } : null;
    restoreFromObject({
      seed: initShare.seed, mode: shMode, level: shLevel, playerColor: shMode === 'two' ? BLACK : (shWhite ? WHITE : BLACK),
      renju: shRenju, daily: !!initShare.daily, dailyKey: initShare.daily || null, grid: Array.prototype.slice.call(sg),
      turn: hist.length % 2 === 0 ? BLACK : WHITE,
      history: hist.map(function (h) { return { r: h[0], c: h[1], p: h[2] }; }), lastMove: lastM, moves: hist.length, elapsed: 0
    });
    MD.toast('🔗 공유된 대국으로 시작했습니다 — 같은 자리에서 이어 둘 수 있어요.');
    didInit = true;
  }
  if (!didInit && MD.qStr('resume') === '1') {
    var pm = MD.getProgressMap();
    if (pm && pm.gomoku && pm.gomoku.state && restoreFromObject(pm.gomoku.state)) {
      MD.toast('↩ 하던 대국을 이어서 엽니다 — ' + (pm.gomoku.note || ''));
      didInit = true;
    }
  }
  // 자동 저장된 중단 상태(md:gomoku:save)가 있으면 즉시 이어서 재개
  if (!didInit) {
    var savedGame = MD.get(SAVE_KEY, null);
    if (savedGame && restoreFromObject(savedGame)) {
      var snote = progressInfo() ? progressInfo().note : '';
      setMsg('이어서 두기 — 자동 저장해 둔 대국을 불러왔습니다' + (snote ? ' (' + snote + ')' : '') + '.');
      MD.toast('↩ 자동 저장해 둔 대국을 이어서 엽니다' + (snote ? ' — ' + snote : ''));
      didInit = true;
    }
  }
  if (!didInit) {
    var initDaily = MD.dailyFromQuery();
    if (initDaily && initDaily !== MD.dateKey()) {
      startDaily(initDaily);
      MD.toast('📅 ' + MD.dateLabel(initDaily) + ' 대결 — 그날의 공용 대결을 불러왔습니다.');
    } else {
      newGame({ mode: modePref, level: levelPref, color: colorPref });
    }
  }

  // 막힌 장면 저장 · 공유 링크 제공자
  MD.setSceneProvider(function () {
    if (!state || state.over) return null;
    var label = state.mode === 'two' ? '2인 대전' : 'AI ' + LEVELS[state.level].name;
    return { game: 'gomoku', title: '오목', note: label + ' · ' + state.moves + '수 · ' + MD.fmtTime(getElapsed()), state: sceneState() };
  });
  MD.setShareInfo(function () {
    if (!state) return null;
    var label = state.mode === 'two' ? '2인 대전' : ('AI ' + LEVELS[state.level].name + (state.playerColor === WHITE ? ' · 백 후공' : ' · 흑 선공'));
    if (state.daily) label = MD.dailyTag(state.dailyKey) + ' · ' + label;
    var rl = [];
    if (state.renju) rl.push('renju');
    if (state.mode === 'ai' && state.playerColor === WHITE) rl.push('white');
    return { game: 'gomoku', gameName: '오목', seed: state.seed, mode: state.mode === 'two' ? 'two' : state.level, modeLabel: label,
      rules: rl.join('-') || undefined, daily: !!state.daily, dateKey: state.dailyKey || undefined,
      extra: { moves: state.history.map(function (m) { return (m.r * SIZE + m.c).toString(36); }).join('.') } };
  });
  window.addEventListener('pagehide', function () { if (state && !state.over) persistSave(); });
  document.addEventListener('visibilitychange', function () { if (document.hidden && state && !state.over) persistSave(); });

  // =====================================================================
  // 📖 배우기 — 오목 실전 인터랙티브 튜토리얼 (2026-12-24f)
  //  · 15×15 실제 판에서 흑(나)과 백(튜토리얼 응수)이 번갈아 두는 짧은 시나리오로
  //    돌 두기 → 열린 3 만들기 → 상대 3목 막기 → 열린 4(결정타)까지体験합니다.
  // =====================================================================
  var tutBusy = false;
  var tutTimers = [];
  function tutBuildState() {
    return {
      mode: 'two', level: 'easy', playerColor: BLACK, renju: false,
      daily: false, dailyKey: null, seed: 0, grid: new Uint8Array(SIZE * SIZE),
      turn: BLACK, history: [], lastMove: null,
      moves: 0, elapsed: 0, _t0: null, over: false, winner: 0, winLine: [],
      thinking: false, hint: null, preview: null, aiMs: 0, tut: true
    };
  }
  function tutClearTimers() {
    for (var i = 0; i < tutTimers.length; i++) clearTimeout(tutTimers[i]);
    tutTimers = [];
  }
  function tutWhiteReply(r, c) {
    tutBusy = true;
    tutTimers.push(setTimeout(function () {
      if (!state || !state.tut) return;
      var ended = applyMove(r, c, WHITE);
      tutBusy = false;
      if (!ended) { setMsg('상대(백)가 응수했습니다 — 이제 내 차례예요.'); render(); }
      if (MD.tutorial && MD.tutorial.active()) { try { MD.tutorial.sync && MD.tutorial.sync(); } catch (e) {} }
    }, 560));
  }
  var tutSaved = null;
  function tutEnter() {
    if (aiTimer) { clearTimeout(aiTimer); aiTimer = null; }
    MD.stopCelebrate();
    if (MD.cancelHintFlow) MD.cancelHintFlow();
    MD.hideOverlay(overlay);
    if (MD.hideHintBubble) MD.hideHintBubble();
    tutClearTimers(); tutBusy = false;
    tutSaved = { state: state };
    state = tutBuildState();
    render(); syncButtons(); stats();
    setMsg('배우기 — 반짝이는 교차점을 눌러 돌을 놓아 보세요.');
  }
  function tutExit() {
    tutClearTimers(); tutBusy = false;
    if (tutSaved) { state = tutSaved.state; tutSaved = null; }
    MD.hideOverlay(overlay); MD.hideHintBubble && MD.hideHintBubble();
    render(); syncButtons(); stats(); setDefaultMsg();
  }
  function tutRestart() {
    tutClearTimers(); tutBusy = false;
    state = tutBuildState();
    render(); syncButtons(); stats();
    setMsg('배우기 — 반짝이는 교차점을 눌러 돌을 놓아 보세요.');
  }
  function tutPlayReal() { newRandom(); }
  function tutIs(v) { return !!(state && state.tut && v); }
  function tutPt(r, c) { return goPoints ? goPoints.querySelector('.go-pt[data-r="' + r + '"][data-c="' + c + '"]') : null; }
  function tutCellOf(r, c) { return r * SIZE + c; }
  function tutStep2Target() { return tutPt(7, 7); }

  var tutSteps = [
    {
      tag: '돌 놓기',
      what: '반짝이는 판 한가운데(H8)를 눌러 검은 돌을 놓으세요.',
      why: '오목은 가로·세로·대각선 어느 쪽이든 내 돌 5개를 먼저 이으면 이겨요. 첫 수는 사방으로 길을 열 수 있는 한가운데가 좋아요.',
      targetLabel: '가운데 교차점(H8)',
      targets: function () { return tutBusy ? [] : tutPt(7, 7); },
      allow: function (el) { return !tutBusy && !!(el && el.closest && el.closest('.go-pt[data-r="7"][data-c="7"]')); },
      done: function () { return tutIs(state.grid[tutCellOf(7, 7)] === BLACK); },
      onDone: function () { tutWhiteReply(12, 5); },
      wrong: function () { return tutBusy ? '잠시만요. 상대(흰 돌)가 두는 중이에요.' : '지금은 반짝이는 가운데 칸(H8)을 눌러 검은 돌을 놓으세요.'; }
    },
    {
      tag: '돌 놓기',
      what: 'H8 바로 오른쪽 칸(I8)을 눌러 검은 돌을 한 개 더 놓으세요.',
      why: '가로로 두 개가 이어졌어요(2목). 세 개가 이어지면 상대는 양쪽 끝 중 한 곳을 막을 수밖에 없어요.',
      targetLabel: 'I8 교차점',
      targets: function () { return tutBusy ? [] : tutPt(7, 8); },
      allow: function (el) { return !tutBusy && !!(el && el.closest && el.closest('.go-pt[data-r="7"][data-c="8"]')); },
      done: function () { return tutIs(state.grid[tutCellOf(7, 8)] === BLACK); },
      onDone: function () { tutWhiteReply(13, 5); },
      wrong: function () { return tutBusy ? '잠시만요. 상대(흰 돌)가 두는 중이에요.' : '지금은 반짝이는 H8 바로 오른쪽 칸(I8)을 누르세요.'; }
    },
    {
      tag: '3목 만들기',
      what: 'H8 바로 왼쪽 칸(G8)을 눌러 가로로 3목을 만드세요.',
      why: '검은 돌 세 개가 가로로 이어지고 양쪽 끝이 모두 비었어요. 이렇게 양쪽 끝이 뚫린 3목은 다음 수에 어느 쪽 끝에 두어도 이길 수 있어 상대가 막기 어려워요.',
      targetLabel: 'G8 교차점',
      targets: function () { return tutBusy ? [] : tutPt(7, 6); },
      allow: function (el) { return !tutBusy && !!(el && el.closest && el.closest('.go-pt[data-r="7"][data-c="6"]')); },
      done: function () { return tutIs(state.grid[tutCellOf(7, 6)] === BLACK); },
      onDone: function () { tutWhiteReply(14, 5); },
      wrong: function () { return tutBusy ? '잠시만요. 상대(흰 돌)가 두는 중이에요.' : '지금은 반짝이는 H8 바로 왼쪽 칸(G8)을 눌러 3목을 만드세요.'; }
    },
    {
      tag: '상대 막기',
      what: '아래쪽의 흰 돌 세 개(세로 3목)를 막으세요. 반짝이는 칸(F12)을 눌러 검은 돌을 놓으세요.',
      why: '상대(흰 돌)가 세로로 3목을 만들었어요. 아래쪽 끝은 판의 벽이라 더 뻗을 수 없고, 위쪽 끝 F12 한 곳만 막으면 4목이 되지 못해요.',
      targetLabel: 'F12 교차점',
      targets: function () { return tutBusy ? [] : tutPt(11, 5); },
      allow: function (el) { return !tutBusy && !!(el && el.closest && el.closest('.go-pt[data-r="11"][data-c="5"]')); },
      done: function () { return tutIs(state.grid[tutCellOf(11, 5)] === BLACK); },
      onDone: function () { tutBusy = false; state.turn = BLACK; render(); },
      wrong: function () { return tutBusy ? '잠시만요. 상대(흰 돌)가 두는 중이에요.' : '지금은 반짝이는 아래쪽 흰 돌 3목의 위쪽 끝(F12)을 눌러 막으세요.'; }
    },
    {
      tag: '결정타 놓기',
      what: 'J8 칸을 눌러 양쪽 끝이 모두 열린 4목을 만드세요.',
      why: '양쪽 끝이 모두 비어 있는 4목을 만들면 이겨요. 상대가 한쪽을 막아도 다른 쪽에 5목을 완성할 수 있어요. (참고로 렌주룰에서는 검은 돌이 한 수로 양쪽 끝이 뚫린 3을 두 개 만들거나 4를 두 개 만드는 자리는 둘 수 없어요.)',
      targetLabel: 'J8 교차점',
      targets: function () { return tutBusy ? [] : tutPt(7, 9); },
      allow: function (el) { return !tutBusy && !!(el && el.closest && el.closest('.go-pt[data-r="7"][data-c="9"]')); },
      done: function () { return tutIs(state.grid[tutCellOf(7, 9)] === BLACK); },
      onDone: function () { tutBusy = false; },
      wrong: function () { return tutBusy ? '잠시만요. 상대(흰 돌)가 두는 중이에요.' : '지금은 반짝이는 J8 칸을 눌러 양쪽 끝이 열린 4목을 만드세요.'; }
    },
    { final: true, doneText: '돌 놓기, 양쪽 끝이 뚫린 3목 만들기, 상대 3목 막기, 양쪽 끝이 뚫린 4목 만들기까지 해 봤어요. 이제 실전 한 판을 시작해 보세요!' }
  ];

  MD.tutorial.register({
    game: 'gomoku', steps: tutSteps,
    mount: function () { return goBoard; },
    enter: tutEnter, exit: tutExit, restart: tutRestart, playReal: tutPlayReal
  });
  var btnLearn = document.getElementById('btn-learn');
  if (btnLearn) btnLearn.addEventListener('click', function () { MD.tutorial.toggle(); });

  // 검증용 훅 (?test=1 일 때만)
  if (/[?&]test=1\b/.test(window.location.search)) {
    window.__mdTest = {
      state: function () { return state; },
      grid: function () { return state ? Array.prototype.slice.call(state.grid) : []; },
      sceneState: function () { return sceneState(); },
      restoreObject: function (o) { return restoreFromObject(o); },
      coordName: coordName,
      newGame: function (opts) { newGame(opts || {}); },
      // 테스트용: 보드를 직접 구성한다. stones: [[r,c,p], ...], turn: 다음 차례 색
      setBoard: function (stones, turn, opts) {
        opts = opts || {};
        if (aiTimer) { clearTimeout(aiTimer); aiTimer = null; }
        var playerColor = opts.mode === 'two' ? BLACK : (opts.color === WHITE ? WHITE : BLACK);
        state = {
          mode: opts.mode === 'two' ? 'two' : 'ai', level: LEVELS[opts.level] ? opts.level : levelPref,
          playerColor: playerColor, renju: !!opts.renju, daily: false, seed: 1, grid: new Uint8Array(SIZE * SIZE),
          turn: turn || BLACK, history: [], lastMove: null, moves: 0, elapsed: 0, _t0: null,
          over: false, winner: 0, winLine: [], thinking: false, hint: null, preview: null, aiMs: 0
        };
        for (var i = 0; i < stones.length; i++) {
          var s = stones[i];
          state.grid[s[0] * SIZE + s[1]] = s[2];
          state.history.push({ r: s[0], c: s[1], p: s[2] });
          state.moves++;
          state.lastMove = { r: s[0], c: s[1] };
        }
        MD.hideOverlay(overlay);
        MD.clearEnded();
        render(); syncButtons(); stats();
      },
      play: function (r, c) { onPoint(r, c); },
      aiTurn: function () { if (state && !state.over && state.mode === 'ai') scheduleAi(); },
      aiMove: function () {
        if (!state || state.over) return null;
        var mv = chooseMove(state.grid, state.turn, state.level, state.renju);
        return mv;
      },
      aiTimed: function (level, p) {
        var t0 = (window.performance && performance.now) ? performance.now() : Date.now();
        var mv = chooseMove(state.grid, p || state.turn, level || 'expert', state.renju);
        return { r: mv.r, c: mv.c, ms: Math.round(((window.performance && performance.now) ? performance.now() : Date.now()) - t0) };
      },
      hint: function () { showHint(); },
      undo: function () { undo(); },
      finish: function (winner, line) { finish(winner, line || []); },
      renjuCheck: function (r, c) { if (!state) return null; return renjuCheck(state.grid, r, c); },
      analyze: function (r, c, p) { if (!state) return null; return analyzeMove(state.grid, r, c, p); },
      openReview: function () { openReview(); },
      closeReview: function () { if (MD.isReviewOpen()) MD.closeReview(); },
      reviewInfo: function () { return review ? { step: MD.isReviewOpen(), blunders: review.blunders.slice() } : null; }
    };
  }
})();
