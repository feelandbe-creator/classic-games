#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Hey, My Brain! 라이브 스크린샷 (2026-12-24 종합 개편) — projects/classic-games/screenshot-live-20261224-*.png

브리프 요구: 라이브 스크린샷 4장 이상(데스크톱 홈 개편, 모바일 홈 개편, 오늘의 3분 한 수, 스도쿠/프리셀 개선 화면).
추가로 이어하기(하던 게임·막힌 장면) 홈, 인터랙티브 공략, 모바일 오늘의 3분 한 수 화면도 저장한다.

실행:
  LD_LIBRARY_PATH=/workspace/.build-tools/sysroot/usr/lib/x86_64-linux-gnu \\
  PLAYWRIGHT_BROWSERS_PATH=/workspace/.build-tools/pw PYTHONPATH=/workspace/.build-tools/pylib \\
  python3 projects/classic-games/test/live_shots_20261224.py
"""
from pathlib import Path
from playwright.sync_api import sync_playwright

PROJECT = Path(__file__).resolve().parent.parent
LIVE = "https://feelandbe-creator.github.io/classic-games/"
OUT = []


def save(page, name, full=False, sel=None):
    path = PROJECT / f"screenshot-live-20261224-{name}.png"
    if sel:
        page.locator(sel).screenshot(path=str(path))
    else:
        page.screenshot(path=str(path), full_page=full)
    OUT.append(path.name)
    print("saved", path.name)


def main():
    with sync_playwright() as pw:
        browser = pw.chromium.launch()

        # ---------- 데스크톱 1440×900 ----------
        ctx = browser.new_context(viewport={"width": 1440, "height": 900}, permissions=["clipboard-read", "clipboard-write"])
        page = ctx.new_page()

        # 1) 데스크톱 홈 개편 (첫 화면 + 전체)
        page.goto(LIVE, wait_until="load"); page.wait_for_timeout(900)
        save(page, "home-desktop")
        save(page, "home-desktop-full", full=True)

        # 2) 오늘의 3분 한 수 — 스도쿠 정답(학습 피드백 + 완료 기록)
        page.goto(LIVE + "daily-puzzle.html?test=1", wait_until="load"); page.wait_for_timeout(900)
        sd = page.evaluate("() => { const s = window.__dpTest.sudoku(); return s ? { t: s.target } : null; }")
        if sd:
            page.locator(f"#dpSudokuBoard .dp-s-cell[data-i='{sd['t']}']").click(); page.wait_for_timeout(450)
        save(page, "daily-puzzle-sudoku")

        # 3) 오늘의 3분 한 수 — 오목 결정적 한 수 정답
        page.locator("#dpTabGomoku").click(); page.wait_for_timeout(300)
        gm = page.evaluate("() => { const g = window.__dpTest.gomoku(); return g ? { r: g.target.r, c: g.target.c } : null; }")
        if gm:
            page.locator(f"#dpGoBoard .dp-go-pt[data-r='{gm['r']}'][data-c='{gm['c']}']").click(); page.wait_for_timeout(450)
        save(page, "daily-puzzle-gomoku")

        # 4) 스도쿠 자동 저장·복원 — 숫자·메모 입력 → 새로고침 후 그대로 복원
        page.goto(LIVE + "sudoku.html", wait_until="load"); page.wait_for_timeout(900)
        idx1 = page.evaluate("() => Array.from(document.querySelectorAll('.s-cell')).findIndex(c => !c.classList.contains('given'))")
        page.locator(f".s-cell[data-i='{idx1}']").click(); page.wait_for_timeout(90)
        page.locator(".numpad-btn[data-n='5']").click(); page.wait_for_timeout(120)
        idx2 = page.evaluate("() => Array.from(document.querySelectorAll('.s-cell')).findIndex((c, i) => i > 5 && !c.classList.contains('given') && !c.querySelector('.sv'))")
        page.locator("#btn-memo").click(); page.wait_for_timeout(80)
        page.locator(f".s-cell[data-i='{idx2}']").click(); page.wait_for_timeout(80)
        page.locator(".numpad-btn[data-n='3']").click(); page.locator(".numpad-btn[data-n='7']").click(); page.wait_for_timeout(200)
        page.locator("#btn-memo").click(); page.wait_for_timeout(120)
        before = page.evaluate("() => ({ idx1: document.querySelector('.s-cell[data-i=\"' + %d + '\"] .sv') ? document.querySelector('.s-cell[data-i=\"' + %d + '\"] .sv').textContent : '', notes: document.querySelectorAll('.s-cell[data-i=\"' + %d + '\"] .s-notes span.on').length })" % (idx1, idx1, idx2))
        page.reload(wait_until="load"); page.wait_for_timeout(700)
        after = page.evaluate("() => ({ v: document.querySelector('.s-cell[data-i=\"' + %d + '\"] .sv') ? document.querySelector('.s-cell[data-i=\"' + %d + '\"] .sv').textContent : '', notes: document.querySelectorAll('.s-cell[data-i=\"' + %d + '\"] .s-notes span.on').length, toast: document.getElementById('toast') ? document.getElementById('toast').textContent : '' })" % (idx1, idx1, idx2))
        print("sudoku autosave:", before, "→", after)
        save(page, "sudoku-autosave-restored")

        # 5) 프리셀 — 이유를 보여주는 단계별 힌트(3단계 강조)
        page.goto(LIVE + "freecell.html?test=1", wait_until="load"); page.wait_for_timeout(800)
        page.locator("#btn-hint").click(); page.wait_for_timeout(300)
        if page.locator("#hintBubble .hb-next").is_visible():
            page.locator("#hintBubble .hb-next").click(); page.wait_for_timeout(200)
            page.locator("#hintBubble .hb-next").click(); page.wait_for_timeout(300)
        save(page, "freecell-hint-steps")

        # 6) 막힌 장면 저장 → 홈 ‘하던 게임 이어하기 · 막힌 장면 다시 풀기’
        page.locator("#hintBubble .hb-close").click(); page.wait_for_timeout(150)
        page.locator("#btn-hint").click(); page.wait_for_timeout(250)
        if page.locator(".hint-to").count():
            page.locator(".hint-to").first.click(); page.wait_for_timeout(350)
        page.locator("#btn-tb-more").click(); page.wait_for_timeout(160)
        page.locator("#btn-save-scene").click(); page.wait_for_timeout(350)
        page.locator("#btn-tb-more").click(); page.wait_for_timeout(120)
        page.goto(LIVE, wait_until="load"); page.wait_for_timeout(800)
        cont = page.evaluate("() => { const a = document.getElementById('continueArea'); return a ? !a.hidden : false; }")
        print("continue area visible:", cont)
        if cont:
            save(page, "home-continue", sel="#continueArea")
        save(page, "home-continue-full", full=True)

        # 7) 인터랙티브 공략 — 프리셀 데모 성공 상태
        page.goto(LIVE + "guides.html", wait_until="load"); page.wait_for_timeout(700)
        page.locator("[data-fc-free='0']").click(); page.locator("[data-fc-free='1']").click(); page.wait_for_timeout(150)
        page.locator("#gdFcStack").click(); page.wait_for_timeout(200)
        save(page, "guides-desktop")
        save(page, "guides-desktop-full", full=True)
        ctx.close()

        # ---------- 모바일 390×844 ----------
        mctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
        mp = mctx.new_page()
        mp.goto(LIVE, wait_until="load"); mp.wait_for_timeout(900)
        save(mp, "home-mobile")
        save(mp, "home-mobile-full", full=True)
        mp.goto(LIVE + "daily-puzzle.html?test=1", wait_until="load"); mp.wait_for_timeout(900)
        sd2 = mp.evaluate("() => { const s = window.__dpTest.sudoku(); return s ? { t: s.target } : null; }")
        if sd2:
            mp.locator(f"#dpSudokuBoard .dp-s-cell[data-i='{sd2['t']}']").tap(); mp.wait_for_timeout(450)
        save(mp, "daily-puzzle-mobile")
        mp.goto(LIVE + "guides.html", wait_until="load"); mp.wait_for_timeout(700)
        save(mp, "guides-mobile")
        mctx.close()

        browser.close()
    print("\n".join(OUT))


if __name__ == "__main__":
    main()
