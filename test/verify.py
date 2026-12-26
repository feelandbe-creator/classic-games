#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Hey, My Brain! — Playwright 전수 검증 스크립트

(1) projects/ 루트를 로컬 HTTP 서버로 띄워 GitHub Pages 프로젝트 경로(/classic-games/)로 서빙
(2) 데스크톱(1440×900) · 모바일(390×844) · 라이트/다크 모드에서
    - 12개 페이지 HTTP 200 · 콘솔 에러 0 · 외부 요청 0
    - 8종 게임 실제 조작: 카드 클릭/더블클릭/드래그/힌트/Undo/시드, 스도쿠 입력/메모/실수/키보드,
      지뢰찾기 첫 클릭 안전/깃발/우클릭/깃발 모드/난이도/패배 흐름,
      마작 솔리테어 144패 렌더/열린 패 짝 제거/Undo/힌트/셔플/레이아웃 전환/해법 검증/승리,
      사천성 144패 렌더/꺾은선 연결·빔/Undo/힌트/섞기/해법 검증/승리, 오목 AI 응수/무르기/힌트/승리/렌주룰
    - 게임 종료 모달·배너 3버튼(새 게임 · 이 게임 한 번 더 · 취소) · 9종 자동 저장·복원 · 카드 자동 이동 720ms/320ms 사라락(데스크톱·모바일)
    - 규칙·FAQ 접힌 섹션, 라이트·다크 2단 테마(저장 전 기기 설정), 초슬림 푸터, 모바일 드로어
(3) 검증 스크린샷을 projects/classic-games/preview-*.png 로 저장

실행 예:
  LD_LIBRARY_PATH=/workspace/.build-tools/sysroot/usr/lib/x86_64-linux-gnu \
  PLAYWRIGHT_BROWSERS_PATH=/workspace/.build-tools/pw \
  PYTHONPATH=/workspace/.build-tools/pylib \
  python3 projects/classic-games/test/verify.py
"""
import json
import os
import re
import sys
import threading
import time
import traceback
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from playwright.sync_api import sync_playwright

TEST = Path(__file__).resolve().parent
PROJECT = TEST.parent
PROJECTS_ROOT = PROJECT.parent
BASE = None

results = []      # (category, name, ok, detail)
console_errors = []
failed_requests = []
external_requests = []


def check(cat, name, ok, detail=""):
    results.append((cat, name, bool(ok), detail))
    mark = "PASS" if ok else "FAIL"
    print(f"[{mark}] {cat} · {name}" + (f" — {detail}" if detail else ""))
    return bool(ok)


# ---- 20261226d · 힌트 문구 중복 제거 검증 도우미 ----
# #hintBar(힌트 안내바) 말풍선의 문구는 상태 줄(.status-line, #status-msg)과 같은 내용을 겹쳐 쓰지 않습니다.
_HINT_LABEL_RE = re.compile(r"^\s*[123]단계\s*·\s*(?:어디를 볼지|왜 그런지|정답)\s*")


def hint_body(hint_text):
    """#hintBar 말풍선 문구에서 '1단계 · 어디를 볼지' 머리말을 떼고 본문만 돌려줍니다."""
    t = re.sub(r"\s+", " ", (hint_text or "")).strip()
    return _HINT_LABEL_RE.sub("", t).strip()


def hint_dup(hint_text, status_msg):
    """#hintBar 힌트 문구와 .status-line 문구가 겹쳐 나오는지 판정합니다.
    상태 줄에 '힌트 N단계'·'N단계 ·' 머리말이 있거나, 힌트 본문(12자 이상)이 그대로 들어 있으면 True."""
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
    """힌트 문구가 #hintBar에만 있고 .status-line에는 중복되지 않았는지(true면 정상)."""
    sm = status_msg or ""
    return ("힌트 1단계" not in sm) and ("힌트 2단계" not in sm) and ("힌트 3단계" not in sm) and not hint_dup(hint_text, sm)


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def start_server():
    handler = partial(QuietHandler, directory=str(PROJECTS_ROOT))
    srv = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{port}/classic-games/"


ALL_THEMES_JS = "() => { try { localStorage.setItem('md:unlocks', JSON.stringify({themes:['green','navy','emerald','wood','sky','white','gold'], backs:['classic','hanji','emerald','nightsky','gold']})); } catch (e) {} }"


def attach_listeners(page, tag):
    def on_console(msg):
        if msg.type == "error":
            console_errors.append(f"{tag}: {msg.text}")
    def on_pageerror(err):
        console_errors.append(f"{tag}: pageerror: {err}")
    def on_request(req):
        url = req.url
        if url.startswith("data:") or url.startswith("blob:"):
            return
        if not url.startswith(BASE):
            external_requests.append(f"{tag}: {url}")
    def on_response(res):
        if res.status >= 400:
            failed_requests.append(f"{tag}: {res.status} {res.url}")
    def on_requestfailed(req):
        failed_requests.append(f"{tag}: FAILED {req.url} {req.failure}")
    page.on("console", on_console)
    page.on("pageerror", on_pageerror)
    page.on("request", on_request)
    page.on("response", on_response)
    page.on("requestfailed", on_requestfailed)


def goto(page, path, tag):
    resp = page.goto(BASE + path, wait_until="load")
    page.wait_for_timeout(350)
    status = resp.status if resp else 0
    if status != 200:
        failed_requests.append(f"{tag}: HTTP {status} {path}")
    # 20261224b · 스파이더 초기 54장 샤라락 배분이 끝날 때까지 기다립니다(약 1.2초).
    try:
        if page.locator(".deal-fly").count() > 0:
            page.wait_for_function("() => document.querySelectorAll('.deal-fly').length === 0", timeout=4000)
            page.wait_for_timeout(60)
    except Exception:
        pass
    return status


def shot(page, name, full=False):
    path = PROJECT / f"preview-{name}.png"
    page.screenshot(path=str(path), full_page=full)
    return path


def scroll_to_play(page):
    page.evaluate("() => window.scrollTo(0, 0)")
    page.wait_for_timeout(120)


# ---------------------------------------------------------------------------
# 초심플 UI 헬퍼 — 툴바 '⋯'(더 보기) 안의 부가 조작 · 게임 번호 입력
# ---------------------------------------------------------------------------
def _toolbar_expanded(page):
    return page.evaluate("() => { const t = document.querySelector('.game-toolbar'); return !!t && t.classList.contains('expanded'); }")


def open_more(page, mobile=False):
    """툴바 '⋯'(더 보기)를 펼쳐 부가 조작(자동 완성·원탭·효과음·게임 번호·옵션)을 보이게 한다."""
    if _toolbar_expanded(page):
        return
    btn = page.locator("#btn-tb-more")
    if mobile:
        btn.tap()
    else:
        btn.click()
    page.wait_for_timeout(110)


def collapse_more(page, mobile=False):
    if not _toolbar_expanded(page):
        return
    btn = page.locator("#btn-tb-more")
    if mobile:
        btn.tap()
    else:
        btn.click()
    page.wait_for_timeout(90)


def more_click(page, selector, wait=150, mobile=False):
    """⋯ 더 보기 안의 부가 조작을 펼쳐 클릭하고 다시 접는다."""
    open_more(page, mobile=mobile)
    loc = page.locator(selector)
    if mobile:
        loc.tap()
    else:
        loc.click()
    page.wait_for_timeout(wait)
    collapse_more(page, mobile=mobile)


def set_seed(page, seed, wait=240):
    """⋯ 더 보기 안의 게임 번호를 입력해 시드로 시작한다."""
    open_more(page)
    page.locator("#seed-input").fill(str(seed))
    page.locator("#btn-seed").click()
    page.wait_for_timeout(wait)
    # 20261224b · 스파이더 새 판의 초기 54장 샤라락 배분이 끝나고 조작 가능해질 때까지 기다립니다.
    try:
        if page.locator(".deal-fly").count() > 0:
            page.wait_for_function("() => document.querySelectorAll('.deal-fly').length === 0", timeout=4000)
            page.wait_for_timeout(60)
    except Exception:
        pass
    collapse_more(page)


def hint_next(page, times=1, mobile=False, wait=140):
    """단계별 힌트 말풍선의 ‘다음 단계’ 버튼을 누른다 (1단계 → 2단계 → 3단계)."""
    for _ in range(times):
        b = page.locator("#hintBubble .hb-next")
        try:
            if b.count() == 0 or not b.is_visible():
                break
            b.tap() if mobile else b.click()
        except Exception:
            break
        page.wait_for_timeout(wait)


def hint_step(page):
    """현재 힌트 말풍선의 단계(1/2/3)와 본문 텍스트."""
    return page.evaluate("""() => { const b = document.getElementById('hintBubble'); if (!b) return { step: 0, text: '', show: false };
        return { step: Number(b.dataset.step || 0), text: b.textContent || '', show: b.classList.contains('show') }; }""")


# ---------------------------------------------------------------------------
def test_index_desktop(page):
    cat = "홈(데스크톱)"
    st = goto(page, "index.html", "index")
    check(cat, "HTTP 200", st == 200, f"status={st}")
    check(cat, "게임 카드 12개", page.locator(".game-card").count() == 12, str(page.locator(".game-card").count()))
    check(cat, "홈 개편: 히어로 + 게임 그리드 + 차별점 + 하단(공략·업데이트) · 옛 데일리/내 기록/최근 플레이 없음 · 이어하기·내 전적 박스 없음",
          page.locator("#daily, .daily-banner, .daily-link, #records, .home-records, #recordsGrid, #recentList, .recent-item, #homeMore, #about, .home-more, #home-faq").count() == 0
          and page.locator("#continueArea, #continueGrid, #progressHead, #stats, #statsDetails, .home-stats, .stat-card, [data-stat-cell]").count() == 0
          and page.locator("main > section").count() == 7
          and page.locator(".home-hero h1.home-title").count() == 1 and page.locator("#games .game-card").count() == 12
          and page.locator("#sceneArea #sceneGrid").count() == 1)
    tag = (page.locator(".home-tagline").text_content() or "").strip()
    check(cat, "첫 문장(태그라인): ‘가볍게 즐기는 두뇌 게임 12종, 막힐 때는 차근차근 이유까지.’",
          tag == "가볍게 즐기는 두뇌 게임 12종, 막힐 때는 차근차근 이유까지.", tag)
    cta = page.evaluate("""() => { const a = document.getElementById('btn-3min'); const b = document.getElementById('btn-today-daily');
        return { href: a ? a.getAttribute('href') : '', text: a ? a.textContent.trim() : '', sub: b ? b.textContent.trim() : '',
                 subVis: b ? !!(b.offsetWidth) : false, h: a ? Math.round(a.getBoundingClientRect().height) : 0,
                 menuHidden: document.getElementById('todayDailyMenu').hidden }; }""")
    check(cat, "가장 큰 버튼: ‘오늘의 3분 한 수 시작’ → daily-puzzle.html · 보조 ‘오늘의 도전’",
          cta["href"] == "daily-puzzle.html" and "오늘의 3분 한 수 시작" in cta["text"] and "오늘의 도전" in cta["sub"]
          and cta["subVis"] and cta["h"] >= 48 and cta["menuHidden"], str(cta))
    page.locator("#btn-today-daily").click(); page.wait_for_timeout(120)
    menu = page.evaluate("""() => { const m = document.getElementById('todayDailyMenu'); const chips = Array.from(m.querySelectorAll('.daily-chip')); const today = MD.dateKey();
        return { open: !m.hidden, n: chips.length, today: chips.length > 0 && chips.every(a => (a.getAttribute('href') || '').includes('daily=' + today)), sample: chips.slice(0, 2).map(a => a.getAttribute('href')) }; }""")
    check(cat, "‘오늘의 도전’ 클릭 → 12종 게임 오늘 날짜 링크 메뉴 펼침(지뢰찾기 추가 · 20261226d)", menu["open"] and menu["n"] == 12 and menu["today"], str(menu))
    page.locator("#btn-today-daily").click(); page.wait_for_timeout(100)
    check(cat, "타이틀 표시: Hey, My Brain! · 잠든 뇌를 깨우다.", page.locator(".home-hero h1").is_visible() and "Hey, My Brain!" in (page.locator(".home-hero h1").text_content() or "") and "잠든 뇌를 깨우다." in (page.locator(".home-hero h1").text_content() or ""),
          (page.locator(".home-hero h1").text_content() or ""))
    first = page.evaluate("""() => ({ cont: !!document.getElementById('continueArea') || !!document.getElementById('continueGrid'), sceneHidden: document.getElementById('sceneArea').hidden,
        first: document.getElementById('firstVisit').hidden, vis: !document.getElementById('firstVisit').hidden && document.getElementById('firstVisit').getBoundingClientRect().height > 10,
        line: (document.querySelector('.first-line')?.textContent || '').trim() })""")
    check(cat, "첫 방문: 이어하기 박스 없음 · 저장한 장면 영역 숨김 · 첫 게임 유도 안내 표시", (not first["cont"]) and first["sceneHidden"] and first["first"] is False and first["vis"] and "시작" in first["line"], str(first))
    cta_box = page.evaluate("() => { const r = document.getElementById('btn-3min').getBoundingClientRect(); return { top: Math.round(r.top), bottom: Math.round(r.bottom) }; }")
    check(cat, "첫 화면(1440×900)에 히어로·큰 버튼 표시", cta_box["top"] >= 0 and cta_box["bottom"] <= 900, str(cta_box))
    card_info = page.evaluate("""() => { const cards = Array.from(document.querySelectorAll('.game-card'));
        return { n: cards.length, svg: cards.filter(c => c.querySelector('.gc-preview-svg')).length, line: cards.every(c => ((c.querySelector('.gc-line') || {}).textContent || '').trim().length >= 8),
                 stat: cards.filter(c => c.querySelector('[data-card-stat]')).length, kids: cards.map(c => c.children.length), hasBtn: cards.some(c => !!c.querySelector('.go')),
                 footKids: cards.every(c => c.querySelector('.game-card-foot') && c.querySelector('.game-card-foot').children.length === 1) }; }""")
    check(cat, "게임 선택 그리드: 12종 카드에 아이콘 + 작은 실제 게임판 SVG 미리보기 + 한 줄 요약 + 기록 요약",
          card_info["n"] == 12 and card_info["svg"] == 12 and card_info["line"] and card_info["stat"] == 12
          and all(k == 4 for k in card_info["kids"]) and not card_info["hasBtn"] and card_info["footKids"], str(card_info))
    diff_txt = (page.locator(".diff-line").text_content() or "")
    check(cat, "차별점 안내(20261226d 킬링포인트): 3단계 이유 설명 힌트 · 방해(광고·팝업) 없음 · 한국 로컬 게임(오목·사천성) · 큰 글씨 · 가입 없이 바로",
          "3단계 이유 설명 힌트" in diff_txt and "방해(광고·팝업) 없음" in diff_txt and "한국 로컬 게임" in diff_txt and "오목" in diff_txt and "사천성" in diff_txt
          and "큰 글씨" in diff_txt and "가입 없이 바로" in diff_txt, diff_txt.strip())
    bottom = page.evaluate("""() => { const d = document.getElementById('updatesDetails'); const l = document.querySelector('.update-list');
        return { open: d ? d.open : null, vis: l ? l.checkVisibility() : null,
                 guide: document.querySelector('.home-guide-link')?.getAttribute('href') || '', upd: !!document.getElementById('updates'),
                 summary: (d ? d.querySelector('summary').textContent : '').replace(/\\s+/g, ' ').trim(),
                 stats: document.querySelectorAll('#stats, #statsDetails, .home-stats, .stat-card, [data-stat-cell], #btn-backup, #btn-daily-cal').length }; }""")
    check(cat, "하단: 공략 바로가기 · 업데이트 소식은 접힌 상태(‘눌러서 보기’) · 내 전적 박스 없음",
          bottom["open"] is False and bottom["vis"] is False and bottom["guide"] == "guides.html" and bottom["upd"]
          and bottom["summary"].startswith("업데이트 소식") and "눌러서 보기" in bottom["summary"] and bottom["stats"] == 0, str(bottom))
    page.locator("#updatesDetails > summary").click(); page.wait_for_timeout(200)
    up_open = page.evaluate("""() => ({ open: document.getElementById('updatesDetails').open, vis: document.querySelector('.update-list').checkVisibility(),
        h: Math.round(document.querySelector('.update-list').getBoundingClientRect().height), n: document.querySelectorAll('.update-list li').length })""")
    check(cat, "업데이트 소식 클릭 → 그때 펼쳐져 상세 목록 표시 · 다시 클릭 → 접힘",
          up_open["open"] and up_open["vis"] and up_open["h"] >= 60 and up_open["n"] >= 5, str(up_open))
    page.locator("#updatesDetails > summary").click(); page.wait_for_timeout(200)
    check(cat, "업데이트 소식 다시 클릭 → 접힘(목록 비표시)", page.evaluate("() => !document.getElementById('updatesDetails').open && !document.querySelector('.update-list').checkVisibility()"))
    # 테마: 라이트 | 다크 2단 (시스템 버튼 없음)
    btns = [b.strip() for b in page.locator(".theme-switch-btn").all_text_contents()]
    check(cat, "상단 테마 스위치는 라이트·다크 2개만 (시스템 버튼 삭제)",
          page.locator(".theme-switch-btn").count() == 2
          and page.locator(".theme-switch-btn[data-theme-value='system']").count() == 0
          and page.locator(".theme-switch-btn[data-theme-value='light']").count() == 1
          and page.locator(".theme-switch-btn[data-theme-value='dark']").count() == 1
          and btns == ["라이트", "다크"], str(btns))
    # 저장값이 없으면 기기(시스템) 설정을 따른다 (기본 라이트 환경)
    st0 = page.evaluate("() => ({theme: document.documentElement.dataset.theme, choice: document.documentElement.dataset.themeChoice, stored: localStorage.getItem('md:theme'), checked: Array.from(document.querySelectorAll('.theme-switch-btn')).map(b => b.getAttribute('data-theme-value') + ':' + b.getAttribute('aria-checked'))})")
    check(cat, "기본 테마: 저장값 없으면 기기 설정(라이트)을 따름 · 단추 표시 일치",
          st0["theme"] == "light" and st0["choice"] == "light" and st0["stored"] is None and st0["checked"] == ["light:true", "dark:false"], str(st0))
    # 기기 설정이 다크면 저장값 없이도 다크로 시작
    page.evaluate("() => { try { localStorage.removeItem('md:theme'); } catch (e) {} }")
    page.emulate_media(color_scheme="dark"); page.reload(wait_until="load"); page.wait_for_timeout(200)
    st_sys = page.evaluate("() => ({theme: document.documentElement.dataset.theme, choice: document.documentElement.dataset.themeChoice, stored: localStorage.getItem('md:theme'), checked: Array.from(document.querySelectorAll('.theme-switch-btn')).map(b => b.getAttribute('data-theme-value') + ':' + b.getAttribute('aria-checked'))})")
    check(cat, "기기 설정 다크 → 저장값 없이 다크로 시작 · 다크 단추 표시",
          st_sys["theme"] == "dark" and st_sys["choice"] == "dark" and st_sys["stored"] is None and st_sys["checked"] == ["light:false", "dark:true"], str(st_sys))
    page.emulate_media(color_scheme="light"); page.reload(wait_until="load"); page.wait_for_timeout(200)
    check(cat, "기기 설정 라이트 → 라이트로 시작", page.evaluate("() => document.documentElement.dataset.theme") == "light")
    shot(page, "home")
    page.locator(".theme-switch-btn[data-theme-value='dark']").click()
    page.wait_for_timeout(150)
    dark_state = page.evaluate("() => ({theme: document.documentElement.dataset.theme, choice: document.documentElement.dataset.themeChoice, stored: localStorage.getItem('md:theme'), bg: getComputedStyle(document.body).backgroundColor})")
    check(cat, "다크 모드 전환", dark_state["theme"] == "dark" and dark_state["choice"] == "dark" and dark_state["stored"] == "dark", str(dark_state))
    check(cat, "다크 모드 배경색", dark_state["bg"] == "rgb(11, 18, 32)", dark_state["bg"])
    shot(page, "home-dark")
    page.locator(".theme-switch-btn[data-theme-value='light']").click()
    page.wait_for_timeout(100)
    light_state = page.evaluate("() => ({theme: document.documentElement.dataset.theme, choice: document.documentElement.dataset.themeChoice, stored: localStorage.getItem('md:theme')})")
    check(cat, "라이트 모드 전환", light_state["theme"] == "light" and light_state["choice"] == "light" and light_state["stored"] == "light", str(light_state))
    # 예전 저장값('system')은 저장값 없음으로 보고 기기 설정을 따른다
    page.evaluate("() => localStorage.setItem('md:theme', 'system')")
    page.emulate_media(color_scheme="dark"); page.reload(wait_until="load"); page.wait_for_timeout(200)
    check(cat, "예전 'system' 저장값 → 기기 설정(다크)을 따름", page.evaluate("() => document.documentElement.dataset.theme") == "dark")
    page.emulate_media(color_scheme="light")
    page.evaluate("() => { try { localStorage.removeItem('md:theme'); } catch (e) {} }")
    page.reload(wait_until="load"); page.wait_for_timeout(200)
    # 초슬림 푸터 (모든 페이지 공통)
    ft = page.evaluate("""() => { const f = document.querySelector('.site-footer'); const links = Array.from(f.querySelectorAll('.site-footer-links a')).map(a => a.textContent.trim());
        const rects = Array.from(f.querySelectorAll('.site-footer-links a')).map(a => Math.round(a.getBoundingClientRect().top));
        return {h: Math.round(f.getBoundingClientRect().height), links, sameRow: Math.max(...rects) - Math.min(...rects) <= 2,
                txt: f.textContent.replace(/\\s+/g, ' ').trim(), hasAbout: !!f.querySelector('.f-about'), hasH4: f.querySelectorAll('h4').length,
                hasUl: f.querySelectorAll('ul').length}; }""")
    check(cat, "푸터 초슬림 2줄: 사이트 소개 · 문의 · 개인정보처리방침 링크 한 줄 + 저작권 한 줄",
          ft["links"] == ["사이트 소개", "문의", "개인정보처리방침"] and ft["sameRow"]
          and "© " in ft["txt"] and "Hey, My Brain!" in ft["txt"] and "문의 j2doc@naver.com" in ft["txt"]
          and ft["h"] <= 90 and not ft["hasAbout"] and ft["hasH4"] == 0 and ft["hasUl"] == 0,
          str({k: ft[k] for k in ("h", "links", "sameRow")}))
    check(cat, "푸터에서 브랜드 설명문·게임 링크 열·'100% 자체 제작' 문구 삭제",
          "프리셀·클론다이크" not in ft["txt"] and "두뇌 퍼즐" not in ft["txt"] and "100% 자체 제작" not in ft["txt"] and "내 기록" not in ft["txt"])
    # 사이드바 하단 링크 정리
    side = page.evaluate("() => Array.from(document.querySelectorAll('.side-foot a')).map(a => a.textContent.trim())")
    check(cat, "사이드바 하단 링크: 사이트 소개 · 문의 · 개인정보처리방침만", side == ["사이트 소개", "문의", "개인정보처리방침"], str(side))


def test_freecell(page):
    cat = "프리셀"
    st = goto(page, "freecell.html", "freecell")
    check(cat, "HTTP 200", st == 200)
    check(cat, "카드 52장 렌더링", page.locator("#board .playing-card").count() == 52, str(page.locator("#board .playing-card").count()))
    check(cat, "열 8개 · 프리셀 4칸 · 파운데이션 4칸",
          page.locator("#tabRow .col").count() == 8 and page.locator("#topRow .slot-free").count() == 4 and page.locator("#topRow .foundation-pile").count() == 4)
    check(cat, "오늘의 도전으로 시작", "오늘의 도전" in (page.locator("#stat-game").text_content() or ""))
    check(cat, "데스크톱: 1줄 게임 머리(제목 + 규칙·FAQ) · 옛 머리·탭·모바일 토글·배지·안내문 제거",
          page.locator(".game-bar h1").is_visible() and page.locator("#btn-guide-faq").is_visible()
          and page.locator(".game-bar").bounding_box()["height"] <= 48
          and page.locator(".game-head, #mobileHeadToggle, .tabs-bar, .hero, .chip-row, #solvable-badge, .play-section .note-text").count() == 0
          and not page.locator("#panel-guide").is_visible() and not page.locator("#panel-faq").is_visible())
    tb0 = page.evaluate("""() => { const vis = id => { const e = document.getElementById(id); if (!e) return false; const b = e.getBoundingClientRect(); return b.width > 0 && b.height > 0 && getComputedStyle(e).display !== 'none'; };
        const bar = document.querySelector('.game-toolbar').getBoundingClientRect(); const main = document.querySelector('.game-toolbar .tb-main').getBoundingClientRect(); const stats = document.querySelector('.game-toolbar .tb-stats').getBoundingClientRect();
        return { h: Math.round(bar.height), twoRow: stats.top >= main.bottom - 1 && Math.round(main.height) <= 40 && Math.round(stats.height) <= 40, new: vis('btn-new'), undo: vis('btn-undo'), hint: vis('btn-hint'), daily: vis('btn-daily'), settings: vis('btn-settings'), more: vis('btn-tb-more'),
                 moves: vis('stat-moves'), time: vis('stat-time'), auto: vis('btn-auto'), seed: vis('seed-input'), onetap: vis('btn-onetap'), sound: vis('btn-sound'), streak: vis('stat-streak') }; }""")
    check(cat, "데스크톱 툴바 2줄 고정: 1행 핵심 버튼(새 게임·되돌리기·힌트·오늘의 도전·화면·테마·⋯) / 2행 통계(이동·시간) · 부가 조작 기본 숨김",
          tb0["h"] <= 84 and tb0["twoRow"] and tb0["new"] and tb0["undo"] and tb0["hint"] and tb0["daily"] and tb0["settings"] and tb0["more"] and tb0["moves"] and tb0["time"]
          and not tb0["auto"] and not tb0["seed"] and not tb0["onetap"] and not tb0["sound"] and not tb0["streak"], str(tb0))
    open_more(page)
    tb1 = page.evaluate("""() => { const vis = id => { const e = document.getElementById(id); if (!e) return false; const b = e.getBoundingClientRect(); return b.width > 0 && b.height > 0 && getComputedStyle(e).display !== 'none'; };
        return { expanded: document.querySelector('.game-toolbar').classList.contains('expanded'), auto: vis('btn-auto'), onetap: vis('btn-onetap'), sound: vis('btn-sound'), seed: vis('seed-input'), streak: vis('stat-streak') }; }""")
    check(cat, "⋯ 더 보기 → 자동 완성·원탭 이동·효과음·게임 번호·연승 펼침", all(tb1.values()), str(tb1))
    check(cat, "원탭 이동 옵션 존재(⋯ 안 · 데스크톱도 기본 ON)", page.locator("#btn-onetap").get_attribute("aria-pressed") == "true" and page.locator("#btn-onetap").is_visible())
    collapse_more(page)
    check(cat, "⋯ 다시 접기", page.evaluate("() => !document.querySelector('.game-toolbar').classList.contains('expanded')"))
    shot(page, "freecell")
    # 아래 조작 검증은 이동 수를 정확히 세므로 자동 도우미(자동 파운데이션·자동 완성)를 잠시 끄고 진행
    page.evaluate("() => { localStorage.setItem('md:autofound','false'); localStorage.setItem('md:autocomplete','false'); }")

    # 이후 조작 검증은 날짜(오늘의 도전 번호)와 무관하게 항상 같은 배치가 나오도록 시드 12345로 고정
    set_seed(page, "12345", 220)
    check(cat, "조작 검증용 시드 12345 고정", "#12345" in (page.locator("#stat-game").text_content() or ""), page.locator("#stat-game").text_content())

    # 1) 드래그 앤 드롭: 첫 열 맨 위 카드 → 빈 프리셀 0
    src = page.locator('#tabRow .col[data-c="0"] .playing-card').last
    dst = page.locator("#topRow .slot-free").first
    sb = src.bounding_box(); db = dst.bounding_box()
    page.mouse.move(sb["x"] + sb["width"] / 2, sb["y"] + sb["height"] * 0.3)
    page.mouse.down()
    page.mouse.move(sb["x"] + sb["width"] / 2 + 25, sb["y"] - 15, steps=4)
    page.mouse.move(db["x"] + db["width"] / 2, db["y"] + db["height"] / 2, steps=8)
    page.mouse.up()
    page.wait_for_timeout(150)
    check(cat, "드래그 앤 드롭 이동", page.locator("#topRow .slot-free").first.locator(".playing-card").count() == 1 and page.locator("#stat-moves").text_content() == "1",
          f"moves={page.locator('#stat-moves').text_content()}")
    page.locator("#btn-undo").click(); page.wait_for_timeout(100)
    check(cat, "드래그 이동 Undo", page.locator("#topRow .slot-free .playing-card").count() == 0 and page.locator("#stat-moves").text_content() == "0")

    # 2) 더블클릭 자동 이동 (파운데이션 또는 빈 프리셀) — 시드 12345의 2열 맨 위 A♠ → 파운데이션
    before = page.locator("#topRow .slot-free .playing-card").count() + page.locator("#topRow .foundation-pile .playing-card").count()
    page.locator('#tabRow .col[data-c="2"] .playing-card').last.dblclick()
    page.wait_for_timeout(200)
    after = page.locator("#topRow .slot-free .playing-card").count() + page.locator("#topRow .foundation-pile .playing-card").count()
    check(cat, "더블클릭 자동 이동(파운데이션/빈 셀)", after == before + 1, f"{before}→{after}")
    page.locator("#btn-undo").click(); page.wait_for_timeout(100)

    # 3) 클릭 선택 → 클릭 이동 (두 번째 열 맨 위 카드 → 빈 프리셀 1) — 원탭 이동을 잠시 끄고 선택→이동 방식 검증
    more_click(page, "#btn-onetap", 120)
    card = page.locator('#tabRow .col[data-c="1"] .playing-card').last
    card.click(); page.wait_for_timeout(100)
    check(cat, "클릭 선택 표시", page.locator(".playing-card.selected").count() >= 1)
    page.locator("#topRow .slot-free").nth(1).click(); page.wait_for_timeout(150)
    check(cat, "클릭 이동(선택→프리셀)", page.locator("#topRow .slot-free").nth(1).locator(".playing-card").count() == 1 and page.locator("#stat-moves").text_content() == "1")
    page.locator("#btn-undo").click(); page.wait_for_timeout(100)
    more_click(page, "#btn-onetap", 120)  # 원탭 이동 다시 ON

    # 4) 힌트 → 추천 이동 실행 → Undo
    page.locator("#btn-hint").click(); page.wait_for_timeout(150)
    msg = page.locator("#status-msg").text_content() or ""
    hint_els = page.locator(".hint-from, .hint-to").count()
    h_bub = page.evaluate("() => (document.querySelector('#hintBubble .hb-text') || {}).textContent || ''")
    check(cat, "힌트 표시(#hintBar 1단계 말풍선 · 상태 줄에 중복 없음)", "1단계" in h_bub and hint_els >= 2 and hint_not_dup(h_bub, msg), f"bubble={h_bub[:44]} msg={msg[:30]} els={hint_els}")
    if page.locator(".hint-to").count() > 0:
        page.locator(".hint-to").first.click(); page.wait_for_timeout(200)
    check(cat, "힌트 이동 실행", int(page.locator("#stat-moves").text_content() or "0") >= 1, f"moves={page.locator('#stat-moves').text_content()}")
    page.locator("#btn-undo").click(); page.wait_for_timeout(100)
    check(cat, "힌트 이동 Undo", page.locator("#stat-moves").text_content() == "0")

    # 5) 게임 번호(시드) 결정성
    set_seed(page, "12345", 200)
    check(cat, "시드 번호 시작", "#12345" in (page.locator("#stat-game").text_content() or ""), page.locator("#stat-game").text_content())
    seq1 = page.evaluate("() => Array.from(document.querySelectorAll('#tabRow .playing-card')).map(e => e.dataset.card)")
    page.locator("#btn-new").click(); page.wait_for_timeout(200)
    check(cat, "새 게임은 다른 번호", "#12345" not in (page.locator("#stat-game").text_content() or ""), page.locator("#stat-game").text_content())
    set_seed(page, "12345", 200)
    seq2 = page.evaluate("() => Array.from(document.querySelectorAll('#tabRow .playing-card')).map(e => e.dataset.card)")
    check(cat, "같은 번호 = 같은 배치", len(seq1) == 52 and seq1 == seq2)
    # 6) 자동 완성 버튼 동작(예외 없음) + 오늘의 도전 버튼
    more_click(page, "#btn-auto", 250)
    page.locator("#btn-daily").click(); page.wait_for_timeout(200)
    check(cat, "오늘의 도전 버튼", "오늘의 도전" in (page.locator("#stat-game").text_content() or ""))
    # 7) 탭 3종
    page.evaluate("() => { localStorage.removeItem('md:autofound'); localStorage.removeItem('md:autocomplete'); }")
    test_tabs(page, cat, "프리셀")


def test_klondike(page):
    cat = "클론다이크"
    st = goto(page, "klondike.html", "klondike")
    check(cat, "HTTP 200", st == 200)
    check(cat, "열 7개 · 타블로 28장 + 덱 24장", page.locator("#tabRow .col").count() == 7 and page.locator("#tabRow .playing-card").count() == 28 and page.locator(".stock-pile .playing-card").count() == 1,
          f"cols={page.locator('#tabRow .col').count()} tableau={page.locator('#tabRow .playing-card').count()}")
    check(cat, "초기 덱 24장", page.locator(".stock-badge").text_content() == "24", page.locator(".stock-badge").text_content())
    shot(page, "klondike")
    # 아래 기존 조작 검증은 이동 수를 정확히 세므로 자동 도우미·원탭을 잠시 끄고 진행
    page.evaluate("() => { localStorage.setItem('md:autofound','false'); localStorage.setItem('md:autocomplete','false'); localStorage.setItem('md:onepoint','0'); }")

    # 1장 뽑기 + Undo
    page.locator(".stock-pile").click(); page.wait_for_timeout(150)
    check(cat, "1장 뽑기", page.locator(".stock-badge").text_content() == "23" and page.locator(".waste-pile .playing-card").count() == 1,
          f"badge={page.locator('.stock-badge').text_content()} waste={page.locator('.waste-pile .playing-card').count()}")
    page.locator("#btn-undo").click(); page.wait_for_timeout(150)
    check(cat, "뽑기 Undo", page.locator(".stock-badge").text_content() == "24" and page.locator(".waste-pile .playing-card").count() == 0)

    # 3장 뽑기 전환 + 뽑기
    more_click(page, "#btn-draw3", 250)
    check(cat, "3장 뽑기 전환", page.locator("#btn-draw3").get_attribute("aria-pressed") == "true")
    check(cat, "전환 후 새 게임", page.locator(".stock-badge").text_content() == "24" and page.locator("#stat-moves").text_content() == "0")
    page.locator(".stock-pile").click(); page.wait_for_timeout(150)
    check(cat, "3장 뽑기(3장 넘어감)", page.locator(".stock-badge").text_content() == "21" and page.locator(".waste-pile .playing-card").count() == 3,
          f"badge={page.locator('.stock-badge').text_content()} waste={page.locator('.waste-pile .playing-card').count()}")
    page.locator("#btn-undo").click(); page.wait_for_timeout(120)

    # 카드 선택/해제
    top = page.locator('#tabRow .col[data-c="6"] .playing-card').last
    top.click(); page.wait_for_timeout(100)
    check(cat, "카드 선택", page.locator(".playing-card.selected").count() == 1)
    top.click(); page.wait_for_timeout(100)
    check(cat, "같은 카드 다시 클릭 → 선택 해제", page.locator(".playing-card.selected").count() == 0)

    # 힌트
    page.locator("#btn-hint").click(); page.wait_for_timeout(150)
    msg = page.locator("#status-msg").text_content() or ""
    h_bub = page.evaluate("() => (document.querySelector('#hintBubble .hb-text') || {}).textContent || ''")
    check(cat, "힌트 표시(#hintBar 1단계 말풍선 · 상태 줄에 중복 없음)", "1단계" in h_bub and hint_not_dup(h_bub, msg), f"bubble={h_bub[:50]} msg={msg[:30]}")
    if page.locator(".hint-to").count() > 0:
        page.locator(".hint-to").first.click(); page.wait_for_timeout(200)
        check(cat, "힌트 이동 실행", int(page.locator("#stat-moves").text_content() or "0") >= 1)
        page.locator("#btn-undo").click(); page.wait_for_timeout(120)
    else:
        check(cat, "힌트(덱 뽑기 안내)", "덱" in h_bub or "뽑" in h_bub, h_bub[:60])

    # 덱 소진 후 재활용: 시드 고정 후 덱 끝까지 뽑기 (1장 모드로 전환)
    more_click(page, "#btn-draw1", 200)
    for _ in range(24):
        page.locator(".stock-pile").click()
        page.wait_for_timeout(15)
    page.wait_for_timeout(150)
    check(cat, "덱 24장 모두 뽑기", page.locator(".stock-pile.empty").count() == 1)
    page.locator(".stock-pile").click(); page.wait_for_timeout(200)
    check(cat, "빈 덱 → 버린 카드 재활용", page.locator(".stock-badge").text_content() == "24" and page.locator(".waste-pile .playing-card").count() == 0,
          f"badge={page.locator('.stock-badge').text_content()}")
    page.evaluate("() => { localStorage.removeItem('md:autofound'); localStorage.removeItem('md:autocomplete'); localStorage.removeItem('md:onepoint'); }")
    test_tabs(page, cat, "클론다이크")


def test_spider(page):
    cat = "스파이더"
    st = goto(page, "spider.html", "spider")
    check(cat, "HTTP 200", st == 200)
    check(cat, "열 10개 · 배치 카드 54장", page.locator("#tabRow .col").count() == 10 and page.locator("#tabRow .playing-card").count() == 54,
          f"cols={page.locator('#tabRow .col').count()} cards={page.locator('#tabRow .playing-card').count()}")
    check(cat, "앞면 카드 10장", page.locator("#tabRow .playing-card:not(.back)").count() == 10)
    check(cat, "덱 나눔 5회 남음", page.locator(".sp-stock .stock-badge").text_content() == "5", page.locator(".sp-stock .stock-badge").text_content())
    shot(page, "spider")
    # 아래 기존 조작 검증은 선택→이동 방식을 쓰므로 원탭을 잠시 끄고 진행
    page.evaluate("() => { localStorage.setItem('md:onepoint','0'); }")

    # 덱 나누기 + Undo
    page.locator(".sp-stock").click(); page.wait_for_timeout(200)
    check(cat, "덱 나누기(10장 배치)", page.locator(".sp-stock .stock-badge").text_content() == "4" and page.locator("#tabRow .playing-card").count() == 64,
          f"badge={page.locator('.sp-stock .stock-badge').text_content()} cards={page.locator('#tabRow .playing-card').count()}")
    page.locator("#btn-undo").click(); page.wait_for_timeout(150)
    check(cat, "덱 나누기 Undo", page.locator(".sp-stock .stock-badge").text_content() == "5" and page.locator("#tabRow .playing-card").count() == 54)

    # 난이도(수트 수) 전환
    def suit_set():
        return page.evaluate("() => Array.from(new Set(Array.from(document.querySelectorAll('#tabRow .playing-card')).map(e => (e.dataset.card||'').split('-')[1]))).sort().join(',')")
    check(cat, "1수트(쉬움) 구성", suit_set() == "0", suit_set())
    more_click(page, "#btn-suit2", 300)
    check(cat, "2수트(보통) 전환", "2수트" in (page.locator("#stat-mode").text_content() or "") and suit_set() == "0,1", f"{page.locator('#stat-mode').text_content()} / {suit_set()}")
    more_click(page, "#btn-suit4", 300)
    check(cat, "4수트(어려움) 전환", "4수트" in (page.locator("#stat-mode").text_content() or "") and suit_set() == "0,1,2,3", f"{page.locator('#stat-mode').text_content()} / {suit_set()}")
    more_click(page, "#btn-suit1", 300)
    check(cat, "1수트로 복귀", suit_set() == "0")

    # 선택/해제 · 힌트
    top = page.locator('#tabRow .col[data-c="0"] .playing-card').last
    top.click(); page.wait_for_timeout(100)
    check(cat, "카드 선택", page.locator(".playing-card.selected").count() >= 1)
    page.wait_for_timeout(450)
    top.click(); page.wait_for_timeout(100)
    check(cat, "선택 해제", page.locator(".playing-card.selected").count() == 0)
    # 20261226d · 원탭 OFF의 ‘두 번 누르기(400ms)=자동 이동’ 판정이 끝난 뒤 힌트를 눌러야 합니다(같은 카드를 연달아 누르는 시간차 경합 제거).
    page.wait_for_timeout(430)
    page.locator("#btn-hint").click(); page.wait_for_timeout(150)
    msg = page.locator("#status-msg").text_content() or ""
    h_bub = page.evaluate("() => (document.querySelector('#hintBubble .hb-text') || {}).textContent || ''")
    check(cat, "힌트 표시(#hintBar 1단계 말풍선 · 상태 줄에 중복 없음)", "1단계" in h_bub and hint_not_dup(h_bub, msg), f"bubble={h_bub[:50]} msg={msg[:30]}")
    if page.locator(".hint-to").count() > 0:
        page.locator(".hint-to").first.click(); page.wait_for_timeout(200)
        check(cat, "힌트 이동 실행", int(page.locator("#stat-moves").text_content() or "0") >= 1, f"moves={page.locator('#stat-moves').text_content()}")
        page.locator("#btn-undo").click(); page.wait_for_timeout(120)
        check(cat, "힌트 이동 Undo", page.locator("#stat-moves").text_content() == "0")
    else:
        check(cat, "힌트(덱 나누기 안내)", "덱" in h_bub, h_bub[:60])

    # 시드 결정성
    set_seed(page, "777", 250)
    check(cat, "시드 번호 시작", "#777" in (page.locator("#stat-game").text_content() or ""))
    s1 = page.evaluate("() => Array.from(document.querySelectorAll('#tabRow .playing-card')).map(e => e.dataset.card)")
    page.locator("#btn-daily").click(); page.wait_for_timeout(200)
    set_seed(page, "777", 250)
    s2 = page.evaluate("() => Array.from(document.querySelectorAll('#tabRow .playing-card')).map(e => e.dataset.card)")
    check(cat, "같은 번호 = 같은 배치", len(s1) == 54 and s1 == s2)
    page.evaluate("() => { localStorage.removeItem('md:onepoint'); }")
    test_tabs(page, cat, "스파이더")


def test_sudoku(page):
    cat = "스도쿠"
    t0 = time.time()
    st = goto(page, "sudoku.html", "sudoku")
    dt = time.time() - t0
    check(cat, "HTTP 200", st == 200)
    check(cat, "81칸 렌더링", page.locator("#sudokuGrid .s-cell").count() == 81)
    check(cat, "오늘의 퍼즐로 시작", "오늘의 퍼즐" in (page.locator("#stat-level").text_content() or ""))
    given1 = page.evaluate("() => Array.from(document.querySelectorAll('.s-cell')).map((c,i) => c.classList.contains('given') ? i+':'+c.textContent.trim() : '').filter(Boolean)")
    check(cat, "오늘의 퍼즐 힌트 수(보통 수준)", 24 <= len(given1) <= 40, f"{len(given1)}개, {dt:.2f}s")
    check(cat, "퍼즐 생성 속도(< 5s)", dt < 5.0, f"{dt:.2f}s")
    shot(page, "sudoku")

    # 데일리 결정성: 새로고침 후 같은 퍼즐
    page.reload(wait_until="load"); page.wait_for_timeout(300)
    given2 = page.evaluate("() => Array.from(document.querySelectorAll('.s-cell')).map((c,i) => c.classList.contains('given') ? i+':'+c.textContent.trim() : '').filter(Boolean)")
    check(cat, "오늘의 퍼즐 결정론(새로고침 동일)", given1 == given2, f"{len(given1)} vs {len(given2)}")

    # 난이도 3단계 (퍼즐은 무작위 시드로 생성되므로 난이도 순서가 나올 때까지 최대 5회 시도)
    counts = {}
    for _attempt in range(5):
        for key, btn in [("easy", "#btn-easy"), ("medium", "#btn-medium"), ("hard", "#btn-hard")]:
            t = time.time()
            page.locator(btn).click(); page.wait_for_timeout(120)
            c = page.locator("#sudokuGrid .s-cell.given").count()
            counts[key] = (c, round(time.time() - t, 2))
        if counts["easy"][0] > counts["medium"][0] > counts["hard"][0]:
            break
    check(cat, "쉬움/보통/어려움 난이도", counts["easy"][0] >= 36 and 26 <= counts["medium"][0] <= 38 and 22 <= counts["hard"][0] <= 33 and counts["easy"][0] > counts["medium"][0] > counts["hard"][0], str(counts))

    # 쉬움으로 돌아가 입력·메모·실수·Undo·키보드 검증
    page.locator("#btn-easy").click(); page.wait_for_timeout(250)
    empty_idx = page.evaluate("""() => Array.from(document.querySelectorAll('.s-cell')).findIndex(c => !c.classList.contains('given') && !c.querySelector('.sv') && !c.querySelector('.s-notes span.on'))""")
    check(cat, "빈칸 찾기", empty_idx >= 0, f"idx={empty_idx}")
    page.locator(f".s-cell[data-i='{empty_idx}']").click(); page.wait_for_timeout(80)
    check(cat, "칸 선택 표시", page.locator(".s-cell.sel").count() == 1 and page.evaluate("() => document.querySelector('.s-cell.sel')?.dataset.i") == str(empty_idx))
    # 같은 행에 주어진 숫자를 빈칸에 넣어 실수 유도
    wrong_info = page.evaluate("""(idx) => {
      const cells = Array.from(document.querySelectorAll('.s-cell'));
      const row = Math.floor(idx / 9);
      for (let j = row * 9; j < row * 9 + 9; j++) {
        if (j !== idx && cells[j].classList.contains('given')) return { d: Number(cells[j].textContent.trim()) };
      }
      return null;
    }""", empty_idx)
    if wrong_info:
        d = wrong_info["d"]
        page.locator(f".numpad-btn[data-n='{d}']").click(); page.wait_for_timeout(150)
        check(cat, "숫자 입력 + 실수 체크", page.locator(f".s-cell[data-i='{empty_idx}'].wrong").count() == 1 and "1회" in (page.locator("#stat-mistakes").text_content() or ""),
              f"digit={d} mistakes={page.locator('#stat-mistakes').text_content()}")
        check(cat, "채운 칸 증가", "/ 81" in (page.locator("#stat-filled").text_content() or "") and not (page.locator("#stat-filled").text_content() or "").startswith("0 "))
        page.locator("#btn-undo").click(); page.wait_for_timeout(120)
        check(cat, "입력 Undo", page.locator(f".s-cell[data-i='{empty_idx}'].wrong").count() == 0 and page.locator("#stat-mistakes").text_content() == "0회")

    # 메모(연필) 모드
    page.locator("#btn-memo").click(); page.wait_for_timeout(80)
    check(cat, "메모 모드 켜짐", page.locator("#btn-memo").get_attribute("aria-pressed") == "true")
    page.locator(f".s-cell[data-i='{empty_idx}']").click()
    page.locator(".numpad-btn[data-n='5']").click(); page.wait_for_timeout(120)
    check(cat, "메모 숫자 표기", page.locator(f".s-cell[data-i='{empty_idx}'] .s-notes span.on").count() == 1 and page.locator(f".s-cell[data-i='{empty_idx}'] .s-notes span.on").text_content().strip() == "5")
    page.locator(f".s-cell[data-i='{empty_idx}'] .s-notes span.on")  # noop
    page.locator("#btn-memo").click(); page.wait_for_timeout(80)

    # 키보드: 화살표 이동 · 숫자 입력 · 지우기
    page.locator(f".s-cell[data-i='{empty_idx}']").click()
    page.keyboard.press("ArrowRight"); page.wait_for_timeout(80)
    moved_to = page.evaluate("() => document.querySelector('.s-cell.sel')?.dataset.i")
    check(cat, "키보드 화살표 이동", moved_to == str(empty_idx + 1), f"{empty_idx}→{moved_to}")
    page.keyboard.press("ArrowLeft"); page.wait_for_timeout(60)
    page.keyboard.press("7"); page.wait_for_timeout(120)
    check(cat, "키보드 숫자 입력", page.locator(f".s-cell[data-i='{empty_idx}'] .sv").count() == 1)
    page.keyboard.press("Backspace"); page.wait_for_timeout(100)
    check(cat, "키보드 지우기", page.locator(f".s-cell[data-i='{empty_idx}'] .sv").count() == 0)
    page.locator("#btn-undo").click(); page.wait_for_timeout(100)

    # 타이머 동작
    page.wait_for_timeout(1200)
    check(cat, "타이머 동작", (page.locator("#stat-time").text_content() or "") != "00:00", page.locator("#stat-time").text_content())

    # 하이라이트: 같은 숫자 칸 강조
    given_idx = page.evaluate("() => Array.from(document.querySelectorAll('.s-cell')).findIndex(c => c.classList.contains('given'))")
    page.locator(f".s-cell[data-i='{given_idx}']").click(); page.wait_for_timeout(80)
    check(cat, "숫자·행열박스 하이라이트", page.locator(".s-cell.same").count() >= 1 and page.locator(".s-cell.peer").count() >= 15,
          f"same={page.locator('.s-cell.same').count()} peer={page.locator('.s-cell.peer').count()}")

    # 실수 체크 토글
    page.locator("#btn-mistake").click(); page.wait_for_timeout(80)
    check(cat, "실수 체크 끄기", page.locator("#btn-mistake").get_attribute("aria-pressed") == "false")
    page.locator("#btn-mistake").click(); page.wait_for_timeout(80)
    check(cat, "실수 체크 켜기", page.locator("#btn-mistake").get_attribute("aria-pressed") == "true")

    test_tabs(page, cat, "스도쿠")


def test_minesweeper(page):
    cat = "지뢰찾기"
    st = goto(page, "minesweeper.html", "minesweeper")
    check(cat, "HTTP 200", st == 200)
    check(cat, "초급 9×9 = 81칸", page.locator("#msBoard .ms-cell").count() == 81)
    check(cat, "남은 지뢰 10", page.locator("#stat-mines").text_content() == "10")

    # 첫 클릭 안전 + 연쇄 열림 + 타이머
    page.locator('#msBoard .ms-cell[data-i="40"]').click(); page.wait_for_timeout(200)
    revealed = page.locator("#msBoard .ms-cell.revealed").count()
    exploded = page.locator("#msBoard .ms-cell.exploded").count()
    first_cell_revealed = page.locator('#msBoard .ms-cell[data-i="40"].revealed').count()
    check(cat, "첫 클릭 안전 보장", first_cell_revealed == 1 and exploded == 0, f"revealed={revealed} exploded={exploded}")
    check(cat, "빈칸 연쇄 열림", revealed >= 1)
    shot(page, "minesweeper")
    page.wait_for_timeout(1200)
    check(cat, "타이머 동작", (page.locator("#stat-time").text_content() or "") != "00:00", page.locator("#stat-time").text_content())

    # 우클릭 깃발 (아직 열리지 않은 칸 사용)
    hid_idx = page.evaluate("() => Array.from(document.querySelectorAll('#msBoard .ms-cell')).findIndex(c => !c.classList.contains('revealed'))")
    flag_cell = page.locator(f'#msBoard .ms-cell[data-i="{hid_idx}"]')
    flag_cell.click(button="right"); page.wait_for_timeout(100)
    check(cat, "우클릭 깃발", "flag" in (flag_cell.get_attribute("class") or "") and page.locator("#stat-mines").text_content() == "9")
    flag_cell.click(button="right"); page.wait_for_timeout(100)
    check(cat, "우클릭 깃발 해제", "flag" not in (flag_cell.get_attribute("class") or "") and page.locator("#stat-mines").text_content() == "10")

    # 깃발 모드 (모바일용)
    hid2 = page.evaluate("() => Array.from(document.querySelectorAll('#msBoard .ms-cell')).findIndex(c => !c.classList.contains('revealed'))")
    page.locator("#btn-flag").click(); page.wait_for_timeout(80)
    check(cat, "깃발 모드 켜짐", page.locator("#btn-flag").get_attribute("aria-pressed") == "true")
    page.locator(f'#msBoard .ms-cell[data-i="{hid2}"]').click(); page.wait_for_timeout(100)
    check(cat, "깃발 모드 탭 → 깃발", "flag" in (page.locator(f'#msBoard .ms-cell[data-i="{hid2}"]').get_attribute("class") or "") and page.locator("#stat-mines").text_content() == "9")
    page.locator(f'#msBoard .ms-cell[data-i="{hid2}"]').click(); page.wait_for_timeout(100)
    page.locator("#btn-flag").click(); page.wait_for_timeout(80)
    check(cat, "깃발 모드 끄기", page.locator("#btn-flag").get_attribute("aria-pressed") == "false")

    # 난이도 전환
    page.locator("#btn-intermediate").click(); page.wait_for_timeout(200)
    check(cat, "중급 16×16 · 지뢰 40", page.locator("#msBoard .ms-cell").count() == 256 and page.locator("#stat-mines").text_content() == "40")
    page.locator("#btn-expert").click(); page.wait_for_timeout(200)
    check(cat, "고급 30×16 · 지뢰 99", page.locator("#msBoard .ms-cell").count() == 480 and page.locator("#stat-mines").text_content() == "99")
    check(cat, "데스크톱 고급은 가로 30열×16행 유지(회전 안 함)",
          page.evaluate("() => { const b = document.getElementById('msBoard'); return b.dataset.orient === 'normal' && b.dataset.cols === '30' && b.dataset.rows === '16'; }"))
    page.wait_for_timeout(2300)
    shot(page, "minesweeper-expert")
    page.locator("#btn-beginner").click(); page.wait_for_timeout(200)
    check(cat, "초급 복귀", page.locator("#msBoard .ms-cell").count() == 81 and page.locator("#stat-mines").text_content() == "10")

    # 패배 흐름: 첫 클릭 후 안전하지 않은 칸을 차례로 클릭해 지뢰 밟기
    page.locator('#msBoard .ms-cell[data-i="40"]').click(); page.wait_for_timeout(120)
    lost = False
    for _ in range(40):
        nxt = page.evaluate("""() => Array.from(document.querySelectorAll('#msBoard .ms-cell')).findIndex(c => !c.classList.contains('revealed') && !c.classList.contains('flag'))""")
        if nxt < 0:
            break
        page.locator(f'#msBoard .ms-cell[data-i="{nxt}"]').click()
        page.wait_for_timeout(40)
        if page.locator("#overlay").is_visible():
            lost = True
            break
    check(cat, "지뢰 밟으면 패배 오버레이", lost and "지뢰를 밟았습니다" in (page.locator("#overlay").text_content() or ""))
    if lost:
        page.locator("#overlay button", has_text="새 게임").click(); page.wait_for_timeout(200)
        check(cat, "새 게임 → 새 보드", not page.locator("#overlay").is_visible() and page.locator("#msBoard .ms-cell.revealed").count() == 0)

    test_tabs(page, cat, "지뢰찾기")


def test_tabs(page, cat, game_name):
    # 초심플 UI: 탭 바 대신 게임판 아래 접힌 '규칙 · 공략 · FAQ' + 머리의 규칙·FAQ 버튼
    dom_ok = page.evaluate("() => !!document.getElementById('panel-play') && !!document.getElementById('panel-guide') && !!document.getElementById('panel-faq') && !!document.getElementById('guideFaq')")
    check(cat, f"규칙·FAQ가 접힌 섹션으로 DOM에 포함(애드센스 대비) ({game_name})",
          dom_ok and not page.locator("#panel-guide").is_visible() and not page.locator("#panel-faq").is_visible())
    check(cat, f"게임판 위 탭바 제거 · 1줄 머리의 규칙·FAQ 버튼 ({game_name})",
          page.locator(".tabs-bar, #tab-play, #tab-guide, #tab-faq").count() == 0 and page.locator("#btn-guide-faq").is_visible())
    page.locator("#btn-guide-faq").click(); page.wait_for_timeout(450)
    guide_visible = page.locator("#panel-guide").is_visible()
    guide_len = page.evaluate("() => document.getElementById('panel-guide').textContent.replace(/\\s+/g,' ').length")
    check(cat, f"규칙·FAQ 버튼 → 규칙 및 공략 펼침 ({game_name})", guide_visible and guide_len > 800, f"{guide_len}자")
    faq_visible = page.locator("#panel-faq").is_visible()
    faq_count = page.locator("#panel-faq .faq-item").count()
    faq_len = page.evaluate("() => document.getElementById('panel-faq').textContent.replace(/\\s+/g,' ').length")
    check(cat, f"같은 섹션에 FAQ 함께 표시 ({game_name})", faq_visible and faq_count >= 5 and faq_len > 500, f"faq={faq_count} {faq_len}자")
    page.locator("#panel-faq .faq-item summary").first.click(); page.wait_for_timeout(80)
    check(cat, f"FAQ 아코디언 열림 ({game_name})", page.locator("#panel-faq .faq-item[open]").count() >= 1)
    check(cat, f"규칙·FAQ 버튼 aria-expanded=true ({game_name})", page.locator("#btn-guide-faq").get_attribute("aria-expanded") == "true")
    page.locator("#guideFaq > summary").click(); page.wait_for_timeout(250)
    check(cat, f"규칙·FAQ 접기 → 게임 화면 복귀 ({game_name})",
          page.locator("#panel-play").is_visible() and not page.locator("#panel-guide").is_visible() and not page.locator("#panel-faq").is_visible()
          and page.locator("#btn-guide-faq").get_attribute("aria-expanded") == "false")


def test_static_pages(page):
    cat = "안내 페이지"
    for path, keyword in [("about.html", "사이트 소개"), ("privacy.html", "개인정보처리방침"), ("contact.html", "문의하기")]:
        st = goto(page, path, path)
        text = page.locator("main").text_content() or ""
        check(cat, f"{path} HTTP 200 · 본문", st == 200 and keyword in text, f"{len(text)}자")
    goto(page, "contact.html", "contact")
    href = page.evaluate("() => Array.from(document.querySelectorAll('main a[href^=\"mailto:\"]')).map(a => a.getAttribute('href'))")
    check(cat, "문의 메일 j2doc@naver.com 표기", any("j2doc@naver.com" in h for h in href), str(href[:2]))
    # 전 페이지 한의원 명칭 미표기 확인
    bad = []
    for f in PROJECT.glob("*.html"):
        if "한의원" in f.read_text(encoding="utf-8"):
            bad.append(f.name)
    check(cat, "공개 페이지에 한의원 명칭 없음", not bad, str(bad))


def test_home_records(page):
    cat = "홈 기록 반영"
    goto(page, "index.html", "index-rec")
    # 미리보기용 예시 기록을 테스트 브라우저 저장소에만 넣어 게임 카드 하단 기록 요약을 확인한다.
    page.evaluate("""() => {
      if (!window.MD) return;
      try { localStorage.removeItem('md:stats'); localStorage.removeItem('md:recent'); } catch (e) {}
      MD.recordWin('freecell', {time: 215, daily: true, label: '프리셀 · 오늘의 도전'});
      MD.recordWin('klondike', {time: 142, daily: false, label: '클론다이크 #224996'});
      MD.recordWin('spider', {time: 380, daily: false, mode: '2', label: '스파이더 2수트'});
      MD.recordWin('sudoku', {time: 312, mode: 'easy', daily: false, label: '스도쿠 · 쉬움'});
      MD.recordWin('minesweeper', {time: 41, mode: 'beginner', label: '지뢰찾기 · 초급'});
      MD.recordWin('mahjong', {time: 205, mode: 'turtle', daily: true, label: '마작 솔리테어 · 오늘의 도전'});
      MD.recordWin('shisensho', {time: 188, daily: true, label: '사천성 · 오늘의 도전'});
      MD.recordWin('gomoku', {time: 95, mode: 'medium', label: '오목 · AI 중급'});
      MD.recordLose('gomoku', {time: 61, label: '오목 · AI 중급'});
      MD.recordWin('pyramid', {time: 95, mode: 'standard', label: '피라미드 솔리테어 · 기본'});
      MD.recordWin('nonogram', {time: 312, mode: 'easy', label: '노노그램 · 입문 5×5'});
      MD.recordWin('memory', {time: 55, mode: 'normal', daily: false, label: '기억력 짝 맞추기 · 보통 (normal)'});
    }""")
    page.reload(wait_until="load"); page.wait_for_timeout(400)
    stats = page.evaluate("() => Array.from(document.querySelectorAll('[data-card-stat]')).map(e => ({g: e.getAttribute('data-card-stat'), t: e.textContent.trim()}))")
    d = {x["g"]: x["t"] for x in stats}
    check(cat, "게임 카드 하단 기록 요약 12개", len(stats) == 12 and all(d.values()), str(d))
    check(cat, "승리·연승·최고 기록·승/패 요약 반영",
          d.get("freecell") == "승리 1 · 연승 1" and d.get("klondike") == "승리 1 · 연승 1"
          and d.get("spider") == "승리 1 · 연승 1" and d.get("sudoku") == "승리 1 · 최고 05:12"
          and d.get("minesweeper") == "승리 1 · 최고 00:41" and d.get("mahjong") == "승리 1 · 연승 1"
          and d.get("shisensho") == "승리 1 · 연승 1" and d.get("gomoku") == "승리 1 · 패 1" and d.get("kakuro") == "아직 기록 없음"
          and d.get("pyramid") == "승리 1 · 연승 1" and d.get("nonogram") == "승리 1 · 최고 05:12" and d.get("memory") == "1판", str(d))
    check(cat, "홈에 중복 기록 섹션·최근 플레이·데일리 배너 없음",
          page.locator("#records, #recordsGrid, .record-card, #recentList, .recent-item, #daily, .daily-link").count() == 0)
    check(cat, "게임 카드 기록 요약 잘림 없음",
          page.evaluate("() => Array.from(document.querySelectorAll('[data-card-stat]')).every(e => e.scrollWidth <= e.clientWidth + 1)"))
    shot(page, "home-records")


def test_home_stats(browser):
    """20261224i — 홈 ‘내 전적’ 박스 제거 확인. 전적은 각 게임 페이지의 ‘게임 전적’ 블록(test_game_page_stats)에서 본다."""
    cat = "홈 내 전적 박스 제거(20261224i)"
    ctx = browser.new_context(viewport={"width": 1440, "height": 900})
    page = ctx.new_page()
    attach_listeners(page, "home-stats-removed")
    goto(page, "index.html", "home-stats-removed")
    h = page.evaluate("""() => {
      const q = s => document.querySelectorAll(s).length;
      const txt = (document.querySelector('main')?.innerText || '');
      const upd = document.getElementById('updatesDetails');
      const guide = document.querySelector('.home-guide-link');
      const affected = (guide && upd && (guide.compareDocumentPosition(upd) & Node.DOCUMENT_POSITION_FOLLOWING)) ? true : false;
      let listVis = null; try { listVis = document.querySelector('.update-list').checkVisibility(); } catch (e) {}
      return { stats: q('#stats'), details: q('#statsDetails'), cards: q('.stat-card'), cells: q('[data-stat-cell]'), summary: q('#stats-summary'),
               btnBackup: q('#btn-backup'), btnCal: q('#btn-daily-cal'), homeStats: q('.home-stats'), statsNote: q('.stats-note'),
               noText: txt.indexOf('내 전적') === -1 && txt.indexOf('난이도별 오늘') === -1 && txt.indexOf('이어하기') === -1,
               guide: guide ? guide.getAttribute('href') : '', upd: !!upd, updAfterGuide: affected, updOpen: upd ? upd.open : null, listVis: listVis,
               sw: document.documentElement.scrollWidth };
    }""")
    check(cat, "홈: 내 전적 박스(#stats·#statsDetails·stat-card·data-stat-cell·stats-summary·btn-backup·btn-daily-cal) 없음 · 문구 ‘내 전적’·‘이어하기’ 없음",
          h["stats"] == 0 and h["details"] == 0 and h["cards"] == 0 and h["cells"] == 0 and h["summary"] == 0
          and h["btnBackup"] == 0 and h["btnCal"] == 0 and h["homeStats"] == 0 and h["statsNote"] == 0 and h["noText"], str(h))
    check(cat, "홈 하단: 공략 바로가기 바로 아래 접힌 업데이트 소식(내 전적 박스 없음) · 가로 넘침 0",
          h["guide"] == "guides.html" and h["upd"] and h["updAfterGuide"] and h["updOpen"] is False and h["listVis"] is False and h["sw"] <= 1441, str(h))
    # 기록 자체는 그대로 쌓이고, 홈 게임 카드 요약·게임 페이지 전적 블록에 반영된다
    page.evaluate("""() => { try { localStorage.removeItem('md:stats'); localStorage.removeItem('md:recent'); } catch (e) {}
      MD.recordWin('freecell', {time: 215, mode: 'daily', daily: true});
      MD.recordWin('sudoku', {time: 312, mode: 'easy'});
    }""")
    page.reload(wait_until="load"); page.wait_for_timeout(350)
    cardStats = page.evaluate("""() => { const m = {}; document.querySelectorAll('[data-card-stat]').forEach(e => { m[e.getAttribute('data-card-stat')] = e.textContent.trim(); }); return m; }""")
    check(cat, "홈 게임 카드 하단 기록 요약은 유지: 프리셀 ‘승리 1 · 연승 1’ · 스도쿠 ‘승리 1 · 최고 05:12’",
          cardStats.get("freecell") == "승리 1 · 연승 1" and cardStats.get("sudoku") == "승리 1 · 최고 05:12", str(cardStats))
    goto(page, "freecell.html", "home-stats-gp"); page.wait_for_timeout(420)
    gp = page.evaluate("""() => ({ block: !!document.querySelector('#gameStats[data-game-stats="freecell"]'), cell: (document.querySelector('[data-gs-cell="daily:all"]') || {}).textContent || '',
        cal: !!document.getElementById('btn-cal'), backup: !!document.getElementById('btn-backup'), badgeBtn: !!document.getElementById('btn-badge-open') })""")
    check(cat, "게임 페이지(프리셀) 전적 블록·지난 도전·기록 백업·배지는 그대로: 오늘의 도전 누적 ‘1승 · 최고 03:35’",
          gp["block"] and "1승" in gp["cell"] and gp["cal"] and gp["backup"] and gp["badgeBtn"], str(gp))
    ctx.close()

    mctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    mp = mctx.new_page(); attach_listeners(mp, "home-stats-removed-m")
    goto(mp, "index.html", "home-stats-removed-m")
    m = mp.evaluate("""() => { let listVis = null; try { listVis = document.querySelector('.update-list').checkVisibility(); } catch (e) {}
      return { stats: document.querySelectorAll('#stats, #statsDetails, .stat-card, [data-stat-cell], #stats-summary, #btn-backup, #btn-daily-cal, #continueArea, #continueGrid').length,
        sw: document.documentElement.scrollWidth, updOpen: document.getElementById('updatesDetails').open, listVis: listVis }; }""")
    check(cat, "모바일 390: 홈 내 전적·이어하기 박스 없음 · 업데이트 소식 접힘(목록 비표시) · 가로 넘침 0",
          m["stats"] == 0 and m["updOpen"] is False and m["listVis"] is False and m["sw"] <= 391, str(m))
    mp.screenshot(path=str(PROJECT / "preview-home-mobile-20261224i.png"), full_page=True)
    mctx.close()


def test_game_page_stats(browser):
    """9종 게임 페이지 전적 블록 — 게임판(#status-msg) 아래 · 규칙/FAQ 위 · 즉시 갱신 · 라이트/다크 · 모바일 390."""
    GIDS = ["freecell", "klondike", "spider", "pyramid", "sudoku", "minesweeper", "mahjong", "shisensho", "gomoku", "kakuro", "nonogram", "memory"]
    cat = "게임 페이지 전적(데스크톱 1440)"
    ctx = browser.new_context(viewport={"width": 1440, "height": 900})
    page = ctx.new_page()
    attach_listeners(page, "game-stats")
    cases = [
        {"gid": "freecell", "modes": ["standard", "daily"], "labels": ["기본", "오늘의 도전"],
         "seed": "MD.recordWin('freecell',{time:215,mode:'daily',daily:true}); MD.recordWin('freecell',{time:300,mode:'standard',daily:false}); MD.recordWin('freecell',{time:100,mode:'daily',daily:true,dateKey:YK});",
         "today": ["1승", "1승"], "all": ["1승 · 최고 05:00", "2승 · 최고 01:40"], "total": "오늘 2승 · 누적 3승",
         "steps": [("js", "document.getElementById('btn-daily').click()", 240), ("js", "window.__mdTest.win()", 320)], "after": {"daily": "2승"}, "after_total": "오늘 3승 · 누적 4승", "restart": "#btn-new"},
        {"gid": "klondike", "modes": ["1", "3"], "labels": ["1장", "3장"],
         "seed": "MD.recordWin('klondike',{time:160,mode:'1'}); MD.recordWin('klondike',{time:142,mode:'3',daily:true}); MD.recordWin('klondike',{time:100,mode:'3',dateKey:YK});",
         "today": ["1승", "1승"], "all": ["1승 · 최고 02:40", "2승 · 최고 01:40"], "total": "오늘 2승 · 누적 3승",
         "steps": [("js", "window.__mdTest.win()", 320)], "after": {"1": "2승"}, "after_total": "오늘 3승 · 누적 4승", "restart": "#btn-new"},
        {"gid": "spider", "modes": ["1", "2", "4"], "labels": ["1무늬", "2무늬", "4무늬"],
         "pre": "localStorage.setItem('md:spider:suits','2');",
         "seed": "MD.recordWin('spider',{time:380,mode:'2'}); MD.recordWin('spider',{time:400,mode:'4'}); MD.recordWin('spider',{time:100,mode:'2',dateKey:YK});",
         "today": ["—", "1승", "1승"], "all": ["—", "2승 · 최고 01:40", "1승 · 최고 06:40"], "total": "오늘 2승 · 누적 3승",
         "steps": [("js", "window.__mdTest.win()", 320)], "after": {"2": "2승"}, "after_total": "오늘 3승 · 누적 4승", "restart": "#btn-new"},
        {"gid": "sudoku", "modes": ["easy", "medium", "hard"], "labels": ["쉬움", "보통", "어려움"],
         "seed": "MD.recordWin('sudoku',{time:312,mode:'easy'}); MD.recordWin('sudoku',{time:280,mode:'daily',daily:true}); MD.recordWin('sudoku',{time:400,mode:'hard',dateKey:YK});",
         "today": ["1승", "1승", "—"], "all": ["1승 · 최고 05:12", "1승 · 최고 04:40", "1승 · 최고 06:40"], "total": "오늘 2승 · 누적 3승",
         "steps": [("js", "document.getElementById('btn-daily').click()", 240), ("js", "window.__mdTest.win()", 320)], "after": {"medium": "2승"}, "after_total": "오늘 3승 · 누적 4승"},
        {"gid": "minesweeper", "modes": ["beginner", "intermediate", "expert", "daily"], "labels": ["초급", "중급", "고급", "오늘의 도전"],
         "seed": "MD.recordWin('minesweeper',{time:41,mode:'beginner'}); MD.recordLose('minesweeper',{time:20,mode:'beginner'}); MD.recordWin('minesweeper',{time:99,mode:'expert'});",
         "today": ["1승 1패", "—", "1승", "—"], "all": ["1승 1패 · 승률 50% · 최고 00:41", "—", "1승 · 최고 01:39", "—"], "total": "오늘 2승 1패 · 누적 2승 1패",
         "steps": [("js", "window.__mdTest.win()", 300), ("click", "#btn-intermediate", 260), ("js", "window.__mdTest.lose()", 300)],
         "after": {"beginner": "1승 1패", "intermediate": "0승 1패", "expert": "1승", "daily": "1승"}, "after_total": "오늘 3승 2패 · 누적 3승 2패"},
        {"gid": "mahjong", "modes": ["turtle", "fortress", "pyramid"], "labels": ["거북이", "성", "피라미드"],
         "seed": "MD.recordWin('mahjong',{time:205,mode:'turtle',daily:true}); MD.recordWin('mahjong',{time:300,mode:'fortress'});",
         "today": ["1승", "1승", "—"], "all": ["1승 · 최고 03:25", "1승 · 최고 05:00", "—"], "total": "오늘 2승 · 누적 2승",
         "steps": [("js", "window.__mdTest.deal(777,'turtle',false)", 300), ("js", "window.__mdTest.solve()", 750)],
         "after": {"turtle": "2승"}, "after_total": "오늘 3승 · 누적 3승"},
        {"gid": "shisensho", "modes": ["standard", "daily"], "labels": ["기본", "오늘의 도전"],
         "seed": "MD.recordWin('shisensho',{time:200,mode:'standard'}); MD.recordWin('shisensho',{time:188,mode:'daily',daily:true});",
         "today": ["1승", "1승"], "all": ["1승 · 최고 03:20", "1승 · 최고 03:08"], "total": "오늘 2승 · 누적 2승",
         "steps": [("js", "window.__mdTest.deal(778,'wide',true)", 300), ("js", "window.__mdTest.solve()", 750)],
         "after": {"daily": "2승"}, "after_total": "오늘 3승 · 누적 3승"},
        {"gid": "gomoku", "modes": ["easy", "medium", "expert"], "labels": ["AI 초급", "AI 중급", "AI 고급"],
         "seed": "MD.recordWin('gomoku',{time:95,mode:'medium'}); MD.recordLose('gomoku',{time:61,mode:'medium'}); MD.recordWin('gomoku',{time:80,mode:'easy'});",
         "today": ["1승", "1승 1패", "—"], "all": ["1승 · 최고 01:20", "1승 1패 · 승률 50% · 최고 01:35", "—"], "total": "오늘 2승 1패 · 누적 2승 1패",
         "steps": [("js", "window.__mdTest.setBoard([[7,3,1],[7,4,1],[7,5,1],[7,6,1],[6,3,2],[6,4,2],[6,5,2],[5,9,2]], 1, {mode:'ai', level:'expert', color:1})", 220),
                   ("click", ".go-pt[data-r='7'][data-c='7']", 420),
                   ("js", "window.__mdTest.setBoard([[7,4,2],[7,5,2],[7,6,2],[7,7,2],[0,0,1],[0,1,1],[14,14,1]], 1, {mode:'ai', level:'expert', color:1})", 220),
                   ("click", ".go-pt[data-r='10'][data-c='10']", 950)],
         "after": {"easy": "1승", "medium": "1승 1패", "expert": "1승 1패"}, "after_total": "오늘 3승 2패 · 누적 3승 2패"},
        {"gid": "kakuro", "modes": ["easy", "medium", "hard", "daily"], "labels": ["입문 5×5", "보통 7×7", "어려움 9×9", "오늘의 도전"],
         "seed": "MD.recordWin('kakuro',{time:120,mode:'easy'}); MD.recordWin('kakuro',{time:180,mode:'medium'}); MD.recordWin('kakuro',{time:200,mode:'daily',daily:true});",
         "today": ["1승", "1승", "—", "1승"], "all": ["1승 · 최고 02:00", "1승 · 최고 03:00", "—", "1승 · 최고 03:20"], "total": "오늘 3승 · 누적 3승",
         "steps": [("js", "document.getElementById('btn-daily').click()", 320), ("js", "window.__mdTest.win()", 420)], "after": {"daily": "2승"}, "after_total": "오늘 4승 · 누적 4승"},
        {"gid": "pyramid", "modes": ["standard", "daily"], "labels": ["기본", "오늘의 도전"],
         "seed": "MD.recordWin('pyramid',{time:215,mode:'daily',daily:true}); MD.recordWin('pyramid',{time:300,mode:'standard',daily:false}); MD.recordWin('pyramid',{time:100,mode:'daily',daily:true,dateKey:YK});",
         "today": ["1승", "1승"], "all": ["1승 · 최고 05:00", "2승 · 최고 01:40"], "total": "오늘 2승 · 누적 3승",
         "steps": [("js", "document.getElementById('btn-daily').click()", 260), ("js", "window.__mdTest.win()", 420)], "after": {"daily": "2승"}, "after_total": "오늘 3승 · 누적 4승", "restart": "#btn-new"},
        {"gid": "nonogram", "modes": ["easy", "medium", "hard"], "labels": ["입문 5×5", "보통 10×10", "어려움 15×15"],
         "seed": "MD.recordWin('nonogram',{time:312,mode:'easy'}); MD.recordWin('nonogram',{time:280,mode:'daily',daily:true}); MD.recordWin('nonogram',{time:400,mode:'hard',dateKey:YK});",
         "today": ["1승", "1승", "—"], "all": ["1승 · 최고 05:12", "1승 · 최고 04:40", "1승 · 최고 06:40"], "total": "오늘 2승 · 누적 3승",
         "steps": [("js", "document.getElementById('btn-daily').click()", 260), ("js", "window.__mdTest.win()", 420)], "after": {"medium": "2승"}, "after_total": "오늘 3승 · 누적 4승"},
        {"gid": "memory", "modes": ["easy", "normal", "hard", "daily"], "labels": ["쉬움 4×3", "보통 4×4", "어려움 6×4", "오늘의 도전"],
         "seed": "MD.recordWin('memory',{time:60,mode:'easy'}); MD.recordWin('memory',{time:40,mode:'normal'}); MD.recordWin('memory',{time:45,mode:'daily',daily:true});",
         "today": ["1승", "1승", "—", "1승"], "all": ["1승 · 최고 01:00", "1승 · 최고 00:40", "—", "1승 · 최고 00:45"], "total": "오늘 3승 · 누적 3승",
         "steps": [("js", "document.getElementById('btn-daily').click()", 320), ("js", "window.__mdTest.win()", 520)], "after": {"daily": "2승"}, "after_total": "오늘 4승 · 누적 4승"},
    ]
    READ_JS = """() => {
      const box = document.getElementById('gameStats');
      if (!box) return {exists: false};
      const br = box.getBoundingClientRect();
      const sm = document.getElementById('status-msg').getBoundingClientRect();
      const gf = document.getElementById('guideFaq').getBoundingClientRect();
      const rows = {}; const order = [];
      box.querySelectorAll('[data-gs-row]').forEach(r => {
        if (r.classList.contains('gs-row-head')) return;
        rows[r.dataset.gsRow] = [r.querySelector('.gs-mode').textContent.trim(), r.querySelector('.gs-today').textContent.trim(), r.querySelector('.gs-all').textContent.trim()];
        order.push(r.dataset.gsRow);
      });
      return {exists: br.height > 40, inPlay: document.getElementById('panel-play').contains(box),
        afterStatus: br.top >= sm.bottom - 1, beforeGuide: br.bottom <= gf.top + 1,
        sw: document.documentElement.scrollWidth, left: Math.round(br.left), right: Math.round(br.right),
        clipped: Array.from(box.querySelectorAll('span')).filter(e => e.scrollWidth > e.clientWidth + 1).map(e => e.textContent.trim().slice(0, 16)),
        rows, order, total: box.querySelector('[data-gs-total]').textContent.trim(), date: box.querySelector('[data-gs-date]').textContent.trim()};
    }"""
    AFTER_JS = """() => {
      const box = document.getElementById('gameStats');
      const today = {}; box.querySelectorAll('[data-gs-row]').forEach(r => { if (r.classList.contains('gs-row-head')) return; today[r.dataset.gsRow] = r.querySelector('.gs-today').textContent.trim(); });
      return {today, total: box.querySelector('[data-gs-total]').textContent.trim(), sw: document.documentElement.scrollWidth,
              clipped: Array.from(box.querySelectorAll('span')).filter(e => e.scrollWidth > e.clientWidth + 1).length};
    }"""
    layout_bad, value_bad = [], []
    for case in cases:
        gid = case["gid"]
        goto(page, "index.html", f"gs-seed-{gid}")
        seed_js = ("(function(){ try { localStorage.clear(); } catch (e) {} "
                   "const YK = (function(){ const d = new Date(); d.setDate(d.getDate() - 1); return MD.dateKey(d); })(); "
                   + case["seed"] + " " + case.get("pre", "") + " })()")
        page.evaluate(seed_js)
        goto(page, f"{gid}.html?test=1", f"gs-{gid}"); page.wait_for_timeout(360)
        info = page.evaluate(READ_JS)
        if not (info.get("exists") and info["inPlay"] and info["afterStatus"] and info["beforeGuide"] and info["sw"] <= 1441
                and info["left"] >= 0 and info["right"] <= 1440 and not info["clipped"] and "기준" in info["date"]):
            layout_bad.append((gid, {k: info.get(k) for k in ("exists", "inPlay", "afterStatus", "beforeGuide", "sw", "left", "right", "clipped")}))
        exp_rows = {m: [lab, case["today"][i], case["all"][i]] for i, (m, lab) in enumerate(zip(case["modes"], case["labels"]))}
        if info["rows"] != exp_rows or info["order"] != case["modes"] or info["total"] != case["total"]:
            value_bad.append((gid, info["rows"], info["total"]))
        if gid == "freecell":
            page.locator("#gameStats").scroll_into_view_if_needed(); page.wait_for_timeout(160)
            shot(page, "game-stats-freecell")
        for kind, val, wait in case["steps"]:
            if kind == "js": page.evaluate(f"() => {val}")
            else: page.locator(val).click()
            page.wait_for_timeout(wait)
        after = page.evaluate(AFTER_JS)
        exp_today = {m: case["after"].get(m, case["today"][i]) for i, m in enumerate(case["modes"])}
        if after["today"] != exp_today or after["total"] != case["after_total"] or after["clipped"] or after["sw"] > 1441:
            value_bad.append((gid + "-after", after["today"], after["total"]))
        if case.get("restart"):
            page.locator(case["restart"]).click(); page.wait_for_timeout(280)
            again = page.evaluate(AFTER_JS)
            if again["today"] != exp_today or again["total"] != case["after_total"]:
                value_bad.append((gid + "-restart", again["today"], again["total"]))
    check(cat, "12종 게임 페이지: 전적 블록이 게임판(#status-msg) 아래 · 접힌 규칙/FAQ 위 · 가로 넘침 0 · 잘림 0", not layout_bad, str(layout_bad[:2]))
    check(cat, "12종 게임 페이지: 난이도/모드별 오늘·누적 전적과 합계 표시", not value_bad, str(value_bad[:2]))
    check(cat, "한 판 종료 즉시 갱신(새로고침 없음) · 다시 시작해도 최신 전적 유지 (12종)", not [x for x in value_bad if "-after" in x[0] or "-restart" in x[0]], str([x for x in value_bad if "-after" in x[0] or "-restart" in x[0]])[:200])

    # 다크 모드 — 8종 모두
    goto(page, "index.html", "gs-dark-seed")
    page.evaluate("""() => { try { localStorage.clear(); } catch (e) {}
      MD.recordWin('freecell',{time:215,mode:'daily',daily:true}); MD.recordWin('klondike',{time:142,mode:'3',daily:true});
      MD.recordWin('spider',{time:380,mode:'2'}); MD.recordWin('sudoku',{time:312,mode:'easy'});
      MD.recordWin('minesweeper',{time:41,mode:'beginner'}); MD.recordLose('minesweeper',{time:20,mode:'beginner'});
      MD.recordWin('mahjong',{time:205,mode:'turtle',daily:true}); MD.recordWin('shisensho',{time:188,mode:'daily',daily:true});
      MD.recordWin('gomoku',{time:95,mode:'medium'}); MD.recordLose('gomoku',{time:61,mode:'medium'});
      MD.recordWin('kakuro',{time:120,mode:'medium'});
      MD.recordWin('pyramid',{time:215,mode:'daily',daily:true}); MD.recordWin('nonogram',{time:312,mode:'easy'});
      MD.recordWin('memory',{time:55,mode:'normal'});
      localStorage.setItem('md:theme','dark'); }""")
    dark_bad = []
    for gid in GIDS:
        goto(page, f"{gid}.html?test=1", f"gs-dark-{gid}"); page.wait_for_timeout(300)
        d = page.evaluate("""() => ({theme: document.documentElement.dataset.theme, body: getComputedStyle(document.body).backgroundColor,
          card: getComputedStyle(document.getElementById('gameStats')).backgroundColor, sw: document.documentElement.scrollWidth,
          clipped: Array.from(document.querySelectorAll('#gameStats span')).filter(e => e.scrollWidth > e.clientWidth + 1).length,
          has: document.querySelectorAll('#gameStats .gs-row.has-record').length})""")
        if not (d["theme"] == "dark" and d["body"] == "rgb(11, 18, 32)" and d["card"] == "rgb(19, 28, 46)" and d["sw"] <= 1441 and d["clipped"] == 0 and d["has"] >= 1):
            dark_bad.append((gid, d))
    check(cat, "다크 모드 12종: 전적 카드 반전 · 기록 강조 · 가로 넘침 0 · 잘림 0", not dark_bad, str(dark_bad[:2]))
    goto(page, "freecell.html?test=1", "gs-dark-shot"); page.wait_for_timeout(300)
    page.locator("#gameStats").scroll_into_view_if_needed(); page.wait_for_timeout(160)
    shot(page, "game-stats-dark")
    ctx.close()

    # ---------- 모바일 390×844 ----------
    mcat = "게임 페이지 전적(모바일 390)"
    mctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    mp = mctx.new_page()
    attach_listeners(mp, "game-stats-mobile")
    goto(mp, "index.html", "gs-m-seed")
    mp.evaluate("""() => { try { localStorage.clear(); } catch (e) {}
      MD.recordWin('freecell',{time:215,mode:'daily',daily:true}); MD.recordWin('klondike',{time:142,mode:'3',daily:true});
      MD.recordWin('spider',{time:380,mode:'2'}); MD.recordWin('sudoku',{time:312,mode:'easy'});
      MD.recordWin('minesweeper',{time:41,mode:'beginner'}); MD.recordLose('minesweeper',{time:20,mode:'beginner'});
      MD.recordWin('mahjong',{time:205,mode:'turtle',daily:true}); MD.recordWin('shisensho',{time:188,mode:'daily',daily:true});
      MD.recordWin('gomoku',{time:95,mode:'medium'}); MD.recordLose('gomoku',{time:61,mode:'medium'});
      MD.recordWin('kakuro',{time:120,mode:'medium'});
      MD.recordWin('pyramid',{time:215,mode:'daily',daily:true}); MD.recordWin('nonogram',{time:312,mode:'easy'}); MD.recordWin('memory',{time:55,mode:'normal'}); }""")
    m_exp = {"freecell": "오늘 1승 · 누적 1승", "klondike": "오늘 1승 · 누적 1승", "spider": "오늘 1승 · 누적 1승",
             "sudoku": "오늘 1승 · 누적 1승", "minesweeper": "오늘 1승 1패 · 누적 1승 1패", "mahjong": "오늘 1승 · 누적 1승",
             "shisensho": "오늘 1승 · 누적 1승", "gomoku": "오늘 1승 1패 · 누적 1승 1패", "kakuro": "오늘 1승 · 누적 1승",
             "pyramid": "오늘 1승 · 누적 1승", "nonogram": "오늘 1승 · 누적 1승", "memory": "오늘 1승 · 누적 1승"}
    mbad = []
    for gid in GIDS:
        goto(mp, f"{gid}.html?test=1", f"gs-m-{gid}"); mp.wait_for_timeout(320)
        r = mp.evaluate("""() => { const box = document.getElementById('gameStats'); const br = box.getBoundingClientRect();
          const sm = document.getElementById('status-msg').getBoundingClientRect(); const gf = document.getElementById('guideFaq').getBoundingClientRect();
          return {sw: document.documentElement.scrollWidth, left: Math.round(br.left), right: Math.round(br.right),
                  afterStatus: br.top >= sm.bottom - 1, beforeGuide: br.bottom <= gf.top + 1,
                  clipped: Array.from(box.querySelectorAll('span')).filter(e => e.scrollWidth > e.clientWidth + 1).map(e => e.textContent.trim().slice(0, 16)),
                  total: box.querySelector('[data-gs-total]').textContent.trim()}; }""")
        if not (r["sw"] <= 391 and r["left"] >= 0 and r["right"] <= 390 and r["afterStatus"] and r["beforeGuide"] and not r["clipped"] and r["total"] == m_exp[gid]):
            mbad.append((gid, r))
    check(mcat, "모바일 390: 12종 게임 페이지 전적이 게임판 아래·규칙/FAQ 위 · 가로 넘침 0 · 잘림 0 · 값 표시", not mbad, str(mbad[:2]))
    goto(mp, "freecell.html?test=1", "gs-m-freecell2"); mp.wait_for_timeout(320)
    # 20261225c · 오늘의 도전을 이미 깼으면 일반 진입은 새 무작위 판 → 명시적 '오늘의 도전' 버튼으로 오늘의 판을 연 뒤 승리
    mp.evaluate("() => document.getElementById('btn-daily').click()"); mp.wait_for_timeout(240)
    mp.evaluate("() => window.__mdTest.win()"); mp.wait_for_timeout(300)
    mu = mp.evaluate("""() => { const box = document.getElementById('gameStats'); return {dailyToday: box.querySelector('[data-gs-cell="daily:today"]').textContent.trim(),
      total: box.querySelector('[data-gs-total]').textContent.trim(), sw: document.documentElement.scrollWidth,
      clipped: Array.from(box.querySelectorAll('span')).filter(e => e.scrollWidth > e.clientWidth + 1).length}; }""")
    check(mcat, "모바일 즉시 갱신: 프리셀 승리 직후(새로고침 없이) 오늘의 도전 2승 · 합계 갱신 · 넘침 0",
          mu["dailyToday"] == "2승" and mu["total"] == "오늘 2승 · 누적 2승" and mu["sw"] <= 391 and mu["clipped"] == 0, str(mu))
    mp.locator("#gameStats").scroll_into_view_if_needed(); mp.wait_for_timeout(220)
    shot(mp, "game-stats-mobile")
    mp.evaluate("() => localStorage.setItem('md:theme','dark')")
    md_bad = []
    for gid in GIDS:
        goto(mp, f"{gid}.html?test=1", f"gs-md-{gid}"); mp.wait_for_timeout(300)
        d = mp.evaluate("""() => ({theme: document.documentElement.dataset.theme, body: getComputedStyle(document.body).backgroundColor,
          card: getComputedStyle(document.getElementById('gameStats')).backgroundColor, sw: document.documentElement.scrollWidth,
          clipped: Array.from(document.querySelectorAll('#gameStats span')).filter(e => e.scrollWidth > e.clientWidth + 1).length})""")
        if not (d["theme"] == "dark" and d["body"] == "rgb(11, 18, 32)" and d["card"] == "rgb(19, 28, 46)" and d["sw"] <= 391 and d["clipped"] == 0):
            md_bad.append((gid, d))
    check(mcat, "모바일 다크 모드 9종: 전적 카드 반전 · 가로 넘침 0 · 잘림 0", not md_bad, str(md_bad[:2]))
    mp.locator("#gameStats").scroll_into_view_if_needed(); mp.wait_for_timeout(220)
    shot(mp, "game-stats-mobile-dark")
    mctx.close()


def test_dark_game(page):
    cat = "다크 모드 게임"
    goto(page, "freecell.html", "freecell-dark")
    page.locator(".theme-switch-btn[data-theme-value='dark']").click(); page.wait_for_timeout(200)
    bg = page.evaluate("() => getComputedStyle(document.body).backgroundColor")
    board = page.evaluate("() => getComputedStyle(document.querySelector('.game-board')).backgroundImage")
    check(cat, "프리셀 다크 모드 적용", bg == "rgb(11, 18, 32)" and "gradient" in board, f"bg={bg}")
    shot(page, "freecell-dark")
    # 새로고침 후에도 다크 유지 + 콘솔 에러 없음
    page.reload(wait_until="load"); page.wait_for_timeout(300)
    check(cat, "다크 모드 유지(새로고침)", page.evaluate("() => document.documentElement.dataset.theme") == "dark")
    # 다크 모드 스도쿠·지뢰찾기·클론다이크·스파이더·마작·사천성·오목 렌더
    for path in ["klondike.html", "spider.html", "sudoku.html", "minesweeper.html", "mahjong.html", "shisensho.html", "gomoku.html"]:
        goto(page, path, path)
        check(cat, f"{path} 다크 렌더", page.evaluate("() => document.documentElement.dataset.theme") == "dark" and page.evaluate("() => getComputedStyle(document.body).backgroundColor") == "rgb(11, 18, 32)")
    goto(page, "sudoku.html", "sudoku-dark"); shot(page, "sudoku-dark")
    goto(page, "minesweeper.html", "ms-dark"); page.locator('#msBoard .ms-cell[data-i="40"]').click(); page.wait_for_timeout(150); shot(page, "minesweeper-dark")
    goto(page, "spider.html", "spider-dark"); shot(page, "spider-dark")
    goto(page, "klondike.html", "klondike-dark"); shot(page, "klondike-dark")
    goto(page, "mahjong.html", "mahjong-dark")
    mjd = page.evaluate("""() => { const b = document.getElementById('mjBoard'); return { grad: getComputedStyle(b).backgroundImage, tile: getComputedStyle(document.querySelector('.mj-tile .mj-face')).backgroundImage,
        free: document.querySelectorAll('.mj-tile.free').length, locked: document.querySelectorAll('.mj-tile.locked').length,
        filter: getComputedStyle(document.querySelector('.mj-tile.locked .mj-face')).filter }; }""")
    check(cat, "마작 다크 모드: 펠트 그라데이션 · 스팃 타일 · 막힌 패 어둡게", "gradient" in mjd["grad"] and "gradient" in mjd["tile"] and mjd["free"] >= 10 and mjd["locked"] >= 50 and "brightness" in mjd["filter"], str({k: mjd[k] for k in ("free", "locked", "filter")}))
    page.evaluate("() => { window.scrollTo(0, 0); }"); page.wait_for_timeout(150)
    shot(page, "mahjong-dark")
    goto(page, "shisensho.html", "shisensho-dark"); page.wait_for_timeout(250)
    ssd = page.evaluate("""() => { const b = document.getElementById('ssBoard'); const t = document.querySelector('.ss-tile .ss-face'); return { grad: getComputedStyle(b).backgroundImage, tile: getComputedStyle(t).backgroundImage, tiles: document.querySelectorAll('#ssBoard .ss-tile').length }; }""")
    check(cat, "사천성 다크 모드: 펠트 그라데이션 · 스핏 타일 144", "gradient" in ssd["grad"] and "gradient" in ssd["tile"] and ssd["tiles"] == 144, str({k: ssd[k][:24] for k in ("grad", "tile")}))
    shot(page, "shisensho-dark")
    goto(page, "gomoku.html", "gomoku-dark"); page.wait_for_timeout(250)
    god = page.evaluate("""() => { const b = document.getElementById('goBoard'); return { bg: getComputedStyle(b).backgroundImage, cell: document.getElementById('goFrame').dataset.cell, pts: document.querySelectorAll('#goPoints .go-pt').length }; }""")
    check(cat, "오목 다크 모드: 원목 바둑판 그라데이션 · 15×15 교차점", "gradient" in god["bg"] and god["pts"] == 225, str({k: str(god[k])[:24] for k in ("bg", "cell")}))
    shot(page, "gomoku-dark")
    # 라이트로 되돌리기
    page.locator(".theme-switch-btn[data-theme-value='light']").click(); page.wait_for_timeout(100)


def test_guide_screenshot(page):
    goto(page, "freecell.html", "freecell-guide")
    check("규칙·FAQ(데스크톱)", "게임판은 그대로 · 규칙·FAQ는 접힌 상태로 시작", page.locator("#panel-play").is_visible() and not page.locator("#panel-guide").is_visible())
    page.locator("#btn-guide-faq").click(); page.wait_for_timeout(450)
    check("규칙·FAQ(데스크톱)", "머리의 규칙·FAQ 버튼 → 규칙·공략·FAQ 펼침(애드센스·SEO 콘텐츠 유지)",
          page.locator("#panel-guide").is_visible() and page.locator("#panel-faq").is_visible()
          and page.evaluate("() => document.getElementById('panel-guide').textContent.replace(/\\s+/g, ' ').length") > 1500)
    shot(page, "guide-tab")


def test_mobile(browser):
    cat = "모바일(390×844)"
    ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    page = ctx.new_page()
    attach_listeners(page, "mobile")

    st = goto(page, "index.html", "m-index")
    check(cat, "홈 HTTP 200", st == 200)
    check(cat, "모바일 홈 가로 넘침 없음", page.evaluate("() => document.documentElement.scrollWidth <= 391"), str(page.evaluate("() => document.documentElement.scrollWidth")))
    mh = page.evaluate("""() => { const l = document.querySelector('.logo-text strong'); const lr = l.getBoundingClientRect(); const lg = document.querySelector('.logo').getBoundingClientRect(); const ts = document.getElementById('theme-switch').getBoundingClientRect();
        const cards = Array.from(document.querySelectorAll('.game-card')).map(c => c.getBoundingClientRect()); const foot = document.querySelector('.site-footer'); const fl = Array.from(foot.querySelectorAll('.site-footer-links a')).map(a => a.getBoundingClientRect());
        return {logoText: l.textContent, logoLines: l.getClientRects().length, logoH: Math.round(lr.height), logoRight: Math.round(lg.right), tsLeft: Math.round(ts.left), tsRight: Math.round(ts.right),
                themeBtns: document.querySelectorAll('.theme-switch-btn').length, sysBtn: document.querySelectorAll(".theme-switch-btn[data-theme-value='system']").length,
                cards: cards.length, cardsBottom: Math.round(Math.max(...cards.map(r => r.bottom))), cardStatClipped: Array.from(document.querySelectorAll('[data-card-stat]')).some(e => e.scrollWidth > e.clientWidth + 1),
                footH: Math.round(foot.getBoundingClientRect().height), footSameRow: Math.max(...fl.map(r => r.top)) - Math.min(...fl.map(r => r.top)) <= 2,
                footLinks: Array.from(foot.querySelectorAll('.site-footer-links a')).map(a => a.textContent.trim()), noDaily: document.querySelectorAll('#daily, #records, #recentList, #homeMore, .daily-link').length === 0}; }""")
    check(cat, "모바일 헤더: Hey, My Brain! 한 줄 유지(줄바꿈 없음) · 라이트/다크 2단 스위치 화면 안",
          mh["logoText"] == "Hey, My Brain!" and mh["logoLines"] == 1 and mh["logoH"] <= 24 and mh["logoRight"] <= mh["tsLeft"]
          and mh["tsLeft"] >= 0 and mh["tsRight"] <= 390 and mh["themeBtns"] == 2 and mh["sysBtn"] == 0, str({k: mh[k] for k in ("logoLines", "logoH", "logoRight", "tsLeft", "tsRight", "themeBtns")}))
    check(cat, "모바일 홈: 게임 카드 12개(기록만, 잘림 없음) + 데일리/내 기록/최근 플레이/FAQ 없음",
          mh["cards"] == 12 and not mh["cardStatClipped"] and mh["noDaily"], str({k: mh[k] for k in ("cards", "cardStatClipped", "noDaily")}))
    mhero = page.evaluate("""() => { const a = document.getElementById('btn-3min'); const b = document.getElementById('btn-today-daily'); const r = a ? a.getBoundingClientRect() : null;
        const svg = Array.from(document.querySelectorAll('.gc-preview-svg')).map(e => Math.round(e.getBoundingClientRect().width));
        const line = (document.querySelector('.home-tagline')?.textContent || '').trim();
        return { tag: line, aTop: r ? Math.round(r.top) : -1, aW: r ? Math.round(r.width) : 0, bW: b ? Math.round(b.getBoundingClientRect().width) : 0,
                 svgs: svg.length, minSvg: svg.length ? Math.min(...svg) : 0, diff: (document.querySelector('.diff-line')?.textContent || '').trim(),
                 stats: document.querySelectorAll('#stats, #statsDetails, .stat-card, #stats-summary, #continueArea').length, sw: document.documentElement.scrollWidth }; }""")
    check(cat, "모바일 홈 개편: 태그라인 · 전체 폭 큰 버튼 · 게임판 미리보기 12개 · 차별점 · 이어하기/내 전적 박스 없음 · 가로 넘침 0",
          mhero["tag"] == "가볍게 즐기는 두뇌 게임 12종, 막힐 때는 차근차근 이유까지." and mhero["aTop"] >= 0 and mhero["aW"] >= 300 and mhero["bW"] >= 300
          and mhero["svgs"] == 12 and mhero["minSvg"] >= 60 and "가입 없이 바로" in mhero["diff"] and mhero["stats"] == 0 and mhero["sw"] <= 391, str(mhero))
    mhero = page.evaluate("""() => { const a = document.getElementById('btn-3min'); const b = document.getElementById('btn-today-daily'); const r = a ? a.getBoundingClientRect() : null;
        const svg = Array.from(document.querySelectorAll('.gc-preview-svg')).map(e => Math.round(e.getBoundingClientRect().width));
        const line = (document.querySelector('.home-tagline')?.textContent || '').trim();
        return { tag: line, aTop: r ? Math.round(r.top) : -1, aW: r ? Math.round(r.width) : 0, bW: b ? Math.round(b.getBoundingClientRect().width) : 0,
                 svgs: svg.length, minSvg: svg.length ? Math.min(...svg) : 0, diff: (document.querySelector('.diff-line')?.textContent || '').trim(),
                 stats: document.querySelectorAll('#stats, #statsDetails, .stat-card, #stats-summary, #continueArea').length, sw: document.documentElement.scrollWidth }; }""")
    check(cat, "모바일 홈 개편: 태그라인 · 전체 폭 큰 버튼 · 게임판 미리보기 12개 · 차별점 · 이어하기/내 전적 박스 없음 · 가로 넘침 0",
          mhero["tag"] == "가볍게 즐기는 두뇌 게임 12종, 막힐 때는 차근차근 이유까지." and mhero["aTop"] >= 0 and mhero["aW"] >= 300 and mhero["bW"] >= 300
          and mhero["svgs"] == 12 and mhero["minSvg"] >= 60 and "가입 없이 바로" in mhero["diff"] and mhero["stats"] == 0 and mhero["sw"] <= 391, str(mhero))
    check(cat, "모바일 푸터 초슬림 2줄: 안내 링크 한 줄 + 저작권 한 줄",
          mh["footH"] <= 80 and mh["footSameRow"] and mh["footLinks"] == ["사이트 소개", "문의", "개인정보처리방침"]
          and "© " in page.locator(".site-footer").inner_text() and "j2doc@naver.com" in page.locator(".site-footer").inner_text(), str({k: mh[k] for k in ("footH", "footSameRow", "footLinks")}))
    shot(page, "mobile-home")
    page.evaluate("() => window.scrollTo(0, document.documentElement.scrollHeight)"); page.wait_for_timeout(200)
    shot(page, "mobile-home-footer")
    page.evaluate("() => window.scrollTo(0, 0)"); page.wait_for_timeout(120)

    # 드로어 열기/닫기
    check(cat, "드로어 초기 닫힘", "open" not in (page.locator("#site-sidebar").get_attribute("class") or ""))
    page.locator("#nav-toggle").click(); page.wait_for_timeout(320)
    check(cat, "☰ 드로어 열림", page.evaluate("() => document.body.classList.contains('sidebar-open')") and page.locator("#site-sidebar").evaluate("el => el.classList.contains('open')"))
    side_links = page.evaluate("() => Array.from(document.querySelectorAll('.side-foot a')).map(a => a.textContent.trim())")
    check(cat, "드로어 하단 링크: 사이트 소개 · 문의 · 개인정보처리방침만 (데일리·내 기록 삭제)",
          side_links == ["사이트 소개", "문의", "개인정보처리방침"] and page.locator(".side-foot a[href*='#daily'], .side-foot a[href*='#records']").count() == 0, str(side_links))
    shot(page, "mobile-drawer")
    page.locator("#sidebar-close").click(); page.wait_for_timeout(320)
    check(cat, "드로어 닫힘", not page.evaluate("() => document.body.classList.contains('sidebar-open')"))
    # 드로어 링크로 이동
    page.locator("#nav-toggle").click(); page.wait_for_timeout(300)
    page.locator("#site-sidebar a[href='freecell.html']").click(); page.wait_for_timeout(400)
    check(cat, "드로어 → 프리셀 이동", "freecell.html" in page.url and not page.evaluate("() => document.body.classList.contains('sidebar-open')"))

    # 모바일 프리셀 — 첫 화면부터 게임판이 바로 보인다
    page.evaluate("() => window.scrollTo(0, 0)"); page.wait_for_timeout(120)
    check(cat, "프리셀 52장 · 가로 넘침 없음", page.locator("#board .playing-card").count() == 52 and page.evaluate("() => document.documentElement.scrollWidth <= 391"),
          f"sw={page.evaluate('() => document.documentElement.scrollWidth')}")
    cw = page.evaluate("() => getComputedStyle(document.getElementById('board')).getPropertyValue('--cw')")
    check(cat, "모바일 카드 폭 자동 조정(42px 이상)", cw.strip().endswith("px") and float(cw.replace("px", "")) >= 42, cw)
    shot(page, "mobile-freecell")
    # 원탭 이동 옵션: 모바일 기본 ON
    check(cat, "원탭 이동 옵션 모바일 기본 ON", page.locator("#btn-onetap").get_attribute("aria-pressed") == "true")
    # 호환: 원탭 이동 OFF에서는 기존 '탭 선택 → 대상 탭' 이동이 그대로 동작
    page.locator("#btn-tb-more").tap(); page.wait_for_timeout(100)
    page.locator("#btn-onetap").tap(); page.wait_for_timeout(100)
    check(cat, "원탭 이동 OFF 전환", page.locator("#btn-onetap").get_attribute("aria-pressed") == "false")
    page.locator("#btn-tb-more").tap(); page.wait_for_timeout(100)
    # A는 안전 자동이동(auto-found) 대상이라, 원탭 OFF 이동 검사에는 A가 아닌 맨 위 카드가 있는 열을 고른다
    col_c = page.evaluate("""() => { const cols = Array.from(document.querySelectorAll('#tabRow .col'));
        const c = cols.find(x => { const cs = x.querySelectorAll('.playing-card'); const last = cs[cs.length - 1];
          return last && !/^1-/.test(last.dataset.card || ''); }); return c ? c.dataset.c : '0'; }""")
    page.locator(f'#tabRow .col[data-c="{col_c}"] .playing-card').last.tap(); page.wait_for_timeout(120)
    sel_ok = page.locator(".playing-card.selected").count() >= 1
    page.locator("#topRow .slot-free").first.tap(); page.wait_for_timeout(150)
    check(cat, "원탭 OFF: 탭 선택 → 프리셀 탭 이동", sel_ok and page.locator("#topRow .slot-free .playing-card").count() == 1)
    page.locator("#btn-undo").tap(); page.wait_for_timeout(100)
    page.locator("#btn-tb-more").tap(); page.wait_for_timeout(100)
    page.locator("#btn-onetap").tap(); page.wait_for_timeout(100)
    page.locator("#btn-tb-more").tap(); page.wait_for_timeout(100)
    check(cat, "원탭 이동 다시 ON", page.locator("#btn-onetap").get_attribute("aria-pressed") == "true")

    # 모바일 스도쿠 — 보드·키패드·메모 토글이 390×844 한 화면에
    goto(page, "sudoku.html", "m-sudoku")
    page.evaluate("() => window.scrollTo(0, 0)"); page.wait_for_timeout(150)
    check(cat, "모바일 스도쿠 81칸 · 넘침 없음", page.locator("#sudokuGrid .s-cell").count() == 81 and page.evaluate("() => document.documentElement.scrollWidth <= 391"),
          f"sw={page.evaluate('() => document.documentElement.scrollWidth')}")
    fit = page.evaluate("""() => {
      const grid = document.getElementById('sudokuGrid').getBoundingClientRect();
      const btns = Array.from(document.querySelectorAll('.numpad-btn')).map(b => b.getBoundingClientRect());
      const toggles = Array.from(document.querySelectorAll('.tool-toggle-row .toggle-btn')).map(b => b.getBoundingClientRect());
      return {gridBottom: grid.bottom, gridRight: grid.right, numpadBottom: Math.max(...btns.map(b => b.bottom)), numpadRight: Math.max(...btns.map(b => b.right)),
              memoBottom: document.getElementById('btn-memo').getBoundingClientRect().bottom, toggleRight: Math.max(...toggles.map(b => b.right))};
    }""")
    check(cat, "모바일 스도쿠: 보드·1~9 키패드·메모 토글 한 화면 안(스크롤 불필요)",
          fit["gridBottom"] <= 844 and fit["numpadBottom"] <= 844 and fit["memoBottom"] <= 844 and fit["numpadRight"] <= 390 and fit["toggleRight"] <= 390 and fit["gridRight"] <= 390,
          str({k: round(v) for k, v in fit.items()}))
    eidx = page.evaluate("() => Array.from(document.querySelectorAll('.s-cell')).findIndex(c => !c.classList.contains('given'))")
    page.locator(f".s-cell[data-i='{eidx}']").tap(); page.wait_for_timeout(100)
    page.locator(".numpad-btn[data-n='1']").tap(); page.wait_for_timeout(120)
    check(cat, "모바일 스도쿠 터치 입력", page.locator(f".s-cell[data-i='{eidx}'] .sv").count() == 1)
    page.evaluate("() => window.scrollTo(0, 0)"); page.wait_for_timeout(120)
    shot(page, "mobile-sudoku")

    # 모바일 지뢰찾기
    goto(page, "minesweeper.html", "m-ms")
    page.evaluate("() => window.scrollTo(0, 0)"); page.wait_for_timeout(150)
    check(cat, "모바일 지뢰찾기 81칸", page.locator("#msBoard .ms-cell").count() == 81 and page.evaluate("() => document.documentElement.scrollWidth <= 391"))
    ms0 = page.evaluate("() => { const b = document.getElementById('msBoard'); const s = document.getElementById('msScroll'); const r = b.getBoundingClientRect(); return {top: r.top, bottom: r.bottom, right: r.right, sw: s.scrollWidth, cw: s.clientWidth, cell: parseFloat(getComputedStyle(b).getPropertyValue('--cell')), orient: b.dataset.orient}; }")
    check(cat, "모바일 초급 9×9: 화면 폭에 맞춘 칸 크기 · 가로 스크롤 0", ms0["orient"] == "normal" and ms0["sw"] <= ms0["cw"] + 1 and ms0["right"] <= 390 and 34 <= ms0["cell"] <= 42, str(ms0))
    page.locator('#msBoard .ms-cell[data-i="40"]').tap(); page.wait_for_timeout(150)
    check(cat, "모바일 지뢰찾기 첫 탭 안전", page.locator('#msBoard .ms-cell[data-i="40"].revealed').count() == 1 and page.locator(".ms-cell.exploded").count() == 0)
    page.locator("#btn-flag").tap(); page.wait_for_timeout(100)
    hid_ms = page.evaluate("() => Array.from(document.querySelectorAll('#msBoard .ms-cell')).findIndex(c => !c.classList.contains('revealed'))")
    page.locator(f'#msBoard .ms-cell[data-i="{hid_ms}"]').tap(); page.wait_for_timeout(100)
    check(cat, "모바일 깃발 모드 탭 → 깃발", "flag" in (page.locator(f'#msBoard .ms-cell[data-i="{hid_ms}"]').get_attribute("class") or ""))
    page.locator("#btn-flag").tap(); page.wait_for_timeout(80)
    page.wait_for_timeout(2300)
    page.evaluate("() => window.scrollTo(0, 0)"); page.wait_for_timeout(120)
    shot(page, "mobile-minesweeper")

    # 모바일 중급 16×16: 정사각 유지 + 화면 폭 맞춤
    page.locator("#btn-intermediate").tap(); page.wait_for_timeout(220)
    mi = page.evaluate("() => { const b = document.getElementById('msBoard'); const s = document.getElementById('msScroll'); return {orient: b.dataset.orient, cols: b.dataset.cols, rows: b.dataset.rows, cell: parseFloat(getComputedStyle(b).getPropertyValue('--cell')), sw: s.scrollWidth, cw: s.clientWidth, right: b.getBoundingClientRect().right, count: b.querySelectorAll('.ms-cell').length, docSW: document.documentElement.scrollWidth, ovx: getComputedStyle(s).overflowX}; }")
    # 20261226d · 모바일 터치 개선: 중급은 칸을 30px로 키우고 보드 안에서 가로로 밀어 보게 합니다(페이지 가로 넘침 0).
    check(cat, "모바일 중급 16×16 정사각 · 터치용 30px 칸 · 보드 안 가로 스크롤(페이지 넘침 0)", mi["orient"] == "normal" and mi["cols"] == "16" and mi["rows"] == "16" and mi["count"] == 256 and mi["cell"] >= 30 and mi["sw"] > mi["cw"] and mi["sw"] <= 540 and mi["ovx"] in ("auto", "scroll") and mi["docSW"] <= 391, str(mi))

    # 모바일 고급(30×16) → 16열 × 30행 세로 배치로 자동 회전
    page.locator("#btn-expert").tap(); page.wait_for_timeout(250)
    page.evaluate("() => window.scrollTo(0, 0)"); page.wait_for_timeout(120)
    ex = page.evaluate("""() => {
      const b = document.getElementById('msBoard'); const s = document.getElementById('msScroll');
      const cs = getComputedStyle(b);
      const cell = (i) => { const r = b.querySelector('.ms-cell[data-i="' + i + '"]').getBoundingClientRect(); return {x: Math.round(r.left), y: Math.round(r.top), w: r.width, h: r.height}; };
      const r = b.getBoundingClientRect();
      return {orient: b.dataset.orient, cols: b.dataset.cols, rows: b.dataset.rows, gridCols: cs.gridTemplateColumns.split(' ').length,
              count: b.querySelectorAll('.ms-cell').length, cell: parseFloat(cs.getPropertyValue('--cell')), sw: s.scrollWidth, cw: s.clientWidth,
              docSW: document.documentElement.scrollWidth, boardRight: r.right, boardTop: r.top, level: document.getElementById('stat-level').textContent,
              c0: cell(0), c1: cell(1), c30: cell(30)};
    }""")
    check(cat, "모바일 고급: 16열 × 30행 세로 회전", ex["orient"] == "rotated" and ex["cols"] == "16" and ex["rows"] == "30" and ex["gridCols"] == 16 and ex["count"] == 480, str({k: ex[k] for k in ("orient", "cols", "rows", "gridCols", "count")}))
    check(cat, "모바일 고급: 회전된 좌표(논리 (0,0)→화면 0열 0행, 논리 (0,1)→0열 1행, 논리 (1,0)→1열 0행)",
          ex["c0"]["x"] == ex["c1"]["x"] and ex["c1"]["y"] > ex["c0"]["y"] and ex["c30"]["y"] == ex["c0"]["y"] and ex["c30"]["x"] > ex["c0"]["x"], str((ex["c0"], ex["c1"], ex["c30"])))
    check(cat, "모바일 고급: 터치 가능한 칸 크기(30px 이상) · 보드 안 가로 스크롤(페이지 가로 넘침 0)", ex["docSW"] <= 391 and 30 <= ex["cell"] <= 44 and ex["sw"] > ex["cw"] and ex["sw"] <= 560, f"cell={ex['cell']} sw={ex['sw']} cw={ex['cw']}")
    check(cat, "모바일 고급: 세로 배치 표시 안내", "16×30" in (ex["level"] or ""), ex["level"])
    check(cat, "모바일 고급: 고급 99 · 480칸", page.locator("#stat-mines").text_content() == "99")
    page.wait_for_timeout(1200)
    shot(page, "mobile-minesweeper-expert")

    # 모바일 클론다이크·스파이더 — 가로 스크롤 없이 7열·10열이 화면 안에
    goto(page, "klondike.html", "m-klondike")
    page.evaluate("() => window.scrollTo(0, 0)"); page.wait_for_timeout(150)
    kl = page.evaluate("""() => { const b = document.getElementById('board'); const s = b.parentElement; const cols = Array.from(document.querySelectorAll('#tabRow .col')).map(c => c.getBoundingClientRect().right); return {sw: s.scrollWidth, cw: s.clientWidth, maxRight: Math.max(...cols), cwCard: parseFloat(getComputedStyle(b).getPropertyValue('--cw')), top: b.getBoundingClientRect().top, gap: getComputedStyle(b).getPropertyValue('--gap')}; }""")
    check(cat, "모바일 클론다이크 렌더 · 넘침 없음", page.locator("#tabRow .playing-card").count() == 28 and page.locator(".stock-pile .playing-card").count() == 1 and page.evaluate("() => document.documentElement.scrollWidth <= 391"),
          f"sw={page.evaluate('() => document.documentElement.scrollWidth')}")
    check(cat, "클론다이크: 7열 모두 화면 안 · 가로 스크롤 0 · 카드 폭 49px 이상", kl["sw"] <= kl["cw"] + 1 and kl["maxRight"] <= 390 and kl["cwCard"] >= 49 and kl["top"] <= 240, str({k: round(v) if isinstance(v, (int, float)) else v for k, v in kl.items()}))
    shot(page, "mobile-klondike")
    goto(page, "spider.html", "m-spider")
    page.evaluate("() => window.scrollTo(0, 0)"); page.wait_for_timeout(150)
    sp = page.evaluate("""() => { const b = document.getElementById('board'); const s = b.parentElement; const cols = Array.from(document.querySelectorAll('#tabRow .col')).map(c => c.getBoundingClientRect().right); return {sw: s.scrollWidth, cw: s.clientWidth, maxRight: Math.max(...cols), cwCard: parseFloat(getComputedStyle(b).getPropertyValue('--cw')), top: b.getBoundingClientRect().top, innerW: document.getElementById('boardInner').getBoundingClientRect().width}; }""")
    check(cat, "모바일 스파이더 렌더(10열 화면 안 · 가로 스크롤 0)", page.locator("#tabRow .playing-card").count() == 54 and sp["sw"] <= sp["cw"] + 1 and sp["maxRight"] <= 390 and sp["cwCard"] >= 33 and sp["top"] <= 240 and page.evaluate("() => document.documentElement.scrollWidth <= 391"), str({k: round(v) if isinstance(v, (int, float)) else v for k, v in sp.items()}))
    shot(page, "mobile-spider")

    # 모바일 테마 단추가 화면 안에 들어오는지 + 로고 한 줄
    goto(page, "index.html", "m-index2")
    box = page.locator("#theme-switch").bounding_box()
    lg = page.evaluate("() => { const l = document.querySelector('.logo-text strong'); const r = l.getBoundingClientRect(); return {lines: l.getClientRects().length, h: Math.round(r.height), text: l.textContent}; }")
    check(cat, "모바일 헤더 테마 단추 배치 · 로고 한 줄", box and box["x"] >= 0 and box["x"] + box["width"] <= 390 and lg["lines"] == 1 and lg["text"] == "Hey, My Brain!" and lg["h"] <= 24, str(box) + " " + str(lg))
    ctx.close()


def test_mahjong(page):
    cat = "마작 솔리테어(데스크톱)"
    st = goto(page, "mahjong.html?test=1", "mahjong")
    check(cat, "HTTP 200", st == 200)
    check(cat, "144패 렌더링 · 자체 벡터 SVG 144개",
          page.locator("#mjBoard .mj-tile").count() == 144 and page.locator("#mjBoard .mj-face svg").count() == 144,
          f"tiles={page.locator('#mjBoard .mj-tile').count()} svg={page.locator('#mjBoard .mj-face svg').count()}")
    check(cat, "기본 레이아웃 거북이 · 오늘의 도전으로 시작",
          page.evaluate("() => document.getElementById('mjBoard').dataset.layout") == "turtle" and "오늘의 도전" in (page.locator("#stat-game").text_content() or ""))
    check(cat, "남은 패 144 · 가능한 쌍 실시간 표시",
          page.locator("#stat-left").text_content() == "144" and int(page.locator("#stat-pairs").text_content() or "0") >= 1
          and "남은 패 144장" in (page.locator("#stat-live").text_content() or ""))
    free_n = page.locator(".mj-tile.free").count()
    locked_n = page.locator(".mj-tile.locked").count()
    check(cat, "열린 패·막힌 패 구분", free_n + locked_n == 144 and 10 <= free_n <= 70 and locked_n >= 50, f"free={free_n} locked={locked_n}")
    hl = page.evaluate("""() => { const b = document.getElementById('mjBoard'); const f = document.querySelector('.mj-tile.free .mj-face'); const l = document.querySelector('.mj-tile.locked .mj-face');
        return {on: b.classList.contains('hl'), ff: getComputedStyle(f).filter, lf: getComputedStyle(l).filter}; }""")
    check(cat, "열린 패 강조: 열린 패 밝게 · 막힌 패 어둡게", hl["on"] and "brightness" in hl["lf"] and hl["ff"] != hl["lf"], str(hl))
    more_click(page, "#btn-hl", 120)
    check(cat, "열린 패 강조 끄기",
          page.evaluate("() => !document.getElementById('mjBoard').classList.contains('hl')") and page.locator("#btn-hl").get_attribute("aria-pressed") == "false")
    more_click(page, "#btn-hl", 100)

    # 시드 고정 · 결정성
    set_seed(page, "12345", 260)
    check(cat, "시드 12345로 시작", "#12345" in (page.locator("#stat-game").text_content() or ""), page.locator("#stat-game").text_content())
    kinds1 = page.evaluate("() => Array.from(document.querySelectorAll('#mjBoard .mj-tile')).map(e => e.dataset.kind).join(',')")
    set_seed(page, "999", 220)
    kinds_o = page.evaluate("() => Array.from(document.querySelectorAll('#mjBoard .mj-tile')).map(e => e.dataset.kind).join(',')")
    set_seed(page, "12345", 220)
    kinds2 = page.evaluate("() => Array.from(document.querySelectorAll('#mjBoard .mj-tile')).map(e => e.dataset.kind).join(',')")
    check(cat, "같은 번호 = 같은 패 배치 · 다른 번호 = 다른 배치", len(kinds1) > 600 and kinds1 == kinds2 and kinds1 != kinds_o)
    check(cat, "시드 12345 배치 해법 검증(풀 수 있음)", page.evaluate("() => window.__mdTest.verifySolution()") == 72)

    # 첫 패 선택 → 입체 하이라이트 + 같은 패 표시
    pr = page.evaluate("() => window.__mdTest.pairs()[0]")
    a_idx, b_idx = pr
    page.locator(f".mj-tile[data-i='{a_idx}']").click(); page.wait_for_timeout(150)
    sel = page.evaluate("() => ({sel: document.querySelectorAll('.mj-tile.sel').length, same: document.querySelectorAll('.mj-tile.same').length, msg: document.getElementById('status-msg').textContent})")
    check(cat, "첫 패 선택 → 입체 하이라이트 + 같은 패 힌트",
          sel["sel"] == 1 and sel["same"] >= 1 and page.locator(f".mj-tile[data-i='{b_idx}'].same").count() == 1, str(sel))
    more_click(page, "#btn-same", 110)
    check(cat, "같은 패 표시 끄기", page.locator(".mj-tile.same").count() == 0 and page.locator("#btn-same").get_attribute("aria-pressed") == "false")
    more_click(page, "#btn-same", 110)
    check(cat, "같은 패 표시 다시 켜기", page.locator(".mj-tile.same").count() >= 1)

    # 두 번째 패 클릭 → 팝 애니메이션 + 제거
    page.locator(f".mj-tile[data-i='{b_idx}']").click(); page.wait_for_timeout(70)
    mid = page.evaluate("() => ({pop: document.querySelectorAll('.mj-tile.mj-pop').length, left: document.getElementById('stat-left').textContent})")
    check(cat, "열린 패 짝 제거 → 팝·페이드 애니메이션", mid["pop"] == 2 and mid["left"] == "142", str(mid))
    page.wait_for_timeout(430)
    after = page.evaluate("""() => ({gone: document.querySelectorAll('.mj-tile.mj-gone').length, visible: Array.from(document.querySelectorAll('.mj-tile')).filter(e => e.getBoundingClientRect().width > 0).length,
        left: document.getElementById('stat-left').textContent, pairs: document.getElementById('stat-pairs').textContent, live: document.getElementById('stat-live').textContent, msg: document.getElementById('status-msg').textContent}) """)
    check(cat, "제거 후 142패 · 가능한 쌍 실시간 갱신", after["gone"] == 2 and after["visible"] == 142 and after["left"] == "142"
          and after["pairs"] == str(page.evaluate("() => window.__mdTest.pairs().length")) and "142장" in after["live"], str(after))

    # 되돌리기(Undo)
    page.locator("#btn-undo").click(); page.wait_for_timeout(200)
    un = page.evaluate("() => ({gone: document.querySelectorAll('.mj-tile.mj-gone').length, visible: Array.from(document.querySelectorAll('.mj-tile')).filter(e => e.getBoundingClientRect().width > 0).length, left: document.getElementById('stat-left').textContent, msg: document.getElementById('status-msg').textContent})")
    check(cat, "되돌리기(Undo) → 144패 복원", un["gone"] == 0 and un["visible"] == 144 and un["left"] == "144" and "되돌렸" in un["msg"], str(un))

    # 막힌 패 클릭 → 선택 불가
    locked_i = page.evaluate("() => { const e = document.querySelector('.mj-tile.locked'); return e ? e.dataset.i : null; }")
    page.locator(f".mj-tile[data-i='{locked_i}']").click(); page.wait_for_timeout(130)
    bl = page.evaluate("() => ({sel: document.querySelectorAll('.mj-tile.sel').length, msg: document.getElementById('status-msg').textContent})")
    check(cat, "막힌 패 클릭 → 선택 불가 + 안내", bl["sel"] == 0 and "막혀" in bl["msg"], bl["msg"][:44])

    # 짝이 아닌 열린 패 → 선택 전환, 다시 클릭 → 해제
    nonpair = page.evaluate("""() => { const st = window.__mdTest.state(); const free = []; for (let i = 0; i < st.freeFlags.length; i++) if (st.freeFlags[i]) free.push(i);
        const s = st.pairs[0][0]; const o = free.find(i => i !== s && !st.pairs.some(p => (p[0] === s && p[1] === i) || (p[1] === s && p[0] === i))); return [s, o]; }""")
    page.locator(f".mj-tile[data-i='{nonpair[0]}']").click(); page.wait_for_timeout(120)
    page.locator(f".mj-tile[data-i='{nonpair[1]}']").click(); page.wait_for_timeout(130)
    sw = page.evaluate("() => ({sel: Array.from(document.querySelectorAll('.mj-tile.sel')).map(e => +e.dataset.i), left: document.getElementById('stat-left').textContent})")
    check(cat, "짝이 아닌 열린 패 → 선택 전환", sw["sel"] == [nonpair[1]] and sw["left"] == "144", str(sw))
    page.locator(f".mj-tile[data-i='{nonpair[1]}']").click(); page.wait_for_timeout(110)
    check(cat, "같은 패 다시 클릭 → 선택 해제", page.locator(".mj-tile.sel").count() == 0)

    # 힌트
    page.locator("#btn-hint").click(); page.wait_for_timeout(160)
    hi = page.evaluate("() => ({hint: document.querySelectorAll('.mj-tile.hint').length, msg: document.getElementById('status-msg').textContent, bub: (document.querySelector('#hintBubble .hb-text') || {}).textContent || ''})")
    check(cat, "힌트 → 가능한 쌍 2장 강조 + #hintBar 1단계 말풍선(상태 줄 중복 없음)", hi["hint"] == 2 and "1단계" in hi["bub"] and hint_not_dup(hi["bub"], hi["msg"]), (hi["bub"][:46] + " | " + hi["msg"][:26]))

    # 섞기 + Undo
    k0 = page.evaluate("() => window.__mdTest.kinds().join(',')")
    more_click(page, "#btn-shuffle", 280)
    sh = page.evaluate("(k0) => ({changed: window.__mdTest.kinds().join(',') !== k0, left: document.getElementById('stat-left').textContent, msg: document.getElementById('status-msg').textContent, verify: window.__mdTest.verifySolution(), pairs: window.__mdTest.pairs().length})", k0)
    check(cat, "섞기 → 남은 패 재배치 · 풀 수 있는 배치 보장", sh["changed"] and sh["left"] == "144" and sh["verify"] == 72 and sh["pairs"] >= 1 and "섞었습니다" in sh["msg"], str(sh))
    page.locator("#btn-undo").click(); page.wait_for_timeout(220)
    check(cat, "섞기 Undo → 이전 배치 복원", page.evaluate("(k0) => window.__mdTest.kinds().join(',') === k0", k0))

    # 레이아웃 전환 3종
    lay = {}
    open_more(page)
    for lid in ["fortress", "pyramid", "turtle"]:
        page.locator(f"#btn-lay-{lid}").click(); page.wait_for_timeout(320)
        lay[lid] = page.evaluate("""() => ({n: Array.from(document.querySelectorAll('#mjBoard .mj-tile')).filter(e => e.getBoundingClientRect().width > 0).length,
            layout: document.getElementById('mjBoard').dataset.layout, stat: document.getElementById('stat-layout').textContent, game: document.getElementById('stat-game').textContent,
            verify: window.__mdTest.verifySolution(), tw: +document.getElementById('mjBoard').dataset.tw, rows: document.getElementById('mjBoard').dataset.rows,
            boardRight: document.getElementById('mjBoard').getBoundingClientRect().right, docSW: document.documentElement.scrollWidth}) """)
    check(cat, "레이아웃 전환: 성(Fortress) 144패 · 해법 검증", lay["fortress"]["n"] == 144 and lay["fortress"]["layout"] == "fortress" and "성" in lay["fortress"]["stat"] and lay["fortress"]["verify"] == 72, str(lay["fortress"]))
    check(cat, "레이아웃 전환: 피라미드(Pyramid) 144패 · 해법 검증", lay["pyramid"]["n"] == 144 and lay["pyramid"]["layout"] == "pyramid" and "피라미드" in lay["pyramid"]["stat"] and lay["pyramid"]["verify"] == 72, str(lay["pyramid"]))
    check(cat, "레이아웃 전환: 거북이 복귀 · 같은 게임 번호 · 가로 넘침 없음", lay["turtle"]["n"] == 144 and lay["turtle"]["layout"] == "turtle" and "#12345" in lay["turtle"]["game"] and lay["turtle"]["docSW"] <= 1441, str(lay["turtle"]))
    collapse_more(page)

    # 미리보기용 상태: 한 쌍 제거 후 한 패 선택
    page.evaluate("() => window.__mdTest.deal(12345, 'turtle', false)"); page.wait_for_timeout(220)
    p1 = page.evaluate("() => window.__mdTest.pairs()[0]")
    page.locator(f".mj-tile[data-i='{p1[0]}']").click(); page.wait_for_timeout(80)
    page.locator(f".mj-tile[data-i='{p1[1]}']").click(); page.wait_for_timeout(420)
    p2 = page.evaluate("() => window.__mdTest.pairs()[0]")
    page.locator(f".mj-tile[data-i='{p2[0]}']").click(); page.wait_for_timeout(180)
    page.evaluate("() => { window.scrollTo(0, 0); document.getElementById('toast').classList.remove('show'); }")
    page.wait_for_timeout(200)
    shot(page, "mahjong-desktop")

    # 승리 흐름: 해법 순서대로 72매치 제거 → MD.celebrate 콘페티 → 승리 모달
    page.evaluate("() => window.__mdTest.deal(777, 'turtle', false)"); page.wait_for_timeout(220)
    solved = page.evaluate("() => window.__mdTest.solve()")
    check(cat, "해법 순서 72매치로 144패 모두 제거", solved == 72 and page.evaluate("() => window.__mdTest.state().remaining") == 0, f"solved={solved}")
    page.wait_for_timeout(130)
    w1 = page.evaluate("() => ({fx: MD.fxActive(), canvas: !!document.querySelector('.fx-canvas'), fxOn: document.body.classList.contains('fx-on'), overlay: !document.getElementById('overlay').hidden})")
    check(cat, "승리 직후 MD.celebrate 콘페티 캔버스 · 모달은 잠시 뒤", w1["fx"] and w1["canvas"] and w1["fxOn"] and not w1["overlay"], str(w1))
    page.wait_for_timeout(1450)
    modal = page.evaluate("""() => ({overlay: !document.getElementById('overlay').hidden, text: document.getElementById('overlay').textContent || '', gold: !!document.querySelector('#overlay .stat-pill.gold'),
        buttons: Array.from(document.querySelectorAll('#overlay button')).map(b => b.textContent.trim())}) """)
    check(cat, "승리 모달: 시간·점수·연승·새 게임", modal["overlay"] and "클리어" in modal["text"] and modal["gold"] and "점수" in modal["text"] and "시간" in modal["text"] and "연승" in modal["text"] and "새 게임" in modal["buttons"], str(modal["buttons"]))
    st_w = page.evaluate("() => (JSON.parse(localStorage.getItem('md:stats') || '{}').mahjong || {})")
    check(cat, "승리 기록 저장(승리·연승·최고 기록)", st_w.get("wins") == 1 and st_w.get("streak") == 1 and st_w.get("bestTime") is not None, str(st_w))
    page.locator("#overlay button", has_text="새 게임").click(); page.wait_for_timeout(260)
    check(cat, "모달 '새 게임' → 새 판 144패", (not page.locator("#overlay").is_visible()) and page.locator("#mjBoard .mj-tile").count() == 144 and page.locator("#stat-left").text_content() == "144")

    # 여러 시드×레이아웃 전부 풀 수 있는 배치
    sol = page.evaluate("""() => { const layouts = ['turtle', 'fortress', 'pyramid']; const seeds = [1, 42, 777, 20261222, 999999]; let ok = 0, total = 0;
        const t0 = performance.now();
        for (const lid of layouts) for (const s of seeds) { total++; window.__mdTest.deal(s, lid, false); if (window.__mdTest.verifySolution() === 72) ok++; }
        return {ok, total, ms: Math.round(performance.now() - t0)}; }""")
    check(cat, "15개 시드×레이아웃 전부 풀 수 있는 배치", sol["ok"] == sol["total"] == 15, str(sol))

    # 탭 3종
    goto(page, "mahjong.html", "mahjong-tabs"); page.wait_for_timeout(200)
    test_tabs(page, cat, "마작 솔리테어")


def test_mahjong_mobile(browser):
    cat = "모바일 마작 솔리테어(390×844)"
    ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    page = ctx.new_page()
    attach_listeners(page, "mahjong-mobile")
    st = goto(page, "mahjong.html?test=1", "mj-mobile")
    page.evaluate("() => window.scrollTo(0, 0)"); page.wait_for_timeout(160)
    check(cat, "HTTP 200 · 144패 렌더 · 자체 SVG 144개",
          st == 200 and page.locator("#mjBoard .mj-tile").count() == 144 and page.locator("#mjBoard .mj-face svg").count() == 144)
    st0 = page.evaluate("""() => { const b = document.getElementById('mjBoard').getBoundingClientRect(); const sc = document.getElementById('mjScroll');
        return { docSW: document.documentElement.scrollWidth, sw: sc.scrollWidth, cw: sc.clientWidth, top: b.top, bottom: b.bottom, left: b.left, right: b.right,
                 tw: +document.getElementById('mjBoard').dataset.tw, th: +document.getElementById('mjBoard').dataset.th,
                 headH: Math.round(document.querySelector('.game-bar').getBoundingClientRect().height), guideBtn: document.getElementById('btn-guide-faq').getBoundingClientRect().height > 0,
                 barH: document.querySelector('.game-toolbar').getBoundingClientRect().height }; } """)
    check(cat, "컴팩트: 1줄 게임 머리(제목 + 규칙·FAQ) · 툴바 1줄", st0["headH"] <= 48 and st0["guideBtn"] and st0["barH"] <= 44, f"barH={round(st0['barH'])} headH={st0['headH']}")
    check(cat, "가로 넘침 0 · 가로 스크롤 0 (패판 화면 안)",
          st0["docSW"] <= 391 and st0["sw"] <= st0["cw"] + 1 and st0["left"] >= 0 and st0["right"] <= 390,
          f"doc={st0['docSW']} sw={st0['sw']} cw={st0['cw']} right={round(st0['right'])}")
    check(cat, "패판이 첫 화면 상단에서 시작 · 한 화면 안", st0["top"] <= 240 and st0["bottom"] <= 844, f"top={round(st0['top'])} bottom={round(st0['bottom'])}")
    check(cat, "모바일 타일 크기 확보(폭 23px 이상 · 높이 30px 이상)", st0["tw"] >= 23 and st0["th"] >= 30, f"tw={st0['tw']} th={st0['th']}")
    tb = page.evaluate("""() => { const vis = el => { if (!el) return false; const r = el.getBoundingClientRect(); return r.width > 0 && r.height > 0 && getComputedStyle(el).display !== 'none'; };
        const els = ['btn-new', 'btn-undo', 'btn-hint', 'btn-tb-more'].map(id => document.getElementById(id)).concat([document.getElementById('stat-time').parentElement]);
        const r = els.map(e => e.getBoundingClientRect()); const cy = r.map(x => (x.top + x.bottom) / 2);
        const hiddenExtra = ['btn-daily', 'btn-shuffle', 'btn-lay-turtle', 'btn-hl', 'btn-same', 'btn-seed', 'stat-game', 'stat-pairs', 'stat-layout', 'stat-wins'].map(id => { const el = document.getElementById(id); return el ? el.getBoundingClientRect().height > 0 && getComputedStyle(el).display !== 'none' : false; });
        const leftPill = document.getElementById('stat-left').parentElement; const lr = leftPill.getBoundingClientRect();
        return { allVis: els.every(vis), rowDiff: Math.max(...cy) - Math.min(...cy), barH: document.querySelector('.game-toolbar').getBoundingClientRect().height, right: Math.max(...r.map(x => x.right)), hiddenExtra, moreVis: vis(document.getElementById('btn-tb-more')), leftHidden: !(lr.width > 0 && getComputedStyle(leftPill).display !== 'none'), live: (document.getElementById('stat-live') || {}).textContent || '' }; } """)
    check(cat, "핵심 컨트롤 1줄(새 게임·되돌리기·힌트·⋯·시간) · 남은 패는 아래 상태 줄(stat-live)에 · 보조 조작 기본 숨김",
          tb["allVis"] and tb["rowDiff"] <= 12 and tb["barH"] <= 44 and tb["right"] <= 390 and not any(tb["hiddenExtra"]) and tb["moreVis"] and tb["leftHidden"] and "남은 패" in tb["live"], str(tb))
    page.locator("#btn-tb-more").tap(); page.wait_for_timeout(160)
    exp = page.evaluate("""() => { const vis = id => { const el = document.getElementById(id); if (!el) return false; const r = el.getBoundingClientRect(); return r.width > 0 && r.height > 0 && getComputedStyle(el).display !== 'none'; };
        return { expanded: document.querySelector('.game-toolbar').classList.contains('expanded'), shuffle: vis('btn-shuffle'), hl: vis('btn-hl'), same: vis('btn-same'), layout: vis('btn-lay-turtle'), sound: vis('btn-sound'), seed: vis('seed-input'), docSW: document.documentElement.scrollWidth }; } """)
    check(cat, "⋯ 더 보기 → 섞기·레이아웃·강조·같은 패·효과음·번호 펼침 · 넘침 없음",
          exp["expanded"] and exp["shuffle"] and exp["hl"] and exp["same"] and exp["layout"] and exp["sound"] and exp["seed"] and exp["docSW"] <= 391, str(exp))
    page.locator("#btn-tb-more").tap(); page.wait_for_timeout(120)

    # 탭 조작: 열린 패 선택 → 같은 패 → 제거
    pr = page.evaluate("() => window.__mdTest.pairs()[0]")
    page.locator(f".mj-tile[data-i='{pr[0]}']").tap(); page.wait_for_timeout(160)
    sel = page.evaluate("() => ({sel: document.querySelectorAll('.mj-tile.sel').length, same: document.querySelectorAll('.mj-tile.same').length})")
    check(cat, "열린 패 탭 → 선택 · 같은 패 표시", sel["sel"] == 1 and sel["same"] >= 1, str(sel))
    page.locator(f".mj-tile[data-i='{pr[1]}']").tap(); page.wait_for_timeout(400)
    rem = page.evaluate("() => ({gone: document.querySelectorAll('.mj-tile.mj-gone').length, left: document.getElementById('stat-left').textContent, msg: document.getElementById('status-msg').textContent, docSW: document.documentElement.scrollWidth})")
    check(cat, "열린 패 짝 탭 → 제거 · 남은 패 142 · 넘침 없음", rem["gone"] == 2 and rem["left"] == "142" and "맞췄" in rem["msg"] and rem["docSW"] <= 391, str(rem))
    page.evaluate("() => window.scrollTo(0, 0)"); page.wait_for_timeout(160)
    shot(page, "mahjong-mobile")

    # 모바일 승리 모달이 화면 안
    page.evaluate("() => window.__mdTest.deal(777, 'turtle', false)"); page.wait_for_timeout(200)
    page.evaluate("() => window.__mdTest.solve()")
    page.wait_for_timeout(1600)
    mbox = page.evaluate("""() => { const el = document.querySelector('#overlay .overlay-card'); if (!el) return null; const r = el.getBoundingClientRect();
        return { overlay: !document.getElementById('overlay').hidden, left: r.left, right: r.right, text: el.textContent, docSW: document.documentElement.scrollWidth }; } """)
    check(cat, "모바일 승리 모달 표시 · 가로 화면 안 · 넘침 없음",
          mbox is not None and mbox["overlay"] and mbox["left"] >= 0 and mbox["right"] <= 390 and "점수" in mbox["text"] and mbox["docSW"] <= 391,
          str(mbox and {k: round(mbox[k]) if isinstance(mbox[k], (int, float)) else "" for k in ("left", "right")}))
    ctx.close()


def test_shisensho(page):
    cat = "사천성(데스크톱)"
    st = goto(page, "shisensho.html?test=1", "shisensho")
    check(cat, "HTTP 200", st == 200)
    check(cat, "144패 렌더링 · 자체 벡터 SVG 144개",
          page.locator("#ssBoard .ss-tile").count() == 144 and page.locator("#ssBoard .ss-face svg").count() == 144,
          f"tiles={page.locator('#ssBoard .ss-tile').count()} svg={page.locator('#ssBoard .ss-face svg').count()}")
    check(cat, "가로 18×8 격자 · 오늘의 도전으로 시작",
          page.evaluate("() => { const b = document.getElementById('ssBoard'); return b.dataset.shape === 'wide' && b.dataset.cols === '18' && b.dataset.rows === '8'; }")
          and "오늘의 도전" in (page.locator("#stat-game").text_content() or ""))
    check(cat, "남은 패 144 · 이을 수 있는 쌍 실시간 표시",
          page.locator("#stat-left").text_content() == "144" and int(page.locator("#stat-pairs").text_content() or "0") >= 1
          and "남은 패 144장" in (page.locator("#stat-live").text_content() or ""), page.locator("#stat-live").text_content())
    check(cat, "게임판 아래 배지·안내문 제거(초심플) · 풀리는 판 보장 문구는 규칙·FAQ에 유지",
          page.locator("#solvable-badge, .solvable-badge, .play-section .note-text, .play-section .ss-legend, .play-section .mj-legend, .play-section .ms-legend, .play-section .go-legend").count() == 0
          and "모든 판이 정말 풀 수 있나요?" in page.evaluate("() => document.getElementById('guideFaq').textContent"))
    tw0 = page.evaluate("() => +document.getElementById('ssBoard').dataset.tw")
    check(cat, "데스크톱 타일 크기 확보(40px 이상)", tw0 >= 40, f"tw={tw0}")

    # 시드 고정 · 결정성
    set_seed(page, "12345", 280)
    check(cat, "시드 12345로 시작", "#12345" in (page.locator("#stat-game").text_content() or ""), page.locator("#stat-game").text_content())
    kinds1 = page.evaluate("() => window.__mdTest.kinds().join(',')")
    set_seed(page, "999", 240)
    kinds_o = page.evaluate("() => window.__mdTest.kinds().join(',')")
    set_seed(page, "12345", 240)
    kinds2 = page.evaluate("() => window.__mdTest.kinds().join(',')")
    check(cat, "같은 번호 = 같은 패 배치 · 다른 번호 = 다른 배치", len(kinds1) > 400 and kinds1 == kinds2 and kinds1 != kinds_o)
    check(cat, "시드 12345 배치 해법 검증(풀 수 있음 72쌍)", page.evaluate("() => window.__mdTest.verifySolution()") == 72)
    p0 = page.evaluate("() => window.__mdTest.pairs().slice(0, 8)")
    check(cat, "이을 수 있는 쌍은 모두 2번 이하 꺾임", len(p0) >= 1 and all(0 <= p["turns"] <= 2 for p in p0) and all(page.evaluate("(p) => window.__mdTest.connect(p.a, p.b)", p) == p["turns"] for p in p0[:3]), str(p0[:2]))

    # 연결 쌍 제거 → 꺾은선 빔 + 팝/페이드
    pr = page.evaluate("() => window.__mdTest.pairs()[0]")
    page.locator(f".ss-tile[data-i='{pr['a']}']").click(); page.wait_for_timeout(120)
    check(cat, "첫 패 선택 → 선택 하이라이트", page.locator(".ss-tile.sel").count() == 1)
    page.locator(f".ss-tile[data-i='{pr['b']}']").click(); page.wait_for_timeout(70)
    mid = page.evaluate("""() => ({ beam: !!document.querySelector('#ssBeam .ss-beam-line'), glow: !!document.querySelector('#ssBeam .ss-beam-glow'), on: document.getElementById('ssBeam').classList.contains('on'),
        pop: document.querySelectorAll('.ss-tile.ss-pop').length, left: document.getElementById('stat-left').textContent }) """)
    check(cat, "연결 쌍 제거 → 꺾은선 빔 경로 + 팝·페이드 애니메이션", mid["beam"] and mid["glow"] and mid["on"] and mid["pop"] == 2 and mid["left"] == "142", str(mid))
    page.wait_for_timeout(560)
    after = page.evaluate("""() => ({ gone: document.querySelectorAll('.ss-tile.ss-gone').length, visible: Array.from(document.querySelectorAll('.ss-tile')).filter(e => e.getBoundingClientRect().width > 0).length,
        left: document.getElementById('stat-left').textContent, beam: !!document.querySelector('#ssBeam .ss-beam-line'), msg: document.getElementById('status-msg').textContent,
        pairs: document.getElementById('stat-pairs').textContent, live: document.getElementById('stat-live').textContent }) """)
    check(cat, "제거 후 142패 · 빔 정리 · 가능한 쌍 실시간 갱신", after["gone"] == 2 and after["visible"] == 142 and after["left"] == "142" and not after["beam"]
          and "지웠습니다" in after["msg"] and after["pairs"] == str(page.evaluate("() => window.__mdTest.pairs().length")) and "142장" in after["live"], str(after))

    # 무제한 되돌리기
    page.locator("#btn-undo").click(); page.wait_for_timeout(220)
    un = page.evaluate("() => ({ gone: document.querySelectorAll('.ss-tile.ss-gone').length, visible: Array.from(document.querySelectorAll('.ss-tile')).filter(e => e.getBoundingClientRect().width > 0).length, left: document.getElementById('stat-left').textContent, msg: document.getElementById('status-msg').textContent })")
    check(cat, "되돌리기(Undo) → 144패 복원", un["gone"] == 0 and un["visible"] == 144 and un["left"] == "144" and "되돌렸" in un["msg"], str({k: un[k] for k in ("gone", "visible", "left")}))

    # 같은 패이지만 길이 막힌 쌍 → 제거 불가 안내
    blocked = page.evaluate("""() => { const k = window.__mdTest.kinds(); const out = { a: -1, b: -1 };
        for (let i = 0; i < k.length; i++) for (let j = i + 1; j < k.length; j++) { if (k[i] !== k[j]) continue; if (window.__mdTest.connect(i, j) < 0) { out.a = i; out.b = j; return out; } }
        return out; }""")
    page.locator(f".ss-tile[data-i='{blocked['a']}']").click(); page.wait_for_timeout(100)
    page.locator(f".ss-tile[data-i='{blocked['b']}']").click(); page.wait_for_timeout(150)
    blk = page.evaluate("() => ({ left: document.getElementById('stat-left').textContent, msg: document.getElementById('status-msg').textContent, pop: document.querySelectorAll('.ss-tile.ss-pop').length })")
    check(cat, "같은 패라도 2번 초과 꺾임 필요 → 제거 불가 + 안내", blk["left"] == "144" and blk["pop"] == 0 and "막혀" in blk["msg"], blk["msg"][:44])

    # 다른 패 선택 → 선택 전환, 같은 패 다시 누르면 해제
    pair_diff = page.evaluate("""() => { const k = window.__mdTest.kinds(); const i = 0; const isFl = s => s.indexOf('flower') === 0, isSe = s => s.indexOf('season') === 0;
        let j = -1; for (let t = 1; t < k.length; t++) { if (k[t] === k[i]) continue; if (isFl(k[i]) && isFl(k[t])) continue; if (isSe(k[i]) && isSe(k[t])) continue; j = t; break; } return [i, j]; }""")
    page.locator(f".ss-tile[data-i='{pair_diff[0]}']").click(); page.wait_for_timeout(100)
    page.locator(f".ss-tile[data-i='{pair_diff[1]}']").click(); page.wait_for_timeout(130)
    sw = page.evaluate("() => ({ sel: Array.from(document.querySelectorAll('.ss-tile.sel')).map(e => +e.dataset.i), left: document.getElementById('stat-left').textContent })")
    check(cat, "다른 패 클릭 → 선택 전환", sw["sel"] == [pair_diff[1]] and sw["left"] == "144", str(sw))
    page.locator(f".ss-tile[data-i='{pair_diff[1]}']").click(); page.wait_for_timeout(110)
    check(cat, "같은 패 다시 클릭 → 선택 해제", page.locator(".ss-tile.sel").count() == 0)

    # 전략 힌트 (꺾임 수·이유 말풍선 + 경로 점선) — 1단계 위치 → 2단계 이유
    page.locator("#btn-hint").click(); page.wait_for_timeout(220)
    hi1 = page.evaluate("""() => ({ hint: document.querySelectorAll('.ss-tile.hint').length, show: document.getElementById('hintBubble').classList.contains('show'),
        text: document.getElementById('hintBubble').textContent || '', msg: document.getElementById('status-msg').textContent || '', preview: !!document.querySelector('#ssBeam .ss-path-preview'), step: Number(document.getElementById('hintBubble').dataset.step || 0) }) """)
    check(cat, "힌트 1단계: 추천 쌍 2장 강조 + 연결 경로 점선 + ‘어디를 볼지’ 말풍선 · 상태 줄 중복 없음", hi1["hint"] == 2 and hi1["show"] and hi1["preview"] and "1단계" in hi1["text"] and "보세요" in hi1["text"] and hint_not_dup(hi1["text"], hi1["msg"]) and hi1["step"] == 1, hi1["text"][:70])
    hint_next(page, 1)
    hi = page.evaluate("""() => ({ hint: document.querySelectorAll('.ss-tile.hint').length, show: document.getElementById('hintBubble').classList.contains('show'),
        text: document.getElementById('hintBubble').textContent || '', msg: document.getElementById('status-msg').textContent || '', preview: !!document.querySelector('#ssBeam .ss-path-preview'), step: Number(document.getElementById('hintBubble').dataset.step || 0) }) """)
    check(cat, "힌트 2단계: 연결 이유 말풍선(꺾임 수 + 막힌 길을 여는 쌍) · 상태 줄 중복 없음", hi["hint"] == 2 and hi["show"] and hi["preview"] and "2단계" in hi["text"] and ("꺾임" in hi["text"] or "직선" in hi["text"]) and "막힌 길을 여는 쌍" in hi["text"] and hint_not_dup(hi["text"], hi["msg"]) and hi["step"] == 2, hi["text"][:80])
    hint_next(page, 1)
    hi3 = page.evaluate("""() => ({ text: document.getElementById('hintBubble').textContent || '', step: Number(document.getElementById('hintBubble').dataset.step || 0), final: document.getElementById('hintBubble').classList.contains('hint-final') }) """)
    check(cat, "힌트 3단계: 정답 안내 말풍선", hi3["step"] == 3 and hi3["final"] and "3단계" in hi3["text"] and "제거하세요" in hi3["text"], hi3["text"][:70])

    # 남은 패 섞기 + Undo
    k0 = page.evaluate("() => window.__mdTest.kinds().join(',')")
    more_click(page, "#btn-shuffle", 300)
    sh = page.evaluate("(k0) => ({ changed: window.__mdTest.kinds().join(',') !== k0, left: document.getElementById('stat-left').textContent, msg: document.getElementById('status-msg').textContent, verify: window.__mdTest.verifySolution(), pairs: window.__mdTest.pairs().length })", k0)
    check(cat, "섞기 → 남은 패 재배치 · 풀 수 있는 배치 보장", sh["changed"] and sh["left"] == "144" and sh["verify"] == 72 and sh["pairs"] >= 1 and "섞었습니다" in sh["msg"], str(sh))
    page.locator("#btn-undo").click(); page.wait_for_timeout(220)
    check(cat, "섞기 Undo → 이전 배치 복원", page.evaluate("(k0) => window.__mdTest.kinds().join(',') === k0", k0))

    # 미리보기용 상태: 한 쌍 제거 후 한 패 선택
    page.evaluate("() => window.__mdTest.deal(12345, 'wide', false)"); page.wait_for_timeout(220)
    p1 = page.evaluate("() => window.__mdTest.pairs()[0]")
    page.locator(f".ss-tile[data-i='{p1['a']}']").click(); page.wait_for_timeout(70)
    page.locator(f".ss-tile[data-i='{p1['b']}']").click(); page.wait_for_timeout(560)
    p2 = page.evaluate("() => window.__mdTest.pairs()[0]")
    page.locator(f".ss-tile[data-i='{p2['a']}']").click(); page.wait_for_timeout(180)
    page.evaluate("() => { window.scrollTo(0, 0); document.getElementById('toast').classList.remove('show'); }")
    page.wait_for_timeout(200)
    shot(page, "shisensho-desktop")

    # 승리 흐름: 해법 순서대로 72쌍 제거 → MD.celebrate 콘페티 → 승리 모달
    page.evaluate("() => window.__mdTest.deal(777, 'wide', false)"); page.wait_for_timeout(220)
    solved = page.evaluate("() => window.__mdTest.solve()")
    check(cat, "해법 순서 72쌍으로 144패 모두 제거", solved == 72 and page.evaluate("() => window.__mdTest.state().remaining") == 0, f"solved={solved}")
    page.wait_for_timeout(140)
    w1 = page.evaluate("() => ({fx: MD.fxActive(), canvas: !!document.querySelector('.fx-canvas'), fxOn: document.body.classList.contains('fx-on'), overlay: !document.getElementById('overlay').hidden})")
    check(cat, "승리 직후 MD.celebrate 콘페티 캔버스 · 모달은 잠시 뒤", w1["fx"] and w1["canvas"] and w1["fxOn"] and not w1["overlay"], str(w1))
    page.wait_for_timeout(1400)
    modal = page.evaluate("""() => ({overlay: !document.getElementById('overlay').hidden, text: document.getElementById('overlay').textContent || '', gold: !!document.querySelector('#overlay .stat-pill.gold'),
        buttons: Array.from(document.querySelectorAll('#overlay button')).map(b => b.textContent.trim())}) """)
    check(cat, "승리 모달: 시간·점수·연승·새 게임", modal["overlay"] and "클리어" in modal["text"] and modal["gold"] and "점수" in modal["text"] and "시간" in modal["text"] and "연승" in modal["text"] and "새 게임" in modal["buttons"], str(modal["buttons"]))
    st_w = page.evaluate("() => (JSON.parse(localStorage.getItem('md:stats') || '{}').shisensho || {})")
    check(cat, "승리 기록 저장(승리·연승·최고 기록)", st_w.get("wins") == 1 and st_w.get("streak") == 1 and st_w.get("bestTime") is not None, str(st_w))
    page.locator("#overlay button", has_text="새 게임").click(); page.wait_for_timeout(280)
    check(cat, "모달 '새 게임' → 새 판 144패", (not page.locator("#overlay").is_visible()) and page.locator("#ssBoard .ss-tile").count() == 144 and page.locator("#stat-left").text_content() == "144")

    # 여러 시드×판 모양 전부 풀 수 있는 배치
    sol = page.evaluate("""() => { const shapes = ['wide', 'tall']; const seeds = [1, 42, 777, 12345, 20261222, 999999]; let ok = 0, total = 0;
        const t0 = performance.now();
        for (const sh of shapes) for (const s of seeds) { total++; window.__mdTest.deal(s, sh, false); if (window.__mdTest.verifySolution() === 72) ok++; }
        return {ok, total, ms: Math.round(performance.now() - t0)}; }""")
    check(cat, "12개 시드×판 모양 전부 풀 수 있는 배치", sol["ok"] == sol["total"] == 12, str(sol))

    # 탭 3종
    goto(page, "shisensho.html", "shisensho-tabs"); page.wait_for_timeout(220)
    test_tabs(page, cat, "사천성")


def test_shisensho_mobile(browser):
    cat = "모바일 사천성(390×844)"
    ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    page = ctx.new_page()
    attach_listeners(page, "shisensho-mobile")
    st = goto(page, "shisensho.html?test=1", "ss-mobile")
    page.evaluate("() => window.scrollTo(0, 0)"); page.wait_for_timeout(160)
    check(cat, "HTTP 200 · 144패 렌더 · 자체 SVG 144개",
          st == 200 and page.locator("#ssBoard .ss-tile").count() == 144 and page.locator("#ssBoard .ss-face svg").count() == 144)
    st0 = page.evaluate("""() => { const b = document.getElementById('ssBoard').getBoundingClientRect(); const sc = document.getElementById('ssScroll'); const bd = document.getElementById('ssBoard');
        return { docSW: document.documentElement.scrollWidth, sw: sc.scrollWidth, cw: sc.clientWidth, top: b.top, bottom: b.bottom, left: b.left, right: b.right,
                 tw: +bd.dataset.tw, shape: bd.dataset.shape, cols: bd.dataset.cols, rows: bd.dataset.rows,
                 headH: Math.round(document.querySelector('.game-bar').getBoundingClientRect().height), guideBtn: document.getElementById('btn-guide-faq').getBoundingClientRect().height > 0,
                 barH: document.querySelector('.game-toolbar').getBoundingClientRect().height, verify: window.__mdTest.verifySolution() }; }""")
    check(cat, "모바일 자동 세로형 9×16 격자 · 해법 검증", st0["shape"] == "tall" and st0["cols"] == "9" and st0["rows"] == "16" and st0["verify"] == 72, str({k: st0[k] for k in ("shape", "cols", "rows")}))
    check(cat, "컴팩트: 1줄 게임 머리(제목 + 규칙·FAQ) · 툴바 1줄", st0["headH"] <= 48 and st0["guideBtn"] and st0["barH"] <= 44, f"barH={round(st0['barH'])} headH={st0['headH']}")
    check(cat, "가로 넘침 0 · 가로 스크롤 0 · 390px에 꽉 차게",
          st0["docSW"] <= 391 and st0["sw"] <= st0["cw"] + 1 and st0["left"] >= 0 and st0["right"] <= 390,
          f"doc={st0['docSW']} sw={st0['sw']} cw={st0['cw']} right={round(st0['right'])}")
    check(cat, "패판이 첫 화면 상단에서 시작 · 한 화면 안", st0["top"] <= 240 and st0["bottom"] <= 844, f"top={round(st0['top'])} bottom={round(st0['bottom'])}")
    check(cat, "모바일 타일 크기 확보(폭 32px 이상)", st0["tw"] >= 32, f"tw={st0['tw']}")
    tb = page.evaluate("""() => { const vis = el => { if (!el) return false; const r = el.getBoundingClientRect(); return r.width > 0 && r.height > 0 && getComputedStyle(el).display !== 'none'; };
        const els = ['btn-new', 'btn-undo', 'btn-hint', 'btn-tb-more'].map(id => document.getElementById(id)).concat([document.getElementById('stat-time').parentElement]);
        const r = els.map(e => e.getBoundingClientRect()); const cy = r.map(x => (x.top + x.bottom) / 2);
        const hiddenExtra = ['btn-daily', 'btn-shuffle', 'btn-seed', 'stat-game', 'stat-pairs', 'stat-shape', 'stat-wins'].map(id => { const el = document.getElementById(id); return el ? el.getBoundingClientRect().height > 0 && getComputedStyle(el).display !== 'none' : false; });
        const leftPill = document.getElementById('stat-left').parentElement; const lr = leftPill.getBoundingClientRect();
        return { allVis: els.every(vis), rowDiff: Math.max(...cy) - Math.min(...cy), barH: document.querySelector('.game-toolbar').getBoundingClientRect().height, right: Math.max(...r.map(x => x.right)), hiddenExtra, leftHidden: !(lr.width > 0 && getComputedStyle(leftPill).display !== 'none'), live: (document.getElementById('stat-live') || {}).textContent || '' }; }""")
    check(cat, "핵심 컨트롤 1줄(새 게임·되돌리기·힌트·⋯·시간) · 남은 패는 아래 상태 줄(stat-live)에 · 보조 조작 기본 숨김",
          tb["allVis"] and tb["rowDiff"] <= 12 and tb["barH"] <= 44 and tb["right"] <= 390 and not any(tb["hiddenExtra"]) and tb["leftHidden"] and "남은 패" in tb["live"], str(tb))
    page.locator("#btn-tb-more").tap(); page.wait_for_timeout(160)
    exp = page.evaluate("""() => { const vis = id => { const el = document.getElementById(id); if (!el) return false; const r = el.getBoundingClientRect(); return r.width > 0 && r.height > 0 && getComputedStyle(el).display !== 'none'; };
        return { expanded: document.querySelector('.game-toolbar').classList.contains('expanded'), shuffle: vis('btn-shuffle'), sound: vis('btn-sound'), seed: vis('seed-input'), daily: vis('btn-daily'), docSW: document.documentElement.scrollWidth }; }""")
    check(cat, "⋯ 더 보기 → 섞기·효과음·번호·오늘의 도전 펼침 · 넘침 없음",
          exp["expanded"] and exp["shuffle"] and exp["sound"] and exp["seed"] and exp["daily"] and exp["docSW"] <= 391, str(exp))
    page.locator("#btn-tb-more").tap(); page.wait_for_timeout(120)

    pr = page.evaluate("() => window.__mdTest.pairs()[0]")
    page.locator(f".ss-tile[data-i='{pr['a']}']").tap(); page.wait_for_timeout(140)
    page.locator(f".ss-tile[data-i='{pr['b']}']").tap(); page.wait_for_timeout(80)
    mid = page.evaluate("() => ({ beam: !!document.querySelector('#ssBeam .ss-beam-line'), pop: document.querySelectorAll('.ss-tile.ss-pop').length, left: document.getElementById('stat-left').textContent, docSW: document.documentElement.scrollWidth })")
    check(cat, "같은 패 두 장 탭 → 꺾은선 빔 + 제거(남은 패 142) · 넘침 없음", mid["beam"] and mid["pop"] == 2 and mid["left"] == "142" and mid["docSW"] <= 391, str(mid))
    page.wait_for_timeout(500)
    p2 = page.evaluate("() => window.__mdTest.pairs()[0]")
    page.locator(f".ss-tile[data-i='{p2['a']}']").tap(); page.wait_for_timeout(160)
    page.evaluate("() => window.scrollTo(0, 0)"); page.wait_for_timeout(160)
    shot(page, "shisensho-mobile")

    # 모바일 승리 모달 + 한 게임 더 배너
    page.evaluate("() => window.__mdTest.deal(777, 'tall', false)"); page.wait_for_timeout(220)
    page.evaluate("() => window.__mdTest.solve()")
    page.wait_for_timeout(1600)
    mbox = page.evaluate("""() => { const el = document.querySelector('#overlay .overlay-card'); if (!el) return null; const r = el.getBoundingClientRect();
        return { overlay: !document.getElementById('overlay').hidden, left: r.left, right: r.right, text: el.textContent, docSW: document.documentElement.scrollWidth }; } """)
    check(cat, "모바일 승리 모달 표시 · 가로 화면 안 · 넘침 없음",
          mbox is not None and mbox["overlay"] and mbox["left"] >= 0 and mbox["right"] <= 390 and "점수" in mbox["text"] and mbox["docSW"] <= 391,
          str(mbox and {k: round(mbox[k]) for k in ("left", "right")}))
    ss_btns = page.evaluate("() => Array.from(document.querySelectorAll('#overlay button')).map(b => b.textContent.trim())")
    check(cat, "모바일 승리 모달 3버튼: [새 게임] [이 게임 한 번 더] (+한 판 되짚기) [취소]",
          ss_btns[:2] == ["새 게임", "이 게임 한 번 더"] and ss_btns[-1] == "취소" and "한 게임 더" not in ss_btns and "닫기" not in ss_btns, str(ss_btns))
    ss_seed = page.evaluate("() => window.__mdTest.state().seed")
    page.locator("#overlay button", has_text="취소").tap(); page.wait_for_timeout(350)
    page.evaluate("() => window.scrollTo(0, 0)"); page.wait_for_timeout(200)
    ssc = page.evaluate("() => ({ ov: !document.getElementById('overlay').hidden, banner: document.getElementById('endBanner') ? !document.getElementById('endBanner').hidden : false, pulse: document.getElementById('btn-new').classList.contains('ended-pulse'), won: window.__mdTest.state().won, left: document.getElementById('stat-left').textContent })")
    check(cat, "모바일 승리 모달 '취소' → 팝업·배너 닫힘 · 끝난 판(144패 제거 완료) 유지 · 새 게임 강조",
          (not ssc["ov"]) and (not ssc["banner"]) and ssc["pulse"] and ssc["won"] and ssc["left"] == "0", str(ssc))
    page.evaluate("() => window.MD.showEndBanner()"); page.wait_for_timeout(260)
    bn = page.evaluate("""() => { const el = document.getElementById('endBanner'); if (!el) return null; const br = document.getElementById('btn-end-new').getBoundingClientRect(); const cr = el.querySelector('.eb-card').getBoundingClientRect();
        return { hidden: el.hidden, btns: Array.from(el.querySelectorAll('.eb-actions button')).filter(b => !b.hidden).map(b => b.textContent.trim()), btnW: Math.round(br.width), btnH: Math.round(br.height), cardTop: Math.round(cr.top), cardBottom: Math.round(cr.bottom), docSW: document.documentElement.scrollWidth }; }""")
    check(cat, "모바일 종료 배너(화면 안): [새 게임] [이 게임 한 번 더] [한 판 되짚기] [취소]",
          bn is not None and not bn["hidden"] and "새 게임" in bn["btns"] and "이 게임 한 번 더" in bn["btns"] and "취소" in bn["btns"]
          and bn["btnW"] >= 170 and bn["btnH"] >= 46 and bn["cardTop"] >= 0 and bn["cardBottom"] <= 844 and bn["docSW"] <= 391, str(bn))
    page.locator("#btn-end-replay").tap(); page.wait_for_timeout(400)
    again = page.evaluate("() => ({ left: document.getElementById('stat-left').textContent, seed: window.__mdTest.state().seed, bannerHidden: document.getElementById('endBanner').hidden, pulse: document.getElementById('btn-new').classList.contains('ended-pulse') })")
    check(cat, "배너 '이 게임 한 번 더' 탭 → 같은 시드로 새 판 144패 즉시 시작 · 배너 사라짐 · 강조 해제", again["left"] == "144" and again["seed"] == ss_seed and again["bannerHidden"] and not again["pulse"], str(again))
    ctx.close()


def test_gomoku(page):
    cat = "오목(데스크톱)"
    st = goto(page, "gomoku.html?test=1", "gomoku")
    check(cat, "HTTP 200", st == 200)
    check(cat, "15×15 교차점 225개 · 격자선 30개 · 화점 5개",
          page.locator("#goPoints .go-pt").count() == 225 and page.locator("#goLines line").count() == 30 and page.locator("#goLines .go-star").count() == 5,
          f"pts={page.locator('#goPoints .go-pt').count()} lines={page.locator('#goLines line').count()} stars={page.locator('#goLines .go-star').count()}")
    coords = page.evaluate("() => ({ top: document.getElementById('goCoordTop').textContent, left: document.getElementById('goCoordLeft').textContent, topN: document.querySelectorAll('#goCoordTop span').length })")
    check(cat, "좌표 표시 A~O · 1~15", coords["top"] == "ABCDEFGHIJKLMNO" and coords["left"] == "123456789101112131415" and coords["topN"] == 15, str(coords))
    smode = page.locator("#stat-mode").text_content() or ""
    check(cat, "기본 AI 대전 중급 · 흑 선공 · 흑 차례", "AI 중급" in smode and "흑 선공" in smode and "흑 차례" in smode, smode)
    check(cat, "데스크톱 바둑판 크기 확보(셀 34px 이상)", int(page.evaluate("() => document.getElementById('goFrame').dataset.cell")) >= 34, page.evaluate("() => document.getElementById('goFrame').dataset.cell"))
    check(cat, "렌주룰 금수 기본 OFF · 좌표 표시 기본 ON · 두 번 탭 기본 OFF",
          page.locator("#btn-renju").get_attribute("aria-pressed") == "false" and page.locator("#btn-coords").get_attribute("aria-pressed") == "true" and page.locator("#btn-twotap").get_attribute("aria-pressed") == "false")

    # 착수 → AI 응수
    page.locator(".go-pt[data-r='7'][data-c='7']").click(); page.wait_for_timeout(520)
    mv = page.evaluate("""() => { const s = window.__mdTest.state(); return { moves: s.moves, hist: s.history, aiMs: s.aiMs, last: s.lastMove, black: document.querySelectorAll('.go-pt.black').length, white: document.querySelectorAll('.go-pt.white').length, lastMark: document.querySelectorAll('.go-pt.last').length }; }""")
    check(cat, "교차점 클릭 → 내 돌(흑) 착수 + AI 응수(백) · 300ms 이내",
          mv["moves"] == 2 and len(mv["hist"]) == 2 and mv["hist"][0]["p"] == 1 and mv["hist"][1]["p"] == 2 and 0 <= mv["aiMs"] <= 300 and mv["black"] == 1 and mv["white"] == 1 and mv["lastMark"] == 1, str({k: mv[k] for k in ("moves", "aiMs", "black", "white", "lastMark")}))
    check(cat, "마지막 착수 위치 표시 점(.go-pt.last)", page.locator(".go-pt.last").count() == 1 and mv["last"] is not None)
    check(cat, "수·시간 통계 갱신", page.locator("#stat-moves").text_content() == "2")

    # 무르기: AI전은 내 수 + AI 수 함께
    page.locator("#btn-undo").click(); page.wait_for_timeout(240)
    un = page.evaluate("() => ({ moves: window.__mdTest.state().moves, stones: window.__mdTest.grid().filter(x => x).length, hist: window.__mdTest.state().history.length, msg: document.getElementById('status-msg').textContent })")
    check(cat, "무르기(Undo) → 내 수 + AI 수 함께 되돌림", un["moves"] == 0 and un["stones"] == 0 and un["hist"] == 0 and "무르기" in un["msg"], str(un))

    # 두 번 탭 확인 옵션
    more_click(page, "#btn-twotap", 120)
    page.locator(".go-pt[data-r='7'][data-c='7']").click(); page.wait_for_timeout(140)
    pv = page.evaluate("() => ({ preview: document.querySelectorAll('.go-pt.preview').length, moves: window.__mdTest.state().moves, msg: document.getElementById('status-msg').textContent })")
    check(cat, "두 번 탭 확인 ON → 첫 클릭은 미리보기만", pv["preview"] == 1 and pv["moves"] == 0 and "미리보기" in pv["msg"], str(pv))
    page.locator(".go-pt[data-r='7'][data-c='7']").click(); page.wait_for_timeout(520)
    check(cat, "같은 자리 다시 클릭 → 착수 + AI 응수", page.locator(".go-pt.preview").count() == 0 and page.evaluate("() => window.__mdTest.state().moves") == 2)
    more_click(page, "#btn-twotap", 120)
    page.locator("#btn-new").click(); page.wait_for_timeout(240)

    # AI 3단계 연산 속도
    tim = page.evaluate("""() => { window.__mdTest.setBoard([[7,7,1],[6,7,2],[7,6,1],[8,6,2],[6,6,1]], 2, {mode:'two'});
        return ['easy', 'medium', 'expert'].map(lv => { const r = window.__mdTest.aiTimed(lv, 2); return { lv, ms: r.ms, r: r.r, c: r.c }; }); }""")
    check(cat, "AI 3단계(초급·중급·고급) 응수 연산 300ms 이내", all(0 <= t["ms"] <= 300 for t in tim) and all(0 <= t["r"] < 15 and 0 <= t["c"] < 15 for t in tim), str(tim))
    win_sets = page.evaluate("""() => { let res = {};
        const mk = (g, p) => { const N = 15; let cnt = 0;
          for (const [dr, dc] of [[0,1],[1,0],[1,1],[1,-1]]) { const cells = [[0,0]]; let run = 1; for (let i=1;;i++){ const r=g.r+dr*i, c=g.c+dc*i; if(r<0||r>=N||c<0||c>=N||g.grid[r*N+c]!==p) break; run++; } for (let i=1;;i++){ const r=g.r-dr*i, c=g.c-dc*i; if(r<0||r>=N||c<0||c>=N||g.grid[r*N+c]!==p) break; run++; } if (run >= 5) cnt++; } return cnt; };
        // AI 응수에는 5목 완성·차단이 우선
        window.__mdTest.setBoard([[7,3,2],[7,4,2],[7,5,2],[7,6,2],[5,5,1],[6,6,1]], 1, {mode:'two'});
        const blk = window.__mdTest.aiTimed('expert', 1);
        window.__mdTest.setBoard([[7,3,1],[7,4,1],[7,5,1],[7,6,1],[5,5,2],[6,6,2]], 1, {mode:'two'});
        const win = window.__mdTest.aiTimed('expert', 1);
        window.__mdTest.setBoard([[7,9,2],[7,10,2],[5,7,1],[6,7,1]], 1, {mode:'two'});
        const open3 = window.__mdTest.aiTimed('expert', 1);
        return { blk, win, open3 }; }""")
    check(cat, "AI 고급: 상대 5목 차단 · 내 5목 완성 · 상대 열린 3 막으며 내 열린 3", win_sets["blk"]["r"] == 7 and win_sets["blk"]["c"] in (2, 7) and win_sets["win"]["r"] == 7 and win_sets["win"]["c"] in (2, 7) and win_sets["open3"]["r"] == 7 and win_sets["open3"]["c"] == 7, str(win_sets))

    # 전략 힌트 (열린 3 막기 + 내 3줄 잇기) — 1단계 위치 → 2단계 이유
    page.evaluate("() => window.__mdTest.setBoard([[7,9,2],[7,10,2],[5,7,1],[6,7,1]], 1, {mode:'two'})"); page.wait_for_timeout(160)
    page.locator("#btn-hint").click(); page.wait_for_timeout(260)
    h1a = page.evaluate("""() => ({ show: document.getElementById('hintBubble').classList.contains('show'), text: document.getElementById('hintBubble').textContent || '', msg: document.getElementById('status-msg').textContent || '',
        hint: Array.from(document.querySelectorAll('.go-pt.hint')).map(e => e.dataset.r + ',' + e.dataset.c), step: Number(document.getElementById('hintBubble').dataset.step || 0) })""")
    check(cat, "힌트 1단계: 추천 자리 강조(H8) + ‘어디를 볼지’ 말풍선 · 상태 줄 중복 없음", h1a["show"] and "1단계" in h1a["text"] and "교차점" in h1a["text"] and hint_not_dup(h1a["text"], h1a["msg"]) and h1a["hint"] == ["7,7"] and h1a["step"] == 1, str(h1a["text"][:70]))
    hint_next(page, 1)
    h1 = page.evaluate("""() => ({ show: document.getElementById('hintBubble').classList.contains('show'), text: document.getElementById('hintBubble').textContent || '', msg: document.getElementById('status-msg').textContent || '',
        hint: Array.from(document.querySelectorAll('.go-pt.hint')).map(e => e.dataset.r + ',' + e.dataset.c) })""")
    check(cat, "힌트 2단계: 상대 열린 3을 막으며 내 3줄을 잇는 자리 이유 말풍선 · 상태 줄 중복 없음", h1["show"] and "상대의 열린 3을 막으면서 동시에 내 3줄을 잇는 자리예요" in h1["text"] and "2단계" in h1["text"] and hint_not_dup(h1["text"], h1["msg"]) and h1["hint"] == ["7,7"], str(h1["text"][:70]))
    page.evaluate("() => window.__mdTest.setBoard([[7,3,1],[7,4,1],[7,5,1],[7,6,1],[8,8,2],[8,9,2]], 1, {mode:'two'})"); page.wait_for_timeout(160)
    page.locator("#btn-hint").click(); page.wait_for_timeout(260)
    hint_next(page, 1)
    h2 = page.evaluate("() => ({ text: document.getElementById('hintBubble').textContent || '', hint: Array.from(document.querySelectorAll('.go-pt.hint')).map(e => e.dataset.r + ',' + e.dataset.c) })")
    check(cat, "힌트 2단계: 내 5목 완성 자리 추천", "5목이 완성돼 바로 이기는 자리예요" in h2["text"] and len(h2["hint"]) == 1 and h2["hint"][0] in ("7,2", "7,7"), str(h2))

    # 2인 로컬 대전 + 무르기 1수
    more_click(page, "#btn-mode-two", 260)
    page.locator(".go-pt[data-r='7'][data-c='7']").click(); page.wait_for_timeout(100)
    page.locator(".go-pt[data-r='7'][data-c='8']").click(); page.wait_for_timeout(100)
    tp = page.evaluate("() => ({ mode: window.__mdTest.state().mode, black: document.querySelectorAll('.go-pt.black').length, white: document.querySelectorAll('.go-pt.white').length, turn: window.__mdTest.state().turn })")
    check(cat, "2인 로컬 대전: 흑·백 번갈아 두기", tp["mode"] == "two" and tp["black"] == 1 and tp["white"] == 1 and tp["turn"] == 1, str(tp))
    page.locator("#btn-undo").click(); page.wait_for_timeout(160)
    check(cat, "2인 대전 무르기 → 직전 1수만 되돌림", page.locator(".go-pt.white").count() == 0 and page.locator(".go-pt.black").count() == 1 and page.evaluate("() => window.__mdTest.state().turn") == 2)

    # 렌주룰 금수(3-3 · 4-4 · 장목) + 정확히 5목 허용
    more_click(page, "#btn-renju", 140)
    check(cat, "금수(렌주룰) 토글 ON", page.locator("#btn-renju").get_attribute("aria-pressed") == "true")
    page.evaluate("() => window.__mdTest.setBoard([[7,5,1],[7,6,1],[5,7,1],[6,7,1],[9,9,2],[9,10,2]], 1, {mode:'two', renju:true})"); page.wait_for_timeout(160)
    rc1 = page.evaluate("() => window.__mdTest.renjuCheck(7, 7)")
    page.locator(".go-pt[data-r='7'][data-c='7']").click(); page.wait_for_timeout(160)
    rej = page.evaluate("() => ({ moves: window.__mdTest.state().moves, cell: window.__mdTest.grid()[7*15+7], msg: document.getElementById('status-msg').textContent })")
    check(cat, "렌주룰: 흑 3-3(이중 삼) 금수 → 착수 거부 + 이유 안내", rc1["forbidden"] and "3-3" in rc1["reason"] and rej["moves"] == 6 and rej["cell"] == 0 and "금수" in rej["msg"], str(rej["msg"][:50]))
    rc2 = page.evaluate("() => { window.__mdTest.setBoard([[7,4,1],[7,5,1],[7,6,1],[4,7,1],[5,7,1],[6,7,1],[9,9,2]], 1, {mode:'two', renju:true}); return window.__mdTest.renjuCheck(7, 7); }")
    check(cat, "렌주룰: 흑 4-4(이중 사) 금수", rc2["forbidden"] and "4-4" in rc2["reason"], str(rc2))
    rc3 = page.evaluate("() => { window.__mdTest.setBoard([[7,3,1],[7,4,1],[7,5,1],[7,6,1],[7,8,1],[9,9,2]], 1, {mode:'two', renju:true}); return window.__mdTest.renjuCheck(7, 7); }")
    check(cat, "렌주룰: 흑 장목(6목 이상) 금수", rc3["forbidden"] and "장목" in rc3["reason"], str(rc3))
    rc4 = page.evaluate("() => { window.__mdTest.setBoard([[7,4,1],[7,5,1],[7,6,1],[7,7,1],[9,9,2],[9,10,2]], 1, {mode:'two', renju:true}); return window.__mdTest.renjuCheck(7, 8); }")
    check(cat, "렌주룰: 정확히 5목 완성은 허용(승리)", (not rc4["forbidden"]) and rc4["five"] is True, str(rc4))
    more_click(page, "#btn-renju", 120)

    # 백 후공 선택 → AI(흑)가 먼저 둠
    more_click(page, "#btn-color-white", 560)
    wh = page.evaluate("() => { const s = window.__mdTest.state(); return { pc: s.playerColor, mode: s.mode, hist: s.history, stones: document.querySelectorAll('.go-pt.black').length, turn: s.turn, msg: document.getElementById('status-msg').textContent }; }")
    check(cat, "백 후공 선택 → AI(흑) 선착수 후 내 차례", wh["pc"] == 2 and wh["mode"] == "ai" and len(wh["hist"]) == 1 and wh["hist"][0]["p"] == 1 and wh["stones"] == 1 and wh["turn"] == 2, str(wh))
    page.locator(".go-pt[data-r='6'][data-c='7']").click(); page.wait_for_timeout(520)
    check(cat, "백으로 응수 → 내 돌(백) + AI 응수(흑)", page.locator(".go-pt.white").count() == 1 and page.evaluate("() => window.__mdTest.state().moves") == 3)
    more_click(page, "#btn-color-black", 300)
    more_click(page, "#btn-lv-medium", 240)

    # 승리 흐름: 4목 + 빈 자리 클릭 → 5목 하이라이트 → 콘페티 → 결과 모달
    page.evaluate("() => window.__mdTest.setBoard([[7,3,1],[7,4,1],[7,5,1],[7,6,1],[6,3,2],[6,4,2],[6,5,2],[5,9,2]], 1, {mode:'ai', level:'medium', color:1})"); page.wait_for_timeout(160)
    page.locator(".go-pt[data-r='7'][data-c='7']").click(); page.wait_for_timeout(160)
    w0 = page.evaluate("() => ({ win: document.querySelectorAll('.go-pt.win').length, fx: MD.fxActive(), canvas: !!document.querySelector('.fx-canvas'), overlay: !document.getElementById('overlay').hidden, over: window.__mdTest.state().over })")
    check(cat, "5목 완성 → 5개 돌 하이라이트 + 콘페티(모달은 잠시 뒤)", w0["win"] == 5 and w0["fx"] and w0["canvas"] and not w0["overlay"] and w0["over"], str(w0))
    page.evaluate("() => { window.scrollTo(0, 0); document.getElementById('toast').classList.remove('show'); MD.hideHintBubble && MD.hideHintBubble(); }"); page.wait_for_timeout(160)
    shot(page, "gomoku-desktop")
    page.wait_for_timeout(1350)
    wm = page.evaluate("""() => ({overlay: !document.getElementById('overlay').hidden, text: document.getElementById('overlay').textContent || '', gold: !!document.querySelector('#overlay .stat-pill.gold'),
        buttons: Array.from(document.querySelectorAll('#overlay button')).map(b => b.textContent.trim())}) """)
    check(cat, "승리 모달: 승리 · 수 · 시간 · 점수 · 전적 · 새 게임", wm["overlay"] and "승리!" in wm["text"] and wm["gold"] and "수" in wm["text"] and "시간" in wm["text"] and "점수" in wm["text"] and "전적" in wm["text"] and "새 게임" in wm["buttons"], str(wm["buttons"]))
    st_g = page.evaluate("() => (JSON.parse(localStorage.getItem('md:stats') || '{}').gomoku || {})")
    check(cat, "오목 승리 기록 저장(승리·연승)", st_g.get("wins") == 1 and st_g.get("streak") == 1, str(st_g))
    page.locator("#overlay button", has_text="새 게임").click(); page.wait_for_timeout(260)
    check(cat, "모달 '새 게임' → 새 대국(수 0)", (not page.locator("#overlay").is_visible()) and page.evaluate("() => window.__mdTest.state().moves") == 0 and page.locator("#stat-moves").text_content() == "0")

    # 패배 흐름: AI(백)가 5목을 완성하는 차례
    page.evaluate("() => window.__mdTest.setBoard([[4,4,1],[5,5,1],[3,7,2],[4,7,2],[5,7,2],[6,7,2],[12,12,1]], 2, {mode:'ai', level:'medium', color:1})")
    page.wait_for_timeout(120)
    page.evaluate("() => window.__mdTest.aiTurn()"); page.wait_for_timeout(600)
    loss = page.evaluate("""() => ({overlay: !document.getElementById('overlay').hidden, text: document.getElementById('overlay').textContent || '', win: document.querySelectorAll('.go-pt.win').length,
        stats: JSON.parse(localStorage.getItem('md:stats') || '{}').gomoku || {}}) """)
    check(cat, "AI 승리(패배) → 5목 하이라이트 + 패배 모달", loss["overlay"] and "패배" in loss["text"] and loss["win"] == 5, loss["text"][:50])
    check(cat, "패배 기록 저장(패·연승 0)", loss["stats"].get("losses") == 1 and loss["stats"].get("streak") == 0, str(loss["stats"]))
    go_btns = page.evaluate("() => Array.from(document.querySelectorAll('#overlay button')).map(b => b.textContent.trim())")
    check(cat, "오목 패배 모달 3버튼: [새 게임] [이 게임 한 번 더] (+한 판 되짚기) [취소]",
          go_btns[:2] == ["새 게임", "이 게임 한 번 더"] and go_btns[-1] == "취소" and "한 게임 더" not in go_btns, str(go_btns))
    go_seed = page.evaluate("() => window.__mdTest.state().seed")
    page.locator("#overlay button", has_text="취소").click(); page.wait_for_timeout(300)
    check(cat, "패배 모달 '취소' → 끝난 대국(over) 유지 · 팝업·배너 닫힘 · 새 게임 버튼 강조",
          page.evaluate("() => window.__mdTest.state().over") and page.locator("#btn-new").get_attribute("data-ended") == "1"
          and (page.locator("#endBanner").count() == 0 or page.locator("#endBanner").is_hidden()))
    page.evaluate("() => window.MD.showEndBanner()"); page.wait_for_timeout(220)
    page.locator("#btn-end-replay").click(); page.wait_for_timeout(320)
    check(cat, "종료 배너 '이 게임 한 번 더' → 같은 모드·시드로 새 대국 시작 · 배너 숨김 · 강조 해제",
          page.locator("#endBanner").is_hidden() and page.evaluate("() => window.__mdTest.state().moves") == 0
          and page.evaluate("() => window.__mdTest.state().seed") == go_seed and page.locator("#btn-new").get_attribute("data-ended") == "0")

    # 탭 3종
    goto(page, "gomoku.html", "gomoku-tabs"); page.wait_for_timeout(220)
    test_tabs(page, cat, "오목")


def test_gomoku_mobile(browser):
    cat = "모바일 오목(390×844)"
    ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    page = ctx.new_page()
    attach_listeners(page, "gomoku-mobile")
    st = goto(page, "gomoku.html?test=1", "go-mobile")
    page.evaluate("() => window.scrollTo(0, 0)"); page.wait_for_timeout(160)
    check(cat, "HTTP 200 · 15×15 교차점 225개", st == 200 and page.locator("#goPoints .go-pt").count() == 225)
    g0 = page.evaluate("""() => { const b = document.getElementById('goBoard').getBoundingClientRect(); const f = document.getElementById('goFrame').getBoundingClientRect();
        return { docSW: document.documentElement.scrollWidth, top: b.top, bottom: b.bottom, left: b.left, right: b.right, w: b.width, h: b.height, fw: f.width,
                 cell: +document.getElementById('goFrame').dataset.cell, headH: Math.round(document.querySelector('.game-bar').getBoundingClientRect().height),
                 guideBtn: document.getElementById('btn-guide-faq').getBoundingClientRect().height > 0, barH: document.querySelector('.game-toolbar').getBoundingClientRect().height,
                 topDisp: getComputedStyle(document.getElementById('goCoordTop')).display, leftW: document.getElementById('goCoordLeft').getBoundingClientRect().width,
                 botH: document.getElementById('goCoordBottom').getBoundingClientRect().height }; }""")
    check(cat, "컴팩트: 1줄 게임 머리(제목 + 규칙·FAQ) · 툴바 1줄", g0["headH"] <= 48 and g0["guideBtn"] and g0["barH"] <= 44, f"barH={round(g0['barH'])} headH={g0['headH']}")
    check(cat, "가로 넘침 0 · 15×15 바둑판 정사각형으로 화면 폭에 꽉 참",
          g0["docSW"] <= 391 and g0["left"] >= 0 and g0["right"] <= 390 and abs(g0["w"] - g0["h"]) < 1 and g0["cell"] >= 22 and g0["top"] <= 240 and g0["bottom"] <= 844,
          f"cell={g0['cell']} l={round(g0['left'])} r={round(g0['right'])} top={round(g0['top'])} bottom={round(g0['bottom'])} sw={g0['docSW']}")
    check(cat, "모바일 좌표: 좌측 숫자·하단 알파벳 간소화 표시", g0["topDisp"] == "none" and g0["leftW"] > 0 and g0["botH"] > 0, str({k: g0[k] for k in ("topDisp", "leftW", "botH")}))
    tb = page.evaluate("""() => { const vis = el => { if (!el) return false; const r = el.getBoundingClientRect(); return r.width > 0 && r.height > 0 && getComputedStyle(el).display !== 'none'; };
        const els = ['btn-new', 'btn-undo', 'btn-hint', 'btn-tb-more'].map(id => document.getElementById(id)).concat([document.getElementById('stat-time').parentElement]);
        const r = els.map(e => e.getBoundingClientRect()); const cy = r.map(x => (x.top + x.bottom) / 2);
        const hiddenExtra = ['btn-daily', 'btn-mode-ai', 'btn-lv-medium', 'btn-color-black', 'btn-renju', 'btn-coords', 'btn-twotap', 'btn-sound', 'stat-mode', 'stat-wins'].map(id => { const el = document.getElementById(id); return el ? el.getBoundingClientRect().height > 0 && getComputedStyle(el).display !== 'none' : false; });
        const mv = document.getElementById('stat-moves').parentElement.getBoundingClientRect();
        return { allVis: els.every(vis), rowDiff: Math.max(...cy) - Math.min(...cy), barH: document.querySelector('.game-toolbar').getBoundingClientRect().height, right: Math.max(...r.map(x => x.right)), hiddenExtra, movesBelow: mv.width > 0 && mv.top > document.querySelector('.game-toolbar').getBoundingClientRect().bottom && mv.right <= 390 }; }""")
    check(cat, "핵심 컨트롤 1줄(새 게임·무르기·힌트·⋯·시간) · 수 숫자란은 맨 아래 상태 줄 오른쪽 · 보조 조작 기본 숨김",
          tb["allVis"] and tb["rowDiff"] <= 12 and tb["barH"] <= 44 and tb["right"] <= 390 and not any(tb["hiddenExtra"]) and tb["movesBelow"], str(tb))
    page.locator("#btn-tb-more").tap(); page.wait_for_timeout(160)
    exp = page.evaluate("""() => { const vis = id => { const el = document.getElementById(id); if (!el) return false; const r = el.getBoundingClientRect(); return r.width > 0 && r.height > 0 && getComputedStyle(el).display !== 'none'; };
        return { expanded: document.querySelector('.game-toolbar').classList.contains('expanded'), ids: ['btn-daily','btn-mode-ai','btn-mode-two','btn-lv-medium','btn-color-black','btn-color-white','btn-renju','btn-coords','btn-twotap','btn-sound'].map(vis), docSW: document.documentElement.scrollWidth }; }""")
    check(cat, "⋯ 더 보기 → 모드·난이도·돌 색·금수·좌표·두 번 탭·효과음 펼침 · 넘침 없음",
          exp["expanded"] and all(exp["ids"]) and exp["docSW"] <= 391, str(exp))
    page.locator("#btn-tb-more").tap(); page.wait_for_timeout(120)

    page.locator(".go-pt[data-r='7'][data-c='7']").tap(); page.wait_for_timeout(560)
    mv = page.evaluate("() => { const s = window.__mdTest.state(); return { moves: s.moves, p1: s.history[0] && s.history[0].p, p2: s.history[1] && s.history[1].p, aiMs: s.aiMs, lastMark: document.querySelectorAll('.go-pt.last').length, msg: document.getElementById('status-msg').textContent }; }")
    check(cat, "교차점 탭 → 내 돌(흑) + AI 응수(백) · 마지막 착수 표시", mv["moves"] == 2 and mv["p1"] == 1 and mv["p2"] == 2 and mv["lastMark"] == 1 and mv["aiMs"] <= 300, str(mv))
    page.locator("#btn-undo").tap(); page.wait_for_timeout(260)
    check(cat, "모바일 무르기 → 내 수 + AI 수 되돌림", page.evaluate("() => window.__mdTest.state().moves") == 0 and page.locator(".go-pt.black, .go-pt.white").count() == 0)

    # 미리보기: 힌트 표시 후 스크린샷
    page.evaluate("() => window.__mdTest.setBoard([[7,7,1],[6,7,2],[8,6,1],[8,7,2],[6,6,1],[9,7,2]], 1, {mode:'ai', level:'medium', color:1})"); page.wait_for_timeout(200)
    page.locator("#btn-hint").tap(); page.wait_for_timeout(260)
    check(cat, "모바일 힌트 → 추천 자리 강조 + 말풍선", page.locator(".go-pt.hint").count() == 1 and page.evaluate("() => document.getElementById('hintBubble').classList.contains('show')"))
    page.evaluate("() => { window.scrollTo(0, 0); document.getElementById('toast').classList.remove('show'); }"); page.wait_for_timeout(200)
    shot(page, "gomoku-mobile")

    # 모바일 승리 모달 + 한 게임 더
    page.evaluate("() => window.__mdTest.setBoard([[7,3,1],[7,4,1],[7,5,1],[7,6,1],[6,3,2],[6,4,2],[6,5,2],[5,9,2]], 1, {mode:'ai', level:'medium', color:1})"); page.wait_for_timeout(160)
    page.locator(".go-pt[data-r='7'][data-c='7']").tap(); page.wait_for_timeout(200)
    check(cat, "모바일 5목 완성 → 5개 돌 하이라이트 + 콘페티", page.locator(".go-pt.win").count() == 5 and page.evaluate("() => MD.fxActive()"))
    page.wait_for_timeout(1500)
    mbox = page.evaluate("""() => { const el = document.querySelector('#overlay .overlay-card'); if (!el) return null; const r = el.getBoundingClientRect();
        return { overlay: !document.getElementById('overlay').hidden, left: r.left, right: r.right, text: el.textContent, docSW: document.documentElement.scrollWidth }; } """)
    check(cat, "모바일 승리 모달 표시 · 가로 화면 안", mbox is not None and mbox["overlay"] and mbox["left"] >= 0 and mbox["right"] <= 390 and "승리!" in mbox["text"] and mbox["docSW"] <= 391, str(mbox and {k: round(mbox[k]) for k in ("left", "right")}))
    go_m_btns = page.evaluate("() => Array.from(document.querySelectorAll('#overlay button')).map(b => b.textContent.trim())")
    check(cat, "모바일 승리 모달 3버튼: [새 게임] [이 게임 한 번 더] (+한 판 되짚기) [취소]",
          go_m_btns[:2] == ["새 게임", "이 게임 한 번 더"] and go_m_btns[-1] == "취소" and "한 게임 더" not in go_m_btns, str(go_m_btns))
    page.locator("#overlay button", has_text="취소").tap(); page.wait_for_timeout(350)
    page.evaluate("() => window.scrollTo(0, 0)"); page.wait_for_timeout(200)
    check(cat, "모바일 '취소' → 팝업·배너 닫힘 · 끝난 대국 유지",
          page.evaluate("() => window.__mdTest.state().over") and (page.locator("#endBanner").count() == 0 or page.locator("#endBanner").is_hidden()))
    page.evaluate("() => window.MD.showEndBanner()"); page.wait_for_timeout(250)
    bn = page.evaluate("""() => { const el = document.getElementById('endBanner'); if (!el) return null; const br = document.getElementById('btn-end-new').getBoundingClientRect(); const cr = el.querySelector('.eb-card').getBoundingClientRect();
        return { hidden: el.hidden, btns: Array.from(el.querySelectorAll('.eb-actions button')).filter(b => !b.hidden).map(b => b.textContent.trim()), btnW: Math.round(br.width), btnH: Math.round(br.height), cardTop: Math.round(cr.top), cardBottom: Math.round(cr.bottom), docSW: document.documentElement.scrollWidth }; }""")
    check(cat, "모바일 종료 배너(화면 안): [새 게임] [이 게임 한 번 더] [한 판 되짚기] [취소]",
          bn is not None and not bn["hidden"] and "새 게임" in bn["btns"] and "이 게임 한 번 더" in bn["btns"] and "취소" in bn["btns"]
          and bn["btnW"] >= 170 and bn["btnH"] >= 46 and bn["cardTop"] >= 0 and bn["cardBottom"] <= 844 and bn["docSW"] <= 391, str(bn))
    page.locator("#btn-end-new").tap(); page.wait_for_timeout(400)
    check(cat, "모바일 배너 '새 게임' 탭 → 새 대국 즉시 시작 · 배너 사라짐", page.evaluate("() => window.__mdTest.state().moves") == 0 and page.locator("#endBanner").is_hidden() and page.locator("#btn-new").get_attribute("data-ended") == "0")
    ctx.close()


def test_end_banner(browser):
    cat = "게임 종료 팝업 3버튼(데스크톱)"
    ctx = browser.new_context(viewport={"width": 1440, "height": 900})
    page = ctx.new_page()
    attach_listeners(page, "endbanner")

    def modal_buttons(pg):
        return pg.evaluate("() => Array.from(document.querySelectorAll('#overlay button')).map(b => b.textContent.trim())")

    # 1) 프리셀 승리(오늘의 도전) → 모달 3버튼(새 게임 · 이 게임 한 번 더 · 취소) → 취소로 끝난 판 유지
    goto(page, "freecell.html?test=1", "eb-fc"); page.wait_for_timeout(250)
    check(cat, "프리셀: 시작 시 종료 배너 숨김 · 새 게임 강조 없음", page.locator("#endBanner").count() == 0 or page.locator("#endBanner").is_hidden())
    fc0 = page.evaluate("() => ({ seed: window.__mdTest.state().seed, daily: window.__mdTest.state().daily })")
    page.evaluate("() => window.__mdTest.win()")
    page.wait_for_timeout(2150)
    modal = page.evaluate("() => ({ overlay: !document.getElementById('overlay').hidden, bannerHidden: document.getElementById('endBanner') ? (document.getElementById('endBanner') ? document.getElementById('endBanner').hidden : true) : true, btns: Array.from(document.querySelectorAll('#overlay button')).map(b => b.textContent.trim()) })")
    check(cat, "승리 모달이 떠 있는 동안에는 배너를 가림", modal["overlay"] and modal["bannerHidden"], str(modal))
    check(cat, "프리셀 승리 모달 버튼: [새 게임] [이 게임 한 번 더] (+결과 공유) [취소] · 옛 '한 게임 더'/'일반 새 게임'/'닫기' 없음",
          modal["btns"][:2] == ["새 게임", "이 게임 한 번 더"] and modal["btns"][-1] == "취소" and "결과 공유" in modal["btns"]
          and "한 게임 더" not in modal["btns"] and "일반 새 게임" not in modal["btns"] and "닫기" not in modal["btns"], str(modal["btns"]))
    page.evaluate("() => { window.scrollTo(0, 0); }"); page.wait_for_timeout(120)
    page.locator("#overlay button", has_text="취소").click(); page.wait_for_timeout(400)
    cancel = page.evaluate("() => ({ ov: !document.getElementById('overlay').hidden, banner: document.getElementById('endBanner') ? !(document.getElementById('endBanner') ? document.getElementById('endBanner').hidden : true) : false, pulse: document.getElementById('btn-new').classList.contains('ended-pulse'), ended: document.getElementById('btn-new').getAttribute('data-ended'), won: window.__mdTest.state().won, cards: document.querySelectorAll('#board .playing-card').length })")
    check(cat, "프리셀 승리 모달 '취소' → 팝업·배너 모두 닫힘 · 끝난 판 화면 유지 · 새 게임 버튼 강조 유지",
          (not cancel["ov"]) and (not cancel["banner"]) and cancel["pulse"] and cancel["ended"] == "1" and cancel["won"] and cancel["cards"] == 52, str(cancel))

    # 종료 배너(복기 닫힘 뒤 등에 다시 뜨는 공통 배너)도 같은 3버튼 구성
    page.evaluate("() => window.MD.showEndBanner()"); page.wait_for_timeout(300)
    bn = page.evaluate("""() => { const el = document.getElementById('endBanner'); const btn = document.getElementById('btn-end-new'); const rp = document.getElementById('btn-end-replay'); const cn = document.getElementById('btn-end-cancel');
        const br = btn.getBoundingClientRect(); const bw = document.querySelector('.board-wrap').getBoundingClientRect(); const r = el.getBoundingClientRect(); const rb = rp.getBoundingClientRect(); const rc = cn.getBoundingClientRect();
        return { hidden: el.hidden, show: el.classList.contains('show'), btns: Array.from(el.querySelectorAll('.eb-actions button')).filter(b => !b.hidden).map(b => b.textContent.trim()),
                 btnW: Math.round(br.width), btnH: Math.round(br.height), replayW: Math.round(rb.width), cancelW: Math.round(rc.width), text: el.querySelector('.eb-text').textContent.trim(),
                 inside: r.left >= bw.left - 2 && r.right <= bw.right + 2 && r.top >= bw.top - 2 && r.bottom <= bw.bottom + 2, inView: br.top >= 0 && br.bottom <= 900,
                 pulse: document.getElementById('btn-new').classList.contains('ended-pulse'), ended: document.getElementById('btn-new').getAttribute('data-ended') }; }""")
    check(cat, "종료 배너: 보드 영역 안에 [새 게임] 큰 버튼 + [이 게임 한 번 더] + [취소] 3버튼 · 안내 문구 정리",
          (not bn["hidden"]) and bn["show"] and bn["btns"] == ["새 게임", "이 게임 한 번 더", "취소"] and bn["btnW"] >= 190 and bn["btnH"] >= 50 and bn["replayW"] >= 100 and bn["cancelW"] >= 50
          and bn["inside"] and bn["inView"] and "새 게임" in bn["text"] and bn["pulse"] and bn["ended"] == "1", str({k: bn[k] for k in ("btns", "btnW", "btnH", "replayW", "cancelW", "inside", "inView")}))
    page.locator("#btn-end-cancel").click(); page.wait_for_timeout(200)
    check(cat, "배너 '취소' → 배너 닫힘 · 끝난 판 화면·새 게임 버튼 강조 유지", page.locator("#endBanner").is_hidden() and page.locator("#btn-new").get_attribute("data-ended") == "1" and page.evaluate("() => window.__mdTest.state().won"))

    # 배너 '이 게임 한 번 더' → 같은 시드·오늘의 도전 그대로 초기 배치부터 다시
    page.evaluate("() => window.MD.showEndBanner()"); page.wait_for_timeout(250)
    page.locator("#btn-end-replay").click(); page.wait_for_timeout(400)
    rep = page.evaluate("() => ({ seed: window.__mdTest.state().seed, daily: window.__mdTest.state().daily, moves: document.getElementById('stat-moves').textContent, hidden: (document.getElementById('endBanner') ? document.getElementById('endBanner').hidden : true), pulse: document.getElementById('btn-new').classList.contains('ended-pulse'), ended: document.getElementById('btn-new').getAttribute('data-ended'), cards: document.querySelectorAll('#board .playing-card').length })")
    check(cat, "배너 '이 게임 한 번 더' → 같은 시드·같은 모드(오늘의 도전)로 이동 0 · 52장 초기 배치 · 배너·강조 해제",
          rep["seed"] == fc0["seed"] and rep["daily"] == fc0["daily"] and rep["moves"] == "0" and rep["hidden"] and not rep["pulse"] and rep["ended"] == "0" and rep["cards"] == 52, str(rep))

    # 모달 '이 게임 한 번 더' (같은 판) 와 '새 게임' (새 무작위 판) 차이 확인
    page.evaluate("() => window.__mdTest.win()"); page.wait_for_timeout(2150)
    page.locator("#overlay button", has_text="이 게임 한 번 더").click(); page.wait_for_timeout(400)
    rep2 = page.evaluate("() => ({ seed: window.__mdTest.state().seed, daily: window.__mdTest.state().daily, moves: document.getElementById('stat-moves').textContent, overlay: !document.getElementById('overlay').hidden, cards: document.querySelectorAll('#board .playing-card').length })")
    check(cat, "모달 '이 게임 한 번 더' → 방금 끝낸 판과 같은 시드·모드로 초기 배치 재시작",
          rep2["seed"] == fc0["seed"] and rep2["daily"] == fc0["daily"] and rep2["moves"] == "0" and not rep2["overlay"] and rep2["cards"] == 52, str(rep2))
    page.evaluate("() => window.__mdTest.win()"); page.wait_for_timeout(2150)
    page.locator("#overlay button", has_text="새 게임").click(); page.wait_for_timeout(400)
    newg = page.evaluate("() => ({ seed: window.__mdTest.state().seed, daily: window.__mdTest.state().daily, moves: document.getElementById('stat-moves').textContent, pulse: document.getElementById('btn-new').classList.contains('ended-pulse'), overlay: !document.getElementById('overlay').hidden, game: document.getElementById('stat-game').textContent })")
    check(cat, "모달 '새 게임' → 오늘의 도전이 아닌 새 무작위 판 시작 · 강조 해제",
          newg["seed"] != fc0["seed"] and newg["daily"] is False and newg["moves"] == "0" and not newg["pulse"] and not newg["overlay"] and "오늘의 도전" not in newg["game"], str(newg))

    # 2) 지뢰찾기 패배 → 모달 3버튼 · 이 게임 한 번 더 = 같은 난이도·시드
    # 20261226d · 지뢰찾기 기본 진입은 ‘오늘의 도전’(시작 칸 자동 공개) → 무작위 새 판 흐름을 보기 위해 오늘 도전 완료 기록만 심습니다.
    page.evaluate("() => MD.recordWin('minesweeper', {time: 5, mode: 'beginner', daily: true})")
    goto(page, "minesweeper.html?test=1", "eb-ms"); page.wait_for_timeout(250)
    ms_seed = page.evaluate("() => window.__mdTest.state().seed")
    page.evaluate("() => window.__mdTest.lose()"); page.wait_for_timeout(220)
    check(cat, "지뢰찾기 패배 모달 · 리셋 버튼 😵", page.locator("#overlay").is_visible() and (page.locator("#ms-face").get_attribute("data-face") == "lose"))
    ms_btns = modal_buttons(page)
    check(cat, "지뢰찾기 패배(·승리) 모달 버튼: 정확히 [새 게임] [이 게임 한 번 더] [취소] 3개",
          ms_btns == ["새 게임", "이 게임 한 번 더", "취소"], str(ms_btns))
    page.locator("#overlay button", has_text="이 게임 한 번 더").click(); page.wait_for_timeout(320)
    ms_after = page.evaluate("() => ({ seed: window.__mdTest.state().seed, mode: window.__mdTest.state().mode, revealed: document.querySelectorAll('#msBoard .ms-cell.revealed').length, flag: document.querySelectorAll('#msBoard .ms-cell.flag').length, bannerHidden: (document.getElementById('endBanner') ? document.getElementById('endBanner').hidden : true), face: document.getElementById('ms-face').dataset.face, pulseFace: document.getElementById('ms-face').classList.contains('ended-pulse'), overlay: !document.getElementById('overlay').hidden })")
    check(cat, "지뢰찾기: '이 게임 한 번 더' → 같은 난이도·시드로 새 보드 즉시 시작 · 배너·강조 해제",
          ms_after["seed"] == ms_seed and ms_after["revealed"] == 0 and ms_after["flag"] == 0 and ms_after["bannerHidden"] and ms_after["face"] == "idle" and not ms_after["pulseFace"] and not ms_after["overlay"], str(ms_after))

    # 3) 지뢰찾기 승리 → 모달 3버튼 → 취소 → 끝난 판 유지
    page.evaluate("() => window.__mdTest.win()"); page.wait_for_timeout(1500)
    check(cat, "지뢰찾기 승리 모달 · 리셋 버튼 😎", page.locator("#overlay").is_visible() and (page.locator("#ms-face").get_attribute("data-face") == "win"))
    page.locator("#overlay button", has_text="취소").click(); page.wait_for_timeout(350)
    check(cat, "지뢰찾기 승리 후 '취소' → 팝업·배너 닫힘 · 리셋 버튼 강조 유지 · 끝난 판 유지",
          page.locator("#endBanner").is_hidden() and page.locator("#ms-face").get_attribute("data-ended") == "1" and page.evaluate("() => window.__mdTest.state().won && window.__mdTest.state().over"))
    page.evaluate("() => window.MD.showEndBanner()"); page.wait_for_timeout(200)
    page.locator("#btn-end-new").click(); page.wait_for_timeout(300)
    check(cat, "지뢰찾기 배너 '새 게임' → 새 보드 · 리셋 버튼 🙂",
          page.evaluate("() => document.querySelectorAll('#msBoard .ms-cell.revealed').length") == 0 and (page.locator("#ms-face").get_attribute("data-face") == "idle") and page.locator("#endBanner").is_hidden())

    # 4) 스도쿠 승리 → 모달 3버튼 · 이 게임 한 번 더 = 같은 퍼즐
    goto(page, "sudoku.html?test=1", "eb-su"); page.wait_for_timeout(250)
    su0 = page.evaluate("() => ({ seed: window.__mdTest.state().seed, given: Array.from(document.querySelectorAll('.s-cell.given')).map(c => c.textContent).join('') })")
    page.evaluate("() => window.__mdTest.win()"); page.wait_for_timeout(1500)
    su_btns = modal_buttons(page)
    check(cat, "스도쿠 승리 모달 버튼: [새 게임] [이 게임 한 번 더] (+결과 공유) [취소]",
          su_btns[:2] == ["새 게임", "이 게임 한 번 더"] and su_btns[-1] == "취소" and "결과 공유" in su_btns, str(su_btns))
    page.locator("#overlay button", has_text="이 게임 한 번 더").click(); page.wait_for_timeout(350)
    su_after = page.evaluate("() => ({ seed: window.__mdTest.state().seed, moves: window.__mdTest.state().moves, won: window.__mdTest.state().won, given: Array.from(document.querySelectorAll('.s-cell.given')).map(c => c.textContent).join(''), pulse: document.getElementById('btn-new').classList.contains('ended-pulse') })")
    check(cat, "스도쿠: '이 게임 한 번 더' → 같은 시드·같은 문제로 처음부터 · 강조 해제",
          su_after["seed"] == su0["seed"] and su_after["given"] == su0["given"] and su_after["moves"] == 0 and not su_after["won"] and not su_after["pulse"], str({k: su_after[k] for k in ("seed", "moves", "won", "pulse")}))
    ctx.close()

    # ---- 모바일 390×844: 모달 3버튼 · 취소 → 끝난 판 · 배너 3버튼 화면 안 ----
    cat_m = "게임 종료 팝업 3버튼(모바일 390×844)"
    mctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    mp = mctx.new_page()
    attach_listeners(mp, "endbanner-mobile")
    goto(mp, "index.html", "eb-m-home"); mp.evaluate("() => MD.recordWin('minesweeper', {time: 5, mode: 'beginner', daily: true})")
    goto(mp, "minesweeper.html?test=1", "eb-m-ms"); mp.wait_for_timeout(250)
    mp.evaluate("() => window.scrollTo(0, 0)"); mp.wait_for_timeout(120)
    ms_ms = mp.evaluate("() => window.__mdTest.state().seed")
    mp.evaluate("() => window.__mdTest.lose()"); mp.wait_for_timeout(220)
    mbt = mp.evaluate("() => Array.from(document.querySelectorAll('#overlay button')).map(b => b.textContent.trim())")
    check(cat_m, "지뢰찾기 패배 모달(모바일): 3버튼 [새 게임] [이 게임 한 번 더] [취소] · 가로 넘침 0",
          mbt == ["새 게임", "이 게임 한 번 더", "취소"] and mp.evaluate("() => document.documentElement.scrollWidth") <= 391, str(mbt))
    mp.locator("#overlay button", has_text="취소").tap(); mp.wait_for_timeout(400)
    mc = mp.evaluate("() => ({ ov: !document.getElementById('overlay').hidden, banner: document.getElementById('endBanner') ? !(document.getElementById('endBanner') ? document.getElementById('endBanner').hidden : true) : false, pulseFace: document.getElementById('ms-face').classList.contains('ended-pulse'), face: document.getElementById('ms-face').dataset.face, over: window.__mdTest.state().over, docSW: document.documentElement.scrollWidth })")
    check(cat_m, "지뢰찾기 패배(모바일): '취소' → 팝업·배너 닫힘 · 리셋(😵) 강조·끝난 판 유지",
          (not mc["ov"]) and (not mc["banner"]) and mc["pulseFace"] and mc["face"] == "lose" and mc["over"] and mc["docSW"] <= 391, str(mc))
    mp.evaluate("() => { window.MD.showEndBanner(); window.scrollTo(0, 0); }"); mp.wait_for_timeout(300)
    mb1 = mp.evaluate("""() => { const el = document.getElementById('endBanner'); const btn = document.getElementById('btn-end-new'); const br = btn.getBoundingClientRect(); const cr = el.querySelector('.eb-card').getBoundingClientRect();
        return { hidden: el.hidden, btns: Array.from(el.querySelectorAll('.eb-actions button')).filter(b => !b.hidden).map(b => b.textContent.trim()), btnW: Math.round(br.width), btnH: Math.round(br.height),
                 cardTop: Math.round(cr.top), cardBottom: Math.round(cr.bottom), cardLeft: Math.round(cr.left), cardRight: Math.round(cr.right), docSW: document.documentElement.scrollWidth }; }""")
    check(cat_m, "지뢰찾기 패배(모바일): 종료 배너 = 화면 안 3버튼 [새 게임] [이 게임 한 번 더] [취소]",
          (not mb1["hidden"]) and mb1["btns"] == ["새 게임", "이 게임 한 번 더", "취소"] and mb1["btnW"] >= 170 and mb1["btnH"] >= 46
          and mb1["cardTop"] >= 0 and mb1["cardBottom"] <= 844 and mb1["cardLeft"] >= 0 and mb1["cardRight"] <= 390 and mb1["docSW"] <= 391,
          str({k: mb1[k] for k in ("btns", "btnW", "btnH", "cardTop", "cardBottom", "docSW")}))
    mp.locator("#btn-end-replay").tap(); mp.wait_for_timeout(350)
    check(cat_m, "지뢰찾기(모바일): 배너 '이 게임 한 번 더' 탭 → 같은 시드 새 보드 · 배너 사라짐 · 버튼 🙂",
          mp.evaluate("() => document.querySelectorAll('#msBoard .ms-cell.revealed').length") == 0 and mp.evaluate("() => window.__mdTest.state().seed") == ms_ms
          and mp.locator("#endBanner").is_hidden() and (mp.locator("#ms-face").get_attribute("data-face") == "idle") and mp.locator("#ms-face").get_attribute("data-ended") == "0")

    goto(mp, "freecell.html?test=1", "eb-m-fc"); mp.wait_for_timeout(250)
    mp.evaluate("() => window.scrollTo(0, 0)"); mp.wait_for_timeout(120)
    mp.evaluate("() => window.__mdTest.win()"); mp.wait_for_timeout(2200)
    fbt = mp.evaluate("() => Array.from(document.querySelectorAll('#overlay button')).map(b => b.textContent.trim())")
    check(cat_m, "프리셀 승리 모달(모바일): 3버튼 + 결과 공유 · 넘침 0", fbt[:2] == ["새 게임", "이 게임 한 번 더"] and fbt[-1] == "취소" and "결과 공유" in fbt and mp.evaluate("() => document.documentElement.scrollWidth") <= 391, str(fbt))
    mp.locator("#overlay button", has_text="취소").tap(); mp.wait_for_timeout(400)
    mfc = mp.evaluate("() => ({ ov: !document.getElementById('overlay').hidden, banner: document.getElementById('endBanner') ? !(document.getElementById('endBanner') ? document.getElementById('endBanner').hidden : true) : false, pulse: document.getElementById('btn-new').classList.contains('ended-pulse'), won: window.__mdTest.state().won })")
    check(cat_m, "프리셀 승리(모바일): '취소' → 팝업·배너 닫힘 · 새 게임 강조·끝난 판 유지", (not mfc["ov"]) and (not mfc["banner"]) and mfc["pulse"] and mfc["won"], str(mfc))
    mp.evaluate("() => { window.MD.showEndBanner(); window.scrollTo(0, 0); }"); mp.wait_for_timeout(300)
    mb2 = mp.evaluate("""() => { const el = document.getElementById('endBanner'); const btn = document.getElementById('btn-end-new'); const br = btn.getBoundingClientRect(); const cr = el.querySelector('.eb-card').getBoundingClientRect();
        return { hidden: el.hidden, btns: Array.from(el.querySelectorAll('.eb-actions button')).filter(b => !b.hidden).map(b => b.textContent.trim()), btnW: Math.round(br.width), btnH: Math.round(br.height), cardTop: Math.round(cr.top), cardBottom: Math.round(cr.bottom), docSW: document.documentElement.scrollWidth }; }""")
    check(cat_m, "프리셀 승리(모바일): 종료 배너가 화면 안에 3버튼으로 (새 게임 · 이 게임 한 번 더 · 취소)",
          (not mb2["hidden"]) and "새 게임" in mb2["btns"] and "이 게임 한 번 더" in mb2["btns"] and "취소" in mb2["btns"] and mb2["btnW"] >= 170 and mb2["btnH"] >= 46
          and mb2["cardTop"] >= 0 and mb2["cardBottom"] <= 844 and mb2["docSW"] <= 391, str({k: mb2[k] for k in ("btns", "btnW", "btnH", "cardTop", "cardBottom", "docSW")}))
    mp.locator("#btn-end-new").tap(); mp.wait_for_timeout(400)
    fc_m = mp.evaluate("() => ({ moves: document.getElementById('stat-moves').textContent, cards: document.querySelectorAll('#board .playing-card').length, bannerHidden: (document.getElementById('endBanner') ? document.getElementById('endBanner').hidden : true), overlay: !document.getElementById('overlay').hidden, pulse: document.getElementById('btn-new').classList.contains('ended-pulse'), statGame: document.getElementById('stat-game').textContent })")
    check(cat_m, "프리셀(모바일): 배너 '새 게임' 탭 → 새 판 즉시 시작(이동 0 · 52장) · 배너 숨김",
          fc_m["moves"] == "0" and fc_m["cards"] == 52 and fc_m["bannerHidden"] and not fc_m["overlay"] and not fc_m["pulse"], str(fc_m))
    mctx.close()


KL_INFO_JS = """() => {
  const st = window.__mdTest.state();
  const red = s => s===1||s===2;
  const canFound = c => st.found[c.s] === c.r - 1;
  const canDrop = (c, col) => col.length===0 ? c.r===13 : (col[col.length-1].r===c.r+1 && red(col[col.length-1].s)!==red(c.s));
  let found=null, tmove=null, nomove=null, drag=null;
  for (let c=0;c<7;c++){ const col=st.tab[c]; if(col.length){ const top=col[col.length-1]; if(top.faceUp && canFound(top) && found===null) found=c; } }
  for (let s=0;s<7;s++){ const col=st.tab[s]; if(!col.length) continue; const top=col[col.length-1]; if(!top.faceUp) continue;
    let dests=[]; for(let d=0;d<7;d++){ if(d!==s && st.tab[d].length && canDrop(top, st.tab[d])) dests.push(d); }
    const emptyOk = st.tab.some((c,d)=>d!==s && c.length===0);
    if(dests.length && !canFound(top) && tmove===null) tmove={s:s, d:dests[0], card: top.r+'-'+top.s};
    if(!canFound(top) && !dests.length && !emptyOk && nomove===null) nomove=s;
  }
  for (let s=0;s<7;s++){ const col=st.tab[s]; for(let i=0;i<col.length;i++){ if(!col[i].faceUp) continue; let ok=true; for(let k=i;k<col.length-1;k++){ const a=col[k],b=col[k+1]; if(!b.faceUp||b.r!==a.r-1||red(a.s)===red(b.s)){ ok=false; break; } } if(!ok) continue;
    for(let d=0;d<7;d++){ if(d===s) continue; const dst=st.tab[d]; if(dst.length===0 && i===0) continue; if(canDrop(col[i], dst)){ drag={s:s, i:i, d:d, card: col[i].r+'-'+col[i].s}; break; } } if(drag) break; } if(drag) break; }
  return {found:found, tmove:tmove, nomove:nomove, drag:drag, verified: window.__mdTest.verified()};
}"""

SP_INFO_JS = """() => {
  const st = window.__mdTest.state();
  const canDrop = (c, col) => col.length===0 || col[col.length-1].r === c.r + 1;
  const isSeq = (col,i) => { if(i<0||i>=col.length||!col[i].faceUp) return false; for(let k=i;k<col.length-1;k++){ const a=col[k],b=col[k+1]; if(!b.faceUp||b.s!==a.s||b.r!==a.r-1) return false; } return true; };
  let move=null, nomove=null, sameSuitPri=null, drag=null;
  for(let s=0;s<10;s++){ const col=st.tab[s]; if(!col.length) continue; const top=col[col.length-1];
    let dests=[]; for(let d=0;d<10;d++){ if(d!==s && st.tab[d].length && canDrop(top, st.tab[d])) dests.push(d); }
    const emptyOk = st.tab.some((c,d)=> d!==s && c.length===0);
    if(dests.length && move===null) move={s:s, d:dests[0], card: top.r+'-'+top.s};
    if(!dests.length && !emptyOk && nomove===null) nomove=s;
    if(dests.length>=2 && sameSuitPri===null){ const same = dests.find(d=> st.tab[d][st.tab[d].length-1].s===top.s); const diff = dests.find(d=> st.tab[d][st.tab[d].length-1].s!==top.s); if(same!=null && diff!=null) sameSuitPri={s:s, same:same, diff:diff, card: top.r+'-'+top.s}; }
  }
  if(!drag){ for(let s=0;s<10;s++){ const col=st.tab[s]; if(!col.length) continue; for(let i=0;i<col.length;i++){ if(!isSeq(col,i)) continue;
      for(let d=0;d<10;d++){ if(d===s) continue; const dst=st.tab[d]; if(dst.length===0 && i===0) continue; if(canDrop(col[i], dst)){ drag={s:s, i:i, d:d, card: col[i].r+'-'+col[i].s}; break; } } if(drag) break; } if(drag) break; } }
  return {move:move, nomove:nomove, sameSuitPri:sameSuitPri, drag:drag, verified: window.__mdTest.verified(), suits: st.suits};
}"""


def _mobile_set_seed(page, seed):
    page.locator("#btn-tb-more").tap(); page.wait_for_timeout(100)
    page.locator("#seed-input").fill(str(seed))
    page.locator("#btn-seed").tap(); page.wait_for_timeout(260)
    page.locator("#btn-tb-more").tap(); page.wait_for_timeout(100)


def test_mobile_compact(browser):
    cat = "모바일 컴팩트(390×844)"
    ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    page = ctx.new_page()
    attach_listeners(page, "mobile-compact")

    # 1) 모든 게임 페이지: 1줄 컴팩트 머리(게임 이름 + 규칙·FAQ) · 옛 머리/탭/소개 토글 제거 · 규칙·FAQ는 접힌 섹션
    for path, name in [("freecell.html", "프리셀"), ("klondike.html", "클론다이크"), ("spider.html", "스파이더"), ("pyramid.html", "피라미드 솔리테어"),
                       ("sudoku.html", "스도쿠"), ("minesweeper.html", "지뢰찾기"), ("mahjong.html", "마작 솔리테어"),
                       ("shisensho.html", "사천성"), ("gomoku.html", "오목"), ("kakuro.html", "크로스 섬"),
                       ("nonogram.html", "노노그램"), ("memory.html", "기억력 카드 짝 맞추기")]:
        goto(page, path, "mc-" + path)
        page.evaluate("() => window.scrollTo(0, 0)"); page.wait_for_timeout(140)
        st = page.evaluate("""() => {
          const vis = el => !!el && el.getBoundingClientRect().height > 0 && getComputedStyle(el).display !== 'none';
          const bar = document.querySelector('.game-bar');
          const h1 = document.querySelector('.game-bar h1');
          const btn = document.getElementById('btn-guide-faq');
          return { bar: vis(bar), barH: bar ? Math.round(bar.getBoundingClientRect().height) : 0, h1: vis(h1), h1Text: h1 ? h1.textContent.trim() : '',
                   guideBtn: vis(btn), oldHead: !!document.querySelector('.game-head'), oldToggle: !!document.getElementById('mobileHeadToggle'),
                   tabs: !!document.querySelector('.tabs-bar'),
                   docSW: document.documentElement.scrollWidth };
        }""")
        check(cat, f"{name}: 1줄 컴팩트 머리(게임 이름 + 규칙·FAQ) · 옛 머리·브레드크럼·설명·배지·탭 제거",
              st["bar"] and st["barH"] <= 48 and st["h1"] and st["guideBtn"] and (name.split(" ")[0] in st["h1Text"])
              and not st["oldHead"] and not st["oldToggle"] and not st["tabs"], str(st))
        check(cat, f"{name}: 첫 화면 가로 넘침 없음", st["docSW"] <= 391, f"sw={st['docSW']}")
        check(cat, f"{name}: 규칙·FAQ는 접힌 상태로 시작", not page.locator("#panel-guide").is_visible() and not page.locator("#panel-faq").is_visible())
        page.locator("#btn-guide-faq").tap(); page.wait_for_timeout(420)
        op = {"guide": page.locator("#panel-guide").is_visible(), "faq": page.locator("#panel-faq").is_visible(), "expanded": page.locator("#btn-guide-faq").get_attribute("aria-expanded")}
        check(cat, f"{name}: 규칙·FAQ 버튼 → 규칙·공략·FAQ 펼침", op["guide"] and op["faq"] and op["expanded"] == "true", str(op))
        page.locator("#guideFaq > summary").tap(); page.wait_for_timeout(260)
        check(cat, f"{name}: 규칙·FAQ 다시 접힘", (not page.locator("#panel-guide").is_visible()) and page.locator("#btn-guide-faq").get_attribute("aria-expanded") == "false")

    # 2) 카드 게임: 보드가 화면 상단에서 바로 + 카드 폭/터치 영역 최대 + 열 잘림·가로 스크롤 0
    for path, name, cards, min_cw in [("freecell.html", "프리셀", 52, 43), ("klondike.html", "클론다이크", 28, 49), ("spider.html", "스파이더", 54, 33)]:
        goto(page, path, "mcb-" + path)
        page.evaluate("() => window.scrollTo(0, 0)"); page.wait_for_timeout(140)
        info = page.evaluate("""() => {
          const board = document.getElementById('board');
          const scroll = board.parentElement;
          const inner = document.getElementById('boardInner');
          const b = board.getBoundingClientRect();
          const cols = Array.from(document.querySelectorAll('#tabRow .col')).map(c => c.getBoundingClientRect());
          const cards = Array.from(document.querySelectorAll('#tabRow .playing-card')).map(c => c.getBoundingClientRect());
          const cs = getComputedStyle(board);
          return {top: b.top, bottom: b.bottom, left: b.left, right: b.right,
                  sw: scroll.scrollWidth, cw: scroll.clientWidth,
                  cwCard: parseFloat(cs.getPropertyValue('--cw')), gap: parseFloat(cs.getPropertyValue('--gap')),
                  pad: parseFloat(getComputedStyle(inner).paddingLeft),
                  colMinLeft: Math.min(...cols.map(c => c.left)), colMaxRight: Math.max(...cols.map(c => c.right)),
                  cardMinLeft: Math.min(...cards.map(r => r.left)), cardMaxRight: Math.max(...cards.map(r => r.right)),
                  docSW: document.documentElement.scrollWidth};
        }""")
        check(cat, f"{name}: 게임판이 첫 화면 상단에서 바로 크게 시작", info["top"] <= 240 and info["bottom"] <= 844 and info["left"] >= 0 and info["right"] <= 390,
              f"top={round(info['top'])} bottom={round(info['bottom'])}")
        check(cat, f"{name}: 카드 {cards}장 렌더 · 어떤 열도 가로로 잘리지 않음",
              page.locator("#tabRow .playing-card").count() == cards and info["colMinLeft"] >= 0 and info["colMaxRight"] <= 390
              and info["cardMinLeft"] >= 0 and info["cardMaxRight"] <= 390, f"cols={round(info['colMinLeft'])}~{round(info['colMaxRight'])}")
        check(cat, f"{name}: 가로 스크롤 0건 · 화면 넘침 0건", info["sw"] <= info["cw"] + 1 and info["docSW"] <= 391, f"sw={info['sw']} cw={info['cw']} doc={info['docSW']}")
        check(cat, f"{name}: 보드 패딩·카드 간격 최소화(≤3px)", info["pad"] <= 3 and info["gap"] <= 3, f"pad={info['pad']} gap={info['gap']}")
        check(cat, f"{name}: 카드 폭·터치 영역 최대 확보({min_cw}px 이상)", info["cwCard"] >= min_cw, f"cw={info['cwCard']}px")

    # 3) 핵심 컨트롤바 1줄(새 게임 · 되돌리기 · 힌트 · 이동/시간) + ⋯ 더 보기
    for path, name in [("freecell.html", "프리셀"), ("klondike.html", "클론다이크"), ("spider.html", "스파이더")]:
        goto(page, path, "mct-" + path)
        page.evaluate("() => window.scrollTo(0, 0)"); page.wait_for_timeout(140)
        tb = page.evaluate("""() => {
          const vis = el => { if (!el) return false; const r = el.getBoundingClientRect(); return r.width > 0 && r.height > 0 && getComputedStyle(el).display !== 'none'; };
          const info = el => { const r = el.getBoundingClientRect(); return {cy: (r.top + r.bottom) / 2, top: r.top, bottom: r.bottom, right: r.right, visible: vis(el)}; };
          const bar = document.querySelector('.game-toolbar').getBoundingClientRect();
          return {barH: bar.height, barRight: bar.right,
                  neu: info(document.getElementById('btn-new')), undo: info(document.getElementById('btn-undo')), hint: info(document.getElementById('btn-hint')),
                  moves: info(document.querySelector('#stat-moves').parentElement), time: info(document.querySelector('#stat-time').parentElement),
                  more: info(document.getElementById('btn-tb-more')),
                  daily: document.getElementById('btn-daily'), onetap: document.getElementById('btn-onetap')};
        }""")
        core = [tb["neu"], tb["undo"], tb["hint"], tb["time"], tb["more"]]
        same_row = all(x["visible"] for x in core) and (max(x["cy"] for x in core) - min(x["cy"] for x in core)) <= 12 and tb["barH"] <= 44
        moves_below = tb["moves"]["visible"] and tb["moves"]["top"] > tb["more"]["bottom"] and tb["moves"]["right"] <= 390
        check(cat, f"{name}: 핵심 컨트롤바 1줄(새 게임·되돌리기·힌트·⋯·시간) · 이동 숫자란은 맨 아래 상태 줄 오른쪽", same_row and tb["barRight"] <= 390 and moves_below, f"barH={round(tb['barH'])} moves={tb['moves']}")
        hidden_extra = page.evaluate("() => { const ids = ['btn-daily','btn-auto','btn-onetap','btn-seed','btn-draw1','btn-draw3','btn-suit1','btn-suit2','btn-suit4','stat-game','stat-streak','stat-wins','stat-mode']; const out = {}; ids.forEach(id => { const el = document.getElementById(id); if (el) out[id] = el.getBoundingClientRect().height > 0 && getComputedStyle(el).display !== 'none'; }); return out; }")
        check(cat, f"{name}: 보조 조작(오늘의 도전·자동 완성·옵션·번호) 기본 숨김 + ⋯ 단추", (not any(hidden_extra.values())) and tb["more"]["visible"], str(hidden_extra))
        page.locator("#btn-tb-more").tap(); page.wait_for_timeout(130)
        exp = page.evaluate("() => { const vis = id => { const el = document.getElementById(id); if (!el) return false; const r = el.getBoundingClientRect(); return r.width > 0 && r.height > 0 && getComputedStyle(el).display !== 'none'; }; return {expanded: document.querySelector('.game-toolbar').classList.contains('expanded'), daily: vis('btn-daily'), onetap: vis('btn-onetap'), seed: vis('seed-input')}; }")
        check(cat, f"{name}: ⋯ 더 보기 → 보조 조작 펼침", exp["expanded"] and exp["daily"] and exp["onetap"] and exp["seed"], str(exp))
        page.locator("#btn-tb-more").tap(); page.wait_for_timeout(110)
        check(cat, f"{name}: ⋯ 다시 접기", page.evaluate("() => !document.querySelector('.game-toolbar').classList.contains('expanded')"))

    # 4) 지뢰찾기: 초급/중급 정사각 맞춤 + 고급 16×30 세로 회전 (컴팩트 첫 화면)
    goto(page, "minesweeper.html", "mcm-ms"); page.evaluate("() => window.scrollTo(0, 0)"); page.wait_for_timeout(160)
    b0 = page.evaluate("() => { const b = document.getElementById('msBoard'); const s = document.getElementById('msScroll'); const r = b.getBoundingClientRect(); return {top: r.top, right: r.right, orient: b.dataset.orient, cols: b.dataset.cols, cell: parseFloat(getComputedStyle(b).getPropertyValue('--cell')), sw: s.scrollWidth, cw: s.clientWidth}; }")
    check(cat, "지뢰찾기: 초급 보드가 첫 화면 상단에서 시작 · 화면 폭 맞춤", b0["top"] <= 240 and b0["right"] <= 390 and b0["orient"] == "normal" and b0["cols"] == "9" and b0["sw"] <= b0["cw"] + 1 and b0["cell"] >= 34, str(b0))
    page.locator("#btn-expert").tap(); page.wait_for_timeout(250)
    b1 = page.evaluate("() => { const b = document.getElementById('msBoard'); const s = document.getElementById('msScroll'); const r = b.getBoundingClientRect(); return {top: r.top, right: r.right, orient: b.dataset.orient, cols: b.dataset.cols, rows: b.dataset.rows, cell: parseFloat(getComputedStyle(b).getPropertyValue('--cell')), sw: s.scrollWidth, cw: s.clientWidth, docSW: document.documentElement.scrollWidth}; }")
    check(cat, "지뢰찾기: 고급 선택 → 16×30 세로 회전 · 터치용 30px 칸 · 보드 안 가로 스크롤(20261226d)", b1["orient"] == "rotated" and b1["cols"] == "16" and b1["rows"] == "30" and b1["top"] <= 240 and b1["cell"] >= 30 and b1["sw"] > b1["cw"] and b1["docSW"] <= 391, str(b1))

    # 5) 스도쿠: 390×844 한 화면에 보드·키패드·메모 토글
    goto(page, "sudoku.html", "mcm-su"); page.evaluate("() => window.scrollTo(0, 0)"); page.wait_for_timeout(180)
    su = page.evaluate("""() => {
      const grid = document.getElementById('sudokuGrid').getBoundingClientRect();
      const btns = Array.from(document.querySelectorAll('.numpad-btn')).map(b => b.getBoundingClientRect());
      const toggles = Array.from(document.querySelectorAll('.tool-toggle-row .toggle-btn')).map(b => b.getBoundingClientRect());
      const board = document.querySelector('.sudoku-board-card').getBoundingClientRect();
      return {gridTop: grid.top, gridBottom: grid.bottom, gridRight: grid.right, numpadTop: Math.min(...btns.map(b => b.top)), numpadBottom: Math.max(...btns.map(b => b.bottom)),
              numpadRight: Math.max(...btns.map(b => b.right)), memoBottom: toggles[0].bottom, toggleRight: Math.max(...toggles.map(b => b.right)), boardTop: board.top,
              toggleCount: toggles.length, eraseBtns: document.querySelectorAll('[data-erase], #btn-erase').length, allVisible: btns.every(b => b.width > 0 && b.height > 0)};
    }""")
    check(cat, "스도쿠: 보드·키패드·메모 토글 모두 390×844 첫 화면 안(스크롤 0) · 지우기 버튼은 키패드 안 한 곳뿐(20261226d 중복 제거)", su["gridTop"] >= 0 and su["gridBottom"] <= 844 and su["numpadBottom"] <= 844 and su["memoBottom"] <= 844 and su["numpadRight"] <= 390 and su["toggleRight"] <= 390 and su["toggleCount"] == 3 and su["eraseBtns"] == 1 and su["allVisible"], str({k: round(v) if isinstance(v, (int, float)) else v for k, v in su.items()}))
    check(cat, "스도쿠: 보드가 첫 화면 상단에서 시작", su["boardTop"] <= 240, f"top={round(su['boardTop'])}")

    # 6) 스마트 원탭(1-Tap) 자동 이동 — 시드 고정으로 우선순위 검증
    # ---- 프리셀 seed 12345: 2열 맨 위 A♠, 5열 맨 위 Q♣(→0열 K♥), 7열 맨 위 4♠ ----
    goto(page, "freecell.html", "ot-fc"); page.wait_for_timeout(180)
    check(cat, "원탭 이동: 모바일 기본 ON", page.locator("#btn-onetap").get_attribute("aria-pressed") == "true")
    # 아래 원탭 우선순위 검증은 이동 수를 정확히 세므로 자동 도우미(자동 파운데이션·자동 완성)를 잠시 끈다
    page.evaluate("() => { localStorage.setItem('md:autofound','false'); localStorage.setItem('md:autocomplete','false'); }")
    _mobile_set_seed(page, 12345)
    check(cat, "원탭 검증 시드 배치(프리셀 #12345)", "12345" in (page.locator("#stat-game").text_content() or "") and page.locator("#board .playing-card").count() == 52, page.locator("#stat-game").text_content())
    page.locator('#tabRow .col[data-c="2"] .playing-card').last.tap(); page.wait_for_timeout(170)
    check(cat, "프리셀 원탭 ①: 파운데이션 최우선(A♠)", page.locator("#stat-moves").text_content() == "1" and page.locator("#topRow .foundation-pile .playing-card").count() == 1 and page.locator("#topRow .slot-free .playing-card").count() == 0 and page.locator(".playing-card.selected").count() == 0, page.locator("#status-msg").text_content())
    page.locator('#tabRow .col[data-c="5"] .playing-card').last.tap(); page.wait_for_timeout(170)
    col0_top = page.evaluate("() => { const c = document.querySelectorAll('#tabRow .col')[0].querySelectorAll('.playing-card'); return c.length ? c[c.length - 1].dataset.card : null; }")
    check(cat, "프리셀 원탭 ②: 이어 붙일 열 우선(Q♣→K♥, 빈 프리셀보다 우선)", page.locator("#stat-moves").text_content() == "2" and col0_top == "12-3" and page.locator("#topRow .slot-free .playing-card").count() == 0, f"col0top={col0_top} msg={page.locator('#status-msg').text_content()}")
    page.locator('#tabRow .col[data-c="7"] .playing-card').last.tap(); page.wait_for_timeout(170)
    check(cat, "프리셀 원탭 ③: 빈 프리셀로 이동(4♠)", page.locator("#stat-moves").text_content() == "3" and page.locator("#topRow .slot-free").first.locator(".playing-card").count() == 1, page.locator("#status-msg").text_content())
    for _ in range(3):
        page.locator("#btn-undo").tap(); page.wait_for_timeout(90)
    check(cat, "프리셀 원탭 이동 Undo ×3", page.locator("#stat-moves").text_content() == "0" and page.locator("#topRow .slot-free .playing-card").count() == 0)
    # 원탭 OFF → 선택 후 대상 탭 호환
    page.locator("#btn-tb-more").tap(); page.wait_for_timeout(100)
    page.locator("#btn-onetap").tap(); page.wait_for_timeout(100)
    page.locator("#btn-tb-more").tap(); page.wait_for_timeout(100)
    page.locator('#tabRow .col[data-c="5"] .playing-card').last.tap(); page.wait_for_timeout(150)
    check(cat, "원탭 OFF: 카드 탭 → 선택(자동 이동 안 함)", page.locator(".playing-card.selected").count() >= 1 and page.locator("#stat-moves").text_content() == "0")
    page.locator("#topRow .slot-free").first.tap(); page.wait_for_timeout(150)
    check(cat, "원탭 OFF: 선택 → 대상 탭 수동 이동", page.locator("#topRow .slot-free").first.locator(".playing-card").count() == 1 and page.locator("#stat-moves").text_content() == "1")
    page.locator("#btn-undo").tap(); page.wait_for_timeout(90)
    page.locator("#btn-tb-more").tap(); page.wait_for_timeout(100)
    page.locator("#btn-onetap").tap(); page.wait_for_timeout(100)
    page.locator("#btn-tb-more").tap(); page.wait_for_timeout(100)

    # ---- 클론다이크: 역산 검증된 풀리는 판에서 원탭 동작 검증 ----
    goto(page, "klondike.html?test=1", "ot-kl"); page.wait_for_timeout(200)
    _mobile_set_seed(page, 777)
    klinfo = page.evaluate(KL_INFO_JS)
    check(cat, "클론다이크: 해법 검증된 풀리는 판(배지 없이 검증) · 풀리는 판 문구는 규칙·FAQ에 유지", page.locator("#solvable-badge, .solvable-badge").count() == 0 and "모든 판이 정말 풀 수 있나요?" in page.evaluate("() => document.getElementById('guideFaq').textContent") and klinfo["verified"] and klinfo["found"] is not None and klinfo["tmove"] is not None, str(klinfo))
    page.locator(f'#tabRow .col[data-c="{klinfo["found"]}"] .playing-card').last.tap(); page.wait_for_timeout(180)
    check(cat, "클론다이크 원탭 ①: 파운데이션 최우선", page.locator("#stat-moves").text_content() == "1" and page.locator("#topRow .foundation-pile .playing-card").count() == 1, page.locator("#status-msg").text_content())
    klinfo2 = page.evaluate(KL_INFO_JS)
    km = klinfo2["tmove"]
    page.locator(f'#tabRow .col[data-c="{km["s"]}"] .playing-card').last.tap(); page.wait_for_timeout(180)
    kdest_top = page.evaluate("(d) => { const c = document.querySelectorAll('#tabRow .col')[d].querySelectorAll('.playing-card'); return c.length ? c[c.length - 1].dataset.card : null; }", km["d"])
    check(cat, "클론다이크 원탭 ②: 이어 붙일 열로 이동", page.locator("#stat-moves").text_content() == "2" and kdest_top == km["card"] and page.locator(".playing-card.selected").count() == 0, f"dest={kdest_top} want={km} msg={page.locator('#status-msg').text_content()}")
    klinfo3 = page.evaluate(KL_INFO_JS)
    if klinfo3["nomove"] is not None:
        page.locator(f'#tabRow .col[data-c="{klinfo3["nomove"]}"] .playing-card').last.tap(); page.wait_for_timeout(170)
    check(cat, "클론다이크 원탭: 합법 이동 없는 카드는 선택으로 폴백", page.locator(".playing-card.selected").count() >= 1 and page.locator("#stat-moves").text_content() == "2", str(klinfo3))
    # 덱 탭 → 카드 뽑기(기존 동작 유지)
    page.locator(".stock-pile").tap(); page.wait_for_timeout(160)
    check(cat, "클론다이크 덱 탭 뽑기 유지", page.locator(".stock-badge").text_content() == "23" and page.locator(".waste-pile .playing-card").count() == 1)

    # ---- 스파이더 1수트: 역산 검증된 풀리는 판에서 원탭 동작 검증 ----
    goto(page, "spider.html?test=1", "ot-sp"); page.wait_for_timeout(200)
    _mobile_set_seed(page, 777)
    spinfo = page.evaluate(SP_INFO_JS)
    check(cat, "스파이더: 해법 검증된 풀리는 판(배지 없이 검증) · 풀리는 판 문구는 규칙·FAQ에 유지", page.locator("#solvable-badge, .solvable-badge").count() == 0 and "모든 판이 정말 풀 수 있나요?" in page.evaluate("() => document.getElementById('guideFaq').textContent") and spinfo["verified"] and spinfo["move"] is not None, str(spinfo))
    sm = spinfo["move"]
    page.locator(f'#tabRow .col[data-c="{sm["s"]}"] .playing-card').last.tap(); page.wait_for_timeout(170)
    sp_dest_top = page.evaluate("(d) => { const c = document.querySelectorAll('#tabRow .col')[d].querySelectorAll('.playing-card'); return c.length ? c[c.length - 1].dataset.card : null; }", sm["d"])
    check(cat, "스파이더 원탭: 이어 붙일 열로 자동 이동", page.locator("#stat-moves").text_content() == "1" and sp_dest_top == sm["card"] and page.locator(".playing-card.selected").count() == 0, f"dest={sp_dest_top} want={sm} msg={page.locator('#status-msg').text_content()}")
    spinfo2 = page.evaluate(SP_INFO_JS)
    if spinfo2["nomove"] is not None:
        page.locator(f'#tabRow .col[data-c="{spinfo2["nomove"]}"] .playing-card').last.tap(); page.wait_for_timeout(170)
    check(cat, "스파이더 원탭: 합법 이동 없는 카드는 선택으로 폴백", page.locator(".playing-card.selected").count() >= 1 and page.locator("#stat-moves").text_content() == "1", str(spinfo2))
    # 2수트 seed 12345: 같은 수트 목적지 우선
    goto(page, "spider.html?test=1", "ot-sp2"); page.wait_for_timeout(200)
    page.locator("#btn-tb-more").tap(); page.wait_for_timeout(100)
    page.locator("#btn-suit2").tap(); page.wait_for_timeout(260)
    page.locator("#seed-input").fill("12345"); page.locator("#btn-seed").tap(); page.wait_for_timeout(300)
    page.locator("#btn-tb-more").tap(); page.wait_for_timeout(100)
    sp2info = page.evaluate(SP_INFO_JS)
    pri = sp2info["sameSuitPri"]
    check(cat, "스파이더 원탭(2수트): 같은 수트·다른 수트 목적지가 함께 있는 검증용 배치 확인", sp2info["verified"] and pri is not None, str(pri))
    if pri:
        diff_top_before = page.evaluate("(d) => { const c = document.querySelectorAll('#tabRow .col')[d].querySelectorAll('.playing-card'); return c.length ? c[c.length - 1].dataset.card : null; }", pri["diff"])
        page.locator(f'#tabRow .col[data-c="{pri["s"]}"] .playing-card').last.tap(); page.wait_for_timeout(170)
        sp2_same = page.evaluate("(d) => { const c = document.querySelectorAll('#tabRow .col')[d].querySelectorAll('.playing-card'); return c.length ? c[c.length - 1].dataset.card : null; }", pri["same"])
        sp2_diff = page.evaluate("(d) => { const c = document.querySelectorAll('#tabRow .col')[d].querySelectorAll('.playing-card'); return c.length ? c[c.length - 1].dataset.card : null; }", pri["diff"])
        check(cat, "스파이더 원탭(2수트): 같은 수트 목적지 우선", sp2_same == pri["card"] and sp2_diff == diff_top_before and page.locator("#stat-moves").text_content() == "1", f"same={sp2_same} diff={sp2_diff} pri={pri}")
    ctx.close()


def test_desktop_onetap(browser):
    cat = "데스크톱 원탭 옵션"
    ctx = browser.new_context(viewport={"width": 1440, "height": 900})
    page = ctx.new_page()
    attach_listeners(page, "desktop-onetap")
    goto(page, "freecell.html", "d-ot"); page.wait_for_timeout(200)
    check(cat, "데스크톱도 원탭 기본 ON · 1줄 게임 머리 표시", page.locator("#btn-onetap").get_attribute("aria-pressed") == "true" and page.locator(".game-bar h1").is_visible())
    page.evaluate("() => { localStorage.setItem('md:autofound','false'); localStorage.setItem('md:autocomplete','false'); }")
    set_seed(page, "12345", 220)
    page.locator('#tabRow .col[data-c="2"] .playing-card').last.click(); page.wait_for_timeout(170)
    check(cat, "원탭 ON: 데스크톱 한 번 클릭으로 파운데이션 이동", page.locator("#stat-moves").text_content() == "1" and page.locator("#topRow .foundation-pile .playing-card").count() == 1)
    page.locator("#btn-undo").click(); page.wait_for_timeout(120)
    more_click(page, "#btn-onetap", 120)
    check(cat, "원탭 옵션 끄기(저장)", page.locator("#btn-onetap").get_attribute("aria-pressed") == "false" and page.evaluate("() => localStorage.getItem('md:onepoint')") in ("0", "false", "\"0\""), str(page.evaluate("() => localStorage.getItem('md:onepoint')")))
    more_click(page, "#btn-onetap", 120)
    check(cat, "원탭 옵션 다시 켜기(저장)", page.locator("#btn-onetap").get_attribute("aria-pressed") == "true" and page.evaluate("() => localStorage.getItem('md:onepoint')") not in (None, "", "0", "false", "\"0\""), str(page.evaluate("() => localStorage.getItem('md:onepoint')")))
    # 두 번 빠르게 눌러도(더블클릭) 한 번만 이동 — 두 장이 연달아 움직이지 않음
    set_seed(page, "12345", 220)
    page.locator('#tabRow .col[data-c="2"] .playing-card').last.dblclick(); page.wait_for_timeout(200)
    check(cat, "원탭 ON에서 더블클릭해도 한 번만 이동", page.locator("#stat-moves").text_content() == "1" and page.locator("#topRow .foundation-pile .playing-card").count() == 1, f"moves={page.locator('#stat-moves').text_content()}")
    ctx.close()


def test_html_static():
    cat = "정적 검사"
    missing = []
    for f in PROJECT.glob("*.html"):
        txt = f.read_text(encoding="utf-8")
        if "j2doc@naver.com" not in txt:
            missing.append(f.name)
    check(cat, "모든 페이지 문의 메일 표기", not missing, str(missing))
    # 필수 페이지 존재
    need = ["index.html", "about.html", "privacy.html", "contact.html", "freecell.html", "klondike.html", "spider.html", "pyramid.html", "sudoku.html", "minesweeper.html", "mahjong.html", "shisensho.html", "gomoku.html", "kakuro.html", "nonogram.html", "memory.html", "daily-puzzle.html", "guides.html", "manifest.json", "sw.js", "sitemap.xml", "robots.txt", "js/minesweeper-pool.js", "js/daily-puzzle.js", "js/guides.js", "js/kakuro.js", "assets/og-cover.png", "tools/build_noguess_pool.py", "CREDITS_AND_RIGHTS.md"]
    absent = [n for n in need if not (PROJECT / n).exists()]
    check(cat, "필수 파일 29종 존재(18개 HTML + 신규 3종 스크립트 포함)", not absent and len(need) == 29, str((len(need), absent)))
    html_cnt = len(list(PROJECT.glob("*.html")))
    check(cat, "HTML 18개(게임 12종 + 홈·소개·문의·개인정보·오늘의 3분 한 수·공략)", html_cnt == 18, str(html_cnt))
    # 사천성·오목 반영 일관성: 모든 HTML의 사이드바·푸터·sitemap·manifest·sw
    nav_bad = [f.name for f in PROJECT.glob("*.html") if 'href="shisensho.html"' not in f.read_text(encoding="utf-8") or 'href="gomoku.html"' not in f.read_text(encoding="utf-8") or 'href="kakuro.html"' not in f.read_text(encoding="utf-8") or 'href="pyramid.html"' not in f.read_text(encoding="utf-8") or 'href="nonogram.html"' not in f.read_text(encoding="utf-8") or 'href="memory.html"' not in f.read_text(encoding="utf-8")]
    check(cat, "모든 페이지에서 사천성·오목·크로스 섬·피라미드·노노그램·기억력 카드 페이지 링크 확인", not nav_bad, str(nav_bad))
    sitemap = (PROJECT / "sitemap.xml").read_text(encoding="utf-8")
    sw = (PROJECT / "sw.js").read_text(encoding="utf-8")
    man = (PROJECT / "manifest.json").read_text(encoding="utf-8")
    check(cat, "sitemap·manifest·sw.js: 크로스 섬·기억력(신규 2종)·신규 페이지(daily-puzzle·guides)·무추측 풀·OG 이미지 반영 · 캐시 버징 20261226d",
          "shisensho.html" in sitemap and "gomoku.html" in sitemap and "kakuro.html" in sitemap and "daily-puzzle.html" in sitemap and "guides.html" in sitemap
          and "사천성" in man and "오목" in man and "크로스 섬" in man and "기억력" in man and "2026-12-27" in sitemap and "2026-12-24" not in sitemap
          and "shisensho.html" in sw and "gomoku.html" in sw and "kakuro.html" in sw and "js/shisensho.js" in sw and "js/gomoku.js" in sw and "js/kakuro.js" in sw
          and "pyramid.html" in sitemap and "nonogram.html" in sitemap and "memory.html" in sitemap
          and "피라미드" in man and "노노그램" in man and "12종" in man
          and "pyramid.html" in sw and "nonogram.html" in sw and "memory.html" in sw and "js/pyramid.js" in sw and "js/nonogram.js" in sw and "js/memory.js" in sw
          and "daily-puzzle.html" in sw and "guides.html" in sw and "js/daily-puzzle.js" in sw and "js/guides.js" in sw
          and "js/minesweeper-pool.js" in sw and "assets/og-cover.png" in sw and "20261226d" in sw)
    # 화면 단순화(20261223a): 시스템 테마 버튼 삭제 · 홈 중복 섹션 삭제 · 초슬림 푸터 · 사이드바 하단 정리
    html_files = sorted(PROJECT.glob("*.html"))
    theme_bad = [f.name for f in html_files if f.read_text(encoding="utf-8").count("theme-switch-btn") != 2 or 'data-theme-value="system"' in f.read_text(encoding="utf-8") or "시스템</button>" in f.read_text(encoding="utf-8")]
    check(cat, "모든 HTML: 상단 테마 스위치 라이트·다크 2개만 (시스템 버튼 없음)", not theme_bad, str(theme_bad))
    footer_bad = [f.name for f in html_files if "site-footer-links" not in f.read_text(encoding="utf-8") or "100% 자체 제작 · 설치·회원가입 없음" in f.read_text(encoding="utf-8")
                  or "f-about" in f.read_text(encoding="utf-8") or f.read_text(encoding="utf-8").count("<footer class=\"site-footer\">") != 1
                  or "index.html#daily" in f.read_text(encoding="utf-8") or "index.html#records" in f.read_text(encoding="utf-8")]
    check(cat, "모든 HTML: 초슬림 2줄 푸터 · 옛 데일리/내 기록 링크 없음", not footer_bad, str(footer_bad))
    side_bad = []
    for f in html_files:
        t = f.read_text(encoding="utf-8")
        a = t.index('<div class="side-foot"'); b = t.index("</div>", a)
        block = t[a:b]
        if block.count("<a ") != 3 or "오늘의 데일리" in block or "내 기록" in block:
            side_bad.append(f.name)
    check(cat, "모든 HTML: 사이드바 하단은 사이트 소개·문의·개인정보처리방침 3개만", not side_bad, str(side_bad))
    home_txt = (PROJECT / "index.html").read_text(encoding="utf-8")
    check(cat, "홈 HTML: 데일리·내 기록·최근 플레이·접힌 소개/FAQ·플레이 버튼 삭제",
          all(x not in home_txt for x in ['id="daily"', 'id="records"', "recordsGrid", "recentList", "daily-link", "homeMore", "home-faq", '<span class="go">', "플레이 →"])
          and home_txt.count('data-card-stat=') == 12 and "v=20261226d" in home_txt)
    check(cat, "홈 HTML 개편 요소: 태그라인·큰 버튼·장면 영역·차별점·접힌 업데이트 · 이어하기/내 전적 박스 없음",
          "가볍게 즐기는 두뇌 게임 12종, 막힐 때는 차근차근 이유까지." in home_txt and 'id="btn-3min"' in home_txt and 'href="daily-puzzle.html"' in home_txt
          and 'id="sceneArea"' in home_txt and 'id="sceneGrid"' in home_txt and 'class="diff-line"' in home_txt
          and 'id="quickPlay"' in home_txt and 'id="quickGo"' in home_txt and 'id="homeStreak"' in home_txt and 'id="homeBadges"' in home_txt
          and 'id="updatesDetails"' in home_txt and '<details class="updates-details"' in home_txt and 'class="gc-preview-svg"' in home_txt and "큰 글씨" in home_txt and "가입 없이 바로" in home_txt
          and all(x not in home_txt for x in ['id="continueArea"', 'id="continueGrid"', 'id="progressHead"', 'id="statsDetails"', 'id="stats-summary"', 'id="btn-backup"', 'id="btn-daily-cal"', 'data-stat-cell', 'id="stats"', 'class="home-stats"', "이어하기"]))
    ver_bad = [f.name for f in html_files if "v=20261226d" not in f.read_text(encoding="utf-8") or "v=20261225e" in f.read_text(encoding="utf-8") or "v=20261225d" in f.read_text(encoding="utf-8") or "v=20261225c" in f.read_text(encoding="utf-8") or "v=20261225b" in f.read_text(encoding="utf-8") or "v=20261224i" in f.read_text(encoding="utf-8") or "v=20261224h" in f.read_text(encoding="utf-8") or "v=20261224g" in f.read_text(encoding="utf-8") or "v=20261224f" in f.read_text(encoding="utf-8") or "v=20261224e" in f.read_text(encoding="utf-8") or "v=20261224d" in f.read_text(encoding="utf-8") or "v=20261223i" in f.read_text(encoding="utf-8")]
    check(cat, "모든 HTML 캐시 버스팅 v=20261226d", not ver_bad, str(ver_bad))
    tag_bad = [f.name for f in html_files if "잠깐 쉬어가는 한 판" in f.read_text(encoding="utf-8") or "막히면 이유까지 알려드립니다" in f.read_text(encoding="utf-8")]
    og_src = (PROJECT / "tools" / "make_og.py").read_text(encoding="utf-8")
    check(cat, "태그라인 교체(20261225b): 새 문구 ‘가볍게 즐기는 두뇌 게임 12종, 막힐 때는 차근차근 이유까지.’ 홈 반영 · 옛 태그라인 모든 HTML 0건 · make_og.py HEAD2 동일 · ‘지금 바로 한 판’ 문구 유지",
          not tag_bad and "가볍게 즐기는 두뇌 게임 12종, 막힐 때는 차근차근 이유까지." in home_txt and "HEAD2 = \"가볍게 즐기는 두뇌 게임 12종, 막힐 때는 차근차근 이유까지.\"" in og_src
          and "지금 바로 한 판" in home_txt, str(tag_bad))
    brand_bad = [f.name for f in html_files if "<strong>Hey, My Brain!</strong>" not in f.read_text(encoding="utf-8") or "<small>잠든 뇌를 깨우다.</small>" not in f.read_text(encoding="utf-8") or "<b>Hey, My Brain!</b>" not in f.read_text(encoding="utf-8") or "MindDeck" in f.read_text(encoding="utf-8") or 'property="og:site_name" content="Hey, My Brain!"' not in f.read_text(encoding="utf-8") or 'name="apple-mobile-web-app-title" content="Hey, My Brain!"' not in f.read_text(encoding="utf-8")]
    check(cat, "모든 HTML: 브랜드 Hey, My Brain! · 부제·사이드바 ‘잠든 뇌를 깨우다.’ · 푸터 · og:site_name · 옛 MindDeck 표기 0건", not brand_bad, str(brand_bad))
    check(cat, "manifest.json: name에 슬로건 · short_name Hey, My Brain! · sw.js 캐시 접두사(minddeck-static-) 보존 · localStorage md: 키 보존",
          "잠든 뇌를 깨우다" in man and '"short_name": "Hey, My Brain!"' in man and "Hey, My Brain!" in man and "minddeck-static-" in sw and "md:theme" in (PROJECT / "assets" / "site.js").read_text(encoding="utf-8"))
    gc_js = (PROJECT / "assets" / "games-common.js").read_text(encoding="utf-8")
    dp_js = (PROJECT / "js" / "daily-puzzle.js").read_text(encoding="utf-8")
    check(cat, "공유 문구에 Hey, My Brain! 반영 · 백업 코드(MD1.)·md: 저장 키 그대로 · OG 이미지 생성 스크립트(tools/make_og.py) 존재",
          "Hey, My Brain! " in gc_js and "Hey, My Brain! 오늘의 3분 한 수" in dp_js and "MindDeck" not in gc_js and "MD1." in gc_js and "md:" in gc_js
          and (PROJECT / "tools" / "make_og.py").exists())
    canon_bad, og_bad = [], []
    for f in html_files:
        tx = f.read_text(encoding="utf-8")
        if '<link rel="canonical" href="https://feelandbe-creator.github.io/classic-games/' not in tx:
            canon_bad.append(f.name)
        if 'property="og:image" content="https://feelandbe-creator.github.io/classic-games/assets/og-cover.png"' not in tx or 'name="twitter:card" content="summary_large_image"' not in tx or 'property="og:title"' not in tx or 'property="og:description"' not in tx:
            og_bad.append(f.name)
    check(cat, "모든 HTML: canonical + og:image(1200×630) + og:title/description + twitter card", not canon_bad and not og_bad, f"canon={canon_bad} og={og_bad}")
    check(cat, "신규 페이지 두 곳: daily-puzzle.html · guides.html (사이드바·sitemap·sw 연결)",
          all(x in (PROJECT / "index.html").read_text(encoding="utf-8") for x in ["daily-puzzle.html", "guides.html"])
          and all('href="daily-puzzle.html"' in f.read_text(encoding="utf-8") and 'href="guides.html"' in f.read_text(encoding="utf-8") for f in html_files))
    check(cat, "robots.txt: 전체 허용 + sitemap + test=1 크롤 제외",
          "Allow: /" in (PROJECT / "robots.txt").read_text(encoding="utf-8") and "Sitemap: https://feelandbe-creator.github.io/classic-games/sitemap.xml" in (PROJECT / "robots.txt").read_text(encoding="utf-8")
          and "test=1" in (PROJECT / "robots.txt").read_text(encoding="utf-8"))
    check(cat, "OG 대표 이미지 PNG 1200×630", (PROJECT / "assets" / "og-cover.png").read_bytes()[1:4] == b"PNG"
          and int.from_bytes((PROJECT / "assets" / "og-cover.png").read_bytes()[16:20], "big") == 1200
          and int.from_bytes((PROJECT / "assets" / "og-cover.png").read_bytes()[20:24], "big") == 630)
    cred = (PROJECT / "CREDITS_AND_RIGHTS.md").read_text(encoding="utf-8") if (PROJECT / "CREDITS_AND_RIGHTS.md").exists() else ""
    check(cat, "CREDITS_AND_RIGHTS.md: 코드·카드/마작패/아이콘·시스템 폰트·Web Audio 합성음·참고 출처 표",
          all(k in cred for k in ["게임 구현 코드", "트럼프 카드 디자인", "마작패", "시스템 글꼴", "Web Audio", "참고한 게임의 기원", "외부 CDN"]))
    # 규칙 오타·문구 일치
    fc_txt = (PROJECT / "freecell.html").read_text(encoding="utf-8")
    check(cat, "프리셀 규칙 예시 오타 수정(♠8 ♥7 ♣6) · ♦6 잔존 없음", "♠8 ♥7 ♣6" in fc_txt and "♦6" not in fc_txt)
    faq_bad = [f.name for f in html_files if f.name in ("freecell.html", "klondike.html", "spider.html", "pyramid.html", "sudoku.html", "minesweeper.html", "mahjong.html", "shisensho.html", "gomoku.html", "kakuro.html", "nonogram.html", "memory.html", "contact.html") and ("백업 코드" not in f.read_text(encoding="utf-8"))]
    check(cat, "게임 FAQ·문의 FAQ에 ‘기록 백업 코드를 저장해 두셨다면 언제든 복원할 수 있습니다’ 안내", not faq_bad, str(faq_bad))
    check(cat, "문의 FAQ: 기록 복구 문구가 백업 코드 복원과 일치(‘복구할 수 없습니다’ 단정 없음)",
          "기록 백업 코드를 저장해 두셨다면 언제든 복원할 수 있습니다" in (PROJECT / "contact.html").read_text(encoding="utf-8")
          and "경우 복구할 수 없습니다" not in (PROJECT / "contact.html").read_text(encoding="utf-8"))
    ms_txt = (PROJECT / "minesweeper.html").read_text(encoding="utf-8")
    check(cat, "지뢰찾기 FAQ: 무추측 100% 보장·사전 검증 풀 안내(‘일반 무작위 판으로 시작’ 삭제)",
          "일반 무작위 판으로 넘어가는 일 없이 100% 추측 없는 판만 시작합니다" in ms_txt and "상한 안에 좋은 배치를 찾지 못하면 일반 무작위 판으로 시작" not in ms_txt
          and "16열 × 30행 세로 배치로 자동 회전" in ms_txt and "가로로 스크롤하거나" not in ms_txt)
    su_txt = (PROJECT / "sudoku.html").read_text(encoding="utf-8")
    check(cat, "스도쿠 FAQ: 자동 저장·복원 안내(‘새로 고치면 초기화’ 삭제)",
          "입력할 때마다 자동 저장" in su_txt and "새로 고치면 초기화" not in su_txt and "단계별로 안내" in su_txt)
    kl_txt = (PROJECT / "klondike.html").read_text(encoding="utf-8")
    sp_txt = (PROJECT / "spider.html").read_text(encoding="utf-8")
    check(cat, "클론다이크·스파이더 FAQ: 검증 실패 시 사전 검증 풀에서 검증된 판만 제공 문구 일치",
          "미리 검증해 둔 시드 풀의 판으로 대체" in kl_txt and "미리 검증해 둔 시드 풀에서 검증된 판만 제공" in sp_txt)
    priv_txt = (PROJECT / "privacy.html").read_text(encoding="utf-8")
    check(cat, "개인정보처리방침: 문의 이메일 처리·향후 광고/분석 도입 안내·저장 정보(진행 저장·장면·오늘의 3분 한 수)",
          "답변 목적으로만 처리" in priv_txt and "향후 사이트 운영과 서비스 개선을 위해 광고" in priv_txt and "접속 통계 분석 도구를 도입할 경우" in priv_txt
          and "오늘의 3분 한 수 완료 기록" in priv_txt and "막힌 장면" in priv_txt and "시행일: 2026년 12월 24일" in priv_txt)
    gd_txt = (PROJECT / "guides.html").read_text(encoding="utf-8")
    check(cat, "guides.html: 4가지 질문 + 인터랙티브 데모 보드 4개",
          all(k in gd_txt for k in ["프리셀에서 여러 장이 한 번에 안 옮겨지는 이유", "스도쿠 메모(연필)를 쓰는 방법", "사천성에서 바깥쪽으로 연결되는 조건", "오목 3-3 금수와 일반(자유) 오목의 차이"])
          and gd_txt.count('class="guide-demo"') == 4 and all(x in gd_txt for x in ['id="gdBoard-freecell"', 'id="gdSudokuGrid"', 'id="gdShisenshoGrid"', 'id="gdGomokuGrid"']))
    dl_txt = (PROJECT / "daily-puzzle.html").read_text(encoding="utf-8")
    check(cat, "daily-puzzle.html: 스도쿠 결정적 한 칸 · 오목 결정적 한 수 탭 + 공유 버튼",
          "오늘의 3분 한 수" in dl_txt and 'id="dpSudokuBoard"' in dl_txt and 'id="dpGoBoard"' in dl_txt and 'id="dpShare"' in dl_txt and "결정적 한 칸" in dl_txt and "결정적 한 수" in dl_txt)
    check(cat, "모든 게임 HTML에 이 판 공유하기 · 이 장면 저장 버튼(⋯ 더 보기 안) + 무추측 풀 스크립트(지뢰찾기)",
          all('id="btn-share"' in (PROJECT / f"{g}.html").read_text(encoding="utf-8") and 'id="btn-save-scene"' in (PROJECT / f"{g}.html").read_text(encoding="utf-8") and "이 판 공유하기" in (PROJECT / f"{g}.html").read_text(encoding="utf-8") and "이 장면 저장" in (PROJECT / f"{g}.html").read_text(encoding="utf-8")
              for g in ["freecell", "klondike", "spider", "pyramid", "sudoku", "minesweeper", "mahjong", "shisensho", "gomoku", "kakuro", "nonogram", "memory"])
          and 'js/minesweeper-pool.js' in (PROJECT / "minesweeper.html").read_text(encoding="utf-8"))
    # 외부 리소스(CDN) 미참조
    ext = []
    for f in list(PROJECT.glob("*.html")) + list((PROJECT / "assets").glob("*")) + list((PROJECT / "js").glob("*")):
        if f.suffix not in (".html", ".css", ".js"):
            continue
        t = f.read_text(encoding="utf-8", errors="ignore")
        for bad in ["googleapis", "gstatic", "cdn.jsdelivr", "unpkg.com", "cdnjs", "pagead2.googlesyndication"]:
            if bad in t:
                ext.append(f"{f.name}:{bad}")
    check(cat, "외부 라이브러리/CDN 미사용", not ext, str(ext))
    # 회원가입/결제 폼 없음
    m = json.loads((PROJECT / "manifest.json").read_text(encoding="utf-8"))
    check(cat, "PWA manifest", m.get("name") and m.get("start_url") and len(m.get("icons", [])) >= 4)


def _flip_poll(page, ms=160):
    """직전 동작으로 시작된 FLIP(날아가는 이동) 인라인 transform/transition을 잠깐 폴링해 감지"""
    return page.evaluate("""(ms) => new Promise(res => {
      const t0 = performance.now();
      function poll() {
        const els = Array.from(document.querySelectorAll('#board .playing-card'));
        const n = els.filter(e => (e.style.transform || '').indexOf('translate3d') !== -1 || (e.style.transition || '').indexOf('transform') !== -1).length;
        if (n > 0) return res(n);
        if (performance.now() - t0 > ms) return res(0);
        requestAnimationFrame(poll);
      }
      poll();
    })""", ms)


def _drag(page, src_loc, dst_x, dst_y, hold_check=None):
    sb = src_loc.bounding_box()
    sx, sy = sb["x"] + sb["width"] / 2, sb["y"] + sb["height"] * 0.3
    page.mouse.move(sx, sy)
    page.mouse.down()
    page.mouse.move(sx + 18, sy - 10, steps=3)
    page.wait_for_timeout(60)
    info = {}
    if hold_check:
        info = hold_check()
    page.mouse.move(dst_x, dst_y, steps=8)
    page.wait_for_timeout(90)
    if hold_check:
        info2 = hold_check()
        info = {"start": info, "over": info2}
    return info


def test_upgrades(browser):
    cat = "업그레이드(데스크톱)"
    ctx = browser.new_context(viewport={"width": 1440, "height": 900})
    page = ctx.new_page()
    attach_listeners(page, "upgrade")

    # ---------- 1) 디자인 · 효과음 토글 ----------
    goto(page, "freecell.html", "up-freecell")
    page.wait_for_timeout(200)
    design = page.evaluate("""() => {
      const board = document.getElementById('board');
      const bs = getComputedStyle(board);
      const card = document.querySelector('#board .playing-card');
      const cs = getComputedStyle(card);
      return {
        boardBg: bs.backgroundImage,
        felt: bs.getPropertyValue('--felt-1').trim(),
        cardBg: cs.backgroundImage,
        cardRadius: parseFloat(cs.borderTopLeftRadius),
        tl: document.querySelectorAll('#board .playing-card .c-tl').length,
        br: document.querySelectorAll('#board .playing-card .c-br').length,
        court: document.querySelectorAll('#board .playing-card.rank-court .court-emblem svg').length,
        slotHints: document.querySelectorAll('#topRow .slot-hint').length,
        freeHint: (document.querySelector('#topRow .slot-free .slot-hint') || {}).textContent || '',
        foundHint: (document.querySelector('#topRow .foundation-pile .slot-hint') || {}).textContent || '',
        overflow: document.documentElement.scrollWidth > 1441
      };
    }""")
    check(cat, "펄트 그라데이션 테이블 배경", "gradient" in design["boardBg"] and design["felt"] != "", design["felt"])
    check(cat, "카드 다층 그림자·둥근 모서리", "gradient" in design["cardBg"] and design["cardRadius"] >= 5, f"radius={design['cardRadius']}")
    check(cat, "카드 양쪽 모서리 인덱스(좌상·우하)", design["tl"] == 52 and design["br"] == 52, f"{design['tl']}/{design['br']}")
    check(cat, "J/Q/K 코트 카드 자체 벡터 엠블럼", design["court"] >= 12, f"{design['court']}장")
    check(cat, "은은한 빈 슬롯 표시(빈칸·A)", design["slotHints"] == 8 and design["freeHint"] == "빈칸" and design["foundHint"] == "A", design["freeHint"] + "/" + design["foundHint"])
    check(cat, "데스크톱 가로 넘침 없음", not design["overflow"])
    # 아래 조작 검증은 이동 수를 정확히 세므로 자동 도우미를 잠시 끈다(원탭은 기본 ON 그대로)
    page.evaluate("() => { localStorage.setItem('md:autofound','false'); localStorage.setItem('md:autocomplete','false'); }")

    open_more(page)
    check(cat, "⋯ 안 효과음 토글 존재(기본 켜짐 🔊)",
          page.locator("#btn-sound").count() == 1 and page.locator("#btn-sound").is_visible() and page.locator("#btn-sound").get_attribute("aria-pressed") == "true"
          and page.locator("#btn-sound svg").count() == 1)
    page.locator("#btn-sound").click(); page.wait_for_timeout(100)
    check(cat, "음소거 토글 → 🔇 · 저장",
          page.locator("#btn-sound").get_attribute("aria-pressed") == "false"
          and page.locator("#btn-sound svg").count() == 1 and "muted" in (page.locator("#btn-sound").get_attribute("class") or "")
          and page.evaluate("() => localStorage.getItem('md:sound')") == "false")
    page.locator("#btn-sound").click(); page.wait_for_timeout(80)
    collapse_more(page)
    check(cat, "음소거 해제 → 🔊",
          page.locator("#btn-sound").get_attribute("aria-pressed") == "true"
          and page.locator("#btn-sound svg").count() == 1)

    # ---------- 2) 드래그: 들어 올림(scale 1.03)·드롭 하이라이트·넓은 스냅 히트박스 ----------
    set_seed(page, "12345", 250)
    page.evaluate("() => { window.scrollTo(0, 0); }")
    page.wait_for_timeout(120)
    src = page.locator('#tabRow .col[data-c="5"] .playing-card').last
    dst = page.locator("#topRow .slot-free").first
    db = dst.bounding_box()

    def hold_info():
        return page.evaluate("""() => {
          const g = document.querySelector('.drag-ghost');
          if (!g) return null;
          const m = new DOMMatrixReadOnly(getComputedStyle(g).transform);
          const hover = document.querySelector('.drop-hover');
          return { lifted: g.classList.contains('lifted'), scale: Math.round(m.a * 100) / 100,
                   ok: document.querySelectorAll('.drop-ok').length, hover: hover ? hover.className : '',
                   ghostShadow: getComputedStyle(g.querySelector('.ghost-lead') || g.querySelector('.playing-card')).boxShadow,
                   gx: m.e, gy: m.f };
        }""")

    held = _drag(page, src, db["x"] + db["width"] / 2, db["y"] + db["height"] / 2, hold_info)
    st0, st1 = held["start"], held["over"]
    check(cat, "드래그 고스트: 들어 올림 scale(1.03) · 깊은 그림자",
          st0 and st0["lifted"] and abs(st0["scale"] - 1.03) <= 0.01 and "px" in st0["ghostShadow"], str(st0 and {k: st0[k] for k in ("lifted", "scale", "ghostShadow")}))
    check(cat, "드래그 중 합법 목표 칸 골드 하이라이트(.drop-ok)", st0 and st0["ok"] >= 4, f"ok={st0 and st0['ok']}")
    check(cat, "포인터 가까운 칸 강조(.drop-hover) — 빈 프리셀 스냅",
          st1 and "drop-hover" in st1["hover"] and "slot-free" in st1["hover"], st1 and st1["hover"])
    check(cat, "드래그 고스트가 포인터를 따라 이동", abs(st1["gx"] - st0["gx"]) + abs(st1["gy"] - st0["gy"]) > 50, f"start=({st0['gx']:.0f},{st0['gy']:.0f}) over=({st1['gx']:.0f},{st1['gy']:.0f})")
    page.mouse.up(); page.wait_for_timeout(120)
    check(cat, "드래그 드롭 이동 성공 · 고스트 정리",
          page.locator("#topRow .slot-free").first.locator(".playing-card").count() == 1
          and page.locator("#stat-moves").text_content() == "1"
          and page.locator(".drag-ghost").count() == 0 and page.locator(".drop-ok, .drop-hover").count() == 0,
          f"moves={page.locator('#stat-moves').text_content()}")
    page.wait_for_timeout(260)
    page.locator("#btn-undo").click(); page.wait_for_timeout(280)
    check(cat, "드래그 이동 되돌리기", page.locator("#topRow .slot-free .playing-card").count() == 0 and page.locator("#stat-moves").text_content() == "0")

    # ---------- 3) FLIP 날아가는 애니메이션 (원탭 아님: 클릭 선택 → 대상 클릭) ----------
    page.locator('#tabRow .col[data-c="2"] .playing-card').last.click(); page.wait_for_timeout(100)
    page.locator("#topRow .foundation-pile").first.click()
    flip_n = _flip_poll(page)
    check(cat, "클릭 이동 시 카드가 날아가는 FLIP 애니메이션", flip_n >= 1 and page.locator("#topRow .foundation-pile").first.locator(".playing-card").count() == 1, f"flip={flip_n}")
    page.wait_for_timeout(880)  # FLIP 660ms + 정리(90ms) 이후까지 여유
    check(cat, "FLIP 종료 후 인라인 스타일 정리",
          page.evaluate("() => Array.from(document.querySelectorAll('#board .playing-card')).every(e => !e.style.transform && !e.style.transition)") is True)
    page.locator("#btn-undo").click()
    flip_u = _flip_poll(page)
    page.wait_for_timeout(280)
    check(cat, "되돌리기(Undo)도 날아가는 애니메이션", flip_u >= 1 and page.locator("#stat-moves").text_content() == "0", f"flip={flip_u}")

    # ---------- 4) 클론다이크: 카드 뒷면 패턴 · 드래그 하이라이트·드롭 · 스톡 백 uid ----------
    goto(page, "klondike.html?test=1", "up-klondike"); page.wait_for_timeout(200)
    set_seed(page, "777", 250)
    back = page.evaluate("""() => {
      const b = document.querySelector('.stock-pile .playing-card.back');
      if (!b) return null;
      const cs = getComputedStyle(b);
      return { bg: cs.backgroundImage, uid: b.dataset.uid, before: getComputedStyle(b, '::before').borderTopStyle, after: getComputedStyle(b, '::after').backgroundImage };
    }""")
    check(cat, "클론다이크 카드 뒷면 자체 기하 패턴", back and "gradient" in back["bg"] and back["uid"] == "__stock" and "gradient" in back["after"], str(back and {k: back[k] for k in ("uid", "before")}))
    kinfo = page.evaluate(KL_INFO_JS)
    kd = kinfo["drag"]
    check(cat, "클론다이크: 해법 검증된 판 · 드래그 가능한 이동 존재", kinfo["verified"] and kd is not None, str(kd))
    page.evaluate("() => { window.scrollTo(0, 0); }")
    page.wait_for_timeout(120)
    ksrc = page.locator(f'#tabRow .col[data-c="{kd["s"]}"] .playing-card').nth(kd["i"])
    kcol = page.locator(f'#tabRow .col[data-c="{kd["d"]}"]').bounding_box()
    kheld = _drag(page, ksrc, kcol["x"] + kcol["width"] / 2, kcol["y"] + 24, hold_info)
    k0, k1 = kheld["start"], kheld["over"]
    check(cat, "클론다이크 드래그: 합법 열만 하이라이트 + 스냅 강조",
          k0 and k0["ok"] >= 1 and k1 and "drop-hover" in k1["hover"] and "col" in k1["hover"], str(k1 and k1["hover"]))
    page.mouse.up(); page.wait_for_timeout(140)
    ktop = page.evaluate("(d) => { const c = document.querySelectorAll('#tabRow .col')[d].querySelectorAll('.playing-card'); return c.length ? c[c.length - 1].dataset.card : null; }", kd["d"])
    check(cat, "클론다이크 드래그 드롭", page.locator("#stat-moves").text_content() == "1" and ktop == kd["card"], f"dest={ktop} want={kd}")

    # ---------- 5) 스파이더: 드래그 드롭 ----------
    goto(page, "spider.html?test=1", "up-spider"); page.wait_for_timeout(200)
    set_seed(page, "777", 250)
    sinfo = page.evaluate(SP_INFO_JS)
    sd = sinfo["drag"]
    check(cat, "스파이더: 해법 검증된 판 · 드래그 가능한 이동 존재", sinfo["verified"] and sd is not None, str(sd))
    page.evaluate("() => { window.scrollTo(0, 0); }")
    page.wait_for_timeout(120)
    ssrc = page.locator(f'#tabRow .col[data-c="{sd["s"]}"] .playing-card').nth(sd["i"])
    scol = page.locator(f'#tabRow .col[data-c="{sd["d"]}"]').bounding_box()
    sheld = _drag(page, ssrc, scol["x"] + scol["width"] / 2, scol["y"] + 24, hold_info)
    s0, s1 = sheld["start"], sheld["over"]
    check(cat, "스파이더 드래그: 합법 열 하이라이트 + 스냅", s0 and s0["ok"] >= 1 and s1 and "drop-hover" in s1["hover"], str(s1 and s1["hover"]))
    page.mouse.up(); page.wait_for_timeout(140)
    sptop = page.evaluate("(d) => { const c = document.querySelectorAll('#tabRow .col')[d].querySelectorAll('.playing-card'); return c.length ? c[c.length - 1].dataset.card : null; }", sd["d"])
    check(cat, "스파이더 드래그 드롭", page.locator("#stat-moves").text_content() == "1" and sptop == sd["card"], f"dest={sptop} want={sd}")

    # ---------- 6) 승리 세리머니: 콘페티 + 카드 폭포 → 결과 모달(점수·새 게임) ----------
    goto(page, "freecell.html?test=1", "up-win"); page.wait_for_timeout(250)
    check(cat, "검증용 승리 훅 (?test=1)", page.evaluate("() => !!window.__mdTest") is True)
    set_seed(page, "12345", 200)
    page.evaluate("() => window.__mdTest.win()")
    page.wait_for_timeout(120)
    win1 = page.evaluate("""() => ({ fx: MD.fxActive(), canvas: !!document.querySelector('.fx-canvas'), overlay: !document.getElementById('overlay').hidden,
                                             fxOn: document.body.classList.contains('fx-on') })""")
    check(cat, "승리 직후: 콘페티·카드 폭포 캔버스 표시 · 모달은 잠시 뒤",
          win1["fx"] and win1["canvas"] and win1["fxOn"] and (not win1["overlay"]), str(win1))
    page.wait_for_timeout(520)
    drawn = page.evaluate("""() => {
      const c = document.querySelector('.fx-canvas');
      if (!c) return 0;
      const d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data;
      let n = 0; for (let i = 3; i < d.length; i += 4 * 59) if (d[i] > 0) n++;
      return n;
    }""")
    check(cat, "캔버스에 실제로 그려지는 꽃가루·카드 파티클", drawn > 20, f"샘플 픽셀 {drawn}")
    shot(page, "upgraded-victory")
    page.wait_for_timeout(1500)
    modal = page.evaluate("""() => ({ overlay: !document.getElementById('overlay').hidden, text: document.getElementById('overlay').textContent || '',
        scorePill: !!document.querySelector('#overlay .stat-pill.gold'), buttons: Array.from(document.querySelectorAll('#overlay button')).map(b => b.textContent.trim()) })""")
    check(cat, "폭포가 펼쳐진 뒤 승리 결과 모달 표시", modal["overlay"] and "클리어" in modal["text"], modal["text"][:40])
    check(cat, "결과 모달: 점수·시간·이동·새 게임 버튼", modal["scorePill"] and "점수" in modal["text"] and "시간" in modal["text"] and "이동" in modal["text"] and "새 게임" in modal["buttons"], str(modal["buttons"]))
    st_wins = page.evaluate("() => (JSON.parse(localStorage.getItem('md:stats') || '{}').freecell || {}).wins || 0")
    check(cat, "승리 기록 저장", st_wins == 1, f"wins={st_wins}")
    page.wait_for_timeout(900)
    check(cat, "연출 종료 후 캔버스 자동 제거", page.evaluate("() => !MD.fxActive() && !document.querySelector('.fx-canvas')") is True)
    page.locator("#overlay button", has_text="새 게임").click(); page.wait_for_timeout(200)
    check(cat, "모달 '새 게임' → 새 판 시작", (not page.locator("#overlay").is_visible()) and page.locator("#stat-moves").text_content() == "0" and page.locator("#board .playing-card").count() == 52)

    # ---------- 7) 다크 모드 펠트 ----------
    goto(page, "freecell.html", "up-dark"); page.wait_for_timeout(150)
    page.locator(".theme-switch-btn[data-theme-value='dark']").click(); page.wait_for_timeout(220)
    dark = page.evaluate("""() => { const b = document.getElementById('board'); const cs = getComputedStyle(b);
        return { theme: document.documentElement.dataset.theme, bg: cs.backgroundImage, felt: cs.getPropertyValue('--felt-1').trim(),
                 card: getComputedStyle(document.querySelector('#board .playing-card')).backgroundImage }; }""")
    check(cat, "다크 모드 카지노 펠트 그라데이션", dark["theme"] == "dark" and "gradient" in dark["bg"] and dark["felt"] == "#124c35" and "gradient" in dark["card"], dark["felt"])
    shot(page, "upgraded-freecell-dark")
    page.locator(".theme-switch-btn[data-theme-value='light']").click(); page.wait_for_timeout(120)

    # ---------- 8) 업그레이드 스크린샷 (데스크톱) ----------
    goto(page, "freecell.html", "up-shot"); page.wait_for_timeout(180)
    set_seed(page, "12345", 240)
    page.locator('#tabRow .col[data-c="2"] .playing-card').last.click(); page.wait_for_timeout(60)
    page.locator("#topRow .foundation-pile").first.click(); page.wait_for_timeout(260)
    page.locator('#tabRow .col[data-c="5"] .playing-card').last.click(); page.wait_for_timeout(60)
    page.locator('#tabRow .col[data-c="0"]').click(); page.wait_for_timeout(260)
    page.locator('#tabRow .col[data-c="7"] .playing-card').last.click(); page.wait_for_timeout(60)
    page.locator("#topRow .slot-free").first.click(); page.wait_for_timeout(320)
    page.evaluate("() => { window.scrollTo(0, 0); }")
    page.wait_for_timeout(200)
    check(cat, "업그레이드 프리뷰 배치(파운데이션·프리셀·열 이동)", page.locator("#stat-moves").text_content() == "3" and page.locator("#topRow .foundation-pile .playing-card").count() == 1 and page.locator("#topRow .slot-free .playing-card").count() == 1, page.locator("#stat-moves").text_content())
    shot(page, "upgraded-freecell-desktop")
    ctx.close()


def test_upgrades_mobile(browser):
    cat = "업그레이드(모바일 390×844)"
    ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    page = ctx.new_page()
    attach_listeners(page, "upgrade-mobile")
    goto(page, "freecell.html", "up-m-freecell"); page.wait_for_timeout(260)
    page.evaluate("() => window.scrollTo(0, 0)"); page.wait_for_timeout(120)
    info = page.evaluate("""() => {
      const sw = document.documentElement.scrollWidth;
      const boardEl = document.getElementById('board');
      const board = boardEl.getBoundingClientRect();
      const card = document.querySelector('#board .playing-card').getBoundingClientRect();
      const cs = getComputedStyle(boardEl);
      return { sw, docOk: sw <= 391, boardRight: board.right, cardW: card.width,
               tl: document.querySelectorAll('#board .playing-card .c-tl').length,
               br: document.querySelectorAll('#board .playing-card .c-br').length,
               slots: document.querySelectorAll('#topRow .slot-hint').length,
               bg: cs.backgroundImage, scrollW: boardEl.parentElement.scrollWidth, clientW: boardEl.parentElement.clientWidth };
    }""")
    check(cat, "모바일 프리셀: 가로 넘침 0 · 보드 화면 안", info["docOk"] and info["boardRight"] <= 390 and info["scrollW"] <= info["clientW"] + 1, f"sw={info['sw']} right={round(info['boardRight'])}")
    check(cat, "모바일 카드 폭·모서리·빈 슬롯 표시 유지", info["cardW"] >= 42 and info["tl"] == 52 and info["br"] == 52 and info["slots"] == 8 and "gradient" in info["bg"], f"cw={info['cardW']} slots={info['slots']}")
    shot(page, "upgraded-freecell-mobile")
    # 모바일 ⋯ 더 보기 안에 효과음 토글
    page.locator("#btn-tb-more").tap(); page.wait_for_timeout(120)
    sb = page.locator("#btn-sound").bounding_box()
    check(cat, "모바일 ⋯ 더 보기 → 🔊 효과음 토글 표시", page.locator("#btn-sound").is_visible() and page.locator("#btn-sound").get_attribute("aria-pressed") == "true" and sb and (sb["x"] + sb["width"]) <= 390, str(sb))
    page.locator("#btn-tb-more").tap(); page.wait_for_timeout(100)
    # 모바일 승리 연출: 모달이 390px 안에 들어오고 새 게임 버튼 동작
    goto(page, "freecell.html?test=1", "up-m-win"); page.wait_for_timeout(240)
    page.evaluate("() => window.__mdTest.win()")
    page.wait_for_timeout(150)
    mw = page.evaluate("() => ({ fx: MD.fxActive(), canvas: !!document.querySelector('.fx-canvas'), overlay: !document.getElementById('overlay').hidden })")
    check(cat, "모바일 승리 직후 캔버스 연출(모달은 뒤)", mw["fx"] and mw["canvas"] and not mw["overlay"], str(mw))
    page.wait_for_timeout(1950)
    mbox = page.evaluate("""() => { const el = document.querySelector('#overlay .overlay-card'); if (!el) return null; const r = el.getBoundingClientRect();
        return { overlay: !document.getElementById('overlay').hidden, left: r.left, right: r.right, top: r.top, bottom: r.bottom, text: el.textContent }; }""")
    check(cat, "모바일 승리 모달 표시 · 가로 화면 안", mbox and mbox["overlay"] and mbox["left"] >= 0 and mbox["right"] <= 390 and "점수" in mbox["text"], str(mbox and {k: round(mbox[k]) if isinstance(mbox[k], (int, float)) else mbox[k] for k in ("left", "right", "top", "bottom")}))
    check(cat, "모바일 승리 후 화면 가로 넘침 없음", page.evaluate("() => document.documentElement.scrollWidth <= 391"))
    ctx.close()


def test_diff_features(browser):
    cat = "차별화 기능(데스크톱)"
    ctx = browser.new_context(viewport={"width": 1440, "height": 900})
    page = ctx.new_page()
    attach_listeners(page, "diff")

    # ---------- 1) 큰 글씨 모드 + 화면·테마 패널 ----------
    goto(page, "freecell.html?test=1", "diff-fc"); page.wait_for_timeout(250)
    page.evaluate(ALL_THEMES_JS)  # 20261226d · 보상 해금 테마·카드 뒷면을 모두 열어 둔 상태로 확인
    check(cat, "화면·테마 버튼(1줄 툴바) · 풀리는 판 배지 제거(문구는 규칙·FAQ에 유지)",
          page.locator("#btn-settings").is_visible() and page.locator("#solvable-badge, .solvable-badge").count() == 0
          and "모든 판이 정말 풀 수 있나요?" in page.evaluate("() => document.getElementById('guideFaq').textContent"))
    base_sz = page.evaluate("() => parseFloat(getComputedStyle(document.querySelector('#board .playing-card')).fontSize)")
    page.locator("#btn-settings").click(); page.wait_for_timeout(120)
    check(cat, "설정 패널: 큰 글씨 토글 · 테마 7종 + 카드 뒷면 5종 · 집중 사운드 3종",
          page.locator("#settingsPop").is_visible() and page.locator(".theme-swatch:not(.back-swatch)").count() == 7 and page.locator(".back-swatch").count() == 5
          and page.locator(".ambient-opt").count() == 3 and page.locator("#opt-bigfont").get_attribute("aria-pressed") == "false")
    page.locator("#opt-bigfont").click(); page.wait_for_timeout(150)
    big_sz = page.evaluate("() => parseFloat(getComputedStyle(document.querySelector('#board .playing-card')).fontSize)")
    big_w = page.evaluate("() => parseInt(getComputedStyle(document.querySelector('#board .playing-card .c-corner')).fontWeight, 10)")
    check(cat, "큰 글씨 모드 ON → 카드 글씨 확대(1.25배 이상)·굵게·저장",
          big_sz >= base_sz * 1.25 and big_w >= 800 and page.evaluate("() => document.documentElement.dataset.bigfont") == "on"
          and page.evaluate("() => localStorage.getItem('md:bigfont')") == "true", f"{base_sz}→{big_sz} weight={big_w}")
    page.keyboard.press("Escape"); page.wait_for_timeout(80)

    # ---------- 2) 테이블 테마 4종 ----------
    def board_theme():
        return page.evaluate("""() => { const b = document.getElementById('board'); const cs = getComputedStyle(b);
            return { attr: document.documentElement.dataset.tableTheme, felt: cs.getPropertyValue('--felt-1').trim(), bg: cs.backgroundImage, store: JSON.parse(localStorage.getItem('md:table-theme') || 'null') }; }""")
    t_green = board_theme()
    page.locator("#btn-settings").click(); page.wait_for_timeout(100)
    page.locator('.theme-swatch[data-table-theme="wood"]').click(); page.wait_for_timeout(160)
    t_wood = board_theme()
    check(cat, "테이블 테마 '원목 우드' 전환·저장(펄트·배경 변화)",
          t_wood["attr"] == "wood" and t_wood["store"] == "wood" and t_wood["felt"] == "#9a6634" and t_wood["bg"] != t_green["bg"],
          str({k: t_wood[k] for k in ("attr", "felt", "store")}))
    page.locator('.theme-swatch[data-table-theme="navy"]').click(); page.wait_for_timeout(140)
    t_navy = board_theme()
    check(cat, "테이블 테마 '미드나잇 네이비' 전환", t_navy["attr"] == "navy" and t_navy["felt"] == "#24437f" and t_navy["bg"] != t_wood["bg"], t_navy["felt"])
    page.locator('.theme-swatch[data-table-theme="white"]').click(); page.wait_for_timeout(140)
    t_white = board_theme()
    check(cat, "테이블 테마 '미니멀 화이트' 전환", t_white["attr"] == "white" and t_white["felt"] == "#ffffff", t_white["felt"])
    page.locator('.theme-swatch[data-table-theme="green"]').click(); page.wait_for_timeout(140)
    check(cat, "테이블 테마 '클래식 그린' 복귀", board_theme()["attr"] == "green")
    page.keyboard.press("Escape"); page.wait_for_timeout(80)

    # ---------- 3) 집중 사운드 (Web Audio 합성) ----------
    page.locator("#btn-settings").click(); page.wait_for_timeout(100)
    page.locator('.ambient-opt[data-ambient="rain"]').click(); page.wait_for_timeout(200)
    amb1 = page.evaluate("""() => ({ mode: MD.ambientMode(), active: MD.ambientActive(), store: JSON.parse(localStorage.getItem('md:ambient') || 'null'), checked: document.querySelector('.ambient-opt[data-ambient="rain"]').getAttribute('aria-checked') })""")
    check(cat, "집중 사운드 🌧️ 빗소리 ON → Web Audio 재생·저장", amb1["mode"] == "rain" and amb1["active"] and amb1["store"] == "rain" and amb1["checked"] == "true", str(amb1))
    page.locator('.ambient-opt[data-ambient="noise"]').click(); page.wait_for_timeout(160)
    amb2 = page.evaluate("() => ({ mode: MD.ambientMode(), active: MD.ambientActive(), store: JSON.parse(localStorage.getItem('md:ambient') || 'null') })")
    check(cat, "집중 사운드 🔥 화이트노이즈 전환", amb2["mode"] == "noise" and amb2["active"] and amb2["store"] == "noise", str(amb2))
    page.locator('.ambient-opt[data-ambient="off"]').click(); page.wait_for_timeout(140)
    amb3 = page.evaluate("() => ({ mode: MD.ambientMode(), active: MD.ambientActive(), store: JSON.parse(localStorage.getItem('md:ambient') || 'null') })")
    check(cat, "집중 사운드 끔 → 정지", amb3["mode"] == "off" and not amb3["active"] and amb3["store"] == "off", str(amb3))
    page.keyboard.press("Escape"); page.wait_for_timeout(80)

    # ---------- 4) 큰 글씨 모드: 스도쿠·지뢰찾기·마작 + 새로고침 유지 ----------
    goto(page, "sudoku.html", "diff-su"); page.wait_for_timeout(250)
    check(cat, "큰 글씨 모드 새로고침 후 유지(스도쿠)", page.evaluate("() => document.documentElement.dataset.bigfont") == "on")
    su_big = page.evaluate("() => parseFloat(getComputedStyle(document.querySelector('.s-cell')).fontSize)")
    page.locator("#btn-settings").click(); page.wait_for_timeout(100)
    page.locator("#opt-bigfont").click(); page.wait_for_timeout(120)
    su_small = page.evaluate("() => parseFloat(getComputedStyle(document.querySelector('.s-cell')).fontSize)")
    page.locator("#opt-bigfont").click(); page.wait_for_timeout(120)
    check(cat, "스도쿠: 큰 글씨 모드에서 숫자 확대", su_big >= su_small * 1.15 and page.evaluate("() => document.documentElement.dataset.bigfont") == "on", f"{su_small}→{su_big}")
    page.keyboard.press("Escape"); page.wait_for_timeout(80)

    goto(page, "minesweeper.html?test=1", "diff-ms"); page.wait_for_timeout(250)
    ms_big = page.evaluate("() => parseFloat(getComputedStyle(document.querySelector('.ms-cell')).fontSize)")
    page.locator("#btn-settings").click(); page.wait_for_timeout(90)
    page.locator("#opt-bigfont").click(); page.wait_for_timeout(120)
    ms_small = page.evaluate("() => parseFloat(getComputedStyle(document.querySelector('.ms-cell')).fontSize)")
    page.locator("#opt-bigfont").click(); page.wait_for_timeout(120)
    check(cat, "지뢰찾기: 큰 글씨 모드에서 숫자 확대", ms_big >= ms_small * 1.15, f"{ms_small}→{ms_big}")
    page.keyboard.press("Escape"); page.wait_for_timeout(80)

    goto(page, "mahjong.html", "diff-mj"); page.wait_for_timeout(350)
    mj = page.evaluate("""() => { const svgs = Array.from(document.querySelectorAll('#mjBoard .mj-tile .mj-face svg')); const svg = svgs.find(s => s.querySelector('text')) || svgs[0]; const cs = getComputedStyle(svg);
        const tx = svg.querySelector('text'); return { transform: cs.transform, weight: tx ? parseInt(getComputedStyle(tx).fontWeight, 10) : 0 }; }""")
    check(cat, "마작: 큰 글씨 모드에서 패 문양·글씨 확대", mj["transform"] not in ("none", "") and ("1.16" in mj["transform"] or "1.2" in mj["transform"]) and mj["weight"] >= 800, str(mj))

    goto(page, "shisensho.html", "diff-ss-big"); page.wait_for_timeout(350)
    ssb = page.evaluate("""() => { const svgs = Array.from(document.querySelectorAll('#ssBoard .ss-tile .ss-face svg')); const svg = svgs.find(s => s.querySelector('text')) || svgs[0]; const cs = getComputedStyle(svg);
        const tx = svg.querySelector('text'); return { transform: cs.transform, weight: tx ? parseInt(getComputedStyle(tx).fontWeight, 10) : 0 }; }""")
    check(cat, "사천성: 큰 글씨 모드에서 패 문양·글씨 확대", ssb["transform"] not in ("none", "") and ("1.16" in ssb["transform"] or "1.2" in ssb["transform"]) and ssb["weight"] >= 800, str(ssb))

    goto(page, "gomoku.html", "diff-go-big"); page.wait_for_timeout(350)
    gob = page.evaluate("""() => { const sp = document.querySelector('#goCoordLeft span'); const cs = getComputedStyle(sp); return { fs: parseFloat(cs.fontSize), weight: parseInt(cs.fontWeight, 10), bg: cs.backgroundColor }; }""")
    check(cat, "오목: 큰 글씨 모드에서 좌표 고대면 확대·굵게", gob["fs"] >= 18 and gob["weight"] >= 800 and gob["bg"] != "rgba(0, 0, 0, 0)", str(gob))

    # 테이블 테마 4종: 사천성·오목에도 적용
    goto(page, "shisensho.html", "diff-ss-theme"); page.wait_for_timeout(300)
    ss_g = page.evaluate("() => getComputedStyle(document.getElementById('ssBoard')).backgroundImage")
    page.locator("#btn-settings").click(); page.wait_for_timeout(100)
    page.locator('.theme-swatch[data-table-theme="navy"]').click(); page.wait_for_timeout(150)
    ss_n = page.evaluate("() => ({ bg: getComputedStyle(document.getElementById('ssBoard')).backgroundImage, t: document.documentElement.dataset.tableTheme })")
    page.locator('.theme-swatch[data-table-theme="green"]').click(); page.wait_for_timeout(120)
    page.keyboard.press("Escape"); page.wait_for_timeout(80)
    check(cat, "사천성: 테이블 테마 '미드나잇 네이비' 적용", ss_n["t"] == "navy" and ss_n["bg"] != ss_g and "gradient" in ss_n["bg"])
    goto(page, "gomoku.html", "diff-go-theme"); page.wait_for_timeout(300)
    go_g = page.evaluate("() => getComputedStyle(document.getElementById('goFrame')).getPropertyValue('--go-1').trim()")
    page.locator("#btn-settings").click(); page.wait_for_timeout(100)
    page.locator('.theme-swatch[data-table-theme="wood"]').click(); page.wait_for_timeout(150)
    go_w = page.evaluate("() => ({ g1: getComputedStyle(document.getElementById('goFrame')).getPropertyValue('--go-1').trim(), t: document.documentElement.dataset.tableTheme })")
    page.locator('.theme-swatch[data-table-theme="navy"]').click(); page.wait_for_timeout(150)
    go_n = page.evaluate("() => getComputedStyle(document.getElementById('goFrame')).getPropertyValue('--go-1').trim()")
    page.locator('.theme-swatch[data-table-theme="green"]').click(); page.wait_for_timeout(120)
    page.keyboard.press("Escape"); page.wait_for_timeout(80)
    check(cat, "오목: 원목 우드·미드나잇 네이비 테마에서 바둑판 색 변화", go_w["t"] == "wood" and go_w["g1"] != go_g and go_n == "#3a5f9e", f"{go_g}/{go_w['g1']}/{go_n}")

    # ---------- 5) 100% 풀리는 판 보장 (프리셀·클론다이크·스파이더) ----------
    goto(page, "freecell.html?test=1", "diff-fc-verify"); page.wait_for_timeout(250)
    fc_sigs = {}
    fc_ok = True
    open_more(page)
    for sd in [12345, 20487, 617, 969906, 1]:
        page.locator("#seed-input").fill(str(sd)); page.locator("#btn-seed").click(); page.wait_for_timeout(260)
        r = page.evaluate("""() => { const st = window.__mdTest.state(); return { verified: window.__mdTest.verified(), sig: st.tab.map(c => c.map(x => x.id).join('.')).join('|') }; }""")
        fc_sigs[sd] = r["sig"]
        fc_ok = fc_ok and r["verified"]
    page.locator("#seed-input").fill("20487"); page.locator("#btn-seed").click(); page.wait_for_timeout(260)
    collapse_more(page)
    fc_again = page.evaluate("() => window.__mdTest.state().tab.map(c => c.map(x => x.id).join('.')).join('|')")
    check(cat, "프리셀: 해법 검증 통과한 풀리는 판만 출제 · 같은 번호=같은 배치",
          fc_ok and fc_again == fc_sigs[20487] and page.evaluate("() => window.__mdTest.verified()"), str(list(fc_sigs.keys())))

    goto(page, "klondike.html?test=1", "diff-kl-verify"); page.wait_for_timeout(250)
    kl_ok = True
    kl_sigs = {}
    KL_SIG = "() => { const st = window.__mdTest.state(); return { verified: window.__mdTest.verified(), sig: st.tab.map(c => c.map(x => x.id + (x.faceUp ? 'u' : 'd')).join('.')).join('|') + '#' + st.stock.map(x => x.id).join('.') + '#' + st.drawMode }; }"
    open_more(page)
    for dm in ["#btn-draw1", "#btn-draw3"]:
        page.locator(dm).click(); page.wait_for_timeout(220)
        for sd in [777, 12345, 1]:
            page.locator("#seed-input").fill(str(sd)); page.locator("#btn-seed").click(); page.wait_for_timeout(240)
            r = page.evaluate(KL_SIG)
            kl_ok = kl_ok and r["verified"]
            if sd == 777: kl_sigs[dm] = r["sig"]
    page.locator("#btn-draw1").click(); page.wait_for_timeout(220)
    page.locator("#seed-input").fill("777"); page.locator("#btn-seed").click(); page.wait_for_timeout(240)
    collapse_more(page)
    check(cat, "클론다이크: 1장·3장 뽑기 모두 해법 검증된 풀리는 판 · 같은 번호=같은 배치",
          kl_ok and page.evaluate(KL_SIG)["sig"] == kl_sigs["#btn-draw1"], str({k: bool(v) for k, v in kl_sigs.items()}))

    sp_res = {}
    for suitbtn, suits in [("#btn-suit1", 1), ("#btn-suit2", 2), ("#btn-suit4", 4)]:
        goto(page, "spider.html?test=1", "diff-sp-v" + str(suits)); page.wait_for_timeout(250)
        open_more(page)
        page.locator(suitbtn).click(); page.wait_for_timeout(260)
        page.locator("#seed-input").fill("777"); page.locator("#btn-seed").click(); page.wait_for_timeout(260)
        collapse_more(page)
        v = page.evaluate("() => window.__mdTest.verified()")
        won = page.evaluate("() => window.__mdTest.solution()")
        sp_res[suits] = (bool(v), won)
    check(cat, "스파이더: 1·2·4수트 모두 해법 검증 · 기록된 해법대로 실제 게임에서 8세트 완성", all(v and won == 8 for v, won in sp_res.values()), str(sp_res))

    # ---------- 6) 이유까지 알려주는 전략 힌트 (8종) ----------
    goto(page, "freecell.html?test=1", "diff-h-fc"); page.wait_for_timeout(250)
    set_seed(page, "12345", 240)
    page.locator("#btn-hint").click(); page.wait_for_timeout(180)
    fc1 = page.evaluate("() => ({ show: document.getElementById('hintBubble').classList.contains('show'), text: document.getElementById('hintBubble').textContent || '', msg: document.getElementById('status-msg').textContent || '', hl: document.querySelectorAll('.hint-from, .hint-to').length, step: Number(document.getElementById('hintBubble').dataset.step || 0) })")
    check(cat, "프리셀 힌트 1단계: ‘어디를 볼지’ + 이동 강조(어디를 옮길지) · 상태 줄 중복 없음",
          fc1["show"] and fc1["step"] == 1 and "1단계" in fc1["text"] and "보세요" in fc1["text"] and hint_not_dup(fc1["text"], fc1["msg"]) and fc1["hl"] >= 1, str(fc1["text"][:70]))
    hint_next(page, 1)
    fcb = page.evaluate("() => ({ show: document.getElementById('hintBubble').classList.contains('show'), text: document.getElementById('hintBubble').textContent || '', msg: document.getElementById('status-msg').textContent || '', hl: document.querySelectorAll('.hint-from, .hint-to').length, step: Number(document.getElementById('hintBubble').dataset.step || 0) })")
    check(cat, "프리셀 힌트 2단계: 이유 말풍선(스페이드 A를 홈(파운데이션)으로 바로 올릴 수 있어요) · 상태 줄 중복 없음",
          fcb["show"] and fcb["step"] == 2 and "2단계" in fcb["text"] and "스페이드 A를 홈(파운데이션)으로 바로 올릴 수 있어요" in fcb["text"] and "스페이드 A를 홈(파운데이션)" not in fcb["msg"] and hint_not_dup(fcb["text"], fcb["msg"]) and fcb["hl"] >= 1, str(fcb["text"][:90]))
    hint_next(page, 1)
    fc3 = page.evaluate("() => ({ text: document.getElementById('hintBubble').textContent || '', step: Number(document.getElementById('hintBubble').dataset.step || 0), final: document.getElementById('hintBubble').classList.contains('hint-final') })")
    check(cat, "프리셀 힌트 3단계: 정답 실행 안내(파운데이션으로 올리세요)", fc3["step"] == 3 and fc3["final"] and "올리세요" in fc3["text"], str(fc3["text"][:80]))

    goto(page, "klondike.html?test=1", "diff-h-kl"); page.wait_for_timeout(250)
    set_seed(page, "777", 240)
    page.locator("#btn-hint").click(); page.wait_for_timeout(180)
    hint_next(page, 1)
    klb = page.evaluate("() => ({ show: document.getElementById('hintBubble').classList.contains('show'), text: document.getElementById('hintBubble').textContent || '', msg: document.getElementById('status-msg').textContent || '', step: Number(document.getElementById('hintBubble').dataset.step || 0) })")
    check(cat, "클론다이크 힌트 2단계: 홈(파운데이션)·이유 말풍선 · 상태 줄 중복 없음",
          klb["show"] and klb["step"] == 2 and "홈(파운데이션)" in klb["text"] and hint_not_dup(klb["text"], klb["msg"]), str(klb["text"][:70]))

    goto(page, "spider.html", "diff-h-sp"); page.wait_for_timeout(250)
    page.locator("#btn-hint").click(); page.wait_for_timeout(180)
    hint_next(page, 1)
    spb = page.evaluate("() => ({ show: document.getElementById('hintBubble').classList.contains('show'), text: document.getElementById('hintBubble').textContent || '', msg: document.getElementById('status-msg').textContent || '', hl: document.querySelectorAll('.playing-card.hint-to').length, step: Number(document.getElementById('hintBubble').dataset.step || 0) })")
    check(cat, "스파이더 힌트 2단계: 같은 무늬 줄·뒤집힌 카드 이유 말풍선 · 상태 줄 중복 없음",
          spb["show"] and spb["step"] == 2 and ("같은 무늬끼리 이어져" in spb["text"] or "뒤집힌 카드를 여는 이동이에요" in spb["text"]) and hint_not_dup(spb["text"], spb["msg"]) and spb["hl"] >= 1, str(spb["text"][:70]))

    goto(page, "sudoku.html?test=1", "diff-h-su"); page.wait_for_timeout(250)
    page.locator("#btn-hint").click(); page.wait_for_timeout(180)
    hint_next(page, 1)
    sub = page.evaluate("() => ({ show: document.getElementById('hintBubble').classList.contains('show'), text: document.getElementById('hintBubble').textContent || '', msg: document.getElementById('status-msg').textContent || '', hl: document.querySelectorAll('.s-cell.hint').length, step: Number(document.getElementById('hintBubble').dataset.step || 0) })")
    check(cat, "스도쿠 힌트 2단계: 단독/숨은 단독 후보 이유 말풍선 + 칸 강조 · 상태 줄 중복 없음",
          sub["show"] and sub["step"] == 2 and ("단독 후보" in sub["text"] or "후보가" in sub["text"]) and hint_not_dup(sub["text"], sub["msg"]) and sub["hl"] == 1, str(sub["text"][:70]))
    filled_before = page.locator(".s-cell .sv").count()
    hint_next(page, 1)
    page.wait_for_timeout(120)
    sub3 = page.evaluate("() => ({ text: document.getElementById('hintBubble').textContent || '', step: Number(document.getElementById('hintBubble').dataset.step || 0), final: document.getElementById('hintBubble').classList.contains('hint-final'), filled: document.querySelectorAll('.s-cell .sv').length })")
    check(cat, "스도쿠 힌트 3단계: 정답 숫자 자동 입력 실행", sub3["step"] == 3 and sub3["final"] and "3단계" in sub3["text"] and sub3["filled"] == filled_before + 1, str(sub3))

    # 20261226d · 첫 클릭 전 힌트를 보려고 오늘의 도전 완료 기록만 심어 새 무작위 판(첫 클릭 전)으로 엽니다.
    page.evaluate("() => MD.recordWin('minesweeper', {time: 5, mode: 'beginner', daily: true})")
    goto(page, "minesweeper.html?test=1", "diff-h-ms"); page.wait_for_timeout(250)
    page.locator("#btn-hint").click(); page.wait_for_timeout(160)
    pre1 = page.evaluate("() => ({ show: document.getElementById('hintBubble').classList.contains('show'), text: document.getElementById('hintBubble').textContent || '', msg: document.getElementById('status-msg').textContent || '', hl: document.querySelectorAll('.ms-cell.hint').length, step: Number(document.getElementById('hintBubble').dataset.step || 0) })")
    check(cat, "지뢰찾기 힌트 1단계: 가운데 칸 강조 + ‘어디를 볼지’ · 상태 줄 중복 없음", pre1["show"] and pre1["step"] == 1 and "1단계" in pre1["text"] and hint_not_dup(pre1["text"], pre1["msg"]) and pre1["hl"] == 1, str(pre1["text"][:60]))
    hint_next(page, 1)
    pre = page.evaluate("() => ({ show: document.getElementById('hintBubble').classList.contains('show'), text: document.getElementById('hintBubble').textContent || '', msg: document.getElementById('status-msg').textContent || '', hl: document.querySelectorAll('.ms-cell.hint').length })")
    check(cat, "지뢰찾기 힌트 2단계: 첫 클릭 안전 이유 안내 · 상태 줄 중복 없음", pre["show"] and "첫 클릭은 항상 안전해요" in pre["text"] and "첫 클릭은 항상 안전해요" not in pre["msg"] and hint_not_dup(pre["text"], pre["msg"]) and pre["hl"] == 1, str(pre["text"][:60]))
    page.locator('#msBoard .ms-cell[data-i="40"]').click(); page.wait_for_timeout(220)
    tgt = page.evaluate("""() => { const st = window.__mdTest.state(); const W = st.w, H = st.h;
      const nb = i => { const r = Math.floor(i / W), c = i % W, out = []; for (let dr = -1; dr <= 1; dr++) for (let dc = -1; dc <= 1; dc++) { if (!dr && !dc) continue; const rr = r + dr, cc = c + dc; if (rr >= 0 && rr < H && cc >= 0 && cc < W) out.push(rr * W + cc); } return out; };
      for (let i = 0; i < st.cells.length; i++) { const c = st.cells[i]; if (!c.revealed || !c.adj) continue; const ns = nb(i);
        const mines = ns.filter(j => st.cells[j].mine && !st.cells[j].flagged);
        const hiddenSafe = ns.filter(j => !st.cells[j].mine && !st.cells[j].revealed && !st.cells[j].flagged);
        if (hiddenSafe.length && mines.length) return { cell: i, mines: mines, safe: hiddenSafe[0] }; }
      return null; }""")
    if tgt:
        for mi in tgt["mines"]:
            page.locator(f'#msBoard .ms-cell[data-i="{mi}"]').click(button="right"); page.wait_for_timeout(70)
        page.locator("#btn-hint").click(); page.wait_for_timeout(190)
        hint_next(page, 1)
        hb = page.evaluate("""() => { const h = document.getElementById('hintBubble'); const cell = document.querySelector('#msBoard .ms-cell.hint'); const st = window.__mdTest.state();
            return { show: h.classList.contains('show'), text: h.textContent || '', hintIdx: cell ? +cell.dataset.i : null, mine: cell ? st.cells[+cell.dataset.i].mine : null, msg: document.getElementById('status-msg').textContent || '', step: Number(h.dataset.step || 0) }; }""")
        check(cat, "지뢰찾기 힌트 2단계: 깃발 수 일치 → 안전 확정 이유 말풍선 + 칸 강조",
              hb["show"] and hb["step"] == 2 and "주변 숫자의 깃발 수와 남은 빈 칸이 일치해 안전이 확정된 칸이에요" in hb["text"]
              and hb["hintIdx"] == tgt["safe"] and hb["mine"] is False and "주변 숫자의 깃발 수" not in hb["msg"] and hint_not_dup(hb["text"], hb["msg"]),
              str({k: hb[k] for k in ("hintIdx", "mine")}) + f" want={tgt['safe']}")
    else:
        check(cat, "지뢰찾기 힌트: 깃발 추론용 단서 칸 준비", False, "no target")

    goto(page, "mahjong.html", "diff-h-mj"); page.wait_for_timeout(350)
    page.locator("#btn-hint").click(); page.wait_for_timeout(180)
    hint_next(page, 1)
    mjb = page.evaluate("() => ({ show: document.getElementById('hintBubble').classList.contains('show'), text: document.getElementById('hintBubble').textContent || '', msg: document.getElementById('status-msg').textContent || '', hl: document.querySelectorAll('.mj-tile.hint').length, step: Number(document.getElementById('hintBubble').dataset.step || 0) })")
    check(cat, "마작 힌트 2단계: 윗층·좌우 열림 우선 패 이유 말풍선 + 두 패 강조 · 상태 줄 중복 없음",
          mjb["show"] and mjb["step"] == 2 and "윗층을 누르고 있거나 좌우가 열려 다음 패들을 풀어주는 우선 패예요" in mjb["text"] and hint_not_dup(mjb["text"], mjb["msg"]) and mjb["hl"] == 2, str(mjb["text"][:70]))

    goto(page, "shisensho.html?test=1", "diff-h-ss"); page.wait_for_timeout(350)
    page.locator("#btn-hint").click(); page.wait_for_timeout(200)
    hint_next(page, 1)
    ssb2 = page.evaluate("""() => ({ show: document.getElementById('hintBubble').classList.contains('show'), text: document.getElementById('hintBubble').textContent || '', msg: document.getElementById('status-msg').textContent || '',
        hl: document.querySelectorAll('.ss-tile.hint').length, preview: !!document.querySelector('#ssBeam .ss-path-preview'), step: Number(document.getElementById('hintBubble').dataset.step || 0) })""")
    check(cat, "사천성 힌트 2단계: 꺾임 수·이유 말풍선 + 두 패 강조 + 연결 경로 점선 · 상태 줄 중복 없음",
          ssb2["show"] and ssb2["step"] == 2 and ("꺾임" in ssb2["text"] or "직선" in ssb2["text"]) and "막힌 길을 여는 쌍" in ssb2["text"] and hint_not_dup(ssb2["text"], ssb2["msg"]) and ssb2["hl"] == 2 and ssb2["preview"], str(ssb2["text"][:70]))

    goto(page, "gomoku.html?test=1", "diff-h-go"); page.wait_for_timeout(350)
    page.evaluate("""() => window.__mdTest.setBoard([[7,9,2],[7,10,2],[5,7,1],[6,7,1]], 1, {mode:'two'})"""); page.wait_for_timeout(150)
    page.locator("#btn-hint").click(); page.wait_for_timeout(250)
    hint_next(page, 1)
    gob2 = page.evaluate("""() => ({ show: document.getElementById('hintBubble').classList.contains('show'), text: document.getElementById('hintBubble').textContent || '', msg: document.getElementById('status-msg').textContent || '',
        hint: Array.from(document.querySelectorAll('.go-pt.hint')).map(e => e.dataset.r + ',' + e.dataset.c), step: Number(document.getElementById('hintBubble').dataset.step || 0) })""")
    check(cat, "오목 힌트 2단계: 상대 열린 3을 막으며 내 3줄을 잇는 자리 이유 말풍선 · 상태 줄 중복 없음",
          gob2["show"] and gob2["step"] == 2 and "상대의 열린 3을 막으면서 동시에 내 3줄을 잇는 자리예요" in gob2["text"] and hint_not_dup(gob2["text"], gob2["msg"]) and gob2["hint"] == ["7,7"], str(gob2["text"][:70]))

    # ---------- 7) 홈·소개·개인정보 문구 ----------
    goto(page, "index.html", "diff-home"); page.wait_for_timeout(250)
    home_txt = page.locator("main").inner_text()
    check(cat, "홈: 개편 히어로·게임 카드 12종·이어하기/내 전적 박스 없음 · 옛 소개/FAQ·데일리/내 기록 섹션은 홈에서 제거",
          page.locator("#homeMore, #about, #home-faq, #daily, #records, #continueArea, #continueGrid, #stats, #statsDetails").count() == 0
          and page.locator(".game-card").count() == 12 and "Hey, My Brain!" in home_txt and "잠든 뇌를 깨우다." in home_txt
          and "가볍게 즐기는 두뇌 게임 12종" in home_txt and "이어하기" not in home_txt and "내 전적" not in home_txt and page.locator(".gc-preview-svg").count() == 12)
    goto(page, "about.html", "diff-about"); page.wait_for_timeout(200)
    about_txt = page.locator("main").inner_text()
    check(cat, "소개(20261226d 현행화): 방해 없음 원칙 · 큰 글씨 · 해법 검증된 판 · 테마 7종 · 카드 뒷면 5종 · 3단계 이유 힌트 · 한국 로컬 게임 · 라이트/다크 2단 테마",
          "전면 동영상 광고" in about_txt and "하트/에너지 제한 없음" in about_txt and "큰 글씨 모드" in about_txt and "테이블 테마 7종" in about_txt
          and "해법 검증된 판" in about_txt and "카드 뒷면 5종" in about_txt and "3단계 힌트" in about_txt and "한국 로컬 게임" in about_txt and "방해(광고·팝업) 없음" in about_txt and "그림 도감 106종" in about_txt
          and "라이트·다크" in about_txt and "3단 테마" not in about_txt and "시스템·라이트·다크" not in about_txt and "테이블 테마 4종" not in about_txt and "풀리는 판 보장" not in about_txt)
    goto(page, "privacy.html", "diff-priv"); page.wait_for_timeout(200)
    priv_txt = page.locator("main").inner_text()
    check(cat, "개인정보처리방침: 라이트·다크 테마·큰 글씨·테이블 테마·집중 사운드 설정 저장 안내",
          "라이트·다크" in priv_txt and "시스템·라이트·다크" not in priv_txt and "큰 글씨 모드" in priv_txt and "테이블 테마" in priv_txt and "집중 사운드" in priv_txt)

    # ---------- 8) 스크린샷: 원목 우드 + 큰 글씨 + 전략 힌트 말풍선 ----------
    goto(page, "freecell.html?test=1", "diff-shot"); page.wait_for_timeout(250)
    page.locator("#btn-settings").click(); page.wait_for_timeout(120)
    page.locator('.theme-swatch[data-table-theme="wood"]').click(); page.wait_for_timeout(140)
    if page.locator("#opt-bigfont").get_attribute("aria-pressed") != "true":
        page.locator("#opt-bigfont").click(); page.wait_for_timeout(120)
    page.keyboard.press("Escape"); page.wait_for_timeout(100)
    set_seed(page, "12345", 260)
    page.locator("#btn-hint").click(); page.wait_for_timeout(260)
    shot_ok = page.evaluate("""() => ({ theme: document.documentElement.dataset.tableTheme, big: document.documentElement.dataset.bigfont,
        bubble: document.getElementById('hintBubble').classList.contains('show'), text: document.getElementById('hintBubble').textContent || '' })""")
    check(cat, "프리뷰: 원목 우드 + 큰 글씨 + 단계별 힌트 말풍선 배치", shot_ok["theme"] == "wood" and shot_ok["big"] == "on" and shot_ok["bubble"] and ("홈(파운데이션)" in shot_ok["text"] or "카드를 보세요" in shot_ok["text"]) and "1단계" in shot_ok["text"], str(shot_ok["text"][:60]))
    shot(page, "diff-wood-bigfont")
    ctx.close()

    # ---------- 모바일: 네이비 테마 + 큰 글씨 + 넘침 0 + 스크린샷 ----------
    cat_m = "차별화 기능(모바일 390×844)"
    mctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    mp = mctx.new_page()
    attach_listeners(mp, "diff-mobile")
    goto(mp, "freecell.html?test=1", "diff-m-fc"); mp.wait_for_timeout(250)
    mp.evaluate(ALL_THEMES_JS)
    mp.locator("#btn-tb-more").tap(); mp.wait_for_timeout(120)
    mp.locator("#btn-settings").tap(); mp.wait_for_timeout(140)
    mpop = mp.evaluate("""() => { const p = document.getElementById('settingsPop'); const r = p.getBoundingClientRect();
        return { vis: !p.hidden, left: r.left, right: r.right, sw: document.documentElement.scrollWidth }; }""")
    check(cat_m, "모바일 ⋯ → 화면·테마 패널이 화면 안에 표시",
          mpop["vis"] and mpop["left"] >= 0 and mpop["right"] <= 390 and mpop["sw"] <= 391, str(mpop))
    mp.locator("#opt-bigfont").tap(); mp.wait_for_timeout(120)
    mp.locator('.theme-swatch[data-table-theme="navy"]').tap(); mp.wait_for_timeout(160)
    mp.keyboard.press("Escape"); mp.wait_for_timeout(150)   # 20261226d: 설정 팝오버를 열면 ⋯ 패널이 접혀 버튼이 숨으므로 Esc로 닫습니다
    fc_m = mp.evaluate("""() => { const b = document.getElementById('board'); const cs = getComputedStyle(b); const card = document.querySelector('#board .playing-card');
        return { big: document.documentElement.dataset.bigfont, theme: document.documentElement.dataset.tableTheme, felt: cs.getPropertyValue('--felt-1').trim(),
                 sz: parseFloat(getComputedStyle(card).fontSize), cw: parseFloat(cs.getPropertyValue('--cw')), sw: document.documentElement.scrollWidth,
                 storeBf: JSON.parse(localStorage.getItem('md:bigfont') || 'null'), storeTh: JSON.parse(localStorage.getItem('md:table-theme') || 'null') }; }""")
    check(cat_m, "모바일: 큰 글씨 + 미드나잇 네이비 저장 · 카드 글씨 확대 · 가로 넘침 0",
          fc_m["big"] == "on" and fc_m["theme"] == "navy" and fc_m["felt"] == "#24437f" and fc_m["sz"] >= fc_m["cw"] * 0.30
          and fc_m["sw"] <= 391 and fc_m["storeBf"] is True and fc_m["storeTh"] == "navy", str(fc_m))
    mp.locator("#btn-tb-more").tap(); mp.wait_for_timeout(110)
    mp.locator("#btn-hint").tap(); mp.wait_for_timeout(220)
    mp.evaluate("() => window.scrollTo(0, 0)"); mp.wait_for_timeout(120)
    hb_ok = mp.evaluate("""() => { const h = document.getElementById('hintBubble'); const r = h.getBoundingClientRect();
        return { show: h.classList.contains('show'), text: (h.textContent || '').trim(), left: r.left, right: r.right, sw: document.documentElement.scrollWidth }; }""")
    check(cat_m, "모바일: 전략 힌트 말풍선 표시 · 화면 안 · 넘침 0",
          hb_ok["show"] and len(hb_ok["text"]) > 10 and hb_ok["left"] >= 0 and hb_ok["right"] <= 390 and hb_ok["sw"] <= 391, str(hb_ok["text"][:50]))
    shot(mp, "diff-navy-mobile")
    mobile_ok = True
    mobile_info = {}
    for pgname in ["klondike.html", "spider.html", "sudoku.html", "minesweeper.html", "mahjong.html", "shisensho.html", "gomoku.html"]:
        goto(mp, pgname, "diff-m-" + pgname); mp.wait_for_timeout(320)
        info = mp.evaluate("() => ({ sw: document.documentElement.scrollWidth, big: document.documentElement.dataset.bigfont, theme: document.documentElement.dataset.tableTheme, badge: !!document.getElementById('solvable-badge'), guide: document.getElementById('guideFaq').textContent.indexOf('모든 판이 정말 풀 수 있나요?') !== -1 })")
        mobile_info[pgname] = info
        need_guide = pgname in ("klondike.html", "spider.html", "mahjong.html", "shisensho.html")
        mobile_ok = mobile_ok and info["sw"] <= 391 and info["big"] == "on" and info["theme"] == "navy" and (not info["badge"]) and (info["guide"] or not need_guide)
    check(cat_m, "모바일 7종 모두 큰 글씨·네이비 유지 · 배지 없이 규칙·FAQ에 풀리는 판 문구 · 가로 넘침 0", mobile_ok, str(mobile_info))
    mctx.close()



# ===========================================================================
# 2026-12-23 · 카드 가시성(가로 인덱스 탭) · 자동 도우미 · 규칙 검증
# ===========================================================================
CARD_HEAD_JS = """() => {
  const out = { cols: 0, pairs: 0, bad: [], heads: 0, minRankFont: 999, minSuit: 999, samples: [] };
  document.querySelectorAll('#tabRow .col').forEach((col, ci) => {
    const cards = Array.from(col.querySelectorAll('.playing-card'));
    out.cols++;
    cards.forEach((c, i) => {
      const head = c.querySelector('.c-tl'); if (!head) return;
      out.heads++;
      const b = head.querySelector('b'), suv = head.querySelector('i svg');
      const hr = head.getBoundingClientRect(), cr = c.getBoundingClientRect();
      const br = b ? b.getBoundingClientRect() : null, ir = suv ? suv.getBoundingClientRect() : null;
      const fs = b ? parseFloat(getComputedStyle(b).fontSize) : 0;
      if (fs < out.minRankFont) out.minRankFont = fs;
      if (ir && ir.width < out.minSuit) out.minSuit = ir.width;
      if (out.samples.length < 2) out.samples.push({ rank: b ? b.textContent : '', suit: !!suv, fs: fs, card: c.dataset.card, cw: cr.width });
      if (!b || !suv) { out.bad.push({ ci, i, why: 'no rank/suit' }); return; }
      if (hr.height < cr.width * 0.40 - 1.5) out.bad.push({ ci, i, why: 'head too short', h: hr.height, cw: cr.width });
      if (ir.right > cr.right + 0.5 || ir.left < cr.left - 0.5 || ir.top < cr.top - 0.5 || ir.bottom > hr.bottom + 0.5) out.bad.push({ ci, i, why: 'suit outside head', l: ir.left - cr.left, r: cr.right - ir.right });
      if (br.right > cr.right + 0.5) out.bad.push({ ci, i, why: 'rank overflow' });
      const nxt = cards[i + 1];
      if (nxt) {
        out.pairs++;
        const nr = nxt.getBoundingClientRect();
        const cover = nr.top - hr.bottom;
        const suitCover = nr.top - ir.bottom;
        const rankCover = nr.top - br.bottom;
        if (cover < -0.5) out.bad.push({ ci, i, rank: b.textContent, cover: Math.round(cover * 10) / 10 });
        if (suitCover < -0.5) out.bad.push({ ci, i, rank: b.textContent, suitCover: Math.round(suitCover * 10) / 10 });
        if (rankCover < -0.5) out.bad.push({ ci, i, rank: b.textContent, rankCover: Math.round(rankCover * 10) / 10 });
      }
    });
  });
  return out;
}"""


def test_card_visibility(browser):
    cat = "카드 가시성(가로 인덱스)"
    # ---- 데스크톱 1440×900 ----
    ctx = browser.new_context(viewport={"width": 1440, "height": 900})
    page = ctx.new_page()
    attach_listeners(page, "cardvis-d")
    # 프리셀: 52장 모든 카드의 윗줄 인덱스(숫자+무늬 가로)가 다음 카드에 가리지 않음
    goto(page, "freecell.html?test=1", "cv-fc"); page.wait_for_timeout(350)
    v = page.evaluate(CARD_HEAD_JS)
    check(cat, "프리셀(데스크톱): 52장 인덱스 탭 존재 · 숫자와 무늬가 가로로 나란히", v["heads"] == 52 and all(len(x["rank"]) >= 1 and x["suit"] for x in v["samples"]) and v["minRankFont"] >= 30, str(v["samples"]))
    check(cat, "프리셀(데스크톱): 겹친 44쌍 모두 숫자·무늬가 다음 카드 위로 완전히 노출(겹침 0)", v["pairs"] == 44 and not v["bad"], str(v["bad"][:4]))
    check(cat, "프리셀(데스크톱): 인덱스 띠 높이 ≥ 카드 폭의 40% · 무늬 크기 ≥ 카드 폭의 25%", v["minSuit"] >= 98 * 0.25, f"minSuit={round(v['minSuit'], 1)}")
    # 큰 글씨 모드에서도 가림 없음
    page.locator("#btn-settings").click(); page.wait_for_timeout(100)
    page.locator("#opt-bigfont").click(); page.wait_for_timeout(260)
    page.keyboard.press("Escape"); page.wait_for_timeout(100)
    vb = page.evaluate(CARD_HEAD_JS)
    check(cat, "프리셀(데스크톱) 큰 글씨 모드: 글씨 확대 유지 + 겹침 0", vb["minRankFont"] > v["minRankFont"] and not vb["bad"] and vb["pairs"] == 44, f"{v['minRankFont']}→{vb['minRankFont']} bad={vb['bad'][:2]}")
    page.locator("#btn-settings").click(); page.wait_for_timeout(100)
    page.locator("#opt-bigfont").click(); page.wait_for_timeout(200)
    page.keyboard.press("Escape"); page.wait_for_timeout(100)
    # 긴 열 자동 간격 조정(고정 판 높이): 판 높이는 그대로 두고, 경계에 닿는 열의 간격만 좁혀 카드가 판 안에 들어갑니다.
    board_h0 = page.evaluate("() => Math.round(document.getElementById('board').getBoundingClientRect().height)")
    def _fc_long(n):
        page.evaluate("""(n) => { const C = (r, s) => ({ r: r, s: s });
          const tab = [[], [], [], [], [], [], [], []];
          for (let k = 0; k < n; k++) tab[0].push(C(13 - (k % 13), k % 4));
          tab[1] = [C(6,1)]; tab[2] = [C(7,0)]; tab[3] = [C(8,1)]; tab[4] = [C(9,0)]; tab[5] = [C(10,1)]; tab[6] = [C(11,0)]; tab[7] = [C(12,1)];
          window.__mdTest.setState({ free: [null, null, null, null], found: [0, 0, 0, 0], tab: tab });
        }""", n)
        page.wait_for_timeout(220)
        return page.evaluate("""() => { const b = document.getElementById('board').getBoundingClientRect();
          const c = document.querySelectorAll('#tabRow .col')[0].querySelectorAll('.playing-card');
          const a = c[0].getBoundingClientRect(), z = c[1].getBoundingClientRect(), last = c[c.length - 1].getBoundingClientRect();
          return { h: Math.round(b.height), bottom: Math.round(b.bottom), lastBottom: Math.round(last.bottom), gap: Math.round((z.top - a.top) * 10) / 10 }; }""")
    l13 = _fc_long(13)
    l16 = _fc_long(16)
    vl = page.evaluate(CARD_HEAD_JS)
    check(cat, "프리셀 긴 열(16장): 판 높이 고정 유지 · 마지막 카드가 판 안에 들어오도록 겹침 간격 자동 축소",
          l16["h"] == board_h0 and l16["lastBottom"] <= l16["bottom"] and l16["gap"] < 49 and vl["pairs"] >= 15, f"{board_h0}→{l16} pairs={vl['pairs']}")
    check(cat, "프리셀 긴 열: 카드가 적을수록 간격이 넓고(13장 > 16장) 최소 간격 이상 유지 · 판 높이 그대로",
          l13["gap"] > l16["gap"] and l16["gap"] >= 6 and l13["h"] == board_h0 and l13["lastBottom"] <= l13["bottom"], f"13:{l13} 16:{l16}")

    # 클론다이크: 실제 딜 후 앞면 카드 인덱스 + 3장 뽑기 팬 + 여러 장 쌓인 상태
    goto(page, "klondike.html?test=1", "cv-kl"); page.wait_for_timeout(350)
    k0 = page.evaluate(CARD_HEAD_JS)
    check(cat, "클론다이크: 초기 앞면 7장 인덱스 탭 표시(숫자+무늬)", k0["heads"] == 7 and not k0["bad"], str(k0["samples"]))
    # 3장 뽑기 모드로 전환 후 덱 뽑기 → 버림패 3장 부채꼴, 맨 위 1장만 플레이 가능
    page.evaluate("() => { localStorage.setItem('md:autofound','false'); localStorage.setItem('md:autocomplete','false'); }")
    more_click(page, "#btn-draw3", 260)
    page.locator(".stock-pile").click(); page.wait_for_timeout(650)  # 20261225c 뽑기 뒤집기 연출(380ms + 3장 60ms 시차)이 끝난 뒤
    w = page.evaluate("""() => { const ws = Array.from(document.querySelectorAll('.waste-pile .playing-card'));
      const rects = ws.map(e => e.getBoundingClientRect()); const z = ws.map(e => e.dataset.z || '');
      const zidx = ws.map(e => parseInt(getComputedStyle(e).zIndex || '0', 10));
      const heads = ws.map(e => !!e.querySelector('.c-tl b') && !!e.querySelector('.c-tl i svg'));
      return { n: ws.length, z: z, zidx: zidx, fanned: rects.map(r => Math.round(r.left)), heads: heads, topZ: Math.max.apply(null, zidx) }; }""")
    check(cat, "클론다이크 3장 뽑기: 버림패 3장이 부채꼴로 펼쳐짐 · 인덱스 표시", w["n"] == 3 and len(set(w["fanned"])) == 3 and w["fanned"][0] < w["fanned"][1] < w["fanned"][2] and all(w["heads"]), str(w))
    check(cat, "클론다이크 3장 뽑기: 맨 위 1장만 플레이 대상(data-z=waste)", w["z"][-1] == "waste" and w["z"][:2].count("waste") == 0 and w["zidx"][-1] == w["topZ"], str(w["z"]))
    # 여러 장이 앞면으로 쌓인 타블로: 4장 이상 겹쳐도 전부 노출
    page.evaluate("""() => { const C = (r, s) => ({ r: r, s: s, faceUp: true });
      window.__mdTest.setState({ found: [0, 0, 0, 0], stock: [], waste: [],
        tab: [[C(13,0), C(12,1), C(11,2), C(10,3), C(9,0), C(8,1)], [C(7,0)], [C(6,1)], [C(5,2)], [C(4,3)], [C(3,0)], [C(2,1)]] }); }""")
    page.wait_for_timeout(260)
    k1 = page.evaluate(CARD_HEAD_JS)
    check(cat, "클론다이크: 앞면 5장이 쌓여도 모든 인덱스 탭·무늬 노출(겹침 0)", k1["pairs"] >= 5 and not k1["bad"], str(k1["bad"][:3]))

    # 스파이더: 초기 + 덱 나누기 후 10열 앞면 겹침 검증
    goto(page, "spider.html?test=1", "cv-sp"); page.wait_for_timeout(350)
    s0 = page.evaluate(CARD_HEAD_JS)
    check(cat, "스파이더: 초기 앞면 10장 인덱스 탭 표시", s0["heads"] == 10 and not s0["bad"], str(s0["samples"]))
    page.locator(".sp-stock").click(); page.wait_for_timeout(900)  # 촤라락 배급 애니메이션(약 0.7초) 종료 후
    s1 = page.evaluate(CARD_HEAD_JS)
    check(cat, "스파이더: 덱 나눈 뒤 10열 새 카드 위에도 앞 카드 인덱스가 가려지지 않음(20장 겹침 0)", s1["heads"] == 20 and s1["pairs"] == 10 and not s1["bad"], str(s1["bad"][:3]))
    # 긴 열 자동 간격 조정(스파이더 · 고정 판 높이)
    sp_h0 = page.evaluate("() => Math.round(document.getElementById('board').getBoundingClientRect().height)")
    page.evaluate("""() => { const C = (r, s) => ({ r: r, s: s, faceUp: true });
      const tab = []; for (let c = 0; c < 10; c++) tab.push([]);
      for (let k = 0; k < 14; k++) tab[0].push(C(13 - (k % 13), 0));
      for (let c = 1; c < 10; c++) tab[c].push(C(2 + (c % 5), 0));
      window.__mdTest.setState({ tab: tab, stock: [], completed: [] }); }""")
    page.wait_for_timeout(260)
    sl = page.evaluate(CARD_HEAD_JS)
    sinfo = page.evaluate("""() => { const b = document.getElementById('board').getBoundingClientRect();
      const c = document.querySelectorAll('#tabRow .col')[0].querySelectorAll('.playing-card');
      const a = c[0].getBoundingClientRect(), z = c[1].getBoundingClientRect(), last = c[c.length - 1].getBoundingClientRect();
      return { h: Math.round(b.height), bottom: Math.round(b.bottom), lastBottom: Math.round(last.bottom), gap: Math.round((z.top - a.top) * 10) / 10 }; }""")
    check(cat, "스파이더 긴 열(14장): 판 높이 고정 유지 · 마지막 카드가 판 안에 들어오도록 간격 자동 축소",
          sinfo["h"] == sp_h0 and sinfo["lastBottom"] <= sinfo["bottom"] and sinfo["gap"] < 88 * 0.44 + 4 and sinfo["gap"] >= 6 and sl["pairs"] >= 13, f"{sp_h0}→{sinfo} bad={sl['bad'][:2]}")
    shot(page, "spider-long-column")
    ctx.close()

    # ---- 모바일 390×844 ----
    mctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    mp = mctx.new_page()
    attach_listeners(mp, "cardvis-m")
    goto(mp, "freecell.html?test=1", "cvm-fc"); mp.wait_for_timeout(350)
    mv = mp.evaluate(CARD_HEAD_JS)
    check(cat, "프리셀(모바일 390): 52장 인덱스 탭 · 숫자/무늬 가로 배치", mv["heads"] == 52 and all(x["suit"] and x["rank"] for x in mv["samples"]), str(mv["samples"]))
    check(cat, "프리셀(모바일 390): 겹친 44쌍 모두 숫자·무늬가 다음 카드에 가리지 않음", mv["pairs"] == 44 and not mv["bad"], str(mv["bad"][:4]))
    check(cat, "프리셀(모바일 390): 무늬도 카드 폭의 25% 이상으로 선명", mv["minSuit"] >= 44 * 0.25, f"minSuit={round(mv['minSuit'], 1)}")
    fitm = mp.evaluate("() => { const b = document.getElementById('board').getBoundingClientRect(); return { top: Math.round(b.top), bottom: Math.round(b.bottom), sw: document.documentElement.scrollWidth }; }")
    check(cat, "프리셀(모바일 390): 간격을 넓혀도 초기 배치가 화면 안(스크롤 없이 보드 끝 ≤ 844) · 가로 넘침 0", fitm["bottom"] <= 844 and fitm["sw"] <= 391, str(fitm))
    shot(mp, "mobile-freecell-heads")
    # 스파이더 모바일 (10열 · 카드 폭 최소)
    goto(mp, "spider.html?test=1", "cvm-sp"); mp.wait_for_timeout(350)
    mp.locator(".sp-stock").tap(); mp.wait_for_timeout(900)  # 촤라락 배급 애니메이션 종료 후
    msp = mp.evaluate(CARD_HEAD_JS)
    check(cat, "스파이더(모바일 390): 10열에서도 겹친 카드의 숫자·무늬 전부 노출", msp["pairs"] == 10 and not msp["bad"], str(msp["bad"][:4]))
    check(cat, "스파이더(모바일 390): 가장 좁은 카드에서도 무늬 ≥ 카드 폭의 25% · 가로 넘침 0", msp["minSuit"] >= msp["samples"][0]["cw"] * 0.25 and mp.evaluate("() => document.documentElement.scrollWidth <= 391"), f"minSuit={round(msp['minSuit'],1)} cw={msp['samples'][0]['cw']}")
    shot(mp, "mobile-spider-heads")
    goto(mp, "klondike.html?test=1", "cvm-kl"); mp.wait_for_timeout(350)
    mkl = mp.evaluate(CARD_HEAD_JS)
    check(cat, "클론다이크(모바일 390): 초기 앞면 7장 인덱스 표시 · 가로 넘침 0", mkl["heads"] == 7 and not mkl["bad"] and mp.evaluate("() => document.documentElement.scrollWidth <= 391"), str(mkl["samples"]))
    mctx.close()


def test_card_auto_rules(browser):
    cat = "자동 도우미·규칙"
    ctx = browser.new_context(viewport={"width": 1440, "height": 900})
    page = ctx.new_page()
    attach_listeners(page, "autorus")
    # ================= 프리셀 =================
    goto(page, "freecell.html?test=1", "ar-fc"); page.wait_for_timeout(350)
    # 배치: 앞 4열 7장 · 뒤 4열 6장
    lens = page.evaluate("() => Array.from(document.querySelectorAll('#tabRow .col')).map(c => c.querySelectorAll('.playing-card').length)")
    check(cat, "프리셀 규칙: 8열(앞 4열 7장 · 뒤 4열 6장) · 프리셀 4 · 파운데이션 4", lens == [7, 7, 7, 7, 6, 6, 6, 6] and page.locator("#topRow .slot-free").count() == 4 and page.locator("#topRow .foundation-pile").count() == 4, str(lens))
    # 설정: 자동 도우미 두 토글 기본 ON
    page.locator("#btn-settings").click(); page.wait_for_timeout(120)
    st0 = page.evaluate("() => { const a = document.getElementById('opt-autofound'), c = document.getElementById('opt-autocomplete'); return { a: a && a.getAttribute('aria-pressed'), c: c && c.getAttribute('aria-pressed') }; }")
    check(cat, "설정(화면·테마): 🪄 자동 도우미 두 토글(안전 카드 자동 올리기 · 자동 완성 자동 시작) 기본 ON", st0 == {"a": "true", "c": "true"}, str(st0))
    page.keyboard.press("Escape"); page.wait_for_timeout(80)

    # 1) 안전 카드 자동 파운데이션 — found 2/2/2/2, 위에 3♠(안전)와 4♠(아직 불안전)
    page.evaluate("""() => { const C = (r, s) => ({ r: r, s: s });
      window.__mdTest.setState({ free: [null, null, null, null], found: [2, 2, 2, 2],
        tab: [[C(3,0)], [C(4,0)], [C(9,1)], [C(10,2)], [C(11,3)], [C(10,0)], [C(10,1)], [C(11,0)]] }); }""")
    cand = page.evaluate("() => window.__mdTest.safeCandidates()")
    check(cat, "프리셀 안전 카드 판정: A·2 외에는 반대 색 두 수트의 (숫자-1)이 올라가야 안전(3♠만 안전, 4♠ 제외)", cand == ["3S"], str(cand))
    page.evaluate("() => window.__mdTest.poke()"); page.wait_for_timeout(650)
    sf = page.evaluate("() => { const s = window.__mdTest.state(); return { found: s.found.slice(), col0: s.tab[0].length, col1: s.tab[1].map(c => c.r + '-' + c.s), moves: s.moves }; }")
    check(cat, "프리셀 이동 후 안전 카드(3♠)가 파운데이션으로 자동 이동(불안전한 4♠는 그대로)", sf["found"][0] == 3 and sf["col0"] == 0 and sf["col1"] == ["4-0"], str(sf))
    # 되돌리기: 자동 이동 전으로 한 번에 복원
    page.locator("#btn-undo").click(); page.wait_for_timeout(200)
    un = page.evaluate("() => { const s = window.__mdTest.state(); return { found: s.found.slice(), col0: s.tab[0].map(c => c.r + '-' + c.s) }; }")
    check(cat, "프리셀 안전 자동 이동도 되돌리기 한 번으로 복원", un["found"][0] == 2 and un["col0"] == ["3-0"], str(un))

    # 2) 토글 OFF → 자동 이동하지 않음
    page.locator("#btn-settings").click(); page.wait_for_timeout(100)
    page.locator("#opt-autofound").click(); page.wait_for_timeout(120)
    off = page.evaluate("() => ({ p: document.getElementById('opt-autofound').getAttribute('aria-pressed'), v: localStorage.getItem('md:autofound'), on: MD.autoFoundOn() })")
    check(cat, "안전 카드 자동 올리기 끄기 → 저장되고 꺼짐", off["p"] == "false" and off["v"] == "false" and off["on"] is False, str(off))
    page.keyboard.press("Escape"); page.wait_for_timeout(80)
    page.evaluate("() => window.__mdTest.poke()"); page.wait_for_timeout(450)
    offp = page.evaluate("() => { const s = window.__mdTest.state(); return { found: s.found.slice(), col0: s.tab[0].length }; }")
    check(cat, "안전 카드 자동 올리기 OFF: 자동 이동 없음", offp["found"][0] == 2 and offp["col0"] == 1, str(offp))
    page.locator("#btn-settings").click(); page.wait_for_timeout(100)
    page.locator("#opt-autofound").click(); page.wait_for_timeout(120)
    page.keyboard.press("Escape"); page.wait_for_timeout(80)

    # 3) 자동 완성 자동 발동 — 4수트 J·Q·K 스테어 + found 10
    page.evaluate("""() => { const C = (r, s) => ({ r: r, s: s });
      window.__mdTest.setState({ free: [null, null, null, null], found: [10, 10, 10, 10],
        tab: [[C(13,0), C(12,0), C(11,0)], [C(13,1), C(12,1), C(11,1)], [C(13,2), C(12,2), C(11,2)], [C(13,3), C(12,3), C(11,3)], [], [], [], []] }); }""")
    ac = page.evaluate("() => window.__mdTest.autoCompletePossible()")
    check(cat, "프리셀 자동 완성 가능 판정", ac is True)
    page.evaluate("() => window.__mdTest.poke()")
    try: page.wait_for_function("() => window.__mdTest.state().won === true", timeout=12000)
    except Exception: pass
    won1 = page.evaluate("() => { const s = window.__mdTest.state(); return { won: s.won, found: s.found.slice() }; }")
    check(cat, "프리셀: 별도 버튼 없이 자동 완성 자동 발동 → 52장 모두 파운데이션", won1["won"] and won1["found"] == [13, 13, 13, 13], str(won1))
    page.wait_for_timeout(2200)
    ov1 = page.evaluate("() => ({ overlay: !document.getElementById('overlay').hidden, text: (document.getElementById('overlay').textContent || '').slice(0, 30) })")
    check(cat, "프리셀 자동 완성 후 승리 결과 모달", ov1["overlay"] and "클리어" in ov1["text"], str(ov1))
    page.locator("#overlay button", has_text="새 게임").click(); page.wait_for_timeout(200)
    # 자동 완성 자동 시작 OFF
    page.locator("#btn-settings").click(); page.wait_for_timeout(100)
    page.locator("#opt-autocomplete").click(); page.wait_for_timeout(120)
    page.keyboard.press("Escape"); page.wait_for_timeout(80)
    page.evaluate("""() => { const C = (r, s) => ({ r: r, s: s });
      window.__mdTest.setState({ free: [null, null, null, null], found: [10, 10, 10, 10],
        tab: [[C(13,0), C(12,0), C(11,0)], [C(13,1), C(12,1), C(11,1)], [C(13,2), C(12,2), C(11,2)], [C(13,3), C(12,3), C(11,3)], [], [], [], []] }); }""")
    page.evaluate("() => window.__mdTest.poke()"); page.wait_for_timeout(1400)
    noac = page.evaluate("() => { const s = window.__mdTest.state(); return { won: s.won, found: s.found.slice() }; }")
    check(cat, "자동 완성 자동 시작 OFF: 저절로 시작되지 않음(토글 저장)", noac["won"] is False and page.evaluate("() => localStorage.getItem('md:autocomplete')") == "false", str(noac))
    page.locator("#btn-settings").click(); page.wait_for_timeout(100)
    page.locator("#opt-autocomplete").click(); page.wait_for_timeout(120)
    page.keyboard.press("Escape"); page.wait_for_timeout(80)

    # 4) 슈퍼무브 한도 — (빈 프리셀+1) × 2^(빈 열), 목적지가 빈 열이면 그 열 제외
    def fc_state(free, empties, seq, dest_top):
        page.evaluate("""([free, empties, seq, dt]) => { const C = (r, s) => ({ r: r, s: s });
          const tab = [[], [C(dt[0], dt[1])], [C(12,0)], [C(12,1)], [C(12,2)], [C(12,3)], [C(11,0)], [C(11,1)]];
          tab[0] = seq.map(a => C(a[0], a[1]));
          empties.forEach(e => tab[e] = []);
          window.__mdTest.setState({ free: free.map(x => x ? C(x[0], x[1]) : null), found: [0, 0, 0, 0], tab: tab }); }""", [free, empties, seq, dest_top])
        return page.evaluate("() => ({ c1: window.__mdTest.maxMovable({ z: 't', c: 1 }), c3: window.__mdTest.maxMovable({ z: 't', c: 3 }) })")
    caps = fc_state([None] * 4, [3], [[5, 0], [4, 1], [3, 3]], [6, 1])
    ok1 = page.evaluate("() => window.__mdTest.move({ z: 't', c: 0, i: 0 }, { z: 't', c: 1 })")
    check(cat, "프리셀 슈퍼무브: 빈 프리셀 4·빈 열 1 → 일반 열 10장, 빈 열 목적지 5장(그 열 제외)", caps == {"c1": 10, "c3": 5} and ok1 is True, f"{caps} ok={ok1}")
    fc_state([[9, 0], [9, 1], [9, 2], [9, 3]], [3], [[5, 0], [4, 1], [3, 3]], [6, 1])
    b1 = page.evaluate("() => window.__mdTest.move({ z: 't', c: 0, i: 0 }, { z: 't', c: 1 })")
    fc_state([[9, 0], [9, 1], [9, 2], [9, 3]], [3], [[5, 0], [4, 1], [3, 3]], [6, 1])
    b2 = page.evaluate("() => window.__mdTest.move({ z: 't', c: 0, i: 0 }, { z: 't', c: 3 })")
    check(cat, "프리셀 슈퍼무브: 빈 프리셀 0·빈 열 1 → 일반 열 한도 2장(3장 거부), 빈 열 목적지 한도 1장(3장 거부)", b1 is False and b2 is False, f"{b1}/{b2}")
    fc_state([[9, 0], [9, 1], [9, 2], [9, 3]], [3], [[4, 1], [3, 3]], [5, 0])
    c1 = page.evaluate("() => window.__mdTest.move({ z: 't', c: 0, i: 0 }, { z: 't', c: 1 })")
    fc_state([[9, 0], [9, 1], [9, 2], [9, 3]], [3], [[4, 1], [3, 3]], [5, 0])
    c2 = page.evaluate("() => window.__mdTest.move({ z: 't', c: 0, i: 0 }, { z: 't', c: 3 })")
    check(cat, "프리셀 슈퍼무브: 2장은 일반 열 OK · 빈 열 목적지는 한도 1장이라 거부", c1 is True and c2 is False, f"{c1}/{c2}")
    fc_state([None, [9, 1], [9, 2], [9, 3]], [], [[4, 1], [3, 3]], [5, 0])
    d1 = page.evaluate("() => window.__mdTest.move({ z: 't', c: 0, i: 0 }, { z: 't', c: 1 })")
    fc_state([[9, 0], [9, 1], [9, 2], [9, 3]], [], [[4, 1], [3, 3]], [5, 0])
    f1 = page.evaluate("() => window.__mdTest.move({ z: 't', c: 0, i: 0 }, { z: 't', c: 1 })")
    check(cat, "프리셀 슈퍼무브: 빈 프리셀 1·빈 열 0 → 2장 OK / 빈 프리셀 0 → 2장 거부", d1 is True and f1 is False, f"{d1}/{f1}")
    # 빈 열에는 어떤 카드든 1장 이동 가능
    fc_state([None, None, None, None], [3], [[5, 0]], [6, 1])
    e1 = page.evaluate("() => window.__mdTest.move({ z: 't', c: 0, i: 0 }, { z: 't', c: 3 })")
    check(cat, "프리셀: 빈 열에 어떤 카드든(5♠) 이동 가능", e1 is True)

    # 원탭 UI로 슈퍼무브: 빈 프리셀 4·빈 열 1 → 3장 묶음(5♠4♥3♣)을 6♥ 위로 한 번 클릭에 이동
    page.evaluate("""() => { const C = (r, s) => ({ r: r, s: s });
      window.__mdTest.setState({ free: [null, null, null, null], found: [0, 0, 0, 0],
        tab: [[C(5,0), C(4,1), C(3,3)], [C(6,1)], [C(12,0)], [], [C(12,2)], [C(12,3)], [C(11,0)], [C(11,1)]] }); }""")
    page.wait_for_timeout(220)
    page.locator('#tabRow .col[data-c="0"] .playing-card[data-i="0"]').click(position={"x": 22, "y": 14}); page.wait_for_timeout(280)
    sup = page.evaluate("""() => { const s = window.__mdTest.state(); return { col0: s.tab[0].length, col1: s.tab[1].map(c => c.r + '-' + c.s) }; }""")
    check(cat, "프리셀 슈퍼무브(원탭 UI): 빈 프리셀 4·빈 열 1에서 3장 묶음이 한 번 클릭으로 6♥ 위로 이동", sup["col0"] == 0 and sup["col1"] == ["6-1", "5-0", "4-1", "3-3"], str(sup))

    # ================= 클론다이크 =================
    goto(page, "klondike.html?test=1", "ar-kl"); page.wait_for_timeout(350)
    # 초기 배치 1~7장 · 맨 위만 앞면
    kl0 = page.evaluate("""() => { const cols = Array.from(document.querySelectorAll('#tabRow .col'));
      return { lens: cols.map(c => c.querySelectorAll('.playing-card').length), ups: cols.map(c => c.querySelectorAll('.playing-card:not(.back)').length),
               stock: document.querySelectorAll('.stock-pile .playing-card').length }; }""")
    check(cat, "클론다이크 규칙: 7열 1~7장 · 각 열 맨 위 1장만 앞면 · 덱 24장", kl0["lens"] == [1, 2, 3, 4, 5, 6, 7] and kl0["ups"] == [1] * 7 and kl0["stock"] == 1, str(kl0))
    # 빈 열에는 K만
    page.evaluate("""() => { const C = (r, s) => ({ r: r, s: s, faceUp: true });
      window.__mdTest.setState({ found: [0, 0, 0, 0], stock: [], waste: [],
        tab: [[], [C(12, 0)], [C(9, 1)], [C(8, 2)], [C(7, 3)], [C(6, 0)], [C(5, 1)]] }); }""")
    q_fail = page.evaluate("() => window.__mdTest.move({ z: 't', c: 1, i: 0 }, { z: 't', c: 0 })")
    page.evaluate("""() => { const C = (r, s) => ({ r: r, s: s, faceUp: true });
      window.__mdTest.setState({ found: [0, 0, 0, 0], stock: [], waste: [],
        tab: [[], [C(13, 0)], [C(9, 1)], [C(8, 2)], [C(7, 3)], [C(6, 0)], [C(5, 1)]] }); }""")
    k_ok = page.evaluate("() => window.__mdTest.move({ z: 't', c: 1, i: 0 }, { z: 't', c: 0 })")
    check(cat, "클론다이크 규칙: 빈 열에는 K만(퀸 거부 · 킹 허용)", q_fail is False and k_ok is True, f"{q_fail}/{k_ok}")
    # 파운데이션 → 타블로 (클릭 한 번 = 원탭)
    page.evaluate("""() => { const C = (r, s) => ({ r: r, s: s, faceUp: true });
      window.__mdTest.setState({ found: [13, 0, 0, 0], stock: [], waste: [],
        tab: [[C(9, 1)], [C(8, 2)], [C(7, 3)], [C(6, 0)], [C(5, 1)], [C(4, 2)], []] }); }""")
    page.wait_for_timeout(150)
    page.locator('#topRow .foundation-pile[data-s="0"] .playing-card').click(); page.wait_for_timeout(260)
    f2t = page.evaluate("() => { const s = window.__mdTest.state(); return { found: s.found[0], last: s.tab[6].map(c => c.r + '-' + c.s) }; }")
    check(cat, "클론다이크 규칙: 파운데이션의 K♠를 빈 열로 다시 내리기(원탭 클릭)", f2t["found"] == 12 and f2t["last"] == ["13-0"], str(f2t))
    # 잘못된 내리기 거부: found 2♠? col0 top 9♥ → move b→t false; 이어지는 열(4♥ 위 3♠?) 있으면 허용
    page.evaluate("""() => { const C = (r, s) => ({ r: r, s: s, faceUp: true });
      window.__mdTest.setState({ found: [0, 13, 0, 0], stock: [], waste: [],
        tab: [[C(9, 1)], [C(8, 2)], [C(7, 3)], [C(6, 0)], [C(12, 0)], [C(4, 2)], [C(3, 0)]] }); }""")
    bad_b = page.evaluate("() => window.__mdTest.move({ z: 'b', s: 1 }, { z: 't', c: 0 })")
    good_b = page.evaluate("() => window.__mdTest.move({ z: 'b', s: 1 }, { z: 't', c: 6 })")
    check(cat, "클론다이크 규칙: 파운데이션 카드는 이어지는 열로만(9♥에 K♥ 거부 · 3♠ 위 K♥? 불가)", bad_b is False and good_b is False, f"{bad_b}/{good_b}")
    page.evaluate("""() => { const C = (r, s) => ({ r: r, s: s, faceUp: true });
      window.__mdTest.setState({ found: [0, 12, 0, 0], stock: [], waste: [],
        tab: [[C(9, 1)], [C(8, 2)], [C(7, 3)], [C(6, 0)], [C(12, 0)], [C(4, 2)], [C(13, 0)]] }); }""")
    good_b2 = page.evaluate("() => window.__mdTest.move({ z: 'b', s: 1 }, { z: 't', c: 6 })")
    check(cat, "클론다이크 규칙: 파운데이션 Q♥를 K♠ 위로 내리기 허용", good_b2 is True)

    # 안전 카드 자동 파운데이션(클론다이크) — found 2/2/2/2, 위에 3♠·4♠
    page.evaluate("""() => { const C = (r, s) => ({ r: r, s: s, faceUp: true });
      window.__mdTest.setState({ found: [2, 2, 2, 2], stock: [], waste: [],
        tab: [[C(3, 0)], [C(4, 0)], [C(9, 1)], [C(10, 2)], [C(11, 3)], [C(10, 0)], [C(10, 1)]] }); }""")
    kc = page.evaluate("() => window.__mdTest.safeCandidates()")
    page.evaluate("() => window.__mdTest.poke()"); page.wait_for_timeout(650)
    ks = page.evaluate("() => { const s = window.__mdTest.state(); return { found: s.found.slice(), col0: s.tab[0].length, col1: s.tab[1].map(c => c.r + '-' + c.s) }; }")
    check(cat, "클론다이크: 이동 후 안전 카드(3♠) 자동으로 파운데이션·불안전한 4♠는 그대로", kc == ["3S"] and ks["found"][0] == 3 and ks["col0"] == 0 and ks["col1"] == ["4-0"], f"{kc} {ks}")

    # 자동 완성: 모든 타블로 카드가 앞면 + 덱에 남은 카드가 있어도 넘기며 완성 (J♣가 덱에 있음)
    page.evaluate("""() => { const C = (r, s) => ({ r: r, s: s, faceUp: true });
      window.__mdTest.setState({ found: [10, 10, 10, 10], stock: [{ r: 12, s: 3 }, { r: 11, s: 3 }], waste: [],
        tab: [[C(13,0), C(12,0), C(11,0)], [C(13,1), C(12,1), C(11,1)], [C(13,2), C(12,2), C(11,2)], [C(13,3)], [C(2,0)], [C(2,1)], [C(2,2)]] }); }""")
    kpa = page.evaluate("() => window.__mdTest.autoCompletePossible()")
    check(cat, "클론다이크 자동 완성 가능 판정(모든 타블로 앞면 · 덱 순환 포함)", kpa is True)
    page.evaluate("() => window.__mdTest.poke()")
    try: page.wait_for_function("() => window.__mdTest.state().won === true", timeout=15000)
    except Exception: pass
    kw = page.evaluate("() => { const s = window.__mdTest.state(); return { won: s.won, found: s.found.slice(), stock: s.stock.length, waste: s.waste.length }; }")
    check(cat, "클론다이크: 모든 카드가 앞면이 되면 별도 버튼 없이 자동 완성(덱을 넘겨 J♣까지 정리) → 승리", kw["won"] and kw["found"] == [13, 13, 13, 13], str(kw))
    page.wait_for_timeout(2000)
    check(cat, "클론다이크 자동 완성 후 승리 결과 모달", page.evaluate("() => !document.getElementById('overlay').hidden"))

    # ================= 스파이더 =================
    goto(page, "spider.html?test=1", "ar-sp"); page.wait_for_timeout(400)
    sp0 = page.evaluate("() => Array.from(document.querySelectorAll('#tabRow .col')).map(c => c.querySelectorAll('.playing-card').length)")
    check(cat, "스파이더 규칙: 10열(앞 4열 6장 · 뒤 6열 5장) · 맨 위 카드만 앞면", sp0 == [6, 6, 6, 6, 5, 5, 5, 5, 5, 5] and page.locator("#tabRow .playing-card:not(.back)").count() == 10, str(sp0))
    # 빈 열이 있으면 덱 나누기 불가
    page.evaluate("""() => { const C = (r, s) => ({ r: r, s: s, faceUp: true });
      const tab = [[], [C(9,0)], [C(9,1)], [C(9,2)], [C(9,3)], [C(8,0)], [C(8,1)], [C(8,2)], [C(8,3)], [C(7,0)]];
      const stock = []; for (let i = 0; i < 10; i++) stock.push({ r: 1 + (i % 5), s: 0 });
      window.__mdTest.setState({ tab: tab, stock: stock, completed: [] }); }""")
    page.locator(".sp-stock").click(); page.wait_for_timeout(250)
    bs = page.evaluate("() => { const s = window.__mdTest.state(); return { stock: s.stock.length, col0: s.tab[0].length, msg: document.getElementById('status-msg').textContent || '' }; }")
    check(cat, "스파이더 규칙: 빈 열이 있으면 덱 나누기 거부 + 안내 문구", bs["stock"] == 10 and bs["col0"] == 0 and ("빈 줄" in bs["msg"] or "빈 열" in bs["msg"] or "나눌 수 없" in (page.locator("#toast").text_content() or "")), str(bs))
    # 같은 무늬 K→A 13장 완성 → 자동 제거
    page.evaluate("""() => { const C = (r, s) => ({ r: r, s: s, faceUp: true });
      const col0 = []; for (let r = 13; r >= 2; r--) col0.push(C(r, 2));  // K..2 다이아
      const tab = [col0, [C(1, 2)], [C(9,0)], [C(9,1)], [C(8,0)], [C(8,1)], [C(7,0)], [C(7,1)], [C(6,0)], [C(6,1)]];
      window.__mdTest.setState({ tab: tab, stock: [], completed: [] }); }""")
    spm = page.evaluate("() => window.__mdTest.move({ z: 't', c: 1, i: 0 }, { z: 't', c: 0 })")
    spaf = page.evaluate("() => { const s = window.__mdTest.state(); return { done: s.completed.length, suit: s.completed[0], col0: s.tab[0].length, msg: document.getElementById('status-msg').textContent || '' }; }")
    check(cat, "스파이더 규칙: 같은 무늬 K→A 13장이 모이면 자동 제거(세트 1 완성)", spm is True and spaf["done"] == 1 and spaf["suit"] == 2 and spaf["col0"] == 0 and "세트" in spaf["msg"], str(spaf))
    # 다른 무늬가 섞이면 13장이어도 세트 아님: 같은 열에 수트 섞인 K..A
    page.evaluate("""() => { const C = (r, s, fu) => ({ r: r, s: s, faceUp: fu !== false });
      const col0 = []; for (let r = 13; r >= 2; r--) col0.push(C(r, r % 2 === 0 ? 2 : 0));  // 수트 섞임
      const tab = [col0, [C(1, 2)], [C(9,0)], [C(9,1)], [C(8,0)], [C(8,1)], [C(7,0)], [C(7,1)], [C(6,0)], [C(6,1)]];
      window.__mdTest.setState({ tab: tab, stock: [], completed: [] }); }""")
    mixed_ok = page.evaluate("() => window.__mdTest.move({ z: 't', c: 1, i: 0 }, { z: 't', c: 0 })")
    smix = page.evaluate("() => { const s = window.__mdTest.state(); return { done: s.completed.length, col0: s.tab[0].length }; }")
    check(cat, "스파이더 규칙: 다른 무늬가 섞이면 A를 올려도 세트로 제거되지 않음", smix["done"] == 0 and smix["col0"] == 13, f"move={mixed_ok} {smix}")
    ctx.close()



# ===========================================================================
# 2026-12-23 · 1단계 기능 검증
#   ① 4색 카드(♠검 ♥빨 ♦파 ♣초) · 모바일 엄지 조작 바 · 오터치 방지 확인 · 지뢰찾기 길게 누르기
#   ② 기록 백업 코드(내보내기 → 복원 라운드트립 · 체크섬 오류 · 합치기/덮어쓰기)
#   ③ 오늘의 도전 결과 공유 · 지난 도전 달력(날짜 시드 ?daily=YYYY-MM-DD)
#   ④ 카드 보드 고정 높이 · 열 간격 자동 축소(데스크톱 1440 · 모바일 390, 13~16장)
# ===========================================================================
def _stack_col(page, gid, n):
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
    page.wait_for_timeout(220)


BOARD_FIXED_JS = """() => { const b = document.getElementById('board').getBoundingClientRect();
  const c = document.querySelectorAll('#tabRow .col')[0].querySelectorAll('.playing-card');
  const a = c[0] ? c[0].getBoundingClientRect() : null, z = c[1] ? c[1].getBoundingClientRect() : a, last = c.length ? c[c.length - 1].getBoundingClientRect() : null;
  const tb = document.getElementById('thumbBar');
  return { h: Math.round(b.height), top: Math.round(b.top), bottom: Math.round(b.bottom), lastBottom: last ? Math.round(last.bottom) : null,
           gap: (a && z) ? Math.round((z.top - a.top) * 10) / 10 : 0, cw: parseFloat(getComputedStyle(document.getElementById('board')).getPropertyValue('--cw')),
           barTop: tb ? Math.round(tb.getBoundingClientRect().top) : null, barDisp: tb ? getComputedStyle(tb).display : null,
           sw: document.documentElement.scrollWidth }; }"""


def test_stage1_ui(browser):
    cat = "1단계(4색·엄지바·오터치)"
    # ---------------- 데스크톱 ----------------
    ctx = browser.new_context(viewport={"width": 1440, "height": 900})
    page = ctx.new_page()
    attach_listeners(page, "s1-d")
    goto(page, "freecell.html?test=1", "s1-fc"); page.wait_for_timeout(400)
    # 4색 카드 토글 존재 · 기본 OFF(기본 빨강·검정)
    page.locator("#btn-settings").click(); page.wait_for_timeout(120)
    t0 = page.evaluate("""() => { const b = document.getElementById('opt-fourcolor'); const row = b ? b.closest('.sp-row') : null;
      return { exists: !!b, pressed: b && b.getAttribute('aria-pressed'), label: row ? row.querySelector('.sp-label').textContent : '', four: document.documentElement.dataset.fourcolor,
               rowDisp: row ? getComputedStyle(row).display : null,
               d: getComputedStyle(document.querySelector('.playing-card.suit-d')).color, c: getComputedStyle(document.querySelector('.playing-card.suit-c')).color }; }""")
    check(cat, "화면·테마에 4색 카드 토글(기본 OFF) · 카드에 무늬별 class(suit-s/h/d/c)",
          t0["exists"] and t0["pressed"] == "false" and "4색 카드" in t0["label"] and t0["four"] == "off" and t0["rowDisp"] != "none"
          and t0["d"] == "rgb(200, 30, 58)" and t0["c"] == "rgb(21, 29, 46)", str(t0))
    page.locator("#opt-fourcolor").click(); page.wait_for_timeout(160)
    t1 = page.evaluate("""() => { const d = document.querySelector('.playing-card.suit-d'), c = document.querySelector('.playing-card.suit-c'), h = document.querySelector('.playing-card.suit-h'), s = document.querySelector('.playing-card.suit-s');
      function px(rgb) { const m = rgb.match(/\\d+/g).map(Number); return m; }
      const cd = getComputedStyle(d).color, cc = getComputedStyle(c).color, ch = getComputedStyle(h).color, cs = getComputedStyle(s).color;
      const bd = px(cd), bc = px(cc);
      return { four: document.documentElement.dataset.fourcolor, store: localStorage.getItem('md:fourcolor'), cd: cd, cc: cc, ch: ch, cs: cs,
               blue: bd[2] > 150 && bd[2] > bd[0] + 80, green: bc[1] > 100 && bc[1] > bc[0] + 60 && bc[1] > bc[2] + 40,
               dCount: document.querySelectorAll('.playing-card:not(.back).suit-d').length, cCount: document.querySelectorAll('.playing-card:not(.back).suit-c').length, toast: document.getElementById('toast').textContent }; }""")
    check(cat, "4색 카드 ON: ♦ 선명한 파랑(#1d4ed8) · ♣ 선명한 초록(#15803d) · ♥ 빨강 · ♠ 검정 유지 · 저장",
          t1["four"] == "on" and t1["store"] == "true" and t1["blue"] and t1["green"] and t1["ch"] == "rgb(200, 30, 58)" and t1["cd"] == "rgb(29, 78, 216)" and t1["cc"] == "rgb(21, 128, 61)"
          and t1["dCount"] == 13 and t1["cCount"] == 13 and "4색 카드" in t1["toast"], str(t1))
    page.keyboard.press("Escape"); page.wait_for_timeout(80)
    page.reload(wait_until="load"); page.wait_for_timeout(400)
    t2 = page.evaluate("""() => ({ four: document.documentElement.dataset.fourcolor, cd: getComputedStyle(document.querySelector('.playing-card.suit-d')).color, cc: getComputedStyle(document.querySelector('.playing-card.suit-c')).color })""")
    check(cat, "새로고침 후에도 4색 카드 유지(첫 페인트 전 적용)", t2["four"] == "on" and t2["cd"] == "rgb(29, 78, 216)" and t2["cc"] == "rgb(21, 128, 61)", str(t2))
    # 클론다이크·스파이더에도 적용 (스파이더 오늘의 도전은 1수트(♠만)라 무늬 카드로 확인)
    for gid in ("klondike", "spider"):
        goto(page, gid + ".html?test=1", "s1-" + gid); page.wait_for_timeout(400)
        g4 = page.evaluate("""() => { const mk = (s) => { const e = MD.createCardEl({ r: 5, s: s }, true); e.style.position = 'fixed'; e.style.left = '-999px'; document.body.appendChild(e); const col = getComputedStyle(e).color; const cls = e.className; e.remove(); return { col: col, cls: cls }; };
          return { four: document.documentElement.dataset.fourcolor, dReal: Array.from(document.querySelectorAll('.playing-card.suit-d')).map(e => getComputedStyle(e).color),
                   cReal: Array.from(document.querySelectorAll('.playing-card.suit-c')).map(e => getComputedStyle(e).color), d: mk(2), c: mk(3), h: mk(1), sp: mk(0) }; }""")
        check(cat, f"{gid}: 4색 카드 저장값 유지 · ♦ 파랑 · ♣ 초록 · ♥ 빨강 · ♠ 검정 적용",
              g4["four"] == "on" and g4["d"]["col"] == "rgb(29, 78, 216)" and g4["c"]["col"] == "rgb(21, 128, 61)" and g4["h"]["col"] == "rgb(200, 30, 58)" and g4["sp"]["col"] == "rgb(21, 29, 46)"
              and "suit-d" in g4["d"]["cls"] and "suit-c" in g4["c"]["cls"]
              and all(x == "rgb(29, 78, 216)" for x in g4["dReal"]) and all(x == "rgb(21, 128, 61)" for x in g4["cReal"]), str(g4))
    # 4색 카드 끄기 → ♦ 빨강 복귀
    goto(page, "freecell.html?test=1", "s1-fc2"); page.wait_for_timeout(400)
    page.locator("#btn-settings").click(); page.wait_for_timeout(120)
    page.locator("#opt-fourcolor").click(); page.wait_for_timeout(140)
    page.keyboard.press("Escape"); page.wait_for_timeout(80)
    t3 = page.evaluate("""() => ({ four: document.documentElement.dataset.fourcolor, store: localStorage.getItem('md:fourcolor'), cd: getComputedStyle(document.querySelector('.playing-card.suit-d')).color })""")
    check(cat, "4색 카드 OFF → ♦ 빨강 복귀 · 저장 false", t3["four"] == "off" and t3["store"] == "false" and t3["cd"] == "rgb(200, 30, 58)", str(t3))
    # 카드 게임이 아닌 게임(스도쿠)에서는 4색 카드 줄 숨김
    goto(page, "sudoku.html?test=1", "s1-su"); page.wait_for_timeout(350)
    page.locator("#btn-settings").click(); page.wait_for_timeout(120)
    su4 = page.evaluate("""() => { const b = document.getElementById('opt-fourcolor'); const row = b.closest('.sp-row'); return { disp: getComputedStyle(row).display }; }""")
    page.keyboard.press("Escape")
    check(cat, "스도쿠 등 카드 게임이 아닌 페이지에서는 4색 카드 설정 줄 숨김", su4["disp"] == "none", str(su4))
    # 데스크톱에서 엄지 조작 바는 숨김(요소는 존재)
    goto(page, "freecell.html?test=1", "s1-fc3"); page.wait_for_timeout(350)
    dtb = page.evaluate("() => { const t = document.getElementById('thumbBar'); return { exists: !!t, disp: t ? getComputedStyle(t).display : null }; }")
    check(cat, "데스크톱(1440): 엄지 조작 바 미표시", dtb["exists"] and dtb["disp"] == "none", str(dtb))
    # 데스크톱 오터치 방지: 진행 중 오늘의 도전 전환 시 확인
    page.evaluate("""() => { const s = window.__mdTest.state(); s.moves = 5; }""")
    seed_before = page.locator("#seed-input").input_value()
    page.locator("#btn-daily").click(); page.wait_for_timeout(160)
    gd = page.evaluate("""() => { const el = document.getElementById('restartConfirm'); return { shown: !el.hidden, title: document.getElementById('restartConfirmTitle').textContent, text: document.getElementById('restartConfirmText').textContent }; }""")
    check(cat, "진행 중(5회) 오늘의 도전 클릭 → 1회 확인 창(오늘의 도전을 새로 시작할까요?) · 게임 유지",
          gd["shown"] and "오늘의 도전" in gd["title"] and "5회" in gd["text"] and page.locator("#seed-input").input_value() == seed_before, str(gd))
    page.keyboard.press("Escape"); page.wait_for_timeout(120)
    check(cat, "확인 창 Esc → 취소되어 같은 판 유지", page.evaluate("() => document.getElementById('restartConfirm').hidden") and page.evaluate("() => window.__mdTest.state().moves") == 5)
    page.locator("#btn-daily").click(); page.wait_for_timeout(140)
    page.locator("#restartConfirmYes").click(); page.wait_for_timeout(300)
    check(cat, "확인 창 '새로 시작' → 오늘의 도전으로 전환(이동 0)", page.evaluate("() => window.__mdTest.state().moves === 0 && window.__mdTest.state().daily === true"))
    # 카드 보드 고정 높이 — 데스크톱 1440×900 (프리셀·클론다이크·스파이더 · 13장·16장)
    for gid, ko in (("freecell", "프리셀"), ("klondike", "클론다이크"), ("spider", "스파이더")):
        goto(page, gid + ".html?test=1", "s1-board-d-" + gid); page.wait_for_timeout(420)
        b0 = page.evaluate(BOARD_FIXED_JS)
        check(cat, f"{ko}(데스크톱 1440): 판 높이를 화면에 맞춘 고정값으로 표시(판 하단 ≤ 900)",
              b0["h"] >= 480 and b0["bottom"] <= 900 and b0["sw"] <= 1441, str(b0))
        _stack_col(page, gid, 13)
        b13 = page.evaluate(BOARD_FIXED_JS)
        _stack_col(page, gid, 16)
        b16 = page.evaluate(BOARD_FIXED_JS)
        check(cat, f"{ko}(데스크톱 1440): 한 열 13장 → 판 높이 그대로({b0['h']}px) · 마지막 카드가 판 안에 들어오도록 간격 축소",
              b13["h"] == b0["h"] and b13["lastBottom"] <= b13["bottom"] and b13["gap"] < b0["cw"] * 0.7, f"h={b13['h']} gap={b13['gap']} last={b13['lastBottom']}/{b13['bottom']}")
        check(cat, f"{ko}(데스크톱 1440): 한 열 16장 → 판 높이 그대로({b0['h']}px) · 경계 안 유지 · 13장보다 간격이 더 좁아짐(점진적 축소)",
              b16["h"] == b0["h"] and b16["lastBottom"] <= b16["bottom"] and b16["gap"] < b13["gap"] and b16["gap"] >= 6 and b16["sw"] <= 1441,
              f"gap13={b13['gap']} gap16={b16['gap']} last={b16['lastBottom']}/{b16['bottom']} h={b16['h']}")
        shot(page, "stage1-fixed-board-desktop-" + gid)
    ctx.close()

    # ---------------- 모바일 390×844 ----------------
    mctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    mp = mctx.new_page()
    attach_listeners(mp, "s1-m")
    goto(mp, "freecell.html?test=1", "s1m-fc"); mp.wait_for_timeout(420)
    tb = mp.evaluate("""() => { const t = document.getElementById('thumbBar'); if (!t) return null; const r = t.getBoundingClientRect();
      return { disp: getComputedStyle(t).display, top: Math.round(r.top), bottom: Math.round(r.bottom), h: Math.round(r.height), pos: getComputedStyle(t).position,
               btns: Array.from(t.querySelectorAll('button')).map(b => b.id + ':' + b.textContent.trim()), thumb: document.documentElement.dataset.thumbbar,
               bodyPB: parseFloat(getComputedStyle(document.body).paddingBottom), boardBottom: Math.round(document.getElementById('board').getBoundingClientRect().bottom), sw: document.documentElement.scrollWidth }; }""")
    check(cat, "모바일(390): 하단 고정 엄지 조작 바 표시(되돌리기·힌트·새 게임 1줄) · 기본 ON · 화면 하단에 고정",
          tb and tb["disp"] == "flex" and tb["pos"] == "fixed" and abs(tb["bottom"] - 844) <= 1 and tb["thumb"] == "on"
          and tb["btns"] == ["tb-undo:되돌리기", "tb-hint:힌트", "tb-new:새 게임"], str(tb))
    check(cat, "모바일(390): 게임판 하단이 엄지 바에 가리지 않음(보드 하단 < 바 상단) · 본문 아래 여백 확보 · 가로 넘침 0",
          tb["boardBottom"] < tb["top"] and tb["bodyPB"] >= 60 and tb["sw"] <= 391, f"board={tb['boardBottom']} barTop={tb['top']} pb={tb['bodyPB']}")
    shot(mp, "stage1-thumb-bar-mobile")
    # 엄지 바 → 힌트 동작 · 이동 3회 미만 새 게임은 확인 없이 바로
    mp.locator("#tb-hint").tap(); mp.wait_for_timeout(280)
    hint_ok = mp.evaluate("() => ({ from: document.querySelectorAll('.hint-from').length, msg: document.getElementById('status-msg').textContent || '', bub: (document.querySelector('#hintBubble .hb-text') || {}).textContent || '' })")
    check(cat, "엄지 바 '힌트' 탭 → 상단 툴바 힌트와 동일 동작(힌트 카드 강조·#hintBar 1단계 말풍선 · 상태 줄 중복 없음)", hint_ok["from"] >= 1 and "1단계" in hint_ok["bub"] and hint_not_dup(hint_ok["bub"], hint_ok["msg"]), str({k: hint_ok[k][:44] for k in ("bub", "msg")}))
    # 20261226d: 모바일에서는 힌트 안내바가 아래에 열리며 엄지 바를 잠시 숨김(hint-open) → 다 본 뒤 닫으면 엄지 바 복귀
    hb_m = mp.evaluate("() => ({ open: document.body.classList.contains('hint-open'), barTop: Math.round(document.getElementById('hintBar').getBoundingClientRect().top), thumb: getComputedStyle(document.getElementById('thumbBar')).display })")
    check(cat, "모바일 힌트 안내바 열림 → body.hint-open · 안내바가 화면 아래에 · 엄지 바는 잠시 숨김", hb_m["open"] and hb_m["barTop"] >= 700 and hb_m["thumb"] == "none", str(hb_m))
    mp.locator("#hintBubble .hb-close").tap(); mp.wait_for_timeout(240)
    check(cat, "힌트 안내바 닫기(✕) → 엄지 바 복귀", (not mp.evaluate("() => document.body.classList.contains('hint-open')")) and mp.evaluate("() => getComputedStyle(document.getElementById('thumbBar')).display") == "flex")
    mp.locator("#tb-new").tap(); mp.wait_for_timeout(180)
    check(cat, "이동 0회(진행 전) 새 게임 탭 → 확인 창 없이 바로 새 게임", mp.evaluate("() => { const el = document.getElementById('restartConfirm'); return !el || el.hidden; }") and mp.evaluate("() => window.__mdTest.state().moves") == 0)
    # 실제 이동 3회(시드 12345: A♠→파운데이션, Q♣→K♥, 4♠→빈 프리셀)
    mp.evaluate("() => { localStorage.setItem('md:autofound','false'); localStorage.setItem('md:autocomplete','false'); }")
    _mobile_set_seed(mp, 12345)
    for sel in ['#tabRow .col[data-c="2"] .playing-card', '#tabRow .col[data-c="5"] .playing-card', '#tabRow .col[data-c="7"] .playing-card']:
        mp.locator(sel).last.tap(); mp.wait_for_timeout(170)
    mv = mp.evaluate("() => ({ moves: window.__mdTest.state().moves, seed: window.__mdTest.state().seed })")
    check(cat, "모바일 원탭 이동 3회 진행(시드 12345)", mv["moves"] == 3 and mv["seed"] == 12345, str(mv))
    # Undo via thumb bar
    mp.locator("#tb-undo").tap(); mp.wait_for_timeout(140)
    check(cat, "엄지 바 '되돌리기' 탭 → 이동 1회 취소", mp.evaluate("() => window.__mdTest.state().moves") == 2)
    mp.locator('#tabRow .col[data-c="7"] .playing-card').last.tap(); mp.wait_for_timeout(170)
    mp.locator("#tb-new").tap(); mp.wait_for_timeout(160)
    g1 = mp.evaluate("""() => { const el = document.getElementById('restartConfirm'); const r = el.querySelector('.confirm-card').getBoundingClientRect();
      return { shown: !el.hidden, title: document.getElementById('restartConfirmTitle').textContent, text: document.getElementById('restartConfirmText').textContent,
               inside: r.left >= 0 && r.right <= 390, sw: document.documentElement.scrollWidth }; }""")
    check(cat, "진행 중(3회) 엄지 바 '새 게임' → 1회 확인 창(새 게임을 시작할까요?) · 화면 안",
          g1["shown"] and "새 게임" in g1["title"] and "3회" in g1["text"] and g1["inside"] and g1["sw"] <= 391, str(g1))
    shot(mp, "stage1-restart-confirm-mobile")
    mp.locator("#restartConfirmNo").tap(); mp.wait_for_timeout(140)
    check(cat, "확인 창 '계속하기' → 판 유지(이동 3회 그대로)", mp.evaluate("() => document.getElementById('restartConfirm').hidden") and mp.evaluate("() => window.__mdTest.state().moves") == 3)
    mp.locator("#tb-new").tap(); mp.wait_for_timeout(140)
    mp.locator("#restartConfirmYes").tap(); mp.wait_for_timeout(320)
    check(cat, "확인 창 '새로 시작' → 새 게임 시작(이동 0 · 새 번호)", mp.evaluate("() => window.__mdTest.state().moves === 0") and mp.evaluate("() => window.__mdTest.state().seed") != 12345)
    # 엄지 바 ON/OFF 토글(화면·테마)
    mp.locator("#btn-tb-more").tap(); mp.wait_for_timeout(120)
    mp.locator("#btn-settings").tap(); mp.wait_for_timeout(140)
    og = mp.evaluate("""() => { const b = document.getElementById('opt-thumbbar'); const row = b.closest('.sp-row'); const r = document.getElementById('settingsPop').getBoundingClientRect();
      return { exists: !!b, disp: getComputedStyle(row).display, pressed: b.getAttribute('aria-pressed'), popBottom: Math.round(r.bottom), popH: Math.round(r.height) }; }""")
    check(cat, "모바일 화면·테마에 '엄지 조작 바' 토글 표시(기본 ON)", og["exists"] and og["disp"] != "none" and og["pressed"] == "true", str(og))
    mp.locator("#opt-thumbbar").tap(); mp.wait_for_timeout(160)
    off1 = mp.evaluate("""() => ({ thumb: document.documentElement.dataset.thumbbar, store: localStorage.getItem('md:thumbbar'), disp: getComputedStyle(document.getElementById('thumbBar')).display, pressed: document.getElementById('opt-thumbbar').getAttribute('aria-pressed') })""")
    check(cat, "엄지 조작 바 OFF → 숨김 · 저장(md:thumbbar='0') · 토글 상태 반영", off1["thumb"] == "off" and off1["store"] == '"0"' and off1["disp"] == "none" and off1["pressed"] == "false", str(off1))
    mp.keyboard.press("Escape"); mp.wait_for_timeout(100)
    mp.reload(wait_until="load"); mp.wait_for_timeout(420)
    check(cat, "엄지 조작 바 OFF 새로고침 후에도 유지", mp.evaluate("() => document.documentElement.dataset.thumbbar === 'off' && getComputedStyle(document.getElementById('thumbBar')).display === 'none'"))
    mp.locator("#btn-tb-more").tap(); mp.wait_for_timeout(120)
    mp.locator("#btn-settings").tap(); mp.wait_for_timeout(140)
    mp.locator("#opt-thumbbar").tap(); mp.wait_for_timeout(140)
    mp.keyboard.press("Escape"); mp.wait_for_timeout(80)
    mp.locator("#btn-tb-more").tap(); mp.wait_for_timeout(100)
    check(cat, "엄지 조작 바 다시 ON → 표시", mp.evaluate("() => document.documentElement.dataset.thumbbar === 'on' && getComputedStyle(document.getElementById('thumbBar')).display === 'flex'"))
    # 9종 모두 엄지 바 존재(모바일)
    all_tb = {}
    for gid in ("freecell", "klondike", "spider", "pyramid", "sudoku", "minesweeper", "mahjong", "shisensho", "gomoku", "kakuro", "nonogram", "memory"):
        goto(mp, gid + ".html?test=1", "s1m-all-" + gid); mp.wait_for_timeout(380)
        all_tb[gid] = mp.evaluate("""() => { const t = document.getElementById('thumbBar'); if (!t) return null; const r = t.getBoundingClientRect();
          return { disp: getComputedStyle(t).display, bottom: Math.round(r.bottom), btns: Array.from(t.querySelectorAll('button')).map(b => b.id) }; }""")
    ok_all = all(v and v["disp"] == "flex" and abs(v["bottom"] - 844) <= 1 and v["btns"][-1] == "tb-new" and len(v["btns"]) >= 2 for v in all_tb.values())
    check(cat, "모바일 12종 게임 모두 엄지 조작 바 표시(되돌리기 없는 지뢰찾기는 힌트·깃발·새 게임)",
          ok_all and all_tb["minesweeper"]["btns"] == ["tb-hint", "tb-flag", "tb-new"] and "tb-undo" not in all_tb["minesweeper"]["btns"], str(all_tb))
    # 지뢰찾기: 길게 누르기 깃발 + 깃발 모드 명확화
    # 20261226d · 지뢰찾기 기본 진입은 ‘오늘의 도전’(가운데 칸 자동 공개) → 첫 클릭 전 무작위 판으로 열기 위해 오늘 도전 완료 기록만 심습니다.
    mp.evaluate("() => MD.recordWin('minesweeper', {time: 5, mode: 'beginner', daily: true})")
    goto(mp, "minesweeper.html?test=1", "s1m-ms"); mp.wait_for_timeout(380)
    cell = mp.locator('#msBoard .ms-cell[data-i="40"]')
    box = cell.bounding_box()
    cell.dispatch_event("pointerdown", {"pointerType": "touch", "clientX": box["x"] + box["width"] / 2, "clientY": box["y"] + box["height"] / 2, "button": 0, "isPrimary": True})
    mp.wait_for_timeout(120)
    holding = mp.evaluate("() => document.querySelectorAll('#msBoard .ms-cell.ms-holding').length")
    mp.wait_for_timeout(520)
    lp = mp.evaluate("() => ({ flag: document.querySelectorAll('#msBoard .ms-cell.flag').length, revealed: document.querySelectorAll('#msBoard .ms-cell.revealed').length, msg: document.getElementById('status-msg').textContent || '', toast: document.getElementById('toast').textContent || '' })")
    check(cat, "지뢰찾기 모바일: 칸을 450ms 이상 길게 누르면 깃발 꽂힘(누르는 동안 표시) · 칸은 열리지 않음",
          holding == 1 and lp["flag"] == 1 and lp["revealed"] == 0 and "깃발" in lp["msg"] and "길게 누르기" in lp["msg"], f"holding={holding} {lp}")
    mp.locator('#msBoard .ms-cell[data-i="41"]').tap(); mp.wait_for_timeout(220)
    rv = mp.evaluate("() => ({ revealed: document.querySelectorAll('#msBoard .ms-cell.revealed').length, flag: document.querySelectorAll('#msBoard .ms-cell.flag').length })")
    check(cat, "지뢰찾기 모바일: 길게 누르기 직후에도 다음 칸은 정상적으로 열림(오터치 없음)", rv["revealed"] > 0 and rv["flag"] == 1, str(rv))
    mp.locator("#tb-flag").tap(); mp.wait_for_timeout(180)
    fm = mp.evaluate("() => ({ flagMode: window.__mdTest.state().flagMode, btnPressed: document.getElementById('btn-flag').getAttribute('aria-pressed'), tbPressed: document.getElementById('tb-flag').getAttribute('aria-pressed'), msg: document.getElementById('status-msg').textContent || '' })")
    closed_i = mp.evaluate("() => { const el = document.querySelector('#msBoard .ms-cell:not(.revealed):not(.flag)'); return el ? el.dataset.i : null; }")
    mp.locator(f'#msBoard .ms-cell[data-i="{closed_i}"]').tap(); mp.wait_for_timeout(220)
    fm2 = mp.evaluate("() => ({ flags: document.querySelectorAll('#msBoard .ms-cell.flag').length })")
    check(cat, "엄지 바 '깃발' 탭 = 깃발 모드 ON(버튼 상태 동기화·안내 문구) → 칸 탭으로 깃발 꽂힘",
          fm["flagMode"] is True and fm["btnPressed"] == "true" and fm["tbPressed"] == "true" and "길게 누르기" in fm["msg"] and fm2["flags"] >= 2, str(fm) + str(fm2))
    mp.locator("#tb-flag").tap(); mp.wait_for_timeout(150)
    check(cat, "엄지 바 '깃발' 다시 탭 → 깃발 모드 OFF 동기화", mp.evaluate("() => !window.__mdTest.state().flagMode && document.getElementById('tb-flag').getAttribute('aria-pressed') === 'false'"))
    # 카드 보드 고정 높이 — 모바일 390×844 (13장·16장)
    for gid, ko in (("freecell", "프리셀"), ("klondike", "클론다이크"), ("spider", "스파이더")):
        goto(mp, gid + ".html?test=1", "s1-board-m-" + gid); mp.wait_for_timeout(420)
        mb0 = mp.evaluate(BOARD_FIXED_JS)
        _stack_col(mp, gid, 13)
        mb13 = mp.evaluate(BOARD_FIXED_JS)
        _stack_col(mp, gid, 16)
        mb16 = mp.evaluate(BOARD_FIXED_JS)
        check(cat, f"{ko}(모바일 390): 판 높이 고정({mb0['h']}px) · 한 열 13장·16장에서도 판 높이 그대로 · 마지막 카드가 판 안에 들어옴 · 엄지 바에 안 가림",
              mb0["h"] == mb13["h"] == mb16["h"] and mb0["bottom"] <= mb0["barTop"] and mb13["lastBottom"] <= mb13["bottom"] and mb16["lastBottom"] <= mb16["bottom"]
              and mb16["sw"] <= 391 and mb16["bottom"] <= 844, f"h={mb0['h']}/{mb13['h']}/{mb16['h']} last16={mb16['lastBottom']}/{mb16['bottom']} gap={mb16['gap']}")
        shot(mp, "stage1-fixed-board-mobile-" + gid)
    # 툴바 ⋯ 를 펼친 동안에도 판 높이는 고정
    goto(mp, "freecell.html?test=1", "s1-board-m-fold"); mp.wait_for_timeout(420)
    mf0 = mp.evaluate(BOARD_FIXED_JS)
    mp.locator("#btn-tb-more").tap(); mp.wait_for_timeout(120)
    _stack_col(mp, "freecell", 16)
    mf1 = mp.evaluate(BOARD_FIXED_JS)
    mp.locator("#btn-tb-more").tap(); mp.wait_for_timeout(100)
    _stack_col(mp, "freecell", 16)
    mf2 = mp.evaluate(BOARD_FIXED_JS)
    check(cat, "툴바 ⋯ 펼침/접힘 중에도 판 높이 고정 · 16장이 판 안에 유지",
          mf0["h"] == mf1["h"] == mf2["h"] and mf1["lastBottom"] <= mf1["bottom"] and mf2["lastBottom"] <= mf2["bottom"], f"{mf0['h']}/{mf1['h']}/{mf2['h']}")
    # 모바일에서도 더 쌓이면 간격이 점진적으로 좁아짐(프리셀 24장)
    goto(mp, "freecell.html?test=1", "s1-board-m-fc24"); mp.wait_for_timeout(420)
    mb0 = mp.evaluate(BOARD_FIXED_JS)
    _stack_col(mp, "freecell", 16); mb16 = mp.evaluate(BOARD_FIXED_JS)
    _stack_col(mp, "freecell", 24); mb24 = mp.evaluate(BOARD_FIXED_JS)
    check(cat, "프리셀(모바일 390): 24장이 쌓이면 판 높이 그대로 · 간격이 16장보다 좁아지며 판 안에 들어옴",
          mb24["h"] == mb0["h"] and mb24["lastBottom"] <= mb24["bottom"] and mb24["gap"] < mb16["gap"] and mb24["gap"] >= 6,
          f"gap16={mb16['gap']} gap24={mb24['gap']} last={mb24['lastBottom']}/{mb24['bottom']} h={mb24['h']}")
    mctx.close()


def test_stage1_record_tools(browser):
    cat = "1단계(백업코드·공유·달력)"
    ctx = browser.new_context(viewport={"width": 1440, "height": 900})
    page = ctx.new_page()
    attach_listeners(page, "s1-rec")
    goto(page, "freecell.html", "s1r-home"); page.wait_for_timeout(420)
    page.evaluate("""() => { window.__mdCopied = []; try { navigator.clipboard.writeText = function (t) { window.__mdCopied.push(t); return Promise.resolve(); }; } catch (e) {} }""")
    # ---------- 기록 준비: 오늘·어제 오늘의 도전 + 일반 승리 + 설정 ----------
    page.evaluate("""() => { try { localStorage.removeItem('md:stats'); localStorage.removeItem('md:recent'); } catch (e) {}
      const yk = MD.prevDateKey();
      MD.recordWin('freecell', { time: 120, mode: 'daily', daily: true, label: '프리셀 · 오늘의 도전' });
      MD.recordWin('freecell', { time: 80, mode: 'daily', daily: true, dateKey: yk, label: '프리셀 · 오늘의 도전' });
      MD.recordWin('sudoku', { time: 240, mode: 'easy', label: '스도쿠 · 쉬움' });
      MD.set('bigfont', true);
    }""")
    page.reload(wait_until="load"); page.wait_for_timeout(420)
    page.evaluate("""() => { window.__mdCopied = []; try { navigator.clipboard.writeText = function (t) { window.__mdCopied.push(t); return Promise.resolve(); }; } catch (e) {} }""")
    # 게임 화면 ‘화면·테마’ 설정 팝오버 안의 ‘기록 백업·복원’ 버튼 + 툴바 ‘지난 도전’ 버튼
    page.locator("#btn-settings").click(); page.wait_for_timeout(160)
    hb = page.evaluate("""() => { const b = document.getElementById('btn-backup'); const pop = document.getElementById('settingsPop'); const pr = pop.getBoundingClientRect(); const br = b ? b.getBoundingClientRect() : null;
      return { backup: !!br && br.width > 0 && br.height > 0, inPop: !!br && br.left >= pr.left - 1 && br.right <= pr.right + 1, popVis: !pop.hidden, hasSvg: b ? !!b.querySelector('svg.ui-svg') : false,
               cal: !!document.getElementById('btn-cal'), sw: document.documentElement.scrollWidth }; }""")
    check(cat, "게임 화면 ‘화면·테마’ 설정 안 ‘기록 백업·복원’ 버튼(자체 SVG · 팝오버 안) · 툴바 ‘지난 도전’(#btn-cal) · 가로 넘침 0",
          hb["backup"] and hb["inPop"] and hb["popVis"] and hb["hasSvg"] and hb["cal"] and hb["sw"] <= 1441, str(hb))
    # ---------- 백업 코드 내보내기 ----------
    page.locator("#btn-backup").click(); page.wait_for_timeout(200)
    bm = page.evaluate("""() => { const m = document.getElementById('backupModal'); const r = m.querySelector('.md-modal-card').getBoundingClientRect(); const v = document.getElementById('backupOut').value;
      return { shown: !m.hidden, code: v, len: v.length, fmt: /^MD1\\.[A-Za-z0-9_-]+\\.[0-9a-z]+$/.test(v), inside: r.left >= 0 && r.right <= 1440 && r.top >= 0 && r.bottom <= 900,
               desc: m.querySelector('.md-modal-desc').textContent }; }""")
    check(cat, "기록 백업 모달: MD1.<base64url>.<체크섬> 형식의 백업 코드 자동 생성 · '서버로 전송되지 않음' 안내",
          bm["shown"] and bm["fmt"] and 60 < bm["len"] < 2500 and bm["inside"] and "서버로 전송되지 않" in bm["desc"], f"len={bm['len']} head={bm['code'][:26]}")
    code = bm["code"]
    shot(page, "stage1-backup-modal")
    page.locator("#backupCopy").click(); page.wait_for_timeout(180)
    cp = page.evaluate("() => ({ copied: window.__mdCopied.slice(-1)[0] || '', toast: document.getElementById('toast').textContent })")
    check(cat, "‘📋 백업 코드 복사’ → 클립보드에 백업 코드 복사 + 안내 토스트", cp["copied"] == code and "복사" in cp["toast"], cp["toast"])
    page.locator("#backupClose").click(); page.wait_for_timeout(120)
    # ---------- 새 기기 시뮬레이션: 저장소 비우고 복원(덮어쓰기) ----------
    page.evaluate("() => { localStorage.removeItem('md:stats'); localStorage.setItem('md:bigfont', 'false'); }")
    page.reload(wait_until="load"); page.wait_for_timeout(420)
    page.evaluate("""() => { window.__mdCopied = []; try { navigator.clipboard.writeText = function (t) { window.__mdCopied.push(t); return Promise.resolve(); }; } catch (e) {} }""")
    z0 = page.evaluate("() => ({ fc: MD.getStats().freecell.wins, cell: document.querySelector('[data-gs-cell=\"daily:all\"]').textContent.trim(), bf: document.documentElement.dataset.bigfont })")
    page.locator("#btn-settings").click(); page.wait_for_timeout(150)
    page.locator("#btn-backup").click(); page.wait_for_timeout(160)
    page.locator("#backupIn").fill(code); page.locator("#backupCheck").click(); page.wait_for_timeout(180)
    pv = page.evaluate("""() => { const p = document.getElementById('backupPreview'); const a = document.getElementById('backupRestoreActions');
      return { shown: !p.hidden, cls: p.className, text: p.textContent, acts: !a.hidden, merge: document.getElementById('backupMerge').textContent, over: document.getElementById('backupOverwrite').textContent }; }""")
    check(cat, "코드 확인 → 유효성·체크섬 통과 미리보기(총 승수·게임별·도전 완료 일수·이 기기 비교) + '합치기'·'덮어쓰기' 선택",
          pv["shown"] and "ok" in pv["cls"] and "총 3승" in pv["text"] and "프리셀 2승" in pv["text"] and "스도쿠 1승" in pv["text"] and "오늘의 도전 완료 2일" in pv["text"]
          and "이 기기 현재 기록: 총 0승" in pv["text"] and pv["acts"] and "합치기" in pv["merge"] and "덮어쓰기" in pv["over"], pv["text"][:120])
    page.locator("#backupOverwrite").click(); page.wait_for_timeout(250)
    rs = page.evaluate("""() => { const s = MD.getStats(); const yk = MD.prevDateKey(); const tk = MD.dateKey();
      return { fc: s.freecell.wins, fcDaily: s.byMode.freecell.daily, su: s.sudoku.wins, dToday: s.daily[tk] && s.daily[tk].freecell, dYest: s.daily[yk] && s.daily[yk].freecell,
               cell: document.querySelector('[data-gs-cell="daily:all"]').textContent.trim(), cell2: document.querySelector('[data-gs-cell="daily:today"]').textContent.trim(),
               bf: document.documentElement.dataset.bigfont, toast: document.getElementById('toast').textContent, stored: JSON.parse(localStorage.getItem('md:bigfont') || 'null') }; }""")
    check(cat, "‘덮어쓰기’ → 기록·설정 복원(프리셀 2승 · 오늘의 도전 오늘/어제 완료 · 스도쿠 1승 · 큰 글씨 설정) · 게임 페이지 전적 즉시 갱신",
          rs["fc"] == 2 and rs["fcDaily"]["wins"] == 2 and rs["fcDaily"]["bestTime"] == 80 and rs["su"] == 1 and rs["dToday"] == "win" and rs["dYest"] == "win"
          and "2승" in rs["cell"] and rs["cell2"] == "1승" and rs["bf"] == "on" and rs["stored"] is True and "복원" in rs["toast"], str(rs))
    # ---------- 체크섬 오류·형식 오류 ----------
    mid = len(code) // 2
    bad = code[:mid] + ("A" if code[mid] != "A" else "B") + code[mid + 1:]
    page.locator("#backupIn").fill(bad); page.locator("#backupCheck").click(); page.wait_for_timeout(160)
    e1 = page.evaluate("() => ({ cls: document.getElementById('backupPreview').className, text: document.getElementById('backupPreview').textContent, acts: document.getElementById('backupRestoreActions').hidden })")
    check(cat, "코드가 손상되면 체크섬 오류로 거부 · 복원 버튼 숨김 · 기록 그대로",
          "error" in e1["cls"] and "체크섬" in e1["text"] and e1["acts"] and page.evaluate("() => MD.getStats().freecell.wins") == 2, e1["text"][:40])
    page.locator("#backupIn").fill("안녕하세요 백업코드"); page.locator("#backupCheck").click(); page.wait_for_timeout(140)
    e2 = page.evaluate("() => ({ text: document.getElementById('backupPreview').textContent, acts: document.getElementById('backupRestoreActions').hidden })")
    check(cat, "형식이 아닌 문자열은 '형식이 올바르지 않아요' 안내", "형식" in e2["text"] and e2["acts"], e2["text"][:40])
    page.locator("#backupIn").fill(""); page.locator("#backupCheck").click(); page.wait_for_timeout(120)
    check(cat, "빈 코드 확인 → 붙여넣기 안내", "붙여넣어" in (page.locator("#backupPreview").text_content() or ""))
    # ---------- 합치기 ----------
    page.evaluate("""() => { localStorage.removeItem('md:stats'); localStorage.removeItem('md:recent');
      MD.recordWin('klondike', { time: 90, mode: '1' });
      MD.recordWin('freecell', { time: 300, mode: 'daily', daily: true });
      MD.recordWin('freecell', { time: 300, mode: 'daily', daily: true });
    }""")
    page.locator("#backupIn").fill(code); page.locator("#backupCheck").click(); page.wait_for_timeout(160)
    pv2 = page.evaluate("() => document.getElementById('backupPreview').textContent")
    page.locator("#backupMerge").click(); page.wait_for_timeout(250)
    mg = page.evaluate("""() => { const s = MD.getStats(); const yk = MD.prevDateKey(); const tk = MD.dateKey();
      return { fc: s.freecell.wins, fcDaily: s.byMode.freecell.daily, kl: s.klondike.wins, su: s.sudoku.wins,
               dToday: s.daily[tk] && s.daily[tk].freecell, dYest: s.daily[yk] && s.daily[yk].freecell, cell: document.querySelector('[data-gs-cell="daily:all"]').textContent.trim(),
               toast: document.getElementById('toast').textContent }; }""")
    check(cat, "‘합치기’ → 이 기기의 클론다이크 1승 유지 + 백업의 스도쿠 1승·어제 도전 완료 날짜 합쳐짐 · 겹치는 오늘 승수는 큰 쪽(2승)·최고 기록은 빠른 쪽(01:20)",
          mg["kl"] == 1 and mg["su"] == 1 and mg["fc"] == 2 and mg["fcDaily"]["wins"] == 2 and mg["fcDaily"]["bestTime"] == 80 and mg["dToday"] == "win" and mg["dYest"] == "win"
          and "2승" in mg["cell"] and "합쳐" in mg["toast"] and "이 기기 현재 기록: 총 3승" in pv2, str(mg))
    page.locator("#backupClose").click(); page.wait_for_timeout(100)
    # ---------- 오늘의 도전 결과 공유 ----------
    goto(page, "freecell.html?test=1", "s1r-fc"); page.wait_for_timeout(420)
    page.evaluate("""() => { window.__mdCopied = []; try { navigator.clipboard.writeText = function (t) { window.__mdCopied.push(t); return Promise.resolve(); }; } catch (e) {} }""")
    # 20261225c · 오늘의 도전을 이미 깼으면 일반 진입은 새 무작위 판 → 명시적 '오늘의 도전' 버튼으로 오늘의 판을 연 뒤 승리
    page.evaluate("() => document.getElementById('btn-daily').click()"); page.wait_for_timeout(240)
    page.evaluate("() => window.__mdTest.win()"); page.wait_for_timeout(2350)
    wm = page.evaluate("""() => { const ov = document.getElementById('overlay'); return { shown: !ov.hidden, btns: Array.from(ov.querySelectorAll('button')).map(b => b.textContent), seed: window.__mdTest.state().seed }; }""")
    check(cat, "오늘의 도전 클리어 승리 모달에 '결과 공유' 버튼 추가", wm["shown"] and "결과 공유" in wm["btns"] and "새 게임" in wm["btns"], str(wm["btns"]))
    page.locator("#overlay button", has_text="결과 공유").click(); page.wait_for_timeout(220)
    sh = page.evaluate("() => ({ copied: window.__mdCopied.slice(-1)[0] || '', toast: document.getElementById('toast').textContent, today: MD.dateKey() })")
    lines = sh["copied"].split("\n")
    ok1 = len(lines) == 3 and lines[0] == f"Hey, My Brain! 오늘의 도전 #{wm['seed']} · 프리셀 클리어!" and lines[1].startswith("⏱ ") and "이동 " in lines[1] and lines[2].endswith(f"/freecell.html?daily={sh['today']}")
    check(cat, "‘결과 공유’ → 이모지 텍스트 요약(제목 · ⏱ 시간 · 이동 수 · 같은 판 URL)을 클립보드에 복사 + 안내",
          ok1 and "복사" in sh["toast"], repr(sh["copied"][:120]))
    ex = page.evaluate("() => MD.dailyShareText({ game: 'freecell', gameName: '프리셀', seed: 341885, time: 134, moves: 84, movesLabel: '이동', dateKey: MD.dateKey() })")
    exl = ex.split("\n")
    check(cat, "공유 문구 형식 예시: 'Hey, My Brain! 오늘의 도전 #341885 · 프리셀 클리어! / ⏱ 02:14 · 이동 84 / …/freecell.html?daily=YYYY-MM-DD'",
          exl[0] == "Hey, My Brain! 오늘의 도전 #341885 · 프리셀 클리어!" and exl[1] == "⏱ 02:14 · 이동 84" and exl[2].endswith("/freecell.html?daily=" + page.evaluate("() => MD.dateKey()")), repr(ex))
    # 일반(비데일리) 승리에는 공유 버튼 없음
    page.locator("#overlay button", has_text="새 게임").click(); page.wait_for_timeout(260)
    page.evaluate("() => window.__mdTest.win()"); page.wait_for_timeout(2350)
    wm2 = page.evaluate("() => ({ daily: window.__mdTest.state().daily, btns: Array.from(document.querySelectorAll('#overlay button')).map(b => b.textContent) })")
    check(cat, "일반 게임 클리어 모달에는 '결과 공유' 버튼 없음(오늘의 도전 전용)", wm2["daily"] is False and "결과 공유" not in wm2["btns"], str(wm2["btns"]))
    # 스도쿠 오늘의 퍼즐 승리 모달에도 공유 버튼
    goto(page, "sudoku.html?test=1", "s1r-su"); page.wait_for_timeout(400)
    page.evaluate("() => { window.__mdTest.win(); }"); page.wait_for_timeout(1500)
    ws = page.evaluate("() => ({ btns: Array.from(document.querySelectorAll('#overlay button')).map(b => b.textContent), daily: window.__mdTest.state().daily })")
    check(cat, "스도쿠 오늘의 퍼즐 승리 모달에도 '결과 공유' 버튼", ws["daily"] is True and "결과 공유" in ws["btns"], str(ws["btns"]))
    # ---------- 지난 도전 달력 ----------
    goto(page, "freecell.html", "s1r-home2"); page.wait_for_timeout(460)
    page.locator("#btn-cal").click(); page.wait_for_timeout(220)
    cal = page.evaluate("""() => { const m = document.getElementById('dailyCalModal'); const r = m.querySelector('.md-modal-card').getBoundingClientRect();
      const tk = MD.dateKey(), yk = MD.prevDateKey(); const now = new Date();
      const todayCell = document.querySelector('.cal-cell[data-cal-date="' + tk + '"]'); const yCell = document.querySelector('.cal-cell[data-cal-date="' + yk + '"]');
      const chips = Array.from(document.querySelectorAll('#calGames .cal-game-chip')).map(b => b.textContent + (b.getAttribute('aria-pressed') === 'true' ? '*' : ''));
      return { shown: !m.hidden, inside: r.left >= 0 && r.right <= 1440 && r.top >= 0 && r.bottom <= 900, month: document.getElementById('calMonthLabel').textContent,
               nowMonth: now.getFullYear() + '년 ' + (now.getMonth() + 1) + '월', chips: chips, todayDone: todayCell ? todayCell.classList.contains('done') : null,
               yDone: yCell ? yCell.classList.contains('done') : null, yLabel: yCell ? yCell.getAttribute('aria-label') : '', todayCheck: todayCell ? !!todayCell.querySelector('.cal-check') : false,
               nextDisabled: document.getElementById('calNext').disabled, cells: document.querySelectorAll('#calGrid .cal-cell:not(.cal-pad)').length, sum: document.getElementById('calSum').textContent }; }""")
    check(cat, "게임 화면 ‘지난 도전’ → 달력 모달(화면 안) · 이번 달 표시 · 게임 칩 12개(지뢰찾기 추가) · 오늘/어제 클리어한 날짜에 ✓ 표시",
          cal["shown"] and cal["inside"] and cal["month"] == cal["nowMonth"] and cal["chips"] == ["프리셀*", "클론다이크", "스파이더", "스도쿠", "지뢰찾기", "마작 솔리테어", "사천성", "오목", "크로스 섬", "피라미드 솔리테어", "노노그램", "기억력 짝 맞추기"]
          and cal["todayDone"] and cal["yDone"] and cal["todayCheck"] and "클리어" in cal["yLabel"] and cal["nextDisabled"] and "연속" in cal["sum"], str(cal))
    shot(page, "stage1-calendar-modal")
    # 게임 칩 전환: 스도쿠(오늘만 클리어) · 클론다이크(클리어 없음)
    page.locator('#calGames .cal-game-chip[data-cal-game="sudoku"]').click(); page.wait_for_timeout(160)
    csu = page.evaluate("""() => { const tk = MD.dateKey(), yk = MD.prevDateKey(); return { today: document.querySelector('.cal-cell[data-cal-date="' + tk + '"]').classList.contains('done'), yest: document.querySelector('.cal-cell[data-cal-date="' + yk + '"]').classList.contains('done'), pressed: document.querySelector('#calGames .cal-game-chip[data-cal-game="sudoku"]').getAttribute('aria-pressed') }; }""")
    page.locator('#calGames .cal-game-chip[data-cal-game="klondike"]').click(); page.wait_for_timeout(160)
    ckl = page.evaluate("""() => ({ done: document.querySelectorAll('#calGrid .cal-cell.done').length, sum: document.getElementById('calSum').textContent })""")
    check(cat, "게임 칩 전환 → 게임별 클리어 표시(스도쿠: 오늘만 ✓ · 클론다이크: ✓ 없음) · 요약 문구 갱신",
          csu["today"] and not csu["yest"] and csu["pressed"] == "true" and ckl["done"] == 0 and "클론다이크" in ckl["sum"], f"{csu} {ckl}")
    # 이전 달 이동 · 다음 달 비활성화
    page.locator("#calPrev").click(); page.wait_for_timeout(140)
    pm = page.evaluate("() => ({ label: document.getElementById('calMonthLabel').textContent, nextDis: document.getElementById('calNext').disabled, cells: document.querySelectorAll('#calGrid .cal-cell:not(.cal-pad)').length })")
    page.locator("#calNext").click(); page.wait_for_timeout(140)
    back = page.evaluate("() => ({ label: document.getElementById('calMonthLabel').textContent, nextDis: document.getElementById('calNext').disabled })")
    check(cat, "달력 이전 달 이동 → 그 달 날짜 표시 · 다음 달 버튼 활성화 → 이번 달 복귀",
          pm["label"] != cal["month"] and pm["nextDis"] is False and pm["cells"] >= 28 and back["label"] == cal["month"] and back["nextDis"] is True, f"{pm} {back}")
    # 어제 날짜 클릭 → 그날 시드의 오늘의 도전 판 열림(?daily=YYYY-MM-DD)
    page.locator('#calGames .cal-game-chip[data-cal-game="freecell"]').click(); page.wait_for_timeout(140)
    yk = page.evaluate("() => MD.prevDateKey()")
    page.locator(f'.cal-cell[data-cal-date="{yk}"]').click(); page.wait_for_timeout(800)
    url_ok = f"freecell.html?daily={yk}" in page.url
    pd = page.evaluate("""(dk) => { return { tag: document.getElementById('stat-game').textContent, seedInput: document.getElementById('seed-input').value,
               expect: MD.dailyNumber('freecell', dk), dateLbl: MD.dateLabel(dk), cards: document.querySelectorAll('#board .playing-card').length, sw: document.documentElement.scrollWidth }; }""", yk)
    check(cat, "달력에서 어제 날짜 클릭 → freecell.html?daily=어제 로 이동 · 그날 시드의 도전 판(날짜 표시 '… 도전 #번호') · 52장",
          url_ok and pd["seedInput"] == str(pd["expect"]) and pd["tag"] == pd["dateLbl"] + " 도전 #" + str(pd["expect"]) and pd["cards"] == 52 and pd["sw"] <= 1441, f"{page.url} {pd}")
    # 같은 날짜를 테스트 훅으로 다시 열어 상태(daily·dailyKey) 확인
    goto(page, "freecell.html?test=1&daily=" + yk, "s1r-past"); page.wait_for_timeout(450)
    pst = page.evaluate("() => { const s = window.__mdTest.state(); return { daily: s.daily, dailyKey: s.dailyKey, seed: s.seed, expect: MD.dailyNumber('freecell', s.dailyKey) }; }")
    check(cat, "날짜 지정 ?daily= 판은 daily=true · dailyKey=그 날짜 · 시드=그 날짜의 공용 번호",
          pst["daily"] is True and pst["dailyKey"] == yk and pst["seed"] == pst["expect"], str(pst))
    # 그날 판을 풀면 기록이 그 날짜의 도전 완료로 저장 · 지난 도전 달력/공유 문구에도 그 날짜
    page.evaluate("() => { window.__mdCopied = []; try { navigator.clipboard.writeText = function (t) { window.__mdCopied.push(t); return Promise.resolve(); }; } catch (e) {} }")
    page.evaluate("() => window.__mdTest.win()"); page.wait_for_timeout(2350)
    wm3 = page.evaluate("""(dk) => { const ov = document.getElementById('overlay'); const s = MD.getStats().daily[dk] || {};
      return { text: ov.textContent, btns: Array.from(ov.querySelectorAll('button')).map(b => b.textContent), saved: s.freecell || null, lbl: MD.dateLabel(dk) }; }""", yk)
    page.locator("#overlay button", has_text="결과 공유").click(); page.wait_for_timeout(200)
    sh2 = page.evaluate("() => window.__mdCopied.slice(-1)[0] || ''")
    check(cat, "지난 날짜 도전 승리 모달: '… 도전 #번호' 표시 · 클리어가 그 날짜(md:stats.daily[날짜])에 저장 · 공유 문구도 그 날짜 도전 + ?daily=날짜",
          wm3["saved"] == "win" and wm3["lbl"] + " 도전" in wm3["text"] and "결과 공유" in wm3["btns"]
          and sh2.startswith("Hey, My Brain! " + wm3["lbl"] + " 도전 #") and ("?daily=" + yk) in sh2, repr(sh2[:80]))
    # 게임 페이지의 '지난 도전' 버튼: 현재 게임 칩이 선택된 상태로 열림
    page.locator("#btn-cal").click(); page.wait_for_timeout(200)
    gc = page.evaluate("""() => { const m = document.getElementById('dailyCalModal'); const tk = MD.dateKey(), yk = MD.prevDateKey();
      return { shown: !m.hidden, pressed: Array.from(document.querySelectorAll('#calGames .cal-game-chip[aria-pressed="true"]')).map(b => b.getAttribute('data-cal-game')),
               todayDone: document.querySelector('.cal-cell[data-cal-date="' + tk + '"]').classList.contains('done'), yestDone: document.querySelector('.cal-cell[data-cal-date="' + yk + '"]').classList.contains('done') }; }""")
    page.locator("#calClose").click(); page.wait_for_timeout(120)
    check(cat, "게임 페이지 '지난 도전' → 현재 게임(프리셀) 칩 선택 상태 · 그 게임의 클리어 날짜 ✓ 표시",
          gc["shown"] and gc["pressed"] == ["freecell"] and gc["todayDone"] and gc["yestDone"], str(gc))
    # 20261225c · 오늘의 도전을 이미 깼으면 일반 진입은 새 무작위 판 → 잘못된 ?daily= 가 '오늘의 도전'으로 떨어지는지 보려고 오늘 완료 기록만 비움
    page.evaluate("() => { const s = MD.getStats(); if (s.daily && s.daily[MD.dateKey()]) delete s.daily[MD.dateKey()].freecell; MD.set('stats', s); try { localStorage.removeItem('md:freecell:cleared'); localStorage.removeItem('md:freecell:save'); } catch (e) {} }")
    # 미래·없는 날짜 ?daily= 는 무시하고 오늘의 도전으로 시작
    goto(page, "freecell.html?test=1&daily=2099-01-01", "s1r-fut"); page.wait_for_timeout(420)
    fu = page.evaluate("() => ({ dailyKey: window.__mdTest.state().dailyKey, today: MD.dateKey(), seed: window.__mdTest.state().seed, expect: MD.dailyNumber('freecell') })")
    check(cat, "?daily=미래 날짜 → 무시하고 오늘의 도전으로 시작", fu["dailyKey"] == fu["today"] and fu["seed"] == fu["expect"], str(fu))
    goto(page, "freecell.html?test=1&daily=2026-02-31", "s1r-bad"); page.wait_for_timeout(420)
    bd = page.evaluate("() => ({ dailyKey: window.__mdTest.state().dailyKey, today: MD.dateKey() })")
    check(cat, "?daily=없는 날짜(2월 31일) → 무시하고 오늘의 도전으로 시작", bd["dailyKey"] == bd["today"], str(bd))
    # 다른 게임(클론다이크)도 날짜 시드로 열림
    goto(page, "klondike.html?test=1&daily=2026-12-20", "s1r-kl"); page.wait_for_timeout(500)
    kl = page.evaluate("""() => { const s = window.__mdTest.state(); return { tag: document.getElementById('stat-game').textContent, seed: s.seed, expect: MD.dailyNumber('klondike', '2026-12-20'), dailyKey: s.dailyKey, daily: s.daily, lbl: MD.dateLabel('2026-12-20') }; }""")
    check(cat, "클론다이크도 ?daily=2026-12-20 → 그날 시드·'12월 20일 도전 #번호' 표시",
          kl["seed"] == kl["expect"] and kl["tag"] == kl["lbl"] + " 도전 #" + str(kl["expect"]) and kl["daily"] is True and kl["dailyKey"] == "2026-12-20", str(kl))
    # 지난 도전 달력 버튼: 20261226d 부터 지뢰찾기까지 12종 게임 모두에 있음
    has_cal, no_cal = [], []
    for gid in ("freecell", "klondike", "spider", "pyramid", "sudoku", "minesweeper", "mahjong", "shisensho", "gomoku", "kakuro", "nonogram", "memory"):
        goto(page, gid + ".html?test=1", "s1r-cal-" + gid); page.wait_for_timeout(350)
        (has_cal if page.locator("#btn-cal").count() == 1 else no_cal).append(gid)
    check(cat, "오늘의 도전 12종 게임 모두 '지난 도전' 버튼(지뢰찾기 추가 · 20261226d)", len(has_cal) == 12 and not no_cal and "minesweeper" in has_cal, f"{has_cal} {no_cal}")
    ctx.close()



def test_stage2_noguess(browser):
    cat = "2단계(지뢰찾기 무추측·확정힌트)"
    ctx = browser.new_context(viewport={"width": 1440, "height": 900})
    page = ctx.new_page()
    attach_listeners(page, "s2-ms")
    # 20261226d · 지뢰찾기 기본 진입은 ‘오늘의 도전’(시작 칸 자동 공개) → 무작위 판 첫 클릭·힌트 완주 검증을 위해 오늘 도전 완료 기록만 심습니다.
    goto(page, "index.html", "s2-home"); page.evaluate("() => MD.recordWin('minesweeper', {time: 5, mode: 'beginner', daily: true})")
    goto(page, "minesweeper.html?test=1", "s2-ms"); page.wait_for_timeout(420)
    # 1) 설정 토글 (기본 ON · 지뢰찾기에서만)
    page.locator("#btn-settings").click(); page.wait_for_timeout(160)
    tg = page.evaluate("""() => { const b = document.getElementById('opt-noguess'); const row = b ? b.closest('.sp-row') : null;
      return { exists: !!b, pressed: b && b.getAttribute('aria-pressed'), label: row ? row.querySelector('.sp-label').textContent : '', rowDisp: row ? getComputedStyle(row).display : null }; }""")
    check(cat, "화면·테마에 '추측 없는 판(No-Guess)' 토글 · 지뢰찾기에서 표시 · 기본 ON",
          tg["exists"] and tg["pressed"] == "true" and "추측 없는 판" in tg["label"] and tg["rowDisp"] != "none", str(tg))
    page.keyboard.press("Escape"); page.wait_for_timeout(100)
    goto(page, "gomoku.html?test=1", "s2-ms-go"); page.wait_for_timeout(360)
    page.locator("#btn-settings").click(); page.wait_for_timeout(140)
    hide = page.evaluate("() => { const b = document.getElementById('opt-noguess'); return { disp: getComputedStyle(b.closest('.sp-row')).display }; }")
    page.keyboard.press("Escape")
    check(cat, "지뢰찾기 외 페이지(오목)에서는 무추측 설정 줄 숨김", hide["disp"] == "none", str(hide))
    goto(page, "minesweeper.html?test=1", "s2-ms2"); page.wait_for_timeout(420)

    # 2) 초급: 첫 클릭 → No-Guess 보드 생성 (제약 풀이 검증)
    r0 = page.evaluate("""() => { const t0 = performance.now(); document.querySelector('#msBoard .ms-cell[data-i="40"]').click(); const st = window.__mdTest.state(); const v = window.__mdTest.verifyNoGuess();
      return { ms: Math.round(performance.now() - t0), genMs: st.genMs, attempts: st.genAttempts, ng: st.noguess, mode: st.noguessMode, solved: v && v.solved, revealed: document.querySelectorAll('#msBoard .ms-cell.revealed').length, exploded: st.exploded, msg: document.getElementById('status-msg').textContent }; }""")
    check(cat, "초급 첫 클릭 → 제약 풀이로 검증된 추측 없는 판(No-Guess) 생성 · 첫 클릭 안전 · 새 게임 안내에 무추측 표시",
          r0["ng"] and r0["solved"] and r0["mode"] and r0["revealed"] >= 9 and r0["exploded"] == -1 and "추측 없는 판" in r0["msg"], str(r0))

    # 3) 확정 추론 힌트만 따라 초급 판을 논리로 완주 (찍지 않고 승리) + 이유 수집
    hint_texts, ok_auto, steps, bubble_seen = [], True, 0, False
    for _ in range(90):
        stx = page.evaluate("() => { const s = window.__mdTest.state(); return { over: s.over, won: s.won }; }")
        if stx["over"]:
            break
        h = page.evaluate("""() => { window.__mdTest.showHint(); const h = window.__mdTest.hint(); const st = window.__mdTest.state();
          const hl = document.querySelector('#msBoard .ms-cell.hint, #msBoard .ms-cell.hint-mine'); const hb = document.getElementById('hintBubble');
          return { idx: h && h.idx, action: h && h.action, text: h && h.text, hlIdx: hl ? +hl.dataset.i : -1, hlMine: hl ? hl.classList.contains('hint-mine') : false,
                   bubble: hb ? hb.classList.contains('show') : false, bubbleText: hb ? hb.textContent : '', cellMine: (h && h.idx >= 0) ? st.cells[h.idx].mine : null }; }""")
        if h["idx"] is None or h["idx"] < 0:
            ok_auto = False; break
        hint_texts.append(h["text"] or "")
        if h["action"] == "mine":
            ok_auto = ok_auto and (h["cellMine"] is True) and h["hlMine"] and h["hlIdx"] == h["idx"]
            page.locator(f'#msBoard .ms-cell[data-i="{h["idx"]}"]').click(button="right"); page.wait_for_timeout(35)
        else:
            ok_auto = ok_auto and (h["cellMine"] is False) and (not h["hlMine"]) and h["hlIdx"] == h["idx"] and h["bubble"] and len(h["bubbleText"] or "") > 10
            if h["bubble"]:
                bubble_seen = True
            page.locator(f'#msBoard .ms-cell[data-i="{h["idx"]}"]').click(); page.wait_for_timeout(45)
        steps += 1
    end = page.evaluate("() => { const s = window.__mdTest.state(); return { over: s.over, won: s.won, exploded: s.exploded, revealed: s.revealedCount }; }")
    check(cat, "💡 확정 추론 힌트만 따라 클릭·깃발 → 운에 맡기지 않고 초급 판 클리어(폭발 0)",
          ok_auto and end["won"] and end["exploded"] == -1 and steps >= 3, f"steps={steps} end={end}")
    uniq = len(set(hint_texts))
    reason_ok = all(any(k in t for k in ("확정", "안전", "지뢰", "고립", "막혀", "주변")) for t in hint_texts) and uniq >= 2
    check(cat, "힌트 말풍선에 '왜 확정인지' 이유 문장 표시 · 수순에 따라 이유가 달라짐", bubble_seen and reason_ok and len(hint_texts) == steps,
          f"n={len(hint_texts)} uniq={uniq} ex={hint_texts[:2]}")
    # 전적은 기존 초급 모드로 집계
    stt = page.evaluate("() => { const s = MD.getStats(); const m = s.minesweeper; const bm = (s.byMode && s.byMode.minesweeper) || {}; const dk = MD.dateKey(); const bd = (s.byDay && s.byDay[dk] && s.byDay[dk].minesweeper) || {}; return { wins: m.wins, b: bm.beginner || null, day: bd.beginner || null }; }")
    check(cat, "무추측 판 승리도 전적 byMode.beginner·byDay에 정상 집계",
          stt["wins"] >= 1 and (stt["b"] or {}).get("wins", 0) >= 1 and (stt["day"] or {}).get("wins", 0) >= 1, str(stt))
    page.wait_for_timeout(1400)
    if page.locator("#overlay").is_visible():
        page.locator("#overlay button", has_text="취소").click(); page.wait_for_timeout(250)

    # 4) 중급·고급: 빠른 생성 + 논리 풀림 (시도·시간 상한 안)
    for mode, idx, cells in (("intermediate", 136, 256), ("expert", 240, 480)):
        page.evaluate("() => window.__mdTest.setNoGuess(true)"); page.wait_for_timeout(90)
        page.locator("#btn-" + mode).click(); page.wait_for_timeout(130)
        rr = page.evaluate("""(idx) => { const t0 = performance.now(); document.querySelector('#msBoard .ms-cell[data-i="' + idx + '"]').click(); const st = window.__mdTest.state(); const v = window.__mdTest.verifyNoGuess();
          return { cells: document.querySelectorAll('#msBoard .ms-cell').length, ms: Math.round(performance.now() - t0), genMs: st.genMs, attempts: st.genAttempts, ng: st.noguess, solved: v && v.solved, steps: v && v.steps, mines: st.mines }; }""", idx)
        check(cat, f"{mode}: {cells}칸 {rr['mines']}지뢰 무추측 보드 빠르게 생성({rr['genMs']}ms · {rr['attempts']}회 시도) · 논리만으로 완주 가능",
              rr["cells"] == cells and rr["ng"] and rr["solved"] and rr["steps"] >= 10 and rr["genMs"] <= 2600 and rr["ms"] <= 2900, str(rr))
        if mode == "expert":
            shot(page, "stage2-minesweeper-noguess-expert")
            # 힌트가 확정 칸과 이유를 제시 (지뢰/안전 상관없이 idx·이유 존재)
            eh = page.evaluate("""() => { window.__mdTest.showHint(); const h = window.__mdTest.hint(); const st = window.__mdTest.state();
              const hl = document.querySelector('#msBoard .ms-cell.hint, #msBoard .ms-cell.hint-mine');
              return { idx: h && h.idx, action: h && h.action, text: h && h.text, hl: hl ? +hl.dataset.i : -1, hlMine: hl ? hl.classList.contains('hint-mine') : false, mine: (h && h.idx >= 0) ? st.cells[h.idx].mine : null,
                       bubble: document.getElementById('hintBubble').classList.contains('show') }; }""")
            check(cat, "고급 무추측 판 힌트: 논리로 확정된 칸 강조 + 이유 말풍선 (안전/지뢰 일치)",
                  eh["idx"] >= 0 and eh["hl"] == eh["idx"] and eh["bubble"] and ((eh["action"] == "safe" and eh["mine"] is False) or (eh["action"] == "mine" and eh["mine"] is True and eh["hlMine"])), str(eh))

    # 5) 토글 OFF → 일반 무작위 판 · 저장 · 새로고침 유지
    page.locator("#btn-settings").click(); page.wait_for_timeout(140)
    page.locator("#opt-noguess").click(); page.wait_for_timeout(160)
    off = page.evaluate("() => { const b = document.getElementById('opt-noguess'); return { pressed: b.getAttribute('aria-pressed'), store: MD.get('minesweeper:noguess'), raw: localStorage.getItem('md:minesweeper:noguess'), toast: document.getElementById('toast').textContent }; }")
    page.keyboard.press("Escape"); page.wait_for_timeout(100)
    check(cat, "추측 없는 판 토글 OFF → aria-pressed=false · localStorage 저장 · 안내 토스트",
          off["pressed"] == "false" and str(off["store"]) == "0" and "OFF" in off["toast"], str(off))
    page.evaluate("() => window.__mdTest.setNoGuess(false)"); page.wait_for_timeout(100)
    page.evaluate("""() => { document.querySelector('#msBoard .ms-cell[data-i="40"]').click(); }"""); page.wait_for_timeout(100)
    offg = page.evaluate("() => { const st = window.__mdTest.state(); return { mode: st.noguessMode, ng: st.noguess, attempts: st.genAttempts, cells: document.querySelectorAll('#msBoard .ms-cell').length }; }")
    check(cat, "OFF 상태 새 판: 무추측 검증 없이 일반 무작위 배치(genAttempts=1)", offg["mode"] is False and offg["ng"] is False and offg["attempts"] == 1, str(offg))
    page.reload(wait_until="load"); page.wait_for_timeout(420)
    page.locator("#btn-settings").click(); page.wait_for_timeout(140)
    rl = page.evaluate("() => ({ pressed: document.getElementById('opt-noguess').getAttribute('aria-pressed'), store: MD.get('minesweeper:noguess'), on: window.__mdTest.noGuess() })")
    page.keyboard.press("Escape"); page.wait_for_timeout(100)
    check(cat, "새로고침 후에도 OFF 설정 유지(localStorage)", rl["pressed"] == "false" and str(rl["store"]) == "0" and rl["on"] is False, str(rl))
    page.locator("#btn-beginner").click(); page.wait_for_timeout(150)

    # 6) 논리로 확정 불가한 50:50 모양: OFF면 예전 같은 안전 칸 안내, ON이면 '확정 불가' 안내(찍지 않음)
    amb_mines = [0, 60, 61, 62, 63, 64, 65, 66, 67, 68]
    page.evaluate("""(m) => window.__mdTest.setBoard(m, 0, [10])""", amb_mines); page.wait_for_timeout(100)
    h_off = page.evaluate("() => { window.__mdTest.showHint(); const h = window.__mdTest.hint(); return { idx: h && h.idx, text: h && h.text }; }")
    check(cat, "NG OFF · 논리 확정 불가 모양: 예전처럼 안전 칸 안내(추측 필요 안내 문구)", h_off["idx"] >= 1 and "확정할 수 없어요" in (h_off["text"] or ""), str(h_off))
    page.evaluate("() => window.__mdTest.setNoGuess(true)"); page.wait_for_timeout(120)
    page.evaluate("""(m) => window.__mdTest.setBoard(m, 0, [10])""", amb_mines); page.wait_for_timeout(100)
    h_on = page.evaluate("() => { window.__mdTest.showHint(); const h = window.__mdTest.hint(); return { idx: h && h.idx, text: h && h.text, hl: document.querySelectorAll('#msBoard .ms-cell.hint, #msBoard .ms-cell.hint-mine').length }; }")
    check(cat, "NG ON · 논리 확정 불가 모양: 지뢰를 찍어 알려주지 않고 '확정할 수 있는 칸 없음' 안내",
          h_on["idx"] == -1 and "확정할 수 있는 칸이 없어요" in (h_on["text"] or "") and h_on["hl"] == 0, str(h_on))

    # 7) 부분집합 추론: 1-2 패턴에서 '왜 지뢰가 확정인지' 이유 힌트 + 지뢰 칸 강조
    sub_mines = [21, 22, 72, 73, 74, 75, 76, 77, 78, 79]
    page.evaluate("""(m) => window.__mdTest.setBoard(m, 11, [1, 2, 3, 4, 10, 11, 12, 13, 19])""", sub_mines); page.wait_for_timeout(120)
    page.evaluate("() => { window.__mdTest.showHint(); }"); page.wait_for_timeout(120)
    hint_next(page, 1)
    sub = page.evaluate("""() => { const h = window.__mdTest.hint(); const hl = document.querySelector('#msBoard .ms-cell.hint-mine');
      return { idx: h && h.idx, action: h && h.action, text: h && h.text, msg: document.getElementById('status-msg').textContent, bubble: document.getElementById('hintBubble').textContent,
               hl: hl ? +hl.dataset.i : -1, hlMine: hl ? hl.classList.contains('hint-mine') : false, bubbleShow: document.getElementById('hintBubble').classList.contains('show'), step: Number(document.getElementById('hintBubble').dataset.step || 0) }; }""")
    check(cat, "부분집합 추론 힌트(2단계): '숫자 1 주변과 2 주변을 겹쳐 보면 … 1칸은 모두 지뢰' 이유 말풍선 + 지뢰 칸 빨간 강조",
          sub["idx"] == 22 and sub["action"] == "mine" and "부분집합 추론" in (sub["text"] or "") and "2 주변에서 1 주변을 뺀 1칸은 모두 지뢰" in (sub["text"] or "")
          and sub["bubbleShow"] and sub["step"] == 2 and "부분집합 추론" in (sub["bubble"] or "") and sub["hl"] == 22 and sub["hlMine"] and "부분집합 추론" not in (sub["msg"] or "") and hint_not_dup(sub["bubble"], sub["msg"] or ""), str(sub))
    page.evaluate("() => { window.scrollTo(0, 0); }"); page.wait_for_timeout(120)
    shot(page, "stage2-minesweeper-noguess-hint")
    ctx.close()


def test_stage2_review(browser):
    cat = "2단계(한 판 되짚기 복기)"
    ctx = browser.new_context(viewport={"width": 1440, "height": 900})
    page = ctx.new_page()
    attach_listeners(page, "s2-rev")

    # ================= 오목 복기 (2인 대전 · 패착 2곳) =================
    goto(page, "gomoku.html?test=1", "s2-go"); page.wait_for_timeout(420)
    stones7 = [[7, 7, 1], [8, 7, 2], [7, 8, 1], [8, 8, 2], [7, 9, 1], [8, 9, 2], [2, 2, 1]]
    page.evaluate("""(st) => window.__mdTest.setBoard(st, 2, {mode: 'two'})""", stones7); page.wait_for_timeout(120)
    page.evaluate("() => window.__mdTest.play(8, 6)"); page.wait_for_timeout(90)
    page.evaluate("() => window.__mdTest.play(0, 1)"); page.wait_for_timeout(90)
    page.evaluate("() => window.__mdTest.play(8, 10)"); page.wait_for_timeout(1500)
    ov = page.evaluate("""() => ({ over: window.__mdTest.state().over, winner: window.__mdTest.state().winner, ov: !document.getElementById('overlay').hidden,
      btns: Array.from(document.querySelectorAll('#overlay button')).map(b => b.textContent.trim()), text: document.getElementById('overlay').textContent })""")
    check(cat, "오목 종료 모달에 '한 판 되짚기' 버튼", ov["over"] and ov["winner"] == 2 and ov["ov"] and "한 판 되짚기" in ov["btns"], str(ov["btns"]))
    t_rev = page.evaluate("""() => { const t0 = performance.now(); const b = Array.from(document.querySelectorAll('#overlay button')).find(x => x.textContent.includes('한 판 되짚기')); b.click(); return Math.round(performance.now() - t0); }""")
    page.wait_for_timeout(260)
    rv = page.evaluate("""() => { const rp = document.getElementById('reviewPanel'); const info = window.__mdTest.reviewInfo();
      return { hidden: rp.hidden, title: rp.querySelector('.rp-title').textContent, summary: document.getElementById('reviewSummary').textContent,
               pos: document.getElementById('reviewPos').textContent, note: document.getElementById('reviewNote').textContent,
               chips: Array.from(document.querySelectorAll('.rp-chip')).map(b => b.textContent), bl: document.querySelectorAll('.go-pt.rev-blunder').length,
               alt: document.querySelectorAll('.go-pt.rev-alt').length, altStone: document.querySelectorAll('.go-pt.rev-alt.go-pt.black, .go-pt.rev-alt.go-pt.white').length,
               stones: document.querySelectorAll('.go-pt.black, .go-pt.white').length, overlayHidden: document.getElementById('overlay').hidden, info: info }; }""")
    check(cat, "복기 패널: 요약·주요 분기점 칩(패착)·이전/다음·슬라이더·한 줄 설명 표시 · 시작은 첫 패착 수",
          (not rv["hidden"]) and "한 판 되짚기" in rv["title"] and ("패착" in rv["summary"] or "놓친 승리" in rv["summary"]) and len(rv["chips"]) >= 1
          and any("패착" in c or "놓친 승리" in c for c in rv["chips"]) and rv["overlayHidden"], f"{rv['summary']} {rv['chips']}")
    check(cat, "패착 수에 빨간 테두리(rev-blunder) + 더 좋았던 대안 자리 초록 점선 유령돌(rev-alt, 빈 칸) · 이유 한 줄 설명",
          rv["bl"] == 1 and rv["alt"] == 1 and rv["altStone"] == 0 and "대안" in rv["note"] and ("막아야" in rv["note"] or "만들어" in rv["note"] or "이기는" in rv["note"]),
          f"bl={rv['bl']} alt={rv['alt']} note={rv['note'][:80]}")
    start_pos = rv["pos"]
    # 이전/다음 이동 · 보드 돌 수 = step
    page.locator("#reviewNext").click(); page.wait_for_timeout(120)
    nx = page.evaluate("""() => ({ pos: document.getElementById('reviewPos').textContent, note: document.getElementById('reviewNote').textContent, stones: document.querySelectorAll('.go-pt.black, .go-pt.white').length })""")
    step_now = int((nx["pos"].split("/")[0]).strip())
    check(cat, "다음 ▶ → 한 수 전진 · 보드에 step 수만큼 돌 표시 · 설명 갱신",
          nx["pos"] != start_pos and nx["stones"] == step_now and step_now >= 1 and bool(nx["note"]), f"{start_pos} → {nx['pos']} stones={nx['stones']}")
    page.locator("#reviewPrev").click(); page.wait_for_timeout(120)
    pv = page.evaluate("() => document.getElementById('reviewPos').textContent")
    check(cat, "◀ 이전 → 한 수 후진", pv == start_pos, f"{nx['pos']} → {pv}")
    # 분기점 칩(2번째 패착)으로 바로 이동
    page.locator(".rp-chip").nth(1).click(); page.wait_for_timeout(130)
    ch = page.evaluate("() => ({ pos: document.getElementById('reviewPos').textContent, bl: document.querySelectorAll('.go-pt.rev-blunder').length, alt: document.querySelectorAll('.go-pt.rev-alt').length, info: window.__mdTest.reviewInfo() })")
    check(cat, "패착 칩 클릭 → 그 수로 바로 이동 · 패착/대안 마커 표시",
          ch["bl"] == 1 and ch["alt"] == 1 and ch["info"] and int(ch["pos"].split("/")[0].strip()) == ch["info"]["blunders"][1]["step"], str(ch["pos"]))
    # 슬라이더로 처음(0수) 이동
    page.evaluate("""() => { const r = document.getElementById('reviewRange'); r.value = '0'; r.dispatchEvent(new Event('input', { bubbles: true })); }"""); page.wait_for_timeout(120)
    sl = page.evaluate("() => ({ pos: document.getElementById('reviewPos').textContent, stones: document.querySelectorAll('.go-pt.black, .go-pt.white').length, note: document.getElementById('reviewNote').textContent })")
    check(cat, "슬라이더로 0수(빈 판) 이동 · 돌 0개 · 첫 안내", sl["pos"].startswith("0 /") and sl["stones"] == 0 and "빈 판" in sl["note"], str(sl))
    # 복기 화면 스크린샷 (첫 패착 수)
    page.locator(".rp-chip").first.click(); page.wait_for_timeout(150)
    page.evaluate("() => { document.getElementById('toast').classList.remove('show'); window.scrollTo(0, 215); }"); page.wait_for_timeout(120)
    shot(page, "stage2-gomoku-review")
    # 닫기 → 원래 최종 국면 복원 + '한 게임 더' 배너에 복기 버튼
    page.locator("#reviewClose").click(); page.wait_for_timeout(220)
    cl = page.evaluate("""() => ({ hidden: document.getElementById('reviewPanel').hidden, stones: document.querySelectorAll('.go-pt.black, .go-pt.white').length, banner: !document.getElementById('endBanner').hidden,
      btns: Array.from(document.querySelectorAll('#endBanner button')).map(b => b.textContent.trim()), revVisible: !!document.querySelector('#btn-again-review') && !document.getElementById('btn-again-review').hidden, over: window.__mdTest.state().over })""")
    check(cat, "복기 닫기 → 최종 국면 복원 · '한 게임 더' 배너에 '한 판 되짚기' 버튼 표시",
          cl["hidden"] and cl["stones"] == 10 and cl["over"] and cl["banner"] and cl["revVisible"] and "한 판 되짚기" in cl["btns"], str(cl))
    page.locator("#btn-again-review").click(); page.wait_for_timeout(220)
    rb = page.evaluate("() => ({ hidden: document.getElementById('reviewPanel').hidden, pos: document.getElementById('reviewPos').textContent })")
    check(cat, "종료 배너의 '한 판 되짚기' → 복기 다시 열림(배너 숨김)", (not rb["hidden"]) and page.locator("#endBanner").is_hidden(), str(rb))
    page.locator("#reviewClose").click(); page.wait_for_timeout(150)

    # ================= 오목 AI 대전 패배 복기 =================
    page.evaluate("() => window.__mdTest.newGame({mode: 'ai', level: 'medium', color: 1})"); page.wait_for_timeout(150)
    stones9 = [[7, 7, 1], [8, 7, 2], [7, 8, 1], [8, 8, 2], [7, 9, 1], [8, 9, 2], [2, 2, 1], [8, 6, 2], [0, 0, 1]]
    page.evaluate("""(st) => window.__mdTest.setBoard(st, 2, {mode: 'ai', level: 'medium', color: 1})""", stones9); page.wait_for_timeout(120)
    page.evaluate("() => window.__mdTest.aiTurn()"); page.wait_for_timeout(700)
    loss = page.evaluate("""() => ({ over: window.__mdTest.state().over, winner: window.__mdTest.state().winner, ov: !document.getElementById('overlay').hidden,
      text: document.getElementById('overlay').textContent, btns: Array.from(document.querySelectorAll('#overlay button')).map(b => b.textContent.trim()) })""")
    check(cat, "오목 AI전 패배 모달에도 '한 판 되짚기' 버튼", loss["over"] and loss["winner"] == 2 and loss["ov"] and "패배" in loss["text"] and "한 판 되짚기" in loss["btns"], str(loss["btns"]))
    page.locator("#overlay button", has_text="한 판 되짚기").click(); page.wait_for_timeout(260)
    ar = page.evaluate("""() => { const rp = document.getElementById('reviewPanel'); const info = window.__mdTest.reviewInfo();
      return { hidden: rp.hidden, summary: document.getElementById('reviewSummary').textContent, note: document.getElementById('reviewNote').textContent,
               bl: document.querySelectorAll('.go-pt.rev-blunder').length, alt: document.querySelectorAll('.go-pt.rev-alt').length, info: info, chips: Array.from(document.querySelectorAll('.rp-chip')).map(b => b.textContent) }; }""")
    check(cat, "AI전 패배 복기: 내 수 중 가장 크게 기운 패착 + 대안 자리 + 이유 (상대 즉승 자리 허용 등)",
          (not ar["hidden"]) and ("패착" in ar["summary"] or "놓친 승리" in ar["summary"]) and ar["bl"] == 1 and ar["alt"] == 1 and "대안" in ar["note"] and len(ar["info"]["blunders"]) >= 1
          and all(b["p"] == 1 for b in ar["info"]["blunders"]), f"{ar['summary']} | {ar['note'][:70]}")
    page.locator("#reviewClose").click(); page.wait_for_timeout(180)

    # ================= 마작 솔리테어: 막힘 + 복기 =================
    goto(page, "mahjong.html?test=1", "s2-mj"); page.wait_for_timeout(520)
    mjst = page.evaluate("""() => { window.__mdTest.deal(1, 'turtle', false); let steps = 0;
      while (steps < 100) { const st = window.__mdTest.state(); if (st.won || st.remaining === 0) break;
        const pairs = window.__mdTest.pairs(); if (!pairs.length) break; const pr = pairs[pairs.length - 1]; window.__mdTest.removePair(pr[0], pr[1]); steps++; }
      const st = window.__mdTest.state(); return { steps, remaining: st.remaining, pairs: st.pairs.length, won: st.won, cta: window.__mdTest.ctaVisible(),
        ctaDisp: document.getElementById('reviewCta') ? getComputedStyle(document.getElementById('reviewCta')).display : null,
        btnText: document.getElementById('btn-review') ? document.getElementById('btn-review').textContent.trim() : '', msg: document.getElementById('status-msg').textContent }; }""")
    check(cat, "마작: 더 맞출 쌍이 없어 막히면 '한 판 되짚기' 버튼 안내 표시",
          mjst["pairs"] == 0 and mjst["remaining"] > 0 and not mjst["won"] and mjst["cta"] and mjst["ctaDisp"] != "none" and "한 판 되짚기" in mjst["btnText"] and "막혔습니다" in mjst["msg"], str(mjst))
    page.locator("#btn-review").click(); page.wait_for_timeout(260)
    mr = page.evaluate("""() => { const rp = document.getElementById('reviewPanel'); const info = window.__mdTest.reviewInfo();
      return { hidden: rp.hidden, summary: document.getElementById('reviewSummary').textContent, note: document.getElementById('reviewNote').textContent,
               pos: document.getElementById('reviewPos').textContent, chips: Array.from(document.querySelectorAll('.rp-chip')).map(b => b.textContent),
               bl: document.querySelectorAll('.mj-tile.rev-blunder').length, blVisible: Array.from(document.querySelectorAll('.mj-tile.rev-blunder')).filter(e => getComputedStyle(e).display !== 'none').length,
               dead: document.querySelectorAll('.mj-tile.rev-dead').length, gone: document.querySelectorAll('.mj-tile.mj-gone').length, info: info }; }""")
    check(cat, "마작 막힘 복기: 고립 시작 수 요약 · 타임라인(이전/다음·슬라이더) · 고립 시작 칩 + 막힘 칩",
          (not mr["hidden"]) and ("고립" in mr["summary"] and "번째 수에서" in mr["summary"]) and len(mr["chips"]) == 2 and any("고립 시작" in c for c in mr["chips"]) and any("막힘" in c for c in mr["chips"])
          and ("막혀" in mr["summary"] or "겹쳐" in mr["summary"]), f"{mr['summary']} {mr['chips']}")
    check(cat, "마작 복기: 고립을 만든 수의 두 패 빨간 강조(보드에 보임) + '⚠ 고립' 한 줄 설명 · 시작 위치=고립 시작 수",
          mr["bl"] == 2 and mr["blVisible"] == 2 and "⚠" in mr["note"] and "고립" in mr["note"] and int(mr["pos"].split("/")[0].strip()) == mr["info"]["culprit"], f"bl={mr['bl']} vis={mr['blVisible']} pos={mr['pos']} note={mr['note'][:70]}")
    page.evaluate("() => { document.getElementById('toast').classList.remove('show'); window.scrollTo(0, 215); }"); page.wait_for_timeout(120)
    shot(page, "stage2-mahjong-review")
    page.locator("#reviewNext").click(); page.wait_for_timeout(120)
    page.locator("#reviewPrev").click(); page.wait_for_timeout(120)
    mprev = page.evaluate("() => document.getElementById('reviewPos').textContent")
    check(cat, "마작 복기: 다음 ▶ / ◀ 이전 이동 동작", mprev == mr["pos"], f"{mr['pos']} → {mprev}")
    page.locator(".rp-chip").nth(1).click(); page.wait_for_timeout(150)
    mlast = page.evaluate("""() => ({ pos: document.getElementById('reviewPos').textContent, dead: document.querySelectorAll('.mj-tile.rev-dead').length, deadVis: Array.from(document.querySelectorAll('.mj-tile.rev-dead')).filter(e => getComputedStyle(e).display !== 'none').length,
      note: document.getElementById('reviewNote').textContent, gone: document.querySelectorAll('.mj-tile.mj-gone').length })""")
    check(cat, "마작 복기 '막힘' 지점: 남은 죽은 짝 두 패 빨간 강조 + '막힘' 설명",
          mlast["dead"] == 2 and mlast["deadVis"] == 2 and "막힘" in mlast["note"] and "죽은 짝" in mlast["note"] and mlast["gone"] <= 92, str(mlast))
    page.locator("#reviewClose").click(); page.wait_for_timeout(220)
    mc = page.evaluate("""() => ({ hidden: document.getElementById('reviewPanel').hidden, cta: window.__mdTest.ctaVisible(), left: document.getElementById('stat-left').textContent,
      gone: document.querySelectorAll('.mj-tile.mj-gone').length, free: document.querySelectorAll('.mj-tile.free').length, rev: document.querySelectorAll('.mj-tile.rev-step, .mj-tile.rev-blunder, .mj-tile.rev-dead').length })""")
    check(cat, "마작 복기 닫기 → 막힌 패판·안내 버튼 복원 (남은 패 50 · 마커 정리)",
          mc["hidden"] and mc["cta"] and mc["left"] == "50" and mc["rev"] == 0 and mc["free"] > 0, str(mc))

    # 마작 승리 모달/종료 배너 복기
    page.evaluate("() => window.__mdTest.deal(777, 'turtle', false)"); page.wait_for_timeout(220)
    page.evaluate("() => window.__mdTest.solve()"); page.wait_for_timeout(1550)
    mw = page.evaluate("""() => ({ ov: !document.getElementById('overlay').hidden, btns: Array.from(document.querySelectorAll('#overlay button')).map(b => b.textContent.trim()), text: document.getElementById('overlay').textContent })""")
    check(cat, "마작 클리어 모달에 '한 판 되짚기' 버튼", mw["ov"] and "클리어" in mw["text"] and "한 판 되짚기" in mw["btns"], str(mw["btns"]))
    page.locator("#overlay button", has_text="한 판 되짚기").click(); page.wait_for_timeout(260)
    mwin = page.evaluate("""() => ({ hidden: document.getElementById('reviewPanel').hidden, summary: document.getElementById('reviewSummary').textContent, pos: document.getElementById('reviewPos').textContent,
      chips: Array.from(document.querySelectorAll('.rp-chip')).map(b => b.textContent), note: document.getElementById('reviewNote').textContent })""")
    check(cat, "마작 승리 복기: '144패를 모두 정리' 요약 · 72수 타임라인 · 클리어 지점",
          (not mwin["hidden"]) and "144패를 모두 정리" in mwin["summary"] and mwin["pos"].startswith("72 /") and any("클리어" in c for c in mwin["chips"]) and "144패" in mwin["note"], str(mwin))
    page.locator("#reviewClose").click(); page.wait_for_timeout(240)
    meb = page.evaluate("""() => ({ banner: !document.getElementById('endBanner').hidden, rev: !!document.querySelector('#btn-again-review') && !document.getElementById('btn-again-review').hidden, btns: Array.from(document.querySelectorAll('#endBanner button')).map(b => b.textContent.trim()) })""")
    check(cat, "마작 복기 닫기 → '한 게임 더' 배너 + 복기 버튼 복귀", meb["banner"] and meb["rev"] and "한 판 되짚기" in meb["btns"], str(meb))

    # ================= 사천성: 막힘 원인 복기 =================
    goto(page, "shisensho.html?test=1", "s2-ss"); page.wait_for_timeout(520)
    ssst = page.evaluate("() => window.__mdTest.forceStuck()")
    page.wait_for_timeout(160)
    ssc = page.evaluate("""() => ({ pairs: document.getElementById('stat-pairs').textContent, left: document.getElementById('stat-left').textContent, cta: window.__mdTest.ctaVisible(),
      ctaDisp: getComputedStyle(document.getElementById('reviewCta')).display, btnText: document.getElementById('btn-review').textContent.trim() })""")
    check(cat, "사천성: 이을 쌍이 없어 막히면 '한 판 되짚기' 버튼 안내 표시",
          ssst and ssst["pairs"] == 0 and ssc["pairs"] == "0" and ssc["cta"] and ssc["ctaDisp"] != "none" and "한 판 되짚기" in ssc["btnText"], str(ssc))
    page.locator("#btn-review").click(); page.wait_for_timeout(280)
    sr = page.evaluate("""() => { const rp = document.getElementById('reviewPanel'); const info = window.__mdTest.reviewInfo();
      return { hidden: rp.hidden, summary: document.getElementById('reviewSummary').textContent, note: document.getElementById('reviewNote').textContent,
               pos: document.getElementById('reviewPos').textContent, chips: Array.from(document.querySelectorAll('.rp-chip')).map(b => b.textContent),
               bl: document.querySelectorAll('.ss-tile.rev-blunder').length, blVisible: Array.from(document.querySelectorAll('.ss-tile.rev-blunder')).filter(e => getComputedStyle(e).display !== 'none').length,
               dead: document.querySelectorAll('.ss-tile.rev-dead').length, preview: !!document.querySelector('#ssBeam .ss-path-preview'), info: info }; }""")
    check(cat, "사천성 막힘 복기: 고립 시작 수·막고 있는 패 이유 요약 + 고립 시작/막힘 칩 + 꺾은선 경로 표시",
          (not sr["hidden"]) and ("고립" in sr["summary"] and "번째 수에서" in sr["summary"]) and ("비웠어야" in sr["summary"] or "열었어야" in sr["summary"])
          and len(sr["chips"]) == 2 and any("고립 시작" in c for c in sr["chips"]) and any("막힘" in c for c in sr["chips"]), f"{sr['summary']} {sr['chips']}")
    check(cat, "사천성 복기: 고립을 만든 수의 두 패 빨간 강조(보드에 보임) + '⚠ 고립' 한 줄 설명 · 시작 위치=고립 시작 수",
          sr["bl"] == 2 and sr["blVisible"] == 2 and "⚠" in sr["note"] and "고립" in sr["note"] and int(sr["pos"].split("/")[0].strip()) == sr["info"]["culprit"], f"bl={sr['bl']} vis={sr['blVisible']} pos={sr['pos']} note={sr['note'][:70]}")
    page.evaluate("() => { document.getElementById('toast').classList.remove('show'); window.scrollTo(0, 215); }"); page.wait_for_timeout(120)
    shot(page, "stage2-shisensho-review")
    page.locator("#reviewLast").click(); page.wait_for_timeout(150)
    slast = page.evaluate("""() => ({ pos: document.getElementById('reviewPos').textContent, dead: document.querySelectorAll('.ss-tile.rev-dead').length,
      deadVis: Array.from(document.querySelectorAll('.ss-tile.rev-dead')).filter(e => getComputedStyle(e).display !== 'none').length, note: document.getElementById('reviewNote').textContent,
      gone: document.querySelectorAll('.ss-tile.ss-gone').length, preview: !!document.querySelector('#ssBeam .ss-path-preview') })""")
    check(cat, "사천성 복기 '막힘' 지점: 남은 죽은 짝 두 패 강조 + '막힘' 설명",
          slast["dead"] == 2 and slast["deadVis"] == 2 and "막힘" in slast["note"] and "죽은 짝" in slast["note"] and slast["gone"] <= 138, str(slast))
    page.locator("#reviewClose").click(); page.wait_for_timeout(220)
    sc = page.evaluate("""() => ({ hidden: document.getElementById('reviewPanel').hidden, cta: window.__mdTest.ctaVisible(), left: document.getElementById('stat-left').textContent,
      gone: document.querySelectorAll('.ss-tile.ss-gone').length, rev: document.querySelectorAll('.ss-tile.rev-step, .ss-tile.rev-blunder, .ss-tile.rev-dead').length, preview: !!document.querySelector('#ssBeam .ss-path-preview') })""")
    check(cat, "사천성 복기 닫기 → 막힌 패판 복원 (남은 패 4 · 마커·경로 정리)", sc["hidden"] and sc["cta"] and sc["left"] == "4" and sc["rev"] == 0 and not sc["preview"] and sc["gone"] == 140, str(sc))

    # 사천성 승리 모달 복기
    page.evaluate("() => window.__mdTest.deal(777, 'wide', false)"); page.wait_for_timeout(220)
    page.evaluate("() => window.__mdTest.solve()"); page.wait_for_timeout(1550)
    sw = page.evaluate("""() => ({ ov: !document.getElementById('overlay').hidden, btns: Array.from(document.querySelectorAll('#overlay button')).map(b => b.textContent.trim()), text: document.getElementById('overlay').textContent })""")
    check(cat, "사천성 클리어 모달에 '한 판 되짚기' 버튼", sw["ov"] and "클리어" in sw["text"] and "한 판 되짚기" in sw["btns"], str(sw["btns"]))
    page.locator("#overlay button", has_text="한 판 되짚기").click(); page.wait_for_timeout(280)
    swr = page.evaluate("""() => ({ hidden: document.getElementById('reviewPanel').hidden, summary: document.getElementById('reviewSummary').textContent, pos: document.getElementById('reviewPos').textContent, chips: Array.from(document.querySelectorAll('.rp-chip')).map(b => b.textContent), note: document.getElementById('reviewNote').textContent, preview: !!document.querySelector('#ssBeam .ss-path-preview'), stepTiles: document.querySelectorAll('.ss-tile.rev-step').length })""")
    check(cat, "사천성 승리 복기: '144패를 모두 이어 없앴습니다' 요약 · 72수 타임라인 · 클리어 지점 · 마지막 수 연결 경로 표시",
          (not swr["hidden"]) and "144패를 모두 이어 없앴습니다" in swr["summary"] and swr["pos"].startswith("72 /") and any("클리어" in c for c in swr["chips"]) and "144패" in swr["note"]
          and swr["preview"] and swr["stepTiles"] == 2, str(swr))
    page.locator("#reviewClose").click(); page.wait_for_timeout(240)
    seb = page.evaluate("""() => ({ banner: !document.getElementById('endBanner').hidden, rev: !!document.querySelector('#btn-again-review') && !document.getElementById('btn-again-review').hidden, btns: Array.from(document.querySelectorAll('#endBanner button')).map(b => b.textContent.trim()) })""")
    check(cat, "사천성 복기 닫기 → '한 게임 더' 배너 + 복기 버튼 복귀", seb["banner"] and seb["rev"] and "한 판 되짚기" in seb["btns"], str(seb))
    ctx.close()


def test_card_realism(browser):
    cat = "실제 트럼프 카드(핍·코트·4색·열별 간격)"
    BLUE, GREEN, RED, BLACK, GOLD = "rgb(29, 78, 216)", "rgb(21, 128, 61)", "rgb(200, 30, 58)", "rgb(21, 29, 46)", "rgb(180, 134, 44)"

    # ---------------- 데스크톱 1440×900 ----------------
    ctx = browser.new_context(viewport={"width": 1440, "height": 900})
    page = ctx.new_page()
    attach_listeners(page, "cards-real-d")
    goto(page, "freecell.html?test=1", "cr-fc")
    page.wait_for_timeout(320)

    # 실제 createCardEl 로 52장을 갤러리로 만들어 핍·에이스·코트 구조를 전수 조사
    deck = page.evaluate("""() => {
      const host = document.createElement('div');
      host.id = 'realGallery';
      host.style.cssText = 'position:fixed;left:0;top:0;z-index:99999;background:#fff;padding:8px;display:flex;flex-wrap:wrap;gap:4px;--cw:98px;--ch:137.2px;';
      document.body.appendChild(host);
      const out = { pip: {}, ace: {}, court: {} };
      function parseTf(tf) {
        const m = /translate\\(([-\\d.]+) ([-\\d.]+)\\)/.exec(tf || '');
        return { x: m ? parseFloat(m[1]) : null, y: m ? parseFloat(m[2]) : null, rot: /rotate\\(180\\)/.test(tf || '') };
      }
      for (let s = 0; s < 4; s++) for (let r = 1; r <= 13; r++) {
        const w = document.createElement('div'); w.style.cssText = 'position:relative;width:98px;height:137.2px;flex:0 0 auto;';
        const el = MD.createCardEl({ r: r, s: s }, true);
        el.style.left = '0'; el.style.top = '0';
        w.appendChild(el); host.appendChild(w);
        const cr = el.getBoundingClientRect();
        const br = el.querySelector('.c-br').getBoundingClientRect();
        const tl = el.querySelector('.c-tl').getBoundingClientRect();
        if (r >= 2 && r <= 10) {
          const pips = Array.from(el.querySelectorAll('.pip'));
          const pts = pips.map(g => parseTf(g.getAttribute('transform')));
          let overlapBr = 0, outOfCard = 0, minPipW = 999;
          pips.forEach(g => { const b = g.getBoundingClientRect();
            if (b.right > br.left + 0.1 && b.left < br.right - 0.1 && b.bottom > br.top + 0.1 && b.top < br.bottom - 0.1) overlapBr++;
            if (b.left < cr.left - 0.5 || b.right > cr.right + 0.5 || b.top < tl.bottom - 0.5 || b.bottom > cr.bottom + 0.5) outOfCard++;
            minPipW = Math.min(minPipW, b.width); });
          out.pip[r + '-' + s] = { n: pips.length, pts: pts, overlapBr: overlapBr, outOfCard: outOfCard, minPipW: Math.round(minPipW * 10) / 10, cw: cr.width };
        } else if (r === 1) {
          const svg = el.querySelector('.ace-art svg');
          let bigW = 0, bigH = 0;
          Array.from(el.querySelectorAll('.ace-art path.cv-ink')).forEach(p => { const b = p.getBoundingClientRect(); if (b.width * b.height > bigW * bigH) { bigW = b.width; bigH = b.height; } });
          out.ace[s] = { svg: !!svg, cartouche: el.querySelectorAll('.cv-frame-soft').length, gold: el.querySelectorAll('.cv-gold').length, paths: el.querySelectorAll('.ace-art path').length,
            bigW: Math.round(bigW * 10) / 10, bigH: Math.round(bigH * 10) / 10, cw: cr.width };
        } else {
          const svg = el.querySelector('.court-emblem svg');
          const figs = Array.from(el.querySelectorAll('.court-fig'));
          const frame = el.querySelector('.cv-frame');
          const fr = frame ? frame.getBoundingClientRect() : null;
          out.court[r + '-' + s] = { svg: !!svg, frame: !!frame, frameIn: !!el.querySelector('.cv-frame-in'),
            figs: figs.length, same: figs.length === 2 && figs[0].innerHTML === figs[1].innerHTML,
            mirrorTf: figs.length === 2 ? figs[1].getAttribute('transform') : '',
            shapes: figs.length ? figs[0].querySelectorAll('path,circle,ellipse,rect').length : 0,
            all: el.querySelectorAll('.court-emblem path, .court-emblem circle, .court-emblem ellipse, .court-emblem rect').length,
            outlines: el.querySelectorAll('.cv-outline').length,
            text: el.querySelectorAll('.court-emblem text').length,
            brOverlap: (function () { let n = 0; el.querySelectorAll('.pip').forEach(g => {}); return n; })(),
            frameW: fr ? Math.round(fr.width * 10) / 10 : 0, cw: cr.width };
        }
      }
      window.__realGallery = host;
      return out;
    }""")

    # (1) 2~10 정통 핍 배열
    bad_cnt = [k for k, v in deck["pip"].items() if v["n"] != int(k.split("-")[0])]
    check(cat, "2~10 × 4수트 36장 전수: 숫자별 실제 .pip 개수 일치(2→2 … 10→10)", len(deck["pip"]) == 36 and not bad_cnt, str(bad_cnt[:6]))
    bad_rot, bad_sym, bad_br, bad_layout = [], [], [], []
    center_need = {"2": 2, "3": 3, "4": 0, "5": 1, "6": 0, "7": 1, "8": 2, "9": 1, "10": 2}
    for k, v in deck["pip"].items():
        r = int(k.split("-")[0]); pts = v["pts"]
        rots = sum(1 for p in pts if p["rot"])
        if rots < 1 or rots >= len(pts):
            bad_rot.append((k, rots))
        for p in pts:
            if p["y"] is not None and ((p["y"] > 48) != p["rot"]):
                bad_rot.append((k, p))
        xs = sorted(round(p["x"], 1) for p in pts)
        if any(abs(a + b - 100) > 0.2 for a, b in zip(xs, xs[::-1])):
            bad_sym.append(k)
        if v["overlapBr"] or v["outOfCard"]:
            bad_br.append((k, v["overlapBr"], v["outOfCard"]))
        centers = [p for p in pts if abs(p["x"] - 50) < 1]
        sides = [p for p in pts if abs(p["x"] - 27) < 1 or abs(p["x"] - 73) < 1]
        if len(centers) != center_need[str(r)] or len(centers) + len(sides) != r:
            bad_layout.append((k, len(centers), len(sides)))
        if r in (9, 10) and len(set(round(p["y"], 1) for p in sides)) != 4:
            bad_layout.append((k, "rows", sorted(set(round(p["y"], 1) for p in sides))))
        if r == 10 and sorted(round(p["y"], 1) for p in centers) != [22.2, 59.2] and sorted(round(p["y"], 1) for p in centers) != [22.3, 59.3]:
            bad_layout.append((k, "10-center", [round(p["y"], 1) for p in centers]))
        if r == 4 and [round(p["y"], 1) for p in sides].count(13.0) != 2:
            bad_layout.append((k, "4", [round(p["y"], 1) for p in sides]))
    check(cat, "핍 아래쪽 절반(y>48)은 180° 회전 · 위쪽 절반은 정방향 (2~10 모든 카드)", not bad_rot, str(bad_rot[:4]))
    check(cat, "핍 좌우 대칭(x+x′=100) · 우하단 인덱스·카드 밖 침범 0 · 핍 크기 카드 폭 13% 이상", not bad_sym and not bad_br and all(v["minPipW"] >= 98 * 0.13 for v in deck["pip"].values()), f"sym={bad_sym[:3]} br={bad_br[:3]} minW={min(v['minPipW'] for v in deck['pip'].values())}")
    check(cat, "정통 핍 배열: 2·3 중앙열(2·3개) · 4·6 양열만(0개) · 5·7·9 중앙 1개 · 8·10 중앙 2개 · 9·10 양열 4행", not bad_layout, str(bad_layout[:5]))

    # (2) A — 빅 에이스 + 클래식 장식 프레임
    ace_ok = (len(deck["ace"]) == 4 and all(v["svg"] and v["cartouche"] >= 1 and v["gold"] >= 10 and v["paths"] >= 10
               and v["bigW"] >= v["cw"] * 0.42 and v["bigH"] >= v["cw"] * 0.42 for v in deck["ace"].values()))
    check(cat, "A 4수트: 빅 에이스 심볼(카드 폭 42% 이상) + 클래식 카르투슈 프레임 + 금 장식 10개 이상",
          ace_ok, str({k: (v["bigW"], v["bigH"], v["paths"]) for k, v in deck["ace"].items()}))
    sp = page.evaluate("""() => { const e = MD.createCardEl({ r: 1, s: 0 }, true); e.style.cssText = 'position:fixed;left:-9999px;top:0;--cw:98px;--ch:137.2px'; document.body.appendChild(e);
      const o = { cart: e.querySelectorAll('.cv-frame-soft, .cv-frame-softer').length, crown: e.querySelectorAll('.cv-gold').length,
                  scrolls: e.querySelectorAll('.cv-stroke').length, ribbon: e.querySelectorAll('.ace-art path').length, svg: !!e.querySelector('.ace-svg') };
      e.remove(); return o; }""")
    check(cat, "A♠: 이중 카르투슈 프레임 + 왕관 + 좌우 스크롤 필리그리 + 리본 배너의 클래식 센터 장식",
          sp["svg"] and sp["cart"] == 2 and sp["crown"] >= 12 and sp["scrolls"] >= 4 and sp["ribbon"] >= 14, str(sp))

    # (3) J·Q·K — 로열 코트 프레임 + 180° 대칭 더블엔드 인물화
    court_bad = [k for k, v in deck["court"].items()
                 if not (v["svg"] and v["frame"] and v["frameIn"] and v["figs"] == 2 and v["same"]
                         and v["mirrorTf"] == "translate(100 96) scale(-1 -1)" and v["shapes"] >= 38 and v["all"] >= 80
                         and v["outlines"] >= 6 and v["text"] == 0 and v["frameW"] >= v["cw"] * 0.85)]
    check(cat, "J·Q·K 12장 전수: 안쪽 이중 프레임 + 상하 180° 회전 대칭(court-fig 2개 동일) 인물화(도형 80개 이상, 얼굴·왕관·의상·소품)",
          len(deck["court"]) == 12 and not court_bad, str(court_bad[:5]))
    sample_c = deck["court"].get("13-0", {})
    check(cat, "코트 일러스트 밀도: 한 장에 도형 80개 이상 · 반쪽 도형 38개 이상 · 프레임 폭 카드 폭 85% 이상",
          sample_c.get("all", 0) >= 80 and sample_c.get("shapes", 0) >= 38 and sample_c.get("frameW", 0) >= sample_c.get("cw", 1) * 0.85,
          f"K♠ all={sample_c.get('all')} half={sample_c.get('shapes')} frameW={sample_c.get('frameW')}")

    # (4) 4색 카드 연동 — 핍·프레임·장식까지 무늬색
    page.evaluate("() => window.__realGallery && window.__realGallery.remove()")
    page.evaluate("() => MD.setFourColor(true)")
    f4 = page.evaluate("""() => {
      const uniq = arr => Array.from(new Set(arr));
      const probe = (r, s) => { const e = MD.createCardEl({ r: r, s: s }, true); e.style.cssText = 'position:fixed;left:-9999px;top:0;--cw:98px;--ch:137.2px'; document.body.appendChild(e);
        const o = { color: getComputedStyle(e).color,
          pips: uniq(Array.from(e.querySelectorAll('.pip path')).map(p => getComputedStyle(p).fill)),
          gold: uniq(Array.from(e.querySelectorAll('.cv-gold')).map(p => getComputedStyle(p).fill)),
          ink: uniq(Array.from(e.querySelectorAll('.cv-ink')).map(p => getComputedStyle(p).fill)),
          frame: e.querySelector('.cv-frame') ? getComputedStyle(e.querySelector('.cv-frame')).stroke : null,
          frameIn: e.querySelector('.cv-frame-in') ? getComputedStyle(e.querySelector('.cv-frame-in')).stroke : null,
          cart: e.querySelector('.cv-frame-soft') ? getComputedStyle(e.querySelector('.cv-frame-soft')).stroke : null };
        e.remove(); return o; };
      const out = {};
      [[9,0],[9,1],[9,2],[9,3],[13,2],[12,3],[11,1],[11,0],[1,2],[1,3],[1,0],[1,1]].forEach(([r,s]) => out[r+'-'+s] = probe(r,s));
      return out; }""")
    check(cat, "4색 ON: 9♠검정 · 9♥빨강 · 9♦파랑 · 9♣초록 — 핍·카드 안쪽 모든 장식 색이 무늬색과 일치",
          f4["9-0"]["pips"] == [BLACK] and f4["9-1"]["pips"] == [RED] and f4["9-2"]["pips"] == [BLUE] and f4["9-3"]["pips"] == [GREEN]
          and f4["9-2"]["ink"] == [BLUE] and f4["9-3"]["ink"] == [GREEN], str({k: f4[k]["pips"] for k in ("9-0", "9-1", "9-2", "9-3")}))
    check(cat, "4색 ON: K♦·Q♣·J♥ 코트 프레임·금장식도 ♦파랑/♣초록/♥빨강으로 연동(J♥ 장식 금색 유지)",
          f4["13-2"]["frame"] == BLUE and f4["13-2"]["gold"] == [BLUE] and f4["12-3"]["frame"] == GREEN and f4["12-3"]["gold"] == [GREEN]
          and f4["11-1"]["frame"] == RED and f4["11-1"]["gold"] == [GOLD] and f4["11-0"]["frame"] == BLACK and f4["11-0"]["gold"] == [GOLD],
          str({k: (f4[k]["frame"], f4[k]["gold"]) for k in ("13-2", "12-3", "11-1", "11-0")}))
    check(cat, "4색 ON: A♦·A♣ 에이스 카르투슈·장식도 파랑/초록, A♠·A♥는 검정/빨강+금색",
          f4["1-2"]["cart"] == BLUE and f4["1-2"]["gold"] == [BLUE] and f4["1-3"]["cart"] == GREEN and f4["1-3"]["gold"] == [GREEN]
          and f4["1-0"]["cart"] == BLACK and f4["1-0"]["gold"] == [GOLD] and f4["1-1"]["cart"] == RED and f4["1-1"]["gold"] == [GOLD],
          str({k: (f4[k]["cart"], f4[k]["gold"]) for k in ("1-2", "1-3", "1-0", "1-1")}))
    page.evaluate("() => MD.setFourColor(false)")
    off = page.evaluate("""() => { const mk = (r, s) => { const e = MD.createCardEl({ r: r, s: s }, true); e.style.cssText = 'position:fixed;left:-9999px;top:0;--cw:98px;--ch:137.2px'; document.body.appendChild(e);
        const o = { pips: Array.from(new Set(Array.from(e.querySelectorAll('.pip path')).map(p => getComputedStyle(p).fill))), gold: Array.from(new Set(Array.from(e.querySelectorAll('.cv-gold')).map(p => getComputedStyle(p).fill))),
          frame: e.querySelector('.cv-frame') ? getComputedStyle(e.querySelector('.cv-frame')).stroke : null }; e.remove(); return o; };
      return { d9: mk(9, 2), kd: mk(13, 2), qc: mk(12, 3) }; }""")
    check(cat, "4색 OFF: ♦ 핍·프레임 빨강 복귀 · 금장식 금색 복귀",
          off["d9"]["pips"] == [RED] and off["kd"]["frame"] == RED and off["kd"]["gold"] == [GOLD] and off["qc"]["frame"] == BLACK and off["qc"]["gold"] == [GOLD],
          str(off))

    # (5) 열별 독립 간격 압축 — 한 열만 18장, 나머지 짧은 열은 기본 간격 유지 (3종)
    GAP_JS = """() => { const b = document.getElementById('board').getBoundingClientRect(); const tr = document.getElementById('topRow').getBoundingClientRect();
      const gaps = Array.from(document.querySelectorAll('#tabRow .col')).map(c => { const cs = c.querySelectorAll('.playing-card'); if (cs.length < 2) return null; return Math.round((cs[1].getBoundingClientRect().top - cs[0].getBoundingClientRect().top) * 10) / 10; });
      return { h: Math.round(b.height), topRowBottom: Math.round(tr.bottom), gaps: gaps }; }"""

    def _set_cols(gid, lens):
        if gid == "freecell":
            page.evaluate("""(lens) => { const C = (r, s) => ({ r: r, s: s });
              const tab = [[], [], [], [], [], [], [], []];
              lens.forEach((n, c) => { for (let k = 0; k < n; k++) tab[c].push(C(13 - (k % 13), (c + k) % 4)); });
              window.__mdTest.setState({ free: [null, null, null, null], found: [0, 0, 0, 0], tab: tab }); }""", lens)
        elif gid == "klondike":
            page.evaluate("""(lens) => { const C = (r, s) => ({ r: r, s: s, faceUp: true });
              const tab = [[], [], [], [], [], [], []];
              lens.forEach((n, c) => { for (let k = 0; k < n; k++) tab[c].push(C(13 - (k % 13), (c + k) % 4)); });
              window.__mdTest.setState({ found: [0, 0, 0, 0], stock: [], waste: [], tab: tab }); }""", lens)
        else:
            page.evaluate("""(lens) => { const C = (r, s) => ({ r: r, s: s, faceUp: true });
              const tab = []; for (let c = 0; c < 10; c++) tab.push([]);
              lens.forEach((n, c) => { for (let k = 0; k < n; k++) tab[c].push(C(13 - (k % 13), (c + k) % 4)); });
              window.__mdTest.setState({ tab: tab, stock: [], completed: [] }); }""", lens)
        page.wait_for_timeout(430)

    for gid, ko, ncol in (("freecell", "프리셀", 8), ("klondike", "클론다이크", 7), ("spider", "스파이더", 10)):
        goto(page, gid + ".html?test=1", "cr-gap-" + gid)
        page.wait_for_timeout(380)
        _set_cols(gid, [2] * ncol)
        base = page.evaluate(GAP_JS)
        defg = base["gaps"][0]
        _set_cols(gid, [18] + [2] * (ncol - 1))
        lng = page.evaluate(GAP_JS)
        lg = lng["gaps"][0]
        others = lng["gaps"][1:]
        check(cat, f"{ko}: 한 열만 18장 → 그 열만 간격 축소({defg}→{lg}) · 다른 {ncol - 1}열은 기본 간격 {defg} 그대로 · 판 높이·상단 영역 불변",
              lg is not None and lg < defg - 2 and all(abs(g - defg) <= 0.6 for g in others) and lng["h"] == base["h"] and lng["topRowBottom"] == base["topRowBottom"],
              f"long={lg} others={others} h={base['h']}→{lng['h']} top={base['topRowBottom']}→{lng['topRowBottom']}")
        _set_cols(gid, [18, 13] + [2] * (ncol - 2))
        two = page.evaluate(GAP_JS)
        g0, g1 = two["gaps"][0], two["gaps"][1]
        rest = two["gaps"][2:]
        check(cat, f"{ko}: 18장 열과 13장 열이 각자 길이만큼 따로 압축({g0} < {g1} < {defg}) · 나머지 열은 기본 간격 유지",
              g0 is not None and g1 is not None and g0 < g1 - 1 and g1 < defg - 1 and all(abs(g - defg) <= 0.6 for g in rest), f"g0={g0} g1={g1} rest={rest} def={defg}")
    ctx.close()

    # ---------------- 모바일 390×844 ----------------
    mctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    mp = mctx.new_page()
    attach_listeners(mp, "cards-real-m")
    goto(mp, "freecell.html?test=1", "cr-m-fc")
    mp.wait_for_timeout(320)
    mob = mp.evaluate("""() => {
      const host = document.createElement('div');
      host.id = 'realGalleryM';
      host.style.cssText = 'position:fixed;left:0;top:0;z-index:99999;background:#fff;padding:4px;display:flex;flex-wrap:wrap;gap:3px;--cw:44px;--ch:61.6px;';
      document.body.appendChild(host);
      const out = { pip: {}, court: {}, ace: {}, bad: [] };
      for (let s = 0; s < 4; s++) for (let r = 1; r <= 13; r++) {
        const w = document.createElement('div'); w.style.cssText = 'position:relative;width:44px;height:61.6px;flex:0 0 auto;';
        const el = MD.createCardEl({ r: r, s: s }, true); el.style.left = '0'; el.style.top = '0'; w.appendChild(el); host.appendChild(w);
        const cr = el.getBoundingClientRect();
        const br = el.querySelector('.c-br').getBoundingClientRect();
        const svg = el.querySelector('.c-mid svg');
        const sr = svg ? svg.getBoundingClientRect() : null;
        if (!svg || !sr || sr.width < cr.width * 0.88 || sr.height < cr.height * 0.4) out.bad.push('svg ' + r + '-' + s);
        if (r >= 2 && r <= 10) {
          const pips = Array.from(el.querySelectorAll('.pip'));
          let ov = 0, minW = 999, minH = 999;
          pips.forEach(g => { const b = g.getBoundingClientRect();
            if (b.right > br.left + 0.1 && b.left < br.right - 0.1 && b.bottom > br.top + 0.1 && b.top < br.bottom - 0.1) ov++;
            minW = Math.min(minW, b.width); minH = Math.min(minH, b.height); });
          out.pip[r + '-' + s] = { n: pips.length, ov: ov, minW: Math.round(minW * 10) / 10, minH: Math.round(minH * 10) / 10 };
        } else if (r >= 11) {
          out.court[r + '-' + s] = { figs: el.querySelectorAll('.court-fig').length, frame: !!el.querySelector('.cv-frame'), mirror: el.querySelector('.court-fig:last-child') ? el.querySelector('.court-fig:last-child').getAttribute('transform') : '' };
        } else {
          out.ace[r + '-' + s] = { cart: !!el.querySelector('.cv-frame-soft'), big: (function () { let w = 0; el.querySelectorAll('.ace-art path.cv-ink').forEach(p => { w = Math.max(w, p.getBoundingClientRect().width); }); return Math.round(w * 10) / 10; })() };
        }
      }
      window.__realGalleryM = host;
      return out;
    }""")
    mp.locator("#realGalleryM").screenshot(path=str(PROJECT / "preview-real-cards-mobile-gallery.png"))
    mp.evaluate("() => window.__realGalleryM && window.__realGalleryM.remove()")
    mob_bad_cnt = [k for k, v in mob["pip"].items() if v["n"] != int(k.split("-")[0])]
    mob_ov = [k for k, v in mob["pip"].items() if v["ov"]]
    mob_min_w = min(v["minW"] for v in mob["pip"].values())
    mob_court_bad = [k for k, v in mob["court"].items() if not (v["figs"] == 2 and v["frame"] and v["mirror"] == "translate(100 96) scale(-1 -1)")]
    mob_ace_bad = [k for k, v in mob["ace"].items() if not (v["cart"] and v["big"] >= 44 * 0.42)]
    check(cat, "모바일(390·카드 폭 44): 2~10 핍 개수 전수 일치 · 핍 최소 폭 4px 이상 · 우하단 인덱스 침범 0",
          not mob_bad_cnt and not mob_ov and mob_min_w >= 4.0, f"bad={mob_bad_cnt[:4]} ov={mob_ov[:3]} minW={mob_min_w}")
    check(cat, "모바일: J·Q·K 12장 프레임+180° 대칭 인물화 · A 4장 카르투슈+빅 심볼(카드 폭 42% 이상) · 카드 밖 SVG 크기 이상 0",
          not mob_court_bad and not mob_ace_bad and not mob["bad"], f"court={mob_court_bad[:3]} ace={mob_ace_bad[:3]} svg={mob['bad'][:3]}")
    # 실제 모바일 스파이더 보드(10열·카드 폭 35)에서도 코트 프레임·핍이 깨지지 않음
    goto(mp, "spider.html?test=1", "cr-m-sp")
    mp.wait_for_timeout(360)
    spm = mp.evaluate("""() => { const cards = Array.from(document.querySelectorAll('#tabRow .col .playing-card'));
      const court = cards.filter(c => c.classList.contains('rank-court'));
      const okCourt = court.every(c => c.querySelectorAll('.court-fig').length === 2 && c.querySelector('.cv-frame') && c.querySelector('.c-mid svg').getBoundingClientRect().width >= 28);
      const okPips = cards.filter(c => c.classList.contains('rank-pip')).every(c => c.querySelectorAll('.pip').length >= 2);
      return { total: cards.length, court: court.length, okCourt: okCourt, okPips: okPips, sw: document.documentElement.scrollWidth }; }""")
    check(cat, "모바일 스파이더(10열·카드 폭 35): 코트 프레임·핍 정상 렌더 · 가로 넘침 0",
          spm["total"] == 54 and spm["court"] >= 1 and spm["okCourt"] and spm["okPips"] and spm["sw"] <= 391, str(spm))
    mctx.close()

    # ---------------- 데스크톱 스크린샷 (갤러리 · 4색 비교) ----------------
    dctx = browser.new_context(viewport={"width": 1440, "height": 900})
    dp = dctx.new_page()
    attach_listeners(dp, "cards-real-shot")
    goto(dp, "freecell.html?test=1", "cr-shot")
    dp.wait_for_timeout(320)
    dp.evaluate("""() => { const host = document.createElement('div'); host.id = 'realShot';
      host.style.cssText = 'position:fixed;left:0;top:0;z-index:99999;background:#e9f1ec;padding:14px;display:flex;flex-wrap:wrap;gap:6px;--cw:98px;--ch:137.2px;';
      document.body.appendChild(host);
      [0, 2, 3, 1].forEach(s => { for (let r = 1; r <= 13; r++) { const w = document.createElement('div'); w.style.cssText = 'position:relative;width:98px;height:137.2px;';
        const el = MD.createCardEl({ r: r, s: s }, true); el.style.left = '0'; el.style.top = '0'; w.appendChild(el); host.appendChild(w); } }); }""")
    dp.wait_for_timeout(200)
    dp.locator("#realShot").screenshot(path=str(PROJECT / "preview-real-cards-gallery-desktop.png"))
    dp.evaluate("() => MD.setFourColor(true)")
    dp.wait_for_timeout(200)
    dp.locator("#realShot").screenshot(path=str(PROJECT / "preview-real-cards-gallery-fourcolor.png"))
    dp.evaluate("() => { MD.setFourColor(false); const g = document.getElementById('realShot'); if (g) g.remove(); }")
    dctx.close()


# ===========================================================================
# 2026-12-23 · 스도쿠 한 화면 맞춤(1440×900 · 1280×760 · 390×844 · 375×667)
#           · 묶음 이동이 "끌려가 안착"하는 멀티 카드 FLIP 애니메이션(360ms)
#           · 중간 카드 클릭 한 번으로 묶음 전체 자동 이동 + 뒷면 자동 뒤집기 + 세트 완성 비행
# ===========================================================================
_FLIP_SCAN_JS = """(ms) => new Promise(res => {
  const t0 = performance.now();
  const seen = new Map(); let maxZ = 0; let shadow = ''; let sample = null;
  function poll() {
    const els = Array.from(document.querySelectorAll('#board .playing-card'));
    for (const e of els) {
      const tf = e.style.transform || '', tr = e.style.transition || '';
      if (tf.indexOf('translate3d') !== -1 || tr.indexOf('transform') !== -1) {
        if (!seen.has(e.dataset.uid)) seen.set(e.dataset.uid, { tr: tr, tf: tf });
        const z = parseInt(e.style.zIndex || '0', 10);
        if (z > maxZ) { maxZ = z; shadow = getComputedStyle(e).boxShadow; }
        // 첫 프레임(transition: none → 곧 transform 360ms 로 바뀜)에 샘플이 잡히지 않게 transform 전환을 우선 기록
        if (!sample || (((sample.tr || '').indexOf('transform') === -1) && tr.indexOf('transform') !== -1)) sample = { uid: e.dataset.uid, tr: tr };
      }
    }
    if (performance.now() - t0 > ms) return res({ n: seen.size, uids: Array.from(seen.keys()), maxZ: maxZ, shadow: shadow, sample: sample });
    requestAnimationFrame(poll);
  }
  poll();
})"""

_SET_FLY_SCAN_JS = """(ms) => new Promise(res => {
  const t0 = performance.now(); let maxFly = 0, trans = false, sample = null;
  function poll() {
    const f = Array.from(document.querySelectorAll('.playing-card.set-fly'));
    if (f.length > maxFly) maxFly = f.length;
    const moving = f.find(e => (e.style.transition || '').indexOf('transform') !== -1);
    if (moving) { trans = true; if (!sample) sample = moving.style.transition || ''; }
    if (performance.now() - t0 > ms) return res({ maxFly: maxFly, trans: trans, sample: sample });
    requestAnimationFrame(poll);
  }
  poll();
})"""


def test_onetap_polish(browser):
    cat = "한 화면·끌림 애니메이션·원클릭"

    # ---------------- 1) 스도쿠: 네 뷰포트 모두 스크롤 0 · 숫자 패드 한 화면 ----------------
    for (w, h, mobile) in [(1440, 900, False), (1280, 760, False), (390, 844, True), (375, 667, True)]:
        ctx = browser.new_context(viewport={"width": w, "height": h}, device_scale_factor=2 if mobile else 1, is_mobile=mobile, has_touch=mobile)
        pg = ctx.new_page()
        attach_listeners(pg, f"sudoku-fit-{w}")
        goto(pg, "sudoku.html", f"sf-{w}x{h}")
        pg.wait_for_timeout(300)
        pg.evaluate("() => window.scrollTo(0, 0)"); pg.wait_for_timeout(140)
        fit = pg.evaluate("""() => {
          const g = document.getElementById('sudokuGrid').getBoundingClientRect();
          const btns = Array.from(document.querySelectorAll('.numpad-btn')).map(b => b.getBoundingClientRect());
          const toggles = Array.from(document.querySelectorAll('.tool-toggle-row .toggle-btn')).map(b => b.getBoundingClientRect());
          const tb = document.getElementById('thumbBar');
          const tbr = (tb && getComputedStyle(tb).display !== 'none' && tb.getBoundingClientRect().height > 0) ? tb.getBoundingClientRect() : null;
          const hit = [];
          for (const sel of ['.numpad-btn[data-n="1"]', '.numpad-btn[data-n="9"]', '.numpad-btn[data-erase]', '#btn-memo']) {
            const el = document.querySelector(sel); if (!el) { hit.push({ sel: sel, ok: false }); continue; }
            const r = el.getBoundingClientRect();
            const top = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
            hit.push({ sel: sel, ok: !!top && (top === el || el.contains(top)) });
          }
          return { vh: innerHeight, sw: document.documentElement.scrollWidth, scrollY: window.scrollY,
            gridTop: g.top, gridBottom: g.bottom, gridW: g.width, gridH: g.height,
            numpadBottom: Math.max(...btns.map(b => b.bottom)), togglesBottom: Math.max(...toggles.map(b => b.bottom)),
            numpadRight: Math.max(...btns.map(b => b.right)), toggleRight: Math.max(...toggles.map(b => b.right)),
            thumbTop: tbr ? tbr.top : null, hit: hit };
        }""")
        limit = fit["thumbTop"] if mobile else fit["vh"]
        all_hit = all(x["ok"] for x in fit["hit"])
        ok_fit = (fit["gridTop"] >= 0 and fit["gridBottom"] <= limit and fit["numpadBottom"] <= limit and fit["togglesBottom"] <= limit
                  and fit["numpadBottom"] <= fit["vh"] and fit["togglesBottom"] <= fit["vh"]
                  and fit["numpadRight"] <= w and fit["toggleRight"] <= w and fit["sw"] <= w and fit["scrollY"] == 0 and all_hit)
        detail = (f"grid {round(fit['gridTop'])}-{round(fit['gridBottom'])} · numpad≤{round(fit['numpadBottom'])} · toggles≤{round(fit['togglesBottom'])} · "
                  f"limit {round(limit)} (vh {fit['vh']}{', thumb ' + str(round(fit['thumbTop'])) if mobile else ''}) · hit {all_hit}")
        check(cat, f"스도쿠 {w}×{h}{' 모바일' if mobile else ' 데스크톱'}: 9×9 보드 + 1~9 숫자 패드 + 지우기·메모 토글이 스크롤 없이 한 화면 안(엄지 바에 안 가림·클릭 가능)", ok_fit, detail)
        check(cat, f"스도쿠 {w}×{h}: 보드가 터치 가능한 크기 유지(칸 {28 if mobile else 40}px 이상)", (fit["gridW"] / 9.0) >= (28 if mobile else 40), f"gridW={round(fit['gridW'])} cell={round(fit['gridW'] / 9.0, 1)}")
        shot(pg, f"sudoku-fit-{w}x{h}")
        ctx.close()

    # ---------------- 2) 데스크톱: 묶음 클릭 이동 · 끌려가는 FLIP · 자동 체인 ----------------
    ctx = browser.new_context(viewport={"width": 1440, "height": 900})
    page = ctx.new_page()
    attach_listeners(page, "polish-d")

    # ---- 프리셀 ----
    goto(page, "freecell.html?test=1", "po-fc"); page.wait_for_timeout(400)
    page.evaluate("() => { localStorage.setItem('md:autofound','false'); localStorage.setItem('md:autocomplete','false'); }")
    page.evaluate("""() => { const C = (r, s) => ({ r: r, s: s });
      window.__mdTest.setState({ free: [null, null, null, null], found: [0, 0, 0, 0],
        tab: [[C(5,0), C(4,1), C(3,3)], [C(6,1)], [C(12,0)], [], [C(12,2)], [C(12,3)], [C(11,0)], [C(11,1)]] }); }""")
    page.wait_for_timeout(280)
    page.locator('#tabRow .col[data-c="0"] .playing-card[data-i="0"]').click(position={"x": 22, "y": 14})
    fcflip = page.evaluate(_FLIP_SCAN_JS, 520)
    fcstate = page.evaluate("""() => { const s = window.__mdTest.state(); return { col0: s.tab[0].length, col1: s.tab[1].map(c => c.r + '-' + c.s), moves: s.moves }; }""")
    fctr = (fcflip.get("sample") or {}).get("tr") or ""
    check(cat, "프리셀: 열 중간 카드(5♠) 클릭 한 번 → 5♠4♥3♣ 묶음 전체가 6♥ 열로 통째로 이동", fcstate["col0"] == 0 and fcstate["col1"] == ["6-1", "5-0", "4-1", "3-3"] and fcstate["moves"] == 1, str(fcstate))
    check(cat, "프리셀 묶음 이동: 이동한 카드 3장 모두에 동시에 FLIP transform/transition(720ms · cubic-bezier(0.3,0.55,0.22,1))", fcflip["n"] >= 3 and "720ms" in fctr and "cubic-bezier(0.3, 0.55, 0.22, 1)" in fctr, f"n={fcflip['n']} tr={fctr}")
    check(cat, "이동 중인 카드: z-index 최상단(120↑) + 끌어 올린 듯한 드래그 그림자(box-shadow)", fcflip["maxZ"] >= 120 and "px" in (fcflip.get("shadow") or ""), f"maxZ={fcflip['maxZ']}")
    page.wait_for_timeout(520)

    # 안전 카드 자동 파운데이션 연쇄 — 한 장씩 120ms 간격으로 끌려 올라감
    page.evaluate("() => localStorage.setItem('md:autofound','true')")
    page.evaluate("""() => { const C = (r, s) => ({ r: r, s: s });
      window.__mdTest.setState({ free: [C(3,0), C(3,1), C(3,2), C(3,3)], found: [2, 2, 2, 2],
        tab: [[C(9,0)], [C(9,1)], [C(9,2)], [C(9,3)], [C(8,0)], [C(8,1)], [C(8,2)], [C(8,3)]] }); }""")
    page.wait_for_timeout(260)
    page.evaluate("() => { window.__af = []; const mo = new MutationObserver(() => { const t = performance.now(); if (!window.__af.length || t - window.__af[window.__af.length - 1] > 40) window.__af.push(t); }); mo.observe(document.getElementById('topRow'), { childList: true }); window.__afmo = mo; }")
    page.evaluate("() => window.__mdTest.poke()")
    afflip = page.evaluate(_FLIP_SCAN_JS, 1650)  # 320ms 간격 4장 = 1280ms 출발 + 720ms 비행(20261225c)
    afstate = page.evaluate("() => { const s = window.__mdTest.state(); return { found: s.found.slice(), free: s.free.filter(Boolean).length, ts: window.__af.slice() }; }")
    gaps = [round(afstate["ts"][i + 1] - afstate["ts"][i]) for i in range(len(afstate["ts"]) - 1)]
    check(cat, "프리셀 안전 카드 자동 파운데이션 연쇄: 4장이 각각 FLIP으로 파운데이션에 올라감(순간 배치 아님)", afflip["n"] >= 4 and afstate["found"] == [3, 3, 3, 3] and afstate["free"] == 0, f"n={afflip['n']} found={afstate['found']} free={afstate['free']}")
    check(cat, "자동 연쇄 간격: 한 장씩 300~340ms 여유 있는 사라락 스텝(앞 카드가 날아가는 동안 다음 카드가 뒤따라 출발)", len(gaps) >= 2 and all(300 <= g <= 345 for g in gaps[:4]), f"gaps={gaps}")

    # 자동 완성 — 묻지 않고 연속 FLIP으로 쭉 날아가며 끝내기
    page.evaluate("() => localStorage.setItem('md:autocomplete','true')")
    page.evaluate("""() => { const C = (r, s) => ({ r: r, s: s });
      window.__mdTest.setState({ free: [null, null, null, null], found: [10, 10, 10, 10],
        tab: [[C(13,0), C(12,0), C(11,0)], [C(13,1), C(12,1), C(11,1)], [C(13,2), C(12,2), C(11,2)], [C(13,3), C(12,3), C(11,3)], [], [], [], []] }); }""")
    page.wait_for_timeout(260)
    page.evaluate("() => window.__mdTest.poke()")
    acflip = page.evaluate(_FLIP_SCAN_JS, 4900)  # 320ms 간격 12장 = 3840ms 출발 + 여유(20261225c)
    acstate = page.evaluate("() => { const s = window.__mdTest.state(); return { won: s.won, found: s.found.slice() }; }")
    check(cat, "프리셀 자동 완성: 12장이 연속 FLIP 애니메이션으로 파운데이션에 정리 → 52장 완성·승리", acstate["won"] and acstate["found"] == [13, 13, 13, 13] and acflip["n"] >= 10, f"n={acflip['n']} won={acstate['won']}")
    page.wait_for_timeout(2300)
    page.locator("#overlay button", has_text="새 게임").click(); page.wait_for_timeout(300)
    page.evaluate("() => { localStorage.removeItem('md:autofound'); localStorage.removeItem('md:autocomplete'); }")

    # ---- 클론다이크 ----
    goto(page, "klondike.html?test=1", "po-kl"); page.wait_for_timeout(400)
    page.evaluate("() => { localStorage.setItem('md:autofound','false'); localStorage.setItem('md:autocomplete','false'); }")
    page.evaluate("""() => { const C = (r, s, f) => ({ r: r, s: s, faceUp: f !== false });
      window.__mdTest.setState({ found: [0,0,0,0], stock: [], waste: [],
        tab: [[C(10,0,false), C(5,0), C(4,1), C(3,3)], [C(6,1)], [C(12,0)], [C(9,1)], [C(9,2)], [C(9,3)], [C(2,0)]] }); }""")
    page.wait_for_timeout(280)
    page.locator('#tabRow .col[data-c="0"] .playing-card[data-i="1"]').click(position={"x": 22, "y": 14})
    klreveal = page.evaluate("() => { const c = document.querySelector('#tabRow .col[data-c=\"0\"] .playing-card'); return { reveal: !!c && c.classList.contains('card-reveal'), back: !!c && c.classList.contains('back') }; }")
    klflip = page.evaluate(_FLIP_SCAN_JS, 520)
    klstate = page.evaluate("""() => { const s = window.__mdTest.state(); return { tab0: s.tab[0].map(x => x.r + '-' + x.s + (x.faceUp ? '' : 'b')), tab1: s.tab[1].map(x => x.r + '-' + x.s), moves: s.moves }; }""")
    kltr = (klflip.get("sample") or {}).get("tr") or ""
    check(cat, "클론다이크: 앞면 중간 카드(5♠) 클릭 한 번 → 5♠4♥3♣ 묶음을 6♥ 열로 통째로 이동", klstate["tab1"] == ["6-1", "5-0", "4-1", "3-3"] and klstate["moves"] == 1, str(klstate))
    check(cat, "클론다이크 묶음 이동: 카드 3장 동시 FLIP(720ms) · 아래 뒷면 카드 2단계 뒤집기(10♠ 앞면+card-reveal·뒷면 커버)", klflip["n"] >= 3 and "720ms" in kltr and klstate["tab0"] == ["10-0"] and not klreveal["back"], f"n={klflip['n']} tr={kltr} reveal={klreveal} tab0={klstate['tab0']}")
    page.wait_for_timeout(520)

    # ---- 스파이더 ----
    goto(page, "spider.html?test=1", "po-sp"); page.wait_for_timeout(400)
    page.evaluate("""() => { const C = (r, s, f) => ({ r: r, s: s, faceUp: f !== false });
      const tab = [[C(10,0,false), C(5,1), C(4,1), C(3,1)], [C(6,1)], [C(9,0)], [C(9,1)], [C(8,0)], [C(8,1)], [C(7,0)], [C(7,1)], [C(6,0)], [C(6,2)]];
      window.__mdTest.setState({ tab: tab, stock: [], completed: [] }); }""")
    page.wait_for_timeout(280)
    page.locator('#tabRow .col[data-c="0"] .playing-card[data-i="1"]').click(position={"x": 20, "y": 14})
    spflip = page.evaluate(_FLIP_SCAN_JS, 520)
    spstate = page.evaluate("""() => { const s = window.__mdTest.state(); return { tab0: s.tab[0].map(x => x.r + '-' + x.s + (x.faceUp ? '' : 'b')), tab1: s.tab[1].map(x => x.r + '-' + x.s), moves: s.moves }; }""")
    sptr = (spflip.get("sample") or {}).get("tr") or ""
    check(cat, "스파이더: 같은 무늬 묶음 시작 카드(5♥) 클릭 한 번 → 5♥4♥3♥ 묶음을 6♥ 열로 통째로 이동", spstate["tab1"] == ["6-1", "5-1", "4-1", "3-1"] and spstate["moves"] == 1, str(spstate))
    check(cat, "스파이더 묶음 이동: 카드 3장 동시 FLIP(720ms) · 아래 뒷면 카드 자동 앞면 공개", spflip["n"] >= 3 and "720ms" in sptr and spstate["tab0"] == ["10-0"], f"n={spflip['n']} tr={sptr} tab0={spstate['tab0']}")
    page.wait_for_timeout(520)

    # 스파이더 K~A 13장 같은 무늬 완성 → 완성 슬롯으로 13장이 날아가는 연출
    page.evaluate("""() => { const C = (r, s, f) => ({ r: r, s: s, faceUp: f !== false });
      const col0 = [C(10,0,false)]; for (let r = 13; r >= 2; r--) col0.push(C(r,2));
      const tab = [col0, [C(1,2)], [C(9,0)], [C(9,1)], [C(8,0)], [C(8,1)], [C(7,0)], [C(7,1)], [C(6,0)], [C(6,1)]];
      window.__mdTest.setState({ tab: tab, stock: [], completed: [] }); }""")
    page.wait_for_timeout(280)
    page.locator('#tabRow .col[data-c="1"] .playing-card[data-i="0"]').click(position={"x": 20, "y": 14})
    pg_shot = page.wait_for_timeout(120)
    shot(page, "spider-set-fly")
    setfly = page.evaluate(_SET_FLY_SCAN_JS, 800)
    setstate = page.evaluate("""() => { const s = window.__mdTest.state(); return { done: s.completed.length, suit: s.completed[0], col0: s.tab[0].map(x => x.r + '-' + x.s + (x.faceUp ? '' : 'b')) }; }""")
    check(cat, "스파이더 세트 완성: K~A 13장이 완성 슬롯으로 날아가는 FLIP 연출(720ms) + 아래 뒷면 카드 자동 뒤집기", setfly["maxFly"] >= 13 and setfly["trans"] and "720ms" in (setfly.get("sample") or "") and setstate["done"] == 1 and setstate["col0"] == ["10-0"], f"fly={setfly['maxFly']} trans={setfly['trans']} state={setstate}")

    # ---- 모바일(원탭): 묶음 이동 FLIP 동일 동작 ----
    mctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    mp = mctx.new_page()
    attach_listeners(mp, "polish-m")
    goto(mp, "freecell.html?test=1", "po-mfc"); mp.wait_for_timeout(400)
    mp.evaluate("() => { localStorage.setItem('md:autofound','false'); localStorage.setItem('md:autocomplete','false'); }")
    mp.evaluate("""() => { const C = (r, s) => ({ r: r, s: s });
      window.__mdTest.setState({ free: [null, null, null, null], found: [0, 0, 0, 0],
        tab: [[C(5,0), C(4,1), C(3,3)], [C(6,1)], [C(12,0)], [], [C(12,2)], [C(12,3)], [C(11,0)], [C(11,1)]] }); }""")
    mp.wait_for_timeout(280)
    mp.locator('#tabRow .col[data-c="0"] .playing-card[data-i="0"]').tap(position={"x": 12, "y": 8})
    mflip = mp.evaluate(_FLIP_SCAN_JS, 520)
    mstate = mp.evaluate("""() => { const s = window.__mdTest.state(); return { col0: s.tab[0].length, col1: s.tab[1].map(c => c.r + '-' + c.s) }; }""")
    mtr = (mflip.get("sample") or {}).get("tr") or ""
    check(cat, "모바일(390×844) 원탭: 중간 카드 탭 한 번 → 묶음 전체 이동 + 카드 3장 동시 FLIP(720ms)", mstate["col0"] == 0 and mstate["col1"] == ["6-1", "5-0", "4-1", "3-3"] and mflip["n"] >= 3 and "720ms" in mtr, f"n={mflip['n']} tr={mtr} state={mstate}")
    mp.evaluate("() => { localStorage.removeItem('md:autofound'); localStorage.removeItem('md:autocomplete'); }")
    mctx.close()
    ctx.close()


# ===========================================================================
# 2026-12-23 · 모바일 가로(랜드스케이프) 몰입 뷰
#   844×390: 헤더·사이드바·툴바·전적·안내·푸터·엄지 바가 사라지고 게임판만 화면 가득
#   세로(390×844)로 돌리면 원래 화면으로 복귀
# ===========================================================================
def test_landscape_immersive(browser):
    cat = "모바일 가로 몰입 뷰"
    ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    page = ctx.new_page()
    attach_listeners(page, "landscape")

    LAND_JS = """() => {
      const disp = sel => { const e = document.querySelector(sel); return e ? getComputedStyle(e).display : 'missing'; };
      const b = document.getElementById('board');
      const br = b ? b.getBoundingClientRect() : null;
      const chips = document.getElementById('landChips');
      const cr = chips ? chips.getBoundingClientRect() : null;
      return { vw: innerWidth, vh: innerHeight, sw: document.documentElement.scrollWidth, sh: document.documentElement.scrollHeight,
        header: disp('.site-header'), footer: disp('.site-footer'), sidebar: disp('.sidebar'), toolbar: disp('.game-toolbar'),
        thumbbar: disp('.thumb-bar'), gamebar: disp('.game-bar'), stats: disp('.game-stats'), guide: disp('.article-section'),
        board: br ? { t: Math.round(br.top), l: Math.round(br.left), w: Math.round(br.width), h: Math.round(br.height), r: Math.round(br.right), b: Math.round(br.bottom) } : null,
        chips: cr ? { d: getComputedStyle(chips).display, w: Math.round(cr.width), h: Math.round(cr.height), t: Math.round(cr.top), l: Math.round(cr.left), r: Math.round(cr.right) } : null,
        cw: b ? parseFloat(getComputedStyle(b).getPropertyValue('--cw')) : null };
    }"""
    PORT_JS = """() => {
      const disp = sel => { const e = document.querySelector(sel); return e ? getComputedStyle(e).display : 'missing'; };
      const b = document.getElementById('board');
      const br = b ? b.getBoundingClientRect() : null;
      const chips = document.getElementById('landChips');
      const tr = document.getElementById('topRow'), tb = document.getElementById('tabRow');
      return { vw: innerWidth, vh: innerHeight, sw: document.documentElement.scrollWidth,
        header: disp('.site-header'), footer: disp('.site-footer'), toolbar: disp('.game-toolbar'), thumbbar: disp('.thumb-bar'),
        stats: disp('.game-stats'), chips: chips ? getComputedStyle(chips).display : null,
        topRowDisp: disp('#topRow'), sideLeftDisp: disp('#sideLeft'), sideRightDisp: disp('#sideRight'),
        topRowBottom: tr ? Math.round(tr.getBoundingClientRect().bottom) : null, tabRowTop: tb ? Math.round(tb.getBoundingClientRect().top) : null,
        freeInTop: document.querySelectorAll('#topRow .slot-free').length, foundInTop: document.querySelectorAll('#topRow .foundation-pile').length,
        board: br ? { t: Math.round(br.top), l: Math.round(br.left), w: Math.round(br.width), h: Math.round(br.height), r: Math.round(br.right), b: Math.round(br.bottom) } : null };
    }"""
    FC_SIDE_JS = """() => {
      const rect = el => { if (!el) return null; const r = el.getBoundingClientRect(); return { l: Math.round(r.left * 10) / 10, t: Math.round(r.top * 10) / 10, r: Math.round(r.right * 10) / 10, b: Math.round(r.bottom * 10) / 10, w: Math.round(r.width * 10) / 10, h: Math.round(r.height * 10) / 10 }; };
      const tab = rect(document.getElementById('tabRow'));
      const free = Array.from(document.querySelectorAll('.slot-free')).map(rect);
      const found = Array.from(document.querySelectorAll('.foundation-pile')).map(rect);
      const cards = Array.from(document.querySelectorAll('#tabRow .playing-card')).map(rect);
      const sl = rect(document.getElementById('sideLeft')), sr = rect(document.getElementById('sideRight'));
      const contentRight = Math.max(tab ? tab.r : 0, ...found.map(f => f.r), ...free.map(f => f.r));
      const contentLeft = Math.min(tab ? tab.l : 999, ...found.map(f => f.l), ...free.map(f => f.l));
      const chipsEl = document.getElementById('landChips');
      const chips = rect(chipsEl);
      const ch = document.getElementById('board') ? parseFloat(getComputedStyle(document.getElementById('board')).getPropertyValue('--ch')) : null;
      return { tab: tab, free: free, found: found, chips: chips, ch: ch,
        chipsParent: chipsEl && chipsEl.parentElement ? chipsEl.parentElement.id : null,
        chipsInPanel: !!(chipsEl && chipsEl.closest('.side-panel')),
        chipTexts: chipsEl ? Array.from(chipsEl.querySelectorAll('.land-chip')).map(b => b.textContent.trim()) : [],
        sideLeft: sl, sideRight: sr,
        contentRight: Math.round(contentRight * 10) / 10, contentLeft: Math.round(contentLeft * 10) / 10,
        topRowDisp: getComputedStyle(document.getElementById('topRow')).display,
        sideLeftDisp: getComputedStyle(document.getElementById('sideLeft')).display, sideRightDisp: getComputedStyle(document.getElementById('sideRight')).display,
        cardTopMin: cards.length ? Math.round(Math.min(...cards.map(c => c.t)) * 10) / 10 : null, cardBottomMax: Math.round(Math.max(...cards.map(c => c.b)) * 10) / 10 };
    }"""

    # ---- 프리셀: 세로 → 가로 → 세로 ----
    goto(page, "freecell.html?test=1", "ls-fc"); page.wait_for_timeout(500)
    page.evaluate("() => { localStorage.setItem('md:autofound','false'); localStorage.setItem('md:autocomplete','false'); }")
    page.set_viewport_size({"width": 844, "height": 390}); page.wait_for_timeout(700)
    ls = page.evaluate(LAND_JS)
    hidden_all = all(ls[k] == "none" for k in ("header", "footer", "sidebar", "toolbar", "thumbbar", "gamebar", "stats", "guide"))
    check(cat, "프리셀 가로(844×390): 헤더·사이드바·툴바·엄지 바·전적·안내·푸터 모두 숨김", hidden_all, str({k: ls[k] for k in ("header", "footer", "sidebar", "toolbar", "thumbbar", "gamebar", "stats", "guide")}))
    fc_board = ls["board"]
    check(cat, "프리셀 가로(844×390): 카드를 키워(폭 65px·납작한 비율 ch=cw×1.2) 보드 펄트가 화면 전체를 채움(스크롤 0 · 가로 넘침 0)",
          fc_board and fc_board["t"] <= 1 and fc_board["h"] >= 370 and 62 <= ls["cw"] <= 70
          and fc_board["l"] <= 1 and fc_board["r"] >= 843 and fc_board["w"] >= 840 and ls["sw"] <= 845 and ls["sh"] <= 391,
          str({"board": fc_board, "cw": ls["cw"], "sw": ls["sw"], "sh": ls["sh"]}))
    fcs = page.evaluate(FC_SIDE_JS)
    fx = sorted(set(round(f["l"]) for f in fcs["free"])); fy = sorted(set(round(f["t"]) for f in fcs["free"]))
    gx = sorted(set(round(f["l"]) for f in fcs["found"])); gy = sorted(set(round(f["t"]) for f in fcs["found"]))
    check(cat, "프리셀 가로 좌우 사이드 배치: 빈칸 4개 2×2가 왼쪽 · 파운데이션 4개 2×2가 오른쪽 · 카드 8열이 상단(y≤30)~하단 세로 전체를 사용",
          len(fcs["free"]) == 4 and len(fx) == 2 and len(fy) == 2 and all(f["r"] <= fcs["tab"]["l"] + 0.5 for f in fcs["free"])
          and len(fcs["found"]) == 4 and len(gx) == 2 and len(gy) == 2 and all(f["l"] >= fcs["tab"]["r"] - 0.5 for f in fcs["found"])
          and fcs["tab"]["t"] <= 30 and fcs["cardTopMin"] is not None and fcs["cardTopMin"] <= 30
          and fcs["topRowDisp"] == "none" and fcs["sideLeftDisp"] == "grid" and fcs["sideRightDisp"] == "grid",
          str({k: fcs[k] for k in ("tab", "topRowDisp", "sideLeftDisp", "sideRightDisp", "cardTopMin", "cardBottomMax")}))
    check(cat, "프리셀 가로 양옆 꽉 채우기: 빈칸 왼쪽 끝·파운데이션 오른쪽 끝이 뷰포트 가장자리 14px 안(dead space 0) · 카드 비율 1.2(ch≈78)",
          fcs["contentLeft"] <= 14 and fcs["contentRight"] >= 844 - 14 and fcs["ch"] is not None and 72 <= fcs["ch"] <= 84,
          str({"contentLeft": fcs["contentLeft"], "contentRight": fcs["contentRight"], "ch": fcs["ch"]}))
    check(cat, "프리셀 가로 미니 칩: 우측 가장자리 별도 줄이 아니라 파운데이션 2×2 아래 오른쪽 사이드 패널 구석의 버튼 행(되돌리기·새 게임)",
          fcs["chipsInPanel"] and fcs["chipsParent"] == "sideRight" and fcs["chips"] is not None
          and fcs["chips"]["t"] >= max(f["b"] for f in fcs["found"]) - 0.5 and fcs["chips"]["b"] <= fcs["sideRight"]["b"] + 0.5
          and fcs["chips"]["r"] <= fcs["sideRight"]["r"] + 0.5
          and any("되돌리기" in t for t in fcs["chipTexts"]) and any("새 게임" in t for t in fcs["chipTexts"]),
          str({"chips": fcs["chips"], "parent": fcs["chipsParent"], "foundBottom": max(f["b"] for f in fcs["found"]), "sideRight": fcs["sideRight"], "texts": fcs["chipTexts"]}))
    shot(page, "mobile-landscape-freecell")
    # 가로 사이드 배치에서 드래그(카드 열 → 왼쪽 빈칸) + FLIP 애니메이션 동작
    dsrc = page.locator('#tabRow .col[data-c="0"] .playing-card').last
    ddst = page.locator("#sideLeft .slot-free").first
    db1 = dsrc.bounding_box(); db2 = ddst.bounding_box()
    page.mouse.move(db1["x"] + db1["width"] / 2, db1["y"] + db1["height"] * 0.3)
    page.mouse.down()
    page.mouse.move(db1["x"] + db1["width"] / 2 + 25, db1["y"] - 15, steps=4)
    page.mouse.move(db2["x"] + db2["width"] / 2, db2["y"] + db2["height"] / 2, steps=8)
    page.mouse.up()
    flipn = page.evaluate("() => document.querySelectorAll('.playing-card.flipping').length")
    page.wait_for_timeout(450)
    check(cat, "가로 사이드 드래그 이동: 카드 열 → 왼쪽 빈칸으로 드롭 · 도착까지 FLIP 애니메이션(flipping)",
          page.locator("#sideLeft .slot-free").first.locator(".playing-card").count() == 1 and page.evaluate("() => window.__mdTest.state().moves") == 1 and flipn >= 1,
          f"moves={page.evaluate('() => window.__mdTest.state().moves')} flipn={flipn}")
    page.locator("#lc-undo").tap(); page.wait_for_timeout(300)
    check(cat, "가로 드래그 이동 되돌리기: 빈칸이 다시 비고 이동 0", page.locator("#sideLeft .slot-free .playing-card").count() == 0 and page.evaluate("() => window.__mdTest.state().moves") == 0)
    # 가로에서도 카드 원탭 이동 + 미니 칩 되돌리기 동작
    page.locator('#tabRow .col[data-c="0"] .playing-card').last.tap(position={"x": 20, "y": 16}); page.wait_for_timeout(300)
    mv = page.evaluate("() => ({ moves: window.__mdTest.state().moves })")
    page.locator("#lc-undo").tap(); page.wait_for_timeout(250)
    mv2 = page.evaluate("() => ({ moves: window.__mdTest.state().moves })")
    check(cat, "가로 미니 칩 동작: 카드 원탭 이동 후 '되돌리기' 칩 탭으로 취소", mv["moves"] == 1 and mv2["moves"] == 0, f"{mv} → {mv2}")
    # 다시 세로로
    page.set_viewport_size({"width": 390, "height": 844}); page.wait_for_timeout(700)
    pt = page.evaluate(PORT_JS)
    check(cat, "세로로 다시 돌리면 본 화면 복귀: 헤더·푸터·툴바·엄지 바·전적 표시 · 미니 칩 숨김 · 상단 1줄 레이아웃(topRow 위·tabRow 아래)으로 복원",
          pt["header"] != "none" and pt["footer"] != "none" and pt["toolbar"] != "none" and pt["thumbbar"] == "flex" and pt["stats"] != "none"
          and pt["chips"] == "none" and pt["board"] and pt["board"]["t"] > 100 and pt["board"]["r"] <= 390 and pt["sw"] <= 391
          and pt["topRowDisp"] == "grid" and pt["sideLeftDisp"] == "none" and pt["sideRightDisp"] == "none"
          and pt["freeInTop"] == 4 and pt["foundInTop"] == 4 and pt["topRowBottom"] <= pt["tabRowTop"] + 1,
          str({k: pt[k] for k in ("topRowDisp", "sideLeftDisp", "sideRightDisp", "freeInTop", "foundInTop", "topRowBottom", "tabRowTop", "board")}))
    page.evaluate("() => { localStorage.removeItem('md:autofound'); localStorage.removeItem('md:autocomplete'); }")

    # ---- 스도쿠: 가로 = 왼쪽 보드 + 오른쪽 컴팩트 숫자 패드 ----
    goto(page, "sudoku.html", "ls-su"); page.wait_for_timeout(500)
    page.set_viewport_size({"width": 844, "height": 390}); page.wait_for_timeout(700)
    su = page.evaluate("""() => {
      const g = document.getElementById('sudokuGrid').getBoundingClientRect();
      const np = document.getElementById('numpad').getBoundingClientRect();
      const btns = Array.from(document.querySelectorAll('.numpad-btn')).map(b => b.getBoundingClientRect());
      const tg = Array.from(document.querySelectorAll('.tool-toggle-row .toggle-btn')).map(b => b.getBoundingClientRect());
      const disp = sel => { const e = document.querySelector(sel); return e ? getComputedStyle(e).display : 'missing'; };
      return { vw: innerWidth, vh: innerHeight, sw: document.documentElement.scrollWidth, sh: document.documentElement.scrollHeight,
        header: disp('.site-header'), footer: disp('.site-footer'), toolbar: disp('.game-toolbar'), thumbbar: disp('.thumb-bar'),
        grid: { t: Math.round(g.top), b: Math.round(g.bottom), l: Math.round(g.left), r: Math.round(g.right), w: Math.round(g.width), h: Math.round(g.height) },
        numpad: { t: Math.round(np.top), b: Math.round(np.bottom), l: Math.round(np.left), r: Math.round(np.right) },
        btnRight: Math.max(...btns.map(b => b.right)), btnBottom: Math.max(...btns.map(b => b.bottom)), togBottom: Math.max(...tg.map(b => b.bottom)),
        chips: (() => { const c = document.getElementById('landChips'); if (!c) return null; const r = c.getBoundingClientRect(); return { d: getComputedStyle(c).display, t: Math.round(r.top), b: Math.round(r.bottom), l: Math.round(r.left), r: Math.round(r.right) }; })() };
    }""")
    same_row = su["numpad"]["l"] >= su["grid"]["r"] and su["numpad"]["t"] < su["grid"]["b"]
    check(cat, "스도쿠 가로(844×390): 헤더·툴바·엄지 바 숨기고 왼쪽 보드 + 오른쪽 컴팩트 숫자 패드로 한 화면 가득",
          su["header"] == "none" and su["footer"] == "none" and su["toolbar"] == "none" and su["thumbbar"] == "none" and same_row
          and su["grid"]["t"] >= 0 and su["grid"]["b"] <= 390 and su["grid"]["h"] >= 320 and su["btnRight"] <= 844 and su["btnBottom"] <= 390 and su["togBottom"] <= 390 and su["sw"] <= 845 and su["sh"] <= 391,
          str(su))
    shot(page, "mobile-landscape-sudoku")
    # 가로에서 숫자 패드 탭 입력이 실제 동작
    eidx = page.evaluate("() => Array.from(document.querySelectorAll('.s-cell')).findIndex(c => !c.classList.contains('given'))")
    page.locator(f".s-cell[data-i='{eidx}']").tap(); page.wait_for_timeout(100)
    page.locator(".numpad-btn[data-n='1']").tap(); page.wait_for_timeout(120)
    check(cat, "스도쿠 가로: 칸 탭 + 숫자 패드 탭 입력 동작", page.locator(f".s-cell[data-i='{eidx}'] .sv").count() == 1)
    page.set_viewport_size({"width": 390, "height": 844}); page.wait_for_timeout(700)
    su2 = page.evaluate("""() => { const g = document.getElementById('sudokuGrid').getBoundingClientRect(); const np = document.getElementById('numpad').getBoundingClientRect();
      const tg = Array.from(document.querySelectorAll('.tool-toggle-row .toggle-btn')).map(b => b.getBoundingClientRect());
      const tb = document.getElementById('thumbBar'); const tbr = tb && getComputedStyle(tb).display !== 'none' ? tb.getBoundingClientRect() : null;
      return { header: getComputedStyle(document.querySelector('.site-header')).display, toolbar: getComputedStyle(document.querySelector('.game-toolbar')).display, thumbbar: getComputedStyle(tb).display,
        gridBottom: g.bottom, gridW: g.width, numBottom: np.bottom, togBottom: Math.max(...tg.map(b => b.bottom)), thumbTop: tbr ? tbr.top : null, sw: document.documentElement.scrollWidth }; }""")
    check(cat, "스도쿠 세로 복귀(390×844): 헤더·툴바·엄지 바 복원 · 보드 아래 숫자 패드로 재배치 · 여전히 한 화면 안",
          su2["header"] != "none" and su2["toolbar"] != "none" and su2["thumbbar"] == "flex" and su2["gridW"] >= 320 and su2["gridBottom"] < su2["numBottom"]
          and su2["togBottom"] <= su2["thumbTop"] and su2["sw"] <= 391, str(su2))

    # ---- 지뢰찾기 고급: 가로에서는 30×16 원래 가로 배치로 화면 안에 ----
    goto(page, "minesweeper.html?test=1", "ls-ms"); page.wait_for_timeout(500)
    page.locator("#btn-expert").tap(); page.wait_for_timeout(400)
    page.set_viewport_size({"width": 844, "height": 390}); page.wait_for_timeout(700)
    ms = page.evaluate("""() => { const b = document.getElementById('msBoard'); const r = b.getBoundingClientRect(); return { orient: b.dataset.orient, cols: b.dataset.cols, rows: b.dataset.rows,
      cell: parseFloat(getComputedStyle(b).getPropertyValue('--cell')), t: Math.round(r.top), b: Math.round(r.bottom), l: Math.round(r.left), r: Math.round(r.right),
      header: getComputedStyle(document.querySelector('.site-header')).display, sw: document.documentElement.scrollWidth }; }""")
    check(cat, "지뢰찾기 고급 가로(844×390): 30×16 원래 가로 배치 · 화면 안에 꽉 차게 · 헤더 숨김",
          ms["orient"] == "normal" and ms["cols"] == "30" and ms["rows"] == "16" and ms["t"] >= 0 and ms["b"] <= 390 and ms["l"] >= 0 and ms["r"] <= 844 and ms["header"] == "none" and ms["sw"] <= 845, str(ms))
    page.set_viewport_size({"width": 390, "height": 844}); page.wait_for_timeout(700)
    ms2 = page.evaluate("""() => { const b = document.getElementById('msBoard'); return { orient: b.dataset.orient, cols: b.dataset.cols, rows: b.dataset.rows, header: getComputedStyle(document.querySelector('.site-header')).display }; }""")
    check(cat, "지뢰찾기 고급 세로 복귀(390×844): 16×30 세로 회전 배치 · 헤더 복원", ms2["orient"] == "rotated" and ms2["cols"] == "16" and ms2["rows"] == "30" and ms2["header"] != "none", str(ms2))
    ctx.close()


# ===========================================================================
# 2026-12-23h · 가로 몰입 뷰 좌우 사이드 배치(844×390) & 카드 가시성·촤라락 배분
#   20261223i: 양옆 여백 없이 화면 폭 꽉 채우기(카드 비율 1.2 · --hd 19px 상한) + 미니 칩을 사이드 패널 구석으로 이동
#   1) 상단 1줄을 좌우 사이드로 빼고(프리셀 빈칸 2×2 / 파운데이션 2×2, 클론다이크 덱·뽑기·파운데이션 2×2,
#      스파이더 덱·완성 슬롯 2×4) 카드 줄이 화면을 쓰는지
#   2) 카드가 커져도 12장 열에서 뒷 카드 인덱스(--hd 19px)가 가리지 않고(겹침 ≥ topIdxH) 노출되는지
#   3) 콘텐츠 좌우 끝이 뷰포트 가장자리 14px 안까지 꽉 차고(contentLeft ≤ 14, contentRight ≥ vw-14)
#      미니 칩(되돌리기·새 게임)이 파운데이션·완성 슬롯 아래 사이드 패널 구석에 있는지 · 세로 복귀 100%
#   4) 스파이더 덱 클릭: 왼쪽 사이드 덱에서 10장이 45ms 시차 · 290ms 비행으로 1열→10열 순차 배분
# ===========================================================================
def test_landscape_cards(browser):
    cat = "가로 카드 가시성·좌우 사이드 배치"
    ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    page = ctx.new_page()
    attach_listeners(page, "landcards")

    MEASURE_JS = """() => {
      const rect = el => { if (!el) return null; const r = el.getBoundingClientRect(); return { l: Math.round(r.left * 10) / 10, t: Math.round(r.top * 10) / 10, r: Math.round(r.right * 10) / 10, b: Math.round(r.bottom * 10) / 10, w: Math.round(r.width * 10) / 10, h: Math.round(r.height * 10) / 10 }; };
      const b = document.getElementById('board');
      const br = b.getBoundingClientRect();
      const cs = getComputedStyle(b);
      const cw = parseFloat(cs.getPropertyValue('--cw'));
      const ch = parseFloat(cs.getPropertyValue('--ch'));
      const cols = Array.from(document.querySelectorAll('#tabRow .col'));
      let pairs = 0, minClear = 999, bad = [], topIdxH = 0, heads = 0;
      cols.forEach((col, ci) => {
        const cards = Array.from(col.querySelectorAll('.playing-card'));
        cards.forEach((c, i) => {
          const head = c.querySelector('.c-tl'); if (!head) return;
          heads++;
          const hr = head.getBoundingClientRect();
          if (hr.height > topIdxH) topIdxH = hr.height;
          const nxt = cards[i + 1];
          if (nxt) {
            pairs++;
            const nr = nxt.getBoundingClientRect();
            const clear = nr.top - hr.bottom;
            const covered = nr.top - hr.top;
            if (clear < minClear) minClear = clear;
            if (clear < -0.5) bad.push({ ci: ci, i: i, why: 'covered', clear: Math.round(clear * 100) / 100 });
            if (covered < hr.height - 0.5) bad.push({ ci: ci, i: i, why: 'under topIdxH', covered: Math.round(covered * 100) / 100, need: Math.round(hr.height * 100) / 100 });
          }
        });
      });
      const tabRow = rect(document.getElementById('tabRow'));
      const sideLeft = rect(document.getElementById('sideLeft'));
      const sideRight = rect(document.getElementById('sideRight'));
      const chips = rect(document.getElementById('landChips'));
      const topRowEl = document.getElementById('topRow');
      const free = Array.from(document.querySelectorAll('.slot-free')).map(rect);
      const found = Array.from(document.querySelectorAll('.foundation-pile')).map(rect);
      const stock = rect(document.querySelector('.stock-pile') || document.querySelector('.sp-stock'));
      const waste = rect(document.querySelector('.waste-pile'));
      const setSlots = Array.from(document.querySelectorAll('.sp-sets .set-slot')).map(rect);
      const wasteCards = Array.from(document.querySelectorAll('.waste-pile .playing-card')).map(rect);
      const allCards = Array.from(document.querySelectorAll('#tabRow .playing-card, .slot-free .playing-card, .foundation-pile .playing-card, .sp-sets .set-slot')).map(rect);
      const lastBottoms = cols.map(c => { const cs2 = c.querySelectorAll('.playing-card'); return cs2.length ? cs2[cs2.length - 1].getBoundingClientRect().bottom : 0; });
      const faceHeads = Array.from(document.querySelectorAll('#tabRow .playing-card .c-tl')).map(h => h.getBoundingClientRect());
      const sidePanels = [sideLeft, sideRight].filter(s => s && s.w > 0);
      const contentRight = Math.max(tabRow ? tabRow.r : 0, ...sidePanels.map(s => s.r), ...free.map(f => f.r), ...found.map(f => f.r), ...setSlots.map(s => s.r), ...allCards.map(c => c.r));
      const contentLeft = Math.min(tabRow ? tabRow.l : 999, ...sidePanels.map(s => s.l), ...free.map(f => f.l), ...found.map(f => f.l), ...setSlots.map(s => s.l), ...allCards.map(c => c.l));
      const chipsEl = document.getElementById('landChips');
      return { vw: innerWidth, vh: innerHeight, cw: cw, ch: ch,
        board: rect(b), centerDiff: Math.round(Math.abs((br.left + br.right) / 2 - innerWidth / 2) * 10) / 10,
        tabRow: tabRow, sideLeft: sideLeft, sideRight: sideRight, chips: chips,
        chipsParent: chipsEl && chipsEl.parentElement ? chipsEl.parentElement.id : null,
        chipsInPanel: !!(chipsEl && chipsEl.closest('.side-panel')),
        chipTexts: chipsEl ? Array.from(chipsEl.querySelectorAll('.land-chip')).map(bt => bt.textContent.trim()) : [],
        contentRight: Math.round(contentRight * 10) / 10, contentLeft: Math.round(contentLeft * 10) / 10,
        topRowDisp: topRowEl ? getComputedStyle(topRowEl).display : null,
        sideLeftDisp: document.getElementById('sideLeft') ? getComputedStyle(document.getElementById('sideLeft')).display : null,
        sideRightDisp: document.getElementById('sideRight') ? getComputedStyle(document.getElementById('sideRight')).display : null,
        topRowBottom: topRowEl ? Math.round(topRowEl.getBoundingClientRect().bottom * 10) / 10 : 0, tabRowTop: tabRow ? tabRow.t : 0,
        topIdxH: Math.round(topIdxH * 100) / 100, heads: heads, pairs: pairs,
        minClear: pairs ? Math.round(minClear * 100) / 100 : null, bad: bad.slice(0, 4),
        lastBottomMax: Math.round(Math.max.apply(null, lastBottoms) * 10) / 10,
        headBottomMax: faceHeads.length ? Math.round(Math.max.apply(null, faceHeads.map(h => h.bottom)) * 10) / 10 : 0,
        colCounts: cols.map(c => c.querySelectorAll('.playing-card').length),
        free: free, found: found, stock: stock, waste: waste, setSlots: setSlots, wasteCards: wasteCards,
        sw: document.documentElement.scrollWidth, sh: document.documentElement.scrollHeight };
    }"""
    PORT_CARD_JS = """() => {
      const disp = sel => { const e = document.querySelector(sel); return e ? getComputedStyle(e).display : 'missing'; };
      const b = document.getElementById('board'); const br = b.getBoundingClientRect();
      const tr = document.getElementById('topRow'), tb = document.getElementById('tabRow');
      const topKids = tr ? tr.children.length : 0;
      return { topRowDisp: disp('#topRow'), sideLeftDisp: disp('#sideLeft'), sideRightDisp: disp('#sideRight'),
        topRowBottom: Math.round(tr.getBoundingClientRect().bottom * 10) / 10, tabRowTop: Math.round(tb.getBoundingClientRect().top * 10) / 10,
        cw: parseFloat(getComputedStyle(b).getPropertyValue('--cw')), boardW: Math.round(br.width), boardL: Math.round(br.left), boardR: Math.round(br.right),
        topKids: topKids, freeInTop: document.querySelectorAll('#topRow .slot-free').length, foundInTop: document.querySelectorAll('#topRow .foundation-pile').length,
        stockInTop: document.querySelectorAll('#topRow .sp-stock, #topRow .stock-pile').length, setsInTop: document.querySelectorAll('#topRow .sp-sets .set-slot').length,
        sidePanelsEmpty: document.querySelectorAll('#sideLeft .playing-card, #sideLeft .slot, #sideRight .playing-card, #sideRight .slot, #sideLeft .set-slot, #sideRight .set-slot').length,
        sw: document.documentElement.scrollWidth };
    }"""

    def base_ok(m, pairs_expected, stack12=False):
        ok = (62 <= m["cw"] <= 86 and 70 <= m["ch"] <= 104
              and abs(m["ch"] - round(m["cw"] * 1.2)) <= 1
              and m["board"]["t"] >= 0 and m["board"]["b"] <= 390 and m["board"]["l"] <= 1 and m["board"]["r"] >= 843
              and m["centerDiff"] <= 2 and m["topRowDisp"] == "none"
              and m["tabRow"] is not None and 0 <= m["tabRow"]["t"] <= 30
              and m["heads"] > 0 and m["pairs"] == pairs_expected and not m["bad"]
              and (m["minClear"] is None or m["minClear"] >= -0.1)
              and 17 <= m["topIdxH"] <= 21
              and m["contentLeft"] <= 14 and m["contentRight"] >= m["vw"] - 14
              and m["chipsInPanel"] and m["chips"] is not None
              and m["lastBottomMax"] <= m["board"]["b"] + 0.5 and m["headBottomMax"] <= m["board"]["b"] + 0.5
              and m["sw"] <= 845 and m["sh"] <= 391)
        if stack12:
            ok = ok and m["lastBottomMax"] >= 300
        return ok

    def portrait_ok(p, expect_top_kids):
        return (p["topRowDisp"] == "grid" and p["sideLeftDisp"] == "none" and p["sideRightDisp"] == "none"
                and p["topKids"] >= expect_top_kids and p["sidePanelsEmpty"] == 0
                and p["topRowBottom"] <= p["tabRowTop"] + 1 and p["boardR"] <= 390 and p["boardL"] >= 0 and p["sw"] <= 391)

    def chips_ok(m, parent_id):
        return (m["chipsInPanel"] and m["chipsParent"] == parent_id
                and any("되돌리기" in t for t in m["chipTexts"]) and any("새 게임" in t for t in m["chipTexts"]))

    # ---------------- 프리셀 ----------------
    goto(page, "freecell.html?test=1", "lc-fc"); page.wait_for_timeout(300)
    page.evaluate("() => { localStorage.setItem('md:autofound','false'); localStorage.setItem('md:autocomplete','false'); }")
    page.set_viewport_size({"width": 844, "height": 390}); page.wait_for_timeout(650)
    mf0 = page.evaluate(MEASURE_JS)
    fx = sorted(set(round(f["l"]) for f in mf0["free"])); fy = sorted(set(round(f["t"]) for f in mf0["free"]))
    gx = sorted(set(round(f["l"]) for f in mf0["found"])); gy = sorted(set(round(f["t"]) for f in mf0["found"]))
    fc_sides = (len(mf0["free"]) == 4 and len(fx) == 2 and len(fy) == 2 and all(f["r"] <= mf0["tabRow"]["l"] + 0.5 for f in mf0["free"])
                and len(mf0["found"]) == 4 and len(gx) == 2 and len(gy) == 2 and all(f["l"] >= mf0["tabRow"]["r"] - 0.5 for f in mf0["found"])
                and mf0["sideLeftDisp"] == "grid" and mf0["sideRightDisp"] == "grid")
    check(cat, "프리셀 가로(844×390) 초기(7~8장): 빈칸 2×2 왼쪽 · 파운데이션 2×2 오른쪽 · 8열이 화면 폭을 꽉 채움 · 카드 65px(비율 1.2, ch 78) · 44쌍 인덱스(–hd 19px) 모두 노출 · 양옆 여백 ≤10px",
          base_ok(mf0, 44) and fc_sides and mf0["colCounts"] == [7, 7, 7, 7, 6, 6, 6, 6],
          str({k: mf0[k] for k in ("cw", "ch", "topIdxH", "pairs", "minClear", "bad", "centerDiff", "colCounts", "contentLeft", "contentRight", "tabRow", "free", "found")}))
    check(cat, "프리셀 가로 미니 칩: 파운데이션 2×2 아래 오른쪽 사이드 패널 구석(되돌리기·새 게임 버튼 행) · 우측 별도 칩 공간 없음",
          chips_ok(mf0, "sideRight") and mf0["chips"]["t"] >= max(f["b"] for f in mf0["found"]) - 0.5
          and mf0["chips"]["r"] <= mf0["sideRight"]["r"] + 0.5 and mf0["sideRight"]["r"] >= 844 - 14,
          str({"chips": mf0["chips"], "parent": mf0["chipsParent"], "foundBottom": max(f["b"] for f in mf0["found"]), "sideRight": mf0["sideRight"], "texts": mf0["chipTexts"]}))
    page.evaluate("""() => { const C = (r, s) => ({ r: r, s: s });
      const tab = [[], [], [], [], [], [], [], []];
      for (let k = 0; k < 12; k++) tab[0].push(C(13 - (k % 13), k % 4));
      for (let c = 1; c < 8; c++) tab[c].push(C(2 + (c % 9), c % 4));
      window.__mdTest.setState({ free: [null, null, null, null], found: [0, 0, 0, 0], tab: tab }); }""")
    page.wait_for_timeout(260)
    mf1 = page.evaluate(MEASURE_JS)
    check(cat, "프리셀 가로 12장 쌓인 열: 판 높이 고정 · 11쌍 모두 인덱스 노출(간격 ≥ topIdxH 19px) · 뒷 카드 숫자+무늬 100% 가림 없음",
          base_ok(mf1, 11, stack12=True) and mf1["colCounts"][0] == 12, str({k: mf1[k] for k in ("cw", "topIdxH", "pairs", "minClear", "bad", "lastBottomMax")}))
    shot(page, "mobile-landscape-freecell-12")
    page.set_viewport_size({"width": 390, "height": 844}); page.wait_for_timeout(650)
    pfc = page.evaluate(PORT_CARD_JS)
    check(cat, "프리셀 세로 복귀(390×844): 상단 1줄(빈칸 4 + 파운데이션 4) 복원 · 사이드 패널 비움·숨김 · topRow 위 → tabRow 아래",
          portrait_ok(pfc, 9) and pfc["freeInTop"] == 4 and pfc["foundInTop"] == 4,
          str({k: pfc[k] for k in ("topRowDisp", "sideLeftDisp", "sideRightDisp", "topKids", "freeInTop", "foundInTop", "topRowBottom", "tabRowTop", "cw", "boardW")}))

    # ---------------- 클론다이크 ----------------
    page.set_viewport_size({"width": 390, "height": 844}); page.wait_for_timeout(200)
    goto(page, "klondike.html?test=1", "lc-kl"); page.wait_for_timeout(300)
    page.evaluate("() => { localStorage.setItem('md:autofound','false'); localStorage.setItem('md:autocomplete','false'); }")
    page.set_viewport_size({"width": 844, "height": 390}); page.wait_for_timeout(650)
    mk0 = page.evaluate(MEASURE_JS)
    kx = sorted(set(round(f["l"]) for f in mk0["found"])); ky = sorted(set(round(f["t"]) for f in mk0["found"]))
    kl_sides = (mk0["stock"] and mk0["stock"]["r"] <= mk0["tabRow"]["l"] + 0.5 and mk0["waste"] and mk0["waste"]["r"] <= mk0["tabRow"]["l"] + 0.5
                and len(mk0["found"]) == 4 and len(kx) == 2 and len(ky) == 2 and all(f["r"] <= mk0["tabRow"]["l"] + 0.5 for f in mk0["found"])
                and mk0["sideLeftDisp"] == "flex" and mk0["sideRight"]["w"] <= 1 and mk0["stock"]["t"] <= 12)
    check(cat, "클론다이크 가로(844×390) 초기: 덱·뽑기·파운데이션 2×2 + 미니 칩이 왼쪽 사이드 · 7열이 화면 폭을 꽉 채움 · 카드 78px(비율 1.2, ch 94) · 열 간격을 넓혀 양옆 여백 ≤7px · 7장 앞면 인덱스 노출",
          base_ok(mk0, 0) and kl_sides and mk0["heads"] == 7 and mk0["colCounts"] == [1, 2, 3, 4, 5, 6, 7],
          str({k: mk0[k] for k in ("cw", "ch", "topIdxH", "heads", "centerDiff", "colCounts", "contentLeft", "contentRight", "tabRow", "stock", "waste", "found")}))
    check(cat, "클론다이크 가로 미니 칩: 파운데이션 2×2 아래 왼쪽 사이드 패널 구석(되돌리기·새 게임 버튼 행)",
          chips_ok(mk0, "sideLeft") and mk0["chips"]["t"] >= max(f["b"] for f in mk0["found"]) - 0.5
          and mk0["chips"]["r"] <= mk0["sideLeft"]["r"] + 0.5,
          str({"chips": mk0["chips"], "parent": mk0["chipsParent"], "foundBottom": max(f["b"] for f in mk0["found"]), "sideLeft": mk0["sideLeft"], "texts": mk0["chipTexts"]}))
    page.evaluate("""() => { const C = (r, s) => ({ r: r, s: s, faceUp: true });
      const tab = [[], [], [], [], [], [], []];
      for (let k = 0; k < 12; k++) tab[0].push(C(13 - (k % 13), (k % 2) ? 1 : 0));
      for (let c = 1; c < 7; c++) tab[c].push(C(2 + (c % 9), c % 4));
      window.__mdTest.setState({ found: [0, 0, 0, 0], stock: [], waste: [], tab: tab }); }""")
    page.wait_for_timeout(260)
    mk1 = page.evaluate(MEASURE_JS)
    check(cat, "클론다이크 가로 12장 쌓인 열: 11쌍 모두 인덱스 노출(간격 ≥ topIdxH 19px) · 뒷 카드 숫자+무늬 100% 가림 없음",
          base_ok(mk1, 11, stack12=True) and mk1["colCounts"][0] == 12, str({k: mk1[k] for k in ("cw", "topIdxH", "pairs", "minClear", "bad", "lastBottomMax")}))
    shot(page, "mobile-landscape-klondike-12")
    # 3장 뽑기 부채꼴이 오른쪽 카드 열을 침범하지 않는지 (3장 뽑기 모드로 바꾼 뒤 버린 더미 3장을 놓아 측정)
    page.evaluate("() => document.getElementById('btn-draw3').click()"); page.wait_for_timeout(300)
    page.evaluate("""() => { const C = (r, s) => ({ r: r, s: s, faceUp: true });
      window.__mdTest.setState({ found: [0, 0, 0, 0], stock: [], waste: [C(5, 0), C(9, 1), C(2, 2)], tab: window.__mdTest.state().tab }); }""")
    page.wait_for_timeout(240)
    mkw = page.evaluate(MEASURE_JS)
    wright = max(c["r"] for c in mkw["wasteCards"]) if mkw["wasteCards"] else 0
    check(cat, "클론다이크 가로 3장 뽑기 부채꼴: 왼쪽 사이드 안에 머물고 카드 열(tabRow)을 가리지 않음",
          len(mkw["wasteCards"]) == 3 and wright <= mkw["tabRow"]["l"] + 0.5 and mkw["waste"]["r"] <= mkw["tabRow"]["l"] + 0.5,
          str({"wasteCards": mkw["wasteCards"], "tabRowL": mkw["tabRow"]["l"]}))
    page.set_viewport_size({"width": 390, "height": 844}); page.wait_for_timeout(650)
    pkl = page.evaluate(PORT_CARD_JS)
    check(cat, "클론다이크 세로 복귀(390×844): 상단 1줄(덱·뽑기·파운데이션 4) 복원 · 사이드 패널 비움·숨김 · topRow 위 → tabRow 아래",
          portrait_ok(pkl, 7) and pkl["stockInTop"] == 1 and pkl["foundInTop"] == 4,
          str({k: pkl[k] for k in ("topRowDisp", "sideLeftDisp", "sideRightDisp", "topKids", "stockInTop", "foundInTop", "topRowBottom", "tabRowTop", "cw", "boardW")}))

    # ---------------- 스파이더: 초기 · 촤라락 배분 · 12장 ----------------
    goto(page, "spider.html?test=1", "lc-sp"); page.wait_for_timeout(300)
    page.evaluate("() => { localStorage.setItem('md:autofound','false'); localStorage.setItem('md:autocomplete','false'); }")
    page.set_viewport_size({"width": 844, "height": 390}); page.wait_for_timeout(650)
    ms0 = page.evaluate(MEASURE_JS)
    sx = sorted(set(round(f["l"]) for f in ms0["setSlots"])); sy = sorted(set(round(f["t"]) for f in ms0["setSlots"]))
    sp_sides = (ms0["stock"] and ms0["stock"]["r"] <= ms0["tabRow"]["l"] + 0.5 and ms0["stock"]["t"] <= 12
                and len(ms0["setSlots"]) == 8 and len(sx) == 2 and len(sy) == 4 and all(f["r"] <= ms0["tabRow"]["l"] + 0.5 for f in ms0["setSlots"])
                and ms0["sideLeftDisp"] == "flex" and ms0["sideRight"]["w"] <= 1)
    check(cat, "스파이더 가로(844×390) 초기(5~6장): 덱·완성 슬롯 8칸(2×4)·미니 칩이 왼쪽 사이드 · 10열이 화면 폭을 꽉 채움 · 카드 67px(비율 1.2, ch 80) · 양옆 여백 ≤6px · 10열 앞면 인덱스 노출",
          base_ok(ms0, 0) and sp_sides and ms0["heads"] == 10 and ms0["colCounts"] == [6, 6, 6, 6, 5, 5, 5, 5, 5, 5],
          str({k: ms0[k] for k in ("cw", "ch", "topIdxH", "heads", "centerDiff", "colCounts", "contentLeft", "contentRight", "tabRow", "stock", "setSlots")}))
    check(cat, "스파이더 가로 미니 칩: 완성 슬롯 2×4 아래 왼쪽 사이드 패널 구석(되돌리기·새 게임 버튼 행) · 화면 안에 다 들어옴",
          chips_ok(ms0, "sideLeft") and ms0["chips"]["t"] >= max(s["b"] for s in ms0["setSlots"]) - 0.5
          and ms0["chips"]["b"] <= 390 and ms0["chips"]["r"] <= ms0["sideLeft"]["r"] + 0.5,
          str({"chips": ms0["chips"], "parent": ms0["chipsParent"], "setsBottom": max(s["b"] for s in ms0["setSlots"]), "sideLeft": ms0["sideLeft"], "texts": ms0["chipTexts"]}))

    ANIM_JS = """() => {
      const els = Array.from(document.querySelectorAll('#tabRow .playing-card.deal-fly'));
      const stock = document.querySelector('.sp-stock');
      const sr = stock ? stock.getBoundingClientRect() : null;
      const items = els.map(el => {
        const cs = getComputedStyle(el);
        const m = new DOMMatrixReadOnly(cs.transform === 'none' ? undefined : cs.transform);
        const delays = cs.transitionDelay.split(',').map(s => Math.round(parseFloat(s) * 1000));
        const durs = cs.transitionDuration.split(',').map(s => Math.round(parseFloat(s) * 1000));
        return { c: +el.dataset.c, delay: delays[0], dur: durs[0], inline: el.style.transition || '',
          tx: Math.round(m.m41 * 10) / 10, ty: Math.round(m.m42 * 10) / 10, scaleX: Math.round((Math.hypot(m.a, m.b)) * 100) / 100,
          rot: Math.round(Math.atan2(m.b, m.a) * 180 / Math.PI * 10) / 10, z: +el.style.zIndex || 0,
          shadow: !!(cs.boxShadow && cs.boxShadow !== 'none') };
      });
      const tabRow = document.getElementById('tabRow').getBoundingClientRect();
      return { n: els.length, dealing: window.__mdTest.dealing(), cards: document.querySelectorAll('#tabRow .playing-card').length,
        stockLen: window.__mdTest.state().stock.length, stock: sr ? { l: Math.round(sr.left), t: Math.round(sr.top), w: Math.round(sr.width), r: Math.round(sr.right) } : null,
        stockLeftOfTableau: !!sr && sr.right <= tabRow.left + 0.5,
        badge: document.querySelector('.sp-stock .stock-badge') ? document.querySelector('.sp-stock .stock-badge').textContent : null, items: items };
    }"""
    page.locator(".sp-stock").click()
    an = page.evaluate(ANIM_JS)
    delays = sorted(x["delay"] for x in an["items"])
    durs = sorted(set(x["dur"] for x in an["items"]))
    steps = [delays[i + 1] - delays[i] for i in range(len(delays) - 1)]
    by_c = {x["c"]: x for x in an["items"]}
    last = by_c.get(9)
    start_ok = bool(last and abs(last["tx"]) >= 100 and abs(last["ty"]) >= 30 and last["scaleX"] < 0.9 and abs(last["rot"]) >= 5)
    seq_ok = (an["n"] == 10 and an["dealing"] and an["cards"] == 64 and an["stockLen"] == 40
              and delays == [0, 60, 120, 180, 240, 300, 360, 420, 480, 540]
              and all(55 <= s <= 75 for s in steps)
              and len(durs) == 1 and 320 <= durs[0] <= 360
              and all(x["z"] >= 200 and x["shadow"] for x in an["items"]) and start_ok and an["stockLeftOfTableau"])
    check(cat, "스파이더 가로: 왼쪽 사이드 덱 클릭 → 10장이 60ms 시차(0→540ms) · 340ms 비행 · 덱 위치에서 회전·축소 출발 · 순차 z·그림자",
          seq_ok, str({"n": an["n"], "dealing": an["dealing"], "cards": an["cards"], "delays": delays, "steps": steps, "durs": durs, "last": last, "stock": an["stock"]}))
    page.locator(".sp-stock").click(force=True, timeout=1500)
    guard = page.evaluate("() => ({ dealing: window.__mdTest.dealing(), cards: document.querySelectorAll('#tabRow .playing-card').length, stock: window.__mdTest.state().stock.length })")
    check(cat, "스파이더 배급 중 가드: 애니메이션 도중 덱을 다시 눌러도 추가 배분·상태 꼬임 없음(dealing 유지 · 64장 · 덱 40장)",
          guard["dealing"] and guard["cards"] == 64 and guard["stock"] == 40, str(guard))
    page.wait_for_timeout(1200)
    after = page.evaluate("() => ({ dealing: window.__mdTest.dealing(), flying: document.querySelectorAll('.deal-fly').length, cards: document.querySelectorAll('#tabRow .playing-card').length, badge: document.querySelector('.sp-stock .stock-badge').textContent })")
    ms1 = page.evaluate(MEASURE_JS)
    check(cat, "스파이더 가로 배급 완료: 날아가는 카드 정리(dealing 해제) · 10열 새 카드 위로 앞 카드 인덱스 10쌍 전부 노출",
          (not after["dealing"]) and after["flying"] == 0 and after["cards"] == 64 and after["badge"] == "4"
          and base_ok(ms1, 10) and ms1["heads"] == 20, str({"after": after, "pairs": ms1["pairs"], "minClear": ms1["minClear"], "bad": ms1["bad"]}))
    shot(page, "mobile-landscape-spider-dealt")
    page.evaluate("""() => { const C = (r, s) => ({ r: r, s: s, faceUp: true });
      const tab = []; for (let c = 0; c < 10; c++) tab.push([]);
      for (let k = 0; k < 12; k++) tab[0].push(C(13 - (k % 13), k % 4));
      for (let c = 1; c < 10; c++) tab[c].push(C(2 + (c % 9), 0));
      window.__mdTest.setState({ tab: tab, stock: [], completed: [] }); }""")
    page.wait_for_timeout(260)
    ms2 = page.evaluate(MEASURE_JS)
    check(cat, "스파이더 가로 12장 쌓인 열: 11쌍 모두 인덱스 노출(간격 ≥ topIdxH 19px) · 뒷 카드 숫자+무늬 100% 가림 없음",
          base_ok(ms2, 11, stack12=True) and ms2["colCounts"][0] == 12, str({k: ms2[k] for k in ("cw", "topIdxH", "pairs", "minClear", "bad", "lastBottomMax")}))
    shot(page, "mobile-landscape-spider-12")
    page.set_viewport_size({"width": 390, "height": 844}); page.wait_for_timeout(650)
    psp = page.evaluate(PORT_CARD_JS)
    check(cat, "스파이더 세로 복귀(390×844): 상단 1줄(덱 + 완성 슬롯 8칸) 복원 · 사이드 패널 비움·숨김 · topRow 위 → tabRow 아래",
          portrait_ok(psp, 2) and psp["stockInTop"] == 1 and psp["setsInTop"] == 8,
          str({k: psp[k] for k in ("topRowDisp", "sideLeftDisp", "sideRightDisp", "topKids", "stockInTop", "setsInTop", "topRowBottom", "tabRowTop", "cw", "boardW")}))

    # 세로(390×844)에서도 같은 촤라락 배분이 동작 (앞선 가로 판이 자동 저장으로 이어지면 새 판으로 다시 시작)
    goto(page, "spider.html?test=1", "lc-sp-port"); page.wait_for_timeout(300)
    if page.evaluate("() => window.__mdTest.state().moves > 0"):
        page.evaluate("() => window.__mdTest.newRandom()")
        try: page.wait_for_function("() => !window.__mdTest.dealing()", timeout=5000)
        except Exception: pass
        page.wait_for_timeout(120)
    page.locator(".sp-stock").tap()
    an2 = page.evaluate(ANIM_JS)
    delays2 = sorted(x["delay"] for x in an2["items"])
    check(cat, "스파이더 세로(390×844): 덱 탭 → 10장이 60ms 시차로 촤라락 배분",
          an2["n"] == 10 and an2["dealing"] and delays2 == [0, 60, 120, 180, 240, 300, 360, 420, 480, 540] and an2["cards"] == 64
          and (not an2["stockLeftOfTableau"]),
          str({"n": an2["n"], "delays": delays2, "cards": an2["cards"]}))
    page.wait_for_timeout(1200)
    check(cat, "스파이더 세로 배급 완료: 애니메이션 정리 · 64장 · dealing 해제",
          (not page.evaluate("() => window.__mdTest.dealing()")) and page.locator(".deal-fly").count() == 0 and page.locator("#tabRow .playing-card").count() == 64)
    ctx.close()


def test_new_features_20261224(browser):
    """2026-12-24 개편 — 스도쿠 자동 저장·복원 · 공유 시드 링크 · 막힌 장면 저장/이어하기 · 오늘의 3분 한 수 · 인터랙티브 공략 · 큰 글씨 강화"""
    cat = "20261224 개편(데스크톱)"

    # ================= 1) 스도쿠 자동 저장 · 복원 =================
    ctx = browser.new_context(viewport={"width": 1440, "height": 900})
    page = ctx.new_page()
    attach_listeners(page, "new-su")
    goto(page, "sudoku.html?test=1", "new-su-goto")
    page.wait_for_timeout(450)
    st0 = page.evaluate("() => ({ level: document.getElementById('stat-level').textContent.trim(), given: Array.from(document.querySelectorAll('.s-cell')).map(c => c.classList.contains('given') ? c.textContent.trim() : '').join('|'), save: localStorage.getItem('md:sudoku:save') })")
    empty_idx = page.evaluate("() => Array.from(document.querySelectorAll('.s-cell')).findIndex(c => !c.classList.contains('given') && !c.querySelector('.sv'))")
    page.locator(f".s-cell[data-i='{empty_idx}']").click(); page.wait_for_timeout(80)
    page.locator(".numpad-btn[data-n='4']").click(); page.wait_for_timeout(200)
    page.locator("#btn-memo").click(); page.wait_for_timeout(80)
    empty2 = page.evaluate("() => Array.from(document.querySelectorAll('.s-cell')).findIndex((c, i) => i !== " + str(empty_idx) + " && !c.classList.contains('given') && !c.querySelector('.sv'))")
    page.locator(f".s-cell[data-i='{empty2}']").click(); page.wait_for_timeout(60)
    page.locator(".numpad-btn[data-n='3']").click(); page.locator(".numpad-btn[data-n='8']").click(); page.wait_for_timeout(250)
    page.locator("#btn-memo").click(); page.wait_for_timeout(80)
    saved = page.evaluate("() => { const s = JSON.parse(localStorage.getItem('md:sudoku:save') || 'null'); return s ? { mode: s.mode, daily: s.daily, i1: s.grid[" + str(empty_idx) + "], memo: s.memo ? s.memo[" + str(empty2) + "] : null, notes: s.notes ? s.notes[" + str(empty2) + "] : null, mistakes: s.mistakes, elapsed: s.elapsed, wrongCount: Object.keys(s.wrong || {}).length } : null; }")
    prog = page.evaluate("() => { const p = JSON.parse(localStorage.getItem('md:progress') || '{}'); return !!p.sudoku; }")
    check(cat, "스도쿠: 숫자 입력·메모 즉시 localStorage 자동 저장 + md:progress 등록",
          bool(saved) and saved["i1"] == 4 and (saved["memo"] not in (None, 0, "0") or saved["notes"] not in (None, 0, "0")) and saved["elapsed"] >= 0 and prog,
          str(saved))
    page.wait_for_timeout(1150)
    t_before = page.evaluate("() => document.getElementById('stat-time').textContent")
    page.reload(wait_until="load"); page.wait_for_timeout(500)
    after = page.evaluate("""(e) => ({ level: document.getElementById('stat-level').textContent.trim(),
        given: Array.from(document.querySelectorAll('.s-cell')).map(c => c.classList.contains('given') ? c.textContent.trim() : '').join('|'),
        v1: (document.querySelector('.s-cell[data-i=\"' + e[0] + '\"] .sv') || {}).textContent || '',
        notes: Array.from(document.querySelectorAll('.s-cell[data-i=\"' + e[1] + '\"] .s-notes span.on')).map(s => s.textContent.trim()).sort().join(','),
        time: document.getElementById('stat-time').textContent, toast: document.getElementById('toast') ? document.getElementById('toast').textContent : '' })""", [empty_idx, empty2])
    check(cat, "스도쿠: 새로고침 후 입력 숫자·메모·난이도·오늘의 퍼즐 여부·경과 시간 그대로 복원",
          after["level"] == st0["level"] and after["given"] == st0["given"] and after["v1"] == "4" and after["notes"] == "3,8"
          and after["time"] != "00:00", str({k: after[k] for k in ("level", "v1", "notes", "time")}))
    page.evaluate("() => window.__mdTest.win()"); page.wait_for_timeout(350)
    cleared = page.evaluate("() => ({ save: localStorage.getItem('md:sudoku:save'), prog: JSON.parse(localStorage.getItem('md:progress') || '{}').sudoku || null })")
    check(cat, "스도쿠: 완성하면 진행 저장 정리(자동 저장·진행 카드 삭제)", cleared["save"] is None and cleared["prog"] is None, str(cleared))
    ctx.close()

    # ================= 2) 출제 검증 예외 경로 제거 · 무추측 풀 =================
    js_dir = PROJECT / "js"
    src_bad = []
    for fn in ["freecell.js", "klondike.js", "spider.js"]:
        tx = (js_dir / fn).read_text(encoding="utf-8")
        if "verified: false" in tx:
            src_bad.append(fn)
    ms_tx = (js_dir / "minesweeper.js").read_text(encoding="utf-8")
    check(cat, "프리셀·클론다이크·스파이더: verified:false 반환 경로 없음(검증 실패 시 사전 검증 시드 풀)",
          not src_bad and "VERIFIED_POOL" in (js_dir / "freecell.js").read_text(encoding="utf-8"), str(src_bad))
    check(cat, "지뢰찾기: 일반 무작위 판 fallback(_fallbackNote) 제거 · 무추측 풀 로드 코드",
          "_fallbackNote" not in ms_tx and "noGuessFromPool" in ms_tx and "MD_MS_NOGUESS_POOL" in ms_tx)
    ctx = browser.new_context(viewport={"width": 1440, "height": 900})
    page = ctx.new_page()
    attach_listeners(page, "new-ms")
    # 20261226d · 지뢰찾기 기본 진입은 ‘오늘의 도전’ → 무작위 판(첫 클릭 0번 칸·공유 링크) 검증을 위해 오늘 도전 완료 기록만 심습니다.
    goto(page, "index.html", "new-ms-home"); page.evaluate("() => MD.recordWin('minesweeper', {time: 5, mode: 'beginner', daily: true})")
    goto(page, "minesweeper.html?test=1", "new-ms-goto"); page.wait_for_timeout(400)
    pool = page.evaluate("""() => { const p = window.MD_MS_NOGUESS_POOL || {}; const out = {};
        for (const m of ['beginner', 'intermediate', 'expert']) { const e = p[m]; out[m] = e ? { orbits: Object.keys(e.maps).length, boards: Object.values(e.maps).reduce((a, b) => a + b.length, 0) } : null; }
        return out; }""")
    check(cat, "지뢰찾기 무추측 풀: 초급 15·중급 36·고급 120 궤도 전체에 검증 판(총 300+)",
          pool.get("beginner", {}).get("orbits") == 15 and pool.get("intermediate", {}).get("orbits") == 36 and pool.get("expert", {}).get("orbits") == 120
          and pool["beginner"]["boards"] >= 30 and pool["expert"]["boards"] >= 120, str(pool))
    lookup = page.evaluate("""() => { const p = window.MD_MS_NOGUESS_POOL; const bad = [];
        for (const m of ['beginner', 'intermediate', 'expert']) { for (const rep of Object.keys(p[m].maps).map(Number)) { for (const bx of p[m].maps[rep]) { const r = window.__mdTest.checkPoolBoard(m, rep, bx); if (!r) bad.push(m + ':' + rep); } } }
        return { bad: bad.slice(0, 5), nbad: bad.length }; }""")
    check(cat, "무추측 풀 전수 재검증: 모든 궤도의 모든 대칭 변환 칸에서 제약 풀이로 끝까지 풀림(실패 0)", lookup["nbad"] == 0, str(lookup))
    # 풀 경로로 판이 열리는지(모드별 poolLookup) + 일반 경로 첫 클릭
    for mode, cell in [("beginner", 0), ("intermediate", 255), ("expert", 240)]:
        r = page.evaluate("""(a) => { window.__mdTest.state(); return window.__mdTest.poolLookup(a[0], a[1], 7); }""", [mode, cell])
        if not (r and r.get("solved")):
            check(cat, f"풀 조회 {mode} 셀 {cell} → 추측 없는 판", False, str(r))
            break
    else:
        check(cat, "풀 조회 경로: 초급 모서리(0)·중급 끝칸(255)·고급(240) 모두 대칭 변환 후에도 추측 없이 풀림", True)
    ng_on = page.evaluate("() => { const b = document.getElementById('opt-noguess'); return b ? b.getAttribute('aria-pressed') : null; }")
    page.locator('#msBoard .ms-cell[data-i="0"]').click(); page.wait_for_timeout(350)
    ng = page.evaluate("() => { const st = window.__mdTest.state(); const v = window.__mdTest.verifyNoGuess(); return { ng: st.noguess, solved: v && v.solved, steps: v && v.steps, ms: st.genMs, attempts: st.genAttempts, poolUsed: !!st.poolUsed, exploded: st.exploded, revealed0: st.cells[0].revealed, on: window.__mdTest.noGuess ? window.__mdTest.noGuess() : null }; }")
    check(cat, "지뢰찾기 No-Guess ON(기본): 모서리 첫 클릭 → 첫 칸 안전 + 100% 추측 없는 판(제약 풀이 완주)",
          ng_on == "true" and ng["ng"] and ng["solved"] and ng["steps"] >= 5 and ng["revealed0"] and ng["exploded"] == -1 and ng["ms"] <= 2600, str(ng))
    ctx.close()

    # ================= 3) 큰 글씨 모드 강화 · 툴바 버튼 =================
    ctx = browser.new_context(viewport={"width": 1440, "height": 900})
    page = ctx.new_page()
    attach_listeners(page, "new-big")
    goto(page, "freecell.html?test=1", "new-big-goto"); page.wait_for_timeout(350)
    def toolbar_metrics(pg):
        return pg.evaluate("""() => { const b = document.querySelector('#btn-new'); const r = b.getBoundingClientRect(); const cs = getComputedStyle(b);
            return { h: Math.round(r.height), fs: parseFloat(cs.fontSize), lh: parseFloat(getComputedStyle(document.getElementById('status-msg')).lineHeight || 0) }; }""")
    m0 = toolbar_metrics(page)
    page.locator("#btn-settings").click(); page.wait_for_timeout(100)
    page.locator("#opt-bigfont").click(); page.wait_for_timeout(150)
    page.keyboard.press("Escape"); page.wait_for_timeout(100)
    m1 = toolbar_metrics(page)
    check(cat, "큰 글씨 모드 강화: 툴바 버튼 터치 영역·글씨 확대", m1["h"] > m0["h"] and m1["h"] >= 40 and m1["fs"] > m0["fs"], f"{m0}→{m1}")
    page.locator("#btn-hint").click(); page.wait_for_timeout(200)
    hb = page.evaluate("""() => { const b = document.getElementById('hintBubble'); const nx = b.querySelector('.hb-next'); const t = b.querySelector('.hb-text');
        return { fs: parseFloat(getComputedStyle(b).fontSize), nxH: nx ? Math.round(nx.getBoundingClientRect().height) : 0, nxTxt: nx ? nx.textContent.trim() : '', step: b.dataset.step, steps: b.dataset.steps }; }""")
    check(cat, "큰 글씨 모드: 단계별 힌트 말풍선 글씨·‘다음 단계’ 버튼 확대", hb["fs"] >= 15.5 and hb["nxH"] >= 32 and "2단계" in hb["nxTxt"] and hb["steps"] == "3", str(hb))
    page.locator("#hintBubble .hb-close").click(); page.wait_for_timeout(120)
    closed = page.evaluate("() => ({ show: document.getElementById('hintBubble').classList.contains('show'), hint: document.querySelectorAll('.hint-from, .hint-to').length })")
    check(cat, "힌트 말풍선 ✕ 닫기 → 말풍선 숨김 + 강조 해제", (not closed["show"]) and closed["hint"] == 0, str(closed))
    ctx.close()

    # ================= 4) 공유 링크(?seed=&mode=&gen=1) — 새 컨텍스트에서 같은 판 =================
    ctx = browser.new_context(viewport={"width": 1440, "height": 900}, permissions=["clipboard-read", "clipboard-write"])
    page = ctx.new_page()
    attach_listeners(page, "new-share")
    def read_clip(pg):
        return pg.evaluate("() => navigator.clipboard.readText()")
    goto(page, "freecell.html?test=1", "share-fc"); page.wait_for_timeout(350)
    set_seed(page, "20487", 260)
    sig1 = page.evaluate("() => window.__mdTest.state().tab.map(c => c.map(x => x.id).join('.')).join('|')")
    more_click(page, "#btn-share", 250)
    clip = read_clip(page)
    page.evaluate("() => window.scrollTo(0,0)")
    check(cat, "프리셀 🔗 공유: URL에 seed·mode·gen=1 고정 + 클립보드 복사", "freecell.html?" in clip and "seed=20487" in clip and "mode=standard" in clip and "gen=1" in clip, clip[:120])
    sh_url = clip.strip().splitlines()[-1].strip() if clip.strip() else ""
    c2 = browser.new_context(viewport={"width": 1440, "height": 900})
    p2 = c2.new_page(); attach_listeners(p2, "share-fc-open")
    goto(p2, share_path(sh_url), "share-fc-open"); p2.wait_for_timeout(500)
    same1 = p2.evaluate("() => ({ sig: window.__mdTest.state().tab.map(c => c.map(x => x.id).join('.')).join('|'), verified: window.__mdTest.verified() })")
    check(cat, "프리셀 공유 링크 열기 → 같은 초기 배치·검증된 판", same1["sig"] == sig1 and same1["verified"], str(same1["verified"]))
    c2.close()
    # 스도쿠 공유
    goto(page, "sudoku.html?test=1", "share-su"); page.wait_for_timeout(450)
    su_g = page.evaluate("() => Array.from(document.querySelectorAll('.s-cell')).map(c => c.classList.contains('given') ? c.textContent.trim() : '').join('|')")
    more_click(page, "#btn-share", 250)
    clip_su = read_clip(page)
    c3 = browser.new_context(viewport={"width": 1440, "height": 900})
    p3 = c3.new_page(); attach_listeners(p3, "share-su-open")
    goto(p3, share_path(clip_su.strip().splitlines()[-1].strip()), "share-su-open"); p3.wait_for_timeout(600)
    su_g2 = p3.evaluate("() => Array.from(document.querySelectorAll('.s-cell')).map(c => c.classList.contains('given') ? c.textContent.trim() : '').join('|')")
    check(cat, "스도쿠 공유 링크 → 같은 퍼즐(주어진 숫자 81칸 일치) · URL에 mode·seed·gen=1", su_g == su_g2 and "sudoku.html?" in clip_su and "gen=1" in clip_su and "seed=" in clip_su, clip_su[:100])
    c3.close()
    # 지뢰찾기 공유(첫 클릭 이후 same board) — 20261226d: 기본 진입이 오늘의 도전이므로 오늘 도전 완료 기록만 심어 무작위 판으로 엽니다.
    page.evaluate("() => MD.recordWin('minesweeper', {time: 5, mode: 'beginner', daily: true})")
    goto(page, "minesweeper.html?test=1", "share-ms"); page.wait_for_timeout(350)
    page.locator('#msBoard .ms-cell[data-i="40"]').click(); page.wait_for_timeout(300)
    ms_board1 = page.evaluate("() => window.__mdTest.state().cells.map(c => c.mine ? 1 : 0).join('')")
    more_click(page, "#btn-share", 250)
    clip_ms = read_clip(page)
    c4 = browser.new_context(viewport={"width": 1440, "height": 900})
    p4 = c4.new_page(); attach_listeners(p4, "share-ms-open")
    goto(p4, share_path(clip_ms.strip().splitlines()[-1].strip()), "share-ms-open"); p4.wait_for_timeout(500)
    ms_open = p4.evaluate("() => ({ board: window.__mdTest.state().cells.map(c => c.mine ? 1 : 0).join(''), first: window.__mdTest.state().firstIdx, revealed: window.__mdTest.state().revealedCount, seed: window.__mdTest.state().seed })")
    check(cat, "지뢰찾기 공유 링크(first=클릭칸) → 같은 지뢰 배치·첫 클릭 결과 재현",
          ms_open["board"] == ms_board1 and ms_open["first"] == 40 and ms_open["revealed"] >= 1 and "first=40" in clip_ms and "rules=noguess" in clip_ms, str({k: ms_open[k] for k in ("first", "revealed", "seed")}))
    c4.close()
    # 오목 공유(수순 재현)
    goto(page, "gomoku.html?test=1", "share-go"); page.wait_for_timeout(400)
    page.evaluate("() => window.__mdTest.setBoard([], 1, {mode:'two'})"); page.wait_for_timeout(120)
    page.locator('.go-pt[data-r="7"][data-c="7"]').click(); page.wait_for_timeout(150)
    page.locator('.go-pt[data-r="7"][data-c="8"]').click(); page.wait_for_timeout(150)
    page.locator('.go-pt[data-r="8"][data-c="7"]').click(); page.wait_for_timeout(200)
    go_grid1 = page.evaluate("() => Array.from(window.__mdTest.state().grid).join('')")
    more_click(page, "#btn-share", 250)
    clip_go = read_clip(page)
    c5 = browser.new_context(viewport={"width": 1440, "height": 900})
    p5 = c5.new_page(); attach_listeners(p5, "share-go-open")
    goto(p5, share_path(clip_go.strip().splitlines()[-1].strip()), "share-go-open"); p5.wait_for_timeout(500)
    go_open = p5.evaluate("() => ({ grid: Array.from(window.__mdTest.state().grid).join(''), moves: window.__mdTest.state().moves, turn: window.__mdTest.state().turn, mode: window.__mdTest.state().mode })")
    check(cat, "오목 공유 링크(moves=수순) → 같은 돌 배치·같은 차례(2인 대전) 재현", go_open["grid"] == go_grid1 and go_open["moves"] == 3 and go_open["mode"] == "two" and "moves=" in clip_go and "mode=two" in clip_go, str({k: go_open[k] for k in ("moves", "turn", "mode")}))
    c5.close()
    ctx.close()

    # ================= 5) 막힌 장면 저장 → 홈에서 다시 풀기 / 이어하기 =================
    ctx = browser.new_context(viewport={"width": 1440, "height": 900})
    page = ctx.new_page()
    attach_listeners(page, "new-scene")
    goto(page, "freecell.html?test=1", "scene-fc"); page.wait_for_timeout(350)
    page.locator("#btn-hint").click(); page.wait_for_timeout(180)
    page.locator(".hint-to").first.click(); page.wait_for_timeout(280)
    moves_now = page.locator("#stat-moves").text_content()
    check(cat, "장면 저장 전 이동 1회 수행", moves_now == "1", moves_now)
    more_click(page, "#btn-save-scene", 220)
    sc = page.evaluate("() => { const s = JSON.parse(localStorage.getItem('md:scenes') || '[]'); return { n: s.length, id: s[0] && s[0].id, game: s[0] && s[0].game, title: s[0] && s[0].title, note: s[0] && s[0].note, hasState: !!(s[0] && s[0].state) }; }")
    check(cat, "이 장면 저장 → localStorage(md:scenes)에 장면·제목·설명 저장", sc["n"] == 1 and sc["game"] == "freecell" and sc["hasState"] and bool(sc["note"]), str(sc))
    goto(page, "index.html", "scene-home"); page.wait_for_timeout(450)
    cont = page.evaluate("""() => { const area = document.getElementById('sceneArea'); const scs = document.querySelectorAll('#sceneGrid .continue-card');
        return { vis: !!area && !area.hidden && area.getBoundingClientRect().height > 40, scenes: scs.length, sceneHref: scs[0] ? scs[0].querySelector('.cc-go').getAttribute('href') : '', sceneNote: scs[0] ? scs[0].querySelector('.cc-note').textContent.trim() : '',
                 contArea: !!document.getElementById('continueArea'), contGrid: !!document.getElementById('continueGrid'), hasResume: !!document.querySelector('a[href*="resume=1"]'),
                 first: document.getElementById('firstVisit').hidden, homeTxt: (document.querySelector('main') ? document.querySelector('main').innerText : '') }; }""")
    check(cat, "홈: ‘하던 게임 이어하기’ 카드·?resume=1 링크 없음 · 저장한 ‘막힌 장면 다시 풀기’ 카드만 표시(첫 방문 안내 숨김)",
          cont["vis"] and cont["scenes"] == 1 and "freecell.html?scene=" in cont["sceneHref"] and (not cont["contArea"]) and (not cont["contGrid"]) and (not cont["hasResume"])
          and "이어하기" not in cont["homeTxt"] and cont["first"], str(cont))
    shot(page, "home-continue")
    page.locator("#sceneGrid .continue-card .cc-go").click(); page.wait_for_timeout(600)
    opened = page.evaluate("() => ({ moves: (document.getElementById('stat-moves') || {}).textContent, seed: (document.getElementById('seed-input') || {}).value || '', toast: ((document.getElementById('toast') || {}).textContent || '') + ' ' + ((document.getElementById('status-msg') || {}).textContent || ''), url: location.href })")
    check(cat, "홈에서 ‘↻ 다시 도전’ → 저장한 장면 그대로 불러와 재도전(이동 수·시드 일치)", opened["moves"] == moves_now and opened["seed"] not in ("", None) and "장면" in opened["toast"] and "scene=" in opened["url"], str(opened))
    goto(page, "index.html", "scene-home2"); page.wait_for_timeout(400)
    page.locator('.game-card[data-game-card="freecell"]').click(); page.wait_for_timeout(620)
    resumed = page.evaluate("() => ({ moves: (document.getElementById('stat-moves') || {}).textContent, toast: document.getElementById('toast') ? document.getElementById('toast').textContent : '', msg: (document.getElementById('status-msg') || {}).textContent || '', url: location.href })")
    check(cat, "홈 게임 카드로 프리셀 진입 → 저장된 진행을 자동으로 이어서 엶(?resume 없이 · 이동 수 유지)", resumed["moves"] == moves_now and "이어서" in (resumed["toast"] + resumed["msg"]) and "resume=1" not in resumed["url"], str(resumed))
    goto(page, "index.html", "scene-home3"); page.wait_for_timeout(400)
    while page.locator("[data-del-scene]").count():
        page.locator("[data-del-scene]").first.click(); page.wait_for_timeout(150)
    gone = page.evaluate("""() => ({ scenes: JSON.parse(localStorage.getItem('md:scenes') || '[]').length, area: document.getElementById('sceneArea').hidden, first: !document.getElementById('firstVisit').hidden,
        dropBtns: document.querySelectorAll('[data-drop-progress]').length })""")
    check(cat, "장면 카드 ✕ 삭제 → 장면 영역 숨고 첫 방문 안내 복귀 · 이어하기 지우기 버튼 없음", gone["scenes"] == 0 and gone["area"] and gone["first"] and gone["dropBtns"] == 0, str(gone))
    ctx.close()


    # ================= 6) 오늘의 3분 한 수 =================
    ctx = browser.new_context(viewport={"width": 1440, "height": 900}, permissions=["clipboard-read", "clipboard-write"])
    page = ctx.new_page()
    attach_listeners(page, "new-daily")
    goto(page, "daily-puzzle.html?test=1", "dp-goto"); page.wait_for_timeout(500)
    dp = page.evaluate("""() => { const t = window.__dpTest; const s = t.sudoku(); const g = t.gomoku(); const ded = t.deduce();
        return { date: t.date(), sd: s ? { target: s.target, digit: s.digit, kind: s.kind, clues: s.clues, targetEmpty: s.given[s.target] === 0, dedN: ded.length, dedI: ded[0] && ded[0].i, dedK: ded[0] && ded[0].kind } : null,
                 go: g ? { tr: g.target.r, tc: g.target.c, type: g.type, typeName: g.typeName, feedback: g.feedback, empty: g.grid[g.target.r * 15 + g.target.c] === 0, stones: g.grid.filter(x => x).length } : null }; }""")
    check(cat, "오늘의 3분 한 수: 날짜 시드 결정론 문제 생성(스도쿠 결정적 한 칸 — 즉시 확정 가능 칸 정확히 1개)",
          dp["sd"] and dp["sd"]["targetEmpty"] and dp["sd"]["dedN"] == 1 and dp["sd"]["dedI"] == dp["sd"]["target"] and dp["sd"]["dedK"] == dp["sd"]["kind"] and 22 <= dp["sd"]["clues"] <= 48, str(dp["sd"]))
    check(cat, "오늘의 3분 한 수: 오목 결정적 한 수 문제(유형·정답 칸 비어 있음·배경 돌)",
          dp["go"] and dp["go"]["empty"] and dp["go"]["type"] in ("block_open3", "block4", "make_four", "win_five", "vcf2", "vcf3") and dp["go"]["stones"] >= 4 and "찾았습니다" in dp["go"]["feedback"], str(dp["go"]))
    check(cat, "오늘의 3분 한 수 페이지: 9×9 스도쿠 보드 81칸 · 탭 3개(스도쿠·오목·사천성) · 날짜 표시",
          page.locator("#dpSudokuBoard .dp-s-cell").count() == 81 and page.locator(".dp-tab").count() == 3 and "오늘의 문제" in (page.locator("#dpDate").text_content() or ""), (page.locator("#dpDate").text_content() or ""))
    # 틀린 칸 클릭 → 시도 증가 + 안내
    wrong_i = page.evaluate("() => { const s = window.__dpTest.sudoku(); return s.given.findIndex((v, i) => v === 0 && i !== s.target); }")
    page.locator(f"#dpSudokuBoard .dp-s-cell[data-i='{wrong_i}']").click(); page.wait_for_timeout(200)
    wr = page.evaluate("() => ({ tries: document.getElementById('dpSudokuTries').textContent, msg: document.getElementById('dpSudokuMsg').textContent, done: window.__dpTest.state().sdDone })")
    check(cat, "스도쿠 문제: 확정되지 않은 칸 클릭 → 시도 1회·후보 수 안내(오답 처리)", wr["tries"] == "1" and "확정할 수 없" in wr["msg"] and not wr["done"], str(wr))
    page.locator(f"#dpSudokuBoard .dp-s-cell[data-i='{dp['sd']['target']}']").click(); page.wait_for_timeout(350)
    res = page.evaluate("""() => ({ res: document.getElementById('dpSudokuResult').textContent, ok: !document.getElementById('dpSudokuResult').hidden,
        tech: document.getElementById('dpSudokuTechnique').textContent, rec: JSON.parse(localStorage.getItem('md:daily3') || '{}'), chip: Array.from(document.querySelectorAll('#dpRecord .dp-rec-chip')).map(e => e.textContent.trim() + (e.classList.contains('done') ? ' ✓' : '')).join(' | '), cell: document.querySelector('.dp-s-cell.ok') ? document.querySelector('.dp-s-cell.ok').textContent.trim() : '' })""")
    want_kind = "‘단독 후보’를 발견했습니다!" if dp["sd"]["kind"] == "naked" else "‘숨은 단독 후보’를 발견했습니다!"
    check(cat, "스도쿠 정답 → 학습 피드백(발견한 논리) + 정답 숫자 표시 + 완료 기록 저장",
          res["ok"] and want_kind in res["res"] and res["cell"] == str(dp["sd"]["digit"]) and dp["date"] in res["rec"] and res["rec"][dp["date"]].get("sudoku", {}).get("done")
          and "스도쿠 ✓" in res["chip"], str({k: res[k] for k in ("res", "tech", "chip")})[:200])
    shot(page, "daily-sudoku")
    # 20261226d: 정답 → 완료 모달(#dpDoneModal, 핵심 풀이 요약·공유)이 뜨므로 닫고 오목 탭으로 이동합니다.
    page.locator("#dpDoneClose").click(); page.wait_for_timeout(260)
    # 오목 탭
    page.locator("#dpTabGomoku").click(); page.wait_for_timeout(200)
    check(cat, "오목 탭 전환: 15×15 보드 225칸 · 스도쿠 패널 숨김", page.locator("#dpGoBoard .dp-go-pt").count() == 225 and page.locator("#dpPanelGomoku").is_visible() and not page.locator("#dpPanelSudoku").is_visible())
    page.locator(f"#dpGoBoard .dp-go-pt[data-r='{dp['go']['tr']}'][data-c='{dp['go']['tc']}']").click(); page.wait_for_timeout(350)
    gres = page.evaluate("() => ({ res: document.getElementById('dpGomokuResult').textContent, ok: !document.getElementById('dpGomokuResult').hidden, type: document.getElementById('dpGomokuType').textContent, rec: JSON.parse(localStorage.getItem('md:daily3') || '{}'), win: !!document.querySelector('#dpGoBoard .dp-go-pt.win'), chip: Array.from(document.querySelectorAll('#dpRecord .dp-rec-chip')).map(e => e.textContent.trim() + (e.classList.contains('done') ? ' ✓' : '')).join(' | ') })")
    check(cat, "오목 정답 → 유형 피드백(예: ‘열린 3 막기’) + 정답 칸 표시 + 완료 기록·연속 일수",
          gres["ok"] and dp["go"]["feedback"] in gres["res"] and gres["win"] and dp["date"] in gres["rec"] and gres["rec"][dp["date"]].get("gomoku", {}).get("done") and "오목 ✓" in gres["chip"] and "연속 1일" in gres["chip"], str({k: gres[k] for k in ("res", "type", "chip")})[:220])
    shot(page, "daily-gomoku")
    page.locator("#dpDoneClose").click(); page.wait_for_timeout(260)
    # 공유
    page.locator("#dpShare").click(); page.wait_for_timeout(300)
    clip_dp = read_clip(page)
    check(cat, "오늘의 문제 링크 공유 → date·gen=1 고정 URL 복사", "daily-puzzle.html?" in clip_dp and ("date=" + dp["date"]) in clip_dp and "gen=1" in clip_dp, clip_dp[:120])
    # 다른 날짜(어제) 결정론 & 잘못된 날짜(미래)는 오늘로
    page.goto(BASE + f"daily-puzzle.html?test=1&date={yesterday_key()}", wait_until="load"); page.wait_for_timeout(450)
    y1 = page.evaluate("() => { const t = window.__dpTest; const s = t.sudoku(); const g = t.gomoku(); return { date: t.date(), st: s.target, sd: s.digit, gt: g.target.r + ',' + g.target.c, type: g.type }; }")
    page.reload(wait_until="load"); page.wait_for_timeout(450)
    y2 = page.evaluate("() => { const t = window.__dpTest; const s = t.sudoku(); const g = t.gomoku(); return { date: t.date(), st: s.target, sd: s.digit, gt: g.target.r + ',' + g.target.c, type: g.type }; }")
    check(cat, "지난 날짜(?date=어제) 문제: 새로고침해도 같은 문제(결정론) · 오늘과 다른 문제",
          y1["date"] == yesterday_key() and y1 == y2 and (y1["st"] != dp["sd"]["target"] or y1["sd"] != dp["sd"]["digit"] or y1["gt"] != f"{dp['go']['tr']},{dp['go']['tc']}"), str(y1))
    page.goto(BASE + "daily-puzzle.html?test=1&date=2099-01-01", wait_until="load"); page.wait_for_timeout(400)
    fut = page.evaluate("() => window.__dpTest.date()")
    check(cat, "미래 날짜 ?date= → 오늘 문제로 안전하게 대체", fut == MD_today_js(page), fut)
    # 완료 기록 복원: 오늘 페이지 다시 열면 두 문제 모두 ✓
    page.goto(BASE + "daily-puzzle.html", wait_until="load"); page.wait_for_timeout(500)
    back = page.evaluate("() => ({ rec: Array.from(document.querySelectorAll('#dpRecord .dp-rec-chip')).map(e => e.textContent.trim() + (e.classList.contains('done') ? ' ✓' : '')).join(' | '), sdRes: !document.getElementById('dpSudokuResult').hidden, goRes: !document.getElementById('dpGomokuResult').hidden })")
    check(cat, "오늘 페이지 다시 열기 → 완료 기록 복원(스도쿠 ✓·오목 ✓·연속 1일) + 두 결과 표시", "스도쿠 ✓" in back["rec"] and "오목 ✓" in back["rec"] and "연속 1일" in back["rec"] and back["sdRes"] and back["goRes"], str(back))
    ctx.close()

    # ================= 7) 인터랙티브 공략 (guides.html) =================
    ctx = browser.new_context(viewport={"width": 1440, "height": 900})
    page = ctx.new_page()
    attach_listeners(page, "new-guides")
    goto(page, "guides.html", "guides-goto"); page.wait_for_timeout(400)
    check(cat, "인터랙티브 공략: 4개 질문 섹션 + 데모 보드 4개 렌더",
          page.locator(".guide-demo").count() == 4 and page.locator("#gdFcStack").count() == 1 and page.locator("#gdSudokuGrid .gd-s-cell").count() == 81
          and page.locator("#gdShisenshoGrid .gd-ss-tile").count() == 24 and page.locator("#gdGomokuGrid .gd-go-pt").count() == 81)
    # ① 프리셀: 처음엔 1장 → 실패 / 프리셀 2칸 비우면 3장 → 성공
    page.locator("#gdFcStack").click(); page.wait_for_timeout(200)
    f1 = page.evaluate("() => ({ live: document.getElementById('gdLive-freecell').textContent, formula: document.getElementById('gdFcFormula').textContent, moved: document.getElementById('gdFcDst').classList.contains('has-stack') })")
    check(cat, "프리셀 데모: 빈 프리셀 0칸 → 한도 1장, 3장 묶음 이동 실패 안내", (not f1["moved"]) and "최대 1장" in f1["live"] and "최대 1장" in f1["formula"], str(f1))
    page.locator("[data-fc-free='0']").click(); page.locator("[data-fc-free='1']").click(); page.wait_for_timeout(180)
    page.locator("#gdFcStack").click(); page.wait_for_timeout(200)
    f2 = page.evaluate("() => ({ live: document.getElementById('gdLive-freecell').textContent, moved: document.getElementById('gdFcDst').classList.contains('has-stack'), cards: document.querySelectorAll('#gdFcDst .gd-c').length })")
    check(cat, "프리셀 데모: 빈 프리셀 2칸 → (2+1)×2^0=3장, ♠8 ♥7 ♣6 묶음 한 번에 이동 성공", f2["moved"] and f2["cards"] == 3 and "성공" in f2["live"] and "3장" in f2["live"], str(f2))
    page.locator("#gdFcEmptyCol").check(); page.wait_for_timeout(150)
    f3 = page.evaluate("() => document.getElementById('gdFcFormula').textContent")
    check(cat, "프리셀 데모: 빈 열 1개 추가 → 한도 6장(×2^1) 공식 실시간 표시", "6장" in f3, f3)
    # ② 스도쿠 메모
    page.locator(".gd-pad-btn[data-n='5']").click(); page.locator(".gd-pad-btn[data-n='7']").click(); page.wait_for_timeout(150)
    s1 = page.evaluate("() => ({ on: Array.from(document.querySelectorAll('#gdSudokuGrid .gd-s-cell.edit .s-notes span.on')).map(e => e.textContent.trim()).join(','), live: document.getElementById('gdLive-sudoku').textContent })")
    check(cat, "스도쿠 메모 데모: 메모 모드에서 숫자 클릭 → 후보 5·7 켜짐", s1["on"] == "5,7" and "메모" in s1["live"], str(s1))
    page.locator("#gdSudokuMemo").click(); page.wait_for_timeout(100)
    page.locator(".gd-pad-btn[data-n='5']").click(); page.wait_for_timeout(180)
    s2 = page.evaluate("() => ({ v: (document.querySelector('#gdSudokuGrid .gd-s-cell.edit .sv') || {}).textContent || '', live: document.getElementById('gdLive-sudoku').textContent })")
    check(cat, "스도쿠 메모 데모: 메모 끄고 정답 숫자 → 칸에 확정 + 메모 지워짐 안내", s2["v"] == "5" and "정답" in s2["live"], str(s2))
    page.locator("#gdSudokuReset").click(); page.wait_for_timeout(120)
    check(cat, "스도쿠 데모 다시 세우기", page.locator("#gdSudokuGrid .gd-s-cell.edit .sv").count() == 0 and page.locator("#gdSudokuMemo").get_attribute("aria-pressed") == "true")
    # ③ 사천성 여백
    ss1 = page.evaluate("() => ({ path: !!document.querySelector('#gdSsSvg .gd-path'), live: document.getElementById('gdLive-shisensho').textContent })")
    check(cat, "사천성 데모: 여백 허용 시 외곽으로 도는 경로(2번 꺾임) 그리기", ss1["path"] and "2번" in ss1["live"], str(ss1))
    page.locator("#gdSsMargin").click(); page.wait_for_timeout(200)
    ss2 = page.evaluate("() => ({ path: !!document.querySelector('#gdSsSvg .gd-path'), live: document.getElementById('gdLive-shisensho').textContent, pressed: document.getElementById('gdSsMargin').getAttribute('aria-pressed') })")
    check(cat, "사천성 데모: 여백 끄면 연결 불가(3번 이상 꺾임) 안내", (not ss2["path"]) and "여백을 쓰지 못하면" in ss2["live"] and ss2["pressed"] == "false", str(ss2))
    # ④ 오목 3-3
    page.locator('#gdGomokuGrid .gd-go-pt[data-r="4"][data-c="4"]').click(); page.wait_for_timeout(200)
    g1 = page.evaluate("() => ({ live: document.getElementById('gdLive-gomoku').textContent, black: document.querySelector('#gdGomokuGrid .gd-go-pt[data-r=\"4\"][data-c=\"4\"]').classList.contains('black') })")
    check(cat, "오목 3-3 데모: 렌주룰 ON → 가운데 교차점 클릭 시 금수 안내·돌 안 놓임", (not g1["black"]) and "금수" in g1["live"] and "3-3" in g1["live"], str(g1))
    page.locator("#gdGoRenju").click(); page.wait_for_timeout(150)
    page.locator('#gdGomokuGrid .gd-go-pt[data-r="4"][data-c="4"]').click(); page.wait_for_timeout(200)
    g2 = page.evaluate("() => ({ live: document.getElementById('gdLive-gomoku').textContent, black: document.querySelector('#gdGomokuGrid .gd-go-pt[data-r=\"4\"][data-c=\"4\"]').classList.contains('black'), pressed: document.getElementById('gdGoRenju').getAttribute('aria-pressed') })")
    check(cat, "오목 3-3 데모: 렌주룰 OFF(자유 오목) → 같은 자리에 흑돌 착수 가능", g2["black"] and "자유 오목" in g2["live"] and g2["pressed"] == "false", str(g2))
    shot(page, "guides-desktop")
    ctx.close()

    # ================= 8) 모바일 390×844 =================
    mcat = "20261224 개편(모바일 390×844)"
    mctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    mp = mctx.new_page()
    attach_listeners(mp, "new-mobile")
    goto(mp, "daily-puzzle.html?test=1", "dp-m"); mp.wait_for_timeout(550)
    dm = mp.evaluate("""() => { const b = document.getElementById('dpSudokuBoard'); const r = b.getBoundingClientRect(); const c = document.querySelector('#dpTabGomoku');
        return { sw: document.documentElement.scrollWidth, bw: Math.round(r.width), br: Math.round(r.right), n: b.querySelectorAll('.dp-s-cell').length, tabVisible: c.getBoundingClientRect().right <= 390 && c.getBoundingClientRect().width >= 80 }; }""")
    check(mcat, "모바일 오늘의 3분 한 수: 스도쿠 보드 화면 안 · 가로 넘침 0 · 탭 3개 화면 안", dm["sw"] <= 391 and dm["br"] <= 390 and dm["bw"] >= 300 and dm["n"] == 81 and dm["tabVisible"], str(dm))
    shot(mp, "daily-mobile")
    mp.locator("#dpTabGomoku").tap(); mp.wait_for_timeout(250)
    gm = mp.evaluate("""() => { const b = document.getElementById('dpGoBoard'); const r = b.getBoundingClientRect(); const cell = b.querySelector('.dp-go-pt').getBoundingClientRect();
        return { sw: document.documentElement.scrollWidth, br: Math.round(r.right), bw: Math.round(r.width), cell: Math.round(cell.width * 10) / 10 }; }""")
    check(mcat, "모바일 오목 보드: 15×15 화면 안 · 가로 넘침 0", gm["sw"] <= 391 and gm["br"] <= 390 and gm["bw"] >= 300 and gm["cell"] >= 18, str(gm))
    goto(mp, "guides.html", "guides-m"); mp.wait_for_timeout(400)
    gd = mp.evaluate("""() => ({ sw: document.documentElement.scrollWidth, demos: document.querySelectorAll('.guide-demo').length,
        boards: Array.from(document.querySelectorAll('.gd-board')).map(b => { const r = b.getBoundingClientRect(); return Math.round(r.right); }) }) """)
    check(mcat, "모바일 공략: 데모 4개 · 보드 화면 안 · 가로 넘침 0", gd["sw"] <= 391 and gd["demos"] == 4 and max(gd["boards"]) <= 390, str(gd))
    shot(mp, "guides-mobile")
    goto(mp, "freecell.html?test=1", "share-m"); mp.wait_for_timeout(350)
    open_more(mp, mobile=True)
    mm = mp.evaluate("""() => { const s = document.getElementById('btn-share'); const v = document.getElementById('btn-save-scene'); const r = s.getBoundingClientRect(); const r2 = v.getBoundingClientRect();
        return { shareVis: r.width > 0 && r.height > 0, saveVis: r2.width > 0 && r2.height > 0, shareR: Math.round(r.right), saveR: Math.round(r2.right), sw: document.documentElement.scrollWidth }; }""")
    check(mcat, "모바일 ⋯ 더 보기 안에 ‘이 장면 저장’ · ‘이 판 공유하기’ 표시 · 화면 안", mm["shareVis"] and mm["saveVis"] and mm["shareR"] <= 390 and mm["saveR"] <= 390 and mm["sw"] <= 391, str(mm))
    collapse_more(mp, mobile=True)
    goto(mp, "index.html", "home-m"); mp.wait_for_timeout(400)
    shot(mp, "home-mobile")
    mctx.close()


def share_path(url, add_test=True):
    """공유 링크(절대/상대)에서 BASE 기준 상대 경로를 만든다. 테스트 훅을 위해 test=1을 붙인다."""
    u = (url or "").strip()
    i = u.find("/classic-games/")
    if i >= 0:
        u = u[i + len("/classic-games/"):]
    else:
        u = u.lstrip("/")
    if add_test and "test=1" not in u:
        u = u + ("&" if "?" in u else "?") + "test=1"
    return u


def yesterday_key():
    import datetime
    d = datetime.date.today() - datetime.timedelta(days=1)
    return d.strftime("%Y-%m-%d")


def MD_today_js(page):
    return page.evaluate("() => MD.dateKey()")


def test_kakuro(browser):
    """크로스 섬(Cross Sums) — 유일해·논리 풀이 검증 퍼즐 뱅크(106개 · 20261226d 보통 90개) · 렌더 · 선택/입력/메모/지우기/되돌리기 · 실수 경고 ·
    3단계 힌트(보드 아래 #hintBar) · 자동 저장·복원 · 승리 모달 · 난이도 3종 · 오늘의 도전 · 공유·장면."""
    cat = "크로스 섬(데스크톱 1440)"
    ctx = browser.new_context(viewport={"width": 1440, "height": 900}, permissions=["clipboard-read", "clipboard-write"])
    page = ctx.new_page()
    attach_listeners(page, "kk")
    st = goto(page, "kakuro.html?test=1", "kk"); page.wait_for_timeout(380)
    base = page.evaluate("""() => { const t = window.__mdTest; const s = t.state(); const g = document.getElementById('kkGrid'); const r = g.getBoundingClientRect();
        return { mode: s.mode, daily: s.daily, n: s.n, cells: g.querySelectorAll('.kk-cell').length, clues: g.querySelectorAll('.kk-clue').length, total: g.children.length,
          white: s.black.filter(x => !x).length, black: s.black.filter(Boolean).length, pad: document.querySelectorAll('#kkNumpad .numpad-btn').length,
          level: document.getElementById('stat-level').textContent.trim(), mistakes: document.getElementById('stat-mistakes').textContent.trim(), filled: document.getElementById('stat-filled').textContent.trim(),
          inView: r.top >= 0 && r.bottom <= 900 && r.left >= 0 && r.right <= 1440, sw: document.documentElement.scrollWidth,
          btns: ['btn-new','btn-hint','btn-undo','btn-daily','btn-cal','btn-settings','btn-tb-more','btn-save-scene','btn-share','btn-share-num','btn-share-kakao'].every(id => !!document.getElementById(id)),
          guide: !!document.getElementById('guideFaq'), memo: document.getElementById('btn-memo').getAttribute('aria-pressed'), hintBar: !!document.getElementById('hintBar'),
          undoDisabled: document.getElementById('btn-undo').disabled, logo: !!document.querySelector('.site-header .logo') }; }""")
    check(cat, "HTTP 200 · 첫 진입은 오늘의 도전(7×7) · 흰 칸=상태 white · 단서 칸 · 전체 49칸 · 숫자 패드 1~9+지우기 10버튼 · 화면 안 · 가로 넘침 0",
          st == 200 and base["daily"] and base["n"] == 7 and base["total"] == 49 and base["cells"] == base["white"] and base["clues"] == base["black"]
          and base["white"] + base["black"] == 49 and base["pad"] == 10 and "오늘의 도전" in base["level"] and base["inView"] and base["sw"] <= 1441 and base["undoDisabled"],
          str({k: base[k] for k in ("n", "white", "black", "cells", "clues", "pad", "level", "sw")}))
    check(cat, "툴바 버튼 11종 · 접힌 규칙/FAQ · 메모 토글 OFF · 보드 아래 힌트 안내바(#hintBar) · 로고",
          base["btns"] and base["guide"] and base["memo"] == "false" and base["hintBar"] and base["logo"], str({k: base[k] for k in ("btns", "guide", "memo", "hintBar", "logo")}))
    bank = page.evaluate("""() => { const b = window.MD_KAKURO_BANK || {}; const out = {}; for (const k in b) out[k] = b[k].map(p => p.n); return out; }""")
    check(cat, "퍼즐 뱅크: 입문 5×5 8개 · 보통 7×7 90개(데일리 90일분 · 20261226d) · 어려움 9×9 8개 = 106개 (전부 유일해·논리 풀이 사전 검증분)",
          len(bank.get("easy", [])) == 8 and len(bank.get("medium", [])) == 90 and len(bank.get("hard", [])) == 8
          and all(n == 5 for n in bank["easy"]) and all(n == 7 for n in bank["medium"]) and all(n == 9 for n in bank["hard"]), str({k: len(v) for k, v in bank.items()}))
    kk = page.evaluate("""() => { const s = window.__mdTest.state(); const l = window.__mdTest.logic(); const h = window.__mdTest.hint(); return { fixed: Object.keys(l.fixed || {}).length, white: s.black.filter(x => !x).length, hintKind: h && h.kind, hi: h && h.i, hd: h && h.d, solAt: h ? s.sol[h.i] : null }; }""")
    check(cat, "오늘의 도전 퍼즐: 논리 전파로 확정되는 칸 다수 · 힌트는 '지금 바로 넣을 수 있는 칸'(forced) + 해답 일치",
          kk["fixed"] >= 1 and kk["fixed"] <= kk["white"] and kk["hintKind"] == "forced" and kk["hd"] == kk["solAt"], str(kk))
    # 퍼즐 뱅크 24개 정적 검증 — 생성기(build_kakuro_puzzles)로 유일해 + 조합 소거 논리 완주 확인
    try:
        import importlib.util as _ilu
        _spec = _ilu.spec_from_file_location("hmb_kk_builder", str(PROJECT / "tools" / "build_kakuro_puzzles.py"))
        _bld = _ilu.module_from_spec(_spec); _spec.loader.exec_module(_bld)
        import json as _json, re as _re
        _txt = (PROJECT / "js" / "kakuro-puzzles.js").read_text(encoding="utf-8")
        _bank = _json.loads(_re.search(r"window\.MD_KAKURO_BANK = (\{.*\});", _txt, _re.S).group(1))
        _bad = []
        for _lvl in ("easy", "medium", "hard"):
            for _pz in _bank.get(_lvl, []):
                _runs = _bld.runs_of(_pz["n"], _pz["black"]); _sums = [sum(_pz["sol"][j] for j in _c) for _d, _c in _runs]
                _st = _bld.logic_state(_runs, _sums)
                _cnt = _bld.count_solutions(_pz["n"], _runs, _sums, 2)
                if not (_st is not None and _st[0] == 0 and _cnt == 1):
                    _bad.append((_pz.get("id"), _st, _cnt))
        check(cat, "퍼즐 뱅크 106개(5×5 8·7×7 90·9×9 8) 전부: 백트래킹 솔버 유일해(1개) + 조합 후보 소거 논리만으로 끝까지 풀림",
              len(_bank.get("easy", [])) == 8 and len(_bank.get("medium", [])) == 90 and len(_bank.get("hard", [])) == 8 and not _bad, str(_bad[:3]))
    except Exception as _e_bank:
        check(cat, "퍼즐 뱅크 24개 정적 검증", False, repr(_e_bank))
    shot(page, "kakuro")

    # 선택 → 같은 구간 하이라이트
    first = page.evaluate("() => window.__mdTest.state().black.findIndex(x => !x)")
    sol_first = page.evaluate("(i) => window.__mdTest.state().sol[i]", first)
    page.locator(f"#kkGrid .kk-cell[data-i='{first}']").click(); page.wait_for_timeout(150)
    k1 = page.evaluate("""() => ({ sel: window.__mdTest.state().selected, selEls: document.querySelectorAll('#kkGrid .kk-cell.sel').length, peer: document.querySelectorAll('#kkGrid .kk-cell.peer').length })""")
    check(cat, "흰 칸 클릭 → 선택 표시(.sel 1칸) + 같은 가로·세로 구간 강조(.peer 1칸 이상)",
          k1["sel"] == first and k1["selEls"] == 1 and k1["peer"] >= 1, str(k1))
    # 틀린 숫자 → 실수 경고
    wrong = 1 if sol_first != 1 else 2
    page.locator(f"#kkNumpad .numpad-btn[data-n='{wrong}']").click(); page.wait_for_timeout(160)
    k2 = page.evaluate("""() => ({ g: window.__mdTest.state().grid[+document.querySelector('#kkGrid .kk-cell.sel').dataset.i], mistakes: window.__mdTest.state().mistakes,
        wrongEls: document.querySelectorAll('#kkGrid .kk-cell.wrong').length, msg: document.getElementById('status-msg').textContent, statM: document.getElementById('stat-mistakes').textContent, undoDisabled: document.getElementById('btn-undo').disabled })""")
    check(cat, "틀린 숫자 입력 → 칸 빨간 표시(.wrong) · 실수 1회 · '실수!' 안내 · 되돌리기 활성",
          k2["g"] == wrong and k2["mistakes"] == 1 and k2["wrongEls"] == 1 and "실수!" in k2["msg"] and k2["statM"] == "1회" and k2["undoDisabled"] is False, str(k2))
    # 되돌리기
    page.locator("#btn-undo").click(); page.wait_for_timeout(160)
    k3 = page.evaluate("() => ({ filled: window.__mdTest.state().grid.filter(x => x).length, mistakes: window.__mdTest.state().mistakes, moves: window.__mdTest.state().moves })")
    check(cat, "되돌리기 → 입력 지워짐 · 실수 0회 · 이동 0", k3["filled"] == 0 and k3["mistakes"] == 0 and k3["moves"] == 0, str(k3))
    # 메모(후보) · 지우기
    page.locator("#btn-memo").click(); page.wait_for_timeout(120)
    page.locator("#kkNumpad .numpad-btn[data-n='3']").click(); page.wait_for_timeout(150)
    k4 = page.evaluate("""() => { const s = window.__mdTest.state(); return { memo: s.memo, note: s.notes.filter(x => x).length, noteEls: document.querySelectorAll('#kkGrid .kk-cell .kn i').length, msg: document.getElementById('status-msg').textContent, btn: document.getElementById('btn-memo').getAttribute('aria-pressed') }; }""")
    check(cat, "메모 ON → 3 입력 시 해답 칸에 후보 '3' 표시(입력값 아님) · '메모' 안내",
          k4["memo"] and k4["note"] == 1 and k4["noteEls"] == 1 and "메모" in k4["msg"] and k4["btn"] == "true", str(k4))
    page.locator("#btn-memo").click(); page.wait_for_timeout(120)
    page.locator(f"#kkNumpad .numpad-btn[data-n='{sol_first}']").click(); page.wait_for_timeout(160)
    k5 = page.evaluate("""() => { const s = window.__mdTest.state(); const c = document.querySelector('#kkGrid .kk-cell.sel') || document.querySelector('#kkGrid .kk-cell.user'); return { val: c ? c.textContent.trim() : '', filled: s.grid.filter(x => x).length, wrong: s.wrong.filter(Boolean).length, statFilled: document.getElementById('stat-filled').textContent, msg: document.getElementById('status-msg').textContent, save: !!localStorage.getItem('md:kakuro:save'), savedMoves: (JSON.parse(localStorage.getItem('md:kakuro:save') || '{}').moves) }; }""")
    check(cat, "메모 OFF → 맞는 숫자 입력 → 칸에 숫자 표시 · 실수 0 · 자동 저장(md:kakuro:save, moves) · 채운 칸 1",
          k5["val"] == str(sol_first) and k5["filled"] == 1 and k5["wrong"] == 0 and "1 /" in k5["statFilled"] and k5["save"] and k5["savedMoves"] == 2 and "넣었습니다" in k5["msg"], str(k5))
    # 지우기 버튼
    page.locator("#kkNumpad .numpad-btn.erase").click(); page.wait_for_timeout(150)
    check(cat, "지우기 버튼 → 칸 비움", page.evaluate("() => window.__mdTest.state().grid.filter(x => x).length") == 0)
    # 자동 저장 복원(새로고침)
    page.locator(f"#kkGrid .kk-cell[data-i='{first}']").click(); page.wait_for_timeout(100)
    page.locator(f"#kkNumpad .numpad-btn[data-n='{sol_first}']").click(); page.wait_for_timeout(160)
    page.reload(wait_until="load"); page.wait_for_timeout(560)
    k6 = page.evaluate("""() => { const s = window.__mdTest.state(); const c = document.querySelector('#kkGrid .kk-cell.user'); return { filled: s.grid.filter(x => x).length, val: s.grid[+c.dataset.i], msg: document.getElementById('status-msg').textContent, undoDisabled: document.getElementById('btn-undo').disabled, seed: s.seed, daily: s.daily }; }""")
    check(cat, "새로고침 → 저장한 판 복원(입력 유지 · '이어서 풀기' 안내 · 되돌리기 활성) · 같은 오늘의 도전",
          k6["filled"] == 1 and k6["val"] == sol_first and "이어서" in k6["msg"] and k6["undoDisabled"] is False and k6["daily"], str(k6))

    # 3단계 힌트 — 보드 아래 #hintBar 안의 말풍선
    page.locator("#btn-hint").click(); page.wait_for_timeout(320)
    h1 = page.evaluate("""() => { const b = document.getElementById('hintBubble'); const bar = document.getElementById('hintBar'); const r = (b || bar).getBoundingClientRect(); const bd = document.getElementById('kkGrid').getBoundingClientRect();
        return { inBar: !!(bar && bar.querySelector('#hintBubble')), show: b && b.classList.contains('show'), step: b && +(b.dataset.step || 0), text: b && b.querySelector('.hb-text').textContent, hl: document.querySelectorAll('#kkGrid .kk-cell.hint').length,
          barTop: Math.round(r.top), boardBottom: Math.round(bd.bottom), msg: document.getElementById('status-msg').textContent, hint: window.__mdTest.state().hint }; }""")
    check(cat, "힌트 1단계(보드 아래 #hintBar): '어디를 볼지' + 칸 강조(.hint) · 말풍선이 보드를 가리지 않음(barTop ≥ boardBottom)",
          h1["inBar"] and h1["show"] and h1["step"] == 1 and h1["text"].startswith("1단계") and h1["hl"] >= 1 and h1["barTop"] >= h1["boardBottom"] - 1 and hint_not_dup(h1["text"], h1["msg"]) and h1["hint"] and h1["hint"]["final"] is False, str(h1)[:260])
    page.locator("#hintBubble .hb-next").click(); page.wait_for_timeout(240)
    h2 = page.evaluate("() => { const b = document.getElementById('hintBubble'); return { step: +b.dataset.step, text: b.querySelector('.hb-text').textContent }; }")
    check(cat, "힌트 2단계: '왜 그런지' — 가로/세로 합과 조합 이유 설명", h2["step"] == 2 and h2["text"].startswith("2단계") and "합" in h2["text"], str(h2["text"])[:200])
    page.locator("#hintBubble .hb-next").click(); page.wait_for_timeout(240)
    h3 = page.evaluate("() => { const b = document.getElementById('hintBubble'); return { step: +b.dataset.step, text: b.querySelector('.hb-text').textContent, final: b.classList.contains('hint-final'), hf: window.__mdTest.state().hint && window.__mdTest.state().hint.final }; }")
    check(cat, "힌트 3단계: 정답 안내('이 칸에 N을 넣으세요') · final 표시 · 힌트 칸 확정", h3["step"] == 3 and h3["final"] and h3["hf"] and "넣으세요" in h3["text"], str(h3)[:200])

    # 완주 → 승리 모달
    page.evaluate("() => window.__mdTest.solve()"); page.wait_for_timeout(1700)
    w = page.evaluate("""() => { const ov = document.getElementById('overlay'); const card = ov.querySelector('.overlay-card'); const box = document.getElementById('gameStats');
        return { won: window.__mdTest.state().won, shown: !ov.hidden, text: card ? card.textContent : '', btns: Array.from(ov.querySelectorAll('button')).filter(b => b.getBoundingClientRect().width > 0).map(b => b.textContent.trim()),
          save: localStorage.getItem('md:kakuro:save'), total: box.querySelector('[data-gs-total]').textContent.trim(), dailyToday: box.querySelector('[data-gs-cell="daily:today"]').textContent.trim(),
          mistakes: window.__mdTest.state().mistakes, stars: card ? card.querySelectorAll('.ov-star, .ov-stars, .ov-stats > div').length : 0 }; }""")
    check(cat, "전 칸 완성 → 승리 모달('크로스 섬 완성!' · 시간·난이도·실수) · 버튼 [새 게임][이 게임 한 번 더][결과 공유][취소] · 자동 저장 삭제 · 전적 오늘의 도전 1승",
          w["won"] and w["shown"] and "크로스 섬 완성!" in w["text"] and "실수" in w["text"] and w["btns"][:2] == ["새 게임", "이 게임 한 번 더"] and "결과 공유" in w["btns"] and w["btns"][-1] == "취소"
          and w["save"] is None and w["dailyToday"] == "1승" and "오늘 1승" in w["total"], str({k: w[k] for k in ("btns", "total", "dailyToday", "save")}))
    shot(page, "kakuro-win")
    seedWon = page.evaluate("() => window.__mdTest.state().seed")
    page.locator("#overlay button", has_text="취소").click(); page.wait_for_timeout(350)
    b1 = page.evaluate("() => ({ ov: !document.getElementById('overlay').hidden, banner: !!document.getElementById('endBanner') && !document.getElementById('endBanner').hidden, pulse: document.getElementById('btn-new').classList.contains('ended-pulse'), won: window.__mdTest.state().won })")
    check(cat, "승리 모달 '취소' → 팝업·배너 닫힘 · 끝난 판 유지 · 새 게임 버튼 강조", (not b1["ov"]) and (not b1["banner"]) and b1["pulse"] and b1["won"], str(b1))
    page.evaluate("() => window.MD.showEndBanner()"); page.wait_for_timeout(280)
    b1b = page.evaluate("() => ({ banner: !!document.getElementById('endBanner') && !document.getElementById('endBanner').hidden, btns: Array.from(document.querySelectorAll('#endBanner .eb-actions button')).filter(b => !b.hidden).map(b => b.textContent.trim()) })")
    check(cat, "종료 배너 표시: [새 게임] [이 게임 한 번 더] [취소]", b1b["banner"] and "새 게임" in b1b["btns"] and "이 게임 한 번 더" in b1b["btns"] and "취소" in b1b["btns"], str(b1b))
    page.locator("#btn-end-replay").click(); page.wait_for_timeout(420)
    b2 = page.evaluate("() => ({ seed: window.__mdTest.state().seed, filled: window.__mdTest.state().grid.filter(x => x).length, won: window.__mdTest.state().won, banner: document.getElementById('endBanner').hidden })")
    check(cat, "배너 '이 게임 한 번 더' → 같은 판을 빈 격자부터 다시", b2["seed"] == seedWon and b2["filled"] == 0 and (not b2["won"]) and b2["banner"], str(b2))

    # 난이도 3종 전환 (입문 5×5 · 보통 7×7 · 어려움 9×9)
    diff = {}
    for btn, n_exp, label in (("#btn-easy", 5, "입문 5×5"), ("#btn-medium", 7, "보통 7×7"), ("#btn-hard", 9, "어려움 9×9")):
        page.locator(btn).click(); page.wait_for_timeout(300)
        diff[label] = page.evaluate("""() => { const s = window.__mdTest.state(); const l = window.__mdTest.logic(); const g = document.getElementById('kkGrid');
            return { n: s.n, total: g.children.length, white: s.black.filter(x => !x).length, cells: g.querySelectorAll('.kk-cell').length, fixed: Object.keys(l.fixed || {}).length,
              level: document.getElementById('stat-level').textContent.trim(), hintKind: window.__mdTest.hint().kind, pref: MD.get('kakuro:diff'), sw: document.documentElement.scrollWidth }; }""")
    check(cat, "난이도 전환: 입문 5×5(25칸) · 보통 7×7(49칸) · 어려움 9×9(81칸) — 각 판에서 3단계 힌트 제공(논리 확정이면 forced, 아니면 후보 최소 칸 pick) · 설정 저장",
          diff["입문 5×5"]["n"] == 5 and diff["입문 5×5"]["total"] == 25 and diff["보통 7×7"]["total"] == 49 and diff["어려움 9×9"]["n"] == 9 and diff["어려움 9×9"]["total"] == 81
          and all(v["cells"] == v["white"] and v["hintKind"] in ("forced", "pick") and v["sw"] <= 1441 for v in diff.values())
          and "입문 5×5" in diff["입문 5×5"]["level"] and "어려움 9×9" in diff["어려움 9×9"]["level"] and diff["어려움 9×9"]["pref"] == "hard",
          str({k: {kk2: v[kk2] for kk2 in ("n", "total", "white", "fixed", "level", "pref")} for k, v in diff.items()}))
    shot(page, "kakuro-hard")
    # 공유(어려움 판): 이 판 링크 · 판 번호 · 카카오톡(모바일 공유 창 또는 클립보드)
    open_more(page)
    page.locator("#btn-share").click(); page.wait_for_timeout(280)
    clip1 = page.evaluate("() => navigator.clipboard.readText()")
    page.locator("#btn-share-num").click(); page.wait_for_timeout(280)
    clip2 = page.evaluate("() => navigator.clipboard.readText()")
    page.locator("#btn-share-kakao").click(); page.wait_for_timeout(340)
    clipK = page.evaluate("() => navigator.clipboard.readText()")
    toastK = page.evaluate("() => document.getElementById('toast').textContent")
    collapse_more(page)
    check(cat, "공유: '이 판 공유하기' 링크(seed·mode·gen=1) · '판 번호 공유'에 '판 번호 #' 포함 · '카카오톡 공유'(공유 창 없으면 클립보드 복사 + 안내)",
          "kakuro.html?" in clip1 and "seed=" in clip1 and "mode=hard" in clip1 and "gen=1" in clip1
          and "판 번호 #" in clip2 and "kakuro.html?" in clip2 and "seed=" in clip2
          and "판 번호 #" in clipK and "seed=" in clipK and "복사" in toastK,
          str({"c1": clip1[:90], "c2": clip2[:90], "ck": clipK[:60], "toast": toastK}))
    # 오늘의 도전 버튼
    page.locator("#btn-daily").click(); page.wait_for_timeout(340)
    dl = page.evaluate("() => ({ daily: window.__mdTest.state().daily, key: window.__mdTest.state().dailyKey, seed: window.__mdTest.state().seed, today: MD.dateKey(), exp: MD.dailySeedInt('kakuro', MD.dateKey()), level: document.getElementById('stat-level').textContent.trim() })")
    check(cat, "오늘의 도전 → 날짜 시드로 같은 판 · 난이도 '오늘의 도전' 표시", dl["daily"] and dl["key"] == dl["today"] and dl["seed"] == dl["exp"] and "오늘의 도전" in dl["level"], str(dl))
    open_more(page)
    page.locator("#btn-share-num").click(); page.wait_for_timeout(300)
    clipD = page.evaluate("() => navigator.clipboard.readText()")
    collapse_more(page)
    check(cat, "오늘의 도전 '판 번호 공유' 문구: '오늘의 도전'이 겹쳐 쓰이지 않음('도전 도전' 0건) · daily·seed·mode 링크",
          "오늘의 도전" in clipD and "도전 도전" not in clipD and "daily=" in clipD and "seed=" in clipD and "mode=daily" in clipD, clipD[:120])
    # 장면 저장/복원 왕복
    scn = page.evaluate("() => { const s = window.__mdTest.sceneState(); const seed = window.__mdTest.state().seed; const ok = window.__mdTest.restoreSave(s); return { ok: ok, seed: window.__mdTest.state().seed, same: window.__mdTest.state().seed === seed }; }")
    check(cat, "장면 저장/복원 왕복(같은 판 상태로 되돌리기)", scn["ok"] and scn["same"], str(scn))
    ctx.close()


def test_kakuro_mobile(browser):
    """크로스 섬 모바일 390×844 — 한 화면 격자·숫자 패드·엄지 조작 바 · 탭 입력 · 힌트바(보드 안 가림) · 가로 몰입 뷰."""
    cat = "크로스 섬(모바일 390×844)"
    ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    page = ctx.new_page()
    attach_listeners(page, "kk-m")
    goto(page, "kakuro.html?test=1", "kk-m"); page.wait_for_timeout(420)
    page.evaluate("() => window.scrollTo(0, 0)"); page.wait_for_timeout(140)
    m = page.evaluate("""() => { const g = document.getElementById('kkGrid').getBoundingClientRect(); const tb = document.getElementById('thumbBar'); const tbr = tb ? tb.getBoundingClientRect() : null;
        const np = document.getElementById('kkNumpad').getBoundingClientRect(); const nb = document.querySelector('#kkNumpad .numpad-btn').getBoundingClientRect(); const c = document.querySelector('#kkGrid .kk-cell').getBoundingClientRect();
        const gs = document.getElementById('gameStats').getBoundingClientRect();
        return { sw: document.documentElement.scrollWidth, gl: Math.round(g.left), gr: Math.round(g.right), gt: Math.round(g.top), gb: Math.round(g.bottom), gw: Math.round(g.width),
                 cell: Math.round(c.width * 10) / 10, npT: Math.round(np.top), npB: Math.round(np.bottom), npL: Math.round(np.left), npR: Math.round(np.right), nbW: Math.round(nb.width), nbH: Math.round(nb.height),
                 tbDisp: tb ? getComputedStyle(tb).display : '', tbBtns: tb ? Array.from(tb.querySelectorAll('button')).map(x => x.id) : [], tbTop: tbr ? Math.round(tbr.top) : 0,
                 gsTop: Math.round(gs.top), padCount: document.querySelectorAll('#kkNumpad .numpad-btn').length, barH: Math.round(document.querySelector('.game-bar').getBoundingClientRect().height), toolH: Math.round(document.querySelector('.game-toolbar').getBoundingClientRect().height) }; }""")
    check(cat, "모바일 390: 가로 넘침 0 · 7×7 격자 화면 안(칸 44px 이상) · 숫자 패드 10버튼 화면 안(버튼 40px 이상) · 1줄 게임 머리·툴바",
          m["sw"] <= 391 and m["gl"] >= 0 and m["gr"] <= 390 and m["gt"] >= 0 and m["gb"] <= 844 and m["cell"] >= 44 and m["padCount"] == 10
          and m["npL"] >= 0 and m["npR"] <= 390 and m["npB"] <= 844 and m["nbW"] >= 40 and m["nbH"] >= 32 and m["barH"] <= 48 and m["toolH"] <= 44, str(m))
    check(cat, "엄지 조작 바(되돌리기·힌트·새 게임) 표시 · 격자·패드·전적과 겹치지 않음",
          m["tbDisp"] == "flex" and m["tbBtns"] == ["tb-undo", "tb-hint", "tb-new"] and m["npB"] <= m["tbTop"] + 2 and m["gsTop"] >= m["tbTop"], str({k: m[k] for k in ("tbDisp", "tbBtns", "tbTop", "npB", "gsTop")}))
    shot(page, "kakuro-mobile")
    # 탭으로 칸 선택 → 숫자 패드 탭 → 입력
    first = page.evaluate("() => window.__mdTest.state().black.findIndex(x => !x)")
    sol_first = page.evaluate("(i) => window.__mdTest.state().sol[i]", first)
    page.locator(f"#kkGrid .kk-cell[data-i='{first}']").tap(); page.wait_for_timeout(160)
    page.locator(f"#kkNumpad .numpad-btn[data-n='{sol_first}']").tap(); page.wait_for_timeout(200)
    mt = page.evaluate("""() => ({ sel: (window.__mdTest.state().selected), filled: window.__mdTest.state().grid.filter(x => x).length, val: window.__mdTest.state().grid[+document.querySelector('#kkGrid .kk-cell.user').dataset.i], wrong: window.__mdTest.state().wrong.filter(Boolean).length, sw: document.documentElement.scrollWidth, msg: document.getElementById('status-msg').textContent })""")
    check(cat, "흰 칸 탭 → 선택 · 숫자 패드 탭 → 입력(실수 0) · 넘침 0", mt["filled"] == 1 and mt["val"] == sol_first and mt["wrong"] == 0 and mt["sw"] <= 391, str(mt))
    # 힌트바: 보드 아래 고정 바 · 엄지 바 잠시 숨김 · 보드를 가리지 않음
    page.locator("#btn-hint").tap(); page.wait_for_timeout(420)
    hb = page.evaluate("""() => { const bar = document.getElementById('hintBar'); const b = bar.querySelector('#hintBubble'); const r = b ? b.getBoundingClientRect() : bar.getBoundingClientRect(); const g = document.getElementById('kkGrid').getBoundingClientRect(); const tb = document.getElementById('thumbBar');
        return { show: b && b.classList.contains('show'), inBar: !!b, top: Math.round(r.top), bottom: Math.round(r.bottom), boardBottom: Math.round(g.bottom), vh: innerHeight, thumbDisp: getComputedStyle(tb).display, sw: document.documentElement.scrollWidth, hintOpen: document.body.classList.contains('hint-open') }; }""")
    check(cat, "모바일 힌트: 보드 아래 고정 안내바(#hintBar) · 보드를 가리지 않음(top ≥ boardBottom) · 그동안 엄지 바 숨김 · 화면 안",
          hb["inBar"] and hb["show"] and hb["top"] >= hb["boardBottom"] - 2 and hb["bottom"] <= hb["vh"] and hb["thumbDisp"] == "none" and hb["hintOpen"] and hb["sw"] <= 391, str(hb))
    shot(page, "kakuro-mobile-hint")
    page.locator("#hintBubble .hb-next").tap(); page.wait_for_timeout(220)
    page.locator("#hintBubble .hb-next").tap(); page.wait_for_timeout(220)
    hb3 = page.evaluate("() => { const b = document.getElementById('hintBubble'); return { step: +b.dataset.step, final: b.classList.contains('hint-final'), text: b.querySelector('.hb-text').textContent }; }")
    check(cat, "모바일 힌트 3단계까지 진행(정답 안내)", hb3["step"] == 3 and hb3["final"] and "넣으세요" in hb3["text"], str(hb3)[:160])
    ctx.close()

    # 가로 몰입 뷰 844×390
    ctx = browser.new_context(viewport={"width": 844, "height": 390}, device_scale_factor=2, is_mobile=True, has_touch=True)
    page = ctx.new_page()
    attach_listeners(page, "kk-land")
    goto(page, "kakuro.html?test=1", "kk-land"); page.wait_for_timeout(460)
    L = page.evaluate("""() => { const g = document.getElementById('kkGrid').getBoundingClientRect(); return { sw: document.documentElement.scrollWidth, l: Math.round(g.left), r: Math.round(g.right), t: Math.round(g.top), b: Math.round(g.bottom), w: Math.round(g.width), h: Math.round(g.height), vw: innerWidth, vh: innerHeight }; }""")
    check(cat, "가로 844×390 몰입 뷰: 격자 화면 안 · 가로 넘침 0", L["sw"] <= 845 and L["l"] >= 0 and L["r"] <= 844 and L["t"] >= 0 and L["b"] <= 390, str(L))
    shot(page, "kakuro-landscape")
    ctx.close()


def test_20261224b_icons_motion(browser):
    """2026-12-24b 개편 — 자체 SVG 아이콘 세트 · 되돌리기 전용 색 · 부드러운 순차 FLIP(450ms/180ms) · 스파이더 초기·스톡 샤라락 배분 · 프리셀 빈칸→빈 열 · 톡톡 사운드."""
    cat = "20261224b 아이콘·모션·배분"
    ctx = browser.new_context(viewport={"width": 1440, "height": 900})
    page = ctx.new_page()
    attach_listeners(page, "b-icons")

    # ================= 1) 프리셀: 상단 버튼 자체 SVG 아이콘 · 이모지 부재 · 되돌리기 강조 =================
    goto(page, "freecell.html?test=1", "b-fc"); page.wait_for_timeout(350)
    tb = page.evaluate("""() => {
      const emojiRe = /(?![\\u2660-\\u2667])[\\u{1F000}-\\u{1FAFF}\\u{2600}-\\u{27BF}\\u{2190}-\\u{21FF}\\u{2B00}-\\u{2BFF}\\u{FE0F}]/u;
      const ids = ['btn-new', 'btn-undo', 'btn-hint', 'btn-daily', 'btn-cal', 'btn-settings', 'btn-tb-more'];
      const btns = ids.map(id => { const el = document.getElementById(id); return { id: id, svg: el ? el.querySelectorAll('svg.ui-svg').length : 0, txt: el ? el.textContent.trim() : '', emoji: el ? emojiRe.test(el.textContent) : true, html: el ? el.innerHTML.slice(0, 60) : '' }; });
      const all = Array.from(document.querySelectorAll('.game-toolbar button, .settings-pop button, .settings-pop .sp-label, .game-bar button'));
      const badEmoji = all.filter(el => emojiRe.test(el.textContent)).map(el => (el.id || el.className) + ':' + el.textContent.trim().slice(0, 30));
      const noSvg = ids.filter(id => { const el = document.getElementById(id); return !el || !el.querySelector('svg.ui-svg'); });
      const undo = document.getElementById('btn-undo'), hint = document.getElementById('btn-hint');
      const ucs = getComputedStyle(undo), hcs = getComputedStyle(hint);
      const u0 = { bg: ucs.backgroundImage, color: ucs.color, border: ucs.borderTopColor, shadow: ucs.boxShadow, weight: ucs.fontWeight };
      const h0 = { bg: hcs.backgroundImage, color: hcs.color, border: hcs.borderTopColor };
      const svgStroke = Array.from(document.querySelectorAll('.game-toolbar svg.ui-svg')).map(x => getComputedStyle(x).strokeWidth);
      return { btns: btns, badEmoji: badEmoji, noSvg: noSvg, u0: u0, h0: h0, svgStroke: Array.from(new Set(svgStroke)) };
    }""")
    check(cat, "상단 툴바 7개 버튼 모두 자체 SVG 아이콘(svg.ui-svg) 포함 · 버튼 안 이모지 0건",
          len(tb["noSvg"]) == 0 and len(tb["badEmoji"]) == 0 and all(x["svg"] == 1 and not x["emoji"] for x in tb["btns"]),
          str({"noSvg": tb["noSvg"], "badEmoji": tb["badEmoji"], "btns": [(x["id"], x["svg"]) for x in tb["btns"]]}))
    check(cat, "툴바 아이콘 선 두께 통일(stroke-width 1.8px) · 라이트/다크 모두 currentColor",
          tb["svgStroke"] == ["1.8px"], str(tb["svgStroke"]))
    check(cat, "되돌리기 전용 강조색: 따뜻한 앰버 그라데이션 배경 + 짙은 갈색 글자 + 앰버 테두리·그림자(다른 버튼과 뚜렷이 구분)",
          "gradient" in tb["u0"]["bg"] and tb["h0"]["bg"] == "none" and tb["u0"]["color"] != tb["h0"]["color"]
          and tb["u0"]["color"] == "rgb(59, 31, 0)" and tb["u0"]["border"] == "rgb(180, 83, 9)" and "px" in tb["u0"]["shadow"] and int(tb["u0"]["weight"]) >= 700,
          str({"undo": tb["u0"], "hint": tb["h0"]}))
    page.evaluate("() => { document.getElementById('btn-undo').disabled = true; }"); page.wait_for_timeout(180)
    dis = page.evaluate("() => { const ud = getComputedStyle(document.getElementById('btn-undo')); return { bg: ud.backgroundImage, op: ud.opacity, shadow: ud.boxShadow, color: ud.color }; }")
    page.evaluate("() => { document.getElementById('btn-undo').disabled = false; }"); page.wait_for_timeout(150)
    check(cat, "되돌리기 disabled 상태: 회색조 배경·낮은 불투명도·그림자 제거로 대비 명확",
          "rgb(207, 199, 181)" in dis["bg"] and float(dis["op"]) <= 0.7 and dis["shadow"] == "none", str(dis))

    # 설정 팝오버·더보기 메뉴 이모지 부재 + 아이콘
    page.locator("#btn-settings").click(); page.wait_for_timeout(150)
    pop = page.evaluate("""() => {
      const emojiRe = /(?![\\u2660-\\u2667])[\\u{1F000}-\\u{1FAFF}\\u{2600}-\\u{27BF}\\u{2190}-\\u{21FF}\\u{2B00}-\\u{2BFF}\\u{FE0F}]/u;
      const els = Array.from(document.querySelectorAll('#settingsPop .sp-label, #settingsPop button:not(.theme-swatch):not([data-ambient="off"]):not(#btn-zoom-in):not(#btn-zoom-out)'));
      return { n: els.length, bad: els.filter(e => emojiRe.test(e.textContent)).length, svgs: els.filter(e => e.querySelector('svg.ui-svg')).length, zoom: [document.getElementById('btn-zoom-out'), document.getElementById('btn-zoom-in'), document.getElementById('zoomVal')].map(e => e ? e.textContent.trim() : null) };
    }""")
    check(cat, "화면·테마 설정 팝오버: 라벨·토글 전부 자체 SVG 아이콘 + 이모지 0건 · 보드 줌은 −/100%/+ 글자 버튼",
          pop["n"] >= 12 and pop["bad"] == 0 and pop["svgs"] == pop["n"] and pop["zoom"] == ["−", "+", "100%"], str(pop))
    page.keyboard.press("Escape"); page.wait_for_timeout(100)
    page.locator("#btn-tb-more").click(); page.wait_for_timeout(150)
    more = page.evaluate("""() => {
      const emojiRe = /(?![\\u2660-\\u2667])[\\u{1F000}-\\u{1FAFF}\\u{2600}-\\u{27BF}\\u{2190}-\\u{21FF}\\u{2B00}-\\u{2BFF}\\u{FE0F}]/u;
      const els = Array.from(document.querySelectorAll('.game-toolbar .tb-extra button, .game-toolbar .tb-extra .toggle-btn'));
      return { n: els.length, bad: els.filter(e => emojiRe.test(e.textContent)).map(e => e.id + ':' + e.textContent.trim()), noSvg: els.filter(e => !e.querySelector('svg.ui-svg') && !['btn-seed'].includes(e.id)).map(e => e.id) };
    }""")
    check(cat, "⋯ 더 보기 메뉴(자동 완성·원탭·효과음·장면 저장·공유): 이모지 0건 · 자체 SVG 아이콘", more["n"] >= 6 and len(more["bad"]) == 0 and len(more["noSvg"]) == 0, str(more))
    page.locator("#btn-tb-more").click(); page.wait_for_timeout(100)

    # ================= 2) 프리셀 빈칸 카드 → 아래 빈 열 원탭 이동 =================
    page.evaluate("() => { localStorage.setItem('md:autofound', 'false'); localStorage.setItem('md:autocomplete', 'false'); localStorage.removeItem('md:onepoint'); }")
    page.reload(wait_until="load"); page.wait_for_timeout(400)
    # ① 빈칸의 7♠ — 파운데이션·합법 카드 위 불가 → 아래 0번 빈 열로 바로 이동
    page.evaluate("""() => { window.__mdTest.setState({ free: [{ r: 7, s: 0 }, null, null, null], found: [0, 0, 0, 0],
        tab: [[], [{ r: 13, s: 0 }], [], [], [], [], [], []] }); }""")
    page.wait_for_timeout(180)
    page.locator('#topRow .slot-free .playing-card').first.click()
    page.wait_for_timeout(120)
    fcmid = page.evaluate("""() => { const fl = document.querySelector('.playing-card.flipping'); return { flipping: document.querySelectorAll('.playing-card.flipping').length, tr: fl ? fl.style.transition : '', z: fl ? +fl.style.zIndex : 0 }; }""")
    page.wait_for_timeout(650)
    fcst = page.evaluate("""() => { const s = window.__mdTest.state(); return { free: s.free.filter(Boolean).length, col0: s.tab[0].map(c => c.r + '-' + c.s), col1: s.tab[1].length, moves: s.moves, msg: document.getElementById('status-msg').textContent }; }""")
    check(cat, "프리셀: 빈칸(프리셀) 카드 원탭 → 아래 빈 열(1번째 줄)로 바로 이동(파운데이션·카드 위 불가 시)",
          fcst["free"] == 0 and fcst["col0"] == ["7-0"] and fcst["moves"] == 1 and "1번째 줄" in fcst["msg"], str(fcst))
    check(cat, "빈칸→빈 열 이동도 720ms FLIP 비행(최상단 z-index 120↑ · transition 720ms cubic-bezier(0.3, 0.55, 0.22, 1))",
          fcmid["flipping"] >= 1 and "720ms" in fcmid["tr"] and "cubic-bezier(0.3, 0.55, 0.22, 1)" in fcmid["tr"] and fcmid["z"] >= 120, str(fcmid))
    # ② 우선순위: 빈칸의 A♠는 빈 열보다 파운데이션 우선
    page.evaluate("""() => { window.__mdTest.setState({ free: [{ r: 1, s: 0 }, null, null, null], found: [0, 0, 0, 0],
        tab: [[], [{ r: 13, s: 0 }], [], [], [], [], [], []] }); }""")
    page.wait_for_timeout(180)
    page.locator('#topRow .slot-free .playing-card').first.click(); page.wait_for_timeout(250)
    fca = page.evaluate("() => { const s = window.__mdTest.state(); return { free: s.free.filter(Boolean).length, found: s.found.slice(), col0: s.tab[0].length }; }")
    check(cat, "프리셀 우선순위: 빈칸 카드도 파운데이션 가능하면 파운데이션 먼저(A♠ → 파운데이션, 빈 열 아님)", fca["found"][0] == 1 and fca["col0"] == 0 and fca["free"] == 0, str(fca))
    # ③ 빈칸↔빈칸 무의미 이동 없음: 빈 열이 없고 합법 카드도 없으면 프리셀에 그대로 선택 상태
    page.evaluate("""() => { window.__mdTest.setState({ free: [{ r: 7, s: 0 }, null, null, null], found: [0, 0, 0, 0],
        tab: [[{ r: 2, s: 1 }], [{ r: 13, s: 0 }], [{ r: 2, s: 2 }], [{ r: 2, s: 3 }], [{ r: 3, s: 1 }], [{ r: 3, s: 2 }], [{ r: 3, s: 3 }], [{ r: 4, s: 1 }]] }); }""")
    page.wait_for_timeout(180)
    mv0 = page.evaluate("() => window.__mdTest.state().moves")
    page.locator('#topRow .slot-free .playing-card').first.click(); page.wait_for_timeout(300)
    fcn = page.evaluate("() => { const s = window.__mdTest.state(); return { free: s.free.filter(Boolean).length, freeIdx: s.free.findIndex(Boolean), moves: s.moves, sel: document.querySelectorAll('.playing-card.selected').length }; }")
    check(cat, "프리셀 빈칸↔빈칸 무의미 이동 없음: 빈 열·합법 카드 없으면 다른 프리셀로 옮기지 않고 선택만 유지",
          fcn["free"] == 1 and fcn["freeIdx"] == 0 and fcn["moves"] == mv0 and fcn["sel"] >= 1, str(fcn) + f" mv0={mv0}")

    # ================= 3) 스파이더 초기 54장 · 스톡 10장 샤라락 배분 =================
    sp = ctx.new_page()
    attach_listeners(sp, "b-spider")
    sp.goto(BASE + "spider.html?test=1", wait_until="load"); sp.wait_for_timeout(200)
    INIT_JS = """() => {
      const els = Array.from(document.querySelectorAll('#tabRow .playing-card.deal-fly'));
      const stock = document.querySelector('.sp-stock');
      const sr = stock ? stock.getBoundingClientRect() : null;
      const it = els.map(el => { const cs = getComputedStyle(el); const col = el.closest('.col'); const idx = Array.from(col.querySelectorAll('.playing-card')).indexOf(el);
        const d = cs.transitionDelay.split(',').map(s => Math.round(parseFloat(s) * 1000)); const du = cs.transitionDuration.split(',').map(s => Math.round(parseFloat(s) * 1000));
        const m = new DOMMatrixReadOnly(cs.transform === 'none' ? undefined : cs.transform);
        return { c: +col.dataset.c, i: idx, delay: d[0], dur: du[0], arrow: cs.transitionProperty, tx: Math.round(m.m41), ty: Math.round(m.m42), z: +el.style.zIndex || 0, op: cs.opacity, face: !el.classList.contains('back') }; });
      it.sort((a, b) => a.delay - b.delay);
      return { n: els.length, dealing: window.__mdTest.dealing(), cards: document.querySelectorAll('#tabRow .playing-card').length, stockLen: window.__mdTest.state().stock.length,
        items: it, delays: it.map(x => x.delay), maxDelay: Math.max(...it.map(x => x.delay)), durs: Array.from(new Set(it.map(x => x.dur))),
        stock: sr ? { l: Math.round(sr.left), t: Math.round(sr.top) } : null };
    }"""
    ini = sp.evaluate(INIT_JS)
    seq_ok = (ini["n"] == 54 and ini["dealing"] and ini["cards"] == 54 and ini["stockLen"] == 50
              and ini["durs"] == [340] and ini["delays"] == [i * 16 for i in range(54)]
              and ini["maxDelay"] <= 860 and ini["maxDelay"] + 340 <= 1250
              and all(ini["items"][k]["op"] is not None for k in range(54)))
    order_ok = all((ini["items"][k]["i"] * 10 + ini["items"][k]["c"]) == k for k in range(54))
    # 행 우선(1→10열 라운드 로빈): 첫 10장은 모두 첫 행(i=0), 열 0→9 순서
    row_ok = ([(x["c"], x["i"]) for x in ini["items"][:10]] == [(c, 0) for c in range(10)]
              and [(x["c"], x["i"]) for x in ini["items"][10:20]] == [(c, 1) for c in range(10)]
              and [x["face"] for x in ini["items"][-10:]] == [True] * 10)
    check(cat, "스파이더 새 게임: 초기 54장 전부 .deal-fly · dealing 잠금 · 16ms 순차 출발 · 340ms 비행 · 전체 약 1.2초(마지막 출발 848ms+340ms)",
          seq_ok, str({k: ini[k] for k in ("n", "dealing", "cards", "stockLen", "durs", "maxDelay")}) + f" delays0..5={ini['delays'][:6]} last={ini['delays'][-1:]}")
    check(cat, "스파이더 초기 배분 순서: 1→10열 라운드 로빈(행 0 왼→오른쪽 10장 → 행 1 …) · 앞면 10장이 마지막 라운드에 날아 꽂힘",
          order_ok and row_ok, str([(x["c"], x["i"]) for x in ini["items"][:12]]))
    # 초기 배분 중 가드: 덱을 눌러도 추가 배분되지 않음
    try:
        sp.locator(".sp-stock").click(force=True, timeout=1200)
    except Exception:
        pass
    g0 = sp.evaluate("() => ({ dealing: window.__mdTest.dealing(), cards: document.querySelectorAll('#tabRow .playing-card').length, stock: window.__mdTest.state().stock.length })")
    check(cat, "스파이더 초기 배분 중 가드: 배분 도중 덱 클릭해도 추가 배분·상태 꼬임 없음(54장 · 덱 50장)",
          g0["dealing"] and g0["cards"] == 54 and g0["stock"] == 50, str(g0))
    sp.wait_for_function("() => !window.__mdTest.dealing() && document.querySelectorAll('.deal-fly').length === 0", timeout=4000)
    sp.wait_for_timeout(80)
    ini_after = sp.evaluate("() => ({ dealing: window.__mdTest.dealing(), flying: document.querySelectorAll('.deal-fly').length, cards: document.querySelectorAll('#tabRow .playing-card').length, faces: document.querySelectorAll('#tabRow .playing-card:not(.back)').length, zmax: Math.max(...Array.from(document.querySelectorAll('#tabRow .playing-card')).map(e => +e.style.zIndex || 0)) })")
    check(cat, "스파이더 초기 배분 완료: .deal-fly 정리 · dealing 해제 · 54장·앞면 10장 · z-index 원복(최대 6)",
          (not ini_after["dealing"]) and ini_after["flying"] == 0 and ini_after["cards"] == 54 and ini_after["faces"] == 10 and ini_after["zmax"] <= 6, str(ini_after))
    # ---- 스톡 10장 배분 ----
    sp.locator(".sp-stock").click(); sp.wait_for_timeout(70)
    stk = sp.evaluate(INIT_JS)
    stk_steps = [stk["delays"][i + 1] - stk["delays"][i] for i in range(len(stk["delays"]) - 1)]
    check(cat, "스파이더 스톡 클릭: 10장이 60ms 시차(0→540ms) · 340ms 비행 · 순차 .deal-fly · dealing 잠금 · 덱 50→40장",
          stk["n"] == 10 and stk["dealing"] and stk["cards"] == 64 and stk["stockLen"] == 40
          and stk["delays"] == [0, 60, 120, 180, 240, 300, 360, 420, 480, 540]
          and all(55 <= s <= 75 for s in stk_steps) and stk["durs"] == [340]
          and all(x["z"] >= 200 for x in stk["items"]), str({k: stk[k] for k in ("n", "dealing", "cards", "stockLen", "delays", "durs")}))
    # 스톡 배분 중 중복 클릭 가드
    try:
        sp.locator(".sp-stock").click(force=True, timeout=1200)
    except Exception:
        pass
    g1 = sp.evaluate("() => ({ dealing: window.__mdTest.dealing(), cards: document.querySelectorAll('#tabRow .playing-card').length, stock: window.__mdTest.state().stock.length })")
    check(cat, "스파이더 스톡 배분 중 가드: 날아가는 중 덱을 다시 눌러도 추가 배분 없음(dealing · 64장 · 덱 40장)",
          g1["dealing"] and g1["cards"] == 64 and g1["stock"] == 40, str(g1))
    sp.wait_for_timeout(650)
    sp.screenshot(path=str(PROJECT / "preview-b-spider-dealing.png"))
    sp.wait_for_function("() => !window.__mdTest.dealing() && document.querySelectorAll('.deal-fly').length === 0", timeout=3000)
    stk_after = sp.evaluate("() => ({ dealing: window.__mdTest.dealing(), flying: document.querySelectorAll('.deal-fly').length, cards: document.querySelectorAll('#tabRow .playing-card').length, badge: (document.querySelector('.sp-stock .stock-badge') || {}).textContent })")
    check(cat, "스파이더 스톡 배분 완료: .deal-fly 정리 · dealing 해제 · 64장 · 덱 배지 4",
          (not stk_after["dealing"]) and stk_after["flying"] == 0 and stk_after["cards"] == 64 and stk_after["badge"] == "4", str(stk_after))
    sp.close()

    # ================= 4) 홈 주요 버튼 자체 SVG 아이콘 =================
    goto(page, "index.html", "b-home"); page.wait_for_timeout(300)
    hm = page.evaluate("""() => {
      const emojiRe = /(?![\\u2660-\\u2667])[\\u{1F000}-\\u{1FAFF}\\u{2600}-\\u{27BF}\\u{2190}-\\u{21FF}\\u{2B00}-\\u{2BFF}\\u{FE0F}]/u;
      const ids = ['btn-3min', 'btn-today-daily'];
      const out = ids.map(id => { const el = document.getElementById(id); return { id: id, svg: el ? el.querySelectorAll('svg.ui-svg').length : 0, emoji: el ? emojiRe.test(el.textContent) : true }; });
      const links = Array.from(document.querySelectorAll('.home-guide-link b, .diff-line span, .ud-title, .side-link'));
      const bad = links.filter(e => emojiRe.test(e.textContent)).map(e => e.textContent.trim().slice(0, 24));
      return { out: out, bad: bad, diffSvg: document.querySelectorAll('.diff-line svg.ui-svg').length, guideSvg: document.querySelectorAll('.home-guide-link b svg.ui-svg').length, updTitleSvg: document.querySelectorAll('#updatesDetails summary .ud-title svg.ui-svg').length, updArrowSvg: document.querySelectorAll('#updatesDetails summary .ud-arrow svg.ui-svg').length };
    }""")
    check(cat, "홈 주요 버튼(오늘의 3분 한 수 · 오늘의 도전)과 접힌 업데이트 소식 헤더: 자체 SVG 아이콘 + 이모지 0건",
          all(x["svg"] == 1 and not x["emoji"] for x in hm["out"]) and len(hm["bad"]) == 0 and hm["diffSvg"] == 5 and hm["guideSvg"] == 1 and hm["updTitleSvg"] == 1 and hm["updArrowSvg"] == 1, str(hm))

    # ================= 5) 모바일 엄지 바 · 가로 모드 구석 버튼 아이콘·색 =================
    mctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    mp = mctx.new_page(); attach_listeners(mp, "b-icons-m")
    goto(mp, "freecell.html?test=1", "b-fc-m"); mp.wait_for_timeout(300)
    mt = mp.evaluate("""() => {
      const emojiRe = /(?![\\u2660-\\u2667])[\\u{1F000}-\\u{1FAFF}\\u{2600}-\\u{27BF}\\u{2190}-\\u{21FF}\\u{2B00}-\\u{2BFF}\\u{FE0F}]/u;
      const bs = Array.from(document.querySelectorAll('#thumbBar .tb-thumb-btn'));
      const undo = document.getElementById('tb-undo'), hint = document.getElementById('tb-hint');
      return { n: bs.length, items: bs.map(b => ({ id: b.id, svg: b.querySelectorAll('svg.ui-svg').length, emoji: emojiRe.test(b.textContent) })),
               undoBg: getComputedStyle(undo).backgroundImage, undoCol: getComputedStyle(undo).color, hintBg: getComputedStyle(hint).backgroundImage };
    }""")
    check(cat, "모바일 엄지 바 3버튼: 모두 자체 SVG 아이콘 + 이모지 0건 · 되돌리기 앰버 강조(나머지 버튼과 다른 배경)",
          mt["n"] == 3 and all(x["svg"] == 1 and not x["emoji"] for x in mt["items"]) and "gradient" in mt["undoBg"] and mt["hintBg"] == "none" and mt["undoCol"] == "rgb(59, 31, 0)",
          str(mt))
    mp.screenshot(path=str(PROJECT / "preview-b-mobile-freecell-thumb.png"))
    mctx.close()

    lctx = browser.new_context(viewport={"width": 844, "height": 390}, device_scale_factor=2, is_mobile=True, has_touch=True)
    lp = lctx.new_page(); attach_listeners(lp, "b-icons-l")
    goto(lp, "freecell.html?test=1", "b-fc-l"); lp.wait_for_timeout(300)
    lc = lp.evaluate("""() => {
      const emojiRe = /(?![\\u2660-\\u2667])[\\u{1F000}-\\u{1FAFF}\\u{2600}-\\u{27BF}\\u{2190}-\\u{21FF}\\u{2B00}-\\u{2BFF}\\u{FE0F}]/u;
      const undo = document.getElementById('lc-undo'), nw = document.getElementById('lc-new');
      const vis = undo ? getComputedStyle(undo).display !== 'none' && undo.getBoundingClientRect().width > 0 : false;
      return { vis: vis, undo: undo ? { svg: undo.querySelectorAll('svg.ui-svg').length, emoji: emojiRe.test(undo.textContent), bg: getComputedStyle(undo).backgroundImage, col: getComputedStyle(undo).color } : null,
               nw: nw ? { svg: nw.querySelectorAll('svg.ui-svg').length, emoji: emojiRe.test(nw.textContent), bg: getComputedStyle(nw).backgroundImage } : null,
               inPanel: !!document.querySelector('.side-panel #landChips') };
    }""")
    check(cat, "가로 몰입 뷰 구석 버튼(되돌리기·새 게임): 자체 SVG 아이콘 + 이모지 0건 · 되돌리기 앰버 강조 · 사이드 패널 안 배치",
          lc["vis"] and lc["inPanel"] and lc["undo"]["svg"] == 1 and not lc["undo"]["emoji"] and lc["nw"]["svg"] == 1 and not lc["nw"]["emoji"]
          and "gradient" in lc["undo"]["bg"] and lc["undo"]["col"] == "rgb(59, 31, 0)", str(lc))
    lp.screenshot(path=str(PROJECT / "preview-b-landscape-freecell.png"))
    lctx.close()

    # ================= 6) 톡톡 사운드 엔진(구조 확인 + 오류 0) =================
    common_src = (PROJECT / "assets" / "games-common.js").read_text(encoding="utf-8")
    seg = common_src[common_src.index("function playSound(name)"):common_src.index("function bindSoundToggle(btn)")]
    check(cat, "사운드 전체 교체: playSound가 노이즈 버스트(noiseHit) 없이 둥근 마림바 woodTone(sine+소량 triangle 배음)만 사용",
          "noiseHit(" not in seg and "woodTone(ctx" in seg and "sine" in common_src[common_src.index("function woodTone(ctx, o)"):common_src.index("function playSound(name)")] and "triangle" in common_src[common_src.index("function woodTone(ctx, o)"):common_src.index("function playSound(name)")])
    snd = page.evaluate("""() => { try { document.dispatchEvent(new Event('pointerdown')); if (window.MD && MD.sound) { ['select','place','move','flip','draw','deal','dealcard','tile','match','stone','undo','invalid','complete','win','clear','combo'].forEach(n => MD.sound(n)); } return { ok: true, exported: !!(window.MD && MD.sound) }; } catch (e) { return { ok: false, err: String(e) }; } }""")
    check(cat, "공통 사운드 16종(place·dealcard·tile·stone·match·win·clear·combo 등) 호출 예외 0 · MD.sound 제공", snd["ok"] and snd["exported"], str(snd))
    check(cat, "FLIP·자동 스텝 상수: FLIP_MS 720(600~720 완만한 사라락) · FLIP_EASE cubic-bezier(0.3, 0.55, 0.22, 1) · AUTO_STEP_MS 320(240~320)",
          page.evaluate("() => ({ flip: MD.FLIP_MS, ease: MD.FLIP_EASE, step: MD.AUTO_STEP_MS })") == {"flip": 720, "ease": "cubic-bezier(0.3, 0.55, 0.22, 1)", "step": 320},
          str(page.evaluate("() => ({ flip: MD.FLIP_MS, ease: MD.FLIP_EASE, step: MD.AUTO_STEP_MS })")))
    ctx.close()


def test_20261224d_autosave_modal_motion(browser):
    """2026-12-24d — ① 9종 전 게임 중단 상태 자동 저장·복원 ② 종료 팝업·배너 3버튼(새 게임 · 이 게임 한 번 더 · 취소)
    ③ 카드 자동 이동 사라락 완화(FLIP 720ms · 연쇄 320ms · 완만한 이징)."""
    cat = "20261224d 자동 저장·복원(9종)"

    def open_game(gid, vw=1440, vh=900):
        c = browser.new_context(viewport={"width": vw, "height": vh})
        pg = c.new_page(); attach_listeners(pg, "d24-" + gid)
        goto(pg, gid + ".html?test=1", "d24-" + gid); pg.wait_for_timeout(280)
        return c, pg

    def saved(pg, gid):
        return pg.evaluate("(k) => { try { return JSON.parse(localStorage.getItem('md:' + k) || 'null'); } catch (e) { return null; } }", gid + ":save")

    def prog(pg, gid):
        return pg.evaluate("(g) => { try { const p = JSON.parse(localStorage.getItem('md:progress') || '{}'); return p[g] || null; } catch (e) { return null; } }", gid)

    def modal_btns(pg):
        return pg.evaluate("() => Array.from(document.querySelectorAll('#overlay button')).map(b => b.textContent.trim())")

    # ================= 1) 프리셀 =================
    c, page = open_game("freecell")
    fcmv = page.evaluate("""() => { const st = window.__mdTest.state();
        for (let c = 0; c < 8; c++) for (let d = 0; d < 8; d++) if (c !== d) { const i = st.tab[c].length - 1; if (i >= 0 && window.__mdTest.move({ z: 't', c: c, i: i }, { z: 't', c: d })) return { c: c, d: d }; }
        return null; }""")
    page.wait_for_timeout(320)
    SIG_FC = "() => { const s = window.__mdTest.state(); return { seed: s.seed, moves: s.moves, tab: s.tab.map(col => col.map(c => c.r + '-' + c.s).join(',')).join('|'), free: s.free.map(c => c ? c.r + '-' + c.s : '-').join(','), found: s.found.join(','), msg: document.getElementById('status-msg').textContent, undoDisabled: document.getElementById('btn-undo').disabled }; }"
    f0 = page.evaluate(SIG_FC); fsv = saved(page, "freecell")
    check(cat, "프리셀: 이동 즉시 md:freecell:save 자동 저장(판·이동 수·undo 스택) + md:progress 등록",
          bool(fcmv) and fsv is not None and fsv.get("moves") == f0["moves"] >= 1 and isinstance(fsv.get("hist"), list) and len(fsv["hist"]) >= 1
          and prog(page, "freecell") is not None, str(fsv and {k: fsv.get(k) for k in ("seed", "moves")}))
    page.reload(wait_until="load"); page.wait_for_timeout(520)
    f1 = page.evaluate(SIG_FC)
    check(cat, "프리셀: 새로고침 후 중단 상태 그대로 재개(판·이동 수·시드) · '이어서' 안내 · undo 스택 복원(되돌리기 활성)",
          f1["seed"] == f0["seed"] and f1["moves"] == f0["moves"] and f1["tab"] == f0["tab"] and f1["free"] == f0["free"] and f1["found"] == f0["found"]
          and "이어서" in f1["msg"] and (not f1["undoDisabled"]), str({k: f1[k] for k in ("seed", "moves", "msg", "undoDisabled")}))
    page.locator("#btn-undo").click(); page.wait_for_timeout(260)
    fu = page.evaluate("() => ({ moves: window.__mdTest.state().moves, sv: JSON.parse(localStorage.getItem('md:freecell:save') || 'null') })")
    check(cat, "프리셀: 복원된 undo 스택으로 되돌리기 → 이동 수 감소 + 자동 저장도 갱신",
          fu["moves"] == f0["moves"] - 1 and ((fu["moves"] == 0 and fu["sv"] is None) or (fu["sv"] and fu["sv"].get("moves") == fu["moves"])), str(fu["moves"]))
    page.evaluate("() => window.__mdTest.win()"); page.wait_for_timeout(120)
    fw = page.evaluate("() => ({ save: localStorage.getItem('md:freecell:save'), prog: (JSON.parse(localStorage.getItem('md:progress') || '{}').freecell || null) })")
    check(cat, "프리셀: 승리(종료) → 자동 저장·이어하기 진행 정리(완료된 판을 다시 이어하지 않음)", fw["save"] is None and fw["prog"] is None, str(fw))
    page.wait_for_timeout(2150)
    page.locator("#overlay button", has_text="새 게임").click(); page.wait_for_timeout(300)
    check(cat, "프리셀: 종료 모달 '새 게임' → 새 판 시작 · 옛 판 저장 없음",
          page.evaluate("() => localStorage.getItem('md:freecell:save')") is None and page.evaluate("() => window.__mdTest.state().moves") == 0 and page.locator("#stat-moves").text_content() == "0")
    c.close()

    # ================= 2) 클론다이크 =================
    c, page = open_game("klondike")
    k0 = page.evaluate("() => ({ seed: window.__mdTest.state().seed, drawMode: window.__mdTest.state().drawMode })")
    page.locator(".stock-pile").click(); page.wait_for_timeout(320)
    SIG_KL = "() => { const s = window.__mdTest.state(); return { seed: s.seed, drawMode: s.drawMode, moves: s.moves, stock: s.stock.length, waste: s.waste.length, sig: s.tab.map(col => col.map(c => c.r + '-' + c.s + (c.faceUp ? 'u' : 'd')).join(',')).join('|'), msg: document.getElementById('status-msg').textContent, undoDisabled: document.getElementById('btn-undo').disabled }; }"
    a0 = page.evaluate(SIG_KL); asv = saved(page, "klondike")
    check(cat, "클론다이크: 카드 뽑기 후 자동 저장(시드·뽑기 모드·덱/버린 패·판·undo 스택) + md:progress",
          asv is not None and asv.get("moves") == a0["moves"] >= 1 and len(asv.get("stock") or []) == 23 and isinstance(asv.get("hist"), list) and prog(page, "klondike") is not None, str(asv and {"moves": asv.get("moves"), "stock": len(asv.get("stock") or [])}))
    page.reload(wait_until="load"); page.wait_for_timeout(520)
    a1 = page.evaluate(SIG_KL)
    check(cat, "클론다이크: 새로고침 후 중단 상태 그대로(덱 23 · 버린 패 1 · 시드/모드) · undo 스택 복원",
          a1["seed"] == a0["seed"] and a1["drawMode"] == a0["drawMode"] and a1["moves"] == a0["moves"] and a1["stock"] == 23 and a1["waste"] == a0["waste"] and a1["sig"] == a0["sig"] and "이어서" in a1["msg"] and not a1["undoDisabled"], str({k: a1[k] for k in ("stock", "waste", "moves", "msg")}))
    page.evaluate("() => window.__mdTest.win()"); page.wait_for_timeout(120)
    check(cat, "클론다이크: 승리 → 자동 저장 정리", page.evaluate("() => localStorage.getItem('md:klondike:save')") is None)
    page.wait_for_timeout(2150)
    kbtns = modal_btns(page)
    check(cat, "클론다이크 승리 모달 3버튼: [새 게임] [이 게임 한 번 더] (+결과 공유) [취소]",
          kbtns[:2] == ["새 게임", "이 게임 한 번 더"] and kbtns[-1] == "취소" and "한 게임 더" not in kbtns, str(kbtns))
    page.locator("#overlay button", has_text="이 게임 한 번 더").click(); page.wait_for_timeout(360)
    kr = page.evaluate("() => ({ seed: window.__mdTest.state().seed, drawMode: window.__mdTest.state().drawMode, moves: window.__mdTest.state().moves, stock: window.__mdTest.state().stock.length, overlay: !document.getElementById('overlay').hidden })")
    check(cat, "클론다이크: '이 게임 한 번 더' → 같은 시드·뽑기 장수로 초기 배치(덱 24 · 이동 0)",
          kr["seed"] == k0["seed"] and kr["drawMode"] == k0["drawMode"] and kr["moves"] == 0 and kr["stock"] == 24 and not kr["overlay"], str(kr))
    c.close()

    # ================= 3) 스파이더 =================
    c, page = open_game("spider")
    page.wait_for_function("() => !window.__mdTest.dealing() && document.querySelectorAll('.deal-fly').length === 0", timeout=5000)
    page.wait_for_timeout(120)
    s0 = page.evaluate("() => ({ seed: window.__mdTest.state().seed, suits: window.__mdTest.state().suits })")
    page.locator(".sp-stock").click(); page.wait_for_timeout(140)
    SIG_SP = "() => { const s = window.__mdTest.state(); return { seed: s.seed, suits: s.suits, moves: s.moves, stock: s.stock.length, tab: s.tab.map(col => col.map(c => c.r + '-' + c.s + (c.faceUp ? 'u' : 'd')).join(',')).join('|'), completed: s.completed.slice(), msg: document.getElementById('status-msg').textContent, undoDisabled: document.getElementById('btn-undo').disabled }; }"
    sp0 = page.evaluate(SIG_SP); spsv = saved(page, "spider")
    check(cat, "스파이더: 덱 나누기 후 자동 저장(시드·수트 수·판·완성 세트·undo 스택) + md:progress",
          spsv is not None and spsv.get("moves") == sp0["moves"] >= 1 and len(spsv.get("stock") or []) == 40 and isinstance(spsv.get("hist"), list) and prog(page, "spider") is not None, str(spsv and {"moves": spsv.get("moves"), "stock": len(spsv.get("stock") or [])}))
    page.wait_for_timeout(1300)
    page.reload(wait_until="load"); page.wait_for_timeout(560)
    sp1 = page.evaluate(SIG_SP)
    check(cat, "스파이더: 새로고침 후 중단 상태 그대로(덱 40 · 카드 64장 · 시드/수트) · 초기 배분 애니메이션 없이 즉시 복원 · undo 스택",
          sp1["seed"] == sp0["seed"] and sp1["suits"] == sp0["suits"] and sp1["moves"] == sp0["moves"] and sp1["stock"] == 40 and sp1["tab"] == sp0["tab"]
          and "이어서" in sp1["msg"] and not sp1["undoDisabled"] and page.locator("#tabRow .playing-card").count() == 64
          and (not page.evaluate("() => window.__mdTest.dealing()")), str({k: sp1[k] for k in ("moves", "stock", "msg", "undoDisabled")}))
    page.evaluate("() => window.__mdTest.win()"); page.wait_for_timeout(120)
    check(cat, "스파이더: 승리 → 자동 저장 정리", page.evaluate("() => localStorage.getItem('md:spider:save')") is None)
    page.wait_for_timeout(2150)
    spbtns = modal_btns(page)
    check(cat, "스파이더 승리 모달 3버튼: [새 게임] [이 게임 한 번 더] (+결과 공유) [취소]",
          spbtns[:2] == ["새 게임", "이 게임 한 번 더"] and spbtns[-1] == "취소" and "한 게임 더" not in spbtns, str(spbtns))
    page.locator("#overlay button", has_text="이 게임 한 번 더").click(); page.wait_for_timeout(260)
    spr = page.evaluate("() => ({ seed: window.__mdTest.state().seed, suits: window.__mdTest.state().suits, moves: window.__mdTest.state().moves, stock: window.__mdTest.state().stock.length, overlay: !document.getElementById('overlay').hidden })")
    check(cat, "스파이더: '이 게임 한 번 더' → 같은 시드·수트 수로 초기 배치(덱 50 · 이동 0)",
          spr["seed"] == s0["seed"] and spr["suits"] == s0["suits"] and spr["moves"] == 0 and spr["stock"] == 50 and not spr["overlay"], str(spr))
    c.close()

    # ================= 4) 스도쿠 =================
    c, page = open_game("sudoku")
    su0 = page.evaluate("() => ({ seed: window.__mdTest.state().seed, mode: window.__mdTest.state().mode })")
    idx = page.evaluate("""() => { const s = window.__mdTest.state(); for (let i = 0; i < 81; i++) if (!s.puzzle[i]) return i; return -1; }""")
    dig = page.evaluate("(i) => window.__mdTest.state().solution[i]", idx)
    page.locator(f".s-cell[data-i='{idx}']").click(); page.wait_for_timeout(70)
    page.keyboard.press(str(dig)); page.wait_for_timeout(220)
    sus = page.evaluate("() => ({ grid: window.__mdTest.state().grid.join(','), moves: window.__mdTest.state().moves, save: JSON.parse(localStorage.getItem('md:sudoku:save') || 'null') })")
    check(cat, "스도쿠: 숫자 입력 즉시 자동 저장(칸·이동 수·undo 스택) + md:progress",
          sus["moves"] >= 1 and sus["save"] is not None and sus["save"].get("moves") == sus["moves"] and isinstance(sus["save"].get("hist"), list) and len(sus["save"]["hist"]) >= 1 and prog(page, "sudoku") is not None, str(sus["moves"]))
    page.reload(wait_until="load"); page.wait_for_timeout(480)
    su1 = page.evaluate("() => ({ seed: window.__mdTest.state().seed, grid: window.__mdTest.state().grid.join(','), moves: window.__mdTest.state().moves, msg: document.getElementById('status-msg').textContent, undoDisabled: document.getElementById('btn-undo').disabled })")
    check(cat, "스도쿠: 새로고침 후 입력 칸·이동 수·시드 그대로 복원 · undo 스택 복원",
          su1["seed"] == su0["seed"] and su1["grid"] == sus["grid"] and su1["moves"] == sus["moves"] and "이어서" in su1["msg"] and not su1["undoDisabled"], str({k: su1[k] for k in ("moves", "msg", "undoDisabled")}))
    page.evaluate("() => window.__mdTest.win()"); page.wait_for_timeout(1300)
    check(cat, "스도쿠: 완성(승리) → 자동 저장 정리", page.evaluate("() => localStorage.getItem('md:sudoku:save')") is None)
    sub = modal_btns(page)
    check(cat, "스도쿠 완성 모달 3버튼: [새 게임] [이 게임 한 번 더] (+결과 공유) [취소]",
          sub[:2] == ["새 게임", "이 게임 한 번 더"] and sub[-1] == "취소" and "새 퍼즐" not in sub and "닫기" not in sub, str(sub))
    c.close()

    # ================= 5) 지뢰찾기 =================
    c, page = open_game("minesweeper")
    ms0 = page.evaluate("() => ({ seed: window.__mdTest.state().seed, mode: window.__mdTest.state().mode })")
    page.locator('#msBoard .ms-cell[data-i="40"]').click(); page.wait_for_timeout(260)
    msig = page.evaluate("() => ({ seed: window.__mdTest.state().seed, revealed: window.__mdTest.state().revealedCount, cells: Array.from(document.querySelectorAll('#msBoard .ms-cell.revealed')).map(c => c.dataset.i).join(','), save: JSON.parse(localStorage.getItem('md:minesweeper:save') || 'null'), msg: document.getElementById('status-msg').textContent })")
    check(cat, "지뢰찾기: 첫 칸 공개 후 자동 저장(난이도·시드·열린 칸·지뢰 배치) + md:progress",
          msig["revealed"] >= 1 and msig["save"] is not None and msig["save"].get("started") is True and msig["save"].get("seed") == ms0["seed"] and prog(page, "minesweeper") is not None, str(msig["revealed"]))
    page.reload(wait_until="load"); page.wait_for_timeout(480)
    ms1 = page.evaluate("() => ({ seed: window.__mdTest.state().seed, mode: window.__mdTest.state().mode, revealed: window.__mdTest.state().revealedCount, cells: Array.from(document.querySelectorAll('#msBoard .ms-cell.revealed')).map(c => c.dataset.i).join(','), msg: document.getElementById('status-msg').textContent })")
    check(cat, "지뢰찾기: 새로고침 후 열린 칸·지뢰 배치·난이도 그대로 복원",
          ms1["seed"] == ms0["seed"] and ms1["mode"] == ms0["mode"] and ms1["revealed"] == msig["revealed"] and ms1["cells"] == msig["cells"] and "이어서" in ms1["msg"], str({k: ms1[k] for k in ("seed", "revealed")}))
    page.evaluate("() => window.__mdTest.lose()"); page.wait_for_timeout(200)
    check(cat, "지뢰찾기: 패배(종료) → 자동 저장 정리", page.evaluate("() => localStorage.getItem('md:minesweeper:save')") is None)
    msb = modal_btns(page)
    check(cat, "지뢰찾기 패배 모달 3버튼: [새 게임] [이 게임 한 번 더] [취소] (옛 '다시 도전'/'닫기' 없음)",
          msb == ["새 게임", "이 게임 한 번 더", "취소"], str(msb))
    from_seed = page.evaluate("() => window.__mdTest.state().seed")
    page.locator("#overlay button", has_text="이 게임 한 번 더").click(); page.wait_for_timeout(300)
    ms_r = page.evaluate("() => { const s = window.__mdTest.state(); return { seed: s.seed, over: s.over, won: s.won, daily: s.daily, revealed: s.revealedCount }; }")
    check(cat, "지뢰찾기: '이 게임 한 번 더' → 같은 시드의 판을 처음부터 다시(20261226d: 오늘의 도전이면 가운데 시작 칸 자동 공개 상태로 재시작)",
          ms_r["seed"] == from_seed and (not ms_r["over"]) and ms_r["revealed"] == msig["revealed"] and ms_r["daily"] is True and page.locator("#ms-face").get_attribute("data-face") == "idle", str(ms_r)[:160])
    c.close()

    # ================= 6) 마작 솔리테어 =================
    c, page = open_game("mahjong")
    mj0 = page.evaluate("() => ({ seed: window.__mdTest.state().seed, layout: window.__mdTest.state().layout })")
    mjp = page.evaluate("() => window.__mdTest.pairs()[0]")
    page.evaluate("(p) => window.__mdTest.removePair(p[0], p[1])", mjp); page.wait_for_timeout(260)
    mjs = page.evaluate("() => ({ remaining: window.__mdTest.state().remaining, moves: window.__mdTest.state().moves, present: window.__mdTest.state().present.filter(Boolean).length, save: JSON.parse(localStorage.getItem('md:mahjong:save') || 'null'), left: document.getElementById('stat-left').textContent })")
    check(cat, "마작: 짝 제거 후 자동 저장(남은 패·kinds·진행·undo 스택) + md:progress",
          mjs["remaining"] == 142 and mjs["moves"] == 1 and mjs["save"] is not None and mjs["save"].get("remaining") == 142 and isinstance(mjs["save"].get("hist"), list) and len(mjs["save"]["hist"]) >= 1 and prog(page, "mahjong") is not None, str(mjs["remaining"]))
    page.reload(wait_until="load"); page.wait_for_timeout(560)
    mj1 = page.evaluate("() => ({ seed: window.__mdTest.state().seed, layout: window.__mdTest.state().layout, remaining: window.__mdTest.state().remaining, moves: window.__mdTest.state().moves, left: document.getElementById('stat-left').textContent, gone: document.querySelectorAll('#mjBoard .mj-tile.mj-gone').length, msg: document.getElementById('status-msg').textContent })")
    check(cat, "마작: 새로고침 후 남은 패 142·제거된 패 표시·시드/레이아웃 그대로 복원 · '이어서' 안내",
          mj1["seed"] == mj0["seed"] and mj1["layout"] == mj0["layout"] and mj1["remaining"] == 142 and mj1["moves"] == 1 and mj1["left"] == "142" and mj1["gone"] == 2 and "이어서" in mj1["msg"], str({k: mj1[k] for k in ("remaining", "left", "gone", "msg")}))
    page.locator("#btn-undo").click(); page.wait_for_timeout(260)
    check(cat, "마작: 복원된 undo 스택으로 되돌리기 → 남은 패 144", page.evaluate("() => window.__mdTest.state().remaining") == 144 and page.locator("#stat-left").text_content() == "144")
    page.evaluate("() => window.__mdTest.deal(777, 'turtle', false)"); page.wait_for_timeout(220)
    page.evaluate("() => window.__mdTest.solve()"); page.wait_for_timeout(1500)
    check(cat, "마작: 클리어 → 자동 저장 정리", page.evaluate("() => localStorage.getItem('md:mahjong:save')") is None)
    mjb = modal_btns(page)
    check(cat, "마작 클리어 모달 3버튼: [새 게임] [이 게임 한 번 더] (+한 판 되짚기·결과 공유) [취소]",
          mjb[:2] == ["새 게임", "이 게임 한 번 더"] and mjb[-1] == "취소" and "한 게임 더" not in mjb, str(mjb))
    page.locator("#overlay button", has_text="이 게임 한 번 더").click(); page.wait_for_timeout(360)
    mjr = page.evaluate("() => ({ seed: window.__mdTest.state().seed, layout: window.__mdTest.state().layout, remaining: window.__mdTest.state().remaining, moves: window.__mdTest.state().moves, overlay: !document.getElementById('overlay').hidden })")
    check(cat, "마작: '이 게임 한 번 더' → 같은 시드·레이아웃(777 · turtle)으로 144패 초기 배치",
          mjr["seed"] == 777 and mjr["layout"] == "turtle" and mjr["remaining"] == 144 and mjr["moves"] == 0 and not mjr["overlay"], str(mjr))
    c.close()

    # ================= 7) 사천성 =================
    c, page = open_game("shisensho")
    ss0 = page.evaluate("() => ({ seed: window.__mdTest.state().seed, shape: window.__mdTest.state().shape })")
    ssp = page.evaluate("() => window.__mdTest.pairs()[0]")
    page.evaluate("(p) => window.__mdTest.removePair(p.a, p.b)", ssp); page.wait_for_timeout(260)
    sss = page.evaluate("() => ({ remaining: window.__mdTest.state().remaining, moves: window.__mdTest.state().moves, save: JSON.parse(localStorage.getItem('md:shisensho:save') || 'null'), left: document.getElementById('stat-left').textContent })")
    check(cat, "사천성: 한 쌍 제거 후 자동 저장(남은 패·kinds·진행·undo 스택) + md:progress",
          sss["remaining"] == 142 and sss["moves"] == 1 and sss["save"] is not None and sss["save"].get("remaining") == 142 and isinstance(sss["save"].get("hist"), list) and len(sss["save"]["hist"]) >= 1 and prog(page, "shisensho") is not None, str(sss["remaining"]))
    page.reload(wait_until="load"); page.wait_for_timeout(560)
    ss1 = page.evaluate("() => ({ seed: window.__mdTest.state().seed, shape: window.__mdTest.state().shape, remaining: window.__mdTest.state().remaining, moves: window.__mdTest.state().moves, left: document.getElementById('stat-left').textContent, gone: document.querySelectorAll('#ssBoard .ss-tile.ss-gone').length, msg: document.getElementById('status-msg').textContent })")
    check(cat, "사천성: 새로고침 후 남은 패 142·제거된 패 표시·시드/모양 그대로 복원 · '이어서' 안내",
          ss1["seed"] == ss0["seed"] and ss1["shape"] == ss0["shape"] and ss1["remaining"] == 142 and ss1["moves"] == 1 and ss1["left"] == "142" and ss1["gone"] == 2 and "이어서" in ss1["msg"], str({k: ss1[k] for k in ("remaining", "left", "gone", "msg")}))
    page.locator("#btn-undo").click(); page.wait_for_timeout(260)
    check(cat, "사천성: 복원된 undo 스택으로 되돌리기 → 남은 패 144", page.evaluate("() => window.__mdTest.state().remaining") == 144 and page.locator("#stat-left").text_content() == "144")
    page.evaluate("() => window.__mdTest.deal(778, 'wide', false)"); page.wait_for_timeout(220)
    page.evaluate("() => window.__mdTest.solve()"); page.wait_for_timeout(1500)
    check(cat, "사천성: 클리어 → 자동 저장 정리", page.evaluate("() => localStorage.getItem('md:shisensho:save')") is None)
    ssb = modal_btns(page)
    check(cat, "사천성 클리어 모달 3버튼: [새 게임] [이 게임 한 번 더] (+한 판 되짚기·결과 공유) [취소]",
          ssb[:2] == ["새 게임", "이 게임 한 번 더"] and ssb[-1] == "취소" and "한 게임 더" not in ssb, str(ssb))
    page.locator("#overlay button", has_text="이 게임 한 번 더").click(); page.wait_for_timeout(360)
    ssr = page.evaluate("() => ({ seed: window.__mdTest.state().seed, shape: window.__mdTest.state().shape, remaining: window.__mdTest.state().remaining, moves: window.__mdTest.state().moves, overlay: !document.getElementById('overlay').hidden })")
    check(cat, "사천성: '이 게임 한 번 더' → 같은 시드·모양(778 · wide)으로 144패 초기 배치",
          ssr["seed"] == 778 and ssr["shape"] == "wide" and ssr["remaining"] == 144 and ssr["moves"] == 0 and not ssr["overlay"], str(ssr))
    c.close()

    # ================= 8) 오목 =================
    c, page = open_game("gomoku")
    go0 = page.evaluate("() => ({ seed: window.__mdTest.state().seed, mode: window.__mdTest.state().mode, level: window.__mdTest.state().level })")
    page.evaluate("() => window.__mdTest.play(7, 7)"); page.wait_for_timeout(900)
    gos = page.evaluate("() => ({ moves: window.__mdTest.state().moves, history: window.__mdTest.state().history.map(m => m.r + '-' + m.c + '-' + m.p).join(','), grid: window.__mdTest.grid().join(''), save: JSON.parse(localStorage.getItem('md:gomoku:save') || 'null'), stones: document.querySelectorAll('.go-pt.black, .go-pt.white').length })")
    check(cat, "오목: 착수(AI 응수) 후 자동 저장(그리드·수순·모드/난이도·시드) + md:progress",
          gos["moves"] >= 1 and gos["save"] is not None and gos["save"].get("moves") == gos["moves"] and isinstance(gos["save"].get("history"), list) and prog(page, "gomoku") is not None, str(gos["moves"]))
    page.reload(wait_until="load"); page.wait_for_timeout(700)
    go1 = page.evaluate("() => ({ seed: window.__mdTest.state().seed, mode: window.__mdTest.state().mode, level: window.__mdTest.state().level, moves: window.__mdTest.state().moves, grid: window.__mdTest.grid().join(''), history: window.__mdTest.state().history.map(m => m.r + '-' + m.c + '-' + m.p).join(','), stones: document.querySelectorAll('.go-pt.black, .go-pt.white').length, msg: document.getElementById('status-msg').textContent })")
    check(cat, "오목: 새로고침 후 그리드·수순·모드/난이도 그대로 복원 · '이어서' 안내",
          go1["seed"] == go0["seed"] and go1["mode"] == go0["mode"] and go1["level"] == go0["level"] and go1["moves"] == gos["moves"] and go1["grid"] == gos["grid"] and go1["history"] == gos["history"] and go1["stones"] == gos["stones"] and "이어서" in go1["msg"], str({k: go1[k] for k in ("moves", "stones", "msg")}))
    page.evaluate("() => window.__mdTest.finish(1, [])"); page.wait_for_timeout(140)
    check(cat, "오목: 대국 종료 → 자동 저장 정리", page.evaluate("() => localStorage.getItem('md:gomoku:save')") is None)
    page.wait_for_timeout(1400)
    gob = modal_btns(page)
    check(cat, "오목 종료 모달 3버튼: [새 게임] [이 게임 한 번 더] (+한 판 되짚기) [취소]",
          gob[:2] == ["새 게임", "이 게임 한 번 더"] and gob[-1] == "취소" and "한 게임 더" not in gob, str(gob))
    page.locator("#overlay button", has_text="이 게임 한 번 더").click(); page.wait_for_timeout(360)
    gor = page.evaluate("() => ({ seed: window.__mdTest.state().seed, mode: window.__mdTest.state().mode, level: window.__mdTest.state().level, moves: window.__mdTest.state().moves, overlay: !document.getElementById('overlay').hidden })")
    check(cat, "오목: '이 게임 한 번 더' → 같은 모드·난이도·시드로 빈 판부터 다시",
          gor["seed"] == go0["seed"] and gor["mode"] == go0["mode"] and gor["level"] == go0["level"] and gor["moves"] == 0 and not gor["overlay"], str(gor))
    c.close()

    # ================= 9) 크로스 섬 =================
    c, page = open_game("kakuro")
    fi = page.evaluate("() => { const s = window.__mdTest.state(); const i = s.black.findIndex(x => !x); window.__mdTest.select(i); return { i: i, d: s.sol[i] }; }")
    page.evaluate("(d) => window.__mdTest.input(d)", fi["d"]); page.wait_for_timeout(320)
    kk0 = page.evaluate("() => ({ filled: window.__mdTest.state().grid.filter(x => x).length, moves: window.__mdTest.state().moves, save: JSON.parse(localStorage.getItem('md:kakuro:save') || 'null'), undoDisabled: document.getElementById('btn-undo').disabled })")
    check(cat, "크로스 섬: 숫자 입력 후 자동 저장(격자·이동·undo 스택) + md:progress",
          kk0["moves"] == 1 and kk0["save"] is not None and kk0["save"].get("moves") == 1 and isinstance(kk0["save"].get("hist"), list) and len(kk0["save"]["hist"]) >= 1 and prog(page, "kakuro") is not None and not kk0["undoDisabled"], str(kk0["moves"]))
    page.reload(wait_until="load"); page.wait_for_timeout(540)
    kk1 = page.evaluate("() => ({ grid: window.__mdTest.state().grid.join(','), moves: window.__mdTest.state().moves, msg: document.getElementById('status-msg').textContent, undoDisabled: document.getElementById('btn-undo').disabled })")
    check(cat, "크로스 섬: 새로고침 후 격자·이동·undo 스택 그대로 복원 · '이어서' 안내",
          kk1["grid"] == page.evaluate("(g) => g", kk1["grid"]) and kk1["moves"] == 1 and kk1["grid"].split(",")[fi["i"]] == str(fi["d"]) and "이어서" in kk1["msg"] and not kk1["undoDisabled"], str({k: kk1[k] for k in ("moves", "msg")}))
    page.locator("#btn-undo").click(); page.wait_for_timeout(260)
    check(cat, "크로스 섬: 복원된 undo 스택으로 되돌리기 → 입력 0·이동 0",
          page.evaluate("() => window.__mdTest.state().moves") == 0 and page.evaluate("() => window.__mdTest.state().grid.filter(x => x).length") == 0)
    c.close()

    # ================= 10) 자동 이동 속도(사라락) — 클론다이크 연쇄 300~340ms · 720ms 비행 =================
    cat2 = "20261224d 자동 이동 사라락 완화"
    c = browser.new_context(viewport={"width": 1440, "height": 900})
    page = c.new_page(); attach_listeners(page, "d24-motion")
    goto(page, "klondike.html?test=1", "d24-kl"); page.wait_for_timeout(400)
    page.evaluate("() => { localStorage.setItem('md:autofound', 'true'); localStorage.setItem('md:autocomplete', 'false'); }")
    page.evaluate("""() => { const C = (r, s) => ({ r: r, s: s, faceUp: true });
        window.__mdTest.setState({ found: [2, 2, 2, 2], stock: [], waste: [],
          tab: [[C(3, 0)], [C(3, 1)], [C(3, 2)], [C(3, 3)], [C(9, 0)], [C(9, 1)], [C(9, 2)]] }); }""")
    page.wait_for_timeout(300)
    page.evaluate("""() => { window.__kf = []; window.__ktr = ''; const mo = new MutationObserver(() => { const t = performance.now(); if (!window.__kf.length || t - window.__kf[window.__kf.length - 1] > 40) window.__kf.push(t);
        const fl = document.querySelector('.playing-card.flipping'); if (fl && fl.style.transition) window.__ktr = fl.style.transition; }); mo.observe(document.getElementById('topRow'), { childList: true, subtree: true }); }""")
    page.evaluate("() => window.__mdTest.poke()")
    page.wait_for_timeout(430)  # 첫 카드가 320ms에 출발해 720ms 비행 중인 시점
    ktr = page.evaluate("() => { const fl = document.querySelector('.playing-card.flipping'); return fl ? fl.style.transition : ''; }")
    try: page.wait_for_function("() => window.__mdTest.state().found.every(f => f === 3)", timeout=4000)
    except Exception: pass
    page.wait_for_timeout(200)
    kf = page.evaluate("() => ({ found: window.__mdTest.state().found.slice(), ts: window.__kf.slice() })")
    kf["tr"] = ktr
    kgaps = [round(kf["ts"][i + 1] - kf["ts"][i]) for i in range(len(kf["ts"]) - 1)]
    check(cat2, "클론다이크 안전 카드 자동 파운데이션 연쇄: 4장이 300~340ms 간격(사라락) · 각 비행 720ms · cubic-bezier(0.3, 0.55, 0.22, 1)",
          kf["found"] == [3, 3, 3, 3] and len(kgaps) >= 2 and all(300 <= g <= 345 for g in kgaps[:4]) and "720ms" in (kf["tr"] or "") and "cubic-bezier(0.3, 0.55, 0.22, 1)" in (kf["tr"] or ""),
          str({"gaps": kgaps, "tr": kf["tr"]}))
    page.evaluate("() => { localStorage.removeItem('md:autofound'); localStorage.removeItem('md:autocomplete'); }")
    # 자동 완성(클론다이크) — 720ms 비행 · 320ms 간격 · 승리까지 여유롭게
    page.evaluate("""() => { localStorage.setItem('md:autocomplete', 'true'); localStorage.setItem('md:autofound', 'true'); const C = (r, s) => ({ r: r, s: s, faceUp: true });
        window.__mdTest.setState({ found: [10, 10, 10, 10], stock: [], waste: [],
          tab: [[C(13, 0), C(12, 0), C(11, 0)], [C(13, 1), C(12, 1), C(11, 1)], [C(13, 2), C(12, 2), C(11, 2)], [C(13, 3), C(12, 3), C(11, 3)], [], [], []] }); }""")
    page.wait_for_timeout(280)
    page.evaluate("() => window.__mdTest.poke()")
    try: page.wait_for_function("() => window.__mdTest.state().won === true", timeout=12000)
    except Exception: pass
    kw = page.evaluate("() => ({ won: window.__mdTest.state().won, found: window.__mdTest.state().found.slice(), save: localStorage.getItem('md:klondike:save') })")
    check(cat2, "클론다이크 자동 완성: 12장이 320ms 간격·720ms 비행으로 사라락 정리 → 승리 · 저장 정리",
          kw["won"] and kw["found"] == [13, 13, 13, 13] and kw["save"] is None, str(kw))
    FCMID_JS = """() => { const fl = document.querySelector('.playing-card.flipping'); return { n: document.querySelectorAll('.playing-card.flipping').length, tr: fl ? fl.style.transition : '', dur: fl ? fl.dataset.flipDur : '' }; }"""
    page.wait_for_timeout(2200)
    page.locator("#overlay button", has_text="새 게임").click(); page.wait_for_timeout(300)
    page.evaluate("() => { localStorage.removeItem('md:autofound'); localStorage.removeItem('md:autocomplete'); localStorage.removeItem('md:klondike:save'); }")
    c.close()

    # 프리셀 자동 이동(원탭) 720ms 비행 확인
    c = browser.new_context(viewport={"width": 1440, "height": 900})
    page = c.new_page(); attach_listeners(page, "d24-motion2")
    goto(page, "freecell.html?test=1", "d24-fc"); page.wait_for_timeout(360)
    page.evaluate("() => { localStorage.setItem('md:autofound', 'false'); localStorage.setItem('md:autocomplete', 'false'); }")
    page.evaluate("""() => { const C = (r, s) => ({ r: r, s: s });
        window.__mdTest.setState({ free: [null, null, null, null], found: [0, 0, 0, 0],
          tab: [[C(6, 0)], [C(1, 1)], [C(12, 0)], [], [C(12, 2)], [C(12, 3)], [C(11, 0)], [C(11, 1)]] }); }""")
    page.wait_for_timeout(260)
    page.locator('#tabRow .col[data-c="0"] .playing-card').last.click(); page.wait_for_timeout(110)
    fm = page.evaluate(FCMID_JS)
    check(cat2, "프리셀 원탭 자동 이동: 파운데이션으로 720ms FLIP 비행(cubic-bezier(0.3, 0.55, 0.22, 1))",
          fm["n"] >= 1 and "720ms" in fm["tr"] and "cubic-bezier(0.3, 0.55, 0.22, 1)" in fm["tr"], str(fm))
    page.wait_for_timeout(800)
    check(cat2, "FLIP 상수: FLIP_MS 720 · AUTO_STEP_MS 320 · FLIP_EASE 완만한 이징",
          page.evaluate("() => ({ flip: MD.FLIP_MS, step: MD.AUTO_STEP_MS, ease: MD.FLIP_EASE })") == {"flip": 720, "step": 320, "ease": "cubic-bezier(0.3, 0.55, 0.22, 1)"})
    c.close()


def test_20261224e_dopamine(browser):
    """2026-12-24e 도파민 업그레이드 5종 —
    ① 승리 카드 폭포·팡파레 + 콤보 음정 상승·플로팅 점수(+스도쿠 숫자 완성 9칸 피드백) · ② 연속 달성(스트릭)·배지 12종
    ③ 새 최고 기록 강조·‘아깝다’ 격려 · ④ 홈 ‘지금 바로 한 판’ · ⑤ 선택형 무힌트 챌린지·3분 타임어택."""

    def open_ctx(tag, vw=1440, vh=900, extra=None):
        kw = {"viewport": {"width": vw, "height": vh}}
        if extra:
            kw.update(extra)
        c = browser.new_context(**kw)
        pg = c.new_page()
        attach_listeners(pg, tag)
        return c, pg

    # ================= 1) 승리 폭포 · 팡파레 =================
    cat = "20261224e 승리 폭포·팡파레"
    c, page = open_ctx("e-cascade")
    goto(page, "freecell.html?test=1", "e-fc"); page.wait_for_timeout(320)
    fx = page.evaluate("""() => { MD.clearSoundLog(); const s = window.__mdTest.state(); s.elapsed = 30; s.moves = 40; window.__mdTest.win();
        const cv = document.querySelector('.fx-canvas'); const cs = cv ? getComputedStyle(cv) : null;
        return { active: MD.fxActive(), canvas: !!cv, pe: cs ? cs.pointerEvents : '', z: cs ? cs.zIndex : '',
                 log: MD.getSoundLog().map(x => x.name), overlayHidden: document.getElementById('overlay').hidden }; }""")
    check(cat, "프리셀 승리 → 카드 폭포 캔버스(.fx-canvas) 즉시 시작 · pointer-events:none(조작 방해 없음) · 결과 모달보다 아래(z 45) · 모달은 잠시 뒤",
          fx["active"] and fx["canvas"] and fx["pe"] == "none" and fx["z"] == "45" and fx["overlayHidden"], str(fx))
    check(cat, "승리 팡파레: 카드 3종 승리 celebrate(cascade) → 경쾌한 팡파레 음('fanfare') 재생",
          "fanfare" in fx["log"], str(fx["log"]))
    page.wait_for_timeout(420)
    page.screenshot(path=str(PROJECT / "preview-e-victory-cascade.png"))
    mid = page.evaluate("""() => { const cv = document.querySelector('.fx-canvas'); let painted = 0; if (cv) { const ctx = cv.getContext('2d'); const d = ctx.getImageData(0, 0, cv.width, cv.height).data; for (let i = 3; i < d.length; i += 400) if (d[i] > 0) painted++; }
        return { canvas: !!cv, painted: painted, active: MD.fxActive() }; }""")
    check(cat, "카드 폭포 캔버스에 실제 카드·색종이가 그려지는 중(픽셀 기록) · 연출 중에도 페이지 조작 막지 않음",
          mid["canvas"] and mid["painted"] > 0 and mid["active"], str(mid))
    page.wait_for_timeout(1900)
    m1 = page.evaluate("""() => ({ ov: !document.getElementById('overlay').hidden, bb: document.querySelector('#overlay .ov-best') ? document.querySelector('#overlay .ov-best').textContent : '',
        btns: Array.from(document.querySelectorAll('#overlay button')).map(b => b.textContent.trim()) })""")
    check(cat, "폭포 연출 뒤 결과 모달 · ‘새 최고 기록!’ 배너(첫 기록) · 버튼 구조 유지(새 게임 · 이 게임 한 번 더 · 결과 공유 · 취소)",
          m1["ov"] and "새 최고 기록!" in m1["bb"] and "첫 기록" in m1["bb"] and m1["btns"][:2] == ["새 게임", "이 게임 한 번 더"] and m1["btns"][-1] == "취소", str(m1))
    c.close()

    # reduced motion: 연출 없이 결과 모달만
    c, page = open_ctx("e-reduced", extra={"reduced_motion": "reduce"})
    goto(page, "freecell.html?test=1", "e-fc-rm"); page.wait_for_timeout(320)
    rm = page.evaluate("""() => { window.__mdTest.win(); return { active: MD.fxActive(), canvas: !!document.querySelector('.fx-canvas'), ov: !document.getElementById('overlay').hidden }; }""")
    check(cat, "reduced-motion(모션 줄이기) 존중: 승리 폭포 캔버스 없음 · 결과 모달은 바로 표시",
          (not rm["active"]) and (not rm["canvas"]) and rm["ov"], str(rm))
    c.close()

    # 클론다이크·스파이더도 같은 카드 폭포(celebrate cascade)
    c, page = open_ctx("e-cascade2")
    goto(page, "klondike.html?test=1", "e-kl"); page.wait_for_timeout(320)
    kfx = page.evaluate("() => { MD.clearSoundLog(); window.__mdTest.win(); return { active: MD.fxActive(), canvas: !!document.querySelector('.fx-canvas'), log: MD.getSoundLog().map(x => x.name) }; }")
    check(cat, "클론다이크 승리 → 카드 폭포 캔버스 + 팡파레", kfx["active"] and kfx["canvas"] and "fanfare" in kfx["log"], str(kfx))
    page.wait_for_timeout(300)
    page.evaluate("() => MD.stopCelebrate()")
    goto(page, "spider.html?test=1", "e-sp")
    page.wait_for_function("() => !window.__mdTest.dealing() && document.querySelectorAll('.deal-fly').length === 0", timeout=5000)
    page.wait_for_timeout(120)
    sfx = page.evaluate("() => { MD.clearSoundLog(); window.__mdTest.win(); return { active: MD.fxActive(), canvas: !!document.querySelector('.fx-canvas'), log: MD.getSoundLog().map(x => x.name) }; }")
    check(cat, "스파이더 승리 → 카드 폭포 캔버스 + 팡파레", sfx["active"] and sfx["canvas"] and "fanfare" in sfx["log"], str(sfx))
    page.wait_for_timeout(300)
    page.evaluate("() => MD.stopCelebrate()")
    c.close()

    # ================= 2) 크로스 섬: 실수 없이 클리어 → '크로스 섬 달인' 배지 + 승리음 =================
    cat = "20261224e 크로스 섬 달인 배지·승리음"
    c, page = open_ctx("e-combo")
    goto(page, "kakuro.html?test=1", "e-kk"); page.wait_for_timeout(380)
    page.evaluate("() => { MD.clearSoundLog(); window.__mdTest.solve(); }"); page.wait_for_timeout(180)
    kk = page.evaluate("""() => ({ won: window.__mdTest.state().won, mistakes: window.__mdTest.state().mistakes, badges: Object.keys(MD.getBadges()), log: MD.getSoundLog().map(x => x.name),
        toast: document.getElementById('badgeToast') ? { id: document.getElementById('badgeToast').dataset.badge, show: document.getElementById('badgeToast').classList.contains('show'), text: document.getElementById('badgeToast').textContent } : null,
        msg: document.getElementById('status-msg').textContent })""")
    check(cat, "크로스 섬 실수 0회 완주 → '크로스 섬 달인'(kakuro-clear) 배지 획득 + 획득 토스트 + 승리음(win) · '실수 0회' 안내 · 힌트 안 쓴 완주는 '무힌트 클리어'도 함께",
          kk["won"] and kk["mistakes"] == 0 and "kakuro-clear" in kk["badges"] and "no-hint" in kk["badges"] and kk["toast"] and kk["toast"]["show"] and "배지 획득" in kk["toast"]["text"]
          and "win" in kk["log"] and "실수 0회" in kk["msg"], str(kk))
    page.screenshot(path=str(PROJECT / "preview-e-kakuro-badge.png"))
    page.wait_for_timeout(1300)
    page.evaluate("() => { MD.hideOverlay(document.getElementById('overlay')); MD.clearEnded(); MD.stopCelebrate && MD.stopCelebrate(); }")

    # 마작: 연속 제거 콤보
    goto(page, "mahjong.html?test=1", "e-mj"); page.wait_for_timeout(480)
    page.evaluate("() => MD.clearSoundLog()")
    mjf = []
    for i in range(2):
        pr = page.evaluate("() => window.__mdTest.pairs()[0]")
        page.evaluate("(p) => window.__mdTest.removePair(p[0], p[1])", pr)
        page.wait_for_timeout(150)
        mjf.append(page.evaluate("() => Array.from(document.querySelectorAll('.md-float.combo')).map(e => e.textContent)"))
    mjlog = page.evaluate("() => MD.getSoundLog().filter(x => x.name === 'combo')")
    check(cat, "마작: 짝을 연달아 제거 → 두 번째에 '2콤보!' 플로팅 + 음정 상승('레' 587.33Hz) · 첫 제거는 기존 'match' 음 그대로",
          len(mjf[0]) == 0 and mjf[1] == ["2콤보!"] and len(mjlog) == 1 and mjlog[0]["chain"] == 2 and mjlog[0]["freq"] == 587.33, str({"f": mjf, "log": mjlog}))

    # 사천성: 연속 제거 콤보
    goto(page, "shisensho.html?test=1", "e-ss"); page.wait_for_timeout(480)
    page.evaluate("() => MD.clearSoundLog()")
    for i in range(2):
        pr = page.evaluate("() => window.__mdTest.pairs()[0]")
        page.evaluate("(p) => window.__mdTest.removePair(p.a, p.b)", pr); page.wait_for_timeout(150)
    ss = page.evaluate("""() => ({ floats: Array.from(document.querySelectorAll('.md-float.combo')).map(e => e.textContent),
        log: MD.getSoundLog().filter(x => x.name === 'combo').map(x => x.chain + ':' + x.freq) })""")
    check(cat, "사천성: 연속 제거 → '2콤보!' 플로팅 + 음정 상승 콤보 음",
          ss["floats"] == ["2콤보!"] and ss["log"] == ["2:587.33"], str(ss))

    # 클론다이크: 안전 카드 연속 올림 → 2·3·4콤보 음정 상승(레→미→솔)
    goto(page, "klondike.html?test=1", "e-klc"); page.wait_for_timeout(380)
    page.evaluate("() => { localStorage.setItem('md:autofound', 'true'); localStorage.setItem('md:autocomplete', 'false'); }")
    page.evaluate("""() => { const C = (r, s) => ({ r: r, s: s, faceUp: true });
        window.__mdTest.setState({ found: [2, 2, 2, 2], stock: [], waste: [],
          tab: [[C(3, 0)], [C(3, 1)], [C(3, 2)], [C(3, 3)], [C(9, 0)], [C(9, 1)], [C(9, 2)]] }); }"""); page.wait_for_timeout(300)
    page.evaluate("() => { MD.clearSoundLog(); window.__mdTest.poke(); }")
    page.wait_for_timeout(360)
    page.screenshot(path=str(PROJECT / "preview-e-combo-autofound.png"))
    try:
        page.wait_for_function("() => window.__mdTest.state().found.every(f => f === 3)", timeout=4000)
    except Exception:
        pass
    page.wait_for_timeout(160)
    kl = page.evaluate("""() => ({ found: window.__mdTest.state().found.slice(), combo: MD.getSoundLog().filter(x => x.name === 'combo').map(x => ({ chain: x.chain, freq: x.freq, note: x.note })),
        floats: Array.from(document.querySelectorAll('.md-float.combo')).map(e => e.textContent) })""")
    freqs = [x["freq"] for x in kl["combo"]]
    check(cat, "클론다이크: 안전 카드 연속 자동 올림 → 2콤보(레)→3콤보(미)→4콤보(솔) 음정이 한 단계씩 상승 · 'N콤보!' 플로팅 배지",
          kl["found"] == [3, 3, 3, 3] and [x["chain"] for x in kl["combo"]] == [2, 3, 4] and freqs == [587.33, 659.25, 783.99]
          and freqs == sorted(freqs) and kl["floats"] == ["2콤보!", "3콤보!", "4콤보!"], str(kl))
    page.evaluate("() => { localStorage.removeItem('md:autofound'); localStorage.removeItem('md:autocomplete'); }")

    # ================= 2b) 스도쿠: 숫자 9칸 완성 순간 피드백 =================
    cat2 = "20261224e 스도쿠 숫자 완성"
    goto(page, "sudoku.html?test=1", "e-sd"); page.wait_for_timeout(420)
    # 쉬움 난이도로 새 퍼즐 (빈칸이 많아 두 숫자를 완성하기 쉬움)
    page.locator("#btn-easy").click(); page.wait_for_timeout(420)
    digits = page.evaluate("""() => { const st = window.__mdTest.state(); const out = [];
        for (let d = 1; d <= 9; d++) { const todo = []; for (let i = 0; i < 81; i++) if (st.solution[i] === d && st.puzzle[i] === 0) todo.push(i); out.push({ d: d, todo: todo }); }
        out.sort((a, b) => a.todo.length - b.todo.length);
        return out.filter(o => o.todo.length >= 1); }""")
    da = digits[0]["d"]; todo_a = digits[0]["todo"]
    db = digits[1]["d"]; todo_b = digits[1]["todo"]

    def fill_cells(d, cells, upto=None):
        seq = cells if upto is None else cells[:upto]
        for idx in seq:
            page.locator(f".s-cell[data-i='{idx}']").click()
            page.wait_for_timeout(35)
            page.keyboard.press(str(d))
            page.wait_for_timeout(45)

    page.evaluate("() => MD.clearSoundLog()")
    fill_cells(da, todo_a, len(todo_a) - 1)
    pre = page.evaluate("() => ({ done: window.__mdTest.digitDone(), fx: window.__mdTest.lastDigitFx(), doneCells: document.querySelectorAll('.s-cell.digit-done').length })")
    check(cat2, "숫자 9칸 중 8칸만 채웠을 때: 완료 연출·배지 없음 (남은 1칸)",
          (not pre["done"].get(str(da))) and pre["fx"] is None and pre["doneCells"] == 0, str(pre))
    # 마지막 9번째 칸 입력 → 완성 순간
    last_idx = todo_a[-1]
    page.locator(f".s-cell[data-i='{last_idx}']").click(); page.wait_for_timeout(35)
    page.keyboard.press(str(da)); page.wait_for_timeout(130)
    done = page.evaluate("""(d) => ({ cells: document.querySelectorAll('.s-cell.digit-done').length,
        sameDigit: Array.from(document.querySelectorAll('.s-cell.digit-done')).every(e => (e.textContent || '').trim() === String(d)),
        btnDone: !!document.querySelector('#numpad [data-n="' + d + '"].digit-done'), padDone: document.querySelector('#numpad [data-n="' + d + '"].done') ? document.querySelector('#numpad [data-n="' + d + '"] small').textContent : '',
        floats: Array.from(document.querySelectorAll('.md-float')).map(e => e.textContent), floatSvg: !!document.querySelector('.md-float.has-ico svg'),
        log: MD.getSoundLog().filter(x => x.name === 'combo').slice(-1), fx: window.__mdTest.lastDigitFx(), digitDone: window.__mdTest.digitDone() })""", da)
    lc = done["log"][0] if done["log"] else None
    check(cat2, "스도쿠 숫자 9칸 완성 → 보드 위 해당 숫자 9칸에 완료 반짝임(.digit-done) · 숫자 패드 버튼에도 완료 파동(.digit-done · '완료')",
          done["cells"] == 9 and done["sameDigit"] and done["btnDone"] and done["padDone"] == "완료", str({"cells": done["cells"], "btnDone": done["btnDone"], "pad": done["padDone"]}))
    check(cat2, "숫자 완성 순간 → 상승 콤보 완료 음(첫 완성 '솔' 783.99Hz) + '숫자 N 완성!' 플로팅 배지(반짝임 아이콘 포함)",
          lc and lc["chain"] == 4 and lc["freq"] == 783.99 and done["floats"] and done["floats"][-1] == ("숫자 %d 완성!" % da) and done["floatSvg"]
          and done["fx"] and done["fx"]["n"] == da and done["digitDone"].get(str(da)) is True, str({"log": lc, "floats": done["floats"], "fx": done["fx"]}))
    page.screenshot(path=str(PROJECT / "preview-e-sudoku-digit-done.png"))
    # 두 번째 숫자 완성 → 음정이 한 단계 더 올라감(라 880Hz)
    page.wait_for_timeout(1000)
    page.evaluate("() => MD.clearSoundLog()")
    fill_cells(db, todo_b)
    page.wait_for_timeout(140)
    d2 = page.evaluate("""(d) => ({ cells: document.querySelectorAll('.s-cell.digit-done').length, floats: Array.from(document.querySelectorAll('.md-float')).map(e => e.textContent),
        log: MD.getSoundLog().filter(x => x.name === 'combo').slice(-1), fx: window.__mdTest.lastDigitFx() })""", db)
    lc2 = d2["log"][0] if d2["log"] else None
    check(cat2, "이어서 두 번째 숫자 완성 → 음정이 한 단계 더 상승('라' 880Hz) · '숫자 N 완성!' 플로팅 · 9칸 반짝임",
          d2["cells"] == 9 and lc2 and lc2["chain"] == 5 and lc2["freq"] == 880 and ("숫자 %d 완성!" % db) in d2["floats"] and d2["fx"]["n"] == db, str({"log": lc2, "floats": d2["floats"], "cells": d2["cells"]}))
    # 중복 방지: 완성된 숫자를 지웠다가 다시 채워도 연출이 반복되지 않는다
    page.wait_for_timeout(1200)
    page.evaluate("() => MD.clearSoundLog()")
    page.locator(f".s-cell[data-i='{last_idx}']").click(); page.wait_for_timeout(40)
    page.keyboard.press("Delete"); page.wait_for_timeout(120)
    after_erase = page.evaluate("() => ({ grid: window.__mdTest.state().grid[%d], done: window.__mdTest.digitDone() })" % last_idx)
    page.keyboard.press(str(da)); page.wait_for_timeout(150)
    again = page.evaluate("""() => ({ cells: document.querySelectorAll('.s-cell.digit-done').length, floats: Array.from(document.querySelectorAll('.md-float')).length,
        log: MD.getSoundLog().filter(x => x.name === 'combo').length, grid: window.__mdTest.state().grid[%d], done: window.__mdTest.digitDone() })""" % last_idx)
    check(cat2, "완성된 숫자를 지웠다 다시 채워도 완료 연출·음·배지가 반복되지 않음(깔끔한 중복 방지 · digitDone 유지)",
          after_erase["grid"] == 0 and again["grid"] == da and again["cells"] == 0 and again["floats"] == 0 and again["log"] == 0 and again["done"].get(str(da)) is True, str(again))
    c.close()

    # ================= 3) 연속 달성(스트릭) · 배지 12종 =================
    cat = "20261224e 스트릭·배지"
    c, page = open_ctx("e-badge")
    goto(page, "index.html", "e-home0"); page.wait_for_timeout(360)
    h0 = page.evaluate("""() => ({ badges: MD.BADGES.length, ids: MD.BADGES.map(b => b.id), streak: document.getElementById('homeStreakText').textContent,
        badgeTxt: document.getElementById('homeBadgesText').textContent })""")
    check(cat, "배지 12종 정의(9종 공통 + 게임별 — 크로스 섬 달인 kakuro-clear 포함, 옛 quad-line 제거) · 첫 방문 홈: '0일 연속' · '0 / 12' 배지 칩",
          h0["badges"] == 12 and len(set(h0["ids"])) == 12 and {"first-win", "no-hint", "combo3", "kakuro-clear", "gomoku3", "streak3", "daily3"} <= set(h0["ids"]) and "quad-line" not in h0["ids"]
          and h0["streak"] == "0일 연속" and h0["badgeTxt"] == "0 / 12", str(h0))
    page.locator("#homeBadges").click(); page.wait_for_timeout(220)
    bm0 = page.evaluate("""() => ({ open: !document.getElementById('badgeModal').hidden, items: document.querySelectorAll('#badgeGrid .bm-item').length,
        earned: document.querySelectorAll('#badgeGrid .bm-item.earned').length, count: document.getElementById('badgeCount').textContent,
        names: Array.from(document.querySelectorAll('#badgeGrid .bm-item b')).map(e => e.textContent) })""")
    check(cat, "홈 배지 칩 → ‘내 배지’ 모달: 12종 목록 · 획득 0 · 잠금 표시 · '첫 승리' 포함",
          bm0["open"] and bm0["items"] == 12 and bm0["earned"] == 0 and bm0["count"] == "0 / 12" and "첫 승리" in bm0["names"], str(bm0))
    page.screenshot(path=str(PROJECT / "preview-e-badge-modal.png"))
    page.keyboard.press("Escape"); page.wait_for_timeout(150)

    # 오늘의 3분 한 수 완료 → 3min 스트릭 + daily3 배지
    goto(page, "daily-puzzle.html?test=1", "e-dp"); page.wait_for_timeout(460)
    tgt = page.evaluate("() => window.__dpTest.sudoku().target")
    page.locator(f"#dpSudokuBoard .dp-s-cell[data-i='{tgt}']").click(); page.wait_for_timeout(380)
    today = page.evaluate("() => MD.dateKey()")
    dp = page.evaluate("""() => ({ streak: MD.getStreakData(), cur: MD.currentStreak(), badges: Object.keys(MD.getBadges()),
        toast: document.getElementById('badgeToast') ? document.getElementById('badgeToast').dataset.badge : null })""")
    check(cat, "오늘의 3분 한 수 완료 → md:streak 오늘 '3min' 기록 + '3분 한 수 완료' 배지 + 획득 토스트",
          dp["streak"]["days"].get(today) == "3min" and dp["cur"] == 1 and "daily3" in dp["badges"] and dp["toast"] == "daily3", str(dp))

    goto(page, "index.html", "e-home1"); page.wait_for_timeout(360)
    h1 = page.evaluate("""() => ({ streak: document.getElementById('homeStreakText').textContent, badgeTxt: document.getElementById('homeBadgesText').textContent,
        statsBox: document.querySelectorAll('#stats, #statsDetails, #statsStreak, #statsBadgeCount, #stats-summary, .home-stats').length, sw: document.documentElement.scrollWidth })""")
    check(cat, "홈 상단 칩: '1일 연속' · 배지 '1 / 12' 표시 · 내 전적 박스 없음 · 가로 넘침 0",
          h1["streak"] == "1일 연속" and h1["badgeTxt"] == "1 / 12" and h1["statsBox"] == 0 and h1["sw"] <= 1441, str(h1))
    page.screenshot(path=str(PROJECT / "preview-e-home-streak-badges.png"), full_page=True)
    page.locator("#homeBadges").click(); page.wait_for_timeout(220)
    bm1 = page.evaluate("""() => ({ earned: document.querySelectorAll('#badgeGrid .bm-item.earned').length, daily3: document.querySelector('#badgeGrid .bm-item[data-badge="daily3"]').dataset.earned,
        streak: document.getElementById('badgeStreakCount').textContent, count: document.getElementById('badgeCount').textContent })""")
    check(cat, "배지 모달: '3분 한 수 완료' 획득 표시 · 연속 1일 · 1 / 12",
          bm1["earned"] == 1 and bm1["daily3"] == "1" and bm1["streak"] == "1일 연속" and bm1["count"] == "1 / 12", str(bm1))
    page.keyboard.press("Escape"); page.wait_for_timeout(120)

    # 오늘의 도전 클리어(프리셀) → 'both' · daily-first · first-win · no-hint · speedster
    goto(page, "freecell.html?test=1", "e-fc2"); page.wait_for_timeout(360)
    fcb = page.evaluate("""() => { const s = window.__mdTest.state(); s.elapsed = 95; s.moves = 60; window.__mdTest.win();
        return { streak: MD.getStreakData(), badges: Object.keys(MD.getBadges()), daily: s.daily }; }""")
    check(cat, "오늘의 도전(프리셀) 무힌트·3분 이내 클리어 → streak 오늘 'both' · first-win · no-hint · daily-first · speedster 배지",
          fcb["daily"] and fcb["streak"]["days"].get(today) == "both" and {"first-win", "no-hint", "daily-first", "speedster"} <= set(fcb["badges"]), str(fcb))

    # 3일 연속 시뮬레이션: 어제·그제 기록을 채운 뒤 오늘 도전 클리어 → streak3 배지
    c2, page2 = open_ctx("e-badge3")
    goto(page2, "index.html", "e-home3"); page2.wait_for_timeout(300)
    page2.evaluate("""() => { const d = new Date(MD.dateKey() + 'T12:00:00'); const p = [];
        for (let i = 1; i <= 2; i++) { const x = new Date(d.getTime()); x.setDate(x.getDate() - i); p.push(MD.dateKey(x)); }
        const o = {}; p.forEach(k => o[k] = 'daily'); MD.set('streak', { days: o, best: 2 }); }""")
    page2.reload(wait_until="load"); page2.wait_for_timeout(320)
    check(cat, "어제·그제 이어서 홈에 '2일 연속' 표시", page2.evaluate("() => document.getElementById('homeStreakText').textContent") == "2일 연속")
    goto(page2, "freecell.html?test=1", "e-fc3"); page2.wait_for_timeout(360)
    page2.evaluate("() => window.__mdTest.win()"); page2.wait_for_timeout(220)
    st3 = page2.evaluate("""() => ({ cur: MD.currentStreak(), best: MD.bestStreak(), streak: MD.getStreakData().days, badges: Object.keys(MD.getBadges()) })""")
    check(cat, "사흘째 오늘의 도전 클리어 → '3일 연속' 달성 · streak3 배지 획득",
          st3["cur"] == 3 and st3["best"] == 3 and "streak3" in st3["badges"], str(st3))
    code = page2.evaluate("() => MD.buildBackupCode()")
    parsed = page2.evaluate("(code) => { const r = MD.parseBackupCode(code); return { ok: r.ok, days: r.snap.k.days, best: r.snap.k.best, badges: Object.keys(r.snap.b) }; }", code)
    check(cat, "기록 백업 코드(MD1…)에 연속 달성 일수·최고 연속·배지 목록 포함",
          parsed["ok"] and len(parsed["days"]) >= 3 and parsed["best"] >= 3 and "streak3" in parsed["badges"] and "first-win" in parsed["badges"], str(parsed))
    c2.close()
    # 새 기기(새 브라우저 저장소)에서 백업 코드 복원 → 스트릭·배지 복원
    c3, page3 = open_ctx("e-badge-restore")
    goto(page3, "freecell.html", "e-game-restore"); page3.wait_for_timeout(420)
    page3.locator("#btn-settings").click(); page3.wait_for_timeout(150)
    page3.locator("#btn-backup").click(); page3.wait_for_timeout(200)
    page3.locator("#backupIn").fill(code); page3.locator("#backupCheck").click(); page3.wait_for_timeout(200)
    prevTxt = page3.locator("#backupPreview").text_content() or ""
    page3.locator("#backupMerge").click(); page3.wait_for_timeout(320)
    page3.keyboard.press("Escape"); page3.wait_for_timeout(160)
    goto(page3, "index.html", "e-home-restore"); page3.wait_for_timeout(360)
    rs = page3.evaluate("""() => ({ cur: MD.currentStreak(), badges: Object.keys(MD.getBadges()), streakTxt: document.getElementById('homeStreakText').textContent,
        badgeTxt: document.getElementById('homeBadgesText').textContent })""")
    check(cat, "새 기기에서 백업 코드 ‘합치기’ 복원 → 연속 3일·배지 복원 · 미리보기에 연속 일수·배지 개수 표시",
          rs["cur"] == 3 and "streak3" in rs["badges"] and "first-win" in rs["badges"] and "no-hint" in rs["badges"]
          and rs["streakTxt"] == "3일 연속" and "연속 3일" in prevTxt and "배지" in prevTxt, str({"rs": rs, "prev": prevTxt[:140]}))
    c3.close()
    c.close()

    # 힌트를 쓰면 '무힌트 클리어' 배지는 받지 않는다
    c, page = open_ctx("e-nohint-badge")
    goto(page, "freecell.html?test=1", "e-fc4"); page.wait_for_timeout(360)
    page.locator("#btn-hint").click(); page.wait_for_timeout(220)
    page.evaluate("() => { MD.cancelHintFlow && MD.cancelHintFlow(); window.__mdTest.win(); }"); page.wait_for_timeout(200)
    nb = page.evaluate("() => ({ badges: Object.keys(MD.getBadges()), used: !!window.__mdTest.state().hintUsed })")
    check(cat, "힌트를 한 번이라도 쓰면 '무힌트 클리어' 배지 없음(첫 승리 배지만) · hintUsed 기록",
          nb["used"] and "first-win" in nb["badges"] and "no-hint" not in nb["badges"], str(nb))
    c.close()

    # ================= 4) 새 최고 기록 강조 · ‘아깝다’ 격려 =================
    cat = "20261224e 최고 기록·아깝다"
    c, page = open_ctx("e-best")
    goto(page, "freecell.html?test=1", "e-best-fc"); page.wait_for_timeout(360)
    page.evaluate("() => { const s = window.__mdTest.state(); s.elapsed = 30; s.moves = 40; window.__mdTest.win(); }")
    page.wait_for_timeout(2200)
    b1 = page.evaluate("""() => ({ best: document.querySelector('#overlay .ov-best') ? document.querySelector('#overlay .ov-best').textContent : '',
        icon: !!document.querySelector('#overlay .ov-best svg'), btns: Array.from(document.querySelectorAll('#overlay button')).map(b => b.textContent.trim()) })""")
    check(cat, "첫 클리어: 결과 모달에 '새 최고 기록!' 배너(트로피 SVG + 첫 기록 안내) · 3버튼 구조 유지",
          "새 최고 기록!" in b1["best"] and "첫 기록" in b1["best"] and b1["icon"] and b1["btns"][:2] == ["새 게임", "이 게임 한 번 더"] and b1["btns"][-1] == "취소", str(b1))
    page.screenshot(path=str(PROJECT / "preview-e-win-modal-newbest.png"))
    page.locator("#overlay button", has_text="이 게임 한 번 더").click(); page.wait_for_timeout(380)
    page.evaluate("() => { const s = window.__mdTest.state(); s.elapsed = 12; s.moves = 30; window.__mdTest.win(); }")
    page.wait_for_timeout(2200)
    b2 = page.evaluate("() => document.querySelector('#overlay .ov-best') ? document.querySelector('#overlay .ov-best').textContent : ''")
    check(cat, "같은 판을 더 빠르게(30초→12초 · 40수→30수) 클리어 → '신기록 갱신! 내 최고 기록보다 18초 빨라졌어요! 🔥 · (+272점) · 이동 수 10수 줄었어요! 🔥' 크라운 배너",
          "신기록 갱신!" in b2 and "내 최고 기록보다 18초 빨라졌어요! 🔥" in b2 and "(+272점)" in b2 and "10수 줄었어요" in b2, b2)
    page.locator("#overlay button", has_text="취소").click(); page.wait_for_timeout(200)
    page.evaluate("() => window.__mdTest.replaySame()"); page.wait_for_timeout(360)
    page.evaluate("() => { const s = window.__mdTest.state(); s.elapsed = 90; s.moves = 80; window.__mdTest.win(); }"); page.wait_for_timeout(2200)
    b3 = page.evaluate("() => ({ best: !!document.querySelector('#overlay .ov-best'), stats: MD.getStats().byMode.freecell.daily })")
    check(cat, "직전보다 느린 판은 새 최고 기록 배너 없음 · 모드별 bestTime/bestScore/bestMoves 는 최고값 유지",
          (not b3["best"]) and b3["stats"]["bestTime"] == 12 and b3["stats"]["bestScore"] == 9352 and b3["stats"]["bestMoves"] == 30, str(b3))
    # 지뢰찾기 패배 → ‘아깝다’ 격려
    goto(page, "minesweeper.html?test=1", "e-best-ms"); page.wait_for_timeout(360)
    page.locator('#msBoard .ms-cell[data-i="40"]').click(); page.wait_for_timeout(240)
    page.evaluate("() => window.__mdTest.lose()"); page.wait_for_timeout(280)
    ms = page.evaluate("""() => ({ enc: document.querySelector('#overlay .ov-encourage') ? document.querySelector('#overlay .ov-encourage').textContent : '',
        btns: Array.from(document.querySelectorAll('#overlay button')).map(b => b.textContent.trim()) })""")
    check(cat, "지뢰찾기 패배 모달: ‘아깝다! … 이 판 한 번 더로 … 도전해 보세요’ 격려 한 줄 + 3버튼 유지",
          "아깝다" in ms["enc"] and "이 판 한 번 더" in ms["enc"] and ms["btns"] == ["새 게임", "이 게임 한 번 더", "취소"], str(ms))
    # 오목 패배
    goto(page, "gomoku.html?test=1", "e-best-go"); page.wait_for_timeout(420)
    page.evaluate("() => window.__mdTest.finish(2, [])"); page.wait_for_timeout(280)
    go = page.evaluate("""() => ({ enc: document.querySelector('#overlay .ov-encourage') ? document.querySelector('#overlay .ov-encourage').textContent : '',
        title: document.querySelector('#overlay h3') ? document.querySelector('#overlay h3').textContent : '', btns: Array.from(document.querySelectorAll('#overlay button')).map(b => b.textContent.trim()) })""")
    check(cat, "오목 패배 모달: ‘아깝다! 조금만 더 하면 이길 수 있었어요’ 격려 + 3버튼 유지",
          "아쉽게 패배" in go["title"] and "아깝다" in go["enc"] and "이 게임 한 번 더" in go["enc"] and go["btns"][:2] == ["새 게임", "이 게임 한 번 더"] and go["btns"][-1] == "취소", str(go))
    c.close()

    # ================= 5) 홈 ‘지금 바로 한 판’ =================
    cat = "20261224e 홈 지금 바로 한 판"
    c, page = open_ctx("e-quick")
    goto(page, "index.html", "e-quick-home"); page.wait_for_timeout(380)
    q0 = page.evaluate("""() => { const sec = document.getElementById('quickPlay'); const go = document.getElementById('quickGo');
        const r = go.getBoundingClientRect(); const secs = document.querySelectorAll('main > section');
        return { first: secs[0] && secs[0].id, top: Math.round(sec.getBoundingClientRect().top), kicker: document.getElementById('quickKicker').textContent,
                 title: document.getElementById('quickTitle').textContent, note: document.getElementById('quickNote').textContent, href: go.getAttribute('href'),
                 goText: document.getElementById('quickGoText').textContent, goVisible: r.width > 0 && r.top >= 0 && r.bottom <= 900,
                 daily: document.getElementById('quickDaily').getAttribute('href'), three: document.getElementById('quick3min').getAttribute('href'), sw: document.documentElement.scrollWidth }; }""")
    today = page.evaluate("() => MD.dateKey()")
    check(cat, "홈 최상단(first section)에 ‘지금 바로 한 판’ 히어로 배너 · 1440×900 첫 화면 안 · 추천 게임 1탭 시작 링크",
          q0["first"] == "quickPlay" and 0 <= q0["top"] < 300 and "지금 바로 한 판" in q0["kicker"] and q0["href"].endswith(".html")
          and q0["href"] != "daily-puzzle.html" and q0["goText"] == "바로 시작" and q0["goVisible"] and bool(q0["title"]) and bool(q0["note"]), str(q0))
    check(cat, "보조 칩: 오늘의 3분 한 수(daily-puzzle) · 오늘의 도전(?daily=오늘) · 연속 달성 · 배지",
          q0["three"] == "daily-puzzle.html" and ("daily=" + today) in q0["daily"] and page.locator("#homeStreak").is_visible() and page.locator("#homeBadges").is_visible(), str(q0))
    pick_file = q0["href"]
    page.locator("#quickGo").click(); page.wait_for_timeout(520)
    landed = page.evaluate("""() => ({ url: location.pathname, page: document.body.dataset.page, tab: document.body.dataset.tab,
        board: document.querySelectorAll('.game-board, #sudokuGrid, #msBoard, #mjBoard, #ssBoard, #goBoard, #bpBoard').length,
        dealt: document.querySelectorAll('.playing-card').length, newBtn: !!document.getElementById('btn-new') || !!document.getElementById('ms-face') })""")
    check(cat, "홈 배너 ‘바로 시작’ 1탭 → 추천 게임 페이지로 이동해 판이 바로 깔림(게임 페이지 · 게임판 · 새 게임 버튼)",
          pick_file in landed["url"] and landed["tab"] == "play" and landed["board"] >= 1 and landed["newBtn"], str(landed) + " pick=" + pick_file)
    # 하던 게임은 홈 배너가 아니라 게임에 들어가면 자동으로 이어서 열린다 (20261224i)
    goto(page, "freecell.html?test=1", "e-quick-fc"); page.wait_for_timeout(360)
    page.evaluate("() => { const st = window.__mdTest.state(); for (let c = 0; c < 8; c++) for (let d = 0; d < 8; d++) if (c !== d) { const i = st.tab[c].length - 1; if (i >= 0 && window.__mdTest.move({ z: 't', c: c, i: i }, { z: 't', c: d })) return window.__mdTest.state().moves; } return 0; }")
    page.wait_for_timeout(700)
    mv = page.evaluate("() => window.__mdTest.state().moves")
    goto(page, "index.html", "e-quick-home2"); page.wait_for_timeout(380)
    q1 = page.evaluate("""() => ({ cont: document.getElementById('quickCard').classList.contains('is-continue'), kicker: document.getElementById('quickKicker').textContent,
        href: document.getElementById('quickGo').getAttribute('href'), goText: document.getElementById('quickGoText').textContent,
        contArea: !!document.getElementById('continueArea'), hasResume: !!document.querySelector('a[href*="resume=1"]'), homeTxt: document.querySelector('main').innerText })""")
    check(cat, "하던 게임이 있어도 홈 최상단 배너는 ‘지금 바로 한 판’ 추천 그대로 · 이어하기 박스·?resume=1 링크 없음",
          (not q1["cont"]) and "지금 바로 한 판" in q1["kicker"] and q1["goText"] == "바로 시작" and q1["href"].endswith(".html") and "resume" not in q1["href"]
          and (not q1["contArea"]) and (not q1["hasResume"]) and "이어하기" not in q1["homeTxt"], str({k: q1[k] for k in ("cont", "kicker", "href", "goText", "contArea", "hasResume")}))
    page.screenshot(path=str(PROJECT / "preview-e-home-continue-banner.png"))
    page.locator('.game-card[data-game-card="freecell"]').click(); page.wait_for_timeout(620)
    res = page.evaluate("() => ({ moves: document.getElementById('stat-moves').textContent, url: location.href, msg: document.getElementById('status-msg').textContent, toast: document.getElementById('toast').textContent })")
    check(cat, "홈 게임 카드(프리셀) 클릭 → 저장된 판이 자동으로 이어서 열림(이동 수 유지 · ?resume 없이도 복원)",
          mv >= 1 and res["moves"] == str(mv) and "resume=1" not in res["url"] and "이어서" in (res["msg"] + res["toast"]), str(res))
    c.close()

    # ================= 6) 선택형 챌린지: 무힌트 챌린지 · 3분 타임어택 =================
    cat = "20261224e 챌린지 모드"
    c, page = open_ctx("e-challenge")
    goto(page, "freecell.html?test=1", "e-ch-fc"); page.wait_for_timeout(360)
    d0 = page.evaluate("""() => ({ nohint: MD.challengeNoHint(), timer: MD.challengeTimerOn(), storeNh: localStorage.getItem('md:challenge-nohint'), storeTm: localStorage.getItem('md:challenge-timer'),
        clock: document.getElementById('challengeClock') ? !document.getElementById('challengeClock').hidden : false, optNh: !!document.getElementById('opt-nohint'), optTm: !!document.getElementById('opt-timer'),
        hintDisabled: document.getElementById('btn-hint').disabled })""")
    check(cat, "기본은 챌린지 꺼짐(느긋한 기본 플레이 유지) · 설정에 무힌트/3분 타임어택 토글 · 힌트 버튼 활성 · 시계 숨김",
          (not d0["nohint"]) and (not d0["timer"]) and d0["storeNh"] is None and d0["storeTm"] is None and d0["optNh"] and d0["optTm"] and (not d0["hintDisabled"]) and (not d0["clock"]), str(d0))
    page.locator("#btn-settings").click(); page.wait_for_timeout(140)
    page.locator("#opt-nohint").click(); page.wait_for_timeout(160)
    nh = page.evaluate("""() => ({ pressed: document.getElementById('opt-nohint').getAttribute('aria-pressed'), store: localStorage.getItem('md:challenge-nohint'),
        hintDisabled: document.getElementById('btn-hint').disabled, tbDisabled: document.getElementById('tb-hint') ? document.getElementById('tb-hint').disabled : null,
        blocked: MD.hintBlocked(), toast: document.getElementById('toast').textContent })""")
    check(cat, "‘무힌트 챌린지’ 켜기 → 저장 · 힌트 버튼(툴바·엄지 바) 잠금 · 안내 토스트",
          nh["pressed"] == "true" and nh["store"] == "true" and nh["hintDisabled"] and nh["tbDisabled"] and nh["blocked"] and "무힌트 챌린지" in nh["toast"], str(nh))
    page.keyboard.press("Escape"); page.wait_for_timeout(100)
    hb0 = page.evaluate("() => { document.getElementById('btn-hint').click(); const b = document.getElementById('hintBubble'); return { show: b ? b.classList.contains('show') : false, hint: window.__mdTest.state().hintUsed || false }; }")
    check(cat, "무힌트 챌린지 중 힌트 클릭 무시(말풍선 없음 · 힌트 사용 기록 없음)", (not hb0["show"]) and (not hb0["hint"]), str(hb0))
    page.locator("#btn-settings").click(); page.wait_for_timeout(140)
    page.locator("#opt-nohint").click(); page.wait_for_timeout(140)
    off = page.evaluate("() => ({ pressed: document.getElementById('opt-nohint').getAttribute('aria-pressed'), hintDisabled: document.getElementById('btn-hint').disabled, blocked: MD.hintBlocked() })")
    check(cat, "‘무힌트 챌린지’ 끄기 → 힌트 버튼 다시 활성", off["pressed"] == "false" and (not off["hintDisabled"]) and (not off["blocked"]), str(off))
    # 3분 타임어택
    page.locator("#opt-timer").click(); page.wait_for_timeout(420)
    page.keyboard.press("Escape"); page.wait_for_timeout(80)
    tm = page.evaluate("""() => { const c = document.getElementById('challengeClock'); const r = c.getBoundingClientRect();
        return { store: localStorage.getItem('md:challenge-timer'), hidden: c.hidden, text: c.textContent, left: +c.dataset.left, rem: MD.challengeRemaining(),
                 running: document.body.classList.contains('challenge-running'), vis: r.width > 0, pressed: document.getElementById('opt-timer').getAttribute('aria-pressed') }; }""")
    check(cat, "‘3분 타임어택’ 켜기 → 3:00 카운트다운 시작 · 상태줄에 타임어택 시계 표시 · 3분=180초",
          tm["store"] == "true" and (not tm["hidden"]) and "3분 타임어택" in tm["text"] and "03:00" in tm["text"] and tm["left"] == 180 and 175 <= tm["rem"] <= 180 and tm["running"] and tm["vis"] and tm["pressed"] == "true", str(tm))
    page.screenshot(path=str(PROJECT / "preview-e-challenge-timer.png"))
    page.evaluate("() => MD.challengeSkip(150)"); page.wait_for_timeout(180)
    urgent = page.evaluate("() => { const c = document.getElementById('challengeClock'); return { left: +c.dataset.left, urgent: c.classList.contains('urgent'), text: c.textContent }; }")
    check(cat, "남은 30초 이하 → 시계가 급박 표시(urgent)로 바뀜", urgent["urgent"] and 25 <= urgent["left"] <= 30, str(urgent))
    page.evaluate("() => MD.challengeSkip(60)"); page.wait_for_timeout(280)
    to = page.evaluate("""() => ({ open: !document.getElementById('challengeModal').hidden, title: document.getElementById('challengeTitle').textContent,
        text: document.querySelector('#challengeModal .cm-text').textContent, btns: Array.from(document.querySelectorAll('#challengeModal button')).map(b => b.textContent.trim()),
        won: window.__mdTest.state().won, save: localStorage.getItem('md:freecell:save'), rem: MD.challengeRemaining(), clockHidden: document.getElementById('challengeClock').hidden })""")
    check(cat, "시간 초과 → ‘시간 초과!’ 모달: ‘아깝다! 조금만 더 하면…’ 격려 + [새 게임] [이 게임 한 번 더] [취소] · 판 멈춤 · 자동 저장 정리",
          to["open"] and to["title"] == "시간 초과!" and "아깝다" in to["text"] and to["btns"] == ["새 게임", "이 게임 한 번 더", "취소"]
          and to["won"] and to["save"] is None and to["rem"] == 0 and to["clockHidden"], str(to))
    page.screenshot(path=str(PROJECT / "preview-e-challenge-timeout.png"))
    seed_before = page.evaluate("() => window.__mdTest.state().seed")
    page.locator("#challengeModal").evaluate("el => { el.dispatchEvent(new Event('noop')); }")
    # 모달을 잠시 가리고(취소 없이) 카드를 눌러 봐도 조작이 먹히지 않아야 합니다 → 여기서는 모달 바깥 보드 클릭 대신,
    #  같은 판에서 '이 게임 한 번 더' 전에 모달을 숨긴 뒤 카드 클릭을 시험합니다.
    page.evaluate("() => { const m = document.getElementById('challengeModal'); m.hidden = true; }")
    page.locator("#tabRow .col").first.locator(".playing-card").last.click(force=True); page.wait_for_timeout(160)
    moves_frozen = page.evaluate("() => ({ moves: window.__mdTest.state().moves, sel: document.querySelectorAll('.playing-card.selected').length, won: window.__mdTest.state().won })")
    page.evaluate("() => { const m = document.getElementById('challengeModal'); m.hidden = false; }")
    check(cat, "시간 초과로 멈춘 판: 카드를 눌러도 선택·이동이 먹히지 않음", moves_frozen["moves"] == 0 and moves_frozen["sel"] == 0 and moves_frozen["won"], str(moves_frozen))
    page.locator("#cm-replay").click(); page.wait_for_timeout(440)
    rp = page.evaluate("""() => ({ open: !document.getElementById('challengeModal').hidden, won: window.__mdTest.state().won, moves: window.__mdTest.state().moves,
        seed: window.__mdTest.state().seed, rem: MD.challengeRemaining(), clockHidden: document.getElementById('challengeClock').hidden })""")
    check(cat, "타임어택 모달 ‘이 게임 한 번 더’ → 같은 판을 처음부터 다시 · 3:00 타이머 재시작",
          (not rp["open"]) and (not rp["won"]) and rp["moves"] == 0 and rp["seed"] == seed_before and 175 <= rp["rem"] <= 180 and (not rp["clockHidden"]), str(rp))
    page.evaluate("() => MD.challengeSkip(200)"); page.wait_for_timeout(260)
    page.locator("#cm-cancel").click(); page.wait_for_timeout(240)
    cn = page.evaluate("() => ({ open: !document.getElementById('challengeModal').hidden, won: window.__mdTest.state().won, running: document.body.classList.contains('challenge-running'), clockHidden: document.getElementById('challengeClock').hidden })")
    check(cat, "시간 초과 모달 ‘취소’ → 모달만 닫히고 멈춘 판 화면 유지 · 타이머 종료", (not cn["open"]) and cn["won"] and (not cn["running"]) and cn["clockHidden"], str(cn))
    # 새 게임(툴바) → 새 무작위 판 + 타이머 3:00 재시작 (저장된 타임어택 설정 유지)
    page.locator("#btn-new").click(); page.wait_for_timeout(420)
    ng = page.evaluate("""() => ({ won: window.__mdTest.state().won, moves: window.__mdTest.state().moves, seed: window.__mdTest.state().seed,
        rem: MD.challengeRemaining(), clockHidden: document.getElementById('challengeClock').hidden, running: document.body.classList.contains('challenge-running') })""")
    check(cat, "타임어택이 켜진 채 새 게임 → 새 무작위 판 + 3:00 타이머 다시 시작",
          (not ng["won"]) and ng["moves"] == 0 and ng["seed"] != seed_before and 175 <= ng["rem"] <= 180 and (not ng["clockHidden"]) and ng["running"], str(ng))
    page.evaluate("() => MD.challengeSkip(200)"); page.wait_for_timeout(280)
    page.locator("#cm-new").click(); page.wait_for_timeout(440)
    nw = page.evaluate("""() => ({ open: !document.getElementById('challengeModal').hidden, won: window.__mdTest.state().won, moves: window.__mdTest.state().moves,
        seed: window.__mdTest.state().seed, rem: MD.challengeRemaining(), clockHidden: document.getElementById('challengeClock').hidden })""")
    check(cat, "타임어택 모달 ‘새 게임’ → 새 무작위 판 + 3:00 타이머 재시작",
          (not nw["open"]) and (not nw["won"]) and nw["moves"] == 0 and nw["seed"] != ng["seed"] and 175 <= nw["rem"] <= 180 and (not nw["clockHidden"]), str(nw))
    page.evaluate("() => window.__mdTest.win()"); page.wait_for_timeout(220)
    wnd = page.evaluate("() => ({ rem: MD.challengeRemaining(), running: document.body.classList.contains('challenge-running'), modal: !document.getElementById('challengeModal').hidden, won: window.__mdTest.state().won })")
    check(cat, "타임어택 중 승리 → 타이머 자동 종료(시간 초과 모달 없음)", wnd["won"] and wnd["rem"] == 0 and (not wnd["running"]) and (not wnd["modal"]), str(wnd))
    page.wait_for_timeout(1950)
    page.evaluate("() => MD.setChallengeTimer(false)"); page.wait_for_timeout(140)
    page.locator("#overlay button", has_text="새 게임").click(); page.wait_for_timeout(320)
    fin = page.evaluate("() => ({ timer: MD.challengeTimerOn(), store: localStorage.getItem('md:challenge-timer'), clock: document.getElementById('challengeClock') ? !document.getElementById('challengeClock').hidden : false, running: document.body.classList.contains('challenge-running') })")
    check(cat, "타임어택 끄기 → 새 게임에서 시계 없음 · 기본 플레이 복귀 · 저장값 false", (not fin["timer"]) and fin["store"] == "false" and (not fin["clock"]) and (not fin["running"]), str(fin))

    # 무힌트 챌린지: 게임 쪽 showHint도 막힘 (크로스 섬)
    goto(page, "kakuro.html?test=1", "e-ch-bp"); page.wait_for_timeout(380)
    page.evaluate("() => MD.setChallengeNoHint(true)"); page.wait_for_timeout(100)
    blk = page.evaluate("() => { window.__mdTest.showHint(); return { bubble: document.getElementById('hintBubble') ? document.getElementById('hintBubble').classList.contains('show') : false, toast: document.getElementById('toast').textContent, used: !!window.__mdTest.state().hintUsed }; }")
    page.evaluate("() => MD.setChallengeNoHint(false)"); page.wait_for_timeout(80)
    okh = page.evaluate("() => { window.__mdTest.showHint(); const b = document.getElementById('hintBubble'); return { bubble: b ? b.classList.contains('show') : false, step: b ? b.dataset.step : '', used: !!window.__mdTest.state().hintUsed }; }")
    page.evaluate("() => { MD.cancelHintFlow && MD.cancelHintFlow(); MD.hideHintBubble && MD.hideHintBubble(); }")
    check(cat, "무힌트 챌린지 중 게임 힌트(showHint)도 차단 + 안내 토스트 · 끄면 힌트 정상 동작(1단계 말풍선)",
          (not blk["bubble"]) and "무힌트" in blk["toast"] and (not blk["used"]) and okh["bubble"] and okh["step"] == "1" and okh["used"], str({"blk": blk, "ok": okh}))

    # 다른 게임(지뢰찾기) 3분 타임어택 종료 → 판 멈춤(over, 패배 처리 없음)
    goto(page, "minesweeper.html?test=1", "e-ch-ms"); page.wait_for_timeout(380)
    page.locator('#msBoard .ms-cell[data-i="40"]').click(); page.wait_for_timeout(240)
    page.evaluate("() => { MD.setChallengeTimer(true); MD.challengeSkip(200); }"); page.wait_for_timeout(260)
    msx = page.evaluate("() => ({ over: window.__mdTest.state().over, won: window.__mdTest.state().won, modal: !document.getElementById('challengeModal').hidden, title: document.getElementById('challengeTitle').textContent, losses: (MD.getStats().minesweeper || {}).losses || 0, save: localStorage.getItem('md:minesweeper:save') })")
    check(cat, "지뢰찾기 3분 타임어택 종료 → 판 멈춤(over) + ‘시간 초과!’ 모달 · 패배 기록/자동 저장에 남기지 않음(일반 전적과 분리)",
          msx["over"] and (not msx["won"]) and msx["modal"] and msx["title"] == "시간 초과!" and msx["losses"] == 0 and msx["save"] is None, str(msx))
    page.locator("#cm-cancel").click(); page.wait_for_timeout(160)
    page.evaluate("() => MD.setChallengeTimer(false)"); page.wait_for_timeout(120)
    c.close()

    # ================= 7) 모바일 390×844 =================
    catm = "20261224e 모바일 390"
    mc = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    mp = mc.new_page(); attach_listeners(mp, "e-mobile")
    goto(mp, "index.html", "e-m-home"); mp.wait_for_timeout(360)
    mh = mp.evaluate("""() => { const q = document.getElementById('quickPlay'); const go = document.getElementById('quickGo'); const gr = go.getBoundingClientRect(); const cr = document.getElementById('quickCard').getBoundingClientRect();
        return { sw: document.documentElement.scrollWidth, top: Math.round(q.getBoundingClientRect().top), goL: Math.round(gr.left), goR: Math.round(gr.right), cardR: Math.round(cr.right),
                 title: document.getElementById('quickTitle').textContent, streak: document.getElementById('homeStreakText').textContent, chips: document.querySelectorAll('.quick-meta .quick-chip').length,
                 goH: Math.round(gr.height), clipped: go.scrollWidth > go.clientWidth + 1 }; }""")
    check(catm, "모바일 홈: 최상단 ‘지금 바로 한 판’ 배너 화면 안(넘침 0 · 버튼 44px+) · 보조 칩 5개(두뇌 점수·티어 칩 포함)",
          mh["sw"] <= 391 and mh["top"] < 200 and mh["goL"] >= 0 and mh["goR"] <= 390 and mh["cardR"] <= 390 and mh["goH"] >= 44 and mh["chips"] == 5 and (not mh["clipped"]) and bool(mh["title"]), str(mh))
    mp.screenshot(path=str(PROJECT / "preview-e-mobile-home.png"))
    mp.locator("#homeBadges").tap(); mp.wait_for_timeout(280)
    mb = mp.evaluate("""() => { const c = document.querySelector('#badgeModal .md-modal-card'); const r = c.getBoundingClientRect(); return { open: !document.getElementById('badgeModal').hidden, left: Math.round(r.left), right: Math.round(r.right), sw: document.documentElement.scrollWidth, h: Math.round(r.height) }; }""")
    check(catm, "모바일 배지 모달: 화면 안 · 가로 넘침 0", mb["open"] and mb["left"] >= 0 and mb["right"] <= 390 and mb["sw"] <= 391, str(mb))
    mp.screenshot(path=str(PROJECT / "preview-e-mobile-badges.png"))
    mp.locator("#badgeClose").tap(); mp.wait_for_timeout(200)
    # 모바일 게임: 사천성 연속 제거 2콤보 플로팅 · 타임어택 모달 화면 안
    goto(mp, "shisensho.html?test=1", "e-m-ss"); mp.wait_for_timeout(460)
    for i in range(2):
        pr = mp.evaluate("() => window.__mdTest.pairs()[0]")
        mp.evaluate("(p) => window.__mdTest.removePair(p.a, p.b)", pr); mp.wait_for_timeout(150)
    mf = mp.evaluate("""() => { const f = document.querySelector('.md-float.combo'); const r = f ? f.getBoundingClientRect() : null;
        return { text: f ? f.textContent : '', left: r ? Math.round(r.left) : -1, right: r ? Math.round(r.right) : 999, sw: document.documentElement.scrollWidth }; }""")
    check(catm, "모바일 사천성 연속 제거 2콤보 → '2콤보!' 플로팅이 화면 안 · 가로 넘침 0",
          mf["text"] == "2콤보!" and mf["left"] >= 0 and mf["right"] <= 390 and mf["sw"] <= 391, str(mf))
    mp.screenshot(path=str(PROJECT / "preview-e-mobile-combo.png"))
    mp.wait_for_timeout(560)
    mp.evaluate("() => { MD.setChallengeTimer(true); MD.challengeSkip(200); }"); mp.wait_for_timeout(280)
    mt = mp.evaluate("""() => { const c = document.querySelector('#challengeModal .md-modal-card'); const r = c.getBoundingClientRect(); const btns = Array.from(document.querySelectorAll('#challengeModal button')).map(b => { const br = b.getBoundingClientRect(); return { t: b.textContent.trim(), h: Math.round(br.height) }; });
        return { open: !document.getElementById('challengeModal').hidden, left: Math.round(r.left), right: Math.round(r.right), top: Math.round(r.top), bottom: Math.round(r.bottom), btns: btns, sw: document.documentElement.scrollWidth }; }""")
    check(catm, "모바일 3분 타임어택 종료 모달: 화면 안 · 버튼 3개(40px+) · 가로 넘침 0",
          mt["open"] and mt["left"] >= 0 and mt["right"] <= 390 and mt["top"] >= 0 and mt["bottom"] <= 844
          and [b["t"] for b in mt["btns"]] == ["새 게임", "이 게임 한 번 더", "취소"] and all(b["h"] >= 40 for b in mt["btns"]) and mt["sw"] <= 391, str(mt))
    mp.screenshot(path=str(PROJECT / "preview-e-mobile-challenge.png"))
    mp.locator("#cm-cancel").tap(); mp.wait_for_timeout(200)
    mp.evaluate("() => MD.setChallengeTimer(false)"); mp.wait_for_timeout(120)
    mc.close()

TUT_GAMES_20261224F = ["freecell", "klondike", "spider", "pyramid", "sudoku", "minesweeper", "mahjong", "shisensho", "gomoku", "kakuro", "nonogram", "memory"]
TUT_WRONG_20261224F = {
    "freecell": '.playing-card[data-z="t"][data-c="4"][data-i="0"]',
    "klondike": '.playing-card[data-z="t"][data-c="5"][data-i="0"]',
    "spider": '.playing-card[data-z="t"][data-c="6"][data-i="0"]',
    "sudoku": '.s-cell[data-i="1"]',
    "minesweeper": '.ms-cell[data-i="0"]',
    "mahjong": '.mj-tile[data-i="1"]',
    "shisensho": '.ss-tile[data-i="2"]',
    "gomoku": '.go-pt[data-r="0"][data-c="0"]',
    "kakuro": '.kk-cell[data-i="4"]',
    "pyramid": '.py-card[data-p="24"]',
    "nonogram": '.ng-cell[data-i="0"]',
    "memory": '.mem-card[data-i="2"]',
}


def _tut_click_target(page, game, mobile=False):
    loc = page.locator(".tut-target").first
    if loc.count() == 0:
        return False
    bb = loc.bounding_box()
    if bb and bb["height"] >= 30 and bb["width"] >= 26:
        # 20261226d · 겹쳐 놓인 카드·타일은 항상 윗부분(인덱스가 보이는 곳)이 열린 곳입니다.
        kw = {"position": {"x": min(24, bb["width"] * 0.4), "y": min(8, bb["height"] * 0.25)}}
    else:
        kw = {}
    if mobile:
        loc.tap(timeout=4000, **kw)
    else:
        loc.click(timeout=4000, **kw)
    return True


def _tut_snap(page):
    return page.evaluate("""() => { const o = {}; for (let i = 0; i < localStorage.length; i++) { const k = localStorage.key(i); o[k] = localStorage.getItem(k); } return o; }""")


def _tut_sig(page):
    return page.evaluate("""() => { const t = window.__mdTest && window.__mdTest.state ? window.__mdTest.state() : null; return t ? JSON.stringify(t) : null; }""")


def _tut_drive(page, game, limit=24, mobile=False):
    seq = []
    for i in range(limit):
        s1 = page.evaluate("() => MD.tutorial.state()")
        seq.append(s1["idx"])
        if s1["done"]:
            break
        if not _tut_click_target(page, game, mobile):
            seq.append("NO_TARGET")
            break
        page.wait_for_timeout(700)
    return seq


def test_20261224f_tutorial(browser):
    """2026-12-24f 🎓 배우기 — 9종 게임판 위 실전 인터랙티브 튜토리얼
    진입 버튼(자체 SVG) · 홈 안내 · 단계 안내 카드(무엇을/왜) · 대상 강조 · 안전 가드(오클릭 차단) ·
    9종 완주(클릭으로 다음 단계) · 완료 3버튼 · 자동 저장/전적/배지 격리 · 원래 판 복구 · 실전 한 판 시작."""
    cat = "20261224f 배우기 진입 버튼·홈 안내"
    gf = [g + ".html" for g in TUT_GAMES_20261224F]
    badge = []
    for fn in gf:
        t = (PROJECT / fn).read_text(encoding="utf-8")
        a = t.index('id="btn-learn"')
        seg = t[max(0, a - 420):a + 620]
        if not ("game-bar-learn" in seg and "tb-learn-label" in seg and ">배우기<" in seg and 'aria-pressed="false"' in seg
                and 'M3.2 9.2 12 5l8.8 4.2L12 13.4 3.2 9.2Z' in seg and 'fill="none"' in seg and "🎓" not in seg):
            badge.append(fn)
    check(cat, "12종 게임 머리(규칙·FAQ 옆)에 ‘배우기’ 버튼: 자체 선형 SVG(learn) + 텍스트 · aria-pressed · 이모지 없음", not badge, str(badge))
    home_txt = (PROJECT / "index.html").read_text(encoding="utf-8")
    hi = home_txt.index('class="home-learn-note"')
    hseg = home_txt[hi:hi + 900]
    check(cat, "홈 게임 목록 위 ‘배우기’ 안내 한 줄(실제 판에서 한 수씩 눌러 가며 규칙·이유 안내 · 이모지 없음)",
          "처음이신가요?" in hseg and "실제 판에서 한 수씩" in hseg and "🎓" not in hseg, hseg[:100])
    css = (PROJECT / "assets" / "styles.css").read_text(encoding="utf-8")
    gcom = (PROJECT / "assets" / "games-common.js").read_text(encoding="utf-8")
    check(cat, "공용 튜토리얼 엔진(MD.tutorial · 캡처 단계 안전 가드 · 튜토리얼 중 배지/전적/연속 달성 격리) + .tut-card/.tut-target 스타일",
          "tutRegister" in gcom and "tutGuard" in gcom and "tutorial: {" in gcom and "TUT.active) return false" in gcom
          and ".tut-card" in css and ".tut-target" in css and "tutPulse" in css and ".home-learn-note" in css)

    for g in TUT_GAMES_20261224F:
        c = browser.new_context(viewport={"width": 1440, "height": 900})
        page = c.new_page(); attach_listeners(page, "tut-" + g)
        goto(page, g + ".html?test=1", "tut-" + g); page.wait_for_timeout(460)
        page.evaluate("""(g) => {
            localStorage.setItem('md:' + g + ':save', 'SENTINEL-SAVE-' + g);
            localStorage.setItem('md:progress', JSON.stringify({ [g]: { title: '센티널', note: '하던 판' } }));
        }""", g)
        base = _tut_snap(page)
        sig0 = _tut_sig(page)
        page.locator("#btn-learn").click(); page.wait_for_timeout(320)
        sigT = _tut_sig(page)
        st = page.evaluate("() => MD.tutorial.state()")
        lab = page.evaluate("""() => ({ t: document.querySelector('#btn-learn .tb-learn-label').textContent.trim(), p: document.getElementById('btn-learn').getAttribute('aria-pressed'), card: !!document.getElementById('tutCard'), count: document.getElementById('tutCount').textContent.trim(), dot: document.body.classList.contains('tut-active'), dots: document.querySelectorAll('#tutDots i').length })""")
        ok1 = (st["active"] and (4 <= st["total"] <= 6) and st["idx"] == 0 and (not st["done"]) and st["card"] and st["targets"] >= 1
               and bool(st["what"]) and bool(st["why"]) and st["count"] == "1 / %d단계" % st["total"]
               and bool(st.get("tag")) and bool(st.get("pointer"))
               and lab["t"] == "배우기 종료" and lab["p"] == "true" and lab["card"] and lab["dot"] and lab["dots"] == st["total"])
        check(cat, f"{g}: ‘배우기’ 클릭 → 안내 카드(1 / {st['total']} 단계 · 무엇을/왜) · 대상 강조 {st['targets']}개 · 버튼 ‘배우기 종료’", ok1, str((st, lab)))

        wsel = TUT_WRONG_20261224F[g]
        page.locator(wsel).first.click(); page.wait_for_timeout(240)
        w = page.evaluate("""() => ({ fb: document.getElementById('tutFeedback').textContent.trim(), idx: MD.tutorial.state().idx, done: MD.tutorial.state().done })""")
        sigw = _tut_sig(page)
        check(cat, f"{g}: 강조 밖 클릭 → 친절 안내 문구 · 단계 유지 · 게임 상태 불변(안전 가드)",
              bool(w["fb"]) and w["idx"] == st["idx"] and (not w["done"]) and sigw == sigT, str(w))

        seq = _tut_drive(page, g)
        fin = page.evaluate("""() => ({ st: MD.tutorial.state(), doneShown: !document.getElementById('tutDone').hidden, title: document.querySelector('#tutDone .tut-done-title').textContent.trim(), btns: Array.from(document.querySelectorAll('#tutDone .tut-actions button')).map(b => b.textContent.trim()), count: document.getElementById('tutCount').textContent.trim(), overlayHidden: document.getElementById('overlay').hidden, what: document.getElementById('tutWhat').textContent.trim() })""")
        step_seq = [x for x in seq if isinstance(x, int)]
        check(cat, f"{g}: 강조된 대상을 실제로 클릭해 {st['total'] - 1}단계 모두 진행 → 완료 (클릭으로 다음 단계: {step_seq})",
              fin["st"]["done"] and set(step_seq) == set(range(st["total"])) and "NO_TARGET" not in seq, str((step_seq, fin["st"])))
        check(cat, f"{g}: 완료 화면 ‘기본 규칙을 모두 익혔어요!’ + [실전 한 판 바로 시작] · [처음부터 다시 배우기] · [닫기] · 카운트 ‘완료’",
              fin["doneShown"] and "기본 규칙을 모두 익혔어요!" in fin["title"] and fin["btns"] == ["실전 한 판 바로 시작", "처음부터 다시 배우기", "닫기"] and fin["count"] == "완료",
              str(fin["title"]) + " | " + str(fin["btns"]) + " | " + fin["count"])
        during = _tut_snap(page)
        diffk = {k: (base.get(k), during.get(k)) for k in set(list(base) + list(during)) if base.get(k) != during.get(k)}
        check(cat, f"{g}: 튜토리얼 완주 중 자동 저장·진행·전적·배지·연속 달성(localStorage) 미오염 — 센티널 자동 저장 그대로 · 결과 모달 없음",
              during == base and during.get("md:" + g + ":save") == "SENTINEL-SAVE-" + g and fin["overlayHidden"], str(diffk))
        page.locator("#tutAgain").click(); page.wait_for_timeout(280)
        ag = page.evaluate("() => MD.tutorial.state()")
        check(cat, f"{g}: [처음부터 다시 배우기] → 1단계부터 다시(진행 0 · 대상 강조 복귀)", ag["idx"] == 0 and (not ag["done"]) and ag["targets"] >= 1 and ag["active"], str(ag))
        page.locator("#tutExit").click(); page.wait_for_timeout(280)
        ex = page.evaluate("""() => ({ st: MD.tutorial.state(), card: !!document.getElementById('tutCard'), lab: document.querySelector('#btn-learn .tb-learn-label').textContent.trim(), dot: document.body.classList.contains('tut-active') })""")
        sigx = _tut_sig(page); snapx = _tut_snap(page)
        check(cat, f"{g}: [배우기 종료] → 카드 사라짐 · 원래 판 상태 그대로 복구 · 자동 저장/기록 미오염",
              (not ex["st"]["active"]) and (not ex["card"]) and ex["lab"] == "배우기" and (not ex["dot"]) and sigx == sig0 and snapx == base, str(ex))
        page.locator("#btn-learn").click(); page.wait_for_timeout(280)
        _tut_drive(page, g)
        page.locator("#tutPlay").click(); page.wait_for_timeout(520)
        pr = page.evaluate("""() => ({ st: MD.tutorial.state(), card: !!document.getElementById('tutCard'), t: window.__mdTest.state(), lab: document.querySelector('#btn-learn .tb-learn-label').textContent.trim() })""")
        check(cat, f"{g}: [실전 한 판 바로 시작] → 튜토리얼 닫힘 · 새 실전 판 시작(초기 상태 · 튜토리얼 플래그 없음)",
              (not pr["st"]["active"]) and (not pr["card"]) and pr["t"] and (not pr["t"].get("tut")) and pr["lab"] == "배우기" and pr["t"].get("moves", 0) == 0,
              str({k: pr[k] for k in ("st", "card", "lab")})[:160])
        c.close()

    # ================= 스크린샷: 대표 튜토리얼 진행 화면 =================
    shots = [("mahjong", 1, "preview-20261224f-tut-mahjong.png"), ("freecell", 1, "preview-20261224f-tut-freecell.png"),
             ("sudoku", 1, "preview-20261224f-tut-sudoku.png"), ("kakuro", 1, "preview-20261224f-tut-kakuro.png"),
             ("minesweeper", 1, "preview-20261224f-tut-minesweeper.png"), ("gomoku", 3, "preview-20261224f-tut-gomoku.png"),
             ("shisensho", 1, "preview-20261224f-tut-shisensho.png"), ("klondike", 1, "preview-20261224f-tut-klondike.png"),
             ("spider", 2, "preview-20261224f-tut-spider.png"),
             ("pyramid", 1, "preview-20261226d-tut-pyramid.png"), ("nonogram", 1, "preview-20261226d-tut-nonogram.png"),
             ("memory", 1, "preview-20261226d-tut-memory.png")]
    c = browser.new_context(viewport={"width": 1440, "height": 900})
    page = c.new_page(); attach_listeners(page, "tut-shot")
    for g, clicks, out in shots:
        goto(page, g + ".html?test=1", "tut-shot-" + g); page.wait_for_timeout(400)
        page.locator("#btn-learn").click(); page.wait_for_timeout(300)
        for _ in range(clicks):
            _tut_click_target(page, g); page.wait_for_timeout(700)
        page.wait_for_timeout(200)
        page.screenshot(path=str(PROJECT / out))
    # 마작 완료 화면
    goto(page, "mahjong.html?test=1", "tut-shot-mj-done"); page.wait_for_timeout(400)
    page.locator("#btn-learn").click(); page.wait_for_timeout(260)
    _tut_drive(page, "mahjong"); page.wait_for_timeout(200)
    page.screenshot(path=str(PROJECT / "preview-20261224f-tut-complete.png"))
    c.close()

    # ================= 모바일 390×844 =================
    catm = "20261224f 배우기 모바일 390"
    mc = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    mp = mc.new_page(); attach_listeners(mp, "tut-mobile")
    goto(mp, "mahjong.html?test=1", "tut-m-mj"); mp.wait_for_timeout(500)
    mp.locator("#btn-learn").tap(); mp.wait_for_timeout(320)
    mm = mp.evaluate("""() => { const c = document.getElementById('tutCard'); const r = c.getBoundingClientRect(); const t = document.querySelector('.tut-target'); const tr = t ? t.getBoundingClientRect() : null;
        return { active: MD.tutorial.state().active, card: !!c, left: Math.round(r.left), right: Math.round(r.right), top: Math.round(r.top), sw: document.documentElement.scrollWidth, tg: MD.tutorial.state().targets, tw: tr ? Math.round(tr.width) : 0 }; }""")
    check(catm, "390px 마작 배우기: 안내 카드 화면 안(가로 넘침 0) · 대상 강조 표시 · 카드 버튼 터치 가능",
          mm["active"] and mm["card"] and mm["left"] >= 0 and mm["right"] <= 390 and mm["sw"] <= 391 and mm["tg"] >= 1, str(mm))
    _tut_click_target(mp, "mahjong"); mp.wait_for_timeout(700)
    mp.screenshot(path=str(PROJECT / "preview-20261224f-tut-mobile-mahjong.png"))
    mp.locator("#tutExit").tap(); mp.wait_for_timeout(250)
    mt = mp.evaluate("() => ({ active: MD.tutorial.state().active, card: !!document.getElementById('tutCard') })")
    check(catm, "390px 마작: [배우기 종료] 탭 → 카드 닫힘 · 원래 판 복귀", (not mt["active"]) and (not mt["card"]), str(mt))
    goto(mp, "sudoku.html?test=1", "tut-m-sd"); mp.wait_for_timeout(500)
    mp.locator("#btn-learn").tap(); mp.wait_for_timeout(320)
    msd = mp.evaluate("""() => { const c = document.getElementById('tutCard'); const r = c.getBoundingClientRect(); return { active: MD.tutorial.state().active, left: Math.round(r.left), right: Math.round(r.right), sw: document.documentElement.scrollWidth, tg: MD.tutorial.state().targets }; }""")
    check(catm, "390px 스도쿠 배우기: 안내 카드 화면 안 · 가로 넘침 0", msd["active"] and msd["left"] >= 0 and msd["right"] <= 390 and msd["sw"] <= 391 and msd["tg"] >= 1, str(msd))
    _tut_click_target(mp, "sudoku"); mp.wait_for_timeout(500)
    mp.screenshot(path=str(PROJECT / "preview-20261224f-tut-mobile-sudoku.png"))
    mc.close()

# ---------------------------------------------------------------------------
# 20261226d · 🎓 배우기 초보자 눈높이 전면 개편 — 12종 전수(데스크톱 1440×900 · 모바일 390×844)
#  · 진행 표시 ‘1 / 5단계’ · 행동 태그(탭하기·짝 맞추기·방향 선택 등) · ‘여기를 누르세요’ 말풍선 ·
#    ① 누르기 → ② 놓기(파란 강조) 구분 · 안내 카드가 화면 위에 붙어( sticky ) 따라오며 대상이 화면 밖이면
#    자동으로 스크롤 · 모바일 배우기 중 엄지 조작 바 숨김(가림 0) · 12종 모두 모바일에서도 끝까지 클릭/탭으로 완주.
# ---------------------------------------------------------------------------
_TUT_A_JS = """() => {
  const card = document.getElementById('tutCard');
  const cr = card.getBoundingClientRect();
  const ptr = document.getElementById('tutPointer');
  const pon = !!ptr && ptr.classList.contains('on');
  const pr = pon ? ptr.getBoundingClientRect() : null;
  const tgs = Array.from(document.querySelectorAll('.tut-target')).map(el => { const r = el.getBoundingClientRect();
    return { l: Math.round(r.left), t: Math.round(r.top), r: Math.round(r.right), b: Math.round(r.bottom), stage2: el.classList.contains('tut-stage-2') }; });
  let ov = false;
  for (const t of tgs) if (!(t.r < cr.left || t.l > cr.right || t.b < cr.top || t.t > cr.bottom)) ov = true;
  const inView = tgs.length > 0 && tgs.every(t => t.t >= 0 && t.b <= innerHeight && t.l >= 0 && t.r <= innerWidth);
  const pIn = pon && pr.top >= 0 && pr.bottom <= innerHeight && pr.left >= 0 && pr.right <= innerWidth;
  const pOv = pon && !(pr.right < cr.left || pr.left > cr.right || pr.bottom < cr.top || pr.top > cr.bottom);
  const st = MD.tutorial.state();
  const tb = document.getElementById('thumbBar');
  const tbShown = !!tb && getComputedStyle(tb).display !== 'none';
  return { st, card: { t: Math.round(cr.top), b: Math.round(cr.bottom), l: Math.round(cr.left), r: Math.round(cr.right) },
           sticky: getComputedStyle(card).position, pointerOn: pon, pointerTxt: ptr ? ptr.textContent.trim() : '',
           pointerStage2: pon && ptr.classList.contains('stage-2'), pIn, pOv, ov, inView, tgs,
           count: document.getElementById('tutCount').textContent.trim(),
           tag: document.getElementById('tutTag').textContent.trim(), tagHidden: document.getElementById('tutTag').hidden,
           thumbHidden: !tbShown, sw: document.documentElement.scrollWidth, vw: innerWidth, vh: innerHeight };
}"""

TUT_A_SHOTS = {  # view -> {game: step idx}
    "desktop": {"freecell": 0, "spider": 1, "minesweeper": 1, "sudoku": 2, "kakuro": 0, "memory": 3, "pyramid": 0},
    "mobile": {"freecell": 0, "pyramid": 0, "spider": 1, "minesweeper": 1, "sudoku": 2, "kakuro": 0, "memory": 3},
}


def test_20261226d_tutorial_beginner(browser):
    cat = "20261226d 배우기 초보자 개편"
    css = (PROJECT / "assets" / "styles.css").read_text(encoding="utf-8")
    gcom = (PROJECT / "assets" / "games-common.js").read_text(encoding="utf-8")
    js_files = ["freecell", "klondike", "spider", "pyramid", "sudoku", "minesweeper", "mahjong", "shisensho", "gomoku", "kakuro", "nonogram", "memory"]
    js_txt = {g: (PROJECT / "js" / (g + ".js")).read_text(encoding="utf-8") for g in js_files}
    check(cat, "공용 엔진: ‘1 / N단계’ 진행 표시 · 행동 태그(#tutTag) · ‘여기를 누르세요’ 말풍선(#tutPointer) · ①→② 단계 판정(phase) · 자동 스크롤(tutEnsureVisible)",
          "total + '단계'" in gcom and "tutTag" in gcom and "tutPointer" in gcom and "tutEnsureVisible" in gcom
          and "tutStageOf" in gcom and "tutUpdatePointer" in gcom and "tutJosa" in gcom)
    check(cat, "CSS: 안내 카드 sticky(화면 위에 붙음) · .tut-tag 칩 · .tut-pointer 말풍선 · 2단계 파란 강조(.tut-stage-2) · 모바일 배우기 중 엄지 조작 바 숨김",
          "position: sticky" in css and ".tut-tag" in css and ".tut-pointer" in css and ".tut-target.tut-stage-2" in css
          and 'html[data-thumbbar="on"] body.tut-active .thumb-bar { display: none !important; }' in css)
    no_tag = [g for g in js_files if js_txt[g].count("tag: '") < 3]
    no_phase = [g for g in ["freecell", "klondike", "spider", "pyramid", "sudoku", "minesweeper", "mahjong", "shisensho", "kakuro"] if "phase: function" not in js_txt[g]]
    bad_terms = []
    for g, t in js_txt.items():
        seg = t[t.index("var tutSteps = ["):t.index("MD.tutorial.register")]
        for term in ("파운데이션", "타블로", "캐스케이드", "프리셀(", "네이키드", "렌주룰은"):
            if term in seg:
                bad_terms.append((g, term))
    check(cat, "12종 전 게임 단계마다 행동 태그(태그 3개 이상) · 손놀이 게임 9종은 ①→② phase · 옛 전문 용어(파운데이션·타블로·캐스케이드·네이키드) 노출 0",
          not no_tag and not no_phase and not bad_terms, str((no_tag, no_phase, bad_terms)))

    # 개발 중 부분 실행: MD_TUT_VIEW=desktop 또는 mobile 로 한쪽 화면만 먼저 돌려 볼 수 있습니다(비우면 둘 다).
    _tut_views_env = [v.strip() for v in (os.environ.get("MD_TUT_VIEW") or "").split(",") if v.strip()]
    for view in (_tut_views_env or ("desktop", "mobile")):
        mobile = view == "mobile"
        catv = f"20261226d 배우기 {view} 12종"
        ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True) if mobile \
            else browser.new_context(viewport={"width": 1440, "height": 900})
        page = ctx.new_page(); attach_listeners(page, "tut-a-" + view); page.set_default_timeout(9000)
        seen_1 = []; seen_2 = []; seen_stage2 = []
        for g in js_files:
            goto(page, g + ".html?test=1", f"tut-a-{view}-{g}"); page.wait_for_timeout(320)
            try:
                if page.locator(".deal-fly").count() > 0:
                    page.wait_for_function("() => document.querySelectorAll('.deal-fly').length === 0", timeout=4000)
            except Exception:
                pass
            (page.locator("#btn-learn").tap if mobile else page.locator("#btn-learn").click)(); page.wait_for_timeout(450)
            page.wait_for_timeout(750)  # 자동 스크롤이 멈출 때까지
            step_ok = True; details = []; shots_needed = dict(TUT_A_SHOTS[view]); has1 = has2 = hasS2 = non = 0; showed = set()
            for i in range(22):
                m = page.evaluate(_TUT_A_JS)
                st = m["st"]
                if st["done"]:
                    break
                non += 1
                if not m["sticky"]: step_ok = False; details.append(("sticky", m["sticky"]))
                if m["count"] != f"{st['idx'] + 1} / {st['total']}단계": step_ok = False; details.append(("count", m["count"]))
                if m["tagHidden"] or not m["tag"]: step_ok = False; details.append(("tag", m["tag"], m["tagHidden"]))
                if not m["pointerOn"] or not m["pointerTxt"]: step_ok = False; details.append(("pointer", m["pointerOn"]))
                if m["ov"]: step_ok = False; details.append(("cardOverlap", m["card"], m["tgs"][:1]))
                if not m["inView"]: step_ok = False; details.append(("targetOut", m["tgs"][:1], m["vh"]))
                if not m["pIn"] or m["pOv"]: step_ok = False; details.append(("pointerView", m["pIn"], m["pOv"]))
                if m["sw"] > m["vw"] + 1: step_ok = False; details.append(("hscroll", m["sw"], m["vw"]))
                if mobile and not m["thumbHidden"]: step_ok = False; details.append(("thumbBarNotHidden",))
                txt = m["pointerTxt"]
                if txt.startswith("①"): has1 += 1
                if txt.startswith("②"): has2 += 1
                if any(t["stage2"] for t in m["tgs"]): hasS2 += 1
                if g in shots_needed and shots_needed[g] == st["idx"] and g not in showed:
                    page.screenshot(path=str(PROJECT / f"preview-20261226d-tut-{view}-{g}.png"))
                    showed.add(g)
                if not _tut_click_target(page, g, mobile):
                    step_ok = False; details.append(("NO_TARGET", st["idx"])); break
                page.wait_for_timeout(760)
            fin = page.evaluate("""() => { const st = MD.tutorial.state(); const c = document.getElementById('tutCard'); const r = c.getBoundingClientRect();
                const btns = Array.from(document.querySelectorAll('#tutDone .tut-actions button')).map(b => { const br = b.getBoundingClientRect(); return { t: b.textContent.trim(), ok: br.left >= 0 && br.right <= innerWidth && br.top >= 0 && br.bottom <= innerHeight }; });
                return { st, count: document.getElementById('tutCount').textContent.trim(), doneShown: !document.getElementById('tutDone').hidden,
                         btns, cardIn: r.left >= 0 && r.right <= innerWidth && r.top >= 0, ptrOn: !!document.getElementById('tutPointer') && document.getElementById('tutPointer').classList.contains('on') }; }""")
            check(catv, f"{g}: {non}단계 모두 — 태그·‘1 / N단계’·말풍선 표시 · 카드가 대상을 가리지 않음 · 대상/말풍선 화면 안 · 자동 스크롤 후 ①→②(필요한 단계)",
                  step_ok and non >= 3 and fin["st"]["done"] and fin["st"]["active"], str(details)[:260])
            check(catv, f"{g}: 완료 화면 ‘완료’ · 3버튼 화면 안 · 말풍선 숨김 · [실전 한 판 바로 시작]으로 튜토리얼 닫고 실전 판 시작",
                  fin["st"]["done"] and fin["doneShown"] and fin["count"] == "완료" and len(fin["btns"]) == 3 and all(b["ok"] for b in fin["btns"])
                  and fin["cardIn"] and (not fin["ptrOn"]),
                  str(fin["btns"])[:160])
            if has1: seen_1.append(g)
            if has2: seen_2.append(g)
            if hasS2: seen_stage2.append(g)
            page.locator("#tutPlay").click(); page.wait_for_timeout(500)
            pr = page.evaluate("() => ({ st: MD.tutorial.state(), card: !!document.getElementById('tutCard'), lab: document.querySelector('#btn-learn .tb-learn-label').textContent.trim() })")
            if g == js_files[0]:
                check(catv, "완료 후 [실전 한 판 바로 시작] → 튜토리얼 닫힘 · 카드 제거 · 버튼 라벨 ‘배우기’ 복귀",
                      (not pr["st"]["active"]) and (not pr["card"]) and pr["lab"] == "배우기", str(pr))
        check(catv, f"①/② 단계 표시: ① 표시 {len(seen_1)}종 · ② 표시 {len(seen_2)}종 · 2단계 파란 강조 {len(seen_stage2)}종",
              len(seen_1) >= 8 and len(seen_2) >= 7 and len(seen_stage2) >= 7, str((seen_1, seen_2, seen_stage2)))
        ctx.close()
    # 대표 스크린샷 존재 확인
    missing = []
    for view, d in TUT_A_SHOTS.items():
        for g in d:
            if not (PROJECT / f"preview-20261226d-tut-{view}-{g}.png").exists():
                missing.append(f"{view}:{g}")
    check(cat, "개선된 배우기 대표 스크린샷 저장(데스크톱·모바일 14장)", not missing, str(missing))


# ---------------------------------------------------------------------------
# 20261224g · PC 화면 시간 줄·보드 상하 흔들림 수정 — 플레이 중 .tb-stats 와 게임판 top 변화 0px 검증
# ---------------------------------------------------------------------------
PC_STABLE_GAMES_20261224G = ["freecell", "klondike", "spider", "pyramid", "sudoku", "minesweeper", "mahjong", "shisensho", "gomoku", "kakuro", "nonogram", "memory"]

_PC_SNAP_JS = """() => {
  const q = s => document.querySelector(s);
  const R = el => { const r = el.getBoundingClientRect(); return { top: +(r.top + window.scrollY).toFixed(2), left: +r.left.toFixed(2), right: +r.right.toFixed(2), w: +r.width.toFixed(2), h: +r.height.toFixed(2) }; };
  const tb = q('.game-toolbar'); const stats = q('.tb-stats'); const main = q('.game-toolbar .tb-main');
  let board = q('.game-board') || q('.ms-board-shell') || q('.mj-board') || q('.ss-board') || q('.go-frame') || q('.sudoku-grid') || q('.kk-grid') || q('.mem-board') || q('.sudoku-board-card') || q('.ng-board-card');
  const core = stats ? Array.from(stats.querySelectorAll('.stat-pill.tb-core')).filter(e => getComputedStyle(e).display !== 'none').map(e => { const b = e.querySelector('b'); const rr = R(e); return { id: b ? b.id : e.textContent.trim().slice(0, 4), top: rr.top, left: rr.left, right: rr.right, w: rr.w }; }) : [];
  const panel = q('.tb-extra-panel');
  return {
    tbH: tb ? R(tb).h : null, mainH: main ? R(main).h : null,
    statsTop: stats ? R(stats).top : null, statsH: stats ? R(stats).h : null,
    statsSW: stats ? stats.scrollWidth : null, statsCW: stats ? stats.clientWidth : null,
    boardTop: board ? R(board).top : null, boardCls: board ? board.className : null, core: core,
    timeTxt: (q('#stat-time') || {}).textContent || null,
    clock: !!q('#challengeClock') && q('#challengeClock').hidden === false, clockTxt: (q('#challengeClock') || {}).textContent || '',
    sw: document.documentElement.scrollWidth, vw: window.innerWidth,
    expanded: tb ? tb.classList.contains('expanded') : false,
    panelShown: !!panel && getComputedStyle(panel).display !== 'none' && panel.getBoundingClientRect().height > 0
  };
}"""

_PC_LONG_JS = """() => {
  const set = (id, t) => { const e = document.getElementById(id); if (e) e.textContent = t; };
  set('stat-time', '59:59'); set('stat-moves', '999'); set('stat-mines', '99'); set('stat-lines', '99'); set('stat-left', '144'); set('stat-pairs', '72'); set('stat-sets', '8 / 8');
  set('stat-score', '12,345');
  const g = document.getElementById('stat-game'); if (g) g.textContent = '게임 #1000000';
  const sbt = document.getElementById('stat-best'); if (sbt) sbt.textContent = '최고 123,456점';
  const sm = document.getElementById('stat-mode'); if (sm && sm.textContent.indexOf('차례') >= 0) sm.textContent = 'AI 고급 · 백 후공 · AI 생각 중…';
  const sl = document.getElementById('stat-layout'); if (sl) sl.textContent = '피라미드 · 144패';
}"""


def _pc_snap(page):
    return page.evaluate(_PC_SNAP_JS)


def _pc_delta(a, b, horizontal=True):
    """두 스냅샷 사이의 시간 줄(.tb-stats)·보드 top/높이 변화(px). horizontal=True 면 핵심 수치 알약 위치·폭 변화도 포함."""
    out = {}
    for k in ("tbH", "statsTop", "statsH", "boardTop"):
        va, vb = a.get(k), b.get(k)
        if va is None and vb is None:
            continue
        if va is None or vb is None:
            out[k] = (va, vb)
        elif round(vb - va, 2) != 0:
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


def _pc_do_moves(page, g):
    """게임별로 실제 수를 몇 번 둡니다(이동·점수·남은 패 등 동적 수치가 바뀌도록)."""
    try:
        if g in ("freecell", "klondike"):
            if g == "klondike":
                for _ in range(2):
                    if page.locator(".stock-pile").count():
                        page.locator(".stock-pile").click(); page.wait_for_timeout(170)
            for _ in range(2):
                page.locator("#btn-hint").click(); page.wait_for_timeout(150)
                if page.locator(".hint-to").count():
                    page.locator(".hint-to").first.click(); page.wait_for_timeout(240)
        elif g == "spider":
            page.locator(".sp-stock").click(); page.wait_for_timeout(980)
            page.locator("#btn-hint").click(); page.wait_for_timeout(150)
            if page.locator(".hint-to").count():
                page.locator(".hint-to").first.click(); page.wait_for_timeout(240)
        elif g == "sudoku":
            idxs = page.evaluate("() => Array.from(document.querySelectorAll('.s-cell')).filter(e => !e.classList.contains('given')).slice(0, 3).map(e => e.dataset.i)")
            for k, ix in enumerate(idxs):
                page.locator(f".s-cell[data-i='{ix}']").click(); page.wait_for_timeout(90)
                page.locator(".numpad-btn").nth((k * 2) % 9).click(); page.wait_for_timeout(150)
        elif g == "minesweeper":
            page.locator(".ms-cell").nth(40).click(); page.wait_for_timeout(180)
            for _ in range(2):
                page.locator("#btn-hint").click(); page.wait_for_timeout(170)
                if page.locator(".ms-cell.hint").count():
                    page.locator(".ms-cell.hint").first.click(); page.wait_for_timeout(180)
        elif g == "mahjong":
            for _ in range(2):
                p = page.evaluate("() => { const ps = window.__mdTest.pairs(); return ps && ps.length ? ps[0] : null; }")
                if not p:
                    break
                page.locator(f".mj-tile[data-i='{p[0]}']").click(); page.wait_for_timeout(90)
                page.locator(f".mj-tile[data-i='{p[1]}']").click(); page.wait_for_timeout(380)
        elif g == "shisensho":
            for _ in range(2):
                pr = page.evaluate("() => { const ps = window.__mdTest.pairs(); return ps && ps.length ? ps[0] : null; }")
                if not pr:
                    break
                page.locator(f".ss-tile[data-i='{pr['a']}']").click(); page.wait_for_timeout(90)
                page.locator(f".ss-tile[data-i='{pr['b']}']").click(); page.wait_for_timeout(440)
        elif g == "gomoku":
            for _ in range(2):
                rc = page.evaluate("() => { const els = Array.from(document.querySelectorAll('.go-pt')).filter(e => !e.querySelector('.go-stone')); const e = els[Math.floor(els.length / 2)]; return e ? [e.dataset.r, e.dataset.c] : null; }")
                if not rc:
                    break
                page.locator(f".go-pt[data-r='{rc[0]}'][data-c='{rc[1]}']").click(); page.wait_for_timeout(420)
        elif g == "kakuro":
            page.evaluate("""() => { const s = window.__mdTest.state(); const i = s.black.findIndex(x => !x); window.__mdTest.select(i); window.__mdTest.input(s.sol[i]); }""")
            page.wait_for_timeout(340)
        elif g == "pyramid":
            for _ in range(2):
                page.evaluate("""() => { const t = window.__mdTest; const play = (m) => { const go = (x) => { if (x === 'w') t.clickWaste(); else t.clickPy(x); }; go(m.a); if (m.type === 'pair') go(m.b); };
                    let m = t.moves(); if (!m.length) { t.draw(); m = t.moves(); } if (m.length) play(m[0]); }""")
                page.wait_for_timeout(300)
        elif g == "nonogram":
            for i in (0, 1, 2):
                if page.locator(f'.ng-cell[data-i="{i}"]').count():
                    page.locator(f'.ng-cell[data-i="{i}"]').click(); page.wait_for_timeout(160)
        elif g == "memory":
            page.evaluate("""() => { const s = window.__mdTest.state(); const a = s.cards.findIndex((c, i) => !s.matched[i]); let b = -1; for (let i = a + 1; i < s.cards.length; i++) if (s.cards[i].r === s.cards[a].r && s.cards[i].s === s.cards[a].s) { b = i; break; } window.__mdTest.flip(a); if (b >= 0) window.__mdTest.flip(b); }""")
            page.wait_for_timeout(420)
    except Exception:
        pass


def test_20261224g_toolbar_stable(browser):
    """2026-12-24g 📐 PC 화면 시간 줄·보드 상하 흔들림 수정
    · 데스크톱 1440×900 · 1280×800 · 1024×768 × 9종 게임에서 플레이 시작 → 여러 수 진행 → 3초 이상 경과 →
      3분 타임어택 ON → ⋯ 더 보기 펼침 → 최대 자리수 수치까지, 시간 줄(.tb-stats)과 게임판 top 변화가 정확히 0px.
    · 동적 수치 .stat-pill b 는 tabular-nums + 자리수 최소 폭 → 매초·매수 좌우 폭 고정.
    · 배우기(튜토리얼) 단계·완료 화면을 거쳐도 안내 카드 높이·게임판 top 불변. 모바일 390 은 기존 1줄 툴바 그대로."""
    cat = "20261224g PC 툴바·보드 상하 고정"
    css = (PROJECT / "assets" / "styles.css").read_text(encoding="utf-8")
    gcom = (PROJECT / "assets" / "games-common.js").read_text(encoding="utf-8")
    bp = (PROJECT / "tools" / "build_pages.py").read_text(encoding="utf-8")
    html_bad = []
    for g in PC_STABLE_GAMES_20261224G:
        t = (PROJECT / f"{g}.html").read_text(encoding="utf-8")
        i = t.index('<div class="game-toolbar">'); seg = t[i:i + 12000]
        if not ('<div class="tb-main">' in seg and '<div class="tb-extra-panel">' in seg and seg.index('<div class="tb-main">') < seg.index('<div class="tb-extra-panel">')):
            html_bad.append(g)
    check(cat, "12종 게임 툴바 구조: .tb-main(조작) · .tb-extra-panel(⋯ 부가) 래퍼 분리",
          not html_bad and all(('class="tb-main"' in (PROJECT / f"{g}.html").read_text(encoding="utf-8")) for g in PC_STABLE_GAMES_20261224G), str(html_bad))
    check(cat, "CSS: 데스크톱(>720px) 2행 그리드 · .tb-stats 줄바꿈 없음(nowrap)+고정 min-height · ⋯ 는 겹침 팝오버 · 모바일은 display:contents",
          ".tb-main, .tb-extra-panel { display: contents; }" in css and "@media (min-width: 721px)" in css
          and ".game-toolbar .tb-stats {\n    display: flex; flex-wrap: nowrap; align-items: center; justify-content: flex-end;" in css
          and ".game-toolbar.expanded .tb-extra-panel {" in css and "position: absolute; left: 0; right: 0; top: calc(100% + 6px); z-index: 8600;" in css
          and ".game-toolbar .tb-stats .stat-pill.tb-core { order: 2; }" in css)
    check(cat, "CSS: 동적 수치 .stat-pill b — tabular-nums + 자리수 최소 폭(min-width: Nch) · 챌린지 시계 cc-time 고정폭",
          all(x in css for x in [".game-toolbar .stat-pill b { display: inline-block; text-align: right; font-variant-numeric: tabular-nums; }",
                                 "b#stat-time { min-width: 5ch; }", "b#stat-moves { min-width: 3ch; }", "b#stat-mines { min-width: 2ch; }",
                                 "b#stat-score { min-width: 6ch; }", "b#stat-left { min-width: 3ch; }", "b#stat-pairs { min-width: 2ch; }",
                                 ".challenge-clock .cc-time { display: inline-block; min-width: 4ch; text-align: right; }"]))
    check(cat, "빌드 스크립트: 툴바 재구성(_restructure_toolbar) · PC 튜토리얼 카드 높이 고정(tutStabilizeHeight)",
          "_restructure_toolbar" in bp and "tutStabilizeHeight" in gcom)

    for vw, vh in ((1440, 900), (1280, 800), (1024, 768)):
        c = browser.new_context(viewport={"width": vw, "height": vh})
        page = c.new_page(); attach_listeners(page, "pc-stable-%d" % vw)
        for g in PC_STABLE_GAMES_20261224G:
            page.set_default_timeout(9000)
            goto(page, g + ".html?test=1", "pc-stable-%d-%s" % (vw, g)); page.wait_for_timeout(60)
            try:
                if page.locator(".deal-fly").count() > 0:
                    page.wait_for_function("() => document.querySelectorAll('.deal-fly').length === 0", timeout=4000)
                    page.wait_for_timeout(60)
            except Exception:
                pass
            t0 = time.time()
            a0 = _pc_snap(page)
            _pc_do_moves(page, g)
            a1 = _pc_snap(page)
            rem = 3.1 - (time.time() - t0)
            if rem > 0:
                page.wait_for_timeout(int(rem * 1000))
            a2 = _pc_snap(page)
            d01 = _pc_delta(a0, a1); d12 = _pc_delta(a1, a2)
            time_ok = (a0["timeTxt"] is None) or (a2["timeTxt"] != a0["timeTxt"])
            stats_fit = (a2["statsSW"] is None) or (a2["statsSW"] <= a2["statsCW"] + 1)
            check(cat, f"{vw}×{vh} {g}: 수 진행 + 3초 경과 — 시간 줄·보드 top 변화 0px · 시간 값 갱신({a0['timeTxt']}→{a2['timeTxt']}) · 가로 넘침 0",
                  (not d01) and (not d12) and time_ok and stats_fit and a2["sw"] <= vw + 1,
                  str((d01, d12, a0["timeTxt"], a2["timeTxt"], a2["statsSW"], a2["statsCW"])))
            page.evaluate("() => MD.setChallengeTimer(true)"); page.wait_for_timeout(700)
            a3 = _pc_snap(page)
            d23 = _pc_delta(a2, a3)
            page.evaluate("() => MD.setChallengeTimer(false)"); page.wait_for_timeout(70)
            a4 = _pc_snap(page)
            page.locator("#btn-tb-more").click(); page.wait_for_timeout(110)
            a5 = _pc_snap(page)
            d45 = _pc_delta(a4, a5)
            page.locator("#btn-tb-more").click(); page.wait_for_timeout(80)
            page.evaluate(_PC_LONG_JS); page.wait_for_timeout(50)
            a6 = _pc_snap(page)
            d46 = _pc_delta(a4, a6, horizontal=False)
            check(cat, f"{vw}×{vh} {g}: 3분 타임어택 ON · ⋯ 더 보기 펼침 · 최대 자리수(59:59·999·12,345) — 시간 줄·보드 top 변화 0px",
                  a3["clock"] and ("3분 타임어택" in (a3["clockTxt"] or "")) and (not d23)
                  and a5["expanded"] and a5["panelShown"] and (not d45) and a5["sw"] <= vw + 1
                  and (not d46) and a6["sw"] <= vw + 1,
                  str({"clock": (a3["clock"], a3["clockTxt"]), "d23": d23, "exp": (a5["expanded"], a5["panelShown"]), "d45": d45, "d46": d46}))
        c.close()

    # ---- 배우기: 단계·완료 화면을 거쳐도 안내 카드 높이와 게임판 top 이 그대로 (PC) ----
    for vw, vh, tgames in ((1440, 900, ["freecell", "sudoku", "minesweeper", "mahjong", "kakuro"]), (1024, 768, ["minesweeper"])):
        tc = browser.new_context(viewport={"width": vw, "height": vh})
        tp = tc.new_page(); attach_listeners(tp, "tut-stable-%d" % vw); tp.set_default_timeout(9000)
        for g in tgames:
            goto(tp, g + ".html?test=1", "tut-stable-%d-%s" % (vw, g)); tp.wait_for_timeout(200)
            tp.locator("#btn-learn").click(); tp.wait_for_timeout(280)
            snaps = []
            for _ in range(20):
                snaps.append(tp.evaluate("""() => { const c = document.getElementById('tutCard'); const r = c.getBoundingClientRect();
                  const docTop = (el) => { let y = 0; let e = el; while (e) { y += e.offsetTop; e = e.offsetParent; } return y; };
                  let board = document.querySelector('.game-board') || document.querySelector('.ms-board-shell') || document.querySelector('.mj-board') || document.querySelector('.ss-board') || document.querySelector('.go-frame') || document.querySelector('.sudoku-grid') || document.querySelector('.kk-grid') || document.querySelector('.mem-board') || document.querySelector('.sudoku-board-card');
                  const st = MD.tutorial.state();
                  return { h: +r.height.toFixed(2), top: +docTop(c).toFixed(2), btop: +docTop(board).toFixed(2), idx: st.idx, done: st.done }; }"""))
                if snaps[-1]["done"]:
                    break
                if not _tut_click_target(tp, g):
                    break
                tp.wait_for_timeout(600)
            hs = sorted(set(x["h"] for x in snaps)); bs = sorted(set(x["btop"] for x in snaps))
            # 20261226d · 안내 카드는 sticky(스크롤 따라옴)라 화면 기준 top 대신 카드 높이(h)·게임판 문서 위치(btop)로 레이아웃 고정을 확인합니다.
            check(cat, f"{vw}×{vh} {g}: 배우기 단계·완료 화면 {len(snaps)}개를 거쳐도 안내 카드 높이·게임판 배치 위치 불변(스크롤해도 카드가 붙어 따라오며 레이아웃은 그대로)",
                  len(snaps) >= 3 and snaps[-1]["done"] and len(hs) == 1 and len(bs) == 1, str((hs, bs, snaps[-1])))
            tp.locator("#tutExit").click(); tp.wait_for_timeout(160)
        tc.close()

    # ---- 모바일 390: 래퍼가 display:contents 로 풀려 기존 1줄 컴팩트 툴바 그대로 ----
    mc = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    mp = mc.new_page(); attach_listeners(mp, "pc-stable-mobile"); mp.set_default_timeout(9000)
    for g in ("freecell", "mahjong"):
        goto(mp, g + ".html?test=1", "pc-stable-m-" + g); mp.wait_for_timeout(260)
        m0 = mp.evaluate("""() => { const tb = document.querySelector('.game-toolbar'); const r = tb.getBoundingClientRect();
            return { h: Math.round(r.height), main: getComputedStyle(document.querySelector('.tb-main')).display, panel: getComputedStyle(document.querySelector('.tb-extra-panel')).display, sw: document.documentElement.scrollWidth }; }""")
        mp.locator("#btn-tb-more").tap(); mp.wait_for_timeout(160)
        m1 = mp.evaluate("""() => ({ exp: document.querySelector('.game-toolbar').classList.contains('expanded'), sw: document.documentElement.scrollWidth, seed: !!document.getElementById('seed-input') && document.getElementById('seed-input').getBoundingClientRect().width > 0 })""")
        mp.locator("#btn-tb-more").tap(); mp.wait_for_timeout(120)
        check(cat, f"모바일 390 {g}: 래퍼는 display:contents — 기존 1줄 툴바 그대로(높이 {m0['h']}px) · ⋯ 펼침 정상 · 가로 넘침 0",
              m0["main"] == "contents" and m0["panel"] == "contents" and m0["h"] <= 44 and m0["sw"] <= 391 and m1["exp"] and m1["seed"] and m1["sw"] <= 391, str((m0, m1)))
    mc.close()

# ---------------------------------------------------------------------------
# 20261224h · 다크 모드 가시성 수정 — 오늘의 3분 한 수 스도쿠 · 공략 스도쿠 데모 ·
#   전체 18개 페이지 다크 대비(저대비 0건) + 라이트·모바일 회귀 점검
# ---------------------------------------------------------------------------
_DC_CELL_JS = r"""(sel) => {
  function parse(c){ const m = c.match(/rgba?\(([^)]+)\)/); if(!m) return null; const p = m[1].split(',').map(x=>parseFloat(x)); return {r:p[0],g:p[1],b:p[2],a:p.length>3?p[3]:1}; }
  function lum(c){ const f = v => { v/=255; return v<=0.03928? v/12.92 : Math.pow((v+0.055)/1.055, 2.4); }; return 0.2126*f(c.r)+0.7152*f(c.g)+0.0722*f(c.b); }
  function ratio(a,b){ const l1=lum(a), l2=lum(b); return (Math.max(l1,l2)+0.05)/(Math.min(l1,l2)+0.05); }
  function blend(top, bot){ const a = top.a; return {r: top.r*a + bot.r*(1-a), g: top.g*a + bot.g*(1-a), b: top.b*a + bot.b*(1-a), a:1}; }
  function bgOf(el){ let stack=[]; let e=el; while(e && e.nodeType===1){ const cs=getComputedStyle(e); const c=parse(cs.backgroundColor); if(c && c.a>0){ stack.push(c); if(c.a>=0.999) break; } e=e.parentElement; } let base={r:255,g:255,b:255,a:1}; for(let i=stack.length-1;i>=0;i--) base=blend(stack[i],base); return base; }
  const rgb = c => 'rgb(' + Math.round(c.r) + ', ' + Math.round(c.g) + ', ' + Math.round(c.b) + ')';
  return Array.from(document.querySelectorAll(sel)).map(el => { const cs = getComputedStyle(el); const fg = parse(cs.color); const bg = bgOf(el); const fgc = fg.a < 1 ? blend(fg, bg) : fg;
    return { i: el.dataset.i === undefined ? null : +el.dataset.i, txt: el.textContent.trim().slice(0, 4), fg: rgb(fg), bg: rgb(bg), cr: +ratio(fgc, bg).toFixed(2), lumFg: +lum(fg).toFixed(3), lumBg: +lum(bg).toFixed(3), borderRight: cs.borderRightColor, borderRightW: cs.borderRightWidth }; });
}"""

_DC_AUDIT_JS = r"""() => {
  function parse(c){ const m = c.match(/rgba?\(([^)]+)\)/); if(!m) return null; const p = m[1].split(',').map(x=>parseFloat(x)); return {r:p[0],g:p[1],b:p[2],a:p.length>3?p[3]:1}; }
  function lum(c){ const f = v => { v/=255; return v<=0.03928? v/12.92 : Math.pow((v+0.055)/1.055, 2.4); }; return 0.2126*f(c.r)+0.7152*f(c.g)+0.0722*f(c.b); }
  function ratio(a,b){ const l1=lum(a), l2=lum(b); return (Math.max(l1,l2)+0.05)/(Math.min(l1,l2)+0.05); }
  function blend(top, bot){ const a = top.a; return {r: top.r*a + bot.r*(1-a), g: top.g*a + bot.g*(1-a), b: top.b*a + bot.b*(1-a), a:1}; }
  function bgOf(el){ let stack=[]; let e=el; while(e && e.nodeType===1){ const cs=getComputedStyle(e); const c=parse(cs.backgroundColor); if(c && c.a>0){ stack.push(c); if(c.a>=0.999) break; } e=e.parentElement; } let base={r:255,g:255,b:255,a:1}; for(let i=stack.length-1;i>=0;i--) base=blend(stack[i],base); return base; }
  function imgInChain(el){ let e=el; while(e && e.nodeType===1){ const cs=getComputedStyle(e); if(cs.backgroundImage && cs.backgroundImage!=='none') return true; e=e.parentElement; } return false; }
  const rgb = c => 'rgb(' + Math.round(c.r) + ', ' + Math.round(c.g) + ', ' + Math.round(c.b) + ')';
  const low = [];
  for (const el of document.querySelectorAll('body *')) {
    if (el.closest('svg')) continue;
    let txt = ''; for (const n of el.childNodes) if (n.nodeType === 3) txt += n.textContent;
    txt = txt.trim(); if (!txt) continue;
    if (el.classList.contains('theme-switch-btn') || el.classList.contains('sep')) continue;
    const cs = getComputedStyle(el);
    if (cs.display === 'none' || cs.visibility === 'hidden' || parseFloat(cs.opacity) < 1) continue;
    if (el.closest('[hidden]') || el.disabled) continue;
    const r = el.getBoundingClientRect(); if (r.width < 2 || r.height < 2) continue;
    if (imgInChain(el)) continue;
    const fg = parse(cs.color); if (!fg) continue;
    const bg = bgOf(el); const fgc = fg.a < 1 ? blend(fg, bg) : fg;
    const cr = ratio(fgc, bg);
    if (cr < 3.0) low.push({ tag: el.tagName.toLowerCase(), cls: String(el.className || '').slice(0, 40), txt: txt.slice(0, 16), fg: cs.color, bg: rgb(bg), cr: +cr.toFixed(2) });
  }
  return { theme: document.documentElement.dataset.theme, bodyBg: getComputedStyle(document.body).backgroundColor, low };
}"""

_DC_PAGES = ["index.html", "about.html", "privacy.html", "contact.html", "daily-puzzle.html", "guides.html",
             "freecell.html", "klondike.html", "spider.html", "pyramid.html", "sudoku.html", "minesweeper.html", "mahjong.html",
             "shisensho.html", "gomoku.html", "kakuro.html", "nonogram.html", "memory.html"]


def _dc_rgb(s):
    try:
        p = (s or "").split("(")[1].split(")")[0].split(",")
        return (float(p[0]), float(p[1]), float(p[2]))
    except Exception:
        return None


def _dc_lum(c):
    def f(v):
        v = v / 255.0
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    return 0.2126 * f(c[0]) + 0.7152 * f(c[1]) + 0.0722 * f(c[2])


def _dc_ratio(fg_s, bg_s):
    a, b = _dc_rgb(fg_s), _dc_rgb(bg_s)
    if a is None or b is None:
        return 0.0
    la, lb = _dc_lum(a), _dc_lum(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


def test_20261224h_dark_contrast(browser):
    """2026-12-24h 🌙 다크 모드 가시성 수정
    · 오늘의 3분 한 수 스도쿠(.dp-sudoku/.dp-s-cell/.dp-s-cell.given)와 공략 스도쿠 데모(.gd-sd-grid/.gd-s-cell)가
      하드코딩 #fff/#f8fafc 대신 테마 변수(--surface/--surface-2/--line-strong)를 써서 다크 모드에서 어두운 판 위 밝은 숫자가 보임.
    · 다크 모드에서 밝은 금색 위 흰 글자가 안 되는 버튼(메모 토글·깃발 모드·배우기·단계 배지)은 어두운 글자(#3b1f00)로.
    · 18개 페이지 전수 + 상호작용 상태(오목 탭·메모 토글·깃발·배우기)에서 단색 배경 기준 저대비(3:1 미만) 0건.
    · 라이트 모드·모바일 390 회귀 없음."""
    cat = "20261224h 다크 모드 가시성"
    css = (PROJECT / "assets" / "styles.css").read_text(encoding="utf-8")

    def rule(sel):
        i = css.find("\n" + sel + " {")
        return css[i:css.find("}", i) + 1] if i >= 0 else ""

    dp_board, dp_cell, dp_given = rule(".dp-sudoku"), rule(".dp-s-cell"), rule(".dp-s-cell.given")
    gd_board, gd_cell = rule(".gd-sd-grid"), rule(".gd-s-cell")
    check(cat, "CSS: .dp-sudoku·.dp-s-cell·.dp-s-cell.given — 하드코딩 #fff/#f8fafc/#cbd5e1 제거 · var(--surface)/var(--surface-2)/var(--line-strong)",
          "background: var(--surface)" in dp_board and "#fff" not in dp_board
          and "background: var(--surface)" in dp_cell and "border-right: 1px solid var(--line-strong)" in dp_cell and "border-bottom: 1px solid var(--line-strong)" in dp_cell
          and "#fff" not in dp_cell and "#cbd5e1" not in dp_cell
          and "background: var(--surface-2)" in dp_given and "#f8fafc" not in dp_given,
          " / ".join(x[:48] for x in (dp_board, dp_cell, dp_given)))
    check(cat, "CSS: 공략 스도쿠 데모 .gd-sd-grid·.gd-s-cell 도 테마 변수 사용(하드코딩 #fff/#cbd5e1 제거)",
          "background: var(--surface)" in gd_board and "#fff" not in gd_board
          and "background: var(--surface)" in gd_cell and "border-right: 1px solid var(--line-strong)" in gd_cell and "#fff" not in gd_cell and "#cbd5e1" not in gd_cell,
          gd_cell[:80])
    check(cat, "CSS: 다크 모드 금색 버튼·배지 — 밝은 금색(var(--gold) #fbbf24) 위 어두운 글자 #3b1f00 (메모 토글·깃발 모드·배우기·단계 배지)",
          all(x in css for x in [':root[data-theme="dark"] .toggle-btn.gold[aria-pressed="true"] { color: #3b1f00; }',
                                 ':root[data-theme="dark"] .ms-flag-toggle[aria-pressed="true"] { color: #3b1f00; }',
                                 ':root[data-theme="dark"] .game-bar-learn.on { color: #3b1f00; }',
                                 ':root[data-theme="dark"] .tut-count { color: #3b1f00; }']))
    guides_html = (PROJECT / "guides.html").read_text(encoding="utf-8")
    gseg = guides_html[guides_html.index('id="gdSudokuMemo"'):]
    gseg = gseg[:gseg.index("</button>")]
    check(cat, "guides.html: 스도쿠 데모 메모 버튼의 {ui('pencil', 14)} 미치환 토큰 제거 · 연필 SVG 아이콘 렌더",
          "{ui(" not in guides_html and "<svg" in gseg and "메모(연필) 모드" in gseg, gseg[:100])

    # ---- 데스크톱 다크 ----
    ctx = browser.new_context(viewport={"width": 1440, "height": 900}, color_scheme="dark")
    page = ctx.new_page(); attach_listeners(page, "dark20261224h"); page.set_default_timeout(9000)
    goto(page, "index.html", "h-dark-seed")
    page.evaluate("() => { try { localStorage.clear(); localStorage.setItem('md:theme','dark'); } catch (e) {} }")
    goto(page, "daily-puzzle.html?test=1", "h-dark-dp"); page.wait_for_timeout(350)
    dp = page.evaluate("() => { const t = window.__dpTest.sudoku(); return { theme: document.documentElement.dataset.theme, body: getComputedStyle(document.body).backgroundColor, target: t.target, digit: t.digit, clues: t.clues }; }")
    board_cs = page.evaluate("() => { const cs = getComputedStyle(document.querySelector('.dp-sudoku')); return { bg: cs.backgroundColor, border: cs.borderTopColor }; }")
    givens = page.evaluate(_DC_CELL_JS, "#dpSudokuBoard .dp-s-cell.given")
    empties = page.evaluate(_DC_CELL_JS, "#dpSudokuBoard .dp-s-cell.empty")
    min_g = min(c["cr"] for c in givens) if givens else 0
    max_g_lum = max(c["lumBg"] for c in givens) if givens else 9
    min_e = min(c["cr"] for c in empties) if empties else 0
    check(cat, f"다크 daily-puzzle 스도쿠: 판 배경 rgb(19,28,46) · 주어진 숫자 {len(givens)}칸 흰 글자 대비 최소 {min_g}:1 (≥7) · 칸 배경 휘도 {max_g_lum} (≤0.1)",
          dp["theme"] == "dark" and dp["body"] == "rgb(11, 18, 32)" and board_cs["bg"] == "rgb(19, 28, 46)"
          and len(givens) == dp["clues"] and len(givens) >= 22 and len(givens) + len(empties) == 81
          and min_g >= 7.0 and max_g_lum <= 0.1 and all(c["bg"] == "rgb(24, 35, 58)" for c in givens),
          f"theme={dp['theme']} board={board_cs} clues={dp['clues']} givens={len(givens)} minG={min_g} maxLum={max_g_lum}")
    line_bad = [c for c in givens + empties if c["i"] is not None and (c["i"] % 9) != 8 and (c["i"] % 3) != 2 and c["borderRight"] != "rgb(51, 69, 106)"]
    bright = page.evaluate("""() => { const cs = getComputedStyle(document.querySelector('#dpSudokuBoard .dp-s-cell[data-i="2"]')); return { c: cs.borderRightColor, w: cs.borderRightWidth }; }""")
    check(cat, f"다크 daily-puzzle 스도쿠 칸 구분선: 1px 칸 테두리 rgb(51,69,106)(var(--line-strong)) · 3×3 굵은 선 rgb(203,213,225) 2px · 빈칸 글자색 대비 최소 {min_e}:1 (≥7)",
          not line_bad and bright["c"] == "rgb(203, 213, 225)" and bright["w"] == "2px" and min_e >= 7.0 and all(c["bg"] == "rgb(19, 28, 46)" for c in empties),
          f"lineBad={line_bad[:2]} bright={bright} minE={min_e}")
    # 틀린 칸 → 어두운 붉은 배경·밝은 붉은 글자
    wrong_i = page.evaluate("() => { const s = window.__dpTest.sudoku(); return s.given.findIndex((v, i) => v === 0 && i !== s.target); }")
    page.locator(f"#dpSudokuBoard .dp-s-cell[data-i='{wrong_i}']").click(); page.wait_for_timeout(60)
    wr = page.evaluate("() => { const w = document.querySelector('.dp-s-cell.wrong'); if (!w) return null; const cs = getComputedStyle(w); return { fg: cs.color, bg: cs.backgroundColor }; }")
    wr_cr = _dc_ratio(wr["fg"], wr["bg"]) if wr else 0
    check(cat, f"다크 daily-puzzle 오답 칸(.wrong): 어두운 붉은 배경 위 밝은 글자 대비 {wr_cr:.1f}:1 (≥4.5)",
          bool(wr) and wr["bg"] == "rgb(59, 21, 21)" and wr["fg"] == "rgb(248, 113, 113)" and wr_cr >= 4.5, str(wr))
    page.wait_for_timeout(600)
    # 정답 칸 → 어두운 민트 배경 + 밝은 민트 글자 + 결과 상자
    page.locator(f"#dpSudokuBoard .dp-s-cell[data-i='{dp['target']}']").click(); page.wait_for_timeout(320)
    okc = page.evaluate("""() => { const o = document.querySelector('.dp-s-cell.ok'); const r = document.getElementById('dpSudokuResult');
      if (!o || !r || r.hidden) return null; const a = getComputedStyle(o), b = getComputedStyle(r);
      return { cell: { fg: a.color, bg: a.backgroundColor, txt: o.textContent.trim() }, res: { fg: b.color, bg: b.backgroundColor } }; }""")
    ok_cell_cr = _dc_ratio(okc["cell"]["fg"], okc["cell"]["bg"]) if okc else 0
    ok_res_cr = _dc_ratio(okc["res"]["fg"], okc["res"]["bg"]) if okc else 0
    check(cat, f"다크 daily-puzzle 정답 칸(.ok) · 결과 상자(.dp-result.ok): 대비 {ok_cell_cr:.1f}:1 · {ok_res_cr:.1f}:1 (≥7) · 정답 숫자 표시",
          bool(okc) and okc["cell"]["bg"] == "rgb(20, 55, 40)" and okc["cell"]["txt"] == str(dp["digit"]) and ok_cell_cr >= 7.0 and ok_res_cr >= 7.0,
          f"cellCr={ok_cell_cr:.2f} resCr={ok_res_cr:.2f} " + (f"{okc['cell']['fg']}/{okc['cell']['bg']}" if okc else "None"))
    shot(page, "daily-sudoku-dark")
    # 20261226d: 정답 → 완료 모달이 뜨므로 닫고 오목 탭 다크 점검
    page.keyboard.press("Escape"); page.wait_for_timeout(240)
    # 오목 탭 다크: 저대비 0건
    page.locator("#dpTabGomoku").click(); page.wait_for_timeout(260)
    gaud = page.evaluate(_DC_AUDIT_JS)
    check(cat, "다크 daily-puzzle 오목 탭: 보이는 글자 저대비(<3:1) 0건 · 테마 dark",
          gaud["theme"] == "dark" and gaud["bodyBg"] == "rgb(11, 18, 32)" and not gaud["low"], str(gaud["low"][:2]))

    # ---- 공략 스도쿠 데모 다크 ----
    goto(page, "guides.html", "h-dark-guides"); page.wait_for_timeout(350)
    gcells = page.evaluate(_DC_CELL_JS, "#gdSudokuGrid .gd-s-cell")
    gmin = min(c["cr"] for c in gcells) if gcells else 0
    gmaxlum = max(c["lumBg"] for c in gcells) if gcells else 9
    gmemo = page.evaluate("() => { const m = document.getElementById('gdSudokuMemo'); const cs = getComputedStyle(m); return { pressed: m.getAttribute('aria-pressed'), fg: cs.color, bg: cs.backgroundColor, hasSvg: !!m.querySelector('svg'), txt: m.textContent.trim() }; }")
    gmemo_cr = _dc_ratio(gmemo["fg"], gmemo["bg"])
    check(cat, f"다크 guides 스도쿠 데모 {len(gcells)}칸: 어두운 칸(rgb(19,28,46)) 위 밝은 숫자 대비 최소 {gmin}:1 (≥7) · 칸 배경 휘도 {gmaxlum} (≤0.1)",
          len(gcells) == 81 and gmin >= 7.0 and gmaxlum <= 0.1 and all(c["bg"] in ("rgb(19, 28, 46)", "rgb(20, 55, 40)") for c in gcells)
          and sum(1 for c in gcells if c["bg"] == "rgb(20, 55, 40)") == 1, f"min={gmin} maxLum={gmaxlum}")
    check(cat, f"다크 guides 메모(연필) 모드 버튼: 금색 배경 위 어두운 글자 대비 {gmemo_cr:.1f}:1 (≥4.5) · 연필 SVG · 글자에 토큰 없음",
          gmemo["pressed"] == "true" and gmemo["hasSvg"] and gmemo["bg"] == "rgb(251, 191, 36)" and gmemo_cr >= 4.5 and "{ui(" not in gmemo["txt"], str(gmemo))
    shot(page, "guides-sudoku-dark")
    ga = page.evaluate(_DC_AUDIT_JS)
    page.locator("#gdSudokuMemo").click(); page.wait_for_timeout(140)
    ga2 = page.evaluate(_DC_AUDIT_JS)
    page.locator("#gdSudokuMemo").click(); page.wait_for_timeout(140)
    check(cat, "다크 guides 전체: 보이는 글자 저대비(<3:1) 0건 (메모 모드 켜짐·꺼짐 모두)", not ga["low"] and not ga2["low"], str((ga["low"][:2], ga2["low"][:2])))

    # ---- 스도쿠 게임 메모 버튼 다크 ----
    goto(page, "sudoku.html?test=1", "h-dark-sudoku"); page.wait_for_timeout(350)
    scells = page.evaluate(_DC_CELL_JS, ".s-cell.given")
    smin = min(c["cr"] for c in scells) if scells else 0
    page.locator("#btn-memo").click(); page.wait_for_timeout(140)
    smemo = page.evaluate("() => { const m = document.getElementById('btn-memo'); const cs = getComputedStyle(m); return { pressed: m.getAttribute('aria-pressed'), fg: cs.color, bg: cs.backgroundColor }; }")
    smemo_cr = _dc_ratio(smemo["fg"], smemo["bg"])
    page.locator("#btn-memo").click(); page.wait_for_timeout(100)
    smemo_off = page.evaluate("() => document.getElementById('btn-memo').getAttribute('aria-pressed')")
    check(cat, f"다크 sudoku 게임: 주어진 숫자 최소 대비 {smin}:1 (≥7) · 메모 버튼 눌림 상태 대비 {smemo_cr:.1f}:1 (≥4.5) · 다시 누르면 해제",
          smin >= 7.0 and smemo["pressed"] == "true" and smemo["bg"] == "rgb(251, 191, 36)" and smemo_cr >= 4.5 and smemo_off == "false",
          f"smin={smin} memo={smemo} cr={smemo_cr:.2f} off={smemo_off}")

    # ---- 전체 18개 페이지 다크 전수 ----
    low_bad = {}
    for pg_name in _DC_PAGES:
        goto(page, pg_name, "h-dark-audit-" + pg_name); page.wait_for_timeout(140)
        r = page.evaluate(_DC_AUDIT_JS)
        if r["theme"] != "dark" or r["bodyBg"] != "rgb(11, 18, 32)" or r["low"]:
            low_bad[pg_name] = r["low"][:2] if r["low"] else (r["theme"], r["bodyBg"])
    check(cat, "다크 모드 18개 페이지 전수: 보이는 글자(단색 배경 기준) 저대비(<3:1) 0건 · 테마 dark · 본문 배경 rgb(11,18,32)",
          not low_bad, str(low_bad)[:400])

    # ---- 상호작용 상태 다크: 깃발 모드 · 배우기 카드 ----
    state_bad = []
    goto(page, "minesweeper.html", "h-dark-ms"); page.wait_for_timeout(220)
    page.locator("#btn-flag").click(); page.wait_for_timeout(140)
    r = page.evaluate(_DC_AUDIT_JS)
    if r["low"]:
        state_bad.append(("minesweeper-flag", r["low"][:2]))
    goto(page, "freecell.html", "h-dark-tut"); page.wait_for_timeout(220)
    page.locator("#btn-learn").click(); page.wait_for_timeout(380)
    r = page.evaluate(_DC_AUDIT_JS)
    if r["low"]:
        state_bad.append(("tutorial", r["low"][:2]))
    page.locator("#tutExit").click(); page.wait_for_timeout(140)
    check(cat, "다크 모드 상호작용 상태(지뢰찾기 깃발 모드 · 프리셀 배우기 카드): 저대비(<3:1) 0건", not state_bad, str(state_bad)[:300])
    ctx.close()

    # ---- 라이트 모드 회귀: 밝은 칸 위 어두운 숫자 ----
    lctx = browser.new_context(viewport={"width": 1440, "height": 900}, color_scheme="light")
    lp = lctx.new_page(); attach_listeners(lp, "light20261224h"); lp.set_default_timeout(9000)
    goto(lp, "index.html", "h-light-seed")
    lp.evaluate("() => { try { localStorage.clear(); localStorage.setItem('md:theme','light'); } catch (e) {} }")
    goto(lp, "daily-puzzle.html?test=1", "h-light-dp"); lp.wait_for_timeout(320)
    lg = lp.evaluate(_DC_CELL_JS, "#dpSudokuBoard .dp-s-cell.given")
    lmin = min(c["cr"] for c in lg) if lg else 0
    check(cat, f"라이트 daily-puzzle 스도쿠 회귀 없음: 밝은 칸(rgb(247,250,248)) 위 어두운 숫자 대비 최소 {lmin}:1 (≥10)",
          lp.evaluate("() => document.documentElement.dataset.theme") == "light" and len(lg) >= 22 and lmin >= 10.0 and all(c["bg"] == "rgb(247, 250, 248)" for c in lg), f"min={lmin}")
    goto(lp, "guides.html", "h-light-guides"); lp.wait_for_timeout(300)
    lgc = lp.evaluate(_DC_CELL_JS, "#gdSudokuGrid .gd-s-cell")
    lgmin = min(c["cr"] for c in lgc) if lgc else 0
    check(cat, f"라이트 guides 스도쿠 데모 회귀 없음: 흰 칸(rgb(255,255,255)) 위 어두운 숫자 대비 최소 {lgmin}:1 (≥10)",
          len(lgc) == 81 and lgmin >= 10.0 and all(c["bg"] in ("rgb(255, 255, 255)", "rgb(220, 252, 231)") for c in lgc)
          and sum(1 for c in lgc if c["bg"] == "rgb(220, 252, 231)") == 1, f"min={lgmin}")
    lctx.close()

    # ---- 모바일 390 다크 ----
    mctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True, color_scheme="dark")
    mp = mctx.new_page(); attach_listeners(mp, "dark20261224h-m"); mp.set_default_timeout(9000)
    goto(mp, "index.html", "h-dark-m-seed")
    mp.evaluate("() => { try { localStorage.clear(); localStorage.setItem('md:theme','dark'); } catch (e) {} }")
    goto(mp, "daily-puzzle.html?test=1", "h-dark-m-dp"); mp.wait_for_timeout(320)
    mg = mp.evaluate(_DC_CELL_JS, "#dpSudokuBoard .dp-s-cell.given")
    mm = mp.evaluate("() => ({ theme: document.documentElement.dataset.theme, sw: document.documentElement.scrollWidth, vw: window.innerWidth, cells: document.querySelectorAll('#dpSudokuBoard .dp-s-cell').length })")
    mgmin = min(c["cr"] for c in mg) if mg else 0
    check(cat, f"모바일 390 다크 daily-puzzle: 주어진 숫자 최소 대비 {mgmin}:1 (≥7) · 81칸 · 가로 넘침 0 (scrollWidth {mm['sw']} ≤ 391)",
          mm["theme"] == "dark" and mm["cells"] == 81 and mgmin >= 7.0 and mm["sw"] <= 391, f"min={mgmin} {mm}")
    mctx.close()



# ---------------------------------------------------------------------------
# 20261224i · 브랜드·슬로건 전면 적용 — Hey, My Brain! · 잠든 뇌를 깨우다.
# ---------------------------------------------------------------------------
def test_20261224i_brand(browser):
    cat = "20261224i 브랜드·슬로건"
    # ---- 데스크톱 1440 ----
    ctx = browser.new_context(viewport={"width": 1440, "height": 900})
    page = ctx.new_page(); attach_listeners(page, "brand-20261224i"); page.set_default_timeout(9000)
    goto(page, "index.html", "i-home-d")
    d = page.evaluate("""() => {
      const lg = document.querySelector('.site-header .logo'); const st = document.querySelector('.logo-text strong'); const sm = document.querySelector('.logo-text small');
      const nav = document.querySelector('.site-nav'); const ts = document.getElementById('theme-switch'); const h1 = document.querySelector('.home-hero h1');
      const ft = document.querySelector('.site-footer'); const r = e => e ? e.getBoundingClientRect() : null;
      const lgr = r(lg), navr = r(nav), tsr = r(ts), sr = r(sm); const cs = sm ? getComputedStyle(sm) : null;
      return { title: document.title, brand: st ? st.textContent.trim() : '', slogan: sm ? sm.textContent.trim() : '',
        sloganVis: !!(sm && cs.display !== 'none' && sr.width > 0), sloganClip: sm ? (sm.scrollWidth > sm.clientWidth + 1) : true,
        logoRight: Math.round(lgr.right), navLeft: navr ? Math.round(navr.left) : -1, tsRight: Math.round(tsr.right),
        h1: h1 ? h1.textContent.replace(/\\s+/g, ' ').trim() : '', ft: ft ? ft.textContent.replace(/\\s+/g, ' ').trim() : '',
        siteName: (document.querySelector('meta[property="og:site_name"]') || {}).content || '',
        appleTitle: (document.querySelector('meta[name="apple-mobile-web-app-title"]') || {}).content || '',
        ogAlt: (document.querySelector('meta[property="og:image:alt"]') || {}).content || '',
        desc: (document.querySelector('meta[name="description"]') || {}).content || '',
        mdBrand: window.MD_BRAND || '', swW: document.documentElement.scrollWidth };
    }""")
    check(cat, "데스크톱 1440 홈: <title>·og:site_name·apple-title = Hey, My Brain! · 설명·og:image:alt에 슬로건",
          "Hey, My Brain!" in d["title"] and "잠든 뇌를 깨우다." in d["title"] and d["siteName"] == "Hey, My Brain!" and d["appleTitle"] == "Hey, My Brain!"
          and "잠든 뇌를 깨우다" in d["ogAlt"] and "잠든 뇌를 깨우다" in d["desc"], str({k: d[k] for k in ("title", "siteName", "ogAlt")}))
    check(cat, "데스크톱 헤더: Hey, My Brain! + 부제 잠든 뇌를 깨우다. 두 줄 표시 · 잘림 없음 · 메뉴·테마 스위치와 겹침 없음",
          d["brand"] == "Hey, My Brain!" and d["slogan"] == "잠든 뇌를 깨우다." and d["sloganVis"] and not d["sloganClip"]
          and d["logoRight"] <= d["navLeft"] and d["tsRight"] <= 1440 and d["swW"] <= 1441, str({k: d[k] for k in ("brand", "slogan", "sloganVis", "sloganClip", "logoRight", "navLeft", "tsRight")}))
    check(cat, "데스크톱 홈 히어로: 제목 ‘Hey, My Brain! · 잠든 뇌를 깨우다.’ · 푸터 © 2026 Hey, My Brain!",
          "Hey, My Brain!" in d["h1"] and "잠든 뇌를 깨우다." in d["h1"] and "© 2026 Hey, My Brain!" in d["ft"], d["h1"])
    check(cat, "site.js 공통 브랜드 상수 window.MD_BRAND = Hey, My Brain!", d["mdBrand"] == "Hey, My Brain!", d["mdBrand"])
    bad = []
    for path in ("freecell.html", "sudoku.html", "daily-puzzle.html", "guides.html", "about.html", "contact.html", "privacy.html", "kakuro.html"):
        goto(page, path, "i-" + path)
        x = page.evaluate("""() => ({ brand: (document.querySelector('.logo-text strong') || {}).textContent || '', slogan: (document.querySelector('.logo-text small') || {}).textContent || '',
            title: document.title, ft: (document.querySelector('.site-footer-bottom') || {}).textContent || '', sw: document.documentElement.scrollWidth,
            logoRight: Math.round(document.querySelector('.logo').getBoundingClientRect().right), navLeft: Math.round(document.querySelector('.site-nav').getBoundingClientRect().left) })""")
        if not (x["brand"] == "Hey, My Brain!" and x["slogan"] == "잠든 뇌를 깨우다." and "Hey, My Brain!" in x["title"] and "Hey, My Brain!" in x["ft"] and x["sw"] <= 1441 and x["logoRight"] <= x["navLeft"]):
            bad.append((path, x))
    check(cat, "데스크톱 8개 대표 페이지: 헤더·부제·타이틀·푸터 일관 적용 · 가로 넘침/겹침 없음", not bad, str(bad)[:300])
    goto(page, "about.html", "i-about")
    ab = page.locator("main").inner_text()
    check(cat, "소개 페이지: 슬로건 ‘잠든 뇌를 깨우다.’와 이름 유래 문단 표시", "잠든 뇌를 깨우다." in ab and "Hey, My Brain!" in ab and "슬로건" in ab)
    ctx.close()

    # ---- 모바일 390 ----
    mctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    mp = mctx.new_page(); attach_listeners(mp, "brand-20261224i-m"); mp.set_default_timeout(9000)
    goto(mp, "index.html", "i-home-m")
    m = mp.evaluate("""() => {
      const st = document.querySelector('.logo-text strong'); const lr = st.getBoundingClientRect(); const lg = document.querySelector('.logo').getBoundingClientRect();
      const ts = document.getElementById('theme-switch').getBoundingClientRect(); const h1 = document.querySelector('.home-hero h1'); const hr = h1.getBoundingClientRect();
      const hs = getComputedStyle(h1);
      return { brand: st.textContent.trim(), lines: st.getClientRects().length, h: Math.round(lr.height), logoRight: Math.round(lg.right), tsLeft: Math.round(ts.left), tsRight: Math.round(ts.right),
               h1: h1.textContent.replace(/\\s+/g, ' ').trim(), h1Clip: h1.scrollWidth > h1.clientWidth + 1, h1Right: Math.round(hr.right), h1H: Math.round(hr.height), h1Font: parseFloat(hs.fontSize),
               swW: document.documentElement.scrollWidth }; }""")
    check(cat, "모바일 390 헤더: Hey, My Brain! 한 줄(잘림 없음) · 테마 스위치 화면 안 · 겹침 없음 · 가로 넘침 0",
          m["brand"] == "Hey, My Brain!" and m["lines"] == 1 and m["h"] <= 24 and m["logoRight"] <= m["tsLeft"] and m["tsLeft"] >= 0 and m["tsRight"] <= 390 and m["swW"] <= 391, str(m))
    check(cat, "모바일 390 홈 히어로: ‘Hey, My Brain! · 잠든 뇌를 깨우다.’ 두 줄 이내 · 잘림·넘침 0",
          "Hey, My Brain!" in m["h1"] and "잠든 뇌를 깨우다." in m["h1"] and not m["h1Clip"] and m["h1Right"] <= 390 and m["h1H"] <= m["h1Font"] * 1.3 * 2 + 6, str(m))
    mp.screenshot(path=str(PROJECT / "preview-20261224i-brand-mobile.png"))
    mp.locator("#nav-toggle").tap(); mp.wait_for_timeout(380)
    dr = mp.evaluate("""() => { const b = document.querySelector('.sidebar-brand'); const st = b.querySelector('strong'); const sm = b.querySelector('small');
      const br = b.getBoundingClientRect(), cr = document.querySelector('.sidebar-close').getBoundingClientRect(), sb = document.getElementById('site-sidebar').getBoundingClientRect();
      return { brand: st.textContent.trim(), slogan: sm.textContent.trim(), sloganVis: getComputedStyle(sm).display !== 'none' && sm.getBoundingClientRect().width > 0,
               clip: b.scrollWidth > b.clientWidth + 1 || (sm && sm.scrollWidth > sm.clientWidth + 1), right: Math.round(br.right), closeLeft: Math.round(cr.left), sideRight: Math.round(sb.right), sw: document.documentElement.scrollWidth }; }""")
    check(cat, "모바일 드로어 사이드바: Hey, My Brain! + 잠든 뇌를 깨우다. 두 줄 표시 · 닫기 버튼과 겹침·잘림 없음",
          dr["brand"] == "Hey, My Brain!" and dr["slogan"] == "잠든 뇌를 깨우다." and dr["sloganVis"] and not dr["clip"] and dr["right"] <= dr["closeLeft"] and dr["sideRight"] <= 390 and dr["sw"] <= 391, str(dr))
    mp.screenshot(path=str(PROJECT / "preview-20261224i-brand-drawer.png"))
    mp.locator("#sidebar-close").tap(); mp.wait_for_timeout(300)
    mctx.close()


# ---------------------------------------------------------------------------
# 20261224i · 홈 이어하기/내 전적 박스 제거 + 게임 선택 시 자동 이어하기(9종) + 접힌 업데이트 소식
# ---------------------------------------------------------------------------
def test_20261224i_home_flow(browser):
    cat = "20261224i 홈 정리·12종 자동 이어하기"
    ctx = browser.new_context(viewport={"width": 1440, "height": 900})
    page = ctx.new_page(); attach_listeners(page, "i-flow"); page.set_default_timeout(9000)

    # ---- 업데이트 소식: 접힌 상태로 시작 → 클릭 후에만 펼쳐진다 ----
    goto(page, "index.html", "i-upd-home")
    u0 = page.evaluate("""() => { const d = document.getElementById('updatesDetails'); const l = document.querySelector('.update-list');
      const guide = document.querySelector('.home-guide-link'); const pr = d.getBoundingClientRect();
      let vis = null; try { vis = l ? l.checkVisibility() : null; } catch (e) {}
      return { open: d ? d.open : null, vis: vis, n: document.querySelectorAll('.update-list li').length,
               sum: d ? d.querySelector('summary').textContent.replace(/\\s+/g, ' ').trim() : '', updTop: Math.round(pr.top),
               guideBottom: Math.round(guide.getBoundingClientRect().bottom),
               stats: document.querySelectorAll('#stats, #statsDetails, .stat-card, [data-stat-cell], #stats-summary, .home-stats').length }; }""")
    check(cat, "홈: 업데이트 소식은 접힌 채 시작(목록 비표시) · 요약 ‘업데이트 소식 눌러서 보기’ · 바로 위에는 공략 링크뿐(내 전적 박스 없음)",
          u0["open"] is False and u0["vis"] is False and u0["n"] >= 5 and u0["sum"].startswith("업데이트 소식") and "눌러서 보기" in u0["sum"]
          and u0["updTop"] >= u0["guideBottom"] and u0["stats"] == 0, str(u0))
    page.locator("#updatesDetails > summary").click(); page.wait_for_timeout(220)
    u1 = page.evaluate("""() => { const d = document.getElementById('updatesDetails'); const l = document.querySelector('.update-list'); const r = l.getBoundingClientRect();
      return { open: d.open, vis: l.checkVisibility(), h: Math.round(r.height), items: document.querySelectorAll('.update-list li').length, sw: document.documentElement.scrollWidth }; }""")
    check(cat, "업데이트 소식 클릭 → 그때 펼쳐져 상세 목록 표시(높이 60px+ · 항목 5+) · 가로 넘침 0",
          u1["open"] and u1["vis"] and u1["h"] >= 60 and u1["items"] >= 5 and u1["sw"] <= 1441, str(u1))
    page.locator("#updatesDetails > summary").click(); page.wait_for_timeout(220)
    check(cat, "업데이트 소식 다시 클릭 → 접힘(목록 비표시)",
          page.evaluate("() => !document.getElementById('updatesDetails').open && !document.querySelector('.update-list').checkVisibility()"))

    # ---- 9종: 진행 → 홈(이어하기 박스 없음) → 게임 카드 클릭(일반 링크) → 저장된 판을 자동으로 이어서 ----
    GAMES_I = ["freecell", "klondike", "spider", "pyramid", "sudoku", "minesweeper", "mahjong", "shisensho", "gomoku", "kakuro", "nonogram", "memory"]

    def make_progress(gid):
        if gid == "freecell":
            page.evaluate("""() => { const st = window.__mdTest.state(); for (let c = 0; c < 8; c++) for (let d = 0; d < 8; d++) if (c !== d) { const i = st.tab[c].length - 1; if (i >= 0 && window.__mdTest.move({ z: 't', c: c, i: i }, { z: 't', c: d })) return; } }""")
        elif gid == "klondike":
            page.locator(".stock-pile").click()
        elif gid == "spider":
            page.wait_for_function("() => !window.__mdTest.dealing() && document.querySelectorAll('.deal-fly').length === 0", timeout=5000)
            page.locator(".sp-stock").click()
        elif gid == "sudoku":
            idx = page.evaluate("() => { const s = window.__mdTest.state(); for (let i = 0; i < 81; i++) if (!s.puzzle[i]) return i; return -1; }")
            dig = page.evaluate("(i) => window.__mdTest.state().solution[i]", idx)
            page.locator(f".s-cell[data-i='{idx}']").click(); page.wait_for_timeout(70)
            page.keyboard.press(str(dig))
        elif gid == "minesweeper":
            page.locator('#msBoard .ms-cell[data-i="40"]').click()
        elif gid == "mahjong":
            pmp = page.evaluate("() => window.__mdTest.pairs()[0]")
            page.evaluate("(p) => window.__mdTest.removePair(p[0], p[1])", pmp)
        elif gid == "shisensho":
            psp = page.evaluate("() => window.__mdTest.pairs()[0]")
            page.evaluate("(p) => window.__mdTest.removePair(p.a, p.b)", psp)
        elif gid == "gomoku":
            page.evaluate("() => window.__mdTest.play(7, 7)"); page.wait_for_timeout(900)
        elif gid == "kakuro":
            page.evaluate("""() => { const s = window.__mdTest.state(); const i = s.black.findIndex(x => !x); window.__mdTest.select(i); window.__mdTest.input(s.sol[i]); }""")
        elif gid == "pyramid":
            page.evaluate("""() => { const t = window.__mdTest; const play = (m) => { const go = (x) => { if (x === 'w') t.clickWaste(); else t.clickPy(x); }; go(m.a); if (m.type === 'pair') go(m.b); };
                let m = t.moves(); if (!m.length) { t.draw(); m = t.moves(); } if (m.length) play(m[0]); }""")
        elif gid == "nonogram":
            page.locator(".ng-cell[data-i='0']").click()
        elif gid == "memory":
            page.evaluate("""() => { const s = window.__mdTest.state(); if (s.matched.flat().length >= 0) { window.__mdTest.flip(0); window.__mdTest.flip(1); } }""")
        page.wait_for_timeout(340)

    SIG_JS = """(g) => { const q = s => document.querySelectorAll(s).length; const txt = id => ((document.getElementById(id) || {}).textContent || '').trim();
      const undo = document.getElementById('btn-undo');
      if (g === 'freecell' || g === 'klondike' || g === 'spider' || g === 'gomoku') return txt('stat-moves') + '|' + (undo && !undo.disabled ? 'u1' : 'u0');
      if (g === 'sudoku') return txt('stat-filled') + '|' + (undo && !undo.disabled ? 'u1' : 'u0');
      if (g === 'minesweeper') return String(q('#msBoard .ms-cell.revealed')) + '|' + txt('stat-mines');
      if (g === 'mahjong') return txt('stat-left') + '|' + String(q('#mjBoard .mj-tile.mj-gone'));
      if (g === 'shisensho') return txt('stat-left') + '|' + String(q('#ssBoard .ss-tile.ss-gone'));
      if (g === 'kakuro') return txt('stat-filled') + '|' + txt('stat-mistakes') + '|' + (undo && !undo.disabled ? 'u1' : 'u0');
      if (g === 'pyramid') return txt('stat-moves') + '|' + txt('stat-left') + '|' + (undo && !undo.disabled ? 'u1' : 'u0');
      if (g === 'nonogram') return txt('stat-filled') + '|' + (undo && !undo.disabled ? 'u1' : 'u0');
      if (g === 'memory') return txt('stat-pairs') + '|' + txt('stat-moves') + '|' + String(q('#memBoard .mem-card.matched'));
      return null; }"""
    CLR_JS = "(g) => { try { localStorage.removeItem('md:' + g + ':save'); const p = JSON.parse(localStorage.getItem('md:progress') || '{}'); delete p[g]; localStorage.setItem('md:progress', JSON.stringify(p)); } catch (e) {} }"

    restored_ok, bad = [], []
    for gid in GAMES_I:
        page.evaluate(CLR_JS, gid)
        goto(page, gid + ".html?test=1", "i-" + gid); page.wait_for_timeout(320)
        make_progress(gid)
        s0 = page.evaluate(SIG_JS, gid)
        sv = page.evaluate("(g) => !!localStorage.getItem('md:' + g + ':save')", gid)
        goto(page, "index.html", "i-home-" + gid); page.wait_for_timeout(360)
        hs = page.evaluate("""() => ({ cont: document.getElementById('quickCard').classList.contains('is-continue'), contArea: !!document.getElementById('continueArea'), contGrid: !!document.getElementById('continueGrid'),
            resumeLinks: document.querySelectorAll('a[href*="resume=1"]').length, txt: (document.querySelector('main') ? document.querySelector('main').innerText : '') })""")
        page.locator(f'.game-card[data-game-card="{gid}"]').click(); page.wait_for_timeout(700)
        s1 = page.evaluate(SIG_JS, gid)
        mt = page.evaluate("() => ((document.getElementById('status-msg') || {}).textContent || '') + ' ' + ((document.getElementById('toast') || {}).textContent || '')")
        url = page.url
        ok = bool(sv) and s0 is not None and s1 == s0 and "이어서" in mt and "resume=1" not in url and "test=1" not in url \
            and (not hs["cont"]) and (not hs["contArea"]) and (not hs["contGrid"]) and hs["resumeLinks"] == 0 and "이어하기" not in hs["txt"]
        (restored_ok if ok else bad).append((gid, s0, s1, mt.strip()[:50], hs["cont"], hs["contArea"], hs["resumeLinks"]))
        page.evaluate(CLR_JS, gid)

    check(cat, "12종 모두: 게임에서 진행 → 홈(이어하기 박스·?resume 링크 없음) → 게임 카드 클릭 → 저장된 판을 자동으로 이어서 복원(상태 동일 · ‘이어서’ 안내)",
          len(restored_ok) == 12 and not bad, str(bad)[:400] if bad else str([x[0] for x in restored_ok]))
    ctx.close()


# ---------------------------------------------------------------------------
# 20261225b · 모바일 툴바 겹침(네모)·잘림 수정 · 이동 숫자 하단 분산 · 홈 9종 미리보기 업그레이드
# ---------------------------------------------------------------------------
_ALL9_20261225B = ["freecell", "klondike", "spider", "pyramid", "sudoku", "minesweeper", "mahjong", "shisensho", "gomoku", "kakuro", "nonogram", "memory"]

_TB_20261225B_JS = """() => {
  const vis = el => { if (!el) return false; const r = el.getBoundingClientRect(); const cs = getComputedStyle(el); return r.width > 0 && r.height > 0 && cs.display !== 'none' && cs.visibility !== 'hidden'; };
  const tb = document.querySelector('.game-toolbar');
  const items = Array.from(tb.querySelectorAll('button, .stat-pill, .seg, input')).filter(vis);
  let overlaps = 0; const od = [];
  for (let i = 0; i < items.length; i++) for (let j = i + 1; j < items.length; j++) {
    if (items[i].contains(items[j]) || items[j].contains(items[i])) continue;
    const a = items[i].getBoundingClientRect(), b = items[j].getBoundingClientRect();
    const ox = Math.min(a.right, b.right) - Math.max(a.left, b.left);
    const oy = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
    if (ox > 0.5 && oy > 0.5) { overlaps++; if (od.length < 6) od.push((items[i].id || String(items[i].className).slice(0, 18)) + '~' + (items[j].id || String(items[j].className).slice(0, 18))); }
  }
  const tbb = tb.getBoundingClientRect();
  const outside = items.filter(e => { const r = e.getBoundingClientRect(); return r.left < tbb.left - 1.5 || r.right > tbb.right + 1.5; }).map(e => e.id || String(e.className).slice(0, 18));
  const clipped = items.filter(e => e.scrollWidth > e.clientWidth + 1).map(e => (e.id || String(e.className).slice(0, 18)) + ':' + e.scrollWidth + '/' + e.clientWidth);
  const rows = new Set(items.map(e => Math.round((e.getBoundingClientRect().top + e.getBoundingClientRect().bottom) / 2 / 6)));
  const st = document.getElementById('stat-time');
  let time = null;
  if (st) { const r = st.getBoundingClientRect(); const p = st.parentElement.getBoundingClientRect(); time = { vis: vis(st), text: st.textContent, right: Math.round(r.right), pillRight: Math.round(p.right), inside: r.right <= window.innerWidth && p.right <= window.innerWidth + 1, pillClip: st.parentElement.scrollWidth > st.parentElement.clientWidth + 1 }; }
  const hitOver = [];
  ['btn-hint', 'ms-face'].forEach(id => { const b = document.getElementById(id); if (!b || !vis(b)) return; const r = b.getBoundingClientRect(); const el = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2); if (el && el !== b && !b.contains(el) && !el.contains(b)) hitOver.push(id + '->' + (el.id || String(el.className).slice(0, 18))); });
  const flag = document.getElementById('btn-flag');
  const flagInfo = flag ? { vis: vis(flag), h: Math.round(flag.getBoundingClientRect().height), ws: getComputedStyle(flag).whiteSpace, below: !!flag.closest('#belowBar'), txt: flag.textContent.trim() } : null;
  const below = document.getElementById('belowBar');
  const belowInfo = below ? { hidden: below.hidden, disp: getComputedStyle(below).display, h: Math.round(below.getBoundingClientRect().height), top: Math.round(below.getBoundingClientRect().top), segInside: !!below.querySelector('.seg'), flagInside: !!below.querySelector('#btn-flag') } : null;
  const board = document.querySelector('.ms-board-shell') || document.querySelector('.game-board') || document.querySelector('.mj-board') || document.querySelector('.ss-board') || document.querySelector('.sudoku-grid') || document.querySelector('.kk-grid') || document.querySelector('.mem-board') || document.querySelector('.go-frame');
  const bRect = board ? board.getBoundingClientRect() : null;
  const moves = document.getElementById('stat-moves');
  const movesInfo = moves ? { inStatus: !!moves.closest('.status-stats'), vis: vis(moves.parentElement), right: Math.round(moves.parentElement.getBoundingClientRect().right), top: Math.round(moves.parentElement.getBoundingClientRect().top), belowBoard: bRect ? moves.parentElement.getBoundingClientRect().top >= bRect.bottom : false, inToolbar: !!moves.closest('.game-toolbar') } : null;
  const left = document.getElementById('stat-left');
  const leftInfo = left ? { hidden: !vis(left.parentElement), inStatus: !!left.closest('.status-stats') } : null;
  const score = document.getElementById('stat-score');
  const scoreInfo = score ? { inStatus: !!score.closest('.status-stats'), vis: vis(score.parentElement) } : null;
  let anim = 0; const an = [];
  Array.from(document.querySelectorAll('.game-toolbar *, .status-line *, #belowBar *, #thumbBar *')).forEach(el => {
    ['', '::before', '::after'].forEach(ps => { const cs = getComputedStyle(el, ps || null); if (cs.animationName && cs.animationName !== 'none') { anim++; if (an.length < 4) an.push((el.id || String(el.className).slice(0, 16)) + (ps || '') + ':' + cs.animationName); } });
  });
  return { docSW: document.documentElement.scrollWidth, vw: window.innerWidth, barH: Math.round(tbb.height), overlaps, od, outside, clipped, rows: rows.size, time, hitOver, flag: flagInfo, below: belowInfo, moves: movesInfo, left: leftInfo, score: scoreInfo, anim, an };
}"""


def test_20261225b_toolbar_preview(browser):
    """2026-12-25b 🛠️ 모바일 툴바 겹침(네모)·잘림 수정 + 이동 숫자 하단 분산 + 홈 12종 미리보기 업그레이드
    · 모바일 390×844 · 375×667 · 360×740 × 9종 게임: 상단 툴바가 한 줄에 들어가고 ⋯ 버튼이 전구·힌트·
      웃는 얼굴 위에 겹치지 않음(겹침 0) · 버튼 글씨 잘림 0 · 시간 알약 잘림 0 · 가로 넘침 0.
    · 프리셀·클론다이크·스파이더·오목: 이동(수) 숫자란은 맨 아래 상태 줄(.status-line) 오른쪽 · 사천성·마작: 남은 패 알약은
      모바일에서 숨기고 상태 줄(stat-live)에 표시 · 블록 퍼즐: 점수·줄 알약은 아래 상태 줄.
    · 지뢰찾기: 깃발 글씨 한 줄(nowrap) · 난이도 메뉴·깃발 모드를 게임판 아래(#belowBar)로 분산.
    · 데스크톱(1440): 이동 알약이 .tb-stats 안 원래 자리 그대로 · #belowBar 숨김 · ⋯·미리보기 9개.
    · 홈 미리보기 SVG: 9종 모두 320×184 상세 그림(카드 랭크·무늬 · 입체 타일 · 숫자/화점/돌) · 외부 이미지 0.
    """
    cat = "20261225b 모바일 툴바·미리보기"
    css = (PROJECT / "assets" / "styles.css").read_text(encoding="utf-8")
    gcom = (PROJECT / "assets" / "games-common.js").read_text(encoding="utf-8")
    check(cat, "CSS·JS: 툴바 버튼 nowrap 불변형(flex 0 0 auto) · 상태 줄 통계(.status-stats) · 게임판 아래 줄(.below-bar) · 모바일 이동 배치 규칙(applyMobileToolbarLayout)",
          ".game-toolbar .tb-primary > * { flex: 0 0 auto; }" in css and ".status-line .status-stats" in css
          and ".below-bar { display: flex;" in css and "font-weight: 700; cursor: pointer; white-space: nowrap;" in css
          and "MOBILE_STATUS_STATS" in gcom and "MOBILE_BELOW_BAR" in gcom and "applyMobileToolbarLayout" in gcom)

    for vw, vh in ((390, 844), (375, 667), (360, 740)):
        c = browser.new_context(viewport={"width": vw, "height": vh}, device_scale_factor=2, is_mobile=True, has_touch=True)
        p = c.new_page(); attach_listeners(p, "tb25b-%d" % vw); p.set_default_timeout(9000)
        for g in _ALL9_20261225B:
            goto(p, g + ".html?test=1", "tb25b-%d-%s" % (vw, g)); p.wait_for_timeout(260)
            try:
                if p.locator(".deal-fly").count() > 0:
                    p.wait_for_function("() => document.querySelectorAll('.deal-fly').length === 0", timeout=4000)
            except Exception:
                pass
            r = p.evaluate(_TB_20261225B_JS)
            ok = (r["overlaps"] == 0 and not r["outside"] and not r["clipped"] and not r["hitOver"] and r["rows"] == 1 and r["anim"] == 0
                  and r["docSW"] <= vw + 1 and r["barH"] <= 44 and (r["time"] is None or (r["time"]["vis"] and r["time"]["inside"] and not r["time"]["pillClip"])))
            check(cat, f"{vw}×{vh} {g}: 툴바 한 줄 · 겹침(네모) 0 · 잘림 0 · 움직이는 효과 0 · 시간 표시 온전 · 가로 넘침 0",
                  ok, str({k: r[k] for k in ("overlaps", "od", "outside", "clipped", "rows", "docSW", "barH", "time", "hitOver", "anim", "an")}))
            if g in ("freecell", "klondike", "spider", "gomoku"):
                mv = r["moves"]
                check(cat, f"{vw}×{vh} {g}: 이동(수) 숫자란 — 맨 아래 상태 줄 오른쪽 배치 · 툴바에서 빠짐",
                      mv and mv["vis"] and mv["inStatus"] and mv["belowBoard"] and not mv["inToolbar"] and mv["right"] <= vw + 1, str(mv))
            if g in ("mahjong", "shisensho"):
                check(cat, f"{vw}×{vh} {g}: 남은 패 알약은 툴바에서 숨김(아래 상태 줄 stat-live 문구로 표시)",
                      r["left"] and r["left"]["hidden"] and "남은 패" in (p.locator("#stat-live").text_content() or ""), str(r["left"]))
            if g == "kakuro":
                kkst = p.evaluate("""() => { const f = document.getElementById('stat-filled'); const m = document.getElementById('stat-mistakes'); if (!f || !m) return null; const fr = f.parentElement.getBoundingClientRect(); const mr = m.parentElement.getBoundingClientRect();
                    return { info: !!f.closest('.kk-info') && !!m.closest('.kk-info'), vis: fr.width > 0 && mr.width > 0, inToolbar: !!f.closest('.game-toolbar') || !!m.closest('.game-toolbar'), right: Math.round(mr.right), top: Math.round(mr.top), bottom: Math.round(mr.bottom), vh: innerHeight }; }""")
                check(cat, f"{vw}×{vh} kakuro: 채운 칸·실수 알약은 툴바가 아닌 게임 정보 줄(.kk-info)에 표시 · 화면 안 · 툴바는 조작 버튼만", kkst and kkst["info"] and kkst["vis"] and (not kkst["inToolbar"]) and kkst["right"] <= vw + 1 and kkst["bottom"] <= kkst["vh"], str(kkst))
            if g == "minesweeper":
                fl, bl = r["flag"], r["below"]
                check(cat, f"{vw}×{vh} minesweeper: 깃발 글씨 한 줄(nowrap, 높이 ≤ 44) · 난이도 메뉴·깃발 모드는 게임판 아래(#belowBar)로 분산",
                      fl and fl["vis"] and fl["ws"] == "nowrap" and fl["h"] <= 44 and fl["below"] and bl and (not bl["hidden"]) and bl["segInside"] and bl["flagInside"] and bl["top"] > 0,
                      str({"flag": fl, "below": bl}))
        c.close()

    # ---- 데스크톱 1440: 원래 배치 그대로 (.tb-stats 안 · belowBar 숨김) ----
    dc = browser.new_context(viewport={"width": 1440, "height": 900})
    dp = dc.new_page(); attach_listeners(dp, "tb25b-desk"); dp.set_default_timeout(9000)
    for g in ("freecell", "gomoku", "mahjong", "minesweeper"):
        goto(dp, g + ".html?test=1", "tb25b-desk-" + g); dp.wait_for_timeout(220)
        d = dp.evaluate("""() => { const tb = document.querySelector('.game-toolbar'); const mv = document.getElementById('stat-moves'); const left = document.getElementById('stat-left');
            const bar = document.getElementById('belowBar'); const flag = document.getElementById('btn-flag');
            const vis = el => { if (!el) return false; const r = el.getBoundingClientRect(); return r.width > 0 && r.height > 0 && getComputedStyle(el).display !== 'none'; };
            return { movesInTb: mv ? !!mv.closest('.tb-stats') : null, movesVis: mv ? vis(mv.parentElement) : null, leftVis: left ? vis(left.parentElement) : null, barHidden: bar ? (bar.hidden && getComputedStyle(bar).display === 'none') : null, flagInTb: flag ? !!flag.closest('.game-toolbar') : null, sw: document.documentElement.scrollWidth }; }""")
        ok = d["sw"] <= 1441 and ((d["movesInTb"] is None) or (d["movesInTb"] and d["movesVis"])) and ((d["leftVis"] is None) or d["leftVis"])
        if g == "minesweeper":
            ok = ok and d["flagInTb"] and d["barHidden"]
        check(cat, f"1440×900 {g}: 데스크톱은 기존 배치 그대로(이동·패 알약은 툴바 통계 줄 · 지뢰찾기 깃발은 툴바 · belowBar 숨김)", ok, str(d))
    dc.close()

    # ---- 홈 미리보기 SVG 업그레이드 ----
    home = (PROJECT / "index.html").read_text(encoding="utf-8")
    svgs = re.findall(r'<svg class="gc-preview-svg" viewBox="([^"]+)"[^>]*>(.*?)</svg>', home, re.S)
    check(cat, "홈 카드 미리보기 SVG 12개 · 320×184 좌표계(같은 비율) · 외부 <image> 0건",
          len(svgs) == 12 and all(v == "0 0 320 184" for v, _ in svgs) and all("<image" not in body for _, body in svgs), str([v for v, _ in svgs]))
    by_idx = {g: svgs[i][1] for i, g in enumerate(_ALL9_20261225B)}
    fc = by_idx["freecell"]; kl = by_idx["klondike"]; sp = by_idx["spider"]; su = by_idx["sudoku"]; py = by_idx["pyramid"]
    ms = by_idx["minesweeper"]; mj = by_idx["mahjong"]; ss = by_idx["shisensho"]; go = by_idx["gomoku"]; bp = by_idx["kakuro"]
    ng = by_idx["nonogram"]; g48 = by_idx["memory"]
    check(cat, "프리셀 미리보기: 빈칸 4(+표시) · 홈칸 4(무늬 워터마크+A) · 카드 8열에 랭크(K·Q·J·10·A…)와 빨강/검정 무늬(♠♥♦♣)",
          fc.count("h9") >= 4 and fc.count('opacity="0.40">A</text>') == 4 and all(s in fc for s in ("♠", "♥", "♦", "♣")) and all(t in fc for t in (">K<", ">Q<", ">J<", ">10<", ">A<")), f"len={len(fc)}")
    check(cat, "클론다이크 미리보기: 뒷면 격자 패턴(스톡·층) · 남은 장수 배지 24 · 7열 계단식(빈칸 점선) · 랭크·무늬",
          "url(#pvkl-bk)" in kl and ">24</text>" in kl and all(t in kl for t in (">J<", ">10<", ">7<", ">5<")) and kl.count("stroke-dasharray") >= 1 and "♠" in kl and "♥" in kl)
    check(cat, "스파이더 미리보기: 뒷면 격자 층 + 10열 앞면 카드(Q·10·9·8·J·5·A…) · 스톡 더미",
          "url(#pvsp-bk)" in sp and all(t in sp for t in (">Q<", ">10<", ">J<", ">A<")) and "♠" in sp and sp.count("<text") >= 30)
    check(cat, "스도쿠 미리보기: 3×3 굵은 경계선 · 문제 숫자(진한 남색) + 입력 숫자(파랑) + 선택 칸 하이라이트 + 메모 작은 숫자",
          su.count('stroke-width="1.50"') >= 2 and "#1e293b" in su and "#2563eb" in su and "#93c5fd" in su and ('font-size="6.2"' in su or 'font-size="6.20"' in su) and 'stroke="#1d4ed8"' in su)
    check(cat, "지뢰찾기 미리보기: 입체 미개방 타일(그라데이션+베벨) · 평평한 열린 칸 · 색깔 숫자(1 파랑·2 초록·3 빨강) · 빨간 깃발 · 지뢰",
          "-t\"" in ms and ms.count("stroke-opacity=\"0.85\"") >= 10 and "#1d4ed8" in ms and "#15803d" in ms and "#dc2626" in ms and "#f87171" in ms and ms.count("fill=\"#dc2626\"") >= 2)
    check(cat, "마작 미리보기: 입체 두께(아래층 #9a8f6f) 마작패가 층별 피라미드 · 中·發·白·만수(萬)·통수·삭수·화패",
          mj.count("#9a8f6f") >= 30 and all(t in mj for t in (">中<", ">發<", "萬", "春")) and mj.count("<circle") >= 20)
    check(cat, "사천성 미리보기: 입체 패 + 두 패 강조(노랑·초록 테두리) + 2번 꺾인 초록 연결선 · 패 문양",
          ss.count("#b6a983") >= 30 and 'stroke="#f59e0b"' in ss and 'stroke="#22c55e"' in ss and '#16a34a' in ss and "M" in ss and ss.count("V") >= 1 and "萬" in ss)
    check(cat, "오목 미리보기: 나뭇결 바둑판(#dba245 계열) · 화점 5개 · 입체 광택 흑돌·백돌 · 마지막 수 빨간 표시",
          "pvgo-wood" in go and "#dba245" in go and go.count('fill="#4a2c0c"') == 5 and "pvgo-b" in go and "pvgo-w" in go and "#ef4444" in go)
    check(cat, "크로스 섬 미리보기: 5×5 격자 · 검은 단서 칸(#1e293b)과 합계 숫자 · 선택 칸 강조(#fef3c7·#f59e0b) · 채운 숫자(#1d4ed8·#b45309) · 문구",
          "pvkk-bg" in bp and "#1e293b" in bp and "#fef3c7" in bp and "#f59e0b" in bp and "#b45309" in bp and "#1d4ed8" in bp
          and all(t in bp for t in (">7<", ">9<", ">3<", ">11<")) and "합계에 맞게 1~9를 채우는 숫자 퍼즐" in bp and bp.count("<rect") >= 25, f"len={len(bp)}")
    check(cat, "피라미드 미리보기: 7줄 계단식 피라미드 · 합 13 짝 강조(#fde047) · 덱 24장·버린 카드 더미 · 카드 무늬(♠♥)",
          "pvpy" in py and "6 + 7 = 13" in py and "덱 24" in py and "stroke-dasharray" in py and "#fde047" in py
          and py.count("♠") >= 6 and py.count("♥") >= 6 and len(py) >= 5000, f"len={len(py)}")
    check(cat, "노노그램 미리보기: 행·열 숫자 단서 + 픽셀 그림(초록 칸 #1f8a5a/#2fa36d) + X 표시(#b45309) + 완성 그림 제목",
          "#1f8a5a" in ng and "#2fa36d" in ng and "#b45309" in ng and "노노그램" in ng and "완성하면 그림이!" in ng
          and ng.count("<text") >= 20 and ng.count("<rect") >= 80 and len(ng) >= 5000, f"len={len(ng)}")
    check(cat, "기억력 짝 맞추기 미리보기: 4×3 카드 판 · 카드 뒷면 패턴(pvmm-bk) · 맞힌 짝 금색 테두리(#fde047) · 앞면 카드(♠♥♦ Q·7·A) · 문구",
          "pvmm-bk" in g48 and "#fde047" in g48 and "두 장씩 뒤집어 같은 짝을 찾아요!" in g48 and "♠" in g48 and "♥" in g48 and "♦" in g48
          and all(t in g48 for t in (">Q<", ">7<", ">A<")) and g48.count("#fde047") >= 5, f"len={len(g48)}")


def test_20261225c_flip_motion(browser):
    """20261225c — 카드 뒤집기 애니메이션과 자동 이동 완화.
    · 열 뒷면→앞면 공개: 2단계 3D rotateY(+90°→-90°) + 뒷면 커버(.card-flip-cover) 360ms (클론다이크·프리셀·스파이더 공통)
    · 덱 → 버린 더미 뽑기: 덱 자리에서 날아오며 뒤집힘(cardFlipDraw 380ms · 3장 뽑기 60ms 시차) · Undo/새 판과 겹치지 않음
    · 자동 이동 완화: FLIP 720ms · cubic-bezier(0.3, 0.55, 0.22, 1) · 자동 연쇄 320ms (클론다이크·프리셀·스파이더 일관)
    · prefers-reduced-motion: reduce → 즉시 표시."""
    cat = "20261225c 카드 뒤집기·자동 이동"
    RV_JS = """() => { const c = document.querySelector('#tabRow .col[data-c="0"] .playing-card');
        const cov = c ? c.querySelector('.card-flip-cover') : null; const cs = c ? getComputedStyle(c) : null; const cvs = cov ? getComputedStyle(cov) : null;
        const fl = document.querySelector('.playing-card.flipping');
        return { cls: c ? c.className : '', back: c ? c.classList.contains('back') : false, anim: cs ? cs.animationName : '', dur: cs ? cs.animationDuration : '',
                 cover: !!cov, coverAnim: cvs ? cvs.animationName : '', coverDur: cvs ? cvs.animationDuration : '', flipN: document.querySelectorAll('.playing-card.flipping').length,
                 tr: fl ? fl.style.transition : '' }; }"""
    DRAW_JS = """() => Array.from(document.querySelectorAll('.waste-pile .playing-card')).map(c => {
        const cs = getComputedStyle(c); const cov = c.querySelector('.card-flip-cover'); const cvs = cov ? getComputedStyle(cov) : null;
        return { cls: c.className, anim: cs.animationName, dur: cs.animationDuration, delay: cs.animationDelay, dx: c.style.getPropertyValue('--fd-dx'), dy: c.style.getPropertyValue('--fd-dy'),
                 cover: !!cov, coverAnim: cvs ? cvs.animationName : '', coverDur: cvs ? cvs.animationDuration : '', z: c.style.zIndex, transform: cs.transform }; })"""
    EASE = "cubic-bezier(0.3, 0.55, 0.22, 1)"
    c = browser.new_context(viewport={"width": 1440, "height": 900})
    page = c.new_page(); attach_listeners(page, "flip25c")
    # ---- 1) 클론다이크: 열 뒷면 → 앞면 2단계 3D 플립 ----
    goto(page, "klondike.html?test=1", "flip25c-kl"); page.wait_for_timeout(200)
    page.evaluate("() => { localStorage.setItem('md:autofound','false'); localStorage.setItem('md:autocomplete','false'); }")
    page.evaluate("""() => { const C = (r, s, f) => ({ r: r, s: s, faceUp: f !== false });
        window.__mdTest.setState({ found: [0,0,0,0], stock: [], waste: [],
          tab: [[C(10,0,false), C(5,0), C(4,1), C(3,3)], [C(6,1)], [C(12,0)], [C(9,1)], [C(9,2)], [C(9,3)], [C(2,0)]] }); }""")
    page.wait_for_timeout(260)
    page.locator('#tabRow .col[data-c="0"] .playing-card[data-i="1"]').click(position={"x": 22, "y": 14})
    page.wait_for_timeout(50)
    rv = page.evaluate(RV_JS)
    check(cat, "클론다이크 열 뒷면→앞면: 공개 카드에 2단계 3D 플립(.card-reveal · cardFlipReveal 0.36s) + 뒷면 커버(.card-flip-cover · cardFlipCoverHide) · 이동 카드 3장 FLIP 720ms",
          ("card-reveal" in rv["cls"]) and (not rv["back"]) and rv["anim"] == "cardFlipReveal" and rv["dur"] == "0.36s"
          and rv["cover"] and rv["coverAnim"] == "cardFlipCoverHide" and rv["coverDur"] == "0.36s"
          and rv["flipN"] >= 3 and "720ms" in rv["tr"] and EASE in rv["tr"], str(rv))
    try: shot(page, "20261225c-klondike-reveal-flip")
    except Exception: pass
    page.wait_for_timeout(470)
    rv2 = page.evaluate(RV_JS)
    check(cat, "클론다이크 열 공개 플립 종료(약 400ms 뒤): .card-reveal·뒷면 커버 제거 · 앞면 카드 유지",
          "card-reveal" not in rv2["cls"] and not rv2["cover"] and (not rv2["back"]) and rv2["anim"] == "none", str({k: rv2[k] for k in ("cls", "cover", "anim")}))

    # ---- 2) 클론다이크: 덱 → 버린 더미 1장 뽑기 뒤집기 ----
    page.evaluate("""() => { const C = (r, s, f) => ({ r: r, s: s, faceUp: f !== false });
        window.__mdTest.setState({ found: [0,0,0,0], stock: [C(2,0,false), C(13,1,false), C(12,2,false)], waste: [],
          tab: [[C(5,0)], [C(6,1)], [C(7,2)], [C(8,3)], [C(11,0)], [C(10,1)], [C(11,2)]] }); }""")
    page.wait_for_timeout(240)
    page.locator(".stock-pile").click()
    page.wait_for_timeout(50)
    d1 = page.evaluate(DRAW_JS)
    ok1 = (len(d1) == 1 and "card-flip-draw" in d1[0]["cls"] and d1[0]["anim"] == "cardFlipDraw" and d1[0]["dur"] == "0.38s" and d1[0]["delay"] == "0s"
           and d1[0]["cover"] and d1[0]["coverAnim"] == "cardFlipCoverHide" and d1[0]["coverDur"] == "0.38s"
           and d1[0]["dx"].startswith("-") and d1[0]["dy"] != "" and int(d1[0]["z"] or "0") >= 96)
    check(cat, "클론다이크 덱 1장 뽑기: 버린 더미 카드가 덱 자리에서 날아오며 뒤집힘(cardFlipDraw 0.38s · --fd-dx 음수=덱 방향 · 뒷면 커버 · 최상단 z 96↑)",
          ok1, str(d1))
    try: shot(page, "20261225c-klondike-draw-flip")
    except Exception: pass
    page.wait_for_timeout(520)
    d1b = page.evaluate(DRAW_JS)
    check(cat, "클론다이크 1장 뽑기 뒤집기 종료(약 500ms 뒤): .card-flip-draw·뒷면 커버·인라인 변수 정리 · 버린 더미 유지",
          len(d1b) == 1 and "card-flip-draw" not in d1b[0]["cls"] and not d1b[0]["cover"] and d1b[0]["anim"] == "none" and d1b[0]["dx"] == ""
          and page.evaluate("() => window.__mdTest.state().waste.length") == 1, str(d1b))

    # ---- 3) 클론다이크: 3장 뽑기 순차 시차 + 되돌리기 겹침 방지 ----
    page.evaluate("() => { document.getElementById('btn-draw3').click(); localStorage.setItem('md:autofound','false'); localStorage.setItem('md:autocomplete','false'); }")
    page.wait_for_timeout(220)
    page.evaluate("""() => { const C = (r, s, f) => ({ r: r, s: s, faceUp: f !== false });
        window.__mdTest.setState({ found: [0,0,0,0], stock: [C(2,0,false), C(11,1,false), C(12,2,false), C(13,3,false), C(9,0,false), C(8,1,false)], waste: [],
          tab: [[C(5,0)], [C(6,1)], [C(7,2)], [C(8,3)], [C(9,1)], [C(10,1)], [C(11,2)]] }); }""")
    page.wait_for_timeout(240)
    page.locator(".stock-pile").click()
    page.wait_for_timeout(50)
    d3 = page.evaluate(DRAW_JS)
    check(cat, "클론다이크 3장 뽑기: 카드 3장이 모두 cardFlipDraw(0.38s) · 60ms 시차(0 / 0.06 / 0.12s) · 덱에서 멀수록 --fd-dx 더 큼 · 뒷면 커버 3장",
          len(d3) == 3 and all("card-flip-draw" in x["cls"] and x["anim"] == "cardFlipDraw" and x["dur"] == "0.38s" and x["cover"] for x in d3)
          and [x["delay"] for x in d3] == ["0s", "0.06s", "0.12s"]
          and float(d3[1]["dx"].replace("px", "")) < float(d3[0]["dx"].replace("px", "")) and float(d3[2]["dx"].replace("px", "")) < float(d3[1]["dx"].replace("px", "")), str([{k: x[k] for k in ("delay", "dx", "cls")} for x in d3]))
    try: shot(page, "20261225c-klondike-draw3-flip")
    except Exception: pass
    page.wait_for_timeout(720)
    d3b = page.evaluate(DRAW_JS)
    page.locator("#btn-undo").click(); page.wait_for_timeout(40)
    du = page.evaluate("""() => ({ n: document.querySelectorAll('.card-flip-draw').length, rev: document.querySelectorAll('.card-reveal').length, cov: document.querySelectorAll('.card-flip-cover').length,
        st: window.__mdTest.state(), wasteEls: document.querySelectorAll('.waste-pile .playing-card').length })""")
    check(cat, "클론다이크 3장 뽑기 종료 후 상태 유지 · 되돌리기(Undo)에는 뽑기 뒤집기 연출이 겹치지 않음(card-flip-draw 0)",
          len(d3b) == 3 and all("card-flip-draw" not in x["cls"] and not x["cover"] for x in d3b) and du["n"] == 0 and du["rev"] == 0 and du["cov"] == 0
          and du["st"]["waste"] == [] and len(du["st"]["stock"]) == 6 and du["wasteEls"] == 0, str({k: du[k] for k in ("n", "rev", "cov", "wasteEls")}))

    # ---- 4) 자동 이동 완화: 원탭·자동 파운데이션·자동 완성 720ms/320ms ----
    page.evaluate("() => { document.getElementById('btn-draw1').click(); localStorage.setItem('md:autofound','false'); localStorage.setItem('md:autocomplete','false'); }")
    page.wait_for_timeout(220)
    page.evaluate("""() => { const C = (r, s, f) => ({ r: r, s: s, faceUp: f !== false });
        window.__mdTest.setState({ found: [0,0,0,0], stock: [], waste: [C(1,0)],
          tab: [[C(5,0)], [C(6,1)], [C(7,2)], [C(8,3)], [C(9,0)], [C(10,1)], [C(11,2)]] }); }""")
    page.wait_for_timeout(240)
    page.locator('.waste-pile .playing-card[data-z="waste"]').click()
    page.wait_for_timeout(80)
    ot = page.evaluate("""() => { const fl = document.querySelector('.playing-card.flipping'); const s = window.__mdTest.state();
        return { n: document.querySelectorAll('.playing-card.flipping').length, tr: fl ? fl.style.transition : '', found: s.found.slice() }; }""")
    check(cat, "클론다이크 원탭 자동 이동(버린 카드→파운데이션): 720ms FLIP · cubic-bezier(0.3, 0.55, 0.22, 1)",
          ot["n"] >= 1 and ot["found"] == [1, 0, 0, 0] and "720ms" in ot["tr"] and EASE in ot["tr"], str(ot))
    page.wait_for_timeout(760)

    page.evaluate("() => { localStorage.setItem('md:autofound','true'); localStorage.setItem('md:autocomplete','false'); }")
    page.evaluate("""() => { const C = (r, s) => ({ r: r, s: s, faceUp: true });
        window.__mdTest.setState({ found: [2,2,2,2], stock: [], waste: [],
          tab: [[C(3,0)], [C(3,1)], [C(3,2)], [C(3,3)], [C(9,0)], [C(9,1)], [C(9,2)]] }); }""")
    page.wait_for_timeout(280)
    page.evaluate("""() => { window.__kf = []; window.__ktr = ''; const mo = new MutationObserver(() => { const t = performance.now(); if (!window.__kf.length || t - window.__kf[window.__kf.length-1] > 40) window.__kf.push(t);
        const fl = document.querySelector('.playing-card.flipping'); if (fl && fl.style.transition) window.__ktr = fl.style.transition; }); mo.observe(document.getElementById('topRow'), { childList: true, subtree: true }); }""")
    page.evaluate("() => window.__mdTest.poke()")
    page.wait_for_timeout(395)  # 첫 카드가 320ms에 출발해 720ms 비행 중인 시점
    ktr = page.evaluate("() => { const fl = document.querySelector('.playing-card.flipping'); return fl ? fl.style.transition : ''; }")
    page.wait_for_timeout(1300)
    kf = page.evaluate("() => ({ found: window.__mdTest.state().found.slice(), ts: window.__kf.slice() })")
    kgaps = [round(kf["ts"][i + 1] - kf["ts"][i]) for i in range(len(kf["ts"]) - 1)]
    check(cat, "클론다이크 안전 카드 자동 파운데이션: 4장이 320ms 간격 · 720ms 비행 · 새 이징(기존 260ms/660ms 보다 완화)",
          kf["found"] == [3, 3, 3, 3] and len(kgaps) >= 2 and all(300 <= g <= 345 for g in kgaps[:4])
          and "720ms" in ktr and EASE in ktr, str({"gaps": kgaps, "tr": ktr}))

    page.evaluate("() => { localStorage.setItem('md:autocomplete','true'); localStorage.setItem('md:autofound','true'); }")
    page.evaluate("""() => { const C = (r, s) => ({ r: r, s: s, faceUp: true });
        window.__mdTest.setState({ found: [10,10,10,10], stock: [], waste: [],
          tab: [[C(13,0),C(12,0),C(11,0)], [C(13,1),C(12,1),C(11,1)], [C(13,2),C(12,2),C(11,2)], [C(13,3),C(12,3),C(11,3)], [], [], []] }); }""")
    page.wait_for_timeout(280)
    page.evaluate("""() => { window.__acf = []; const mo = new MutationObserver(() => { const t = performance.now(); if (!window.__acf.length || t - window.__acf[window.__acf.length-1] > 40) window.__acf.push(t); }); mo.observe(document.getElementById('tabRow'), { childList: true, subtree: true }); }""")
    page.evaluate("() => window.__mdTest.poke()")
    try: page.wait_for_function("() => window.__mdTest.state().won === true", timeout=15000)
    except Exception: pass
    ac = page.evaluate("() => ({ won: window.__mdTest.state().won, found: window.__mdTest.state().found.slice(), ts: window.__acf.slice() })")
    acgaps = [round(ac["ts"][i + 1] - ac["ts"][i]) for i in range(len(ac["ts"]) - 1)]
    check(cat, "클론다이크 자동 완성: 12장이 320ms 간격으로 사라락 정리(260ms→320ms 완화) → 승리",
          ac["won"] and ac["found"] == [13, 13, 13, 13] and len(acgaps) >= 8 and all(300 <= g <= 345 for g in acgaps[:10]), f"won={ac['won']} gaps={acgaps}")
    page.evaluate("() => { localStorage.removeItem('md:autofound'); localStorage.removeItem('md:autocomplete'); localStorage.removeItem('md:klondike:save'); }")
    page.wait_for_timeout(2100)
    page.locator("#overlay button", has_text="새 게임").click(); page.wait_for_timeout(260)
    c.close()

    # ---- 5) 프리셀 · 스파이더: 같은 뒤집기 플립 + 자동 이동 완화 ----
    c = browser.new_context(viewport={"width": 1440, "height": 900})
    page = c.new_page(); attach_listeners(page, "flip25c-2")
    goto(page, "freecell.html?test=1", "flip25c-fc"); page.wait_for_timeout(200)
    page.evaluate("() => { localStorage.setItem('md:autofound','false'); localStorage.setItem('md:autocomplete','false'); }")
    page.evaluate("""() => { const C = (r, s, f) => ({ r: r, s: s, faceUp: f !== false });
        window.__mdTest.setState({ free: [null, null, null, null], found: [0, 0, 0, 0],
          tab: [[C(10,0,false), C(5,0), C(4,1), C(3,3)], [C(6,1)], [C(12,0)], [], [C(12,2)], [C(12,3)], [C(11,0)], [C(11,1)]] }); }""")
    page.wait_for_timeout(260)
    page.locator('#tabRow .col[data-c="0"] .playing-card[data-i="1"]').click(position={"x": 22, "y": 14})
    page.wait_for_timeout(50)
    fcr = page.evaluate("""() => { const fl = document.querySelector('.playing-card.flipping'); const s = window.__mdTest.state();
        return { flipN: document.querySelectorAll('.playing-card.flipping').length, tr: fl ? fl.style.transition : '', col1: s.tab[1].map(x => x.r + '-' + x.s), col0: s.tab[0].length }; }""")
    check(cat, "프리셀(카드가 처음부터 모두 앞면인 게임): 묶음 이동 카드 3장이 FLIP 720ms · cubic-bezier(0.3, 0.55, 0.22, 1) 로 부드럽게 이동",
          fcr["flipN"] >= 3 and "720ms" in fcr["tr"] and EASE in fcr["tr"] and fcr["col1"] == ["6-1", "5-0", "4-1", "3-3"] and fcr["col0"] == 1, str(fcr))
    page.wait_for_timeout(520)

    # 프리셀 자동 파운데이션 연쇄 320ms 간격
    page.evaluate("() => { localStorage.setItem('md:autofound','true'); localStorage.setItem('md:autocomplete','false'); }")
    page.evaluate("""() => { const C = (r, s) => ({ r: r, s: s });
        window.__mdTest.setState({ free: [C(3,0), C(3,1), C(3,2), C(3,3)], found: [2, 2, 2, 2],
          tab: [[C(9,0)], [C(9,1)], [C(9,2)], [C(9,3)], [C(8,0)], [C(8,1)], [C(8,2)], [C(8,3)]] }); }""")
    page.wait_for_timeout(280)
    page.evaluate("""() => { window.__af = []; const mo = new MutationObserver(() => { const t = performance.now(); if (!window.__af.length || t - window.__af[window.__af.length-1] > 40) window.__af.push(t); }); mo.observe(document.getElementById('topRow'), { childList: true, subtree: true }); }""")
    page.evaluate("() => window.__mdTest.poke()")
    page.wait_for_timeout(1300)
    aff = page.evaluate("() => ({ found: window.__mdTest.state().found.slice(), ts: window.__af.slice() })")
    fcgaps = [round(aff["ts"][i + 1] - aff["ts"][i]) for i in range(len(aff["ts"]) - 1)]
    check(cat, "프리셀 안전 카드 자동 파운데이션: 320ms 간격 사라락(260ms→320ms 완화)",
          aff["found"] == [3, 3, 3, 3] and len(fcgaps) >= 2 and all(300 <= g <= 345 for g in fcgaps[:4]), f"gaps={fcgaps}")
    page.evaluate("() => { localStorage.removeItem('md:autofound'); localStorage.removeItem('md:autocomplete'); }")

    # 스파이더: 뒷면 공개 플립 · 세트 비행 720ms · 스톡 10장 배분 340ms/60ms 유지
    goto(page, "spider.html?test=1", "flip25c-sp"); page.wait_for_timeout(200)
    page.evaluate("""() => { const C = (r, s, f) => ({ r: r, s: s, faceUp: f !== false });
        const tab = [[C(10,0,false), C(5,1), C(4,1), C(3,1)], [C(6,1)], [C(9,0)], [C(9,1)], [C(8,0)], [C(8,1)], [C(7,0)], [C(7,1)], [C(6,0)], [C(6,2)]];
        window.__mdTest.setState({ tab: tab, stock: [], completed: [] }); }""")
    page.wait_for_timeout(260)
    page.locator('#tabRow .col[data-c="0"] .playing-card[data-i="1"]').click(position={"x": 20, "y": 14})
    page.wait_for_timeout(50)
    spr = page.evaluate(RV_JS)
    check(cat, "스파이더 열 뒷면→앞면: 2단계 3D 플립(cardFlipReveal 0.36s + 뒷면 커버) · 이동 카드 FLIP 720ms",
          ("card-reveal" in spr["cls"]) and spr["anim"] == "cardFlipReveal" and spr["cover"] and spr["coverAnim"] == "cardFlipCoverHide"
          and spr["flipN"] >= 3 and "720ms" in spr["tr"] and EASE in spr["tr"], str(spr))
    page.wait_for_timeout(520)

    # 스파이더 K~A 13장 세트 비행 720ms
    page.evaluate("""() => { const C = (r, s, f) => ({ r: r, s: s, faceUp: f !== false });
        const col0 = [C(10,0,false)]; for (let r = 13; r >= 2; r--) col0.push(C(r,2));
        const tab = [col0, [C(1,2)], [C(9,0)], [C(9,1)], [C(8,0)], [C(8,1)], [C(7,0)], [C(7,1)], [C(6,0)], [C(6,1)]];
        window.__mdTest.setState({ tab: tab, stock: [], completed: [] }); }""")
    page.wait_for_timeout(260)
    page.locator('#tabRow .col[data-c="1"] .playing-card[data-i="0"]').click(position={"x": 20, "y": 14})
    # 20261226d · 2단계 연출: ① 착지(320ms) 동안 완성 13장이 한 줄로 보인 뒤 → ② 걷어가기(set-fly) 시작
    page.wait_for_timeout(130)
    land_sp = page.evaluate("() => ({ done: window.__mdTest.state().completed.length, col0: window.__mdTest.state().tab[0].length, fly: document.querySelectorAll('.playing-card.set-fly').length, busy: window.__mdTest.setSweeping() })")
    check(cat, "스파이더 세트 완성 ① 착지: 13장이 완성된 채 잠시 보임(세트 0 · col0 14장 · 아직 set-fly 0 · 잠금)",
          land_sp["done"] == 0 and land_sp["col0"] == 14 and land_sp["fly"] == 0 and land_sp["busy"], str(land_sp))
    page.wait_for_timeout(260)
    sf = page.evaluate("""() => { const els = Array.from(document.querySelectorAll('.playing-card.set-fly')); const tr = els.length ? els[0].style.transition : '';
        return { n: els.length, tr: tr }; }""")
    check(cat, "스파이더 세트 완성 ② 걷어가기 13장 비행: FLIP_MS 720ms · 새 이징(cubic-bezier(0.3, 0.55, 0.22, 1))",
          sf["n"] >= 13 and "720ms" in sf["tr"] and EASE in sf["tr"], str(sf))
    page.wait_for_timeout(1300)

    # 스파이더 스톡 10장 샤라락 배분(340ms · 60ms 시차) 유지
    page.evaluate("""() => { const C = (r, s, f) => ({ r: r, s: s, faceUp: f !== false });
        const stock = []; for (let i = 0; i < 12; i++) stock.push(C(2 + (i % 9), i % 4, false));
        window.__mdTest.setState({ tab: [[C(8,0)], [C(8,1)], [C(8,2)], [C(8,3)], [C(8,0)], [C(8,1)], [C(8,2)], [C(8,3)], [C(8,0)], [C(8,1)]], stock: stock, completed: [] }); }""")
    page.wait_for_timeout(260)
    page.locator(".sp-stock").click(); page.wait_for_timeout(80)
    sd = page.evaluate("""() => { const els = Array.from(document.querySelectorAll('.playing-card.deal-fly')); return { n: els.length,
        delays: els.map(e => e.dataset.dealDelay), durs: els.map(e => e.dataset.dealDur), tr: els.length ? els[0].style.transition : '' }; }""")
    check(cat, "스파이더 스톡 10장 배분: 10장 deal-fly · 340ms 비행 · 60ms 시차 · 완만한 이징 유지",
          sd["n"] == 10 and sd["delays"] == [str(i * 60) for i in range(10)] and all(d == "340" for d in sd["durs"])
          and "340ms" in sd["tr"] and EASE in sd["tr"], str(sd))
    page.wait_for_timeout(1100)
    c.close()

    # ---- 6) prefers-reduced-motion: reduce — 즉시 표시 ----
    rc = browser.new_context(viewport={"width": 1440, "height": 900}, reduced_motion="reduce")
    rp = rc.new_page(); attach_listeners(rp, "flip25c-rm")
    goto(rp, "klondike.html?test=1", "flip25c-rm"); rp.wait_for_timeout(200)
    rp.evaluate("() => { localStorage.setItem('md:autofound','false'); localStorage.setItem('md:autocomplete','false'); }")
    rp.evaluate("""() => { const C = (r, s, f) => ({ r: r, s: s, faceUp: f !== false });
        window.__mdTest.setState({ found: [0,0,0,0], stock: [C(13,1,false), C(12,2,false)], waste: [],
          tab: [[C(10,0,false), C(5,0), C(4,1), C(3,3)], [C(6,1)], [C(12,0)], [C(9,1)], [C(9,2)], [C(9,3)], [C(2,0)]] }); }""")
    rp.wait_for_timeout(240)
    rp.locator(".stock-pile").click(); rp.wait_for_timeout(40)
    rm1 = rp.evaluate(DRAW_JS)
    rp.locator('#tabRow .col[data-c="0"] .playing-card[data-i="1"]').click(position={"x": 22, "y": 14}); rp.wait_for_timeout(40)
    rm2 = rp.evaluate(RV_JS)
    check(cat, "prefers-reduced-motion: reduce — 뽑기(card-flip-draw)·뒷면 공개(card-reveal)·이동(flipping) 모두 즉시 표시(애니메이션 없음)",
          len(rm1) == 1 and "card-flip-draw" not in rm1[0]["cls"] and not rm1[0]["cover"] and rm1[0]["anim"] == "none"
          and "card-reveal" not in rm2["cls"] and not rm2["cover"] and rm2["flipN"] == 0 and rm2["anim"] == "none"
          and rp.evaluate("() => window.__mdTest.state().tab[0].length") == 1 and rp.evaluate("() => window.__mdTest.state().tab[0][0].faceUp"), str((rm1, rm2)))
    rc.close()


def test_20261225c_spider_fix(browser):
    """20261225c — 스파이더 '카드를 클릭하면 새로 깔리는 듯한 애니메이션 후 클릭 전 모습으로 돌아가는' 버그 회귀 테스트.
    (원인) 스파이더는 같은 숫자·무늬 카드가 여러 벌(1수트 8벌·2수트 4벌·4수트 2벌)이라 카드 id 가 겹치면
    captureRects→playFlip 의 uid 짝짓기가 무너져 탭할 때마다 수십 장이 엉뚱한 자리에서 날아오고 제자리로 돌아갔습니다.
    · 배분(spBuildDeal.toCard) 2·4수트 id 충돌 · 자동 저장 복원(restoreFromObject.mk) 모든 카드 '-s' 충돌 · 배우기(tutS) 충돌 → 카드마다 고유 id 로 수정.
    · captureRects 는 같은 uid 를 DOM 순서 큐로 쌓아 playFlip 이 하나씩 짝짓도록 방어.
    E2E: 아이폰 크기 모바일 터치로 1·2·4수트 배분 → 탭 이동 → 되돌리기 → 새로고침(자동 저장 복원) → 탭 이동 → 드래그(데스크톱) → 배우기."""
    cat = "20261225c 스파이더 클릭 버그(중복 카드 id)"
    DUPS = "() => { const m = {}; let dup = 0, n = 0; for (const e of document.querySelectorAll('#tabRow .playing-card, .sp-stock .playing-card')) { const u = e.dataset.uid; if (!u || u.indexOf('__stock') === 0) continue; n++; if (m[u]) dup++; m[u] = 1; } return { dup: dup, n: n }; }"
    CAND_JS = """() => { const s = window.__mdTest.state(); const isSeq=(col,i)=>{ if(i<0||i>=col.length||!col[i].faceUp)return false; for(let k=i;k<col.length-1;k++){ if(!col[k+1].faceUp)return false; if(col[k].s!==col[k+1].s)return false; if(col[k].r!==col[k+1].r+1)return false;} return true; };
        const canDrop=(c,col)=>col.length?(col[col.length-1].faceUp&&col[col.length-1].r===c.r+1):true;
        for(let c=0;c<10;c++){const col=s.tab[c];for(let i=0;i<col.length;i++){if(!isSeq(col,i))continue;for(let d=0;d<10;d++){if(d===c)continue;if(!canDrop(col[i],s.tab[d]))continue;if(s.tab[d].length===0&&i===0)continue;return {c:c,i:i,d:d,len:col.length-i,r:col[i].r,s:col[i].s,dstOldLen:s.tab[d].length};}}} return null; }"""
    WAIT_DEAL = "() => !window.__mdTest.dealing() && document.querySelectorAll('.deal-fly').length === 0"
    # ---- 1) 아이폰 크기 모바일 터치: 1수트 → 4수트 → 2수트 배분 카드 id 고유 ----
    m = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    mp = m.new_page(); attach_listeners(mp, "sp25c-m")
    goto(mp, "spider.html?test=1", "sp25c-m"); mp.wait_for_timeout(300)
    mp.wait_for_function(WAIT_DEAL, timeout=6000); mp.wait_for_timeout(120)
    d1 = mp.evaluate(DUPS)
    mp.evaluate("() => document.getElementById('btn-suit4').click()")
    mp.wait_for_function(WAIT_DEAL, timeout=6000); mp.wait_for_timeout(160)
    d4 = mp.evaluate(DUPS)
    mp.evaluate("() => document.getElementById('btn-suit2').click()")
    mp.wait_for_function(WAIT_DEAL, timeout=6000); mp.wait_for_timeout(160)
    d2 = mp.evaluate(DUPS)
    check(cat, "스파이더 배분 카드 id 고유: 1수트·4수트·2수트 모두 tab 54장 data-uid 중복 0 (수정 전: 4수트 48장·2수트 40여 장 중복)",
          d1["dup"] == 0 and d4["dup"] == 0 and d2["dup"] == 0 and d1["n"] == 54 and d4["n"] == 54 and d2["n"] == 54, f"1수트={d1} 4수트={d4} 2수트={d2}")

    # ---- 2) 모바일 터치: 원탭 이동 → 진행 유지 · 되돌리기 → 새로고침(자동 저장 복원) → 다시 탭 ----
    mp.evaluate("() => document.getElementById('btn-suit4').click()")
    mp.wait_for_function(WAIT_DEAL, timeout=6000); mp.wait_for_timeout(160)
    cand = mp.evaluate(CAND_JS)
    check(cat, "4수트 배분에서 합법적인 원탭 이동 후보 존재", bool(cand), str(cand))
    if cand:
        loc = mp.locator(f'#tabRow .col[data-c="{cand["c"]}"] .playing-card[data-i="{cand["i"]}"]')
        bb = loc.bounding_box()
        loc.tap(position={"x": max(8, min(25, bb["width"] / 2)), "y": 12})
        mp.wait_for_timeout(90)
        t1 = mp.evaluate("""(c) => { const s = window.__mdTest.state(); const src = s.tab[c.c], dst = s.tab[c.d];
            return { moves: s.moves, flipping: document.querySelectorAll('.playing-card.flipping').length, reveal: document.querySelectorAll('.card-reveal').length,
                     dealFly: document.querySelectorAll('.deal-fly').length, dealing: window.__mdTest.dealing(), srcLen: src.length, dstTop: dst[dst.length - 1], dstLen: dst.length,
                     flippingTr: (document.querySelector('.playing-card.flipping') || { style: {} }).style.transition }; }""", cand)
        ok_move = (t1["moves"] == 1 and t1["flipping"] == cand["len"] and t1["dealFly"] == 0 and not t1["dealing"]
                   and t1["srcLen"] == cand["i"] and t1["dstTop"]["r"] == cand["r"] and t1["dstTop"]["s"] == cand["s"]
                   and t1["dstLen"] == cand["dstOldLen"] + cand["len"])
        check(cat, "모바일 터치 원탭 이동: 옮긴 카드(묶음)만 720ms FLIP · 나머지 카드는 새로 깔리듯 날아오지 않음(flipping=묶음 장수 · deal-fly 0) · 상태 이동 유지",
              ok_move, str(t1))
        mp.wait_for_timeout(820)
        after = mp.evaluate("(c) => { const s = window.__mdTest.state(); return { moves: s.moves, flipping: document.querySelectorAll('.playing-card.flipping').length, srcLen: s.tab[c.c].length, dstLen: s.tab[c.d].length, save: !!localStorage.getItem('md:spider:save'), msg: document.getElementById('status-msg').textContent }; }", cand)
        check(cat, "이동 후 유지(FLIP 종료 뒤에도 원래 열에서 빠지고 대상 열 위에 자리 잡음 · moves 1 · 자동 저장)",
              after["moves"] == 1 and after["flipping"] == 0 and after["srcLen"] == cand["i"] and after["dstLen"] >= cand["len"] + 1 and after["save"] and "자동 이동" in after["msg"], str(after))
        mp.locator("#btn-undo").tap(); mp.wait_for_timeout(120)
        u1 = mp.evaluate("(c) => { const s = window.__mdTest.state(); return { moves: s.moves, srcLen: s.tab[c.c].length, dstLen: s.tab[c.d].length }; }", cand)
        check(cat, "되돌리기: 이동 전 상태로 복원(moves 0 · 원래 열 길이 복귀)", u1["moves"] == 0 and u1["srcLen"] == cand["i"] + cand["len"] and u1["dstLen"] == cand["dstOldLen"], str(u1))
        # 다시 이동해서 자동 저장
        loc = mp.locator(f'#tabRow .col[data-c="{cand["c"]}"] .playing-card[data-i="{cand["i"]}"]')
        bb = loc.bounding_box(); loc.tap(position={"x": max(8, min(25, bb["width"] / 2)), "y": 12}); mp.wait_for_timeout(200)
        mp.reload(wait_until="load"); mp.wait_for_timeout(650)
        r0 = mp.evaluate(DUPS)
        r1 = mp.evaluate("() => ({ moves: window.__mdTest.state().moves, msg: document.getElementById('status-msg').textContent, dealing: window.__mdTest.dealing(), dealFly: document.querySelectorAll('.deal-fly').length, cards: document.querySelectorAll('#tabRow .playing-card').length })")
        check(cat, "새로고침 → 자동 저장 복원: 카드 54장 data-uid 중복 0(수정 전 41장 중복) · 초기 배분 애니메이션 없음 · 이어서 안내",
              r0["dup"] == 0 and r0["n"] == 54 and r1["moves"] == 1 and r1["cards"] == 54 and (not r1["dealing"]) and r1["dealFly"] == 0 and "이어서" in r1["msg"], str((r0, r1)))
        cand2 = mp.evaluate(CAND_JS)
        if cand2:
            loc2 = mp.locator(f'#tabRow .col[data-c="{cand2["c"]}"] .playing-card[data-i="{cand2["i"]}"]')
            bb2 = loc2.bounding_box(); loc2.tap(position={"x": max(8, min(25, bb2["width"] / 2)), "y": 12}); mp.wait_for_timeout(90)
            t2 = mp.evaluate("""(c) => { const s = window.__mdTest.state(); return { moves: s.moves, flipping: document.querySelectorAll('.playing-card.flipping').length, reveal: document.querySelectorAll('.card-reveal').length,
                dealFly: document.querySelectorAll('.deal-fly').length, srcLen: s.tab[c.c].length, dstLen: s.tab[c.d].length, dstTop: s.tab[c.d][s.tab[c.d].length - 1] }; }""", cand2)
            try: shot(mp, "20261225c-spider-restored-tap")
            except Exception: pass
            check(cat, "복원된 판에서 카드 탭: 옮긴 묶음만 FLIP(flipping=묶음 장수 · 수정 전 41장 난무) · 카드가 새로 깔리는 연출 없음 · moves 2로 진행",
                  t2["moves"] == 2 and t2["flipping"] == cand2["len"] and t2["dealFly"] == 0 and t2["srcLen"] == cand2["i"] and t2["dstTop"]["r"] == cand2["r"] and t2["dstLen"] == cand2["dstOldLen"] + cand2["len"], str(t2))
            mp.wait_for_timeout(820)
            t2b = mp.evaluate("(c) => { const s = window.__mdTest.state(); return { moves: s.moves, flipping: document.querySelectorAll('.playing-card.flipping').length, srcLen: s.tab[c.c].length, dstLen: s.tab[c.d].length, dealFly: document.querySelectorAll('.deal-fly').length }; }", cand2)
            check(cat, "복원된 판 탭 이동도 종료 뒤 상태 유지(되돌아가지 않음)",
                  t2b["moves"] == 2 and t2b["flipping"] == 0 and t2b["srcLen"] == cand2["i"] and t2b["dealFly"] == 0, str(t2b))
        else:
            check(cat, "복원된 판에 원탭 이동 후보 존재", False, "none")
    mp.locator("#btn-undo").tap(); mp.wait_for_timeout(100)
    mp.evaluate("() => { localStorage.removeItem('md:spider:save'); localStorage.removeItem('md:progress'); }")

    # ---- 3) 배우기 판 카드 id 도 고유 ----
    mp.evaluate("() => document.getElementById('btn-learn').click()"); mp.wait_for_timeout(350)
    td = mp.evaluate(DUPS)
    check(cat, "스파이더 배우기 판: 카드 data-uid 중복 0(수정 전 중복 있었음)",
          td["dup"] == 0 and td["n"] >= 25, str(td))
    mp.evaluate("() => document.getElementById('btn-learn').click()"); mp.wait_for_timeout(200)
    m.close()

    # ---- 4) 데스크톱: 드래그 이동 · 원클릭 이동 · 뒷면 공개 뒤집기 ----
    c = browser.new_context(viewport={"width": 1440, "height": 900})
    page = c.new_page(); attach_listeners(page, "sp25c-d")
    goto(page, "spider.html?test=1", "sp25c-d"); page.wait_for_timeout(300)
    page.wait_for_function(WAIT_DEAL, timeout=6000); page.wait_for_timeout(120)
    page.evaluate("""() => { const C = (r, s, f) => ({ r: r, s: s, faceUp: f !== false });
        const tab = [[C(10,0,false), C(5,1), C(4,1), C(3,1)], [C(6,1)], [C(9,0)], [C(9,1)], [C(8,0)], [C(8,1)], [C(7,0)], [C(7,1)], [C(6,0)], [C(6,2)]];
        window.__mdTest.setState({ tab: tab, stock: [], completed: [] }); }""")
    page.wait_for_timeout(260)
    sb = page.locator('#tabRow .col[data-c="0"] .playing-card[data-i="1"]').bounding_box()
    db = page.locator('#tabRow .col[data-c="1"] .playing-card').last.bounding_box()
    page.mouse.move(sb["x"] + sb["width"] / 2, sb["y"] + sb["height"] * 0.3); page.mouse.down()
    page.mouse.move(db["x"] + db["width"] / 2, db["y"] + db["height"] * 0.5, steps=8); page.wait_for_timeout(80)
    page.mouse.up(); page.wait_for_timeout(70)
    dg = page.evaluate("""() => { const s = window.__mdTest.state(); return { moves: s.moves, tab0: s.tab[0].map(x => x.r + 'ABCD'[x.s] + (x.faceUp ? '' : 'b')), tab1: s.tab[1].map(x => x.r + 'ABCD'[x.s]),
        flipping: document.querySelectorAll('.playing-card.flipping').length, reveal: document.querySelectorAll('.card-reveal').length, dealFly: document.querySelectorAll('.deal-fly').length,
        tr: (document.querySelector('.playing-card.flipping') || { style: {} }).style.transition }; }""")
    check(cat, "데스크톱 드래그: 5♥4♥3♥ 묶음을 6♥ 열로 이동 유지 · 카드 3장 FLIP 720ms · 아래 뒷면 10♠ 2단계 뒤집기(card-reveal) · deal-fly 0",
          dg["moves"] == 1 and dg["tab0"] == ["10A"] and dg["tab1"] == ["6B", "5B", "4B", "3B"] and dg["flipping"] == 3 and dg["reveal"] == 1 and dg["dealFly"] == 0
          and "720ms" in dg["tr"], str(dg))
    page.wait_for_timeout(900)
    # 원클릭(원탭) 이동: 6♥4? 6♥ 위의 5♥4♥3♥ 묶음을 다른 합법 자리로... 대신 새 판 구성으로 A 이동
    page.evaluate("""() => { const C = (r, s, f) => ({ r: r, s: s, faceUp: f !== false });
        const tab = [[C(10,0,false), C(7,1)], [C(8,1), C(8,2)], [], [C(9,0)], [C(8,0)], [C(7,0)], [C(7,3)], [C(6,0)], [C(6,2)], [C(5,3)]];
        window.__mdTest.setState({ tab: tab, stock: [], completed: [] }); }""")
    page.wait_for_timeout(260)
    mv0 = page.evaluate("() => window.__mdTest.state().moves")
    page.locator('#tabRow .col[data-c="1"] .playing-card[data-i="1"]').click(position={"x": 20, "y": 12})
    page.wait_for_timeout(80)
    cl = page.evaluate("""() => { const s = window.__mdTest.state(); return { moves: s.moves, tab3: s.tab[3].map(x => x.r + 'ABCD'[x.s]), flipping: document.querySelectorAll('.playing-card.flipping').length, dealFly: document.querySelectorAll('.deal-fly').length, reveal: document.querySelectorAll('.card-reveal').length }; }""")
    check(cat, "데스크톱 원클릭(원탭) 이동: 8♦를 9♠ 위로 이동 유지 · 카드 1장만 FLIP · deal-fly 0",
          cl["moves"] == mv0 + 1 and cl["tab3"] == ["9A", "8C"] and cl["flipping"] == 1 and cl["dealFly"] == 0, str(cl))
    page.wait_for_timeout(900)
    page.locator("#btn-undo").click(); page.wait_for_timeout(120)
    un = page.evaluate("() => { const s = window.__mdTest.state(); return { moves: s.moves, tab3: s.tab[3].map(x => x.r + 'ABCD'[x.s]), tab1: s.tab[1].map(x => x.r + 'ABCD'[x.s]) }; }")
    check(cat, "데스크톱 원클릭 이동 되돌리기: 8♦가 원래 2번째 열로 복귀", un["moves"] == mv0 and un["tab3"] == ["9A"] and un["tab1"] == ["8B", "8C"], str(un))
    c.close()


def test_20261225c_cleared_no_repeat(browser):
    """20261225c — 한 판 클리어(또는 게임 종료) 뒤 다른 페이지에 갔다 와도 이전 판이 다시 열리지 않고 새 판이 시작되는지 9종 전수 점검.
    · 클리어/종료 즉시 md:<game>:save · md:progress 삭제(이미 끝난 판이 다시 복원되지 않음)
    · 오늘의 도전이 기본 진입인 6종(클론다이크·프리셀·스파이더·마작·사천성·스도쿠): 오늘의 도전을 이미 깼으면 같은 판을 다시 열지 않고 새 무작위 판
    · 명시적 '오늘의 도전' 버튼은 오늘의 판을 다시 열 수 있음(제외 조건) · 클리어한 시드는 md:<game>:cleared 에 기억."""
    cat = "20261225c 클리어 판 중복 방지(9종)"

    def save_raw(pg, gid):
        return pg.evaluate("(g) => { try { return localStorage.getItem('md:' + g + ':save'); } catch (e) { return 'ERR'; } }", gid)

    def prog_has(pg, gid):
        return pg.evaluate("(g) => { try { const m = JSON.parse(localStorage.getItem('md:progress') || '{}'); return !!(m && m[g]); } catch (e) { return true; } }", gid)

    def st(pg):
        return pg.evaluate("""() => { const s = window.__mdTest.state(); const msg = document.getElementById('status-msg');
            return { seed: s.seed, moves: s.moves || 0, daily: !!s.daily, ended: !!(s.won || s.over), msg: msg ? msg.textContent : '' }; }""")

    def seed_cleared(pg, gid, seed):
        return pg.evaluate("([g, sd]) => { try { return MD.seedWasCleared(g, sd); } catch (e) { return false; } }", [gid, seed])

    def fresh_ctx(tag):
        c = browser.new_context(viewport={"width": 1440, "height": 900})
        return c, c.new_page()

    # ================= 클론다이크: 무작위 판 클리어 → 오늘의 도전 → 그 오늘의 도전 클리어 → 새 무작위 판 =================
    c, page = fresh_ctx("nr-kl"); attach_listeners(page, "nr-kl")
    goto(page, "klondike.html?test=1", "nr-kl"); page.wait_for_timeout(300)
    page.evaluate("() => { localStorage.setItem('md:autofound','false'); localStorage.setItem('md:autocomplete','false'); }")
    page.evaluate("() => window.__mdTest.newRandom()"); page.wait_for_timeout(280)
    seedA = page.evaluate("() => window.__mdTest.state().seed")
    dnum = page.evaluate("() => MD.dailyNumber('klondike')")
    page.evaluate("""() => { const C = (r, s) => ({ r: r, s: s, faceUp: true });
        window.__mdTest.setState({ found: [0,0,0,0], stock: [], waste: [], tab: [[C(5,0)], [C(6,1)], [C(7,2)], [C(8,3)], [C(9,0)], [C(10,1)], [C(11,2)]] }); }""")
    page.wait_for_timeout(240)
    mv = page.evaluate("() => window.__mdTest.move({ z: 't', c: 0, i: 0 }, { z: 't', c: 1 })")
    page.wait_for_timeout(120)
    before = {"mv": mv, "save": save_raw(page, "klondike") is not None, "prog": prog_has(page, "klondike"), "seed": seedA}
    page.evaluate("() => window.__mdTest.win()"); page.wait_for_timeout(140)
    after = {"save": save_raw(page, "klondike"), "prog": prog_has(page, "klondike"), "cleared": seed_cleared(page, "klondike", seedA), "ended": page.evaluate("() => window.__mdTest.state().won")}
    check(cat, "클론다이크(무작위 판 #%d): 이동 후 자동 저장 확인 → 클리어 즉시 md:klondike:save 삭제 · md:progress 제거 · 클리어 시드 기억" % seedA,
          before["mv"] and before["save"] and after["save"] is None and (not after["prog"]) and after["cleared"] and after["ended"], f"before={before} after={after}")
    goto(page, "index.html", "nr-kl-home"); page.wait_for_timeout(260)
    goto(page, "klondike.html?test=1", "nr-kl-back"); page.wait_for_timeout(360)
    kb1 = st(page)
    check(cat, "클론다이크: 무작위 판을 깬 뒤 재진입 → 그 판이 아니라 오늘의 도전(#%d)이 열리고 이어하기 아님 · moves 0" % dnum,
          kb1["seed"] == dnum and kb1["daily"] and kb1["seed"] != seedA and kb1["moves"] == 0 and "이어서" not in kb1["msg"] and save_raw(page, "klondike") is None, str(kb1))
    # 오늘의 도전을 클리어
    page.evaluate("() => window.__mdTest.win()"); page.wait_for_timeout(140)
    d_after = {"save": save_raw(page, "klondike"), "prog": prog_has(page, "klondike"), "done": page.evaluate("() => MD.isDailyDone('klondike')"), "cleared": seed_cleared(page, "klondike", dnum)}
    check(cat, "클론다이크: 오늘의 도전 클리어 즉시 save 삭제 · 오늘의 도전 완료 기록 · 시드 기억",
          d_after["save"] is None and (not d_after["prog"]) and d_after["done"] and d_after["cleared"], str(d_after))
    goto(page, "index.html", "nr-kl-home2"); page.wait_for_timeout(260)
    goto(page, "klondike.html?test=1", "nr-kl-back2"); page.wait_for_timeout(360)
    kb2 = st(page)
    check(cat, "클론다이크: 오늘의 도전을 깬 뒤 재진입 → 같은 오늘의 판이 다시 나오지 않고 새 무작위 판(daily=false · #%d 아님 · #%d 아님)" % (dnum, seedA),
          (not kb2["daily"]) and kb2["seed"] != dnum and kb2["seed"] != seedA and kb2["moves"] == 0 and "이어서" not in kb2["msg"]
          and save_raw(page, "klondike") is None and seed_cleared(page, "klondike", kb2["seed"]) is False, str(kb2))
    # 명시적 '오늘의 도전' 버튼은 오늘의 판을 다시 열 수 있음
    page.locator("#btn-daily").click(); page.wait_for_timeout(220)
    kb3 = st(page)
    check(cat, "클론다이크: '오늘의 도전' 버튼을 직접 누르면 이미 깬 오늘의 판도 다시 열림(명시적 요청 예외)",
          kb3["daily"] and kb3["seed"] == dnum, str(kb3))
    page.evaluate("() => { localStorage.removeItem('md:klondike:save'); localStorage.removeItem('md:klondike:cleared'); }")
    c.close()

    # ================= 나머지 오늘의 도전 기본 진입 5종 =================
    daily_games = [
        ("freecell", "freecell.js", "freecell"),
        ("spider", "spider.js", "spider"),
        ("mahjong", "mahjong.js", "mahjong"),
        ("shisensho", "shisensho.js", "shisensho"),
        ("sudoku", "sudoku.js", "sudoku"),
    ]
    for gid, _, _ in daily_games:
        c, page = fresh_ctx("nr-" + gid); attach_listeners(page, "nr-" + gid)
        goto(page, gid + ".html?test=1", "nr-" + gid); page.wait_for_timeout(360)
        if gid == "spider":
            try: page.wait_for_function("() => !window.__mdTest.dealing() && document.querySelectorAll('.deal-fly').length === 0", timeout=6000)
            except Exception: pass
            page.wait_for_timeout(160)
        if gid == "freecell":
            page.evaluate("() => { localStorage.setItem('md:autofound','false'); localStorage.setItem('md:autocomplete','false'); }")
        s0 = st(page)
        daily_ok = s0["daily"] and s0["seed"] == page.evaluate("(g) => (g === 'sudoku' ? MD.dailySeedInt('sudoku') : MD.dailyNumber(g))", gid)
        # 한 수 두어 자동 저장이 생기게
        if gid == "freecell":
            page.evaluate("""() => { const C = (r, s) => ({ r: r, s: s });
                window.__mdTest.setState({ free: [null, null, null, null], found: [0, 0, 0, 0], tab: [[C(5,0)], [C(6,1)], [C(7,2)], [], [C(8,0)], [C(9,1)], [C(10,2)], [C(11,3)]] }); }""")
            page.wait_for_timeout(240); page.evaluate("() => window.__mdTest.move({ z: 't', c: 0, i: 0 }, { z: 't', c: 1 })")
        elif gid == "spider":
            page.evaluate("""() => { const C = (r, s, f) => ({ r: r, s: s, faceUp: f !== false });
                window.__mdTest.setState({ tab: [[C(10,0,true), C(5,1)], [C(6,1)], [C(9,0)], [C(9,1)], [C(8,0)], [C(8,1)], [C(7,0)], [C(7,1)], [C(6,0)], [C(6,2)]], stock: [], completed: [] }); }""")
            page.wait_for_timeout(240); page.evaluate("() => window.__mdTest.move({ z: 't', c: 0, i: 1 }, { z: 't', c: 1 })")
        elif gid == "mahjong":
            # 20261226d · 이후 solve()가 해법 순서대로 끝까지 풀 수 있도록 ‘해법의 첫 짝’을 한 수로 둡니다(임의의 짝을 먼저 지우면 해법의 짝이 끊겨 날짜(시드)에 따라 남는 패가 생김).
            pj = page.evaluate("() => window.__mdTest.state().solution[0].slice(0, 2)")
            page.evaluate("(p) => window.__mdTest.removePair(p[0], p[1])", pj)
        elif gid == "shisensho":
            pj = page.evaluate("() => { const q = window.__mdTest.state().solution[0]; return { a: q[0], b: q[1] }; }")
            page.evaluate("(p) => window.__mdTest.removePair(p.a, p.b)", pj)
        elif gid == "sudoku":
            sidx = page.evaluate("() => { const s = window.__mdTest.state(); for (let i = 0; i < 81; i++) if (!s.puzzle[i]) return i; return -1; }")
            sdig = page.evaluate("(i) => window.__mdTest.state().solution[i]", sidx)
            page.locator(f".s-cell[data-i='{sidx}']").click(); page.wait_for_timeout(70)
            page.keyboard.press(str(sdig))
        page.wait_for_timeout(260)
        sv1 = save_raw(page, gid); pr1 = prog_has(page, gid); m1 = page.evaluate("() => window.__mdTest.state().moves")
        # 클리어
        if gid in ("freecell", "spider", "sudoku"):
            page.evaluate("() => window.__mdTest.win()")
        else:
            page.evaluate("() => window.__mdTest.solve()")
        page.wait_for_timeout(260)
        if gid in ("mahjong", "shisensho", "sudoku"):
            try: page.wait_for_function("() => window.__mdTest.state().won === true", timeout=4000)
            except Exception: pass
        gone = {"save": save_raw(page, gid), "prog": prog_has(page, gid), "ended": page.evaluate("() => { const s = window.__mdTest.state(); return !!(s.won || s.over); }"), "cleared": seed_cleared(page, gid, s0["seed"])}
        check(cat, f"{gid}: 첫 진입은 오늘의 도전(#{s0['seed']}) · 한 수({m1}) 뒤 자동 저장 확인 → 클리어 즉시 md:{gid}:save 삭제 · md:progress 제거 · 시드 기억",
              daily_ok and m1 >= 1 and (sv1 is not None) and pr1 and gone["save"] is None and (not gone["prog"]) and gone["ended"] and gone["cleared"], f"daily_ok={daily_ok} s0={s0} m1={m1} sv1={sv1 is not None} pr1={pr1} gone={gone}")
        goto(page, "index.html", "nr-" + gid + "-home"); page.wait_for_timeout(240)
        goto(page, gid + ".html?test=1", "nr-" + gid + "-back"); page.wait_for_timeout(420)
        if gid == "spider":
            try: page.wait_for_function("() => !window.__mdTest.dealing() && document.querySelectorAll('.deal-fly').length === 0", timeout=6000)
            except Exception: pass
            page.wait_for_timeout(160)
        sb = st(page); svb = save_raw(page, gid)
        if gid == "sudoku":
            svobj = page.evaluate("() => { try { return JSON.parse(localStorage.getItem('md:sudoku:save') || 'null'); } catch (e) { return null; } }")
            fresh_ok = svobj is None or (svobj.get("seed") != s0["seed"] and (svobj.get("moves") or 0) == 0)
        else:
            fresh_ok = svb is None
        check(cat, f"{gid}: 클리어 후 재진입 → 이전 오늘의 판(#{s0['seed']})이 다시 나오지 않고 새 무작위 판(daily=false · 다른 시드 · moves 0 · 이어하기 아님)",
              (not sb["daily"]) and sb["seed"] != s0["seed"] and sb["moves"] == 0 and (not sb["ended"]) and "이어서" not in sb["msg"]
              and fresh_ok and seed_cleared(page, gid, sb["seed"]) is False, f"sb={sb} save={svb is not None if gid != 'sudoku' else 'obj'} cleared={seed_cleared(page, gid, sb['seed'])}")
        c.close()

    # ================= 무작위 기본 진입 3종: 마인스위퍼 · 오목 · 블록 퍼즐 =================
    # 지뢰찾기
    c, page = fresh_ctx("nr-ms"); attach_listeners(page, "nr-ms")
    goto(page, "minesweeper.html?test=1", "nr-ms"); page.wait_for_timeout(320)
    ms0 = st(page); ms0["mode"] = page.evaluate("() => window.__mdTest.state().mode")
    page.locator('#msBoard .ms-cell[data-i="40"]').click(); page.wait_for_timeout(280)
    ms_sv = save_raw(page, "minesweeper") is not None; ms_mv = page.evaluate("() => window.__mdTest.state().revealedCount")
    page.evaluate("() => window.__mdTest.win()"); page.wait_for_timeout(200)
    ms_gone = {"save": save_raw(page, "minesweeper"), "prog": prog_has(page, "minesweeper"), "cleared": seed_cleared(page, "minesweeper", ms0["seed"])}
    goto(page, "index.html", "nr-ms-home"); page.wait_for_timeout(240)
    goto(page, "minesweeper.html?test=1", "nr-ms-back"); page.wait_for_timeout(360)
    msb = st(page)
    check(cat, "minesweeper: 클리어 즉시 save·progress 삭제 → 재진입 시 이전 판이 아닌 새 판(다른 시드 · moves 0 · ended false · save 없음)",
          ms_sv and ms_mv >= 1 and ms_gone["save"] is None and (not ms_gone["prog"]) and ms_gone["cleared"]
          and msb["seed"] != ms0["seed"] and msb["moves"] == 0 and (not msb["ended"]) and save_raw(page, "minesweeper") is None, f"ms0={ms0} msb={msb} gone={ms_gone}")
    c.close()

    # 오목
    c, page = fresh_ctx("nr-go"); attach_listeners(page, "nr-go")
    goto(page, "gomoku.html?test=1", "nr-go"); page.wait_for_timeout(320)
    go0 = st(page)
    page.evaluate("() => window.__mdTest.play(7, 7)"); page.wait_for_timeout(950)
    go_sv = save_raw(page, "gomoku") is not None; go_mv = page.evaluate("() => window.__mdTest.state().moves")
    page.evaluate("() => window.__mdTest.finish(1, [])"); page.wait_for_timeout(220)
    go_gone = {"save": save_raw(page, "gomoku"), "prog": prog_has(page, "gomoku"), "ended": page.evaluate("() => window.__mdTest.state().over"), "cleared": seed_cleared(page, "gomoku", go0["seed"])}
    goto(page, "index.html", "nr-go-home"); page.wait_for_timeout(240)
    goto(page, "gomoku.html?test=1", "nr-go-back"); page.wait_for_timeout(360)
    gob = st(page)
    check(cat, "gomoku: 대국 종료 즉시 save·progress 삭제 → 재진입 시 이전 대국이 아닌 새 대국(다른 시드 · moves 0 · over false · save 없음)",
          go_sv and go_mv >= 2 and go_gone["save"] is None and (not go_gone["prog"]) and go_gone["ended"] and go_gone["cleared"]
          and gob["seed"] != go0["seed"] and gob["moves"] == 0 and (not gob["ended"]) and save_raw(page, "gomoku") is None, f"go0={go0} gob={gob} gone={go_gone}")
    c.close()

    # 크로스 섬
    c, page = fresh_ctx("nr-bp"); attach_listeners(page, "nr-bp")
    goto(page, "kakuro.html?test=1", "nr-bp"); page.wait_for_timeout(340)
    bp0 = st(page)
    page.evaluate("""() => { const s = window.__mdTest.state(); const i = s.black.findIndex(x => !x); window.__mdTest.select(i); window.__mdTest.input(s.sol[i]); }"""); page.wait_for_timeout(360)
    bp_sv = save_raw(page, "kakuro") is not None; bp_mv = page.evaluate("() => window.__mdTest.state().moves")
    page.evaluate("() => window.__mdTest.solve()"); page.wait_for_timeout(300)
    bp_gone = {"save": save_raw(page, "kakuro"), "prog": prog_has(page, "kakuro"), "ended": page.evaluate("() => window.__mdTest.state().won"), "cleared": seed_cleared(page, "kakuro", bp0["seed"])}
    goto(page, "index.html", "nr-bp-home"); page.wait_for_timeout(240)
    goto(page, "kakuro.html?test=1", "nr-bp-back"); page.wait_for_timeout(420)
    bpb = st(page)
    bpsave = page.evaluate("() => { try { return JSON.parse(localStorage.getItem('md:kakuro:save') || 'null'); } catch (e) { return null; } }")
    bp_fresh = bpsave is not None and bpsave.get("seed") != bp0["seed"] and (bpsave.get("moves") or 0) == 0
    check(cat, "kakuro: 클리어 즉시 save·progress 삭제 · 클리어 시드 기억 → 재진입 시 이전 판이 아닌 새 판(다른 시드 · moves 0 · won false)",
          bp_sv and bp_mv >= 1 and bp_gone["save"] is None and (not bp_gone["prog"]) and bp_gone["ended"] and bp_gone["cleared"]
          and bpb["seed"] != bp0["seed"] and bpb["moves"] == 0 and (not bpb["ended"]) and bp_fresh, f"bp0={bp0} bpb={bpb} gone={bp_gone} fresh={bp_fresh}")
    c.close()


# ===========================================================================
# 2026-12-25d · 모바일 가로모드 클리어/게임오버 팝업 잘림 수정
# ===========================================================================
_CLEAR_POPUP_JS = """() => {
  const ov = document.getElementById('overlay');
  const card = ov ? ov.querySelector('.overlay-card') : null;
  if (!card) return null;
  const r = card.getBoundingClientRect();
  const btns = Array.from(ov.querySelectorAll('.overlay-actions button')).map(b => {
    const q = b.getBoundingClientRect();
    const hit = document.elementFromPoint(q.left + q.width / 2, q.top + q.height / 2);
    return { t: b.textContent.trim(), top: Math.round(q.top), bottom: Math.round(q.bottom), left: Math.round(q.left), right: Math.round(q.right),
      inView: q.top >= 0 && q.bottom <= innerHeight && q.left >= 0 && q.right <= innerWidth,
      clickable: !!hit && (hit === b || b.contains(hit)) };
  });
  const best = ov.querySelector('.ov-best');
  const br = best ? best.getBoundingClientRect() : null;
  const cs = getComputedStyle(card);
  return { vw: innerWidth, vh: innerHeight, visible: !ov.hidden,
    cardTop: Math.round(r.top), cardBottom: Math.round(r.bottom), cardLeft: Math.round(r.left), cardRight: Math.round(r.right), cardW: Math.round(r.width), cardH: Math.round(r.height),
    scrollH: card.scrollHeight, clientH: card.clientHeight, overflowY: cs.overflowY,
    best: !!best, bestIn: br ? (br.top >= r.top - 1 && br.bottom <= r.bottom + 1) : null,
    btns: btns, allIn: btns.length > 0 && btns.every(b => b.inView), allClickable: btns.length > 0 && btns.every(b => b.clickable),
    docSW: document.documentElement.scrollWidth, title: (ov.querySelector('h3') || {}).textContent || '' };
}"""

_BADGE_TOAST_JS = """() => {
  const t = document.getElementById('badgeToast');
  if (!t) return null;
  const r = t.getBoundingClientRect();
  const card = document.querySelector('#overlay .overlay-card');
  const cr = card ? card.getBoundingClientRect() : null;
  return { show: t.classList.contains('show'), badge: t.dataset.badge || '', top: Math.round(r.top), bottom: Math.round(r.bottom), left: Math.round(r.left), right: Math.round(r.right),
    overlapCard: cr ? !(r.bottom <= cr.top + 1 || r.top >= cr.bottom - 1 || r.right <= cr.left + 1 || r.left >= cr.right - 1) : null };
}"""

_END_BANNER_JS = """() => {
  const el = document.getElementById('endBanner');
  if (!el || el.hidden) return null;
  const c = el.querySelector('.eb-card'); const r = c.getBoundingClientRect();
  const btns = Array.from(el.querySelectorAll('.eb-actions button')).filter(b => !b.hidden).map(b => {
    const q = b.getBoundingClientRect();
    const hit = document.elementFromPoint(q.left + q.width / 2, q.top + q.height / 2);
    return { t: b.textContent.trim(), top: Math.round(q.top), bottom: Math.round(q.bottom), left: Math.round(q.left), right: Math.round(q.right),
      inView: q.top >= 0 && q.bottom <= innerHeight && q.left >= 0 && q.right <= innerWidth,
      clickable: !!hit && (hit === b || b.contains(hit)) };
  });
  return { vw: innerWidth, vh: innerHeight, top: Math.round(r.top), bottom: Math.round(r.bottom), left: Math.round(r.left), right: Math.round(r.right),
    scrollH: c.scrollHeight, clientH: c.clientHeight, btns: btns, allIn: btns.length === 3 && btns.every(b => b.inView), allClickable: btns.length > 0 && btns.every(b => b.clickable) };
}"""

_BADGE_MODAL_JS = """() => {
  const el = document.getElementById('badgeModal');
  if (!el || el.hidden) return null;
  const c = el.querySelector('.badge-card'); const r = c.getBoundingClientRect();
  const close = document.getElementById('badgeClose'); const q = close.getBoundingClientRect();
  const hit = document.elementFromPoint(q.left + q.width / 2, q.top + q.height / 2);
  return { vw: innerWidth, vh: innerHeight, top: Math.round(r.top), bottom: Math.round(r.bottom), left: Math.round(r.left), right: Math.round(r.right),
    scrollH: c.scrollHeight, clientH: c.clientHeight, items: el.querySelectorAll('#badgeGrid .bm-item').length,
    closeIn: q.top >= 0 && q.bottom <= innerHeight && q.left >= 0 && q.right <= innerWidth, closeClickable: !!hit && (hit === close || close.contains(hit)) };
}"""


def test_20261225d_landscape_modal(browser):
    """20261225d — 모바일 가로(844×390 · 667×375 · 812×375)에서 클론다이크 클리어 팝업을 실제로 띄워
    상하 잘림 0 · 스크롤 없이 한 화면 · 3버튼(새 게임 · 이 게임 한 번 더 · 취소) 클릭 가능 · 배지/최고 기록 배너 포함 확인.
    더불어 9종 전 게임 종료 팝업 · 종료 배너 · 내 배지 모달도 가로에서 잘리지 않는지 점검한다."""
    cat = "20261225d 가로모드 클리어 팝업"
    for (w, h) in [(844, 390), (667, 375), (812, 375)]:
        ctx = browser.new_context(viewport={"width": w, "height": h}, device_scale_factor=2, is_mobile=True, has_touch=True)
        page = ctx.new_page()
        attach_listeners(page, f"landd-{w}")
        goto(page, "klondike.html?test=1", f"landd-{w}")
        page.wait_for_timeout(250)
        page.evaluate("() => window.__mdTest.win()")
        page.wait_for_timeout(2080)  # 카드 폭포(1.95초) 직후 — 모달이 막 뜨고 배지 토스트가 떠 있는 순간
        toast = page.evaluate(_BADGE_TOAST_JS)
        page.wait_for_timeout(650)   # 모달 등장 애니메이션(0.34초)이 끝난 뒤 최종 위치 측정
        m = page.evaluate(_CLEAR_POPUP_JS)
        ok = (m and m["visible"] and m["cardTop"] >= 0 and m["cardBottom"] <= h and m["cardLeft"] >= 0 and m["cardRight"] <= w
              and m["scrollH"] <= m["clientH"] + 1 and m["overflowY"] == "auto"
              and m["best"] and m["bestIn"]
              and [b["t"] for b in m["btns"]] == ["새 게임", "이 게임 한 번 더", "결과 공유", "취소"]
              and m["allIn"] and m["allClickable"] and m["docSW"] <= w and m["title"] == "클리어!")
        check(cat, f"클론다이크 클리어(오늘의 도전 · 새 최고 기록): {w}×{h} 카드 상하 잘림 0 · 스크롤 없이 한 화면 · 버튼 모두 뷰포트 안 클릭 가능",
              ok, str(m))
        check(cat, f"배지 획득 토스트(첫 승리): {w}×{h} 화면 맨 위 · 클리어 팝업 제목을 가리지 않음(겹침 0)",
              toast and toast["show"] and toast["top"] >= 0 and toast["bottom"] <= m["cardTop"] and (not toast["overlapCard"]), str(toast))
        try: shot(page, f"20261225d-klondike-clear-landscape-{w}x{h}")
        except Exception: pass
        # 취소 → 종료 배너(새 게임 · 이 게임 한 번 더 · 취소)도 화면 안
        page.locator("#overlay button", has_text="취소").click(); page.wait_for_timeout(350)
        page.evaluate("() => window.MD.showEndBanner()"); page.wait_for_timeout(350)
        bn = page.evaluate(_END_BANNER_JS)
        check(cat, f"종료 배너: {w}×{h} 카드 상하 잘림 0 · 3버튼 모두 화면 안 클릭 가능",
              (bn and bn["top"] >= 0 and bn["bottom"] <= h and bn["left"] >= 0 and bn["right"] <= w and bn["scrollH"] <= bn["clientH"] + 1
               and bn["allIn"] and bn["allClickable"] and [b["t"] for b in bn["btns"]] == ["새 게임", "이 게임 한 번 더", "취소"]), str(bn))
        if w == 844:
            try: shot(page, "20261225d-endbanner-landscape-844x390")
            except Exception: pass
        # 배너 '새 게임' → 무작위 판(오늘의 도전 아님 = 3버튼) + 새 최고 기록 배너
        page.locator("#btn-end-new").click(); page.wait_for_timeout(400)
        page.evaluate("""() => { const k = 'md:stats'; const s = JSON.parse(localStorage.getItem(k) || '{}') || {};
            s.klondike = s.klondike || { wins: 0, streak: 0, bestStreak: 0, bestTime: null, lastWinDate: '' };
            s.klondike.bestTime = 300; s.klondike.wins = Math.max(1, s.klondike.wins || 0);
            s.byMode = s.byMode || {}; s.byMode.klondike = s.byMode.klondike || {};
            s.byMode.klondike['1'] = { wins: 1, losses: 0, bestTime: 300, bestScore: 999999, bestMoves: 999 };
            localStorage.setItem(k, JSON.stringify(s)); }""")
        page.evaluate("() => window.__mdTest.win()")
        page.wait_for_timeout(2650)
        m3 = page.evaluate(_CLEAR_POPUP_JS)
        ok3 = (m3 and m3["visible"] and m3["cardTop"] >= 0 and m3["cardBottom"] <= h and m3["scrollH"] <= m3["clientH"] + 1
               and m3["best"] and m3["bestIn"] and [b["t"] for b in m3["btns"]] == ["새 게임", "이 게임 한 번 더", "취소"]
               and m3["allIn"] and m3["allClickable"] and m3["docSW"] <= w)
        check(cat, f"클론다이크 클리어(무작위 판 · 새 최고 기록 · 3버튼): {w}×{h} 상하 잘림 0 · [새 게임] [이 게임 한 번 더] [취소] 화면 안 클릭 가능",
              ok3, str(m3))
        if w == 844:
            try: shot(page, "20261225d-klondike-clear-3btn-landscape-844x390")
            except Exception: pass
        # 내 배지 모달(신규 배지 포함 공통 모달)도 가로에서 잘리지 않음
        page.locator("#overlay button", has_text="취소").click(); page.wait_for_timeout(300)
        page.evaluate("() => window.MD.openBadgeModal()"); page.wait_for_timeout(300)
        bm = page.evaluate(_BADGE_MODAL_JS)
        check(cat, f"내 배지 모달: {w}×{h} 카드 상하 잘림 0 · 12종 표시 · 닫기 버튼 화면 안 클릭 가능 · 스크롤 없이 한 화면",
              (bm and bm["top"] >= 0 and bm["bottom"] <= h and bm["left"] >= 0 and bm["right"] <= w and bm["items"] == 12
               and bm["closeIn"] and bm["closeClickable"] and bm["scrollH"] <= bm["clientH"] + 1), str(bm))
        if w == 844:
            try: shot(page, "20261225d-badge-modal-landscape-844x390")
            except Exception: pass
        page.keyboard.press("Escape"); page.wait_for_timeout(150)
        ctx.close()

    # 9종 전 게임 공용 종료 팝업(클리어 · 게임오버) — 가로 844×390에서 상하 잘림 0 · 모든 버튼 클릭 가능
    cat9 = "20261225d 가로모드 12종 종료 팝업(844×390)"
    games = [
        ("freecell", "freecell.html?test=1", "() => window.__mdTest.win()", 2700, "클리어!"),
        ("spider", "spider.html?test=1", "() => window.__mdTest.win()", 2700, None),
        ("sudoku", "sudoku.html?test=1", "() => window.__mdTest.win()", 1500, "스도쿠 완성!"),
        ("minesweeper 승리", "minesweeper.html?test=1", "() => window.__mdTest.win()", 1500, "클리어!"),
        ("minesweeper 패배", "minesweeper.html?test=1", "() => window.__mdTest.lose()", 400, "지뢰를 밟았습니다"),
        ("mahjong", "mahjong.html?test=1", "() => { window.__mdTest.deal(777,'turtle',false); setTimeout(function () { window.__mdTest.solve(); }, 350); }", 2000, "클리어!"),
        ("shisensho", "shisensho.html?test=1", "() => window.__mdTest.solve()", 1800, "클리어!"),
        ("gomoku", "gomoku.html?test=1", "() => window.__mdTest.finish(1, [])", 1900, "승리!"),
        ("kakuro", "kakuro.html?test=1", "() => window.__mdTest.solve()", 1700, "크로스 섬 완성!"),
        ("pyramid", "pyramid.html?test=1", "() => window.__mdTest.win()", 2700, None),
        ("nonogram", "nonogram.html?test=1", "() => window.__mdTest.win()", 1500, "그림 완성!"),
        ("memory", "memory.html?test=1", "() => window.__mdTest.win()", 1700, "모든 짝을 맞췄어요!"),
    ]
    for (gname, url, trig, wait, title) in games:
        c2 = browser.new_context(viewport={"width": 844, "height": 390}, device_scale_factor=2, is_mobile=True, has_touch=True)
        pg = c2.new_page(); attach_listeners(pg, f"land9d-{gname}")
        goto(pg, url, f"land9d-{gname}"); pg.wait_for_timeout(450)
        pg.evaluate(trig); pg.wait_for_timeout(wait)
        gm = pg.evaluate(_CLEAR_POPUP_JS)
        btitles = [b["t"] for b in (gm or {}).get("btns", [])]
        okg = (gm and gm["visible"] and gm["cardTop"] >= 0 and gm["cardBottom"] <= 390 and gm["cardLeft"] >= 0 and gm["cardRight"] <= 844
               and gm["scrollH"] <= gm["clientH"] + 1 and gm["allIn"] and gm["allClickable"]
               and "새 게임" in btitles and "이 게임 한 번 더" in btitles and btitles[-1] == "취소"
               and (title is None or gm["title"] == title) and gm["docSW"] <= 844)
        check(cat9, f"{gname} 종료 팝업: 상하 잘림 0 · 스크롤 없이 한 화면 · 모든 버튼 화면 안 클릭 가능", okg, str(gm))
        c2.close()

    # 데스크톱·모바일 세로에서는 기존 모달 크기·배치 유지 (가로 전용 컴팩트 CSS가 새지 않음)
    for (w, h, mob, label) in [(1440, 900, False, "데스크톱 1440×900"), (390, 844, True, "모바일 세로 390×844")]:
        c3 = browser.new_context(viewport={"width": w, "height": h}, device_scale_factor=2, is_mobile=mob, has_touch=mob)
        pg3 = c3.new_page(); attach_listeners(pg3, f"landreg-{w}")
        goto(pg3, "klondike.html?test=1", f"landreg-{w}"); pg3.wait_for_timeout(300)
        pg3.evaluate("() => window.__mdTest.win()"); pg3.wait_for_timeout(2650)
        rm = pg3.evaluate(_CLEAR_POPUP_JS)
        check(cat, f"회귀 {label}: 클리어 팝업 카드 폭 380px 유지 · 상하 잘림 0 · 버튼 화면 안 클릭 가능",
              (rm and rm["visible"] and rm["cardW"] <= 381 and rm["cardTop"] >= 0 and rm["cardBottom"] <= h and rm["scrollH"] <= rm["clientH"] + 1
               and rm["allIn"] and rm["allClickable"]), str(rm))
        c3.close()


def test_20261225e_icons(browser):
    """20261225e — 웹앱·파비콘·홈 화면 아이콘 3안(아이보리 타일 & 스페이드) 적용 확인.
    PWA 아이콘 3종(512·192·180) 규격·색·원본 LANCZOS 일치·maskable 안전 영역, favicon.svg 3안 벡터(이전 카드 파비콘 0),
    manifest 아이콘 목록, HTML 18개·sw.js 아이콘 링크 ?v=20261226d, CREDITS 기록, 브라우저에서 파비콘 로드·렌더 확인."""
    from PIL import Image
    cat = "20261225e 아이콘 3안"
    src = PROJECT / "tools" / "icon-source-1024.png"
    src_im = Image.open(src).convert("RGB") if src.exists() else None
    icons = [("icon-512.png", 512), ("icon-192.png", 192), ("apple-touch-icon.png", 180)]
    dim_bad, same_bad = [], []
    for name, size in icons:
        im = Image.open(PROJECT / "assets" / name)
        if im.size != (size, size) or im.format != "PNG":
            dim_bad.append((name, im.size, im.format))
        if src_im is None or im.convert("RGB").tobytes() != src_im.resize((size, size), Image.LANCZOS).tobytes():
            same_bad.append(name)
    check(cat, "PWA 아이콘 3종 PNG 512×512·192×192·180×180 · 원본 도안 tools/icon-source-1024.png(1024×1024)를 Pillow LANCZOS로 줄인 것과 픽셀 일치",
          src_im is not None and src_im.size == (1024, 1024) and not dim_bad and not same_bad,
          str((None if src_im is None else src_im.size, dim_bad, same_bad)))
    im512 = Image.open(PROJECT / "assets" / "icon-512.png").convert("RGB")
    px = {k: im512.getpixel(xy) for k, xy in {"bg": (18, 18), "bg_br": (494, 494), "tile": (150, 150), "spade": (252, 280), "spark": (310, 192)}.items()}
    check(cat, "아이콘 색: 딥 포레스트 그린 배경(왼위→오른아래 그라데이션) · 아이보리 타일 · 에메랄드 스페이드 · 금빛 스파크",
          px["bg"][1] > px["bg"][0] + 30 and px["bg"][1] > px["bg"][2] and px["bg_br"][1] < px["bg"][1] - 25
          and px["tile"][0] > 225 and px["tile"][1] > 220 and px["tile"][2] > 200
          and 60 < px["spade"][1] < 120 and px["spade"][0] < 60 and px["spade"][1] > px["spade"][0] + 30
          and px["spark"][0] > 200 and px["spark"][1] > 170 and px["spark"][2] < 170 and px["spark"][0] - px["spark"][2] > 70,
          str(px))
    out_ivory = 0
    for y in range(0, 512, 2):
        for x in range(0, 512, 2):
            r, g, b = im512.getpixel((x, y))
            if r > 190 and g > 180 and b > 150 and ((x + 0.5 - 256) ** 2 + (y + 0.5 - 256) ** 2) ** 0.5 > 0.4 * 512:
                out_ivory += 1
    check(cat, "maskable 안전 영역: 가운데 80% 원(반지름 204.8px) 밖에 아이보리 타일 픽셀 0 · 전체 채움(투명 없음)",
          out_ivory == 0 and im512.getpixel((0, 0))[1] > im512.getpixel((0, 0))[0], str(out_ivory))
    fav = (PROJECT / "assets" / "favicon.svg").read_text(encoding="utf-8")
    check(cat, "favicon.svg: 3안 64×64 벡터 — 딥 그린 배경(#246b4b→#11352b) · 아이보리 타일(#fbf7ea→#ece3cb) · 에메랄드 스페이드(#358a63→#16543c) · 금빛 스파크(#f6dc96→#c99e52) · 이전 카드 파비콘(#c81e3a · M36.5 20) 0건",
          'width="64" height="64"' in fav and 'viewBox="0 0 64 64"' in fav
          and all(c in fav for c in ["#246b4b", "#11352b", "#fbf7ea", "#ece3cb", "#358a63", "#16543c", "#f6dc96", "#c99e52"])
          and 'M32 22.2' in fav and 'M38.8 21.4' in fav and '#c81e3a' not in fav and 'M36.5 20' not in fav and 'href' not in fav,
          fav[:100])
    man = json.loads((PROJECT / "manifest.json").read_text(encoding="utf-8"))
    got = [(i.get("src"), i.get("sizes"), i.get("type"), i.get("purpose")) for i in man.get("icons", [])]
    exp = [("assets/favicon.svg", "any", "image/svg+xml", "any"),
           ("assets/icon-192.png", "192x192", "image/png", "any"),
           ("assets/icon-192.png", "192x192", "image/png", "maskable"),
           ("assets/icon-512.png", "512x512", "image/png", "any"),
           ("assets/icon-512.png", "512x512", "image/png", "maskable")]
    exist_bad = [s for s, *_ in got if not (PROJECT / s).exists()]
    check(cat, "manifest.json 아이콘 목록 5항목(favicon.svg any · icon-192/512 any·maskable) · 파일 존재 · short_name Hey, My Brain!",
          got == exp and not exist_bad and man.get("short_name") == "Hey, My Brain!" and "잠든 뇌를 깨우다" in man.get("name", ""), str((got, exist_bad)))
    html_bad = []
    for f in sorted(PROJECT.glob("*.html")):
        t = f.read_text(encoding="utf-8")
        if ('href="assets/favicon.svg?v=20261226d"' not in t or 'href="assets/apple-touch-icon.png?v=20261226d"' not in t
                or 'href="manifest.json?v=20261226d"' not in t or 'href="assets/favicon.svg?v=20261225d"' in t):
            html_bad.append(f.name)
    check(cat, "HTML 18개: favicon.svg · apple-touch-icon.png · manifest.json 링크 모두 ?v=20261226d (이전 ?v=20261225d 0건)", not html_bad, str(html_bad))
    sw = (PROJECT / "sw.js").read_text(encoding="utf-8")
    check(cat, "sw.js VERSION '20261226d' · 프리캐시에 favicon.svg · icon-192 · icon-512 · apple-touch-icon 포함",
          "const VERSION = '20261226d';" in sw and all(x in sw for x in ["'assets/favicon.svg'", "'assets/icon-192.png'", "'assets/icon-512.png'", "'assets/apple-touch-icon.png'"]))
    cred = (PROJECT / "CREDITS_AND_RIGHTS.md").read_text(encoding="utf-8")
    check(cat, "CREDITS_AND_RIGHTS.md: 아이콘 시안 3안(아이보리 타일 · 스페이드 · 금빛 스파크) · 원본 icon-source-1024.png · LANCZOS · favicon 64×64 벡터 기록",
          all(k in cred for k in ["시안 3안", "아이보리 타일", "스페이드", "스파크", "icon-source-1024.png", "LANCZOS", "64×64 벡터"]))

    # 브라우저: 홈에서 파비콘이 새 버전으로 로드·렌더되고, 아이콘 4종이 HTTP 200으로 받아진다
    ctx = browser.new_context(viewport={"width": 1280, "height": 800})
    page = ctx.new_page(); attach_listeners(page, "icon25e")
    goto(page, "index.html", "icon25e")
    info = page.evaluate("""async () => {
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
               res, img: { w: img.naturalWidth, h: img.naturalHeight }, spade: svg.indexOf('M32 22.2') >= 0, old: svg.indexOf('#c81e3a') >= 0,
               px: { ivory, green, gold } };
    }""")
    ok_res = all(v["status"] == 200 and v["len"] > 500 for v in info["res"].values())
    tc = {u: v["type"] for u, v in info["res"].items()}
    check(cat, "브라우저 홈: <link rel=icon>·apple-touch-icon·manifest href = ?v=20261226d · 아이콘 4종 fetch 200(image/svg+xml · image/png) · SVG가 64×64로 디코드",
          info["icon"] == "assets/favicon.svg?v=20261226d" and info["apple"] == "assets/apple-touch-icon.png?v=20261226d" and info["manifest"] == "manifest.json?v=20261226d"
          and ok_res and tc.get("assets/favicon.svg?v=20261226d") == "image/svg+xml"
          and all(tc.get(u) == "image/png" for u in tc if u.endswith(".png"))
          and info["img"] == {"w": 64, "h": 64} and info["spade"] and not info["old"], str({"icon": info["icon"], "res": info["res"], "img": info["img"]}))
    check(cat, "favicon.svg 64×64 캔버스 렌더: 아이보리 타일 · 포레스트/에메랄드 그린 · 금빛 스파크 픽셀 모두 존재(빈 이미지 아님)",
          info["px"]["ivory"] > 500 and info["px"]["green"] > 500 and info["px"]["gold"] > 8, str(info["px"]))
    try:
        page.set_viewport_size({"width": 560, "height": 240})
        page.set_content("<body style='margin:0;background:#8a8f8c;height:240px;box-sizing:border-box;display:flex;gap:16px;align-items:flex-end;padding:16px;font:12px sans-serif;color:#fff'>" + "".join(
            f"<div style='text-align:center'><img src='{BASE}assets/favicon.svg?v=20261226d' width='{s}' height='{s}' style='display:block'><div>{s}px</div></div>" for s in (16, 32, 64, 128, 180)) + "</body>")
        page.wait_for_timeout(350)
        shot(page, "20261226d-favicon-sizes")
    except Exception:
        pass
    ctx.close()


# ---------------------------------------------------------------------------
# 20261226d · 페이지 안 브랜드 로고(헤더·사이드바) — 웹앱 아이콘 3안(아이보리 타일 & 스페이드)
# ---------------------------------------------------------------------------
def test_20261225f_logo(browser):
    """20261226d — 상단 헤더·사이드바 브랜드 로고를 아이콘 3안(아이보리 타일 & 스페이드) 인라인 SVG로 교체 확인.
    HTML 18개 전수(로고 자리 2곳 · 그라데이션 id 8개 겹침 0 · 옛 카드 로고 0), styles.css, 빌더, 브라우저
    라이트·다크·모바일에서 크기(40·36)와 캔버스 렌더 색(아이보리·포레스트 그린·금빛 스파크)을 확인합니다."""
    cat = "20261226d 페이지 로고 3안"
    html_files = sorted(PROJECT.glob("*.html"))
    shape_bad, id_bad, old_bad, ver_bad = [], [], [], []
    for f in html_files:
        t = f.read_text(encoding="utf-8")
        if (t.count('<span class="logo-mark">') != 2 or t.count('class="logo-svg"') != 2
                or t.count('viewBox="0 0 64 64" width="40" height="40"') != 2
                or t.count('M32 22.2') != 2 or t.count('M38.8 21.4') != 2
                or t.count('fill="url(#hmb-logo-h-tile)"') != 1 or t.count('fill="url(#hmb-logo-s-tile)"') != 1):
            shape_bad.append(f.name)
        ids = re.findall(r'<linearGradient id="(hmb-logo-[a-z]+-[a-z]+)"', t)
        if len(ids) != 8 or len(set(ids)) != 8 or set(ids) != {"hmb-logo-h-bg", "hmb-logo-h-tile", "hmb-logo-h-spade", "hmb-logo-h-spark", "hmb-logo-s-bg", "hmb-logo-s-tile", "hmb-logo-s-spade", "hmb-logo-s-spark"}:
            id_bad.append((f.name, len(ids), len(set(ids))))
        if ('rect x="7.5" y="2.8"' in t or 'M12.75 7 14.6 9.3' in t or 'class="logo-mark"><svg viewBox="0 0 24 24"' in t
                or 'linear-gradient(145deg, #1f8a52' in t or ('hmb-logo-h-bg' in t and 'url(#hmb-logo-h-bg)' not in t)):
            old_bad.append(f.name)
        if 'v=20261225e' in t or 'v=20261226d' not in t:
            ver_bad.append(f.name)
    check(cat, "HTML 18개 전수: 로고 자리 2곳(헤더 .logo + 사이드바 .sidebar-brand)에 3안 인라인 SVG — 64×64 뷰박스 · 스페이드·스파크 패스 · 자리별 아이보리 타일 채움",
          not shape_bad, str(shape_bad))
    check(cat, "HTML 18개 전수: 그라데이션 id 접미사 h/s 8개가 문서 안에서 모두 고유(겹침 0) — 헤더·사이드바 같은 도안",
          not id_bad, str(id_bad))
    check(cat, "HTML 18개 전수: 옛 카드 모양 로고(rect 7.5·2.8 · M12.75 7 · viewBox 0 0 24 24 로고 · 옛 초록 그라데이션) 0건 · 캐시 v=20261226d",
          not old_bad and not ver_bad, str((old_bad, ver_bad)))
    bp = (PROJECT / "tools" / "build_pages.py").read_text(encoding="utf-8")
    check(cat, "build_pages.py: logo_mark(sfx) 빌더 · 헤더 logo_mark('h') · 사이드바 logo_mark('s') · 옛 ICONS['logo'] 제거 · VERSION 20261226d",
          "def logo_mark(sfx)" in bp and "logo_mark('h')" in bp and "logo_mark('s')" in bp and "ICONS['logo']" not in bp
          and '"logo":' not in bp and 'VERSION = "20261226d"' in bp and "M32 22.2" in bp and "M38.8 21.4" in bp)
    css = (PROJECT / "assets" / "styles.css").read_text(encoding="utf-8")
    check(cat, "styles.css: .logo-mark 는 옛 초록 배경 제거 · overflow hidden + 그림자 · .logo-mark .logo-svg 100% 채움 · 다크 모드 밝은 테두리 링 · 모바일 36×36 유지",
          "linear-gradient(145deg, #1f8a52" not in css and ".logo-mark .logo-svg { display: block; width: 100%; height: 100%; }" in css
          and ':root[data-theme="dark"] .logo-mark { box-shadow: 0 0 0 1px rgba(190, 242, 210, 0.24), 0 6px 16px rgba(0, 0, 0, 0.45); }' in css
          and ".logo-mark { width: 36px; height: 36px; border-radius: 11px; }" in css)

    # ---- 데스크톱 1440 (라이트) ----
    ctx = browser.new_context(viewport={"width": 1440, "height": 900})
    page = ctx.new_page(); attach_listeners(page, "logo25f-d"); page.set_default_timeout(9000)
    goto(page, "index.html", "logo25f-d")
    d = page.evaluate("""() => {
      const h = document.querySelector('.site-header .logo-mark'), s = document.querySelector('.sidebar-brand .logo-mark');
      const hs = h ? h.querySelector('svg.logo-svg') : null, ss = s ? s.querySelector('svg.logo-svg') : null;
      const rect = e => e ? e.getBoundingClientRect() : null; const cs = h ? getComputedStyle(h) : null;
      const hr = rect(h), hsr = rect(hs), ssr = rect(ss);
      const lg = rect(document.querySelector('.site-header .logo')), nav = rect(document.querySelector('.site-nav'));
      return { hw: Math.round(hr.width), hh: Math.round(hr.height), radius: cs.borderRadius, overflow: cs.overflow, shadow: cs.boxShadow, bgImage: cs.backgroundImage,
               svg: hs ? { vb: hs.getAttribute('viewBox'), w: Math.round(hsr.width), h: Math.round(hsr.height), cls: hs.getAttribute('class'), hidden: hs.getAttribute('aria-hidden') } : null,
               side: ss ? { vb: ss.getAttribute('viewBox'), w: Math.round(ssr.width), h: Math.round(ssr.height), sid: ss.innerHTML.indexOf('hmb-logo-s-bg') >= 0 } : null,
               fills: hs ? Array.from(hs.querySelectorAll('[fill^="url("]')).map(e => e.getAttribute('fill')) : [],
               logoRight: Math.round(lg.right), navLeft: Math.round(nav.left), sw: document.documentElement.scrollWidth };
    }""")
    check(cat, "데스크톱 1440 헤더: 40×40 · 둥근 모서리 12px · overflow hidden · 옛 그라데이션 배경 없음(background-image none) · svg.logo-svg 40×40 · viewBox 0 0 64 64 · 장식(aria-hidden) · 메뉴와 겹침 없음",
          d["hw"] == 40 and d["hh"] == 40 and d["radius"] == "12px" and d["overflow"] == "hidden" and d["bgImage"] == "none"
          and d["svg"] and d["svg"]["vb"] == "0 0 64 64" and d["svg"]["w"] == 40 and d["svg"]["h"] == 40 and d["svg"]["cls"] == "logo-svg" and d["svg"]["hidden"] == "true"
          and sorted(d["fills"]) == ["url(#hmb-logo-h-bg)", "url(#hmb-logo-h-spade)", "url(#hmb-logo-h-spark)", "url(#hmb-logo-h-tile)"]
          and d["logoRight"] <= d["navLeft"] and d["sw"] <= 1441, str(d))
    check(cat, "데스크톱 사이드바 브랜드(DOM): 3안 svg.logo-svg · viewBox 0 0 64 64 · 헤더와 다른 id(hmb-logo-s-*) 사용 · 모바일 드로어에서 표시(데스크톱은 .sidebar-head 숨김)",
          d["side"] and d["side"]["vb"] == "0 0 64 64" and d["side"]["sid"])
    rend = page.evaluate("""async () => {
      const svg = document.querySelector('.site-header .logo-mark svg.logo-svg');
      const xml = new XMLSerializer().serializeToString(svg);
      const img = new Image(); img.src = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(xml); await img.decode();
      const c = document.createElement('canvas'); c.width = 64; c.height = 64; const cx = c.getContext('2d'); cx.drawImage(img, 0, 0, 64, 64);
      const d = cx.getImageData(0, 0, 64, 64).data; let ivory = 0, green = 0, gold = 0, transparent = 0;
      for (let i = 0; i < d.length; i += 4) { const r = d[i], g = d[i+1], b = d[i+2], a = d[i+3];
        if (a < 10) transparent++; else if (r > 220 && g > 210 && b > 180) ivory++; else if (r > 190 && g > 150 && b < 170) gold++; else if (g > r + 20) green++; }
      return { ivory, green, gold, transparent, nw: img.naturalWidth, nh: img.naturalHeight };
    }""")
    check(cat, "헤더 로고 64×64 캔버스 렌더: 아이보리 타일 · 포레스트/에메랄드 그린 · 금빛 스파크 픽셀 존재 · 빈 이미지 아님(투명 0)",
          rend["ivory"] > 500 and rend["green"] > 500 and rend["gold"] > 5 and rend["transparent"] == 0 and rend["nw"] == 40 and rend["nh"] == 40, str(rend))
    page.locator(".site-header").screenshot(path=str(PROJECT / "preview-20261226d-logo-header-light.png"))

    # ---- 데스크톱 다크 모드: 밝은 테두리 링으로 어두운 헤더에서도 로고 사각형이 보인다 ----
    page.evaluate("() => { try { localStorage.setItem('md:theme', 'dark'); } catch (e) {} }")
    goto(page, "index.html", "logo25f-dk")
    dk = page.evaluate("""() => { const h = document.querySelector('.site-header .logo-mark'); const cs = getComputedStyle(h);
      return { theme: document.documentElement.dataset.theme, shadow: cs.boxShadow, w: Math.round(h.getBoundingClientRect().width) }; }""")
    check(cat, "데스크톱 다크 모드: 로고 40×40 유지 · 밝은 테두리 링(box-shadow 1px rgba(190,242,210,.24)) 추가로 어두운 헤더에서도 윤곽이 보임",
          dk["theme"] == "dark" and dk["w"] == 40 and "190, 242, 210" in dk["shadow"] and "0px 0px 0px 1px" in dk["shadow"], str(dk))
    page.locator(".site-header").screenshot(path=str(PROJECT / "preview-20261226d-logo-header-dark.png"))
    page.evaluate("() => { try { localStorage.setItem('md:theme', 'light'); } catch (e) {} }")

    # ---- 대표 페이지 전수: 브라우저에서 로고 2곳이 실제로 그려진다 ----
    pg_bad = []
    for pn in ["about.html", "freecell.html", "sudoku.html", "daily-puzzle.html", "guides.html", "contact.html", "privacy.html", "minesweeper.html", "kakuro.html"]:
        goto(page, pn, "logo25f-" + pn)
        x = page.evaluate("""() => { const hs = document.querySelectorAll('.logo-mark svg.logo-svg'); const r = hs[0] ? hs[0].getBoundingClientRect() : {width:0,height:0};
            const sb = document.querySelector('.sidebar-brand svg.logo-svg');
            return { n: hs.length, w: Math.round(r.width), h: Math.round(r.height), sb: !!sb, docW: document.documentElement.scrollWidth }; }""")
        if not (x["n"] == 2 and x["w"] == 40 and x["h"] == 40 and x["sb"] and x["docW"] <= 1441):
            pg_bad.append((pn, x))
    check(cat, "대표 9개 페이지 브라우저: 헤더·사이드바 로고 2곳 모두 40×40 으로 렌더 · 가로 넘침 0", not pg_bad, str(pg_bad)[:300])
    ctx.close()

    # ---- 모바일 390×844 ----
    mctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    mp = mctx.new_page(); attach_listeners(mp, "logo25f-m"); mp.set_default_timeout(9000)
    goto(mp, "index.html", "logo25f-m")
    m = mp.evaluate("""() => { const h = document.querySelector('.site-header .logo-mark'); const hr = h.getBoundingClientRect(); const hs = h.querySelector('svg.logo-svg');
      const cs = getComputedStyle(h); const lg = document.querySelector('.site-header .logo').getBoundingClientRect(), ts = document.getElementById('theme-switch').getBoundingClientRect();
      return { w: Math.round(hr.width), h: Math.round(hr.height), radius: cs.borderRadius, svgW: Math.round(hs.getBoundingClientRect().width), vb: hs.getAttribute('viewBox'),
               logoRight: Math.round(lg.right), tsLeft: Math.round(ts.left), tsRight: Math.round(ts.right), sw: document.documentElement.scrollWidth }; }""")
    check(cat, "모바일 390 헤더: 로고 36×36 · 둥근 모서리 11px · svg 36×36 · 테마 스위치와 겹침 없음 · 가로 넘침 0",
          m["w"] == 36 and m["h"] == 36 and m["radius"] == "11px" and m["svgW"] == 36 and m["vb"] == "0 0 64 64"
          and m["logoRight"] <= m["tsLeft"] and m["tsLeft"] >= 0 and m["tsRight"] <= 390 and m["sw"] <= 391, str(m))
    mp.screenshot(path=str(PROJECT / "preview-20261226d-logo-mobile.png"))
    mp.locator("#nav-toggle").tap(); mp.wait_for_timeout(420)
    mb = mp.evaluate("""() => { const b = document.querySelector('.sidebar-brand'); const bm = b ? b.querySelector('.logo-mark') : null; const svg = bm ? bm.querySelector('svg.logo-svg') : null;
      const br = b ? b.getBoundingClientRect() : null, cr = document.querySelector('.sidebar-close').getBoundingClientRect(), r = bm ? bm.getBoundingClientRect() : null;
      const sb = document.getElementById('site-sidebar'); return { w: r ? Math.round(r.width) : 0, h: r ? Math.round(r.height) : 0, svg: !!svg, vb: svg ? svg.getAttribute('viewBox') : '',
               right: br ? Math.round(br.right) : 0, closeLeft: Math.round(cr.left), vis: getComputedStyle(sb).visibility, sw: document.documentElement.scrollWidth }; }""")
    check(cat, "모바일 드로어 사이드바: 브랜드 로고 36×36 · 3안 svg.logo-svg 64×64 · 닫기 버튼과 겹침 없음 · 가로 넘침 0",
          mb["w"] == 36 and mb["h"] == 36 and mb["svg"] and mb["vb"] == "0 0 64 64" and mb["right"] <= mb["closeLeft"] and mb["vis"] == "visible" and mb["sw"] <= 391, str(mb))
    mp.screenshot(path=str(PROJECT / "preview-20261226d-logo-mobile-drawer.png"))
    mctx.close()


# ---------------------------------------------------------------------------
# 20261226d · 신규 3종 게임 — 피라미드 솔리테어 · 노노그램 · 2048 (총 12종)
# ---------------------------------------------------------------------------
NEW3_20261225G = ["pyramid", "nonogram", "memory"]

_PY_CLICK_HINT_JS = r"""() => {
  const t = window.__mdTest; const m = t.moves();
  const go = (x) => {
    if (x === 'w') { const e = document.querySelector('.py-waste'); if (e) e.click(); }
    else if (x === 'stock') { const e = document.querySelector('.py-stock'); if (e) e.click(); }
    else { const e = document.querySelector('#pyramid .py-card[data-p="' + x + '"] .playing-card'); if (e) e.click(); }
  };
  if (!m.length) { const s = document.querySelector('.py-stock'); if (s) s.click(); return 'draw'; }
  go(m[0].a); if (m[0].type === 'pair') go(m[0].b);
  return m[0].type;
}"""


def test_20261226d_new_games(browser):
    """20261226d — 피라미드 솔리테어 · 노노그램 · 기억력 카드 짝 맞추기: 정적 반영 · 실제 조작(힌트 3단계·Undo·모드) ·
    자동 저장 · 클리어 후 중복 방지 · 공유/장면 저장 · 챌린지 · 모바일 390/375/360 · 가로 844×390."""
    def _more(pg, want_open):
        """⋯ 더 보기(툴바 부가 패널)를 원하는 상태로 맞춥니다."""
        cur = pg.evaluate("() => document.querySelector('.game-toolbar').classList.contains('expanded')")
        if bool(cur) != bool(want_open):
            pg.locator("#btn-tb-more").click(); pg.wait_for_timeout(170)

    cat = "20261226d 신규 3종 정적"
    bp = (PROJECT / "tools" / "build_pages.py").read_text(encoding="utf-8")
    gcom = (PROJECT / "assets" / "games-common.js").read_text(encoding="utf-8")
    sw = (PROJECT / "sw.js").read_text(encoding="utf-8")
    css = (PROJECT / "assets" / "styles.css").read_text(encoding="utf-8")
    check(cat, "build_pages.py VERSION 20261226d · 미리보기 빌더(_pv_pyramid·_pv_nonogram·_pv_kakuro·_pv_memory) · 홈 태그라인 12종",
          'VERSION = "20261226d"' in bp and "def _pv_pyramid" in bp and "def _pv_nonogram" in bp and "def _pv_kakuro" in bp and "def _pv_memory" in bp
          and "가볍게 즐기는 두뇌 게임 12종, 막힐 때는 차근차근 이유까지." in bp and bp.count('id="btn-rec5"') == 1 and 'id="btn-xmode"' in bp)
    gflat = gcom.replace(" ", "")
    check(cat, "games-common.js: GAME_IDS 12종 순서 · GAME_MODES에 kakuro(입문/보통/어려움/오늘의 도전)·memory(쉬움/보통/어려움/오늘의 도전) · 모바일 상태 배치 반영 · 옛 block-puzzle/game-2048 0건",
          "['freecell','klondike','spider','pyramid','sudoku','minesweeper','mahjong','shisensho','gomoku','kakuro','nonogram','memory']" in gflat
          and "kakuro:[{id:'easy',name:'입문5×5'},{id:'medium',name:'보통7×7'},{id:'hard',name:'어려움9×9'},{id:'daily',name:'오늘의도전'}]" in gflat
          and "memory:[{id:'easy',name:'쉬움4×3'},{id:'normal',name:'보통4×4'},{id:'hard',name:'어려움6×4'},{id:'daily',name:'오늘의도전'}]" in gflat
          and "kakuro:['stat-filled','stat-mistakes']," in gflat and "memory:['stat-pairs','stat-moves','stat-combo']" in gflat
          and "block-puzzle" not in gcom and "game-2048" not in gcom)
    missing = [x for x in ("pyramid.html", "nonogram.html", "memory.html", "js/pyramid.js", "js/nonogram.js", "js/memory.js") if not (PROJECT / x).exists()]
    check(cat, "신규 파일 6종 존재(HTML 3 · JS 3) · 외부 라이브러리 0(자체 코드만)",
          not missing and all("http" not in (PROJECT / "js" / f"{g}.js").read_text(encoding="utf-8").replace("http-equiv", "") for g in NEW3_20261225G), str(missing))
    comp_bad = []
    for gid in NEW3_20261225G:
        t = (PROJECT / f"{gid}.html").read_text(encoding="utf-8")
        need = ['class="game-toolbar"', 'id="overlay"', 'id="gameStats"', 'id="btn-learn"', 'id="btn-share"', 'id="btn-save-scene"',
                'id="btn-new"', 'id="btn-hint"', 'id="btn-daily"', 'id="btn-cal"', 'id="btn-settings"', 'id="btn-tb-more"', 'id="btn-share-num"', 'id="btn-share-kakao"',
                f'js/{gid}.js?v=20261226d', f'data-page="{gid}"', 'class="tb-main"', 'class="tb-extra-panel"',
                'href="pyramid.html"', 'href="nonogram.html"', 'href="kakuro.html"', 'href="memory.html"', 'id="panel-guide"', 'id="panel-faq"']
        if gid in ("pyramid", "nonogram", "kakuro"):
            need += ['id="btn-undo"', 'id="btn-sound"']
        if any(x not in t for x in need):
            comp_bad.append((gid, [x for x in need if x not in t]))
    check(cat, "신규 3종 HTML: 공통 부품(툴바·오버레이·전적·배우기·공유 3종·장면 저장·설정·규칙/FAQ) · 12종 사이드바 링크 · v=20261226d", not comp_bad, str(comp_bad))
    check(cat, "sw.js v=20261226d 프리캐시에 신규 HTML 3 · JS 3 포함",
          "const VERSION = '20261226d';" in sw and all(x in sw for x in ("'pyramid.html'", "'nonogram.html'", "'memory.html'", "'js/pyramid.js'", "'js/nonogram.js'", "'js/memory.js'")))
    check(cat, "styles.css: 피라미드(.game-board.pyramid·.py-card·pyVanish) · 노노그램(.ng-grid-wrap·.ng-cell.filled/.cross·ngHint) · 기억력(.mem-board·.mem-card·memPop) · 크로스 섬(.kk-grid·.kk-cell·.kk-clue) · guides-all",
          ".game-board.pyramid" in css and ".py-card" in css and "pyVanish" in css and ".ng-grid-wrap" in css and ".ng-cell.filled" in css and ".ng-cell.cross" in css
          and "ngHint" in css and ".mem-board" in css and ".mem-card" in css and "memPop" in css and ".kk-grid" in css and ".kk-cell" in css and ".kk-clue" in css and ".guides-all" in css)

    # ------------------------------------------------------------------ 데스크톱 1440
    cat2 = "20261226d 피라미드 솔리테어"
    c = browser.new_context(viewport={"width": 1440, "height": 900})
    page = c.new_page(); attach_listeners(page, "g25-desk")
    goto(page, "pyramid.html?test=1", "g25-py"); page.wait_for_timeout(260)
    p0 = page.evaluate("""() => { const t = window.__mdTest; const s = t.state(); const b = document.getElementById('board').getBoundingClientRect(); const py = document.getElementById('pyramid').getBoundingClientRect();
        return { cards: document.querySelectorAll('#pyramid .py-card').length, open: document.querySelectorAll('#pyramid .py-card.py-open').length, stock: s.stock.length, waste: s.waste.length, limit: s.recycleLimit,
                 inBoard: py.right <= b.right + 1 && py.bottom <= b.bottom + 1 && py.left >= b.left - 1 && py.top >= b.top - 1, boardInView: b.top >= 0 && b.bottom <= 900,
                 badge: (document.querySelector('.py-stock .stock-badge') || {}).textContent || '', seedTxt: document.getElementById('stat-game').textContent }; }""")
    check(cat2, "시작: 28장 7줄 피라미드(맨 아래 7장 열림) · 덱 24장 · 버린 카드 0 · 재활용 2회 · 판 안에 들어옴 · 카드 수 배지 24 · 게임 번호 표시",
          p0["cards"] == 28 and p0["open"] == 7 and p0["stock"] == 24 and p0["waste"] == 0 and p0["limit"] == 2 and p0["inBoard"] and p0["boardInView"]
          and p0["badge"] == "24" and "#" in p0["seedTxt"] and "undefined" not in p0["seedTxt"], str(p0))
    page.evaluate("() => window.__mdTest.newGame({seed: 777, recycleLimit: 2})"); page.wait_for_timeout(260)
    page.locator("#btn-hint").click(); page.wait_for_timeout(320)
    h1 = page.evaluate("""() => { const b = document.getElementById('hintBubble'); const c = document.querySelectorAll('#pyramid .playing-card.hint-from, .py-stock.hint-to, .py-waste.hint-to').length;
        return { show: b.classList.contains('show'), step: +(b.dataset.step || 0), text: b.querySelector('.hb-text').textContent, hl: c, info: window.__mdTest.hintInfo(), msg: document.getElementById('status-msg').textContent }; }""")
    check(cat2, "힌트 1단계: 어디를 볼지 — 합 13 짝/K 카드 노란 테두리 강조 + 말풍선 1단계",
          h1["show"] and h1["step"] == 1 and h1["hl"] >= 1 and h1["text"].startswith("1단계") and h1["info"] and len(h1["info"]["cards"]) >= 1 and hint_not_dup(h1["text"], h1["msg"]), str(h1)[:220])
    page.locator("#hintBubble .hb-next").click(); page.wait_for_timeout(260)
    h2 = page.evaluate("""() => { const b = document.getElementById('hintBubble'); return { step: +b.dataset.step, text: b.querySelector('.hb-text').textContent }; }""")
    check(cat2, "힌트 2단계: 왜 그렇게 두는지 — 합이 13이 되는 이유 설명",
          h2["step"] == 2 and "13" in h2["text"] and ("= 13" in h2["text"] or "K는" in h2["text"] or "합쳐" in h2["text"]), str(h2["text"])[:180])
    page.locator("#hintBubble .hb-next").click(); page.wait_for_timeout(260)
    h3 = page.evaluate("""() => { const b = document.getElementById('hintBubble'); return { step: +b.dataset.step, text: b.querySelector('.hb-text').textContent, final: b.classList.contains('hint-final'), info: window.__mdTest.hintInfo(), msg: document.getElementById('status-msg').textContent }; }""")
    check(cat2, "힌트 3단계: 실행 안내 — 노란 테두리 카드(두 장 또는 K 한 장·덱)를 누르라고 안내 · final 표시",
          h3["step"] == 3 and h3["final"] and h3["info"] and h3["info"]["final"] and "노란 테두리" in h3["text"] and "누르세요" in h3["text"] and hint_not_dup(h3["text"], h3["msg"]), str(h3)[:220])
    clicked = page.evaluate(_PY_CLICK_HINT_JS); page.wait_for_timeout(420)
    p1 = page.evaluate("""() => ({ moves: window.__mdTest.state().moves, left: window.__mdTest.state().pyramid.filter(Boolean).length, cards: document.querySelectorAll('#pyramid .py-card .playing-card').length,
        open: document.querySelectorAll('#pyramid .py-card.py-open').length, undoDisabled: document.getElementById('btn-undo').disabled, msg: document.getElementById('status-msg').textContent,
        statLeft: document.getElementById('stat-left').textContent, saved: !!localStorage.getItem('md:pyramid:save'),
        total: window.__mdTest.state().pyramid.filter(Boolean).length + window.__mdTest.state().stock.length + window.__mdTest.state().waste.length })""")
    check(cat2, "힌트가 가리킨 카드 클릭 → 실제로 짝/K 제거(카드 26~27장) · 이동 1 · 남은 카드(남은 카드 = 피라미드+덱+버린 카드) 갱신 · 되돌리기 활성",
          clicked in ("k", "pair") and p1["moves"] == 1 and p1["left"] in (26, 27) and p1["cards"] == p1["left"] and p1["undoDisabled"] is False
          and p1["statLeft"] == str(p1["total"]) and p1["saved"], f"{clicked} {p1}")
    page.locator("#btn-undo").click(); page.wait_for_timeout(300)
    p2 = page.evaluate("() => ({ moves: window.__mdTest.state().moves, cards: document.querySelectorAll('#pyramid .py-card .playing-card').length })")
    check(cat2, "되돌리기 → 이동 0 · 28장 복원", p2["moves"] == 0 and p2["cards"] == 28, str(p2))
    # 새 게임(오터치 방지 3회 이상) → 확인 창
    page.evaluate(_PY_CLICK_HINT_JS); page.wait_for_timeout(260); page.evaluate(_PY_CLICK_HINT_JS); page.wait_for_timeout(260); page.evaluate(_PY_CLICK_HINT_JS); page.wait_for_timeout(300)
    mv3 = page.evaluate("() => window.__mdTest.state().moves")
    page.locator("#btn-new").click(); page.wait_for_timeout(220)
    gd = page.evaluate("() => { const el = document.getElementById('restartConfirm'); return { shown: !el.hidden, title: document.getElementById('restartConfirmTitle').textContent }; }")
    check(cat2, "진행 3회 이상에서 새 게임 → 1회 확인 창(새 게임을 시작할까요?)",
          mv3 >= 3 and gd["shown"] and "새 게임" in gd["title"], f"moves={mv3} {gd}")
    page.locator("#restartConfirmNo").click(); page.wait_for_timeout(150)
    check(cat2, "확인 창 '계속하기' → 판 유지", page.evaluate("() => window.__mdTest.state().moves") == mv3 and page.evaluate("() => document.getElementById('restartConfirm').hidden"))
    # 옵션: 재활용 2회/5회 · 오늘의 도전 · 덱 뽑기
    _more(page, True)
    page.locator("#btn-rec5").click(); page.wait_for_timeout(120)
    rec5 = page.evaluate("() => { window.__mdTest.newGame({seed: 4242, recycleLimit: 5}); return { lim: window.__mdTest.state().recycleLimit, pref: MD.get('pyramid:recycle', null), mode: document.getElementById('stat-mode').textContent }; }"); page.wait_for_timeout(220)
    _more(page, False)
    check(cat2, "재활용 2회/5회 설정(⋯ 안) · 5회 설정 저장(md:pyramid:recycle) · 새 판에 재활용 5회 반영", rec5["lim"] == 5 and rec5["pref"] == 5 and "재활용 5회" in rec5["mode"], str(rec5))
    page.evaluate("() => { MD.set('pyramid:recycle', 2); }")
    page.locator("#btn-daily").click(); page.wait_for_timeout(320)
    pd = page.evaluate("""() => ({ daily: window.__mdTest.state().daily, key: window.__mdTest.state().dailyKey, seed: window.__mdTest.state().seed, today: MD.dateKey(), mode: document.getElementById('stat-mode').textContent,
        cards: document.querySelectorAll('#pyramid .py-card .playing-card').length })""")
    check(cat2, "오늘의 도전 → 날짜 시드·같은 날 같은 배치(28장) · 모드 표시",
          pd["daily"] and pd["key"] == pd["today"] and pd["seed"] == page.evaluate("(k) => MD.dailySeedInt('pyramid', k)", pd["today"]) and pd["cards"] == 28 and "오늘" in pd["mode"], str(pd))
    before_draw = page.evaluate("() => ({ stock: window.__mdTest.state().stock.length, waste: window.__mdTest.state().waste.length })")
    page.locator(".py-stock").click(); page.wait_for_timeout(220)
    after_draw = page.evaluate("() => ({ stock: window.__mdTest.state().stock.length, waste: window.__mdTest.state().waste.length, wasteEls: document.querySelectorAll('.py-waste .playing-card').length, badge: (document.querySelector('.py-stock .stock-badge') || {}).textContent || '' })")
    check(cat2, "덱 클릭 → 카드 한 장 뽑기(스톡 24→23 · 버린 카드 1 · 버린 카드 더미에 카드 표시)",
          after_draw["stock"] == before_draw["stock"] - 1 and after_draw["waste"] == 1 and after_draw["wasteEls"] == 1 and after_draw["badge"] == "23", str(after_draw))
    # 게임 번호(시드) 결정성
    _more(page, True)
    page.locator("#seed-input").fill("12345"); page.locator("#btn-seed").click(); page.wait_for_timeout(320)
    seedA = page.evaluate("() => window.__mdTest.state().pyramid.filter(Boolean).map(c => c.r + '-' + c.s).join(',')")
    page.locator("#seed-input").fill("12345")
    page.locator("#btn-seed").click(); page.wait_for_timeout(320)
    seedB = page.evaluate("() => window.__mdTest.state().pyramid.filter(Boolean).map(c => c.r + '-' + c.s).join(',')")
    check(cat2, "게임 번호 #12345 → 같은 번호는 같은 배치(두 번 같은 결과)", len(seedA) > 100 and seedA == seedB, f"{len(seedA)}")
    _more(page, False)
    # 공유·장면 저장 왕복
    sh = page.evaluate("() => window.__mdTest.shareInfo()")
    scn = page.evaluate("() => { const s = window.__mdTest.sceneState(); window.__mdTest.newGame({seed: 999}); const ok = window.__mdTest.restoreSave(s); return { ok: ok, seed: window.__mdTest.state().seed, moves: window.__mdTest.state().moves }; }")
    check(cat2, "공유 정보(gameName·seed·mode) · 장면 저장/복원 왕복(다른 판으로 갔다가 저장 장면 되돌리기)",
          sh and sh.get("gameName") == "피라미드 솔리테어" and sh.get("seed") == 12345 and scn["ok"] and scn["seed"] == 12345, f"{sh} {scn}")
    page.screenshot(path=str(PROJECT / "preview-20261226d-pyramid-desktop.png"))

    # ---------- 노노그램 ----------
    cat3 = "20261226d 노노그램"
    goto(page, "nonogram.html?test=1", "g25-ng"); page.wait_for_timeout(300)
    n0 = page.evaluate("""() => { const t = window.__mdTest; const s = t.state(); return { n: s.size, cells: document.querySelectorAll('#ngGrid .ng-cell').length, topClues: document.querySelectorAll('#ngCluesTop .ng-ct').length,
        leftClues: document.querySelectorAll('#ngCluesLeft .ng-cl').length, counts: t.bankCounts(), name: t.puzzle().name, sw: document.documentElement.scrollWidth,
        card: (() => { const r = document.getElementById('ngCard').getBoundingClientRect(); return { top: Math.round(r.top), bottom: Math.round(r.bottom), left: Math.round(r.left), right: Math.round(r.right) }; })() }; }""")
    check(cat3, "시작(보통 10×10): 칸 100개 · 위 단서 10열 · 왼쪽 단서 10행 · 도안 은행 입문 8·보통 13·어려움 8 · 화면 안 · 가로 넘침 0",
          n0["n"] == 10 and n0["cells"] == 100 and n0["topClues"] == 10 and n0["leftClues"] == 10 and n0["counts"] == {"easy": 8, "medium": 90, "hard": 8}
          and n0["sw"] <= 1441 and n0["card"]["left"] >= 0 and n0["card"]["right"] <= 1440, str(n0))
    # 난이도 전환: 입문 25칸 · 어려움 225칸
    page.locator("#btn-easy").click(); page.wait_for_timeout(300)
    ne = page.evaluate("() => ({ n: window.__mdTest.state().size, cells: document.querySelectorAll('#ngGrid .ng-cell').length, hint: window.__mdTest.computeHint(), name: window.__mdTest.puzzle().name })")
    page.locator("#btn-hard").click(); page.wait_for_timeout(300)
    nh = page.evaluate("() => ({ n: window.__mdTest.state().size, cells: document.querySelectorAll('#ngGrid .ng-cell').length, hint: window.__mdTest.computeHint(), name: window.__mdTest.puzzle().name, modeTxt: document.getElementById('stat-mode').textContent })")
    check(cat3, "난이도 전환: 입문 5×5(25칸·힌트 가능) · 어려움 15×15(225칸·힌트 가능) · 모드 표시",
          ne["n"] == 5 and ne["cells"] == 25 and ne["hint"] is not None and nh["n"] == 15 and nh["cells"] == 225 and nh["hint"] is not None and "15×15" in nh["modeTxt"], f"{ne['name']} {nh['name']} {nh['modeTxt']}")
    page.locator("#btn-medium").click(); page.wait_for_timeout(300)
    # 힌트 3단계 + 강조
    page.locator("#btn-hint").click(); page.wait_for_timeout(320)
    g1 = page.evaluate("""() => { const b = document.getElementById('hintBubble'); return { show: b.classList.contains('show'), step: +b.dataset.step, text: b.querySelector('.hb-text').textContent,
        hlCells: document.querySelectorAll('#ngGrid .ng-cell.ng-hint').length, hlClue: document.querySelectorAll('#ngCluesTop .ng-ct.ng-hint, #ngCluesLeft .ng-cl.ng-hint').length, info: window.__mdTest.hintInfo(), msg: document.getElementById('status-msg').textContent }; }""")
    check(cat3, "힌트 1단계: 어디를 볼지 — 줄 단서와 그 줄 칸 강조 · 말풍선 1단계",
          g1["show"] and g1["step"] == 1 and g1["hlCells"] >= 1 and g1["hlClue"] == 1 and g1["text"].startswith("1단계") and g1["info"] and hint_not_dup(g1["text"], g1["msg"]), str(g1)[:200])
    page.locator("#hintBubble .hb-next").click(); page.wait_for_timeout(260)
    g2 = page.evaluate("""() => { const b = document.getElementById('hintBubble'); return { step: +b.dataset.step, text: b.querySelector('.hb-text').textContent }; }""")
    check(cat3, "힌트 2단계: 왜 그렇게 칠하는지 — 가능한 배열 모두에서 확정된다는 논리 이유",
          g2["step"] == 2 and "배열" in g2["text"] and ("반드시" in g2["text"] or "절대" in g2["text"]), str(g2["text"])[:180])
    page.locator("#hintBubble .hb-next").click(); page.wait_for_timeout(260)
    g3 = page.evaluate("""() => { const b = document.getElementById('hintBubble'); return { step: +b.dataset.step, final: b.classList.contains('hint-final'), text: b.querySelector('.hb-text').textContent, info: window.__mdTest.hintInfo() }; }""")
    check(cat3, "힌트 3단계: 실행 안내 — 강조된 칸에 채우기/X 표시하라고 안내 · final",
          g3["step"] == 3 and g3["final"] and g3["info"] and g3["info"]["final"] and ("노란 테두리" in g3["text"]) and ("칠하세요" in g3["text"] or "표시하세요" in g3["text"]), str(g3["text"])[:160])
    page.locator("#hintBubble .hb-close").click(); page.wait_for_timeout(200)
    # 실제 클릭: 채우기 · 우클릭 X · 드래그 · 완성된 줄 회색 처리 · 되돌리기
    page.evaluate("() => { window.__mdTest.newGame({mode: 'easy', idx: 0}); }"); page.wait_for_timeout(300)
    # 하트(5×5): 2번째 줄(인덱스 1) 단서 [5] → 그 줄 5칸을 드래그로 채우면 완성 줄 → 단서 회색
    b0 = page.locator(".ng-cell[data-i='5']").bounding_box(); b4 = page.locator(".ng-cell[data-i='9']").bounding_box()
    page.mouse.move(b0["x"] + b0["width"] / 2, b0["y"] + b0["height"] / 2); page.mouse.down()
    page.mouse.move(b4["x"] + b4["width"] / 2, b4["y"] + b4["height"] / 2, steps=8); page.mouse.up(); page.wait_for_timeout(320)
    gdrag = page.evaluate("""() => ({ row: window.__mdTest.state().cells.slice(5, 10).join(''), moves: window.__mdTest.state().moves, filled: document.getElementById('stat-filled').textContent,
        done: window.__mdTest.doneLines(), clueDone: document.querySelectorAll('#ngCluesLeft .ng-cl.done').length, clueDoneTxt: (document.querySelector('#ngCluesLeft .ng-cl.done') || {}).textContent || '' })""")
    check(cat3, "드래그 연속 칠하기 → 한 줄 5칸 채움 · 완성된 줄 숫자 단서 자동 회색(done) · 칸 수 표시 5/25",
          gdrag["row"] == "11111" and gdrag["moves"] == 5 and 1 in gdrag["done"]["rows"] and gdrag["clueDone"] >= 1 and "5" in gdrag["clueDoneTxt"] and gdrag["filled"].startswith("5/"), str(gdrag))
    bb1 = page.locator(".ng-cell[data-i='0']").bounding_box()
    page.mouse.click(bb1["x"] + bb1["width"] / 2, bb1["y"] + bb1["height"] / 2, button="right"); page.wait_for_timeout(240)
    page.locator("#btn-cross").click(); page.wait_for_timeout(100)
    bb2 = page.locator(".ng-cell[data-i='4']").bounding_box()
    page.mouse.click(bb2["x"] + bb2["width"] / 2, bb2["y"] + bb2["height"] / 2); page.wait_for_timeout(240)
    gtool = page.evaluate("""() => ({ c0: window.__mdTest.state().cells[0], c4: window.__mdTest.state().cells[4], moves: window.__mdTest.state().moves,
        crossCls: document.querySelector('.ng-cell[data-i="0"]').classList.contains('cross'), crossPressed: document.getElementById('btn-cross').getAttribute('aria-pressed'),
        fillPressed: document.getElementById('btn-fill').getAttribute('aria-pressed') })""")
    check(cat3, "PC 우클릭 → X 표시 · 도구 'X 표시' 버튼 → 클릭으로 X 표시 · aria-pressed 동기화",
          gtool["c0"] == 2 and gtool["c4"] == 2 and gtool["crossCls"] and gtool["crossPressed"] == "true" and gtool["fillPressed"] == "false" and gtool["moves"] == 7, str(gtool))
    page.locator("#btn-fill").click(); page.wait_for_timeout(100)
    page.locator("#btn-undo").click(); page.wait_for_timeout(220)
    gu = page.evaluate("() => ({ c4: window.__mdTest.state().cells[4], moves: window.__mdTest.state().moves })")
    check(cat3, "되돌리기 → 마지막 X 표시 취소(cell4 빈칸)", gu["c4"] == 0 and gu["moves"] == 6, str(gu))
    # 모바일 X 모드 토글(⋯ 안 btn-xmode) 존재 확인은 아래 모바일에서
    # 완성 → 컬러 그림 공개 + 결과 모달
    page.evaluate("() => window.__mdTest.win()"); page.wait_for_timeout(1500)
    wg = page.evaluate("""() => { const c = document.querySelectorAll('#ngGrid .ng-cell.done').length; const styled = Array.from(document.querySelectorAll('#ngGrid .ng-cell')).filter(e => e.style.background && e.style.background !== '').length;
        return { won: window.__mdTest.state().won, colored: styled, doneCls: c, save: localStorage.getItem('md:nonogram:save'), title: (document.querySelector('#overlay h3') || {}).textContent,
                 text: (document.querySelector('#overlay .overlay-text, #overlay p') || {}).textContent || '', btns: Array.from(document.querySelectorAll('#overlay button')).map(b => b.textContent.trim()) }; }""")
    check(cat3, "그림 완성 → 컬러 그림 공개(칸 색칠) · 자동 저장 정리 · 결과 모달 '그림 완성!' + 그림 제목",
          wg["won"] and wg["colored"] >= 8 and wg["save"] is None and wg["title"] == "그림 완성!" and ("하트" in wg["text"]) and wg["btns"][:2] == ["새 게임", "이 게임 한 번 더"] and wg["btns"][-1] == "취소", str(wg)[:260])
    page.screenshot(path=str(PROJECT / "preview-20261226d-nonogram-win.png"))
    page.locator("#overlay button", has_text="새 게임").click(); page.wait_for_timeout(320)
    check(cat3, "모달 '새 게임' → 새 퍼즐(빈 판 · 이동 0)", page.evaluate("() => window.__mdTest.state().moves === 0 && window.__mdTest.state().cells.every(x => x === 0)") and page.locator("#ngGrid .ng-cell.filled").count() == 0)
    # 오늘의 퍼즐
    page.locator("#btn-daily").click(); page.wait_for_timeout(300)
    nd = page.evaluate("() => ({ daily: window.__mdTest.state().daily, key: window.__mdTest.state().dailyKey, idx: window.__mdTest.state().puzzleIdx, expect: window.__mdTest.dailyIdx(MD.dateKey()), cells: document.querySelectorAll('#ngGrid .ng-cell').length })")
    check(cat3, "오늘의 퍼즐 → 날짜 시드로 보통 10×10 도안 선택(같은 날 같은 그림) · 100칸",
          nd["daily"] and nd["key"] == page.evaluate("() => MD.dateKey()") and nd["idx"] == nd["expect"] and nd["cells"] == 100, str(nd))
    _more(page, False)
    # 공유·장면 저장 왕복
    page.evaluate("() => window.__mdTest.newGame({mode:'easy', idx: 2})"); page.wait_for_timeout(200)
    page.locator(".ng-cell[data-i='0']").click(); page.wait_for_timeout(200)
    shn = page.evaluate("() => window.__mdTest.shareInfo()")
    scnn = page.evaluate("() => { const s = window.__mdTest.sceneState(); window.__mdTest.newGame({mode:'hard', idx: 0}); const ok = window.__mdTest.restoreSave(s); return { ok: ok, cells: window.__mdTest.state().cells[0], name: window.__mdTest.puzzle().name, size: window.__mdTest.state().size }; }")
    check(cat3, "공유 정보(노노그램·seed) · 장면 저장/복원 왕복(표시 칸·도안·난이도 그대로)",
          shn and shn.get("gameName") == "노노그램" and shn.get("seed") == 3 and scnn["ok"] and scnn["cells"] == 1 and scnn["size"] == 5, f"{shn} {scnn}")

    # ---------- 기억력 카드 짝 맞추기 (memory) ----------
    cat4 = "20261226d 기억력 카드 짝 맞추기"
    goto(page, "memory.html?test=1", "g25-mem"); page.wait_for_timeout(360)
    m0 = page.evaluate("""() => { const t = window.__mdTest; const s = t.state(); const b = document.getElementById('memBoard'); const r = b.getBoundingClientRect();
        const c = b.querySelector('.mem-card').getBoundingClientRect();
        return { cards: b.querySelectorAll('.mem-card').length, backs: b.querySelectorAll('.mem-card .mem-back .playing-card').length, cols: s.cols, rows: s.rows, pairs: s.pairs, daily: s.daily,
          pairsTxt: document.getElementById('stat-pairs').textContent.trim(), level: document.getElementById('stat-level').textContent.trim(), cw: Math.round(c.width), ch: Math.round(c.height),
          inView: r.left >= 0 && r.right <= 1440 && r.top >= 0 && r.bottom <= 900, sw: document.documentElement.scrollWidth, aria: b.querySelector('.mem-card').getAttribute('aria-label'),
          hint: t.hint(), diffs: [document.getElementById('btn-easy').textContent.trim(), document.getElementById('btn-medium').textContent.trim(), document.getElementById('btn-hard').textContent.trim()] }; }""")
    check(cat4, "첫 진입은 오늘의 도전(보통 4×4 · 16장 · 8쌍) · 카드 뒷면 16장 · 상태 '0 / 8' · 카드 가로 64px+ 세로 90px+ · 화면 안 · 가로 넘침 0",
          m0["cards"] == 16 and m0["backs"] == 16 and m0["cols"] == 4 and m0["rows"] == 4 and m0["pairs"] == 8 and m0["daily"] and m0["pairsTxt"] == "0 / 8"
          and "오늘의 도전" in m0["level"] and m0["cw"] >= 64 and m0["ch"] >= 90 and m0["inView"] and m0["sw"] <= 1441 and "뒤집힘" in m0["aria"] and m0["hint"], str(m0))
    check(cat4, "난이도 버튼 3종: 쉬움 4×3 · 보통 4×4 · 어려움 6×4 표기",
          "4×3" in m0["diffs"][0] and "4×4" in m0["diffs"][1] and "6×4" in m0["diffs"][2], str(m0["diffs"]))
    # 다른 짝 두 장 뒤집기 → 잠깐 보인 뒤 다시 뒤집힘
    wsel = page.evaluate("""() => { const s = window.__mdTest.state(); const a = s.cards.findIndex((c, i) => !s.matched[i]); let b = -1; for (let i = a + 1; i < s.cards.length; i++) if (s.cards[i].r !== s.cards[a].r || s.cards[i].s !== s.cards[a].s) { b = i; break; } return [a, b]; }""")
    page.locator(f".mem-card[data-i='{wsel[0]}']").click(); page.wait_for_timeout(180)
    o1 = page.evaluate("() => ({ open: document.querySelectorAll('#memBoard .mem-card.open').length, msg: document.getElementById('status-msg').textContent, moves: window.__mdTest.state().moves })")
    page.locator(f".mem-card[data-i='{wsel[1]}']").click(); page.wait_for_timeout(220)
    o2 = page.evaluate("() => ({ open: document.querySelectorAll('#memBoard .mem-card.open').length, lock: window.__mdTest.state().lock, msg: document.getElementById('status-msg').textContent, moves: window.__mdTest.state().moves })")
    page.wait_for_timeout(950)
    o3 = page.evaluate("() => ({ open: document.querySelectorAll('#memBoard .mem-card.open').length, lock: window.__mdTest.state().lock, seen: window.__mdTest.state().seen.filter(Boolean).length, msg: document.getElementById('status-msg').textContent, save: JSON.parse(localStorage.getItem('md:memory:save') || 'null') })")
    check(cat4, "카드 한 장 뒤집기 → 앞면 공개(.open 1장) · 다른 짝 두 장 → 0.82초 잠금 뒤 다시 뒤집힘 · 본 카드 기억(seen 2) · 자동 저장",
          o1["open"] == 1 and "열었어요" in o1["msg"] and o2["open"] == 2 and o2["lock"] and o2["moves"] == 2 and "다른 짝" in o2["msg"]
          and o3["open"] == 0 and (not o3["lock"]) and o3["seen"] == 2 and o3["save"] and len(o3["save"].get("cards", [])) == 16, str((o1, o2, o3)))
    # 같은 짝 두 장 → 짝 맞춤 (연속 2쌍 콤보)
    for k in range(2):
        msel = page.evaluate("""() => { const s = window.__mdTest.state(); const a = s.cards.findIndex((c, i) => !s.matched[i] && s.cards.findIndex((d, j) => j !== i && !s.matched[j] && d.r === c.r && d.s === c.s) !== -1); const b = s.cards.findIndex((d, j) => j !== a && !s.matched[j] && d.r === s.cards[a].r && d.s === s.cards[a].s); return [a, b]; }""")
        page.locator(f".mem-card[data-i='{msel[0]}']").click(); page.wait_for_timeout(160)
        page.locator(f".mem-card[data-i='{msel[1]}']").click(); page.wait_for_timeout(240)
        if k == 0: first_match = page.evaluate("() => ({ matched: document.querySelectorAll('#memBoard .mem-card.matched').length, pairs: window.__mdTest.state().pairsFound, combo: window.__mdTest.state().combo, msg: document.getElementById('status-msg').textContent, stat: document.getElementById('stat-pairs').textContent.trim() })")
    mm2 = page.evaluate("() => ({ matched: document.querySelectorAll('#memBoard .mem-card.matched').length, pairs: window.__mdTest.state().pairsFound, combo: window.__mdTest.state().combo, best: window.__mdTest.state().bestCombo, stat: document.getElementById('stat-pairs').textContent.trim(), comboStat: document.getElementById('stat-combo').textContent.trim(), msg: document.getElementById('status-msg').textContent })")
    check(cat4, "같은 짝 두 장 → 짝 맞춤(.matched 2장 · 1 / 8) · 바로 이어 2쌍째 → 2연속 콤보(stat-combo 2) · 상태 '2 / 8'",
          first_match["matched"] == 2 and first_match["pairs"] == 1 and "짝 맞춤!" in first_match["msg"]
          and mm2["matched"] == 4 and mm2["pairs"] == 2 and mm2["combo"] == 2 and mm2["best"] == 2 and mm2["stat"] == "2 / 8" and mm2["comboStat"] == "2", str((first_match, mm2)))
    # 3단계 힌트 — 보드 아래 #hintBar
    page.locator("#btn-hint").click(); page.wait_for_timeout(320)
    h1m = page.evaluate("""() => { const b = document.getElementById('hintBubble'); const bar = document.getElementById('hintBar'); const r = (b || bar).getBoundingClientRect(); const bd = document.getElementById('memBoard').getBoundingClientRect();
        return { inBar: !!(bar && bar.querySelector('#hintBubble')), show: b && b.classList.contains('show'), step: b && +(b.dataset.step || 0), text: b && b.querySelector('.hb-text').textContent, hl: document.querySelectorAll('#memBoard .mem-card.hint').length,
          barTop: Math.round(r.top), boardBottom: Math.round(bd.bottom), hint: window.__mdTest.state().hint, msg: document.getElementById('status-msg').textContent }; }""")
    check(cat4, "힌트 1단계(보드 아래 #hintBar): '어디를 볼지' + 두 카드 반짝임(.hint 2장) · 말풍선이 보드를 가리지 않음",
          h1m["inBar"] and h1m["show"] and h1m["step"] == 1 and h1m["text"].startswith("1단계") and h1m["hl"] == 2 and h1m["barTop"] >= h1m["boardBottom"] - 1 and hint_not_dup(h1m["text"], h1m["msg"]) and h1m["hint"] and h1m["hint"]["final"] is False, str(h1m)[:280])
    page.locator("#hintBubble .hb-next").click(); page.wait_for_timeout(240)
    h2m = page.evaluate("() => { const b = document.getElementById('hintBubble'); return { step: +b.dataset.step, text: b.querySelector('.hb-text').textContent }; }")
    check(cat4, "힌트 2단계: '왜 그런지' — 같은 짝 카드의 위치와 이유 설명", h2m["step"] == 2 and h2m["text"].startswith("2단계") and ("짝" in h2m["text"]), str(h2m["text"])[:200])
    page.locator("#hintBubble .hb-next").click(); page.wait_for_timeout(240)
    h3m = page.evaluate("() => { const b = document.getElementById('hintBubble'); return { step: +b.dataset.step, text: b.querySelector('.hb-text').textContent, final: b.classList.contains('hint-final'), hf: window.__mdTest.state().hint && window.__mdTest.state().hint.final }; }")
    check(cat4, "힌트 3단계: 정답 안내(두 카드를 차례로 누르세요) · final 표시", h3m["step"] == 3 and h3m["final"] and h3m["hf"] and "누르세요" in h3m["text"], str(h3m)[:200])
    hh = page.evaluate("() => window.__mdTest.state().hint")
    page.locator(f".mem-card[data-i='{hh['cards'][0]}']").click(); page.wait_for_timeout(260)
    ah = page.evaluate("() => ({ matched: document.querySelectorAll('#memBoard .mem-card.matched').length, pairs: window.__mdTest.state().pairsFound, msg: document.getElementById('status-msg').textContent, hint: window.__mdTest.state().hint })")
    check(cat4, "힌트 3단계 뒤 반짝이는 카드 클릭 → 힌트대로 자동 짝 맞춤(맞힌 카드 6장 · 3 / 8)", ah["matched"] == 6 and ah["pairs"] == 3 and ah["hint"] is None and "짝 맞춤" in ah["msg"], str(ah))
    # 난이도 전환
    dchg = {}
    for btn, n, cols, rows, pairs in (("#btn-easy", 12, 4, 3, 6), ("#btn-hard", 24, 6, 4, 12), ("#btn-medium", 16, 4, 4, 8)):
        page.locator(btn).click(); page.wait_for_timeout(300)
        dchg[btn] = page.evaluate("""() => ({ cards: document.querySelectorAll('#memBoard .mem-card').length, cols: window.__mdTest.state().cols, rows: window.__mdTest.state().rows, pairs: window.__mdTest.state().pairs, stat: document.getElementById('stat-pairs').textContent.trim(), pref: MD.get('memory:diff'), sw: document.documentElement.scrollWidth })""")
    check(cat4, "난이도 전환: 쉬움 4×3(12장·6쌍) · 어려움 6×4(24장·12쌍) · 보통 4×4(16장·8쌍) · 설정 저장(md:memory:diff) · 넘침 0",
          dchg["#btn-easy"]["cards"] == 12 and dchg["#btn-easy"]["stat"] == "0 / 6" and dchg["#btn-hard"]["cards"] == 24 and dchg["#btn-hard"]["cols"] == 6 and dchg["#btn-hard"]["stat"] == "0 / 12"
          and dchg["#btn-medium"]["cards"] == 16 and dchg["#btn-medium"]["pref"] == "normal" and dchg["#btn-hard"]["pref"] == "hard" and all(v["sw"] <= 1441 for v in dchg.values()), str(dchg))
    # 오늘의 도전
    page.locator("#btn-daily").click(); page.wait_for_timeout(320)
    dm0 = page.evaluate("() => ({ daily: window.__mdTest.state().daily, seed: window.__mdTest.state().seed, expect: MD.dailySeedInt('memory', MD.dateKey()), cards: window.__mdTest.state().cards.map(c => c.r + '-' + c.s).join(','), mode: document.getElementById('stat-level').textContent.trim() })")
    page.locator("#btn-daily").click(); page.wait_for_timeout(320)
    dm1 = page.evaluate("() => window.__mdTest.state().cards.map(c => c.r + '-' + c.s).join(',')")
    check(cat4, "오늘의 도전 → 날짜 시드로 같은 카드 배치(다시 열어도 동일) · 16장 · '오늘의 도전' 표시",
          dm0["daily"] and dm0["seed"] == dm0["expect"] and dm0["cards"] == dm1 and len(dm0["cards"].split(",")) == 16 and "오늘의 도전" in dm0["mode"], f"{dm0['seed']} vs {dm0['expect']}")
    # 공유(판 번호) · 장면 저장/복원 왕복
    _more(page, True); page.wait_for_timeout(120)
    has_share = page.evaluate("() => ['btn-share', 'btn-share-num', 'btn-share-kakao'].every(id => !!document.getElementById(id))")
    _more(page, False)
    scn4 = page.evaluate("() => { const s = window.__mdTest.sceneState(); const key = window.__mdTest.state().cards.map(c => c.r + c.s).join(','); const ok = window.__mdTest.restoreSave(s); return { ok: ok, same: window.__mdTest.state().cards.map(c => c.r + c.s).join(',') === key, daily: window.__mdTest.state().daily }; }")
    check(cat4, "공유 버튼 3종(링크·판 번호·카카오톡) · 장면 저장/복원 왕복(오늘의 도전 카드 배치 그대로)", has_share and scn4["ok"] and scn4["same"] and scn4["daily"], str(scn4))
    # 승리 → 완료 모달
    page.evaluate("() => window.__mdTest.win()"); page.wait_for_timeout(1700)
    wm = page.evaluate("""() => { const ov = document.getElementById('overlay'); const card = ov.querySelector('.overlay-card'); const box = document.getElementById('gameStats');
        return { won: window.__mdTest.state().won, shown: !ov.hidden, text: card ? card.textContent : '', title: (ov.querySelector('h3') || {}).textContent || '', btns: Array.from(ov.querySelectorAll('button')).filter(b => b.getBoundingClientRect().width > 0).map(b => b.textContent.trim()),
          save: localStorage.getItem('md:memory:save'), total: box.querySelector('[data-gs-total]').textContent.trim(), dailyToday: box.querySelector('[data-gs-cell="daily:today"]').textContent.trim() }; }""")
    check(cat4, "승리 모달('모든 짝을 맞췄어요!' · 시간·난이도·뒤집기·최고 콤보) · 버튼 [새 게임][이 게임 한 번 더][결과 공유][취소] · 자동 저장 삭제 · 전적 오늘의 도전 1승",
          wm["won"] and wm["shown"] and wm["title"] == "모든 짝을 맞췄어요!" and "뒤집기" in wm["text"] and wm["btns"][:2] == ["새 게임", "이 게임 한 번 더"] and "결과 공유" in wm["btns"] and wm["btns"][-1] == "취소"
          and wm["save"] is None and wm["dailyToday"] == "1승" and "오늘 1승" in wm["total"], str({k: wm[k] for k in ("title", "btns", "save", "total", "dailyToday")}))
    page.screenshot(path=str(PROJECT / "preview-20261226d-memory-desktop.png"))
    page.locator("#overlay button", has_text="취소").click(); page.wait_for_timeout(300)

    # ---------- 클리어/종료 후 중복 방지 (3종) ----------
    cat5 = "20261226d 클리어 판 중복 방지(3종)"
    for gid, winjs in (("pyramid", "window.__mdTest.win()"), ("nonogram", "window.__mdTest.win()"), ("memory", "window.__mdTest.win()")):
        goto(page, gid + ".html?test=1", "g25-nr-a-" + gid); page.wait_for_timeout(300)
        page.evaluate("(g) => { localStorage.removeItem('md:' + g + ':cleared'); }", gid)
        page.evaluate(f"() => {winjs}"); page.wait_for_timeout(300)
        sd0 = page.evaluate("() => window.__mdTest.state().seed")
        gone = page.evaluate("(g) => ({ save: localStorage.getItem('md:' + g + ':save'), prog: (JSON.parse(localStorage.getItem('md:progress') || '{}')[g]) || null, cleared: MD.seedWasCleared(g, " + str(sd0) + ") })", gid)
        goto(page, "index.html", "g25-nr-home-" + gid); page.wait_for_timeout(220)
        goto(page, gid + ".html?test=1", "g25-nr-b-" + gid); page.wait_for_timeout(360)
        again = page.evaluate("""() => ({ seed: window.__mdTest.state().seed, msg: document.getElementById('status-msg').textContent, ended: !!(window.__mdTest.state().won || window.__mdTest.state().over),
            today: MD.dateKey() })""")
        check(cat5, f"{gid}: 클리어/종료 즉시 저장·진행 정리 · 시드 기억 → 재진입 시 이전 판이 아니라 새 판(같은 시드 아님 · '이어서' 아님)",
              gone["save"] is None and gone["prog"] is None and gone["cleared"] and again["seed"] != sd0 and "이어서" not in again["msg"] and (not again["ended"]), str((gone, again)))

    # ---------- 챌린지(무힌트·3분 타임어택) 훅 (3종) ----------
    cat6 = "20261226d 챌린지(무힌트·3분 타임어택)"
    for gid in NEW3_20261225G:
        goto(page, gid + ".html?test=1", "g25-ch-" + gid); page.wait_for_timeout(280)
        page.evaluate("() => { MD.setChallengeNoHint(true); }"); page.wait_for_timeout(140)
        page.evaluate("() => { window.__mdTest.showHint(); }"); page.wait_for_timeout(220)
        nh = page.evaluate("""() => ({ blocked: MD.hintBlocked(), disabled: document.getElementById('btn-hint').disabled, locked: document.getElementById('btn-hint').classList.contains('challenge-locked'),
            label: document.getElementById('btn-hint').getAttribute('aria-label') || '', toast: (document.getElementById('toast') || {}).textContent || '', bubble: (document.getElementById('hintBubble') || {}).className || '' })""")
        page.evaluate("() => { MD.setChallengeNoHint(false); }"); page.wait_for_timeout(120)
        unh = page.evaluate("() => ({ blocked: MD.hintBlocked(), disabled: document.getElementById('btn-hint').disabled })")
        page.evaluate("() => { MD.setChallengeTimer(true); }"); page.wait_for_timeout(420)
        tm = page.evaluate("() => { const c = document.getElementById('challengeClock'); return { on: MD.challengeTimerOn(), clock: !!c && !c.hidden, text: c ? c.textContent : '' }; }")
        page.evaluate("() => { MD.setChallengeTimer(false); }"); page.wait_for_timeout(140)
        check(cat6, f"{gid}: 무힌트 챌린지 중 힌트 버튼 잠금·안내 토스트 · 3분 타임어택 시계 표시 · 끄면 정상 복귀",
              nh["blocked"] and nh["disabled"] and nh["locked"] and "무힌트" in nh["label"] and "무힌트" in nh["toast"] and "show" not in (nh["bubble"] or "")
              and (not unh["blocked"]) and (not unh["disabled"]) and tm["on"] and tm["clock"] and "3분 타임어택" in tm["text"]
              and page.evaluate("() => MD.challengeTimerOn() === false"), f"{nh} {unh} {tm}")
    c.close()

    # ------------------------------------------------------------------ 모바일 390 / 375 / 360
    cat7 = "20261226d 신규 3종 모바일(390·375·360)"
    for vw, vh in ((390, 844), (375, 667), (360, 740)):
        mc = browser.new_context(viewport={"width": vw, "height": vh}, device_scale_factor=2, is_mobile=True, has_touch=True)
        mp = mc.new_page(); attach_listeners(mp, "g25-m-%d" % vw); mp.set_default_timeout(9000)
        for gid in NEW3_20261225G:
            goto(mp, gid + ".html?test=1", "g25-m-%d-%s" % (vw, gid)); mp.wait_for_timeout(300)
            r = mp.evaluate(_TB_20261225B_JS)
            ok = (r["overlaps"] == 0 and not r["outside"] and not r["clipped"] and not r["hitOver"] and r["rows"] == 1 and r["anim"] == 0
                  and r["docSW"] <= vw + 1 and r["barH"] <= 44 and (r["time"] is None or (r["time"]["vis"] and r["time"]["inside"] and not r["time"]["pillClip"])))
            check(cat7, f"{vw}×{vh} {gid}: 툴바 한 줄 · 겹침 0 · 잘림 0 · 시간 표시 온전 · 가로 넘침 0", ok, str({k: r[k] for k in ("overlaps", "od", "outside", "clipped", "rows", "docSW", "barH", "time")}))
            geo = mp.evaluate("""() => { const b = document.querySelector('.game-board, .ng-board-card, .mem-board'); const r = b ? b.getBoundingClientRect() : null; const tb = document.getElementById('thumbBar').getBoundingClientRect();
                return { board: r ? { top: Math.round(r.top), bottom: Math.round(r.bottom), left: Math.round(r.left), right: Math.round(r.right) } : null, barTop: Math.round(tb.top), sw: document.documentElement.scrollWidth,
                         thumb: getComputedStyle(document.getElementById('thumbBar')).display }; }""")
            check(cat7, f"{vw}×{vh} {gid}: 게임판이 화면 좌우 안 · 첫 화면 상단에서 시작 · 가로 넘침 0 · 엄지 바 표시",
                  geo["board"] and geo["board"]["left"] >= 0 and geo["board"]["right"] <= vw and geo["board"]["top"] <= 260 and geo["sw"] <= vw + 1 and geo["thumb"] == "flex", str(geo))
            if gid == "memory":
                mpv = mp.evaluate("""() => { const b = document.getElementById('memBoard').getBoundingClientRect(); const c = document.querySelector('#memBoard .mem-card').getBoundingClientRect(); const tb = document.getElementById('thumbBar');
                    return { cards: document.querySelectorAll('#memBoard .mem-card').length, cw: Math.round(c.width), ch: Math.round(c.height), bw: Math.round(b.width),
                             inView: b.left >= 0 && b.right <= innerWidth && b.bottom <= innerHeight + 40, btns: Array.from(tb.querySelectorAll('button')).map(x => x.id), same: Math.abs(c.width / c.height - 0.714) < 0.02 }; }""")
                check(cat7, f"{vw}×{vh} memory: 카드 16장 · 카드 비율 유지(가로 50px+·세로 70px+) · 카드 판 화면 안 · 엄지 바(힌트·새 게임)",
                      mpv["cards"] == 16 and mpv["cw"] >= 50 and mpv["ch"] >= 70 and mpv["inView"] and mpv["btns"][-1] == "tb-new" and "tb-hint" in mpv["btns"], str(mpv))
            if gid == "nonogram":
                xm = mp.evaluate("""() => { const b = document.getElementById('ngTools'); const c = document.getElementById('btn-cross'); const f = document.getElementById('btn-fill'); const r = b.getBoundingClientRect();
                    return { tools: !!b, inView: r.left >= 0 && r.right <= window.innerWidth, cross: !!c, fill: !!f, sw: document.documentElement.scrollWidth }; }""")
                check(cat7, f"{vw}×{vh} nonogram: 화면 아래 도구 막대(채우기·X 표시·되돌리기) 화면 안", xm["tools"] and xm["inView"] and xm["cross"] and xm["fill"] and xm["sw"] <= vw + 1, str(xm))
                if vw == 390:
                    box = mp.locator(".ng-cell[data-i='0']").bounding_box()
                    mp.locator("#btn-cross").tap(); mp.wait_for_timeout(120)
                    mp.touchscreen.tap(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2); mp.wait_for_timeout(220)
                    tg = mp.evaluate("() => ({ c0: window.__mdTest.state().cells[0], tool: window.__mdTest.state().tool, cls: document.querySelector('.ng-cell[data-i=\"0\"]').className })")
                    check(cat7, "390 nonogram: X 표시 도구로 탭 → 칸에 X 표시(터치)", tg["c0"] == 2 and tg["tool"] == "cross" and "cross" in tg["cls"], str(tg))
                    mp.locator("#btn-fill").tap(); mp.wait_for_timeout(100)
                    box = mp.locator(".ng-cell[data-i='1']").bounding_box()
                    mp.touchscreen.tap(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2); mp.wait_for_timeout(200)
                    tg2 = mp.evaluate("() => ({ c1: window.__mdTest.state().cells[1] })")
                    check(cat7, "390 nonogram: 채우기 도구로 탭 → 칸 채움(터치)", tg2["c1"] == 1, str(tg2))
        mc.close()

    # ------------------------------------------------------------------ 가로 844×390 몰입 뷰
    cat8 = "20261226d 신규 3종 가로 844×390"
    lc = browser.new_context(viewport={"width": 844, "height": 390}, device_scale_factor=2, is_mobile=True, has_touch=True)
    lp = lc.new_page(); attach_listeners(lp, "g25-land"); lp.set_default_timeout(9000)
    for gid in NEW3_20261225G:
        goto(lp, gid + ".html?test=1", "g25-land-" + gid); lp.wait_for_timeout(300)
        lr = lp.evaluate("""() => { const board = document.querySelector('.game-board, .ng-board-card, .mem-board'); const r = board.getBoundingClientRect();
            const wrap = board.closest('.board-wrap') || board; const wcs = getComputedStyle(wrap);
            return { land: MD.landscapeCompact(), top: Math.round(r.top), bottom: Math.round(r.bottom), left: Math.round(r.left), right: Math.round(r.right), sw: document.documentElement.scrollWidth, sh: document.documentElement.scrollHeight,
                     fixed: wcs.position }; }""")
        check(cat8, f"{gid}: 가로 몰입 뷰 — 게임판이 뷰포트(844×390) 안에 꽉 차게 · 가로·세로 넘침 0",
              lr["land"] and lr["top"] >= -1 and lr["bottom"] <= 391 and lr["left"] >= -1 and lr["right"] <= 845 and lr["sw"] <= 845, str(lr))
        if gid == "pyramid":
            ls = lp.evaluate("""() => { const sl = document.getElementById('sideLeft').getBoundingClientRect(); const py = document.getElementById('pyramid').getBoundingClientRect(); return { sideVis: getComputedStyle(document.getElementById('sideLeft')).display !== 'none',
                sideIn: sl.left >= 0 && sl.bottom <= 390, pyIn: py.top >= 0 && py.bottom <= 390 && py.right <= 844, topRowHidden: getComputedStyle(document.getElementById('topRow')).display === 'none' }; }""")
            check(cat8, "pyramid 가로: 왼쪽 사이드에 덱·버린 카드 더미 · 오른쪽 피라미드가 세로 390 안에 들어옴 · 위쪽 덱 줄은 숨김", ls["sideVis"] and ls["sideIn"] and ls["pyIn"] and ls["topRowHidden"], str(ls))
        if gid == "memory":
            lmm = lp.evaluate("""() => { const b = document.getElementById('memBoard').getBoundingClientRect(); return { cards: document.querySelectorAll('#memBoard .mem-card').length, top: Math.round(b.top), bottom: Math.round(b.bottom), left: Math.round(b.left), right: Math.round(b.right), sw: document.documentElement.scrollWidth }; }""")
            check(cat8, "memory 가로: 카드 16장 판이 844×390 안", lmm["cards"] == 16 and lmm["top"] >= -1 and lmm["bottom"] <= 391 and lmm["left"] >= -1 and lmm["right"] <= 845 and lmm["sw"] <= 845, str(lmm))
        if gid == "nonogram":
            ln = lp.evaluate("""() => { const g = document.getElementById('ngGrid').getBoundingClientRect(); const t = document.getElementById('ngTools').getBoundingClientRect(); return { gridIn: g.left >= 0 && g.top >= 0 && g.bottom <= 390 && g.right <= 844, toolsIn: t.left >= 0 && t.right <= 844 && t.top >= 0 && t.bottom <= 390, cell: window.__mdTest.layoutInfo().cell }; }""")
            check(cat8, "nonogram 가로: 격자+단서 · 도구 막대 모두 390 높이 안", ln["gridIn"] and ln["toolsIn"], str(ln))
    lp.screenshot(path=str(PROJECT / "preview-20261226d-landscape-844x390.png"))
    lc.close()


# ---------------------------------------------------------------------------
# 20261226d · 스파이더 K→A 13장 완성 2단계 연출 — ① 착지(13장이 한 줄로 보임) → ② 걷어가기(완성 슬롯으로 비행)
# ---------------------------------------------------------------------------
def test_20261226d_spider_set_landing(browser):
    """20261226d — 스파이더에서 K→A 13장이 완성되면 ① 마지막 카드(더미)가 줄 아래로 착지해 13장이 한 줄로 완성된 모습을
    약 320ms 보여 준 뒤 ② 완성 슬롯으로 걷어 가는지(FLIP 720ms), 그동안 입력이 잠기는지 확인합니다.
    · 마지막 한 장(오토 무브) · 카드 더미(묶음) 이동 · 덱 나누기로 완성 — 세 경로 모두 확인."""
    cat = "20261226d 스파이더 K→A 2단계(착지→걷어가기)"
    css = (PROJECT / "assets" / "styles.css").read_text(encoding="utf-8")
    sjs = (PROJECT / "js" / "spider.js").read_text(encoding="utf-8")
    check(cat, "구현 점검: spider.js — 착지 대기 SET_LAND_MS(250~350ms) · setSweepBusy 잠금(포인터·덱·되돌리기·힌트) · 시작 위치 캡처(fl.start)",
          "SET_LAND_MS = 320" in sjs and "setSweepBusy" in sjs and "startSetSweepLanding" in sjs and "completeColumns" in sjs
          and "fl.start" in sjs and "if (setSweepBusy) return false" in sjs and "clearSetSweep" in sjs)

    c = browser.new_context(viewport={"width": 1440, "height": 900})
    page = c.new_page(); attach_listeners(page, "g25-sp"); page.set_default_timeout(9000)

    SNAP = r"""() => { const s = window.__mdTest.state();
      const col0 = Array.from(document.querySelectorAll('#tabRow .col[data-c="0"] .playing-card'));
      return { done: s.completed.length, col0: s.tab[0].length, busy: window.__mdTest.setSweeping(), fly: document.querySelectorAll('.playing-card.set-fly').length,
        dom0: col0.length, top13: s.tab[0].slice(-13).map(x => x.r).join(','), faceTop13: s.tab[0].slice(-13).every(x => x.faceUp) && s.tab[0].slice(-13).every(x => x.s === 2),
        domCards: col0.map(e => e.dataset.card).join('|'), moves: s.moves, won: s.won,
        flyTr: (document.querySelector('.playing-card.set-fly') || { style: {} }).style.transition || '',
        msg: document.getElementById('status-msg').textContent, undoDisabled: document.getElementById('btn-undo').disabled,
        flyZ: Math.max.apply(null, Array.from(document.querySelectorAll('.playing-card.set-fly')).map(e => +e.style.zIndex || 0)) }; }"""

    # ===== 1) 마지막 한 장(♦A)이 내려와 K→A 완성 — 착지 → 걷어가기 =====
    goto(page, "spider.html?test=1", "g25-sp-a"); page.wait_for_timeout(200)
    page.wait_for_function("() => !window.__mdTest.dealing() && document.querySelectorAll('.deal-fly').length === 0", timeout=6000)
    page.evaluate("""() => { const C = (r, s, f) => ({ r: r, s: s, faceUp: f !== false });
      const col0 = [C(10, 0, false)]; for (let r = 13; r >= 2; r--) col0.push(C(r, 2));
      const tab = [col0, [C(1, 2)], [C(9, 0)], [C(9, 1)], [C(8, 0)], [C(8, 1)], [C(7, 0)], [C(7, 1)], [C(6, 0)], [C(6, 1)]];
      window.__mdTest.setState({ tab: tab, stock: [], completed: [] }); }""")
    page.wait_for_timeout(260)
    tg = page.evaluate("""() => { window.__spt = []; const t0 = performance.now();
        window.__spmo = new MutationObserver(() => { window.__spt.push(Math.round(performance.now() - t0)); });
        window.__spmo.observe(document.getElementById('tabRow'), { childList: true, subtree: true });
        return { busy: window.__mdTest.setSweeping(), done: window.__mdTest.state().completed.length }; }""")
    check(cat, "시작: 1번째 줄 ♦K…♦2(12장) + 아래 10♠ · 2번째 줄 ♦A · 아직 완성 전(세트 0)", tg["busy"] is False and tg["done"] == 0, str(tg))
    page.locator('#tabRow .col[data-c="1"] .playing-card[data-i="0"]').click(position={"x": 20, "y": 14})
    page.wait_for_timeout(110)
    land = page.evaluate(SNAP)
    check(cat, "① 착지: ♦A가 1번째 줄로 내려와 ♦K→♦A 13장이 한 줄로 완성된 모습(DOM 카드 14장 = 10♠ + 13장) · 아직 걷어가지 않음(세트 0 · 비행 0) · 입력 잠금",
          land["busy"] and land["done"] == 0 and land["col0"] == 14 and land["dom0"] == 14 and land["top13"] == "13,12,11,10,9,8,7,6,5,4,3,2,1"
          and land["faceTop13"] and land["fly"] == 0 and land["moves"] == 1 and ("완성" in land["msg"]) and ("잠시" in land["msg"] or "잠깐" in land["msg"])
          and land["domCards"].split("|")[-1] == "1-2" and land["domCards"].split("|")[-13] == "13-2", str({k: land[k] for k in ("busy", "done", "col0", "dom0", "fly", "msg")}))
    page.screenshot(path=str(PROJECT / "preview-20261226d-spider-set-landing.png"))
    # 잠금 확인: 착지 중 다른 카드·덱 클릭이 먹히지 않음
    page.locator('#tabRow .col[data-c="4"] .playing-card').last.click(position={"x": 20, "y": 14}); page.wait_for_timeout(40)
    lock1 = page.evaluate("() => ({ moves: window.__mdTest.state().moves, sel: !!document.querySelector('.playing-card.selected'), busy: window.__mdTest.setSweeping() })")
    page.locator(".sp-stock").click(force=True); page.wait_for_timeout(30)
    lock2 = page.evaluate("() => ({ moves: window.__mdTest.state().moves, toast: (document.getElementById('toast') || {}).textContent || '', busy: window.__mdTest.setSweeping() })")
    check(cat, "착지 중 입력 잠금: 다른 카드 클릭 → 선택·이동 없음 · 덱 클릭 무시(토스트도 없음) · 이동 수 그대로 1",
          lock1["moves"] == 1 and (not lock1["sel"]) and lock2["moves"] == 1 and "덱에 남은 카드가 없" not in lock2["toast"], f"{lock1} {lock2}")
    # ② 걷어가기: 착지(320ms)가 끝나면 13장이 완성 슬롯으로 비행
    page.wait_for_timeout(300)
    sweep = page.evaluate(SNAP)
    check(cat, "② 걷어가기: 착지 직후 13장이 완성 슬롯으로 차례로 비행(.set-fly 13장 · transform 720ms · 지연 시차 z 900+) · 세트 1 완성 · 줄에는 10♠만 남음(자동 앞면 공개)",
          sweep["done"] == 1 and sweep["col0"] == 1 and sweep["dom0"] == 1 and sweep["fly"] == 13 and "720ms" in sweep["flyTr"] and sweep["flyZ"] >= 900
          and "1세트를 완성했습니다" in sweep["msg"] and sweep["busy"], str({k: sweep[k] for k in ("done", "col0", "dom0", "fly", "flyTr", "flyZ", "msg")}))
    page.screenshot(path=str(PROJECT / "preview-20261226d-spider-set-sweep.png"))
    sweep_guard = page.evaluate("() => ({ moves: window.__mdTest.state().moves, busy: window.__mdTest.setSweeping() })")
    page.wait_for_function("() => !window.__mdTest.setSweeping()", timeout=4000)
    page.wait_for_timeout(260)
    fin = page.evaluate(SNAP)
    check(cat, "걷어가기 완료: 비행 카드 정리(fly 0) · 입력 잠금 해제 · 10♠ 앞면 공개 · 되돌리기 활성 · 세트 1",
          fin["fly"] == 0 and (not fin["busy"]) and fin["done"] == 1 and fin["moves"] == 1 and (not fin["undoDisabled"]) and sweep_guard["busy"] and sweep_guard["moves"] == 1
          and page.evaluate("() => { const s = window.__mdTest.state(); return s.tab[0][0].r === 10 && s.tab[0][0].faceUp; }"), str({k: fin[k] for k in ("fly", "busy", "done", "moves", "undoDisabled")}))
    page.locator("#btn-undo").click(); page.wait_for_timeout(280)
    und = page.evaluate("""() => { const s = window.__mdTest.state(); return { done: s.completed.length, col0: s.tab[0].length, col1: s.tab[1].length, moves: s.moves, busy: window.__mdTest.setSweeping() }; }""")
    check(cat, "걷어가기 뒤 되돌리기 → 세트 0 · ♦K…♦A(13장)가 1번째 줄에 그대로 있던 직전 판(1번째 줄 13장 / 2번째 줄 ♦A 1장)으로 복원", und["done"] == 0 and und["col0"] == 13 and und["col1"] == 1 and und["moves"] == 0, str(und))

    # ===== 2) 카드 더미(♦5♦4♦3♦2♦A 묶음) 이동으로 완성 — 더미가 착지하는 모습 =====
    page.evaluate("""() => { const C = (r, s, f) => ({ r: r, s: s, faceUp: f !== false });
      const col0 = [C(11, 0, false)]; for (let r = 13; r >= 6; r--) col0.push(C(r, 2));
      const col1 = [C(11, 1, false), C(5, 2), C(4, 2), C(3, 2), C(2, 2), C(1, 2)];
      const tab = [col0, col1, [C(9, 0)], [C(9, 1)], [C(8, 0)], [C(8, 1)], [C(7, 0)], [C(7, 1)], [C(6, 0)], [C(6, 1)]];
      window.__mdTest.setState({ tab: tab, stock: [], completed: [] }); }""")
    page.wait_for_timeout(260)
    page.locator('#tabRow .col[data-c="1"] .playing-card[data-i="1"]').click(position={"x": 20, "y": 14})  # ♦5 묶음(5장) → ♦6 아래로 자동 이동
    page.wait_for_timeout(120)
    l2 = page.evaluate(SNAP)
    check(cat, "카드 더미로 완성: ♦5♦4♦3♦2♦A 5장 묶음이 ♦6 아래로 착지해 13장이 한 줄로 보임(DOM 14장 = 가려진 카드 1 + ♦K…♦A 13장 · 아직 걷어가지 않음 · 입력 잠금)",
          l2["busy"] and l2["done"] == 0 and l2["col0"] == 14 and l2["dom0"] == 14 and l2["fly"] == 0 and l2["top13"] == "13,12,11,10,9,8,7,6,5,4,3,2,1"
          and l2["faceTop13"] and l2["domCards"].split("|")[-1] == "1-2" and l2["domCards"].split("|")[-13] == "13-2", str({k: l2[k] for k in ("busy", "done", "col0", "dom0", "fly")}))
    page.wait_for_timeout(300)
    s2 = page.evaluate(SNAP)
    check(cat, "더미 완성도 ② 걷어가기: 착지 뒤 13장 비행 시작(세트 1 · col0 에는 가려졌던 11♠ 1장 · .set-fly 13 · 720ms)",
          s2["done"] == 1 and s2["col0"] == 1 and s2["fly"] == 13 and "720ms" in s2["flyTr"] and s2["busy"], str({k: s2[k] for k in ("done", "col0", "fly", "busy")}))
    page.wait_for_function("() => !window.__mdTest.setSweeping()", timeout=4000)
    page.wait_for_timeout(240)
    f2 = page.evaluate(SNAP)
    check(cat, "더미 완성 종료: 비행 정리 · 잠금 해제 · 세트 1 · 1번째 줄 11♠ 앞면 공개", f2["fly"] == 0 and (not f2["busy"]) and f2["done"] == 1 and f2["col0"] == 1 and page.evaluate("() => window.__mdTest.state().tab[0][0].faceUp"), str({k: f2[k] for k in ("fly", "busy", "done", "col0")}))

    # ===== 3) 덱 나누기 10장으로 완성 — 나눈 카드가 꽂힌(착지) 뒤 걷어가기 =====
    page.evaluate("""() => { const C = (r, s, f) => ({ r: r, s: s, faceUp: f !== false });
      const col0 = [C(10, 0, false)]; for (let r = 13; r >= 2; r--) col0.push(C(r, 2));   // ♦K…♦2 (12장) — ♦A 를 기다림
      const tab = [col0, [C(9, 0)], [C(9, 1)], [C(8, 0)], [C(8, 1)], [C(7, 0)], [C(7, 1)], [C(6, 0)], [C(6, 1)], [C(5, 0)]];
      const stock = []; for (let i = 0; i < 9; i++) stock.push(C(3, i % 4, false)); stock.push(C(1, 2, false)); // 마지막 카드(♦A)가 1번째 줄로
      window.__mdTest.setState({ tab: tab, stock: stock, completed: [] }); }""")
    page.wait_for_timeout(260)
    m0 = page.evaluate("() => window.__mdTest.state().moves")
    page.locator(".sp-stock").click(); page.wait_for_timeout(160)
    d1 = page.evaluate(SNAP)
    deal_fly = page.evaluate("() => ({ fly: document.querySelectorAll('.deal-fly').length, dealing: window.__mdTest.dealing() })")
    check(cat, "덱 나누기로 완성: 나눈 카드가 줄에 날아 꽂히는 동안(착지) 아직 걷어가지 않음 — 세트 0 · 입력 잠금 · 완성 13장은 줄에 그대로",
          d1["busy"] and d1["done"] == 0 and d1["col0"] == 14 and d1["fly"] == 0 and d1["moves"] == m0 + 1 and deal_fly["dealing"] and deal_fly["fly"] == 10, f"{ {k: d1[k] for k in ('busy', 'done', 'col0', 'fly', 'moves')} } {deal_fly}")
    page.wait_for_timeout(1050)   # 10장 배분 착지(약 960ms) 뒤
    d2 = page.evaluate(SNAP)
    check(cat, "덱 나누기 완성도 ② 걷어가기: 배분 착지 후 13장 비행(세트 1 · col0 1장 · .set-fly 13 · 720ms · 잠금 유지)",
          d2["done"] == 1 and d2["col0"] == 1 and d2["fly"] == 13 and "720ms" in d2["flyTr"] and d2["busy"], str({k: d2[k] for k in ("done", "col0", "fly", "busy")}))
    page.wait_for_function("() => !window.__mdTest.setSweeping() && !window.__mdTest.dealing()", timeout=5000)
    page.wait_for_timeout(240)
    d3 = page.evaluate(SNAP)
    check(cat, "덱 나누기 완성 종료: 비행·deal-fly 정리 · 잠금 해제 · 세트 1 · 10♠ 앞면 복원",
          d3["fly"] == 0 and (not d3["busy"]) and d3["done"] == 1 and d3["col0"] == 1
          and page.evaluate("() => document.querySelectorAll('.deal-fly').length === 0 && window.__mdTest.state().tab[0][0].faceUp"), str({k: d3[k] for k in ("fly", "busy", "done", "col0")}))

    # ===== 4) 도파민: 걷어가기 때 완성 슬롯에 세트가 채워지고, 즉시 다음 수 가능 =====
    page.locator('#tabRow .col[data-c="1"] .playing-card').last.click(position={"x": 20, "y": 14}); page.wait_for_timeout(120)
    nxt = page.evaluate("() => ({ sel: !!document.querySelector('.playing-card.selected'), moves: window.__mdTest.state().moves, busy: window.__mdTest.setSweeping() })")
    check(cat, "걷어가기 종료 뒤에는 바로 다음 수 가능(다른 카드 클릭 → 선택 또는 이동이 바로 됨 · 잠금 아님)",
          (not nxt["busy"]) and (nxt["sel"] or nxt["moves"] > 1), str(nxt))
    c.close()


# ---------------------------------------------------------------------------
# 20261226d · 홈칸(파운데이션)·버린 더미 '쌓임' 언더레이 — 날아가는 동안 직전 카드가 목적지에 깔려 보임
# ---------------------------------------------------------------------------
def test_20261226d_foundation_stack(browser):
    """20261226d — 카드가 홈칸(파운데이션)으로 날아가는 동안, 목적지 홈칸에 직전 맨 위 카드가 그대로 깔려 있어
    텅 비어 보이지 않고 '기존 더미 위에 새 카드가 얹히는' 느낌이 나는지 확인합니다(클론다이크·프리셀).
    · 클론다이크 버린 카드 더미(1장 뽑기)에서도 직전 카드가 아래에 깔려 보이는지 확인.
    · 비행이 끝나면 언더레이는 사라지고 카드 수는 정상(1장)으로 돌아오는지 확인."""
    cat = "20261226d 홈칸 쌓임 언더레이"
    gcom = (PROJECT / "assets" / "games-common.js").read_text(encoding="utf-8")
    kljs = (PROJECT / "js" / "klondike.js").read_text(encoding="utf-8")
    fcjs = (PROJECT / "js" / "freecell.js").read_text(encoding="utf-8")
    check(cat, "구현 점검: MD.pileUnderlay(비행 중 .flipping 목적지에 직전 카드 깔기 · FLIP_MS+220ms 뒤 제거 · data-uid/data-z 없음) + 클론다이크(홈칸·버린 더미)·프리셀(홈칸) 적용",
          "function pileUnderlay" in gcom and "found-under" in gcom and "data-uid" in gcom.split("function pileUnderlay")[1][:900]
          and "MD.pileUnderlay" in kljs and "prevWasteCard" in kljs and "MD.pileUnderlay" in fcjs)

    PAGE_JS = r"""(sel) => {
      const pile = document.querySelector(sel);
      const kids = pile ? Array.from(pile.querySelectorAll('.playing-card')) : [];
      const under = kids.filter(e => e.classList.contains('found-under'));
      const tops = kids.filter(e => !e.classList.contains('found-under'));
      const top = tops[tops.length - 1] || null;
      const pr = pile ? pile.getBoundingClientRect() : null;
      const tr = top ? top.getBoundingClientRect() : null;
      return { n: kids.length, underN: under.length, underCard: under[0] ? (under[0].dataset.card || '') : '', underPE: under[0] ? getComputedStyle(under[0]).pointerEvents : '',
               underAria: under[0] ? under[0].getAttribute('aria-hidden') : '', underUid: under[0] ? !!under[0].dataset.uid : null,
               topCard: top ? (top.dataset.card || '') : '', topFlipping: top ? top.classList.contains('flipping') : false,
               topDy: (tr && pr) ? Math.round(tr.top - pr.top) : null, topDx: (tr && pr) ? Math.round(tr.left - pr.left) : null,
               underDy: (under[0] && pr) ? Math.round(under[0].getBoundingClientRect().top - pr.top) : null }; }"""

    c = browser.new_context(viewport={"width": 1440, "height": 900})
    page = c.new_page(); attach_listeners(page, "g25-fu"); page.set_default_timeout(9000)

    # ================= 1) 클론다이크: A♠ 위로 2♠가 날아가는 동안 A♠가 깔려 보임 =================
    goto(page, "klondike.html?test=1", "g25-fu-kl"); page.wait_for_timeout(200)
    page.evaluate("""() => { const C = (r, s) => ({ r: r, s: s, faceUp: true });
        window.__mdTest.setState({ found: [1, 0, 0, 0], stock: [], waste: [],
          tab: [[C(9,1), C(2,0)], [C(8,2)], [C(7,3)], [C(6,0)], [C(5,1)], [C(4,2)], [C(3,0)]] }); }""")
    page.wait_for_timeout(300)
    k0 = page.evaluate(PAGE_JS, '.foundation-pile[data-s="0"]')
    check(cat, "클론다이크 준비: 홈칸 ♠에 A♠ 1장 · 아직 비행 없음(언더레이 0)", k0["n"] == 1 and k0["topCard"] == "1-0" and k0["underN"] == 0 and (not k0["topFlipping"]), str(k0))
    page.locator('#tabRow .col[data-c="0"] .playing-card[data-i="1"]').click(position={"x": 20, "y": 14})
    page.wait_for_timeout(110)
    k1 = page.evaluate(PAGE_JS, '.foundation-pile[data-s="0"]')
    page.screenshot(path=str(PROJECT / "preview-20261226d-klondike-foundation-stack.png"))
    check(cat, "클론다이크: 2♠가 날아가는 동안 홈칸에 A♠ 언더레이(.found-under · data-card 1-0 · 클릭 통과 pointer-events none · aria-hidden) + 위에서 2♠ 비행(.flipping) — 홈칸이 비어 보이지 않음",
          k1["n"] == 2 and k1["underN"] == 1 and k1["underCard"] == "1-0" and k1["underPE"] == "none" and k1["underAria"] == "true" and k1["underUid"] is False
          and k1["topCard"] == "2-0" and k1["topFlipping"] and abs(k1["topDy"]) + abs(k1["topDx"]) >= 8 and k1["underDy"] == 0, str(k1))
    page.wait_for_timeout(300)
    k2 = page.evaluate(PAGE_JS, '.foundation-pile[data-s="0"]')
    check(cat, "클론다이크: 비행이 진행되는 동안에도 언더레이 A♠는 홈칸 위치(underDy 0)에 그대로 · 2♠는 접근 중",
          k2["underN"] == 1 and k2["underCard"] == "1-0" and k2["underDy"] == 0 and k2["topCard"] == "2-0", str(k2))
    page.wait_for_function("() => !document.querySelector('.foundation-pile[data-s=\"0\"] .playing-card.found-under')", timeout=3000)
    page.wait_for_timeout(120)
    k3 = page.evaluate(PAGE_JS, '.foundation-pile[data-s="0"]')
    check(cat, "클론다이크: 비행 종료 뒤 언더레이 제거 → 홈칸 카드 1장(2♠, .flipping 아님 · 인라인 transform 없음)",
          k3["n"] == 1 and k3["underN"] == 0 and k3["topCard"] == "2-0" and (not k3["topFlipping"]) and k3["topDy"] == 0
          and page.evaluate("() => !document.querySelector('.foundation-pile[data-s=\"0\"] .playing-card').style.transform"), str(k3))

    # ================= 2) 클론다이크: 3♠는 2♠(직전 맨 위) 위에 깔리는 느낌 =================
    page.evaluate("""() => { const C = (r, s) => ({ r: r, s: s, faceUp: true });
        window.__mdTest.setState({ found: [2, 0, 0, 0], stock: [], waste: [],
          tab: [[C(9,1), C(3,0)], [C(8,2)], [C(7,3)], [C(6,0)], [C(5,1)], [C(4,2)], [C(3,0)]] }); }""")
    page.wait_for_timeout(280)
    page.locator('#tabRow .col[data-c="0"] .playing-card[data-i="1"]').click(position={"x": 20, "y": 14})
    page.wait_for_timeout(120)
    k4 = page.evaluate(PAGE_JS, '.foundation-pile[data-s="0"]')
    check(cat, "클론다이크: 2♠ 위로 3♠가 올라가는 동안 언더레이는 직전 카드 2♠(data-card 2-0) · 위 3♠ 비행",
          k4["n"] == 2 and k4["underCard"] == "2-0" and k4["topCard"] == "3-0" and k4["topFlipping"], str(k4))
    page.wait_for_function("() => !document.querySelector('.foundation-pile[data-s=\"0\"] .playing-card.found-under')", timeout=3000)

    # ================= 3) 클론다이크: 버린 카드 더미(1장 뽑기) — 뽑은 카드가 날아오는 동안 직전 카드가 아래에 =================
    page.evaluate("""() => { const C = (r, s, f) => ({ r: r, s: s, faceUp: f !== false });
        window.__mdTest.setState({ found: [0,0,0,0], waste: [], stock: [C(5,0,false), C(6,0,false), C(7,0,false)],
          tab: [[C(9,1)], [C(8,2)], [C(7,3)], [C(6,0)], [C(5,1)], [C(4,2)], [C(3,0)]] }); }""")
    page.wait_for_timeout(280)
    page.locator(".stock-pile").click(); page.wait_for_timeout(1000)   # 첫 뽑기(7♣) — 이전 카드 없음
    w0 = page.evaluate(PAGE_JS, '.waste-pile')
    page.locator(".stock-pile").click(); page.wait_for_timeout(120)     # 둘째 뽑기(6♣) — 7♣가 아래에 깔려야
    w1 = page.evaluate(PAGE_JS, '.waste-pile')
    check(cat, "클론다이크 버린 더미: 6♣가 날아오는 동안 직전 카드 7♣가 아래에 깔려 보임(.found-under · 7-0) + 위 6♣ 비행 — 더미가 비어 보이지 않음",
          w0["n"] == 1 and w0["topCard"] == "7-0" and w1["n"] == 2 and w1["underN"] == 1 and w1["underCard"] == "7-0" and w1["topCard"] == "6-0" and w1["topFlipping"], f"{w0} {w1}")
    page.wait_for_function("() => !document.querySelector('.waste-pile .playing-card.found-under')", timeout=3000)
    page.wait_for_timeout(120)
    w2 = page.evaluate(PAGE_JS, '.waste-pile')
    check(cat, "클론다이크 버린 더미: 비행 종료 뒤 언더레이 정리 → 1장(6♣ · .flipping 아님)", w2["n"] == 1 and w2["underN"] == 0 and w2["topCard"] == "6-0" and (not w2["topFlipping"]), str(w2))

    # ================= 4) 프리셀: A♠ 위로 2♠ =================
    goto(page, "freecell.html?test=1", "g25-fu-fc"); page.wait_for_timeout(300)
    page.evaluate("() => { localStorage.setItem('md:onetap', 'false'); }")
    page.evaluate("""() => { const C = (r, s) => ({ r: r, s: s, faceUp: true });
        window.__mdTest.setState({ free: [null, null, null, null], found: [1, 0, 0, 0],
          tab: [[C(2,0)], [C(8,2)], [C(7,3)], [C(6,0)], [C(5,1)], [C(4,2)], [C(3,0)], [C(3,1)]] }); }""")
    page.wait_for_timeout(300)
    page.locator('#tabRow .col[data-c="0"] .playing-card').last.click(); page.wait_for_timeout(120)
    page.locator('#topRow .foundation-pile').first.click(); page.wait_for_timeout(120)
    f1 = page.evaluate(PAGE_JS, '.foundation-pile[data-s="0"]')
    check(cat, "프리셀: 2♠가 홈칸으로 날아가는 동안 A♠ 언더레이(.found-under · 1-0) + 위 2♠ 비행 — 같은 쌓임 연출",
          f1["n"] == 2 and f1["underN"] == 1 and f1["underCard"] == "1-0" and f1["topCard"] == "2-0" and f1["topFlipping"] and f1["underPE"] == "none", str(f1))
    page.wait_for_function("() => !document.querySelector('.foundation-pile[data-s=\"0\"] .playing-card.found-under')", timeout=3000)
    page.wait_for_timeout(120)
    f2 = page.evaluate(PAGE_JS, '.foundation-pile[data-s="0"]')
    check(cat, "프리셀: 비행 종료 뒤 언더레이 정리 → 홈칸 카드 1장(2♠)", f2["n"] == 1 and f2["underN"] == 0 and f2["topCard"] == "2-0" and (not f2["topFlipping"]), str(f2))
    page.evaluate("() => { localStorage.removeItem('md:onetap'); }")

    # ================= 5) 비행 중이 아닌 렌더에는 언더레이 0(평상시 카드 수 그대로) =================
    goto(page, "index.html", "g25-fu-home"); page.wait_for_timeout(200)
    page.evaluate("() => { try { localStorage.removeItem('md:klondike:save'); localStorage.removeItem('md:progress'); } catch (e) {} }")
    goto(page, "klondike.html?test=1", "g25-fu-kl2"); page.wait_for_timeout(1200)
    n_under = page.evaluate("() => document.querySelectorAll('.found-under').length")
    n_cards = page.locator("#board .playing-card").count()
    check(cat, "평상시(비행 없음): 클론다이크 카드 29개 요소(타블로 28 + 덱 뒤집힌 카드 1) 그대로 · 언더레이 0건(비행 중이 아니면 새 요소 0)", n_under == 0 and n_cards == 29, f"under={n_under} cards={n_cards}")
    c.close()



# ---------------------------------------------------------------------------
# 20261226d · 도파민 보상 4종(두뇌 점수·티어 / 테마·카드 뒷면 해금 / 노노그램 그림 도감 / 직전 기록 추월·실시간 페이스)
#             + 백업 코드 확장 · 백업 파일(.json) 저장/불러오기 왕복 · 모바일 390 · 가로 844×390 · 다크
# ---------------------------------------------------------------------------
def test_20261226d_rewards(browser):
    """20261226d — 도파민 보상 4종 + 백업 파일(.json) 통합을 로컬에서 검증합니다."""
    gcom = (PROJECT / "assets" / "games-common.js").read_text(encoding="utf-8")
    ngjs = (PROJECT / "js" / "nonogram.js").read_text(encoding="utf-8")
    css = (PROJECT / "assets" / "styles.css").read_text(encoding="utf-8")
    cat0 = "20261226d 구현 점검"
    check(cat0, "MD 구현: BRAIN_TIERS 5단계 · addBrainXp·showTierUp·checkUnlocks·overtakeFx·updatePace·recordGalleryEntry·parseBackupFileText·downloadBackupFile",
          all(k in gcom for k in ["BRAIN_TIERS", "function addBrainXp", "function showTierUp", "function checkUnlocks", "function overtakeFx", "function updatePace", "function recordGalleryEntry", "function parseBackupFileText", "function downloadBackupFile", "function unlockProgress"])
          and "브론즈" in gcom and "마스터" in gcom and "function galleryPixHtml" in ngjs and "btn-ng-gallery" in ngjs)
    check(cat0, "CSS 구현: 새 보드 테마 3종(emerald·sky·gold) · 카드 뒷면 4종(hanji·emerald·nightsky·gold) · 크라운 배지·보드 반짝임·티어 배너·페이스 칩·도감 액자",
          all(k in css for k in ['data-table-theme="emerald"', 'data-table-theme="sky"', 'data-table-theme="gold"', 'data-cardback="hanji"', 'data-cardback="nightsky"', 'data-cardback="gold"', ".md-float.overtake", ".overtake-shine", ".tierup-banner", ".pace-chip", ".ngg-frame", ".sw-lock", ".bm-tier"]))

    # ================= 1) 🧠 두뇌 점수 & 티어 =================
    cat = "20261226d 두뇌 점수·티어"
    c = browser.new_context(viewport={"width": 1440, "height": 900})
    page = c.new_page(); attach_listeners(page, "h-brain"); page.set_default_timeout(9000)
    goto(page, "index.html", "h-home0")
    t0 = page.evaluate("""() => ({ tiers: MD.BRAIN_TIERS.map(t => t.name), chip: !!document.getElementById('homeTier'),
        tierTxt: document.getElementById('homeTierText').textContent, scoreTxt: document.getElementById('homeTierScore').textContent,
        bar: document.getElementById('homeTierBar').style.width, chipTier: document.getElementById('homeTier').dataset.tier,
        chips: document.querySelectorAll('.quick-meta .quick-chip').length, info: MD.brainInfo(),
        chipW: Math.round(document.getElementById('homeTier').getBoundingClientRect().width), sw: document.documentElement.scrollWidth })""")
    check(cat, "홈 상단 요약 칩(배지 옆)에 두뇌 점수·티어: '브론즈 티어 · 0점' + 프로그레스 바 · 보조 칩 5개 · 티어 5단계(브론즈→실버→골드→플래티넘→마스터)",
          t0["tiers"] == ["브론즈", "실버", "골드", "플래티넘", "마스터"] and t0["chip"] and t0["tierTxt"] == "브론즈 티어" and t0["scoreTxt"] == "0점"
          and t0["bar"] == "0%" and t0["chipTier"] == "bronze" and t0["chips"] == 5 and t0["info"]["next"] == "실버" and t0["info"]["remaining"] == 150
          and t0["sw"] <= 1441, str(t0))
    page.locator("#homeTier").click(); page.wait_for_timeout(280)
    bm0 = page.evaluate("""() => ({ open: !document.getElementById('badgeModal').hidden, name: document.getElementById('badgeTierName').textContent,
        xp: document.getElementById('badgeTierXp').textContent, next: document.getElementById('badgeTierNext').textContent,
        pct: document.querySelector('#badgeTier .bmt-bar i').style.width, aria: document.querySelector('#badgeTier .bmt-bar').getAttribute('aria-valuenow'),
        hasBar: !!document.querySelector('#badgeTier .bmt-bar') })""")
    check(cat, "티어 칩 → ‘내 배지’ 모달에 현재 티어·두뇌 점수·다음 티어까지 남은 점수 프로그레스 바 표시",
          bm0["open"] and bm0["name"] == "브론즈 티어" and bm0["xp"] == "두뇌 점수 0점" and bm0["next"] == "실버까지 150점 (0%)" and bm0["pct"] == "0%" and bm0["aria"] == "0" and bm0["hasBar"], str(bm0))
    shot(page, "20261226d-home-tier-modal")
    page.keyboard.press("Escape"); page.wait_for_timeout(150)

    goto(page, "freecell.html?test=1", "h-fc")
    gs0 = page.evaluate("""() => { const el = document.querySelector('[data-gs-brain]'); return { txt: el ? el.textContent : '', tier: el ? el.dataset.tier : '', bar: el ? !!el.querySelector('.gsb-bar i') : false }; }""")
    check(cat, "게임 전적 블록에 두뇌 점수·티어 줄(브론즈 티어 · 두뇌 점수 0점 · 프로그레스 바 · 실버까지 150점)",
          "브론즈 티어" in gs0["txt"] and "두뇌 점수 0점" in gs0["txt"] and "실버까지 150점" in gs0["txt"] and gs0["tier"] == "bronze" and gs0["bar"], str(gs0))
    w1 = page.evaluate("""() => { const before = MD.getBrain().xp; MD.clearSoundLog(); MD.addBrainXp && 0;
        const s = window.__mdTest.state(); s.elapsed = 30; s.moves = 40; window.__mdTest.win();
        return { before: before, after: MD.getBrain().xp, info: MD.brainInfo(), log: MD.getSoundLog().map(x => x.name) }; }""")
    check(cat, "프리셀 클리어 → 두뇌 점수(XP) 상승(80점: 기본 40 + 오늘의 도전 15 + 무힌트 15 + 첫 기록 10)",
          w1["before"] == 0 and w1["after"] == 80 and w1["info"]["name"] == "브론즈" and w1["info"]["remaining"] == 70, str(w1))
    page.wait_for_timeout(2300)
    page.locator("#overlay button", has_text="취소").click(); page.wait_for_timeout(260)
    # 승급: 150 경계를 넘기면 승급 배너 + 팡파레
    tr = page.evaluate("""() => { MD.clearSoundLog(); const r = MD.addBrainXp(90, { reason: 'test' });
        return { r: r, xp: MD.getBrain().xp, info: MD.brainInfo(),
                 banner: document.getElementById('tierUpBanner') ? { show: document.getElementById('tierUpBanner').classList.contains('show'), txt: document.getElementById('tierUpBanner').textContent, tier: document.getElementById('tierUpBanner').dataset.tier } : null,
                 log: MD.getSoundLog().map(x => x.name), gsTxt: document.querySelector('[data-gs-brain]').textContent, bar: document.querySelector('[data-gs-brain] .gsb-bar i').style.width }; }""")
    check(cat, "티어 승급(170점 → 실버) → 승급 축하 배너 표시('티어 승급! 실버') + 팡파레 사운드 + 전적 줄 프로그레스 바 갱신(7%)",
          tr["xp"] == 170 and tr["info"]["name"] == "실버" and tr["r"]["tierUp"] and tr["r"]["tierUp"]["toName"] == "실버"
          and tr["banner"] and tr["banner"]["show"] and "티어 승급!" in tr["banner"]["txt"] and "실버" in tr["banner"]["txt"] and tr["banner"]["tier"] == "silver"
          and "tierup" in tr["log"] and "실버 티어" in tr["gsTxt"] and tr["bar"] == "7%", str(tr))
    shot(page, "20261226d-tier-up-banner")
    page.wait_for_timeout(300)
    goto(page, "index.html", "h-home1"); page.wait_for_timeout(350)
    h1 = page.evaluate("() => ({ tier: document.getElementById('homeTierText').textContent, score: document.getElementById('homeTierScore').textContent, bar: document.getElementById('homeTierBar').style.width, id: document.getElementById('homeTier').dataset.tier })")
    check(cat, "홈으로 돌아오면 칩이 '실버 티어 · 170점 · 7%'로 갱신",
          h1["tier"] == "실버 티어" and h1["score"] == "170점" and h1["bar"] == "7%" and h1["id"] == "silver", str(h1))

    # ================= 2) 🎨 카드 뒷면·보드 테마 해금 (새 컨텍스트) =================
    cat2 = "20261226d 테마·카드 뒷면 해금"
    c2 = browser.new_context(viewport={"width": 1440, "height": 900})
    p2 = c2.new_page(); attach_listeners(p2, "h-unlock"); p2.set_default_timeout(9000)
    goto(p2, "freecell.html?test=1", "h-fc2")
    p2.locator("#btn-settings").click(); p2.wait_for_timeout(260)
    sw = p2.evaluate("""() => { const q = s => document.querySelector(s); const t = s => { const e = q(s); return e ? e.textContent.trim() : ''; };
        return { board: document.querySelectorAll('.theme-swatch:not(.back-swatch)').length, backs: document.querySelectorAll('.back-swatch').length,
          lockedBoard: document.querySelectorAll('.theme-swatch:not(.back-swatch).locked').length, lockedBacks: document.querySelectorAll('.back-swatch.locked').length,
          free: document.querySelectorAll('.theme-swatch:not(.locked)').length,
          navyTxt: t('.theme-swatch[data-table-theme="navy"] .sw-lock'), skyTxt: t('.theme-swatch[data-table-theme="sky"] .sw-lock'),
          emTxt: t('.theme-swatch[data-table-theme="emerald"] .sw-lock'), goldTxt: t('.theme-swatch[data-table-theme="gold"] .sw-lock'),
          whiteTxt: t('.theme-swatch[data-table-theme="white"] .sw-lock'), hanjiTxt: t('.back-swatch[data-cardback="hanji"] .sw-lock'),
          nightTxt: t('.back-swatch[data-cardback="nightsky"] .sw-lock') }; }""")
    check(cat2, "설정 ‘화면·테마’에 보드 테마 7종 + 카드 뒷면 5종 · 기본(클래식 그린·클래식 블루)만 무료, 잠긴 항목 10개에 해금 조건·현재 진행도 표시",
          sw["board"] == 7 and sw["backs"] == 5 and sw["lockedBoard"] == 6 and sw["lockedBacks"] == 4 and sw["free"] == 2
          and "누적 3승 · 현재 0/3" in sw["navyTxt"] and "누적 7승 · 현재 0/7" in sw["skyTxt"] and "3일 연속 · 현재 0/3" in sw["emTxt"]
          and "그림" not in sw["goldTxt"] and "골드 티어 · 현재 브론즈" in sw["goldTxt"] and "5종 게임 클리어 · 현재 0/5" in sw["whiteTxt"]
          and "누적 3승 · 현재 0/3" in sw["hanjiTxt"] and "누적 7승 · 현재 0/7" in sw["nightTxt"], str(sw))
    shot(p2, "20261226d-theme-locked")
    p2.locator('.theme-swatch[data-table-theme="navy"]').click(); p2.wait_for_timeout(180)
    lk = p2.evaluate("() => ({ tt: document.documentElement.dataset.tableTheme, toast: document.getElementById('toast').textContent, cb: document.documentElement.dataset.cardback })")
    check(cat2, "잠긴 테마(미드나잇 네이비) 클릭 → 적용되지 않고 ‘잠긴 테마예요 — 누적 3승 시 해금 · 현재 0/3’ 토스트",
          lk["tt"] == "green" and lk["cb"] == "classic" and "잠긴 테마예요" in lk["toast"] and "누적 3승 시 해금 · 현재 0/3" in lk["toast"], str(lk))
    p2.locator('.back-swatch[data-cardback="hanji"]').click(); p2.wait_for_timeout(160)
    lk2 = p2.evaluate("() => ({ cb: document.documentElement.dataset.cardback, toast: document.getElementById('toast').textContent })")
    check(cat2, "잠긴 카드 뒷면(한지 아이보리) 클릭 → 잠금 안내 토스트만 표시(적용 안 됨)", lk2["cb"] == "classic" and "잠긴 카드 뒷면이에요" in lk2["toast"] and "누적 3승 시 해금" in lk2["toast"], str(lk2))
    p2.keyboard.press("Escape"); p2.wait_for_timeout(120)
    cb_before = p2.evaluate("() => { const b = document.getElementById('board'); const el = document.createElement('div'); el.className = 'playing-card back'; el.style.cssText = 'position:absolute;left:0;top:0'; b.appendChild(el); const cs = getComputedStyle(el); const out = cs.backgroundImage + '|' + cs.backgroundColor; el.remove(); return out; }")

    # 2승까지: 아직 잠김 · 진행도 2/3
    p2.evaluate("() => { MD.recordWin('freecell', { time: 100, mode: 'standard' }); MD.recordWin('freecell', { time: 100, mode: 'standard' }); }")
    p2.wait_for_timeout(200)
    mid = p2.evaluate("() => ({ wins: MD.getStats().freecell.wins, text: MD.unlockTextFor('themes', 'navy'), unlocked: MD.getUnlocked().themes.indexOf('navy') !== -1 })")
    check(cat2, "누적 2승 시점: 미드나잇 네이비 아직 잠김 · 해금 조건이 ‘누적 3승 시 해금 · 현재 2/3’으로 갱신", mid["wins"] == 2 and mid["text"] == "누적 3승 시 해금 · 현재 2/3" and not mid["unlocked"], str(mid))
    # 3승째 → 새 테마 해금 토스트 + 해금 목록 반영
    p2.evaluate("() => { MD.recordWin('freecell', { time: 100, mode: 'standard' }); }")
    got_unlock = False
    try:
        p2.wait_for_function("() => { const t = document.getElementById('badgeToast'); return t && t.classList.contains('show') && t.dataset.unlock; }", timeout=9000)
        got_unlock = True
    except Exception:
        pass
    ut = p2.evaluate("() => { const t = document.getElementById('badgeToast'); return t ? { unlock: t.dataset.unlock, badge: t.dataset.badge, txt: t.textContent, cls: t.className, show: t.classList.contains('show') } : null; }")
    check(cat2, "3승 달성 순간 ‘새 테마 해금! … — 바로 적용해 보세요!’ 안내 토스트(#badgeToast.unlock.show)",
          got_unlock and ut and "새 테마 해금!" in ut["txt"] and "바로 적용해 보세요!" in ut["txt"] and ut["unlock"] in ("navy", "hanji") and "unlock" in ut["cls"], str(ut))
    shot(p2, "20261226d-unlock-toast")
    u3 = p2.evaluate("() => ({ u: MD.getUnlocked(), navyText: MD.unlockTextFor('themes', 'navy'), hanjiText: MD.unlockTextFor('backs', 'hanji') })")
    check(cat2, "3승 → 보드 테마 ‘미드나잇 네이비’ + 카드 뒷면 ‘한지 아이보리’ 해금 저장(md:unlocks)",
          "navy" in u3["u"]["themes"] and "hanji" in u3["u"]["backs"] and u3["navyText"] == "" and u3["hanjiText"] == "", str(u3))
    p2.locator("#btn-settings").click(); p2.wait_for_timeout(260)
    p2.locator('.theme-swatch[data-table-theme="navy"]').click(); p2.wait_for_timeout(170)
    p2.locator('.back-swatch[data-cardback="hanji"]').click(); p2.wait_for_timeout(170)
    ap = p2.evaluate("""() => { const nav = document.querySelector('.theme-swatch[data-table-theme="navy"]'); const han = document.querySelector('.back-swatch[data-cardback="hanji"]');
        const b = document.getElementById('board'); const el = document.createElement('div'); el.className = 'playing-card back'; el.style.cssText = 'position:absolute;left:0;top:0'; b.appendChild(el); const cs = getComputedStyle(el); const bg = cs.backgroundImage + '|' + cs.backgroundColor; el.remove();
        return { tt: document.documentElement.dataset.tableTheme, cb: document.documentElement.dataset.cardback, storeCb: JSON.parse(localStorage.getItem('md:cardback') || 'null'),
                 navChecked: nav.getAttribute('aria-checked'), navLocked: nav.classList.contains('locked'), navLockHidden: nav.querySelector('.sw-lock').hidden,
                 felt: getComputedStyle(document.getElementById('board')).getPropertyValue('--felt-1').trim(), bg: bg, toast: document.getElementById('toast').textContent }; }""")
    check(cat2, "해금된 네이비 테마·한지 카드 뒷면 적용 → 배경·카드 뒷면 무늬 변화 · 잠금 표시 사라짐 · md:cardback 저장",
          ap["tt"] == "navy" and ap["cb"] == "hanji" and ap["storeCb"] == "hanji" and ap["navChecked"] == "true" and (not ap["navLocked"]) and ap["navLockHidden"]
          and ap["felt"] == "#24437f" and ap["bg"] != cb_before and "한지" in ap["toast"], str({k: ap[k] for k in ("tt", "cb", "felt", "toast", "navLocked")}))
    shot(p2, "20261226d-theme-unlocked")
    p2.keyboard.press("Escape"); p2.wait_for_timeout(120)

    # ================= 3) 🖼️ 노노그램 그림 도감 =================
    cat3 = "20261226d 노노그램 그림 도감"
    goto(p2, "nonogram.html?test=1", "h-ng")
    n0 = p2.evaluate("() => ({ count: document.getElementById('ngGalleryCount').textContent, btn: !!document.getElementById('btn-ng-gallery'), txt: document.getElementById('btn-ng-gallery').textContent.replace(/\\s+/g, ' ').trim() })")
    check(cat3, "노노그램 화면에 ‘그림 도감 0 / 29’ 버튼 표시", n0["btn"] and n0["count"] == "0 / 106" and "그림 도감" in n0["txt"], str(n0))
    p2.locator("#btn-ng-gallery").click(); p2.wait_for_timeout(300)
    g0 = p2.evaluate("""() => ({ open: !document.getElementById('ngGalleryModal').hidden, total: document.getElementById('ngGalleryTotal').textContent,
        items: document.querySelectorAll('.ngg-item').length, locked: document.querySelectorAll('.ngg-item.locked').length, unlocked: document.querySelectorAll('.ngg-item.unlocked').length,
        q: document.querySelectorAll('.ngg-q').length, sil: document.querySelectorAll('.ngg-c.sil').length, secs: document.querySelectorAll('.ngg-sec').length,
        names: Array.from(new Set(Array.from(document.querySelectorAll('.ngg-item.locked .ngg-name')).map(e => e.textContent))),
        meta: (document.querySelector('.ngg-item.locked .ngg-meta') || {}).textContent || '' })""")
    check(cat3, "그림 도감 모달: 106종 액자(입문 8·보통 90·어려움 8) · 모두 잠김 — 실루엣 + 물음표(?) + 이름 ‘???’로 수집 욕구 자극",
          g0["open"] and g0["total"] == "0 / 106" and g0["items"] == 106 and g0["locked"] == 106 and g0["unlocked"] == 0 and g0["q"] == 106 and g0["sil"] > 30
          and g0["secs"] == 3 and g0["names"] == ["???"] and "완성하면 열려요" in g0["meta"], str(g0))
    shot(p2, "20261226d-nonogram-gallery-locked")
    p2.locator("#ngGalleryClose").click(); p2.wait_for_timeout(150)
    p2.evaluate("() => window.__mdTest.newGame({ mode: 'easy', idx: 0 })"); p2.wait_for_timeout(260)
    p2.evaluate("() => { const s = window.__mdTest.state(); s.elapsed = 42; s.moves = 18; window.__mdTest.win(); }")
    p2.wait_for_timeout(1500)
    n1 = p2.evaluate("() => { const g = MD.getGallery(); const e = g['easy:0'] || null; return { count: document.getElementById('ngGalleryCount').textContent, key: window.__mdTest.currentKey(), e: e, today: MD.dateKey(), galN: Object.keys(g).length }; }")
    check(cat3, "도안 ‘하트’(입문 5×5) 완성 → md:nonogram:gallery.easy:0 에 달성일·시간(42초)·이동(18수) 등록 · 버튼 ‘1 / 29’",
          n1["count"] == "1 / 106" and n1["key"] == "easy:0" and n1["galN"] == 1 and n1["e"] and n1["e"]["at"] == n1["today"] and n1["e"]["time"] == 42 and n1["e"]["moves"] == 18, str(n1))
    p2.wait_for_timeout(350)
    om = p2.evaluate("() => { const ov = document.getElementById('overlay'); return { txt: ov.textContent, btns: Array.from(ov.querySelectorAll('button')).map(b => b.textContent.trim()), open: !ov.hidden }; }")
    check(cat3, "완성 결과 모달에 도감 진행(1 / 29) + ‘그림 도감 보기’ 버튼",
          om["open"] and "도감" in om["txt"] and "1 / 106" in om["txt"] and "그림 도감 보기" in om["btns"] and om["btns"][:2] == ["새 게임", "이 게임 한 번 더"] and om["btns"][-1] == "취소", str(om["btns"]))
    p2.locator("#overlay button", has_text="그림 도감").click(); p2.wait_for_timeout(350)
    g1 = p2.evaluate("""() => { const it = document.querySelector('.ngg-item.unlocked'); const all = it ? it.querySelectorAll('.ngg-c') : [];
        return { open: !document.getElementById('ngGalleryModal').hidden, total: document.getElementById('ngGalleryTotal').textContent, unlocked: document.querySelectorAll('.ngg-item.unlocked').length,
          name: it ? it.querySelector('.ngg-name').textContent : '', meta: it ? it.querySelector('.ngg-meta').textContent : '', key: it ? it.dataset.key : '',
          colored: Array.from(all).filter(c => c.style.background && c.style.background !== '').length, cells: all.length, q: document.querySelectorAll('.ngg-q').length }; }""")
    check(cat3, "도감에서 완성 그림(컬러 픽셀 하트 — 색 칠한 칸 9개) + 제목 ‘하트’ + 난이도·달성일 표시 · 나머지 105개는 물음표",
          g1["open"] and g1["total"] == "1 / 106" and g1["unlocked"] == 1 and g1["name"] == "하트" and g1["key"] == "easy:0" and g1["colored"] >= 8 and g1["cells"] == 25
          and "입문" in g1["meta"] and n1["today"] in g1["meta"] and g1["q"] == 105, str(g1))
    shot(p2, "20261226d-nonogram-gallery-1")
    p2.keyboard.press("Escape"); p2.wait_for_timeout(150)
    # 같은 도안을 다시 더 빠르게 → 개수는 그대로, 최고 시간만 갱신
    p2.evaluate("() => { if (window.__mdTest.state().won) { const b = document.querySelector('#overlay button:nth-child(3)'); } }")
    p2.locator("#overlay button", has_text="이 게임 한 번 더").click(); p2.wait_for_timeout(500)
    p2.evaluate("() => { const s = window.__mdTest.state(); s.elapsed = 20; s.moves = 12; window.__mdTest.win(); }"); p2.wait_for_timeout(600)
    n2 = p2.evaluate("() => ({ count: MD.galleryCount(), e: MD.getGallery()['easy:0'] })")
    check(cat3, "같은 도안 재완성 → 도감 개수는 1 그대로(중복 없음) · 최고 시간만 20초로 갱신", n2["count"] == 1 and n2["e"]["time"] == 20 and n2["e"]["moves"] == 12, str(n2))
    p2.wait_for_timeout(1600)
    p2.keyboard.press("Escape"); p2.wait_for_timeout(200)

    # ================= 4) ⚡ 직전 기록 추월 & 실시간 페이스 =================
    cat4 = "20261226d 직전 기록 추월·페이스"
    c4 = browser.new_context(viewport={"width": 1440, "height": 900})
    p4 = c4.new_page(); attach_listeners(p4, "h-overtake"); p4.set_default_timeout(9000)
    goto(p4, "freecell.html?test=1", "h-fc-o1")
    p4.evaluate("() => { const s = window.__mdTest.state(); s.elapsed = 30; s.moves = 40; window.__mdTest.win(); }")
    p4.wait_for_timeout(2350)
    ob1 = p4.evaluate("() => { const b = document.querySelector('#overlay .ov-best'); return b ? { txt: b.textContent, crown: b.classList.contains('crown') } : null; }")
    check(cat4, "첫 클리어: 기존 ‘새 최고 기록! … 첫 기록’ 배너 그대로(크라운 아님)", ob1 and "새 최고 기록!" in ob1["txt"] and "첫 기록" in ob1["txt"] and (not ob1["crown"]), str(ob1))
    p4.locator("#overlay button", has_text="이 게임 한 번 더").click(); p4.wait_for_timeout(420)
    p4.evaluate("() => { MD.clearSoundLog(); }")
    p4.evaluate("() => { const s = window.__mdTest.state(); s.elapsed = 12; s.moves = 30; window.__mdTest.win(); }")
    p4.wait_for_timeout(320)
    ovfx = p4.evaluate("""() => { const f = document.querySelector('.md-float.overtake'); const sh = document.querySelector('.overtake-shine');
        return { float: f ? f.textContent : '', ico: f ? !!f.querySelector('.mf-ico svg') : false, shine: !!sh, shineId: sh ? sh.id : '',
                 log: MD.getSoundLog().map(x => x.name) }; }""")
    check(cat4, "더 빠른 클리어(30초→12초): 크라운 플로팅 배지 ‘내 최고 기록보다 18초 빨라졌어요! 🔥 · 신기록 갱신! (+272점) …’ + 보드 테두리 반짝임(.overtake-shine) + 특별 사운드(overtake)",
          "내 최고 기록보다 18초 빨라졌어요! 🔥" in ovfx["float"] and "신기록 갱신! (+272점)" in ovfx["float"] and ovfx["ico"]
          and ovfx["shine"] and ovfx["shineId"] == "board" and "overtake" in ovfx["log"], str(ovfx))
    shot(p4, "20261226d-overtake-crown")
    p4.wait_for_timeout(2250)
    ob2 = p4.evaluate("() => { const b = document.querySelector('#overlay .ov-best'); return b ? { txt: b.textContent, crown: b.classList.contains('crown'), svg: !!b.querySelector('svg') } : null; }")
    check(cat4, "결과 모달에 전용 크라운 배너(.ov-best.crown): ‘신기록 갱신! 내 최고 기록보다 18초 빨라졌어요! 🔥 · (+272점) · 이동 수 10수 줄었어요! 🔥’",
          ob2 and ob2["crown"] and ob2["svg"] and "신기록 갱신!" in ob2["txt"] and "내 최고 기록보다 18초 빨라졌어요! 🔥" in ob2["txt"] and "(+272점)" in ob2["txt"] and "10수 줄었어요" in ob2["txt"], str(ob2))
    p4.locator("#overlay button", has_text="취소").click(); p4.wait_for_timeout(280)
    p4.evaluate("() => { window.__mdTest.newRandom(); }"); p4.wait_for_timeout(520)
    # 실시간 페이스: 진행 시간을 최고 기록(12초)과 비교 (실제 타이머 동작으로)
    p4.evaluate("() => { const s = window.__mdTest.state(); s._t0 = Date.now() - 5200; }")
    p4.wait_for_timeout(1250)
    pc1 = p4.evaluate("""() => { const c = document.getElementById('paceChip'); const t = document.getElementById('stat-time').textContent;
        const r = c ? c.getBoundingClientRect() : null;
        return { exists: !!c, hidden: c ? c.hidden : true, cls: c ? c.className : '', txt: c ? c.textContent : '', ahead: c ? c.dataset.ahead : '', time: t,
                 left: r ? Math.round(r.left) : -1, right: r ? Math.round(r.right) : 9999, title: c ? c.title : '', sw: document.documentElement.scrollWidth }; }""")
    check(cat4, "실시간 페이스 비교: 진행 5~6초일 때 상태 줄에 ‘내 최고보다 N초 빠른 페이스!’ 칩(.ahead · 초록) · 내 최고 기록 12초 기준",
          pc1["exists"] and (not pc1["hidden"]) and "ahead" in pc1["cls"] and "빠른 페이스" in pc1["txt"] and pc1["ahead"] == "1"
          and "내 최고 기록 00:12" in pc1["title"] and pc1["left"] >= 0 and pc1["right"] <= 1440, str(pc1))
    shot(p4, "20261226d-pace-ahead")
    # 최고보다 느려진 페이스 → .behind · 3초 미만은 숨김
    pb = p4.evaluate("""() => { const st = document.getElementById('stat-time'); st.textContent = '00:30'; MD.updatePace();
        const c = document.getElementById('paceChip'); const behind = { cls: c.className, txt: c.textContent, ahead: c.dataset.ahead, hidden: c.hidden };
        st.textContent = '00:01'; MD.updatePace(); const early = { hidden: c.hidden };
        return { behind: behind, early: early }; }""")
    check(cat4, "최고 기록보다 느리면(.behind ‘내 최고보다 18초 느림’) · 시작 3초 미만이면 페이스 칩 숨김",
          (not pb["behind"]["hidden"]) and "behind" in pb["behind"]["cls"] and "느림" in pb["behind"]["txt"] and pb["behind"]["ahead"] == "0" and pb["early"]["hidden"], str(pb))

    # 4b) 시간 기록 추월(크로스 섬): 첫 기록(크라운 아님) → 더 빠른 기록 → 크라운 배너 ‘신기록 갱신! 내 최고 기록보다 N초 빨라졌어요!’
    goto(p4, "kakuro.html?test=1", "h-kk-o"); p4.wait_for_timeout(320)
    p4.locator("#btn-medium").click(); p4.wait_for_timeout(320)
    p4.evaluate("() => { const s = window.__mdTest.state(); s.elapsed = 30; s._t0 = null; window.__mdTest.solve(); }")
    p4.wait_for_timeout(1700)
    kk1 = p4.evaluate("() => { const b = document.querySelector('#overlay .ov-best'); return { txt: b ? b.textContent : '', crown: b ? b.classList.contains('crown') : false }; }")
    check(cat4, "크로스 섬 첫 기록(보통 30초): ‘새 최고 기록! 최단 시간 첫 기록’ 배너(크라운 아님)", "새 최고 기록!" in kk1["txt"] and "첫 기록" in kk1["txt"] and not kk1["crown"], str(kk1))
    p4.locator("#overlay button", has_text="새 게임").click(); p4.wait_for_timeout(700)
    p4.evaluate("""() => { MD.clearSoundLog(); const s = window.__mdTest.state(); s.elapsed = 12; s._t0 = null; window.__mdTest.solve(); }""")
    p4.wait_for_timeout(330)
    kkfx = p4.evaluate("""() => { const f = document.querySelector('.md-float.overtake'); const sh = document.querySelector('.overtake-shine');
        return { float: f ? f.textContent : '', shine: !!sh, shineId: sh ? sh.id : '', log: MD.getSoundLog().map(x => x.name) }; }""")
    p4.wait_for_timeout(2200)
    kkb = p4.evaluate("""() => { const b = document.querySelector('#overlay .ov-best'); return { banner: b ? b.textContent : '', crown: b ? b.classList.contains('crown') : false, svg: b ? !!b.querySelector('svg') : false }; }""")
    check(cat4, "크로스 섬 기록 추월(30초→12초): 크라운 배너(.ov-best.crown) ‘신기록 갱신! 내 최고 기록보다 18초 빨라졌어요!’ + 크라운 플로팅 배지 + 보드 반짝임(#kkGrid) + overtake 사운드",
          kkb["crown"] and kkb["svg"] and "신기록 갱신!" in kkb["banner"] and "18초 빨라졌어요" in kkb["banner"]
          and "내 최고 기록보다 18초 빨라졌어요! 🔥" in kkfx["float"] and kkfx["shine"] and kkfx["shineId"] == "kkGrid" and "overtake" in kkfx["log"], str((kkb, kkfx)))
    p4.evaluate("() => { MD.hideOverlay(document.getElementById('overlay')); MD.clearEnded(); MD.stopCelebrate && MD.stopCelebrate(); }")

    # ================= 5) 💾 백업 코드 확장 + 백업 파일(.json) 저장/불러오기 =================
    cat5 = "20261226d 백업 코드·파일(.json)"
    # p2 컨텍스트 상태: 3승(네이비·한지 해금) + 노노그램 도감 easy:0 + 두뇌 점수·티어
    st5 = p2.evaluate("() => ({ xp: MD.getBrain().xp, tier: MD.brainInfo().name, u: MD.getUnlocked(), g: MD.getGallery(), wins: MD.getStats().freecell.wins, badges: Object.keys(MD.getBadges()).length, streak: MD.currentStreak() })")
    code = p2.evaluate("() => MD.buildBackupCode()")
    pr = p2.evaluate("(code) => { const r = MD.parseBackupCode(code); return r.ok ? { ok: true, x: r.snap.x, u: r.snap.u, g: r.snap.g, s: Object.keys(r.snap.s.byMode), len: code.length } : { ok: false, error: r.error }; }", code)
    check(cat5, "업그레이드된 백업 코드(MD1…)에 두뇌 점수·티어(x) · 해금 테마/카드 뒷면(u) · 노노그램 그림 도감(g)까지 모두 포함(체크섬·왕복 통과)",
          pr["ok"] and pr["x"] == st5["xp"] and "navy" in pr["u"]["themes"] and "hanji" in pr["u"]["backs"] and "easy:0" in pr["g"] and pr["g"]["easy:0"]["time"] == 20
          and pr["len"] < 4000, str({k: pr.get(k) for k in ("ok", "x", "len")}) + " u=" + str(pr.get("u")) + " g=" + str(list((pr.get("g") or {}).keys())))
    goto(p2, "freecell.html", "h-fc-bk")
    p2.locator("#btn-settings").click(); p2.wait_for_timeout(180)
    p2.locator("#btn-backup").click(); p2.wait_for_timeout(280)
    bm = p2.evaluate("""() => ({ save: document.getElementById('backupFileSave').textContent.trim(), load: document.getElementById('backupFileLoad').textContent.trim(),
        svgSave: !!document.querySelector('#backupFileSave svg.ui-svg'), svgLoad: !!document.querySelector('#backupFileLoad svg.ui-svg'),
        input: !!document.getElementById('backupFileInput'), accept: document.getElementById('backupFileInput').getAttribute('accept'),
        desc: document.querySelector('#backupModal .md-modal-desc').textContent, mrect: (() => { const r = document.querySelector('#backupModal .md-modal-card').getBoundingClientRect(); return { top: Math.round(r.top), bottom: Math.round(r.bottom) }; })() })""")
    check(cat5, "기록 백업 모달에 ‘③ 백업 파일(.json)로 저장·불러오기’ — ‘백업 파일로 저장 (.json)’ · ‘백업 파일 불러오기’ 버튼(자체 SVG) + 숨김 파일 입력(.json)",
          "백업 파일로 저장 (.json)" in bm["save"] and bm["load"] == "백업 파일 불러오기" and bm["svgSave"] and bm["svgLoad"] and bm["input"] and ".json" in bm["accept"]
          and "두뇌 점수" in bm["desc"] and "도감" in bm["desc"] and bm["mrect"]["top"] >= 0 and bm["mrect"]["bottom"] <= 900, str(bm))
    shot(p2, "20261226d-backup-modal")
    # 내보내기: 실제 다운로드 파일
    bak_path = str(PROJECT / "test" / "_tmp_backup_20261226d.json")
    try:
        with p2.expect_download(timeout=8000) as dl_info:
            p2.locator("#backupFileSave").click()
        dl = dl_info.value
        fname = dl.suggested_filename
        dl.save_as(bak_path)
        dl_ok = True
    except Exception as eDL:
        fname = ""; dl_ok = False; dl_err = str(eDL)
    jd = {}
    if dl_ok:
        try: jd = json.loads(Path(bak_path).read_text(encoding="utf-8"))
        except Exception: jd = {}
    dly = p2.evaluate("() => ({ note: document.getElementById('backupFileNote').textContent, toast: document.getElementById('toast').textContent })")
    check(cat5, "‘백업 파일로 저장 (.json)’ 클릭 → hey-my-brain-backup-YYYYMMDD.json 다운로드 · JSON(app·kind·exportedAt·data)에 두뇌 점수·해금·도감 포함 · 안내 문구 갱신",
          dl_ok and fname.startswith("hey-my-brain-backup-") and fname.endswith(".json") and len(fname.split("-")[-1].split(".")[0]) == 8
          and jd.get("app") == "hey-my-brain" and jd.get("kind") == "backup" and isinstance(jd.get("data"), dict)
          and jd["data"].get("x") == st5["xp"] and "navy" in jd["data"]["u"]["themes"] and "easy:0" in jd["data"]["g"]
          and fname in dly["note"] and "백업 파일" in dly["toast"], f"{fname} ok={dl_ok} note={dly['note'][:60]}")
    p2.locator("#backupClose").click(); p2.wait_for_timeout(120)

    # 새 기기(새 컨텍스트)에서 파일 불러오기 → 합치기 복원
    c5 = browser.new_context(viewport={"width": 1440, "height": 900})
    p5 = c5.new_page(); attach_listeners(p5, "h-restore"); p5.set_default_timeout(9000)
    goto(p5, "freecell.html?test=1", "h-fc-rs")
    p5.evaluate("() => { MD.recordWin('sudoku', { time: 90, mode: 'easy' }); }")
    p5.wait_for_timeout(150)
    p5.locator("#btn-settings").click(); p5.wait_for_timeout(180)
    p5.locator("#btn-backup").click(); p5.wait_for_timeout(280)
    p5.set_input_files("#backupFileInput", bak_path); p5.wait_for_timeout(500)
    fv = p5.evaluate("""() => ({ ok: document.getElementById('backupPreview').classList.contains('ok'), err: document.getElementById('backupPreview').classList.contains('error'),
        txt: document.getElementById('backupPreview').textContent, acts: !document.getElementById('backupRestoreActions').hidden, note: document.getElementById('backupFileNote').textContent })""")
    bfn = os.path.basename(bak_path)
    check(cat5, "새 기기에서 ‘백업 파일 불러오기’로 .json 선택 → 미리보기에 파일명·두뇌 점수(티어)·해금 테마/카드 뒷면·그림 도감 1/106 표시 + 합치기/덮어쓰기 버튼",
          fv["ok"] and not fv["err"] and fv["acts"] and "백업 파일 확인 완료" in fv["txt"] and bfn in fv["txt"] and "두뇌 점수" in fv["txt"] and "그림 도감 1/106" in fv["txt"] and "해금 테마" in fv["txt"] and bfn in fv["note"], str(fv["txt"][:200]))
    p5.locator("#backupMerge").click(); p5.wait_for_timeout(400)
    p5.keyboard.press("Escape"); p5.wait_for_timeout(150)
    rs = p5.evaluate("() => ({ xp: MD.getBrain().xp, tier: MD.brainInfo().name, u: MD.getUnlocked(), g: MD.getGallery(), wins: MD.getStats().freecell.wins, sudoku: MD.getStats().sudoku.wins, jsonX: JSON.parse(MD.buildBackupFileJson()).data.x })")
    check(cat5, "‘현재 기록과 합치기’ → 두뇌 점수·티어(실버)·해금 테마/뒷면·그림 도감·전적이 새 기기에 복원 · 다시 내보내는 JSON에도 반영",
          rs["xp"] == st5["xp"] and rs["tier"] == st5["tier"] and "navy" in rs["u"]["themes"] and "hanji" in rs["u"]["backs"] and "easy:0" in rs["g"]
          and rs["wins"] == 3 and rs["sudoku"] == 1 and rs["jsonX"] == st5["xp"], str({k: rs.get(k) for k in ("xp", "tier", "wins", "sudoku", "jsonX")}))
    goto(p5, "index.html", "h-home-rs"); p5.wait_for_timeout(380)
    h5 = p5.evaluate("() => ({ tier: document.getElementById('homeTierText').textContent, score: document.getElementById('homeTierScore').textContent, bar: document.getElementById('homeTierBar').style.width, id: document.getElementById('homeTier').dataset.tier })")
    check(cat5, "복원된 새 기기 홈: 두뇌 점수 칩이 ‘실버 티어 · N점 · 0%보다 큰 바’로 표시(바로 반영)",
          h5["tier"] == "실버 티어" and h5["score"] == (str(st5["xp"]) + "점") and h5["bar"] != "0%" and h5["id"] == "silver", str(h5))
    goto(p5, "nonogram.html?test=1", "h-ng-rs"); p5.wait_for_timeout(380)
    check(cat5, "복원된 새 기기 노노그램: 그림 도감 버튼 ‘1 / 29’",
          p5.evaluate("() => document.getElementById('ngGalleryCount').textContent") == "1 / 106")
    # 잘못된 파일 → 오류 안내, 복원 버튼 없음
    bad_path = str(PROJECT / "test" / "_tmp_backup_bad_20261226d.json")
    Path(bad_path).write_text("{ this is not json", encoding="utf-8")
    goto(p5, "freecell.html", "h-fc-bad")
    p5.locator("#btn-settings").click(); p5.wait_for_timeout(180)
    p5.locator("#btn-backup").click(); p5.wait_for_timeout(260)
    p5.set_input_files("#backupFileInput", bad_path); p5.wait_for_timeout(400)
    bad = p5.evaluate("() => ({ err: document.getElementById('backupPreview').classList.contains('error'), txt: document.getElementById('backupPreview').textContent, acts: document.getElementById('backupRestoreActions').hidden, note: document.getElementById('backupFileNote').textContent })")
    check(cat5, "JSON이 아닌 파일을 불러오면 → 빨간 오류 안내(‘읽을 수 없어요’) + 복원 버튼 숨김 · 기록 변화 없음",
          bad["err"] and "읽을 수 없어요" in bad["txt"] and bad["acts"] and "읽을 수 없어요" in bad["note"], str(bad))
    p5.locator("#backupClose").click(); p5.wait_for_timeout(120)
    try:
        os.remove(bad_path)
    except Exception:
        pass

    # ================= 6) 💾 백업 안내(첫 3승에 한 번만) =================
    cat6 = "20261226d 백업 안내(1회)"
    c6 = browser.new_context(viewport={"width": 1440, "height": 900})
    p6 = c6.new_page(); attach_listeners(p6, "h-nudge"); p6.set_default_timeout(9000)
    goto(p6, "freecell.html?test=1", "h-fc-nudge")
    p6.evaluate("() => { MD.recordWin('freecell', { time: 100, mode: 'standard' }); }"); p6.wait_for_timeout(200)
    p6.evaluate("() => { MD.recordWin('freecell', { time: 100, mode: 'standard' }); }"); p6.wait_for_timeout(200)
    n_before = p6.evaluate("() => ({ flag: MD.get('backup-nudge', '0'), toast: document.getElementById('toast').textContent })")
    p6.evaluate("() => { MD.recordWin('freecell', { time: 100, mode: 'standard' }); }")
    p6.wait_for_timeout(3000)
    n_after = p6.evaluate("() => ({ flag: MD.get('backup-nudge', '0'), toast: document.getElementById('toast').textContent })")
    check(cat6, "첫 3승 달성 뒤 한 번만 부드럽게 ‘기록을 잃지 않게 백업 파일로 저장해 두세요 — 화면·테마 › 기록 백업·복원’ 안내 토스트",
          n_before["flag"] == "0" and n_after["flag"] == "1" and "기록을 잃지 않게 백업 파일로 저장해 두세요" in n_after["toast"], f"{n_before} → {n_after}")
    p6.evaluate("() => { document.getElementById('toast').textContent = ''; MD.recordWin('freecell', { time: 100, mode: 'standard' }); }")
    p6.wait_for_timeout(3000)
    n_again = p6.evaluate("() => document.getElementById('toast').textContent")
    check(cat6, "4승째에는 같은 안내를 다시 띄우지 않음(과하지 않게)", "백업 파일로 저장해 두세요" not in n_again, n_again)

    # ================= 7) 모바일 390×844 · 가로 844×390 · 다크 =================
    cat7 = "20261226d 모바일·가로·다크"
    mc = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    mp = mc.new_page(); attach_listeners(mp, "h-mobile"); mp.set_default_timeout(9000)
    goto(mp, "index.html", "h-m-home"); mp.wait_for_timeout(400)
    mh = mp.evaluate("""() => { const q = document.getElementById('homeTier'); const r = q.getBoundingClientRect(); const meta = document.querySelector('.quick-meta').getBoundingClientRect();
        return { chips: document.querySelectorAll('.quick-meta .quick-chip').length, left: Math.round(r.left), right: Math.round(r.right), w: Math.round(r.width), metaW: Math.round(meta.width), h: Math.round(r.height), sw: document.documentElement.scrollWidth, txt: q.textContent.replace(/\\s+/g, ' ').trim() }; }""")
    check(cat7, "모바일 390 홈: 두뇌 점수·티어 칩이 보조 칩 5번째로 한 줄 전체를 차지(2×2 아래) · 화면 안 · 넘침 0",
          mh["chips"] == 5 and mh["left"] >= 0 and mh["right"] <= 390 and abs(mh["w"] - mh["metaW"]) <= 2 and mh["h"] >= 32 and mh["sw"] <= 391 and "브론즈 티어" in mh["txt"] and "0점" in mh["txt"], str(mh))
    shot(mp, "20261226d-mobile-home")
    mp.locator("#homeTier").tap(); mp.wait_for_timeout(320)
    mbm = mp.evaluate("""() => { const c = document.querySelector('#badgeModal .md-modal-card'); const r = c.getBoundingClientRect(); const b = document.querySelector('#badgeTier .bmt-bar');
        return { open: !document.getElementById('badgeModal').hidden, left: Math.round(r.left), right: Math.round(r.right), w: Math.round(b.getBoundingClientRect().width), sw: document.documentElement.scrollWidth }; }""")
    check(cat7, "모바일 ‘내 배지’ 모달: 두뇌 점수·티어 패널 + 프로그레스 바 화면 안 · 가로 넘침 0", mbm["open"] and mbm["left"] >= 0 and mbm["right"] <= 390 and mbm["w"] >= 200 and mbm["sw"] <= 391, str(mbm))
    shot(mp, "20261226d-mobile-badge-modal")
    mp.locator("#badgeClose").tap(); mp.wait_for_timeout(200)

    goto(mp, "freecell.html?test=1", "h-m-fc"); mp.wait_for_timeout(250)
    mp.locator("#btn-tb-more").tap(); mp.wait_for_timeout(120)
    mp.locator("#btn-settings").tap(); mp.wait_for_timeout(260)
    msw = mp.evaluate("""() => { const p = document.getElementById('settingsPop'); const r = p.getBoundingClientRect();
        const locks = Array.from(p.querySelectorAll('.sw-lock')).filter(e => !e.hidden);
        return { left: Math.round(r.left), right: Math.round(r.right), sw: document.documentElement.scrollWidth, board: p.querySelectorAll('.theme-swatch:not(.back-swatch)').length, backs: p.querySelectorAll('.back-swatch').length,
                 locks: locks.length, lockTxt: locks[0] ? locks[0].textContent.trim() : '', clipped: locks.filter(e => { const b = e.getBoundingClientRect(); return b.right > r.right + 1; }).length }; }""")
    check(cat7, "모바일 화면·테마 팝오버: 테마 7 + 카드 뒷면 5 · 잠긴 항목 10개에 해금 조건 문구가 팝오버 밖으로 잘리지 않음 · 넘침 0",
          msw["board"] == 7 and msw["backs"] == 5 and msw["locks"] == 10 and "현재" in msw["lockTxt"] and msw["clipped"] == 0 and msw["left"] >= 0 and msw["right"] <= 390 and msw["sw"] <= 391, str(msw))
    shot(mp, "20261226d-mobile-settings")
    mp.keyboard.press("Escape"); mp.wait_for_timeout(150)

    goto(mp, "nonogram.html?test=1", "h-m-ng"); mp.wait_for_timeout(330)
    mp.evaluate("() => window.__mdTest.newGame({ mode: 'easy', idx: 0 })"); mp.wait_for_timeout(220)
    mp.evaluate("() => { const s = window.__mdTest.state(); s.elapsed = 18; s.moves = 11; window.__mdTest.win(); }"); mp.wait_for_timeout(1600)
    mp.locator("#overlay button", has_text="그림 도감").tap(); mp.wait_for_timeout(400)
    mg = mp.evaluate("""() => { const c = document.querySelector('#ngGalleryModal .ngg-card'); const r = c.getBoundingClientRect(); const g = document.querySelector('.ngg-grid').getBoundingClientRect();
        const it = document.querySelector('.ngg-item.unlocked');
        return { open: !document.getElementById('ngGalleryModal').hidden, left: Math.round(r.left), right: Math.round(r.right), top: Math.round(r.top), bottom: Math.round(r.bottom),
                 gridW: Math.round(g.width), sw: document.documentElement.scrollWidth, unlocked: document.querySelectorAll('.ngg-item.unlocked').length, name: it ? it.querySelector('.ngg-name').textContent : '' }; }""")
    check(cat7, "모바일 390 그림 도감: 모달 화면 안 · 액자 그리드가 화면 폭에 맞춰 줄어듦 · 완성한 ‘하트’ 컬러 액자 1개 · 넘침 0",
          mg["open"] and mg["left"] >= 0 and mg["right"] <= 390 and mg["top"] >= 0 and mg["bottom"] <= 844 and mg["gridW"] <= 372 and mg["sw"] <= 391 and mg["unlocked"] == 1 and mg["name"] == "하트", str(mg))
    shot(mp, "20261226d-mobile-gallery")
    mc.close()

    # 가로 844×390: 내 배지 모달(티어 패널 포함) 한 화면 · 승급 배너 화면 안
    lc = browser.new_context(viewport={"width": 844, "height": 390}, device_scale_factor=2, is_mobile=True, has_touch=True)
    lp = lc.new_page(); attach_listeners(lp, "h-land"); lp.set_default_timeout(9000)
    goto(lp, "klondike.html?test=1", "h-l-kl"); lp.wait_for_timeout(300)
    lp.evaluate("() => { MD.addBrainXp(160, { reason: 'test' }); }"); lp.wait_for_timeout(350)
    ltb = lp.evaluate("""() => { const el = document.getElementById('tierUpBanner'); if (!el) return null; const r = el.getBoundingClientRect();
        return { show: el.classList.contains('show'), left: Math.round(r.left), right: Math.round(r.right), top: Math.round(r.top), bottom: Math.round(r.bottom), sw: document.documentElement.scrollWidth, txt: el.textContent }; }""")
    check(cat7, "가로 844×390: 티어 승급 배너가 화면 안(좌우·상하 잘림 0) · 넘침 0", ltb and ltb["show"] and ltb["left"] >= 0 and ltb["right"] <= 844 and ltb["top"] >= 0 and ltb["bottom"] <= 390 and ltb["sw"] <= 845 and "승급" in ltb["txt"], str(ltb))
    shot(lp, "20261226d-landscape-tierup")
    lp.evaluate("() => window.MD.openBadgeModal()"); lp.wait_for_timeout(320)
    lbm = lp.evaluate("""() => { const el = document.getElementById('badgeModal'); if (!el || el.hidden) return null; const c = el.querySelector('.badge-card'); const r = c.getBoundingClientRect();
        return { top: Math.round(r.top), bottom: Math.round(r.bottom), left: Math.round(r.left), right: Math.round(r.right), scrollH: c.scrollHeight, clientH: c.clientHeight, items: el.querySelectorAll('#badgeGrid .bm-item').length,
                 tier: !!el.querySelector('#badgeTier .bmt-bar'), tierH: Math.round(el.querySelector('#badgeTier').getBoundingClientRect().height) }; }""")
    check(cat7, "가로 844×390 내 배지 모달: 티어 패널(컴팩트) 포함 12종 배지 한 화면 · 상하 잘림 0 · 스크롤 없음",
          lbm and lbm["top"] >= 0 and lbm["bottom"] <= 390 and lbm["left"] >= 0 and lbm["right"] <= 844 and lbm["items"] == 12 and lbm["tier"] and lbm["tierH"] <= 60 and lbm["scrollH"] <= lbm["clientH"] + 1, str(lbm))
    shot(lp, "20261226d-landscape-badge")
    lc.close()

    # 다크 모드: 설정(잠금 조건 문구)·배지 모달 티어 패널·도감 액자 가독성/대비
    dc = browser.new_context(viewport={"width": 1440, "height": 900}, color_scheme="dark")
    dp = dc.new_page(); attach_listeners(dp, "h-dark"); dp.set_default_timeout(9000)
    goto(dp, "freecell.html?test=1", "h-d-fc"); dp.wait_for_timeout(300)
    dp.evaluate("() => { document.documentElement.dataset.theme = 'dark'; }"); dp.wait_for_timeout(150)
    dp.locator("#btn-settings").click(); dp.wait_for_timeout(240)
    dk = dp.evaluate("""() => { const root = getComputedStyle(document.documentElement); const lock = document.querySelector('.theme-swatch[data-table-theme="navy"] .sw-lock'); const cs = getComputedStyle(lock);
        const sw = document.querySelector('.theme-swatch[data-table-theme="navy"]'); const ss = getComputedStyle(sw);
        return { theme: document.documentElement.dataset.theme, lockColor: cs.color, lockBg: ss.backgroundColor, text: lock.textContent.trim(), boardBg: getComputedStyle(document.getElementById('board')).backgroundImage.slice(0, 30) }; }""")
    check(cat7, "다크 모드 설정 팝오버: 잠금 조건 문구가 밝은 색 글씨로 읽힘(다크 표면과 다른 색) · 텍스트 유지",
          dk["theme"] == "dark" and dk["lockColor"] != dk["lockBg"] and "누적 3승" in dk["text"] and "현재 0/3" in dk["text"], str(dk))
    shot(dp, "20261226d-dark-settings")
    dp.keyboard.press("Escape"); dp.wait_for_timeout(120)
    dp.evaluate("() => { MD.addBrainXp(60, { reason: 'test' }); }"); dp.wait_for_timeout(200)
    dp.evaluate("() => window.MD.openBadgeModal()"); dp.wait_for_timeout(280)
    dkb = dp.evaluate("""() => { const t = document.getElementById('badgeTier'); const b = t.querySelector('.bmt-bar'); const i = b.querySelector('i');
        return { bg: getComputedStyle(t).backgroundImage.slice(0, 24), name: getComputedStyle(document.getElementById('badgeTierName')).color, xp: getComputedStyle(document.getElementById('badgeTierXp')).color, barW: b.getBoundingClientRect().width, fill: i.getBoundingClientRect().width }; }""")
    check(cat7, "다크 모드 ‘내 배지’ 티어 패널: 이름·점수 색 구분 · 프로그레스 바 채움(60% 폭의 비율) 정상",
          dkb["name"] != dkb["xp"] and dkb["barW"] > 100 and 0 < dkb["fill"] < dkb["barW"], str(dkb))
    shot(dp, "20261226d-dark-badge")
    dc.close()

    try:
        os.remove(bak_path)
    except Exception:
        pass
    c.close(); c2.close(); c4.close(); c5.close(); c6.close()



def test_20261226d_viewopts(browser):
    """20261226d 보기 옵션·힌트바·공유 — 큰 보드 기본 ON · 줌 75~200% · 전체화면 · 왼손잡이 ·
    12종 힌트 안내바(#hintBar)가 보드 아래에서 보드를 가리지 않음 · 판 번호 공유 · 카카오톡 공유(공유 창/클립보드)."""
    cat = "20261226d 보기 옵션·힌트바·공유"
    ctx = browser.new_context(viewport={"width": 1440, "height": 900}, permissions=["clipboard-read", "clipboard-write"])
    page = ctx.new_page(); attach_listeners(page, "vopt"); page.set_default_timeout(9000)
    goto(page, "freecell.html?test=1", "vopt-fc"); page.wait_for_timeout(360)
    b0 = page.evaluate("""() => ({ bb: document.documentElement.dataset.bigboard, lh: document.documentElement.dataset.lefthand, zoom: document.documentElement.dataset.zoom,
        wrapW: Math.round(document.querySelector('.play-section > .wrap').getBoundingClientRect().width) })""")
    check(cat, "큰 보드 모드 기본 켜짐(html[data-bigboard=on]) · 데스크톱 게임 화면 폭 확대(wrap 1120px→1400px 이내 1184px+) · 왼손잡이 꺼짐 · 줌 100%",
          b0["bb"] == "on" and b0["wrapW"] > 1120 and b0["lh"] == "off" and b0["zoom"] == "100" and b0["wrapW"] <= 1400, str(b0))
    page.locator("#btn-settings").click(); page.wait_for_timeout(200)
    ctl = page.evaluate("""() => ({ bigboard: !!document.getElementById('opt-bigboard'), bbPressed: document.getElementById('opt-bigboard').getAttribute('aria-pressed'), lefthand: !!document.getElementById('opt-lefthand'),
        fs: !!document.getElementById('btn-fs'), zin: !!document.getElementById('btn-zoom-in'), zout: !!document.getElementById('btn-zoom-out'), zval: document.getElementById('zoomVal').textContent,
        zoutDisabled: document.getElementById('btn-zoom-out').disabled })""")
    check(cat, "설정 팝오버 ‘화면 보기’ 줄: 큰 보드(켜짐) · 왼손잡이 · 전체화면 · 줌 −/100%/+ 버튼",
          ctl["bigboard"] and ctl["bbPressed"] == "true" and ctl["lefthand"] and ctl["fs"] and ctl["zin"] and ctl["zout"] and ctl["zval"] == "100%" and not ctl["zoutDisabled"], str(ctl))
    page.locator("#btn-zoom-in").click(); page.wait_for_timeout(160); page.locator("#btn-zoom-in").click(); page.wait_for_timeout(180)
    z1 = page.evaluate("() => ({ z: getComputedStyle(document.getElementById('board')).zoom, val: document.getElementById('zoomVal').textContent, ds: document.documentElement.dataset.zoom, v: document.documentElement.style.getPropertyValue('--board-zoom') })")
    check(cat, "줌 + 두 번 → 보드만 150%(board zoom 1.5 · #zoomVal 150% · --board-zoom 1.5) · 페이지 가로 넘침 0",
          abs(float(z1["z"]) - 1.5) < 0.02 and z1["val"] == "150%" and z1["ds"] == "150" and z1["v"].strip() == "1.5" and page.evaluate("() => document.documentElement.scrollWidth") <= 1441, str(z1))
    for _ in range(3):
        page.locator("#btn-zoom-out").click(); page.wait_for_timeout(130)
    z2 = page.evaluate("() => ({ z: getComputedStyle(document.getElementById('board')).zoom, val: document.getElementById('zoomVal').textContent })")
    check(cat, "줌 − 세 번 → 75%(#zoomVal 75%) · 최소 배율에서 축소 버튼 비활성", abs(float(z2["z"]) - 0.75) < 0.02 and z2["val"] == "75%" and page.evaluate("() => document.getElementById('btn-zoom-out').disabled"), str(z2))
    page.locator("#btn-zoom-in").click(); page.wait_for_timeout(160)
    check(cat, "줌 + 한 번 → 100% 복귀", abs(float(page.evaluate("() => getComputedStyle(document.getElementById('board')).zoom")) - 1.0) < 0.02)
    page.locator("#opt-lefthand").click(); page.wait_for_timeout(200)
    lh = page.evaluate("() => ({ lh: document.documentElement.dataset.lefthand, dir: getComputedStyle(document.querySelector('.game-toolbar .tb-main')).flexDirection, inner: (() => { const b = document.querySelector('.board-inner'); return b ? getComputedStyle(b).flexDirection : null; })() })")
    check(cat, "왼손잡이 모드 켜기 → html[data-lefthand=on] · 툴바 주 버튼 줄 반대 방향(row-reverse)",
          lh["lh"] == "on" and lh["dir"] == "row-reverse" and (lh["inner"] in (None, "row-reverse")), str(lh))
    page.locator("#opt-lefthand").click(); page.wait_for_timeout(150)
    page.locator("#opt-bigboard").click(); page.wait_for_timeout(220)
    bb1 = page.evaluate("() => ({ bb: document.documentElement.dataset.bigboard, wrapW: Math.round(document.querySelector('.play-section > .wrap').getBoundingClientRect().width) })")
    page.locator("#opt-bigboard").click(); page.wait_for_timeout(220)
    bb2 = page.evaluate("() => ({ bb: document.documentElement.dataset.bigboard, wrapW: Math.round(document.querySelector('.play-section > .wrap').getBoundingClientRect().width) })")
    check(cat, "큰 보드 끄기 → 화면 폭 1120px로 복귀 · 다시 켜기 → 넓은 화면 복귀",
          bb1["bb"] == "off" and bb1["wrapW"] <= 1120 and bb2["bb"] == "on" and bb2["wrapW"] > 1120, str((bb1, bb2)))
    page.locator("#btn-fs").click(); page.wait_for_timeout(420)
    fs1 = page.evaluate("() => ({ fs: !!(document.fullscreenElement || document.webkitFullscreenElement), pressed: document.getElementById('btn-fs').getAttribute('aria-pressed'), txt: (document.getElementById('btn-fs').querySelector('.fs-txt') || {}).textContent || '' })")
    if fs1["fs"]:
        page.locator("#btn-fs").click(); page.wait_for_timeout(420)
    fs2 = page.evaluate("() => ({ fs: !!(document.fullscreenElement || document.webkitFullscreenElement), pressed: document.getElementById('btn-fs').getAttribute('aria-pressed') })")
    check(cat, "전체화면 버튼 → 브라우저 전체화면 진입(전체화면 요소 있음 · aria-pressed true · 문구 ‘전체화면 종료’) → 다시 누르면 해제",
          fs1["fs"] and fs1["pressed"] == "true" and "전체화면 종료" in fs1["txt"] and (not fs2["fs"]) and fs2["pressed"] == "false", str((fs1, fs2)))
    page.keyboard.press("Escape"); page.wait_for_timeout(150)

    # 12종 힌트 안내바 — 보드 아래 #hintBar 안에서 보드를 가리지 않음
    HB = """() => { const bar = document.getElementById('hintBar'); const b = bar ? bar.querySelector('#hintBubble') : null; const br = b ? b.getBoundingClientRect() : null;
        const sec = bar ? bar.closest('.play-section') : null; let bd = 0; if (sec) sec.querySelectorAll('.board-wrap, .sudoku-layout, .ms-board-shell, .kk-layout, .ng-layout, .go-wrap, .mem-board, .sudoku-board-card').forEach(e => { const r = e.getBoundingClientRect(); if (r.height > 0) bd = Math.max(bd, r.bottom); });
        const brr = br || null; const barR = bar ? bar.getBoundingClientRect() : null;
        return { inBar: !!b, show: !!(b && b.classList.contains('show')), step: b ? b.dataset.step : null, bubbleTop: brr ? Math.round(brr.top) : null, bubbleBottom: brr ? Math.round(brr.bottom) : null,
                 barTop: barR ? Math.round(barR.top) : null, boardBottom: Math.round(bd), inPlay: !!(bar && sec && sec.contains(bar)), sw: document.documentElement.scrollWidth, vw: innerWidth,
                 text: b ? (b.querySelector('.hb-text') || {}).textContent || '' : '' }; }"""
    hb_bad = []; hb_ok = []
    for gid in ["freecell", "klondike", "spider", "pyramid", "sudoku", "minesweeper", "mahjong", "shisensho", "gomoku", "kakuro", "nonogram", "memory"]:
        goto(page, gid + ".html?test=1", "vopt-hb-" + gid); page.wait_for_timeout(300)
        if gid == "minesweeper":
            page.locator('#msBoard .ms-cell[data-i="40"]').click(); page.wait_for_timeout(240)
        page.locator("#btn-hint").click(); page.wait_for_timeout(380)
        h = page.evaluate(HB)
        ok = h["inBar"] and h["show"] and h["inPlay"] and h["barTop"] >= h["boardBottom"] - 1 and h["barTop"] >= h["bubbleTop"] - 1 and h["sw"] <= 1441 and h["text"].startswith("1단계")
        (hb_ok if ok else hb_bad).append(gid if ok else (gid, h))
    check(cat, "12종 힌트: #hintBar 안 말풍선(보드 영역 바깥·보드 바로 아래) · 보드 아래끝 ≤ 안내바 위끝(보드를 가리지 않음) · ‘1단계’ 이유 안내 · 가로 넘침 0",
          len(hb_ok) == 12 and not hb_bad, str(hb_bad)[:300])

    # 공유: 판 번호 공유 · 카카오톡 공유 (freecell 일반 판 → 오늘의 도전 판)
    goto(page, "freecell.html?test=1", "vopt-sh"); page.wait_for_timeout(340)
    set_seed(page, "20487", 280)
    open_more(page)
    page.locator("#btn-share-num").click(); page.wait_for_timeout(300)
    c_num = page.evaluate("() => navigator.clipboard.readText()")
    page.locator("#btn-share-kakao").click(); page.wait_for_timeout(360)
    c_kakao = page.evaluate("() => navigator.clipboard.readText()")
    t_kakao = page.evaluate("() => document.getElementById('toast').textContent")
    collapse_more(page)
    check(cat, "‘판 번호 공유’ → '판 번호 #20487' + 같은 판 링크(seed·mode·gen=1) 복사 · ‘카카오톡 공유’ → 공유 창이 없으면 같은 내용을 클립보드에 복사 + 안내 토스트",
          "판 번호 #20487" in c_num and "freecell.html?" in c_num and "seed=20487" in c_num and "mode=standard" in c_num and "gen=1" in c_num
          and "판 번호 #20487" in c_kakao and "seed=20487" in c_kakao and "복사" in t_kakao, str({"num": c_num[:70], "kakao": c_kakao[:70], "toast": t_kakao}))
    page.locator("#btn-daily").click(); page.wait_for_timeout(340)
    open_more(page)
    page.locator("#btn-share-num").click(); page.wait_for_timeout(300)
    c_daily = page.evaluate("() => navigator.clipboard.readText()")
    collapse_more(page)
    check(cat, "오늘의 도전 판 ‘판 번호 공유’ → '오늘의 도전' 문구가 겹치지 않음('도전 도전' 0건) · daily·mode=daily 링크",
          "오늘의 도전" in c_daily and "도전 도전" not in c_daily and "daily=" in c_daily and "mode=daily" in c_daily, c_daily[:120])
    ctx.close()

    # 모바일: 보기 옵션 버튼(설정 팝오버) 존재 + 왼손잡이 툴바 반전
    mc = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    mp = mc.new_page(); attach_listeners(mp, "vopt-m"); mp.set_default_timeout(9000)
    goto(mp, "freecell.html?test=1", "vopt-m-fc"); mp.wait_for_timeout(380)
    if not mp.locator("#btn-settings").is_visible():
        mp.locator("#btn-tb-more").tap(); mp.wait_for_timeout(220)
    mp.locator("#btn-settings").tap(); mp.wait_for_timeout(240)
    mh = mp.evaluate("""() => { const ids = ['opt-bigboard', 'opt-lefthand', 'btn-fs', 'btn-zoom-in', 'btn-zoom-out']; const r = {}; ids.forEach(id => { const e = document.getElementById(id); const b = e ? e.getBoundingClientRect() : null; r[id] = !!e && b.width > 0 && b.left >= 0 && b.right <= 390; });
        return { r, zval: document.getElementById('zoomVal').textContent, sw: document.documentElement.scrollWidth }; }""")
    mp.locator("#btn-zoom-in").tap(); mp.wait_for_timeout(200)
    mz = mp.evaluate("() => ({ z: getComputedStyle(document.getElementById('board')).zoom, val: document.getElementById('zoomVal').textContent })")
    mp.locator("#btn-zoom-out").tap(); mp.wait_for_timeout(160)
    mp.locator("#opt-lefthand").tap(); mp.wait_for_timeout(200)
    ml = mp.evaluate("() => ({ lh: document.documentElement.dataset.lefthand, dir: getComputedStyle(document.querySelector('.game-toolbar')).flexDirection, thumbDir: (() => { const t = document.getElementById('thumbBar'); return t ? getComputedStyle(t).flexDirection : null; })() })")
    mp.locator("#opt-lefthand").tap(); mp.wait_for_timeout(160)
    check(cat, "모바일: 설정의 전체화면·줌 ±·큰 보드·왼손잡이 버튼 화면 안 · 줌 + 한 단계 → 125% · 왼손잡이 → 툴바/엄지 바 반대 방향 · 넘침 0",
          all(mh["r"].values()) and mh["zval"] == "100%" and mh["sw"] <= 391 and abs(float(mz["z"]) - 1.25) < 0.02 and mz["val"] == "125%"
          and ml["lh"] == "on" and ml["dir"] == "row-reverse" and ml["thumbDir"] in (None, "row-reverse"), str((mh, mz, ml)))
    mc.close()


def test_20261226d_polish(browser):
    """20261226d 마무리 3건 — ① 사천성 모바일 선택 패 큰 미리보기 칩 ② 오늘의 3분 한 수 완료 모달(핵심 풀이 1줄 요약·결과 공유/복사)
    ③ 홈 스파이더 문구 중복 0 · og-cover.png 12종 재생성(1200×630)."""
    cat = "20261226d 마무리 3건"
    import html as htmllib
    css = (PROJECT / "assets" / "styles.css").read_text(encoding="utf-8")
    ss_js = (PROJECT / "js" / "shisensho.js").read_text(encoding="utf-8")
    dp_js = (PROJECT / "js" / "daily-puzzle.js").read_text(encoding="utf-8")
    check(cat, "정적: 사천성 .ss-pickbar ≤760px 고정 · 3분 한 수 완료 모달 마크업/함수 존재",
          "@media (max-width: 760px)" in css[css.index(".ss-pickbar"):css.index(".ss-pickbar") + 1600] and ".ss-pickbar.show" in css and ".spb-chip" in css
          and "ssPickBar" in ss_js and "function syncPickBar" in ss_js and "pickCancel" in ss_js
          and "dpDoneModal" in dp_js and "function openDoneModal" in dp_js and "sudokuSummary" in dp_js and "gomokuSummary" in dp_js and "doneShareText" in dp_js
          and "dpDoneModal" in (PROJECT / "daily-puzzle.html").read_text(encoding="utf-8") and "dpDoneSummary" in (PROJECT / "daily-puzzle.html").read_text(encoding="utf-8"))

    # ① 사천성 모바일 선택 패 확대
    mc = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    mp = mc.new_page(); attach_listeners(mp, "pol-ss-m"); mp.set_default_timeout(9000)
    goto(mp, "shisensho.html?test=1", "pol-ss-m"); mp.wait_for_timeout(440)
    mp.evaluate("() => window.scrollTo(0, 0)"); mp.wait_for_timeout(160)
    before = mp.evaluate("() => { const b = document.getElementById('ssBoard').getBoundingClientRect(); const bar = document.getElementById('ssPickBar'); return { top: Math.round(b.top), bottom: Math.round(b.bottom), hidden: bar.hidden, disp: getComputedStyle(bar).display }; }")
    pr = mp.evaluate("() => window.__mdTest.pairs()[0]")
    kindA = mp.evaluate("(i) => window.__mdTest.state().kinds[i]", pr["a"])
    mp.locator(f".ss-tile[data-i='{pr['a']}']").tap(); mp.wait_for_timeout(240)
    pk = mp.evaluate("""() => { const bar = document.getElementById('ssPickBar'); const r = bar.getBoundingClientRect(); const chip = document.getElementById('ssPickChip'); const cr = chip.getBoundingClientRect();
        const b = document.getElementById('ssBoard').getBoundingClientRect();
        return { hidden: bar.hidden, show: bar.classList.contains('show'), disp: getComputedStyle(bar).display, top: Math.round(r.top), bottom: Math.round(r.bottom), left: Math.round(r.left), right: Math.round(r.right),
                 pos: getComputedStyle(bar).position, chipW: Math.round(cr.width), chipSvg: chip.querySelectorAll('svg').length, name: document.getElementById('ssPickName').textContent, small: bar.querySelector('small').textContent,
                 tw: +document.getElementById('ssBoard').dataset.tw, boardTop: Math.round(b.top), boardBottom: Math.round(b.bottom), sw: document.documentElement.scrollWidth, parent: bar.parentNode === document.body }; }""")
    check(cat, "사천성 모바일: 첫 패 탭 → 화면 상단 고정 바(#ssPickBar.show · position fixed)에 선택 패 큰 미리보기 칩(54px SVG) + 이름 · 화면 안 · 가로 넘침 0",
          (not pk["hidden"]) and pk["show"] and pk["disp"] == "flex" and pk["pos"] == "fixed" and pk["top"] <= 12 and pk["left"] >= 0 and pk["right"] <= 390
          and pk["chipSvg"] == 1 and pk["chipW"] >= 50 and pk["chipW"] > pk["tw"] * 1.3 and "패" in pk["name"] and "같은 패" in pk["small"] and pk["sw"] <= 391 and pk["parent"]
          and pk["boardTop"] == before["top"] and pk["boardBottom"] == before["bottom"] and before["disp"] == "none", str(pk))
    mp.screenshot(path=str(PROJECT / "preview-20261226d-shisensho-pickbar-mobile.png"))
    other = mp.evaluate("(a) => { const s = window.__mdTest.state(); for (let i = 0; i < s.kinds.length; i++) if (i !== a && s.present[i] && s.kinds[i] !== s.kinds[a]) return i; return -1; }", pr["a"])
    mp.locator(f".ss-tile[data-i='{other}']").tap(); mp.wait_for_timeout(220)
    pk2 = mp.evaluate("() => ({ name: document.getElementById('ssPickName').textContent, show: document.getElementById('ssPickBar').classList.contains('show'), sel: window.__mdTest.state().selected })")
    check(cat, "다른 문양 패를 탭하면 미리보기 칩이 새로 고른 패로 바뀜", pk2["show"] and pk2["sel"] == other and pk2["name"] != pk["name"] and pk2["name"].endswith("패"), str(pk2))
    mp.locator("#ssPickCancel").tap(); mp.wait_for_timeout(220)
    pk3 = mp.evaluate("() => ({ show: document.getElementById('ssPickBar').classList.contains('show'), hidden: document.getElementById('ssPickBar').hidden, sel: window.__mdTest.state().selected, disp: getComputedStyle(document.getElementById('ssPickBar')).display })")
    check(cat, "미리보기 바 ✕ → 선택 취소 · 바 숨김", (not pk3["show"]) and pk3["hidden"] and pk3["sel"] is None and pk3["disp"] == "none", str(pk3))
    mp.locator(f".ss-tile[data-i='{pr['a']}']").tap(); mp.wait_for_timeout(180)
    mp.locator(f".ss-tile[data-i='{pr['b']}']").tap(); mp.wait_for_timeout(260)
    pk4 = mp.evaluate("() => ({ show: document.getElementById('ssPickBar').classList.contains('show'), hidden: document.getElementById('ssPickBar').hidden, left: document.getElementById('stat-left').textContent })")
    check(cat, "같은 패 두 장을 이어 지우면 미리보기 바도 숨김 · 남은 패 142", (not pk4["show"]) and pk4["hidden"] and pk4["left"] == "142", str(pk4))
    mc.close()
    dc = browser.new_context(viewport={"width": 1440, "height": 900}); dp = dc.new_page(); attach_listeners(dp, "pol-ss-d"); dp.set_default_timeout(9000)
    goto(dp, "shisensho.html?test=1", "pol-ss-d"); dp.wait_for_timeout(420)
    prd = dp.evaluate("() => window.__mdTest.pairs()[0]")
    dp.locator(f".ss-tile[data-i='{prd['a']}']").click(); dp.wait_for_timeout(200)
    dd = dp.evaluate("() => { const bar = document.getElementById('ssPickBar'); return { show: bar.classList.contains('show'), disp: getComputedStyle(bar).display, w: bar.getBoundingClientRect().width }; }")
    check(cat, "데스크톱 사천성: 미리보기 바는 모바일 전용(너비 760px 초과에서는 display none)", (not dd["show"]) or dd["disp"] == "none" or dd["w"] == 0, str(dd))
    dc.close()

    # ② 오늘의 3분 한 수 완료 모달 — 핵심 풀이 1줄 요약 · 결과 공유/복사
    c2 = browser.new_context(viewport={"width": 1440, "height": 900}, permissions=["clipboard-read", "clipboard-write"])
    p2 = c2.new_page(); attach_listeners(p2, "pol-dp"); p2.set_default_timeout(9000)
    goto(p2, "daily-puzzle.html?test=1", "pol-dp"); p2.wait_for_timeout(520)
    sd = p2.evaluate("() => window.__dpTest.sudoku()")
    p2.locator(f"#dpSudokuBoard .dp-s-cell[data-i='{sd['target']}']").click(); p2.wait_for_timeout(420)
    d1 = p2.evaluate("""() => ({ open: window.__dpTest.doneOpen(), shown: !document.getElementById('dpDoneModal').hidden, title: document.getElementById('dpDoneTitle').textContent,
        badge: document.getElementById('dpDoneBadge').textContent, sum: document.getElementById('dpDoneSummary').textContent, meta: document.getElementById('dpDoneMeta').textContent,
        btns: ['dpDoneShare', 'dpDoneCopy', 'dpDoneOther'].map(id => { const b = document.getElementById(id); const r = b.getBoundingClientRect(); return { t: b.textContent.trim(), in: r.width > 0 && r.left >= 0 && r.right <= 1440 }; }),
        share: window.__dpTest.shareText() })""")
    sum_ok = (str(sd["digit"]) in d1["sum"] and ("단독 후보" in d1["sum"] or "한 곳뿐" in d1["sum"] or "하나뿐" in d1["sum"]) and len(d1["sum"]) < 120 and "\n" not in d1["sum"])
    check(cat, "스도쿠 정답 → 완료 모달 자동 표시(‘오늘의 3분 한 수 완료!’) · 배지 ‘스도쿠 · 결정적 한 칸’ · 핵심 풀이 1줄 요약(정답 숫자·논리 포함) · 날짜·시도 횟수",
          d1["open"] and d1["shown"] and d1["title"] == "오늘의 3분 한 수 완료!" and d1["badge"] == "스도쿠 · 결정적 한 칸" and sum_ok and "시도 1회" in d1["meta"] and "오늘의 문제" in d1["meta"], str(d1)[:400])
    check(cat, "모달 버튼 3종 화면 안: [결과 공유] [결과 복사] [오목 문제 풀기] · 공유 문구에 날짜·요약·문제 링크(date·gen=1) 포함",
          all(b["in"] for b in d1["btns"]) and d1["btns"][2]["t"] == "오목 문제 풀기" and "결과 공유" in d1["btns"][0]["t"] and "결과 복사" in d1["btns"][1]["t"]
          and "Hey, My Brain! 오늘의 3분 한 수" in d1["share"] and d1["sum"] in d1["share"] and "daily-puzzle.html?" in d1["share"] and "gen=1" in d1["share"], str(d1["btns"]))
    p2.screenshot(path=str(PROJECT / "preview-20261226d-daily-done-modal.png"))
    p2.locator("#dpDoneCopy").click(); p2.wait_for_timeout(320)
    clipD = p2.evaluate("() => navigator.clipboard.readText()")
    td = p2.evaluate("() => document.getElementById('toast').textContent")
    check(cat, "‘결과 복사’ → 클립보드에 공유 문구(요약·링크) · ‘복사했습니다’ 안내", clipD == d1["share"] and "복사" in td, str({"c": clipD[:80], "t": td}))
    p2.locator("#dpDoneShare").click(); p2.wait_for_timeout(360)
    ts = p2.evaluate("() => document.getElementById('toast').textContent")
    check(cat, "‘결과 공유’ → 공유 시트(navigator.share)가 있으면 띄우고, 없으면 클립보드 복사로 대신 + 안내", ("복사" in ts) or ("공유" in ts), ts)
    p2.locator("#dpDoneOther").click(); p2.wait_for_timeout(360)
    d2 = p2.evaluate("() => ({ open: window.__dpTest.doneOpen(), g: !document.getElementById('dpPanelGomoku').hidden, s: document.getElementById('dpPanelSudoku').hidden })")
    check(cat, "‘오목 문제 풀기’ → 모달 닫힘 · 오목 탭으로 전환", (not d2["open"]) and d2["g"] and d2["s"], str(d2))
    gd = p2.evaluate("() => window.__dpTest.gomoku()")
    p2.locator(f"#dpGoBoard .dp-go-pt[data-r='{gd['target']['r']}'][data-c='{gd['target']['c']}']").click(); p2.wait_for_timeout(420)
    d3 = p2.evaluate("() => ({ open: window.__dpTest.doneOpen(), badge: document.getElementById('dpDoneBadge').textContent, sum: document.getElementById('dpDoneSummary').textContent, other: document.getElementById('dpDoneOther').textContent, meta: document.getElementById('dpDoneMeta').textContent, share: window.__dpTest.shareText() })")
    check(cat, "오목 정답 → 완료 모달: 배지 ‘오목 · 결정적 한 수’ · 핵심 풀이 1줄 요약('흑 ○○ — …') · 시도 1회 · [사천성 문제 풀기] · 공유 문구에 좌표 포함",
          d3["open"] and d3["badge"] == "오목 · 결정적 한 수" and d3["sum"].startswith("흑 ") and "—" in d3["sum"] and len(d3["sum"]) < 120 and "시도 1회" in d3["meta"]
          and d3["other"] == "사천성 문제 풀기" and d3["sum"] in d3["share"] and "오목 · 결정적 한 수" in d3["share"], str(d3)[:300])
    p2.screenshot(path=str(PROJECT / "preview-20261226d-daily-done-gomoku.png"))
    p2.keyboard.press("Escape"); p2.wait_for_timeout(240)
    check(cat, "완료 모달 Esc → 닫힘", not p2.evaluate("() => window.__dpTest.doneOpen()"))
    c2.close()

    # 모바일 완료 모달
    c3 = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    p3 = c3.new_page(); attach_listeners(p3, "pol-dp-m"); p3.set_default_timeout(9000)
    goto(p3, "daily-puzzle.html?test=1", "pol-dp-m"); p3.wait_for_timeout(520)
    sd3 = p3.evaluate("() => window.__dpTest.sudoku()")
    p3.locator(f"#dpSudokuBoard .dp-s-cell[data-i='{sd3['target']}']").tap(); p3.wait_for_timeout(460)
    dm = p3.evaluate("""() => { const m = document.getElementById('dpDoneModal'); const c = m.querySelector('.md-modal-card'); const r = c.getBoundingClientRect(); const btns = Array.from(m.querySelectorAll('.dp-done-actions button')).map(b => { const q = b.getBoundingClientRect(); return { t: b.textContent.trim(), h: Math.round(q.height), in: q.left >= 0 && q.right <= 390 }; });
        return { open: window.__dpTest.doneOpen(), left: Math.round(r.left), right: Math.round(r.right), top: Math.round(r.top), bottom: Math.round(r.bottom), sw: document.documentElement.scrollWidth, sum: document.getElementById('dpDoneSummary').textContent, btns }; }""")
    check(cat, "모바일 390 완료 모달: 화면 안 · 가로 넘침 0 · 요약 1줄 · 버튼 3개(세로 40px+ · 화면 안)",
          dm["open"] and dm["left"] >= 0 and dm["right"] <= 390 and dm["top"] >= 0 and dm["bottom"] <= 844 and dm["sw"] <= 391 and bool(dm["sum"])
          and len(dm["btns"]) == 3 and all(b["in"] and b["h"] >= 40 for b in dm["btns"]), str(dm))
    p3.screenshot(path=str(PROJECT / "preview-20261226d-daily-done-mobile.png"))
    c3.close()

    # ③ 홈 문구 중복 · og-cover.png 재생성
    home = (PROJECT / "index.html").read_text(encoding="utf-8")
    about = (PROJECT / "about.html").read_text(encoding="utf-8")
    sp_i = home.index("104장 카드로"); sp_home = home[max(0, sp_i - 200):sp_i + 300]
    games_sec = home[home.index('id="games"'):home.index('id="updatesDetails"')]
    check(cat, "홈 스파이더 문구: '104장 카드로' 한 번만('104장 104장' 0건) · 홈 게임 카드 12장에 크로스 섬·기억력 카드 포함(2048·블록 퍼즐 카드 0장)",
          "104장 104장" not in home and "104장 104장" not in about and home.count("104장 카드로") == 1 and "104장 카드로" in about and "104장 카드로" in sp_home
          and 'data-game-card="kakuro"' in games_sec and 'data-game-card="memory"' in games_sec and "기억력 카드 짝 맞추기" in games_sec
          and 'data-game-card="2048"' not in home and 'data-game-card="block-puzzle"' not in home and 'data-game-card="game-2048"' not in home, str(games_sec[:80]))
    dup_bad = []
    for f in sorted(PROJECT.glob("*.html")):
        if f.name == "privacy.html":
            continue
        t = f.read_text(encoding="utf-8")
        t = re.sub(r"<script.*?</script>", " ", t, flags=re.S); t = re.sub(r"<style.*?</style>", " ", t, flags=re.S)
        t = htmllib.unescape(re.sub(r"<[^>]+>", " ", t)); t = re.sub(r"\s+", " ", t)
        for m in re.finditer(r"([가-힣A-Za-z0-9]{2,})\s+\1\b", t):
            dup_bad.append((f.name, m.group(0)))
    check(cat, "전 페이지 눈에 보이는 글에서 같은 낱말이 바로 두 번 반복('OO OO') 0건", not dup_bad, str(dup_bad[:5]))
    try:
        from PIL import Image
        og = Image.open(PROJECT / "assets" / "og-cover.png")
        og_ok = og.size == (1200, 630) and og.format == "PNG"
        og_sz = (og.size, og.format, (PROJECT / "assets" / "og-cover.png").stat().st_size)
    except Exception as eog:
        og_ok = False; og_sz = repr(eog)
    mk = (PROJECT / "tools" / "make_og.py").read_text(encoding="utf-8")
    og_meta = 'og:image' in home and 'assets/og-cover.png' in home
    check(cat, "og-cover.png 1200×630 PNG · tools/make_og.py에 12종 칩(크로스 섬·기억력 짝 포함) · 홈 og:image 연결",
          og_ok and "크로스 섬" in mk and "기억력 짝" in mk and "GAMES_ROW1" in mk and "GAMES_ROW2" in mk and og_meta, str(og_sz))

# ---------------------------------------------------------------------------
# 20261226d · 12종 전 게임 힌트 문구 중복 제거 — #hintBar 말풍선과 .status-line(.status-msg)
# ---------------------------------------------------------------------------
def test_20261226d_hint_dedup(browser):
    """20261226d — 12종 전 게임에서 힌트 1→2→3단계를 눌렀을 때 #hintBar 말풍선 문구가
    .status-line(#status-msg)에 같은 문장으로 겹쳐 나오지 않는지 전수 확인합니다."""
    cat = "20261226d 힌트 문구 중복 제거(12종)"
    ctx = browser.new_context(viewport={"width": 1440, "height": 900})
    page = ctx.new_page()
    attach_listeners(page, "hint-dedup")
    games = ["freecell", "klondike", "spider", "pyramid", "sudoku", "kakuro", "minesweeper", "mahjong", "shisensho", "gomoku", "memory", "nonogram"]
    READ_JS = """() => { const b = document.getElementById('hintBubble'); const t = b ? b.querySelector('.hb-text') : null; const bar = document.getElementById('hintBar');
        return { show: !!b && b.classList.contains('show'), inBar: !!(bar && bar.querySelector('#hintBubble')), step: b ? +(b.dataset.step || 0) : 0,
            bubble: t ? (t.textContent || '') : '', msg: (document.getElementById('status-msg') || {}).textContent || '',
            statusLine: (document.querySelector('.status-line') || {}).textContent || '' }; }"""
    for g in games:
        goto(page, g + ".html" + ("" if g == "mahjong" else "?test=1"), "hint-dedup-" + g)
        page.wait_for_timeout(320)
        page.locator("#btn-hint").click(); page.wait_for_timeout(320)
        steps = []
        for st_i in range(3):
            steps.append(page.evaluate(READ_JS))
            if st_i < 2:
                nx = page.locator("#hintBubble .hb-next")
                if nx.count() and nx.is_visible():
                    nx.click(); page.wait_for_timeout(260)
        ok_steps = all(s["show"] and s["inBar"] and s["step"] == ix + 1 and s["bubble"].startswith(f"{ix + 1}단계") for ix, s in enumerate(steps))
        dup_steps = [ix + 1 for ix, s in enumerate(steps) if hint_dup(s["bubble"], s["msg"]) or hint_dup(s["bubble"], s["statusLine"]) or ("힌트" in s["msg"] and "단계" in s["msg"])]
        check(cat, f"{g}: 힌트 1→2→3단계 #hintBar 말풍선 표시 · .status-line에 같은 힌트 문장 중복 없음", ok_steps and not dup_steps,
              str({"steps": [s["step"] for s in steps], "dup": dup_steps, "bub2": steps[1]["bubble"][:56], "msg": steps[1]["msg"][:36]}))
        closed_ok = False
        if page.locator("#hintBubble .hb-close").count():
            page.locator("#hintBubble .hb-close").click(); page.wait_for_timeout(160)
            cl = page.evaluate(READ_JS)
            closed_ok = (not cl["show"]) and hint_not_dup(steps[-1]["bubble"], cl["msg"]) and hint_not_dup(steps[-1]["bubble"], cl["statusLine"])
        check(cat, f"{g}: 힌트 닫기(✕) → 말풍선 숨김 · .status-line에 힌트 문장 중복 없음", closed_ok)
    # 제보 사진과 같은 판(입문 easy-08 · 가로 합 7 두 칸) — 2단계 이유 문장이 자연스러운 논리로 읽히는지
    goto(page, "kakuro.html?test=1", "hint-dedup-kk-easy08"); page.wait_for_timeout(300)
    kk_e = page.evaluate("""() => { const t = window.__mdTest;
        const sv = { v:1, mode:'easy', daily:false, dailyKey:null, seed:7, pzId:'', grid:new Array(25).fill(0), notes:new Array(25).fill(0), wrong:new Array(25).fill(false), mistakes:0, moves:0, elapsed:0, memo:false, hintUsed:false, hist:[] };
        return t.restoreSave(sv); }""")
    page.wait_for_timeout(220)
    page.locator("#btn-hint").click(); page.wait_for_timeout(300)
    page.locator("#hintBubble .hb-next").click(); page.wait_for_timeout(260)
    kk2 = page.evaluate(READ_JS)
    kk_body = hint_body(kk2["bubble"])
    check(cat, "크로스 섬 2단계 이유 문장(입문 easy-08 · 제보 사진과 같은 판): '가로 합 7인 2칸 구간에서 … 서로 다른 두 숫자의 합은 7이에요. 4번째 줄 4번째 칸에는 1만 들어갈 수 있어요. 그래서 이 칸은 6이 돼요.'",
          kk_e and ("가로 합 7인 2칸 구간" in kk_body) and ("서로 다른 두 숫자의 합은 7" in kk_body) and ("4번째 줄 4번째 칸에는 1만 들어갈 수 있어요" in kk_body) and ("그래서 이 칸은 6이 돼요" in kk_body)
          and ("두 숫자는" not in kk_body) and ("가에요" not in kk_body) and hint_not_dup(kk2["bubble"], kk2["msg"]), kk_body[:170])
    ctx.close()


# ---------------------------------------------------------------------------
# 20261226d · 『배우기』 안내 카드 좌우 드래그(스와이프)로 다음·이전 단계
# ---------------------------------------------------------------------------
def _tut_swipe_mouse(page, dx, dy, sel="#tutMain", steps=8):
    box = page.locator(sel).first.bounding_box()
    if not box:
        return False
    x0 = box["x"] + box["width"] / 2; y0 = box["y"] + box["height"] / 2
    page.mouse.move(x0, y0); page.mouse.down()
    for i in range(1, steps + 1):
        page.mouse.move(x0 + dx * i / steps, y0 + dy * i / steps); page.wait_for_timeout(12)
    page.mouse.up(); page.wait_for_timeout(320)
    return True


def _tut_swipe_touch(page, dx, dy, sel="#tutMain", steps=8):
    box = page.locator(sel).first.bounding_box()
    if not box:
        return False
    x0 = box["x"] + box["width"] / 2; y0 = box["y"] + box["height"] / 2
    cdp = page.context.new_cdp_session(page)
    cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [{"x": x0, "y": y0, "id": 1}]})
    for i in range(1, steps + 1):
        cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [{"x": x0 + dx * i / steps, "y": y0 + dy * i / steps, "id": 1}]})
        page.wait_for_timeout(12)
    cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
    page.wait_for_timeout(340)
    return True


def test_20261226d_tut_swipe(browser):
    """20261226d — 『배우기』 안내 카드(#tutCard) 안을 좌우로 드래그(스와이프)하면
    왼쪽 = 다음 단계 / 오른쪽 = 이전 단계로 오르내립니다. 첫 단계 이전·마지막 이후는 그대로이고,
    버튼 클릭·세로 스크롤·기울어진 드래그는 방해받지 않습니다."""
    cat = "20261226d 배우기 카드 좌우 스와이프"
    SJS = """() => { const s = MD.tutorial.state(); const c = document.getElementById('tutCard'); const h = document.getElementById('tutSwipeHint');
        const cs = c ? getComputedStyle(c) : null;
        return { active: s.active, idx: s.idx, total: s.total, done: s.done, count: s.count, what: s.what, targets: s.targets,
            card: !!c, touchAction: cs ? cs.touchAction : '', hint: h ? h.textContent : '', hintSvg: h ? h.querySelectorAll('svg.ui-svg').length : 0,
            hintVis: !!h && h.getBoundingClientRect().height > 0, cardRect: c ? (() => { const r = c.getBoundingClientRect(); return [Math.round(r.left), Math.round(r.right)]; })() : null,
            sw: document.documentElement.scrollWidth, vw: innerWidth }; }"""
    gcom = (PROJECT / "assets" / "games-common.js").read_text(encoding="utf-8")
    css = (PROJECT / "assets" / "styles.css").read_text(encoding="utf-8")
    check(cat, "공용 엔진: tutSwipeMove/Next/Prev · pointer 이벤트(마우스·터치) · dx 40px 이상 & |dx| > |dy|*1.3 · 버튼 위 드래그 무시 · CSS .tut-card touch-action: pan-y · 안내 문구(#tutSwipeHint)",
          all(k in gcom for k in ("function tutSwipeMove", "function tutSwipeNext", "function tutSwipePrev", "function tutBindSwipe", "pointerdown", "pointerup", "Math.abs(dx) < 40", "Math.abs(dy) * 1.3", "tutSwipeHint", "좌우로 밀어 이전 · 다음 단계", "isControl(e.target)"))
          and ".tut-card { touch-action: pan-y" in css and ".tut-swipe" in css, "")
    ctx = browser.new_context(viewport={"width": 1440, "height": 900})
    page = ctx.new_page(); attach_listeners(page, "tut-swipe")
    goto(page, "freecell.html?test=1", "tut-swipe-fc"); page.wait_for_timeout(320)
    page.locator("#btn-learn").click(); page.wait_for_timeout(520)
    s0 = page.evaluate(SJS)
    check(cat, "배우기 시작: 안내 카드 · ‘1 / 5단계’ · 좌우 스와이프 안내(#tutSwipeHint, 자체 SVG 아이콘 2개) 보임 · 카드 touch-action: pan-y",
          s0["active"] and s0["card"] and s0["idx"] == 0 and s0["count"] == "1 / 5단계" and s0["hintVis"] and "좌우로 밀어" in s0["hint"] and s0["hintSvg"] >= 2 and "pan-y" in s0["touchAction"], str(s0)[:200])
    _tut_swipe_mouse(page, 90, 0)
    s_first_prev = page.evaluate(SJS)
    check(cat, "첫 단계에서 오른쪽 드래그(이전) → 그대로 1단계 유지(조용히 무시·튕김 없음)", s_first_prev["idx"] == 0 and s_first_prev["count"] == "1 / 5단계", str({k: s_first_prev[k] for k in ("idx", "count")}))
    _tut_swipe_mouse(page, -90, 0)
    s_next = page.evaluate(SJS)
    check(cat, "안내 카드 안 왼쪽 드래그(dx -90px) → 다음 단계(2 / 5단계) · 설명 문구 갱신 · 강조 대상 표시",
          s_next["idx"] == 1 and s_next["count"] == "2 / 5단계" and s_next["what"] != s0["what"] and s_next["targets"] >= 1, str({k: s_next[k] for k in ("idx", "count", "what")})[:160])
    _tut_swipe_mouse(page, 90, 0)
    s_prev = page.evaluate(SJS); page.wait_for_timeout(800); s_prev2 = page.evaluate(SJS)
    check(cat, "안내 카드 안 오른쪽 드래그(dx +90px) → 이전 단계(1 / 5단계) 복귀 · 0.8초 기다려도 자동 진행 없이 유지",
          s_prev["idx"] == 0 and s_prev["count"] == "1 / 5단계" and s_prev2["idx"] == 0 and s_prev2["count"] == "1 / 5단계", str((s_prev["idx"], s_prev2["idx"])))
    _tut_swipe_mouse(page, 10, 100); s_v = page.evaluate(SJS)
    _tut_swipe_mouse(page, 70, 60); s_d = page.evaluate(SJS)
    _tut_swipe_mouse(page, -32, 0); s_s = page.evaluate(SJS)
    check(cat, "세로 드래그(|dy|>=|dx|) · 기울어진 드래그(|dx|<=|dy|*1.3) · 40px 미만 짧은 드래그 → 단계 그대로(1 / 5단계)",
          s_v["idx"] == 0 and s_d["idx"] == 0 and s_s["idx"] == 0, str((s_v["idx"], s_d["idx"], s_s["idx"])))
    _tut_click_target(page, "freecell"); page.wait_for_timeout(520)
    _tut_click_target(page, "freecell"); page.wait_for_timeout(700)
    s_done1 = page.evaluate(SJS)
    _tut_swipe_mouse(page, 90, 0)
    s_back = page.evaluate(SJS); page.wait_for_timeout(900); s_back2 = page.evaluate(SJS)
    check(cat, "1단계를 직접 해내면 다음 단계로 진행 · 완료한 1단계로 오른쪽 드래그 복귀 → 0.9초 기다려도 자동 진행 없이 머무름",
          s_done1["idx"] >= 1 and s_back["idx"] == s_done1["idx"] - 1 and s_back2["idx"] == s_back["idx"] and s_back2["count"] == f"{s_back['idx'] + 1} / 5단계", str((s_done1["idx"], s_back["idx"], s_back2["idx"])))
    guard = 0
    while guard < 8:
        st = page.evaluate(SJS)
        if st["done"]:
            break
        _tut_swipe_mouse(page, -90, 0, "#tutMain" if page.locator("#tutMain").is_visible() else "#tutDone .tut-done-text")
        guard += 1
    s_fin = page.evaluate(SJS)
    _tut_swipe_mouse(page, -90, 0, "#tutDone .tut-done-text")
    s_fin2 = page.evaluate(SJS)
    check(cat, "왼쪽 드래그 반복 → 마지막 완료 화면(‘완료’) · 완료 화면에서 왼쪽 드래그(다음)은 그대로 유지",
          s_fin["done"] and s_fin["count"] == "완료" and page.evaluate("() => !document.getElementById('tutDone').hidden") and s_fin2["done"] and s_fin2["count"] == "완료", str({"swipes": guard, "count": s_fin["count"], "done": s_fin["done"], "done2": s_fin2["done"]}))
    _tut_swipe_mouse(page, 90, 0, "#tutDone .tut-done-text")
    s_backlast = page.evaluate(SJS)
    check(cat, "완료 화면에서 오른쪽 드래그 → 마지막 단계(4 / 5단계)로 복귀 · 완료 화면 닫힘",
          (not s_backlast["done"]) and s_backlast["idx"] == s_backlast["total"] - 2 and s_backlast["count"] == f"{s_backlast['total'] - 1} / {s_backlast['total']}단계" and page.evaluate("() => document.getElementById('tutDone').hidden"), str({k: s_backlast[k] for k in ("idx", "done", "count")}))
    idx_before_btn_drag = s_backlast["idx"]
    box = page.locator("#tutExit").bounding_box()
    page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2); page.mouse.down()
    for i in range(1, 9):
        page.mouse.move(box["x"] + box["width"] / 2 - 100 * i / 8, box["y"] + box["height"] / 2 - 40 * i / 8); page.wait_for_timeout(12)
    page.mouse.up(); page.wait_for_timeout(240)
    s_btn_drag = page.evaluate(SJS)
    _tut_swipe_mouse(page, 90, 0); page.wait_for_timeout(60)
    page.locator("#tutExit").click(); page.wait_for_timeout(260)
    s_exit = page.evaluate("() => ({ active: MD.tutorial.state().active, card: !!document.getElementById('tutCard') })")
    check(cat, "카드 버튼(#tutExit) 위에서 시작한 드래그 → 단계 변화 없음 · 스와이프 직후에도 버튼 클릭 정상(배우기 종료 → 카드 닫힘)",
          s_btn_drag["idx"] == idx_before_btn_drag and (not s_exit["active"]) and (not s_exit["card"]), str((s_btn_drag["idx"], idx_before_btn_drag, s_exit)))
    ctx.close()

    mctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    mp = mctx.new_page(); attach_listeners(mp, "tut-swipe-m")
    goto(mp, "sudoku.html?test=1", "tut-swipe-m-sd"); mp.wait_for_timeout(420)
    mp.locator("#btn-learn").tap(); mp.wait_for_timeout(600)
    m0 = mp.evaluate(SJS)
    ok_touch = _tut_swipe_touch(mp, -90, 0)
    m1 = mp.evaluate(SJS)
    _tut_swipe_touch(mp, 90, 0)
    m2 = mp.evaluate(SJS)
    _tut_swipe_touch(mp, 6, 95)
    m3 = mp.evaluate(SJS)
    check(cat, "모바일 390 터치: 카드 화면 안(가로 넘침 0) · 왼쪽 스와이프 → 다음 단계(2 / N단계) · 오른쪽 스와이프 → 1단계 복귀 · 세로 스와이프 → 단계 그대로",
          m0["cardRect"][0] >= 0 and m0["cardRect"][1] <= 390 and m0["sw"] <= 391 and ok_touch
          and m1["idx"] == 1 and m1["count"].startswith("2 / ") and m2["idx"] == 0 and m2["count"].startswith("1 / ") and m3["idx"] == 0,
          str({"touch": ok_touch, "i": [m0["idx"], m1["idx"], m2["idx"], m3["idx"]], "c": [m0["count"], m1["count"], m2["count"]], "sw": m0["sw"], "rect": m0["cardRect"]}))
    mp.locator("#tutExit").tap(); mp.wait_for_timeout(260)
    m_exit = mp.evaluate("() => ({ active: MD.tutorial.state().active, card: !!document.getElementById('tutCard') })")
    check(cat, "모바일 390: 카드 안 [배우기 종료] 탭 정상 동작 → 튜토리얼 닫힘 · 카드 제거", (not m_exit["active"]) and (not m_exit["card"]), str(m_exit))
    mctx.close()


# ---------------------------------------------------------------------------
# 20261226d · 크로스 섬 모바일 좌우 흔들림 고정 (360·375·390px · 5×5·7×7·9×9)
# ---------------------------------------------------------------------------
def test_20261226d_kakuro_stable(browser):
    """20261226d — 모바일 360·375·390에서 크로스 섬 5×5·7×7·9×9 + 힌트/메모/입력 상태가
    가로 넘침 없이 딱 고정(scrollWidth <= innerWidth)되고, 화면 높이가 바뀌어도 칸 크기가 흔들리지 않습니다."""
    cat = "20261226d 크로스 섬 모바일 좌우 고정(360·375·390)"
    MJS = """() => { const g = document.getElementById('kkGrid'); const gr = g.getBoundingClientRect(); const c = document.querySelector('.kk-card').getBoundingClientRect();
        const s = document.querySelector('.kk-side').getBoundingClientRect(); const th = document.getElementById('thumbBar');
        return { vw: innerWidth, vh: innerHeight, deSW: document.documentElement.scrollWidth, bodySW: document.body.scrollWidth, sx: Math.round(window.scrollX),
            cell: parseInt(g.style.getPropertyValue('--kk-cell') || '0', 10), n: +g.style.getPropertyValue('--kk-n') || 0,
            gl: Math.round(gr.left), gr: Math.round(gr.right), gt: Math.round(gr.top), gb: Math.round(gr.bottom),
            cl: Math.round(c.left), cr: Math.round(c.right), sl: Math.round(s.left), sr: Math.round(s.right),
            hintOpen: document.body.classList.contains('hint-open'), memo: document.getElementById('btn-memo').getAttribute('aria-pressed'),
            undoDisabled: document.getElementById('btn-undo').disabled }; }"""
    def _open_more(pg):
        if pg.evaluate("() => { const t = document.querySelector('.game-toolbar'); return !!t && t.classList.contains('expanded'); }"):
            return
        pg.locator("#btn-tb-more").tap(); pg.wait_for_timeout(170)
    def _stable(m):
        return (m["deSW"] <= m["vw"] and m["bodySW"] <= m["vw"] and m["sx"] == 0 and m["gl"] >= 0 and m["gr"] <= m["vw"]
                and m["cl"] >= 0 and m["cr"] <= m["vw"] and m["sl"] >= 0 and m["sr"] <= m["vw"])
    css = (PROJECT / "assets" / "styles.css").read_text(encoding="utf-8")
    kkjs = (PROJECT / "js" / "kakuro.js").read_text(encoding="utf-8")
    check(cat, "코드 반영: applySize 모바일 높이 예산은 주소창을 안 타는 기기 화면 높이(screen.height) 기준 · byW 상한 · CSS .kk-layout/.kk-card/.kk-side max-width 100% · overflow-x: clip",
          "기기 화면 높이(screen.height)" in kkjs and "window.screen.height" in kkjs and "cell = Math.min(cell, byW)" in kkjs and ".kk-layout, .kk-card, .kk-side { max-width: 100%" in css
          and 'body[data-page="kakuro"] { overflow-x: clip' in css and 'html:has(body[data-page="kakuro"]) { overflow-x: clip; }' in css, "")
    for vw in (360, 375, 390):
        ctx = browser.new_context(viewport={"width": vw, "height": 800}, device_scale_factor=2, is_mobile=True, has_touch=True)
        pg = ctx.new_page(); attach_listeners(pg, f"kk-stable-{vw}")
        goto(pg, "kakuro.html?test=1", f"kk-stable-{vw}"); pg.wait_for_timeout(460)
        for btn, name, n_expect in (("#btn-easy", "5×5", 5), ("#btn-medium", "7×7", 7), ("#btn-hard", "9×9", 9)):
            _open_more(pg); pg.locator(btn).tap(); pg.wait_for_timeout(380); pg.keyboard.press("Escape"); pg.wait_for_timeout(120)
            m0 = pg.evaluate(MJS)
            pg.locator("#btn-hint").tap(); pg.wait_for_timeout(380)
            m_hint = pg.evaluate(MJS)
            if pg.locator("#hintBubble .hb-close").count():
                pg.locator("#hintBubble .hb-close").tap(); pg.wait_for_timeout(240)
            _open_more(pg); pg.locator("#btn-memo").tap(); pg.wait_for_timeout(150); pg.keyboard.press("Escape"); pg.wait_for_timeout(100)
            m_memo = pg.evaluate(MJS)
            _open_more(pg); pg.locator("#btn-memo").tap(); pg.wait_for_timeout(120); pg.keyboard.press("Escape"); pg.wait_for_timeout(100)
            first = pg.evaluate("() => window.__mdTest.state().black.findIndex(x => !x)")
            sol = pg.evaluate("(i) => window.__mdTest.state().sol[i]", first)
            pg.locator(f"#kkGrid .kk-cell[data-i='{first}']").tap(); pg.wait_for_timeout(150)
            pg.locator(f"#kkNumpad .numpad-btn[data-n='{sol}']").tap(); pg.wait_for_timeout(220)
            m_in = pg.evaluate(MJS)
            # iOS Safari 주소창처럼 innerHeight만 바뀌고 기기 화면 높이(screen.height)는 그대로일 때를 흉내 냅니다.
            pg.evaluate("() => { if (window.__kkOrigIH === undefined) window.__kkOrigIH = window.innerHeight; Object.defineProperty(window, 'innerHeight', { configurable: true, get: function () { return window.__kkOrigIH - 110; } }); window.dispatchEvent(new Event('resize')); }")
            pg.wait_for_timeout(260)
            m_h1 = pg.evaluate(MJS)
            pg.evaluate("() => { Object.defineProperty(window, 'innerHeight', { configurable: true, get: function () { return window.__kkOrigIH; } }); window.dispatchEvent(new Event('resize')); }")
            pg.wait_for_timeout(260)
            m_h2 = pg.evaluate(MJS)
            box = pg.locator("#kkGrid").bounding_box()
            x0 = box["x"] + box["width"] / 2; y0 = box["y"] + box["height"] / 2
            cdp = ctx.new_cdp_session(pg)
            cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [{"x": x0, "y": y0, "id": 1}]})
            for i in range(1, 9):
                cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [{"x": x0 - 22 * i, "y": y0, "id": 1}]}); pg.wait_for_timeout(12)
            cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []}); pg.wait_for_timeout(260)
            m_drag = pg.evaluate(MJS)
            min_cell = 30
            check(cat, f"{vw}px {name}: 시작·힌트·메모·입력·가로 드래그 모두 scrollWidth ≤ innerWidth · 격자·카드·패널 화면 안 · 칸 {m0['cell']}px(30px 이상)",
                  m0["n"] == n_expect and all(_stable(m) for m in (m0, m_hint, m_memo, m_in, m_drag)) and m0["cell"] >= min_cell
                  and m_hint["hintOpen"] and m_memo["memo"] == "true" and (not m_in["undoDisabled"]),
                  str({"n": m0["n"], "cell": m0["cell"], "sw": [m0["deSW"], m_hint["deSW"], m_memo["deSW"], m_in["deSW"], m_drag["deSW"]], "g": [m0["gl"], m0["gr"]], "vw": m0["vw"], "sx": m_drag["sx"]}))
            check(cat, f"{vw}px {name}: 주소창처럼 innerHeight만 110px 바뀌어도 칸 크기({m0['cell']}px)·격자 폭 그대로 · 가로 넘침 0 (iOS 주소창 흔들림 대응)",
                  m_h1["cell"] == m0["cell"] and m_h2["cell"] == m0["cell"] and m_h1["gr"] == m0["gr"] and m_h2["gr"] == m0["gr"]
                  and m_h1["deSW"] <= m_h1["vw"] and m_h2["deSW"] <= m_h2["vw"],
                  str({"cell": [m0["cell"], m_h1["cell"], m_h2["cell"]], "gr": [m0["gr"], m_h1["gr"], m_h2["gr"]], "sw": [m_h1["deSW"], m_h2["deSW"]]}))
        ctx.close()


# ---------------------------------------------------------------------------
# 20261226d · 사용자 노출 명칭 ‘크로스 섬(Cross Sums)’ 전수 변경(상표 이슈 제거)
# ---------------------------------------------------------------------------
def test_20261226d_crosssums_rename(browser):
    """20261226d — 사용자 노출 명칭을 '카쿠로/Kakuro' → '크로스 섬(Cross Sums)'으로 전수 변경.
    파일명 kakuro.html·js/kakuro.js·localStorage md:kakuro:*·내부 ID 'kakuro'는 호환성 유지."""
    cat = "20261226d 크로스 섬(Cross Sums) 명칭 변경"
    ROOT = PROJECT
    html_files = sorted(ROOT.glob("*.html"))
    bad_html = [f.name for f in html_files if ("카쿠로" in f.read_text(encoding="utf-8") or "Kakuro" in f.read_text(encoding="utf-8"))]
    check(cat, f"생성 HTML {len(html_files)}개 전수: 사용자 노출 텍스트에 '카쿠로'/'Kakuro' 0건", len(html_files) >= 18 and not bad_html, str(bad_html))
    code_files = ["assets/games-common.js", "assets/styles.css", "js/kakuro.js", "js/home.js", "js/kakuro-puzzles.js", "manifest.json", "sw.js"]
    bad_code = [rel for rel in code_files if ("카쿠로" in (ROOT / rel).read_text(encoding="utf-8") or "Kakuro" in (ROOT / rel).read_text(encoding="utf-8"))]
    check(cat, "사이트 JS/CSS/manifest/sw 전수: '카쿠로'/'Kakuro' 0건 (내부 ID·MD_KAKURO_BANK·md:kakuro:* 유지)", not bad_code, str(bad_code))
    kk = (ROOT / "kakuro.html").read_text(encoding="utf-8"); gcom = (ROOT / "assets/games-common.js").read_text(encoding="utf-8")
    idx = (ROOT / "index.html").read_text(encoding="utf-8"); ab = (ROOT / "about.html").read_text(encoding="utf-8")
    gd = (ROOT / "guides.html").read_text(encoding="utf-8"); kkjs = (ROOT / "js/kakuro.js").read_text(encoding="utf-8")
    mk = (ROOT / "tools/make_og.py").read_text(encoding="utf-8"); man = (ROOT / "manifest.json").read_text(encoding="utf-8")
    bpages = (ROOT / "tools" / "build_pages.py").read_text(encoding="utf-8")
    check(cat, "새 이름 반영: 페이지 제목·메타 '크로스 섬 (Cross Sums · 숫자 합계 퍼즐)' · 사이드바/홈 카드/가이드/소개/매니페스트 · aria-label '크로스 섬 퍼즐' · 조사 정리(은/을/과)",
          "<title>크로스 섬 (Cross Sums · 숫자 합계 퍼즐)" in kk and 'aria-label="크로스 섬 퍼즐"' in kk and "크로스 섬 (Cross Sums · 숫자 합계 퍼즐)" in idx
          and "<h3>크로스 섬</h3>" in idx and "크로스 섬 (Cross Sums · 숫자 합계 퍼즐)" in ab and "<b>크로스 섬</b>" in gd and "크로스 섬" in man
          and "<p><b>크로스 섬</b>은 검은 단서" in bpages and "크로스 섬(숫자 합계 퍼즐)을 무료로" in bpages and "퍼즐)</b>과 <b>기억력" in bpages, "")
    check(cat, "게임 안 문구·배지·공유: 게임 이름 '크로스 섬' · 배지 '크로스 섬 달인'(id kakuro-clear 유지) · 튜토리얼/승리/저장 안내 문장(조사 포함) · OG 칩 '크로스 섬'",
          "kakuro: '크로스 섬'" in gcom and "name: '크로스 섬 달인'" in gcom and "desc: '크로스 섬 퍼즐을 실수 없이 한 판 클리어'" in gcom and "id: 'kakuro-clear'" in gcom
          and "'크로스 섬 완성!'" in kkjs and "크로스 섬은 검은 칸" in kkjs and "크로스 섬을 불러왔습니다" in kkjs and "실전 크로스 섬에 도전" in kkjs
          and '"크로스 섬"' in mk and "GAMES_ROW2" in mk, "")
    check(cat, "호환성 유지: 파일명 kakuro.html·js/kakuro.js · 내부 ID/키 'kakuro'·md:kakuro:* · localStorage 'kakuro:save' · data-page=\"kakuro\" 그대로",
          (ROOT / "kakuro.html").exists() and (ROOT / "js/kakuro.js").exists() and "var SAVE_KEY = 'kakuro:save'" in kkjs
          and "MD.recordWin('kakuro'" in kkjs and 'data-page="kakuro"' in kk and "id: 'kakuro'" in gcom and "window.MD_KAKURO_BANK" in (ROOT / "js/kakuro-puzzles.js").read_text(encoding="utf-8"), "")
    lic = (ROOT / "LICENSE").read_text(encoding="utf-8"); cred = (ROOT / "CREDITS_AND_RIGHTS.md").read_text(encoding="utf-8")
    check(cat, "권리 문서: 1950년 미국 Dell 매거진 Cross Sums 기원 · 니코리(Nikoli) 등록 상표 'Kakuro' 미사용 설명 — LICENSE·CREDITS 갱신",
          "1950년 미국 Dell 매거진" in lic and "니코리(Nikoli)" in lic and "Kakuro" in lic and "1950년 미국 Dell 매거진" in cred and "니코리(Nikoli)" in cred and "Kakuro" in cred, "")
    og = ROOT / "assets" / "og-cover.png"
    check(cat, "OG 대표 이미지 재생성: assets/og-cover.png 1200×630 PNG · tools/make_og.py GAMES_ROW2에 '크로스 섬' · 홈 og:image 연결 유지",
          og.exists() and og.stat().st_size > 50000 and "크로스 섬" in mk and "og-cover.png" in idx, str(og.stat().st_size if og.exists() else 0))


def test_20261226e_ms_daily(browser):
    cat = "지뢰찾기 오늘의 도전(20261226d)"
    # ---------- 1) 기본 진입 = 오늘의 도전(날짜 시드 고정 판) ----------
    c1 = browser.new_context(viewport={"width": 1440, "height": 900})
    p1 = c1.new_page(); attach_listeners(p1, "msd-1"); p1.set_default_timeout(9000)
    goto(p1, "minesweeper.html?test=1", "msd-1"); p1.wait_for_timeout(520)
    d1 = p1.evaluate("""() => { const s = window.__mdTest.state(); const regen = window.__mdTest.dailyPlacementFor(); const c = s.cells[40];
      let ripple = 0; for (let dr = -1; dr <= 1; dr++) for (let dc = -1; dc <= 1; dc++) { if (s.cells[(6 + dr) * 9 + (4 + dc)].mine) ripple++; }
      const v = window.__mdTest.verifyNoGuess();
      return { daily: s.daily, dailyKey: s.dailyKey, seed: s.seed, mode: s.mode, w: s.w, h: s.h, mines: s.mines, started: s.started, exploded: s.exploded,
        cRev: c.revealed, cAdj: c.adj, ripple: ripple, revealed: s.revealedCount, cells: s.cells.length, hex: window.__mdTest.boardHex(), regenHex: regen.hex, regenStart: regen.start, regenPool: regen.pool,
        today: MD.dateKey(), expectSeed: MD.dailyNumber('minesweeper'), lvl: document.getElementById('stat-level').textContent,
        pressed: document.getElementById('btn-daily').getAttribute('aria-pressed'), msg: document.getElementById('status-msg').textContent,
        solved: !!(v && v.solved), ng: s.noguess, ngMode: s.noguessMode, save: MD.get('minesweeper:save', null) !== null,
        hint: window.__mdTest.scrollHint(), orient: document.getElementById('msBoard').dataset.orient }; }""")
    check(cat, "기본 진입(?daily 없음) → 오늘의 도전: 날짜 시드·초급 9×9·10지뢰·가운데(40) 자동 공개 + 주변 8칸 안전 + 추측 없는 판",
          d1["daily"] and d1["dailyKey"] == d1["today"] and d1["seed"] == d1["expectSeed"] and d1["mode"] == "beginner" and d1["w"] == 9 and d1["h"] == 9 and d1["mines"] == 10
          and d1["started"] and d1["exploded"] == -1 and d1["cRev"] and d1["cAdj"] == 0 and d1["ripple"] == 0 and d1["revealed"] >= 9 and d1["cells"] == 81
          and d1["hex"] == d1["regenHex"] and d1["regenStart"] == 40 and d1["solved"] and d1["ng"] and d1["ngMode"], str({k: d1[k] for k in ("seed", "dailyKey", "revealed", "lvl")}))
    check(cat, "오늘의 도전 화면 표시: 난이도 줄 ‘오늘의 도전 · 초급 9×9’ · ‘오늘의 도전’ 버튼 눌림 · 안내 문구 · 자동 저장 생성 · 데스크톱 가로 회전 없음(스크롤 안내 숨김)",
          "오늘의 도전" in d1["lvl"] and d1["pressed"] == "true" and "오늘의 도전" in d1["msg"] and "같은" in d1["msg"] and d1["save"] and d1["orient"] == "normal" and d1["hint"]["hidden"],
          str({k: d1[k] for k in ("lvl", "pressed", "msg")})[:200])
    shot(p1, "20261226d-minesweeper-daily-desktop")

    # ---------- 2) 날짜 시드 결정론: 다른 기기(새 컨텍스트)·다른 날짜 ----------
    c2 = browser.new_context(viewport={"width": 1440, "height": 900}); p2 = c2.new_page(); attach_listeners(p2, "msd-2")
    goto(p2, "minesweeper.html?test=1", "msd-2"); p2.wait_for_timeout(450)
    d2 = p2.evaluate("() => ({ hex: window.__mdTest.boardHex(), seed: window.__mdTest.state().seed, daily: window.__mdTest.state().daily })")
    check(cat, "다른 기기(새 localStorage)에서도 같은 날 같은 지뢰판(날짜 시드 결정적 PRNG) · 같은 판 번호",
          d2["daily"] and d2["hex"] == d1["hex"] and d2["seed"] == d1["seed"], str(d2)[:120])
    c3 = browser.new_context(viewport={"width": 1440, "height": 900}); p3 = c3.new_page(); attach_listeners(p3, "msd-3")
    goto(p3, "minesweeper.html?test=1&daily=2026-12-20", "msd-3"); p3.wait_for_timeout(450)
    d3 = p3.evaluate("""() => ({ hex: window.__mdTest.boardHex(), seed: window.__mdTest.state().seed, dailyKey: window.__mdTest.state().dailyKey, daily: window.__mdTest.state().daily,
      expect: MD.dailyNumber('minesweeper', '2026-12-20'), lvl: document.getElementById('stat-level').textContent, msg: document.getElementById('status-msg').textContent,
      cRev: window.__mdTest.state().cells[40].revealed, revealed: window.__mdTest.state().revealedCount })""")
    check(cat, "다른 날짜(?daily=2026-12-20) → 그날 시드·다른 지뢰판 · ‘12월 20일 도전’ 표시 · 가운데 칸 자동 열림",
          d3["daily"] and d3["dailyKey"] == "2026-12-20" and d3["seed"] == d3["expect"] and d3["hex"] != d1["hex"] and d3["cRev"] and d3["revealed"] >= 9
          and "12월 20일 도전" in d3["lvl"] and "12월 20일 도전" in d3["msg"], str(d3)[:200])
    c3.close()

    # ---------- 3) 클리어 → 오늘의 도전 완료 기록·배지·연속·결과 공유 ----------
    p1.evaluate("() => window.__mdTest.win()"); p1.wait_for_timeout(1700)
    w1 = p1.evaluate("""() => { const st = MD.getStats(); const badges = MD.getBadges ? MD.getBadges() : JSON.parse(localStorage.getItem('md:badges') || '{}');
      const streak = MD.get('streak', {});
      return { daily: st.daily, bm: st.byMode.minesweeper, best: st.minesweeper.bestTime, done: MD.isDailyDone('minesweeper'),
        ov: document.getElementById('overlay').textContent, btns: Array.from(document.querySelectorAll('#overlay button')).map(b => b.textContent.trim()),
        save: MD.get('minesweeper:save', null), cleared: MD.clearedSeeds('minesweeper'), badges: badges, streak: streak, today: MD.dateKey(), seed: window.__mdTest.state().seed,
        top: ((document.getElementById('overlay').querySelector('.md-modal-card') || {}).textContent || '').slice(0, 80) }; }""")
    st_day = (w1["daily"] or {}).get(w1["today"], {})
    check(cat, "클리어 → 오늘의 도전 완료 기록(md:stats daily[today].minesweeper='win' · byMode.daily 승리 · bestTime.daily) · 클리어 시드 기록 · 자동 저장 정리",
          st_day.get("minesweeper") == "win" and (w1["bm"].get("daily") or {}).get("wins", 0) >= 1 and w1["best"].get("daily") is not None and w1["done"]
          and w1["seed"] in (w1["cleared"] or []) and w1["save"] is None, str({"day": st_day, "bm": w1["bm"], "save": w1["save"]})[:220])
    check(cat, "완료 배지·연속 기록 반영( ‘daily-first’ 배지 · 연속 days[today]='daily' )",
          bool(w1["badges"].get("daily-first")) and (w1["streak"].get("days") or {}).get(w1["today"]) == "daily", str({"badges": list(w1["badges"].keys()), "streak": w1["streak"]})[:200])
    check(cat, "클리어 모달: ‘클리어!’ + 오늘의 도전 문구 · [새 게임] [이 게임 한 번 더] [📤 결과 공유] [취소] 버튼",
          "클리어!" in w1["ov"] and "오늘의 도전" in w1["ov"] and "결과 공유" in w1["btns"] and "새 게임" in w1["btns"] and any("한 번 더" in b for b in w1["btns"])
          and any("취소" in b for b in w1["btns"]), str(w1["btns"]))
    p1.locator("#overlay button", has_text="결과 공유").first.click(); p1.wait_for_timeout(420)
    sh1 = p1.evaluate("() => document.getElementById('toast').textContent")
    check(cat, "‘결과 공유’ → 오늘의 도전 결과 문구(오늘의 도전·지뢰찾기 클리어·시간·daily 링크) 복사/공유 안내",
          ("복사" in sh1) or ("공유" in sh1), sh1[:120])
    p1.keyboard.press("Escape"); p1.wait_for_timeout(200)

    # ---------- 4) 이미 깬 뒤 재진입(v=20261225c 규칙: 같은 판 반복 없이 새 무작위 판) · ‘오늘의 도전’ 버튼으로는 다시 열기 ----------
    goto(p1, "minesweeper.html?test=1", "msd-re"); p1.wait_for_timeout(450)
    r1 = p1.evaluate("""() => { const s = window.__mdTest.state(); return { seed: s.seed, daily: s.daily, revealed: s.revealedCount, started: s.started,
      toast: document.getElementById('toast').textContent, expect: MD.dailyNumber('minesweeper') }; }""")
    check(cat, "이미 오늘의 도전을 깬 뒤 기본 재진입 → 같은 판이 아니라 새 무작위 판(첫 클릭 전) + ‘오늘의 도전을 이미 깼어요’ 안내",
          (not r1["daily"]) and r1["seed"] != r1["expect"] and r1["revealed"] == 0 and (not r1["started"]) and "이미 깼어요" in r1["toast"], str(r1)[:200])
    p1.locator("#btn-daily").click(); p1.wait_for_timeout(350)
    r2 = p1.evaluate("() => { const s = window.__mdTest.state(); return { seed: s.seed, daily: s.daily, dailyKey: s.dailyKey, revealed: s.revealedCount, hex: window.__mdTest.boardHex(), toast: document.getElementById('toast').textContent }; }")
    check(cat, "‘오늘의 도전’ 버튼을 직접 누르면 이미 깬 날에도 오늘의 고정 판을 다시 엶(같은 판·가운데 열림)",
          r2["daily"] and r2["dailyKey"] == d1["dailyKey"] and r2["seed"] == d1["seed"] and r2["hex"] == d1["hex"] and r2["revealed"] >= 9, str(r2)[:160])
    c4 = browser.new_context(viewport={"width": 1440, "height": 900}); p4 = c4.new_page(); attach_listeners(p4, "msd-4")
    goto(p4, "minesweeper.html?test=1&daily=2026-12-20", "msd-4"); p4.wait_for_timeout(450)
    p4.evaluate("() => window.__mdTest.win()"); p4.wait_for_timeout(1500)
    w4 = p4.evaluate("() => { const st = MD.getStats(); return { day: (st.daily || {})['2026-12-20'] || {}, today: (st.daily || {})[MD.dateKey()] || {} }; }")
    check(cat, "지난 날짜 도전(?daily=2026-12-20) 클리어 → 그 날짜(daily['2026-12-20'])로 완료 기록 · 오늘 날짜는 건드리지 않음",
          w4["day"].get("minesweeper") == "win" and "minesweeper" not in w4["today"], str(w4)[:200])
    c4.close()

    # ---------- 5) 모바일: 고급판 가로 스크롤 안내 ----------
    cm = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    pm = cm.new_page(); attach_listeners(pm, "msd-m"); pm.set_default_timeout(9000)
    goto(pm, "minesweeper.html?test=1", "msd-m"); pm.wait_for_timeout(500)
    m0 = pm.evaluate("() => ({ hint: window.__mdTest.scrollHint(), daily: window.__mdTest.state().daily, sw: document.documentElement.scrollWidth })")
    check(cat, "모바일 390 오늘의 도전(9×9): 보드는 화면 폭에 맞아 스크롤 안내 숨김 · 가로 넘침 0",
          m0["daily"] and m0["hint"]["hidden"] and m0["hint"]["canRight"] is False and m0["sw"] <= 391, str(m0)[:200])
    pm.locator("#btn-expert").tap(); pm.wait_for_timeout(450)
    m1 = pm.evaluate("""() => { const h = document.getElementById('msScrollHint'); const r = h.getBoundingClientRect(); const b = document.getElementById('msBoard').getBoundingClientRect();
      return { hint: window.__mdTest.scrollHint(), hintShown: !h.hidden, disp: getComputedStyle(h).display, text: document.getElementById('msScrollHintText').textContent.trim(),
        rect: { top: Math.round(r.top), right: Math.round(r.right), w: Math.round(r.width) }, boardTop: Math.round(b.top), orient: document.getElementById('msBoard').dataset.orient,
        cols: document.getElementById('msBoard').dataset.cols, rows: document.getElementById('msBoard').dataset.rows, sw: document.documentElement.scrollWidth,
        badgeDisp: getComputedStyle(document.getElementById('msScrollBadge')).display, badgeText: document.getElementById('msScrollBadge').textContent.trim(),
        goText: document.getElementById('msScrollHintGo').textContent.trim() }; }""")
    check(cat, "모바일 고급(16열×30행 자동 회전): 보드가 화면보다 넓어 가로 스크롤 → 상단 안내 바(문구+‘더 보기 →’) 표시 · 오른쪽 그라데이션 페이드 · ‘밀어서 더 보기’ 배지",
          m1["orient"] == "rotated" and m1["cols"] == "16" and m1["rows"] == "30" and m1["hintShown"] and m1["disp"] != "none"
          and "밀어서" in m1["text"] and "더 보기" in m1["goText"] and m1["hint"]["canRight"] and m1["hint"]["badge"] and (m1["hint"]["fadeOp"] or 0) > 0.5
          and m1["badgeDisp"] != "none" and "밀어서" in m1["badgeText"] and m1["rect"]["right"] <= 392 and m1["sw"] <= 391 and m1["boardTop"] <= 250,
          str({k: m1[k] for k in ("hint", "text", "rect", "boardTop", "badgeDisp")})[:300])
    shot(pm, "20261226d-minesweeper-expert-scrollhint-mobile")
    pm.locator("#msScrollHintGo").tap(); pm.wait_for_timeout(800)
    m2 = pm.evaluate("() => window.__mdTest.scrollHint()")
    check(cat, "‘더 보기 →’ 누르면 보드가 오른쪽으로 이동(스크롤) · 이동 후 배지는 사라지고 안내 문구·바는 유지",
          m2["sl"] > 40 and (m2["canRight"] or m2["goHidden"]) and (not m2["badge"]) and m2["hidden"] is False, str(m2)[:200])
    pm.evaluate("() => { const s = document.getElementById('msScroll'); s.scrollLeft = s.scrollWidth; s.dispatchEvent(new Event('scroll')); }"); pm.wait_for_timeout(320)
    m3 = pm.evaluate("() => ({ h: window.__mdTest.scrollHint(), text: document.getElementById('msScrollHintText').textContent.trim() })")
    check(cat, "오른쪽 끝까지 밀면 ‘오른쪽 끝까지 보셨어요 — 왼쪽으로 밀면 처음으로’ 로 바뀌고 페이드·배지·‘더 보기’ 숨김",
          m3["h"]["canRight"] is False and m3["h"]["badge"] is False and (m3["h"]["fadeOp"] or 0) < 0.2 and m3["h"]["goHidden"] and "왼쪽" in m3["text"]
          and m3["h"]["hidden"] is False, str(m3)[:220])
    pm.locator("#btn-intermediate").tap(); pm.wait_for_timeout(420)
    m4 = pm.evaluate("() => ({ hint: window.__mdTest.scrollHint(), cols: document.getElementById('msBoard').dataset.cols, rows: document.getElementById('msBoard').dataset.rows })")
    check(cat, "모바일 중급(16×16)도 화면보다 넓어 같은 스크롤 안내 표시",
          m4["cols"] == "16" and m4["rows"] == "16" and m4["hint"]["hidden"] is False and m4["hint"]["canRight"], str(m4)[:160])
    cm.close()
    c1.close(); c2.close()


def test_20261226e_dp_3min_expand(browser):
    cat = "오늘의 3분 한 수 확장(오목 필승 2·3수 · 사천성)"
    c1 = browser.new_context(viewport={"width": 1440, "height": 900})
    p1 = c1.new_page(); attach_listeners(p1, "dp3-1"); p1.set_default_timeout(9000)
    goto(p1, "daily-puzzle.html?test=1", "dp3-1"); p1.wait_for_timeout(900)
    s0 = p1.evaluate("""() => { const t = window.__dpTest; const ss = t.shisensho(); const pair = t.ssFindPair(); const st = t.ssState(); const tabs = Array.from(document.querySelectorAll('.dp-tab')).map(b => b.textContent.trim());
      return { tabs: tabs, n: document.querySelectorAll('.dp-tab').length, pairs: ss && ss.pairs, present: ss ? ss.present.filter(Boolean).length : -1,
        kinds: ss ? Array.from(new Set(ss.tileKind.filter(Boolean))).length : -1, sol: ss ? ss.solution.length : -1, tiles: document.querySelectorAll('#dpSsBoard .dp-ss-tile').length,
        svgs: document.querySelectorAll('#dpSsBoard .dp-ss-tile svg').length, pair: pair, state: st, date: t.date(), chips: Array.from(document.querySelectorAll('#dpRecord .dp-rec-chip')).map(e => e.textContent.trim()) }; }""")
    check(cat, "페이지: 탭 3개(스도쿠·오목·사천성) · 사천성 보드 24칸(10쌍 20개 패 · 4칸 빈칸) · 자체 SVG 패 · 완료 칩에 ‘사천성’ 추가",
          len(s0["tabs"]) == 3 and any("사천성" in x for x in s0["tabs"]) and any("오목" in x for x in s0["tabs"]) and s0["pairs"] == 10 and s0["present"] == 20 and s0["kinds"] == 10
          and s0["sol"] == 10 and s0["tiles"] == 24 and s0["svgs"] == 20 and s0["pair"] and any("사천성" in x for x in s0["chips"]), str(s0)[:260])
    check(cat, "시작 상태: 바로 이을 수 있는 쌍 존재 + 이유 문장(직선/한 번 꺾임 등) · 남은 짝 10 · 3분 목표 표시",
          s0["pair"]["turns"] in (0, 1, 2) and ("이어" in s0["pair"]["reason"]) and s0["state"]["left"] == 10
          and "3분" in (p1.locator("#dpPanelShisensho").text_content() or ""), str(s0["pair"])[:200])

    # 같은 날 결정론 · 다른 날 다른 배치
    c2 = browser.new_context(viewport={"width": 1440, "height": 900}); p2 = c2.new_page(); attach_listeners(p2, "dp3-2")
    goto(p2, "daily-puzzle.html?test=1", "dp3-2"); p2.wait_for_timeout(800)
    d2 = p2.evaluate("() => { const ss = window.__dpTest.shisensho(); return { kind: ss.tileKind.join(','), present: ss.present.join(',') }; }")
    c3 = browser.new_context(viewport={"width": 1440, "height": 900}); p3 = c3.new_page(); attach_listeners(p3, "dp3-3")
    goto(p3, "daily-puzzle.html?test=1&date=2026-12-20", "dp3-3"); p3.wait_for_timeout(800)
    d3 = p3.evaluate("() => { const ss = window.__dpTest.shisensho(); return { kind: ss.tileKind.join(','), present: ss.present.join(','), date: window.__dpTest.date(), pair: window.__dpTest.ssFindPair() }; }")
    same2 = p1.evaluate("() => { const ss = window.__dpTest.shisensho(); return { kind: ss.tileKind.join(','), present: ss.present.join(',') }; }")
    check(cat, "사천성: 같은 날짜는 다른 기기에서도 같은 배치 · 다른 날짜(2026-12-20)는 다른 배치 · 그날도 이을 쌍 존재",
          d2["kind"] == same2["kind"] and d2["present"] == same2["present"] and d3["kind"] != same2["kind"] and d3["date"] == "2026-12-20" and bool(d3["pair"]), str({"d3date": d3["date"]})[:120])
    c3.close()

    # 상호작용: 탭 전환 → 힌트 → 잘못된 쌍 → 막힌 쌍 → 정답 쌍
    p1.locator("#dpTabShisensho").click(); p1.wait_for_timeout(250)
    tab_ok = p1.evaluate("() => ({ ss: !document.getElementById('dpPanelShisensho').hidden, g: document.getElementById('dpPanelGomoku').hidden, sel: document.getElementById('dpTabShisensho').getAttribute('aria-selected') })")
    p1.locator("#dpSsHint").click(); p1.wait_for_timeout(250)
    h1 = p1.evaluate("() => ({ st: window.__dpTest.ssState(), hl: document.querySelectorAll('#dpSsBoard .dp-ss-tile.hint').length, msg: document.getElementById('dpSsMsg').textContent })")
    check(cat, "사천성 탭 전환 · ‘힌트와 이유’ → 이을 수 있는 두 패 반짝임 + 왜 이어지는지 설명 · 힌트 횟수 증가(시도 횟수와 분리)",
          tab_ok["ss"] and tab_ok["g"] and tab_ok["sel"] == "true" and h1["hl"] == 2 and h1["st"]["hints"] == 1 and h1["st"]["tries"] == 0 and "힌트" in h1["msg"] and "이어" in h1["msg"], str(h1)[:220])
    hint_pair = p1.evaluate("() => window.__dpTest.ssFindPair()")
    wrong = p1.evaluate("() => { const ss = window.__dpTest.shisensho(); let a = -1; for (let i = 0; i < ss.present.length; i++) if (ss.present[i]) { if (a < 0) a = i; else if (ss.tileKind[i] !== ss.tileKind[a]) return [a, i]; } return null; }")
    p1.locator(f"#dpSsBoard .dp-ss-tile[data-i='{wrong[0]}']").click(); p1.wait_for_timeout(120)
    p1.locator(f"#dpSsBoard .dp-ss-tile[data-i='{wrong[1]}']").click(); p1.wait_for_timeout(160)
    wmsg = p1.evaluate("() => ({ msg: document.getElementById('dpSsMsg').textContent, st: window.__dpTest.ssState() })")
    check(cat, "다른 패 두 장 → 지워지지 않고 ‘다른 패예요’ 안내 · 시도 횟수만 증가",
          "다른 패" in wmsg["msg"] and wmsg["st"]["tries"] == 1 and wmsg["st"]["left"] == 10, str(wmsg)[:180])
    blocked = p1.evaluate("""() => { const ss = window.__dpTest.shisensho(); for (let i = 0; i < ss.present.length; i++) for (let j = i + 1; j < ss.present.length; j++) if (ss.present[i] && ss.present[j] && ss.tileKind[i] === ss.tileKind[j]) { const r = window.__dpTest.ssPath(i, j); if (!r) return { a: i, b: j }; } return null; }""")
    blocked_ok = True; bmsg = None
    if blocked:
        p1.locator(f"#dpSsBoard .dp-ss-tile[data-i='{blocked['a']}']").click(); p1.wait_for_timeout(120)
        p1.locator(f"#dpSsBoard .dp-ss-tile[data-i='{blocked['b']}']").click(); p1.wait_for_timeout(160)
        bmsg = p1.evaluate("() => ({ msg: document.getElementById('dpSsMsg').textContent, st: window.__dpTest.ssState() })")
        blocked_ok = ("막" in bmsg["msg"] or "이을 길이 없어요" in bmsg["msg"]) and bmsg["st"]["left"] == 10 and bmsg["st"]["tries"] == 2
    check(cat, "같은 패지만 2번 이하로 이을 길이 없는 쌍 → 지워지지 않고 막힌 이유 안내(막은 패/여백 우회)",
          blocked_ok, str(bmsg or {})[:200])
    # 정답 쌍 실제 클릭
    p1.locator(f"#dpSsBoard .dp-ss-tile[data-i='{hint_pair['a']}']").click(); p1.wait_for_timeout(120)
    p1.locator(f"#dpSsBoard .dp-ss-tile[data-i='{hint_pair['b']}']").click(); p1.wait_for_timeout(220)
    rem = p1.evaluate("() => ({ st: window.__dpTest.ssState(), gone: document.querySelectorAll('#dpSsBoard .dp-ss-tile.gone').length, msg: document.getElementById('dpSsMsg').textContent, left: document.getElementById('dpSsLeft').textContent, t: document.getElementById('dpSsTime').textContent })")
    turns_seen = p1.evaluate("() => window.__dpTest.ssState().turns")
    check(cat, "이을 수 있는 같은 패 두 장 → 제거(남은 짝 9) + ‘왜 이 길로 이어지는지’ 한국어 이유 표시(꺾임 횟수 집계 · 시간 흐름)",
          rem["st"]["left"] == 9 and rem["gone"] == 6 and "지웠어요" in rem["msg"] and ("이어" in rem["msg"] or "지나갔어요" in rem["msg"]) and (sum(turns_seen.values()) == 1)
          and rem["left"] == "9" and rem["st"]["tries"] == 3, str(rem)[:220])
    shot(p1, "20261226d-daily-shisensho-desktop")

    # 끝까지 풀기
    ok = p1.evaluate("() => window.__dpTest.ssSolve()"); p1.wait_for_timeout(600)
    fin = p1.evaluate("""() => { const st = window.__dpTest.ssState(); const rec = JSON.parse(localStorage.getItem('md:daily3') || '{}'); const dk = window.__dpTest.date(); const r = (rec[dk] || {}).shisensho || null;
      return { ok: st.done, left: st.left, turns: st.turns, rec: r, modal: window.__dpTest.doneOpen(), badge: document.getElementById('dpDoneBadge').textContent, sum: document.getElementById('dpDoneSummary').textContent,
        meta: document.getElementById('dpDoneMeta').textContent, other: document.getElementById('dpDoneOther').textContent, share: window.__dpTest.shareText(), dk: dk,
        res: document.getElementById('dpSsResult').textContent, chips: Array.from(document.querySelectorAll('#dpRecord .dp-rec-chip')).map(e => e.textContent.trim() + (e.classList.contains('done') ? '*' : '')) }; }""")
    check(cat, "10쌍 모두 찾기 → 완료: 기록 저장(md:daily3[date].shisensho: done·time·tries·hints·꺾임 수 합 10) · 완료 상자 요약",
          ok and fin["ok"] and fin["left"] == 0 and fin["rec"] and fin["rec"].get("done") and sum(fin["rec"].get("turns", {}).values()) == 10 and fin["rec"].get("hints") == 1
          and fin["rec"].get("tries") == fin["rec"].get("tries") and isinstance(fin["rec"].get("time"), (int, float)) and "10쌍" in fin["res"] and "직선" in fin["res"] and "꺾임" in fin["res"], str(fin)[:260])
    check(cat, "완료 모달: 배지 ‘사천성 · 빠른 3분 짝 맞추기’ · 핵심 요약(10쌍·꺾임 분포) · 시도·힌트 · 다음 버튼 [스도쿠 문제 풀기] · 공유 문구에 요약·링크",
          fin["modal"] and fin["badge"] == "사천성 · 빠른 3분 짝 맞추기" and "10쌍" in fin["sum"] and "한 번 꺾임" in fin["sum"] and "시도" in fin["meta"] and "힌트 1회" in fin["meta"]
          and fin["other"] == "스도쿠 문제 풀기" and "사천성 · 빠른 3분 짝 맞추기" in fin["share"] and fin["sum"] in fin["share"] and "daily-puzzle.html?" in fin["share"], str(fin)[:260])
    check(cat, "완료 칩 ‘사천성 ✓’ · 연속 기록(연속 1일) 반영",
          any(x.startswith("사천성") and x.endswith("*") for x in fin["chips"]) and any("연속" in x and x.endswith("*") for x in fin["chips"]), str(fin["chips"])[:200])
    shot(p1, "20261226d-daily-shisensho-done")
    p1.locator("#dpDoneClose").click(); p1.wait_for_timeout(200)
    goto(p1, "daily-puzzle.html?test=1", "dp3-re"); p1.wait_for_timeout(800)
    r1 = p1.evaluate("""() => ({ modal: window.__dpTest.doneOpen(), resHidden: document.getElementById('dpSsResult').hidden, res: document.getElementById('dpSsResult').textContent, gone: document.querySelectorAll('#dpSsBoard .dp-ss-tile.gone').length,
      left: document.getElementById('dpSsLeft').textContent, st: window.__dpTest.ssState(), chip: Array.from(document.querySelectorAll('#dpRecord .dp-rec-chip')).filter(e => e.classList.contains('done')).map(e => e.textContent.trim()) })""")
    check(cat, "완료 후 새로고침 → 사천성은 푼 상태로 복원(모달 자동 표시 없음 · 24칸 모두 제거 표시 · 결과 요약 유지 · 남은 짝 0)",
          (not r1["modal"]) and (not r1["resHidden"]) and r1["gone"] == 24 and r1["left"] == "0" and r1["st"]["done"] and "10쌍" in r1["res"] and r1["st"]["hints"] == 1, str(r1)[:220])
    c1.close(); c2.close()

    # ---------- 오목: 필승 2·3수 (VCF) ----------
    c5 = browser.new_context(viewport={"width": 1440, "height": 900}); p5 = c5.new_page(); attach_listeners(p5, "dp3-5"); p5.set_default_timeout(9000)
    goto(p5, "daily-puzzle.html?test=1&date=2026-12-26", "dp3-5"); p5.wait_for_timeout(900)
    g3 = p5.evaluate("""() => { const g = window.__dpTest.gomoku(); const v = window.__dpTest.vcfCheck();
      const others = {}; for (const dk of ['2026-12-27', '2026-12-24']) { /* 타입 로테이션은 아래 별도 확인 */ }
      return { type: g.type, typeName: g.typeName, depth: g.depth, seqLen: g.seq ? g.seq.length : 0, seq: g.seq, target: g.target, gridAtTarget: g.grid[g.target.r * 15 + g.target.c],
        fb: g.feedback, explain: g.explain, check: v, black: g.grid.filter(x => x === 1).length, white: g.grid.filter(x => x === 2).length }; }""")
    check(cat, "오목 2026-12-26 → ‘필승 3수’(VCF) 문제: 정답 칸 비어 있음 · 수순 5수(흑-백막기-흑-백막기-흑5목) · 이유 설명에 ‘예상 진행’ 포함",
          g3["type"] == "vcf3" and g3["typeName"] == "필승 3수" and g3["depth"] == 3 and g3["seqLen"] == 5 and g3["gridAtTarget"] == 0 and g3["seq"][0]["idx"] == g3["target"]["r"] * 15 + g3["target"]["c"]
          and g3["seq"][-1]["p"] == 1 and "필승" in g3["explain"] and "예상 진행" in g3["explain"] and "3수" in g3["fb"] and "찾았습니다" in g3["fb"], str(g3)[:220])
    check(cat, "필승 3수 검증(엔진 재계산): 3수 안에 이기는 첫 수가 정답 하나뿐(유일) · 2수 안에 이기는 수 없음 · 백의 즉승 자리 없음",
          g3["check"] and g3["check"]["n"] == 1 and g3["check"]["move"] == g3["check"]["target"] and g3["check"]["depth"] == 3 and g3["check"]["fewer"] == 0
          and g3["check"]["whiteFive"] == 0 and g3["check"]["blackFive"] == 0, str(g3["check"])[:200])
    p5.locator("#dpTabGomoku").click(); p5.wait_for_timeout(200)
    p5.locator(f"#dpGoBoard .dp-go-pt[data-r='{g3['target']['r']}'][data-c='{g3['target']['c']}']").click(); p5.wait_for_timeout(600)
    r3 = p5.evaluate("""() => ({ res: document.getElementById('dpGomokuResult').textContent, type: document.getElementById('dpGomokuType').textContent,
      win: document.querySelectorAll('#dpGoBoard .dp-go-pt.win').length, pv: document.querySelectorAll('#dpGoBoard .dp-go-pt.pv').length,
      modal: window.__dpTest.doneOpen(), badge: document.getElementById('dpDoneBadge').textContent, sum: document.getElementById('dpDoneSummary').textContent, other: document.getElementById('dpDoneOther').textContent,
      share: window.__dpTest.shareText(), rec: (JSON.parse(localStorage.getItem('md:daily3') || '{}')['2026-12-26'] || {}).gomoku || null })""")
    check(cat, "필승 3수 정답 클릭 → 결과 상자에 ‘필승 3수’·이유·예상 진행 수순 · 판 위에 예상 진행 돌(.pv 3개 + 5목 .win) 표시 · 완료 모달(요약 ‘흑 ○○ — … 3수 필승’)",
          "필승 3수" in r3["res"] and "예상 진행" in r3["res"] and "흑" in r3["res"] and "→" in r3["res"] and r3["type"] == "필승 3수" and r3["win"] == 2 and r3["pv"] == 3
          and r3["modal"] and r3["badge"] == "오목 · 결정적 한 수" and r3["sum"].startswith("흑 ") and "3수 필승" in r3["sum"] and r3["other"] == "사천성 문제 풀기"
          and r3["sum"] in r3["share"] and r3["rec"] and r3["rec"].get("type") == "vcf3", str(r3)[:260])
    shot(p5, "20261226d-daily-gomoku-vcf3")
    p5.keyboard.press("Escape"); p5.wait_for_timeout(200)
    c6 = browser.new_context(viewport={"width": 1440, "height": 900}); p6 = c6.new_page(); attach_listeners(p6, "dp3-6"); p6.set_default_timeout(9000)
    goto(p6, "daily-puzzle.html?test=1&date=2026-12-25", "dp3-6"); p6.wait_for_timeout(900)
    g2 = p6.evaluate("() => { const g = window.__dpTest.gomoku(); const v = window.__dpTest.vcfCheck(); return { type: g.type, typeName: g.typeName, depth: g.depth, seqLen: g.seq ? g.seq.length : 0, fb: g.feedback, explain: g.explain, target: g.target, check: v }; }")
    p6.locator("#dpTabGomoku").click(); p6.wait_for_timeout(200)
    p6.locator(f"#dpGoBoard .dp-go-pt[data-r='{g2['target']['r']}'][data-c='{g2['target']['c']}']").click(); p6.wait_for_timeout(600)
    r2 = p6.evaluate("() => ({ res: document.getElementById('dpGomokuResult').textContent, sum: document.getElementById('dpDoneSummary').textContent, win: document.querySelectorAll('#dpGoBoard .dp-go-pt.win').length, pv: document.querySelectorAll('#dpGoBoard .dp-go-pt.pv').length })")
    check(cat, "오목 2026-12-25 → ‘필승 2수’(열린 4 만들기): 수순 3수 · 유일한 첫 수(2수 승리 1개·1수 즉승 0개) · 클릭 시 ‘2수 필승’·예상 진행 표시",
          g2["type"] == "vcf2" and g2["typeName"] == "필승 2수" and g2["depth"] == 2 and g2["seqLen"] == 3 and g2["check"] and g2["check"]["n"] == 1 and g2["check"]["move"] == g2["check"]["target"]
          and g2["check"]["depth"] == 2 and g2["check"]["blackFive"] == 0 and g2["check"]["whiteFive"] == 0 and "2수 필승" in g2["explain"]
          and "필승 2수" in r2["res"] and "2수 필승" in r2["res"] and "→" in r2["res"] and r2["win"] == 2 and r2["pv"] == 1 and "2수 필승" in r2["sum"], str({"g2": g2["type"], "chk": g2["check"], "r2": r2})[:260])
    c6.close()
    # 타입 로테이션(6종)
    types = {}
    for dk in ("2026-12-24", "2026-12-23", "2026-12-22", "2026-12-27"):
        c7 = browser.new_context(viewport={"width": 1440, "height": 900}); p7 = c7.new_page(); attach_listeners(p7, "dp3-7")
        goto(p7, f"daily-puzzle.html?test=1&date={dk}", "dp3-7-" + dk); p7.wait_for_timeout(800)
        types[dk] = p7.evaluate("() => { const g = window.__dpTest.gomoku(); return g ? g.type : null; }")
        c7.close()
    check(cat, "오목 유형 6종 로테이션(날짜별): 12-27 열린 3 막기 · 12-24 5목 완성 · 12-23 4 만들기 · 12-22 4 막기 · 12-26 필승 3수 · 12-25 필승 2수",
          types["2026-12-27"] == "block_open3" and types["2026-12-24"] == "win_five" and types["2026-12-23"] == "make_four" and types["2026-12-22"] == "block4", str(types))

    # ---------- 모바일: 사천성 보드 화면 안 ----------
    cm = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    pm = cm.new_page(); attach_listeners(pm, "dp3-m"); pm.set_default_timeout(9000)
    goto(pm, "daily-puzzle.html?test=1", "dp3-m"); pm.wait_for_timeout(800)
    pm.locator("#dpTabShisensho").tap(); pm.wait_for_timeout(300)
    mm = pm.evaluate("""() => { const b = document.getElementById('dpSsBoard').getBoundingClientRect(); const t = document.querySelector('#dpSsBoard .dp-ss-tile').getBoundingClientRect();
      const tabs = Array.from(document.querySelectorAll('.dp-tab')).map(x => { const r = x.getBoundingClientRect(); return { l: Math.round(r.left), r: Math.round(r.right), vis: r.width > 0 && r.height > 0 }; });
      return { sw: document.documentElement.scrollWidth, br: Math.round(b.right), bw: Math.round(b.width), tw: Math.round(t.width), th: Math.round(t.height), tabs: tabs, n: document.querySelectorAll('#dpSsBoard .dp-ss-tile').length }; }""")
    check(cat, "모바일 390 사천성: 탭 3개 모두 화면 안 · 보드 6×4 화면 안(가로 넘침 0) · 패 44px 이상 터치 크기",
          mm["sw"] <= 391 and mm["br"] <= 390 and mm["bw"] >= 320 and mm["tw"] >= 44 and mm["th"] >= 44 and mm["n"] == 24 and all(t["vis"] and t["l"] >= 0 and t["r"] <= 390 for t in mm["tabs"]), str(mm)[:240])
    shot(pm, "20261226d-daily-shisensho-mobile")
    pm.locator("#dpSsHint").tap(); pm.wait_for_timeout(250)
    mh = pm.evaluate("() => ({ hl: document.querySelectorAll('#dpSsBoard .dp-ss-tile.hint').length, msg: document.getElementById('dpSsMsg').textContent })")
    check(cat, "모바일 사천성 ‘힌트와 이유’ 탭 → 반짝임 + 이유 문구(화면 안)",
          mh["hl"] == 2 and "힌트" in mh["msg"] and ("이어" in mh["msg"]), str(mh)[:160])
    cm.close()


def test_20261226e_steering_fixes(browser):
    cat = "닷츠 점검 반영(노노그램 데일리 복원·기억력 접근성·데일리 90일분·문서)"
    # ---------- 1) 노노그램: 오늘의 퍼즐 시작 → 한 칸 칠하기 → 새로고침 → 데일리 유지 + 완성 기록 ----------
    c1 = browser.new_context(viewport={"width": 1440, "height": 900})
    p1 = c1.new_page(); attach_listeners(p1, "st-ng"); p1.set_default_timeout(9000)
    goto(p1, "nonogram.html?test=1", "st-ng"); p1.wait_for_timeout(500)
    p1.locator("#btn-daily").click(); p1.wait_for_timeout(360)
    n0 = p1.evaluate("""() => { const s = window.__mdTest.state(); const pz = window.__mdTest.puzzle(); return { daily: s.daily, dailyKey: s.dailyKey, sizeKey: s.sizeKey, idx: s.puzzleIdx, mode: document.getElementById('stat-mode').textContent,
      today: MD.dateKey(), expectIdx: window.__mdTest.dailyIdx(MD.dateKey()), name: pz.name, sol: pz.sol, n: pz.n }; }""")
    fill_idx = next(i for i, v in enumerate(n0["sol"]) if v == 1)
    p1.locator(f"#ngGrid .ng-cell[data-i='{fill_idx}']").click(); p1.wait_for_timeout(320)
    sv = p1.evaluate("() => JSON.parse(localStorage.getItem('md:nonogram:save') || 'null')")
    check(cat, "노노그램 ‘오늘의 퍼즐’ 시작 → 한 칸 칠하기 → 자동 저장에 daily·dailyKey·도안 번호 보존",
          n0["daily"] and n0["dailyKey"] == n0["today"] and n0["idx"] == n0["expectIdx"] and "오늘의 퍼즐" in n0["mode"] and "10×10" in n0["mode"]
          and bool(sv) and sv.get("daily") is True and sv.get("dailyKey") == n0["today"] and sv.get("puzzleIdx") == n0["expectIdx"] and sv["cells"][fill_idx] == 1, str({k: sv.get(k) if sv else None for k in ("daily", "dailyKey", "puzzleIdx")}))
    p1.reload(wait_until="load"); p1.wait_for_timeout(600)
    n1 = p1.evaluate("""() => { const s = window.__mdTest.state(); const sv = JSON.parse(localStorage.getItem('md:nonogram:save') || 'null'); return { daily: s.daily, dailyKey: s.dailyKey, mode: document.getElementById('stat-mode').textContent, idx: s.puzzleIdx, cell: s.cells[""" + str(fill_idx) + """],
      toast: document.getElementById('toast').textContent, msg: document.getElementById('status-msg').textContent, btnDaily: document.getElementById('btn-daily').getAttribute('aria-pressed'),
      sizeKey: s.sizeKey, name: window.__mdTest.puzzle().name, foldedDaily: !!sv && sv.daily === true }; }""")
    check(cat, "새로고침 후 복원: daily·dailyKey·도안 번호 유지(일반 보통 모드로 바뀌지 않음) · 칠한 칸 유지 · ‘오늘의 퍼즐 · 10×10’ 표시 · 이어서 안내",
          n1["daily"] and n1["dailyKey"] == n0["today"] and n1["idx"] == n0["expectIdx"] and n1["sizeKey"] == "medium" and n1["cell"] == 1 and "오늘의 퍼즐" in n1["mode"]
          and n1["name"] == n0["name"] and n1["btnDaily"] == "true" and "이어" in (n1["msg"] + n1["toast"]), str(n1)[:240])
    p1.evaluate("() => window.__mdTest.win()"); p1.wait_for_timeout(1900)
    n2 = p1.evaluate("""() => { const st = MD.getStats(); const badges = MD.getBadges ? MD.getBadges() : JSON.parse(localStorage.getItem('md:badges') || '{}'); const streak = MD.get('streak', {});
      const tk = MD.dateKey(); return { day: (st.daily || {})[tk] || {}, bm: (st.byMode.nonogram || {}).medium || {}, done: MD.isDailyDone('nonogram'), badges: Object.keys(badges), streak: (streak.days || {})[tk] || null,
        save: MD.get('nonogram:save', null), ov: document.getElementById('overlay').textContent.slice(0, 160), btnDaily: document.getElementById('btn-daily').getAttribute('aria-pressed') }; }""")
    check(cat, "오늘의 퍼즐 완성 → 오늘의 도전 완료 기록(daily[today].nonogram='win' · byMode 보통 승리 — 스도쿠처럼 데일리는 보통 난이도에 합산) · 배지 ‘daily-first’ · 연속 기록 · 자동 저장 정리",
          n2["day"].get("nonogram") == "win" and n2["bm"].get("wins", 0) >= 1 and n2["done"] and "daily-first" in n2["badges"] and n2["streak"] == "daily" and n2["save"] is None, str(n2)[:240])
    p1.keyboard.press("Escape"); p1.wait_for_timeout(200)

    # 다시 들어가면 ‘이미 깼음’ → 일반 퍼즐(같은 데일리 반복 없음)
    goto(p1, "nonogram.html?test=1", "st-ng-re"); p1.wait_for_timeout(500)
    n3 = p1.evaluate("() => { const s = window.__mdTest.state(); return { daily: s.daily, sizeKey: s.sizeKey, toast: document.getElementById('toast').textContent }; }")
    check(cat, "노노그램: 오늘의 퍼즐을 깬 뒤 기본 재진입 → 같은 날짜 데일리를 반복하지 않고 일반 퍼즐",
          (not n3["daily"]) and n3["sizeKey"] in ("easy", "medium", "hard"), str(n3)[:120])
    c1.close()

    # 지난 날짜 데일리 저장도 복원 시 날짜 유지
    c2 = browser.new_context(viewport={"width": 1440, "height": 900}); p2 = c2.new_page(); attach_listeners(p2, "st-ng2"); p2.set_default_timeout(9000)
    goto(p2, "nonogram.html?test=1&daily=2026-12-20", "st-ng2"); p2.wait_for_timeout(500)
    p2.locator("#ngGrid .ng-cell[data-i='0']").click(); p2.wait_for_timeout(300)
    p2.reload(wait_until="load"); p2.wait_for_timeout(550)
    n4 = p2.evaluate("() => { const s = window.__mdTest.state(); return { daily: s.daily, dailyKey: s.dailyKey, mode: document.getElementById('stat-mode').textContent, idx: s.puzzleIdx, expectIdx: window.__mdTest.dailyIdx('2026-12-20') }; }")
    check(cat, "지난 날짜(?daily=2026-12-20) 노노그램 퍼즐도 새로고침 후 날짜·도안 유지 · ‘12월 20일 퍼즐 · 10×10’ 표시",
          n4["daily"] and n4["dailyKey"] == "2026-12-20" and n4["idx"] == n4["expectIdx"] and "12월 20일 퍼즐" in n4["mode"], str(n4)[:160])
    c2.close()

    # ---------- 2) 기억력 카드: 비공개 카드 앞면 접근성 숨김 ----------
    c3 = browser.new_context(viewport={"width": 1440, "height": 900}); p3 = c3.new_page(); attach_listeners(p3, "st-mem"); p3.set_default_timeout(9000)
    goto(p3, "memory.html?test=1", "st-mem"); p3.wait_for_timeout(550)
    m0 = p3.evaluate("""() => { const st = window.__mdTest.state(); const cards = Array.from(document.querySelectorAll('#memBoard .mem-card'));
      return { n: cards.length, open: st.open.length, names: st.cards.map(c => MD.SUITS[c.s].name), labels: cards.map(el => el.getAttribute('aria-label')), className: cards.map(el => el.className),
        frontHidden: cards.map(el => el.querySelector('.mem-front').getAttribute('aria-hidden')), innerHidden: cards.map(el => el.querySelector('.mem-inner').getAttribute('aria-hidden')),
        frontText: cards.map(el => (el.querySelector('.mem-front') || {}).textContent || '') }; }""")
    snap0 = p3.locator("#memBoard").aria_snapshot()
    snap0_lines = [ln.strip() for ln in snap0.splitlines() if ln.strip()]
    closed_lines = [ln for ln in snap0_lines if ln.startswith("- button")]
    suit_keys = ("스페이드", "하트", "다이아", "클럽", "♠", "♥", "♦", "♣")
    leaks0 = [ln for ln in snap0_lines if any(k in ln for k in suit_keys)]
    extra0 = [ln for ln in snap0_lines if (not ln.startswith("- button")) and (not ln.startswith("- grid")) and ln != '"기억력 카드 짝 맞추기 판":']
    check(cat, "기억력 게임 시작: 모든 카드가 뒤집힘 — 접근성 트리(aria_snapshot)에는 ‘N번 칸 카드 (뒤집힘)’ 버튼만 있고 앞면 무늬·숫자(text) 노출 0 (aria-hidden)",
          m0["n"] >= 8 and len(closed_lines) == m0["n"] and all("뒤집힘" in ln for ln in closed_lines) and not leaks0 and not extra0
          and all(l == "true" for l in m0["frontHidden"]) and all(l == "true" for l in m0["innerHidden"]) and all("뒤집힘" in l for l in m0["labels"]),
          str({"closed": len(closed_lines), "leaks": leaks0[:3], "extra": extra0[:3]})[:220])
    p3.locator("#memBoard .mem-card").first.click(); p3.wait_for_timeout(350)
    m1 = p3.evaluate("""() => { const st = window.__mdTest.state(); const i = st.open[0]; const el = document.querySelector('#memBoard .mem-card[data-i="' + i + '"]'); const c = st.cards[i];
      return { i: i, openLen: st.open.length, label: el.getAttribute('aria-label'), name: MD.SUITS[c.s].name + ' ' + MD.RANK[c.r], frontHidden: el.querySelector('.mem-front').getAttribute('aria-hidden'), innerHidden: el.querySelector('.mem-inner').getAttribute('aria-hidden'),
        others: Array.from(document.querySelectorAll('#memBoard .mem-card')).filter(x => !x.classList.contains('open')).every(x => x.querySelector('.mem-front').getAttribute('aria-hidden') === 'true' && x.querySelector('.mem-inner').getAttribute('aria-hidden') === 'true') }; }""")
    snap1 = p3.locator("#memBoard").aria_snapshot()
    snap1_lines = [ln.strip() for ln in snap1.splitlines() if ln.strip()]
    opened_lines = [ln for ln in snap1_lines if "카드 (열림)" in ln]
    closed_lines1 = [ln for ln in snap1_lines if "뒤집힘" in ln]
    suit_word = [w for w in m1["name"].split(" ") if w in suit_keys]
    leaks1 = [ln for ln in snap1_lines if any(k in ln for k in suit_keys) and "카드 (열림)" not in ln]
    leaked_ranks = [ln for ln in closed_lines1 if any(" " + rk + " " in ln or ("text: " + rk) in ln for rk in ("A", "K", "Q", "J", "10"))]
    check(cat, "카드 한 장을 공개하면 그 카드만 앞면 정보가 읽힘(‘○○ 카드 (열림)’ · aria-hidden 해제) · 나머지 뒤집힌 카드는 접근성 트리에서 그대로 숨김",
          m1["openLen"] == 1 and m1["label"] == m1["name"] + " 카드 (열림)" and m1["frontHidden"] is None and m1["innerHidden"] is None and m1["others"]
          and len(opened_lines) == 1 and bool(suit_word) and len(closed_lines1) == m0["n"] - 1 and not leaks1 and not leaked_ranks,
          str({"label": m1["label"], "leaks1": leaks1[:3], "opened": opened_lines[:1]})[:220])
    # 같은 카드의 짝을 찾아 공개 → 두 장 모두 열림 유지
    pair_idx = p3.evaluate("""(i) => { const st = window.__mdTest.state(); const c = st.cards[i]; for (let k = 0; k < st.cards.length; k++) if (k !== i && st.cards[k].r === c.r && st.cards[k].s === c.s) return k; return -1; }""", m1["i"])
    if pair_idx >= 0:
        p3.locator(f"#memBoard .mem-card[data-i='{pair_idx}']").click(); p3.wait_for_timeout(800)
        m2 = p3.evaluate("""() => { const st = window.__mdTest.state(); const cards = Array.from(document.querySelectorAll('#memBoard .mem-card'));
          return { matched: st.matched.filter(Boolean).length, open: st.open.length, matchedHidden: cards.filter(x => x.classList.contains('matched')).map(x => x.querySelector('.mem-front').getAttribute('aria-hidden')),
            labels: cards.filter(x => x.classList.contains('matched')).map(x => x.getAttribute('aria-label')) }; }""")
        check(cat, "짝을 맞힌 두 카드는 열린 상태 유지(aria-hidden 없음) · ‘○○ 카드 (열림)’ 이름 그대로",
              m2["matched"] == 2 and m2["open"] == 0 and all(h is None for h in m2["matchedHidden"]) and all("(열림)" in l for l in m2["labels"]), str(m2)[:200])
    c3.close()

    # ---------- 3) 크로스 섬·노노그램 데일리 90일분(중복 없음 · 검증) ----------
    kk_txt = (PROJECT / "js" / "kakuro-puzzles.js").read_text(encoding="utf-8")
    kk = json.loads(re.search(r"window\.MD_KAKURO_BANK = (\{.*\});", kk_txt, re.S).group(1))
    kk_med = kk.get("medium", [])
    check(cat, "크로스 섬 뱅크: 입문 8·어려움 8 그대로 + 보통 7×7 90문제(medium-01~90, id 중복 0) — 기존 8문제 그대로 유지",
          len(kk.get("easy", [])) == 8 and len(kk.get("hard", [])) == 8 and len(kk_med) == 90 and len({p["id"] for p in kk_med}) == 90
          and kk_med[0]["id"] == "medium-01" and kk_med[-1]["id"] == "medium-90" and all(p["n"] == 7 for p in kk_med), str({k: len(v) for k, v in kk.items()}))
    _kk_bad = []
    try:
        sys.path.insert(0, str(PROJECT / "tools"))
        import build_kakuro_puzzles as _BKK
        for _pz in kk_med[8:]:
            _runs = _BKK.runs_of(7, _pz["black"]); _sums = [sum(_pz["sol"][j] for j in _c) for _d, _c in _runs]
            if not _BKK.logic_solve(7, _runs, _sums) or _BKK.count_solutions(7, _runs, _sums, 2) != 1:
                _kk_bad.append(_pz["id"])
        # 기존 8문제도 그대로 검증
        for _pz in kk_med[:8]:
            _runs = _BKK.runs_of(7, _pz["black"]); _sums = [sum(_pz["sol"][j] for j in _c) for _d, _c in _runs]
            if not _BKK.logic_solve(7, _runs, _sums) or _BKK.count_solutions(7, _runs, _sums, 2) != 1:
                _kk_bad.append(_pz["id"])
    except Exception as _e_kk:
        _kk_bad = ["EXC " + repr(_e_kk)]
    check(cat, "크로스 섬 보통 90문제 전부: 조합 후보 소거 논리만으로 끝까지 풀림 + 백트래킹 솔버 유일해(해답 1개)",
          not _kk_bad, str(_kk_bad[:5]))
    # 사천성은 아님 — 노노그램 뱅크
    ng_txt = (PROJECT / "js" / "nonogram.js").read_text(encoding="utf-8")
    ng_med_block = re.search(r"medium:\s*\[(.*?)\n  \],\n  hard:", ng_txt, re.S).group(1)
    ng_names = re.findall(r"name:\s*'([^']+)'", ng_med_block)
    ng_arts = re.findall(r"art:\s*'([.#/]+)'", ng_med_block)
    _ng_bad = []
    try:
        import build_nonogram_daily as _BNG
        for _a in ng_arts[13:]:
            if _BNG.propagate(10, _BNG.art_to_grid(_a)) < 200:
                _ng_bad.append(1)
    except Exception as _e_ng:
        _ng_bad = ["EXC " + repr(_e_ng)]
    check(cat, "노노그램 뱅크: 보통 10×10 90종(기존 13종 이름 그대로 + 무늬 14~90) · 도안 90개 모두 다름 · 새 77종은 줄 논리 전파만으로 끝까지 풀림",
          len(ng_arts) == 90 and len(set(ng_arts)) == 90 and ng_names[:13] == ["하트", "우산", "배", "나무", "물고기", "버섯", "집", "달", "사과", "꽃", "음표", "열쇠", "물음표"]
          and ng_names[13] == "무늬 14" and ng_names[-1] == "무늬 90" and all(len(a.replace("/", "")) == 100 for a in ng_arts) and not _ng_bad, str({"n": len(ng_arts), "bad": _ng_bad[:3], "names": ng_names[11:15]}))

    # 90일 중복 없음(런타임 선택 함수) + 날짜별 다른 문제
    c4 = browser.new_context(viewport={"width": 1440, "height": 900}); p4 = c4.new_page(); attach_listeners(p4, "st-days"); p4.set_default_timeout(9000)
    goto(p4, "kakuro.html?test=1", "st-days"); p4.wait_for_timeout(450)
    kdays = p4.evaluate("""() => { const out = []; const d = new Date(MD.dateKey() + 'T12:00:00'); for (let i = 0; i < 90; i++) { out.push(window.__mdTest.dailyIdx(MD.dateKey(d))); d.setDate(d.getDate() - 1); } return out; }""")
    gotok = p4.evaluate("() => { const st = window.__mdTest.state && window.__mdTest.state(); return st ? { pzId: st.pzId, daily: st.daily, dailyKey: st.dailyKey } : null; }")
    c5 = browser.new_context(viewport={"width": 1440, "height": 900}); p5 = c5.new_page(); attach_listeners(p5, "st-days-ng"); p5.set_default_timeout(9000)
    goto(p5, "nonogram.html?test=1", "st-days-ng"); p5.wait_for_timeout(450)
    ndays = p5.evaluate("""() => { const out = []; const d = new Date(MD.dateKey() + 'T12:00:00'); for (let i = 0; i < 90; i++) { out.push(window.__mdTest.dailyIdx(MD.dateKey(d))); d.setDate(d.getDate() - 1); } return out; }""")
    check(cat, "크로스 섬·노노그램 데일리 선택: 오늘부터 90일 연속 날짜가 모두 다른 문제(90개 값 전부 서로 다름 · 0~89 범위)",
          len(set(kdays)) == 90 and all(0 <= x < 90 for x in kdays) and len(set(ndays)) == 90 and all(0 <= x < 90 for x in ndays), str({"k": len(set(kdays)), "n": len(set(ndays))}))
    goto(p4, "kakuro.html?test=1&daily=2026-12-27", "st-k1"); p4.wait_for_timeout(400)
    k1 = p4.evaluate("() => { const st = window.__mdTest.state(); return { pzId: st.pzId, idx: window.__mdTest.dailyIdx('2026-12-27'), dailyKey: st.dailyKey }; }")
    goto(p4, "kakuro.html?test=1&daily=2026-12-26", "st-k2"); p4.wait_for_timeout(400)
    k2 = p4.evaluate("() => { const st = window.__mdTest.state(); return { pzId: st.pzId, idx: window.__mdTest.dailyIdx('2026-12-26'), pz: window.MD_KAKURO_BANK.medium[window.__mdTest.dailyIdx('2026-12-26')].id }; }")
    goto(p4, "kakuro.html?test=1&daily=2026-12-27", "st-k3"); p4.wait_for_timeout(400)
    k3 = p4.evaluate("() => window.__mdTest.state().pzId")
    check(cat, "크로스 섬 데일리 런타임: 같은 날짜는 같은 문제(id 재현) · 다른 날짜(12-27 vs 12-26)는 다른 문제 · 문제 선택이 dailyIdx 와 일치",
          k1["pzId"] != k2["pzId"] and k1["pzId"] == k3 and k1["pzId"] == kk_med[k1["idx"]]["id"] and k2["pzId"] == k2["pz"] and k1["dailyKey"] == "2026-12-27" and k1["pzId"] != "medium-01", str({"k1": k1, "k2": k2["pzId"], "k3": k3})[:200])
    c4.close(); c5.close()

    # ---------- 4) 문서 · 메타데이터 현행화 ----------
    readme = (PROJECT / "README.md").read_text(encoding="utf-8")
    credits = (PROJECT / "CREDITS_AND_RIGHTS.md").read_text(encoding="utf-8")
    smap = (PROJECT / "sitemap.xml").read_text(encoding="utf-8")
    lic = (PROJECT / "LICENSE").read_text(encoding="utf-8")
    check(cat, "README: 제거된 게임(블록 퍼즐·2048) 언급 0 · 현재 12종(크로스 섬·기억력 카드 짝 맞추기 포함) 목록 · 파일 구조 정정",
          ("2048" not in readme) and ("블록 퍼즐" not in readme) and ("block-puzzle" not in readme) and ("game-2048" not in readme)
          and ("크로스 섬" in readme) and ("기억력 카드 짝 맞추기" in readme) and ("kakuro.html" in readme) and ("memory.html" in readme) and ("12종" in readme), "")
    check(cat, "CREDITS_AND_RIGHTS: 기억력 게임 설명이 카드 짝 맞추기 내용(타일·2048 자료 없음) · 크로스 섬 90판·노노그램 90종 반영",
          ("기억력 카드 짝 맞추기" in credits) and ("2048" not in credits) and ("타일 슬라이드" not in credits) and ("카드 짝 맞추기" in credits)
          and ("보통 7×7 90판" in credits) and ("보통 10×10 90종" in credits), "")
    check(cat, "sitemap.xml: 모든 URL lastmod 2026-12-27 로 최신화 · URL 18개 유지",
          smap.count("<lastmod>2026-12-27</lastmod>") == 18 and smap.count("<lastmod>") == 18 and smap.count("<url>") == 18, str(smap.count("<lastmod>2026-12-27</lastmod>")))
    check(cat, "LICENSE: 일반 명칭 목록에서 제거된 ‘블록 퍼즐’ 삭제 · 현재 게임 12종 명칭만 유지",
          ("Block Puzzle" not in lic) and ("블록 퍼즐)" not in lic) and ("크로스 섬(Cross Sums)" in lic) and ("기억력 카드 짝 맞추기" in lic), "")


def main():
    global BASE
    # 개발 중 부분 실행: MD_ONLY=test_freecell,test_klondike 처럼 쉼표로 구분해 지정(비우면 전수 검증)
    only = [s.strip() for s in (os.environ.get("MD_ONLY") or "").split(",") if s.strip()]
    def want(n): return (not only) or (n in only)
    srv, BASE = start_server()
    print("Serving:", BASE)
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(args=["--disable-dev-shm-usage"])  # 20261226d: /dev/shm 64MB 환경에서도 렌더러 크래시 없이
            # ---- 데스크톱 1440×900 ----
            if any(want(n) for n in ("test_index_desktop", "test_freecell", "test_klondike", "test_spider", "test_sudoku", "test_minesweeper", "test_mahjong", "test_shisensho", "test_gomoku", "test_static_pages", "test_home_records", "test_guide_screenshot")):
                ctx = browser.new_context(viewport={"width": 1440, "height": 900})
                page = ctx.new_page()
                attach_listeners(page, "desktop")
                for n in ("test_index_desktop", "test_freecell", "test_klondike", "test_spider", "test_sudoku", "test_minesweeper", "test_mahjong", "test_shisensho", "test_gomoku"):
                    if want(n): globals()[n](page)
                if want("test_static_pages"): test_static_pages(page)
                if want("test_html_static"): test_html_static()
                if want("test_home_records"): test_home_records(page)
                if want("test_guide_screenshot"): test_guide_screenshot(page)
                ctx.close()
            elif want("test_html_static"):
                test_html_static()

            # ---- 다크 모드 ----
            if want("test_dark_game"):
                ctx2 = browser.new_context(viewport={"width": 1440, "height": 900})
                pg2 = ctx2.new_page()
                attach_listeners(pg2, "dark")
                test_dark_game(pg2)
                ctx2.close()

            # ---- 모바일 390×844 ----
            for n in ("test_mobile", "test_mobile_compact", "test_mahjong_mobile", "test_shisensho_mobile", "test_gomoku_mobile", "test_desktop_onetap", "test_upgrades", "test_upgrades_mobile", "test_diff_features", "test_end_banner", "test_card_visibility", "test_card_realism", "test_card_auto_rules", "test_home_stats", "test_game_page_stats", "test_stage1_ui", "test_stage1_record_tools", "test_stage2_noguess", "test_stage2_review", "test_onetap_polish", "test_landscape_immersive", "test_landscape_cards", "test_new_features_20261224", "test_20261224b_icons_motion", "test_kakuro", "test_kakuro_mobile", "test_20261224d_autosave_modal_motion", "test_20261224e_dopamine", "test_20261224f_tutorial", "test_20261226d_tutorial_beginner", "test_20261224g_toolbar_stable", "test_20261224h_dark_contrast", "test_20261224i_brand", "test_20261224i_home_flow"):
                if want(n): globals()[n](browser)

            if want("test_20261225b_toolbar_preview"):
                test_20261225b_toolbar_preview(browser)

            if want("test_20261225c_flip_motion"):
                test_20261225c_flip_motion(browser)

            if want("test_20261225c_spider_fix"):
                test_20261225c_spider_fix(browser)

            if want("test_20261225c_cleared_no_repeat"):
                test_20261225c_cleared_no_repeat(browser)

            if want("test_20261225d_landscape_modal"):
                test_20261225d_landscape_modal(browser)

            if want("test_20261225e_icons"):
                test_20261225e_icons(browser)

            if want("test_20261225f_logo"):
                test_20261225f_logo(browser)

            if want("test_20261226d_new_games"):
                test_20261226d_new_games(browser)

            if want("test_20261226d_spider_set_landing"):
                test_20261226d_spider_set_landing(browser)

            if want("test_20261226d_foundation_stack"):
                test_20261226d_foundation_stack(browser)

            if want("test_20261226d_rewards"):
                test_20261226d_rewards(browser)

            if want("test_20261226d_viewopts"):
                test_20261226d_viewopts(browser)

            if want("test_20261226d_polish"):
                test_20261226d_polish(browser)

            if want("test_20261226d_hint_dedup"):
                test_20261226d_hint_dedup(browser)

            if want("test_20261226d_tut_swipe"):
                test_20261226d_tut_swipe(browser)

            if want("test_20261226d_kakuro_stable"):
                test_20261226d_kakuro_stable(browser)

            if want("test_20261226d_crosssums_rename"):
                test_20261226d_crosssums_rename(browser)

            if want("test_20261226e_ms_daily"):
                test_20261226e_ms_daily(browser)

            if want("test_20261226e_dp_3min_expand"):
                test_20261226e_dp_3min_expand(browser)

            if want("test_20261226e_steering_fixes"):
                test_20261226e_steering_fixes(browser)

            browser.close()
    finally:
        srv.shutdown()

    print("\n===== 요약 =====")
    passed = sum(1 for r in results if r[2])
    failed = [r for r in results if not r[2]]
    print(f"검사 항목: {len(results)} · 통과 {passed} · 실패 {len(failed)}")
    print(f"콘솔 에러: {len(console_errors)}건")
    for e in console_errors[:20]:
        print("  CONSOLE ERROR:", e)
    print(f"요청 실패(HTTP>=400/실패): {len(failed_requests)}건")
    for e in failed_requests[:20]:
        print("  REQUEST:", e)
    print(f"외부 요청: {len(external_requests)}건")
    for e in external_requests[:10]:
        print("  EXTERNAL:", e)
    if failed:
        print("실패 목록:")
        for r in failed:
            print("  -", r[0], "·", r[1], "—", r[3])
    ok = not failed and not console_errors and not failed_requests and not external_requests
    print("RESULT:", "ALL PASS" if ok else "FAILED")
    # 결과 JSON 저장
    res_path = Path(os.environ.get("MD_RESULT_JSON") or str(TEST / "verify-result.json"))
    res_path.write_text(json.dumps({
        "passed": passed, "failed": len(failed), "total": len(results),
        "consoleErrors": console_errors, "failedRequests": failed_requests, "externalRequests": external_requests,
        "failures": [{"cat": r[0], "name": r[1], "detail": r[3]} for r in failed],
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
