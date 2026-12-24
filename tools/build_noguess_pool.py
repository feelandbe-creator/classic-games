#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Hey, My Brain! — 지뢰찾기 '추측 없는 판(No-Guess)' 사전 생성 풀 빌더

제한 시간 안에 무추측 배치를 찾지 못했을 때 일반 무작위 판으로 넘어가는 예외 경로를 없애기 위해,
각 난이도(초급 9×9·중급 16×16·고급 30×16)의 모든 대칭 궤도 대표 칸마다
추측 없이 끝까지 풀리는 지뢰 배치를 미리 찾아 `js/minesweeper-pool.js`에 저장합니다.

- 정사각 보드는 회전·대칭 8가지, 직사각(30×16)은 상하·좌우·180° 4가지 대칭을 이용합니다.
- 풀의 판은 '대표 칸을 첫 클릭'으로 logicSolve(제약 풀이)를 통과한 판만 담고,
  저장 전에 같은 궤도의 모든 대칭 변환 칸에서도 풀리는지 검증합니다(checkPoolBoard).
- 인코딩: 보드의 각 칸(행 우선)을 4칸당 16진수 1글자(하위 비트부터)로 적은 문자열.

실행 예:
  LD_LIBRARY_PATH=/workspace/.build-tools/sysroot/usr/lib/x86_64-linux-gnu \\
  PLAYWRIGHT_BROWSERS_PATH=/workspace/.build-tools/pw \\
  PYTHONPATH=/workspace/.build-tools/pylib \\
  python3 projects/classic-games/tools/build_noguess_pool.py
"""
import json
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from playwright.sync_api import sync_playwright

TOOLS = Path(__file__).resolve().parent
PROJECT = TOOLS.parent
PROJECTS_ROOT = PROJECT.parent
OUT = PROJECT / "js" / "minesweeper-pool.js"

MODES = [("beginner", 9, 9), ("intermediate", 16, 16), ("expert", 30, 16)]
VARIANTS = {"beginner": 3, "intermediate": 2, "expert": 2}
ATTEMPTS = 600


def sym_apply(t, r, c, w, h):
    if w == h:
        n = w
        return [(r, c), (c, n - 1 - r), (n - 1 - r, n - 1 - c), (n - 1 - c, r),
                (r, n - 1 - c), (n - 1 - r, c), (c, r), (n - 1 - c, n - 1 - r)][t]
    return [(r, c), (h - 1 - r, c), (r, w - 1 - c), (h - 1 - r, w - 1 - c)][t]


def orbit_reps(w, h):
    k = 8 if w == h else 4
    reps = set()
    for i in range(w * h):
        r, c = divmod(i, w)
        orbit = set()
        for t in range(k):
            rr, cc = sym_apply(t, r, c, w, h)
            orbit.add(rr * w + cc)
        reps.add(min(orbit))
    return sorted(reps)


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def start_server():
    handler = partial(QuietHandler, directory=str(PROJECTS_ROOT))
    srv = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{port}/classic-games/"


_page = None


def get_page():
    return _page


def make_seed(mode, rep, v, extra=0):
    h = 2166136261
    s = f"ngpool:{mode}:{rep}:{v}:{extra}"
    for ch in s:
        h ^= ord(ch)
        h = (h * 16777619) & 0xFFFFFFFF
    return h or 1


def worker(task):
    mode, rep, v = task
    page = get_page()
    for extra in range(6):
        seed = make_seed(mode, rep, v, extra)
        t0 = time.time()
        hexs = page.evaluate(
            """(a) => window.__mdTest.findNoGuess(a[0], a[1], a[2], a[3])""",
            [mode, rep, seed, ATTEMPTS],
        )
        if hexs:
            ok = page.evaluate(
                """(a) => window.__mdTest.checkPoolBoard(a[0], a[1], a[2])""",
                [mode, rep, hexs],
            )
            if ok:
                return (mode, rep, v, hexs, round(time.time() - t0, 2))
    return (mode, rep, v, None, 0)


def main():
    global BASE, _page
    srv, BASE = start_server()
    jobs = []
    reps_by_mode = {}
    for mode, w, h in MODES:
        reps = orbit_reps(w, h)
        reps_by_mode[mode] = reps
        for rep in reps:
            for v in range(VARIANTS[mode]):
                jobs.append((mode, rep, v))
    print("orbits: " + ", ".join(f"{m}={len(reps_by_mode[m])}" for m, _, _ in MODES) + f" · boards to find: {len(jobs)}")
    results = {}
    t0 = time.time()
    failed = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        _page = browser.new_page()
        _page.on("pageerror", lambda e: print("PAGEERROR", e))
        _page.goto(BASE + "minesweeper.html?test=1", wait_until="load")
        _page.wait_for_timeout(500)
        done = 0
        for job in jobs:
            mode, rep, v, hexs, dt = worker(job)
            done += 1
            if hexs:
                results.setdefault(mode, {}).setdefault(str(rep), []).append(hexs)
            else:
                failed.append(job)
            if done % 40 == 0 or done == len(jobs):
                print(f"[{done}/{len(jobs)}] {round(time.time() - t0, 1)}s · failed={len(failed)}", flush=True)
        # 실패한 칸은 다른 시드로 재시도 (같은 페이지에서)
        for mode, rep, v in list(failed):
            for extra in range(10, 30):
                seed = make_seed(mode, rep, v, extra)
                hexs = _page.evaluate("(a) => window.__mdTest.findNoGuess(a[0], a[1], a[2], a[3])", [mode, rep, seed, ATTEMPTS])
                if hexs and _page.evaluate("(a) => window.__mdTest.checkPoolBoard(a[0], a[1], a[2])", [mode, rep, hexs]):
                    results.setdefault(mode, {}).setdefault(str(rep), []).append(hexs)
                    failed.remove((mode, rep, v))
                    break
        browser.close()

    # 실패한 칸이 남았으면 알린다 (있으면 VARIANTS를 줄여 다시 실행)
    if failed:
        print("still failed:", failed[:20], len(failed))

    out = {}
    for mode, w, h in MODES:
        maps = results.get(mode, {})
        # variants 순서를 고정 (배열 길이를 같게)
        for rep, boards in list(maps.items()):
            maps[rep] = list(boards)
        out[mode] = {"w": w, "h": h, "maps": maps}
        print(mode, "reps with boards:", len(maps), "/", len(reps_by_mode[mode]))

    body = json.dumps(out, ensure_ascii=False, separators=(",", ":"))
    js = ("// Hey, My Brain! — 지뢰찾기 무추측(No-Guess) 사전 생성 풀 (자동 생성 · tools/build_noguess_pool.py)\n"
          "//  · maps[대표 칸] = [16진수 지뢰 배치 …] · 대표 칸 = 대칭 궤도의 최소 인덱스\n"
          "//  · 각 판은 대표 칸(및 같은 궤도의 모든 칸)을 첫 클릭으로 logicSolve(제약 풀이)를 통과한 판입니다.\n"
          "window.MD_MS_NOGUESS_POOL = " + body + ";\n")
    OUT.write_text(js, encoding="utf-8")
    print("wrote", OUT.name, len(js), "bytes", "in", round(time.time() - t0, 1), "s")
    srv.shutdown()


if __name__ == "__main__":
    main()
