#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""크로스 섬(Cross Sums) 퍼즐 뱅크 생성기 — v=20261226b

실행: python3 projects/classic-games/tools/build_kakuro_puzzles.py
출력: projects/classic-games/js/kakuro-puzzles.js  (window.MD_KAKURO_BANK)

각 퍼즐은
  · 흰 칸을 채운 숫자 해답(sol)이 정확히 하나(유일해)이고,
  · '조합 후보 소거' 논리만으로 끝까지 풀 수 있음(논리 풀이 가능)을
  이 스크립트의 자체 솔버로 사전 검증한 것만 수록합니다.
"""
import json
import random
from itertools import combinations, permutations
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "js" / "kakuro-puzzles.js"

# 길이 k 구간에 1~9 중 서로 다른 k개 숫자를 넣어 합이 s가 되는 조합들 (사전 계산)
COMBOS = {}
for k in range(1, 9):
    for c in combinations(range(1, 10), k):
        COMBOS.setdefault((k, sum(c)), []).append(c)


def runs_of(n, black):
    """(방향, 칸 인덱스 목록) — 가로/세로로 이어진 흰 칸 구간(길이 2 이상)."""
    out = []
    for r in range(n):
        c = 0
        while c < n:
            if black[r * n + c]:
                c += 1
                continue
            cells = []
            while c < n and not black[r * n + c]:
                cells.append(r * n + c)
                c += 1
            if len(cells) >= 2:
                out.append(("a", cells))
    for c in range(n):
        r = 0
        while r < n:
            if black[r * n + c]:
                r += 1
                continue
            cells = []
            while r < n and not black[r * n + c]:
                cells.append(r * n + c)
                r += 1
            if len(cells) >= 2:
                out.append(("d", cells))
    return out


def valid_black(n, black, rmax=0.60):
    """검은 칸 배치 검증: 흰 칸이 가로·세로 어느 쪽에서든 길이 2 이상 구간에 속해야 하고,
    구간 길이는 2~8, 검은 칸 비율 25%~rmax(기본 60% · 9×9 어려움은 70%까지)."""
    if black[0] == 0 or black[n * n - 1] == 0:
        return False
    for r in range(n):
        c = 0
        while c < n:
            if black[r * n + c]:
                c += 1
                continue
            st = c
            while c < n and not black[r * n + c]:
                c += 1
            if c - st < 2 or c - st > 8:
                return False
    for c in range(n):
        r = 0
        while r < n:
            if black[r * n + c]:
                r += 1
                continue
            st = r
            while r < n and not black[r * n + c]:
                r += 1
            if r - st < 2 or r - st > 8:
                return False
    ratio = sum(black) / (n * n)
    return 0.25 <= ratio <= rmax


def repair_black(n, black):
    """고립(어느 방향으로도 길이 1) 흰 칸을 검은 칸으로 바꿔 유효 배치로 다듬기."""
    black = black[:]
    for _ in range(80):
        ch = False
        for i in range(n * n):
            if black[i]:
                continue
            r, c = divmod(i, n)
            h = (c > 0 and not black[i - 1]) or (c < n - 1 and not black[i + 1])
            v = (r > 0 and not black[i - n]) or (r < n - 1 and not black[i + n])
            if not (h and v):
                black[i] = 1
                ch = True
        if not ch:
            break
    return black


def gen_fill(n, black, runs, rng):
    """해답 채우기: 모든 구간에서 숫자가 겹치지 않게 1~9 배치 (백트래킹)."""
    sol = [0] * (n * n)
    run_of = {i: [] for i in range(n * n)}
    for ri, (d, cells) in enumerate(runs):
        for i in cells:
            run_of[i].append(ri)

    def ok(i, v):
        for ri in run_of[i]:
            for j in runs[ri][1]:
                if sol[j] == v:
                    return False
        return True

    idxs = [i for i in range(n * n) if not black[i]]
    def bt(k):
        if k == len(idxs):
            return True
        i = idxs[k]
        vals = list(range(1, 10))
        rng.shuffle(vals)
        for v in vals:
            if ok(i, v):
                sol[i] = v
                if bt(k + 1):
                    return True
                sol[i] = 0
        return False
    return sol if bt(0) else None


def clue_sums(runs, sol):
    return [(len(cells), sum(sol[i] for i in cells)) for _d, cells in runs]


def _run_meta(runs):
    cells = sorted({i for _d, c in runs for i in c})
    run_of = {i: [] for i in cells}
    for ri, (_d, c) in enumerate(runs):
        for i in c:
            run_of[i].append(ri)
    return cells, run_of


def count_solutions(n, runs, sums, limit=2, node_cap=400000):
    """흰 칸을 한 칸씩 채우는 DFS로 해답 개수 세기(유일해 검증 · limit에서 멈춤).
    구간마다 '남은 칸 수·남은 합'의 최소/최대 가능값으로 가지치기합니다."""
    cells, run_of = _run_meta(runs)
    k = len(runs)
    remain_cnt = [len(c) for _d, c in runs]
    remain_sum = list(sums)
    used = [set() for _ in range(k)]
    found = [0]
    nodes = [0]

    def bounds(rc):
        # rc칸(1~9, 서로 다름)으로 만들 수 있는 최소·최대 합
        return (rc * (rc + 1) // 2, rc * (19 - rc) // 2)

    def dfs(pos, assign):
        nonlocal nodes
        if found[0] >= limit or nodes[0] > node_cap:
            return
        nodes[0] += 1
        if pos == len(cells):
            found[0] += 1
            return
        i = cells[pos]
        for d in range(1, 10):
            ok = True
            for ri in run_of[i]:
                if d in used[ri]:
                    ok = False
                    break
                rc = remain_cnt[ri] - 1
                rs = remain_sum[ri] - d
                if rc == 0:
                    if rs != 0:
                        ok = False
                        break
                else:
                    lo, hi = bounds(rc)
                    if rs < lo or rs > hi:
                        ok = False
                        break
            if not ok:
                continue
            for ri in run_of[i]:
                used[ri].add(d); remain_cnt[ri] -= 1; remain_sum[ri] -= d
            assign[i] = d
            dfs(pos + 1, assign)
            del assign[i]
            for ri in run_of[i]:
                used[ri].discard(d); remain_cnt[ri] += 1; remain_sum[ri] += d
            if found[0] >= limit or nodes[0] > node_cap:
                return

    dfs(0, {})
    return found[0] if nodes[0] <= node_cap else limit


PERM = {}


def perms(k, s):
    """길이 k 구간·합 s의 가능한 숫자 배열(순열) 목록."""
    key = (k, s)
    if key not in PERM:
        PERM[key] = [p for c in COMBOS.get((k, s), []) for p in permutations(c)]
    return PERM[key]


def logic_state(runs, sums):
    """조합 후보 소거(순열 포함) 전파 결과 (확정 못 한 칸 수, 후보 총 개수). 모순이면 None.
    (0, N)이면 사람이 쓰는 기본 논리만으로 끝까지 풀리고 해답도 유일합니다."""
    cells, run_of = _run_meta(runs)
    cand = {i: set(range(1, 10)) for i in cells}
    fixed = {}
    for _it in range(200):
        changed = False
        for ri, (_d, c) in enumerate(runs):
            free = [i for i in c if i not in fixed]
            if not free:
                continue
            usedv = {fixed[i] for i in c if i in fixed}
            need = len(free)
            need_sum = sums[ri] - sum(fixed[i] for i in c if i in fixed)
            if need <= 5:
                opts = [pp for pp in perms(need, need_sum) if not (set(pp) & usedv) and all(pp[k] in cand[i] for k, i in enumerate(free))]
                if not opts:
                    return None
                for k, i in enumerate(free):
                    nc = cand[i] & {pp[k] for pp in opts}
                    if not nc:
                        return None
                    if nc != cand[i]:
                        cand[i] = nc
                        changed = True
            else:
                opts = [cb for cb in COMBOS.get((need, need_sum), []) if not (set(cb) & usedv)]
                if not opts:
                    return None
                union = set()
                for cb in opts:
                    union |= set(cb)
                for i in free:
                    nc = cand[i] & union
                    if not nc:
                        return None
                    if nc != cand[i]:
                        cand[i] = nc
                        changed = True
        for i in cells:
            if len(cand[i]) == 1 and i not in fixed:
                fixed[i] = next(iter(cand[i]))
                changed = True
            elif len(cand[i]) == 0:
                return None
        if len(fixed) == len(cells):
            return (0, len(cells))
        if not changed:
            break
    return (len(cells) - len(fixed), sum(len(cand[i]) for i in cells))


def logic_solve(n, runs, sums):
    st = logic_state(runs, sums)
    return bool(st and st[0] == 0)


def make_puzzle(n, rng):
    """1) 흰 칸 배치(검은 칸 42% 무작위 → 고립 칸 정리)에 해답을 채웁니다.
    2) '조합 후보 소거 논리로 확정되는 칸 수'가 늘어나는 쪽으로 흰 칸을 하나씩 검은 칸으로 바꾸는
       탐욕 탐색을 해, 기본 논리만으로 끝까지 풀리는(그래서 해답이 유일한) 퍼즐까지 좁힙니다.
       (9×9 어려움은 기본 논리로 끝까지 풀리려면 단서 밀도가 높아야 해 검은 칸 비율 상한을 70%까지 허용합니다.)
    3) 마지막으로 백트래킹 솔버로 해답이 정확히 1개인지 다시 확인합니다."""
    rmax = 0.70 if n >= 9 else 0.60
    p = 0.42
    black = [1 if rng.random() < p else 0 for _ in range(n * n)]
    black[0] = 1
    black[n * n - 1] = 1
    black = repair_black(n, black)
    if not valid_black(n, black, rmax):
        return None
    runs = runs_of(n, black)
    if len(runs) < 4:
        return None
    sol = gen_fill(n, black, runs, rng)
    if not sol:
        return None
    sums = [sum(sol[j] for j in c) for _d, c in runs]
    st = logic_state(runs, sums)
    steps = 0
    while st is not None and st[0] > 0 and steps < 40:
        steps += 1
        cands = [i for i in range(n * n) if not black[i]]
        rng.shuffle(cands)
        best = None
        for i in cands[:40]:
            b2 = black[:]
            b2[i] = 1
            if not valid_black(n, b2, rmax):
                continue
            runs2 = runs_of(n, b2)
            if len(runs2) < 4:
                continue
            sums2 = [sum(sol[j] for j in c) for _d, c in runs2]
            st2 = logic_state(runs2, sums2)
            if st2 is None:
                continue
            if st2 < st and (best is None or st2 < best[0]):
                best = (st2, b2, runs2, sums2)
                if st2[0] == 0:
                    break
        if best is None:
            break
        st, black, runs, sums = best
        sol = [0 if black[i] else sol[i] for i in range(n * n)]
    if st is not None and st[0] == 0 and count_solutions(n, runs, sums, 2) == 1:
        return {"n": n, "black": black, "sol": sol}
    return None


def load_existing():
    if not OUT.exists():
        return {"easy": [], "medium": [], "hard": []}
    txt = OUT.read_text(encoding="utf-8")
    i = txt.index("window.MD_KAKURO_BANK = ") + len("window.MD_KAKURO_BANK = ")
    j = txt.rindex(";")
    return json.loads(txt[i:j])


def save_bank(bank):
    OUT.write_text("// 크로스 섬(Cross Sums) 퍼즐 뱅크 — tools/build_kakuro_puzzles.py 로 생성·검증\n"
                   "// (유일해: 백트래킹 솔버로 확인 · 논리 풀이 가능: 조합 후보 소거 전파로 끝까지 풀림)\n"
                   "// 각 항목: { id, n(격자 크기), black[1=검은 단서 칸], sol[흰 칸 해답 1~9] }\n"
                   "window.MD_KAKURO_BANK = " + json.dumps(bank, separators=(",", ":")) + ";\n", encoding="utf-8")


def main():
    import sys
    import time
    secs = float(sys.argv[1]) if len(sys.argv) > 1 else 240
    only = sys.argv[2] if len(sys.argv) > 2 else None
    rng = random.Random(int(time.time() * 1000) % 1000003)
    bank = load_existing()
    plan = [("easy", 5, 8), ("medium", 7, 90), ("hard", 9, 8)]  # 20261226d: 데일리(medium) 90일분 이상 확보
    t0 = time.time()
    seen = {json.dumps([pz["n"], pz["black"], pz["sol"]]) for lv in bank.values() for pz in lv}
    for level, n, count in plan:
        if only and level != only:
            continue
        while len(bank[level]) < count and time.time() - t0 < secs:
            pz = make_puzzle(n, rng)
            if not pz:
                continue
            key = json.dumps([pz["n"], pz["black"], pz["sol"]])
            if key in seen:
                continue
            seen.add(key)
            pz["id"] = "%s-%02d" % (level, len(bank[level]) + 1)
            bank[level].append(pz)
            save_bank(bank)
            print("  +", pz["id"], "whites", sum(1 for x in pz["black"] if not x), "t=%.0fs" % (time.time() - t0), flush=True)
    save_bank(bank)
    print("bank:", {k: len(v) for k, v in bank.items()}, "elapsed %.0fs" % (time.time() - t0))


if __name__ == "__main__":
    main()
