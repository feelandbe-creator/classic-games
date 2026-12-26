#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""노노그램 보통(10×10) 데일리 도안 생성·검증기 — v=20261226d

실행:
  python3 projects/classic-games/tools/build_nonogram_daily.py verify
      → js/nonogram.js 의 RAW_BANK.medium 모든 도안이 '줄 논리 전파'만으로 끝까지 풀리는지 확인
  python3 projects/classic-games/tools/build_nonogram_daily.py gen <seed> <count> <out.json> [seconds]
      → 무작위 10×10 밀기(담금질) 탐색으로 줄 논리로 완주되는 도안을 생성해 JSON 목록으로 저장

원리: 도안에서 행·열 단서를 계산한 뒤, 각 줄의 가능한 배치(placements)를 모두 나열해
  · 모든 배치에서 채워지는 칸 = 채움, · 어떤 배치에서도 채워지지 않는 칸 = 빈칸 으로 확정하고
  더 이상 확정되는 칸이 없을 때까지 반복합니다. 200칸(10행+10열 × 10칸)이 모두 확정되면
  줄 논리만으로 풀 수 있고 해답도 유일합니다. 담금질은 '확정된 칸 수'를 점수로 올립니다.
"""
import json
import math
import random
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NG_JS = ROOT / "js" / "nonogram.js"
N = 10
FULL = (1 << N) - 1

_PL = {}


def runs_of_line(bits):
    out, run = [], 0
    for b in bits:
        if b:
            run += 1
        elif run:
            out.append(run)
            run = 0
    if run:
        out.append(run)
    return out


def placements(n, clue):
    key = (n, tuple(clue))
    if key in _PL:
        return _PL[key]
    res = []
    k = len(clue)
    if k == 0:
        res = [0]
    else:
        def rec(i, start, mask):
            if i == k:
                res.append(mask)
                return
            c = clue[i]
            rest = sum(clue[i:])
            last = n - rest - (k - 1 - i)
            for p in range(start, last + 1):
                rec(i + 1, p + c + 1, mask | (((1 << c) - 1) << p))
        rec(0, 0, 0)
    _PL[key] = res
    return res


def propagate(n, grid):
    """줄 논리 전파 → 확정된 칸 수(0~200). 모순이면 0."""
    rowc = [runs_of_line(grid[r]) for r in range(n)]
    colc = [runs_of_line([grid[r][c] for r in range(n)]) for c in range(n)]
    rf = [0] * n; re = [0] * n; cf = [0] * n; ce = [0] * n
    changed = True
    while changed:
        changed = False
        for r in range(n):
            uni, inter, cnt = 0, FULL, 0
            for m in placements(n, rowc[r]):
                if (m & re[r]) or (((~m) & rf[r]) & FULL):
                    continue
                uni |= m; inter &= m; cnt += 1
            if cnt == 0:
                return 0
            f = rf[r] | inter; e = re[r] | (FULL & ~uni)
            if f & e:
                return 0
            if f != rf[r] or e != re[r]:
                rf[r] = f; re[r] = e; changed = True
        for c in range(n):
            uni, inter, cnt = 0, FULL, 0
            for m in placements(n, colc[c]):
                if (m & ce[c]) or (((~m) & cf[c]) & FULL):
                    continue
                uni |= m; inter &= m; cnt += 1
            if cnt == 0:
                return 0
            f = cf[c] | inter; e = ce[c] | (FULL & ~uni)
            if f & e:
                return 0
            if f != cf[c] or e != ce[c]:
                cf[c] = f; ce[c] = e; changed = True
    det = 0
    for r in range(n):
        det += bin(rf[r] | re[r]).count("1")
    for c in range(n):
        det += bin(cf[c] | ce[c]).count("1")
    return det


def seed_grid(rng, sym):
    g = [[1 if rng.random() < rng.uniform(0.32, 0.6) else 0 for _ in range(N)] for _ in range(N)]
    if sym:
        for r in range(N):
            for c in range(N // 2):
                g[r][N - 1 - c] = g[r][c]
    return g


def anneal(rng, g, iters=20000, fmin=28, fmax=58):
    def fc(x):
        return sum(map(sum, x))
    cur = [row[:] for row in g]
    cs = propagate(N, cur)
    best = [row[:] for row in cur]
    bs = cs
    if bs >= 200:
        return best, bs
    t0 = 6.0
    for it in range(iters):
        t = max(0.15, t0 * (1 - it / iters))
        g2 = [row[:] for row in cur]
        if rng.random() < 0.7:  # 교환: 채움→빈칸, 빈칸→채움 (채운 칸 수 유지)
            for _ in range(30):
                r1 = rng.randrange(N); c1 = rng.randrange(N); r2 = rng.randrange(N); c2 = rng.randrange(N)
                if g2[r1][c1] == 1 and g2[r2][c2] == 0:
                    g2[r1][c1] = 0; g2[r2][c2] = 1
                    break
            else:
                continue
            ns = propagate(N, g2)
        else:  # 한 칸 뒤집기 (채운 칸 수 범위 안)
            r = rng.randrange(N); c = rng.randrange(N)
            g2[r][c] ^= 1
            if not (fmin <= fc(g2) <= fmax):
                continue
            ns = propagate(N, g2)
        if ns == 0:
            continue
        if ns >= cs or rng.random() < math.exp((ns - cs) / t):
            cur = g2; cs = ns
            if ns > bs:
                bs = ns; best = [row[:] for row in g2]
            if bs >= 200:
                return best, bs
    return best, bs


def mirrors(k):
    rows = [k[i * N:(i + 1) * N] for i in range(N)]
    ms = []
    for name in range(4):
        rr = [list(x) for x in rows]
        if name & 1:
            rr = [list(reversed(x)) for x in rr]
        if name & 2:
            rr = rr[::-1]
        ms.append("".join("".join(x) for x in rr))
    return ms


def art_to_grid(art):
    return [[1 if ch == "#" else 0 for ch in row] for row in art.split("/")]


def load_bank_arts():
    txt = NG_JS.read_text(encoding="utf-8")
    m = re.search(r"medium:\s*\[(.*?)\n  \],\n  hard:", txt, re.S)
    body = m.group(1)
    return re.findall(r"art:\s*'([.#/]+)'", body)


def cmd_verify():
    arts = load_bank_arts()
    bad = []
    for i, a in enumerate(arts):
        if propagate(N, art_to_grid(a)) < 200:
            bad.append(i)
    print("medium art count:", len(arts), "line-logic solved:", len(arts) - len(bad), "bad:", bad[:5])
    return 0 if not bad else 1


def cmd_gen(seed, count, out, secs):
    rng = random.Random(seed)
    t0 = time.time()
    found, seen = [], set()
    while len(found) < count and time.time() - t0 < secs:
        sym = rng.random() < 0.6
        best, bs = anneal(rng, seed_grid(rng, sym), 20000)
        if bs < 200:
            continue
        fill = sum(map(sum, best))
        if fill < 26 or fill > 62:
            continue
        key = "".join("".join("#" if v else "." for v in row) for row in best)
        if any(mm in seen for mm in mirrors(key)):
            continue
        for mm in mirrors(key):
            seen.add(mm)
        found.append(key)
        print("found", len(found), "fill", fill, "t=%.0fs" % (time.time() - t0), flush=True)
    Path(out).write_text(json.dumps(found), encoding="utf-8")
    return 0


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "verify"
    if cmd == "verify":
        sys.exit(cmd_verify())
    elif cmd == "gen":
        sys.exit(cmd_gen(int(sys.argv[2]), int(sys.argv[3]), sys.argv[4], float(sys.argv[5]) if len(sys.argv) > 5 else 200))
    else:
        print(__doc__)
