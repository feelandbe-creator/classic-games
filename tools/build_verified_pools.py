#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Hey, My Brain! — 사전 검증 시드 풀 생성 스크립트 (프리셀 · 클론다이크 · 스파이더)

출제 검증에 실패했을 때 미검증 판으로 넘어가지 않고, 미리 해법 검증을 통과해 둔
시드 풀에서 반드시 검증된(verified:true) 판만 돌려주기 위한 풀입니다.
각 게임 JS의 `/* __FC_POOL__ */` / `/* __KL_POOL_1__ */` … 자리표시자 안을 갱신합니다.

실행 예:
  LD_LIBRARY_PATH=/workspace/.build-tools/sysroot/usr/lib/x86_64-linux-gnu \\
  PLAYWRIGHT_BROWSERS_PATH=/workspace/.build-tools/pw \\
  PYTHONPATH=/workspace/.build-tools/pylib \\
  python3 projects/classic-games/tools/build_verified_pools.py
"""
import re
import sys
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from playwright.sync_api import sync_playwright

TOOLS = Path(__file__).resolve().parent
PROJECT = TOOLS.parent
PROJECTS_ROOT = PROJECT.parent


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def start_server():
    handler = partial(QuietHandler, directory=str(PROJECTS_ROOT))
    srv = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{port}/classic-games/"


def collect(page, fn_args, want, start=1, step=500, limit=20000):
    """verifySeed(seed, ...args)로 검증되는 시드를 시작 번호부터 모아 want 개까지."""
    out = []
    cursor = start
    while len(out) < want and cursor <= limit:
        chunk = page.evaluate(
            """(a) => { const out = []; for (let s = a[0]; s <= a[1] && out.length < a[3]; s++) { if (window.__mdTest.verifySeed(s, ...a[4])) out.push(s); } return out; }""",
            [cursor, cursor + step - 1, want, want - len(out), fn_args],
        )
        out.extend(chunk)
        cursor += step
    return out[:want]


def patch_pool(file_name, marker, seeds):
    path = PROJECT / file_name
    txt = path.read_text(encoding="utf-8")
    pat = re.compile(r"/\* " + re.escape(marker) + r" \*/[^\]]*")
    repl = "/* " + marker + " */ " + ", ".join(str(s) for s in seeds) + " "
    if not pat.search(txt):
        raise SystemExit(f"marker not found: {marker} in {file_name}")
    txt = pat.sub(repl, txt, count=1)
    path.write_text(txt, encoding="utf-8")
    print(f"patched {file_name} [{marker}] {len(seeds)} seeds: {seeds[:12]}…")


def main():
    srv, base = start_server()
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page()
            page.on("pageerror", lambda e: print("PAGEERROR", e))

            page.goto(base + "freecell.html?test=1", wait_until="load")
            page.wait_for_timeout(500)
            fc = collect(page, [], 64, start=1)
            patch_pool("js/freecell.js", "__FC_POOL__", fc)

            page.goto(base + "klondike.html?test=1", wait_until="load")
            page.wait_for_timeout(500)
            kl1 = collect(page, [1], 32, start=1)
            kl3 = collect(page, [3], 32, start=1)
            patch_pool("js/klondike.js", "__KL_POOL_1__", kl1)
            patch_pool("js/klondike.js", "__KL_POOL_3__", kl3)

            page.goto(base + "spider.html?test=1", wait_until="load")
            page.wait_for_timeout(500)
            sp1 = collect(page, [1], 24, start=1)
            sp2 = collect(page, [2], 24, start=1)
            sp4 = collect(page, [4], 24, start=1)
            patch_pool("js/spider.js", "__SP_POOL_1__", sp1)
            patch_pool("js/spider.js", "__SP_POOL_2__", sp2)
            patch_pool("js/spider.js", "__SP_POOL_4__", sp4)
            browser.close()
    finally:
        srv.shutdown()
    print("done")


if __name__ == "__main__":
    main()
