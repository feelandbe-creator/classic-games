// =========================================================================
// Hey, My Brain! — 지뢰찾기 (Minesweeper)
// 초급(9×9·10) · 중급(16×16·40) · 고급(30×16·99)
// 첫 클릭 안전 보장 · 우클릭 깃발 · 모바일 깃발 모드 · 타이머 · 남은 지뢰
// =========================================================================
(function () {
  'use strict';
  var MD = window.MD;
  if (!MD) return;

  var msScroll = document.getElementById('msScroll');
  var msBoard = document.getElementById('msBoard');
  var overlay = document.getElementById('overlay');
  var elMsg = document.getElementById('status-msg');
  var elLevel = document.getElementById('stat-level');
  var elMines = document.getElementById('stat-mines');
  var elTime = document.getElementById('stat-time');
  var elWins = document.getElementById('stat-wins');
  var btnFlag = document.getElementById('btn-flag');
  var faceBtn = document.getElementById('ms-face');
  var btnBeginner = document.getElementById('btn-beginner');
  var btnInter = document.getElementById('btn-intermediate');
  var btnExpert = document.getElementById('btn-expert');
  var btnHint = document.getElementById('btn-hint');
  var btnDaily = document.getElementById('btn-daily');
  var msWrap = document.getElementById('msWrap');
  var msHint = document.getElementById('msScrollHint');
  var msHintText = document.getElementById('msScrollHintText');
  var msHintGo = document.getElementById('msScrollHintGo');

  var MODES = {
    beginner: { name: '초급', w: 9, h: 9, mines: 10, maxCell: 42 },
    intermediate: { name: '중급', w: 16, h: 16, mines: 40, maxCell: 36 },
    expert: { name: '고급', w: 30, h: 16, mines: 99, maxCell: 32 }
  };
  var MINE_SVG = '<svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><circle cx="12" cy="12" r="5"/><rect x="11" y="2" width="2" height="20" rx="1"/><rect x="2" y="11" width="20" height="2" rx="1"/><rect x="11" y="2" width="2" height="20" rx="1" transform="rotate(45 12 12)"/><rect x="11" y="2" width="2" height="20" rx="1" transform="rotate(-45 12 12)"/><circle cx="10.2" cy="10.2" r="1.3" fill="#fff" opacity=".75"/></svg>';
  var FLAG_SVG = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M6 21V4"/><path d="M6 4h11l-2.5 4L17 12H6" fill="currentColor"/><path d="M3.5 21h9"/></svg>';

  var modePref = MODES[MD.get('minesweeper:mode', 'beginner')] ? MD.get('minesweeper:mode', 'beginner') : 'beginner';
  var state = null;
  var tickTimer = null;
  var SAVE_KEY = 'minesweeper:save';

  // 🧭 추측 없는 판(No-Guess) — 기본 ON (localStorage md:minesweeper:noguess)
  var ngRaw = MD.get('minesweeper:noguess', null);
  var noGuessOn = !(ngRaw === false || ngRaw === 0 || ngRaw === '0' || ngRaw === 'off');
  var optNoGuess = document.getElementById('opt-noguess');
  function syncNoGuessBtn() {
    if (!optNoGuess) return;
    optNoGuess.setAttribute('aria-pressed', noGuessOn ? 'true' : 'false');
    optNoGuess.classList.toggle('on', noGuessOn);
  }

  function getElapsed() { return state ? state.elapsed + (state._t0 ? (Date.now() - state._t0) / 1000 : 0) : 0; }
  function stopTimer() { if (state) { state.elapsed = getElapsed(); state._t0 = null; } }

  // '이 게임 한 번 더' — 방금 끝낸 판과 같은 난이도·시드·규칙(추측 없는 판 여부)으로 처음부터 다시
  function replaySame() {
    if (!state) return;
    var md = state.mode, sd = state.seed;
    var wasDaily = !!state.daily, dk = state.dailyKey || null;
    var wasNoGuess = !!state.noguessMode;
    noGuessOn = wasNoGuess;
    MD.set('minesweeper:noguess', wasNoGuess ? '1' : '0');
    syncNoGuessBtn();
    if (wasDaily) newGame('beginner', { seed: sd, daily: true, dailyKey: dk });
    else newGame(md, { seed: sd });
  }
  // 오늘의 도전(20261226d) — 날짜(YYYY-MM-DD) 시드로 만든 초급 9×9·지뢰 10개 고정 판.
  //  · 같은 날에는 누가 풀어도 같은 지뢰 배치(가운데 시작 칸 index 40 기준)가 열립니다.
  //  · 시작 칸과 주변 8칸은 지뢰가 없고(newGame 에서 자동 공개) 추측 없는 판(logicSolve 통과)만 만듭니다.
  var DAILY_MODE = 'beginner';
  function dailyStartIdx() { return Math.floor(state.h / 2) * state.w + Math.floor(state.w / 2); }
  function dailySeedOf(dk) { return MD.dailySeedInt('minesweeper', dk || MD.dateKey()) >>> 0; }
  function startDaily(dk) {
    dk = dk || MD.dateKey();
    newGame(DAILY_MODE, { seed: MD.dailyNumber('minesweeper', dk), daily: true, dailyKey: dk });
  }
  function newGame(modeKey, opts) {
    opts = opts || {};
    var isDaily = !!opts.daily;
    if (!isDaily && MODES[modeKey]) modePref = modeKey;
    var baseMode = isDaily ? DAILY_MODE : (MODES[modeKey] ? modeKey : modePref);
    var cfg = MODES[baseMode];
    var cells = [];
    for (var i = 0; i < cfg.w * cfg.h; i++) cells.push({ mine: false, adj: 0, revealed: false, flagged: false });
    state = {
      mode: baseMode, w: cfg.w, h: cfg.h, mines: cfg.mines, cells: cells,
      seed: (opts.seed != null ? (opts.seed >>> 0) : MD.freshSeed('minesweeper', 1000000)),
      daily: isDaily, dailyKey: isDaily ? (opts.dailyKey || MD.dateKey()) : null,
      started: false, over: false, won: false, flags: 0, revealedCount: 0,
      exploded: -1, elapsed: 0, _t0: null, flagMode: state ? state.flagMode : false, hint: -1, hintAction: 'safe',
      noguess: false, noguessMode: false, genAttempts: 0, genMs: 0, firstIdx: -1, poolUsed: false
    };
    MD.cancelHintFlow && MD.cancelHintFlow();
    MD.clearEnded();
    MD.hideOverlay(overlay);
    if (msScroll) msScroll.scrollLeft = 0; // 새 판은 왼쪽 처음부터(모바일 가로 스크롤 안내와 함께)
    render();
    stats();
    var baseMsg = '첫 칸을 누르면 지뢰가 배치됩니다. 첫 클릭(주변 8칸 포함)은 항상 안전합니다.';
    if (noGuessOn) baseMsg += ' 🧭 추측 없는 판(No-Guess): 운에 맡기는 50:50 없이 논리만으로 끝까지 풀 수 있는 배치만 냅니다.';
    if (isRotated()) setMsg('고급 30×16 보드를 세로 화면에 맞게 16열 × 30행 세로 배치로 자동 회전했습니다. ' + baseMsg);
    else setMsg(baseMsg);
    syncButtons();
    clearSave(); // 새 판 시작 — 이전 판의 자동 저장을 지웁니다(중단 상태는 첫 클릭·깃발부터 다시 저장).
    if (isDaily) {
      // 시작 칸(가운데)과 주변 8칸을 자동으로 열어 둔 채 시작합니다 — 누구나 같은 출발점, 첫 클릭 안전 보장.
      reveal(dailyStartIdx());
      var dcfg = MODES[state.mode];
      setMsg('📅 ' + MD.dailyTag(state.dailyKey) + ' — ' + dcfg.name + ' ' + dcfg.w + '×' + dcfg.h + '·지뢰 ' + dcfg.mines + '개 고정 판이에요. 같은 날에는 누가 풀어도 같은 지뢰 배치가 열리고, 가운데 시작 칸이 이미 열려 있어요(추측 없는 판).');
    }
  }

  // ---------- 장면 저장 · 이어하기 ----------
  function sceneState() {
    if (!state) return null;
    return {
      v: 1, seed: state.seed, mode: state.mode, w: state.w, h: state.h, mines: state.mines,
      daily: !!state.daily, dailyKey: state.daily ? (state.dailyKey || null) : null,
      cells: state.cells.map(function (c) { return [c.mine ? 1 : 0, c.adj, c.revealed ? 1 : 0, c.flagged ? 1 : 0]; }),
      started: !!state.started, flags: state.flags, revealedCount: state.revealedCount, exploded: state.exploded,
      elapsed: Math.round(getElapsed() * 10) / 10, firstIdx: state.firstIdx, noguessMode: !!state.noguessMode, noguess: !!state.noguess, poolUsed: !!state.poolUsed
    };
  }
  function serializeSave() {
    var s = sceneState();
    if (!s) return null;
    s.savedAt = Date.now();
    return s;
  }
  function progressInfo() {
    if (!state || state.over || !state.started) return null;
    var cfg = MODES[state.mode];
    var plabel = state.daily ? MD.dailyTag(state.dailyKey) + ' (' + cfg.name + ' ' + cfg.w + '×' + cfg.h + ')' : cfg.name + ' ' + cfg.w + '×' + cfg.h;
    return { title: '지뢰찾기', note: plabel + ' · ' + state.revealedCount + '칸 열림 · ' + MD.fmtTime(getElapsed()), state: serializeSave() };
  }
  // 진행 상태를 localStorage(md:minesweeper:save)에 자동 저장 (+ 홈 '하던 게임 이어하기' 진행 정보)
  function persistSave() {
    if (MD.tutorial && MD.tutorial.active()) return; // 배우기 중에는 자동 저장을 건드리지 않습니다(격리)
    if (!state) return;
    if (state.over) { clearSave(); return; }
    if (!state.started) { clearSave(); return; } // 첫 클릭 전에는 저장할 배치가 없습니다.
    try { window.localStorage.setItem('md:' + SAVE_KEY, JSON.stringify(serializeSave())); } catch (e) { /* 저장 불가 환경 무시 */ }
    var pi = progressInfo();
    if (pi) MD.saveProgressNow('minesweeper', pi); else MD.clearProgress('minesweeper');
  }
  function clearSave() {
    try { window.localStorage.removeItem('md:' + SAVE_KEY); } catch (e) { /* noop */ }
    MD.clearProgress('minesweeper');
  }
  function restoreFromObject(o) {
    if (!o || typeof o !== 'object' || !MODES[o.mode] || !Array.isArray(o.cells) || o.cells.length !== MODES[o.mode].w * MODES[o.mode].h) return false;
    newGame(o.mode, { seed: o.seed, daily: !!o.daily, dailyKey: o.daily ? (o.dailyKey || MD.dateKey()) : null });
    state.cells = o.cells.map(function (a) { return { mine: !!a[0], adj: a[1] || 0, revealed: !!a[2], flagged: !!a[3] }; });
    state.started = !!o.started; state.flags = o.flags || 0; state.revealedCount = o.revealedCount || 0;
    state.exploded = (typeof o.exploded === 'number') ? o.exploded : -1;
    state.firstIdx = (typeof o.firstIdx === 'number') ? o.firstIdx : -1;
    state.noguessMode = !!o.noguessMode; state.noguess = !!o.noguess; state.poolUsed = !!o.poolUsed;
    state.daily = !!o.daily; state.dailyKey = o.daily ? (o.dailyKey || MD.dateKey()) : null;
    state.elapsed = (typeof o.elapsed === 'number' && o.elapsed >= 0) ? o.elapsed : 0;
    state.over = false; state.won = false;
    state._t0 = (state.started && state.elapsed > 0) ? Date.now() : (state.started ? Date.now() : null);
    MD.clearEnded(); MD.hideOverlay(overlay);
    render(); stats(); syncButtons();
    persistSave();
    return true;
  }

  // 모바일(폭 <= 720px) 또는 세로 화면에서는 고급(30×16)을 16열 × 30행 세로 배치로 자동 회전
  function isMobileView() {
    if (window.innerWidth <= 720) return true;
    try { if (window.matchMedia && window.matchMedia('(max-width: 720px)').matches) return true; } catch (e) { /* noop */ }
    return false;
  }
  function isRotated() {
    if (!state || state.mode !== 'expert') return false;
    if (MD.landscapeCompact && MD.landscapeCompact()) return false; // 가로 몰입 뷰: 30×16 원래 가로 배치 그대로
    return isMobileView() || window.innerHeight > window.innerWidth;
  }

  function neighbors(idx) {
    var w = state.w, h = state.h;
    var r = Math.floor(idx / w), c = idx % w;
    var out = [];
    for (var dr = -1; dr <= 1; dr++) {
      for (var dc = -1; dc <= 1; dc++) {
        if (!dr && !dc) continue;
        var nr = r + dr, nc = c + dc;
        if (nr < 0 || nr >= h || nc < 0 || nc >= w) continue;
        out.push(nr * w + nc);
      }
    }
    return out;
  }

  // ---------- 제약 풀이 solver (추측 없는 판 생성·검증 · 확정 이유 힌트 공용) ----------
  //  · revealed: 열린 칸, flagged: 지뢰로 확정(또는 깃발)된 칸, adj: 각 칸 주변 지뢰 수
  //  · 절대 실제 지뢰 배치를 보지 않고 숫자와 남은 지뢰 수만으로 안전/지뢰를 확정한다. (truthMine은 힌트에서
  //    잘못 꽂힌 깃발 때문에 틀린 안내가 나가지 않도록 결과 검증에만 쓴다.)
  var NB_CACHE = {};
  function neighborTable(w, h) {
    var key = w + 'x' + h;
    if (NB_CACHE[key]) return NB_CACHE[key];
    var n = w * h, table = new Array(n);
    for (var i = 0; i < n; i++) {
      var r = (i / w) | 0, c = i % w, out = [];
      for (var dr = -1; dr <= 1; dr++) for (var dc = -1; dc <= 1; dc++) {
        if (!dr && !dc) continue;
        var rr = r + dr, cc = c + dc;
        if (rr >= 0 && rr < h && cc >= 0 && cc < w) out.push(rr * w + cc);
      }
      table[i] = out;
    }
    NB_CACHE[key] = table;
    return table;
  }
  // 안전 확정 칸 하나와 그 주변 8칸(숫자 0인 칸의 이웃)은 지뢰가 없음이 숫자로 보장되므로 연쇄해서 연다.
  function floodReveal(adj, nb, revealed, flagged, start) {
    var stack = [start], count = 0;
    while (stack.length) {
      var cur = stack.pop();
      if (revealed[cur] || flagged[cur]) continue;
      revealed[cur] = 1; count++;
      if (adj[cur] === 0) {
        var ns = nb[cur];
        for (var k = 0; k < ns.length; k++) {
          var j = ns[k];
          if (!revealed[j] && !flagged[j]) stack.push(j);
        }
      }
    }
    return count;
  }
  // 연결 요소의 가능한 지뢰 배치를 모두 열거해 "어떤 배치에서도 안전/지뢰"인 칸을 찾는다.
  function enumComponent(cells, compCons, opts) {
    var u = cells.length, posOf = {}, i;
    for (i = 0; i < u; i++) posOf[cells[i]] = i;
    var needs = [], cPos = [], cellCons = [];
    for (i = 0; i < u; i++) cellCons.push([]);
    for (var ci = 0; ci < compCons.length; ci++) {
      var cp = [];
      for (var k = 0; k < compCons[ci].cells.length; k++) {
        var ps = posOf[compCons[ci].cells[k]];
        cp.push(ps); cellCons[ps].push(ci);
      }
      cPos.push(cp); needs.push(compCons[ci].need);
    }
    var assign = new Int8Array(u); // -1 미정
    for (i = 0; i < u; i++) assign[i] = -1;
    var assignedMines = new Int16Array(compCons.length), unassigned = new Int16Array(compCons.length);
    for (i = 0; i < compCons.length; i++) unassigned[i] = compCons[i].cells.length;
    var canMine = new Uint8Array(u), canSafe = new Uint8Array(u);
    var sols = 0, nodes = 0, limitHit = false;
    var cap = opts.enumCap || 3000, nodeCap = opts.nodeCap || 30000;
    function dfs(pos) {
      if (limitHit) return;
      if (++nodes > nodeCap) { limitHit = true; return; }
      if (pos === u) {
        sols++;
        for (var t = 0; t < u; t++) { if (assign[t] === 1) canMine[t] = 1; else canSafe[t] = 1; }
        if (sols >= cap) limitHit = true;
        return;
      }
      for (var v = 0; v <= 1; v++) {
        assign[pos] = v;
        var cs = cellCons[pos], ok = true, q;
        for (q = 0; q < cs.length; q++) {
          var id = cs[q];
          if (v === 1) assignedMines[id]++;
          unassigned[id]--;
          var need = needs[id], am = assignedMines[id], un = unassigned[id];
          if (am > need || am + un < need) ok = false;
        }
        if (ok) dfs(pos + 1);
        for (q = 0; q < cs.length; q++) {
          var id2 = cs[q];
          if (v === 1) assignedMines[id2]--;
          unassigned[id2]++;
        }
        if (limitHit) break;
      }
      assign[pos] = -1;
    }
    dfs(0);
    if (limitHit || sols === 0) return null; // 상한 초과·불일관 구성이면 결론을 내리지 않는다
    var out = { canMine: [], canSafe: [], sols: sols };
    for (i = 0; i < u; i++) {
      if (canMine[i] && !canSafe[i]) out.canMine.push(cells[i]);
      if (canSafe[i] && !canMine[i]) out.canSafe.push(cells[i]);
    }
    return out;
  }
  // 지금까지의 정보로 한 수 확정 추론. opts: { prefer:'safe'|'mine', truthMine, enumMaxCells, enumCap, nodeCap }
  function solveStep(adj, nb, n, minesTotal, revealed, flagged, opts) {
    opts = opts || {};
    var truthMine = opts.truthMine || null;
    var prefer = opts.prefer || 'safe';
    function okCell(action, idx) {
      if (!truthMine) return true;
      return action === 'safe' ? !truthMine[idx] : !!truthMine[idx];
    }
    var cons = [], i, k, flaggedCount = 0;
    for (i = 0; i < n; i++) if (flagged[i]) flaggedCount++;
    var dSafe = null, dMine = null;
    for (i = 0; i < n; i++) {
      if (!revealed[i] || adj[i] === 0) continue;
      var ns = nb[i], unk = [], f = 0;
      for (k = 0; k < ns.length; k++) {
        var j = ns[k];
        if (flagged[j]) f++;
        else if (!revealed[j]) unk.push(j);
      }
      var need = adj[i] - f;
      if (unk.length === 0) continue;
      if (need < 0 || need > unk.length) return { contradiction: true };
      if (need === 0) {
        if (!dSafe) {
          var sc = [];
          for (k = 0; k < unk.length; k++) if (okCell('safe', unk[k])) sc.push(unk[k]);
          if (sc.length) dSafe = { action: 'safe', cells: sc, reason: { type: 'need0', from: i, adj: adj[i], flags: f } };
        }
        continue;
      }
      if (need === unk.length) {
        if (!dMine) {
          var mc = [];
          for (k = 0; k < unk.length; k++) if (okCell('mine', unk[k])) mc.push(unk[k]);
          if (mc.length) dMine = { action: 'mine', cells: mc, reason: { type: 'allmine', from: i, adj: adj[i], count: unk.length } };
        }
        continue;
      }
      cons.push({ from: i, cells: unk, need: need });
    }
    var first = prefer === 'mine' ? (dMine || dSafe) : (dSafe || dMine);
    if (first) return first;
    // 남은 지뢰 수 전역 규칙
    var unknown = [];
    for (i = 0; i < n; i++) if (!revealed[i] && !flagged[i]) unknown.push(i);
    var minesLeft = minesTotal - flaggedCount;
    if (minesLeft < 0) return { contradiction: true };
    if (unknown.length && minesLeft === 0) {
      var gs = [];
      for (k = 0; k < unknown.length; k++) if (okCell('safe', unknown[k])) gs.push(unknown[k]);
      if (gs.length) return { action: 'safe', cells: gs, reason: { type: 'globalSafe', count: unknown.length } };
    }
    if (unknown.length && minesLeft === unknown.length) {
      var gm = [];
      for (k = 0; k < unknown.length; k++) if (okCell('mine', unknown[k])) gm.push(unknown[k]);
      if (gm.length) return { action: 'mine', cells: gm, reason: { type: 'globalMine', count: unknown.length, mines: minesLeft } };
    }
    // 부분집합(구간) 추론: A ⊆ B 이면 B\A 에는 정확히 needB − needA 개의 지뢰
    if (cons.length > 1) {
      var subSafe = null, subMine = null;
      for (var ai = 0; ai < cons.length && !(subSafe && subMine); ai++) {
        var A = cons[ai];
        var inA = {};
        for (k = 0; k < A.cells.length; k++) inA[A.cells[k]] = 1;
        for (var bi = 0; bi < cons.length; bi++) {
          if (bi === ai) continue;
          var B = cons[bi];
          if (B.cells.length <= A.cells.length) continue;
          var hasAll = true;
          for (k = 0; k < A.cells.length; k++) if (B.cells.indexOf(A.cells[k]) === -1) { hasAll = false; break; }
          if (!hasAll) continue;
          var diff = [], dNeed = B.need - A.need;
          for (k = 0; k < B.cells.length; k++) if (!inA[B.cells[k]]) diff.push(B.cells[k]);
          if (!diff.length || dNeed < 0 || dNeed > diff.length) continue;
          if (dNeed === 0 && !subSafe) {
            var ds = [];
            for (k = 0; k < diff.length; k++) if (okCell('safe', diff[k])) ds.push(diff[k]);
            if (ds.length) subSafe = { action: 'safe', cells: ds, reason: { type: 'subsetSafe', aAdj: adj[A.from], bAdj: adj[B.from], diff: diff.length } };
          } else if (dNeed === diff.length && !subMine) {
            var dm = [];
            for (k = 0; k < diff.length; k++) if (okCell('mine', diff[k])) dm.push(diff[k]);
            if (dm.length) subMine = { action: 'mine', cells: dm, reason: { type: 'subsetMine', aAdj: adj[A.from], bAdj: adj[B.from], diff: diff.length } };
          }
        }
      }
      var subFirst = prefer === 'mine' ? (subMine || subSafe) : (subSafe || subMine);
      if (subFirst) return subFirst;
    }
    // 연결 요소별 가능한 배치 열거
    if (cons.length) {
      var cellToCons = {}, c;
      for (c = 0; c < cons.length; c++) {
        for (k = 0; k < cons[c].cells.length; k++) {
          var cc0 = cons[c].cells[k];
          (cellToCons[cc0] || (cellToCons[cc0] = [])).push(c);
        }
      }
      var seenC = {}, seenCell = {};
      var enumMax = opts.enumMaxCells || 18;
      var eSafe = null, eMine = null;
      for (c = 0; c < cons.length; c++) {
        if (seenC[c]) continue;
        // BFS로 제약 컴포넌트 수집
        var queue = [c], compCons = [], compCellSet = {};
        seenC[c] = 1;
        while (queue.length) {
          var qc = queue.pop();
          compCons.push(cons[qc]);
          var qcells = cons[qc].cells;
          for (k = 0; k < qcells.length; k++) {
            var qcell = qcells[k];
            if (!compCellSet[qcell]) {
              compCellSet[qcell] = 1;
              var link = cellToCons[qcell] || [];
              for (var li = 0; li < link.length; li++) if (!seenC[link[li]]) { seenC[link[li]] = 1; queue.push(link[li]); }
            }
          }
        }
        var compCells = [];
        for (var ck in compCellSet) if (Object.prototype.hasOwnProperty.call(compCellSet, ck)) compCells.push(+ck);
        if (compCells.length === 0 || compCells.length > enumMax) continue;
        var res = enumComponent(compCells, compCons, opts);
        if (!res) continue;
        if (!eSafe) {
          var safeList = [];
          for (k = 0; k < res.canSafe.length; k++) if (okCell('safe', res.canSafe[k])) safeList.push(res.canSafe[k]);
          if (safeList.length) eSafe = { action: 'safe', cells: safeList, reason: { type: 'enumSafe', count: res.sols } };
        }
        if (!eMine) {
          var mineList = [];
          for (k = 0; k < res.canMine.length; k++) if (okCell('mine', res.canMine[k])) mineList.push(res.canMine[k]);
          if (mineList.length) eMine = { action: 'mine', cells: mineList, reason: { type: 'enumMine', count: res.sols } };
        }
      }
      var eFirst = prefer === 'mine' ? (eMine || eSafe) : (eSafe || eMine);
      if (eFirst) return eFirst;
    }
    return null;
  }
  // 첫 클릭 지점에서 시작해 추측 없이 논리만으로 끝까지 풀리는지 시뮬레이션
  function logicSolve(adj, nb, w, h, minesTotal, startIdx) {
    var n = w * h;
    var revealed = new Uint8Array(n), flagged = new Uint8Array(n);
    var safeCount = floodReveal(adj, nb, revealed, flagged, startIdx);
    var steps = 0;
    while (safeCount < n - minesTotal) {
      var d = solveStep(adj, nb, n, minesTotal, revealed, flagged, { prefer: 'safe' });
      if (!d || d.contradiction) break;
      steps++;
      if (d.action === 'safe') {
        for (var k = 0; k < d.cells.length; k++) {
          var c = d.cells[k];
          if (!revealed[c] && !flagged[c]) safeCount += floodReveal(adj, nb, revealed, flagged, c);
        }
      } else {
        for (var m = 0; m < d.cells.length; m++) flagged[d.cells[m]] = 1;
      }
      if (steps > n * 2) break;
    }
    return { solved: safeCount === n - minesTotal, steps: steps };
  }

  // 지뢰를 무작위 배치하고 숫자를 계산 (첫 클릭 + 주변 8칸 안전 구역 보장)
  function randomPlacement(safeIdx, rng) {
    var w = state.w, h = state.h, total = w * h;
    var banned = {};
    banned[safeIdx] = true;
    neighbors(safeIdx).forEach(function (n) { banned[n] = true; });
    var pool = [];
    for (var i = 0; i < total; i++) if (!banned[i]) pool.push(i);
    if (pool.length < state.mines) {
      pool = [];
      for (var j = 0; j < total; j++) if (j !== safeIdx) pool.push(j);
    }
    MD.shuffle(pool, rng || Math.random);
    var mine = new Uint8Array(total), adj = new Int8Array(total);
    for (var k = 0; k < state.mines; k++) mine[pool[k]] = 1;
    var nb = neighborTable(w, h);
    for (var m = 0; m < total; m++) {
      if (mine[m]) continue;
      var cnt = 0, ns = nb[m];
      for (var q = 0; q < ns.length; q++) if (mine[ns[q]]) cnt++;
      adj[m] = cnt;
    }
    return { mine: mine, adj: adj };
  }

  // ---------- 사전 생성 무추측(No-Guess) 풀 (js/minesweeper-pool.js · tools/build_noguess_pool.py) ----------
  //  · 정사각 보드(초급 9×9·중급 16×16)는 회전·대칭 8가지, 직사각(고급 30×16)은 상하·좌우·180° 4가지
  //  · 풀은 "대표 칸(orbit 최소 인덱스)"을 첫 클릭으로 검증한 판만 담습니다. 클릭한 칸과 같은 대칭 궤도의 풀 판을
  //    뒤집어(대칭 변환) 열린 칸을 클릭한 칸으로 옮기면 — 주변 8칸 인접 구조가 그대로 보존되므로 — 반드시 추측 없이 끝까지 풀립니다.
  function symCount(w, h) { return w === h ? 8 : 4; }
  function symApply(t, r, c, w, h) {
    if (w === h) {
      var n = w;
      switch (t) {
        case 0: return [r, c];
        case 1: return [c, n - 1 - r];
        case 2: return [n - 1 - r, n - 1 - c];
        case 3: return [n - 1 - c, r];
        case 4: return [r, n - 1 - c];
        case 5: return [n - 1 - r, c];
        case 6: return [c, r];
        default: return [n - 1 - c, n - 1 - r];
      }
    }
    switch (t) {
      case 0: return [r, c];
      case 1: return [h - 1 - r, c];
      case 2: return [r, w - 1 - c];
      default: return [h - 1 - r, w - 1 - c];
    }
  }
  var SYM_INV_SQUARE = [0, 3, 2, 1, 4, 5, 6, 7];
  function symInverse(t, w, h) { return (w === h) ? SYM_INV_SQUARE[t] : t; }
  function hexBit(hex, i) {
    var ch = hex.charAt(i >> 2);
    if (!ch) return 0;
    var v = parseInt(ch, 16);
    return isFinite(v) ? ((v >> (i & 3)) & 1) : 0;
  }
  function poolBoardToPlacement(mode, safeIdx, hex) {
    var cfg = MODES[mode], w = cfg.w, h = cfg.h, n = w * h;
    var r0 = Math.floor(safeIdx / w), c0 = safeIdx % w, K = symCount(w, h);
    var bestR = null, bestK = 0;
    for (var k = 0; k < K; k++) {
      var p = symApply(k, r0, c0, w, h);
      var idx = p[0] * w + p[1];
      if (bestR === null || idx < bestR) { bestR = idx; bestK = k; }
    }
    // g = bestK의 역변환: 풀 판의 대표 칸(bestR)을 클릭한 칸(safeIdx)으로 옮깁니다.
    var g = symInverse(bestK, w, h);
    var mine = new Uint8Array(n), adj = new Int8Array(n);
    for (var i = 0; i < n; i++) {
      if (!hexBit(hex, i)) continue;
      var q = symApply(g, Math.floor(i / w), i % w, w, h);
      mine[q[0] * w + q[1]] = 1;
    }
    var nb = neighborTable(w, h);
    for (var m = 0; m < n; m++) {
      if (mine[m]) continue;
      var cnt = 0, ns = nb[m];
      for (var z = 0; z < ns.length; z++) if (mine[ns[z]]) cnt++;
      adj[m] = cnt;
    }
    return { mine: mine, adj: adj };
  }
  function noGuessFromPool(mode, safeIdx, seed) {
    var pool = window.MD_MS_NOGUESS_POOL;
    var entry = pool && pool[mode];
    if (!entry || !entry.maps) return null;
    var cfg = MODES[mode], w = cfg.w, h = cfg.h;
    var r0 = Math.floor(safeIdx / w), c0 = safeIdx % w, K = symCount(w, h);
    var bestR = null;
    for (var k = 0; k < K; k++) {
      var p = symApply(k, r0, c0, w, h);
      var idx = p[0] * w + p[1];
      if (bestR === null || idx < bestR) bestR = idx;
    }
    var boards = entry.maps[bestR] || entry.maps[String(bestR)];
    if (!boards || !boards.length) return null;
    var variant = MD.hashStr('msv:' + mode + ':' + seed + ':' + safeIdx) % boards.length;
    return poolBoardToPlacement(mode, safeIdx, boards[variant]);
  }

  // 오늘의 도전 판 배치 — 날짜 시드(MD.dailySeedInt('minesweeper', dk)) 기반 결정적 PRNG.
  //  · 가운데 시작 칸(dailyStartIdx)만 기준으로 삼아, 기기·시각과 무관하게 모든 사용자에게 같은 판이 열립니다.
  //  · 첫 클릭 안전 구역(시작 칸 + 주변 8칸)을 피해 지뢰를 배치하고, 숫자만으로 끝까지 풀리는지 logicSolve 로 확인한 판만 냅니다.
  //  · 시간(Date.now) 기준을 쓰지 않으므로 느린 기기에서도 결과가 달라지지 않습니다. 안전망은 사전 검증 무추측 풀(결정적).
  function dailyPlacement() {
    var w = state.w, h = state.h, st = dailyStartIdx();
    var rng = MD.mulberry32(dailySeedOf(state.dailyKey));
    var nb = neighborTable(w, h);
    for (var a = 1; a <= 200; a++) {
      var cand = randomPlacement(st, rng);
      if (logicSolve(cand.adj, nb, w, h, state.mines, st).solved) return { mine: cand.mine, adj: cand.adj, attempts: a, pool: false };
    }
    var fromPool = noGuessFromPool(state.mode, st, state.seed) || noGuessFromPool(state.mode, st, 1);
    if (fromPool) return { mine: fromPool.mine, adj: fromPool.adj, attempts: 200, pool: true };
    var last = randomPlacement(st, rng);
    return { mine: last.mine, adj: last.adj, attempts: 201, pool: false };
  }
  function placeMines(safeIdx) {
    var w = state.w, h = state.h, total = w * h;
    state.firstIdx = state.daily ? dailyStartIdx() : safeIdx;
    var chosen = null, attempts = 0, solved = false, t0 = Date.now();
    var gameSeed = state.seed || 1;
    var rng = MD.mulberry32((MD.hashStr('ms:' + gameSeed + ':' + safeIdx) ^ 0x9E3779B9) >>> 0);
    if (state.daily) {
      var dl = dailyPlacement();
      chosen = { mine: dl.mine, adj: dl.adj };
      attempts = dl.attempts; solved = true; state.poolUsed = !!dl.pool;
    } else if (noGuessOn) {
      var maxAttempts = state.mode === 'expert' ? 60 : (state.mode === 'intermediate' ? 120 : 160);
      var budgetMs = state.mode === 'expert' ? 1100 : (state.mode === 'intermediate' ? 450 : 320);
      var nb = neighborTable(w, h);
      while (attempts < maxAttempts) {
        attempts++;
        var cand = randomPlacement(safeIdx, rng);
        var res = logicSolve(cand.adj, nb, w, h, state.mines, safeIdx);
        if (res.solved) { chosen = cand; solved = true; break; }
        if (Date.now() - t0 > budgetMs) break;
      }
      if (!chosen) {
        // 제한 시간 안에 찾지 못하면 일반 무작위 판으로 넘어가지 않고, 사전 생성된 무추측 풀에서 반드시 추측 없는 판을 가져옵니다.
        var fromPool = noGuessFromPool(state.mode, safeIdx, gameSeed);
        if (fromPool) { chosen = fromPool; solved = true; state.poolUsed = true; }
        else if (window.MD_MS_NOGUESS_POOL && window.MD_MS_NOGUESS_POOL[state.mode]) {
          var fallback = noGuessFromPool(state.mode, safeIdx, 1);
          if (fallback) { chosen = fallback; solved = true; state.poolUsed = true; }
        }
      }
      // 풀이 아직 로드되지 않은 예외 상황에서는 같은 판에서 시간을 더 써서 반드시 무추측 판을 만듭니다.
      while (!chosen) {
        attempts++;
        var cand2 = randomPlacement(safeIdx, rng);
        if (logicSolve(cand2.adj, nb, w, h, state.mines, safeIdx).solved) { chosen = cand2; solved = true; }
      }
    } else {
      chosen = randomPlacement(safeIdx, rng);
      attempts = 1;
    }
    for (var i = 0; i < total; i++) {
      state.cells[i].mine = !!chosen.mine[i];
      state.cells[i].adj = chosen.adj[i];
    }
    state.noguessMode = state.daily ? true : noGuessOn;
    state.noguess = state.daily ? true : (noGuessOn ? true : false);
    state.genAttempts = attempts;
    state.genMs = Date.now() - t0;
  }

  function reveal(idx) {
    if (!state || state.over) return;
    if (MD.hintStep && MD.hintStep() > 0) MD.cancelHintFlow();
    state.hint = -1;
    var cell = state.cells[idx];
    if (!cell || cell.flagged || cell.revealed) return;
    if (!state.started) {
      placeMines(idx);
      state.started = true;
      state._t0 = Date.now();
    }
    if (cell.mine) {
      cell.revealed = true;
      state.exploded = idx;
      lose();
      return;
    }
    // 0 주변 빈 칸은 연쇄 공개 (BFS)
    var queue = [idx];
    while (queue.length) {
      var cur = queue.shift();
      var cc = state.cells[cur];
      if (cc.revealed || cc.flagged || cc.mine) continue;
      cc.revealed = true;
      state.revealedCount++;
      if (cc.adj === 0) {
        var nbs = neighbors(cur);
        for (var i = 0; i < nbs.length; i++) {
          var nb = state.cells[nbs[i]];
          if (!nb.revealed && !nb.flagged && !nb.mine) queue.push(nbs[i]);
        }
      }
    }
    if (state.revealedCount >= state.w * state.h - state.mines) { win(); return; }
    render(); stats();
    persistSave();
  }

  function toggleFlag(idx) {
    if (!state || state.over) return;
    state.hint = -1;
    var cell = state.cells[idx];
    if (!cell || cell.revealed) return;
    cell.flagged = !cell.flagged;
    state.flags += cell.flagged ? 1 : -1;
    render(); stats();
    persistSave();
  }

  function chord(idx) {
    if (!state || state.over) return;
    state.hint = -1;
    var cell = state.cells[idx];
    if (!cell.revealed || cell.adj === 0) return;
    var nbs = neighbors(idx);
    var flagged = 0;
    nbs.forEach(function (n) { if (state.cells[n].flagged) flagged++; });
    if (flagged !== cell.adj) return;
    for (var i = 0; i < nbs.length; i++) {
      var nb = state.cells[nbs[i]];
      if (!nb.flagged && !nb.revealed) { reveal(nbs[i]); if (state.over) return; }
    }
  }

  function win() {
    stopTimer();
    state.over = true; state.won = true;
    MD.cancelHintFlow && MD.cancelHintFlow();
    clearSave();
    for (var i = 0; i < state.cells.length; i++) {
      var c = state.cells[i];
      if (c.mine && !c.flagged) { c.flagged = true; state.flags++; }
    }
    render(); stats();
    var wonState = state;
    var t = Math.round(state.elapsed);
    var cfg = MODES[state.mode];
    var wasDaily = !!state.daily;
    var bestKey = wasDaily ? 'daily' : state.mode;
    var winInfo = MD.recordWin('minesweeper', { time: t, mode: bestKey, daily: wasDaily, dateKey: wasDaily ? (state.dailyKey || undefined) : undefined, label: '지뢰찾기 · ' + (wasDaily ? MD.dailyTag(state.dailyKey) : cfg.name), noHint: !state.hintUsed });
    MD.markClearedSeed('minesweeper', state.seed);
    var st = MD.getStats().minesweeper;
    var best = MD.bestSummary(winInfo);
    setMsg(wasDaily ? ('축하합니다! ' + MD.dailyTag(state.dailyKey) + ' 지뢰찾기(' + cfg.name + ' ' + cfg.w + '×' + cfg.h + ')를 클리어했습니다 — ' + MD.fmtTime(t)) : ('축하합니다! ' + cfg.name + ' 지뢰찾기를 클리어했습니다 — ' + MD.fmtTime(t)));
    var showModal = function () {
      if (!state || state !== wonState || !state.won) return;
      var dailyBtn = wasDaily ? [{ label: '📤 결과 공유', cls: '', onClick: function () {
        MD.shareDaily({ game: 'minesweeper', gameName: '지뢰찾기', seed: state.seed, time: t, dateKey: state.dailyKey, extra: cfg.name + ' ' + cfg.w + '×' + cfg.h });
      } }] : [];
      MD.showOverlay(overlay, {
        icon: 'trophy', title: '클리어!',
        text: (wasDaily ? MD.dailyTag(state.dailyKey) + ' · ' : '') + cfg.name + ' (' + cfg.w + '×' + cfg.h + ' · 지뢰 ' + cfg.mines + '개)를 모두 찾았습니다.',
        best: best,
        stats: [
          { label: '시간', value: MD.fmtTime(t) },
          { label: '난이도', value: wasDaily ? MD.dailyTag(state.dailyKey) : cfg.name },
          { label: '최고 기록', value: MD.fmtTime(st.bestTime ? st.bestTime[bestKey] : null) }
        ],
        buttons: MD.endModalButtons(overlay, {
          onNew: function () { newGame(wasDaily ? modePref : state.mode); },
          onReplay: function () { replaySame(); },
          extra: dailyBtn
        })
      });
      MD.markEnded({ daily: wasDaily, onNew: function () { newGame(wasDaily ? modePref : state.mode); }, onReplay: function () { replaySame(); } });
    };
    // 콘페티가 터진 뒤 결과 모달
    MD.celebrate({ cascade: false, onDone: showModal });
  }

  function lose() {
    stopTimer();
    state.over = true;
    MD.cancelHintFlow && MD.cancelHintFlow();
    clearSave();
    for (var i = 0; i < state.cells.length; i++) {
      if (state.cells[i].mine) state.cells[i].revealed = true;
    }
    render(); stats();
    var t = Math.round(state.elapsed);
    var cfg = MODES[state.mode];
    var wasDailyL = !!state.daily;
    MD.recordLose('minesweeper', { time: t, mode: wasDailyL ? 'daily' : state.mode, daily: wasDailyL, dateKey: wasDailyL ? (state.dailyKey || undefined) : undefined, label: '지뢰찾기 · ' + (wasDailyL ? MD.dailyTag(state.dailyKey) : cfg.name) });
    MD.markClearedSeed('minesweeper', state.seed);
    setMsg('펑! 지뢰를 밟았습니다. 다시 도전해 보세요.');
    MD.showOverlay(overlay, {
      icon: 'mine', title: '지뢰를 밟았습니다',
      text: (wasDailyL ? MD.dailyTag(state.dailyKey) + ' · ' : '') + cfg.name + ' · ' + MD.fmtTime(t) + ' 만에 폭발했습니다.',
      encourage: '아깝다! 조금만 더 하면 찾을 수 있었어요 — 이 판 한 번 더로 같은 지뢰 배치에 다시 도전해 보세요.',
      stats: [
        { label: '시간', value: MD.fmtTime(t) },
        { label: '연 칸', value: state.revealedCount + '칸' }
      ],
      buttons: MD.endModalButtons(overlay, {
        onNew: function () { newGame(wasDailyL ? modePref : state.mode); },
        onReplay: function () { replaySame(); }
      })
    });
    MD.markEnded({ daily: wasDailyL, onNew: function () { newGame(wasDailyL ? modePref : state.mode); }, onReplay: function () { replaySame(); } });
  }

  // ---------- 렌더링 ----------
  function layout() {
    var avail = msScroll ? msScroll.clientWidth : 360;
    if (!avail) avail = 360;
    var gap = 2;
    var mobile = isMobileView();
    var rot = isRotated();
    var cols = rot ? state.h : state.w; // 고급 세로 회전: 16열 × 30행
    // ms-scroll 안쪽 여분: 모바일(셸 2 + 테두리 1 + 보드 3)*2 = 12px, 데스크톱(셸 10 + 테두리 1 + 보드 6)*2 = 34px
    var chrome = mobile ? 12 : 34;
    var inner = Math.max(120, avail - chrome);
    var cell = Math.floor((inner - gap * (cols - 1)) / cols);
    var land = MD.landscapeCompact && MD.landscapeCompact();
    if (land && msScroll) {
      // 가로 몰입 뷰: 높이에도 맞춰 판이 화면 아래로 잘리지 않게
      var rowsN = rot ? state.w : state.h;
      var availH = (msScroll.clientHeight || window.innerHeight || 400) - 14;
      var fitH = Math.floor((availH - gap * (rowsN - 1)) / rowsN);
      if (fitH > 0) cell = Math.min(cell, fitH);
    }
    var minCell = rot ? 16 : 16;
    // 20261226b · 모바일 터치: 칸이 너무 작으면(중급·고급 21px) 손가락으로 누르기 어려워 최소 30px까지 키우고 보드 안에서 좌우로 밀어 봅니다.
    if (mobile && !land) cell = Math.max(cell, 30);
    // 20261226b · 큰 보드 모드(데스크톱): 칸 상한 15% 확대
    var capCell = MODES[state.mode].maxCell;
    if (!mobile && !land && MD.bigBoardOn && MD.bigBoardOn()) capCell = Math.round(capCell * 1.15);
    cell = Math.max(minCell, Math.min(capCell, cell));
    msBoard.style.setProperty('--cell', cell + 'px');
    msBoard.style.gridTemplateColumns = 'repeat(' + cols + ', var(--cell))';
    msBoard.dataset.orient = rot ? 'rotated' : 'normal';
    msBoard.dataset.cols = String(cols);
    msBoard.dataset.rows = String(rot ? state.w : state.h);
  }

  function render() {
    if (!state) return;
    layout();
    var rot = isRotated();
    var html = '';
    for (var pos = 0; pos < state.cells.length; pos++) {
      // 세로 회전 시 화면(16열 × 30행)의 (행 dr, 열 dc) → 논리 보드(30열 × 16행)의 (행 dc, 열 dr)
      var i = pos;
      if (rot) {
        var dr = Math.floor(pos / state.h), dc = pos % state.h;
        i = dc * state.w + dr;
      }
      var c = state.cells[i];
      var cls = ['ms-cell'];
      var content = '';
      var aria = '행 ' + (Math.floor(i / state.w) + 1) + ' 열 ' + (i % state.w + 1);
      if (c.revealed) {
        cls.push('revealed');
        if (c.mine) {
          cls.push('mine');
          if (i === state.exploded) cls.push('exploded');
          content = MINE_SVG;
        } else if (c.adj > 0) {
          cls.push('n' + c.adj);
          content = String(c.adj);
        }
        aria += c.mine ? ' 지뢰' : (c.adj ? ' 주변 지뢰 ' + c.adj : ' 빈칸');
      } else {
        if (state.hint === i) cls.push(state.hintAction === 'mine' ? 'hint-mine' : 'hint');
        if (c.flagged) {
          cls.push('flag');
          content = FLAG_SVG;
          aria += ' 깃발';
        } else {
          aria += ' 닫힌 칸';
          if (state.over && !state.won && c.mine) { cls.push('wrong-flag'); content = MINE_SVG; }
        }
      }
      html += '<button type="button" class="' + cls.join(' ') + '" data-i="' + i + '" aria-label="' + aria + '">' + content + '</button>';
    }
    msBoard.innerHTML = html;
    if (faceBtn) { faceBtn.innerHTML = MD.icon(state.over ? (state.won ? 'trophy' : 'faceSad') : 'faceHappy', 20); faceBtn.dataset.face = state.over ? (state.won ? 'win' : 'lose') : 'idle'; }
    syncScrollHint();
  }

  function stats() {
    if (!state) return;
    var cfg = MODES[state.mode];
    var lvl = cfg.name + ' ' + (isRotated() ? state.h + '×' + state.w + ' 세로' : cfg.w + '×' + cfg.h);
    if (state.daily) lvl = MD.dailyTag(state.dailyKey) + ' · ' + lvl;
    if (elLevel) elLevel.textContent = lvl;
    if (elMines) elMines.textContent = String(state.mines - state.flags);
    if (elTime) elTime.textContent = MD.fmtTime(getElapsed());
    if (elWins) {
      var st = MD.getStats().minesweeper;
      var bk = state.daily ? 'daily' : state.mode;
      elWins.textContent = (st.wins || 0) + '승 · 최고 ' + MD.fmtTime(st.bestTime ? st.bestTime[bk] : null);
    }
  }
  function setMsg(t) { if (elMsg) elMsg.textContent = t; }
  function syncButtons() {
    if (btnFlag) btnFlag.setAttribute('aria-pressed', state && state.flagMode ? 'true' : 'false');
    if (btnBeginner) btnBeginner.setAttribute('aria-pressed', state && !state.daily && state.mode === 'beginner' ? 'true' : 'false');
    if (btnInter) btnInter.setAttribute('aria-pressed', state && state.mode === 'intermediate' ? 'true' : 'false');
    if (btnExpert) btnExpert.setAttribute('aria-pressed', state && state.mode === 'expert' ? 'true' : 'false');
    if (btnDaily) btnDaily.setAttribute('aria-pressed', state && state.daily ? 'true' : 'false');
  }

  // ---------- 모바일 보드 가로 스크롤 안내 (20261226d) ----------
  //  · 모바일 고급(16열×30행 · 30px 칸)·중급(16×16 · 30px 칸)은 보드가 화면보다 넓어 보드 안에서 좌우로 밀어야 합니다.
  //  · 보드 위 안내 바(#msScrollHint: 문구 + ‘더 보기 →’) · 오른쪽 가장자리 그라데이션(.ms-scroll-fade) · ‘밀어서 더 보기’ 배지(#msScrollBadge).
  function syncScrollHint() {
    if (!msScroll || !msWrap) return;
    var max = msScroll.scrollWidth - msScroll.clientWidth;
    var sl = msScroll.scrollLeft;
    var scrollable = max > 2;
    var moreRight = scrollable && (max - sl) > 2;
    var moreLeft = scrollable && sl > 2;
    msWrap.classList.toggle('can-scroll', scrollable);
    msWrap.classList.toggle('can-scroll-right', moreRight);
    msWrap.classList.toggle('can-scroll-left', moreLeft);
    msWrap.classList.toggle('show-scroll-badge', moreRight && sl < 10);
    if (msHint) msHint.hidden = !scrollable;
    if (msHintText) msHintText.textContent = moreRight
      ? '보드가 화면보다 넓어요 — 좌우로 밀어서 더 보세요.'
      : (moreLeft ? '오른쪽 끝까지 보셨어요 — 왼쪽으로 밀면 처음으로 돌아가요.' : '보드가 화면보다 넓어요 — 좌우로 밀어서 더 보세요.');
    if (msHintGo) msHintGo.hidden = !moreRight;
  }
  if (msScroll) msScroll.addEventListener('scroll', syncScrollHint, { passive: true });
  if (msHintGo) msHintGo.addEventListener('click', function () {
    if (!msScroll) return;
    try { msScroll.scrollBy({ left: Math.max(120, Math.round(msScroll.clientWidth * 0.8)), behavior: 'smooth' }); }
    catch (e) { msScroll.scrollLeft = msScroll.scrollLeft + Math.max(120, Math.round(msScroll.clientWidth * 0.8)); }
    setTimeout(syncScrollHint, 260);
  });

  // ---------- 이유까지 알려주는 확정 추론 힌트 (제약 풀이) ----------
  function describeDeduction(action, r, count) {
    var safe = action === 'safe';
    if (r.type === 'need0') return '주변 숫자의 깃발 수와 남은 빈 칸이 일치해 안전이 확정된 칸이에요. (' + r.adj + ' 주변 지뢰가 이미 채워져 나머지 칸은 안전해요 · 깃발 ' + r.flags + '개)';
    if (r.type === 'allmine') return '이 ' + r.adj + ' 주변에 남은 ' + r.count + '칸이 모두 지뢰예요 — 깃발을 꽂아 표시해 두세요.';
    if (r.type === 'globalSafe') return '남은 지뢰를 모두 찾았어요 — 남은 ' + r.count + '칸은 모두 안전해요.';
    if (r.type === 'globalMine') return '남은 ' + r.count + '칸에 지뢰가 ' + r.mines + '개 남아 있어 모두 지뢰예요 — 깃발을 꽂아 두세요.';
    if (r.type === 'subsetSafe') return '숫자 ' + r.aAdj + ' 주변과 ' + r.bAdj + ' 주변을 겹쳐 보면(부분집합 추론) — ' + r.bAdj + ' 주변에서 ' + r.aAdj + ' 주변을 뺀 ' + r.diff + '칸은 지뢰가 아니에요.';
    if (r.type === 'subsetMine') return '숫자 ' + r.aAdj + ' 주변과 ' + r.bAdj + ' 주변을 겹쳐 보면(부분집합 추론) — ' + r.bAdj + ' 주변에서 ' + r.aAdj + ' 주변을 뺀 ' + r.diff + '칸은 모두 지뢰예요.';
    if (r.type === 'enumSafe') return '주변 숫자들의 가능한 모든 지뢰 배치(' + r.count + '가지)를 따져 봐도 이 칸은 항상 안전해요.';
    if (r.type === 'enumMine') return '주변 숫자들의 가능한 모든 지뢰 배치(' + r.count + '가지)를 따져 봐도 이 칸은 항상 지뢰예요.';
    return safe ? '논리적으로 안전이 확정된 칸이에요.' : '논리적으로 지뢰가 확정된 칸이에요.';
  }
  function cellRC(idx) { return '행 ' + (Math.floor(idx / state.w) + 1) + ', 열 ' + (idx % state.w + 1); }
  function computeHint() {
    if (!state) return null;
    if (state.over) return { idx: -1, text: '게임이 끝났어요 — 새 게임을 시작하면 다시 도와드릴게요.', where: '게임이 이미 끝났어요.', why: '지뢰를 모두 찾았거나 지뢰를 밟아 판이 끝났습니다.', answer: '새 게임을 시작해 다시 도전해 보세요.' };
    if (!state.started) {
      var mid = Math.floor(state.h / 2) * state.w + Math.floor(state.w / 2);
      return { idx: mid, action: 'safe', text: '첫 클릭은 항상 안전해요. 아무 칸이나 눌러도 지뢰가 나오지 않아요.',
        where: '아직 아무 칸도 열지 않았어요 — 가운데 칸(강조된 칸)을 보세요.',
        why: '첫 클릭은 항상 안전해요. 첫 번째로 누른 칸과 그 주변 8칸에는 지뢰가 배치되지 않습니다.',
        answer: '강조된 가운데 칸을 눌러 시작하세요.' };
    }
    var n = state.w * state.h, nb = neighborTable(state.w, state.h);
    var adj = new Int8Array(n), revealed = new Uint8Array(n), flagged = new Uint8Array(n), truth = new Uint8Array(n);
    for (var i = 0; i < n; i++) {
      var c = state.cells[i];
      adj[i] = c.adj; revealed[i] = c.revealed ? 1 : 0; flagged[i] = c.flagged ? 1 : 0; truth[i] = c.mine ? 1 : 0;
    }
    // 1) 제약 풀이: 깃발(지뢰 확정)과 숫자, 남은 지뢰 수로 안전/지뢰 칸을 확정하고 이유를 설명
    var d = solveStep(adj, nb, n, state.mines, revealed, flagged, { prefer: 'safe', truthMine: truth });
    if (d && !d.contradiction && d.cells && d.cells.length) {
      // 잘못 꽂힌 깃발이 있으면 결과 검증에서 걸러졌을 수 있다 → 깃발 없다고 보고 한 번 더
      return { idx: d.cells[0], action: d.action, text: describeDeduction(d.action, d.reason, d.cells.length),
        where: cellRC(d.cells[0]) + ' 칸(강조된 칸)을 보세요.',
        why: describeDeduction(d.action, d.reason, d.cells.length),
        answer: d.action === 'safe' ? '강조된 이 칸을 열어 보세요 — 안전이 확정됐어요.' : '강조된 이 칸에 깃발을 꽂아 지뢰로 표시하세요.' };
    }
    // 깃발이 잘못 꽂혀 추론이 막혔을 가능성: 깃발을 무시하고 한 번 더 시도
    var flaggedNone = new Uint8Array(n);
    var d2 = solveStep(adj, nb, n, state.mines, revealed, flaggedNone, { prefer: 'safe', truthMine: truth });
    if (d2 && !d2.contradiction && d2.cells && d2.cells.length) {
      return { idx: d2.cells[0], action: d2.action, text: '깃발을 제외하고 숫자만으로 다시 따져 봤어요 — ' + describeDeduction(d2.action, d2.reason, d2.cells.length),
        where: cellRC(d2.cells[0]) + ' 칸(강조된 칸)을 보세요.',
        why: '깃발을 제외하고 숫자만으로 다시 따져 봤어요 — ' + describeDeduction(d2.action, d2.reason, d2.cells.length),
        answer: d2.action === 'safe' ? '강조된 이 칸을 열어 보세요 — 안전이 확정됐어요.' : '강조된 이 칸에 깃발을 꽂아 지뢰로 표시하세요.' };
    }
    // 2) 논리로 확정할 수 있는 칸이 없을 때: 추측 없는 판이면 안내, 일반 판이면 예전처럼 안전 칸 하나 안내
    if (noGuessOn || state.noguessMode) {
      return { idx: -1, action: 'safe', text: '지금은 논리만으로 확정할 수 있는 칸이 없어요. 깃발이 잘못 꽂혀 있으면 추론이 막힐 수 있으니 깃발을 확인해 보세요.',
        where: '지금 열려 있는 숫자들과 남은 지뢰 수를 보세요.',
        why: '지금은 논리만으로 확정할 수 있는 칸이 없어요. 깃발이 잘못 꽂혀 있으면 추론이 막힐 수 있어요.',
        answer: '깃발을 확인하고, 새 칸을 열어 단서를 늘려 보세요.' };
    }
    for (var j = 0; j < n; j++) {
      var c3 = state.cells[j];
      if (!c3.revealed && !c3.flagged && !c3.mine) return { idx: j, action: 'safe', text: '주변 숫자만으로는 아직 확정할 수 없어요. 이 칸은 지뢰가 아니니 열어서 새 단서를 얻어 보세요.',
        where: cellRC(j) + ' 칸(강조된 칸)을 보세요.',
        why: '주변 숫자만으로는 아직 확정할 수 없지만, 이 칸은 지뢰가 아니에요.',
        answer: '강조된 이 칸을 열어 새 단서를 얻어 보세요.' };
    }
    for (var j2 = 0; j2 < n; j2++) {
      var c4 = state.cells[j2];
      if (!c4.revealed && !c4.flagged) return { idx: j2, action: 'mine', text: '남은 칸은 모두 지뢰예요 — 깃발을 꽂아 표시해 두세요.',
        where: cellRC(j2) + ' 칸(강조된 칸)을 보세요.',
        why: '남은 칸은 모두 지뢰예요.',
        answer: '깃발을 꽂아 지뢰로 표시하세요.' };
    }
    return null;
  }
  function showHint() {
    if (!state) return;
    if (MD.hintBlocked && MD.hintBlocked()) { MD.toast('무힌트 챌린지 중에는 힌트를 쓸 수 없어요 — 챌린지를 끄면 다시 사용할 수 있어요.'); return; }
    state.hintUsed = true;
    var h = computeHint();
    if (!h) { var noMsg = '지금은 알려드릴 수 있는 칸이 없어요.'; if (MD.hintBubble) MD.hintBubble(noMsg); return; }
    state.hint = h.idx;
    state.hintAction = h.action || 'safe';
    render();
    // 20261226c · 힌트 문장은 #hintBar(힌트 안내바)에만 표시하고 상태 줄(.status-line)에는 같은 문장을 겹쳐 쓰지 않습니다.
    MD.hintFlow({
      where: h.where || h.text, why: h.why || h.text, answer: h.answer || '강조된 칸을 확인해 보세요.',
      onStep: function (step) {
        if (!state || state.over) return;
        state.hint = h.idx; state.hintAction = h.action || 'safe'; render();
      },
      onClose: function () { if (state && !state.over) { state.hint = -1; render(); } }
    });
  }

  // ---------- 이벤트 ----------
  // 모바일 터치 길게 누르기(450ms) = 깃발 꽂기/빼기 — 깃발 모드로 전환하지 않아도 바로 깃발을 쓸 수 있습니다.
  var holdTimer = null, holdIdx = -1, holdStart = null, holdFlagAt = 0;
  function clearHold() {
    if (holdTimer) { clearTimeout(holdTimer); holdTimer = null; }
    holdIdx = -1; holdStart = null;
    Array.prototype.forEach.call(msBoard ? msBoard.querySelectorAll('.ms-cell.ms-holding') : [], function (el) { el.classList.remove('ms-holding'); });
  }
  if (msBoard) {
    msBoard.addEventListener('pointerdown', function (e) {
      var b = e.target.closest ? e.target.closest('.ms-cell') : null;
      if (!b || !state || state.over || state.flagMode) return;
      if (e.pointerType !== 'touch' && e.pointerType !== 'pen') return;
      holdFlagAt = 0;
      clearHold();
      holdIdx = +b.dataset.i;
      holdStart = { x: e.clientX, y: e.clientY };
      b.classList.add('ms-holding');
      holdTimer = setTimeout(function () {
        holdTimer = null;
        if (!state || state.over || holdIdx < 0) return;
        var idx = holdIdx;
        var cell = state.cells[idx];
        if (!cell || cell.revealed) return;
        holdFlagAt = Date.now();
        toggleFlag(idx);
        if (navigator.vibrate) { try { navigator.vibrate(18); } catch (e2) { /* noop */ } }
        setMsg((state.cells[idx].flagged ? '🚩 깃발을 꽂았습니다.' : '깃발을 해제했습니다.') + ' 길게 누르기로 언제든 깃발을 꽂고 뺄 수 있어요.');
        MD.toast(state.cells[idx].flagged ? '🚩 깃발 꽂음 (길게 누르기)' : '깃발 해제');
      }, 450);
    });
    msBoard.addEventListener('pointermove', function (e) {
      if (!holdStart) return;
      if (Math.abs(e.clientX - holdStart.x) > 12 || Math.abs(e.clientY - holdStart.y) > 12) clearHold();
    });
    msBoard.addEventListener('pointerup', clearHold);
    msBoard.addEventListener('pointercancel', clearHold);
    msBoard.addEventListener('pointerleave', clearHold);
    msBoard.addEventListener('click', function (e) {
      var b = e.target.closest ? e.target.closest('.ms-cell') : null;
      if (!b) return;
      if (holdFlagAt && Date.now() - holdFlagAt < 900) { holdFlagAt = 0; return; }
      var i = +b.dataset.i;
      if (state.flagMode) toggleFlag(i);
      else reveal(i);
    });
    msBoard.addEventListener('contextmenu', function (e) {
      var b = e.target.closest ? e.target.closest('.ms-cell') : null;
      if (!b) return;
      e.preventDefault();
      toggleFlag(+b.dataset.i);
    });
    msBoard.addEventListener('dblclick', function (e) {
      var b = e.target.closest ? e.target.closest('.ms-cell') : null;
      if (!b) return;
      chord(+b.dataset.i);
    });
  }
  if (btnFlag) btnFlag.addEventListener('click', function () {
    if (!state) return;
    state.flagMode = !state.flagMode;
    syncButtons();
    render();
    setMsg(state.flagMode ? '깃발 모드가 켜졌습니다. 칸을 누르면 깃발이 꽂히고, 다시 누르면 해제됩니다. (길게 누르기는 모드와 상관없이 깃발)' : '깃발 모드가 꺼졌습니다. 칸을 누르면 열립니다. (스마트폰은 길게 누르기, PC는 우클릭으로도 깃발)');
    MD.toast(state.flagMode ? '🚩 깃발 모드 ON — 칸을 누르면 깃발을 꽂습니다.' : '깃발 모드 OFF — 칸을 누르면 엽니다. 길게 누르기로 깃발.');
  });
  if (faceBtn) faceBtn.addEventListener('click', function () { if (!state) return; if (state.daily) startDaily(state.dailyKey); else newGame(state.mode); });
  if (btnBeginner) btnBeginner.addEventListener('click', function () { newGame('beginner'); MD.set('minesweeper:mode', 'beginner'); });
  if (btnInter) btnInter.addEventListener('click', function () { newGame('intermediate'); MD.set('minesweeper:mode', 'intermediate'); });
  if (btnExpert) btnExpert.addEventListener('click', function () { newGame('expert'); MD.set('minesweeper:mode', 'expert'); });
  // ‘오늘의 도전’ 버튼 — 명시적으로 누르면 이미 깬 오늘의 판도 다시 엽니다.
  if (btnDaily) btnDaily.addEventListener('click', function () {
    startDaily();
    if (MD.isDailyDone && MD.isDailyDone('minesweeper')) MD.toast('📅 오늘의 도전 판을 다시 열었어요 — 같은 판으로 한 번 더 도전해 보세요.');
    else MD.toast('📅 오늘의 도전 — ' + MD.dateLabel(MD.dateKey()) + ' 고정 판(초급 9×9)이에요.');
  });
  if (btnHint) btnHint.addEventListener('click', showHint);
  if (optNoGuess) optNoGuess.addEventListener('click', function () {
    noGuessOn = !noGuessOn;
    MD.set('minesweeper:noguess', noGuessOn ? '1' : '0');
    syncNoGuessBtn();
    MD.toast(noGuessOn ? '🧭 추측 없는 판 ON — 첫 클릭 뒤 논리만으로 끝까지 풀 수 있는 배치만 냅니다.' : '🧭 추측 없는 판 OFF — 일반 무작위 배치로 진행합니다.');
    if (state && !state.started) newGame(state.mode);
  });
  syncNoGuessBtn();

  window.addEventListener('resize', function () { if (state) render(); else syncScrollHint(); });
  tickTimer = setInterval(function () { if (state && state.started && !state.over) stats(); }, 500);

  // 선택형 챌린지(2026-12-24e): 3분 타임어택 종료·새 게임·이 판 다시
  MD.setChallengeHooks && MD.setChallengeHooks({
    freeze: function () {
      if (!state || state.over) return false;
      stopTimer(); state.over = true; state.won = false;
      MD.cancelHintFlow && MD.cancelHintFlow();
      clearSave(); render(); stats();
      return true;
    },
    onNew: function () { newGame(state ? state.mode : modePref); },
    onReplay: function () { replaySame(); }
  });

  // 오터치 방지: 3회 이상 진행 중인 판에서 새 게임(🙂/난이도)으로 넘어갈 때 1회 확인
  MD.setRestartGuard(function () {
    if (!state || state.over || !state.started) return 0;
    return (state.revealedCount + state.flags >= 3) ? (state.revealedCount + state.flags) : 0;
  });
  // 시작: ① 저장한 장면(?scene=) ② 공유 링크(?seed=&mode=&first=&rules=&gen=1) ③ 이어하기(?resume=1) ④ 새 게임
  var didInit = false;
  var initScene = MD.takeSceneFromQuery('minesweeper');
  if (initScene) {
    if (restoreFromObject(initScene.state)) setMsg('📌 저장한 장면을 불러왔습니다 — 이어서 풀어 보세요.');
    didInit = true;
  }
  var initShare = MD.shareQuery();
  if (!didInit && initShare.has) {
    var shMode = MODES[initShare.mode] ? initShare.mode : modePref;
    var shDaily = !!initShare.daily;
    if (shDaily) { noGuessOn = true; MD.set('minesweeper:noguess', '1'); syncNoGuessBtn(); }
    else if (initShare.rules === 'random') { noGuessOn = false; MD.set('minesweeper:noguess', '0'); syncNoGuessBtn(); }
    else if (initShare.rules === 'noguess') { noGuessOn = true; MD.set('minesweeper:noguess', '1'); syncNoGuessBtn(); }
    newGame(shDaily ? DAILY_MODE : shMode, { seed: initShare.seed, daily: shDaily, dailyKey: shDaily ? (initShare.daily || MD.dateKey()) : null });
    var firstIdx = MD.qInt('first', 0, 100000);
    if (!shDaily && firstIdx != null && firstIdx >= 0 && firstIdx < state.cells.length) reveal(firstIdx);
    MD.toast(shDaily ? '🔗 공유된 오늘의 도전 판으로 시작했습니다 — 같은 날 누가 풀어도 같은 판이 열려요.' : '🔗 공유된 판으로 시작했습니다 — 같은 자리를 누르면 같은 판이 열려요.');
    didInit = true;
  }
  if (!didInit && MD.qStr('resume') === '1') {
    var pm = MD.getProgressMap();
    if (pm && pm.minesweeper && pm.minesweeper.state && restoreFromObject(pm.minesweeper.state)) {
      MD.toast('↩ 하던 게임을 이어서 엽니다 — ' + (pm.minesweeper.note || ''));
      didInit = true;
    }
  }
  // 자동 저장된 중단 상태(md:minesweeper:save)가 있으면 즉시 이어서 재개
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
    // ⑤ 오늘의 도전 — ① ?daily=YYYY-MM-DD(지난 날짜) ② ?daily=1·today(명시적 오늘 도전) ③ 일반 진입: 오늘의 도전을 아직 안 깼으면 오늘의 도전
    //   ④ 이미 깼으면(20261225c 규칙) 같은 판을 다시 열지 않고 새 무작위 판을 시작합니다. ‘오늘의 도전’ 버튼으로는 다시 열 수 있어요.
    var initDaily = MD.dailyFromQuery();
    var qDaily = MD.qStr('daily');
    var explicitToday = (qDaily === '1' || qDaily === 'today');
    if (initDaily && initDaily !== MD.dateKey()) {
      startDaily(initDaily);
      MD.toast('📅 ' + MD.dateLabel(initDaily) + ' 도전 — 그날의 공용 판을 불러왔습니다.');
    } else if (explicitToday || MD.shouldOpenDaily('minesweeper')) {
      startDaily();
    } else {
      newGame(modePref);
      MD.toast('오늘의 도전을 이미 깼어요 — 새 판을 시작합니다.');
    }
  }

  // 막힌 장면 저장 · 공유 링크 제공자
  MD.setSceneProvider(function () {
    if (!state || state.over) return null;
    var cfg = MODES[state.mode];
    var note = (state.daily ? MD.dailyTag(state.dailyKey) + ' (' + cfg.name + ' ' + cfg.w + '×' + cfg.h + ')' : cfg.name + ' ' + cfg.w + '×' + cfg.h) + (state.started ? ' · ' + state.revealedCount + '칸 열림' : ' · 첫 클릭 전') + ' · ' + MD.fmtTime(getElapsed());
    return { game: 'minesweeper', title: '지뢰찾기', note: note, state: sceneState() };
  });
  MD.setShareInfo(function () {
    if (!state) return null;
    var cfg = MODES[state.mode];
    return { game: 'minesweeper', gameName: '지뢰찾기', seed: state.seed, mode: state.daily ? 'daily' : state.mode,
      modeLabel: (state.daily ? MD.dailyTag(state.dailyKey) + ' · ' : '') + cfg.name + ' ' + cfg.w + '×' + cfg.h,
      daily: !!state.daily, dateKey: state.daily ? (state.dailyKey || undefined) : undefined,
      rules: (state.noguessMode || noGuessOn) ? 'noguess' : 'random', extra: { first: (state.started && !state.daily && state.firstIdx >= 0) ? state.firstIdx : undefined } };
  });
  window.addEventListener('pagehide', function () { if (state && !state.over) persistSave(); });
  document.addEventListener('visibilitychange', function () { if (document.hidden && state && !state.over) persistSave(); });

  // =====================================================================
  // 📖 배우기 — 지뢰찾기 실전 인터랙티브 튜토리얼 (2026-12-24f)
  //  · 9×9 고정 지뢰 배치에서 첫 칸 열기 → '1' 주변 마지막 닫힌 칸은 100% 지뢰 → 깃발 →
  //    깃발이 채워진 숫자 주변의 안전한 칸 열기(직접 클릭 또는 더블클릭)를 체험합니다.
  // =====================================================================
  var TUT_MINES = { 10: 1, 13: 1, 16: 1, 40: 1, 48: 1, 61: 1, 69: 1, 70: 1, 78: 1, 79: 1 };
  var TUT_REVEALED = { 22: 1, 23: 1, 24: 1, 29: 1, 30: 1, 31: 1, 32: 1, 38: 1, 39: 1, 41: 1 };
  function tutBuildState() {
    var w = 9, h = 9, cells = [], i;
    for (i = 0; i < w * h; i++) cells.push({ mine: !!TUT_MINES[i], adj: 0, revealed: !!TUT_REVEALED[i], flagged: false });
    for (i = 0; i < w * h; i++) {
      var r = Math.floor(i / w), c = i % w, cnt = 0;
      for (var dr = -1; dr <= 1; dr++) {
        for (var dc = -1; dc <= 1; dc++) {
          if (!dr && !dc) continue;
          var nr = r + dr, nc = c + dc;
          if (nr < 0 || nr >= h || nc < 0 || nc >= w) continue;
          if (TUT_MINES[nr * w + nc]) cnt++;
        }
      }
      cells[i].adj = cnt;
    }
    var rev = 0;
    for (i = 0; i < w * h; i++) if (cells[i].revealed) rev++;
    return {
      mode: 'beginner', w: w, h: h, mines: 10, cells: cells, seed: 0,
      started: true, over: false, won: false, flags: 0, revealedCount: rev,
      exploded: -1, elapsed: 0, _t0: null, flagMode: false, hint: -1, hintAction: 'safe',
      noguess: false, noguessMode: false, genAttempts: 0, genMs: 0, firstIdx: 12, poolUsed: false, tut: true
    };
  }
  var tutSaved = null;
  function tutEnter() {
    if (MD.cancelHintFlow) MD.cancelHintFlow();
    MD.hideOverlay(overlay);
    tutSaved = { state: state, flagModeVal: state ? state.flagMode : false };
    state = tutBuildState();
    render(); stats(); syncButtons();
    setMsg('배우기 — 반짝이는 칸을 차례대로 눌러 보세요.');
  }
  function tutExit() {
    if (tutSaved) { state = tutSaved.state; tutSaved = null; }
    MD.hideOverlay(overlay);
    render(); stats(); syncButtons();
  }
  function tutRestart() {
    state = tutBuildState();
    render(); stats(); syncButtons();
    setMsg('배우기 — 반짝이는 칸을 차례대로 눌러 보세요.');
  }
  function tutPlayReal() { newGame(modePref); }
  function tutIs(v) { return !!(state && state.tut && v); }
  function tutCell(i) { return msBoard ? msBoard.querySelector('.ms-cell[data-i="' + i + '"]') : null; }

  var tutSteps = [
    {
      tag: '칸 열기',
      what: '반짝이는 칸(2번째 줄·4번째 칸)을 눌러 여세요.',
      why: '첫 칸은 지뢰가 아니에요. 열린 칸의 숫자는 그 주변 8칸에 지뢰가 몇 개 있는지 알려줘요. 숫자 1은 ‘주변에 지뢰 1개’라는 뜻이에요.',
      targetLabel: '2번째 줄·4번째 칸',
      targets: function () { return tutCell(12); },
      allow: function (el) { return !!(el && el.closest && el.closest('.ms-cell[data-i="12"]')); },
      done: function () { return tutIs(state.cells[12].revealed); },
      wrong: '지금은 반짝이는 칸(2번째 줄·4번째 칸)을 누르세요.'
    },
    {
      tag: '깃발 꽂기',
      what: '4번째 줄·5번째 칸의 숫자 1을 보세요. 그 주변에서 아직 닫힌 칸은 5번째 줄·5번째 칸 하나뿐이라, 그 칸이 100% 지뢰예요. 깃발을 꽂아 표시해 두세요.',
      why: '숫자 1은 주변 8칸에 지뢰가 1개 있다는 뜻이에요. 먼저 ‘깃발’ 단추를 눌러 깃발 모드를 켠 뒤 그 칸을 누르세요. (PC는 칸을 우클릭, 스마트폰은 길게 눌러도 꽂혀요.) 지뢰 칸을 그냥 누르면 펑 터져요.',
      targetLabel: '깃발 단추 → 지뢰 칸',
      phase: function () { return state.flagMode ? 2 : 1; },
      pointer: function () { return state.flagMode ? '② 지뢰 칸을 누르세요' : '① 깃발 단추를 누르세요'; },
      targets: function () { return state.flagMode ? tutCell(40) : document.getElementById('btn-flag'); },
      allow: function (el, kind) {
        if (!el || !el.closest) return false;
        if (el.closest('#btn-flag')) return true;                 // 깃발 모드 켜고 끄기
        if (!el.closest('.ms-cell[data-i="40"]')) return false;
        return kind === 'contextmenu' || state.flagMode === true || kind === 'hold';
      },
      done: function () { return tutIs(state.cells[40].flagged === true); },
      wrong: function (el) {
        if (state.flagMode) return '이제 반짝이는 지뢰 칸(5번째 줄·5번째 칸)을 누르세요.';
        if (el && el.closest && el.closest('.ms-cell[data-i="40"]')) return '지뢰 칸을 그냥 누르면 펑 터져요! 먼저 반짝이는 깃발 단추를 눌러 깃발 모드를 켜세요.';
        return '지금은 반짝이는 깃발 단추를 먼저 누르세요.';
      }
    },
    {
      tag: '안전한 칸 열기',
      what: '깃발을 꽂았으니 이제 4번째 줄·4번째 칸 숫자 1 주변의 남은 두 칸(3번째 줄 3번째 칸과 4번째 칸)은 모두 안전해요. 반짝이는 두 칸을 눌러 여세요.',
      why: '숫자 1 주변의 지뢰 1개에 깃발을 꽂았으니 나머지 닫힌 칸에는 지뢰가 없어요. 깃발을 단서로 삼아 안전한 칸을 여는 게 지뢰찾기의 기본이에요. 숫자 칸을 두 번 누르면 주변 안전한 칸을 한 번에 열 수도 있어요.',
      targetLabel: '안전한 칸',
      pointer: function () { return state.cells[20].revealed ? '이제 두 번째 칸을 누르세요' : '① 안전한 칸을 누르세요'; },
      targets: function () {
        var out = [];
        if (!state.cells[20].revealed) out.push(tutCell(20));
        if (!state.cells[21].revealed) out.push(tutCell(21));
        return out;
      },
      allow: function (el, kind) {
        if (!el || !el.closest) return false;
        if (el.closest('.ms-cell[data-i="20"]') || el.closest('.ms-cell[data-i="21"]')) return kind !== 'contextmenu';
        if (el.closest('.ms-cell[data-i="30"]') && kind === 'dblclick') return true;
        return false;
      },
      enter: function () { if (state.flagMode) { state.flagMode = false; syncButtons(); render(); } },
      done: function () { return tutIs(state.cells[20].revealed && state.cells[21].revealed); },
      wrong: function () {
        return '지금은 반짝이는 안전한 두 칸을 눌러 여세요. 깃발을 꽂은 지뢰 옆의 나머지 칸은 모두 안전해요.';
      }
    },
    { final: true, doneText: '첫 칸 열기, 숫자 1 주변의 마지막 닫힌 칸은 100% 지뢰라는 점, 깃발 꽂기, 깃발을 단서로 안전한 칸 열기까지 해 봤어요. 이제 실전 한 판을 시작해 보세요!' }
  ];

  MD.tutorial.register({
    game: 'minesweeper', steps: tutSteps,
    mount: function () { return msBoard; },
    enter: tutEnter, exit: tutExit, restart: tutRestart, playReal: tutPlayReal
  });
  var btnLearn = document.getElementById('btn-learn');
  if (btnLearn) btnLearn.addEventListener('click', function () { MD.tutorial.toggle(); });

  // 검증용 훅 (?test=1 일 때만)
  if (/[?&]test=1\b/.test(window.location.search)) {
    window.__mdTest = { state: function () { return state; }, hint: computeHint, showHint: showHint,
      sceneState: function () { return sceneState(); },
      saved: function () { return MD.get(SAVE_KEY, null); },
      saveState: function () { return serializeSave(); },
      replaySame: function () { replaySame(); },
      restoreObject: function (o) { return restoreFromObject(o); },
      poolInfo: function () { return window.MD_MS_NOGUESS_POOL ? Object.keys(window.MD_MS_NOGUESS_POOL).map(function (k) { return k + ':' + Object.keys(window.MD_MS_NOGUESS_POOL[k].maps).length; }).join(',') : 'none'; },
      poolLookup: function (mode, cell, seed) {
        var cfg = MODES[mode]; if (!cfg) return null;
        var l = noGuessFromPool(mode, cell, seed || 1);
        if (!l) return null;
        return logicSolve(l.adj, neighborTable(cfg.w, cfg.h), cfg.w, cfg.h, cfg.mines, cell);
      },
      // 사전 생성 풀 제작용: mode의 cellIdx를 첫 클릭으로 하는 무추측 엽을 찾는다.
      findNoGuess: function (mode, cellIdx, seedInt, maxAtt) {
        var cfg = MODES[mode];
        if (!cfg) return null;
        var savedState = state;
        state = { mode: mode, w: cfg.w, h: cfg.h, mines: cfg.mines, cells: [] };
        var nb = neighborTable(cfg.w, cfg.h);
        var rng = MD.mulberry32(seedInt >>> 0);
        var found = null;
        var lim = maxAtt || 4000;
        for (var a = 0; a < lim; a++) {
          var cand = randomPlacement(cellIdx, rng);
          var res = logicSolve(cand.adj, nb, cfg.w, cfg.h, cfg.mines, cellIdx);
          if (res.solved) { found = cand; break; }
        }
        state = savedState;
        if (!found) return null;
        var hex = '', n = cfg.w * cfg.h;
        for (var i = 0; i < n; i += 4) {
          var v = 0;
          for (var b = 0; b < 4; b++) if (i + b < n && found.mine[i + b]) v |= (1 << b);
          hex += v.toString(16);
        }
        return hex;
      },
      // 풀 판 검증: 대표 칸과 같은 궤도의 여러 칸(굑대칭 변환 포함)에서도 추측 없이 풀리는지
      checkPoolBoard: function (mode, repCell, hex) {
        var cfg = MODES[mode];
        if (!cfg) return false;
        var w = cfg.w, h = cfg.h, K = symCount(w, h);
        for (var k = 0; k < K; k++) {
          var p = symApply(k, Math.floor(repCell / w), repCell % w, w, h);
          var cell = p[0] * w + p[1];
          // repCell을 궤도 최소로 보는 대표 조건만 검사: 이 칸에서 풀리면 같은 궤도 전체가 풀림
          var place = poolBoardToPlacement(mode, repCell, hex);
          var res = logicSolve(place.adj, neighborTable(w, h), w, h, cfg.mines, repCell);
          if (!res.solved) return false;
          var place2 = poolBoardToPlacement(mode, cell, hex);
          var res2 = logicSolve(place2.adj, neighborTable(w, h), w, h, cfg.mines, cell);
          if (!res2.solved) return false;
        }
        return true;
      },
      // 20261226d · 오늘의 도전 검증용: 날짜 시드로 같은 판이 재현되는지(결정적 PRNG) · 스크롤 안내 상태
      dailySeed: function (dk) { return dailySeedOf(dk); },
      dailyStart: function () { return dailyStartIdx(); },
      dailyPlacementFor: function (dk) {
        var cfg = MODES[DAILY_MODE], dkey = dk || MD.dateKey(), savedState = state;
        state = { mode: DAILY_MODE, w: cfg.w, h: cfg.h, mines: cfg.mines, cells: [], dailyKey: dkey, seed: MD.dailyNumber('minesweeper', dkey) };
        var dl = dailyPlacement();
        var hex = '', n = cfg.w * cfg.h;
        for (var i = 0; i < n; i += 4) { var v = 0; for (var b = 0; b < 4; b++) if (i + b < n && dl.mine[i + b]) v |= (1 << b); hex += v.toString(16); }
        var out = { hex: hex, attempts: dl.attempts, pool: !!dl.pool, start: Math.floor(cfg.h / 2) * cfg.w + Math.floor(cfg.w / 2) };
        state = savedState;
        return out;
      },
      boardHex: function () {
        if (!state) return '';
        var hex = '', n = state.w * state.h;
        for (var i = 0; i < n; i += 4) { var v = 0; for (var b = 0; b < 4; b++) if (i + b < n && state.cells[i + b].mine) v |= (1 << b); hex += v.toString(16); }
        return hex;
      },
      scrollHint: function () {
        return { hidden: msHint ? msHint.hidden : null, text: msHintText ? msHintText.textContent : '',
          canRight: msWrap ? msWrap.classList.contains('can-scroll-right') : false,
          badge: msWrap ? msWrap.classList.contains('show-scroll-badge') : false,
          fadeOp: (function () { var f = document.getElementById('msScrollFade'); return f ? parseFloat(getComputedStyle(f).opacity) : null; })(),
          sl: msScroll ? Math.round(msScroll.scrollLeft) : 0, max: msScroll ? msScroll.scrollWidth - msScroll.clientWidth : 0,
          goHidden: msHintGo ? msHintGo.hidden : null };
      },
      noGuess: function () { return noGuessOn; },
      setNoGuess: function (on) { noGuessOn = !!on; MD.set('minesweeper:noguess', noGuessOn ? '1' : '0'); syncNoGuessBtn(); if (state) newGame(state.mode); },
      // 현재 첫 클릭 위치에서 실제 배치를 숫자만으로 끝까지 풀 수 있는지 (추측 없음 검증)
      verifyNoGuess: function () {
        if (!state || state.firstIdx < 0) return null;
        var n = state.cells.length, adj = new Int8Array(n);
        for (var i = 0; i < n; i++) adj[i] = state.cells[i].adj;
        var r = logicSolve(adj, neighborTable(state.w, state.h), state.w, state.h, state.mines, state.firstIdx);
        return { solved: r.solved, steps: r.steps, attempts: state.genAttempts, ms: state.genMs, noguess: state.noguess };
      },
      // 테스트용: 지뢰 위치를 직접 지정한 판을 불러온다 (첫 칸만 열린 상태)
      setBoard: function (mineIdxArr, startIdx, revealedIdxArr) {
        var n = state.cells.length, nb = neighborTable(state.w, state.h);
        var mines = {}; (mineIdxArr || []).forEach(function (m) { mines[m] = true; });
        state.started = true; state.over = false; state.won = false; state.firstIdx = startIdx;
        state.exploded = -1; state.flags = 0; state.revealedCount = 0; state.elapsed = 0; state._t0 = Date.now(); state.hint = -1;
        for (var i = 0; i < n; i++) {
          var c = state.cells[i];
          c.mine = !!mines[i]; c.flagged = false; c.revealed = false; c.adj = 0;
        }
        for (var j = 0; j < n; j++) {
          if (state.cells[j].mine) continue;
          var cnt = 0, ns = nb[j];
          for (var q = 0; q < ns.length; q++) if (state.cells[ns[q]].mine) cnt++;
          state.cells[j].adj = cnt;
        }
        var rev = revealedIdxArr || [startIdx];
        for (var r = 0; r < rev.length; r++) {
          var idx = rev[r];
          if (state.cells[idx].mine || state.cells[idx].revealed) continue;
          state.cells[idx].revealed = true; state.revealedCount++;
        }
        MD.hideOverlay(overlay); MD.clearEnded();
        render(); stats();
      },
      win: function () { if (state && !state.over) win(); },
      lose: function () { if (state && !state.over) { state.started = true; if (!state._t0) state._t0 = Date.now(); lose(); } } };
  }
})();
