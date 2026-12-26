#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Hey, My Brain! — 라이브 GitHub Pages 검증 스크립트

https://feelandbe-creator.github.io/classic-games/ 에 실제로 배포된 사이트를
Playwright(Chromium)로 열어 18개 페이지 HTTP 200 · 콘솔 에러 0 · 외부 요청 0과
12종 게임 렌더링·핵심 조작·‘한 게임 더’ 배너·PWA(manifest/sw)를 확인하고 라이브 스크린샷을 저장합니다.

실행 예:
  LD_LIBRARY_PATH=/workspace/.build-tools/sysroot/usr/lib/x86_64-linux-gnu \
  PLAYWRIGHT_BROWSERS_PATH=/workspace/.build-tools/pw \
  PYTHONPATH=/workspace/.build-tools/pylib \
  python3 projects/classic-games/test/verify_live.py
"""
import json
import re
import sys
import time
from pathlib import Path
from urllib.request import urlopen, Request
from playwright.sync_api import sync_playwright

PROJECT = Path(__file__).resolve().parent.parent
LIVE = "https://feelandbe-creator.github.io/classic-games/"
PAGES = ["", "freecell.html", "klondike.html", "spider.html", "pyramid.html", "sudoku.html", "minesweeper.html", "mahjong.html",
         "shisensho.html", "gomoku.html", "kakuro.html", "nonogram.html", "memory.html", "daily-puzzle.html", "guides.html", "about.html", "contact.html", "privacy.html"]
ASSETS = ["manifest.json", "sw.js", "assets/styles.css", "assets/site.js", "assets/games-common.js",
          "js/freecell.js", "js/klondike.js", "js/spider.js", "js/sudoku.js", "js/minesweeper-pool.js", "js/minesweeper.js",
          "js/mahjong.js", "js/shisensho.js", "js/gomoku.js", "js/kakuro.js", "js/pyramid.js", "js/nonogram.js", "js/memory.js", "js/home.js", "js/daily-puzzle.js", "js/guides.js",
          "assets/icon-192.png", "assets/icon-512.png", "assets/apple-touch-icon.png", "assets/favicon.svg", "assets/og-cover.png", "robots.txt", "sitemap.xml"]

results = []
console_errors = []
bad_requests = []
external = []


def check(cat, name, ok, detail=""):
    results.append((cat, name, bool(ok), detail))
    print(f"[{'PASS' if ok else 'FAIL'}] {cat} · {name}" + (f" — {detail}" if detail else ""))
    return bool(ok)


# ---- 20261226d · 힌트 문구 중복 제거 검증 도우미 (verify.py와 같은 규칙) ----
_HINT_LABEL_RE = re.compile(r"^\s*[123]단계\s*·\s*(?:어디를 볼지|왜 그런지|정답)\s*")


def hint_body(hint_text):
    t = re.sub(r"\s+", " ", (hint_text or "")).strip()
    return _HINT_LABEL_RE.sub("", t).strip()


def hint_dup(hint_text, status_msg):
    sm = re.sub(r"\s+", " ", (status_msg or "")).strip()
    if not sm:
        return False
    if re.search(r"힌트\s*[123]단계", sm) or re.search(r"[123]단계\s*·", sm):
        return True
    body = hint_body(hint_text)
    if body and body in sm:
        return True
    n = min(len(body), len(sm))
    for k in range(n, 11, -1):
        for i in range(0, len(body) - k + 1):
            if body[i:i + k] in sm:
                return True
    return False


def hint_not_dup(hint_text, status_msg):
    sm = status_msg or ""
    return ("힌트 1단계" not in sm) and ("힌트 2단계" not in sm) and ("힌트 3단계" not in sm) and not hint_dup(hint_text, sm)


def http_status(url):
    try:
        req = Request(url, headers={"Cache-Control": "no-cache"})
        with urlopen(req, timeout=20) as r:
            return r.status, len(r.read())
    except Exception as e:
        return getattr(e, "code", 0), str(e)


def http_get(url):
    """no-cache 요청으로 상태·헤더(소문자 키)·본문 바이트를 가져온다."""
    req = Request(url, headers={"Cache-Control": "no-cache, no-store, max-age=0", "Pragma": "no-cache"})
    with urlopen(req, timeout=20) as r:
        return r.status, {k.lower(): v for k, v in r.headers.items()}, r.read()


def attach(page, tag):
    page.on("console", lambda m: console_errors.append(f"{tag}: {m.text}") if m.type == "error" else None)
    page.on("pageerror", lambda e: console_errors.append(f"{tag}: pageerror: {e}"))
    page.on("response", lambda r: bad_requests.append(f"{tag}: {r.status} {r.url}") if r.status >= 400 else None)
    page.on("requestfailed", lambda r: bad_requests.append(f"{tag}: FAILED {r.url}"))
    page.on("request", lambda r: external.append(f"{tag}: {r.url}") if not (r.url.startswith(LIVE) or r.url.startswith("data:") or r.url.startswith("blob:")) else None)


def open_more(page, mobile=False):
    """툴바 '⋯'(더 보기)를 펼쳐 부가 조작을 보이게 한다."""
    if page.evaluate("() => { const t = document.querySelector('.game-toolbar'); return !!t && t.classList.contains('expanded'); }"):
        return
    btn = page.locator("#btn-tb-more")
    if mobile:
        btn.tap()
    else:
        btn.click()
    page.wait_for_timeout(110)


def collapse_more(page, mobile=False):
    if not page.evaluate("() => { const t = document.querySelector('.game-toolbar'); return !!t && t.classList.contains('expanded'); }"):
        return
    btn = page.locator("#btn-tb-more")
    if mobile:
        btn.tap()
    else:
        btn.click()
    page.wait_for_timeout(90)


def more_click(page, selector, wait=150):
    open_more(page)
    page.locator(selector).click()
    page.wait_for_timeout(wait)
    collapse_more(page)


HEAD_JS = """() => {
  const out = { heads: 0, pairs: 0, bad: [], minSuit: 999, minRankFont: 999 };
  document.querySelectorAll('#tabRow .col').forEach((col, ci) => {
    const cards = Array.from(col.querySelectorAll('.playing-card'));
    cards.forEach((c, i) => {
      const head = c.querySelector('.c-tl'); if (!head) return;
      out.heads++;
      const b = head.querySelector('b'), suv = head.querySelector('i svg');
      const hr = head.getBoundingClientRect(), cr = c.getBoundingClientRect();
      if (!b || !suv) { out.bad.push('no-rank-suit'); return; }
      const br = b.getBoundingClientRect(), ir = suv.getBoundingClientRect();
      out.minSuit = Math.min(out.minSuit, ir.width); out.minRankFont = Math.min(out.minRankFont, parseFloat(getComputedStyle(b).fontSize));
      if (ir.right > cr.right + 0.5 || ir.bottom > hr.bottom + 0.5) out.bad.push('suit-out');
      const nxt = cards[i + 1];
      if (nxt) { out.pairs++; const nr = nxt.getBoundingClientRect();
        if (nr.top - hr.bottom < -0.5 || nr.top - ir.bottom < -0.5 || nr.top - br.bottom < -0.5) out.bad.push('covered:' + ci + ':' + i + ':' + b.textContent); }
    });
  });
  return out;
}"""



BOARD_FIXED_JS = """() => { const b = document.getElementById('board').getBoundingClientRect();
  const c = document.querySelectorAll('#tabRow .col')[0].querySelectorAll('.playing-card');
  const a = c[0] ? c[0].getBoundingClientRect() : null, z = c[1] ? c[1].getBoundingClientRect() : a, last = c.length ? c[c.length - 1].getBoundingClientRect() : null;
  const tb = document.getElementById('thumbBar');
  return { h: Math.round(b.height), top: Math.round(b.top), bottom: Math.round(b.bottom), lastBottom: last ? Math.round(last.bottom) : null,
           gap: (a && z) ? Math.round((z.top - a.top) * 10) / 10 : 0, cw: parseFloat(getComputedStyle(document.getElementById('board')).getPropertyValue('--cw')),
           barTop: tb ? Math.round(tb.getBoundingClientRect().top) : null, barDisp: tb ? getComputedStyle(tb).display : null,
           sw: document.documentElement.scrollWidth }; }"""


def stack_col(page, gid, n):
    if gid == "freecell":
        page.evaluate("""(n) => { const C = (r, s) => ({ r: r, s: s });
          const tab = [[], [], [], [], [], [], [], []];
          for (let k = 0; k < n; k++) tab[0].push(C(13 - (k % 13), k % 4));
          for (let c = 1; c < 8; c++) tab[c].push(C(2 + (c % 9), c % 4));
          window.__mdTest.setState({ free: [null, null, null, null], found: [0, 0, 0, 0], tab: tab }); }""", n)
    elif gid == "klondike":
        page.evaluate("""(n) => { const C = (r, s) => ({ r: r, s: s, faceUp: true });
          const tab = [[], [], [], [], [], [], []];
          for (let k = 0; k < n; k++) tab[0].push(C(13 - (k % 13), (k % 2) ? 1 : 0));
          for (let c = 1; c < 7; c++) tab[c].push(C(2 + (c % 9), c % 4));
          window.__mdTest.setState({ found: [0, 0, 0, 0], stock: [], waste: [], tab: tab }); }""", n)
    else:
        page.evaluate("""(n) => { const C = (r, s) => ({ r: r, s: s, faceUp: true });
          const tab = []; for (let c = 0; c < 10; c++) tab.push([]);
          for (let k = 0; k < n; k++) tab[0].push(C(13 - (k % 13), k % 4));
          for (let c = 1; c < 10; c++) tab[c].push(C(2 + (c % 9), 0));
          window.__mdTest.setState({ tab: tab, stock: [], completed: [] }); }""", n)
    page.wait_for_timeout(240)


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
        browser = pw.chromium.launch(args=["--disable-dev-shm-usage"])  # 20261226d: /dev/shm 64MB 환경 대비
        ctx = browser.new_context(viewport={"width": 1440, "height": 900})
        page = ctx.new_page()
        attach(page, "live-desktop")

        # ---- 홈 ----
        resp = page.goto(LIVE, wait_until="load"); page.wait_for_timeout(600)
        check("라이브 홈", "HTTP 200 · 타이틀", resp.status == 200 and "Hey, My Brain!" in page.title(), page.title())
        check("라이브 홈", "게임 카드 12개 · 옛 데일리/내 기록/최근 플레이/접힌 소개·FAQ 없음",
              page.locator(".game-card").count() == 12
              and page.locator("#daily, .daily-banner, .daily-link, #records, .home-records, #recordsGrid, #recentList, .recent-item, #homeMore, #about, .home-more, #home-faq").count() == 0)
        check("라이브 홈", "상단 테마 스위치 라이트·다크 2개만 (시스템 버튼 없음)",
              page.locator(".theme-switch-btn").count() == 2 and page.locator(".theme-switch-btn[data-theme-value='system']").count() == 0
              and [b.strip() for b in page.locator(".theme-switch-btn").all_text_contents()] == ["라이트", "다크"])
        h0 = page.evaluate("""() => { const f = document.querySelector('.site-footer'); const a = document.getElementById('btn-3min'); const b = document.getElementById('btn-today-daily');
            return { tag: ((document.querySelector('.home-tagline') || {}).textContent || '').trim(), ctaHref: a ? a.getAttribute('href') : '', ctaText: a ? a.textContent.trim() : '',
                     subText: b ? b.textContent.trim() : '', svgs: document.querySelectorAll('.gc-preview-svg').length, lines: document.querySelectorAll('.gc-line').length,
                     diff: ((document.querySelector('.diff-line') || {}).textContent || '').trim(), h1: ((document.querySelector('.home-hero h1') || {}).textContent || ''),
                     updOpen: document.getElementById('updatesDetails') ? document.getElementById('updatesDetails').open : null,
                     updVis: (() => { try { const l = document.querySelector('.update-list'); return l ? l.checkVisibility() : null; } catch (e) { return null; } })(),
                     updSum: ((document.querySelector('#updatesDetails summary') || {}).textContent || '').replace(/\\s+/g, ' ').trim(),
                     statsBox: document.querySelectorAll('#stats, #statsDetails, .stat-card, [data-stat-cell], #stats-summary, .home-stats, #continueArea, #continueGrid').length,
                     resumeLinks: document.querySelectorAll('a[href*="resume=1"]').length,
                     homeTxt: (document.querySelector('main') ? document.querySelector('main').innerText : ''),
                     footH: Math.round(f.getBoundingClientRect().height), go: document.querySelectorAll('.game-card-foot .go').length,
                     footLinks: Array.from(f.querySelectorAll('.site-footer-links a')).map(a => a.textContent.trim()),
                     guide: !!document.querySelector('.home-guide-link[href="guides.html"]'), updates: !!document.getElementById('updates'),
                     first: document.getElementById('firstVisit') ? !document.getElementById('firstVisit').hidden : false,
                     cont: document.getElementById('continueArea') ? !document.getElementById('continueArea').hidden : null,
                     docW: document.documentElement.scrollWidth }; }""")
        check("라이브 홈", "개편 히어로: 태그라인 · ‘오늘의 3분 한 수 시작’(→daily-puzzle.html) · ‘오늘의 도전’ · 게임판 미리보기 SVG 9 · 한 줄 요약 9",
              h0["tag"] == "가볍게 즐기는 두뇌 게임 12종, 막힐 때는 차근차근 이유까지." and h0["ctaHref"] == "daily-puzzle.html" and "오늘의 3분 한 수 시작" in h0["ctaText"]
              and "오늘의 도전" in h0["subText"] and "Hey, My Brain!" in h0["h1"] and "잠든 뇌를 깨우다." in h0["h1"] and h0["svgs"] == 12 and h0["lines"] == 12, str({k: h0[k] for k in ("tag", "ctaHref", "svgs", "lines")}))
        check("라이브 홈", "차별점 ‘큰 글씨 · 설명하는 힌트 · 가입 없이 바로’ · 공략·접힌 업데이트 소식 · 이어하기/내 전적 박스 없음 · 초슬림 2줄 푸터 · 가로 넘침 0",
              "큰 글씨" in h0["diff"] and ("3단계 이유 설명 힌트" in h0["diff"] or "설명하는 힌트" in h0["diff"]) and "가입 없이 바로" in h0["diff"] and h0["updOpen"] is False and h0["updVis"] is False
              and h0["updSum"].startswith("업데이트 소식") and "눌러서 보기" in h0["updSum"] and h0["statsBox"] == 0 and h0["resumeLinks"] == 0
              and "이어하기" not in h0["homeTxt"] and "내 전적" not in h0["homeTxt"]
              and h0["guide"] and h0["updates"] and h0["first"] and h0["cont"] is None
              and h0["footH"] <= 90 and h0["go"] == 0 and h0["docW"] <= 1441 and h0["footLinks"] == ["사이트 소개", "문의", "개인정보처리방침"], str({k: h0[k] for k in ("diff", "updOpen", "updVis", "updSum", "statsBox", "resumeLinks", "footH", "docW")}))
        meta = page.evaluate("""() => ({ canon: (document.querySelector('link[rel=canonical]') || {}).href || '', og: (document.querySelector('meta[property=\"og:image\"]') || {}).content || '',
            ogt: (document.querySelector('meta[property=\"og:title\"]') || {}).content || '', tw: (document.querySelector('meta[name=\"twitter:card\"]') || {}).content || '' })""")
        check("라이브 홈", "canonical · og:image(1200×630) · og:title · twitter card 메타 태그",
              meta["canon"].startswith(LIVE) and meta["og"].endswith("/classic-games/assets/og-cover.png") and bool(meta["ogt"]) and meta["tw"] == "summary_large_image", str(meta))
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

        # ---- 라이브 홈 정리(내 전적·이어하기 박스 없음) + 게임 카드 요약 + 게임 페이지 전적 ----
        page.evaluate("""() => { try { localStorage.removeItem('md:stats'); localStorage.removeItem('md:recent'); } catch (e) {}
          const y = new Date(); y.setDate(y.getDate() - 1); const yk = MD.dateKey(y);
          MD.recordWin('freecell', {time: 215, mode: 'daily', daily: true});
          MD.recordWin('freecell', {time: 300, mode: 'standard', daily: false});
          MD.recordWin('freecell', {time: 100, mode: 'daily', daily: true, dateKey: yk});
          MD.recordWin('sudoku', {time: 312, mode: 'easy'});
          MD.recordLose('minesweeper', {time: 20, mode: 'beginner'});
          MD.recordWin('kakuro', {time: 165, mode: 'medium'});
          MD.recordWin('memory', {time: 75, mode: 'normal'});
        }""")
        page.reload(wait_until="load"); page.wait_for_timeout(500)
        hs = page.evaluate("""() => {
          const card = {}; document.querySelectorAll('[data-card-stat]').forEach(e => { card[e.getAttribute('data-card-stat')] = e.textContent.trim(); });
          let listVis = null; try { listVis = document.querySelector('.update-list').checkVisibility(); } catch (e) {}
          return { card: card, cards: document.querySelectorAll('.game-card').length,
                   statsBox: document.querySelectorAll('#stats, #statsDetails, .stat-card, [data-stat-cell], #stats-summary, .home-stats, #continueArea, #continueGrid').length,
                   resumeLinks: document.querySelectorAll('a[href*="resume=1"]').length, updOpen: document.getElementById('updatesDetails').open, listVis: listVis,
                   txt: (document.querySelector('main') ? document.querySelector('main').innerText : ''), sw: document.documentElement.scrollWidth, docH: document.documentElement.scrollHeight };
        }""")
        check("라이브 홈 정리", "홈: 내 전적·이어하기 박스 없음(‘이어하기’·‘내 전적’ 문구 0 · ?resume 링크 0) · 업데이트 소식 접힘 · 게임 카드 12개",
              hs["statsBox"] == 0 and hs["resumeLinks"] == 0 and hs["updOpen"] is False and hs["listVis"] is False and hs["cards"] == 12
              and "이어하기" not in hs["txt"] and "내 전적" not in hs["txt"] and hs["sw"] <= 1441, str({k: hs[k] for k in ("statsBox", "resumeLinks", "updOpen", "listVis", "cards", "sw")}))
        check("라이브 홈 정리", "홈 게임 카드 하단 기록 요약 갱신: 프리셀 ‘승리 3’ · 스도쿠 ‘승리 1 · 최고 05:12’ · 크로스 섬 ‘1판’ · 기억력 ‘1판’",
              "승리 3" in hs["card"].get("freecell", "") and hs["card"].get("sudoku") == "승리 1 · 최고 05:12" and "1판" in hs["card"].get("kakuro", "")
              and "1판" in hs["card"].get("memory", ""), str({k: hs["card"].get(k) for k in ("freecell", "sudoku", "kakuro", "memory", "minesweeper")}))
        # 업데이트 소식: 클릭 후에만 펼쳐진다
        page.locator("#updatesDetails > summary").click(); page.wait_for_timeout(220)
        hu = page.evaluate("""() => { const d = document.getElementById('updatesDetails'); const l = document.querySelector('.update-list'); return { open: d.open, vis: l.checkVisibility(), h: Math.round(l.getBoundingClientRect().height) }; }""")
        check("라이브 홈 정리", "업데이트 소식 클릭 → 펼쳐져 상세 목록 표시(100px+) · 다시 클릭 → 접힘",
              hu["open"] and hu["vis"] and hu["h"] >= 100, str(hu))
        page.locator("#updatesDetails > summary").click(); page.wait_for_timeout(200)
        page.screenshot(path=str(PROJECT / "preview-live-home.png"))
        page.screenshot(path=str(PROJECT / "preview-live-home-full.png"), full_page=True)
        # 게임 페이지 전적 블록에서 같은 기록을 본다
        page.goto(LIVE + "freecell.html", wait_until="load"); page.wait_for_timeout(520)
        gs = page.evaluate("""() => ({ block: !!document.querySelector('#gameStats[data-game-stats="freecell"]'), dailyAll: (document.querySelector('[data-gs-cell="daily:all"]') || {}).textContent || '',
            dailyToday: (document.querySelector('[data-gs-cell="daily:today"]') || {}).textContent || '', stdAll: (document.querySelector('[data-gs-cell="standard:all"]') || {}).textContent || '',
            total: (document.querySelector('[data-gs-total]') || {}).textContent || '', backup: !!document.getElementById('btn-backup'), cal: !!document.getElementById('btn-cal') })""")
        check("라이브 홈 정리", "게임 페이지(프리셀) ‘게임 전적’ 블록: 오늘의 도전 누적 ‘2승 · 최고 01:40’ · 기본 ‘1승 · 최고 05:00’ · 합계 ‘오늘 2승 · 누적 3승’ · 설정에 기록 백업·툴바에 지난 도전",
              gs["block"] and gs["dailyAll"] == "2승 · 최고 01:40" and gs["dailyToday"] == "1승" and gs["stdAll"] == "1승 · 최고 05:00"
              and gs["total"] == "오늘 2승 · 누적 3승" and gs["backup"] and gs["cal"], str(gs))

        # ---- 프리셀 ----
        resp = page.goto(LIVE + "freecell.html", wait_until="load"); page.wait_for_timeout(600)
        check("라이브 프리셀", "HTTP 200 · 카드 52장", resp.status == 200 and page.locator("#board .playing-card").count() == 52,
              str(page.locator("#board .playing-card").count()))
        page.screenshot(path=str(PROJECT / "preview-live-freecell.png"))
        # 2026-12-23: 카드 인덱스 탭(가로 숫자+무늬) 가시성 · 자동 도우미 기본 ON
        hd = page.evaluate(HEAD_JS)
        check("라이브 카드 가시성", "프리셀(데스크톱): 52장 인덱스 탭 · 겹친 44쌍 모두 숫자·무늬 완전 노출", hd["heads"] == 52 and hd["pairs"] == 44 and not hd["bad"] and hd["minSuit"] >= 98 * 0.25, f"minSuit={round(hd['minSuit'],1)} bad={hd['bad'][:3]}")
        # 2026-12-23e: 실제 트럼프 카드 — 2~10 핍 개수 · J/Q/K 프레임+180° 대칭 인물화 · A 카르투슈 · 우하단 인덱스 침범 0
        cr = page.evaluate("""() => { const cards = Array.from(document.querySelectorAll('#board .playing-card'));
          let badPip = 0, badCourt = 0, badAce = 0, overlapBr = 0, totalPip = 0;
          cards.forEach(c => { const r = parseInt(c.dataset.card.split('-')[0], 10);
            const br = c.querySelector('.c-br').getBoundingClientRect();
            if (c.classList.contains('rank-pip')) { const pips = c.querySelectorAll('.pip'); if (pips.length !== r) badPip++; totalPip += pips.length;
              pips.forEach(g => { const b = g.getBoundingClientRect(); if (b.right > br.left + 0.1 && b.left < br.right - 0.1 && b.bottom > br.top + 0.1 && b.top < br.bottom - 0.1) overlapBr++; }); }
            else if (c.classList.contains('rank-court')) { const figs = c.querySelectorAll('.court-fig'); if (figs.length !== 2 || !c.querySelector('.cv-frame') || figs[1].getAttribute('transform') !== 'translate(100 96) scale(-1 -1)' || figs[0].querySelectorAll('path,circle,ellipse,rect').length < 38) badCourt++; }
            else if (c.classList.contains('rank-ace')) { if (!c.querySelector('.cv-frame-soft') || !c.querySelector('.ace-art svg')) badAce++; }
          });
          return { n: cards.length, badPip: badPip, badCourt: badCourt, badAce: badAce, overlapBr: overlapBr, totalPip: totalPip }; }""")
        check("라이브 실제 카드", "프리셀 52장: 2~10 핍 개수 일치(합 216개) · J/Q/K 프레임+180° 대칭 인물화 · A 카르투슈 · 우하단 인덱스 침범 0",
              cr["n"] == 52 and cr["badPip"] == 0 and cr["badCourt"] == 0 and cr["badAce"] == 0 and cr["overlapBr"] == 0 and cr["totalPip"] == 216, str(cr))
        pref0 = page.evaluate("() => ({ af: MD.autoFoundOn(), ac: MD.autoCompleteOn(), ot: MD.oneTapOn(), btn: document.getElementById('btn-onetap').getAttribute('aria-pressed') })")
        check("라이브 자동 도우미", "기본값: 원탭 이동(데스크톱 포함)·안전 카드 자동 올리기·자동 완성 자동 시작 모두 ON", pref0 == {"af": True, "ac": True, "ot": True, "btn": "true"}, str(pref0))
        page.locator("#btn-settings").click(); page.wait_for_timeout(120)
        tog = page.evaluate("() => ({ af: document.getElementById('opt-autofound') ? document.getElementById('opt-autofound').getAttribute('aria-pressed') : null, ac: document.getElementById('opt-autocomplete') ? document.getElementById('opt-autocomplete').getAttribute('aria-pressed') : null })")
        page.keyboard.press("Escape"); page.wait_for_timeout(80)
        check("라이브 자동 도우미", "화면·테마에 두 토글 존재(기본 ON)", tog == {"af": "true", "ac": "true"}, str(tog))
        # 아래 이동 수 기반 검사는 자동 도우미를 잠시 끄고 진행(같은 컨텍스트에서 유지)
        page.evaluate("() => { localStorage.setItem('md:autofound','false'); localStorage.setItem('md:autocomplete','false'); }")
        page.locator("#btn-hint").click(); page.wait_for_timeout(200)
        hint_ok = page.locator(".hint-to").count() > 0
        if hint_ok:
            page.locator(".hint-to").first.click(); page.wait_for_timeout(250)
        check("라이브 프리셀", "힌트 → 이동 → Undo", hint_ok and page.locator("#stat-moves").text_content() == "1", f"moves={page.locator('#stat-moves').text_content()}")
        page.locator("#btn-undo").click(); page.wait_for_timeout(150)
        check("라이브 프리셀", "Undo 동작", page.locator("#stat-moves").text_content() == "0")
        check("라이브 프리셀", "초심플 게임 머리(1줄) · 옛 머리·탭 제거 · 규칙·FAQ 접힘",
              page.locator(".game-bar h1").is_visible() and page.locator("#btn-guide-faq").is_visible()
              and page.locator(".game-head, .tabs-bar, #mobileHeadToggle, #solvable-badge, .play-section .note-text").count() == 0
              and not page.locator("#panel-guide").is_visible())
        page.locator("#btn-guide-faq").click(); page.wait_for_timeout(450)
        check("라이브 프리셀", "규칙·FAQ 버튼 → 규칙·공략·FAQ 펼침", page.locator("#panel-guide").is_visible() and page.locator("#panel-faq").is_visible())

        # ---- 라이브 업그레이드: 캐시 버스팅·디자인·드래그·효과음·승리 연출 ----
        resp = page.goto(LIVE + "freecell.html", wait_until="load"); page.wait_for_timeout(700)
        up = page.evaluate("""() => {
          const css = Array.from(document.querySelectorAll('link[rel=stylesheet]')).map(l => l.getAttribute('href')).join(' ');
          const js = Array.from(document.querySelectorAll('script[src]')).map(s => s.getAttribute('src')).join(' ');
          const bs = getComputedStyle(document.getElementById('board'));
          return { css, js, bg: bs.backgroundImage, felt: bs.getPropertyValue('--felt-1').trim(),
                   tl: document.querySelectorAll('#board .playing-card .c-tl').length, br: document.querySelectorAll('#board .playing-card .c-br').length,
                   hints: document.querySelectorAll('#topRow .slot-hint').length, sound: !!document.getElementById('btn-sound'),
                   pressed: document.getElementById('btn-sound').getAttribute('aria-pressed'), svg: document.querySelectorAll('#btn-sound svg').length };
        }""")
        check("라이브 업그레이드", "캐시 버스팅 v=20261226d 배포 반영", "v=20261226d" in up["css"] and "v=20261226d" in up["js"], up["css"][:80])
        check("라이브 업그레이드", "펄트 그라데이션 · 모서리 인덱스 · 빈 슬롯(A·빈칸)", "gradient" in up["bg"] and up["felt"] == "#1d7a53" and up["tl"] == 52 and up["br"] == 52 and up["hints"] == 8, up["felt"])
        check("라이브 업그레이드", "⋯ 안 효과음 토글 기본 켜짐(자체 SVG 아이콘)", up["sound"] and up["pressed"] == "true" and up["svg"] == 1)
        open_more(page)
        page.locator("#btn-sound").click(); page.wait_for_timeout(100)
        check("라이브 업그레이드", "효과음 토글 → 끔(SVG 아이콘 유지 · muted)", page.locator("#btn-sound").get_attribute("aria-pressed") == "false" and page.locator("#btn-sound svg").count() == 1 and "muted" in (page.locator("#btn-sound").get_attribute("class") or ""))
        page.locator("#btn-sound").click(); page.wait_for_timeout(80)
        page.locator("#seed-input").fill("12345"); page.locator("#btn-seed").click(); page.wait_for_timeout(260)
        collapse_more(page)
        page.evaluate("() => { window.scrollTo(0, 0); }")
        page.wait_for_timeout(150)
        sb = page.locator('#tabRow .col[data-c="5"] .playing-card').last.bounding_box()
        db = page.locator("#topRow .slot-free").first.bounding_box()
        page.mouse.move(sb["x"] + sb["width"] / 2, sb["y"] + sb["height"] * 0.3); page.mouse.down()
        page.mouse.move(sb["x"] + sb["width"] / 2 + 18, sb["y"] - 10, steps=3); page.wait_for_timeout(60)
        d0 = page.evaluate("""() => { const g = document.querySelector('.drag-ghost'); if (!g) return null; const m = new DOMMatrixReadOnly(getComputedStyle(g).transform);
            return { lifted: g.classList.contains('lifted'), scale: Math.round(m.a * 100) / 100, ok: document.querySelectorAll('.drop-ok').length }; }""")
        page.mouse.move(db["x"] + db["width"] / 2, db["y"] + db["height"] / 2, steps=8); page.wait_for_timeout(90)
        d1 = page.evaluate("""() => { const h = document.querySelector('.drop-hover'); return h ? h.className : ''; }""")
        check("라이브 업그레이드", "드래그: scale(1.03) 들어 올림 · 합법 칸 하이라이트 · 스냅",
              d0 and d0["lifted"] and abs(d0["scale"] - 1.03) <= 0.01 and d0["ok"] >= 4 and "drop-hover" in d1 and "slot-free" in d1, f"{d0} / {d1}")
        page.mouse.up(); page.wait_for_timeout(140)
        check("라이브 업그레이드", "드래그 드롭 이동", page.locator("#topRow .slot-free").first.locator(".playing-card").count() == 1 and page.locator("#stat-moves").text_content() == "1")
        page.wait_for_timeout(260)
        page.locator("#btn-undo").click(); page.wait_for_timeout(280)
        page.locator('#tabRow .col[data-c="2"] .playing-card').last.click(); page.wait_for_timeout(90)
        page.locator("#topRow .foundation-pile").first.click()
        flip = page.evaluate("""() => Array.from(document.querySelectorAll('#board .playing-card')).filter(e => (e.style.transform || '').indexOf('translate3d') !== -1 || (e.style.transition || '').indexOf('transform') !== -1).length""")
        check("라이브 업그레이드", "날아가는 이동(FLIP) 애니메이션", flip >= 1, f"flip={flip}")
        page.wait_for_timeout(300)
        page.screenshot(path=str(PROJECT / "preview-live-upgraded-freecell.png"))
        # 승리 연출(테스트 훅): 콘페티·카드 폭포 캔버스 → 잠시 뒤 결과 모달(점수)
        resp = page.goto(LIVE + "freecell.html?test=1", wait_until="load"); page.wait_for_timeout(500)
        page.evaluate("() => window.__mdTest && window.__mdTest.win()")
        page.wait_for_timeout(140)
        w0 = page.evaluate("() => ({ fx: MD.fxActive(), canvas: !!document.querySelector('.fx-canvas'), overlay: !document.getElementById('overlay').hidden })")
        page.wait_for_timeout(1950)
        w1 = page.evaluate("() => ({ overlay: !document.getElementById('overlay').hidden, text: document.getElementById('overlay').textContent || '' })")
        check("라이브 업그레이드", "승리: 콘페티·카드 폭포 캔버스 → 결과 모달(점수·새 게임)",
              w0["fx"] and w0["canvas"] and not w0["overlay"] and w1["overlay"] and "점수" in w1["text"] and "새 게임" in w1["text"], f"{w0} / {w1['text'][:30]}")
        # 종료 모달 3버튼(새 게임 · 이 게임 한 번 더 · 취소) → 취소 → 종료 배너 3버튼 → 이 게임 한 번 더
        fbtns = page.evaluate("() => Array.from(document.querySelectorAll('#overlay button')).map(b => b.textContent.trim())")
        check("라이브 업그레이드", "승리 모달 3버튼: [새 게임] [이 게임 한 번 더] (+결과 공유) [취소] · 옛 '한 게임 더'/'일반 새 게임'/'닫기' 없음",
              fbtns[:2] == ["새 게임", "이 게임 한 번 더"] and fbtns[-1] == "취소" and "한 게임 더" not in fbtns and "일반 새 게임" not in fbtns and "닫기" not in fbtns, str(fbtns))
        page.screenshot(path=str(PROJECT / "preview-live-end-modal-3btn.png"))
        fc_seed = page.evaluate("() => window.__mdTest.state().seed")
        page.locator("#overlay button", has_text="취소").click(); page.wait_for_timeout(400)
        bc = page.evaluate("() => ({ ov: !document.getElementById('overlay').hidden, banner: document.getElementById('endBanner') ? !document.getElementById('endBanner').hidden : false, pulse: document.getElementById('btn-new').classList.contains('ended-pulse'), won: window.__mdTest.state().won })")
        check("라이브 업그레이드", "모달 '취소' → 팝업·배너 닫힘 · 끝난 판 화면 유지 · 새 게임 버튼 강조",
              (not bc["ov"]) and (not bc["banner"]) and bc["pulse"] and bc["won"], str(bc))
        page.evaluate("() => window.MD.showEndBanner()"); page.wait_for_timeout(300)
        b0 = page.evaluate("""() => { const el = document.getElementById('endBanner'); if (!el) return null; const btn = document.getElementById('btn-end-new'); const br = btn.getBoundingClientRect();
            return { hidden: el.hidden, btns: Array.from(el.querySelectorAll('.eb-actions button')).filter(b => !b.hidden).map(b => b.textContent.trim()), w: Math.round(br.width), h: Math.round(br.height), pulse: document.getElementById('btn-new').classList.contains('ended-pulse') }; }""")
        check("라이브 업그레이드", "종료 배너 3버튼: [새 게임] 큰 버튼 + [이 게임 한 번 더] + [취소] · 새 게임 버튼 강조",
              b0 is not None and not b0["hidden"] and b0["btns"] == ["새 게임", "이 게임 한 번 더", "취소"] and b0["w"] >= 190 and b0["h"] >= 50 and b0["pulse"], str(b0))
        page.screenshot(path=str(PROJECT / "preview-live-end-banner-3btn.png"))
        page.locator("#btn-end-replay").click(); page.wait_for_timeout(400)
        b1 = page.evaluate("() => ({ hidden: document.getElementById('endBanner').hidden, moves: document.getElementById('stat-moves').textContent, seed: window.__mdTest.state().seed, daily: window.__mdTest.state().daily, pulse: document.getElementById('btn-new').classList.contains('ended-pulse') })")
        check("라이브 업그레이드", "배너 '이 게임 한 번 더' 클릭 → 같은 시드·같은 모드로 새 판 시작 · 배너 숨김",
              b1["hidden"] and b1["moves"] == "0" and b1["seed"] == fc_seed and not b1["pulse"], str(b1))

        # ---- 라이브 차별화 기능: 큰 글씨 · 테마 4종 · 집중 사운드 · 전략 힌트 · 풀리는 판 보장 ----
        resp = page.goto(LIVE + "freecell.html", wait_until="load"); page.wait_for_timeout(600)
        page.evaluate("() => { try { localStorage.setItem('md:unlocks', JSON.stringify({themes:['green','navy','emerald','wood','sky','white','gold'], backs:['classic','hanji','emerald','nightsky','gold']})); } catch (e) {} }")
        check("라이브 차별화", "풀리는 판 배지 제거(문구는 규칙·FAQ에 유지) · 1줄 툴바의 화면·테마 버튼",
              page.locator("#solvable-badge, .solvable-badge").count() == 0 and page.locator("#btn-settings").is_visible()
              and "모든 판이 정말 풀 수 있나요?" in page.evaluate("() => document.getElementById('guideFaq').textContent"))
        b0 = page.evaluate("() => parseFloat(getComputedStyle(document.querySelector('#board .playing-card')).fontSize)")
        page.locator("#btn-settings").click(); page.wait_for_timeout(150)
        page.locator("#opt-bigfont").click(); page.wait_for_timeout(180)
        b1 = page.evaluate("() => parseFloat(getComputedStyle(document.querySelector('#board .playing-card')).fontSize)")
        check("라이브 차별화", "큰 글씨 모드 ON → 글씨 확대·저장", b1 >= b0 * 1.25 and page.evaluate("() => document.documentElement.dataset.bigfont") == "on", f"{b0}→{b1}")
        page.locator('.theme-swatch[data-table-theme="wood"]').click(); page.wait_for_timeout(160)
        w1 = page.evaluate("() => getComputedStyle(document.getElementById('board')).getPropertyValue('--felt-1').trim()")
        page.locator('.theme-swatch[data-table-theme="navy"]').click(); page.wait_for_timeout(140)
        n1 = page.evaluate("() => getComputedStyle(document.getElementById('board')).getPropertyValue('--felt-1').trim()")
        page.locator('.theme-swatch[data-table-theme="white"]').click(); page.wait_for_timeout(140)
        wh = page.evaluate("() => getComputedStyle(document.getElementById('board')).getPropertyValue('--felt-1').trim()")
        page.locator('.theme-swatch[data-table-theme="green"]').click(); page.wait_for_timeout(140)
        g1 = page.evaluate("() => getComputedStyle(document.getElementById('board')).getPropertyValue('--felt-1').trim()")
        check("라이브 차별화", "테이블 테마 4종 전환(원목 우드·미드나잇 네이비·미니멀 화이트·클래식 그린)",
              w1 == "#9a6634" and n1 == "#24437f" and wh == "#ffffff" and g1 == "#1d7a53", f"{w1}/{n1}/{wh}/{g1}")
        page.locator('.ambient-opt[data-ambient="rain"]').click(); page.wait_for_timeout(200)
        am = page.evaluate("() => ({ mode: MD.ambientMode(), active: MD.ambientActive(), store: JSON.parse(localStorage.getItem('md:ambient') || 'null') })")
        page.locator('.ambient-opt[data-ambient="off"]').click(); page.wait_for_timeout(140)
        check("라이브 차별화", "집중 사운드 빗소리 ON → Web Audio 재생 → 끔", am["mode"] == "rain" and am["active"] and am["store"] == "rain", str(am))
        page.locator("#opt-bigfont").click(); page.wait_for_timeout(140)
        page.keyboard.press("Escape"); page.wait_for_timeout(100)
        page.locator("#btn-hint").click(); page.wait_for_timeout(220)
        hb1 = page.evaluate("() => ({ show: document.getElementById('hintBubble').classList.contains('show'), text: document.getElementById('hintBubble').textContent || '', msg: document.getElementById('status-msg').textContent || '', step: Number(document.getElementById('hintBubble').dataset.step || 0) })")
        check("라이브 차별화", "단계별 힌트 1단계: ‘어디를 볼지’ 말풍선 + 다음 단계 버튼 · 상태 줄 중복 없음", hb1["show"] and hb1["step"] == 1 and "1단계" in hb1["text"] and hint_not_dup(hb1["text"], hb1["msg"]) and page.locator("#hintBubble .hb-next").is_visible(), hb1["text"][:64])
        page.locator("#hintBubble .hb-next").click(); page.wait_for_timeout(160)
        hb = page.evaluate("() => ({ show: document.getElementById('hintBubble').classList.contains('show'), text: document.getElementById('hintBubble').textContent || '', msg: document.getElementById('status-msg').textContent || '', step: Number(document.getElementById('hintBubble').dataset.step || 0) })")
        check("라이브 차별화", "단계별 힌트 2단계: ‘왜 그런지’ 이유 말풍선 표시", hb["show"] and hb["step"] == 2 and "2단계" in hb["text"] and any(k in hb["text"] for k in ("홈(파운데이션)", "보세요", "카드를", "옮길 수 있어요", "올릴 수 있어요", "만들 수 있어요", "임시 공간")) and len(hb["text"]) > 20, hb["text"][:70])
        page.locator("#hintBubble .hb-next").click(); page.wait_for_timeout(150)
        hb3 = page.evaluate("() => ({ text: document.getElementById('hintBubble').textContent || '', step: Number(document.getElementById('hintBubble').dataset.step || 0), final: document.getElementById('hintBubble').classList.contains('hint-final') })")
        check("라이브 차별화", "단계별 힌트 3단계: 정답 안내 말풍선(강조 테두리)", hb3["step"] == 3 and hb3["final"] and "3단계" in hb3["text"], hb3["text"][:64])
        page.locator("#hintBubble .hb-close").click(); page.wait_for_timeout(120)

        # ---- 클론다이크 ----
        resp = page.goto(LIVE + "klondike.html", wait_until="load"); page.wait_for_timeout(500)
        check("라이브 클론다이크", "HTTP 200 · 타블로 28장 + 덱 24", resp.status == 200 and page.locator("#tabRow .playing-card").count() == 28 and page.locator(".stock-badge").text_content() == "24")
        klen = page.evaluate("() => Array.from(document.querySelectorAll('#tabRow .col')).map(c => c.querySelectorAll('.playing-card').length)")
        khd = page.evaluate(HEAD_JS)
        check("라이브 카드 가시성", "클론다이크: 7열 1~7장 배치 · 앞면 7장 인덱스 탭 표시", klen == [1, 2, 3, 4, 5, 6, 7] and khd["heads"] == 7 and not khd["bad"], str(klen))
        page.screenshot(path=str(PROJECT / "preview-live-klondike.png"))
        page.locator(".stock-pile").click(); page.wait_for_timeout(200)
        check("라이브 클론다이크", "카드 뽑기", page.locator(".stock-badge").text_content() == "23" and page.locator(".waste-pile .playing-card").count() == 1)

        # ---- 스파이더 ----
        resp = page.goto(LIVE + "spider.html", wait_until="load"); page.wait_for_timeout(500)
        # 20261224b · 초기 54장 샤라락 배분이 끝난 뒤 덱을 누릅니다(약 1.2초).
        page.wait_for_function("() => document.querySelectorAll('#tabRow .deal-fly').length === 0", timeout=4000); page.wait_for_timeout(80)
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
        # 2026-12-23f: 보드 + 숫자 패드 한 화면(데스크톱 1440×900 · 1280×760)
        DSU_JS = """() => { const g = document.getElementById('sudokuGrid').getBoundingClientRect(); const btns = Array.from(document.querySelectorAll('.numpad-btn')).map(b => b.getBoundingClientRect());
          const tog = Array.from(document.querySelectorAll('.tool-toggle-row .toggle-btn')).map(b => b.getBoundingClientRect());
          return { top: g.top, bottom: g.bottom, w: g.width, numBottom: Math.max(...btns.map(b => b.bottom)), togBottom: Math.max(...tog.map(b => b.bottom)), vh: innerHeight, sw: document.documentElement.scrollWidth }; }"""
        page.evaluate("() => window.scrollTo(0, 0)"); page.wait_for_timeout(150)
        dsu = page.evaluate(DSU_JS)
        check("라이브 스도쿠", "데스크톱(1440×900): 9×9 보드 + 1~9 숫자 패드가 스크롤 없이 첫 화면 안",
              dsu["top"] >= 0 and dsu["bottom"] <= 900 and dsu["numBottom"] <= 900 and dsu["togBottom"] <= 900 and dsu["w"] >= 400 and dsu["sw"] <= 1441,
              str({k: round(v) if isinstance(v, (int, float)) else v for k, v in dsu.items()}))
        page.screenshot(path=str(PROJECT / "preview-live-desktop-sudoku.png"))
        page.set_viewport_size({"width": 1280, "height": 760}); page.wait_for_timeout(500)
        page.evaluate("() => window.scrollTo(0, 0)"); page.wait_for_timeout(120)
        dsu2 = page.evaluate(DSU_JS)
        check("라이브 스도쿠", "데스크톱(1280×760): 9×9 보드 + 1~9 숫자 패드가 스크롤 없이 첫 화면 안",
              dsu2["top"] >= 0 and dsu2["bottom"] <= 760 and dsu2["numBottom"] <= 760 and dsu2["togBottom"] <= 760 and dsu2["w"] >= 360 and dsu2["sw"] <= 1281,
              str({k: round(v) if isinstance(v, (int, float)) else v for k, v in dsu2.items()}))
        page.set_viewport_size({"width": 1440, "height": 900}); page.wait_for_timeout(300)

        # ---- 지뢰찾기 ----
        resp = page.goto(LIVE + "minesweeper.html", wait_until="load"); page.wait_for_timeout(500)
        check("라이브 지뢰찾기", "HTTP 200 · 초급 81칸", resp.status == 200 and page.locator("#msBoard .ms-cell").count() == 81)
        page.locator('#msBoard .ms-cell[data-i="40"]').click(); page.wait_for_timeout(200)
        check("라이브 지뢰찾기", "첫 클릭 안전", page.locator('#msBoard .ms-cell[data-i="40"].revealed').count() == 1 and page.locator(".ms-cell.exploded").count() == 0)
        page.locator("#btn-intermediate").click(); page.wait_for_timeout(250)
        check("라이브 지뢰찾기", "중급 전환", page.locator("#msBoard .ms-cell").count() == 256 and page.locator("#stat-mines").text_content() == "40")

        # ---- 마작 솔리테어 ----
        resp = page.goto(LIVE + "mahjong.html?test=1", wait_until="load"); page.wait_for_timeout(600)
        check("라이브 마작", "HTTP 200 · 144패 · 자체 SVG 144",
              resp.status == 200 and page.locator("#mjBoard .mj-tile").count() == 144 and page.locator("#mjBoard .mj-face svg").count() == 144)
        check("라이브 마작", "열린 패/막힌 패 구분 · 힌트·섞기·레이아웃 버튼",
              page.locator(".mj-tile.free").count() >= 10 and page.locator(".mj-tile.locked").count() >= 50
              and page.locator("#btn-hint").count() == 1 and page.locator("#btn-shuffle").count() == 1 and page.locator("#btn-lay-turtle").count() == 1)
        pr = page.evaluate("() => window.__mdTest.pairs()[0]")
        page.locator(f".mj-tile[data-i='{pr[0]}']").click(); page.wait_for_timeout(140)
        page.locator(f".mj-tile[data-i='{pr[1]}']").click(); page.wait_for_timeout(430)
        check("라이브 마작", "열린 패 짝 제거 → 142패", page.locator("#stat-left").text_content() == "142" and page.locator(".mj-tile.mj-gone").count() == 2,
              f"left={page.locator('#stat-left').text_content()}")
        page.locator("#btn-undo").click(); page.wait_for_timeout(200)
        check("라이브 마작", "Undo → 144패 복원", page.locator("#stat-left").text_content() == "144" and page.locator(".mj-tile.mj-gone").count() == 0)
        page.locator("#btn-hint").click(); page.wait_for_timeout(160)
        mjbh = page.evaluate("() => ({ bub: (document.querySelector('#hintBubble .hb-text') || {}).textContent || '', msg: document.getElementById('status-msg').textContent || '' })")
        check("라이브 마작", "힌트 → 가능한 쌍 2장 강조 + #hintBar 1단계 말풍선(상태 줄 중복 없음)", page.locator(".mj-tile.hint").count() == 2 and "1단계" in mjbh["bub"] and hint_not_dup(mjbh["bub"], mjbh["msg"]), mjbh["bub"][:44])
        more_click(page, "#btn-lay-pyramid", 380)
        check("라이브 마작", "레이아웃 전환(피라미드) · 해법 검증",
              page.evaluate("() => document.getElementById('mjBoard').dataset.layout") == "pyramid" and page.evaluate("() => window.__mdTest.verifySolution()") == 72)
        more_click(page, "#btn-lay-turtle", 320)
        page.evaluate("() => { window.scrollTo(0, 0); }"); page.wait_for_timeout(180)
        page.screenshot(path=str(PROJECT / "preview-live-mahjong.png"))
        page.evaluate("() => window.__mdTest.deal(777, 'turtle', false)"); page.wait_for_timeout(200)
        page.evaluate("() => window.__mdTest.solve()"); page.wait_for_timeout(1500)
        wm = page.evaluate("() => ({overlay: !document.getElementById('overlay').hidden, text: document.getElementById('overlay').textContent || ''})")
        check("라이브 마작", "승리 모달(점수·시간·연승·새 게임)",
              wm["overlay"] and "클리어" in wm["text"] and "점수" in wm["text"] and "시간" in wm["text"] and "새 게임" in wm["text"], wm["text"][:40])

        # ---- 사천성 (7번째 게임) ----
        resp = page.goto(LIVE + "shisensho.html?test=1", wait_until="load"); page.wait_for_timeout(600)
        check("라이브 사천성", "HTTP 200 · 144패 · 자체 SVG 144 · 18×8",
              resp.status == 200 and page.locator("#ssBoard .ss-tile").count() == 144 and page.locator("#ssBoard .ss-face svg").count() == 144
              and page.evaluate("() => document.getElementById('ssBoard').dataset.shape") == "wide")
        check("라이브 사천성", "해법 검증된 풀리는 판 · 배지 대신 규칙·FAQ에 문구 유지",
              page.locator("#solvable-badge, .solvable-badge").count() == 0 and page.evaluate("() => window.__mdTest.verifySolution()") == 72
              and "모든 판이 정말 풀 수 있나요?" in page.evaluate("() => document.getElementById('guideFaq').textContent"))
        ps = page.evaluate("() => window.__mdTest.pairs()[0]")
        page.locator(f".ss-tile[data-i='{ps['a']}']").click(); page.wait_for_timeout(120)
        page.locator(f".ss-tile[data-i='{ps['b']}']").click(); page.wait_for_timeout(70)
        beam = page.evaluate("() => ({ beam: !!document.querySelector('#ssBeam .ss-beam-line'), pop: document.querySelectorAll('.ss-tile.ss-pop').length })")
        page.wait_for_timeout(560)
        check("라이브 사천성", "같은 패 연결 → 꺾은선 빔 + 팝 → 142패", beam["beam"] and beam["pop"] == 2 and page.locator("#stat-left").text_content() == "142" and page.locator(".ss-tile.ss-gone").count() == 2, str(beam))
        page.locator("#btn-undo").click(); page.wait_for_timeout(220)
        check("라이브 사천성", "Undo → 144패 복원", page.locator("#stat-left").text_content() == "144" and page.locator(".ss-tile.ss-gone").count() == 0)
        page.locator("#btn-hint").click(); page.wait_for_timeout(220)
        hs1 = page.evaluate("() => ({ hint: document.querySelectorAll('.ss-tile.hint').length, show: document.getElementById('hintBubble').classList.contains('show'), text: document.getElementById('hintBubble').textContent || '', preview: !!document.querySelector('#ssBeam .ss-path-preview'), step: Number(document.getElementById('hintBubble').dataset.step || 0) })")
        check("라이브 사천성", "힌트 1단계: 추천 쌍 두 패 강조 + 연결 경로 점선 + ‘어디를 볼지’ 말풍선", hs1["hint"] == 2 and hs1["show"] and hs1["preview"] and hs1["step"] == 1 and "1단계" in hs1["text"], hs1["text"][:50])
        page.locator("#hintBubble .hb-next").click(); page.wait_for_timeout(150)
        hs = page.evaluate("() => ({ hint: document.querySelectorAll('.ss-tile.hint').length, show: document.getElementById('hintBubble').classList.contains('show'), text: document.getElementById('hintBubble').textContent || '', preview: !!document.querySelector('#ssBeam .ss-path-preview'), step: Number(document.getElementById('hintBubble').dataset.step || 0) })")
        check("라이브 사천성", "힌트 2단계: 꾾임 수·이유 말풍선(막힌 길을 여는 쌍)", hs["hint"] == 2 and hs["show"] and hs["preview"] and hs["step"] == 2 and ("꾾임" in hs["text"] or "직선" in hs["text"]) and "막힌 길을 여는 쌍" in hs["text"], hs["text"][:70])
        more_click(page, "#btn-shuffle", 300)
        check("라이브 사천성", "섞기 → 풀 수 있는 배치 보장", page.evaluate("() => window.__mdTest.verifySolution()") == 72 and "섞었습니다" in (page.locator("#status-msg").text_content() or ""))
        page.evaluate("() => window.__mdTest.deal(777, 'wide', false)"); page.wait_for_timeout(220)
        page.evaluate("() => { window.scrollTo(0, 0); }"); page.wait_for_timeout(180)
        page.screenshot(path=str(PROJECT / "preview-live-shisensho.png"))
        page.evaluate("() => window.__mdTest.solve()"); page.wait_for_timeout(1500)
        wm = page.evaluate("() => ({ overlay: !document.getElementById('overlay').hidden, text: document.getElementById('overlay').textContent || '' })")
        check("라이브 사천성", "해법 72쌍 → 승리 모달(클리어·점수·시간·연승·새 게임)",
              wm["overlay"] and "클리어" in wm["text"] and "점수" in wm["text"] and "연승" in wm["text"] and "새 게임" in wm["text"], wm["text"][:40])
        sbtns = page.evaluate("() => Array.from(document.querySelectorAll('#overlay button')).map(b => b.textContent.trim())")
        check("라이브 사천성", "승리 모달 3버튼: [새 게임] [이 게임 한 번 더] (+한 판 되짚기) [취소]",
              sbtns[:2] == ["새 게임", "이 게임 한 번 더"] and sbtns[-1] == "취소" and "한 게임 더" not in sbtns, str(sbtns))
        ss_seed = page.evaluate("() => window.__mdTest.state().seed")
        page.locator("#overlay button", has_text="취소").click(); page.wait_for_timeout(350)
        sbc = page.evaluate("() => ({ ov: !document.getElementById('overlay').hidden, banner: document.getElementById('endBanner') ? !document.getElementById('endBanner').hidden : false, pulse: document.getElementById('btn-new').classList.contains('ended-pulse'), won: window.__mdTest.state().won })")
        check("라이브 사천성", "'취소' → 팝업·배너 닫힘 · 끝난 판(144패 제거) 유지 · 새 게임 강조", (not sbc["ov"]) and (not sbc["banner"]) and sbc["pulse"] and sbc["won"], str(sbc))
        page.evaluate("() => window.MD.showEndBanner()"); page.wait_for_timeout(250)
        page.locator("#btn-end-replay").click(); page.wait_for_timeout(400)
        check("라이브 사천성", "배너 '이 게임 한 번 더' → 같은 시드로 새 판 144패 · 배너 숨김",
              page.locator("#stat-left").text_content() == "144" and page.evaluate("() => window.__mdTest.state().seed") == ss_seed and page.locator("#endBanner").is_hidden())

        # ---- 오목 (8번째 게임) ----
        resp = page.goto(LIVE + "gomoku.html?test=1", wait_until="load"); page.wait_for_timeout(600)
        check("라이브 오목", "HTTP 200 · 15×15 교차점 225 · 화점 5 · 좌표 15",
              resp.status == 200 and page.locator("#goPoints .go-pt").count() == 225 and page.locator("#goLines .go-star").count() == 5
              and page.locator("#goCoordTop span").count() == 15 and page.locator("#goLines line").count() == 30)
        page.locator(".go-pt[data-r='7'][data-c='7']").click(); page.wait_for_timeout(600)
        mv = page.evaluate("() => { const s = window.__mdTest.state(); return { moves: s.moves, p: s.history.map(h => h.p), aiMs: s.aiMs, last: document.querySelectorAll('.go-pt.last').length }; }")
        check("라이브 오목", "교차점 클릭 → 내 돌(흑) + AI 응수(백) · 300ms 이내", mv["moves"] == 2 and mv["p"] == [1, 2] and 0 <= mv["aiMs"] <= 300 and mv["last"] == 1, str(mv))
        page.locator("#btn-undo").click(); page.wait_for_timeout(220)
        check("라이브 오목", "무르기 → 내 수 + AI 수 함께 되돌림", page.evaluate("() => window.__mdTest.state().moves") == 0 and page.locator(".go-pt.black, .go-pt.white").count() == 0)
        page.evaluate("() => window.__mdTest.setBoard([[7,9,2],[7,10,2],[5,7,1],[6,7,1]], 1, {mode:'two'})"); page.wait_for_timeout(160)
        page.locator("#btn-hint").click(); page.wait_for_timeout(260)
        hg1 = page.evaluate("() => ({ text: document.getElementById('hintBubble').textContent || '', hint: Array.from(document.querySelectorAll('.go-pt.hint')).map(e => e.dataset.r + ',' + e.dataset.c), step: Number(document.getElementById('hintBubble').dataset.step || 0) })")
        check("라이브 오목", "힌트 1단계: 추천 자리 강조(H8) + ‘어디를 볼지’ 말풍선", hg1["step"] == 1 and "1단계" in hg1["text"] and hg1["hint"] == ["7,7"], hg1["text"][:50])
        page.locator("#hintBubble .hb-next").click(); page.wait_for_timeout(160)
        hg = page.evaluate("() => ({ text: document.getElementById('hintBubble').textContent || '', hint: Array.from(document.querySelectorAll('.go-pt.hint')).map(e => e.dataset.r + ',' + e.dataset.c), step: Number(document.getElementById('hintBubble').dataset.step || 0) })")
        check("라이브 오목", "힌트 2단계: 상대 열린 3을 막으며 내 3줄을 잇는 자리 이유 말풍선", hg["step"] == 2 and "상대의 열린 3을 막으면서 동시에 내 3줄을 잇는 자리예요" in hg["text"] and hg["hint"] == ["7,7"], hg["text"][:50])
        page.locator("#hintBubble .hb-close").click(); page.wait_for_timeout(100)
        rj = page.evaluate("() => { window.__mdTest.setBoard([[7,5,1],[7,6,1],[5,7,1],[6,7,1],[9,9,2]], 1, {mode:'two', renju:true}); return window.__mdTest.renjuCheck(7, 7); }")
        check("라이브 오목", "렌주룰: 흑 3-3 금수 판정", rj["forbidden"] and "3-3" in rj["reason"], str(rj))
        page.evaluate("() => { document.getElementById('btn-renju').click(); window.__mdTest.setBoard([[7,3,1],[7,4,1],[7,5,1],[7,6,1],[6,3,2],[6,4,2],[6,5,2],[5,9,2]], 1, {mode:'ai', level:'medium', color:1}); }"); page.wait_for_timeout(200)
        page.locator(".go-pt[data-r='7'][data-c='7']").click(); page.wait_for_timeout(180)
        gw0 = page.evaluate("() => ({ win: document.querySelectorAll('.go-pt.win').length, fx: MD.fxActive(), overlay: !document.getElementById('overlay').hidden })")
        check("라이브 오목", "5목 완성 → 5개 돌 하이라이트 + 콘페티", gw0["win"] == 5 and gw0["fx"] and not gw0["overlay"], str(gw0))
        page.evaluate("() => { window.scrollTo(0, 0); document.getElementById('toast').classList.remove('show'); }"); page.wait_for_timeout(200)
        page.screenshot(path=str(PROJECT / "preview-live-gomoku.png"))
        page.wait_for_timeout(1350)
        gw = page.evaluate("() => ({ overlay: !document.getElementById('overlay').hidden, text: document.getElementById('overlay').textContent || '' })")
        check("라이브 오목", "승리 모달(승리·수·시간·점수·전적·새 게임)", gw["overlay"] and "승리!" in gw["text"] and "점수" in gw["text"] and "전적" in gw["text"] and "새 게임" in gw["text"], gw["text"][:40])
        page.locator("#overlay button", has_text="새 게임").click(); page.wait_for_timeout(300)
        check("라이브 오목", "모달 '새 게임' → 새 대국(수 0)", page.evaluate("() => window.__mdTest.state().moves") == 0 and page.locator("#stat-moves").text_content() == "0")

        # ---- 크로스 섬 (10번째 게임) ----
        resp = page.goto(LIVE + "kakuro.html?test=1", wait_until="load"); page.wait_for_timeout(600)
        bpl = page.evaluate("""() => ({ cells: document.querySelectorAll('#kkGrid .kk-cell').length, clues: document.querySelectorAll('#kkGrid .kk-clue').length, total: document.getElementById('kkGrid').children.length,
            level: document.getElementById('stat-level').textContent.trim(), sw: document.documentElement.scrollWidth, bw: Math.round(document.getElementById('kkGrid').getBoundingClientRect().width),
            saveBtn: !!document.getElementById('btn-save-scene'), shareBtn: !!document.getElementById('btn-share'), svg: document.querySelectorAll('.game-toolbar svg.ui-svg').length, hintBar: !!document.getElementById('hintBar'),
            pad: document.querySelectorAll('#kkNumpad .numpad-btn').length, daily: window.__mdTest.state().daily, n: window.__mdTest.state().n })""")
        check("라이브 크로스 섬", "HTTP 200 · 첫 진입 오늘의 도전 7×7 49칸(흰 칸·검은 단서 칸) · 숫자 패드 10버튼 · 자체 SVG 아이콘 · 이 장면 저장·이 판 공유하기 · 보드 아래 #hintBar · 가로 넘침 0",
              resp.status == 200 and bpl["total"] == 49 and bpl["daily"] and bpl["n"] == 7 and bpl["cells"] >= 10 and bpl["clues"] >= 8 and bpl["pad"] == 10 and "오늘의 도전" in bpl["level"]
              and bpl["saveBtn"] and bpl["shareBtn"] and bpl["svg"] >= 6 and bpl["sw"] <= 1441 and bpl["hintBar"], str(bpl))
        page.screenshot(path=str(PROJECT / "preview-live-kakuro.png"))
        fi = page.evaluate("() => { const s = window.__mdTest.state(); const i = s.black.findIndex(x => !x); return { i: i, d: s.sol[i] }; }")
        page.locator(f"#kkGrid .kk-cell[data-i='{fi['i']}']").click(); page.wait_for_timeout(150)
        page.locator(f"#kkNumpad .numpad-btn[data-n='{fi['d']}']").click(); page.wait_for_timeout(320)
        bpp = page.evaluate("(i) => ({ moves: window.__mdTest.state().moves, val: window.__mdTest.state().grid[i], filled: window.__mdTest.state().grid.filter(x => x).length, msg: document.getElementById('status-msg').textContent })", fi["i"])
        check("라이브 크로스 섬", "흰 칸 클릭 → 숫자 패드로 정답 입력 · 이동 1 · 채운 칸 1", bpp["moves"] == 1 and bpp["val"] == fi["d"] and bpp["filled"] == 1, str(bpp))
        page.locator("#btn-undo").click(); page.wait_for_timeout(240)
        bpu = page.evaluate("() => ({ moves: window.__mdTest.state().moves, filled: window.__mdTest.state().grid.filter(x => x).length })")
        check("라이브 크로스 섬", "되돌리기 → 입력 취소(빈 격자)", bpu["moves"] == 0 and bpu["filled"] == 0, str(bpu))
        page.locator("#btn-easy").click(); page.wait_for_timeout(320)
        page.locator("#btn-hint").click(); page.wait_for_timeout(280)
        bph1 = page.evaluate("""() => { const b = document.getElementById('hintBubble'); const bar = document.getElementById('hintBar'); const bd = document.getElementById('kkGrid').getBoundingClientRect(); const r = bar.getBoundingClientRect();
            return { step: b.dataset.step, show: b.classList.contains('show'), inBar: !!bar.querySelector('#hintBubble'), cells: document.querySelectorAll('#kkGrid .kk-cell.hint').length, barTop: Math.round(r.top), boardBottom: Math.round(bd.bottom) }; }""")
        page.locator("#hintBubble .hb-next").click(); page.wait_for_timeout(200)
        bph2 = page.evaluate("() => ({ step: document.getElementById('hintBubble').dataset.step, text: (document.getElementById('hintBubble').querySelector('.hb-text') || {}).textContent || '' })")
        page.locator("#hintBubble .hb-next").click(); page.wait_for_timeout(200)
        bph3 = page.evaluate("() => { const b = document.getElementById('hintBubble'); return { step: b.dataset.step, final: b.classList.contains('hint-final'), text: (b.querySelector('.hb-text') || {}).textContent || '' }; }")
        check("라이브 크로스 섬", "3단계 힌트(보드 아래 #hintBar): 1단계 칸 강조 → 2단계 합 조합 이유 → 3단계 정답 안내 · 말풍선이 보드를 가리지 않음",
              bph1["show"] and bph1["inBar"] and bph1["step"] == "1" and bph1["cells"] >= 1 and bph1["barTop"] >= bph1["boardBottom"] - 1 and bph2["step"] == "2" and bph3["step"] == "3" and bph3["final"] and "넣으세요" in bph3["text"],
              str({"1": bph1, "2": bph2["step"], "3": bph3}))
        page.screenshot(path=str(PROJECT / "preview-live-kakuro-hint.png"))
        page.locator("#hintBubble .hb-close").click(); page.wait_for_timeout(140)
        page.locator("#btn-daily").click(); page.wait_for_timeout(360)
        bpd = page.evaluate("""() => { const s = window.__mdTest.state(); return { daily: s.daily, key: s.dailyKey, seed: s.seed, today: MD.dateKey(), expect: MD.dailySeedInt('kakuro', MD.dateKey()), level: document.getElementById('stat-level').textContent.trim(),
            sig: s.black.join(',') + '|' + s.runs.map(r => r.sum).join(',') + '|' + s.sol.join(',') }; }""")
        page.locator("#btn-daily").click(); page.wait_for_timeout(300)
        bpd2 = page.evaluate("() => { const s = window.__mdTest.state(); return s.black.join(',') + '|' + s.runs.map(r => r.sum).join(',') + '|' + s.sol.join(','); }")
        check("라이브 크로스 섬", "오늘의 도전: 날짜 시드로 늘 같은 판 · 난이도 라벨 ‘오늘의 도전’",
              bpd["daily"] and bpd["key"] == bpd["today"] and bpd["seed"] == bpd["expect"] and bpd["sig"] == bpd2 and "오늘의 도전" in bpd["level"],
              str({"key": bpd["key"], "seed": bpd["seed"], "exp": bpd["expect"], "level": bpd["level"], "same": bpd["sig"] == bpd2}))
        page.evaluate("() => window.__mdTest.solve()"); page.wait_for_timeout(1900)
        bpo = page.evaluate("""() => { const ov = document.getElementById('overlay'); return { won: window.__mdTest.state().won, overlay: !ov.hidden, text: ov.textContent, save: localStorage.getItem('md:kakuro:save'),
            btns: Array.from(ov.querySelectorAll('button')).filter(b => b.getBoundingClientRect().width > 0).map(b => b.textContent.trim()) }; }""")
        check("라이브 크로스 섬", "전 칸 완성 → 승리 모달(‘크로스 섬 완성!’ · 시간·난이도·실수) · [새 게임] [이 게임 한 번 더] [결과 공유] [취소] · 자동 저장 삭제",
              bpo["won"] and bpo["overlay"] and "크로스 섬 완성!" in bpo["text"] and "실수" in bpo["text"] and bpo["btns"][:2] == ["새 게임", "이 게임 한 번 더"] and "결과 공유" in bpo["btns"] and bpo["btns"][-1] == "취소" and bpo["save"] is None, str(bpo["btns"]))
        page.screenshot(path=str(PROJECT / "preview-live-kakuro-win.png"))
        page.locator("#overlay button", has_text="취소").click(); page.wait_for_timeout(320)
        bpc = page.evaluate("() => ({ ov: !document.getElementById('overlay').hidden, banner: !!document.getElementById('endBanner') && !document.getElementById('endBanner').hidden, won: window.__mdTest.state().won })")
        check("라이브 크로스 섬", "모달 ‘취소’ → 팝업·배너 닫힘 · 끝난 판 유지", (not bpc["ov"]) and (not bpc["banner"]) and bpc["won"], str(bpc))
        page.evaluate("() => MD.showEndBanner()"); page.wait_for_timeout(240)
        bpban = page.evaluate("() => { const e = document.getElementById('endBanner'); return e ? { hidden: e.hidden, btns: Array.from(e.querySelectorAll('.eb-actions button')).filter(b => !b.hidden).map(b => b.textContent.trim()) } : null; }")
        check("라이브 크로스 섬", "종료 배너 3버튼 [새 게임] [이 게임 한 번 더] [취소]", bool(bpban) and not bpban["hidden"] and bpban["btns"] == ["새 게임", "이 게임 한 번 더", "취소"], str(bpban))
        page.locator("#btn-end-replay").click(); page.wait_for_timeout(340)
        check("라이브 크로스 섬", "‘이 게임 한 번 더’ → 같은 판을 빈 격자부터 다시",
              page.evaluate("() => !window.__mdTest.state().won && window.__mdTest.state().moves === 0 && window.__mdTest.state().grid.filter(x => x).length === 0"))

        # ---- 라이브 게임 페이지 전적 블록 (12종) ----
        gs_bad = []
        for gid in ["freecell", "klondike", "spider", "pyramid", "sudoku", "minesweeper", "mahjong", "shisensho", "gomoku", "kakuro", "nonogram", "memory"]:
            page.goto(LIVE + gid + ".html?test=1", wait_until="load"); page.wait_for_timeout(450)
            info = page.evaluate("""() => { const box = document.getElementById('gameStats'); if (!box) return {exists: false};
              const br = box.getBoundingClientRect(); const sm = document.getElementById('status-msg').getBoundingClientRect(); const gf = document.getElementById('guideFaq').getBoundingClientRect();
              return {exists: br.height > 40, inPlay: document.getElementById('panel-play').contains(box), afterStatus: br.top >= sm.bottom - 1, beforeGuide: br.bottom <= gf.top + 1,
                      sw: document.documentElement.scrollWidth, clipped: Array.from(box.querySelectorAll('span')).filter(e => e.scrollWidth > e.clientWidth + 1).length,
                      rows: Array.from(box.querySelectorAll('[data-gs-row]:not(.gs-row-head)')).length}; }""")
            if not (info.get("exists") and info["inPlay"] and info["afterStatus"] and info["beforeGuide"] and info["sw"] <= 1441 and info["clipped"] == 0 and info["rows"] >= 2):
                gs_bad.append((gid, info))
        check("라이브 게임 전적", "12종 게임 페이지: 게임판(#status-msg) 아래·규칙/FAQ 위 전적 블록 · 가로 넘침 0 · 잘림 0", not gs_bad, str(gs_bad[:2]))
        page.goto(LIVE + "freecell.html?test=1", wait_until="load"); page.wait_for_timeout(450)
        # 20261225c · 오늘의 도전을 이미 깼으면 일반 진입은 새 무작위 판 → 명시적 '오늘의 도전' 버튼으로 오늘의 판을 연 뒤 승리
        page.evaluate("() => document.getElementById('btn-daily').click()"); page.wait_for_timeout(260)
        before_cell = page.evaluate("() => document.querySelector('#gameStats [data-gs-cell=\"daily:today\"]').textContent.trim()")
        before_today_total = page.evaluate("() => document.querySelector('#gameStats [data-gs-total]').textContent.trim()")
        page.evaluate("() => window.__mdTest.win()"); page.wait_for_timeout(320)
        gs_after = page.evaluate("""() => ({cell: document.querySelector('#gameStats [data-gs-cell="daily:today"]').textContent.trim(),
          total: document.querySelector('#gameStats [data-gs-total]').textContent.trim(), sw: document.documentElement.scrollWidth}) """)
        n_before = int(before_cell.replace("승", "").split()[0])
        n_tot_before = int(before_today_total.replace("오늘 ", "").split("승")[0])
        check("라이브 게임 전적", "승리 직후 새로고침 없이 즉시 갱신(프리셀 오늘의 도전 +1승 · 합계 +1승)",
              gs_after["cell"] == f"{n_before + 1}승" and gs_after["total"].startswith(f"오늘 {n_tot_before + 1}승") and gs_after["sw"] <= 1441,
              f"{before_cell} -> {gs_after}")
        page.locator(".theme-switch-btn[data-theme-value='dark']").click(); page.wait_for_timeout(220)
        gdk = page.evaluate("""() => ({theme: document.documentElement.dataset.theme, body: getComputedStyle(document.body).backgroundColor,
          card: getComputedStyle(document.getElementById('gameStats')).backgroundColor, sw: document.documentElement.scrollWidth,
          clipped: Array.from(document.querySelectorAll('#gameStats span')).filter(e => e.scrollWidth > e.clientWidth + 1).length}) """)
        check("라이브 게임 전적", "다크 모드: 전적 카드 반전 · 가로 넘침 0 · 잘림 0",
              gdk["theme"] == "dark" and gdk["body"] == "rgb(11, 18, 32)" and gdk["card"] == "rgb(19, 28, 46)" and gdk["sw"] <= 1441 and gdk["clipped"] == 0, str(gdk))
        page.locator("#gameStats").scroll_into_view_if_needed(); page.wait_for_timeout(180)
        page.screenshot(path=str(PROJECT / "preview-live-game-stats-dark.png"))
        page.locator(".theme-switch-btn[data-theme-value='light']").click(); page.wait_for_timeout(150)

        # ---- 라이브 1단계: 4색 카드 · 기록 백업·복원 · 지난 도전 달력 · 카드 보드 고정 높이 ----
        resp = page.goto(LIVE + "freecell.html?test=1", wait_until="load"); page.wait_for_timeout(600)
        page.locator("#btn-settings").click(); page.wait_for_timeout(150)
        fc4 = page.evaluate("""() => { const b = document.getElementById('opt-fourcolor'); return { exists: !!b, pressed: b && b.getAttribute('aria-pressed'), row: b ? getComputedStyle(b.closest('.sp-row')).display : null }; }""")
        page.locator("#opt-fourcolor").click(); page.wait_for_timeout(200)
        c4 = page.evaluate("""() => ({ four: document.documentElement.dataset.fourcolor, d: getComputedStyle(document.querySelector('.playing-card.suit-d')).color, c: getComputedStyle(document.querySelector('.playing-card.suit-c')).color, h: getComputedStyle(document.querySelector('.playing-card.suit-h')).color, store: localStorage.getItem('md:fourcolor') })""")
        page.keyboard.press("Escape"); page.wait_for_timeout(100)
        check("라이브 1단계", "4색 카드 토글(화면·테마) → ♦ 파랑(#1d4ed8)·♣ 초록(#15803d) 적용·저장",
              fc4["exists"] and fc4["pressed"] == "false" and fc4["row"] != "none" and c4["four"] == "on" and c4["d"] == "rgb(29, 78, 216)"
              and c4["c"] == "rgb(21, 128, 61)" and c4["h"] == "rgb(200, 30, 58)" and c4["store"] == "true", str(c4))
        c4b = page.evaluate("""() => { const dPip = document.querySelector('.playing-card.suit-d.rank-pip .pip path');
          const dCourt = document.querySelector('.playing-card.suit-d.rank-court .cv-frame');
          const dGold = document.querySelector('.playing-card.suit-d.rank-court .cv-gold');
          const cPip = document.querySelector('.playing-card.suit-c.rank-pip .pip path');
          const cCourt = document.querySelector('.playing-card.suit-c.rank-court .cv-frame');
          return { dPip: dPip ? getComputedStyle(dPip).fill : null, dCourt: dCourt ? getComputedStyle(dCourt).stroke : null, dGold: dGold ? getComputedStyle(dGold).fill : null,
                   cPip: cPip ? getComputedStyle(cPip).fill : null, cCourt: cCourt ? getComputedStyle(cCourt).stroke : null }; }""")
        check("라이브 실제 카드", "4색 ON: ♦ 핍·♦ 코트 프레임·장식 파랑(#1d4ed8) · ♣ 핍·♣ 코트 프레임 초록(#15803d) 연동",
              c4b["dPip"] == "rgb(29, 78, 216)" and c4b["dCourt"] == "rgb(29, 78, 216)" and c4b["dGold"] == "rgb(29, 78, 216)" and c4b["cPip"] == "rgb(21, 128, 61)" and c4b["cCourt"] == "rgb(21, 128, 61)", str(c4b))
        page.screenshot(path=str(PROJECT / "preview-live-fourcolor-freecell.png"))
        page.locator("#btn-settings").click(); page.wait_for_timeout(150)
        page.locator("#opt-fourcolor").click(); page.wait_for_timeout(150)
        page.keyboard.press("Escape"); page.wait_for_timeout(80)
        # 카드 보드 고정 높이 — 데스크톱 1440×900: 13장·16장에서도 판 높이 그대로 · 간격만 점진적 축소
        for gid, ko in (("freecell", "프리셀"), ("klondike", "클론다이크"), ("spider", "스파이더")):
            if gid != "freecell":
                page.goto(LIVE + gid + ".html?test=1", wait_until="load"); page.wait_for_timeout(550)
            b0 = page.evaluate(BOARD_FIXED_JS)
            stack_col(page, gid, 13); b13 = page.evaluate(BOARD_FIXED_JS)
            stack_col(page, gid, 16); b16 = page.evaluate(BOARD_FIXED_JS)
            check("라이브 1단계", f"{ko}(라이브 데스크톱 1440): 판 높이 고정({b0['h']}px) · 13·16장에서도 높이 그대로 · 마지막 카드 판 안 · 간격 점진 축소",
                  b0["h"] >= 480 and b0["bottom"] <= 900 and b13["h"] == b0["h"] == b16["h"] and b13["lastBottom"] <= b13["bottom"]
                  and b16["lastBottom"] <= b16["bottom"] and b16["gap"] < b13["gap"] and b16["gap"] >= 6 and b16["sw"] <= 1441,
                  f"h={b0['h']}/{b13['h']}/{b16['h']} gap13={b13['gap']} gap16={b16['gap']} last={b16['lastBottom']}/{b16['bottom']}")
        page.screenshot(path=str(PROJECT / "preview-live-fixed-board-desktop.png"))
        # 열별 독립 간격 압축 — 한 열만 18장 눌러도 그 열만 줄고 다른 7열은 기본 간격 유지
        page.goto(LIVE + "freecell.html?test=1", wait_until="load"); page.wait_for_timeout(550)
        page.evaluate("""() => { const C = (r, s) => ({ r: r, s: s }); const tab = [[], [], [], [], [], [], [], []];
          for (let k = 0; k < 18; k++) tab[0].push(C(13 - (k % 13), k % 4));
          for (let c = 1; c < 8; c++) { tab[c].push(C(13, 0)); tab[c].push(C(12, 1)); }
          window.__mdTest.setState({ free: [null, null, null, null], found: [0, 0, 0, 0], tab: tab }); }""")
        page.wait_for_timeout(450)
        lg = page.evaluate("""() => { const cols = Array.from(document.querySelectorAll('#tabRow .col'));
          const gaps = cols.map(c => { const cs = c.querySelectorAll('.playing-card'); return cs.length < 2 ? null : Math.round((cs[1].getBoundingClientRect().top - cs[0].getBoundingClientRect().top) * 10) / 10; });
          return { long: gaps[0], others: gaps.slice(1) }; }""")
        check("라이브 실제 카드", "열별 독립 간격 압축: 한 열만 18장 눌러도 그 열만 줄고(22px) 다른 7열은 기본 간격(48px) 유지",
              lg["long"] is not None and all(o is not None and o > lg["long"] + 5 for o in lg["others"]) and len(set(lg["others"])) == 1, str(lg))
        # 게임 화면: 설정 안 ‘기록 백업·복원’ 모달 · 툴바 ‘지난 도전’ 달력 (홈 내 전적 박스는 제거됨)
        page.goto(LIVE + "freecell.html", wait_until="load"); page.wait_for_timeout(520)
        page.locator("#btn-settings").click(); page.wait_for_timeout(160)
        hbtn = page.evaluate("""() => { const b = document.getElementById('btn-backup'); const pop = document.getElementById('settingsPop'); const pr = pop.getBoundingClientRect(); const br = b ? b.getBoundingClientRect() : null;
          return { backup: !!br && br.width > 0 && br.height > 0, inPop: !!br && br.left >= pr.left - 1 && br.right <= pr.right + 1, popVis: !pop.hidden, cal: !!document.getElementById('btn-cal'),
                   homeStats: document.querySelectorAll('#stats, #statsDetails, .stat-card, #stats-summary').length, docH: document.documentElement.scrollHeight }; }""")
        check("라이브 1단계", "게임 화면 ‘화면·테마’ 설정 안 ‘기록 백업·복원’ 버튼(팝오버 안) · 툴바 ‘지난 도전’(#btn-cal) · 홈에는 내 전적 박스 없음",
              hbtn["backup"] and hbtn["inPop"] and hbtn["popVis"] and hbtn["cal"] and hbtn["homeStats"] == 0, str(hbtn))
        page.locator("#btn-backup").click(); page.wait_for_timeout(220)
        bk = page.evaluate("""() => { const m = document.getElementById('backupModal'); const code = document.getElementById('backupOut').value; const rt = MD.parseBackupCode(code);
          return { shown: !m.hidden, fmt: /^MD1\.[A-Za-z0-9_-]+\.[0-9a-z]+$/.test(code), len: code.length, roundtrip: !!rt.ok, desc: m.querySelector('.md-modal-desc').textContent }; }""")
        check("라이브 1단계", "게임 화면 ‘기록 백업·복원’ 모달: MD1 코드 생성·형식·자체 검증 통과 · '서버로 전송되지 않음' 안내",
              bk["shown"] and bk["fmt"] and bk["roundtrip"] and 60 < bk["len"] < 8000 and "서버로 전송되지 않" in bk["desc"], f"len={bk['len']}")
        page.screenshot(path=str(PROJECT / "preview-live-backup-modal.png"))
        page.locator("#backupClose").click(); page.wait_for_timeout(120)
        page.locator("#btn-cal").click(); page.wait_for_timeout(220)
        cl = page.evaluate("""() => { const m = document.getElementById('dailyCalModal'); const tk = MD.dateKey(); const cell = document.querySelector('.cal-cell[data-cal-date="' + tk + '"]');
          return { shown: !m.hidden, chips: document.querySelectorAll('#calGames .cal-game-chip').length, today: !!cell, month: document.getElementById('calMonthLabel').textContent }; }""")
        check("라이브 1단계", "게임 화면 ‘지난 도전’ 달력 모달: 게임 칩 12개(지뢰찾기 추가) · 이번 달 · 오늘 날짜 칸 표시", cl["shown"] and cl["chips"] == 12 and cl["today"], str(cl))
        page.screenshot(path=str(PROJECT / "preview-live-calendar-modal.png"))
        page.locator("#calClose").click(); page.wait_for_timeout(100)

        # ---- 라이브 신규: 오늘의 3분 한 수 · 인터랙티브 공략 ----
        resp = page.goto(LIVE + "daily-puzzle.html?test=1", wait_until="load"); page.wait_for_timeout(700)
        dp0 = page.evaluate("""() => { const t = window.__dpTest; if (!t) return null; const s = t.sudoku(); const g = t.gomoku(); const ded = t.deduce();
            return { date: t.date(), target: s && s.target, digit: s && s.digit, kind: s && s.kind, clues: s && s.clues, dedN: ded.length, dedI: ded[0] && ded[0].i,
                     go: g ? { r: g.target.r, c: g.target.c, type: g.type, fb: g.feedback } : null, cells: document.querySelectorAll('#dpSudokuBoard .dp-s-cell').length,
                     tabs: document.querySelectorAll('.dp-tab').length, share: t.shareUrl() }; }""")
        check("라이브 3분 한 수", "오늘의 3분 한 수 페이지: 스도쿠 81칸 · 탭 3개(스도쿠·오목·사천성) · 즉시 확정 가능 칸 정확히 1개(결정적 한 칸) · 오목 결정적 한 수 문제",
              resp.status == 200 and dp0 and dp0["cells"] == 81 and dp0["tabs"] == 3 and dp0["dedN"] == 1 and dp0["dedI"] == dp0["target"]
              and dp0["kind"] in ("naked", "hidden") and dp0["go"] and dp0["go"]["type"] in ("block_open3", "block4", "make_four", "win_five", "vcf2", "vcf3"), str({k: (dp0 or {}).get(k) for k in ("date", "kind", "dedN", "clues")}))
        page.evaluate("(t) => document.querySelector('#dpSudokuBoard .dp-s-cell[data-i=\"' + t + '\"]').click()", dp0["target"]); page.wait_for_timeout(300)
        dres = page.evaluate("""() => ({ ok: !document.getElementById('dpSudokuResult').hidden, res: document.getElementById('dpSudokuResult').textContent,
            rec: JSON.parse(localStorage.getItem('md:daily3') || '{}'), chip: Array.from(document.querySelectorAll('#dpRecord .dp-rec-chip')).map(e => e.textContent.trim() + (e.classList.contains('done') ? ' ✓' : '')).join(' | ') })""")
        want = "‘단독 후보’를 발견했습니다!" if dp0["kind"] == "naked" else "‘숨은 단독 후보’를 발견했습니다!"
        check("라이브 3분 한 수", "스도쿠 정답 → 학습 피드백(발견한 논리) + 완료 기록 저장(localStorage md:daily3)",
              dres["ok"] and want in dres["res"] and dp0["date"] in dres["rec"] and dres["rec"][dp0["date"]].get("sudoku", {}).get("done") and "스도쿠 ✓" in dres["chip"], dres["res"][:70])
        page.screenshot(path=str(PROJECT / "preview-live-daily-sudoku.png"))
        dmod = page.evaluate("""() => ({ open: window.__dpTest.doneOpen(), shown: !document.getElementById('dpDoneModal').hidden, title: document.getElementById('dpDoneTitle').textContent, sum: document.getElementById('dpDoneSummary').textContent,
            badge: document.getElementById('dpDoneBadge').textContent, meta: document.getElementById('dpDoneMeta').textContent, share: window.__dpTest.shareText() })""")
        check("라이브 3분 한 수", "스도쿠 정답 → 완료 모달(‘오늘의 3분 한 수 완료!’ · ‘스도쿠 · 결정적 한 칸’ · 핵심 풀이 1줄 요약 · 공유 문구에 요약·링크)",
              dmod["open"] and dmod["shown"] and dmod["title"] == "오늘의 3분 한 수 완료!" and dmod["badge"] == "스도쿠 · 결정적 한 칸" and bool(dmod["sum"]) and "\n" not in dmod["sum"]
              and "시도" in dmod["meta"] and "daily-puzzle.html?" in dmod["share"] and dmod["sum"] in dmod["share"] and "gen=1" in dmod["share"], str(dmod)[:240])
        page.locator("#dpDoneClose").click(); page.wait_for_timeout(280)
        page.locator("#dpTabGomoku").click(); page.wait_for_timeout(200)
        page.evaluate("(g) => document.querySelector('#dpGoBoard .dp-go-pt[data-r=\"' + g.r + '\"][data-c=\"' + g.c + '\"]').click()", dp0["go"]); page.wait_for_timeout(300)
        gres = page.evaluate("""() => ({ ok: !document.getElementById('dpGomokuResult').hidden, res: document.getElementById('dpGomokuResult').textContent,
            rec: JSON.parse(localStorage.getItem('md:daily3') || '{}'), win: !!document.querySelector('#dpGoBoard .dp-go-pt.win') })""")
        check("라이브 3분 한 수", "오목 정답 → 유형 피드백(예: ‘열린 3 막기’) + 정답 칸 표시 + 완료 기록",
              page.locator("#dpGoBoard .dp-go-pt").count() == 225 and gres["ok"] and dp0["go"]["fb"] in gres["res"] and gres["win"]
              and dp0["date"] in gres["rec"] and gres["rec"][dp0["date"]].get("gomoku", {}).get("done"), gres["res"][:70])
        check("라이브 3분 한 수", "문제 공유 URL: daily-puzzle.html?date=YYYY-MM-DD&gen=1", ("daily-puzzle.html?" in dp0["share"] and ("date=" + dp0["date"]) in dp0["share"] and "gen=1" in dp0["share"]), dp0["share"])
        gmod = page.evaluate("""() => ({ open: window.__dpTest.doneOpen(), badge: document.getElementById('dpDoneBadge').textContent, sum: document.getElementById('dpDoneSummary').textContent, other: document.getElementById('dpDoneOther').textContent })""")
        check("라이브 3분 한 수", "오목 정답 → 완료 모달(‘오목 · 결정적 한 수’ · 핵심 풀이 1줄 요약 · [스도쿠 문제 풀기])",
              gmod["open"] and gmod["badge"] == "오목 · 결정적 한 수" and gmod["sum"].startswith("흑 ") and gmod["other"] == "사천성 문제 풀기", str(gmod)[:200])
        page.screenshot(path=str(PROJECT / "preview-live-daily-gomoku.png"))
        page.locator("#dpDoneClose").click(); page.wait_for_timeout(260)

        # ---- 라이브 20261226d: 오늘의 3분 한 수 확장(사천성 · 오목 필승 2·3수 VCF) ----
        page.locator("#dpTabShisensho").click(); page.wait_for_timeout(240)
        ss0 = page.evaluate("""() => { const t = window.__dpTest; const ss = t.shisensho(); const pr = t.ssFindPair(); const st = t.ssState();
            return { pairs: ss && ss.pairs, present: ss ? ss.present.filter(Boolean).length : -1, kinds: ss ? Array.from(new Set(ss.tileKind.filter(Boolean))).length : -1,
                     tiles: document.querySelectorAll('#dpSsBoard .dp-ss-tile').length, svgs: document.querySelectorAll('#dpSsBoard .dp-ss-tile svg').length, pair: pr, left: st.left,
                     panel: !document.getElementById('dpPanelShisensho').hidden, tab: document.getElementById('dpTabShisensho').getAttribute('aria-selected'),
                     tabs: document.querySelectorAll('.dp-tab').length }; }""")
        check("라이브 3분 한 수", "사천성 탭(3번째): 24칸(10쌍 20패 + 빈칸 4) · 자체 SVG 패 20 · 이을 수 있는 쌍과 이유 존재 · 남은 짝 10",
              ss0["tabs"] == 3 and ss0["panel"] and ss0["tab"] == "true" and ss0["pairs"] == 10 and ss0["present"] == 20 and ss0["kinds"] == 10 and ss0["tiles"] == 24 and ss0["svgs"] == 20
              and ss0["pair"] and ss0["pair"]["turns"] in (0, 1, 2) and "이어" in ss0["pair"]["reason"] and ss0["left"] == 10, str(ss0)[:220])
        page.locator("#dpSsHint").click(); page.wait_for_timeout(240)
        ssh = page.evaluate("() => ({ hl: document.querySelectorAll('#dpSsBoard .dp-ss-tile.hint').length, st: window.__dpTest.ssState(), msg: document.getElementById('dpSsMsg').textContent, pair: window.__dpTest.ssFindPair() })")
        page.locator(f"#dpSsBoard .dp-ss-tile[data-i='{ssh['pair']['a']}']").click(); page.wait_for_timeout(120)
        page.locator(f"#dpSsBoard .dp-ss-tile[data-i='{ssh['pair']['b']}']").click(); page.wait_for_timeout(220)
        ssr = page.evaluate("() => ({ st: window.__dpTest.ssState(), msg: document.getElementById('dpSsMsg').textContent, left: document.getElementById('dpSsLeft').textContent, gone: document.querySelectorAll('#dpSsBoard .dp-ss-tile.gone').length })")
        check("라이브 3분 한 수", "사천성 ‘힌트와 이유’ → 두 패 반짝임+이유 · 같은 패 두 장 클릭 → 제거(남은 짝 9) + 왜 이 길로 이어지는지 한국어 설명 · 힌트는 시도 횟수와 분리",
              ssh["hl"] == 2 and ssh["st"]["hints"] == 1 and "힌트" in ssh["msg"] and "이어" in ssh["msg"] and ssr["st"]["left"] == 9 and ssr["left"] == "9" and ssr["gone"] == 6
              and "지웠어요" in ssr["msg"] and "이어" in ssr["msg"] and ssr["st"]["tries"] == 1 and sum(ssr["st"]["turns"].values()) == 1, str(ssr)[:220])
        page.screenshot(path=str(PROJECT / "preview-live-daily-shisensho.png"))
        page.evaluate("() => window.__dpTest.ssSolve()"); page.wait_for_timeout(500)
        ssf = page.evaluate("""() => { const st = window.__dpTest.ssState(); const rec = JSON.parse(localStorage.getItem('md:daily3') || '{}'); const dk = window.__dpTest.date();
            return { done: st.done, left: st.left, rec: (rec[dk] || {}).shisensho || null, modal: window.__dpTest.doneOpen(), badge: document.getElementById('dpDoneBadge').textContent,
                     sum: document.getElementById('dpDoneSummary').textContent, meta: document.getElementById('dpDoneMeta').textContent, other: document.getElementById('dpDoneOther').textContent, share: window.__dpTest.shareText(),
                     chip: Array.from(document.querySelectorAll('#dpRecord .dp-rec-chip')).map(e => e.textContent.trim() + (e.classList.contains('done') ? '*' : '')) }; }""")
        check("라이브 3분 한 수", "사천성 10쌍 완성 → 완료 모달(배지 ‘사천성 · 빠른 3분 짝 맞추기’ · 10쌍·꺾임 분포 요약 · 시도·힌트 · [스도쿠 문제 풀기]) · 기록 md:daily3[date].shisensho 저장 · 공유 문구",
              ssf["done"] and ssf["left"] == 0 and ssf["rec"] and ssf["rec"].get("done") and sum(ssf["rec"].get("turns", {}).values()) == 10 and ssf["modal"] and ssf["badge"] == "사천성 · 빠른 3분 짝 맞추기"
              and "10쌍" in ssf["sum"] and "한 번 꺾임" in ssf["sum"] and "시도" in ssf["meta"] and "힌트 1회" in ssf["meta"] and ssf["other"] == "스도쿠 문제 풀기"
              and "사천성 · 빠른 3분 짝 맞추기" in ssf["share"] and ssf["sum"] in ssf["share"] and "daily-puzzle.html?" in ssf["share"]
              and any(x.startswith("사천성") and x.endswith("*") for x in ssf["chip"]), str(ssf)[:260])
        page.screenshot(path=str(PROJECT / "preview-live-daily-shisensho-done.png"))
        page.locator("#dpDoneClose").click(); page.wait_for_timeout(220)
        # 오목 필승 2·3수(VCF) — 지난 날짜 문제(12-26: 3수 · 12-25: 2수)로 확인
        for _dk, _tp, _dep, _seqn in (("2026-12-26", "vcf3", 3, 5), ("2026-12-25", "vcf2", 2, 3)):
            resp = page.goto(LIVE + "daily-puzzle.html?test=1&date=" + _dk, wait_until="load"); page.wait_for_timeout(800)
            vg = page.evaluate("""() => { const g = window.__dpTest.gomoku(); const v = window.__dpTest.vcfCheck(); return { type: g.type, typeName: g.typeName, depth: g.depth, seqLen: g.seq ? g.seq.length : 0,
                target: g.target, atTarget: g.grid[g.target.r * 15 + g.target.c], fb: g.feedback, explain: g.explain, check: v }; }""")
            page.locator("#dpTabGomoku").click(); page.wait_for_timeout(200)
            page.locator(f"#dpGoBoard .dp-go-pt[data-r='{vg['target']['r']}'][data-c='{vg['target']['c']}']").click(); page.wait_for_timeout(560)
            vr = page.evaluate("() => ({ res: document.getElementById('dpGomokuResult').textContent, sum: document.getElementById('dpDoneSummary').textContent, win: document.querySelectorAll('#dpGoBoard .dp-go-pt.win').length, pv: document.querySelectorAll('#dpGoBoard .dp-go-pt.pv').length, modal: window.__dpTest.doneOpen() })")
            check("라이브 3분 한 수", f"오목 {_dk} = ‘{vg['typeName']}’({_tp}) 문제: 수순 {_seqn}수 · 엔진 재검증으로 이기는 첫 수 유일(1개)·더 짧은 필승 수 0 · 클릭 시 이유+예상 진행(→)과 진행 돌 표시 · 완료 모달",
                  resp.status == 200 and vg["type"] == _tp and vg["depth"] == _dep and vg["seqLen"] == _seqn and vg["atTarget"] == 0 and vg["check"] and vg["check"]["n"] == 1
                  and vg["check"]["move"] == vg["check"]["target"] and vg["check"]["depth"] == _dep and vg["check"]["fewer"] == 0 and vg["check"]["whiteFive"] == 0 and vg["check"]["blackFive"] == 0
                  and "필승" in vg["explain"] and "예상 진행" in vg["explain"] and "필승" in vr["res"] and "예상 진행" in vr["res"] and "→" in vr["res"] and vr["win"] == 2
                  and vr["pv"] == _seqn - 2 and vr["modal"] and "필승" in vr["sum"], str({"t": vg["type"], "chk": vg["check"], "res": vr["res"][:60]})[:240])
            page.keyboard.press("Escape"); page.wait_for_timeout(180)
        page.screenshot(path=str(PROJECT / "preview-live-daily-gomoku-vcf.png"))

        # ---- 라이브 20261226d: 지뢰찾기 오늘의 도전(날짜 시드·완료 기록·모바일 스크롤 안내) ----
        resp = page.goto(LIVE + "minesweeper.html?test=1", wait_until="load"); page.wait_for_timeout(600)
        md1 = page.evaluate("""() => { const s = window.__mdTest.state(); const regen = window.__mdTest.dailyPlacementFor(); const v = window.__mdTest.verifyNoGuess(); let ripple = 0;
            for (let dr = -1; dr <= 1; dr++) for (let dc = -1; dc <= 1; dc++) if (s.cells[(6 + dr) * 9 + (4 + dc)].mine) ripple++;
            return { daily: s.daily, key: s.dailyKey, today: MD.dateKey(), seed: s.seed, expect: MD.dailyNumber('minesweeper'), mode: s.mode, started: s.started, center: s.cells[40].revealed, centerAdj: s.cells[40].adj,
              ripple: ripple, revealed: s.revealedCount, hex: window.__mdTest.boardHex(), regen: regen.hex, solved: !!(v && v.solved), lvl: document.getElementById('stat-level').textContent, msg: document.getElementById('status-msg').textContent,
              pressed: document.getElementById('btn-daily').getAttribute('aria-pressed') }; }""")
        check("라이브 지뢰찾기", "기본 진입 = 오늘의 도전: 날짜 시드·초급 9×9·가운데 자동 공개+주변 안전·무추측 판·날짜 시드 재계산과 같은 배치 · ‘오늘의 도전’ 표시·버튼",
              resp.status == 200 and md1["daily"] and md1["key"] == md1["today"] and md1["seed"] == md1["expect"] and md1["mode"] == "beginner" and md1["started"] and md1["center"] and md1["centerAdj"] == 0
              and md1["ripple"] == 0 and md1["revealed"] >= 9 and md1["hex"] == md1["regen"] and md1["solved"] and "오늘의 도전" in md1["lvl"] and "오늘의 도전" in md1["msg"] and md1["pressed"] == "true", str(md1)[:220])
        page.screenshot(path=str(PROJECT / "preview-live-minesweeper-daily.png"))
        page.evaluate("() => window.__mdTest.win()"); page.wait_for_timeout(1700)
        mw = page.evaluate("""() => { const st = MD.getStats(); const badges = MD.getBadges ? MD.getBadges() : JSON.parse(localStorage.getItem('md:badges') || '{}'); const streak = MD.get('streak', {}); const tk = MD.dateKey();
            return { day: (st.daily || {})[tk] || {}, bm: (st.byMode.minesweeper || {}).daily || {}, done: MD.isDailyDone('minesweeper'), badge: !!badges['daily-first'], streak: (streak.days || {})[tk] || null,
              btns: Array.from(document.querySelectorAll('#overlay button')).map(b => b.textContent.trim()), ov: document.getElementById('overlay').textContent.slice(0, 120) }; }""")
        check("라이브 지뢰찾기", "오늘의 도전 클리어 → 완료 기록(daily[today].minesweeper='win' · byMode.daily 승리) · 배지 ‘daily-first’ · 연속 기록 · 모달 [새 게임][이 게임 한 번 더][결과 공유][취소]",
              mw["day"].get("minesweeper") == "win" and mw["bm"].get("wins", 0) >= 1 and mw["done"] and mw["badge"] and mw["streak"] in ("daily", "both") and "결과 공유" in mw["btns"] and "클리어!" in mw["ov"], str(mw)[:220])
        page.keyboard.press("Escape"); page.wait_for_timeout(200)
        page.goto(LIVE + "minesweeper.html?test=1", wait_until="load"); page.wait_for_timeout(560)
        mr = page.evaluate("() => { const s = window.__mdTest.state(); return { daily: s.daily, seed: s.seed, revealed: s.revealedCount, toast: document.getElementById('toast').textContent, expect: MD.dailyNumber('minesweeper') }; }")
        check("라이브 지뢰찾기", "이미 깬 뒤 기본 재진입 → 같은 판 반복 없이 새 무작위 판 + ‘오늘의 도전을 이미 깼어요’ 안내 · ‘오늘의 도전’ 버튼으로는 같은 판 다시 열기",
              (not mr["daily"]) and mr["seed"] != mr["expect"] and mr["revealed"] == 0 and "이미 깼어요" in mr["toast"], str(mr)[:200])

        # ---- 라이브 20261226d: 노노그램 데일리 복원 · 기억력 접근성 · 데일리 90일분 ----
        page.goto(LIVE + "nonogram.html?test=1", wait_until="load"); page.wait_for_timeout(520)
        page.locator("#btn-daily").click(); page.wait_for_timeout(340)
        ng0 = page.evaluate("() => { const s = window.__mdTest.state(); const pz = window.__mdTest.puzzle(); return { daily: s.daily, key: s.dailyKey, today: MD.dateKey(), idx: s.puzzleIdx, exp: window.__mdTest.dailyIdx(MD.dateKey()), sol: pz.sol, mode: document.getElementById('stat-mode').textContent }; }")
        _fi = next(i for i, v in enumerate(ng0["sol"]) if v == 1)
        page.locator(f"#ngGrid .ng-cell[data-i='{_fi}']").click(); page.wait_for_timeout(300)
        page.reload(wait_until="load"); page.wait_for_timeout(560)
        ng1 = page.evaluate("""(i) => { const s = window.__mdTest.state(); return { daily: s.daily, key: s.dailyKey, idx: s.puzzleIdx, cell: s.cells[i], mode: document.getElementById('stat-mode').textContent, toast: document.getElementById('toast').textContent, msg: document.getElementById('status-msg').textContent }; }""", _fi)
        check("라이브 20261226d 수정", "노노그램 오늘의 퍼즐 → 한 칸 칠하기 → 새로고침: 데일리 모드·날짜·도안 유지(‘오늘의 퍼즐 · 10×10’ · 칠한 칸 유지 · 이어서 안내)",
              ng0["daily"] and ng0["key"] == ng0["today"] and ng0["idx"] == ng0["exp"] and "오늘의 퍼즐" in ng0["mode"] and ng1["daily"] and ng1["key"] == ng0["today"] and ng1["idx"] == ng0["exp"] and ng1["cell"] == 1
              and "오늘의 퍼즐" in ng1["mode"] and "이어" in (ng1["toast"] + ng1["msg"]), str(ng1)[:220])
        page.evaluate("() => window.__mdTest.win()"); page.wait_for_timeout(1900)
        ng2 = page.evaluate("""() => { const st = MD.getStats(); const tk = MD.dateKey(); const badges = MD.getBadges ? MD.getBadges() : JSON.parse(localStorage.getItem('md:badges') || '{}'); const streak = MD.get('streak', {});
            return { day: (st.daily || {})[tk] || {}, done: MD.isDailyDone('nonogram'), badge: !!badges['daily-first'], streak: (streak.days || {})[tk] || null, save: MD.get('nonogram:save', null) }; }""")
        check("라이브 20261226d 수정", "노노그램 오늘의 퍼즐 완성 → 오늘의 도전 완료 기록(daily[today].nonogram='win') · 배지 ‘daily-first’ · 연속 기록 · 자동 저장 정리",
              ng2["day"].get("nonogram") == "win" and ng2["done"] and ng2["badge"] and ng2["streak"] in ("daily", "both") and ng2["save"] is None, str(ng2)[:200])
        page.keyboard.press("Escape"); page.wait_for_timeout(200)
        page.goto(LIVE + "memory.html?test=1", wait_until="load"); page.wait_for_timeout(560)
        snap0 = page.locator("#memBoard").aria_snapshot()
        _sl = [ln.strip() for ln in snap0.splitlines() if ln.strip()]
        _closed = [ln for ln in _sl if ln.startswith("- button")]
        _leak = [ln for ln in _sl if any(k in ln for k in ("스페이드", "하트", "다이아", "클럽", "♠", "♥", "♦", "♣"))]
        _m0 = page.evaluate("() => { const c = Array.from(document.querySelectorAll('#memBoard .mem-card')); return { n: c.length, fh: c.every(x => x.querySelector('.mem-front').getAttribute('aria-hidden') === 'true'), lbl: c.every(x => (x.getAttribute('aria-label') || '').includes('뒤집힘')) }; }")
        page.locator("#memBoard .mem-card").first.click(); page.wait_for_timeout(340)
        snap1 = page.locator("#memBoard").aria_snapshot()
        _sl1 = [ln.strip() for ln in snap1.splitlines() if ln.strip()]
        _open1 = [ln for ln in _sl1 if "카드 (열림)" in ln]
        _m1 = page.evaluate("() => { const s = window.__mdTest.state(); const el = document.querySelector('#memBoard .mem-card[data-i=\"' + s.open[0] + '\"]'); return { label: el.getAttribute('aria-label'), name: (function(){ const c = s.cards[s.open[0]]; return MD.SUITS[c.s].name + ' ' + MD.RANK[c.r]; })(), fh: el.querySelector('.mem-front').getAttribute('aria-hidden') }; }")
        check("라이브 20261226d 수정", "기억력 게임: 뒤집힌 카드는 접근성 트리에 ‘N번 칸 카드 (뒤집힘)’만(앞면 무늬·숫자 0 · aria-hidden) · 공개한 카드만 ‘○○ 카드 (열림)’로 읽힘",
              _m0["n"] >= 8 and len(_closed) == _m0["n"] and all("뒤집힘" in x for x in _closed) and not _leak and _m0["fh"] and _m0["lbl"] and len(_open1) == 1
              and _m1["label"] == _m1["name"] + " 카드 (열림)" and _m1["fh"] is None, str({"closed": len(_closed), "leak": _leak[:2], "open": _m1["label"]})[:200])
        page.goto(LIVE + "kakuro.html?test=1", wait_until="load"); page.wait_for_timeout(480)
        page.locator("#btn-daily").click(); page.wait_for_timeout(360)
        kd = page.evaluate("""() => { const out = []; const d = new Date(MD.dateKey() + 'T12:00:00'); for (let i = 0; i < 90; i++) { out.push(window.__mdTest.dailyIdx(MD.dateKey(d))); d.setDate(d.getDate() - 1); } const s = window.__mdTest.state();
            return { set: new Set(out).size, bank: window.MD_KAKURO_BANK ? window.MD_KAKURO_BANK.medium.length : 0, pzId: s.pzId, daily: s.daily, idx: window.__mdTest.dailyIdx(MD.dateKey()) }; }""")
        page.goto(LIVE + "nonogram.html?test=1", wait_until="load"); page.wait_for_timeout(480)
        nd = page.evaluate("""() => { const out = []; const d = new Date(MD.dateKey() + 'T12:00:00'); for (let i = 0; i < 90; i++) { out.push(window.__mdTest.dailyIdx(MD.dateKey(d))); d.setDate(d.getDate() - 1); } return { set: new Set(out).size, counts: window.__mdTest.bankCounts(), gtotal: window.MD.GALLERY_TOTAL }; }""")
        check("라이브 20261226d 수정", "크로스 섬(보통 90문제·오늘 문제 = dailyIdx 일치)·노노그램(보통 90종·도감 106종): 오늘부터 90일 날짜별 문제 모두 다름",
              kd["bank"] == 90 and kd["set"] == 90 and kd["daily"] and kd["pzId"] == ("medium-%02d" % (kd["idx"] + 1)) and nd["set"] == 90 and nd["counts"] == {"easy": 8, "medium": 90, "hard": 8} and nd["gtotal"] == 106,
              str({"k": kd, "n": nd})[:220])

        # 모바일 390: 지뢰찾기 고급 가로 스크롤 안내 · 사천성 보드
        mctx2 = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
        mp2 = mctx2.new_page(); attach(mp2, "live-20261226d-m"); mp2.set_default_timeout(9000)
        mp2.goto(LIVE + "minesweeper.html?test=1", wait_until="load"); mp2.wait_for_timeout(600)
        mp2.locator("#btn-expert").tap(); mp2.wait_for_timeout(460)
        msx = mp2.evaluate("""() => { const h = document.getElementById('msScrollHint'); const r = h.getBoundingClientRect(); const s = window.__mdTest.scrollHint();
            return { shown: !h.hidden && getComputedStyle(h).display !== 'none', text: document.getElementById('msScrollHintText').textContent.trim(), go: document.getElementById('msScrollHintGo').textContent.trim(),
                     badge: getComputedStyle(document.getElementById('msScrollBadge')).display !== 'none', canRight: s.canRight, fade: s.fadeOp, sw: document.documentElement.scrollWidth, cols: document.getElementById('msBoard').dataset.cols, rows: document.getElementById('msBoard').dataset.rows }; }""")
        check("라이브 20261226d 수정", "모바일 390 지뢰찾기 고급(16열×30행): 보드가 넓다는 상단 안내 바(문구+‘더 보기 →’) · 오른쪽 페이드 · ‘밀어서 더 보기’ 배지 표시 · 가로 넘침 0",
              msx["cols"] == "16" and msx["rows"] == "30" and msx["shown"] and "밀어서" in msx["text"] and "더 보기" in msx["go"] and msx["badge"] and msx["canRight"] and (msx["fade"] or 0) > 0.5 and msx["sw"] <= 391, str(msx)[:220])
        mp2.screenshot(path=str(PROJECT / "preview-live-minesweeper-expert-scrollhint-mobile.png"))
        mp2.goto(LIVE + "daily-puzzle.html?test=1", wait_until="load"); mp2.wait_for_timeout(800)
        mp2.locator("#dpTabShisensho").tap(); mp2.wait_for_timeout(280)
        mss = mp2.evaluate("""() => { const b = document.getElementById('dpSsBoard').getBoundingClientRect(); const t = document.querySelector('#dpSsBoard .dp-ss-tile').getBoundingClientRect();
            return { sw: document.documentElement.scrollWidth, br: Math.round(b.right), tw: Math.round(t.width), n: document.querySelectorAll('#dpSsBoard .dp-ss-tile').length }; }""")
        check("라이브 20261226d 수정", "모바일 390 사천성: 보드 6×4 화면 안(가로 넘침 0) · 패 44px 이상 터치 크기 · 24칸",
              mss["sw"] <= 391 and mss["br"] <= 390 and mss["tw"] >= 44 and mss["n"] == 24, str(mss)[:160])
        mp2.screenshot(path=str(PROJECT / "preview-live-daily-shisensho-mobile.png"))
        mctx2.close()

        resp = page.goto(LIVE + "guides.html", wait_until="load"); page.wait_for_timeout(600)
        gd0 = page.evaluate("""() => ({ demos: document.querySelectorAll('.guide-demo').length, fc: !!document.getElementById('gdFcStack'), sd: document.querySelectorAll('#gdSudokuGrid .gd-s-cell').length,
            ss: document.querySelectorAll('#gdShisenshoGrid .gd-ss-tile').length, go: document.querySelectorAll('#gdGomokuGrid .gd-go-pt').length,
            titles: Array.from(document.querySelectorAll('.guide-demo h2')).map(h => h.textContent.trim()) })""")
        check("라이브 공략", "인터랙티브 공략: 4개 질문(프리셀 여러 장·스도쿠 메모·사천성 바깥 연결·오목 3-3) + 데모 보드 4개",
              resp.status == 200 and gd0["demos"] == 4 and gd0["fc"] and gd0["sd"] == 81 and gd0["ss"] == 24 and gd0["go"] == 81
              and any("프리셀" in x for x in gd0["titles"]) and any("스도쿠" in x for x in gd0["titles"]) and any("사천성" in x for x in gd0["titles"]) and any("3-3" in x for x in gd0["titles"]), str(gd0["titles"]))
        page.locator("[data-fc-free='0']").click(); page.locator("[data-fc-free='1']").click(); page.wait_for_timeout(150)
        page.locator("#gdFcStack").click(); page.wait_for_timeout(200)
        gd1 = page.evaluate("() => ({ live: document.getElementById('gdLive-freecell').textContent, moved: document.getElementById('gdFcDst').classList.contains('has-stack') })")
        page.locator('.gd-pad-btn[data-n="5"]').click(); page.locator('.gd-pad-btn[data-n="7"]').click(); page.wait_for_timeout(150)
        gd2 = page.evaluate("() => ({ on: Array.from(document.querySelectorAll('#gdSudokuGrid .gd-s-cell.edit .s-notes span.on')).map(e => e.textContent.trim()).join(',') })")
        page.locator('#gdGomokuGrid .gd-go-pt[data-r="4"][data-c="4"]').click(); page.wait_for_timeout(180)
        gd3 = page.evaluate("() => document.getElementById('gdLive-gomoku').textContent")
        check("라이브 공략", "데모 동작: 프리셀 2칸 비우면 3장 이동 성공 · 스도쿠 메모 후보 5·7 · 오목 3-3 금수 안내",
              gd1["moved"] and "성공" in gd1["live"] and gd2["on"] == "5,7" and "금수" in gd3 and "3-3" in gd3, f"{gd1['live'][:40]} | {gd2['on']} | {gd3[:30]}")
        page.screenshot(path=str(PROJECT / "preview-live-guides.png"))
        sm = page.evaluate("() => fetch('sitemap.xml').then(r => r.text())")
        check("라이브 SEO", "sitemap.xml에 daily-puzzle.html · guides.html 포함 · lastmod 2026-12-27",
              "daily-puzzle.html" in sm and "guides.html" in sm and "2026-12-27" in sm and "2026-12-24" not in sm)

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

        # ---- 라이브 2단계: 지뢰찾기 무추측·확정힌트 / 한 판 되짚기 복기 ----
        resp = page.goto(LIVE + "minesweeper.html?test=1", wait_until="load"); page.wait_for_timeout(650)
        page.locator("#btn-settings").click(); page.wait_for_timeout(160)
        ng0 = page.evaluate("""() => { const b = document.getElementById('opt-noguess'); const row = b ? b.closest('.sp-row') : null;
          return { exists: !!b, pressed: b && b.getAttribute('aria-pressed'), row: row ? getComputedStyle(row).display : null, label: row ? row.querySelector('.sp-label').textContent : '' }; }""")
        page.keyboard.press("Escape"); page.wait_for_timeout(120)
        lms = page.evaluate("""() => { document.querySelector('#msBoard .ms-cell[data-i="40"]').click(); const st = window.__mdTest.state(); const v = window.__mdTest.verifyNoGuess(); window.__mdTest.showHint(); const h = window.__mdTest.hint();
          const hl = document.querySelector('#msBoard .ms-cell.hint, #msBoard .ms-cell.hint-mine'); const hb = document.getElementById('hintBubble');
          return { ng: st.noguess, genMs: st.genMs, attempts: st.genAttempts, solved: v && v.solved, revealed: st.revealedCount,
                   hintIdx: h && h.idx, hintText: h && h.text, hl: hl ? +hl.dataset.i : -1, bubble: hb ? hb.classList.contains('show') : false, bubbleText: hb ? hb.textContent : '', step: hb ? Number(hb.dataset.step || 0) : 0, sw: document.documentElement.scrollWidth }; }""")
        page.locator("#hintBubble .hb-next").click(); page.wait_for_timeout(160)
        lms2 = page.evaluate("() => { const hb = document.getElementById('hintBubble'); const hl = document.querySelector('#msBoard .ms-cell.hint, #msBoard .ms-cell.hint-mine'); return { bubbleText: hb ? hb.textContent : '', step: hb ? Number(hb.dataset.step || 0) : 0, hl: hl ? +hl.dataset.i : -1 }; }")
        lms["bubbleText"] = lms2["bubbleText"]; lms["step2"] = lms2["step"]; lms["hl2"] = lms2["hl"]
        check("라이브 2단계", "지뢰찾기 '추측 없는 판' 설정 기본 ON · 첫 클릭에 제약 풀이 검증된 No-Guess 보드 생성 · 논리 풀이 완주 가능",
              ng0["exists"] and ng0["pressed"] == "true" and ng0["row"] != "none" and "추측 없는 판" in ng0["label"]
              and lms["ng"] and lms["solved"] and lms["revealed"] >= 9 and lms["genMs"] <= 2600 and lms["sw"] <= 1441, str({k: lms[k] for k in ("ng", "genMs", "attempts", "solved")}))
        check("라이브 2단계", "💡 단계별 확정 추론 힌트: 1단계 위치 강조 → 2단계 ‘왜 확정인지’ 이유 말풍선",
              lms["hintIdx"] >= 0 and lms["hl"] == lms["hintIdx"] and lms["hl2"] == lms["hintIdx"] and lms["bubble"] and len(lms["bubbleText"]) > 12
              and lms["step"] == 1 and lms["step2"] == 2 and any(k in lms["bubbleText"] for k in ("확정", "안전", "지뢰", "주변")), (lms["bubbleText"] or "")[:70])
        page.wait_for_timeout(200)
        page.screenshot(path=str(PROJECT / "preview-live-minesweeper-noguess-hint.png"))
        # 고급 무추측 생성 시간 (라이브)
        lex = page.evaluate("""() => { window.__mdTest.setNoGuess(true); document.getElementById('btn-expert').click(); return document.querySelectorAll('#msBoard .ms-cell').length; }""")
        page.wait_for_timeout(200)
        lex2 = page.evaluate("""() => { const t0 = performance.now(); document.querySelector('#msBoard .ms-cell[data-i="240"]').click(); const st = window.__mdTest.state(); const v = window.__mdTest.verifyNoGuess();
          return { cells: document.querySelectorAll('#msBoard .ms-cell').length, ms: Math.round(performance.now() - t0), genMs: st.genMs, attempts: st.genAttempts, ng: st.noguess, solved: v && v.solved }; }""")
        check("라이브 2단계", "지뢰찾기 고급 30×16 No-Guess: 빠른 생성(상한 안) · 논리만으로 완주 가능",
              lex2["cells"] == 480 and lex2["ng"] and lex2["solved"] and lex2["genMs"] <= 2600, str(lex2))

        # 오목 복기 (2인 대전 · 패착/대안 마커)
        resp = page.goto(LIVE + "gomoku.html?test=1", wait_until="load"); page.wait_for_timeout(600)
        page.evaluate("""() => window.__mdTest.setBoard([[7,7,1],[8,7,2],[7,8,1],[8,8,2],[7,9,1],[8,9,2],[2,2,1]], 2, {mode: 'two'})"""); page.wait_for_timeout(140)
        page.evaluate("() => window.__mdTest.play(8, 6)"); page.wait_for_timeout(90)
        page.evaluate("() => window.__mdTest.play(0, 1)"); page.wait_for_timeout(90)
        page.evaluate("() => window.__mdTest.play(8, 10)"); page.wait_for_timeout(1500)
        gov = page.evaluate("() => ({ over: window.__mdTest.state().over, btns: Array.from(document.querySelectorAll('#overlay button')).map(b => b.textContent.trim()) })")
        page.locator("#overlay button", has_text="한 판 되짚기").click(); page.wait_for_timeout(320)
        grv = page.evaluate("""() => ({ hidden: document.getElementById('reviewPanel').hidden, summary: document.getElementById('reviewSummary').textContent, note: document.getElementById('reviewNote').textContent,
          chips: Array.from(document.querySelectorAll('.rp-chip')).map(b => b.textContent), bl: document.querySelectorAll('.go-pt.rev-blunder').length, alt: document.querySelectorAll('.go-pt.rev-alt').length,
          pos: document.getElementById('reviewPos').textContent, sw: document.documentElement.scrollWidth })""")
        check("라이브 2단계", "오목: 종료 모달 '한 판 되짚기' → 패착 수 빨간 테두리 + 대안 자리 초록 표시 + 분기점 칩·이유 한 줄",
              gov["over"] and "한 판 되짚기" in gov["btns"] and (not grv["hidden"]) and ("패착" in grv["summary"] or "놓친 승리" in grv["summary"])
              and grv["bl"] == 1 and grv["alt"] == 1 and "대안" in grv["note"] and len(grv["chips"]) >= 1 and grv["sw"] <= 1441, f"{grv['summary']} | {grv['note'][:60]}")
        page.locator(".rp-chip").first.click(); page.wait_for_timeout(160)
        page.evaluate("() => { document.getElementById('toast').classList.remove('show'); window.scrollTo(0, 215); }"); page.wait_for_timeout(400)
        page.screenshot(path=str(PROJECT / "preview-live-gomoku-review.png"))
        page.locator("#reviewClose").click(); page.wait_for_timeout(220)

        # 마작 막힘 복기
        resp = page.goto(LIVE + "mahjong.html?test=1", wait_until="load"); page.wait_for_timeout(650)
        page.evaluate("""() => { window.__mdTest.deal(1, 'turtle', false); let steps = 0;
          while (steps < 100) { const st = window.__mdTest.state(); if (st.won || st.remaining === 0) break;
            const pairs = window.__mdTest.pairs(); if (!pairs.length) break; const pr = pairs[pairs.length - 1]; window.__mdTest.removePair(pr[0], pr[1]); steps++; } }""")
        page.wait_for_timeout(140)
        mjc = page.evaluate("() => ({ cta: window.__mdTest.ctaVisible(), left: document.getElementById('stat-left').textContent, pairs: document.getElementById('stat-pairs').textContent, btn: document.getElementById('btn-review').textContent.trim() })")
        page.locator("#btn-review").click(); page.wait_for_timeout(320)
        mjv = page.evaluate("""() => ({ hidden: document.getElementById('reviewPanel').hidden, summary: document.getElementById('reviewSummary').textContent, note: document.getElementById('reviewNote').textContent,
          chips: Array.from(document.querySelectorAll('.rp-chip')).map(b => b.textContent), blVis: Array.from(document.querySelectorAll('.mj-tile.rev-blunder')).filter(e => getComputedStyle(e).display !== 'none').length, sw: document.documentElement.scrollWidth })""")
        check("라이브 2단계", "마작: 막힘 → '한 판 되짚기' 버튼 → 고립 시작 수 요약·타임라인·고립 시작/막힘 칩·빨간 강조",
              mjc["cta"] and mjc["pairs"] == "0" and "한 판 되짚기" in mjc["btn"] and (not mjv["hidden"]) and "고립" in mjv["summary"] and "번째 수에서" in mjv["summary"]
              and len(mjv["chips"]) == 2 and mjv["blVis"] == 2 and "⚠" in mjv["note"] and mjv["sw"] <= 1441, f"{mjv['summary']} | {mjv['chips']}")
        page.evaluate("() => { document.getElementById('toast').classList.remove('show'); window.scrollTo(0, 215); }"); page.wait_for_timeout(420)
        page.screenshot(path=str(PROJECT / "preview-live-mahjong-review.png"))
        page.locator("#reviewClose").click(); page.wait_for_timeout(220)

        # 사천성 막힘 복기
        resp = page.goto(LIVE + "shisensho.html?test=1", wait_until="load"); page.wait_for_timeout(650)
        page.evaluate("() => window.__mdTest.forceStuck()"); page.wait_for_timeout(160)
        ssc = page.evaluate("() => ({ cta: window.__mdTest.ctaVisible(), pairs: document.getElementById('stat-pairs').textContent, left: document.getElementById('stat-left').textContent })")
        page.locator("#btn-review").click(); page.wait_for_timeout(320)
        ssv = page.evaluate("""() => ({ hidden: document.getElementById('reviewPanel').hidden, summary: document.getElementById('reviewSummary').textContent, note: document.getElementById('reviewNote').textContent,
          chips: Array.from(document.querySelectorAll('.rp-chip')).map(b => b.textContent), blVis: Array.from(document.querySelectorAll('.ss-tile.rev-blunder')).filter(e => getComputedStyle(e).display !== 'none').length, sw: document.documentElement.scrollWidth })""")
        check("라이브 2단계", "사천성: 막힘 → '한 판 되짚기' → 고립 시작 수·막고 있는 패 이유 요약·타임라인·빨간 강조",
              ssc["cta"] and ssc["pairs"] == "0" and (not ssv["hidden"]) and "고립" in ssv["summary"] and "번째 수에서" in ssv["summary"]
              and ("비웠어야" in ssv["summary"] or "열었어야" in ssv["summary"]) and len(ssv["chips"]) == 2 and ssv["blVis"] == 2 and "⚠" in ssv["note"] and ssv["sw"] <= 1441,
              f"{ssv['summary']} | {ssv['chips']}")
        page.evaluate("() => { document.getElementById('toast').classList.remove('show'); window.scrollTo(0, 215); }"); page.wait_for_timeout(420)
        page.screenshot(path=str(PROJECT / "preview-live-shisensho-review.png"))
        page.locator("#reviewClose").click(); page.wait_for_timeout(220)

        ctx.close()

        # ---- 모바일 ----
        mctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
        mp = mctx.new_page()
        attach(mp, "live-mobile")
        resp = mp.goto(LIVE, wait_until="load"); mp.wait_for_timeout(500)
        check("라이브 모바일", "홈 200 · 가로 넘침 없음", resp.status == 200 and mp.evaluate("() => document.documentElement.scrollWidth <= 391"))
        mh = mp.evaluate("""() => { const l = document.querySelector('.logo-text strong'); const lr = l.getBoundingClientRect(); const lg = document.querySelector('.logo').getBoundingClientRect(); const ts = document.getElementById('theme-switch').getBoundingClientRect();
            const f = document.querySelector('.site-footer'); const fl = Array.from(f.querySelectorAll('.site-footer-links a')).map(a => a.getBoundingClientRect());
            return {logoText: l.textContent, logoLines: l.getClientRects().length, logoH: Math.round(lr.height), logoRight: Math.round(lg.right), tsLeft: Math.round(ts.left), tsRight: Math.round(ts.right),
                    themeBtns: document.querySelectorAll('.theme-switch-btn').length, cards: document.querySelectorAll('.game-card').length,
                    clipped: Array.from(document.querySelectorAll('[data-card-stat]')).some(e => e.scrollWidth > e.clientWidth + 1),
                    footH: Math.round(f.getBoundingClientRect().height), footSameRow: Math.max(...fl.map(r => r.top)) - Math.min(...fl.map(r => r.top)) <= 2,
                    footLinks: Array.from(f.querySelectorAll('.site-footer-links a')).map(a => a.textContent.trim()),
                    removed: document.querySelectorAll('#daily, #records, #recentList, #homeMore, .daily-link').length}; }""")
        check("라이브 모바일", "헤더: Hey, My Brain! 한 줄 · 라이트/다크 2단 스위치 화면 안",
              mh["logoText"] == "Hey, My Brain!" and mh["logoLines"] == 1 and mh["logoH"] <= 24 and mh["logoRight"] <= mh["tsLeft"]
              and mh["tsLeft"] >= 0 and mh["tsRight"] <= 390 and mh["themeBtns"] == 2, str({k: mh[k] for k in ("logoLines", "logoH", "logoRight", "tsLeft", "tsRight", "themeBtns")}))
        mhero = mp.evaluate("""() => ({ tag: ((document.querySelector('.home-tagline') || {}).textContent || '').trim(), cta: document.getElementById('btn-3min') ? Math.round(document.getElementById('btn-3min').getBoundingClientRect().width) : 0,
            svgs: document.querySelectorAll('.gc-preview-svg').length, diff: ((document.querySelector('.diff-line') || {}).textContent || '').trim(), sw: document.documentElement.scrollWidth })""")
        check("라이브 모바일", "홈 개편(390): 태그라인 · 전체 폭 큰 버튼 · 게임판 미리보기 9 · 차별점 · 가로 넘침 0",
              mhero["tag"] == "가볍게 즐기는 두뇌 게임 12종, 막힐 때는 차근차근 이유까지." and mhero["cta"] >= 300 and mhero["svgs"] == 12 and "가입 없이 바로" in mhero["diff"] and mhero["sw"] <= 391, str(mhero))
        check("라이브 모바일", "홈: 게임 카드 12개(기록 잘림 없음) · 중복 섹션 없음 · 초슬림 2줄 푸터",
              mh["cards"] == 12 and not mh["clipped"] and mh["removed"] == 0 and mh["footH"] <= 80 and mh["footSameRow"]
              and mh["footLinks"] == ["사이트 소개", "문의", "개인정보처리방침"], str({k: mh[k] for k in ("cards", "clipped", "removed", "footH", "footSameRow")}))
        mp.screenshot(path=str(PROJECT / "preview-live-mobile-home.png"))
        mp.locator(".site-footer").screenshot(path=str(PROJECT / "preview-live-mobile-footer.png"))

        # ---- 라이브 모바일 390: 홈 정리(내 전적·이어하기 없음 · 업데이트 접힘) + 게임 페이지 전적 ----
        mp.evaluate("""() => { try { localStorage.removeItem('md:stats'); localStorage.removeItem('md:recent'); } catch (e) {}
          MD.recordWin('freecell', {time: 215, mode: 'daily', daily: true});
          MD.recordWin('minesweeper', {time: 41, mode: 'beginner'});
          MD.recordLose('minesweeper', {time: 20, mode: 'beginner'});
        }""")
        mp.reload(wait_until="load"); mp.wait_for_timeout(500)
        mhs = mp.evaluate("""() => { let vis = null; try { vis = document.querySelector('.update-list').checkVisibility(); } catch (e) {}
          const msEl = Array.from(document.querySelectorAll('[data-card-stat]')).find(e => e.getAttribute('data-card-stat') === 'minesweeper');
          return { sw: document.documentElement.scrollWidth, docH: document.documentElement.scrollHeight,
                   statsBox: document.querySelectorAll('#stats, #statsDetails, .stat-card, [data-stat-cell], #stats-summary, .home-stats, #continueArea, #continueGrid').length,
                   resumeLinks: document.querySelectorAll('a[href*="resume=1"]').length, updOpen: document.getElementById('updatesDetails').open, listVis: vis,
                   cards: document.querySelectorAll('.game-card').length, msCard: msEl ? msEl.textContent.trim() : '' };
        }""")
        check("라이브 모바일 홈 정리", "390px 홈: 내 전적·이어하기 박스 없음 · 업데이트 소식 접힘(목록 비표시) · 게임 카드 12개 · 기록 요약 ‘승리 1 · 최고 00:41’ · 가로 넘침 0",
              mhs["statsBox"] == 0 and mhs["resumeLinks"] == 0 and mhs["updOpen"] is False and mhs["listVis"] is False and mhs["cards"] == 12
              and mhs["msCard"] == "승리 1 · 최고 00:41" and mhs["sw"] <= 391, str(mhs))
        mp.evaluate("() => window.scrollTo(0, 0)"); mp.wait_for_timeout(120)
        mp.screenshot(path=str(PROJECT / "preview-live-mobile-home-full.png"), full_page=True)
        mp.locator("#updatesDetails > summary").tap(); mp.wait_for_timeout(240)
        mp.screenshot(path=str(PROJECT / "preview-live-mobile-home-updates-open.png"), full_page=True)
        mp.locator("#updatesDetails > summary").tap(); mp.wait_for_timeout(220)
        mp.evaluate("() => window.scrollTo(0, 0)"); mp.wait_for_timeout(120)
        mp.locator("#nav-toggle").click(); mp.wait_for_timeout(350)
        check("라이브 모바일", "☰ 드로어 열림", mp.evaluate("() => document.body.classList.contains('sidebar-open')"))
        side_links = mp.evaluate("() => Array.from(document.querySelectorAll('.side-foot a')).map(a => a.textContent.trim())")
        check("라이브 모바일", "드로어 하단 링크는 사이트 소개·문의·개인정보처리방침만", side_links == ["사이트 소개", "문의", "개인정보처리방침"], str(side_links))
        mp.locator("#site-sidebar a[href='freecell.html']").click(); mp.wait_for_timeout(600)
        check("라이브 모바일", "드로어 → 프리셀 이동 · 52장", "freecell.html" in mp.url and mp.locator("#board .playing-card").count() == 52)
        mp.evaluate("() => window.scrollTo(0, 0)"); mp.wait_for_timeout(150)
        fc = mp.evaluate("""() => { const b = document.getElementById('board'); const s = b.parentElement; const r = b.getBoundingClientRect();
          return {headH: Math.round(document.querySelector('.game-bar').getBoundingClientRect().height), guideBtn: document.getElementById('btn-guide-faq').getBoundingClientRect().height > 0,
                  oldHead: !!document.querySelector('.game-head, .tabs-bar, #mobileHeadToggle'), barH: Math.round(document.querySelector('.game-toolbar').getBoundingClientRect().height),
                  top: r.top, bottom: r.bottom, sw: s.scrollWidth, cw: s.clientWidth, cardW: parseFloat(getComputedStyle(b).getPropertyValue('--cw')), gap: getComputedStyle(b).getPropertyValue('--gap')}; }""")
        check("라이브 모바일", "컴팩트 게임 화면(1줄 머리 + 규칙·FAQ · 툴바 1줄 · 보드 상단 시작 · 가로 스크롤 0)",
              fc["headH"] <= 48 and fc["guideBtn"] and not fc["oldHead"] and fc["barH"] <= 44 and fc["top"] <= 240 and fc["sw"] <= fc["cw"] + 1 and fc["cardW"] >= 43 and float(fc["gap"].replace("px", "")) <= 3, str(fc))
        fgs = mp.evaluate("""() => { const box = document.getElementById('gameStats'); const br = box.getBoundingClientRect(); const sm = document.getElementById('status-msg').getBoundingClientRect(); const gf = document.getElementById('guideFaq').getBoundingClientRect();
          return {exists: !!box && br.height > 40, afterStatus: br.top >= sm.bottom - 1, beforeGuide: br.bottom <= gf.top + 1, sw: document.documentElement.scrollWidth,
                  clipped: Array.from(box.querySelectorAll('span')).filter(e => e.scrollWidth > e.clientWidth + 1).length, cell: box.querySelector('[data-gs-cell="daily:today"]').textContent.trim()}; }""")
        check("라이브 모바일 게임 전적", "프리셀(390): 게임판 아래·규칙/FAQ 위 전적 블록 · 가로 넘침 0 · 잘림 0 · 오늘/누적 표시",
              fgs["exists"] and fgs["afterStatus"] and fgs["beforeGuide"] and fgs["sw"] <= 391 and fgs["clipped"] == 0 and fgs["cell"] == "1승", str(fgs))
        mp.locator("#gameStats").scroll_into_view_if_needed(); mp.wait_for_timeout(200)
        mp.screenshot(path=str(PROJECT / "preview-live-mobile-game-stats.png"))
        mp.evaluate("() => window.scrollTo(0, 0)"); mp.wait_for_timeout(120)
        check("라이브 모바일", "원탭 이동 기본 ON", mp.locator("#btn-onetap").get_attribute("aria-pressed") == "true")
        mhd = mp.evaluate(HEAD_JS)
        check("라이브 카드 가시성", "프리셀(모바일 390): 52장 인덱스 탭 · 겹친 44쌍 숫자·무늬 완전 노출 · 가로 넘침 0", mhd["heads"] == 52 and mhd["pairs"] == 44 and not mhd["bad"] and mhd["minSuit"] >= 44 * 0.25 and mp.evaluate("() => document.documentElement.scrollWidth <= 391"), f"minSuit={round(mhd['minSuit'],1)} bad={mhd['bad'][:3]}")
        mp.screenshot(path=str(PROJECT / "preview-live-mobile-freecell.png"))
        mp.evaluate("() => { localStorage.setItem('md:autofound','false'); localStorage.setItem('md:autocomplete','false'); }")
        mp.locator('#tabRow .col[data-c="0"] .playing-card').last.tap(); mp.wait_for_timeout(250)
        check("라이브 모바일", "원탭 이동: 카드 한 번 탭 → 자동 이동", mp.locator("#stat-moves").text_content() == "1" and mp.locator(".playing-card.selected").count() == 0,
              f"moves={mp.locator('#stat-moves').text_content()} msg={mp.locator('#status-msg').text_content()}")
        mp.locator("#btn-undo").tap(); mp.wait_for_timeout(120)
        # 2026-12-23i: 모바일 가로 몰입 뷰(844×390) — 양옆 여백 없이 꽉 채우기 + 미니 칩을 사이드 패널 구석으로 → 세로 복귀
        mp.set_viewport_size({"width": 844, "height": 390}); mp.wait_for_timeout(700)
        lsf = mp.evaluate("""() => { const disp = sel => { const e = document.querySelector(sel); return e ? getComputedStyle(e).display : 'missing'; };
          const rect = el => { if (!el) return null; const r = el.getBoundingClientRect(); return { l: Math.round(r.left), t: Math.round(r.top), r: Math.round(r.right), b: Math.round(r.bottom), w: Math.round(r.width), h: Math.round(r.height) }; };
          const b = document.getElementById('board'); const r = b.getBoundingClientRect(); const c = document.getElementById('landChips'); const cr = c ? c.getBoundingClientRect() : null;
          const tab = rect(document.getElementById('tabRow'));
          const free = Array.from(document.querySelectorAll('.slot-free')).map(rect);
          const found = Array.from(document.querySelectorAll('.foundation-pile')).map(rect);
          return { vh: innerHeight, vw: innerWidth, sw: document.documentElement.scrollWidth, sh: document.documentElement.scrollHeight,
            header: disp('.site-header'), footer: disp('.site-footer'), sidebar: disp('.sidebar'), toolbar: disp('.game-toolbar'), thumbbar: disp('.thumb-bar'), stats: disp('.game-stats'),
            topRowDisp: disp('#topRow'), sideLeftDisp: disp('#sideLeft'), sideRightDisp: disp('#sideRight'),
            top: Math.round(r.top), h: Math.round(r.height), w: Math.round(r.width), l: Math.round(r.left), r: Math.round(r.right), cw: parseFloat(getComputedStyle(b).getPropertyValue('--cw')), ch: parseFloat(getComputedStyle(b).getPropertyValue('--ch')),
            tab: tab, free: free, found: found, contentRight: Math.round(Math.max(tab ? tab.r : 0, ...found.map(f => f.r))), contentLeft: Math.round(Math.min(tab ? tab.l : 999, ...found.map(f => f.l), ...free.map(f => f.l))),
            chips: cr ? { d: getComputedStyle(c).display, w: Math.round(cr.width), h: Math.round(cr.height), t: Math.round(cr.top), l: Math.round(cr.left), r: Math.round(cr.right), b: Math.round(cr.bottom), parent: c.parentElement ? c.parentElement.id : null, inPanel: !!c.closest('.side-panel'), texts: Array.from(c.querySelectorAll('.land-chip')).map(x => x.textContent.trim()) } : null }; }""")
        lfx = sorted(set(f["l"] for f in lsf["free"])); lfy = sorted(set(f["t"] for f in lsf["free"]))
        lgx = sorted(set(f["l"] for f in lsf["found"])); lgy = sorted(set(f["t"] for f in lsf["found"]))
        check("라이브 모바일 가로", "프리셀 가로(844×390): 빈칸 2×2 왼쪽·파운데이션 2×2 오른쪽 사이드 · 8열이 화면 폭 꽉 채움(양옆 여백 ≤10px) · 카드 65px(비율 1.2) · 칩은 파운데이션 아래 패널 구석",
              all(lsf[k] == "none" for k in ("header", "footer", "sidebar", "toolbar", "thumbbar", "stats")) and lsf["top"] <= 1 and lsf["h"] >= 370
              and 62 <= lsf["cw"] <= 70 and abs(lsf["ch"] - round(lsf["cw"] * 1.2)) <= 1 and lsf["l"] <= 1 and lsf["r"] >= 843 and lsf["w"] >= 840
              and lsf["topRowDisp"] == "none" and lsf["sideLeftDisp"] == "grid" and lsf["sideRightDisp"] == "grid"
              and len(lsf["free"]) == 4 and len(lfx) == 2 and len(lfy) == 2 and all(f["r"] <= lsf["tab"]["l"] + 0.5 for f in lsf["free"])
              and len(lsf["found"]) == 4 and len(lgx) == 2 and len(lgy) == 2 and all(f["l"] >= lsf["tab"]["r"] - 0.5 for f in lsf["found"])
              and lsf["tab"]["t"] <= 30 and lsf["contentLeft"] <= 14 and lsf["contentRight"] >= 844 - 14
              and lsf["sw"] <= 845 and lsf["sh"] <= 391 and lsf["chips"] and lsf["chips"]["d"] == "flex"
              and lsf["chips"]["inPanel"] and lsf["chips"]["parent"] == "sideRight"
              and lsf["chips"]["t"] >= max(f["b"] for f in lsf["found"]) - 0.5 and lsf["chips"]["b"] <= 390 and lsf["chips"]["r"] <= max(f["r"] for f in lsf["found"]) + 0.5
              and any("되돌리기" in t for t in lsf["chips"]["texts"]) and any("새 게임" in t for t in lsf["chips"]["texts"]), str(lsf))
        mp.screenshot(path=str(PROJECT / "preview-live-mobile-landscape-freecell.png"))
        mp.set_viewport_size({"width": 390, "height": 844}); mp.wait_for_timeout(700)
        lsp = mp.evaluate("""() => { const disp = sel => { const e = document.querySelector(sel); return e ? getComputedStyle(e).display : 'missing'; };
          const b = document.getElementById('board'); const r = b.getBoundingClientRect();
          return { header: disp('.site-header'), footer: disp('.site-footer'), toolbar: disp('.game-toolbar'), thumbbar: disp('.thumb-bar'), top: Math.round(r.top), r: Math.round(r.right), sw: document.documentElement.scrollWidth,
            topRowDisp: disp('#topRow'), sideLeftDisp: disp('#sideLeft'), sideRightDisp: disp('#sideRight'),
            chips: (() => { const c = document.getElementById('landChips'); return c ? getComputedStyle(c).display : null; })() }; }""")
        check("라이브 모바일 가로", "세로(390×844) 복귀: 헤더·푸터·툴바·엄지 바 복원 · 미니 칩 숨김 · 상단 1줄(topRow) 복원·사이드 패널 숨김",
              lsp["header"] != "none" and lsp["footer"] != "none" and lsp["toolbar"] != "none" and lsp["thumbbar"] == "flex" and lsp["chips"] == "none" and lsp["top"] > 100 and lsp["r"] <= 390 and lsp["sw"] <= 391
              and lsp["topRowDisp"] == "grid" and lsp["sideLeftDisp"] == "none" and lsp["sideRightDisp"] == "none", str(lsp))
        mp.evaluate("() => { localStorage.removeItem('md:autofound'); localStorage.removeItem('md:autocomplete'); }")

        # 2026-12-23h: 라이브 모바일 가로 클론다이크 — 왼쪽 덱·뽑기·파운데이션 2×2 / 오른쪽 7열 세로 전체
        mp.goto(LIVE + "klondike.html", wait_until="load"); mp.wait_for_timeout(500)
        mp.set_viewport_size({"width": 844, "height": 390}); mp.wait_for_timeout(700)
        LS_KL_JS = """() => {
          const rect = el => { if (!el) return null; const r = el.getBoundingClientRect(); return { l: Math.round(r.left), t: Math.round(r.top), r: Math.round(r.right), b: Math.round(r.bottom), w: Math.round(r.width), h: Math.round(r.height) }; };
          const b = document.getElementById('board'); const br = b.getBoundingClientRect(); const cs = getComputedStyle(b);
          const cw = parseFloat(cs.getPropertyValue('--cw')), ch = parseFloat(cs.getPropertyValue('--ch'));
          const cols = Array.from(document.querySelectorAll('#tabRow .col'));
          let pairs = 0, bad = 0, heads = 0, topIdxH = 0, minClear = 999;
          cols.forEach(col => { const cards = Array.from(col.querySelectorAll('.playing-card'));
            cards.forEach((c, i) => { const h = c.querySelector('.c-tl'); if (!h) return; heads++;
              const hr = h.getBoundingClientRect(); if (hr.height > topIdxH) topIdxH = hr.height;
              const n = cards[i + 1]; if (n) { pairs++; const clear = n.getBoundingClientRect().top - hr.bottom; minClear = Math.min(minClear, clear); if (clear < -0.5) bad++; }
            });
          });
          const tab = rect(document.getElementById('tabRow'));
          const found = Array.from(document.querySelectorAll('.foundation-pile')).map(rect);
          const chips = rect(document.getElementById('landChips'));
          const cEl = document.getElementById('landChips');
          const lastB = Math.max(...cols.map(c => { const a = c.querySelectorAll('.playing-card'); return a.length ? a[a.length - 1].getBoundingClientRect().bottom : 0; }));
          return { vw: innerWidth, vh: innerHeight, sw: document.documentElement.scrollWidth, sh: document.documentElement.scrollHeight, cw: cw, ch: ch,
            board: { l: Math.round(br.left), r: Math.round(br.right), t: Math.round(br.top), b: Math.round(br.bottom), w: Math.round(br.width), h: Math.round(br.height) },
            tab: tab, stock: rect(document.querySelector('.stock-pile')), waste: rect(document.querySelector('.waste-pile')), found: found, chips: chips,
            chipsParent: cEl && cEl.parentElement ? cEl.parentElement.id : null, chipsInPanel: !!(cEl && cEl.closest('.side-panel')),
            chipTexts: cEl ? Array.from(cEl.querySelectorAll('.land-chip')).map(x => x.textContent.trim()) : [],
            contentRight: Math.max(tab ? tab.r : 0, ...found.map(f => f.r)), contentLeft: Math.min(tab ? tab.l : 999, ...found.map(f => f.l)),
            topRowDisp: getComputedStyle(document.getElementById('topRow')).display, sideLeftDisp: getComputedStyle(document.getElementById('sideLeft')).display,
            colCounts: cols.map(c => c.querySelectorAll('.playing-card').length), topIdxH: Math.round(topIdxH * 100) / 100,
            heads: heads, pairs: pairs, bad: bad, minClear: pairs ? Math.round(minClear * 100) / 100 : null, lastBottom: Math.round(lastB * 10) / 10,
            header: getComputedStyle(document.querySelector('.site-header')).display, toolbar: getComputedStyle(document.querySelector('.game-toolbar')).display }; }"""
        kl0 = mp.evaluate(LS_KL_JS)
        klx = sorted(set(f["l"] for f in kl0["found"])); kly = sorted(set(f["t"] for f in kl0["found"]))
        check("라이브 모바일 가로", "클론다이크 가로(844×390): 덱·뽑기·파운데이션 2×2·미니 칩이 왼쪽 사이드 · 7열이 화면 폭 꽉 채움(열 간격 12px, 양옆 ≤7px) · 카드 78px(비율 1.2) · 7장 인덱스 노출",
              kl0["header"] == "none" and kl0["toolbar"] == "none" and 74 <= kl0["cw"] <= 80 and abs(kl0["ch"] - round(kl0["cw"] * 1.2)) <= 1 and kl0["board"]["l"] <= 1 and kl0["board"]["r"] >= 843
              and kl0["topRowDisp"] == "none" and kl0["sideLeftDisp"] == "flex" and kl0["tab"]["t"] <= 30
              and kl0["stock"]["r"] <= kl0["tab"]["l"] + 0.5 and kl0["waste"]["r"] <= kl0["tab"]["l"] + 0.5
              and len(kl0["found"]) == 4 and len(klx) == 2 and len(kly) == 2 and all(f["r"] <= kl0["tab"]["l"] + 0.5 for f in kl0["found"])
              and kl0["colCounts"] == [1, 2, 3, 4, 5, 6, 7] and kl0["heads"] == 7 and 17 <= kl0["topIdxH"] <= 21 and kl0["lastBottom"] <= 390.5
              and kl0["contentLeft"] <= 14 and kl0["contentRight"] >= 844 - 14
              and kl0["chips"]["t"] >= max(f["b"] for f in kl0["found"]) - 0.5 and kl0["chipsInPanel"] and kl0["chipsParent"] == "sideLeft"
              and kl0["chips"]["r"] <= kl0["tab"]["l"] - 1 and kl0["chips"]["b"] <= 390
              and any("되돌리기" in t for t in kl0["chipTexts"]) and any("새 게임" in t for t in kl0["chipTexts"])
              and kl0["sw"] <= 845 and kl0["sh"] <= 391, str(kl0))
        mp.screenshot(path=str(PROJECT / "preview-live-mobile-landscape-klondike.png"))
        mp.set_viewport_size({"width": 390, "height": 844}); mp.wait_for_timeout(600)

        # 2026-12-23g: 라이브 모바일 가로 스파이더 — 카드 크기 조정 + 덱 '촤라락' 순차 배분 (20261223h: 왼쪽 사이드 덱·완성 슬롯 2×4 → 20261223i: 꽉 채우기·미니 칩 구석)
        mp.goto(LIVE + "spider.html", wait_until="load"); mp.wait_for_timeout(500)
        mp.set_viewport_size({"width": 844, "height": 390}); mp.wait_for_timeout(700)
        LS_SP_JS = """() => {
          const b = document.getElementById('board'); const br = b.getBoundingClientRect(); const cs = getComputedStyle(b);
          const cw = parseFloat(cs.getPropertyValue('--cw')), ch = parseFloat(cs.getPropertyValue('--ch'));
          const cols = Array.from(document.querySelectorAll('#tabRow .col'));
          let pairs = 0, bad = 0, heads = 0, topIdxH = 0, minClear = 999;
          cols.forEach(col => { const cards = Array.from(col.querySelectorAll('.playing-card'));
            cards.forEach((c, i) => { const h = c.querySelector('.c-tl'); if (!h) return; heads++;
              const hr = h.getBoundingClientRect(); if (hr.height > topIdxH) topIdxH = hr.height;
              const n = cards[i + 1]; if (n) { pairs++; const clear = n.getBoundingClientRect().top - hr.bottom; minClear = Math.min(minClear, clear); if (clear < -0.5) bad++; }
            });
          });
          const lastB = Math.max(...cols.map(c => { const a = c.querySelectorAll('.playing-card'); return a.length ? a[a.length - 1].getBoundingClientRect().bottom : 0; }));
          const R = el => { if (!el) return null; const r = el.getBoundingClientRect(); return { l: Math.round(r.left), t: Math.round(r.top), r: Math.round(r.right), b: Math.round(r.bottom), w: Math.round(r.width), h: Math.round(r.height) }; };
          const tab = R(document.getElementById('tabRow'));
          const setSlots = Array.from(document.querySelectorAll('.sp-sets .set-slot')).map(R);
          const chips = R(document.getElementById('landChips'));
          const cEl = document.getElementById('landChips');
          return { vw: innerWidth, vh: innerHeight, sw: document.documentElement.scrollWidth, sh: document.documentElement.scrollHeight,
            cw: cw, ch: ch, board: { l: Math.round(br.left), r: Math.round(br.right), t: Math.round(br.top), b: Math.round(br.bottom), w: Math.round(br.width), h: Math.round(br.height) },
            centerDiff: Math.round(Math.abs((br.left + br.right) / 2 - innerWidth / 2) * 10) / 10, topIdxH: Math.round(topIdxH * 100) / 100,
            tab: tab, stock: R(document.querySelector('.sp-stock')), setSlots: setSlots, chips: chips,
            chipsParent: cEl && cEl.parentElement ? cEl.parentElement.id : null, chipsInPanel: !!(cEl && cEl.closest('.side-panel')),
            chipTexts: cEl ? Array.from(cEl.querySelectorAll('.land-chip')).map(x => x.textContent.trim()) : [],
            contentRight: Math.max(tab ? tab.r : 0, ...setSlots.map(s => s.r)), contentLeft: Math.min(tab ? tab.l : 999, ...setSlots.map(s => s.l)),
            topRowDisp: getComputedStyle(document.getElementById('topRow')).display, sideLeftDisp: getComputedStyle(document.getElementById('sideLeft')).display,
            heads, pairs, bad, minClear: pairs ? Math.round(minClear * 100) / 100 : null, cards: document.querySelectorAll('#tabRow .playing-card').length,
            badge: document.querySelector('.sp-stock .stock-badge') ? document.querySelector('.sp-stock .stock-badge').textContent : null,
            lastBottom: Math.round(lastB * 10) / 10, flying: document.querySelectorAll('.deal-fly').length,
            header: getComputedStyle(document.querySelector('.site-header')).display, toolbar: getComputedStyle(document.querySelector('.game-toolbar')).display }; }"""
        sp0 = mp.evaluate(LS_SP_JS)
        sp_l = sorted(set(s["l"] for s in sp0["setSlots"])); sp_t = sorted(set(s["t"] for s in sp0["setSlots"]))
        check("라이브 모바일 가로", "스파이더 가로(844×390) 초기: 덱+완성 슬롯 2×4+미니 칩이 왼쪽 사이드 · 10열이 화면 폭 꽉 채움(양옆 ≤6px) · 카드 67px(비율 1.2) · 10열 앞면 인덱스 노출",
              sp0["header"] == "none" and sp0["toolbar"] == "none" and 62 <= sp0["cw"] <= 72 and abs(sp0["ch"] - round(sp0["cw"] * 1.2)) <= 1 and sp0["centerDiff"] <= 2 and sp0["board"]["w"] >= 840
              and sp0["topRowDisp"] == "none" and sp0["sideLeftDisp"] == "flex" and sp0["tab"]["t"] <= 30
              and sp0["stock"]["r"] <= sp0["tab"]["l"] + 0.5 and sp0["stock"]["t"] <= 12
              and len(sp0["setSlots"]) == 8 and len(sp_l) == 2 and len(sp_t) == 4 and all(s["r"] <= sp0["tab"]["l"] + 0.5 for s in sp0["setSlots"])
              and sp0["heads"] == 10 and sp0["cards"] == 54 and 17 <= sp0["topIdxH"] <= 21 and sp0["lastBottom"] <= sp0["board"]["b"] + 0.5
              and sp0["contentLeft"] <= 14 and sp0["contentRight"] >= 844 - 14
              and sp0["chipsInPanel"] and sp0["chipsParent"] == "sideLeft" and sp0["chips"]["t"] >= max(s["b"] for s in sp0["setSlots"]) - 0.5
              and sp0["chips"]["b"] <= 390 and sp0["chips"]["r"] <= sp0["tab"]["l"] - 1
              and any("되돌리기" in t for t in sp0["chipTexts"]) and any("새 게임" in t for t in sp0["chipTexts"])
              and sp0["sw"] <= 845 and sp0["sh"] <= 391, str(sp0))
        mp.locator(".sp-stock").tap()
        spf = mp.evaluate("""() => Array.from(document.querySelectorAll('#tabRow .playing-card.deal-fly')).map(e => ({
          d: Math.round(parseFloat(getComputedStyle(e).transitionDelay) * 1000), dur: Math.round(parseFloat(getComputedStyle(e).transitionDuration) * 1000) }))""")
        sp_delays = sorted(x["d"] for x in spf)
        check("라이브 모바일 가로", "스파이더 덱 탭 → 10장이 60ms 시차(0→540ms) · 340ms 비행으로 촤라락 배분",
              len(spf) == 10 and sp_delays == [0, 60, 120, 180, 240, 300, 360, 420, 480, 540] and all(x["dur"] == 340 for x in spf), str(sp_delays))
        mp.wait_for_timeout(1200)
        sp1 = mp.evaluate(LS_SP_JS)
        check("라이브 모바일 가로", "스파이더 가로 배급 완료: 64장 · 새 카드 위로 앞 카드 인덱스 10쌍 전부 노출(겹침 ≥ topIdxH) · 애니메이션 정리",
              sp1["flying"] == 0 and sp1["cards"] == 64 and sp1["badge"] == "4" and sp1["heads"] == 20 and sp1["pairs"] == 10 and sp1["bad"] == 0
              and sp1["minClear"] >= -0.1 and sp1["centerDiff"] <= 2 and sp1["lastBottom"] <= sp1["board"]["b"] + 0.5, str(sp1))
        mp.screenshot(path=str(PROJECT / "preview-live-mobile-landscape-spider.png"))
        mp.set_viewport_size({"width": 390, "height": 844}); mp.wait_for_timeout(600)

        mp.goto(LIVE + "minesweeper.html", wait_until="load"); mp.wait_for_timeout(500)
        mp.locator("#btn-expert").tap(); mp.wait_for_timeout(300)
        mp.evaluate("() => window.scrollTo(0, 0)"); mp.wait_for_timeout(120)
        ms = mp.evaluate("""() => { const b = document.getElementById('msBoard'); const s = document.getElementById('msScroll'); const r = b.getBoundingClientRect();
          return {orient: b.dataset.orient, cols: b.dataset.cols, rows: b.dataset.rows, count: b.querySelectorAll('.ms-cell').length, cell: parseFloat(getComputedStyle(b).getPropertyValue('--cell')),
                  sw: s.scrollWidth, cw: s.clientWidth, right: r.right, docSW: document.documentElement.scrollWidth}; }""")
        check("라이브 모바일", "지뢰찾기 고급 16×30 세로 회전 · 터치용 30px 칸 · 보드 안 가로 스크롤(페이지 넘침 0)",
              ms["orient"] == "rotated" and ms["cols"] == "16" and ms["rows"] == "30" and ms["count"] == 480 and 30 <= ms["cell"] <= 44 and ms["sw"] > ms["cw"] and ms["sw"] <= 560 and ms["docSW"] <= 391, str(ms))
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
        # 375×667 (작은 폰)에서도 스크롤 없이 한 화면 · 엄지 바에 안 가림
        mp.set_viewport_size({"width": 375, "height": 667}); mp.wait_for_timeout(600)
        mp.evaluate("() => window.scrollTo(0, 0)"); mp.wait_for_timeout(150)
        su375 = mp.evaluate("""() => { const g = document.getElementById('sudokuGrid').getBoundingClientRect(); const btns = Array.from(document.querySelectorAll('.numpad-btn')).map(b => b.getBoundingClientRect());
          const tg = Array.from(document.querySelectorAll('.tool-toggle-row .toggle-btn')).map(b => b.getBoundingClientRect()); const tb = document.getElementById('thumbBar'); const tbr = tb && getComputedStyle(tb).display !== 'none' ? tb.getBoundingClientRect() : null;
          return { gridBottom: g.bottom, gridW: g.width, numBottom: Math.max(...btns.map(b => b.bottom)), togBottom: Math.max(...tg.map(b => b.bottom)), thumbTop: tbr ? tbr.top : 667, right: Math.max(...btns.map(b => b.right)), sw: document.documentElement.scrollWidth }; }""")
        check("라이브 모바일", "스도쿠(375×667): 보드·키패드·토글 한 화면 안(엄지 바 위 · 가로 넘침 0)",
              su375["gridBottom"] <= su375["thumbTop"] and su375["numBottom"] <= su375["thumbTop"] and su375["togBottom"] <= su375["thumbTop"] and su375["gridW"] >= 252 and su375["right"] <= 375 and su375["sw"] <= 376,
              str({k: round(v) if isinstance(v, (int, float)) else v for k, v in su375.items()}))
        mp.screenshot(path=str(PROJECT / "preview-live-mobile-sudoku-375.png"))
        # 스도쿠 가로 몰입 뷰(844×390): 왼쪽 보드 + 오른쪽 컴팩트 숫자 패드 → 스크린샷 → 세로 복귀
        mp.set_viewport_size({"width": 844, "height": 390}); mp.wait_for_timeout(700)
        sul = mp.evaluate("""() => { const g = document.getElementById('sudokuGrid').getBoundingClientRect(); const np = document.getElementById('numpad').getBoundingClientRect();
          const btns = Array.from(document.querySelectorAll('.numpad-btn')).map(b => b.getBoundingClientRect()); const disp = sel => { const e = document.querySelector(sel); return e ? getComputedStyle(e).display : 'missing'; };
          return { header: disp('.site-header'), toolbar: disp('.game-toolbar'), thumbbar: disp('.thumb-bar'), gridRight: g.right, gridBottom: g.bottom, gridH: g.height, numLeft: np.left, numTop: np.top, numBottom: np.bottom,
            btnRight: Math.max(...btns.map(b => b.right)), sw: document.documentElement.scrollWidth, sh: document.documentElement.scrollHeight }; }""")
        check("라이브 모바일 가로", "스도쿠 가로(844×390): 왼쪽 보드 + 오른쪽 컴팩트 숫자 패드 · 헤더·툴바·엄지 바 숨김 · 한 화면 가득",
              sul["header"] == "none" and sul["toolbar"] == "none" and sul["thumbbar"] == "none" and sul["numLeft"] >= sul["gridRight"] and sul["numTop"] < sul["gridBottom"]
              and sul["gridH"] >= 320 and sul["gridBottom"] <= 390 and sul["numBottom"] <= 390 and sul["btnRight"] <= 844 and sul["sw"] <= 845 and sul["sh"] <= 391, str(sul))
        mp.screenshot(path=str(PROJECT / "preview-live-mobile-landscape.png"))
        mp.set_viewport_size({"width": 390, "height": 844}); mp.wait_for_timeout(700)

        # 라이브 모바일: 클론다이크·스파이더 가로 스크롤 없음 (앞선 방문의 자동 저장은 지우고 새 판으로 확인)
        mp.evaluate("() => { try { localStorage.removeItem('md:spider:save'); localStorage.removeItem('md:klondike:save'); localStorage.removeItem('md:progress'); } catch (e) {} }")
        for page_name, cards, min_cw in [("klondike", 28, 49), ("spider", 54, 33)]:
            mp.goto(LIVE + page_name + ".html", wait_until="load"); mp.wait_for_timeout(500)
            mp.evaluate("() => window.scrollTo(0, 0)"); mp.wait_for_timeout(150)
            info = mp.evaluate("""() => { const b = document.getElementById('board'); const s = b.parentElement; const cols = Array.from(document.querySelectorAll('#tabRow .col')).map(c => c.getBoundingClientRect().right);
              return {tab: document.querySelectorAll('#tabRow .playing-card').length, sw: s.scrollWidth, cw: s.clientWidth, maxRight: Math.max(...cols), cardW: parseFloat(getComputedStyle(b).getPropertyValue('--cw')), top: b.getBoundingClientRect().top, docSW: document.documentElement.scrollWidth}; }""")
            check("라이브 모바일", f"{page_name}: {cards}장 · 가로 스크롤 0 · 열 잘림 0 · 카드 폭 {min_cw}px 이상",
                  info["tab"] == cards and info["sw"] <= info["cw"] + 1 and info["maxRight"] <= 390 and info["cardW"] >= min_cw and info["top"] <= 240 and info["docSW"] <= 391, str(info))
            mp.screenshot(path=str(PROJECT / f"preview-live-mobile-{page_name}.png"))

        # 라이브 모바일: 마작 솔리테어
        mp.goto(LIVE + "mahjong.html?test=1", wait_until="load"); mp.wait_for_timeout(600)
        mp.evaluate("() => window.scrollTo(0, 0)"); mp.wait_for_timeout(180)
        mj = mp.evaluate("""() => { const b = document.getElementById('mjBoard').getBoundingClientRect(); const sc = document.getElementById('mjScroll');
          return {tiles: document.querySelectorAll('#mjBoard .mj-tile').length, tw: +document.getElementById('mjBoard').dataset.tw, top: b.top, bottom: b.bottom, left: b.left, right: b.right,
                  sw: sc.scrollWidth, cw: sc.clientWidth, docSW: document.documentElement.scrollWidth, barH: document.querySelector('.game-toolbar').getBoundingClientRect().height,
                  headH: Math.round(document.querySelector('.game-bar').getBoundingClientRect().height)}; }""")
        check("라이브 모바일", "마작: 144패 · 가로 넘침 0 · 패판 한 화면 안 · 타일 폭 23px 이상",
              mj["tiles"] == 144 and mj["docSW"] <= 391 and mj["sw"] <= mj["cw"] + 1 and mj["left"] >= 0 and mj["right"] <= 390 and mj["top"] <= 240 and mj["bottom"] <= 844
              and mj["tw"] >= 23 and mj["barH"] <= 44 and mj["headH"] <= 48, str(mj))
        prm = mp.evaluate("() => window.__mdTest.pairs()[0]")
        mp.locator(f".mj-tile[data-i='{prm[0]}']").tap(); mp.wait_for_timeout(150)
        mp.locator(f".mj-tile[data-i='{prm[1]}']").tap(); mp.wait_for_timeout(420)
        check("라이브 모바일", "마작: 열린 패 짝 탭 제거 → 142패 · 넘침 없음",
              mp.locator("#stat-left").text_content() == "142" and mp.evaluate("() => document.documentElement.scrollWidth <= 391"))
        mp.screenshot(path=str(PROJECT / "preview-live-mobile-mahjong.png"))

        # 라이브 모바일: 사천성 세로 9×16 자동 전환
        mp.goto(LIVE + "shisensho.html?test=1", wait_until="load"); mp.wait_for_timeout(600)
        mp.evaluate("() => window.scrollTo(0, 0)"); mp.wait_for_timeout(180)
        ssm = mp.evaluate("""() => { const b = document.getElementById('ssBoard').getBoundingClientRect(); const sc = document.getElementById('ssScroll');
          return { shape: document.getElementById('ssBoard').dataset.shape, cols: document.getElementById('ssBoard').dataset.cols, rows: document.getElementById('ssBoard').dataset.rows,
                   tiles: document.querySelectorAll('#ssBoard .ss-tile').length, tw: +document.getElementById('ssBoard').dataset.tw, top: b.top, bottom: b.bottom, left: b.left, right: b.right,
                   sw: sc.scrollWidth, cw: sc.clientWidth, docSW: document.documentElement.scrollWidth, barH: document.querySelector('.game-toolbar').getBoundingClientRect().height,
                   headH: Math.round(document.querySelector('.game-bar').getBoundingClientRect().height) }; }""")
        check("라이브 모바일", "사천성: 세로 9×16 자동 전환 · 144패 · 한 화면 안 · 넘침 0",
              ssm["shape"] == "tall" and ssm["cols"] == "9" and ssm["rows"] == "16" and ssm["tiles"] == 144 and ssm["docSW"] <= 391 and ssm["sw"] <= ssm["cw"] + 1
              and ssm["left"] >= 0 and ssm["right"] <= 390 and ssm["top"] <= 240 and ssm["bottom"] <= 844 and ssm["tw"] >= 32 and ssm["barH"] <= 44 and ssm["headH"] <= 48, str(ssm))
        prs = mp.evaluate("() => window.__mdTest.pairs()[0]")
        mp.locator(f".ss-tile[data-i='{prs['a']}']").tap(); mp.wait_for_timeout(140)
        mp.locator(f".ss-tile[data-i='{prs['b']}']").tap(); mp.wait_for_timeout(430)
        check("라이브 모바일", "사천성: 패 두 장 탭 → 제거(142패) · 넘침 없음",
              mp.locator("#stat-left").text_content() == "142" and mp.evaluate("() => document.documentElement.scrollWidth <= 391"))
        mp.screenshot(path=str(PROJECT / "preview-live-mobile-shisensho.png"))

        # 라이브 모바일: 오목 15×15 정사각형 밎춤
        mp.goto(LIVE + "gomoku.html?test=1", wait_until="load"); mp.wait_for_timeout(600)
        mp.evaluate("() => window.scrollTo(0, 0)"); mp.wait_for_timeout(180)
        gom = mp.evaluate("""() => { const b = document.getElementById('goBoard').getBoundingClientRect();
          return { pts: document.querySelectorAll('#goPoints .go-pt').length, cell: +document.getElementById('goFrame').dataset.cell, top: b.top, bottom: b.bottom, left: b.left, right: b.right, w: b.width, h: b.height,
                   docSW: document.documentElement.scrollWidth, barH: document.querySelector('.game-toolbar').getBoundingClientRect().height,
                   headH: Math.round(document.querySelector('.game-bar').getBoundingClientRect().height) }; }""")
        check("라이브 모바일", "오목: 15×15 정사각형 · 화면 폭에 꽉 참 · 한 화면 안 · 넘침 0",
              gom["pts"] == 225 and abs(gom["w"] - gom["h"]) < 1 and gom["cell"] >= 22 and gom["docSW"] <= 391 and gom["left"] >= 0 and gom["right"] <= 390
              and gom["top"] <= 240 and gom["bottom"] <= 844 and gom["barH"] <= 44 and gom["headH"] <= 48, str({k: round(v) if isinstance(v, float) else v for k, v in gom.items()}))
        mp.locator(".go-pt[data-r='7'][data-c='7']").tap(); mp.wait_for_timeout(600)
        check("라이브 모바일", "오목: 교차점 탭 → 내 돌 + AI 응수", mp.evaluate("() => window.__mdTest.state().moves") == 2 and mp.locator(".go-pt.last").count() == 1)
        mp.screenshot(path=str(PROJECT / "preview-live-mobile-gomoku.png"))
        # ---- 라이브 1단계(모바일 390): 엄지 조작 바 · 4색 카드 · 보드 고정 높이(13·16장) ----
        mp.goto(LIVE + "freecell.html?test=1", wait_until="load"); mp.wait_for_timeout(550)
        mp.evaluate("() => window.scrollTo(0, 0)"); mp.wait_for_timeout(120)
        tb = mp.evaluate("""() => { const t = document.getElementById('thumbBar'); if (!t) return null; const r = t.getBoundingClientRect();
          return { disp: getComputedStyle(t).display, pos: getComputedStyle(t).position, bottom: Math.round(r.bottom), top: Math.round(r.top),
                   btns: Array.from(t.querySelectorAll('button')).map(b => b.id), boardBottom: Math.round(document.getElementById('board').getBoundingClientRect().bottom), sw: document.documentElement.scrollWidth }; }""")
        check("라이브 1단계", "모바일 엄지 조작 바: 화면 하단 고정(되돌리기·힌트·새 게임) · 보드 하단이 바에 가리지 않음 · 넘침 0",
              tb and tb["disp"] == "flex" and tb["pos"] == "fixed" and abs(tb["bottom"] - 844) <= 1 and tb["btns"] == ["tb-undo", "tb-hint", "tb-new"] and tb["boardBottom"] < tb["top"] and tb["sw"] <= 391, str(tb))
        mp.screenshot(path=str(PROJECT / "preview-live-mobile-thumbbar.png"))
        mp.locator("#btn-tb-more").tap(); mp.wait_for_timeout(120)
        mp.locator("#btn-settings").tap(); mp.wait_for_timeout(150)
        mp.locator("#opt-fourcolor").tap(); mp.wait_for_timeout(180)
        mp.keyboard.press("Escape"); mp.wait_for_timeout(100)
        mc4 = mp.evaluate("""() => ({ four: document.documentElement.dataset.fourcolor, d: getComputedStyle(document.querySelector('.playing-card.suit-d')).color, c: getComputedStyle(document.querySelector('.playing-card.suit-c')).color, sw: document.documentElement.scrollWidth })""")
        check("라이브 1단계", "모바일 4색 카드 ON → ♦ 파랑·♣ 초록 · 가로 넘침 0", mc4["four"] == "on" and mc4["d"] == "rgb(29, 78, 216)" and mc4["c"] == "rgb(21, 128, 61)" and mc4["sw"] <= 391, str(mc4))
        mp.screenshot(path=str(PROJECT / "preview-live-mobile-fourcolor.png"))
        # 20261226d: 설정 팝오버를 열면 ⋯ 패널이 접히므로 Esc 뒤에는 다시 누르지 않습니다(펼침 정리 보장) · 맨 위로 — 고정 판 높이 측정
        mp.evaluate("() => { const tb = document.querySelector('.game-toolbar'); if (tb && tb.classList.contains('expanded')) document.getElementById('btn-tb-more').click(); window.scrollTo(0, 0); }"); mp.wait_for_timeout(150)
        for gid, ko in (("freecell", "프리셀"), ("klondike", "클론다이크"), ("spider", "스파이더")):
            if gid != "freecell":
                mp.goto(LIVE + gid + ".html?test=1", wait_until="load"); mp.wait_for_timeout(550)
            mb0 = mp.evaluate(BOARD_FIXED_JS)
            stack_col(mp, gid, 13); mb13 = mp.evaluate(BOARD_FIXED_JS)
            stack_col(mp, gid, 16); mb16 = mp.evaluate(BOARD_FIXED_JS)
            check("라이브 1단계", f"{ko}(라이브 모바일 390): 판 높이 고정({mb0['h']}px) · 13·16장에서도 높이 그대로 · 마지막 카드 판 안 · 엄지 바 위",
                  mb0["h"] == mb13["h"] == mb16["h"] and mb0["bottom"] <= mb0["barTop"] and mb13["lastBottom"] <= mb13["bottom"]
                  and mb16["lastBottom"] <= mb16["bottom"] and mb16["sw"] <= 391 and mb16["bottom"] <= 844,
                  f"h={mb0['h']}/{mb13['h']}/{mb16['h']} last16={mb16['lastBottom']}/{mb16['bottom']} gap16={mb16['gap']}")
        mp.screenshot(path=str(PROJECT / "preview-live-fixed-board-mobile.png"))

        # ---- 라이브 2단계(모바일 390): 지뢰찾기 확정 힌트 · 마작 복기 패널 한 화면 폭 ---- 
        mp.goto(LIVE + "minesweeper.html?test=1", wait_until="load"); mp.wait_for_timeout(650)
        mp.evaluate("() => window.scrollTo(0, 0)"); mp.wait_for_timeout(120)
        mp.locator('#msBoard .ms-cell[data-i="40"]').tap(); mp.wait_for_timeout(200)
        mms = mp.evaluate("""() => { window.__mdTest.showHint(); const h = window.__mdTest.hint(); const st = window.__mdTest.state(); const v = window.__mdTest.verifyNoGuess();
          const hl = document.querySelector('#msBoard .ms-cell.hint, #msBoard .ms-cell.hint-mine'); const hb = document.getElementById('hintBubble');
          return { ng: st.noguess, solved: v && v.solved, idx: h && h.idx, hl: hl ? +hl.dataset.i : -1, bubble: hb ? hb.classList.contains('show') : false, text: hb ? hb.textContent : '', sw: document.documentElement.scrollWidth }; }""")
        check("라이브 2단계 모바일", "지뢰찾기 모바일: 추측 없는 판 생성·첫 탭 안전·확정 힌트 말풍선·가로 넘침 0",
              mms["ng"] and mms["solved"] and mms["idx"] >= 0 and mms["hl"] == mms["idx"] and mms["bubble"] and mms["sw"] <= 391, str({k: mms[k] for k in ("ng", "solved", "idx", "hl", "bubble")}))
        mp.screenshot(path=str(PROJECT / "preview-live-mobile-noguess-hint.png"))
        mp.goto(LIVE + "mahjong.html?test=1", wait_until="load"); mp.wait_for_timeout(650)
        mp.evaluate("""() => { window.__mdTest.deal(1, 'turtle', false); let steps = 0;
          while (steps < 100) { const st = window.__mdTest.state(); if (st.won || st.remaining === 0) break;
            const pairs = window.__mdTest.pairs(); if (!pairs.length) break; const pr = pairs[pairs.length - 1]; window.__mdTest.removePair(pr[0], pr[1]); steps++; } }""")
        mp.wait_for_timeout(160)
        mp.locator("#btn-review").tap(); mp.wait_for_timeout(360)
        mmj = mp.evaluate("""() => { const rp = document.getElementById('reviewPanel'); const r = rp.getBoundingClientRect();
          return { hidden: rp.hidden, left: Math.round(r.left), right: Math.round(r.right), sw: document.documentElement.scrollWidth, summary: document.getElementById('reviewSummary').textContent,
                   chips: Array.from(document.querySelectorAll('.rp-chip')).map(b => b.textContent), btns: ['reviewPrev', 'reviewNext', 'reviewClose', 'reviewRange'].map(id => !!document.getElementById(id)),
                   blVis: Array.from(document.querySelectorAll('.mj-tile.rev-blunder')).filter(e => getComputedStyle(e).display !== 'none').length }; }""")
        check("라이브 2단계 모바일", "마작 복기 패널(모바일 390): 화면 폭 안(넘침 0) · 이전/다음·슬라이더·칩 표시 · 고립 수 빨간 강조",
              (not mmj["hidden"]) and mmj["left"] >= 0 and mmj["right"] <= 390 and mmj["sw"] <= 391 and all(mmj["btns"]) and len(mmj["chips"]) == 2
              and "고립" in mmj["summary"] and mmj["blVis"] == 2, str(mmj))
        mp.evaluate("() => { document.getElementById('toast').classList.remove('show'); window.scrollTo(0, 240); }"); mp.wait_for_timeout(420)
        mp.screenshot(path=str(PROJECT / "preview-live-mobile-mahjong-review.png"))
        mp.locator("#reviewClose").tap(); mp.wait_for_timeout(200)

        # ---- 라이브 20261224b: 자체 SVG 아이콘 · 되돌리기 앰버 강조 · 스파이더 초기/스톡 샤라락 배분 ----
        mp.goto(LIVE + "freecell.html?test=1", wait_until="load"); mp.wait_for_timeout(650)
        mp.evaluate("() => window.scrollTo(0, 0)"); mp.wait_for_timeout(120)
        mb = mp.evaluate("""() => {
          const emojiRe = /(?![\\u2660-\\u2667])[\\u{1F000}-\\u{1FAFF}\\u{2600}-\\u{27BF}\\u{2190}-\\u{21FF}\\u{2B00}-\\u{2BFF}\\u{FE0F}]/u;
          const th = Array.from(document.querySelectorAll('#thumbBar .tb-thumb-btn'));
          const undo = document.getElementById('tb-undo'), hint = document.getElementById('tb-hint');
          return { n: th.length, svgs: th.map(b => b.querySelectorAll('svg.ui-svg').length), emoji: th.filter(b => emojiRe.test(b.textContent)).length,
                   uBg: getComputedStyle(undo).backgroundImage, uCol: getComputedStyle(undo).color, hBg: getComputedStyle(hint).backgroundImage };
        }""")
        check("라이브 20261224b", "모바일 엄지 바(라이브 390): 3버튼 자체 SVG 아이콘 · 이모지 0건 · 되돌리기 앰버 강조",
              mb["n"] == 3 and mb["svgs"] == [1, 1, 1] and mb["emoji"] == 0 and "gradient" in mb["uBg"] and mb["hBg"] == "none" and mb["uCol"] == "rgb(59, 31, 0)", str(mb))
        mp.screenshot(path=str(PROJECT / "preview-live-mobile-thumb-undo.png"))
        mp.locator("#thumbBar #tb-hint").tap(); mp.wait_for_timeout(260)
        mhb = mp.evaluate("() => { const hb = document.getElementById('hintBubble'); return { show: !!hb && hb.classList.contains('show'), svg: hb ? hb.querySelectorAll('svg.ui-svg').length : 0 }; }")
        check("라이브 20261224b", "힌트 말풍선(라이브 모바일): 자체 SVG 전구·닫기 아이콘 표시", mhb["show"] and mhb["svg"] >= 2, str(mhb))

        bctx = browser.new_context(viewport={"width": 1440, "height": 900})
        bp = bctx.new_page(); attach(bp, "live-b")
        bp.goto(LIVE + "freecell.html", wait_until="load"); bp.wait_for_timeout(650)
        bd = bp.evaluate("""() => {
          const emojiRe = /(?![\\u2660-\\u2667])[\\u{1F000}-\\u{1FAFF}\\u{2600}-\\u{27BF}\\u{2190}-\\u{21FF}\\u{2B00}-\\u{2BFF}\\u{FE0F}]/u;
          const ids = ['btn-new', 'btn-undo', 'btn-hint', 'btn-daily', 'btn-cal', 'btn-settings', 'btn-tb-more'];
          const btns = ids.map(id => { const el = document.getElementById(id); return { id: id, svg: el ? el.querySelectorAll('svg.ui-svg').length : 0, emoji: el ? emojiRe.test(el.textContent) : true }; });
          const all = Array.from(document.querySelectorAll('.game-toolbar button, .game-bar button'));
          const undo = getComputedStyle(document.getElementById('btn-undo')), hint = getComputedStyle(document.getElementById('btn-hint'));
          return { btns: btns, bad: all.filter(e => emojiRe.test(e.textContent)).length, uBg: undo.backgroundImage, uCol: undo.color, uBd: undo.borderTopColor, hBg: hint.backgroundImage };
        }""")
        check("라이브 20261224b", "프리셀 상단 툴바(라이브): 7버튼 자체 SVG 아이콘 · 이모지 0건 · 되돌리기 앰버 그라데이션(다른 버튼과 구분)",
              all(x["svg"] == 1 and not x["emoji"] for x in bd["btns"]) and bd["bad"] == 0 and "gradient" in bd["uBg"] and bd["hBg"] == "none"
              and bd["uCol"] == "rgb(59, 31, 0)" and bd["uBd"] == "rgb(180, 83, 9)", str(bd))
        bp.screenshot(path=str(PROJECT / "preview-live-20261224b-freecell-topbar.png"))

        bp.goto(LIVE + "index.html", wait_until="load"); bp.wait_for_timeout(500)
        hb = bp.evaluate("""() => ({
          a: document.querySelectorAll('#btn-3min svg.ui-svg').length, b: document.querySelectorAll('#btn-today-daily svg.ui-svg').length,
          diff: document.querySelectorAll('.diff-line svg.ui-svg').length, guide: document.querySelectorAll('.home-guide-link b svg.ui-svg').length,
          undo: 0 })""")
        check("라이브 20261224b", "홈 주요 버튼(라이브): 오늘의 3분 한 수·오늘의 도전·차별점 줄 5개·공략 링크 자체 SVG 아이콘",
              hb["a"] == 1 and hb["b"] == 1 and hb["diff"] == 5 and hb["guide"] == 1, str(hb))

        # 스파이더 초기 54장 배분 — 페이지 열자마자 관찰
        bp.goto(LIVE + "spider.html?test=1", wait_until="load"); bp.wait_for_timeout(180)
        INIT_JS_LIVE = """() => {
          const els = Array.from(document.querySelectorAll('#tabRow .playing-card.deal-fly'));
          const it = els.map(el => { const cs = getComputedStyle(el); const col = el.closest('.col'); const idx = Array.from(col.querySelectorAll('.playing-card')).indexOf(el);
            const d = cs.transitionDelay.split(',').map(s => Math.round(parseFloat(s) * 1000)); const du = cs.transitionDuration.split(',').map(s => Math.round(parseFloat(s) * 1000));
            return { c: +col.dataset.c, i: idx, delay: d[0], dur: du[0], face: !el.classList.contains('back'), z: +el.style.zIndex || 0 }; });
          it.sort((a, b) => a.delay - b.delay);
          return { n: els.length, dealing: window.__mdTest.dealing(), cards: document.querySelectorAll('#tabRow .playing-card').length,
                   delays: it.map(x => x.delay), durs: Array.from(new Set(it.map(x => x.dur))), first: it.slice(0, 12).map(x => [x.c, x.i]), lastFace: it.slice(-10).filter(x => x.face).length };
        }"""
        li = bp.evaluate(INIT_JS_LIVE)
        check("라이브 20261224b", "스파이더 새 게임(라이브): 초기 54장 .deal-fly · 16ms 시차(0→848ms) · 340ms 비행 · 1→10열 라운드 로빈 · 앞면 10장 마지막 라운드",
              li["n"] == 54 and li["dealing"] and li["cards"] == 54 and li["durs"] == [340]
              and li["delays"] == [i * 16 for i in range(54)] and li["first"] == [[c, 0] for c in range(10)] + [[0, 1], [1, 1]] and li["lastFace"] == 10,
              str({k: li[k] for k in ("n", "dealing", "delays", "durs", "lastFace")})[:200])
        bp.screenshot(path=str(PROJECT / "preview-live-20261224b-spider-initial.png"))
        bp.wait_for_function("() => !window.__mdTest.dealing() && document.querySelectorAll('.deal-fly').length === 0", timeout=4500)
        bp.wait_for_timeout(80)
        bp.locator(".sp-stock").click(); bp.wait_for_timeout(70)
        ls = bp.evaluate(INIT_JS_LIVE)
        lsteps = [ls["delays"][i + 1] - ls["delays"][i] for i in range(len(ls["delays"]) - 1)]
        check("라이브 20261224b", "스파이더 스톡 배분(라이브): 10장 60ms 시차(0→540ms) · 340ms 비행 · dealing 잠금",
              ls["n"] == 10 and ls["dealing"] and ls["cards"] == 64 and ls["delays"] == [0, 60, 120, 180, 240, 300, 360, 420, 480, 540]
              and ls["durs"] == [340] and all(55 <= x <= 75 for x in lsteps), str({k: ls[k] for k in ("n", "dealing", "delays", "durs")})[:200])
        bp.wait_for_timeout(420)
        bp.screenshot(path=str(PROJECT / "preview-live-20261224b-spider-stock-dealing.png"))
        bp.wait_for_function("() => !window.__mdTest.dealing() && document.querySelectorAll('.deal-fly').length === 0", timeout=4000)
        la = bp.evaluate("() => ({ dealing: window.__mdTest.dealing(), cards: document.querySelectorAll('#tabRow .playing-card').length, flying: document.querySelectorAll('.deal-fly').length })")
        check("라이브 20261224b", "스파이더 스톡 배분 완료(라이브): .deal-fly 정리 · dealing 해제 · 64장", (not la["dealing"]) and la["flying"] == 0 and la["cards"] == 64, str(la))
        bctx.close()

        # ---- 라이브 크로스 섬(모바일 390) ----
        mp.goto(LIVE + "kakuro.html?test=1", wait_until="load"); mp.wait_for_timeout(500)
        mbp = mp.evaluate("""() => { const g = document.getElementById('kkGrid'); const b = g.getBoundingClientRect(); const pad = document.getElementById('kkNumpad').getBoundingClientRect(); const tb = document.getElementById('thumbBar');
            const c = g.querySelector('.kk-cell').getBoundingClientRect();
            return { sw: document.documentElement.scrollWidth, bw: Math.round(b.width), br: Math.round(b.right), bbot: Math.round(b.bottom), ptop: Math.round(pad.top), pr: Math.round(pad.right),
                     cell: Math.round(c.width * 10) / 10, tb: tb ? getComputedStyle(tb).display : '', tbBtns: tb ? Array.from(tb.querySelectorAll('button')).map(x => x.id) : [] }; }""")
        check("라이브 크로스 섬(모바일)", "390px: 격자·숫자 패드 화면 안 · 칸 30px 이상 · 패드가 엄지 바 위 · 엄지 바(되돌리기·힌트·새 게임) · 가로 넘침 0",
              mbp["sw"] <= 391 and mbp["br"] <= 390 and mbp["bw"] >= 280 and mbp["cell"] >= 30 and mbp["pr"] <= 390 and mbp["tb"] == "flex" and mbp["tbBtns"] == ["tb-undo", "tb-hint", "tb-new"], str(mbp))
        mp.screenshot(path=str(PROJECT / "preview-live-mobile-kakuro.png"))
        mfi = mp.evaluate("() => { const s = window.__mdTest.state(); const i = s.black.findIndex(x => !x); return { i: i, d: s.sol[i] }; }")
        mp.locator(f"#kkGrid .kk-cell[data-i='{mfi['i']}']").tap(); mp.wait_for_timeout(160)
        mp.locator(f"#kkNumpad .numpad-btn[data-n='{mfi['d']}']").tap(); mp.wait_for_timeout(320)
        mbt = mp.evaluate("(i) => ({ moves: window.__mdTest.state().moves, val: window.__mdTest.state().grid[i], filled: window.__mdTest.state().grid.filter(x => x).length })", mfi["i"])
        check("라이브 크로스 섬(모바일)", "탭 입력(칸 탭 → 숫자 탭) → 정답 입력 · 이동 1 · 채운 칸 1", mbt["moves"] == 1 and mbt["val"] == mfi["d"] and mbt["filled"] == 1, str(mbt))
        mp.locator("#tb-undo").tap(); mp.wait_for_timeout(240)
        mbu = mp.evaluate("() => ({ moves: window.__mdTest.state().moves, filled: window.__mdTest.state().grid.filter(x => x).length })")
        check("라이브 크로스 섬(모바일)", "엄지 바 되돌리기 → 입력 취소", mbu["moves"] == 0 and mbu["filled"] == 0, str(mbu))
        mp.locator("#tb-hint").tap(); mp.wait_for_timeout(300)
        mbh = mp.evaluate("""() => { const bar = document.getElementById('hintBar'); const b = bar.querySelector('#hintBubble'); const r = bar.getBoundingClientRect(); const bd = document.getElementById('kkGrid').getBoundingClientRect();
            return { hintOpen: document.body.classList.contains('hint-open'), show: b.classList.contains('show'), barTop: Math.round(r.top), boardBottom: Math.round(bd.bottom), thumb: getComputedStyle(document.getElementById('thumbBar')).display }; }""")
        check("라이브 크로스 섬(모바일)", "엄지 바 ‘힌트’ → 화면 아래 힌트 안내바(.hint-open)가 보드 아래(보드 끝 ≤ 바 위)에 · 그동안 엄지 바 잠시 숨김", mbh["hintOpen"] and mbh["show"] and mbh["barTop"] >= mbh["boardBottom"] - 1 and mbh["thumb"] == "none", str(mbh))
        mp.locator("#hintBubble .hb-close").tap(); mp.wait_for_timeout(220)
        mp.set_viewport_size({"width": 844, "height": 390}); mp.wait_for_timeout(520)
        mbl = mp.evaluate("""() => { const b = document.getElementById('kkGrid').getBoundingClientRect(); const pad = document.getElementById('kkNumpad').getBoundingClientRect();
            return { sw: document.documentElement.scrollWidth, bh: Math.round(b.height), bbot: Math.round(b.bottom), br: Math.round(b.right), pleft: Math.round(pad.left), pr: Math.round(pad.right), ptop: Math.round(pad.top), pbot: Math.round(pad.bottom), land: MD.landscapeCompact() }; }""")
        check("라이브 크로스 섬(모바일)", "가로 몰입 뷰(844×390): 격자·숫자 패드가 화면(390 높이) 안 · 가로 넘침 0",
              mbl["land"] and mbl["sw"] <= 845 and mbl["bh"] <= 390 and mbl["bbot"] <= 391 and mbl["br"] <= 845 and mbl["pleft"] >= 0 and mbl["pr"] <= 845 and mbl["ptop"] >= -1 and mbl["pbot"] <= 391, str(mbl))
        mp.screenshot(path=str(PROJECT / "preview-live-mobile-landscape-kakuro.png"))
        mp.set_viewport_size({"width": 390, "height": 844}); mp.wait_for_timeout(400)

        # ---- 라이브 20261224d: 자동 저장·복원 · 사라락 상수(20261225c 720ms/320ms) · 모바일 3버튼 팝업 ----
        dctx = browser.new_context(viewport={"width": 1440, "height": 900})
        dp = dctx.new_page(); attach(dp, "live-d24")

        def _d_save(gid):
            return dp.evaluate("(k) => { try { return JSON.parse(localStorage.getItem('md:' + k) || 'null'); } catch (e) { return null; } }", gid + ":save")

        # 프리셀
        dp.goto(LIVE + "freecell.html?test=1", wait_until="load"); dp.wait_for_timeout(500)
        fcmv = dp.evaluate("""() => { const st = window.__mdTest.state();
            for (let c = 0; c < 8; c++) for (let d = 0; d < 8; d++) if (c !== d) { const i = st.tab[c].length - 1; if (i >= 0 && window.__mdTest.move({ z: 't', c: c, i: i }, { z: 't', c: d })) return { c: c, d: d }; }
            for (let c = 0; c < 8; c++) { const i = st.tab[c].length - 1; for (let f = 0; f < 4; f++) if (i >= 0 && window.__mdTest.move({ z: 't', c: c, i: i }, { z: 'f', i: f })) return { c: c, f: f }; }
            return null; }""")
        dp.wait_for_timeout(320)
        d0 = dp.evaluate("() => { const s = window.__mdTest.state(); const sv = JSON.parse(localStorage.getItem('md:freecell:save') || 'null'); return { seed: s.seed, moves: s.moves, svMoves: sv && sv.moves, svHist: sv && Array.isArray(sv.hist) ? sv.hist.length : -1, prog: !!(JSON.parse(localStorage.getItem('md:progress') || '{}').freecell) }; }")
        check("라이브 20261224d", "프리셀: 이동 후 md:freecell:save 자동 저장(undo 스택 포함) + md:progress",
              bool(fcmv) and d0["svMoves"] == d0["moves"] >= 1 and d0["svHist"] >= 1 and d0["prog"], str(d0))
        dp.reload(wait_until="load"); dp.wait_for_timeout(540)
        d1 = dp.evaluate("() => { const s = window.__mdTest.state(); return { seed: s.seed, moves: s.moves, msg: document.getElementById('status-msg').textContent, undoDisabled: document.getElementById('btn-undo').disabled, flips: MD.FLIP_MS, step: MD.AUTO_STEP_MS, ease: MD.FLIP_EASE }; }")
        check("라이브 20261224d", "프리셀: 새로고침 후 자동 저장 복원(같은 판·이동 수·undo 스택) · '이어서' 안내",
              d1["seed"] == d0["seed"] and d1["moves"] == d0["moves"] and "이어서" in d1["msg"] and not d1["undoDisabled"], str({k: d1[k] for k in ("seed", "moves", "msg", "undoDisabled")}))
        check("라이브 20261224d", "사라락 상수(20261225c 완화): FLIP_MS 720 · AUTO_STEP_MS 320 · FLIP_EASE cubic-bezier(0.3, 0.55, 0.22, 1)",
              d1["flips"] == 720 and d1["step"] == 320 and d1["ease"] == "cubic-bezier(0.3, 0.55, 0.22, 1)", str({k: d1[k] for k in ("flips", "step", "ease")}))
        dp.screenshot(path=str(PROJECT / "preview-live-autosave-restored-freecell.png"))
        dp.wait_for_timeout(80)
        # 프리셀 원탭 자동 이동 720ms 비행(자동 저장 복원 화면 위에서)
        dp.evaluate("() => { localStorage.setItem('md:autofound', 'false'); localStorage.setItem('md:autocomplete', 'false'); }")
        dp.evaluate("""() => { const C = (r, s) => ({ r: r, s: s });
            window.__mdTest.setState({ free: [null, null, null, null], found: [0, 0, 0, 0],
              tab: [[C(6, 0)], [C(1, 1)], [C(12, 0)], [], [C(12, 2)], [C(12, 3)], [C(11, 0)], [C(11, 1)]] }); }""")
        dp.wait_for_timeout(260)
        dp.locator('#tabRow .col[data-c="0"] .playing-card').last.click(); dp.wait_for_timeout(110)
        df = dp.evaluate("() => { const fl = document.querySelector('.playing-card.flipping'); return { n: document.querySelectorAll('.playing-card.flipping').length, tr: fl ? fl.style.transition : '' }; }")
        check("라이브 20261224d", "프리셀 원탭 자동 이동: 720ms FLIP 비행(cubic-bezier(0.3, 0.55, 0.22, 1))",
              df["n"] >= 1 and "720ms" in df["tr"] and "cubic-bezier(0.3, 0.55, 0.22, 1)" in df["tr"], str(df))
        dp.evaluate("() => { localStorage.removeItem('md:autofound'); localStorage.removeItem('md:autocomplete'); localStorage.removeItem('md:freecell:save'); localStorage.removeItem('md:progress'); }")

        # 클론다이크
        dp.goto(LIVE + "klondike.html?test=1", wait_until="load"); dp.wait_for_timeout(480)
        dp.locator(".stock-pile").click(); dp.wait_for_timeout(330)
        kd = dp.evaluate("() => { const s = window.__mdTest.state(); const sv = JSON.parse(localStorage.getItem('md:klondike:save') || 'null'); return { seed: s.seed, moves: s.moves, stock: s.stock.length, waste: s.waste.length, found: s.found.reduce((a, b) => a + b, 0), svMoves: sv && sv.moves, hist: sv && Array.isArray(sv.hist) }; }")
        dp.reload(wait_until="load"); dp.wait_for_timeout(540)
        kd1 = dp.evaluate("() => { const s = window.__mdTest.state(); return { seed: s.seed, moves: s.moves, stock: s.stock.length, waste: s.waste.length, found: s.found.reduce((a, b) => a + b, 0), msg: document.getElementById('status-msg').textContent, undoDisabled: document.getElementById('btn-undo').disabled }; }")
        # 20261225b · 뽑은 카드가 A·2 같은 안전한 카드면 자동 올리기로 파운데이션에 올라가 버린 더미가 비어 있을 수 있다 → 새로고침 전 상태(버린 더미·파운데이션·덱·이동 수) 그대로 복원됐는지로 판정
        check("라이브 20261224d", "클론다이크: 카드 뽑기 후 자동 저장 → 새로고침 복원(덱·버린 패·이동 수·undo)",
              kd1["seed"] == kd["seed"] and kd1["moves"] == kd["moves"] and kd1["stock"] == kd["stock"] == 23 and kd1["waste"] == kd["waste"] and kd1["found"] == kd["found"] and (kd1["waste"] + kd1["found"] >= 1) and "이어서" in kd1["msg"] and not kd1["undoDisabled"], str(kd1))

        # 스파이더
        dp.goto(LIVE + "spider.html?test=1", wait_until="load"); dp.wait_for_timeout(500)
        dp.wait_for_function("() => !window.__mdTest.dealing() && document.querySelectorAll('.deal-fly').length === 0", timeout=5000)
        dp.wait_for_timeout(120)
        dp.locator(".sp-stock").click(); dp.wait_for_timeout(140)
        sd = dp.evaluate("() => { const s = window.__mdTest.state(); const sv = JSON.parse(localStorage.getItem('md:spider:save') || 'null'); return { seed: s.seed, suits: s.suits, moves: s.moves, stock: s.stock.length, svMoves: sv && sv.moves, hist: sv && Array.isArray(sv.hist) }; }")
        dp.wait_for_timeout(1300)
        dp.reload(wait_until="load"); dp.wait_for_timeout(580)
        sd1 = dp.evaluate("() => { const s = window.__mdTest.state(); return { seed: s.seed, suits: s.suits, moves: s.moves, stock: s.stock.length, cards: document.querySelectorAll('#tabRow .playing-card').length, dealing: window.__mdTest.dealing(), msg: document.getElementById('status-msg').textContent }; }")
        check("라이브 20261224d", "스파이더: 덱 나누기 후 자동 저장 → 새로고침 즉시 복원(덱 40 · 카드 64 · 초기 배분 연출 없이)",
              sd1["seed"] == sd["seed"] and sd1["suits"] == sd["suits"] and sd1["moves"] == sd["moves"] and sd1["stock"] == 40 and sd1["cards"] == 64 and (not sd1["dealing"]) and "이어서" in sd1["msg"], str(sd1))

        # 스도쿠
        dp.goto(LIVE + "sudoku.html?test=1", wait_until="load"); dp.wait_for_timeout(480)
        sidx = dp.evaluate("""() => { const s = window.__mdTest.state(); for (let i = 0; i < 81; i++) if (!s.puzzle[i]) return i; return -1; }""")
        sdig = dp.evaluate("(i) => window.__mdTest.state().solution[i]", sidx)
        dp.locator(f".s-cell[data-i='{sidx}']").click(); dp.wait_for_timeout(70)
        dp.keyboard.press(str(sdig)); dp.wait_for_timeout(240)
        sud = dp.evaluate("() => { const s = window.__mdTest.state(); const sv = JSON.parse(localStorage.getItem('md:sudoku:save') || 'null'); return { seed: s.seed, moves: s.moves, grid: s.grid.join(','), svMoves: sv && sv.moves, hist: sv && Array.isArray(sv.hist) }; }")
        dp.reload(wait_until="load"); dp.wait_for_timeout(500)
        sud1 = dp.evaluate("() => { const s = window.__mdTest.state(); return { seed: s.seed, moves: s.moves, grid: s.grid.join(','), msg: document.getElementById('status-msg').textContent, undoDisabled: document.getElementById('btn-undo').disabled }; }")
        check("라이브 20261224d", "스도쿠: 입력 후 자동 저장 → 새로고침 복원(입력 칸·이동 수·undo 스택)",
              sud1["seed"] == sud["seed"] and sud1["moves"] == sud["moves"] and sud1["grid"] == sud["grid"] and "이어서" in sud1["msg"] and not sud1["undoDisabled"], str({k: sud1[k] for k in ("moves", "msg")}))

        # 지뢰찾기
        dp.goto(LIVE + "minesweeper.html?test=1", wait_until="load"); dp.wait_for_timeout(480)
        dp.locator('#msBoard .ms-cell[data-i="40"]').click(); dp.wait_for_timeout(260)
        msd = dp.evaluate("() => { const s = window.__mdTest.state(); const sv = JSON.parse(localStorage.getItem('md:minesweeper:save') || 'null'); return { seed: s.seed, mode: s.mode, revealed: s.revealedCount, cells: Array.from(document.querySelectorAll('#msBoard .ms-cell.revealed')).map(c => c.dataset.i).join(','), svSeed: sv && sv.seed }; }")
        dp.reload(wait_until="load"); dp.wait_for_timeout(500)
        msd1 = dp.evaluate("() => { const s = window.__mdTest.state(); return { seed: s.seed, mode: s.mode, revealed: s.revealedCount, cells: Array.from(document.querySelectorAll('#msBoard .ms-cell.revealed')).map(c => c.dataset.i).join(','), msg: document.getElementById('status-msg').textContent }; }")
        check("라이브 20261224d", "지뢰찾기: 첫 칸 공개 후 자동 저장 → 새로고침 복원(열린 칸·지뢰 배치·난이도)",
              msd["revealed"] >= 1 and msd1["seed"] == msd["seed"] and msd1["mode"] == msd["mode"] and msd1["revealed"] == msd["revealed"] and msd1["cells"] == msd["cells"] and "이어서" in msd1["msg"], str({k: msd1[k] for k in ("revealed", "msg")}))

        # 마작
        dp.goto(LIVE + "mahjong.html?test=1", wait_until="load"); dp.wait_for_timeout(500)
        mjp = dp.evaluate("() => window.__mdTest.pairs()[0]")
        dp.evaluate("(p) => window.__mdTest.removePair(p[0], p[1])", mjp); dp.wait_for_timeout(280)
        mjd = dp.evaluate("() => { const s = window.__mdTest.state(); const sv = JSON.parse(localStorage.getItem('md:mahjong:save') || 'null'); return { seed: s.seed, layout: s.layout, remaining: s.remaining, svRem: sv && sv.remaining, hist: sv && Array.isArray(sv.hist) }; }")
        dp.reload(wait_until="load"); dp.wait_for_timeout(580)
        mjd1 = dp.evaluate("() => { const s = window.__mdTest.state(); return { seed: s.seed, layout: s.layout, remaining: s.remaining, left: document.getElementById('stat-left').textContent, gone: document.querySelectorAll('#mjBoard .mj-tile.mj-gone').length, msg: document.getElementById('status-msg').textContent }; }")
        check("라이브 20261224d", "마작: 짝 제거 후 자동 저장 → 새로고침 복원(남은 패 142·제거 표시·undo 스택)",
              mjd1["seed"] == mjd["seed"] and mjd1["remaining"] == 142 and mjd1["left"] == "142" and mjd1["gone"] == 2 and "이어서" in mjd1["msg"], str({k: mjd1[k] for k in ("remaining", "left", "gone", "msg")}))

        # 사천성
        dp.goto(LIVE + "shisensho.html?test=1", wait_until="load"); dp.wait_for_timeout(500)
        ssp = dp.evaluate("() => window.__mdTest.pairs()[0]")
        dp.evaluate("(p) => window.__mdTest.removePair(p.a, p.b)", ssp); dp.wait_for_timeout(280)
        ssd = dp.evaluate("() => { const s = window.__mdTest.state(); const sv = JSON.parse(localStorage.getItem('md:shisensho:save') || 'null'); return { seed: s.seed, shape: s.shape, remaining: s.remaining, svRem: sv && sv.remaining, hist: sv && Array.isArray(sv.hist) }; }")
        dp.reload(wait_until="load"); dp.wait_for_timeout(580)
        ssd1 = dp.evaluate("() => { const s = window.__mdTest.state(); return { seed: s.seed, shape: s.shape, remaining: s.remaining, left: document.getElementById('stat-left').textContent, gone: document.querySelectorAll('#ssBoard .ss-tile.ss-gone').length, msg: document.getElementById('status-msg').textContent }; }")
        check("라이브 20261224d", "사천성: 한 쌍 제거 후 자동 저장 → 새로고침 복원(남은 패 142·제거 표시·undo 스택)",
              ssd1["seed"] == ssd["seed"] and ssd1["remaining"] == 142 and ssd1["left"] == "142" and ssd1["gone"] == 2 and "이어서" in ssd1["msg"], str({k: ssd1[k] for k in ("remaining", "left", "gone", "msg")}))

        # 오목
        dp.goto(LIVE + "gomoku.html?test=1", wait_until="load"); dp.wait_for_timeout(500)
        dp.evaluate("() => window.__mdTest.play(7, 7)"); dp.wait_for_timeout(950)
        god = dp.evaluate("() => { const s = window.__mdTest.state(); const sv = JSON.parse(localStorage.getItem('md:gomoku:save') || 'null'); return { seed: s.seed, mode: s.mode, level: s.level, moves: s.moves, grid: window.__mdTest.grid().join(''), svMoves: sv && sv.moves }; }")
        dp.reload(wait_until="load"); dp.wait_for_timeout(720)
        god1 = dp.evaluate("() => { const s = window.__mdTest.state(); return { seed: s.seed, mode: s.mode, level: s.level, moves: s.moves, grid: window.__mdTest.grid().join(''), stones: document.querySelectorAll('.go-pt.black, .go-pt.white').length, msg: document.getElementById('status-msg').textContent }; }")
        check("라이브 20261224d", "오목: 착수 후 자동 저장 → 새로고침 복원(그리드·수순·모드/난이도)",
              god1["seed"] == god["seed"] and god1["mode"] == god["mode"] and god1["level"] == god["level"] and god1["moves"] == god["moves"] and god1["grid"] == god["grid"] and god1["stones"] >= 2 and "이어서" in god1["msg"], str({k: god1[k] for k in ("moves", "stones", "msg")}))

        # 크로스 섬
        dp.goto(LIVE + "kakuro.html?test=1", wait_until="load"); dp.wait_for_timeout(500)
        kfi = dp.evaluate("() => { const s = window.__mdTest.state(); const i = s.black.findIndex(x => !x); window.__mdTest.select(i); window.__mdTest.input(s.sol[i]); return { i: i, d: s.sol[i] }; }"); dp.wait_for_timeout(340)
        bpd0 = dp.evaluate("() => { const s = window.__mdTest.state(); const sv = JSON.parse(localStorage.getItem('md:kakuro:save') || 'null'); return { moves: s.moves, grid: s.grid.join(','), svMoves: sv && sv.moves, hist: sv && Array.isArray(sv.hist) }; }")
        dp.reload(wait_until="load"); dp.wait_for_timeout(560)
        bpd1 = dp.evaluate("() => { const s = window.__mdTest.state(); return { moves: s.moves, grid: s.grid.join(','), msg: document.getElementById('status-msg').textContent, undoDisabled: document.getElementById('btn-undo').disabled }; }")
        check("라이브 20261224d", "크로스 섬: 숫자 입력 후 자동 저장 → 새로고침 복원(격자·이동·undo 스택)",
              bpd1["moves"] == 1 and bpd1["grid"] == bpd0["grid"] and bpd0["svMoves"] == 1 and bpd0["hist"] and "이어서" in bpd1["msg"] and not bpd1["undoDisabled"], str({k: bpd1[k] for k in ("moves", "msg")}))
        dctx.close()

        # ---- 라이브 모바일 390×844: 종료 팝업 3버튼 + 자동 저장 복원 화면 스크린샷 ----
        dmctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
        dmp = dmctx.new_page(); attach(dmp, "live-d24-mobile")
        dmp.goto(LIVE + "freecell.html?test=1", wait_until="load"); dmp.wait_for_timeout(500)
        dmp.evaluate("() => { window.scrollTo(0, 0); window.__mdTest.win(); }"); dmp.wait_for_timeout(2200)
        dmb = dmp.evaluate("() => ({ ov: !document.getElementById('overlay').hidden, btns: Array.from(document.querySelectorAll('#overlay button')).map(b => b.textContent.trim()), sw: document.documentElement.scrollWidth })")
        check("라이브 20261224d(모바일)", "390px 승리 모달 3버튼: [새 게임] [이 게임 한 번 더] (+결과 공유) [취소] · 넘침 0",
              dmb["ov"] and dmb["btns"][:2] == ["새 게임", "이 게임 한 번 더"] and dmb["btns"][-1] == "취소" and dmb["sw"] <= 391, str(dmb))
        dmp.screenshot(path=str(PROJECT / "preview-live-mobile-end-modal-3btn.png"))
        dmp.locator("#overlay button", has_text="취소").tap(); dmp.wait_for_timeout(400)
        dmc = dmp.evaluate("() => ({ ov: !document.getElementById('overlay').hidden, banner: document.getElementById('endBanner') ? !document.getElementById('endBanner').hidden : false, pulse: document.getElementById('btn-new').classList.contains('ended-pulse'), won: window.__mdTest.state().won })")
        check("라이브 20261224d(모바일)", "모달 '취소' → 팝업·배너 닫힘 · 끝난 판 유지 · 새 게임 강조", (not dmc["ov"]) and (not dmc["banner"]) and dmc["pulse"] and dmc["won"], str(dmc))
        dmp.evaluate("() => { window.MD.showEndBanner(); window.scrollTo(0, 0); }"); dmp.wait_for_timeout(300)
        dmm = dmp.evaluate("""() => { const el = document.getElementById('endBanner'); const cr = el.querySelector('.eb-card').getBoundingClientRect(); const br = document.getElementById('btn-end-new').getBoundingClientRect();
            return { hidden: el.hidden, btns: Array.from(el.querySelectorAll('.eb-actions button')).filter(b => !b.hidden).map(b => b.textContent.trim()), top: Math.round(cr.top), bottom: Math.round(cr.bottom), left: Math.round(cr.left), right: Math.round(cr.right), h: Math.round(br.height), sw: document.documentElement.scrollWidth }; }""")
        check("라이브 20261224d(모바일)", "390px 종료 배너: 화면 안 3버튼(새 게임·이 게임 한 번 더·취소) · 큰 버튼 46px 이상 · 넘침 0",
              (not dmm["hidden"]) and dmm["btns"] == ["새 게임", "이 게임 한 번 더", "취소"] and dmm["top"] >= 0 and dmm["bottom"] <= 844 and dmm["left"] >= 0 and dmm["right"] <= 390 and dmm["h"] >= 46 and dmm["sw"] <= 391, str(dmm))
        dmp.screenshot(path=str(PROJECT / "preview-live-mobile-end-banner-3btn.png"))
        dmp.goto(LIVE + "spider.html?test=1", wait_until="load"); dmp.wait_for_timeout(500)
        dmp.wait_for_function("() => !window.__mdTest.dealing() && document.querySelectorAll('.deal-fly').length === 0", timeout=5000)
        dmp.locator(".sp-stock").tap(); dmp.wait_for_timeout(150)
        dmp.wait_for_timeout(1300)
        dmp.reload(wait_until="load"); dmp.wait_for_timeout(600)
        dms = dmp.evaluate("() => ({ moves: window.__mdTest.state().moves, stock: window.__mdTest.state().stock.length, cards: document.querySelectorAll('#tabRow .playing-card').length, msg: document.getElementById('status-msg').textContent, sw: document.documentElement.scrollWidth })")
        check("라이브 20261224d(모바일)", "390px 스파이더: 덱 나누기 → 새로고침 자동 저장 복원(카드 64 · 덱 40 · '이어서')",
              dms["moves"] == 1 and dms["stock"] == 40 and dms["cards"] == 64 and "이어서" in dms["msg"] and dms["sw"] <= 391, str(dms))
        dmp.screenshot(path=str(PROJECT / "preview-live-mobile-autosave-restored-spider.png"))
        dmctx.close()

        # ---- 라이브 20261224e: 도파민 업그레이드 5종 + 스도쿠 숫자 완성 피드백 ----
        ectx = browser.new_context(viewport={"width": 1440, "height": 900})
        ep = ectx.new_page(); attach(ep, "live-e24")

        # 1) 홈 최상단 '지금 바로 한 판' · 스트릭/배지 칩
        ep.goto(LIVE + "index.html", wait_until="load"); ep.wait_for_timeout(650)
        e_home = ep.evaluate("""() => { const secs = document.querySelectorAll('main > section'); const go = document.getElementById('quickGo'); const r = go.getBoundingClientRect();
            return { first: secs[0] && secs[0].id, kicker: document.getElementById('quickKicker').textContent, title: document.getElementById('quickTitle').textContent,
                     href: go.getAttribute('href'), goText: document.getElementById('quickGoText').textContent, goVis: r.width > 0 && r.bottom <= 900,
                     streak: document.getElementById('homeStreakText').textContent, badges: document.getElementById('homeBadgesText').textContent,
                     chips: document.querySelectorAll('.quick-meta .quick-chip').length, sw: document.documentElement.scrollWidth, ver: MD.challengeTimerOn() }; }""")
        check("라이브 20261224e", "홈 최상단 ‘지금 바로 한 판’ 히어로 배너(추천 1탭 시작) · 연속/배지 칩 · 첫 방문 0일 연속 · 0 / 12",
              e_home["first"] == "quickPlay" and "지금 바로 한 판" in e_home["kicker"] and e_home["href"].endswith(".html") and e_home["href"] != "daily-puzzle.html"
              and e_home["goText"] == "바로 시작" and e_home["goVis"] and e_home["streak"] == "0일 연속" and e_home["badges"] == "0 / 12" and e_home["chips"] == 5 and e_home["sw"] <= 1441, str(e_home))
        ep.screenshot(path=str(PROJECT / "preview-live-20261224e-home-quick.png"))
        ep.locator("#homeBadges").click(); ep.wait_for_timeout(300)
        e_bm = ep.evaluate("() => ({ open: !document.getElementById('badgeModal').hidden, items: document.querySelectorAll('#badgeGrid .bm-item').length, count: document.getElementById('badgeCount').textContent })")
        check("라이브 20261224e", "홈 배지 칩 → ‘내 배지’ 모달(12종 · 획득 0 · 0 / 12)", e_bm["open"] and e_bm["items"] == 12 and e_bm["count"] == "0 / 12", str(e_bm))
        ep.screenshot(path=str(PROJECT / "preview-live-20261224e-badge-modal.png"))
        ep.keyboard.press("Escape"); ep.wait_for_timeout(150)
        e_pick = e_home["href"]
        ep.locator("#quickGo").click(); ep.wait_for_timeout(650)
        e_land = ep.evaluate("() => ({ path: location.pathname, tab: document.body.dataset.tab, board: document.querySelectorAll('.game-board, #sudokuGrid, #msBoard, #mjBoard, #ssBoard, #goBoard, #kkGrid, #memBoard').length })")
        check("라이브 20261224e", "홈 배너 ‘바로 시작’ 1탭 → 추천 게임 페이지로 이동해 판이 바로 깔림",
              e_pick in e_land["path"] and e_land["tab"] == "play" and e_land["board"] >= 1, str(e_land) + " pick=" + e_pick)

        # 2) 프리셀 승리 폭포·팡파레·첫 기록 배너 → 같은 판 더 빠르게 → 최고 기록 갱신 배너
        ep.goto(LIVE + "freecell.html?test=1", wait_until="load"); ep.wait_for_timeout(600)
        e_fx = ep.evaluate("""() => { MD.clearSoundLog(); const s = window.__mdTest.state(); s.elapsed = 30; s.moves = 40; window.__mdTest.win();
            const cv = document.querySelector('.fx-canvas'); const cs = cv ? getComputedStyle(cv) : null;
            return { active: MD.fxActive(), canvas: !!cv, pe: cs ? cs.pointerEvents : '', log: MD.getSoundLog().map(x => x.name), ov: !document.getElementById('overlay').hidden }; }""")
        check("라이브 20261224e", "프리셀 승리 → 카드 폭포 캔버스(pointer-events:none · 팡파레 'fanfare') · 모달은 뒤에",
              e_fx["active"] and e_fx["canvas"] and e_fx["pe"] == "none" and "fanfare" in e_fx["log"] and (not e_fx["ov"]), str(e_fx))
        ep.wait_for_timeout(520)
        ep.screenshot(path=str(PROJECT / "preview-live-20261224e-victory-cascade.png"))
        ep.wait_for_timeout(1850)
        e_b1 = ep.evaluate("""() => ({ ov: !document.getElementById('overlay').hidden, best: document.querySelector('#overlay .ov-best') ? document.querySelector('#overlay .ov-best').textContent : '',
            btns: Array.from(document.querySelectorAll('#overlay button')).map(b => b.textContent.trim()) })""")
        check("라이브 20261224e", "승리 모달: ‘새 최고 기록!’ 배너(첫 기록) · 3버튼 구조 유지 · 배지 획득(first-win 등) + 연속 기록",
              e_b1["ov"] and "새 최고 기록!" in e_b1["best"] and "첫 기록" in e_b1["best"] and e_b1["btns"][:2] == ["새 게임", "이 게임 한 번 더"] and e_b1["btns"][-1] == "취소", str(e_b1))
        ep.screenshot(path=str(PROJECT / "preview-live-20261224e-win-modal-newbest.png"))
        e_bad = ep.evaluate("() => ({ badges: Object.keys(MD.getBadges()), streak: MD.getStreakData(), cur: MD.currentStreak() })")
        check("라이브 20261224e", "첫 승리·오늘의 도전·무힌트·3분 이내 클리어 배지 + 오늘의 도전 스트릭 기록",
              {"first-win", "daily-first", "no-hint", "speedster"} <= set(e_bad["badges"]) and e_bad["cur"] >= 1, str(e_bad))
        ep.locator("#overlay button", has_text="이 게임 한 번 더").click(); ep.wait_for_timeout(520)
        ep.evaluate("() => { const s = window.__mdTest.state(); s.elapsed = 12; s.moves = 30; window.__mdTest.win(); }")
        ep.wait_for_timeout(2350)
        e_b2 = ep.evaluate("() => document.querySelector('#overlay .ov-best') ? document.querySelector('#overlay .ov-best').textContent : ''")
        check("라이브 20261224e", "같은 판을 더 빠르게(30초→12초) → ‘신기록 갱신! 내 최고 기록보다 18초 빨라졌어요! 🔥 · (+272점) · 이동 수 10수 줄었어요! 🔥’",
              "신기록 갱신!" in e_b2 and "내 최고 기록보다 18초 빨라졌어요! 🔥" in e_b2 and "(+272점)" in e_b2 and "10수 줄었어요" in e_b2, e_b2)
        ep.locator("#overlay button", has_text="취소").click(); ep.wait_for_timeout(200)

        # 3) 사천성 연속 제거 콤보 — 콤보 음정 상승·플로팅 배지·‘3콤보 달성’ 배지 토스트
        ep.goto(LIVE + "shisensho.html?test=1", wait_until="load"); ep.wait_for_timeout(650)
        ep.evaluate("() => MD.clearSoundLog()")
        e_bp2 = None
        for _i in range(3):
            e_pr = ep.evaluate("() => window.__mdTest.pairs()[0]")
            ep.evaluate("(p) => window.__mdTest.removePair(p.a, p.b)", e_pr); ep.wait_for_timeout(150)
            if _i == 1:
                e_bp2 = ep.evaluate("""() => ({ floats: Array.from(document.querySelectorAll('.md-float.combo')).map(e => e.textContent), combo: MD.getSoundLog().filter(x => x.name === 'combo').slice(-1),
                    layerPe: document.querySelector('.md-float-layer') ? getComputedStyle(document.querySelector('.md-float-layer')).pointerEvents : '' })""")
                ep.screenshot(path=str(PROJECT / "preview-live-20261224e-combo-float.png"))
        e_bp3 = ep.evaluate("""() => ({ floats: Array.from(document.querySelectorAll('.md-float.combo')).map(e => e.textContent), combo: MD.getSoundLog().filter(x => x.name === 'combo').slice(-1),
            toast: document.getElementById('badgeToast') ? { id: document.getElementById('badgeToast').dataset.badge, show: document.getElementById('badgeToast').classList.contains('show') } : null, badges: Object.keys(MD.getBadges()) })""")
        check("라이브 20261224e", "사천성 2콤보 → ‘2콤보!’ 플로팅 배지 + 음정 상승 ‘레’(587.33Hz) · 레이어 pointer-events:none",
              e_bp2["floats"] and e_bp2["floats"][-1] == "2콤보!" and e_bp2["combo"] and e_bp2["combo"][0]["freq"] == 587.33 and e_bp2["layerPe"] == "none", str(e_bp2))
        check("라이브 20261224e", "사천성 3콤보 → ‘3콤보!’ · 음정 ‘미’(659.25Hz) · ‘3콤보 달성’ 배지 토스트",
              e_bp3["floats"] and e_bp3["floats"][-1] == "3콤보!" and e_bp3["combo"] and e_bp3["combo"][0]["freq"] == 659.25 and "combo3" in e_bp3["badges"]
              and e_bp3["toast"] and e_bp3["toast"]["id"] == "combo3" and e_bp3["toast"]["show"], str(e_bp3))
        ep.wait_for_timeout(520)

        # 4) 스도쿠 숫자 9칸 완성 순간 피드백 (반짝임 · 상승 완료 음 · '숫자 N 완성!' 배지 · 중복 방지)
        ep.goto(LIVE + "sudoku.html?test=1", wait_until="load"); ep.wait_for_timeout(650)
        ep.locator("#btn-easy").click()
        ep.wait_for_function("() => window.__mdTest && window.__mdTest.state().mode === 'easy' && window.__mdTest.state().puzzle.filter(x => x === 0).length > 0", timeout=5000); ep.wait_for_timeout(250)
        e_dig = ep.evaluate("""() => { const st = window.__mdTest.state(); let best = null;
            for (let d = 1; d <= 9; d++) { const todo = []; for (let i = 0; i < 81; i++) if (st.solution[i] === d && st.puzzle[i] === 0) todo.push(i); if (!todo.length) continue; if (!best || todo.length < best.todo.length) best = { d: d, todo: todo }; }
            return best; }""")
        ed, etodo = e_dig["d"], e_dig["todo"]
        ep.evaluate("() => MD.clearSoundLog()")
        for idx in etodo[:-1]:
            ep.locator(f".s-cell[data-i='{idx}']").click(); ep.wait_for_timeout(35)
            ep.keyboard.press(str(ed)); ep.wait_for_timeout(45)
        ep.locator(f".s-cell[data-i='{etodo[-1]}']").click(); ep.wait_for_timeout(35)
        ep.keyboard.press(str(ed)); ep.wait_for_timeout(140)
        e_sd = ep.evaluate("""(d) => ({ cells: document.querySelectorAll('.s-cell.digit-done').length, btnDone: !!document.querySelector('#numpad [data-n="' + d + '"].digit-done'),
            pad: document.querySelector('#numpad [data-n="' + d + '"] small').textContent, floats: Array.from(document.querySelectorAll('.md-float')).map(e => e.textContent),
            svg: !!document.querySelector('.md-float.has-ico svg'), log: MD.getSoundLog().filter(x => x.name === 'combo').slice(-1), fx: window.__mdTest.lastDigitFx(), done: window.__mdTest.digitDone() })""", ed)
        check("라이브 20261224e", "스도쿠 숫자 9칸 완성 → 보드 9칸·숫자 패드 버튼 완료 반짝임(.digit-done · '완료')",
              e_sd["cells"] == 9 and e_sd["btnDone"] and e_sd["pad"] == "완료", str({"cells": e_sd["cells"], "btn": e_sd["btnDone"], "pad": e_sd["pad"]}))
        check("라이브 20261224e", "스도쿠 숫자 완성 순간 → 상승 완료 음(첫 완성 ‘솔’ 783.99Hz) + ‘숫자 N 완성!’ 플로팅 배지(반짝임 아이콘) · digitDone 기록",
              e_sd["log"] and e_sd["log"][0]["freq"] == 783.99 and e_sd["floats"] and e_sd["floats"][-1] == ("숫자 %d 완성!" % ed) and e_sd["svg"]
              and e_sd["fx"] and e_sd["fx"]["n"] == ed and e_sd["done"].get(str(ed)) is True, str({"log": e_sd["log"], "floats": e_sd["floats"], "fx": e_sd["fx"]}))
        ep.screenshot(path=str(PROJECT / "preview-live-20261224e-sudoku-digit-done.png"))
        ep.wait_for_timeout(1300)
        ep.evaluate("() => MD.clearSoundLog()")
        ep.locator(f".s-cell[data-i='{etodo[-1]}']").click(); ep.wait_for_timeout(40)
        ep.keyboard.press("Delete"); ep.wait_for_timeout(120)
        ep.keyboard.press(str(ed)); ep.wait_for_timeout(160)
        e_sd2 = ep.evaluate("() => ({ cells: document.querySelectorAll('.s-cell.digit-done').length, floats: document.querySelectorAll('.md-float').length, log: MD.getSoundLog().filter(x => x.name === 'combo').length })")
        check("라이브 20261224e", "완성된 숫자를 지웠다 다시 채워도 완료 연출·음이 반복되지 않음(중복 방지)",
              e_sd2["cells"] == 0 and e_sd2["floats"] == 0 and e_sd2["log"] == 0, str(e_sd2))

        # 5) 선택형 챌린지: 무힌트 챌린지 · 3분 타임어택
        ep.goto(LIVE + "freecell.html?test=1", wait_until="load"); ep.wait_for_timeout(600)
        ep.locator("#btn-settings").click(); ep.wait_for_timeout(180)
        ep.locator("#opt-nohint").click(); ep.wait_for_timeout(180)
        e_nh = ep.evaluate("() => ({ pressed: document.getElementById('opt-nohint').getAttribute('aria-pressed'), store: localStorage.getItem('md:challenge-nohint'), hintDisabled: document.getElementById('btn-hint').disabled, blocked: MD.hintBlocked() })")
        check("라이브 20261224e", "‘무힌트 챌린지’ 켜기 → 힌트 버튼 잠금 · 저장 · hintBlocked",
              e_nh["pressed"] == "true" and e_nh["store"] == "true" and e_nh["hintDisabled"] and e_nh["blocked"], str(e_nh))
        ep.locator("#opt-nohint").click(); ep.wait_for_timeout(140)
        ep.locator("#opt-timer").click(); ep.wait_for_timeout(450)
        ep.keyboard.press("Escape"); ep.wait_for_timeout(100)
        e_tm = ep.evaluate("""() => { const c = document.getElementById('challengeClock'); const r = c.getBoundingClientRect();
            return { store: localStorage.getItem('md:challenge-timer'), hidden: c.hidden, text: c.textContent, left: +c.dataset.left, rem: MD.challengeRemaining(), vis: r.width > 0, running: document.body.classList.contains('challenge-running') }; }""")
        check("라이브 20261224e", "‘3분 타임어택’ 켜기 → 3:00 카운트다운 · 상태줄 시계 표시",
              e_tm["store"] == "true" and (not e_tm["hidden"]) and "3분 타임어택" in e_tm["text"] and e_tm["left"] == 180 and 175 <= e_tm["rem"] <= 180 and e_tm["vis"] and e_tm["running"], str(e_tm))
        ep.screenshot(path=str(PROJECT / "preview-live-20261224e-challenge-timer.png"))
        ep.evaluate("() => MD.challengeSkip(200)"); ep.wait_for_timeout(300)
        e_to = ep.evaluate("""() => ({ open: !document.getElementById('challengeModal').hidden, title: document.getElementById('challengeTitle').textContent, text: document.querySelector('#challengeModal .cm-text').textContent,
            btns: Array.from(document.querySelectorAll('#challengeModal button')).map(b => b.textContent.trim()), won: window.__mdTest.state().won, rem: MD.challengeRemaining() })""")
        check("라이브 20261224e", "시간 초과 → ‘시간 초과!’ 모달(‘아깝다’ 격려 + 새 게임·이 게임 한 번 더·취소) · 판 멈춤",
              e_to["open"] and e_to["title"] == "시간 초과!" and "아깝다" in e_to["text"] and e_to["btns"] == ["새 게임", "이 게임 한 번 더", "취소"] and e_to["won"] and e_to["rem"] == 0, str(e_to))
        ep.screenshot(path=str(PROJECT / "preview-live-20261224e-challenge-timeout.png"))
        ep.locator("#cm-replay").click(); ep.wait_for_timeout(500)
        e_rp = ep.evaluate("() => ({ open: !document.getElementById('challengeModal').hidden, won: window.__mdTest.state().won, moves: window.__mdTest.state().moves, rem: MD.challengeRemaining(), clockHidden: document.getElementById('challengeClock').hidden })")
        check("라이브 20261224e", "타임어택 모달 ‘이 게임 한 번 더’ → 같은 판 다시 · 3:00 타이머 재시작",
              (not e_rp["open"]) and (not e_rp["won"]) and e_rp["moves"] == 0 and 175 <= e_rp["rem"] <= 180 and (not e_rp["clockHidden"]), str(e_rp))
        ep.evaluate("() => MD.setChallengeTimer(false)"); ep.wait_for_timeout(160)
        e_off = ep.evaluate("() => ({ timer: MD.challengeTimerOn(), clock: document.getElementById('challengeClock') ? !document.getElementById('challengeClock').hidden : false })")
        check("라이브 20261224e", "타임어택 끄기 → 시계 사라짐 · 기본 플레이 복귀", (not e_off["timer"]) and (not e_off["clock"]), str(e_off))

        # 6) 하던 게임: 홈 배너는 추천 그대로(이어하기 박스 없음) · 게임 카드로 들어가면 자동 이어서 · 스트릭/배지 반영 화면
        ep.evaluate("() => { const st = window.__mdTest.state(); for (let c = 0; c < 8; c++) for (let d = 0; d < 8; d++) if (c !== d) { const i = st.tab[c].length - 1; if (i >= 0 && window.__mdTest.move({ z: 't', c: c, i: i }, { z: 't', c: d })) return true; } for (let c = 0; c < 8; c++) { const i = st.tab[c].length - 1; for (let f = 0; f < 4; f++) if (i >= 0 && window.__mdTest.move({ z: 't', c: c, i: i }, { z: 'f', i: f })) return true; } return false; }")
        ep.wait_for_timeout(700)
        ep.goto(LIVE + "index.html", wait_until="load"); ep.wait_for_timeout(650)
        e_q1 = ep.evaluate("""() => ({ cont: document.getElementById('quickCard').classList.contains('is-continue'), kicker: document.getElementById('quickKicker').textContent, title: document.getElementById('quickTitle').textContent,
            href: document.getElementById('quickGo').getAttribute('href'), goText: document.getElementById('quickGoText').textContent,
            contArea: !!document.getElementById('continueArea'), contGrid: !!document.getElementById('continueGrid'), resumeLinks: document.querySelectorAll('a[href*="resume=1"]').length,
            homeTxt: (document.querySelector('main') ? document.querySelector('main').innerText : ''),
            streak: document.getElementById('homeStreakText').textContent, badges: document.getElementById('homeBadgesText').textContent,
            code: (() => { const c = MD.buildBackupCode(); const r = MD.parseBackupCode(c); return { ok: r.ok, days: Object.keys(r.snap.k.days).length, badges: Object.keys(r.snap.b).length }; })() })
        """)
        check("라이브 20261224e", "하던 게임이 있어도 홈 배너는 ‘지금 바로 한 판’ 추천 그대로 · 이어하기 박스·?resume 링크 없음 · 스트릭 ‘1일 연속’ · 배지 획득 반영",
              (not e_q1["cont"]) and "지금 바로 한 판" in e_q1["kicker"] and e_q1["goText"] == "바로 시작" and e_q1["href"].endswith(".html") and "resume" not in e_q1["href"]
              and (not e_q1["contArea"]) and (not e_q1["contGrid"]) and e_q1["resumeLinks"] == 0 and "이어하기" not in e_q1["homeTxt"]
              and e_q1["streak"] == "1일 연속" and e_q1["badges"] != "0 / 12", str({k: e_q1[k] for k in ("cont", "kicker", "href", "goText", "contArea", "resumeLinks", "streak", "badges")}))
        check("라이브 20261224e", "기록 백업 코드(MD1…)에 연속 달성 일수·배지 포함",
              e_q1["code"]["ok"] and e_q1["code"]["days"] >= 1 and e_q1["code"]["badges"] >= 4, str(e_q1["code"]))
        ep.screenshot(path=str(PROJECT / "preview-live-20261224e-home-streak-badges.png"), full_page=True)
        ep.locator("#homeBadges").click(); ep.wait_for_timeout(300)
        e_bm2 = ep.evaluate("() => ({ earned: document.querySelectorAll('#badgeGrid .bm-item.earned').length, streak: document.getElementById('badgeStreakCount').textContent, count: document.getElementById('badgeCount').textContent })")
        check("라이브 20261224e", "홈 ‘내 배지’ 모달에 획득 배지·연속 일수 표시", e_bm2["earned"] >= 4 and e_bm2["streak"] == "1일 연속" and e_bm2["count"] == ("%d / 12" % e_bm2["earned"]), str(e_bm2))
        ep.screenshot(path=str(PROJECT / "preview-live-20261224e-badge-modal-earned.png"))
        ep.keyboard.press("Escape"); ep.wait_for_timeout(150)
        ep.locator('.game-card[data-game-card="freecell"]').click(); ep.wait_for_timeout(700)
        e_rs = ep.evaluate("() => ({ moves: document.getElementById('stat-moves').textContent, url: location.href, msg: (document.getElementById('status-msg') || {}).textContent || '' })")
        check("라이브 20261224e", "홈 게임 카드(프리셀) 클릭 → 하던 프리셀 판을 자동으로 이어서(?resume 없이 · 이동 수 유지 · ‘이어서’ 안내)",
              "resume=1" not in e_rs["url"] and e_rs["moves"] not in ("0", "", None) and "이어서" in e_rs["msg"], str(e_rs))
        ectx.close()

        # 7) 모바일 390×844: 홈 배너 · 배지 모달 · 콤보 플로팅/배지 토스트 · 타임어택 모달
        emctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
        emp = emctx.new_page(); attach(emp, "live-e24-mobile")
        emp.goto(LIVE + "index.html", wait_until="load"); emp.wait_for_timeout(650)
        e_mh = emp.evaluate("""() => { const go = document.getElementById('quickGo').getBoundingClientRect(); const cr = document.getElementById('quickCard').getBoundingClientRect();
            return { sw: document.documentElement.scrollWidth, top: Math.round(document.getElementById('quickPlay').getBoundingClientRect().top), goL: Math.round(go.left), goR: Math.round(go.right), goH: Math.round(go.height), cardR: Math.round(cr.right), chips: document.querySelectorAll('.quick-meta .quick-chip').length }; }""")
        check("라이브 20261224e(모바일)", "390px 홈 최상단 ‘지금 바로 한 판’ 배너 화면 안 · 버튼 44px+ · 보조 칩 5개 · 넘침 0",
              e_mh["sw"] <= 391 and e_mh["top"] < 200 and e_mh["goL"] >= 0 and e_mh["goR"] <= 390 and e_mh["cardR"] <= 390 and e_mh["goH"] >= 44 and e_mh["chips"] == 5, str(e_mh))
        emp.screenshot(path=str(PROJECT / "preview-live-20261224e-mobile-home.png"))
        emp.locator("#homeBadges").tap(); emp.wait_for_timeout(300)
        e_mb = emp.evaluate("""() => { const r = document.querySelector('#badgeModal .md-modal-card').getBoundingClientRect(); return { open: !document.getElementById('badgeModal').hidden, left: Math.round(r.left), right: Math.round(r.right), sw: document.documentElement.scrollWidth }; }""")
        check("라이브 20261224e(모바일)", "390px 배지 모달 화면 안 · 넘침 0", e_mb["open"] and e_mb["left"] >= 0 and e_mb["right"] <= 390 and e_mb["sw"] <= 391, str(e_mb))
        emp.screenshot(path=str(PROJECT / "preview-live-20261224e-mobile-badges.png"))
        emp.locator("#badgeClose").tap(); emp.wait_for_timeout(200)
        emp.goto(LIVE + "shisensho.html?test=1", wait_until="load"); emp.wait_for_timeout(650)
        for _i in range(2):
            e_mpr = emp.evaluate("() => window.__mdTest.pairs()[0]")
            emp.evaluate("(p) => window.__mdTest.removePair(p.a, p.b)", e_mpr); emp.wait_for_timeout(150)
        e_mc = emp.evaluate("""() => { const f = document.querySelector('.md-float.combo'); const r = f ? f.getBoundingClientRect() : null;
            return { text: f ? f.textContent : '', left: r ? Math.round(r.left) : -1, right: r ? Math.round(r.right) : 999, sw: document.documentElement.scrollWidth }; }""")
        check("라이브 20261224e(모바일)", "390px 사천성 연속 제거 2콤보 → ‘2콤보!’ 플로팅 배지 화면 안 · 넘침 0",
              e_mc["text"] == "2콤보!" and e_mc["left"] >= 0 and e_mc["right"] <= 390 and e_mc["sw"] <= 391, str(e_mc))
        emp.screenshot(path=str(PROJECT / "preview-live-mobile-20261224e-combo.png"))
        emp.wait_for_timeout(600)
        emp.evaluate("() => { MD.setChallengeTimer(true); MD.challengeSkip(200); }"); emp.wait_for_timeout(300)
        e_mt = emp.evaluate("""() => { const r = document.querySelector('#challengeModal .md-modal-card').getBoundingClientRect(); const btns = Array.from(document.querySelectorAll('#challengeModal button')).map(b => ({ t: b.textContent.trim(), h: Math.round(b.getBoundingClientRect().height) }));
            return { open: !document.getElementById('challengeModal').hidden, left: Math.round(r.left), right: Math.round(r.right), top: Math.round(r.top), bottom: Math.round(r.bottom), btns: btns, sw: document.documentElement.scrollWidth }; }""")
        check("라이브 20261224e(모바일)", "390px 3분 타임어택 종료 모달 화면 안 · 버튼 3개(40px+) · 넘침 0",
              e_mt["open"] and e_mt["left"] >= 0 and e_mt["right"] <= 390 and e_mt["top"] >= 0 and e_mt["bottom"] <= 844
              and [b["t"] for b in e_mt["btns"]] == ["새 게임", "이 게임 한 번 더", "취소"] and all(b["h"] >= 40 for b in e_mt["btns"]) and e_mt["sw"] <= 391, str(e_mt))
        emp.screenshot(path=str(PROJECT / "preview-live-mobile-20261224e-challenge.png"))
        emp.locator("#cm-cancel").tap(); emp.wait_for_timeout(200)
        emp.evaluate("() => MD.setChallengeTimer(false)"); emp.wait_for_timeout(120)
        emctx.close()

        # ---- 라이브 20261224f: 🎓 배우기 — 12종 게임판 위 실전 인터랙티브 튜토리얼 ----
        fctx = browser.new_context(viewport={"width": 1440, "height": 900})
        fp = fctx.new_page(); attach(fp, "live-f24")
        fp.goto(LIVE + "index.html", wait_until="load"); fp.wait_for_timeout(520)
        f_home = fp.evaluate("""() => { const n = document.querySelector('.home-learn-note'); const g = document.querySelector('.games-grid'); return { note: !!n, text: n ? n.textContent.trim() : '', above: !!(n && g && n.getBoundingClientRect().top < g.getBoundingClientRect().top), sw: document.documentElement.scrollWidth }; }""")
        check("라이브 20261224f 배우기", "홈 게임 목록 위 ‘배우기’ 안내 한 줄(실제 판에서 한 수씩 눌러 가며) · 가로 넘침 0",
              f_home["note"] and "배우기" in f_home["text"] and "실제 판에서 한 수씩" in f_home["text"] and f_home["above"] and f_home["sw"] <= 1441, str(f_home))
        fp.screenshot(path=str(PROJECT / "preview-live-20261224f-home.png"))

        FG = ["freecell", "klondike", "spider", "pyramid", "sudoku", "minesweeper", "mahjong", "shisensho", "gomoku", "kakuro", "nonogram", "memory"]
        def _flive_click(page, game, mobile=False):
            loc = page.locator(".tut-target").first
            if loc.count() == 0: return False
            bb = loc.bounding_box()
            kw = {"position": {"x": min(24, bb["width"] * 0.4), "y": min(8, bb["height"] * 0.25)}} if (bb and bb["height"] >= 30 and bb["width"] >= 26) else {}
            (loc.tap if mobile else loc.click)(timeout=4500, **kw)
            return True
        for fg in FG:
            fp.goto(LIVE + fg + ".html", wait_until="load"); fp.wait_for_timeout(560)
            try:
                if fp.locator(".deal-fly").count() > 0:
                    fp.wait_for_function("() => document.querySelectorAll('.deal-fly').length === 0", timeout=4000)
                    fp.wait_for_timeout(60)
            except Exception:
                pass
            fp.evaluate("""(g) => { try { localStorage.setItem('md:' + g + ':save', 'LIVE-SENTINEL-' + g); } catch (e) {} }""", fg)
            fp.locator("#btn-learn").click(); fp.wait_for_timeout(340)
            st = fp.evaluate("() => MD.tutorial.state()")
            lab = fp.evaluate("""() => ({ t: document.querySelector('#btn-learn .tb-learn-label').textContent.trim(), p: document.getElementById('btn-learn').getAttribute('aria-pressed'), card: !!document.getElementById('tutCard') })""")
            check("라이브 20261224f 배우기", f"라이브 {fg}: ‘배우기’ 클릭 → 안내 카드(1 / {st['total']}단계 · 태그 {st.get('tag','')} · 무엇을/왜 · 말풍선) · 대상 강조 {st['targets']}개 · 버튼 ‘배우기 종료’",
                  st["active"] and (4 <= st["total"] <= 6) and st["targets"] >= 1 and st["count"] == "1 / %d단계" % st["total"] and bool(st["what"]) and bool(st["why"])
                  and bool(st.get("tag")) and bool(st.get("pointer")) and lab["t"] == "배우기 종료" and lab["p"] == "true" and lab["card"], str((st, lab)))
            seq = []
            for i in range(24):
                s1 = fp.evaluate("() => MD.tutorial.state()"); seq.append(s1["idx"])
                if s1["done"]: break
                if not _flive_click(fp, fg): seq.append("NO_TARGET"); break
                fp.wait_for_timeout(720)
            fin = fp.evaluate("""(g) => ({ st: MD.tutorial.state(), done: !document.getElementById('tutDone').hidden, title: document.querySelector('#tutDone .tut-done-title').textContent.trim(), btns: Array.from(document.querySelectorAll('#tutDone .tut-actions button')).map(b => b.textContent.trim()), save: localStorage.getItem('md:' + g + ':save') })""", fg)
            sseq = [x for x in seq if isinstance(x, int)]
            check("라이브 20261224f 배우기", f"라이브 {fg}: 클릭으로 {st['total'] - 1}단계 진행 → 완료 화면(‘기본 규칙을 모두 익혔어요!’ + 3버튼) · 자동 저장 미오염({seq})",
                  fin["st"]["done"] and set(sseq) == set(range(st["total"])) and "NO_TARGET" not in seq and fin["done"] and "기본 규칙을 모두 익혔어요!" in fin["title"]
                  and fin["btns"] == ["실전 한 판 바로 시작", "처음부터 다시 배우기", "닫기"] and fin["save"] == "LIVE-SENTINEL-" + fg, str((seq, fin["btns"], fin["save"])))
            fp.locator("#tutAgain").click(); fp.wait_for_timeout(260)
            ag = fp.evaluate("() => MD.tutorial.state()")
            fp.locator("#tutExit").click(); fp.wait_for_timeout(280)
            ex = fp.evaluate("""(g) => ({ st: MD.tutorial.state(), card: !!document.getElementById('tutCard'), lab: document.querySelector('#btn-learn .tb-learn-label').textContent.trim(), save: localStorage.getItem('md:' + g + ':save') })""", fg)
            check("라이브 20261224f 배우기", f"라이브 {fg}: [처음부터 다시 배우기]→1단계 복귀 · [배우기 종료]→카드 닫힘 · 버튼 ‘배우기’ 복귀 · 자동 저장 그대로",
                  ag["idx"] == 0 and (not ag["done"]) and (not ex["st"]["active"]) and (not ex["card"]) and ex["lab"] == "배우기" and ex["save"] == "LIVE-SENTINEL-" + fg, str((ag["idx"], ex)))

        # 라이브 진행 화면 스크린샷 (대표 4종)
        for fg, out in [("mahjong", "preview-live-20261224f-tut-mahjong.png"), ("freecell", "preview-live-20261224f-tut-freecell.png"),
                        ("sudoku", "preview-live-20261224f-tut-sudoku.png"), ("kakuro", "preview-live-20261224f-tut-kakuro.png")]:
            fp.goto(LIVE + fg + ".html", wait_until="load"); fp.wait_for_timeout(560)
            try:
                if fp.locator(".deal-fly").count() > 0:
                    fp.wait_for_function("() => document.querySelectorAll('.deal-fly').length === 0", timeout=4000)
                    fp.wait_for_timeout(60)
            except Exception:
                pass
            fp.locator("#btn-learn").click(); fp.wait_for_timeout(320)
            _flive_click(fp, fg); fp.wait_for_timeout(720)
            fp.screenshot(path=str(PROJECT / out))
        fctx.close()

        # 라이브 모바일 390×844 — 마작 배우기
        fmc = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
        fmp = fmc.new_page(); attach(fmp, "live-f24-mobile")
        fmp.goto(LIVE + "mahjong.html", wait_until="load"); fmp.wait_for_timeout(560)
        fmp.locator("#btn-learn").tap(); fmp.wait_for_timeout(340)
        fmm = fmp.evaluate("""() => { const c = document.getElementById('tutCard'); const r = c.getBoundingClientRect(); return { active: MD.tutorial.state().active, left: Math.round(r.left), right: Math.round(r.right), sw: document.documentElement.scrollWidth, tg: MD.tutorial.state().targets }; }""")
        check("라이브 20261224f 배우기(모바일)", "390px 마작 배우기: 안내 카드 화면 안(가로 넘침 0) · 대상 강조 표시",
              fmm["active"] and fmm["left"] >= 0 and fmm["right"] <= 390 and fmm["sw"] <= 391 and fmm["tg"] >= 1, str(fmm))
        _flive_click(fmp, "mahjong", mobile=True); fmp.wait_for_timeout(720)
        fmp.screenshot(path=str(PROJECT / "preview-live-20261224f-tut-mobile-mahjong.png"))
        fmp.locator("#tutExit").tap(); fmp.wait_for_timeout(250)
        fmt = fmp.evaluate("() => ({ active: MD.tutorial.state().active, card: !!document.getElementById('tutCard') })")
        check("라이브 20261224f 배우기(모바일)", "390px 마작: [배우기 종료] 탭 → 카드 닫힘 · 원래 판 복귀", (not fmt["active"]) and (not fmt["card"]), str(fmt))
        fmc.close()

        # ---- 라이브 20261224g: PC 툴바 두 줄 고정 — 시간 줄·보드 상하 흔들림 0 (대표 5종 + 1024 1종) ----
        g_cat = "라이브 20261224g PC 툴바·보드 상하 고정"
        GSNAP = """() => { const q = s => document.querySelector(s); const R = el => { const r = el.getBoundingClientRect(); return { top: +(r.top + window.scrollY).toFixed(2), left: +r.left.toFixed(2), right: +r.right.toFixed(2), w: +r.width.toFixed(2), h: +r.height.toFixed(2) }; };
          const tb = q('.game-toolbar'); const stats = q('.tb-stats'); let board = q('.game-board') || q('.ms-board-shell') || q('.mj-board') || q('.ss-board') || q('.go-frame') || q('.sudoku-grid') || q('.kk-grid') || q('.mem-board') || q('.sudoku-board-card');
          return { tbH: tb ? R(tb).h : null, statsTop: stats ? R(stats).top : null, statsH: stats ? R(stats).h : null, boardTop: board ? R(board).top : null,
                   core: stats ? Array.from(stats.querySelectorAll('.stat-pill.tb-core')).filter(e => getComputedStyle(e).display !== 'none').map(e => { const rr = R(e); return { id: e.querySelector('b') ? e.querySelector('b').id : '', top: rr.top, left: rr.left, right: rr.right, w: rr.w }; }) : [],
                   timeTxt: (q('#stat-time') || {}).textContent || null, clock: !!q('#challengeClock') && q('#challengeClock').hidden === false,
                   expanded: tb ? tb.classList.contains('expanded') : false, panelShown: (() => { const p = q('.tb-extra-panel'); return !!p && getComputedStyle(p).display !== 'none' && p.getBoundingClientRect().height > 0; })(),
                   statsSW: stats ? stats.scrollWidth : null, statsCW: stats ? stats.clientWidth : null, sw: document.documentElement.scrollWidth }; }"""

        def _g_delta(a, b, horizontal=True):
            out = {}
            for k in ("tbH", "statsTop", "statsH", "boardTop"):
                va, vb = a.get(k), b.get(k)
                if va is None and vb is None:
                    continue
                if va is None or vb is None or round(vb - va, 2) != 0:
                    out[k] = (va, vb)
            if horizontal:
                ca, cb = a.get("core") or [], b.get("core") or []
                if len(ca) != len(cb):
                    out["coreCount"] = (len(ca), len(cb))
                else:
                    for x, y in zip(ca, cb):
                        for kk in ("top", "left", "right", "w"):
                            if round(y[kk] - x[kk], 2) != 0:
                                out["core:%s:%s" % (x["id"], kk)] = (x[kk], y[kk])
            return out

        def _g_moves(page, g):
            try:
                if g in ("freecell", "klondike"):
                    page.locator("#btn-hint").click(); page.wait_for_timeout(150)
                    if page.locator(".hint-to").count():
                        page.locator(".hint-to").first.click(); page.wait_for_timeout(240)
                elif g == "sudoku":
                    ix = page.evaluate("() => { const e = Array.from(document.querySelectorAll('.s-cell')).filter(x => !x.classList.contains('given'))[0]; return e ? e.dataset.i : null; }")
                    if ix is not None:
                        page.locator(f".s-cell[data-i='{ix}']").click(); page.wait_for_timeout(90)
                        page.locator(".numpad-btn").nth(0).click(); page.wait_for_timeout(150)
                elif g == "minesweeper":
                    page.locator(".ms-cell").nth(40).click(); page.wait_for_timeout(160)
                elif g == "mahjong":
                    p = page.evaluate("() => { const ps = window.__mdTest.pairs(); return ps && ps.length ? ps[0] : null; }")
                    if p:
                        page.locator(f".mj-tile[data-i='{p[0]}']").click(); page.wait_for_timeout(90)
                        page.locator(f".mj-tile[data-i='{p[1]}']").click(); page.wait_for_timeout(380)
                elif g == "gomoku":
                    rc = page.evaluate("() => { const els = Array.from(document.querySelectorAll('.go-pt')).filter(e => !e.querySelector('.go-stone')); const e = els[Math.floor(els.length / 2)]; return e ? [e.dataset.r, e.dataset.c] : null; }")
                    if rc:
                        page.locator(f".go-pt[data-r='{rc[0]}'][data-c='{rc[1]}']").click(); page.wait_for_timeout(420)
            except Exception:
                pass

        g_ctx = browser.new_context(viewport={"width": 1440, "height": 900})
        gp = g_ctx.new_page(); attach(gp, "live-g24"); gp.set_default_timeout(9000)
        gp.goto(LIVE + "freecell.html", wait_until="load"); gp.wait_for_timeout(520)
        g_live = gp.evaluate("""() => { let css = ''; try { for (const s of document.styleSheets) { try { if (s.href && s.href.indexOf('styles.css') >= 0) css = Array.from(s.cssRules).map(r => r.cssText).join(' '); } catch (e) {} } } catch (e) {}
            const stats = document.querySelector('.tb-stats'); const cs = stats ? getComputedStyle(stats) : null; const bt = document.getElementById('stat-time'); const cb = bt ? getComputedStyle(bt) : null;
            return { wrap: !!document.querySelector('.game-toolbar .tb-main') && !!document.querySelector('.game-toolbar .tb-extra-panel'), nowrap: cs ? cs.flexWrap : null, minH: cs ? cs.minHeight : null,
              tabular: cb ? cb.fontVariantNumeric : null, timeMin: cb ? parseFloat(cb.minWidth) : 0, cssRule: css.indexOf('flex-wrap: nowrap') >= 0 && css.indexOf('tabular-nums') >= 0,
              vers: Array.from(document.querySelectorAll('link[rel=stylesheet],script[src]')).map(e => e.getAttribute('href') || e.getAttribute('src')).join(' ') }; }""")
        check(g_cat, "라이브 CSS·구조: v=20261226d · .tb-main/.tb-extra-panel 래퍼 · .tb-stats nowrap+min-height 34px · .stat-pill b tabular-nums + 자리수 고정폭(min-width)",
              ("v=20261226d" in g_live["vers"]) and g_live["wrap"] and g_live["nowrap"] == "nowrap" and g_live["minH"] == "34px"
              and g_live["tabular"] == "tabular-nums" and g_live["timeMin"] > 20 and g_live["cssRule"], str(g_live))
        for gg in ("freecell", "sudoku", "minesweeper", "mahjong", "gomoku"):
            gp.goto(LIVE + gg + ".html?test=1", wait_until="load"); gp.wait_for_timeout(460)
            t0 = time.time()
            a0 = gp.evaluate(GSNAP)
            _g_moves(gp, gg)
            a1 = gp.evaluate(GSNAP)
            rem = 3.05 - (time.time() - t0)
            if rem > 0:
                gp.wait_for_timeout(int(rem * 1000))
            a2 = gp.evaluate(GSNAP)
            d01 = _g_delta(a0, a1); d12 = _g_delta(a1, a2)
            gp.evaluate("() => MD.setChallengeTimer(true)"); gp.wait_for_timeout(620)
            a3 = gp.evaluate(GSNAP)
            d23 = _g_delta(a2, a3)
            gp.evaluate("() => MD.setChallengeTimer(false)"); gp.wait_for_timeout(60)
            a4 = gp.evaluate(GSNAP)
            gp.locator("#btn-tb-more").click(); gp.wait_for_timeout(100)
            a5 = gp.evaluate(GSNAP)
            d45 = _g_delta(a4, a5)
            gp.locator("#btn-tb-more").click(); gp.wait_for_timeout(70)
            time_ok = (a0["timeTxt"] is None) or (a2["timeTxt"] != a0["timeTxt"])
            check(g_cat, f"라이브 1440×900 {gg}: 수 진행 + 3초 경과 + 3분 타임어택 ON + ⋯ 더 보기 — 시간 줄·보드 top 변화 0px · 시간 값 갱신({a0['timeTxt']}→{a2['timeTxt']})",
                  (not d01) and (not d12) and time_ok and (not d23) and a3["clock"] and a5["expanded"] and a5["panelShown"] and (not d45)
                  and a5["sw"] <= 1441 and a0["sw"] <= 1441,
                  str({"d01": d01, "d12": d12, "time": (a0["timeTxt"], a2["timeTxt"]), "d23": d23, "clock": a3["clock"], "d45": d45, "exp": (a5["expanded"], a5["panelShown"])}))
            if gg in ("freecell", "mahjong"):
                gp.evaluate("() => window.scrollTo(0, 0)"); gp.wait_for_timeout(100)
                gp.screenshot(path=str(PROJECT / f"preview-live-20261224g-{gg}-desktop.png"))
        g_ctx.close()

        # 라이브 1024×768: 프리셀 — 최대 자리수 수치(59:59·999·12,345)에서도 상하 흔들림 0
        g2_ctx = browser.new_context(viewport={"width": 1024, "height": 768})
        g2 = g2_ctx.new_page(); attach(g2, "live-g24-1024"); g2.set_default_timeout(9000)
        g2.goto(LIVE + "freecell.html?test=1", wait_until="load"); g2.wait_for_timeout(460)
        b0 = g2.evaluate(GSNAP)
        _g_moves(g2, "freecell")
        g2.wait_for_timeout(900)
        b1 = g2.evaluate(GSNAP)
        g2.evaluate("""() => { const set = (id, t) => { const e = document.getElementById(id); if (e) e.textContent = t; }; set('stat-time', '59:59'); set('stat-moves', '999'); set('stat-game', '게임 #1000000'); }""")
        g2.wait_for_timeout(60)
        b2 = g2.evaluate(GSNAP)
        db01 = _g_delta(b0, b1); db12 = _g_delta(b1, b2, horizontal=False)
        check(g_cat, "라이브 1024×768 freecell: 수 진행·최대 자리수(59:59·999) — 시간 줄·보드 top 변화 0px · 가로 넘침 0",
              (not db01) and (not db12) and b2["sw"] <= 1025 and b2["statsSW"] <= b2["statsCW"] + 1, str((db01, db12)))
        g2_ctx.close()

        # ---- 라이브 20261224h: 다크 모드 스도쿠 숫자/배경 대비 + 라이브 다크 스크린샷 ----
        h_cat = "라이브 20261224h 다크 모드 가시성"
        HCELL = """() => {
          const parse = c => { const m = c.match(/rgba?\\(([^)]+)\\)/); if (!m) return null; const p = m[1].split(',').map(parseFloat); return { r: p[0], g: p[1], b: p[2], a: p.length > 3 ? p[3] : 1 }; };
          const lum = c => { const f = v => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); }; return 0.2126 * f(c.r) + 0.7152 * f(c.g) + 0.0722 * f(c.b); };
          const cr = (a, b) => { const la = lum(a), lb = lum(b); return (Math.max(la, lb) + 0.05) / (Math.min(la, lb) + 0.05); };
          const cells = Array.from(document.querySelectorAll('#dpSudokuBoard .dp-s-cell'));
          const givens = cells.filter(c => c.classList.contains('given'));
          const info = givens.map(c => { const cs = getComputedStyle(c); return { cr: +cr(parse(cs.color), parse(cs.backgroundColor)).toFixed(2), bg: cs.backgroundColor, fg: cs.color }; });
          const g0 = givens[0], e0 = cells.find(c => c.classList.contains('empty'));
          const gcs = g0 ? getComputedStyle(g0) : null, ecs = e0 ? getComputedStyle(e0) : null;
          const boardCs = getComputedStyle(document.querySelector('.dp-sudoku'));
          const vers = Array.from(document.querySelectorAll('link[rel=stylesheet],script[src]')).map(e => e.getAttribute('href') || e.getAttribute('src')).join(' ');
          return { theme: document.documentElement.dataset.theme, body: getComputedStyle(document.body).backgroundColor, boardBg: boardCs.backgroundColor,
                   n: cells.length, givens: givens.length, minG: info.length ? Math.min.apply(null, info.map(x => x.cr)) : 0,
                   gBg: gcs ? gcs.backgroundColor : null, gFg: gcs ? gcs.color : null, gBorder: gcs ? gcs.borderRightColor : null,
                   eBg: ecs ? ecs.backgroundColor : null, eFg: ecs ? ecs.color : null, eCr: (ecs && e0) ? +cr(parse(ecs.color), parse(ecs.backgroundColor)).toFixed(2) : 0,
                   sw: document.documentElement.scrollWidth, vers: vers };
        }"""
        hctx = browser.new_context(viewport={"width": 1440, "height": 900}, color_scheme="dark")
        hp = hctx.new_page(); attach(hp, "live-h24"); hp.set_default_timeout(9000)
        hp.goto(LIVE + "index.html", wait_until="load"); hp.wait_for_timeout(480)
        hp.evaluate("() => { try { localStorage.setItem('md:theme', 'dark'); } catch (e) {} }")
        hp.goto(LIVE + "daily-puzzle.html", wait_until="load"); hp.wait_for_timeout(600)
        hdp = hp.evaluate(HCELL)
        check(h_cat, "라이브 daily-puzzle 다크: v=20261226d 배포 · 판·빈칸 배경 rgb(19,28,46) · 주어진 숫자 흰 글자(rgb(241,245,249)) 대비 최소 ≥7:1 · 흰 배경 아님",
              ("v=20261226d" in hdp["vers"]) and hdp["theme"] == "dark" and hdp["body"] == "rgb(11, 18, 32)" and hdp["boardBg"] == "rgb(19, 28, 46)"
              and hdp["n"] == 81 and hdp["givens"] >= 22 and hdp["minG"] >= 7.0 and hdp["gBg"] == "rgb(24, 35, 58)" and hdp["gFg"] == "rgb(241, 245, 249)"
              and hdp["eBg"] == "rgb(19, 28, 46)" and hdp["eCr"] >= 7.0 and hdp["gBorder"] in ("rgb(51, 69, 106)", "rgb(203, 213, 225)") and hdp["sw"] <= 1441,
              str(hdp)[:420])
        hp.evaluate("() => window.scrollTo(0, 0)"); hp.wait_for_timeout(120)
        hp.screenshot(path=str(PROJECT / "preview-live-20261224h-daily-sudoku-dark.png"))
        hp.goto(LIVE + "guides.html", wait_until="load"); hp.wait_for_timeout(560)
        hgd = hp.evaluate("""() => {
          const parse = c => { const m = c.match(/rgba?\\(([^)]+)\\)/); if (!m) return null; const p = m[1].split(',').map(parseFloat); return { r: p[0], g: p[1], b: p[2] }; };
          const lum = c => { const f = v => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); }; return 0.2126 * f(c.r) + 0.7152 * f(c.g) + 0.0722 * f(c.b); };
          const cr = (a, b) => { const la = lum(a), lb = lum(b); return (Math.max(la, lb) + 0.05) / (Math.min(la, lb) + 0.05); };
          const cells = Array.from(document.querySelectorAll('#gdSudokuGrid .gd-s-cell'));
          const info = cells.map(c => { const cs = getComputedStyle(c); return { cr: +cr(parse(cs.color), parse(cs.backgroundColor)).toFixed(2), bg: cs.backgroundColor }; });
          const m = document.getElementById('gdSudokuMemo'); const ms = getComputedStyle(m);
          return { theme: document.documentElement.dataset.theme, n: cells.length, min: info.length ? Math.min.apply(null, info.map(x => x.cr)) : 0,
                   darkBgs: info.filter(x => x.bg === 'rgb(19, 28, 46)').length, pressed: m.getAttribute('aria-pressed'), hasSvg: !!m.querySelector('svg'),
                   memoFg: ms.color, memoBg: ms.backgroundColor, memoCr: +cr(parse(ms.color), parse(ms.backgroundColor)).toFixed(2), memoTxt: m.textContent.trim() };
        }""")
        check(h_cat, "라이브 guides 다크: 스도쿠 데모 81칸 어두운 칸(rgb(19,28,46)) 위 밝은 숫자 최소 대비 ≥7:1 · 메모 버튼 금색 위 어두운 글자 ≥4.5:1 · 연필 SVG",
              hgd["theme"] == "dark" and hgd["n"] == 81 and hgd["min"] >= 7.0 and hgd["darkBgs"] == 80 and hgd["pressed"] == "true" and hgd["hasSvg"]
              and hgd["memoBg"] == "rgb(251, 191, 36)" and hgd["memoCr"] >= 4.5 and "{ui(" not in hgd["memoTxt"], str(hgd)[:360])
        hctx.close()

        hmctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True, color_scheme="dark")
        hmp = hmctx.new_page(); attach(hmp, "live-h24-mobile"); hmp.set_default_timeout(9000)
        hmp.goto(LIVE + "daily-puzzle.html", wait_until="load"); hmp.wait_for_timeout(620)
        hm = hmp.evaluate(HCELL)
        check(h_cat, "라이브 모바일 390 다크 daily-puzzle(기기 설정 다크로 시작): 주어진 숫자 최소 대비 ≥7:1 · 빈칸 배경 rgb(19,28,46) · 가로 넘침 0",
              hm["theme"] == "dark" and hm["n"] == 81 and hm["givens"] >= 22 and hm["minG"] >= 7.0 and hm["gBg"] == "rgb(24, 35, 58)" and hm["eBg"] == "rgb(19, 28, 46)"
              and hm["eCr"] >= 7.0 and hm["sw"] <= 391, str(hm)[:360])
        hmp.screenshot(path=str(PROJECT / "preview-live-20261224h-daily-sudoku-dark-mobile.png"))
        hmctx.close()

        # ---- 라이브 20261224i: 브랜드·슬로건 전면 적용 — Hey, My Brain! · 잠든 뇌를 깨우다. ----
        i_cat = "라이브 20261224i 브랜드·슬로건"
        ictx = browser.new_context(viewport={"width": 1440, "height": 900})
        ip = ictx.new_page(); attach(ip, "live-i24"); ip.set_default_timeout(9000)
        ip.goto(LIVE, wait_until="load"); ip.wait_for_timeout(620)
        idesk = ip.evaluate("""() => { const st = document.querySelector('.logo-text strong'); const sm = document.querySelector('.logo-text small');
            const lg = document.querySelector('.site-header .logo').getBoundingClientRect(); const nav = document.querySelector('.site-nav').getBoundingClientRect(); const ts = document.getElementById('theme-switch').getBoundingClientRect();
            const h1 = document.querySelector('.home-hero h1'); const ft = document.querySelector('.site-footer');
            const cs = sm ? getComputedStyle(sm) : null;
            return { title: document.title, brand: st ? st.textContent.trim() : '', slogan: sm ? sm.textContent.trim() : '', sloganVis: !!(sm && cs.display !== 'none' && sm.getBoundingClientRect().width > 0),
                     sloganClip: sm ? (sm.scrollWidth > sm.clientWidth + 1) : true, logoRight: Math.round(lg.right), navLeft: Math.round(nav.left), tsRight: Math.round(ts.right),
                     h1: h1 ? h1.textContent.replace(/\\s+/g, ' ').trim() : '', ft: ft ? ft.textContent.replace(/\\s+/g, ' ').trim() : '',
                     siteName: (document.querySelector('meta[property="og:site_name"]') || {}).content || '', ogAlt: (document.querySelector('meta[property="og:image:alt"]') || {}).content || '',
                     mdBrand: window.MD_BRAND || '', hasOld: document.body.innerText.indexOf('MindDeck') >= 0, sw: document.documentElement.scrollWidth }; }""")
        check(i_cat, "라이브 1440 홈: 타이틀·og:site_name = Hey, My Brain! · 슬로건 잠든 뇌를 깨우다. (헤더 부제·히어로 제목·og:image:alt) · 옛 MindDeck 표기 0건",
              "Hey, My Brain!" in idesk["title"] and "잠든 뇌를 깨우다." in idesk["title"] and idesk["siteName"] == "Hey, My Brain!" and idesk["slogan"] == "잠든 뇌를 깨우다." and idesk["sloganVis"] and not idesk["sloganClip"]
              and "Hey, My Brain!" in idesk["h1"] and "잠든 뇌를 깨우다." in idesk["h1"] and "잠든 뇌를 깨우다" in idesk["ogAlt"] and idesk["mdBrand"] == "Hey, My Brain!"
              and "© 2026 Hey, My Brain!" in idesk["ft"] and not idesk["hasOld"], str({k: idesk[k] for k in ("title", "brand", "slogan", "h1")}))
        check(i_cat, "라이브 1440 헤더: Hey, My Brain! + 잠든 뇌를 깨우다. 두 줄 · 메뉴·테마 스위치와 겹침 없음 · 가로 넘침 0",
              idesk["brand"] == "Hey, My Brain!" and idesk["logoRight"] <= idesk["navLeft"] and idesk["tsRight"] <= 1440 and idesk["sw"] <= 1441,
              str({k: idesk[k] for k in ("logoRight", "navLeft", "tsRight", "sw")}))
        ip.evaluate("() => window.scrollTo(0, 0)"); ip.wait_for_timeout(150)
        ip.screenshot(path=str(PROJECT / "preview-live-20261224i-home-desktop.png"))
        # 게임 페이지도 같은 헤더·타이틀
        ip.goto(LIVE + "freecell.html", wait_until="load"); ip.wait_for_timeout(520)
        ifc = ip.evaluate("""() => ({ title: document.title, brand: (document.querySelector('.logo-text strong') || {}).textContent || '', slogan: (document.querySelector('.logo-text small') || {}).textContent || '',
            ft: (document.querySelector('.site-footer-bottom') || {}).textContent || '', hasOld: document.body.innerText.indexOf('MindDeck') >= 0, sw: document.documentElement.scrollWidth })""")
        check(i_cat, "라이브 프리셀: 타이틀 ‘프리셀 (FreeCell) | Hey, My Brain!’ · 헤더 부제·푸터 일관 · 옛 표기 0건 · 가로 넘침 0",
              ifc["title"] == "프리셀 (FreeCell) | Hey, My Brain!" and ifc["brand"] == "Hey, My Brain!" and ifc["slogan"] == "잠든 뇌를 깨우다." and "Hey, My Brain!" in ifc["ft"] and not ifc["hasOld"] and ifc["sw"] <= 1441, str(ifc))
        man2 = ip.evaluate("() => fetch('manifest.json').then(r => r.json()).then(j => ({name: j.name, short: j.short_name, desc: j.description}))")
        check(i_cat, "라이브 manifest.json: name에 잠든 뇌를 깨우다 · short_name Hey, My Brain! · description에 슬로건",
              man2["short"] == "Hey, My Brain!" and "잠든 뇌를 깨우다" in man2["name"] and "잠든 뇌를 깨우다" in man2["desc"], str(man2))
        ictx.close()

        imctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
        imp = imctx.new_page(); attach(imp, "live-i24-mobile"); imp.set_default_timeout(9000)
        imp.goto(LIVE, wait_until="load"); imp.wait_for_timeout(620)
        im = imp.evaluate("""() => { const st = document.querySelector('.logo-text strong'); const lr = st.getBoundingClientRect(); const lg = document.querySelector('.logo').getBoundingClientRect();
            const ts = document.getElementById('theme-switch').getBoundingClientRect(); const h1 = document.querySelector('.home-hero h1'); const hr = h1.getBoundingClientRect(); const hs = getComputedStyle(h1);
            return { brand: st.textContent.trim(), lines: st.getClientRects().length, h: Math.round(lr.height), logoRight: Math.round(lg.right), tsLeft: Math.round(ts.left), tsRight: Math.round(ts.right),
                     h1: h1.textContent.replace(/\\s+/g, ' ').trim(), h1Clip: h1.scrollWidth > h1.clientWidth + 1, h1Right: Math.round(hr.right), h1H: Math.round(hr.height), h1Font: parseFloat(hs.fontSize),
                     hasOld: document.body.innerText.indexOf('MindDeck') >= 0, sw: document.documentElement.scrollWidth }; }""")
        check(i_cat, "라이브 모바일 390 홈: 헤더 Hey, My Brain! 한 줄 · 히어로 ‘Hey, My Brain! · 잠든 뇌를 깨우다.’ 잘림·넘침 0 · 옛 표기 0건",
              im["brand"] == "Hey, My Brain!" and im["lines"] == 1 and im["h"] <= 24 and im["logoRight"] <= im["tsLeft"] and im["tsLeft"] >= 0 and im["tsRight"] <= 390
              and "Hey, My Brain!" in im["h1"] and "잠든 뇌를 깨우다." in im["h1"] and not im["h1Clip"] and im["h1Right"] <= 390 and im["h1H"] <= im["h1Font"] * 1.3 * 2 + 6
              and not im["hasOld"] and im["sw"] <= 391, str(im))
        imp.screenshot(path=str(PROJECT / "preview-live-20261224i-home-mobile.png"))
        imp.locator("#nav-toggle").tap(); imp.wait_for_timeout(380)
        idr = imp.evaluate("""() => { const b = document.querySelector('.sidebar-brand'); const sm = b ? b.querySelector('small') : null;
            return { brand: b ? b.querySelector('strong').textContent.trim() : '', slogan: sm ? sm.textContent.trim() : '', vis: !!(sm && getComputedStyle(sm).display !== 'none' && sm.getBoundingClientRect().width > 0),
                     clip: b ? (b.scrollWidth > b.clientWidth + 1 || (sm && sm.scrollWidth > sm.clientWidth + 1)) : true, right: b ? Math.round(b.getBoundingClientRect().right) : -1,
                     closeLeft: Math.round(document.querySelector('.sidebar-close').getBoundingClientRect().left) }; }""")
        check(i_cat, "라이브 모바일 드로어: Hey, My Brain! + 잠든 뇌를 깨우다. 두 줄 · 닫기 버튼과 겹침·잘림 없음",
              idr["brand"] == "Hey, My Brain!" and idr["slogan"] == "잠든 뇌를 깨우다." and idr["vis"] and not idr["clip"] and idr["right"] <= idr["closeLeft"], str(idr))
        imctx.close()

        # ---- 라이브 20261225b: 홈 태그라인 문구 교체 — 가볍게 즐기는 두뇌 게임 12종, 막힐 때는 차근차근 이유까지. ----
        t_cat = "라이브 20261225b 태그라인"
        TAG_NEW = "가볍게 즐기는 두뇌 게임 12종, 막힐 때는 차근차근 이유까지."
        tctx = browser.new_context(viewport={"width": 1440, "height": 900})
        tp = tctx.new_page(); attach(tp, "live-25a"); tp.set_default_timeout(9000)
        tp.goto(LIVE, wait_until="load"); tp.wait_for_timeout(620)
        td = tp.evaluate("""() => { const t = document.querySelector('.home-tagline'); const r = t ? t.getBoundingClientRect() : null; const cs = t ? getComputedStyle(t) : null;
            return { tag: t ? t.textContent.trim() : '', clip: t ? (t.scrollWidth > t.clientWidth + 1) : true, right: r ? Math.round(r.right) : -1,
                     vis: !!(t && cs.display !== 'none' && r.width > 0), old: document.body.innerText.indexOf('잠깐 쉬어가는 한 판') >= 0,
                     vers: Array.from(document.querySelectorAll('link[rel=stylesheet],script[src]')).map(e => e.getAttribute('href') || e.getAttribute('src')).join(' '),
                     kicker: (document.getElementById('quickKicker') || {}).textContent || '', sw: document.documentElement.scrollWidth }; }""")
        check(t_cat, "라이브 1440 홈: 태그라인 ‘가볍게 즐기는 두뇌 게임 12종, 막힐 때는 차근차근 이유까지.’ 표시·잘림 없음 · 옛 태그라인 0건 · v=20261226d 반영 · ‘지금 바로 한 판’ 유지",
              td["tag"] == TAG_NEW and td["vis"] and not td["clip"] and td["right"] <= 1440 and not td["old"] and "v=20261226d" in td["vers"] and "지금 바로 한 판" in td["kicker"] and td["sw"] <= 1441, str(td))
        sw_txt = tp.evaluate("() => fetch('sw.js').then(r => r.text())")
        check(t_cat, "라이브 sw.js 캐시 버전 20261226d", "const VERSION = '20261226d'" in sw_txt, sw_txt[:80])
        og_bytes = tp.evaluate("() => fetch('assets/og-cover.png', {cache: 'no-store'}).then(r => r.blob()).then(b => b.size)")
        check(t_cat, "라이브 OG 이미지(og-cover.png) 재생성 반영 · 1200×630 PNG", isinstance(og_bytes, int) and og_bytes > 20000, str(og_bytes))
        tp.evaluate("() => window.scrollTo(0, 0)"); tp.wait_for_timeout(150)
        tp.screenshot(path=str(PROJECT / "preview-live-20261225c-home-desktop.png"))
        tctx.close()

        tmctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
        tmp = tmctx.new_page(); attach(tmp, "live-25a-mobile"); tmp.set_default_timeout(9000)
        tmp.goto(LIVE, wait_until="load"); tmp.wait_for_timeout(620)
        tm = tmp.evaluate("""() => { const t = document.querySelector('.home-tagline'); const r = t ? t.getBoundingClientRect() : null;
            return { tag: t ? t.textContent.trim() : '', clip: t ? (t.scrollWidth > t.clientWidth + 1) : true, right: r ? Math.round(r.right) : -1, h: r ? Math.round(r.height) : 0,
                     vis: !!(t && r.width > 0), old: document.body.innerText.indexOf('잠깐 쉬어가는 한 판') >= 0, sw: document.documentElement.scrollWidth }; }""")
        check(t_cat, "라이브 모바일 390 홈: 새 태그라인 표시·잘림 없음·화면 안 · 옛 태그라인 0건 · 가로 넘침 0",
              tm["tag"] == TAG_NEW and tm["vis"] and not tm["clip"] and tm["right"] <= 390 and not tm["old"] and tm["sw"] <= 391, str(tm))
        tmp.screenshot(path=str(PROJECT / "preview-live-20261225c-home-mobile.png"))
        tmctx.close()

        # ================= 라이브 20261225c: 카드 뒤집기 애니메이션 · 자동 이동 완화 · 스파이더 클릭 버그 · 클리어 판 중복 방지 =================
        f_cat = "라이브 20261225c 뒤집기·자동이동"
        EASE_NEW = "cubic-bezier(0.3, 0.55, 0.22, 1)"
        fctx = browser.new_context(viewport={"width": 1440, "height": 900})
        fp = fctx.new_page(); attach(fp, "live-25c"); fp.set_default_timeout(9000)
        fp.goto(LIVE + "klondike.html?test=1", wait_until="load"); fp.wait_for_timeout(520)
        fp.evaluate("() => { localStorage.setItem('md:autofound','false'); localStorage.setItem('md:autocomplete','false'); localStorage.removeItem('md:klondike:save'); }")
        fp.evaluate("""() => { const C = (r, s, f) => ({ r: r, s: s, faceUp: f !== false });
            window.__mdTest.setState({ found: [0,0,0,0], stock: [], waste: [],
              tab: [[C(10,0,false), C(5,0), C(4,1), C(3,3)], [C(6,1)], [C(12,0)], [C(9,1)], [C(9,2)], [C(9,3)], [C(2,0)]] }); }""")
        fp.wait_for_timeout(260)
        fp.locator('#tabRow .col[data-c="0"] .playing-card[data-i="1"]').click(position={"x": 22, "y": 14})
        fp.wait_for_timeout(55)
        frv = fp.evaluate("""() => { const c = document.querySelector('#tabRow .col[data-c="0"] .playing-card'); const cov = c ? c.querySelector('.card-flip-cover') : null;
            const cs = c ? getComputedStyle(c) : null; const cvs = cov ? getComputedStyle(cov) : null; const fl = document.querySelector('.playing-card.flipping');
            return { cls: c ? c.className : '', anim: cs ? cs.animationName : '', dur: cs ? cs.animationDuration : '', cover: !!cov, coverAnim: cvs ? cvs.animationName : '', coverDur: cvs ? cvs.animationDuration : '',
                     flipN: document.querySelectorAll('.playing-card.flipping').length, tr: fl ? fl.style.transition : '' }; }""")
        check(f_cat, "라이브 클론다이크 열 뒷면→앞면: 2단계 3D 플립(cardFlipReveal 0.36s · 뒷면 커버 cardFlipCoverHide) + 이동 카드 FLIP 720ms · 새 이징",
              ("card-reveal" in frv["cls"]) and frv["anim"] == "cardFlipReveal" and frv["dur"] == "0.36s" and frv["cover"] and frv["coverAnim"] == "cardFlipCoverHide"
              and frv["flipN"] >= 3 and "720ms" in frv["tr"] and EASE_NEW in frv["tr"], str(frv))
        fp.screenshot(path=str(PROJECT / "preview-live-20261225c-klondike-reveal-flip.png"))
        fp.wait_for_timeout(470)
        frv2 = fp.evaluate("""() => { const c = document.querySelector('#tabRow .col[data-c="0"] .playing-card'); return { cls: c.className, cover: !!c.querySelector('.card-flip-cover'), anim: getComputedStyle(c).animationName }; }""")
        check(f_cat, "라이브 클론다이크 열 공개 플립 종료: .card-reveal·뒷면 커버 제거 · 앞면 유지", "card-reveal" not in frv2["cls"] and not frv2["cover"] and frv2["anim"] == "none", str(frv2))

        fp.evaluate("""() => { const C = (r, s, f) => ({ r: r, s: s, faceUp: f !== false });
            window.__mdTest.setState({ found: [0,0,0,0], stock: [C(2,0,false), C(13,1,false), C(12,2,false)], waste: [],
              tab: [[C(5,0)], [C(6,1)], [C(7,2)], [C(8,3)], [C(9,0)], [C(10,1)], [C(11,2)]] }); }""")
        fp.wait_for_timeout(240)
        fp.locator(".stock-pile").click(); fp.wait_for_timeout(55)
        fdr = fp.evaluate("""() => Array.from(document.querySelectorAll('.waste-pile .playing-card')).map(c => { const cs = getComputedStyle(c); const cov = c.querySelector('.card-flip-cover');
            return { cls: c.className, anim: cs.animationName, dur: cs.animationDuration, delay: cs.animationDelay, dx: c.style.getPropertyValue('--fd-dx'), cover: !!cov,
                     coverAnim: cov ? getComputedStyle(cov).animationName : '', z: c.style.zIndex }; })""")
        check(f_cat, "라이브 클론다이크 덱→버린 더미 1장 뽑기: cardFlipDraw 0.38s · 덱 자리에서 날아오며 뒤집힘(--fd-dx 음수) · 뒷면 커버 · z 96",
              len(fdr) == 1 and "card-flip-draw" in fdr[0]["cls"] and fdr[0]["anim"] == "cardFlipDraw" and fdr[0]["dur"] == "0.38s" and fdr[0]["delay"] == "0s"
              and fdr[0]["cover"] and fdr[0]["coverAnim"] == "cardFlipCoverHide" and fdr[0]["dx"].startswith("-") and int(fdr[0]["z"] or "0") >= 96, str(fdr))
        fp.screenshot(path=str(PROJECT / "preview-live-20261225c-klondike-draw-flip.png"))
        fp.wait_for_timeout(520)
        fdr2 = fp.evaluate("""() => { const c = document.querySelector('.waste-pile .playing-card'); return { cls: c.className, cover: !!c.querySelector('.card-flip-cover'), dx: c.style.getPropertyValue('--fd-dx') }; }""")
        check(f_cat, "라이브 클론다이크 뽑기 뒤집기 종료: card-flip-draw·커버·변수 정리 · 버린 더미 유지", "card-flip-draw" not in fdr2["cls"] and not fdr2["cover"] and fdr2["dx"] == "", str(fdr2))

        # 3장 뽑기 순차 시차
        fp.evaluate("() => document.getElementById('btn-draw3').click()"); fp.wait_for_timeout(240)
        fp.evaluate("() => { localStorage.setItem('md:autofound','false'); localStorage.setItem('md:autocomplete','false'); }")
        fp.evaluate("""() => { const C = (r, s, f) => ({ r: r, s: s, faceUp: f !== false });
            window.__mdTest.setState({ found: [0,0,0,0], stock: [C(2,0,false), C(11,1,false), C(12,2,false), C(13,3,false), C(9,0,false), C(8,1,false)], waste: [],
              tab: [[C(5,0)], [C(6,1)], [C(7,2)], [C(8,3)], [C(9,1)], [C(10,1)], [C(11,2)]] }); }""")
        fp.wait_for_timeout(240)
        fp.locator(".stock-pile").click(); fp.wait_for_timeout(55)
        fd3 = fp.evaluate("""() => Array.from(document.querySelectorAll('.waste-pile .playing-card')).map(c => ({ cls: c.className, delay: getComputedStyle(c).animationDelay, dx: c.style.getPropertyValue('--fd-dx') }))""")
        check(f_cat, "라이브 클론다이크 3장 뽑기: 3장 모두 cardFlipDraw · 60ms 시차(0/0.06/0.12s) · 순서대로 더 멀리서 출발",
              len(fd3) == 3 and all("card-flip-draw" in x["cls"] for x in fd3) and [x["delay"] for x in fd3] == ["0s", "0.06s", "0.12s"]
              and float(fd3[2]["dx"].replace("px", "")) < float(fd3[1]["dx"].replace("px", "")) < float(fd3[0]["dx"].replace("px", "")), str(fd3))
        fp.screenshot(path=str(PROJECT / "preview-live-20261225c-klondike-draw3-flip.png"))
        fp.wait_for_timeout(760)

        # 클리어 판 중복 방지: 이동→클리어→다른 페이지→재진입
        fp.evaluate("() => { document.getElementById('btn-draw1').click(); localStorage.setItem('md:autofound','false'); localStorage.setItem('md:autocomplete','false'); }")
        fp.wait_for_timeout(260)
        kd_seed = fp.evaluate("() => window.__mdTest.state().seed")
        fp.evaluate("""() => { const C = (r, s, f) => ({ r: r, s: s, faceUp: f !== false });
            window.__mdTest.setState({ found: [0,0,0,0], stock: [], waste: [], tab: [[C(5,0)], [C(6,1)], [C(7,2)], [C(8,3)], [C(9,0)], [C(10,1)], [C(11,2)]] }); }""")
        fp.wait_for_timeout(240)
        fp.evaluate("() => window.__mdTest.move({ z: 't', c: 0, i: 0 }, { z: 't', c: 1 })"); fp.wait_for_timeout(140)
        kd_had_save = fp.evaluate("() => !!localStorage.getItem('md:klondike:save')")
        fp.evaluate("() => window.__mdTest.win()"); fp.wait_for_timeout(160)
        kd_gone = fp.evaluate("() => ({ save: localStorage.getItem('md:klondike:save'), prog: !!(JSON.parse(localStorage.getItem('md:progress') || '{}').klondike), cleared: MD.seedWasCleared('klondike', %d) })" % kd_seed)
        fp.goto(LIVE + "index.html", wait_until="load"); fp.wait_for_timeout(480)
        fp.goto(LIVE + "klondike.html?test=1", wait_until="load"); fp.wait_for_timeout(520)
        kd_re = fp.evaluate("""() => { const s = window.__mdTest.state(); const dn = MD.dailyNumber('klondike'); const msg = document.getElementById('status-msg').textContent;
            return { seed: s.seed, daily: !!s.daily, moves: s.moves, dn: dn, save: !!localStorage.getItem('md:klondike:save'), msg: msg }; }""")
        check(f_cat, "라이브 클론다이크 클리어 → 다른 페이지 → 재진입: save·progress 삭제 · 방금 깬 판(#%d)이 아니라 새 판(moves 0 · 이어하기 아님)" % kd_seed,
              kd_had_save and kd_gone["save"] is None and (not kd_gone["prog"]) and kd_gone["cleared"]
              and kd_re["seed"] != kd_seed and kd_re["moves"] == 0 and (not kd_re["save"]) and "이어서" not in kd_re["msg"]
              and ((kd_re["daily"] and kd_re["seed"] == kd_re["dn"]) or ((not kd_re["daily"]) and kd_re["seed"] != kd_re["dn"])), str(kd_re))
        fp.screenshot(path=str(PROJECT / "preview-live-20261225c-klondike-desktop.png"))
        fp.evaluate("() => { localStorage.removeItem('md:klondike:save'); localStorage.removeItem('md:klondike:cleared'); localStorage.removeItem('md:klondike:draw'); }")

        # 스파이더: 4수트 배분 고유 id · 탭 이동 정상(카드가 새로 깔리듯 날아오지 않음) · 자동 저장 복원 뒤에도 정상
        sp_js = fp.evaluate("() => fetch('js/spider.js', {cache:'no-store'}).then(r => r.text())")
        check(f_cat, "라이브 배포 js/spider.js: 카드 고유 id('ABCD'[s]+r+'-run'+run / '-r' 복원 / '-tut' 배우기) · 옛 충돌 id('-s') 제거",
              "-run" in sp_js and "'-r' + (++uidSeq)" in sp_js and "'-tut'" in sp_js and "+ '-s'" not in sp_js and "+ c.r + '-s'" not in sp_js, f"len={len(sp_js)}")
        fp.goto(LIVE + "spider.html?test=1", wait_until="load"); fp.wait_for_timeout(500)
        try: fp.wait_for_function("() => !window.__mdTest.dealing() && document.querySelectorAll('.deal-fly').length === 0", timeout=7000)
        except Exception: pass
        fp.wait_for_timeout(200)
        fp.evaluate("() => { localStorage.removeItem('md:spider:save'); document.getElementById('btn-suit4').click(); }")
        try: fp.wait_for_function("() => !window.__mdTest.dealing() && document.querySelectorAll('.deal-fly').length === 0", timeout=7000)
        except Exception: pass
        fp.wait_for_timeout(200)
        DUPS_LIVE = "() => { const m = {}; let dup = 0, n = 0; for (const e of document.querySelectorAll('#tabRow .playing-card')) { const u = e.dataset.uid; if (!u) continue; n++; if (m[u]) dup++; m[u] = 1; } return { dup: dup, n: n }; }"
        sdup = fp.evaluate(DUPS_LIVE)
        CANDS_LIVE = """() => { const s = window.__mdTest.state(); const isSeq=(col,i)=>{ if(i<0||i>=col.length||!col[i].faceUp)return false; for(let k=i;k<col.length-1;k++){ if(!col[k+1].faceUp)return false; if(col[k].s!==col[k+1].s)return false; if(col[k].r!==col[k+1].r+1)return false;} return true; };
            const canDrop=(c,col)=>col.length?(col[col.length-1].faceUp&&col[col.length-1].r===c.r+1):true;
            for(let c=0;c<10;c++){const col=s.tab[c];for(let i=0;i<col.length;i++){if(!isSeq(col,i))continue;for(let d=0;d<10;d++){if(d===c)continue;if(!canDrop(col[i],s.tab[d]))continue;if(s.tab[d].length===0&&i===0)continue;return {c:c,i:i,d:d,len:col.length-i,r:col[i].r,s:col[i].s,dstOldLen:s.tab[d].length};}}} return null; }"""
        sc = fp.evaluate(CANDS_LIVE)
        ssp1 = None
        if sc:
            fp.locator(f'#tabRow .col[data-c="{sc["c"]}"] .playing-card[data-i="{sc["i"]}"]').click(position={"x": 20, "y": 12})
            fp.wait_for_timeout(90)
            ssp1 = fp.evaluate("""(c) => { const s = window.__mdTest.state(); return { moves: s.moves, flipping: document.querySelectorAll('.playing-card.flipping').length, dealFly: document.querySelectorAll('.deal-fly').length,
                srcLen: s.tab[c.c].length, dstLen: s.tab[c.d].length, dstTop: s.tab[c.d][s.tab[c.d].length - 1], tr: (document.querySelector('.playing-card.flipping') || {style:{}}).style.transition }; }""", sc)
            fp.screenshot(path=str(PROJECT / "preview-live-20261225c-spider-4suit-tap.png"))
            fp.wait_for_timeout(860)
        check(f_cat, "라이브 스파이더 4수트 배분: 카드 54장 data-uid 중복 0(수정 전 다수 충돌) · 원클릭 이동이 옮긴 묶음만 720ms FLIP(deal-fly 0 · 41장 난무 없음) · 상태 이동 유지",
              sdup["dup"] == 0 and sdup["n"] == 54 and sc is not None and ssp1 is not None and ssp1["moves"] == 1 and ssp1["flipping"] == sc["len"]
              and ssp1["dealFly"] == 0 and ssp1["srcLen"] == sc["i"] and ssp1["dstTop"]["r"] == sc["r"] and ssp1["dstLen"] == sc["dstOldLen"] + sc["len"]
              and "720ms" in (ssp1["tr"] or ""), f"dup={sdup} cand={sc} after={ssp1}")
        # 자동 저장 복원 뒤에도 id 중복 0 · 탭 이동 정상
        fp.evaluate("() => { try { localStorage.setItem('md:autofound','false'); } catch (e) {} }")
        fp.reload(wait_until="load"); fp.wait_for_timeout(620)
        sdup2 = fp.evaluate(DUPS_LIVE)
        smv0 = fp.evaluate("() => window.__mdTest.state().moves")
        sc2 = fp.evaluate(CANDS_LIVE)
        ssp2 = None
        if sc2:
            fp.locator(f'#tabRow .col[data-c="{sc2["c"]}"] .playing-card[data-i="{sc2["i"]}"]').click(position={"x": 20, "y": 12})
            fp.wait_for_timeout(90)
            ssp2 = fp.evaluate("""() => ({ moves: window.__mdTest.state().moves, flipping: document.querySelectorAll('.playing-card.flipping').length, dealFly: document.querySelectorAll('.deal-fly').length })""")
            fp.wait_for_timeout(860)
        check(f_cat, "라이브 스파이더 자동 저장 복원(새로고침) 뒤: data-uid 중복 0 · 카드 탭 시 옮긴 묶음만 FLIP(복원 전 41장 난무 버그 재발 없음) · moves 진행",
              sdup2["dup"] == 0 and sdup2["n"] == 54 and sc2 is not None and ssp2 is not None and smv0 >= 1 and ssp2["moves"] == smv0 + 1
              and ssp2["flipping"] == sc2["len"] and ssp2["dealFly"] == 0, f"dup={sdup2} mv0={smv0} after={ssp2}")
        fp.evaluate("() => { localStorage.removeItem('md:spider:save'); localStorage.removeItem('md:spider:cleared'); localStorage.removeItem('md:progress'); }")
        fctx.close()

        # 모바일 390 터치: 클론다이크 뽑기 뒤집기 + 열 공개 뒤집기 스크린샷
        fmctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
        fmp = fmctx.new_page(); attach(fmp, "live-25c-m"); fmp.set_default_timeout(9000)
        fmp.goto(LIVE + "klondike.html?test=1", wait_until="load"); fmp.wait_for_timeout(520)
        fmp.evaluate("() => { localStorage.setItem('md:autofound','false'); localStorage.setItem('md:autocomplete','false'); localStorage.removeItem('md:klondike:save'); }")
        fmp.evaluate("""() => { const C = (r, s, f) => ({ r: r, s: s, faceUp: f !== false });
            window.__mdTest.setState({ found: [0,0,0,0], stock: [C(2,0,false), C(13,1,false), C(12,2,false)], waste: [],
              tab: [[C(10,0,false), C(5,0), C(4,1), C(3,3)], [C(6,1)], [C(12,0)], [C(9,1)], [C(9,2)], [C(9,3)], [C(2,0)]] }); }""")
        fmp.wait_for_timeout(240)
        fmp.locator(".stock-pile").tap(); fmp.wait_for_timeout(70)
        fmd = fmp.evaluate("""() => { const c = document.querySelector('.waste-pile .playing-card'); if (!c) return null; const cs = getComputedStyle(c);
            return { cls: c.className, anim: cs.animationName, dur: cs.animationDuration, cover: !!c.querySelector('.card-flip-cover'), dx: c.style.getPropertyValue('--fd-dx') }; }""")
        check(f_cat, "라이브 모바일 390 터치: 클론다이크 덱 탭 → 버린 더미 카드가 날아오며 뒤집힘(cardFlipDraw 0.38s · 뒷면 커버)",
              fmd is not None and "card-flip-draw" in fmd["cls"] and fmd["anim"] == "cardFlipDraw" and fmd["dur"] == "0.38s" and fmd["cover"] and fmd["dx"].startswith("-"), str(fmd))
        fmp.screenshot(path=str(PROJECT / "preview-live-20261225c-klondike-mobile-draw.png"))
        fmp.wait_for_timeout(560)
        fmp.locator('#tabRow .col[data-c="0"] .playing-card[data-i="1"]').tap(position={"x": 22, "y": 14}); fmp.wait_for_timeout(70)
        fmr = fmp.evaluate("""() => { const c = document.querySelector('#tabRow .col[data-c="0"] .playing-card'); const cs = c ? getComputedStyle(c) : null;
            return { cls: c ? c.className : '', anim: cs ? cs.animationName : '', cover: !!(c && c.querySelector('.card-flip-cover')), flipN: document.querySelectorAll('.playing-card.flipping').length }; }""")
        check(f_cat, "라이브 모바일 390 터치: 클론다이크 카드 탭 이동 → 아래 뒷면 카드 2단계 3D 플립(cardFlipReveal 0.36s + 뒷면 커버) · 이동 카드 FLIP",
              ("card-reveal" in fmr["cls"]) and fmr["anim"] == "cardFlipReveal" and fmr["cover"] and fmr["flipN"] >= 3, str(fmr))
        fmp.screenshot(path=str(PROJECT / "preview-live-20261225c-klondike-mobile-reveal.png"))
        fmp.wait_for_timeout(820)
        fmp.screenshot(path=str(PROJECT / "preview-live-20261225c-klondike-mobile.png"))
        fmctx.close()

        # ---- 라이브 20261225d: 모바일 가로 몰입 뷰에서 클론다이크 클리어 팝업 상하 잘림 0 · 3버튼 클릭 가능 ----
        d_cat = "라이브 20261225d 가로모드 클리어 팝업"
        for (lw, lh) in [(844, 390), (667, 375)]:
            lctx = browser.new_context(viewport={"width": lw, "height": lh}, device_scale_factor=2, is_mobile=True, has_touch=True)
            lp = lctx.new_page(); attach(lp, f"live-25d-{lw}"); lp.set_default_timeout(9000)
            lp.goto(LIVE + "klondike.html?test=1", wait_until="load"); lp.wait_for_timeout(520)
            lp.evaluate("() => window.__mdTest.win()")
            lp.wait_for_timeout(2080)
            ltoast = lp.evaluate("""() => { const t = document.getElementById('badgeToast'); if (!t) return null; const r = t.getBoundingClientRect();
                const c = document.querySelector('#overlay .overlay-card'); const cr = c ? c.getBoundingClientRect() : null;
                return { show: t.classList.contains('show'), top: Math.round(r.top), bottom: Math.round(r.bottom),
                  overlapCard: cr ? !(r.bottom <= cr.top + 1 || r.top >= cr.bottom - 1 || r.right <= cr.left + 1 || r.left >= cr.right - 1) : null }; }""")
            lp.wait_for_timeout(650)
            lm = lp.evaluate("""() => { const ov = document.getElementById('overlay'); const card = ov.querySelector('.overlay-card'); if (!card) return null;
                const r = card.getBoundingClientRect();
                const btns = Array.from(ov.querySelectorAll('.overlay-actions button')).map(b => { const q = b.getBoundingClientRect(); const hit = document.elementFromPoint(q.left + q.width / 2, q.top + q.height / 2);
                  return { t: b.textContent.trim(), top: Math.round(q.top), bottom: Math.round(q.bottom), inView: q.top >= 0 && q.bottom <= innerHeight && q.left >= 0 && q.right <= innerWidth, clickable: !!hit && (hit === b || b.contains(hit)) }; });
                return { vw: innerWidth, vh: innerHeight, top: Math.round(r.top), bottom: Math.round(r.bottom), left: Math.round(r.left), right: Math.round(r.right),
                  scrollH: card.scrollHeight, clientH: card.clientHeight, overflowY: getComputedStyle(card).overflowY, best: !!ov.querySelector('.ov-best'),
                  title: (ov.querySelector('h3') || {}).textContent || '', btns: btns, docSW: document.documentElement.scrollWidth }; }""")
            check(d_cat, f"클론다이크 클리어(오늘의 도전 · 새 최고 기록 · 배지): {lw}×{lh} 카드 상하 잘림 0 · 스크롤 없이 한 화면 · 4버튼 모두 화면 안 클릭 가능 · 넘침 0",
                  lm is not None and lm["top"] >= 0 and lm["bottom"] <= lh and lm["left"] >= 0 and lm["right"] <= lw and lm["scrollH"] <= lm["clientH"] + 1
                  and lm["overflowY"] == "auto" and lm["best"] and lm["title"] == "클리어!" and [b["t"] for b in lm["btns"]] == ["새 게임", "이 게임 한 번 더", "결과 공유", "취소"]
                  and all(b["inView"] and b["clickable"] for b in lm["btns"]) and lm["docSW"] <= lw, str(lm))
            check(d_cat, f"배지 획득 토스트(첫 승리): {lw}×{lh} 화면 맨 위 · 클리어 팝업 제목 가리지 않음",
                  ltoast is not None and ltoast["show"] and ltoast["top"] >= 0 and ltoast["bottom"] <= lm["top"] and (not ltoast["overlapCard"]), str(ltoast))
            lp.screenshot(path=str(PROJECT / (f"preview-live-20261225d-klondike-clear-landscape-{lw}x{lh}.png")))
            lp.locator("#overlay button", has_text="취소").click(); lp.wait_for_timeout(350)
            lp.evaluate("() => window.MD.showEndBanner()"); lp.wait_for_timeout(350)
            lbn = lp.evaluate("""() => { const el = document.getElementById('endBanner'); if (!el || el.hidden) return null; const c = el.querySelector('.eb-card'); const r = c.getBoundingClientRect();
                const btns = Array.from(el.querySelectorAll('.eb-actions button')).filter(b => !b.hidden).map(b => { const q = b.getBoundingClientRect(); const hit = document.elementFromPoint(q.left + q.width / 2, q.top + q.height / 2);
                  return { t: b.textContent.trim(), inView: q.top >= 0 && q.bottom <= innerHeight && q.left >= 0 && q.right <= innerWidth, clickable: !!hit && (hit === b || b.contains(hit)) }; });
                return { top: Math.round(r.top), bottom: Math.round(r.bottom), scrollH: c.scrollHeight, clientH: c.clientHeight, btns: btns }; }""")
            check(d_cat, f"종료 배너: {lw}×{lh} 카드 상하 잘림 0 · 3버튼 화면 안 클릭 가능",
                  lbn is not None and lbn["top"] >= 0 and lbn["bottom"] <= lh and lbn["scrollH"] <= lbn["clientH"] + 1
                  and [b["t"] for b in lbn["btns"]] == ["새 게임", "이 게임 한 번 더", "취소"] and all(b["inView"] and b["clickable"] for b in lbn["btns"]), str(lbn))
            if lw == 844:
                lp.screenshot(path=str(PROJECT / "preview-live-20261225d-endbanner-landscape.png"))
            lp.evaluate("() => window.MD.openBadgeModal()"); lp.wait_for_timeout(300)
            lbm = lp.evaluate("""() => { const el = document.getElementById('badgeModal'); if (!el || el.hidden) return null; const c = el.querySelector('.badge-card'); const r = c.getBoundingClientRect();
                return { top: Math.round(r.top), bottom: Math.round(r.bottom), left: Math.round(r.left), right: Math.round(r.right), scrollH: c.scrollHeight, clientH: c.clientHeight, items: el.querySelectorAll('#badgeGrid .bm-item').length }; }""")
            check(d_cat, f"내 배지 모달: {lw}×{lh} 카드 상하 잘림 0 · 12종 · 스크롤 없이 한 화면",
                  lbm is not None and lbm["top"] >= 0 and lbm["bottom"] <= lh and lbm["left"] >= 0 and lbm["right"] <= lw and lbm["items"] == 12 and lbm["scrollH"] <= lbm["clientH"] + 1, str(lbm))
            if lw == 844:
                lp.screenshot(path=str(PROJECT / "preview-live-20261225d-badge-modal-landscape.png"))
            lctx.close()

        # ---- 라이브 20261225e: 웹앱·파비콘·홈 화면 아이콘 3안(아이보리 타일 & 스페이드) ----
        import hashlib, io, struct
        from PIL import Image
        e_cat = "라이브 20261225e 아이콘 3안"
        E_VER = "20261226d"
        PNG_SIG = b"\x89PNG\r\n\x1a\n"
        icon_files = [("assets/icon-512.png", (512, 512), "image/png"), ("assets/icon-192.png", (192, 192), "image/png"),
                      ("assets/apple-touch-icon.png", (180, 180), "image/png"), ("assets/favicon.svg", None, "image/svg+xml")]
        live_icon = {}
        for rel, dims, ctype in icon_files:
            try:
                st, hd, body = http_get(LIVE + rel + "?v=" + E_VER)
            except Exception as ex:
                st, hd, body = 0, {}, str(ex).encode()
            local = (PROJECT / rel).read_bytes()
            ct = (hd.get("content-type") or "").split(";")[0].strip()
            dims_ok = True
            if dims is not None:
                dims_ok = body[:8] == PNG_SIG and len(body) >= 24 and struct.unpack(">II", body[16:24]) == dims
            svg_ok = True
            if rel.endswith(".svg"):
                tx = body.decode("utf-8", "ignore")
                svg_ok = 'viewBox="0 0 64 64"' in tx and "M32 22.2" in tx and "M38.8 21.4" in tx and "#c81e3a" not in tx
            live_icon[rel] = body
            check(e_cat, f"{rel}?v={E_VER}: HTTP 200 · {ctype} · 로컬 파일과 바이트 일치" + (f" · {dims[0]}×{dims[1]}" if dims else " · 3안 64×64 벡터(스페이드·스파크)"),
                  st == 200 and ct == ctype and body == local and dims_ok and svg_ok,
                  f"status={st} ct={ct} len={len(body)} local={len(local)} sha={hashlib.sha256(body).hexdigest()[:12]}")
        png_ok, png_detail = False, ""
        try:
            im = Image.open(io.BytesIO(live_icon["assets/icon-512.png"])).convert("RGB")
            px = {"bg": im.getpixel((18, 18)), "bg_br": im.getpixel((494, 494)), "tile": im.getpixel((150, 150)),
                  "spade": im.getpixel((252, 280)), "spark": im.getpixel((310, 192))}
            png_ok = (px["bg"][1] > px["bg"][0] + 30 and px["bg_br"][1] < px["bg"][1] - 25
                      and px["tile"][0] > 225 and px["tile"][1] > 220 and 60 < px["spade"][1] < 120
                      and px["spark"][0] > 200 and px["spark"][0] - px["spark"][2] > 70)
            png_detail = str(px)
        except Exception as ex:
            png_detail = str(ex)
        check(e_cat, "icon-512.png 라이브 픽셀: 딥 포레스트 그린 배경(그라데이션) · 아이보리 타일 · 에메랄드 스페이드 · 금빛 스파크",
              png_ok, png_detail)
        try:
            st, hd, mbody = http_get(LIVE + "manifest.json?v=" + E_VER)
            lman = json.loads((PROJECT / "manifest.json").read_text(encoding="utf-8"))
            lman_live = json.loads(mbody.decode("utf-8")) if st == 200 else {}
            got_icons = [(i.get("src"), i.get("sizes"), i.get("purpose")) for i in lman_live.get("icons", [])]
            exp_icons = [("assets/favicon.svg", "any", "any"), ("assets/icon-192.png", "192x192", "any"), ("assets/icon-192.png", "192x192", "maskable"),
                         ("assets/icon-512.png", "512x512", "any"), ("assets/icon-512.png", "512x512", "maskable")]
            check(e_cat, "manifest.json 라이브: 로컬과 동일 · favicon.svg(any) · icon-192/512(any·maskable) 5항목 · short_name Hey, My Brain!",
                  st == 200 and lman_live == lman and got_icons == exp_icons and lman_live.get("short_name") == "Hey, My Brain!",
                  f"status={st} icons={got_icons}")
        except Exception as ex:
            check(e_cat, "manifest.json 라이브: 로컬과 동일 · 아이콘 5항목", False, str(ex))
        try:
            st, hd, swb = http_get(LIVE + "sw.js")
            swl = swb.decode("utf-8", "ignore")
            check(e_cat, f"sw.js 라이브: VERSION '{E_VER}' · 아이콘 4종 프리캐시 포함 · 로컬과 바이트 일치",
                  st == 200 and f"const VERSION = '{E_VER}';" in swl and swb == (PROJECT / "sw.js").read_bytes()
                  and all(x in swl for x in ["assets/favicon.svg", "assets/icon-192.png", "assets/icon-512.png", "assets/apple-touch-icon.png"]),
                  f"status={st} len={len(swb)}")
        except Exception as ex:
            check(e_cat, f"sw.js 라이브: VERSION '{E_VER}' · 아이콘 4종 프리캐시 포함", False, str(ex))
        try:
            bad_pages = []
            for pn in [(pg or "index.html") for pg in PAGES]:
                st, hd, body = http_get(LIVE + pn)
                tx = body.decode("utf-8", "ignore")
                if not (st == 200 and f'href="assets/favicon.svg?v={E_VER}"' in tx and f'href="assets/apple-touch-icon.png?v={E_VER}"' in tx
                        and f'href="manifest.json?v={E_VER}"' in tx and "v=20261225d" not in tx):
                    bad_pages.append((pn, st))
            check(e_cat, f"18개 페이지 라이브: favicon.svg · apple-touch-icon.png · manifest.json 링크 ?v={E_VER} · 이전 ?v=20261225d 잔여 0",
                  not bad_pages, str(bad_pages))
        except Exception as ex:
            check(e_cat, "18개 페이지 라이브 아이콘 링크 ?v=20261226d", False, str(ex))
        try:
            st, hd, ogb = http_get(LIVE + "assets/og-cover.png?v=" + E_VER)
            logb = (PROJECT / "assets" / "og-cover.png").read_bytes()
            check(e_cat, "og-cover.png 라이브: 새 아이콘(3안)으로 재생성된 로컬 파일과 바이트 일치 · 1200×630 PNG",
                  st == 200 and ogb == logb and ogb[:8] == PNG_SIG and struct.unpack(">II", ogb[16:24]) == (1200, 630),
                  f"status={st} len={len(ogb)} local={len(logb)}")
        except Exception as ex:
            check(e_cat, "og-cover.png 라이브: 새 아이콘(3안)으로 재생성된 파일과 일치", False, str(ex))

        # 브라우저: 라이브 홈의 파비콘 링크·아이콘 로드·3안 렌더 확인 + 크기별 미리보기
        egctx = browser.new_context(viewport={"width": 1280, "height": 800})
        egp = egctx.new_page(); attach(egp, "live-25e-icons"); egp.set_default_timeout(9000)
        try:
            egp.goto(LIVE, wait_until="load"); egp.wait_for_timeout(600)
            eginfo = egp.evaluate("""async () => {
              const link = document.querySelector('link[rel="icon"]'), apple = document.querySelector('link[rel="apple-touch-icon"]'), man = document.querySelector('link[rel="manifest"]');
              const urls = ['assets/favicon.svg?v=20261226d', 'assets/icon-192.png?v=20261226d', 'assets/icon-512.png?v=20261226d', 'assets/apple-touch-icon.png?v=20261226d'];
              const res = {};
              for (const u of urls) { const r = await fetch(u, {cache: 'no-store'}); res[u] = { status: r.status, type: (r.headers.get('content-type') || '').split(';')[0], len: (await r.blob()).size }; }
              const svg = await fetch('assets/favicon.svg?v=20261226d').then(r => r.text());
              const img = new Image(); img.src = 'assets/favicon.svg?v=20261226d'; await img.decode();
              const c = document.createElement('canvas'); c.width = 64; c.height = 64; const cx = c.getContext('2d'); cx.drawImage(img, 0, 0, 64, 64);
              const d = cx.getImageData(0, 0, 64, 64).data; let ivory = 0, green = 0, gold = 0;
              for (let i = 0; i < d.length; i += 4) { const r = d[i], g = d[i+1], b = d[i+2];
                if (r > 220 && g > 210 && b > 180) ivory++; else if (r > 190 && g > 150 && b < 170) gold++; else if (g > r + 20) green++; }
              return { icon: link ? link.getAttribute('href') : '', apple: apple ? apple.getAttribute('href') : '', manifest: man ? man.getAttribute('href') : '',
                       res, img: { w: img.naturalWidth, h: img.naturalHeight }, spade: svg.indexOf('M32 22.2') >= 0, old: svg.indexOf('#c81e3a') >= 0, px: { ivory, green, gold } };
            }""")
            tc = {u: v["type"] for u, v in eginfo["res"].items()}
            ok_res = all(v["status"] == 200 and v["len"] > 500 for v in eginfo["res"].values())
            check(e_cat, "라이브 홈 브라우저: <link rel=icon>·apple-touch-icon·manifest href = ?v=20261226d · 아이콘 4종 fetch 200 · SVG 64×64 디코드",
                  eginfo["icon"] == "assets/favicon.svg?v=20261226d" and eginfo["apple"] == "assets/apple-touch-icon.png?v=20261226d"
                  and eginfo["manifest"] == "manifest.json?v=20261226d" and ok_res and tc.get("assets/favicon.svg?v=20261226d") == "image/svg+xml"
                  and all(tc.get(u) == "image/png" for u in tc if u.endswith(".png"))
                  and eginfo["img"] == {"w": 64, "h": 64} and eginfo["spade"] and not eginfo["old"],
                  str({"icon": eginfo["icon"], "res": eginfo["res"], "img": eginfo["img"]}))
            check(e_cat, "라이브 favicon.svg 64×64 캔버스 렌더: 아이보리 타일 · 포레스트/에메랄드 그린 · 금빛 스파크 픽셀 모두 존재",
                  eginfo["px"]["ivory"] > 500 and eginfo["px"]["green"] > 500 and eginfo["px"]["gold"] > 8, str(eginfo["px"]))
            try:
                egp.set_viewport_size({"width": 560, "height": 240})
                egp.set_content("<body style='margin:0;background:#8a8f8c;height:240px;box-sizing:border-box;display:flex;gap:16px;align-items:flex-end;padding:16px;font:12px sans-serif;color:#fff'>" + "".join(
                    f"<div style='text-align:center'><img src='{LIVE}assets/favicon.svg?v={E_VER}' width='{s}' height='{s}' style='display:block'><div>{s}px</div></div>" for s in (16, 32, 64, 128, 180)) + "</body>")
                egp.wait_for_timeout(400)
                egp.screenshot(path=str(PROJECT / "preview-live-20261226d-favicon-sizes.png"))
            except Exception:
                pass
        except Exception as ex:
            check(e_cat, "라이브 홈 브라우저 파비콘 로드·렌더", False, str(ex))
        finally:
            egctx.close()

        # ---- 라이브 20261226d: 페이지 안 브랜드 로고(헤더·사이드바) — 아이콘 3안 반영 ----
        l_cat = "라이브 20261226d 페이지 로고 3안"
        try:
            bad_logo = []
            for pn in [(pg or "index.html") for pg in PAGES]:
                st, hd, body = http_get(LIVE + pn)
                tx = body.decode("utf-8", "ignore")
                if not (st == 200 and tx.count('<span class="logo-mark">') == 2 and tx.count('class="logo-svg"') == 2
                        and tx.count('hmb-logo-h-tile') == 2 and tx.count('hmb-logo-s-tile') == 2
                        and tx.count('M32 22.2') == 2 and 'rect x="7.5" y="2.8"' not in tx):
                    bad_logo.append((pn, st))
            check(l_cat, "18개 페이지 라이브 HTML: 로고 자리 2곳에 3안 인라인 SVG(hmb-logo-h/s-* · 스페이드 패스) · 옛 카드 로고 0건", not bad_logo, str(bad_logo))
        except Exception as ex:
            check(l_cat, "18개 페이지 라이브 HTML: 로고 3안 반영", False, str(ex))

        # 데스크톱 라이트·다크 / 모바일에서 로고 렌더 확인 + 스크린샷
        lctx = browser.new_context(viewport={"width": 1440, "height": 900})
        lp = lctx.new_page(); attach(lp, "live-25f-logo"); lp.set_default_timeout(9000)
        try:
            lp.goto(LIVE, wait_until="load"); lp.wait_for_timeout(650)
            ld = lp.evaluate("""() => { const h = document.querySelector('.site-header .logo-mark'); const hs = h ? h.querySelector('svg.logo-svg') : null;
              const hr = h.getBoundingClientRect(), sr = hs ? hs.getBoundingClientRect() : null; const cs = getComputedStyle(h);
              const lg = document.querySelector('.site-header .logo').getBoundingClientRect(), nav = document.querySelector('.site-nav').getBoundingClientRect();
              return { w: Math.round(hr.width), h: Math.round(hr.height), radius: cs.borderRadius, bgImage: cs.backgroundImage,
                       svgW: sr ? Math.round(sr.width) : 0, vb: hs ? hs.getAttribute('viewBox') : '', cls: hs ? hs.getAttribute('class') : '',
                       logoRight: Math.round(lg.right), navLeft: Math.round(nav.left), sw: document.documentElement.scrollWidth }; }""")
            check(l_cat, "라이브 데스크톱 1440 헤더 로고: 40×40 · 둥근 모서리 12px · 옛 초록 배경 없음 · svg.logo-svg 40×40 · viewBox 0 0 64 64 · 메뉴와 겹침 없음",
                  ld["w"] == 40 and ld["h"] == 40 and ld["radius"] == "12px" and ld["bgImage"] == "none" and ld["cls"] == "logo-svg"
                  and ld["vb"] == "0 0 64 64" and ld["svgW"] == 40 and ld["logoRight"] <= ld["navLeft"] and ld["sw"] <= 1441, str(ld))
            lp.screenshot(path=str(PROJECT / "preview-live-20261226d-home-desktop.png"))
            lp.evaluate("() => { try { localStorage.setItem('md:theme', 'dark'); } catch (e) {} }")
            lp.reload(wait_until="load"); lp.wait_for_timeout(600)
            ldk = lp.evaluate("""() => { const h = document.querySelector('.site-header .logo-mark'); const cs = getComputedStyle(h);
              return { theme: document.documentElement.dataset.theme, shadow: cs.boxShadow, w: Math.round(h.getBoundingClientRect().width) }; }""")
            check(l_cat, "라이브 다크 모드: 로고 40×40 유지 · 밝은 테두리 링으로 어두운 헤더에서도 윤곽 표시",
                  ldk["theme"] == "dark" and ldk["w"] == 40 and "190, 242, 210" in ldk["shadow"], str(ldk))
            lp.screenshot(path=str(PROJECT / "preview-live-20261226d-home-desktop-dark.png"))
            lp.evaluate("() => { try { localStorage.setItem('md:theme', 'light'); } catch (e) {} }")
        except Exception as ex:
            check(l_cat, "라이브 데스크톱 헤더 로고 렌더", False, str(ex))
        finally:
            lctx.close()

        lmctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
        lmp = lmctx.new_page(); attach(lmp, "live-25f-logo-m"); lmp.set_default_timeout(9000)
        try:
            lmp.goto(LIVE, wait_until="load"); lmp.wait_for_timeout(600)
            lm = lmp.evaluate("""() => { const h = document.querySelector('.site-header .logo-mark'); const hr = h.getBoundingClientRect(); const cs = getComputedStyle(h);
              const lg = document.querySelector('.site-header .logo').getBoundingClientRect(), ts = document.getElementById('theme-switch').getBoundingClientRect();
              return { w: Math.round(hr.width), h: Math.round(hr.height), radius: cs.borderRadius, logoRight: Math.round(lg.right), tsLeft: Math.round(ts.left), tsRight: Math.round(ts.right), sw: document.documentElement.scrollWidth }; }""")
            check(l_cat, "라이브 모바일 390 헤더 로고: 36×36 · 둥근 모서리 11px · 테마 스위치와 겹침 없음 · 가로 넘침 0",
                  lm["w"] == 36 and lm["h"] == 36 and lm["radius"] == "11px" and lm["logoRight"] <= lm["tsLeft"] and lm["tsRight"] <= 390 and lm["sw"] <= 391, str(lm))
            lmp.screenshot(path=str(PROJECT / "preview-live-20261226d-home-mobile.png"))
            lmp.locator("#nav-toggle").tap(); lmp.wait_for_timeout(420)
            lmd = lmp.evaluate("""() => { const b = document.querySelector('.sidebar-brand .logo-mark'); const r = b ? b.getBoundingClientRect() : null; const svg = b ? b.querySelector('svg.logo-svg') : null;
              return { w: r ? Math.round(r.width) : 0, h: r ? Math.round(r.height) : 0, vb: svg ? svg.getAttribute('viewBox') : '', vis: getComputedStyle(document.getElementById('site-sidebar')).visibility }; }""")
            check(l_cat, "라이브 모바일 드로어: 사이드바 브랜드 로고 36×36 · 3안 svg.logo-svg 64×64 표시",
                  lmd["w"] == 36 and lmd["h"] == 36 and lmd["vb"] == "0 0 64 64" and lmd["vis"] == "visible", str(lmd))
            lmp.screenshot(path=str(PROJECT / "preview-live-20261226d-mobile-drawer.png"))
        except Exception as ex:
            check(l_cat, "라이브 모바일 헤더·드로어 로고 렌더", False, str(ex))
        finally:
            lmctx.close()

        # ---- 라이브 20261226d: 신규 3종(피라미드·노노그램·기억력) 라이브 로드 · 조작 · 힌트 + 라이브 스크린샷 4장 ----
        g3_cat = "라이브 20261226d 신규 3종"
        g3ctx = browser.new_context(viewport={"width": 1440, "height": 900})
        g3p = g3ctx.new_page(); attach(g3p, "live-25g"); g3p.set_default_timeout(12000)
        g3p.goto(LIVE, wait_until="load"); g3p.wait_for_timeout(700)
        g3home = g3p.evaluate("""() => ({ cards: document.querySelectorAll('.game-card').length, tag: (document.querySelector('.home-tagline') || {}).textContent || '',
            vers: Array.from(document.querySelectorAll('link[rel=stylesheet],script[src]')).map(e => e.getAttribute('href') || e.getAttribute('src')).join(' '),
            newCards: ['pyramid', 'nonogram', 'memory'].filter(g => !!document.querySelector('.game-card[data-game-card="' + g + '"]')),
            sw: document.documentElement.scrollWidth })""")
        check(g3_cat, "라이브 홈: 게임 카드 12개(피라미드·노노그램·기억력 카드 포함) · 태그라인 12종 · v=20261226d · 가로 넘침 0",
              g3home["cards"] == 12 and len(g3home["newCards"]) == 3 and "두뇌 게임 12종" in g3home["tag"] and "v=20261226d" in g3home["vers"] and g3home["sw"] <= 1441, str(g3home)[:240])
        g3p.screenshot(path=str(PROJECT / "preview-live-20261226d-home-desktop.png"))

        # 피라미드
        g3p.goto(LIVE + "pyramid.html?test=1", wait_until="load"); g3p.wait_for_timeout(600)
        g3py = g3p.evaluate("""() => { const s = window.__mdTest.state(); const b = document.getElementById('board').getBoundingClientRect();
            const vers = Array.from(document.querySelectorAll('link[rel=stylesheet],script[src]')).map(e => e.getAttribute('href') || e.getAttribute('src')).join(' ');
            return { cards: s.pyramid.filter(Boolean).length, open: document.querySelectorAll('#pyramid .playing-card').length, stock: s.stock.length, mode: document.getElementById('stat-mode').textContent,
              title: document.title, vers: vers, boardIn: b.top >= 0 && b.bottom <= 900, g2048: !!window.__mdTest.state().pyramid }; }""")
        check(g3_cat, "라이브 피라미드: 28장 7줄 피라미드(맨 아래 7장 열림) · 덱 24장 · v=20261226d · 보드 화면 안",
              g3py["cards"] == 28 and g3py["open"] == 28 and g3py["stock"] == 24 and "v=20261226d" in g3py["vers"] and g3py["boardIn"] and g3py["g2048"] and "피라미드" in g3py["title"], str(g3py)[:240])
        g3p.locator("#btn-hint").click(); g3p.wait_for_timeout(360)
        g3pyh = g3p.evaluate("""() => { const b = document.getElementById('hintBubble'); return { show: b.classList.contains('show'), step: +b.dataset.step, text: (b.querySelector('.hb-text') || {}).textContent || '',
            marks: document.querySelectorAll('#pyramid .playing-card.hint-from, .py-stock.hint-to, .py-waste.hint-to').length }; }""")
        check(g3_cat, "라이브 피라미드 힌트 1단계 말풍선(어디를 볼지) · 노란 테두리 강조 표시",
              g3pyh["show"] and g3pyh["step"] == 1 and bool(g3pyh["text"]) and g3pyh["marks"] >= 1, str(g3pyh)[:200])
        g3p.screenshot(path=str(PROJECT / "preview-live-20261226d-pyramid.png"))
        g3p.evaluate("() => { if (MD.cancelHintFlow) MD.cancelHintFlow(); }"); g3p.wait_for_timeout(120)
        # 한 수 두기(힌트가 가리킨 이동)
        g3pm = g3p.evaluate("""() => { const t = window.__mdTest; const m = t.moves(); if (!m.length) { t.draw(); return t.moves().length ? 'draw' : 'none'; }
            const go = (x) => { if (x === 'w') t.clickWaste(); else t.clickPy(x); }; const x = m[0]; go(x.a); if (x.type === 'pair') go(x.b); return x.type; }""")
        g3p.wait_for_timeout(420)
        g3pcheck = g3p.evaluate("() => ({ moves: window.__mdTest.state().moves, undo: !document.getElementById('btn-undo').disabled })")
        check(g3_cat, "라이브 피라미드 조작: 힌트 이동 실행(합 13 짝/K 제거 또는 덱 뽑기) · 이동 수 1 · 되돌리기 활성",
              g3pm in ("pair", "k", "draw") and g3pcheck["moves"] == 1 and g3pcheck["undo"], f"{g3pm} {g3pcheck}")

        # 노노그램
        g3p.goto(LIVE + "nonogram.html?test=1", wait_until="load"); g3p.wait_for_timeout(600)
        g3ng = g3p.evaluate("""() => { const s = window.__mdTest.state(); const vers = Array.from(document.querySelectorAll('link[rel=stylesheet],script[src]')).map(e => e.getAttribute('href') || e.getAttribute('src')).join(' ');
            const cells = document.querySelectorAll('.ng-cell').length; const first = document.querySelectorAll('.ng-cell')[0]; const r = first ? first.getBoundingClientRect() : null;
            return { cells: cells, vers: vers, title: document.title, filled: document.getElementById('stat-filled').textContent, inView: !!r && r.top >= 0 && r.bottom <= 900 && r.left >= 0 && r.right <= 1440 }; }""")
        check(g3_cat, "라이브 노노그램: 10×10 기본 퍼즐 100칸 · 숫자 단서 · v=20261226d · 화면 안",
              g3ng["cells"] == 100 and "nonogram" in g3ng["vers"] and "v=20261226d" in g3ng["vers"] and g3ng["inView"] and "노노그램" in g3ng["title"] and g3ng["filled"].startswith("0/"), str(g3ng)[:220])
        g3p.locator(".ng-cell[data-i='0']").click(); g3p.wait_for_timeout(220)
        g3ngc = g3p.evaluate("() => ({ filled: document.getElementById('stat-filled').textContent, has: document.querySelector(\".ng-cell[data-i='0']\").classList.contains('filled') })")
        check(g3_cat, "라이브 노노그램 조작: 첫 칸 클릭 → 채움(1/100) · 칸 수 표시 갱신", g3ngc["has"] and g3ngc["filled"].startswith("1/"), str(g3ngc))
        g3p.locator("#btn-hint").click(); g3p.wait_for_timeout(360)
        g3ngh = g3p.evaluate("""() => { const b = document.getElementById('hintBubble'); return { show: b.classList.contains('show'), step: +b.dataset.step, text: (b.querySelector('.hb-text') || {}).textContent || '', marks: document.querySelectorAll('.ng-cell.ng-hint').length }; }""")
        check(g3_cat, "라이브 노노그램 힌트 1단계 말풍선(어디를 볼지) · 노란 테두리 힌트 칸 표시",
              g3ngh["show"] and g3ngh["step"] == 1 and bool(g3ngh["text"]) and g3ngh["marks"] >= 1, str(g3ngh)[:200])
        g3p.screenshot(path=str(PROJECT / "preview-live-20261226d-nonogram.png"))
        g3p.evaluate("() => { if (MD.cancelHintFlow) MD.cancelHintFlow(); }"); g3p.wait_for_timeout(120)

        # 기억력 카드 짝 맞추기
        g3p.goto(LIVE + "memory.html?test=1", wait_until="load"); g3p.wait_for_timeout(600)
        g3g = g3p.evaluate("""() => { const s = window.__mdTest.state(); const vers = Array.from(document.querySelectorAll('link[rel=stylesheet],script[src]')).map(e => e.getAttribute('href') || e.getAttribute('src')).join(' ');
            const b = document.getElementById('memBoard').getBoundingClientRect(); return { cards: document.querySelectorAll('#memBoard .mem-card').length, cols: s.cols, rows: s.rows, pairs: s.pairs, daily: s.daily,
              stat: document.getElementById('stat-pairs').textContent.trim(), vers: vers, title: document.title,
              inView: b.top >= 0 && b.bottom <= 900 && b.left >= 0 && b.right <= 1440, sw: document.documentElement.scrollWidth }; }""")
        check(g3_cat, "라이브 기억력 짝 맞추기: 오늘의 도전 4×4 16장(8쌍) · 카드 뒷면 16장 · v=20261226d · 화면 안 · 넘침 0",
              g3g["cards"] == 16 and g3g["cols"] == 4 and g3g["rows"] == 4 and g3g["pairs"] == 8 and g3g["stat"] == "0 / 8" and g3g["inView"] and g3g["sw"] <= 1441
              and "memory" in g3g["vers"] and "v=20261226d" in g3g["vers"] and "기억력" in g3g["title"], str(g3g)[:260])
        wsel = g3p.evaluate("""() => { const s = window.__mdTest.state(); const a = 0; let b = -1; for (let i = 1; i < s.cards.length; i++) if (s.cards[i].r !== s.cards[a].r || s.cards[i].s !== s.cards[a].s) { b = i; break; } return [a, b]; }""")
        g3p.locator(f".mem-card[data-i='{wsel[0]}']").click(); g3p.wait_for_timeout(200)
        g3p.locator(f".mem-card[data-i='{wsel[1]}']").click(); g3p.wait_for_timeout(220)
        g3gm = g3p.evaluate("() => ({ moves: window.__mdTest.state().moves, open: document.querySelectorAll('#memBoard .mem-card.open').length, lock: window.__mdTest.state().lock, msg: document.getElementById('status-msg').textContent })")
        check(g3_cat, "라이브 기억력 조작: 카드 두 장 클릭 → 앞면 공개(2장) · 다른 짝 잠금 안내 · 이동 2",
              g3gm["moves"] == 2 and g3gm["open"] == 2 and g3gm["lock"] and "다른 짝" in g3gm["msg"], str(g3gm))
        g3p.wait_for_timeout(960)
        g3p.locator("#btn-hint").click(); g3p.wait_for_timeout(380)
        g3gh = g3p.evaluate("""() => { const b = document.getElementById('hintBubble'); const bar = document.getElementById('hintBar'); const bd = document.getElementById('memBoard').getBoundingClientRect(); const br = bar.getBoundingClientRect();
            return { show: b.classList.contains('show'), inBar: !!bar.querySelector('#hintBubble'), step: +b.dataset.step, text: (b.querySelector('.hb-text') || {}).textContent || '', hl: document.querySelectorAll('#memBoard .mem-card.hint').length, barTop: Math.round(br.top), boardBottom: Math.round(bd.bottom) }; }""")
        check(g3_cat, "라이브 기억력 힌트 1단계: 보드 아래 #hintBar 말풍선(어디를 볼지) · 두 카드 반짝임 · 보드를 가리지 않음",
              g3gh["show"] and g3gh["inBar"] and g3gh["step"] == 1 and bool(g3gh["text"]) and g3gh["hl"] == 2 and g3gh["barTop"] >= g3gh["boardBottom"] - 1, str(g3gh)[:220])
        g3p.evaluate("() => { if (MD.cancelHintFlow) MD.cancelHintFlow(); }"); g3p.wait_for_timeout(160)
        g3p.screenshot(path=str(PROJECT / "preview-live-20261226d-memory.png"))
        g3p.locator("#btn-daily").click(); g3p.wait_for_timeout(380)
        g3gd = g3p.evaluate("() => ({ daily: window.__mdTest.state().daily, mode: document.getElementById('stat-level').textContent, seed: window.__mdTest.state().seed, expect: MD.dailySeedInt('memory', MD.dateKey()) })")
        check(g3_cat, "라이브 기억력 오늘의 도전: 날짜 시드로 시작(같은 날 같은 판) · ‘오늘의 도전’ 표시", g3gd["daily"] and g3gd["seed"] == g3gd["expect"] and "오늘" in g3gd["mode"], str(g3gd))
        g3ctx.close()

        # ---- 라이브 20261226d: 도파민 보상 4종(두뇌 점수·티어 / 테마·카드 뒷면 해금 / 노노그램 그림 도감 / 직전 기록 추월·페이스) + 백업 파일(.json) ----
        h_cat = "라이브 20261226d 보상 4종·백업 파일"
        hctx = browser.new_context(viewport={"width": 1440, "height": 900})
        hp = hctx.new_page(); attach(hp, "live-h-rewards"); hp.set_default_timeout(9000)

        # 1) 홈 두뇌 점수·티어 칩 + 내 배지 모달 티어 패널
        hp.goto(LIVE + "index.html", wait_until="load"); hp.wait_for_timeout(700)
        h_home = hp.evaluate("""() => ({ chip: !!document.getElementById('homeTier'), tier: document.getElementById('homeTierText').textContent,
            score: document.getElementById('homeTierScore').textContent, bar: document.getElementById('homeTierBar').style.width, id: document.getElementById('homeTier').dataset.tier,
            chips: document.querySelectorAll('.quick-meta .quick-chip').length, tiers: MD.BRAIN_TIERS.map(t => t.name), sw: document.documentElement.scrollWidth })""")
        check(h_cat, "라이브 홈: 두뇌 점수·티어 칩(‘브론즈 티어 · 0점’ + 프로그레스 바) · 보조 칩 5개 · 티어 5단계 · 넘침 0",
              h_home["chip"] and h_home["tier"] == "브론즈 티어" and h_home["score"] == "0점" and h_home["bar"] == "0%" and h_home["id"] == "bronze"
              and h_home["chips"] == 5 and h_home["tiers"] == ["브론즈", "실버", "골드", "플래티넘", "마스터"] and h_home["sw"] <= 1441, str(h_home))
        hp.locator("#homeTier").click(); hp.wait_for_timeout(320)
        h_bm = hp.evaluate("""() => ({ open: !document.getElementById('badgeModal').hidden, name: document.getElementById('badgeTierName').textContent,
            next: document.getElementById('badgeTierNext').textContent, bar: !!document.querySelector('#badgeTier .bmt-bar i') })""")
        check(h_cat, "라이브 ‘내 배지’ 모달: 두뇌 점수·티어 패널(브론즈 티어 · 실버까지 150점) + 프로그레스 바", h_bm["open"] and h_bm["name"] == "브론즈 티어" and "실버까지 150점" in h_bm["next"] and h_bm["bar"], str(h_bm))
        hp.screenshot(path=str(PROJECT / "preview-live-20261226d-home-tier.png"))
        hp.keyboard.press("Escape"); hp.wait_for_timeout(160)

        # 2) 테마·카드 뒷면 해금: 잠긴 항목 표시·차단 → 3승에 해금
        hp.goto(LIVE + "freecell.html?test=1", wait_until="load"); hp.wait_for_timeout(650)
        hp.locator("#btn-settings").click(); hp.wait_for_timeout(280)
        h_sw = hp.evaluate("""() => { const t = s => { const e = document.querySelector(s); return e ? e.textContent.trim() : ''; };
            return { board: document.querySelectorAll('.theme-swatch:not(.back-swatch)').length, backs: document.querySelectorAll('.back-swatch').length,
              locked: document.querySelectorAll('.theme-swatch.locked').length, navy: t('.theme-swatch[data-table-theme="navy"] .sw-lock'),
              sky: t('.theme-swatch[data-table-theme="sky"] .sw-lock'), hanji: t('.back-swatch[data-cardback="hanji"] .sw-lock'),
              gold: t('.theme-swatch[data-table-theme="gold"] .sw-lock') }; }""")
        check(h_cat, "라이브 설정: 보드 테마 7 + 카드 뒷면 5 · 잠긴 항목 10개에 ‘누적 3승 · 현재 0/3’ 같은 해금 조건·현재 진행도 표시",
              h_sw["board"] == 7 and h_sw["backs"] == 5 and h_sw["locked"] == 10 and "누적 3승 · 현재 0/3" in h_sw["navy"] and "누적 7승 · 현재 0/7" in h_sw["sky"]
              and "누적 3승 · 현재 0/3" in h_sw["hanji"] and "골드 티어 · 현재 브론즈" in h_sw["gold"], str(h_sw))
        hp.evaluate("() => { const el = document.querySelector('.theme-swatch[data-table-theme=\"green\"]'); if (el) el.scrollIntoView({ block: 'center' }); }"); hp.wait_for_timeout(120)
        hp.screenshot(path=str(PROJECT / "preview-live-20261226d-theme-locked.png"))
        hp.locator('.theme-swatch[data-table-theme="navy"]').click(); hp.wait_for_timeout(200)
        h_lk = hp.evaluate("() => ({ tt: document.documentElement.dataset.tableTheme, toast: document.getElementById('toast').textContent })")
        check(h_cat, "라이브 잠긴 테마 클릭 → 적용 차단 + ‘잠긴 테마예요 — 누적 3승 시 해금 · 현재 0/3’ 토스트", h_lk["tt"] == "green" and "잠긴 테마예요" in h_lk["toast"] and "누적 3승 시 해금 · 현재 0/3" in h_lk["toast"], str(h_lk))
        hp.keyboard.press("Escape"); hp.wait_for_timeout(140)
        # 3승 → 해금 트리거(실제 recordWin 경로) → 해금 안내 토스트
        hp.evaluate("() => { MD.recordWin('freecell', { time: 100, mode: 'standard' }); MD.recordWin('freecell', { time: 100, mode: 'standard' }); }")
        hp.wait_for_timeout(250)
        h_mid = hp.evaluate("() => ({ text: MD.unlockTextFor('themes', 'navy'), u: MD.getUnlocked().themes.indexOf('navy') !== -1 })")
        check(h_cat, "라이브 2승 시점: 미드나잇 네이비 잠김 유지 · ‘누적 3승 시 해금 · 현재 2/3’", h_mid["text"] == "누적 3승 시 해금 · 현재 2/3" and not h_mid["u"], str(h_mid))
        hp.evaluate("() => { MD.recordWin('freecell', { time: 100, mode: 'standard' }); }")
        h_ut = None
        try:
            hp.wait_for_function("() => { const t = document.getElementById('badgeToast'); return t && t.classList.contains('show') && t.dataset.unlock; }", timeout=9000)
            h_ut = hp.evaluate("() => { const t = document.getElementById('badgeToast'); return { unlock: t.dataset.unlock, txt: t.textContent, cls: t.className }; }")
        except Exception:
            pass
        h_u3 = hp.evaluate("() => ({ u: MD.getUnlocked() })")
        check(h_cat, "라이브 3승 → ‘새 테마 해금! … 바로 적용해 보세요!’ 안내 토스트 + 미드나잇 네이비·한지 아이보리 해금 저장",
              h_ut is not None and "새 테마 해금!" in h_ut["txt"] and "바로 적용해 보세요!" in h_ut["txt"] and "unlock" in h_ut["cls"]
              and "navy" in h_u3["u"]["themes"] and "hanji" in h_u3["u"]["backs"], str(h_ut))
        hp.locator("#btn-settings").click(); hp.wait_for_timeout(260)
        hp.locator('.theme-swatch[data-table-theme="navy"]').click(); hp.wait_for_timeout(180)
        hp.locator('.back-swatch[data-cardback="hanji"]').click(); hp.wait_for_timeout(200)
        h_ap = hp.evaluate("""() => { const b = document.getElementById('board'); const el = document.createElement('div'); el.className = 'playing-card back'; el.style.cssText = 'position:absolute;left:0;top:0'; b.appendChild(el); const cs = getComputedStyle(el); const bg = cs.backgroundImage + '|' + cs.backgroundColor; el.remove();
            return { tt: document.documentElement.dataset.tableTheme, cb: document.documentElement.dataset.cardback, felt: getComputedStyle(b).getPropertyValue('--felt-1').trim(), bg: bg.slice(0, 60), hanjiBg: getComputedStyle(el).backgroundImage ? 1 : 0 }; }""")
        check(h_cat, "라이브 해금 뒤 네이비 테마·한지 카드 뒷면 적용(펄트 #24437f · 한지 무늬·data-cardback=hanji)",
              h_ap["tt"] == "navy" and h_ap["cb"] == "hanji" and h_ap["felt"] == "#24437f" and ("#d9c9a4" in h_ap["bg"] or "166, 124, 61" in h_ap["bg"]), str(h_ap))
        hp.screenshot(path=str(PROJECT / "preview-live-20261226d-theme-unlocked.png"))
        hp.keyboard.press("Escape"); hp.wait_for_timeout(140)

        # 4) 직전 기록 추월 + 실시간 페이스
        hp.evaluate("() => { MD.recordWin('freecell', { time: 45, mode: 'standard' }); }")  # 45초 기록 세팅
        hp.wait_for_timeout(2150)  # 세팅하며 뜬 추월 플로팅 배지(1.9초)가 사라지기를 기다립니다
        hp.locator("#btn-new").click(); hp.wait_for_timeout(500)
        hp.evaluate("() => { MD.clearSoundLog(); const s = window.__mdTest.state(); s.elapsed = 20; s.moves = 30; window.__mdTest.win(); }")
        hp.wait_for_timeout(340)
        h_ov = hp.evaluate("""() => { const f = document.querySelector('.md-float.overtake'); const sh = document.querySelector('.overtake-shine');
            return { float: f ? f.textContent : '', ico: f ? !!f.querySelector('.mf-ico svg') : false, shine: !!sh, log: MD.getSoundLog().map(x => x.name) }; }""")
        check(h_cat, "라이브 더 빠른 클리어(45초→20초): 크라운 플로팅 배지 ‘내 최고 기록보다 25초 빨라졌어요! 🔥’ + 보드 반짝임 + overtake 사운드",
              "내 최고 기록보다 25초 빨라졌어요! 🔥" in h_ov["float"] and h_ov["ico"] and h_ov["shine"] and "overtake" in h_ov["log"], str(h_ov))
        hp.screenshot(path=str(PROJECT / "preview-live-20261226d-overtake.png"))
        hp.wait_for_timeout(2250)
        h_ob = hp.evaluate("() => { const b = document.querySelector('#overlay .ov-best'); return b ? { txt: b.textContent, crown: b.classList.contains('crown'), svg: !!b.querySelector('svg') } : null; }")
        check(h_cat, "라이브 결과 모달 크라운 배너(.ov-best.crown): ‘신기록 갱신! 내 최고 기록보다 25초 빨라졌어요! 🔥 · (+…점) …’",
              h_ob is not None and h_ob["crown"] and h_ob["svg"] and "신기록 갱신!" in h_ob["txt"] and "내 최고 기록보다 25초 빨라졌어요! 🔥" in h_ob["txt"], str(h_ob))
        hp.locator("#overlay button", has_text="취소").click(); hp.wait_for_timeout(260)
        hp.evaluate("() => { window.__mdTest.newRandom(); const s = window.__mdTest.state(); s._t0 = Date.now() - 5200; }")
        hp.wait_for_timeout(1300)
        h_pc = hp.evaluate("""() => { const c = document.getElementById('paceChip'); return c ? { exists: true, hidden: c.hidden, cls: c.className, txt: c.textContent, title: c.title, time: document.getElementById('stat-time').textContent } : { exists: false }; }""")
        check(h_cat, "라이브 실시간 페이스: 진행 5~6초 vs 내 최고 20초 → 상태 줄에 ‘내 최고보다 N초 빠른 페이스!’ 칩(.ahead) 표시",
              h_pc.get("exists") and (not h_pc["hidden"]) and "ahead" in h_pc["cls"] and "빠른 페이스" in h_pc["txt"] and "내 최고 기록 00:20" in h_pc["title"], str(h_pc))
        hp.screenshot(path=str(PROJECT / "preview-live-20261226d-pace.png"))

        # 5) 노노그램 그림 도감
        hp.goto(LIVE + "nonogram.html?test=1", wait_until="load"); hp.wait_for_timeout(650)
        hp.evaluate("() => window.__mdTest.newGame({ mode: 'easy', idx: 0 })"); hp.wait_for_timeout(260)
        hp.evaluate("() => { const s = window.__mdTest.state(); s.elapsed = 37; s.moves = 15; window.__mdTest.win(); }")
        hp.wait_for_timeout(1500)
        h_ng = hp.evaluate("() => { const g = MD.getGallery()['easy:0'] || null; return { count: document.getElementById('ngGalleryCount').textContent, e: g, key: window.__mdTest.currentKey() }; }")
        check(h_cat, "라이브 노노그램 ‘하트’ 완성 → 그림 도감 1 / 29 · md:nonogram:gallery.easy:0 등록(달성일·시간·이동)",
              h_ng["count"] == "1 / 106" and h_ng["key"] == "easy:0" and h_ng["e"] and h_ng["e"]["time"] == 37 and h_ng["e"]["moves"] == 15, str(h_ng))
        hp.locator("#overlay button", has_text="그림 도감").click(); hp.wait_for_timeout(380)
        h_g = hp.evaluate("""() => { const it = document.querySelector('.ngg-item.unlocked'); const cells = it ? Array.from(it.querySelectorAll('.ngg-c')).filter(c => c.style.background && c.style.background !== '').length : 0;
            return { open: !document.getElementById('ngGalleryModal').hidden, total: document.getElementById('ngGalleryTotal').textContent, items: document.querySelectorAll('.ngg-item').length,
              unlocked: document.querySelectorAll('.ngg-item.unlocked').length, name: it ? it.querySelector('.ngg-name').textContent : '', colored: cells, q: document.querySelectorAll('.ngg-q').length }; }""")
        check(h_cat, "라이브 그림 도감 모달: 106종 액자 중 ‘하트’ 컬러 픽셀 그림 1개 + 나머지 105개 물음표(실루엣)", h_g["open"] and h_g["total"] == "1 / 106" and h_g["items"] == 106 and h_g["unlocked"] == 1 and h_g["name"] == "하트" and h_g["colored"] >= 8 and h_g["q"] == 105, str(h_g))
        hp.screenshot(path=str(PROJECT / "preview-live-20261226d-gallery.png"))
        hp.keyboard.press("Escape"); hp.wait_for_timeout(150)

        # 6) 백업 코드 확장 + 백업 파일(.json) 저장 버튼
        hp.goto(LIVE + "freecell.html", wait_until="load"); hp.wait_for_timeout(600)
        hp.locator("#btn-settings").click(); hp.wait_for_timeout(180)
        hp.locator("#btn-backup").click(); hp.wait_for_timeout(300)
        h_bk = hp.evaluate("""() => { const code = document.getElementById('backupOut').value; const r = MD.parseBackupCode(code);
            return { save: document.getElementById('backupFileSave').textContent.trim(), load: document.getElementById('backupFileLoad').textContent.trim(),
              codeOk: r.ok, x: r.ok ? r.snap.x : -1, themes: r.ok ? r.snap.u.themes.length : 0, gallery: r.ok ? Object.keys(r.snap.g).length : 0, len: code.length }; }""")
        check(h_cat, "라이브 백업 모달: 확장된 백업 코드(두뇌 점수·해금 테마 3종·그림 도감 1종 포함) + ‘백업 파일로 저장 (.json)’·‘백업 파일 불러오기’ 버튼",
              "백업 파일로 저장 (.json)" in h_bk["save"] and h_bk["load"] == "백업 파일 불러오기" and h_bk["codeOk"] and h_bk["x"] > 0 and h_bk["themes"] >= 3 and h_bk["gallery"] == 1 and h_bk["len"] < 5000, str(h_bk))
        try:
            with hp.expect_download(timeout=8000) as h_dl_info:
                hp.locator("#backupFileSave").click()
            h_dl = h_dl_info.value
            h_fn = h_dl.suggested_filename
            h_path = str(PROJECT / "test" / "_tmp_live_backup_20261226d.json")
            h_dl.save_as(h_path)
            h_jd = json.loads(Path(h_path).read_text(encoding="utf-8"))
            h_dl_ok = True
            Path(h_path).unlink()
        except Exception as h_dl_e:
            h_fn = ""; h_jd = {}; h_dl_ok = False; h_dl_err = str(h_dl_e)[:160]
        check(h_cat, "라이브 ‘백업 파일로 저장 (.json)’ → hey-my-brain-backup-YYYYMMDD.json 다운로드 · JSON에 두뇌 점수·해금·도감 포함",
              h_dl_ok and h_fn.startswith("hey-my-brain-backup-") and h_fn.endswith(".json") and h_jd.get("app") == "hey-my-brain" and isinstance(h_jd.get("data"), dict)
              and h_jd["data"].get("x") == h_bk["x"] and "navy" in h_jd["data"]["u"]["themes"] and "easy:0" in h_jd["data"]["g"], f"{h_fn} ok={h_dl_ok} {locals().get('h_dl_err', '')}")
        hp.screenshot(path=str(PROJECT / "preview-live-20261226d-backup.png"))
        hp.locator("#backupClose").click(); hp.wait_for_timeout(120)

        # 7) 모바일 390 라이브: 홈 티어 칩 한 줄 전체 + 도감·해금 문구 넘침 0
        hmc = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
        hmp = hmc.new_page(); attach(hmp, "live-h-mobile"); hmp.set_default_timeout(9000)
        hmp.goto(LIVE + "index.html", wait_until="load"); hmp.wait_for_timeout(700)
        h_mh = hmp.evaluate("""() => { const q = document.getElementById('homeTier'); const r = q.getBoundingClientRect(); const meta = document.querySelector('.quick-meta').getBoundingClientRect();
            return { sw: document.documentElement.scrollWidth, left: Math.round(r.left), right: Math.round(r.right), w: Math.round(r.width), metaW: Math.round(meta.width), chips: document.querySelectorAll('.quick-meta .quick-chip').length }; }""")
        check(h_cat + "(모바일)", "라이브 390 홈: 두뇌 점수·티어 칩이 한 줄 전체 · 보조 칩 5개 · 화면 안 · 넘침 0",
              h_mh["sw"] <= 391 and h_mh["left"] >= 0 and h_mh["right"] <= 390 and abs(h_mh["w"] - h_mh["metaW"]) <= 2 and h_mh["chips"] == 5, str(h_mh))
        hmp.screenshot(path=str(PROJECT / "preview-live-20261226d-home-mobile.png"))
        hmp.goto(LIVE + "freecell.html?test=1", wait_until="load"); hmp.wait_for_timeout(650)
        hmp.locator("#btn-tb-more").tap(); hmp.wait_for_timeout(140)
        hmp.locator("#btn-settings").tap(); hmp.wait_for_timeout(280)
        h_ms = hmp.evaluate("""() => { const p = document.getElementById('settingsPop'); const r = p.getBoundingClientRect(); const locks = Array.from(p.querySelectorAll('.sw-lock')).filter(e => !e.hidden);
            return { left: Math.round(r.left), right: Math.round(r.right), sw: document.documentElement.scrollWidth, locks: locks.length,
              clipped: locks.filter(e => { const b = e.getBoundingClientRect(); return b.right > r.right + 1; }).length }; }""")
        check(h_cat + "(모바일)", "라이브 390 설정 팝오버: 잠금 조건 문구 10개가 팝오버 밖으로 잘리지 않음 · 넘침 0", h_ms["locks"] == 10 and h_ms["clipped"] == 0 and h_ms["left"] >= 0 and h_ms["right"] <= 390 and h_ms["sw"] <= 391, str(h_ms))
        hmp.screenshot(path=str(PROJECT / "preview-live-20261226d-mobile-settings.png"))
        hmc.close()
        hctx.close()

        # =====================================================================
        # 20261226d · 배우기 초보자 눈높이 전면 개편 — 라이브 12종 (데스크톱 1440×900 · 모바일 390×844)
        #  · 진행 표시 ‘1 / N단계’ · 행동 태그 · ‘여기를 누르세요’ 말풍선 · ①→②(파란 강조) ·
        #    안내 카드 sticky · 카드가 대상을 가리지 않음 · 대상/말풍선 화면 안 · 모바일 배우기 중 엄지 바 숨김 ·
        #    12종 모두 완주 → 완료 화면 ‘완료’ → [실전 한 판 바로 시작] 닫힘. 대표 라이브 스크린샷 저장.
        # =====================================================================
        tut_cat = "라이브 20261226d 배우기 초보자 개편"
        tut_games = ["freecell", "klondike", "spider", "pyramid", "sudoku", "minesweeper", "mahjong", "shisensho", "gomoku", "kakuro", "nonogram", "memory"]
        tut_shots = {
            "desktop": {"freecell": 0, "spider": 1, "minesweeper": 1, "sudoku": 2, "kakuro": 0, "memory": 3, "pyramid": 0},
            "mobile": {"freecell": 0, "pyramid": 0, "spider": 1, "minesweeper": 1, "sudoku": 2, "kakuro": 0, "memory": 3},
        }
        tut_js = """() => {
          const card = document.getElementById('tutCard'); const cr = card.getBoundingClientRect();
          const ptr = document.getElementById('tutPointer'); const pon = !!ptr && ptr.classList.contains('on'); const pr = pon ? ptr.getBoundingClientRect() : null;
          const tgs = Array.from(document.querySelectorAll('.tut-target')).map(el => { const r = el.getBoundingClientRect(); return { l: Math.round(r.left), t: Math.round(r.top), r: Math.round(r.right), b: Math.round(r.bottom), s2: el.classList.contains('tut-stage-2') }; });
          let ov = false; for (const t of tgs) if (!(t.r < cr.left || t.l > cr.right || t.b < cr.top || t.t > cr.bottom)) ov = true;
          const inView = tgs.length > 0 && tgs.every(t => t.t >= 0 && t.b <= innerHeight && t.l >= 0 && t.r <= innerWidth);
          const pIn = pon && pr.top >= 0 && pr.bottom <= innerHeight && pr.left >= 0 && pr.right <= innerWidth;
          const pOv = pon && !(pr.right < cr.left || pr.left > cr.right || pr.bottom < cr.top || pr.top > cr.bottom);
          const st = MD.tutorial.state(); const tb = document.getElementById('thumbBar');
          return { st, sticky: getComputedStyle(card).position, pointerOn: pon, pointerTxt: ptr ? ptr.textContent.trim() : '', pIn, pOv, ov, inView,
                   count: document.getElementById('tutCount').textContent.trim(), tag: document.getElementById('tutTag').textContent.trim(), tagHidden: document.getElementById('tutTag').hidden,
                   thumbShown: !!tb && getComputedStyle(tb).display !== 'none', sw: document.documentElement.scrollWidth, vw: innerWidth };
        }"""

        def tut_tap(pg, mobile):
            loc = pg.locator(".tut-target").first
            if loc.count() == 0:
                return False
            bb = loc.bounding_box()
            kw = {"position": {"x": min(24, bb["width"] * 0.4), "y": min(8, bb["height"] * 0.25)}} if (bb and bb["height"] >= 30 and bb["width"] >= 26) else {}
            if mobile: loc.tap(timeout=4500, **kw)
            else: loc.click(timeout=4500, **kw)
            return True

        for view in ("desktop", "mobile"):
            mobile = view == "mobile"
            tctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True) if mobile \
                else browser.new_context(viewport={"width": 1440, "height": 900})
            tp = tctx.new_page(); attach(tp, "live-tut-" + view); tp.set_default_timeout(9000)
            seen1 = []; seen2 = []; seenS2 = []
            for g in tut_games:
                tp.goto(LIVE + g + ".html?test=1", wait_until="load"); tp.wait_for_timeout(380)
                try:
                    if tp.locator(".deal-fly").count() > 0:
                        tp.wait_for_function("() => document.querySelectorAll('.deal-fly').length === 0", timeout=4000)
                except Exception:
                    pass
                (tp.locator("#btn-learn").tap if mobile else tp.locator("#btn-learn").click)(); tp.wait_for_timeout(420); tp.wait_for_timeout(760)
                m0 = tp.evaluate(tut_js)
                st0 = m0["st"]
                start_ok = (st0["active"] and m0["count"] == f"1 / {st0['total']}단계" and m0["tag"] and not m0["tagHidden"] and m0["pointerOn"] and bool(m0["pointerTxt"])
                            and m0["sticky"] == "sticky" and (not m0["ov"]) and m0["inView"] and m0["pIn"] and (not m0["pOv"]) and m0["sw"] <= m0["vw"] + 1
                            and (not mobile or not m0["thumbShown"]))
                step_bad = []
                showed = set(); steps = 0
                for _ in range(24):
                    m = tp.evaluate(tut_js); st = m["st"]
                    if st["done"]:
                        break
                    steps += 1
                    if m["count"] != f"{st['idx'] + 1} / {st['total']}단계" or m["tagHidden"] or not m["tag"]: step_bad.append(("head", m["count"], m["tag"]))
                    if not m["pointerOn"] or not m["pIn"] or m["pOv"]: step_bad.append(("ptr", st["idx"]))
                    if m["ov"] or not m["inView"]: step_bad.append(("target", st["idx"]))
                    if mobile and m["thumbShown"]: step_bad.append(("thumb", st["idx"]))
                    txt = m["pointerTxt"]
                    if txt.startswith("①"): seen1.append(g)
                    if txt.startswith("②"): seen2.append(g)
                    if tp.evaluate("() => !!document.querySelector('.tut-target.tut-stage-2')"): seenS2.append(g)
                    if g in tut_shots[view] and tut_shots[view][g] == st["idx"] and g not in showed:
                        tp.screenshot(path=str(PROJECT / f"preview-live-20261226d-tut-{view}-{g}.png")); showed.add(g)
                    if not tut_tap(tp, mobile):
                        step_bad.append(("NO_TARGET", st["idx"])); break
                    tp.wait_for_timeout(700)
                fin = tp.evaluate("""() => { const st = MD.tutorial.state(); return { st, count: document.getElementById('tutCount').textContent.trim(), doneShown: !document.getElementById('tutDone').hidden,
                    ptrOn: !!document.getElementById('tutPointer') && document.getElementById('tutPointer').classList.contains('on') }; }""")
                check(tut_cat + f"({view})", f"{g}: 배우기 시작 — ‘1 / N단계’·행동 태그 · 말풍선 · 카드 sticky · 대상/말풍선 화면 안 · 카드가 대상을 가리지 않음" + (" · 엄지 바 숨김" if mobile else ""),
                      start_ok and not step_bad, str((m0["count"], m0["tag"], m0["pointerTxt"], step_bad[:3])))
                check(tut_cat + f"({view})", f"{g}: {steps}단계 클릭/탭 완주 → ‘완료’ 화면 · 말풍선 숨김 · [실전 한 판 바로 시작] → 튜토리얼 닫고 실전 판",
                      fin["st"]["done"] and fin["doneShown"] and fin["count"] == "완료" and (not fin["ptrOn"]),
                      str((fin["count"], fin["doneShown"], fin["ptrOn"])))
                tp.locator("#tutPlay").click(); tp.wait_for_timeout(420)
                closed = tp.evaluate("() => ({ active: MD.tutorial.state().active, card: !!document.getElementById('tutCard'), lab: document.querySelector('#btn-learn .tb-learn-label').textContent.trim() })")
                if g == tut_games[0]:
                    check(tut_cat + f"({view})", "완료 → [실전 한 판 바로 시작]: 튜토리얼 닫힘 · 카드 제거 · 라벨 ‘배우기’ 복귀",
                          (not closed["active"]) and (not closed["card"]) and closed["lab"] == "배우기", str(closed))
            check(tut_cat + f"({view})", f"①→② 안내: ① 표시 {len(set(seen1))}종 · ② 표시 {len(set(seen2))}종 · 2단계 파란 강조 {len(set(seenS2))}종",
                  len(set(seen1)) >= 8 and len(set(seen2)) >= 7 and len(set(seenS2)) >= 7, str((sorted(set(seen1)), sorted(set(seen2)))))
            tctx.close()

        # ---- 라이브 20261226d: 12종 전 게임 힌트 문구 중복 제거 — #hintBar 말풍선과 .status-line(#status-msg) 겹침 0건 ----
        d_cat = "라이브 20261226d 힌트 문구 중복 제거(12종)"
        dctx = browser.new_context(viewport={"width": 1440, "height": 900})
        dp2 = dctx.new_page(); attach(dp2, "live-hint-dedup"); dp2.set_default_timeout(15000)
        d_games = ["freecell", "klondike", "spider", "pyramid", "sudoku", "kakuro", "minesweeper", "mahjong", "shisensho", "gomoku", "memory", "nonogram"]
        for g in d_games:
            dp2.goto(LIVE + g + ".html?test=1", wait_until="load"); dp2.wait_for_timeout(600)
            if g == "spider":
                try:
                    dp2.wait_for_function("() => !window.__mdTest.dealing() && document.querySelectorAll('.deal-fly').length === 0", timeout=6000)
                except Exception:
                    pass
                dp2.wait_for_timeout(150)
            dp2.locator("#btn-hint").click(); dp2.wait_for_timeout(380)
            d_steps = []
            for st_i in range(3):
                r = dp2.evaluate("""() => { const b = document.getElementById('hintBubble'); const t = b ? b.querySelector('.hb-text') : null; const bar = document.getElementById('hintBar');
                    return { show: !!b && b.classList.contains('show'), inBar: !!(bar && bar.querySelector('#hintBubble')), step: b ? +(b.dataset.step || 0) : 0,
                        bubble: t ? (t.textContent || '') : '', msg: (document.getElementById('status-msg') || {}).textContent || '',
                        statusLine: (document.querySelector('.status-line') || {}).textContent || '' }; }""")
                d_steps.append(r)
                if st_i < 2:
                    nx = dp2.locator("#hintBubble .hb-next")
                    if nx.count() and nx.is_visible():
                        nx.click(); dp2.wait_for_timeout(280)
            d_dup = [ix + 1 for ix, s in enumerate(d_steps) if hint_dup(s["bubble"], s["msg"]) or hint_dup(s["bubble"], s["statusLine"])]
            d_ok = all(s["show"] and s["inBar"] and s["step"] == ix + 1 and s["bubble"].startswith(f"{ix + 1}단계") and hint_not_dup(s["bubble"], s["msg"]) and hint_not_dup(s["bubble"], s["statusLine"]) for ix, s in enumerate(d_steps))
            check(d_cat, f"{g}: 힌트 1→2→3단계 #hintBar 말풍선 표시 · .status-line에 같은 문장 중복 없음", d_ok and not d_dup,
                  str({"steps": [s["step"] for s in d_steps], "dup": d_dup, "bub2": d_steps[1]["bubble"][:48], "msg": d_steps[1]["msg"][:36]}))
            try:
                dp2.locator("#hintBubble .hb-close").click(timeout=1500); dp2.wait_for_timeout(140)
            except Exception:
                pass
            d_closed = dp2.evaluate("() => ({ show: (document.getElementById('hintBubble') || {}).classList && document.getElementById('hintBubble').classList.contains('show'), msg: (document.getElementById('status-msg') || {}).textContent || '' })")
            check(d_cat, f"{g}: 힌트 닫기(✕) → 말풍선 숨김 · 상태 줄에 힌트 문장 남지 않음", (not d_closed["show"]) and hint_not_dup(d_steps[-1]["bubble"], d_closed["msg"]), str(d_closed)[:120])
        dctx.close()

        # ---- 라이브 20261226d: ① 명칭 변경(크로스 섬) ② 『배우기』 안내 카드 좌우 스와이프 ③ 크로스 섬 모바일 좌우 고정(390·360) ----
        rn_cat = "라이브 20261226d 크로스 섬(Cross Sums) 명칭"
        rn_bad = []
        rn_html = {}
        for rp in PAGES:
            u = LIVE + (rp or "index.html")
            try:
                rn_html[rp] = urlopen(Request(u, headers={"User-Agent": "Mozilla/5.0", "Cache-Control": "no-cache"}), timeout=20).read().decode("utf-8", "replace")
            except Exception as ex:
                rn_bad.append((rp, str(ex)[:36]))
                continue
            if "카쿠로" in rn_html[rp] or "Kakuro" in rn_html[rp]:
                rn_bad.append(rp)
        check(rn_cat, f"라이브 {len(PAGES)}개 페이지 전수: 사용자 노출 텍스트에 '카쿠로'/'Kakuro' 0건", not rn_bad, str(rn_bad[:5]))
        kh = rn_html.get("kakuro.html", ""); ih = rn_html.get("", "")
        check(rn_cat, "라이브 kakuro.html: 제목 '크로스 섬 (Cross Sums · 숫자 합계 퍼즐)' · aria-label '크로스 섬 퍼즐' · 홈 카드 '크로스 섬' · 가이드 링크 '크로스 섬'",
              "크로스 섬 (Cross Sums · 숫자 합계 퍼즐)" in kh and 'aria-label="크로스 섬 퍼즐"' in kh and "<h3>크로스 섬</h3>" in ih and "<b>크로스 섬</b>" in rn_html.get("guides.html", ""), "")
        c2_cat = "라이브 20261226d 배우기 스와이프"
        c2ctx = browser.new_context(viewport={"width": 1440, "height": 900})
        c2p = c2ctx.new_page(); attach(c2p, "live-tut-swipe"); c2p.set_default_timeout(15000)
        c2p.goto(LIVE + "freecell.html?test=1", wait_until="load"); c2p.wait_for_timeout(700)
        c2p.locator("#btn-learn").click(); c2p.wait_for_timeout(650)
        TJS = """() => { const s = MD.tutorial.state(); const h = document.getElementById('tutSwipeHint'); const c = document.getElementById('tutCard');
            return { active: s.active, idx: s.idx, total: s.total, done: s.done, count: s.count, what: s.what, targets: s.targets,
                hint: h ? h.textContent : '', hintVis: !!h && h.getBoundingClientRect().height > 0, touchAction: c ? getComputedStyle(c).touchAction : '',
                sw: document.documentElement.scrollWidth, vw: innerWidth }; }"""
        tw0 = c2p.evaluate(TJS)
        def _ldrag(dx, dy, sel="#tutMain"):
            b = c2p.locator(sel).first.bounding_box()
            x = b["x"] + b["width"] / 2; y = b["y"] + b["height"] / 2
            c2p.mouse.move(x, y); c2p.mouse.down()
            for i in range(1, 9):
                c2p.mouse.move(x + dx * i / 8, y + dy * i / 8); c2p.wait_for_timeout(12)
            c2p.mouse.up(); c2p.wait_for_timeout(340)
        _ldrag(-90, 0); tw1 = c2p.evaluate(TJS)
        _ldrag(90, 0); tw2 = c2p.evaluate(TJS)
        check(c2_cat, "라이브 프리셀 배우기: 안내 문구(#tutSwipeHint) · touch-action pan-y · 왼쪽 드래그 → 다음 단계(2 / 5단계) · 오른쪽 드래그 → 1단계 복귀 · 페이지 가로 넘침 0",
              tw0["active"] and tw0["hintVis"] and "좌우로 밀어" in tw0["hint"] and "pan-y" in tw0["touchAction"] and tw0["sw"] <= 1441
              and tw1["idx"] == 1 and tw1["count"] == "2 / 5단계" and tw2["idx"] == 0 and tw2["count"] == "1 / 5단계" and tw2["sw"] <= 1441,
              str({"i": [tw0["idx"], tw1["idx"], tw2["idx"]], "c": [tw1["count"], tw2["count"]], "hint": tw0["hint"]}))
        c2p.locator("#tutExit").click(); c2p.wait_for_timeout(280)
        check(c2_cat, "라이브 프리셀 배우기: 카드 안 [배우기 종료] 버튼 클릭 → 튜토리얼 닫힘", not c2p.evaluate("() => MD.tutorial.state().active"))
        c2ctx.close()
        c2m = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
        c2mp = c2m.new_page(); attach(c2mp, "live-tut-swipe-m"); c2mp.set_default_timeout(15000)
        c2mp.goto(LIVE + "sudoku.html?test=1", wait_until="load"); c2mp.wait_for_timeout(700)
        c2mp.locator("#btn-learn").tap(); c2mp.wait_for_timeout(700)
        mt0 = c2mp.evaluate(TJS)
        cdp2 = c2m.new_cdp_session(c2mp)
        def _ltouch(dx, dy):
            b = c2mp.locator("#tutMain").first.bounding_box()
            x = b["x"] + b["width"] / 2; y = b["y"] + b["height"] / 2
            cdp2.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [{"x": x, "y": y, "id": 1}]})
            for i in range(1, 9):
                cdp2.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [{"x": x + dx * i / 8, "y": y + dy * i / 8, "id": 1}]}); c2mp.wait_for_timeout(12)
            cdp2.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []}); c2mp.wait_for_timeout(360)
        _ltouch(-90, 0); mt1 = c2mp.evaluate(TJS)
        _ltouch(90, 0); mt2 = c2mp.evaluate(TJS)
        check(c2_cat, "라이브 모바일 390 터치: 스도쿠 배우기 카드 왼쪽 스와이프 → 2단계 · 오른쪽 스와이프 → 1단계 복귀 · 가로 넘침 0",
              mt0["active"] and mt0["sw"] <= 391 and mt1["idx"] == 1 and mt1["count"].startswith("2 / ") and mt2["idx"] == 0 and mt2["count"].startswith("1 / "),
              str({"i": [mt0["idx"], mt1["idx"], mt2["idx"]], "c": [mt1["count"], mt2["count"], mt0["sw"]]}))
        c2mp.locator("#tutExit").tap(); c2mp.wait_for_timeout(260)
        check(c2_cat, "라이브 모바일 390: 카드 안 [배우기 종료] 탭 → 튜토리얼 닫힘", not c2mp.evaluate("() => MD.tutorial.state().active"))
        c2m.close()

        ks_cat = "라이브 20261226d 크로스 섬 모바일 좌우 고정(390·360)"
        KMJS = """() => { const g = document.getElementById('kkGrid'); const r = g.getBoundingClientRect(); const c = document.querySelector('.kk-card').getBoundingClientRect(); const s = document.querySelector('.kk-side').getBoundingClientRect();
            return { vw: innerWidth, deSW: document.documentElement.scrollWidth, bodySW: document.body.scrollWidth, sx: Math.round(window.scrollX),
                cell: parseInt(g.style.getPropertyValue('--kk-cell') || '0', 10), n: +g.style.getPropertyValue('--kk-n') || 0,
                gl: Math.round(r.left), gr: Math.round(r.right), cl: Math.round(c.left), cr: Math.round(c.right), sl: Math.round(s.left), sr: Math.round(s.right) }; }"""
        def _kfine(m):
            return (m["deSW"] <= m["vw"] and m["bodySW"] <= m["vw"] and m["sx"] == 0 and m["gl"] >= 0 and m["gr"] <= m["vw"]
                    and m["cl"] >= 0 and m["cr"] <= m["vw"] and m["sl"] >= 0 and m["sr"] <= m["vw"])
        for kvw, kvh in ((390, 844), (360, 800)):
            kctx = browser.new_context(viewport={"width": kvw, "height": kvh}, device_scale_factor=2, is_mobile=True, has_touch=True)
            kp = kctx.new_page(); attach(kp, f"live-kk-stable-{kvw}"); kp.set_default_timeout(15000)
            kp.goto(LIVE + "kakuro.html?test=1", wait_until="load"); kp.wait_for_timeout(700)
            if kvw == 390:
                kt = kp.evaluate("() => ({ title: document.title, aria: document.getElementById('kkGrid').getAttribute('aria-label'), h1: (document.querySelector('.game-head h1, h1') || {}).textContent ? document.querySelector('.game-head h1, h1').textContent.trim() : '', old: document.body.innerText.includes('카쿠로') || document.body.innerText.includes('Kakuro') })")
                check(rn_cat, "라이브 브라우저 kakuro.html: title·격자 aria-label '크로스 섬 퍼즐' · 화면 텍스트에 옛 이름 0건", "크로스 섬" in kt["title"] and "Cross Sums" in kt["title"] and kt["aria"] == "크로스 섬 퍼즐" and (not kt["old"]), str(kt)[:180])
            for kbtn, kname, kn in (("#btn-easy", "5×5", 5), ("#btn-medium", "7×7", 7), ("#btn-hard", "9×9", 9)):
                if not kp.evaluate("() => { const t = document.querySelector('.game-toolbar'); return !!t && t.classList.contains('expanded'); }"):
                    kp.locator("#btn-tb-more").tap(); kp.wait_for_timeout(170)
                kp.locator(kbtn).tap(); kp.wait_for_timeout(420); kp.keyboard.press("Escape"); kp.wait_for_timeout(120)
                km0 = kp.evaluate(KMJS)
                kp.locator("#btn-hint").tap(); kp.wait_for_timeout(380)
                km1 = kp.evaluate(KMJS)
                if kp.locator("#hintBubble .hb-close").count():
                    kp.locator("#hintBubble .hb-close").tap(); kp.wait_for_timeout(220)
                kp.evaluate("() => { if (window.__kkOrigIH === undefined) window.__kkOrigIH = window.innerHeight; Object.defineProperty(window, 'innerHeight', { configurable: true, get: function () { return window.__kkOrigIH - 110; } }); window.dispatchEvent(new Event('resize')); }")
                kp.wait_for_timeout(260)
                km2 = kp.evaluate(KMJS)
                kp.evaluate("() => { Object.defineProperty(window, 'innerHeight', { configurable: true, get: function () { return window.__kkOrigIH; } }); window.dispatchEvent(new Event('resize')); }")
                kp.wait_for_timeout(260)
                km3 = kp.evaluate(KMJS)
                check(ks_cat, f"라이브 모바일 {kvw}px 크로스 섬 {kname}: 시작·힌트 모두 scrollWidth ≤ innerWidth · 격자/카드/패널 화면 안 · 칸 {km0['cell']}px · 주소창처럼 innerHeight만 바뀌어도 칸·격자 폭 그대로",
                      km0["n"] == kn and _kfine(km0) and _kfine(km1) and _kfine(km2) and _kfine(km3)
                      and km2["cell"] == km0["cell"] and km3["cell"] == km0["cell"] and km2["gr"] == km0["gr"] and km0["cell"] >= 30,
                      str({"n": km0["n"], "cell": [km0["cell"], km2["cell"], km3["cell"]], "sw": [km0["deSW"], km1["deSW"], km2["deSW"]], "gr": [km0["gr"], km2["gr"]], "vw": km0["vw"]}))
            kctx.close()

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
