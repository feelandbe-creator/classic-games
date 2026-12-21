#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""MindDeck — 라이브 GitHub Pages 검증 스크립트

https://feelandbe-creator.github.io/classic-games/ 에 실제로 배포된 사이트를
Playwright(Chromium)로 열어 9개 페이지 HTTP 200 · 콘솔 에러 0 · 외부 요청 0과
5종 게임 렌더링·핵심 조작·PWA(manifest/sw)를 확인하고 라이브 스크린샷을 저장합니다.

실행 예:
  LD_LIBRARY_PATH=/workspace/.build-tools/sysroot/usr/lib/x86_64-linux-gnu \
  PLAYWRIGHT_BROWSERS_PATH=/workspace/.build-tools/pw \
  PYTHONPATH=/workspace/.build-tools/pylib \
  python3 projects/classic-games/test/verify_live.py
"""
import json
import sys
import time
from pathlib import Path
from urllib.request import urlopen, Request
from playwright.sync_api import sync_playwright

PROJECT = Path(__file__).resolve().parent.parent
LIVE = "https://feelandbe-creator.github.io/classic-games/"
PAGES = ["", "freecell.html", "klondike.html", "spider.html", "sudoku.html", "minesweeper.html",
         "about.html", "contact.html", "privacy.html"]
ASSETS = ["manifest.json", "sw.js", "assets/styles.css", "assets/site.js", "assets/games-common.js",
          "js/freecell.js", "js/klondike.js", "js/spider.js", "js/sudoku.js", "js/minesweeper.js", "js/home.js",
          "assets/icon-192.png", "assets/icon-512.png", "assets/favicon.svg", "robots.txt", "sitemap.xml"]

results = []
console_errors = []
bad_requests = []
external = []


def check(cat, name, ok, detail=""):
    results.append((cat, name, bool(ok), detail))
    print(f"[{'PASS' if ok else 'FAIL'}] {cat} · {name}" + (f" — {detail}" if detail else ""))
    return bool(ok)


def http_status(url):
    try:
        req = Request(url, headers={"Cache-Control": "no-cache"})
        with urlopen(req, timeout=20) as r:
            return r.status, len(r.read())
    except Exception as e:
        return getattr(e, "code", 0), str(e)


def attach(page, tag):
    page.on("console", lambda m: console_errors.append(f"{tag}: {m.text}") if m.type == "error" else None)
    page.on("pageerror", lambda e: console_errors.append(f"{tag}: pageerror: {e}"))
    page.on("response", lambda r: bad_requests.append(f"{tag}: {r.status} {r.url}") if r.status >= 400 else None)
    page.on("requestfailed", lambda r: bad_requests.append(f"{tag}: FAILED {r.url}"))
    page.on("request", lambda r: external.append(f"{tag}: {r.url}") if not (r.url.startswith(LIVE) or r.url.startswith("data:") or r.url.startswith("blob:")) else None)


def main():
    # ---- HTTP 상태 검사 ----
    for p in PAGES:
        url = LIVE + p
        st, size = http_status(url)
        check("HTTP", f"/{p or '(홈)'} 200", st == 200, f"status={st} bytes={size}")
    for a in ASSETS:
        st, _ = http_status(LIVE + a)
        check("HTTP", f"{a} 200", st == 200, f"status={st}")

    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        ctx = browser.new_context(viewport={"width": 1440, "height": 900})
        page = ctx.new_page()
        attach(page, "live-desktop")

        # ---- 홈 ----
        resp = page.goto(LIVE, wait_until="load"); page.wait_for_timeout(600)
        check("라이브 홈", "HTTP 200 · 타이틀", resp.status == 200 and "MindDeck" in page.title(), page.title())
        check("라이브 홈", "게임 카드 5개 · 데일리 링크 4개",
              page.locator(".game-card").count() == 5 and page.locator(".daily-link").count() == 4)
        nums = page.evaluate("() => Array.from(document.querySelectorAll('[data-daily-num]')).map(e => e.textContent)")
        check("라이브 홈", "오늘의 도전 번호 표시", all(x and ("#" in x or "퍼즐" in x) for x in nums), str(nums))
        page.screenshot(path=str(PROJECT / "preview-live-home.png"))

        # PWA: manifest 링크 · 서비스 워커 등록
        man = page.evaluate("() => fetch('manifest.json').then(r => r.json()).then(j => ({name: j.name, icons: j.icons.length, start: j.start_url}))")
        check("PWA", "manifest.json 라이브 로드", bool(man.get("name")) and man.get("icons", 0) >= 4, str(man))
        sw_ok = page.evaluate("""() => new Promise(resolve => {
          if (!('serviceWorker' in navigator)) return resolve(false);
          navigator.serviceWorker.ready.then(reg => resolve(!!reg.active)).catch(() => resolve(false));
          setTimeout(() => resolve(false), 8000);
        })""")
        check("PWA", "서비스 워커 활성화", bool(sw_ok), str(sw_ok))

        # ---- 프리셀 ----
        resp = page.goto(LIVE + "freecell.html", wait_until="load"); page.wait_for_timeout(600)
        check("라이브 프리셀", "HTTP 200 · 카드 52장", resp.status == 200 and page.locator("#board .playing-card").count() == 52,
              str(page.locator("#board .playing-card").count()))
        page.screenshot(path=str(PROJECT / "preview-live-freecell.png"))
        page.locator("#btn-hint").click(); page.wait_for_timeout(200)
        hint_ok = page.locator(".hint-to").count() > 0
        if hint_ok:
            page.locator(".hint-to").first.click(); page.wait_for_timeout(250)
        check("라이브 프리셀", "힌트 → 이동 → Undo", hint_ok and page.locator("#stat-moves").text_content() == "1", f"moves={page.locator('#stat-moves').text_content()}")
        page.locator("#btn-undo").click(); page.wait_for_timeout(150)
        check("라이브 프리셀", "Undo 동작", page.locator("#stat-moves").text_content() == "0")
        page.locator("#tab-guide").click(); page.wait_for_timeout(150)
        check("라이브 프리셀", "규칙 탭 전환", page.locator("#panel-guide").is_visible())

        # ---- 클론다이크 ----
        resp = page.goto(LIVE + "klondike.html", wait_until="load"); page.wait_for_timeout(500)
        check("라이브 클론다이크", "HTTP 200 · 타블로 28장 + 덱 24", resp.status == 200 and page.locator("#tabRow .playing-card").count() == 28 and page.locator(".stock-badge").text_content() == "24")
        page.locator(".stock-pile").click(); page.wait_for_timeout(200)
        check("라이브 클론다이크", "카드 뽑기", page.locator(".stock-badge").text_content() == "23" and page.locator(".waste-pile .playing-card").count() == 1)

        # ---- 스파이더 ----
        resp = page.goto(LIVE + "spider.html", wait_until="load"); page.wait_for_timeout(500)
        check("라이브 스파이더", "HTTP 200 · 10줄 54장", resp.status == 200 and page.locator("#tabRow .playing-card").count() == 54 and page.locator("#tabRow .col").count() == 10)
        page.locator(".sp-stock").click(); page.wait_for_timeout(200)
        check("라이브 스파이더", "덱 나누기", page.locator(".sp-stock .stock-badge").text_content() == "4" and page.locator("#tabRow .playing-card").count() == 64)

        # ---- 스도쿠 ----
        resp = page.goto(LIVE + "sudoku.html", wait_until="load"); page.wait_for_timeout(500)
        check("라이브 스도쿠", "HTTP 200 · 81칸", resp.status == 200 and page.locator("#sudokuGrid .s-cell").count() == 81)
        givens = page.locator("#sudokuGrid .s-cell.given").count()
        check("라이브 스도쿠", "오늘의 퍼즐 표시", "오늘의 퍼즐" in (page.locator("#stat-level").text_content() or "") and 24 <= givens <= 40, f"given={givens}")
        eidx = page.evaluate("() => Array.from(document.querySelectorAll('.s-cell')).findIndex(c => !c.classList.contains('given'))")
        page.locator(f".s-cell[data-i='{eidx}']").click(); page.wait_for_timeout(100)
        page.locator(".numpad-btn[data-n='1']").click(); page.wait_for_timeout(150)
        check("라이브 스도쿠", "숫자 입력", page.locator(f".s-cell[data-i='{eidx}'] .sv").count() == 1)
        page.locator("#btn-undo").click(); page.wait_for_timeout(120)
        check("라이브 스도쿠", "Undo", page.locator(f".s-cell[data-i='{eidx}'] .sv").count() == 0)

        # ---- 지뢰찾기 ----
        resp = page.goto(LIVE + "minesweeper.html", wait_until="load"); page.wait_for_timeout(500)
        check("라이브 지뢰찾기", "HTTP 200 · 초급 81칸", resp.status == 200 and page.locator("#msBoard .ms-cell").count() == 81)
        page.locator('#msBoard .ms-cell[data-i="40"]').click(); page.wait_for_timeout(200)
        check("라이브 지뢰찾기", "첫 클릭 안전", page.locator('#msBoard .ms-cell[data-i="40"].revealed').count() == 1 and page.locator(".ms-cell.exploded").count() == 0)
        page.locator("#btn-intermediate").click(); page.wait_for_timeout(250)
        check("라이브 지뢰찾기", "중급 전환", page.locator("#msBoard .ms-cell").count() == 256 and page.locator("#stat-mines").text_content() == "40")

        # ---- 안내 페이지 ----
        for p, kw in [("about.html", "사이트 소개"), ("contact.html", "문의하기"), ("privacy.html", "개인정보처리방침")]:
            resp = page.goto(LIVE + p, wait_until="load"); page.wait_for_timeout(300)
            check("라이브 안내", f"{p} 200 · 본문", resp.status == 200 and kw in (page.locator("main").text_content() or ""))
        resp = page.goto(LIVE + "contact.html", wait_until="load"); page.wait_for_timeout(300)
        hrefs = page.evaluate("() => Array.from(document.querySelectorAll('main a[href^=\"mailto:\"]')).map(a => a.getAttribute('href'))")
        check("라이브 안내", "문의 메일 j2doc@naver.com", any("j2doc@naver.com" in h for h in hrefs))
        body_all = ""
        for p in PAGES:
            page.goto(LIVE + p, wait_until="load")
            body_all += page.content()
        check("라이브 안내", "한의원 명칭 미표기", "한의원" not in body_all)
        ctx.close()

        # ---- 모바일 ----
        mctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
        mp = mctx.new_page()
        attach(mp, "live-mobile")
        resp = mp.goto(LIVE, wait_until="load"); mp.wait_for_timeout(500)
        check("라이브 모바일", "홈 200 · 가로 넘침 없음", resp.status == 200 and mp.evaluate("() => document.documentElement.scrollWidth <= 391"))
        mp.locator("#nav-toggle").click(); mp.wait_for_timeout(350)
        check("라이브 모바일", "☰ 드로어 열림", mp.evaluate("() => document.body.classList.contains('sidebar-open')"))
        mp.locator("#site-sidebar a[href='freecell.html']").click(); mp.wait_for_timeout(600)
        check("라이브 모바일", "드로어 → 프리셀 이동 · 52장", "freecell.html" in mp.url and mp.locator("#board .playing-card").count() == 52)
        mp.evaluate("() => window.scrollTo(0, 0)"); mp.wait_for_timeout(150)
        fc = mp.evaluate("""() => { const b = document.getElementById('board'); const s = b.parentElement; const r = b.getBoundingClientRect();
          return {headHidden: document.querySelector('.game-head').getBoundingClientRect().height === 0, toggle: document.getElementById('mobileHeadToggle').getBoundingClientRect().height > 0,
                  top: r.top, bottom: r.bottom, sw: s.scrollWidth, cw: s.clientWidth, cardW: parseFloat(getComputedStyle(b).getPropertyValue('--cw')), gap: getComputedStyle(b).getPropertyValue('--gap')}; }""")
        check("라이브 모바일", "컴팩트 게임 화면(머리 접힘·보드 상단 시작·가로 스크롤 0)",
              fc["headHidden"] and fc["toggle"] and fc["top"] <= 240 and fc["sw"] <= fc["cw"] + 1 and fc["cardW"] >= 43 and float(fc["gap"].replace("px", "")) <= 3, str(fc))
        check("라이브 모바일", "원탭 이동 기본 ON", mp.locator("#btn-onetap").get_attribute("aria-pressed") == "true")
        mp.screenshot(path=str(PROJECT / "preview-live-mobile-freecell.png"))
        mp.locator('#tabRow .col[data-c="0"] .playing-card').last.tap(); mp.wait_for_timeout(250)
        check("라이브 모바일", "원탭 이동: 카드 한 번 탭 → 자동 이동", mp.locator("#stat-moves").text_content() == "1" and mp.locator(".playing-card.selected").count() == 0,
              f"moves={mp.locator('#stat-moves').text_content()} msg={mp.locator('#status-msg').text_content()}")
        mp.locator("#btn-undo").tap(); mp.wait_for_timeout(120)

        # 라이브 모바일: 지뢰찾기 고급 16×30 세로 회전
        mp.goto(LIVE + "minesweeper.html", wait_until="load"); mp.wait_for_timeout(500)
        mp.locator("#btn-expert").tap(); mp.wait_for_timeout(300)
        mp.evaluate("() => window.scrollTo(0, 0)"); mp.wait_for_timeout(120)
        ms = mp.evaluate("""() => { const b = document.getElementById('msBoard'); const s = document.getElementById('msScroll'); const r = b.getBoundingClientRect();
          return {orient: b.dataset.orient, cols: b.dataset.cols, rows: b.dataset.rows, count: b.querySelectorAll('.ms-cell').length, cell: parseFloat(getComputedStyle(b).getPropertyValue('--cell')),
                  sw: s.scrollWidth, cw: s.clientWidth, right: r.right, docSW: document.documentElement.scrollWidth}; }""")
        check("라이브 모바일", "지뢰찾기 고급 16×30 세로 회전 · 가로 스크롤 0",
              ms["orient"] == "rotated" and ms["cols"] == "16" and ms["rows"] == "30" and ms["count"] == 480 and ms["sw"] <= ms["cw"] + 1 and ms["docSW"] <= 391 and ms["right"] <= 390 and ms["cell"] >= 18, str(ms))
        mp.screenshot(path=str(PROJECT / "preview-live-mobile-minesweeper-expert.png"))

        # 라이브 모바일: 스도쿠 한 화면 맞춤
        mp.goto(LIVE + "sudoku.html", wait_until="load"); mp.wait_for_timeout(600)
        mp.evaluate("() => window.scrollTo(0, 0)"); mp.wait_for_timeout(150)
        su = mp.evaluate("""() => { const g = document.getElementById('sudokuGrid').getBoundingClientRect(); const btns = Array.from(document.querySelectorAll('.numpad-btn')).map(b => b.getBoundingClientRect());
          return {gridBottom: g.bottom, numpadBottom: Math.max(...btns.map(b => b.bottom)), memoBottom: document.getElementById('btn-memo').getBoundingClientRect().bottom,
                  right: Math.max(...btns.map(b => b.right)), docSW: document.documentElement.scrollWidth}; }""")
        check("라이브 모바일", "스도쿠: 보드·키패드·메모 토글 한 화면(390×844) 안", su["gridBottom"] <= 844 and su["numpadBottom"] <= 844 and su["memoBottom"] <= 844 and su["right"] <= 390 and su["docSW"] <= 391,
              str({k: round(v) if isinstance(v, (int, float)) else v for k, v in su.items()}))
        mp.screenshot(path=str(PROJECT / "preview-live-mobile-sudoku.png"))

        # 라이브 모바일: 클론다이크·스파이더 가로 스크롤 없음
        for page_name, cards, min_cw in [("klondike", 28, 49), ("spider", 54, 33)]:
            mp.goto(LIVE + page_name + ".html", wait_until="load"); mp.wait_for_timeout(500)
            mp.evaluate("() => window.scrollTo(0, 0)"); mp.wait_for_timeout(150)
            info = mp.evaluate("""() => { const b = document.getElementById('board'); const s = b.parentElement; const cols = Array.from(document.querySelectorAll('#tabRow .col')).map(c => c.getBoundingClientRect().right);
              return {tab: document.querySelectorAll('#tabRow .playing-card').length, sw: s.scrollWidth, cw: s.clientWidth, maxRight: Math.max(...cols), cardW: parseFloat(getComputedStyle(b).getPropertyValue('--cw')), top: b.getBoundingClientRect().top, docSW: document.documentElement.scrollWidth}; }""")
            check("라이브 모바일", f"{page_name}: {cards}장 · 가로 스크롤 0 · 열 잘림 0 · 카드 폭 {min_cw}px 이상",
                  info["tab"] == cards and info["sw"] <= info["cw"] + 1 and info["maxRight"] <= 390 and info["cardW"] >= min_cw and info["top"] <= 240 and info["docSW"] <= 391, str(info))
            mp.screenshot(path=str(PROJECT / f"preview-live-mobile-{page_name}.png"))
        mctx.close()
        browser.close()

    print("\n===== 라이브 요약 =====")
    passed = sum(1 for r in results if r[2])
    failed = [r for r in results if not r[2]]
    print(f"검사 항목: {len(results)} · 통과 {passed} · 실패 {len(failed)}")
    print(f"콘솔 에러: {len(console_errors)}건")
    for e in console_errors[:10]:
        print("  CONSOLE:", e)
    print(f"요청 실패: {len(bad_requests)}건")
    for e in bad_requests[:10]:
        print("  REQUEST:", e)
    print(f"외부 요청: {len(external)}건")
    for e in external[:10]:
        print("  EXTERNAL:", e)
    for r in failed:
        print("  FAIL:", r[0], "·", r[1], "—", r[3])
    ok = not failed and not console_errors and not bad_requests and not external
    print("RESULT:", "ALL PASS" if ok else "FAILED")
    (PROJECT / "test" / "verify-live-result.json").write_text(json.dumps({
        "url": LIVE, "passed": passed, "failed": len(failed), "total": len(results),
        "consoleErrors": console_errors, "failedRequests": bad_requests, "externalRequests": external,
        "failures": [{"cat": r[0], "name": r[1], "detail": r[3]} for r in failed],
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
