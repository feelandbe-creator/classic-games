#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""MindDeck — 정적 HTML 페이지 생성 스크립트 (공통 레이아웃 + 게임별 본문)

실행: python3 projects/classic-games/tools/build_pages.py
출력: projects/classic-games/*.html
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BRAND = "MindDeck"
SITE = "https://feelandbe-creator.github.io/classic-games/"
VERSION = "20261222d"
MAIL = "j2doc@naver.com"
DESC_SITE = "프리셀·클론다이크·스파이더 카드 게임, 스도쿠, 지뢰찾기, 마작 솔리테어, 사천성, 오목 8종을 설치 없이 브라우저에서 무료로 즐기는 고전 카드·두뇌 게임 사이트입니다."

# ---------------------------------------------------------------------------
# SVG 아이콘 (전부 직접 작성 · 외부 이미지 없음)
# ---------------------------------------------------------------------------
def svg(inner, size=24, stroke=True, extra=""):
    if stroke:
        return (f'<svg viewBox="0 0 24 24" width="{size}" height="{size}" fill="none" stroke="currentColor" '
                f'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"{extra}>{inner}</svg>')
    return f'<svg viewBox="0 0 24 24" width="{size}" height="{size}" fill="currentColor" aria-hidden="true"{extra}>{inner}</svg>'


ICONS = {
    "logo": '<svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="7.5" y="2.8" width="10.5" height="14.5" rx="2"/><path d="M5 7.5v9.7a2 2 0 0 0 2 2h8"/><path d="M12.75 7 14.6 9.3l-1.85 2.3L10.9 9.3Z" fill="currentColor" stroke="none"/></svg>',
    "home": '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 10.5 12 4l8 6.5V20a1 1 0 0 1-1 1h-4.5v-6h-5v6H5a1 1 0 0 1-1-1Z"/></svg>',
    "info": svg('<circle cx="12" cy="12" r="9"/><path d="M12 11v5.2"/><path d="M12 7.6h.01"/>', 18),
    "freecell": svg('<rect x="3" y="3.5" width="5.5" height="7" rx="1.2"/><rect x="15.5" y="3.5" width="5.5" height="7" rx="1.2"/><rect x="3" y="13.5" width="5.5" height="7" rx="1.2"/><rect x="15.5" y="13.5" width="5.5" height="7" rx="1.2"/><path d="M10 7h4M10 17h4"/>', 28),
    "klondike": svg('<rect x="4" y="4.5" width="11" height="15" rx="2"/><path d="M8 4.5V4a2 2 0 0 1 2-2h8a2 2 0 0 1 2 2v11.5a2 2 0 0 1-2 2h-1"/><path d="M9.5 11.2S7.8 9.9 8.6 8.7c.5-.7 1.2-.5 1.6 0 .4-.5 1.1-.7 1.6 0 .8 1.2-.9 2.5-2.3 2.5Z" fill="currentColor" stroke="none"/>', 28),
    "spider": svg('<circle cx="12" cy="12" r="3.4"/><path d="M12 8.6V4.2M8.8 10 5 6.8M15.2 10 19 6.8M8.8 14 5 17.2M15.2 14 19 17.2M9 12H4.2M15 12h4.8M12 15.4v4.4"/>', 28),
    "sudoku": svg('<rect x="3" y="3" width="18" height="18" rx="2.2"/><path d="M9 3v18M15 3v18M3 9h18M3 15h18"/><circle cx="6" cy="6" r="1.1" fill="currentColor" stroke="none"/><circle cx="12" cy="12" r="1.1" fill="currentColor" stroke="none"/><circle cx="18" cy="18" r="1.1" fill="currentColor" stroke="none"/>', 28),
    "minesweeper": svg('<circle cx="12" cy="13" r="5.2"/><path d="M12 4.2V6M5 7l1.5 1.3M19 7l-1.5 1.3M3.5 13H5M19 13h1.5M12 5.5l5.5 5.5M12 5.5 6.5 11"/><circle cx="10.3" cy="11.3" r="1" fill="currentColor" stroke="none"/>', 28),
    "mahjong": svg('<rect x="5.5" y="2.6" width="13" height="18.8" rx="2.6"/><circle cx="12" cy="8" r="1.35" fill="currentColor" stroke="none"/><circle cx="12" cy="12" r="1.35" fill="currentColor" stroke="none"/><circle cx="12" cy="16" r="1.35" fill="currentColor" stroke="none"/>', 28),
    "shisensho": svg('<rect x="2.6" y="2.6" width="7.6" height="7.6" rx="1.6"/><rect x="13.8" y="2.6" width="7.6" height="7.6" rx="1.6"/><rect x="2.6" y="13.8" width="7.6" height="7.6" rx="1.6"/><rect x="13.8" y="13.8" width="6" height="6" rx="1.4" stroke-dasharray="2 2"/><path d="M6.4 12h11.2M12 6.4v11.2M17.6 12v-1.6"/>', 28),
    "gomoku": svg('<rect x="2.8" y="2.8" width="18.4" height="18.4" rx="2.2"/><path d="M8.5 2.8v18.4M15.5 2.8v18.4M2.8 8.5h18.4M2.8 15.5h18.4"/><circle cx="8.5" cy="8.5" r="2.3" fill="currentColor" stroke="none"/><circle cx="15.5" cy="15.5" r="2.1"/>', 28),
    "note": svg('<path d="M5 4h10l4 4v12H5Z"/><path d="M15 4v4h4M8 12h8M8 16h6"/>', 28),
}

# ---------------------------------------------------------------------------
# 게임 메타 정보
# ---------------------------------------------------------------------------
GAMES = [
    {
        "id": "freecell", "file": "freecell.html", "group": "card",
        "title": "프리셀 (FreeCell)", "short": "프리셀", "ico": "freecell", "icoClass": "",
        "sub": "카드 게임 · 전략 퍼즐",
        "lead": "4개의 프리셀과 8개의 캐스케이드로 52장의 카드를 정리하는 전략형 카드 게임입니다. 모든 카드가 앞면으로 공개되어 운보다 계산이 승부를 가릅니다.",
        "desc": "프리셀(FreeCell)을 브라우저에서 무료로 즐기세요. 4개 프리셀·4개 파운데이션·8개 캐스케이드, 클릭·더블클릭·드래그 이동, 무제한 되돌리기, 힌트, 자동 완성, 게임 번호와 오늘의 도전을 지원합니다.",
        "chips": [("green", "🔒 설치·회원가입 없음"), ("gold", "✓ 풀리는 판 보장"), ("", "무제한 되돌리기"), ("", "힌트 · 자동 완성"), ("plain", "오늘의 도전")],
        "cardDesc": "4개 프리셀과 8개 캐스케이드로 52장을 정리합니다. 모든 카드가 앞면이라 수 읽기와 공간 활용이 핵심입니다.",
        "tags": ["전략", "52장", "난이도 중상"],
        "cardIcoClass": "",
    },
    {
        "id": "klondike", "file": "klondike.html", "group": "card",
        "title": "클론다이크 솔리테어", "short": "클론다이크", "ico": "klondike", "icoClass": "gold",
        "sub": "카드 게임 · 솔리테어",
        "lead": "가장 사랑받는 고전 솔리테어입니다. 1장 뽑기와 3장 뽑기를 자유롭게 오가며 7개 열의 카드를 A부터 K까지 정리해 보세요.",
        "desc": "클론다이크 솔리테어를 무료로 즐기세요. 1장 뽑기와 3장 뽑기 전환, 클릭·더블클릭·드래그 이동, 무제한 되돌리기, 힌트, 자동 완성, 오늘의 도전을 지원합니다.",
        "chips": [("green", "🔒 설치·회원가입 없음"), ("gold", "✓ 풀리는 판 보장"), ("gold", "1장 / 3장 뽑기"), ("", "무제한 되돌리기"), ("plain", "자동 완성")],
        "cardDesc": "7개 열과 4개 파운데이션으로 카드를 정리하는 대표 솔리테어. 1장 뽑기와 3장 뽑기를 전환할 수 있습니다.",
        "tags": ["고전", "52장", "1장 / 3장"],
        "cardIcoClass": "gold",
    },
    {
        "id": "spider", "file": "spider.html", "group": "card",
        "title": "스파이더 솔리테어", "short": "스파이더", "ico": "spider", "icoClass": "red",
        "sub": "카드 게임 · 104장",
        "lead": "104장의 카드로 8개의 세트를 완성하는 깊이 있는 솔리테어입니다. 1수트(쉬움)부터 4수트(어려움)까지 원하는 난이도로 도전해 보세요.",
        "desc": "스파이더 솔리테어를 무료로 즐기세요. 1수트(쉬움)·2수트(보통)·4수트(어려움) 난이도, 클릭·드래그 이동, 무제한 되돌리기, 힌트, 자동 세트 제거, 오늘의 도전을 지원합니다.",
        "chips": [("green", "🔒 설치·회원가입 없음"), ("gold", "✓ 풀리는 판 보장"), ("", "1·2·4수트 난이도"), ("", "무제한 되돌리기"), ("plain", "힌트")],
        "cardDesc": "104장 카드로 같은 수트 K→A 세트 8개를 완성합니다. 1수트·2수트·4수트 난이도를 고를 수 있습니다.",
        "tags": ["104장", "3단계 난이도", "집중력"],
        "cardIcoClass": "red",
    },
    {
        "id": "sudoku", "file": "sudoku.html", "group": "brain",
        "title": "스도쿠 (Sudoku)", "short": "스도쿠", "ico": "sudoku", "icoClass": "teal",
        "sub": "두뇌 퍼즐 · 논리",
        "lead": "9×9 격자에 1부터 9까지 숫자를 채우는 대표 논리 퍼즐입니다. 쉬움·보통·어려움 난이도와 매일 새로워지는 오늘의 퍼즐을 제공합니다.",
        "desc": "스도쿠를 무료로 즐기세요. 쉬움·보통·어려움 난이도와 유일해가 보장되는 오늘의 퍼즐, 메모(연필) 모드, 숫자 하이라이트, 실수 체크, 되돌리기, 키보드 입력을 지원합니다.",
        "chips": [("green", "🔒 설치·회원가입 없음"), ("gold", "✓ 풀리는 판 보장"), ("teal", "메모(연필) 모드"), ("", "숫자 하이라이트"), ("plain", "실수 체크 · 되돌리기")],
        "cardDesc": "9×9 격자에 1~9를 채우는 논리 퍼즐. 메모 모드와 실수 체크, 유일해가 보장되는 오늘의 퍼즐이 있습니다.",
        "tags": ["논리", "3단계 난이도", "오늘의 퍼즐"],
        "cardIcoClass": "teal",
    },
    {
        "id": "minesweeper", "file": "minesweeper.html", "group": "brain",
        "title": "지뢰찾기 (Minesweeper)", "short": "지뢰찾기", "ico": "minesweeper", "icoClass": "violet",
        "sub": "두뇌 퍼즐 · 추리",
        "lead": "숫자 단서를 조합해 지뢰를 피해 모든 안전한 칸을 여는 클래식 추리 게임입니다. 초급·중급·고급 세 가지 난이도와 첫 클릭 안전 보장을 제공합니다.",
        "desc": "지뢰찾기를 무료로 즐기세요. 초급(9×9·10개)·중급(16×16·40개)·고급(30×16·99개) 난이도, 첫 클릭 안전 보장, 우클릭 깃발, 모바일 깃발 모드, 타이머와 남은 지뢰 수를 지원합니다.",
        "chips": [("green", "🔒 설치·회원가입 없음"), ("gold", "✓ 풀리는 판 보장"), ("violet", "첫 클릭 안전"), ("", "초급·중급·고급"), ("plain", "깃발 모드 · 타이머")],
        "cardDesc": "숫자 단서를 읽고 지뢰를 피해 모든 칸을 여는 추리 게임. 초급 9×9부터 고급 30×16까지 있습니다.",
        "tags": ["추리", "3단계 난이도", "첫 클릭 안전"],
        "cardIcoClass": "violet",
    },
    {
        "id": "mahjong", "file": "mahjong.html", "group": "brain",
        "title": "마작 솔리테어 (Mahjong Solitaire)", "short": "마작 솔리테어", "ico": "mahjong", "icoClass": "gold",
        "sub": "두뇌 퍼즐 · 카드 맞추기",
        "lead": "144장의 마작패가 탑처럼 쌓인 판에서 같은 패 두 장을 맞춰 모두 제거하는 클래식 퍼즐입니다. 거북이·성·피라미드 세 가지 레이아웃과 항상 풀 수 있는 패 배치를 제공합니다.",
        "desc": "마작 솔리테어를 무료로 즐기세요. 전통 마작패 144장(만수·통수·삭수·바람·삼원·화패·계절), 거북이·성·피라미드 레이아웃, 항상 풀 수 있는 패 배치, 무제한 되돌리기, 힌트, 섞기, 게임 번호와 오늘의 도전을 지원합니다.",
        "chips": [("green", "🔒 설치·회원가입 없음"), ("gold", "✓ 풀리는 판 보장"), ("gold", "144패 · 3가지 레이아웃"), ("", "항상 풀 수 있는 배치"), ("plain", "힌트 · 섞기 · 되돌리기")],
        "cardDesc": "144장의 마작패에서 열린 같은 패 두 장을 맞춰 모두 제거합니다. 거북이·성·피라미드 레이아웃과 항상 풀 수 있는 배치를 제공합니다.",
        "tags": ["매칭", "144패", "3가지 레이아웃"],
        "cardIcoClass": "gold",
    },
    {
        "id": "shisensho", "file": "shisensho.html", "group": "brain",
        "title": "사천성 (Shisen-Sho)", "short": "사천성", "ico": "shisensho", "icoClass": "red",
        "sub": "두뇌 퍼즐 · 패 연결",
        "lead": "144장의 전통 마작패를 18×8(모바일 9×16) 격자에 펼쳐, 같은 패 두 장을 2번 이하로 꺾이는 선으로 이어 모두 제거하는 퍼즐입니다. 직선·1번 꺾임·2번 꺾임 연결과 보드 바깥 여백 연결, 100% 풀리는 판을 제공합니다.",
        "desc": "사천성(Shisen-Sho)을 무료로 즐기세요. 전통 마작패 144장, 같은 패를 직선·1번 꺾임·2번 꺾임으로 이어 제거하는 꺾은선 빔 연출, 100% 풀리는 판 보장, 무제한 되돌리기, 힌트, 남은 패 섞기, 게임 번호와 오늘의 도전을 지원합니다.",
        "chips": [("green", "🔒 설치·회원가입 없음"), ("gold", "✓ 풀리는 판 보장"), ("red", "144패 · 36종"), ("", "직선·2번 꺾임 연결"), ("plain", "힌트 · 섞기 · 되돌리기")],
        "cardDesc": "144장의 마작패에서 같은 패 두 장을 2번 이하로 꺾이는 선으로 이어 제거합니다. 보드 바깥 여백으로도 연결할 수 있고 100% 풀리는 판만 출제합니다.",
        "tags": ["연결", "144패", "꺾은선 퍼즐"],
        "cardIcoClass": "red",
    },
    {
        "id": "gomoku", "file": "gomoku.html", "group": "brain",
        "title": "오목 (Gomoku)", "short": "오목", "ico": "gomoku", "icoClass": "teal",
        "sub": "두뇌 퍼즐 · AI 대전",
        "lead": "15×15 바둑판에서 가로·세로·대각선 5목을 먼저 완성하는 클래식 보드 게임입니다. 초급·중급·고급 AI 대전과 2인 로컬 대전, 흑·백 선택, 렌주룰 금수 옵션, 무르기와 전략 힌트를 제공합니다.",
        "desc": "오목(Gomoku)을 무료로 즐기세요. 15×15 바둑판, AI 대전(초급·중급·고급)과 2인 대전, 흑·백 선택, 렌주룰 금수(3-3·4-4·장목) 옵션, 무르기, 이유를 알려 주는 전략 힌트, 5목 하이라이트와 승리 연출을 지원합니다.",
        "chips": [("green", "🔒 설치·회원가입 없음"), ("teal", "AI 3단계 · 2인 대전"), ("gold", "15×15 · 렌주룰 옵션"), ("", "무르기 · 힌트"), ("plain", "오늘의 대결")],
        "cardDesc": "15×15 바둑판에서 5목을 먼저 만들면 이깁니다. 초급·중급·고급 AI와 2인 대전, 렌주룰 금수 옵션, 무르기·힌트를 제공합니다.",
        "tags": ["AI 대전", "15×15", "2인 대전"],
        "cardIcoClass": "teal",
    },
]
GAME_BY_ID = {g["id"]: g for g in GAMES}
NAV_GROUPS = [
    ("card", "green", "카드 게임", ["freecell", "klondike", "spider"]),
    ("brain", "teal", "두뇌 퍼즐", ["sudoku", "minesweeper", "mahjong", "shisensho", "gomoku"]),
]

# ---------------------------------------------------------------------------
# 공통 레이아웃
# ---------------------------------------------------------------------------
def esc(s):
    return (s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))


def theme_script():
    return ("<script>(function(){var c='system',t=null;try{t=localStorage.getItem('md:theme');}catch(e){}"
            "if(t==='dark'||t==='light'){c=t;}var d=c==='dark'||(c==='system'&&window.matchMedia&&window.matchMedia('(prefers-color-scheme: dark)').matches);"
            "document.documentElement.dataset.themeChoice=c;document.documentElement.dataset.theme=d?'dark':'light';"
            "var bf=false,tt='green';try{var b=localStorage.getItem('md:bigfont');bf=(b==='true'||b==='1');tt=localStorage.getItem('md:table-theme')||'green';}catch(e2){}"
            "if(['green','navy','wood','white'].indexOf(tt)===-1){tt='green';}"
            "document.documentElement.dataset.bigfont=bf?'on':'off';document.documentElement.dataset.tableTheme=tt;})();</script>")


def head(title, desc, page, jsonld=None):
    full_title = title if page == "home" else f"{title} | {BRAND}"
    ld = ""
    if jsonld:
        ld = ('\n  <script type="application/ld+json">\n' + json.dumps(jsonld, ensure_ascii=False, indent=2) + "\n  </script>")
    return f"""<!doctype html>
<html lang="ko">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{full_title}</title>
  <meta name="description" content="{esc(desc)}">
  <meta name="theme-color" content="#15803d">
  <link rel="manifest" href="manifest.json?v={VERSION}">
  <meta name="mobile-web-app-capable" content="yes">
  <meta name="apple-mobile-web-app-capable" content="yes">
  <meta name="apple-mobile-web-app-title" content="{BRAND}">
  <meta name="apple-mobile-web-app-status-bar-style" content="default">
  <link rel="apple-touch-icon" sizes="180x180" href="assets/apple-touch-icon.png?v={VERSION}">
  <meta property="og:type" content="website">
  <meta property="og:site_name" content="{BRAND}">
  <meta property="og:title" content="{full_title}">
  <meta property="og:description" content="{esc(desc)}">
  <meta property="og:locale" content="ko_KR">
  <meta property="og:url" content="{SITE}{'' if page == 'home' else PAGE_FILE[page]}">
  <meta name="twitter:card" content="summary">
  <link rel="icon" type="image/svg+xml" href="assets/favicon.svg?v={VERSION}">
  {theme_script()}
  <link rel="stylesheet" href="assets/styles.css?v={VERSION}">{ld}
</head>"""


PAGE_FILE = {
    "home": "index.html", "about": "about.html", "privacy": "privacy.html", "contact": "contact.html",
    "freecell": "freecell.html", "klondike": "klondike.html", "spider": "spider.html",
    "sudoku": "sudoku.html", "minesweeper": "minesweeper.html", "mahjong": "mahjong.html",
    "shisensho": "shisensho.html", "gomoku": "gomoku.html",
}


def header(page):
    nav_items = [("index.html#games", "게임 전체", page == "home"), ("about.html", "소개", page == "about"),
                 ("contact.html", "문의", page == "contact"), ("privacy.html", "개인정보처리방침", page == "privacy")]
    nav = "".join(f'<a href="{href}"{" aria-current=\"page\"" if cur else ""}>{label}</a>' for href, label, cur in nav_items)
    tab_attr = ' data-tab="play"' if page in GAME_BY_ID else ''
    return f"""<body data-page="{page}"{tab_attr}>
  <a class="skip-link" href="#main">본문으로 건너뛰기</a>
  <div class="bg-deco" aria-hidden="true"></div>
  <header class="site-header">
    <div class="site-header-inner">
      <a class="logo" href="index.html" aria-label="{BRAND} 홈">
        <span class="logo-mark">{ICONS['logo']}</span>
        <span class="logo-text"><strong>{BRAND}</strong><small>Classic card &amp; brain games</small></span>
      </a>
      <button type="button" class="nav-toggle" id="nav-toggle" aria-expanded="false" aria-controls="site-sidebar" aria-label="메뉴 열기"><span></span></button>
      <nav class="site-nav" id="site-nav" aria-label="주요 메뉴">{nav}</nav>
      <div class="theme-switch" id="theme-switch" role="radiogroup" aria-label="화면 테마">
        <span class="theme-switch-thumb" aria-hidden="true"></span>
        <button type="button" class="theme-switch-btn" role="radio" data-theme-value="system" aria-checked="true" tabindex="0">시스템</button>
        <button type="button" class="theme-switch-btn" role="radio" data-theme-value="light" aria-checked="false" tabindex="-1">라이트</button>
        <button type="button" class="theme-switch-btn" role="radio" data-theme-value="dark" aria-checked="false" tabindex="-1">다크</button>
      </div>
    </div>
  </header>
  <div class="sidebar-backdrop" id="sidebar-backdrop" hidden></div>
  <aside class="sidebar" id="site-sidebar" aria-label="게임 메뉴">
    <div class="sidebar-head">
      <a class="sidebar-brand" href="index.html" aria-label="{BRAND} 홈"><span class="logo-mark">{ICONS['logo']}</span><strong>{BRAND}</strong></a>
      <button type="button" class="sidebar-close" id="sidebar-close" aria-label="메뉴 닫기">✕</button>
    </div>
    <nav class="side-nav" aria-label="전체 메뉴">
      <a class="side-link side-home" href="index.html"{" aria-current=\"page\"" if page == "home" else ""}>{ICONS['home']}<span>홈 · 전체 게임</span></a>
      {sidebar_groups(page)}
      <div class="side-group">
        <div class="side-group-title violet">안내</div>
        <a class="side-link" href="about.html"{" aria-current=\"page\"" if page == "about" else ""}>사이트 소개</a>
        <a class="side-link" href="contact.html"{" aria-current=\"page\"" if page == "contact" else ""}>문의</a>
        <a class="side-link" href="privacy.html"{" aria-current=\"page\"" if page == "privacy" else ""}>개인정보처리방침</a>
      </div>
    </nav>
    <div class="side-foot" aria-label="사이트 안내">
      <a href="index.html#daily">오늘의 데일리 챌린지</a>
      <a href="index.html#records">내 기록</a>
      <a href="about.html">사이트 소개</a>
      <a href="contact.html">문의</a>
      <a href="privacy.html">개인정보처리방침</a>
    </div>
  </aside>"""


def sidebar_groups(page):
    out = []
    for group, cls, label, ids in NAV_GROUPS:
        links = []
        for gid in ids:
            g = GAME_BY_ID[gid]
            cur = ' aria-current="page"' if page == gid else ""
            links.append(f'<a class="side-link" href="{g["file"]}"{cur}>{g["title"]}</a>')
        out.append(f'<div class="side-group"><div class="side-group-title {cls}">{label}</div>{"".join(links)}</div>')
    return "\n      ".join(out)


def footer():
    return f"""<footer class="site-footer">
    <div class="site-footer-inner">
      <div class="f-about">
        <div class="f-brand"><span class="logo-mark">{ICONS['logo']}</span><div><strong>{BRAND}</strong><small>Classic card &amp; brain games</small></div></div>
        <p>프리셀·클론다이크·스파이더 솔리테어, 스도쿠, 지뢰찾기, 마작 솔리테어, 사천성, 오목 8종을 설치 없이 브라우저에서 즐기는 무료 고전 게임 사이트입니다. 게임 기록은 내 기기 브라우저에만 저장됩니다.</p>
      </div>
      <div><h4>카드 게임</h4><ul><li><a href="freecell.html">프리셀 (FreeCell)</a></li><li><a href="klondike.html">클론다이크 솔리테어</a></li><li><a href="spider.html">스파이더 솔리테어</a></li></ul></div>
      <div><h4>두뇌 퍼즐</h4><ul><li><a href="sudoku.html">스도쿠</a></li><li><a href="minesweeper.html">지뢰찾기</a></li><li><a href="mahjong.html">마작 솔리테어</a></li><li><a href="shisensho.html">사천성</a></li><li><a href="gomoku.html">오목</a></li><li><a href="index.html#daily">오늘의 데일리 챌린지</a></li></ul></div>
      <div><h4>사이트 안내</h4><ul>
        <li><a href="about.html">사이트 소개</a></li>
        <li><a href="index.html#records">내 기록</a></li>
        <li><a href="contact.html">문의</a></li>
        <li><a href="privacy.html">개인정보처리방침</a></li>
      </ul></div>
    </div>
    <div class="site-footer-bottom">
      <span>© <span data-year>2026</span> <b>{BRAND}</b> · 문의 {MAIL}</span>
      <span>100% 자체 제작 · 설치·회원가입 없음 · 기록은 기기 브라우저에만 저장</span>
    </div>
  </footer>
  <div id="toast" role="status" aria-live="polite"></div>
  <script src="assets/site.js?v={VERSION}" defer></script>
  <script src="assets/games-common.js?v={VERSION}" defer></script>{{extra_scripts}}
</body>
</html>
"""


def scripts_for(page):
    if page in GAME_BY_ID:
        return f'\n  <script src="js/{page}.js?v={VERSION}" defer></script>'
    if page == "home":
        return f'\n  <script src="js/home.js?v={VERSION}" defer></script>'
    return ""


def page_html(page, title, desc, main_html, jsonld=None):
    doc = head(title, desc, page, jsonld) + "\n" + header(page) + "\n" + main_html + "\n" + footer()
    doc = doc.replace("{extra_scripts}", scripts_for(page))
    return doc


# ---------------------------------------------------------------------------
# 게임 페이지 부품
# ---------------------------------------------------------------------------
def tabs():
    return """<section class="tabs-bar" aria-label="페이지 탭">
      <div class="wrap">
        <div class="tabs" role="tablist" aria-label="게임 페이지 구역">
          <button type="button" class="tab" id="tab-play" role="tab" aria-selected="true" aria-controls="panel-play" data-tab="play">게임 플레이</button>
          <button type="button" class="tab" id="tab-guide" role="tab" aria-selected="false" aria-controls="panel-guide" data-tab="guide" tabindex="-1">규칙 및 공략</button>
          <button type="button" class="tab" id="tab-faq" role="tab" aria-selected="false" aria-controls="panel-faq" data-tab="faq" tabindex="-1">FAQ</button>
        </div>
      </div>
    </section>"""


def game_head(g, breadcrumb_group):
    chips = "".join(f'<span class="chip {cls}">{txt}</span>' for cls, txt in g["chips"])
    return f"""<section class="game-head" id="gameHead">
      <div class="wrap">
        <nav class="breadcrumb" aria-label="위치 경로">
          <a href="index.html">홈</a><span class="sep">›</span>
          <a href="index.html#games">{breadcrumb_group}</a><span class="sep">›</span>
          <span class="cur">{g['short']}</span>
        </nav>
        <div class="game-title-row">
          <span class="game-title-ico {g['icoClass']}">{ICONS[g['ico'].replace('klondike', 'klondike').replace('spider', 'spider')]}</span>
          <div>
            <h1>{g['title']}</h1>
            <p class="game-lead">{g['lead']}</p>
            <div class="chip-row">{chips}</div>
          </div>
        </div>
      </div>
    </section>
    <button type="button" class="mobile-head-toggle" id="mobileHeadToggle" aria-expanded="false" aria-controls="gameHead" aria-label="{g['short']} 게임 소개·정보 펼치기">
      <span class="mht-ico {g['icoClass']}">{ICONS[g['ico']]}</span>
      <span class="mht-title">{g['short']}</span>
      <span class="mht-more">소개·정보</span>
      <span class="mht-arrow" aria-hidden="true">▾</span>
    </button>"""


def guide_panel(sections, lead):
    parts = ['<div class="tool-panel" id="panel-guide" role="tabpanel" aria-labelledby="tab-guide" hidden>']
    if lead:
        parts.append(f'<p class="lead-para">{lead}</p>')
    for icon_ch, title, body in sections:
        parts.append(f'<section><h2><span class="h-ico" aria-hidden="true">{icon_ch}</span>{title}</h2>{body}</section>')
    parts.append('<section><h2><span class="h-ico" aria-hidden="true">⚙️</span>화면·테마·힌트</h2>'
                 '<ul class="tip-list"><li><b>⚙️ 화면·테마</b> — 툴바의 ‘⚙️ 화면·테마’ 버튼에서 <b>큰 글씨 모드</b>(카드·숫자·마작패·사천성 패·오목 좌표를 더 크고 굵게), '
                 '<b>테이블 테마 4종</b>(클래식 그린·미드나잇 네이비·원목 우드·미니멀 화이트), '
                 '<b>집중 사운드</b>(100% Web Audio로 합성한 🌧️ 빗소리 · 🔥 화이트노이즈)를 켜고 끌 수 있습니다. 설정은 이 브라우저에 저장됩니다.</li>'
                 '<li><b>💡 힌트</b> — 지금 두면 좋은 수를 반짝이며 보여 주고, 왜 그 수가 좋은지 <b>한 줄 전략 이유</b>를 말풍선으로 함께 알려 줍니다.</li></ul></section>')
    parts.append("</div>")
    return "\n        ".join(parts)


def faq_panel(items):
    parts = ['<div class="tool-panel" id="panel-faq" role="tabpanel" aria-labelledby="tab-faq" hidden>',
             '<section><h2><span class="h-ico" aria-hidden="true">❓</span>자주 묻는 질문 (FAQ)</h2><div class="faq-list">']
    for q, a in items:
        parts.append(f'<details class="faq-item"><summary><span class="faq-q" aria-hidden="true">Q</span><span>{q}</span><span class="faq-arrow" aria-hidden="true">+</span></summary><div class="faq-a"><p>{a}</p></div></details>')
    parts.append("</div></section></div>")
    return "\n        ".join(parts)


def jsonld_game(g, faq_items):
    return {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "WebApplication",
                "name": f"{g['title']} — {BRAND}",
                "url": f"{SITE}{g['file']}",
                "applicationCategory": "GameApplication",
                "operatingSystem": "모든 최신 웹 브라우저 (Chrome · Edge · Safari · Firefox)",
                "inLanguage": "ko-KR",
                "description": g["desc"],
                "offers": {"@type": "Offer", "price": "0", "priceCurrency": "KRW"},
                "publisher": {"@type": "Organization", "name": BRAND},
            },
            {
                "@type": "FAQPage",
                "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faq_items],
            },
        ],
    }


# ---------------------------------------------------------------------------
# 게임별 본문 (규칙·공략·FAQ)
# ---------------------------------------------------------------------------
GUIDE = {}
FAQ = {}

GUIDE["freecell"] = [
    ("🧭", "프리셀 규칙", """
<p>프리셀은 52장의 트럼프 카드 전부를 <b>4개의 파운데이션</b>에 수트별로 A부터 K까지 순서대로 올리는 카드 게임입니다. 클론다이크와 달리 모든 카드가 처음부터 앞면으로 놓여 있어, 운보다는 수 읽기와 빈 공간 활용이 승부를 가릅니다.</p>
<h3>게임판 구성</h3>
<ul class="tip-list">
  <li><b>캐스케이드 8줄</b> — 왼쪽 4줄에는 7장씩, 오른쪽 4줄에는 6장씩 놓입니다.</li>
  <li><b>프리셀 4칸</b> — 카드를 한 장씩 잠시 보관하는 임시 공간입니다. (화면 왼쪽 위)</li>
  <li><b>파운데이션 4칸</b> — 수트별로 A→K 순서로 카드를 쌓아 완성하는 곳입니다. (화면 오른쪽 위)</li>
</ul>
<h3>카드 이동 규칙</h3>
<ol class="guide-steps">
  <li><b>캐스케이드</b>는 내림차순이면서 빨간색(♥♦)과 검정색(♠♣)이 번갈아 놓인 카드 묶음이면 옮길 수 있습니다. 예를 들어 ♠8 위에 ♥7, 그 위에 ♦6이 놓인 묶음은 함께 움직일 수 있습니다.</li>
  <li><b>빈 캐스케이드 줄</b>에는 어떤 카드나 묶음이든 놓을 수 있습니다.</li>
  <li><b>프리셀</b>에는 카드 한 장만 놓을 수 있고, 빈 프리셀 칸의 카드도 다시 꺼내 옮길 수 있습니다.</li>
  <li><b>파운데이션</b>에는 같은 수트의 다음 숫자만 올릴 수 있습니다. A가 올라가야 2, 2가 올라가야 3이 올라갑니다.</li>
  <li>4개 파운데이션에 K까지 모두 올리면 승리입니다.</li>
</ol>
"""),
    ("🎯", "공략 팁", """
<ul class="tip-list">
  <li><b>A와 2를 최우선</b>으로 파운데이션에 올리세요. 작은 카드가 빠질수록 카드들이 서로 이어질 공간이 생깁니다.</li>
  <li><b>빈 프리셀은 아끼세요.</b> 급할 때를 위해 하나 이상 비워 두면 막혔을 때 카드를 꺼내 정리할 수 있습니다.</li>
  <li><b>빈 캐스케이드 줄을 만들면</b> 한 번에 옮길 수 있는 공간이 크게 늘어납니다. 한 줄을 비울 수 있는 기회가 보이면 우선적으로 노려 보세요.</li>
  <li><b>같은 색 카드를 겹치지 않도록</b> 배열하세요. ♥6 위에 ♥5를 놓으면 서로 이어질 수 없어 나중에 막히기 쉽습니다.</li>
  <li><b>내림차순 묶음</b>은 한 번에 옮길 수 있으므로, 큰 카드부터 차근차근 정리하며 묶음을 키워 가세요.</li>
  <li>막혔을 때는 <b>되돌리기(무제한)</b>로 이전 수로 돌아가 다른 선택을 시도하거나 <b>힌트</b>로 가능한 수를 확인해 보세요.</li>
  <li>모든 카드가 파운데이션으로 올라갈 수 있는 상태가 되면 <b>자동 완성</b>이 자동으로 시작됩니다.</li>
</ul>
"""),
    ("🖱️", "조작 방법", """
<ol class="guide-steps">
  <li><b>원탭(1-Tap) 이동</b> — 모바일에서는 <b>원탭 이동</b>이 기본으로 켜져 있어 카드를 한 번만 탭하면 ① 파운데이션 → ② 이어 붙일 수 있는 열 → ③ 빈 열·빈 프리셀 순으로 가장 알맞은 곳으로 즉시 이동합니다. 상단 ‘⋯’(더 보기) 안의 ‘원탭 이동’ 단추로 끄고 켤 수 있습니다.</li>
  <li><b>클릭 이동</b> — 옮길 카드(또는 묶음의 맨 위 카드)를 클릭해 선택한 뒤, 목적지 줄·프리셀·파운데이션을 클릭합니다.</li>
  <li><b>더블클릭</b> — 카드를 두 번 누르면 파운데이션 → 이어 붙일 수 있는 열 → 빈 프리셀 순으로 자동 이동합니다.</li>
  <li><b>드래그 앤 드롭</b> — 카드를 꾹 누른 채 목적지까지 끌어 놓습니다. 마우스와 터치 모두 지원합니다.</li>
  <li><b>게임 번호</b> — 1부터 1,000,000 사이의 번호를 입력하면 같은 번호에서 항상 같은 카드 배치가 나옵니다.</li>
  <li><b>오늘의 도전</b> — 매일 자정에 바뀌는 오늘의 번호로 시작합니다. 완료하면 홈의 데일리 챌린지에 표시됩니다.</li>
</ol>
<p class="note-text">승수·연승·최고 기록은 이 브라우저의 로컬 저장소에만 저장되며 서버로 전송되지 않습니다.</p>
"""),
]
FAQ["freecell"] = [
    ("프리셀과 클론다이크의 차이는 무엇인가요?", "클론다이크는 뒤집힌 카드를 하나씩 열어 가며 덱에서 카드를 뽑는 방식이고, 프리셀은 처음부터 52장 전부가 앞면으로 공개되어 4개의 임시 공간(프리셀)을 활용해 카드를 정리하는 퍼즐형 게임입니다. 프리셀은 거의 모든 판이 이론적으로 풀 수 있는 것으로 알려져 있습니다."),
    ("한 번에 여러 장의 카드 묶음을 옮길 수 있나요?", "네. 빨간색과 검정색이 번갈아 가며 내림차순으로 놓인 묶음(예: ♠8 ♥7 ♦6)이면 한 번에 목적지까지 옮길 수 있습니다. 묶음의 맨 위 카드를 클릭하거나 드래그하면 묶음 전체가 움직입니다."),
    ("힌트는 어떤 기준으로 알려 주나요?", "① 파운데이션으로 바로 올릴 수 있는 카드, ② 프리셀에 있는 카드를 캐스케이드로 옮기는 수, ③ 캐스케이드 사이의 유효한 이동 순으로 찾고, 그중 앞면 카드를 드러내거나 빈 줄을 만들기 유리한 수를 우선 추천합니다."),
    ("자동 완성은 언제 동작하나요?", "남은 카드를 모두 파운데이션에 순서대로 올릴 수 있는 상태가 되면 자동으로 시작됩니다. 상단의 ‘자동 완성’ 버튼으로 지금 바로 올릴 수 있는 카드만 정리할 수도 있습니다. 자동 완성 전 상태로는 되돌리기 한 번으로 돌아갈 수 있습니다."),
    ("게임 번호와 오늘의 도전은 어떻게 다른가요?", "게임 번호는 1~1,000,000 사이의 숫자로 카드 배치를 정하는 시드입니다. 같은 번호는 항상 같은 배치가 나옵니다. 오늘의 도전은 날짜를 기준으로 매일 새 번호가 정해지는 공용 게임 번호입니다."),
    ("게임 기록은 어디에 저장되나요?", "승수·연승·최고 기록·최근 기록은 서버가 아니라 지금 사용 중인 브라우저의 로컬 저장소(localStorage)에만 저장됩니다. 브라우저의 사이트 데이터를 지우면 기록도 함께 사라집니다."),
    ("모든 판이 정말 풀 수 있나요?", "네. 프리셀은 자체 해법 검증기로 해법을 확인한 배치만 출제하고, 화면의 ‘✓ 풀리는 판 보장’ 배지로 알려 줍니다. 같은 번호는 항상 같은 검증된 배치가 나옵니다."),
    ("힌트의 말풍선은 무엇인가요?", "힌트를 누르면 옮길 카드·자리를 반짝이며 보여 주고, 말풍선과 상태 줄에 ‘왜 이 수가 좋은지’ 한 줄 전략 이유(예: 스페이드 A를 홈(파운데이션)으로 바로 올릴 수 있어요, 아래 카드를 드러내면 홈으로 올릴 수 있어요, 빈 프리셀을 활용해 막힌 열을 풀 수 있어요)를 함께 알려 줍니다."),
]


GUIDE["klondike"] = [
    ("🧭", "클론다이크 규칙", """
<p>클론다이크는 52장의 카드를 <b>4개의 파운데이션</b>에 수트별 A→K 순으로 정리하는 가장 널리 알려진 솔리테어입니다. 7개 열(타블로)에 놓인 카드를 뒤집고 옮기며 차근차근 정리해 보세요.</p>
<h3>게임판 구성</h3>
<ul class="tip-list">
  <li><b>타블로 7줄</b> — 왼쪽부터 1장, 2장, … 7장씩 놓이며 맨 아래 카드만 앞면입니다.</li>
  <li><b>덱(스톡)</b> — 나머지 24장이 뒤집힌 채로 놓여 있습니다. 누를 때마다 1장 또는 3장을 뽑습니다.</li>
  <li><b>버린 카드 더미(웨이스트)</b> — 덱에서 뽑은 카드가 앞면으로 놓이는 곳입니다. 맨 위 카드만 옮길 수 있습니다.</li>
  <li><b>파운데이션 4칸</b> — 수트별로 A부터 K까지 순서대로 쌓는 곳입니다.</li>
</ul>
<h3>카드 이동 규칙</h3>
<ol class="guide-steps">
  <li><b>타블로</b>에는 내림차순이면서 빨간색(♥♦)과 검정색(♠♣)이 번갈아 놓인 카드(묶음)만 올릴 수 있습니다.</li>
  <li><b>빈 타블로 줄</b>에는 <b>K(킹)</b>만 놓을 수 있습니다.</li>
  <li><b>파운데이션</b>에는 같은 수트의 다음 숫자만 올릴 수 있습니다. A부터 시작합니다.</li>
  <li>뒤집힌 카드가 드러나면 자동으로 앞면으로 뒤집힙니다.</li>
  <li><b>덱과 1장/3장 뽑기</b> — 1장 뽑기는 한 번에 1장, 3장 뽑기는 최대 3장을 뽑습니다. 덱이 비면 버린 카드 더미를 뒤집어 다시 덱으로 되돌릴 수 있습니다.</li>
  <li>4개 파운데이션에 K까지 모두 올리면 승리입니다.</li>
</ol>
"""),
    ("🎯", "공략 팁", """
<ul class="tip-list">
  <li><b>A와 2를 먼저 올리세요.</b> 덱을 뽑기 전에 파운데이션으로 올릴 카드가 있으면 먼저 올리는 것이 좋습니다.</li>
  <li><b>뒤집힌 카드를 드러내는 수</b>를 우선하세요. 타블로의 카드를 옮길 때는 점수를 얻는 것보다 새 앞면 카드를 공개하는 것이 중요합니다.</li>
  <li><b>빈 줄은 K를 위해 아끼세요.</b> 빈 타블로 줄이 생기면 다른 열의 카드를 잠시 옮겨 새 카드를 드러내는 데 쓸 수도 있습니다.</li>
  <li><b>3장 뽑기</b>는 덱을 한 바퀴 도는 데 3장씩 소비되므로 운의 비중이 커집니다. 안정적인 전략을 선호한다면 1장 뽑기부터 시작해 보세요.</li>
  <li>덱이 비었을 때는 <b>버린 카드 더미를 다시 덱으로</b> 되돌릴 수 있으므로, 뽑기 전에 파운데이션으로 올릴 카드를 정리해 두면 순환이 쉬워집니다.</li>
  <li>막히면 <b>되돌리기</b>와 <b>힌트</b>를 활용하고, 카드가 모두 앞면이 되고 덱이 비면 <b>자동 완성</b>이 시작됩니다.</li>
</ul>
"""),
    ("🖱️", "조작 방법", """
<ol class="guide-steps">
  <li><b>덱 누르기</b> — 덱(또는 빈 덱 자리)을 누르면 카드를 뽑거나 버린 카드를 되돌립니다. 키보드 <b>Space</b>로도 뽑을 수 있습니다.</li>
  <li><b>원탭(1-Tap) 이동</b> — 모바일에서는 <b>원탭 이동</b>이 기본으로 켜져 있어 카드·버린 카드를 한 번만 탭하면 ① 파운데이션 → ② 이어 붙일 수 있는 열 → ③ 빈 열(K) 순으로 가장 알맞은 곳으로 즉시 이동합니다. ‘⋯’(더 보기) 안의 ‘원탭 이동’ 단추로 끄고 켤 수 있습니다.</li>
  <li><b>클릭 이동</b> — 카드를 클릭해 선택한 뒤 목적지를 클릭합니다.</li>
  <li><b>더블클릭</b> — 카드를 두 번 누르면 파운데이션(또는 옮길 수 있는 타블로 줄)으로 자동 이동합니다.</li>
  <li><b>드래그 앤 드롭</b> — 카드(묶음)를 끌어 목적지에 놓습니다. 마우스와 터치를 모두 지원합니다.</li>
  <li><b>1장 / 3장 뽑기</b> — 상단의 단추로 전환합니다. 전환하면 같은 번호로 새 게임이 시작됩니다.</li>
  <li><b>되돌리기</b> — 이전 수를 몇 번이든 되돌릴 수 있습니다. (<b>Ctrl+Z</b>)</li>
</ol>
"""),
]
FAQ["klondike"] = [
    ("1장 뽑기와 3장 뽑기는 무엇이 다른가요?", "1장 뽑기는 덱을 누를 때마다 카드 1장이 버린 카드 더미로 넘어가고, 3장 뽑기는 최대 3장이 한 번에 넘어갑니다. 3장 뽑기는 같은 덱을 돌 때 선택지가 좁아져 난이도가 높습니다. 상단의 단추로 언제든 전환할 수 있습니다."),
    ("빈 타블로 줄에는 어떤 카드를 놓을 수 있나요?", "K(킹)만 놓을 수 있습니다. K 위에는 Q, J, 10처럼 빨간색과 검정색이 번갈아 가며 내림차순으로 이어지는 카드를 쌓을 수 있습니다."),
    ("덱이 비면 어떻게 하나요?", "버린 카드 더미가 남아 있으면 빈 덱 자리를 누르는 것만으로 버린 카드를 뒤집어 다시 덱으로 되돌립니다. 몇 번이든 반복할 수 있습니다."),
    ("더블클릭하면 어떻게 되나요?", "파운데이션에 올릴 수 있는 카드면 파운데이션으로 올라가고, 그렇지 않으면 옮길 수 있는 타블로 줄이 있는 경우 그곳으로 자동 이동합니다. 이동할 곳이 없으면 아무 일도 일어나지 않습니다."),
    ("자동 완성은 언제 시작되나요?", "덱과 버린 카드 더미가 모두 비어 있고 남은 카드를 모두 파운데이션에 올릴 수 있는 상태가 되면 자동으로 시작됩니다. ‘자동 완성’ 버튼으로 지금 올릴 수 있는 카드만 먼저 정리할 수도 있습니다."),
    ("기록은 어디에 저장되나요?", "승수·연승·최고 기록은 서버가 아니라 지금 쓰는 브라우저의 로컬 저장소에만 저장됩니다. 브라우저 데이터를 지우면 기록이 사라지며, 다른 기기와 자동으로 동기화되지 않습니다."),
    ("모든 판이 정말 풀 수 있나요?", "네. 완성된 파운데이션에서 합법적인 역순으로 카드를 꺼내 7열과 스톡(24장)에 분배하고, 기록한 역수순을 실제 게임 규칙으로 되짚어 끝까지 풀리는지 검증한 배치만(1장 뽑기·3장 뽑기 모두) 출제합니다. 화면의 ‘✓ 풀리는 판 보장’ 배지로 알려 줍니다."),
    ("힌트는 어떤 이유를 알려 주나요?", "힌트를 누르면 옮길 카드를 반짝이며 보여 주고, 말풍선에 ‘뒤집힌 카드를 새로 열 수 있는 이동이에요’, ‘빈 열에 K를 옮겨 막힌 줄을 정리할 수 있어요’, ‘파운데이션으로 바로 올릴 수 있어요’ 같은 한 줄 전략 이유를 함께 표시합니다."),
]


GUIDE["spider"] = [
    ("🧭", "스파이더 규칙", """
<p>스파이더 솔리테어는 104장(트럼프 2벌)의 카드를 10개 열에 펼쳐 놓고, <b>같은 수트의 K부터 A까지</b> 내림차순으로 8개의 세트를 완성하는 게임입니다. 1수트·2수트·4수트 중 난이도를 골라 시작할 수 있습니다.</p>
<h3>게임판 구성</h3>
<ul class="tip-list">
  <li><b>10개 열</b> — 왼쪽 4개 열에는 6장씩, 나머지 6개 열에는 5장씩 놓이며 맨 아래 카드만 앞면입니다.</li>
  <li><b>덱(스톡)</b> — 나머지 50장이 10장씩 5번 나눠 놓을 수 있도록 준비되어 있습니다.</li>
  <li><b>완성 세트</b> — 같은 수트 K→A 13장이 한 열에 모이면 자동으로 제거되어 세트가 됩니다. 8세트를 모두 만들면 승리입니다.</li>
</ul>
<h3>카드 이동 규칙</h3>
<ol class="guide-steps">
  <li><b>같은 수트의 내림차순 묶음</b>만 한 번에 옮길 수 있습니다. 예를 들어 ♠9 ♠8 ♠7은 함께 옮길 수 있지만, ♠9 ♥8 ♠7은 함께 옮길 수 없습니다.</li>
  <li>카드를 옮길 수 있는 목적지는 <b>놓여 있는 카드보다 정확히 1 높은 카드</b> 위입니다. 수트는 같지 않아도 됩니다. (예: ♥9 위에 ♠8)</li>
  <li><b>빈 열</b>에는 어떤 카드나 묶음이든 놓을 수 있습니다.</li>
  <li><b>덱 나누기</b> — 덱을 누르면 10개 열에 카드를 1장씩 나눠 놓습니다. 단, 빈 열이 하나라도 있으면 새 카드를 나눌 수 없습니다.</li>
  <li>한 열에 같은 수트의 K부터 A까지 13장이 내림차순으로 모이면 자동으로 세트가 완성되어 제거됩니다.</li>
</ol>
"""),
    ("🎯", "공략 팁", """
<ul class="tip-list">
  <li><b>처음에는 1수트(쉬움)부터.</b> 같은 수트만 나오므로 묶음을 만들기 쉽고 규칙을 익히기 좋습니다.</li>
  <li><b>뒤집힌 카드를 드러내는 수</b>가 최우선입니다. 표면상 아무 이득이 없어 보여도 뒤집힌 카드가 드러나면 다음 선택지가 크게 늘어납니다.</li>
  <li><b>같은 수트를 이어 붙이세요.</b> ♠9 위에 ♠8을 놓아야 나중에 더 긴 묶음으로 옮길 수 있습니다. 다른 수트 위에 놓는 것은 임시방편으로만 쓰세요.</li>
  <li><b>빈 열은 신중하게.</b> 빈 열이 있으면 덱을 나눌 수 없으므로, 덱을 나누기 전에는 빈 열을 적절히 채워 두는 것이 좋습니다.</li>
  <li>덱 나누기는 되돌릴 수 있으므로, 힌트가 막혔을 때는 <b>되돌리기</b>로 이전 배치를 되짚어 보세요.</li>
  <li><b>4수트(어려움)</b>는 같은 수트를 모으기가 훨씬 어렵습니다. 긴 묶음을 한 번에 정리할 수 있는 기회를 노려 보세요.</li>
</ul>
"""),
    ("🖱️", "조작 방법", """
<ol class="guide-steps">
  <li><b>원탭(1-Tap) 이동</b> — 모바일에서는 <b>원탭 이동</b>이 기본으로 켜져 있어 카드를 한 번만 탭하면 같은 수트로 이어 붙일 수 있는 열을 우선으로, 이어 붙일 수 있는 다른 열이나 빈 열로 즉시 이동합니다. ‘⋯’(더 보기) 안의 ‘원탭 이동’ 단추로 끄고 켤 수 있습니다.</li>
  <li><b>클릭 이동</b> — 옮길 묶음의 맨 위 카드를 클릭해 선택한 뒤, 목적지 열을 클릭합니다.</li>
  <li><b>더블클릭</b> — 카드를 두 번 누르면 옮길 수 있는 열(같은 수트 우선)로 자동 이동합니다.</li>
  <li><b>드래그 앤 드롭</b> — 묶음을 끌어 목적지 열에 놓습니다. 마우스와 터치를 모두 지원합니다.</li>
  <li><b>덱 나누기</b> — 왼쪽 위의 덱을 누릅니다. 버튼에는 남은 나눔 횟수가 표시됩니다.</li>
  <li><b>난이도 전환</b> — ‘1수트 · 2수트 · 4수트’ 단추로 전환하면 같은 번호로 새 게임이 시작됩니다.</li>
  <li><b>되돌리기</b> — 이전 수를 몇 번이든 되돌릴 수 있습니다. (<b>Ctrl+Z</b>)</li>
</ol>
"""),
]
FAQ["spider"] = [
    ("1수트·2수트·4수트 난이도는 어떻게 다른가요?", "1수트(쉬움)는 스페이드 1종류로 8벌(104장)을 구성해 같은 수트 묶음을 만들기 쉽습니다. 2수트(보통)는 스페이드·하트 2종류, 4수트(어려움)는 4가지 수트가 모두 나와 같은 수트를 모으기가 가장 어렵습니다."),
    ("어떤 카드 묶음을 한 번에 옮길 수 있나요?", "맨 아래 카드까지 같은 수트이면서 1씩 작아지는 묶음만 옮길 수 있습니다. 예를 들어 ♠9 ♠8 ♠7은 한 번에 옮길 수 있지만 ♠9 ♥8 ♠7처럼 중간에 수트가 바뀌면 함께 옮길 수 없습니다."),
    ("빈 열이 있는데 덱을 나눌 수 없나요?", "네. 스파이더 규칙상 빈 열이 하나라도 있으면 새 카드를 나눌 수 없습니다. 빈 열을 카드로 채운 뒤 덱을 눌러 주세요."),
    ("완성된 세트는 어떻게 처리되나요?", "한 열에 같은 수트의 K부터 A까지 13장이 내림차순으로 모이면 자동으로 제거되어 완성 세트가 됩니다. 8세트를 모두 완성하면 승리입니다."),
    ("힌트는 어떤 수를 추천하나요?", "우선 같은 수트 위에 이어 붙이는 수, 세트를 완성하는 수, 뒤집힌 카드를 드러내는 수, 빈 열을 확보하는 수 순으로 점수를 매겨 가장 좋은 이동을 알려 줍니다. 말풍선에 ‘같은 무늬끼리 이어져 한 번에 옮길 수 있는 줄이 길어져요’, ‘뒤집힌 카드를 여는 이동이에요’ 같은 한 줄 전략 이유도 함께 표시합니다. 이동이 없으면 덱을 나누라고 안내합니다."),
    ("모든 판이 정말 풀 수 있나요?", "네. 1수트·2수트·4수트 모두 완성된 8세트를 판에 되돌려 놓고 합법적인 역수순으로 카드를 흩어 놓은 뒤, 기록한 수순을 실제 규칙으로 되짚어 8세트가 모두 완성되는지 검증한 배치만 출제합니다. 화면의 ‘✓ 풀리는 판 보장’ 배지로 알려 줍니다."),
    ("게임 기록은 어디에 저장되나요?", "승수·연승·최고 기록은 브라우저의 로컬 저장소에만 저장되며 서버로 전송되지 않습니다. 브라우저 데이터를 지우면 기록도 사라집니다."),
]


GUIDE["sudoku"] = [
    ("🧭", "스도쿠 규칙", """
<p>스도쿠는 9×9 격자에 1부터 9까지의 숫자를 채우는 논리 퍼즐입니다. 가로 9칸(행), 세로 9칸(열), 굵은 선으로 나뉜 3×3 박스(블록) 9개에 각각 <b>1~9가 한 번씩만</b> 들어가야 합니다.</p>
<h3>기본 규칙</h3>
<ol class="guide-steps">
  <li>처음에 주어진 숫자는 바꿀 수 없습니다.</li>
  <li>모든 빈칸에 1~9 중 하나를 넣어 행·열·3×3 박스에 1~9가 겹치지 않게 채웁니다.</li>
  <li>모든 칸이 정답으로 채워지면 승리입니다. 이 사이트의 퍼즐은 <b>유일한 해답</b>을 가지도록 만들어집니다.</li>
  <li><b>오늘의 퍼즐</b>은 날짜를 시드로 삼아 매일 자정에 새로 정해지며, 같은 날에는 누가 언제 풀어도 같은 퍼즐이 나옵니다.</li>
</ol>
<h3>난이도</h3>
<ul class="tip-list">
  <li><b>쉬움</b> — 처음 주어지는 숫자가 약 40개로, 기초 규칙만으로 차근차근 풀 수 있습니다.</li>
  <li><b>보통</b> — 약 32개. 메모(후보 숫자)를 활용하면 수월합니다.</li>
  <li><b>어려움</b> — 약 27개. 여러 칸의 후보를 함께 따져야 하는 고난도 퍼즐입니다.</li>
</ul>
"""),
    ("🎯", "공략 팁", """
<ul class="tip-list">
  <li><b>유일 후보(단일 후보)</b> — 어떤 칸에 들어갈 수 있는 숫자가 하나뿐이면 바로 확정합니다. 행·열·박스를 함께 확인하세요.</li>
  <li><b>숨은 단일 후보</b> — 특정 숫자가 한 행·열·박스에서 단 한 칸에만 들어갈 수 있다면 그 칸이 정답입니다.</li>
  <li><b>메모(연필) 모드</b> — 확정하기 어려운 칸에는 후보 숫자를 작게 적어 두세요. 숫자를 확정하면 같은 행·열·박스의 메모에서 그 숫자가 자동으로 지워집니다.</li>
  <li><b>숫자 하이라이트</b> — 칸을 선택하면 같은 행·열·박스와 같은 숫자가 강조됩니다. 숫자의 분포를 한눈에 보며 중복을 피하세요.</li>
  <li><b>실수 체크</b> — 틀린 숫자는 빨간색으로 표시되고 실수 횟수가 기록됩니다. 자유롭게 시험해 보고 싶다면 상단의 ‘실수 체크’를 꺼도 됩니다.</li>
  <li>막히면 <b>되돌리기</b>로 언제든 이전 상태로 돌아갈 수 있습니다.</li>
</ul>
"""),
    ("🖱️", "조작 방법", """
<ol class="guide-steps">
  <li><b>칸 선택</b> — 숫자를 넣을 칸을 클릭(탭)합니다.</li>
  <li><b>숫자 입력</b> — 화면의 숫자 패드를 누르거나 키보드 <b>1~9</b>를 누릅니다. 이미 넣은 숫자와 같은 숫자를 다시 누르면 지워집니다.</li>
  <li><b>메모 모드</b> — ‘✏️ 메모(연필)’를 켜고 숫자를 누르면 후보 숫자가 작게 적힙니다. 다시 누르면 지워집니다. 키보드 <b>N</b>으로도 전환됩니다.</li>
  <li><b>지우기</b> — ‘지우기’ 버튼, <b>Backspace</b> 또는 <b>Delete</b> 키로 선택한 칸을 비웁니다.</li>
  <li><b>이동</b> — 키보드 화살표(← ↑ ↓ →)로 선택 칸을 옮길 수 있습니다.</li>
  <li><b>되돌리기</b> — ‘되돌리기’ 버튼 또는 <b>Ctrl+Z</b>로 이전 입력을 취소합니다.</li>
</ol>
"""),
]
FAQ["sudoku"] = [
    ("메모(연필) 모드는 어떻게 쓰나요?", "‘메모(연필)’ 버튼을 켜면 숫자를 눌렀을 때 칸에 정답 대신 작은 후보 숫자가 표시됩니다. 후보를 다시 누르면 지울 수 있고, 해당 칸에 정답 숫자를 넣으면 그 칸의 메모가 지워지며 같은 행·열·박스의 메모에서도 그 숫자가 자동으로 제거됩니다."),
    ("실수 체크는 무엇을 하나요?", "켜져 있으면 정답이 아닌 숫자를 입력했을 때 칸이 빨간색으로 표시되고 실수 횟수가 1회 올라갑니다. 숫자를 지우거나 고치면 표시가 사라집니다. 연습할 때는 끄고 자유롭게 시험해 봐도 됩니다."),
    ("오늘의 퍼즐은 정말 매일 같은 문제인가요?", "네. 날짜 문자열을 시드로 삼아 퍼즐을 만들기 때문에 같은 날에는 어느 기기에서 접속해도 같은 퍼즐이 나옵니다. 모든 퍼즐은 해답이 하나뿐인지 검증한 뒤 출제됩니다."),
    ("퍼즐은 어떻게 만드나요?", "완성된 9×9 해답을 무작위로 만든 뒤, 숫자를 하나씩 지워 가며 해답이 유일하게 남는 경우에만 지웁니다. 이 과정을 반복해 목표 난이도의 힌트 개수에 맞춘 퍼즐을 만듭니다. 모든 계산은 브라우저 안에서 이루어집니다."),
    ("스도쿠 기록도 저장되나요?", "네. 승리 횟수와 난이도별 최고 기록이 브라우저 로컬 저장소에 저장됩니다. 진행 중인 퍼즐은 페이지를 새로 고치면 초기화된다는 점을 참고하세요."),
    ("키보드로만 풀 수 있나요?", "네. 화살표 키로 칸을 이동하고 1~9로 숫자를 입력하며, Backspace/Delete로 지우고, N으로 메모 모드를 전환하고, Ctrl+Z로 되돌릴 수 있습니다."),
    ("힌트 버튼은 무엇을 알려 주나요?", "‘💡 힌트’를 누르면 행·열·3×3 박스를 소거해 들어갈 숫자가 하나뿐인 칸(단독 후보)이나, 어느 행·열·박스에서 한 번만 들어갈 수 있는 숫자(숨은 단독 후보)를 찾아 칸을 강조하고 말풍선에 ‘이 행과 열, 3×3 박스를 소거하면 들어갈 수 있는 숫자가 1개뿐이에요 (단독 후보).’ 같은 이유를 표시합니다. 단독 후보가 없으면 후보가 가장 적은 칸을 안내합니다."),
]


GUIDE["minesweeper"] = [
    ("🧭", "지뢰찾기 규칙", """
<p>지뢰찾기는 보드에 숨어 있는 지뢰를 피해 <b>지뢰가 없는 모든 칸</b>을 여는 추리 게임입니다. 열린 칸에 표시되는 숫자는 그 칸 주변 8칸에 있는 지뢰의 개수를 알려 줍니다.</p>
<h3>기본 규칙</h3>
<ol class="guide-steps">
  <li><b>첫 클릭은 항상 안전합니다.</b> 첫 번째로 누른 칸과 그 주변 8칸에는 지뢰가 배치되지 않습니다.</li>
  <li>숫자가 없는 빈칸을 열면 주변의 빈칸과 숫자 칸이 자동으로 연쇄해서 열립니다.</li>
  <li><b>지뢰가 있는 칸</b>을 열면 그 자리에서 게임이 끝납니다.</li>
  <li>지뢰가 의심되는 칸에는 <b>깃발</b>을 꽂아 표시할 수 있습니다. 남은 지뢰 수는 ‘지뢰 − 깃발’로 표시됩니다.</li>
  <li>지뢰를 제외한 모든 칸을 열면 승리합니다. 승리하면 남은 지뢰에 자동으로 깃발이 표시됩니다.</li>
</ol>
<h3>난이도</h3>
<ul class="tip-list">
  <li><b>초급</b> — 9×9, 지뢰 10개. 처음 시작하기 좋습니다.</li>
  <li><b>중급</b> — 16×16, 지뢰 40개. 추리의 재미가 본격적으로 살아납니다.</li>
  <li><b>고급</b> — 30×16, 지뢰 99개. 넓은 보드에서 긴 추리와 집중력을 요구합니다. 모바일(폭 720px 이하)이나 세로 화면에서는 가로로 잘리지 않도록 자동으로 <b>16열 × 30행 세로 배치</b>로 회전해 보여 줍니다.</li>
</ul>
"""),
    ("🎯", "공략 팁", """
<ul class="tip-list">
  <li><b>숫자 주변의 깃발 수를 세세요.</b> 숫자만큼 깃발이 꽂혀 있으면 그 주변의 나머지 칸은 모두 안전합니다. (열린 숫자 칸을 두 번 눌러 코드 기능으로 한 번에 열 수도 있습니다.)</li>
  <li><b>1-1 패턴</b> — 한쪽 끝의 ‘1’ 두 개가 나란히 있으면, 두 번째 1 옆의 칸은 안전합니다.</li>
  <li><b>1-2 패턴</b> — ‘1’ 옆에 ‘2’가 붙어 있으면 두 번째 ‘1’과 같은 쪽 칸에 지뢰가 있습니다.</li>
  <li><b>가장자리와 모서리</b> — 주변 칸이 적은 곳은 숫자만으로 확정하기 쉬우니, 가장자리부터 차례대로 추리해 나가세요.</li>
  <li><b>확실할 때만 깃발</b>을 꽂으세요. 추측으로 깃발을 꽂으면 남은 지뢰 수가 어긋나 추리가 꼬일 수 있습니다.</li>
  <li><b>추측을 줄이세요.</b> 확정할 수 있는 칸을 모두 열고 나서도 막히면 다른 곳에서 새 정보를 얻은 뒤 돌아오세요.</li>
</ul>
"""),
    ("🖱️", "조작 방법", """
<ol class="guide-steps">
  <li><b>왼쪽 클릭(또는 탭)</b> — 칸을 엽니다.</li>
  <li><b>오른쪽 클릭</b> — 깃발을 꽂거나 해제합니다. (PC)</li>
  <li><b>깃발 모드</b> — 스마트폰에서는 ‘🚩 깃발 모드’ 단추를 켜고 칸을 누르면 깃발을 꽂고 해제합니다. 깃발 모드가 꺼져 있으면 칸을 누를 때 열립니다.</li>
  <li><b>두 번 누르기</b> — 이미 열린 숫자 칸을 두 번 누르면 주변 깃발 수가 숫자와 같을 때 나머지 주변 칸을 한 번에 엽니다.</li>
  <li><b>새 게임</b> — 웃는 얼굴 단추(🙂)를 누르면 같은 난이도로 다시 시작합니다.</li>
</ol>
"""),
]
FAQ["minesweeper"] = [
    ("첫 클릭이 정말 안전한가요?", "네. 첫 번째로 누른 칸과 그 주변 8칸을 제외한 곳에서만 지뢰를 배치하므로 첫 클릭으로 지뢰를 밟거나 첫 클릭 직후 빈칸이 열리지 않는 일이 없습니다."),
    ("깃발 모드는 무엇인가요?", "스마트폰처럼 오른쪽 클릭이 어려운 기기를 위한 기능입니다. ‘🚩 깃발 모드’를 켜면 칸을 누를 때 깃발이 꽂히고 다시 누르면 해제됩니다. 게임을 새로 시작해도 깃발 모드 설정은 유지됩니다."),
    ("남은 지뢰 수가 −로 표시될 수 있나요?", "깃발을 지뢰 개수보다 많이 꽂으면 음수가 표시됩니다. 깃발은 추측을 돕기 위한 표시일 뿐이므로, 잘못 꽂은 깃발은 다시 눌러 해제하면 됩니다."),
    ("숫자 칸을 두 번 누르면 어떻게 되나요?", "주변에 꽂힌 깃발의 수가 그 숫자와 정확히 같으면, 깃발이 없는 주변 칸들을 한 번에 열어 줍니다. 이를 ‘코드(Chord)’ 기능이라고 합니다. 깃발이 틀린 곳에 꽂혀 있었다면 지뢰를 밟을 수 있으니 주의하세요."),
    ("고급 난이도는 화면이 작은 기기에서도 되나요?", "네. 고급(30×16) 보드는 가로로 스크롤해서 볼 수 있습니다. PC에서는 한 화면에 최대한 크게 보이도록 자동으로 셀 크기를 조정합니다."),
    ("기록은 어디에 저장되나요?", "승리 횟수와 난이도별 최고 기록이 브라우저의 로컬 저장소에 저장됩니다. 서버로 전송되지 않으며 브라우저 데이터를 지우면 사라집니다."),
    ("힌트 버튼은 어떤 칸을 알려 주나요?", "‘💡 힌트’를 누르면 열린 숫자의 주변 깃발 수와 남은 빈 칸 수가 일치해 안전이 확정된 칸(‘주변 숫자의 깃발 수와 남은 빈 칸이 일치해 안전이 확정된 칸이에요.’)이나, 남은 칸이 모두 지뢰가 확실한 칸을 찾아 강조하고 말풍선으로 이유를 알려 줍니다. 첫 클릭 전에는 ‘첫 클릭은 항상 안전해요’를 안내합니다."),
]


GUIDE["mahjong"] = [
    ("🧭", "마작 솔리테어 규칙", """
<p>마작 솔리테어는 <b>144장의 마작패</b>가 여러 층으로 쌓인 판에서, <b>열린 패 두 장</b>이 짝이 맞으면 차례로 제거해 판을 모두 비우는 퍼즐입니다. 타일을 맞추는 ‘메모리’ 게임과 달리 모든 패가 처음부터 앞면으로 보이며, 규칙은 간단하지만 어떤 패부터 빼야 막히지 않는지가 승부를 가릅니다.</p>
<h3>패의 구성 (144장)</h3>
<ul class="tip-list">
  <li><b>만수(萬子) 1~9 · 통수(筒子) 1~9 · 삭수(索子) 1~9</b> — 27종이 각 4장씩(108장). 같은 숫자·같은 무늬의 패 두 장을 맞춥니다.</li>
  <li><b>바람패 4종</b> — 동(東)·남(南)·서(西)·북(北)이 각 4장씩(16장).</li>
  <li><b>삼원패 3종</b> — 홍삼(中)·녹삼(發)·백삼(白)이 각 4장씩(12장).</li>
  <li><b>화패 4장(매·난·국·죽)과 계절패 4장(봄·여름·가을·겨울)</b> — 각 1장씩(8장). 화패는 다른 화패끼리, 계절패는 다른 계절패끼리 서로 짝이 됩니다.</li>
</ul>
<h3>열린 패의 조건</h3>
<ol class="guide-steps">
  <li><b>위가 덮여 있지 않을 것</b> — 바로 위(또는 그 위층)에 겹쳐 놓인 패가 있으면 막힌 패입니다.</li>
  <li><b>왼쪽 또는 오른쪽이 열려 있을 것</b> — 같은 층에서 바로 왼쪽과 오른쪽이 <b>둘 다</b> 다른 패로 막혀 있으면 고를 수 없습니다. 한쪽이라도 비어 있으면 열린 패입니다.</li>
  <li>열린 패 두 장이 <b>같은 패</b>(또는 같은 무리의 화패·계절패)이면 두 장을 제거합니다.</li>
  <li>144장을 모두 제거하면 승리합니다. 이 사이트의 모든 판은 <b>해법이 존재하는 배치</b>만 생성됩니다.</li>
</ol>
"""),
    ("🎯", "공략 팁", """
<ul class="tip-list">
  <li><b>높은 층부터</b> — 위층 패를 먼저 치우면 아래층 패의 위를 덮고 있는 패가 빠져 열린 패가 쉽게 늘어납니다.</li>
  <li><b>가장자리·긴 줄을 살리세요</b> — 양끝이 열려 있는 긴 줄의 패는 서로를 막지 않아 고를 수 있는 선택지가 많습니다.</li>
  <li><b>같은 패 4장의 짝을 골라 쓰세요.</b> 한쪽 짝을 먼저 없애고 남은 두 장이 서로 막히지 않는지도 확인하세요.</li>
  <li><b>화패·계절패는 아껴 두세요.</b> 화패(4장)와 계절패(4장)는 서로 짝이 되므로, 어느 쪽이 열리든 남은 두 장을 정리하기 쉬운 히든 카드입니다.</li>
  <li><b>중앙 기둥은 마지막에</b> — 거북이·피라미드는 가운데 탑이 높습니다. 탑을 먼저 허물면 아래층이 드러나 한결 쉬워집니다.</li>
  <li><b>막혔을 때</b> — 💡 힌트로 가능한 쌍을 확인하거나, ↶ 되돌리기로 이전 상태로 돌아가세요. 그래도 안 되면 🔀 섞기로 <b>남은 패만</b> 다시 풀 수 있는 배치로 바꿀 수 있습니다.</li>
</ul>
"""),
    ("🖱️", "조작 방법 · 레이아웃", """
<ol class="guide-steps">
  <li><b>패 두 장 고르기</b> — 밝게 빛나는 열린 패를 클릭(탭)하고, 같은 패 한 장을 더 클릭하면 두 패가 사라집니다. 첫 번째 패를 고르면 짝이 되는 열린 패가 초록빛으로 표시됩니다.</li>
  <li><b>열린 패 강조</b> — 상단 ‘✨ 열린 패 강조’를 켜면 지금 고를 수 있는 패만 밝게, 막힌 패는 살짝 어둡게 표시합니다. 끄면 모든 패가 같은 밝기로 보입니다.</li>
  <li><b>힌트</b> — ‘💡 힌트’를 누르면 지금 바로 맞출 수 있는 두 패가 반짝입니다.</li>
  <li><b>되돌리기</b> — 제거한 패를 몇 번이든 되돌릴 수 있습니다. (<b>Ctrl+Z</b>, 모바일에서는 ‘⋯’ 안의 ↶ 되돌리기)</li>
  <li><b>섞기</b> — ‘🔀 섞기’는 남은 패만 다시 섞어 <b>항상 풀 수 있는 배치</b>로 재구성합니다. 섞기도 되돌리기로 취소할 수 있습니다.</li>
  <li><b>레이아웃 3종</b> — ‘거북이(144패 기본)’, ‘성(Fortress)’, ‘피라미드(Pyramid)’ 단추로 판 모양을 바꿉니다. 같은 게임 번호로 새 판이 시작됩니다.</li>
  <li><b>게임 번호 · 오늘의 도전</b> — 1~1,000,000 사이의 번호를 넣으면 같은 번호에서 항상 같은 패 배치가 나옵니다. ‘오늘의 도전’은 매일 자정에 새로 정해지는 공용 번호입니다.</li>
</ol>
<p class="note-text">승리 횟수·연승·최고 기록·오늘의 도전 완료 여부는 이 브라우저의 로컬 저장소에만 저장됩니다.</p>
"""),
]
FAQ["mahjong"] = [
    ("어떤 패 두 장을 맞출 수 있나요?", "같은 모양의 패 두 장(예: 만수 3과 만수 3, 동풍과 동풍)을 맞출 수 있습니다. 화패(매·난·국·죽)는 화패끼리, 계절패(봄·여름·가을·겨울)는 계절패끼리 내용이 달라도 서로 짝이 됩니다."),
    ("‘열린 패’는 무슨 뜻인가요?", "위에 다른 패가 덮여 있지 않고, 같은 층에서 바로 왼쪽과 오른쪽이 둘 다 막혀 있지 않은 패입니다. 즉 한쪽 옆면이라도 비어 있으면 열린 패입니다. 밝게 빛나는 패가 지금 고를 수 있는 열린 패입니다."),
    ("모든 판이 정말 풀 수 있나요?", "네. 빈 판에서 패를 놓는 대신, 제거 가능한 두 패를 차례로 비워 나가는 역산 방식으로 72쌍의 제거 순서를 먼저 정하고 그 순서대로 패 종류를 배정하기 때문에 모든 판에 해법이 존재합니다. 게임 번호가 같으면 같은 레이아웃에서 항상 같은 판이 나오며, 오늘의 도전도 같은 방식으로 매일 공용 번호를 만듭니다."),
    ("힌트는 무엇을 알려 주나요?", "지금 제거할 수 있는 쌍 중 윗층 패를 우선으로 골라 두 패를 반짝이며 보여 주고, ‘윗층을 누르고 있거나 좌우가 열려 다음 패들을 풀어주는 우선 패예요.’ 같은 한 줄 전략 이유를 말풍선으로 함께 알려 줍니다."),
    ("막혔을 때는 어떻게 하나요?", "‘💡 힌트’로 지금 맞출 수 있는 쌍을 확인하거나, ‘↶ 되돌리기’로 이전 상태로 돌아가세요. 그때도 선택지가 없다면 ‘🔀 섞기’를 누르세요. 섞기는 남은 패만 다시 배치하며, 바뀐 배치도 항상 풀 수 있도록 재구성됩니다. 섞기 자체도 되돌리기로 취소할 수 있습니다."),
    ("레이아웃은 무엇이 다른가요?", "‘거북이’는 가장 널리 쓰이는 144패 클래식 판(87+36+16+4+1), ‘성’은 12×8 아래층(96패) 위에 8×6 성벽(48패)이 올라간 2층 판, ‘피라미드’는 9×8부터 3×2까지 계단을 쌓고 반 칸 어긋난 2×2 꼭대기를 올린 5층 판입니다. 세 레이아웃 모두 144패입니다."),
    ("기록은 어디에 저장되나요?", "승리 횟수·연승·최고 기록·최근 플레이·오늘의 도전 완료 여부는 서버가 아니라 지금 사용 중인 브라우저의 로컬 저장소(localStorage)에만 저장됩니다. 브라우저의 사이트 데이터를 지우면 기록도 함께 사라집니다."),
    ("큰 글씨 모드와 집중 사운드는 어디에서 켜나요?", "툴바의 ‘⚙️ 화면·테마’에서 큰 글씨 모드, 테이블 테마 4종(클래식 그린·미드나잇 네이비·원목 우드·미니멀 화이트), 집중 사운드(빗소리·화이트노이즈)를 켜고 끌 수 있습니다. 설정은 이 브라우저에 저장됩니다."),
]


GUIDE["shisensho"] = [
    ("🧭", "사천성 규칙", """
<p>사천성은 <b>144장의 전통 마작패</b>를 격자에 펼쳐 놓고, <b>같은 패 두 장</b>을 보드 위 빈 칸만 지나는 선으로 이어 모든 패를 없애는 퍼즐입니다. 선은 <b>두 번까지 꺾을 수 있고</b>(직선 · 1번 꺾임 · 2번 꺾임), 보드 테두리 바깥의 <b>외곽 1칸 여백</b>을 통해서도 연결할 수 있습니다.</p>
<h3>패의 구성 (144장)</h3>
<ul class="tip-list">
  <li><b>만수(萬子) 1~9 · 통수(筒子) 1~9 · 삭수(索子) 1~9</b> — 27종이 각 4장(108장). 같은 숫자·같은 무늬 두 장을 맞춥니다.</li>
  <li><b>바람패 4종 · 삼원패 3종</b> — 동·남·서·북, 홍삼(中)·녹삼(發)·백삼(白)이 각 4장(28장).</li>
  <li><b>화패 4장(매·난·국·죽)과 계절패 4장(봄·여름·가을·겨울)</b> — 화패는 다른 화패끼리, 계절패는 다른 계절패끼리 서로 짝이 됩니다.</li>
  <li>짝 무리는 34종 기본 패 + 화패·계절패 2무리 = <b>36종 무리 × 4장</b>입니다.</li>
</ul>
<h3>연결(꺾은선) 규칙</h3>
<ol class="guide-steps">
  <li><b>직선(0번 꺾임)</b> — 같은 줄이나 같은 열에 있으면서 사이가 모두 빈 칸이면 바로 지워집니다.</li>
  <li><b>1번 꺾임</b> — 빈 칸 하나를 모서리로 삼아 ㄱ자 또는 ┛자로 이어집니다.</li>
  <li><b>2번 꺾임</b> — 세로-가로-세로 또는 가로-세로-가로로 빈 칸을 두 번 꺾어 지나갑니다. 보드 바깥 여백으로 돌아가는 경로도 가능합니다.</li>
  <li>경로 중간에 다른 패가 있으면 그 길로는 연결할 수 없습니다. 3번 이상 꺾어야 만나는 패는 지울 수 없습니다.</li>
  <li>144장을 모두 제거하면 클리어 — 이 사이트의 모든 판은 <b>해법이 존재하는 배치</b>만 생성됩니다.</li>
</ol>
"""),
    ("🎯", "공략 팁", """
<ul class="tip-list">
  <li><b>바깥쪽 패부터</b> — 가장자리 패는 외곽 여백으로 바로 이어지기 쉬워 초반 선택지가 됩니다.</li>
  <li><b>직선·1번 꺾임을 우선</b> — 험하게 2번 꺾는 것보다 짧은 경로로 지우는 편이 빈 길을 많이 남깁니다.</li>
  <li><b>가운데를 비워 통로를 만드세요</b> — 중앙의 패를 지울 수 있는 직선 통로가 생기면 사방의 패가 서로 이어지기 쉬워집니다.</li>
  <li><b>같은 패 4장을 활용</b> — 한 종류에 4장이 있으니 안쪽 두 장이 막혀 있으면 바깥쪽 짝부터 지워 길을 열어 보세요.</li>
  <li><b>화패·계절패는 서로 짝</b> — 매·난·국·죽은 화패끼리, 봄·여름·가을·겨울은 계절패끼리 맞습니다.</li>
  <li><b>막혔을 때</b> — 💡 힌트로 지금 이을 수 있는 쌍과 꺾임 수·이유를 확인하거나, ↶ 되돌리기로 이전 상태로 돌아가세요. 그래도 안 되면 🔀 섞기로 <b>남은 패만</b> 다시 풀 수 있는 배치로 바꿀 수 있습니다.</li>
</ul>
"""),
    ("🖱️", "조작 방법 · 꺾은선 연결", """
<ol class="guide-steps">
  <li><b>패 두 장 고르기</b> — 같은 패 한 장을 클릭(탭)하고 다른 한 장을 클릭하면 두 패를 잇는 <b>꺾은선 빔</b>이 번짝 그려진 뒤 두 패가 팝·페이드로 사라집니다.</li>
  <li><b>힌트</b> — ‘💡 힌트’를 누르면 지금 이을 수 있는 쌍 두 장을 반짝이며 보여 주고, 연결 경로를 점선으로 미리 보여 주며, 말풍선에 <b>몇 번 꺾는 연결인지·왜 좋은 수인지</b>를 알려 줍니다. (예: ‘직선 또는 1번 꺾임으로 바로 지워 막힌 길을 여는 쌍이에요’)</li>
  <li><b>되돌리기</b> — 제거한 패나 섞은 배치를 몇 번이든 되돌릴 수 있습니다. (<b>Ctrl+Z</b>)</li>
  <li><b>섞기</b> — ‘🔀 섞기’는 남은 패만 다시 섞어 <b>항상 풀 수 있는 배치</b>로 재구성합니다. 섞기도 되돌리기로 취소할 수 있습니다.</li>
  <li><b>판 모양</b> — 컴퓨터에서는 가로 18×8, 모바일(가로 720px 이하)에서는 세로 9×16 격자로 자동 전환되어 좁은 화면에 꼭 맞습니다.</li>
  <li><b>게임 번호 · 오늘의 도전</b> — 1~1,000,000 사이의 번호를 넣으면 같은 번호에서 항상 같은 패 배치가 나옵니다. ‘오늘의 도전’은 매일 자정에 새로 정해지는 공용 번호입니다.</li>
  <li><b>큰 글씨 · 테마 · 사운드</b> — ‘⚙️ 화면·테마’에서 큰 글씨 모드, 테이블 테마 4종, 집중 사운드를 켜고 끌 수 있습니다.</li>
</ol>
<p class="note-text">승리 횟수·연승·최고 기록·오늘의 도전 완료 여부는 이 브라우저의 로컬 저장소에만 저장됩니다.</p>
"""),
]
FAQ["shisensho"] = [
    ("사천성은 어떤 규칙의 게임인가요?", "144장의 마작패를 격자에 펼쳐 놓고 같은 패 두 장을 빈 길로 이어 제거하는 퍼즐입니다. 선은 직선·1번 꺾임·2번 꺾임(최대 2회 꺾기)까지 가능하며, 보드 테두리 바깥의 외곽 여백을 지나는 연결도 허용됩니다."),
    ("왜 점선 경로와 빔이 보이다가 패가 사라지나요?", "두 패가 연결되면 그 경로를 따라 잠시 꺾은선 빔이 번짝 그려지고, 곧 두 패가 팝 애니메이션과 함께 사라집니다. 힌트를 누르면 추천 쌍의 연결 경로를 점선으로 미리 보여 줍니다."),
    ("모든 판이 정말 팔 수 있나요?", "네. 빈 판에서 패를 채우는 대신, 판에서 제거 가능한 두 칸을 차례로 비워 나가는 역산 방식으로 72쌍의 제거 순서를 먼저 정하고 그 순서대로 패 종류를 배정합니다. 그래서 모든 판에 해법이 존재합니다. 게임 번호가 같으면 같은 판 모양에서 항상 같은 배치가 나옵니다."),
    ("힌트는 무엇을 알려 주나요?", "지금 이을 수 있는 쌍 중에서 꺾임 횟수가 적고, 그 쌍을 지웠을 때 이을 수 있는 쌍이 가장 많이 늘어나는 수를 골라 두 패를 반짝이고 점선 경로로 보여 주며, ‘1번 꺾임으로 바로 지워 막힌 길을 여는 쌍이에요’ 같은 이유를 말풍선으로 알려 줍니다."),
    ("막혔을 때는 어떻게 하나요?", "‘💡 힌트’로 지금 이을 수 있는 쌍을 확인하거나 ‘↶ 되돌리기’로 이전 상태로 돌아가세요. 그래도 선택지가 없다면 ‘🔀 섞기’를 누르세요. 섞기는 남은 패만 다시 배치하며, 바뀐 배치도 항상 풀 수 있도록 재구성됩니다. 섞기 자체도 되돌리기로 취소할 수 있습니다."),
    ("모바일에서 판 모양은 어떻게 되나요?", "컴퓨터에서는 가로 18×8 격자, 모바일(720px 이하)에서는 세로 9×16 격자로 자동 전환됩니다. 두 판 모두 144장이며, 화면 폭에 맞춰 타일 크기가 자동으로 조절되어 가로 스크롤이 생기지 않습니다."),
    ("기록은 어디에 저장되나요?", "승리 횟수·연승·최고 기록·최근 플레이·오늘의 도전 완료 여부는 서버가 아니라 지금 사용 중인 브라우저의 로컬 저장소(localStorage)에만 저장됩니다. 브라우저의 사이트 데이터를 지우면 기록도 함께 사라집니다."),
]


GUIDE["gomoku"] = [
    ("🧭", "오목 규칙 · 렌주룰", """
<p>오목은 <b>15×15 바둑판</b>의 교차점에 흑돌과 백돌을 번갈아 놓으며, 가로·세로·대각선으로 <b>5개의 돌을 먼저 이은 편</b>이 이기는 클래식 보드 게임입니다. 화점(星)은 5개(모서리 4곳과 천원)에 표시되어 있습니다.</p>
<h3>기본 규칙</h3>
<ol class="guide-steps">
  <li>흑이 먼저 두고, 두 사람(또는 플레이어와 AI)이 번갈아 가며 빈 교차점에 돌을 하나씩 놓습니다.</li>
  <li>가로·세로·대각선 중 어느 방향이든 내 돌이 <b>5개 이상 이어지면</b> 승리합니다. (기본: 자유 오목)</li>
  <li>판이 225칸 모두 차도록 5목이 나오지 않으면 무승부입니다.</li>
  <li><b>무르기</b> — 잘못 두었다면 언제든 되돌릴 수 있습니다. AI 대전에서는 <b>내 수와 AI의 응수를 함께</b> 무릅니다.</li>
</ol>
<h3>렌주룰 금수 옵션</h3>
<ul class="tip-list">
  <li>툴바의 ‘금수(렌주룰)’를 켜면 <b>흑에게만</b> 금수가 적용됩니다. 백은 제한이 없습니다.</li>
  <li><b>3-3(이중 삼)</b> — 한 수로 열린 3을 두 개 만드는 자리</li>
  <li><b>4-4(이중 사)</b> — 한 수로 4목을 두 개 만드는 자리</li>
  <li><b>장목(長目)</b> — 흑이 6목 이상을 이어 만드는 자리 (흑의 승리는 정확히 5목)</li>
  <li>금수 자리를 누르면 돌이 놓이지 않고 이유를 말해 줍니다. 백·AI(흑)도 같은 규칙을 지킵니다.</li>
</ul>
"""),
    ("🎯", "공략 팁 · AI 대전", """
<ul class="tip-list">
  <li><b>초급·중급·고급</b> — 초급은 공격 위주로 두며 가끔 위협을 놓칩니다. 중급은 4목·열린 3을 차단하고, 고급은 상대의 응수와 내 후속수를 함께 견주는 3수 탐색으로 더 영리하게 둡니다.</li>
  <li><b>상대의 4목은 반드시 막고</b>, 상대가 열린 3을 만들면 미리 막거나 나의 4목으로 역공하세요.</li>
  <li><b>열린 3 · 이중 위협</b> — 상대가 막아도 한쪽은 열려 있는 ‘열린 4’나 두 개의 4목(4-4)을 만들면 승리로 이어집니다.</li>
  <li><b>2인 대전</b> — 같은 기기에서 번갈아 두는 모드입니다. 흑·백 선택과 AI 난이도는 2인 대전에서도 다시 AI 대전으로 돌아갈 때 유지됩니다.</li>
  <li><b>금수(렌주룰)</b>는 흑의 강한 첫 수를 제한해 백의 반격 여지를 남기는 공식 규칙입니다. 초보전에서는 끄고 해도 편합니다.</li>
  <li>💡 <b>힌트</b>를 누르면 고급 AI가 추천하는 자리와 그 이유를 말풍선으로 알려 줍니다.</li>
</ul>
"""),
    ("🖱️", "조작 방법 · 모드 설정", """
<ol class="guide-steps">
  <li><b>착수</b> — 빈 교차점을 클릭(탭)하면 현재 차례의 돌이 놓이고, 찰진 바둑알 소리와 함께 마지막 착수 위치에 빨간 점이 표시됩니다.</li>
  <li><b>두 번 탭 확인</b> — ‘👆 두 번 탭 확인’을 켜면 한 번 누를 때 미리보기 돌만 보이고, 같은 자리를 다시 누르면 착수합니다. 손가락 오터치가 걱정될 때 켜 보세요.</li>
  <li><b>모드 · 난이도 · 돌 색</b> — 툴바에서 ‘AI 대전 / 2인 대전’, ‘초급 / 중급 / 고급’, ‘흑 선공 / 백 후공’을 고를 수 있습니다. 돌 색을 바꾸면 같은 설정으로 새 대국이 시작됩니다.</li>
  <li><b>오늘의 대결</b> — 매일 같은 조건(AI 중급 · 플레이어 흑 선공)으로 겨루는 오늘의 한 판입니다. 이기면 오늘의 대결 완료로 기록됩니다.</li>
  <li><b>렌주룰 금수 · 좌표 · 큰 글씨</b> — ‘금수(렌주룰)’ 틀기, ‘🔤 좌표’ 표시, ‘⚙️ 화면·테마’의 큰 글씨 모드(좌표 고대면 확대)·테이블 테마 4종을 제공합니다.</li>
  <li><b>무르기</b> — ‘↶ 무르기’는 AI대전에서 내 수와 AI 수를 함께 되돌립니다. (<b>Ctrl+Z</b>)</li>
</ol>
<p class="note-text">승리·패배·최고 기록·오늘의 대결 완료 여부는 이 브라우저의 로컬 저장소에만 저장됩니다.</p>
"""),
]
FAQ["gomoku"] = [
    ("AI 대전 난이도는 어떻게 다른가요?", "초급은 공격 성하를 중심으로 두고 가끔 상대의 위협을 놓칩니다. 중급은 5목 완성·4목·열린 3을 차단하며 1수 위협 계산으로 둡니다. 고급은 상대의 최선 응수와 내 후속수까지 견주는 3수 미니맥스 탐색과 이중 위협 차단으로 더 영리하게 둡니다."),
    ("렌주룰 금수는 무엇인가요?", "공식 렌주 규칙에서 흑에게만 적용되는 반칙입니다. 한 수로 열린 3을 두 개 만들면 3-3, 4목을 두 개 만들면 4-4, 6목 이상을 이으면 장목이 되어 흑은 그 자리에 둘 수 없습니다. 이 사이트는 기본적으로 자율 오목(금수 없음)이며, ‘금수(렌주룰)’ 버튼으로 켜고 끌 수 있습니다."),
    ("흑과 백을 바꿔서 둘 수 있나요?", "네. 툴바의 ‘흑 선공 / 백 후공’에서 고를 수 있습니다. 백을 고르면 AI(흑)가 먼저 첫 수를 둔 뒤 플레이어가 응수합니다. 2인 대전에서는 흑부터 번갈아 둡니다."),
    ("무르기는 어떻게 동작하나요?", "AI 대전에서는 내 최근 한 수와 그에 대한 AI의 응수를 함께 되돌리고 다시 내 차례로 돌아갑니다. 2인 대전에서는 직전 한 수만 되돌립니다."),
    ("힌트는 무엇을 알려 주나요?", "고급 AI 분석으로 지금 가장 좋은 자리 하나를 골라 청록색 고리로 표시하고, ‘상대의 열린 3을 막으면서 동시에 내 3줄을 잇는 자리예요’ 같은 이유를 말풍선으로 알려 줍니다."),
    ("마지막 착수와 5목은 어떻게 표시되나요?", "마지막으로 놓은 돌 중앙에 빨간 점이 표시되고, 5목이 완성되면 그 5개의 돌이 금빛으로 반짝입니다. 승리하면 색종이 연출과 함께 결과 모달(수·시간·점수·전적)이 뜨고, 보드의 ‘🔄 한 게임 더’ 배너로 바로 새 대국을 시작할 수 있습니다."),
    ("기록은 어디에 저장되나요?", "AI 대전의 승리·패배 횟수, 최고 기록, 최근 플레이, 오늘의 대결 완료 여부는 서버가 아니라 지금 사용 중인 브라우저의 로컬 저장소(localStorage)에만 저장됩니다."),
]


# ---------------------------------------------------------------------------
# 게임별 플레이 영역 HTML
# ---------------------------------------------------------------------------
BOARD_CARD = """
      <div class="board-wrap">
        <div class="board-scroll">
          <div class="game-board {cls}" id="board">
            <div class="board-inner" id="boardInner">
              <div class="top-row" id="topRow"></div>
              <div class="tableau-row" id="tabRow"></div>
            </div>
          </div>
        </div>
        <div class="game-overlay" id="overlay" hidden></div>
      </div>"""

# ---------------------------------------------------------------------------
# 화면·테마 설정 (큰 글씨 모드 · 테이블 테마 4종 · 집중 사운드)
# ---------------------------------------------------------------------------
SETTINGS_BTN = """<div class="toolbar-group tb-extra tb-settings-group">
          <button type="button" class="btn small settings-btn" id="btn-settings" aria-haspopup="true" aria-expanded="false" aria-controls="settingsPop" title="화면·테마 설정">⚙️ 화면·테마</button>
        </div>"""

SETTINGS_POP = """<div class="settings-pop" id="settingsPop" hidden role="dialog" aria-label="화면·테마 설정">
        <div class="sp-row">
          <div class="sp-label">🛡️ 큰 글씨 모드 (시니어·눈 편한 모드)</div>
          <button type="button" class="toggle-btn sp-bigfont" id="opt-bigfont" aria-pressed="false">🔠 큰 글씨 모드</button>
          <p class="sp-desc">카드 숫자·문양, 스도쿠·지뢰찾기 숫자, 마작패·사천성 패 문양, 오목 좌표를 더 크고 굵게 보여 줍니다.</p>
        </div>
        <div class="sp-row">
          <div class="sp-label">🎨 테이블 테마</div>
          <div class="theme-swatches" role="radiogroup" aria-label="테이블 테마">
            <button type="button" class="theme-swatch" data-table-theme="green" data-label="클래식 그린" role="radio" aria-checked="true"><span class="sw-dot green"></span>클래식 그린</button>
            <button type="button" class="theme-swatch" data-table-theme="navy" data-label="미드나잇 네이비" role="radio" aria-checked="false"><span class="sw-dot navy"></span>미드나잇 네이비</button>
            <button type="button" class="theme-swatch" data-table-theme="wood" data-label="원목 우드" role="radio" aria-checked="false"><span class="sw-dot wood"></span>원목 우드</button>
            <button type="button" class="theme-swatch" data-table-theme="white" data-label="미니멀 화이트" role="radio" aria-checked="false"><span class="sw-dot white"></span>미니멀 화이트</button>
          </div>
        </div>
        <div class="sp-row">
          <div class="sp-label">🎧 집중 사운드 (100% Web Audio 합성)</div>
          <div class="ambient-opts" role="radiogroup" aria-label="집중 사운드">
            <button type="button" class="ambient-opt" data-ambient="off" role="radio" aria-checked="true">끔</button>
            <button type="button" class="ambient-opt" data-ambient="rain" role="radio" aria-checked="false">🌧️ 빗소리</button>
            <button type="button" class="ambient-opt" data-ambient="noise" role="radio" aria-checked="false">🔥 화이트노이즈</button>
          </div>
          <p class="sp-desc">외부 오디오 파일 없이 합성한 앰비언트입니다. 첫 터치·클릭 후에 재생되며, 효과음과 따로 켜고 끌 수 있습니다.</p>
        </div>
      </div>"""

SOLVABLE_BADGE = '<span class="solvable-badge" id="solvable-badge" title="해법 검증을 통과한 풀리는 판만 출제합니다">✓ 풀리는 판 보장</span>'

PLAY = {}

PLAY["freecell"] = f"""
      <div class="game-toolbar">
        <div class="toolbar-group tb-primary">
          <button type="button" class="btn primary small" id="btn-new">새 게임</button>
          <button type="button" class="btn small" id="btn-undo">↶ 되돌리기</button>
          <button type="button" class="btn small" id="btn-hint">💡 힌트</button>
          <button type="button" class="btn small ghost tb-more" id="btn-tb-more" aria-expanded="false" aria-label="더 많은 조작 보기" title="더 많은 조작">⋯</button>
        </div>
        <div class="toolbar-group tb-extra">
          <button type="button" class="btn small" id="btn-daily">오늘의 도전</button>
          <button type="button" class="btn small" id="btn-auto">⚡ 자동 완성</button>
          <button type="button" class="toggle-btn onetap-toggle" id="btn-onetap" aria-pressed="true" title="카드를 한 번만 탭하면 알맞은 곳으로 자동 이동합니다">👆 원탭 이동</button>
          <button type="button" class="btn small icon-btn sound-toggle" id="btn-sound" aria-pressed="true" aria-label="효과음 끄기" title="효과음 끄기">🔊</button>
        </div>
        <div class="toolbar-group tb-extra">
          <label class="sr-only" for="seed-input">게임 번호 (1~1,000,000)</label>
          <input class="num-input" id="seed-input" type="number" min="1" max="1000000" inputmode="numeric" placeholder="게임 번호">
          <button type="button" class="btn small ghost" id="btn-seed">번호로 시작</button>
        </div>
        {SETTINGS_BTN}
        <div class="toolbar-spacer"></div>
        <div class="toolbar-group tb-stats">
          <span class="stat-pill green tb-wide" id="stat-game">게임 #</span>
          <span class="stat-pill tb-core">이동 <b id="stat-moves">0</b></span>
          <span class="stat-pill tb-core">시간 <b id="stat-time">00:00</b></span>
          <span class="stat-pill gold tb-wide" id="stat-streak">0승 · 연승 0</span>
        </div>
      </div>
      {SETTINGS_POP}
{BOARD_CARD.format(cls='freecell')}
      <div class="status-line">{SOLVABLE_BADGE}<span class="hint-msg" id="status-msg"></span></div>
      <p class="note-text" style="margin-top:8px">프리셀 4칸에 카드를 한 장씩 임시 보관하고, 8개 캐스케이드에서 빨강·검정을 번갈아 내림차순으로 옮긴 뒤, 파운데이션에 A부터 K까지 수트별로 정리하세요.</p>"""

PLAY["klondike"] = f"""
      <div class="game-toolbar">
        <div class="toolbar-group tb-primary">
          <button type="button" class="btn primary small" id="btn-new">새 게임</button>
          <button type="button" class="btn small" id="btn-undo">↶ 되돌리기</button>
          <button type="button" class="btn small" id="btn-hint">💡 힌트</button>
          <button type="button" class="btn small ghost tb-more" id="btn-tb-more" aria-expanded="false" aria-label="더 많은 조작 보기" title="더 많은 조작">⋯</button>
        </div>
        <div class="toolbar-group tb-extra">
          <button type="button" class="btn small" id="btn-daily">오늘의 도전</button>
          <button type="button" class="btn small" id="btn-auto">⚡ 자동 완성</button>
          <button type="button" class="toggle-btn onetap-toggle" id="btn-onetap" aria-pressed="true" title="카드를 한 번만 탭하면 알맞은 곳으로 자동 이동합니다">👆 원탭 이동</button>
          <button type="button" class="btn small icon-btn sound-toggle" id="btn-sound" aria-pressed="true" aria-label="효과음 끄기" title="효과음 끄기">🔊</button>
        </div>
        <div class="toolbar-group tb-extra">
          <div class="seg" role="group" aria-label="뽑기 방식">
            <button type="button" class="seg-btn" id="btn-draw1" aria-pressed="true">1장 뽑기</button>
            <button type="button" class="seg-btn" id="btn-draw3" aria-pressed="false">3장 뽑기</button>
          </div>
        </div>
        <div class="toolbar-group tb-extra">
          <label class="sr-only" for="seed-input">게임 번호 (1~1,000,000)</label>
          <input class="num-input" id="seed-input" type="number" min="1" max="1000000" inputmode="numeric" placeholder="게임 번호">
          <button type="button" class="btn small ghost" id="btn-seed">번호로 시작</button>
        </div>
        {SETTINGS_BTN}
        <div class="toolbar-spacer"></div>
        <div class="toolbar-group tb-stats">
          <span class="stat-pill green tb-wide" id="stat-game">게임 #</span>
          <span class="stat-pill tb-core">이동 <b id="stat-moves">0</b></span>
          <span class="stat-pill tb-core">시간 <b id="stat-time">00:00</b></span>
          <span class="stat-pill gold tb-wide" id="stat-wins">0승 · 연승 0</span>
        </div>
      </div>
      {SETTINGS_POP}
{BOARD_CARD.format(cls='klondike')}
      <div class="status-line">{SOLVABLE_BADGE}<span class="hint-msg" id="status-msg"></span></div>
      <p class="note-text" style="margin-top:8px">왼쪽 위 덱을 눌러 카드를 뽑고(1장 또는 3장), 7개 열에서는 빨강·검정을 번갈아 내림차순으로 옮깁니다. 빈 열에는 K만 놓을 수 있고, 4개 파운데이션에 A부터 K까지 모으면 클리어입니다.</p>"""

PLAY["spider"] = f"""
      <div class="game-toolbar">
        <div class="toolbar-group tb-primary">
          <button type="button" class="btn primary small" id="btn-new">새 게임</button>
          <button type="button" class="btn small" id="btn-undo">↶ 되돌리기</button>
          <button type="button" class="btn small" id="btn-hint">💡 힌트</button>
          <button type="button" class="btn small ghost tb-more" id="btn-tb-more" aria-expanded="false" aria-label="더 많은 조작 보기" title="더 많은 조작">⋯</button>
        </div>
        <div class="toolbar-group tb-extra">
          <button type="button" class="btn small" id="btn-daily">오늘의 도전</button>
          <button type="button" class="toggle-btn onetap-toggle" id="btn-onetap" aria-pressed="true" title="카드를 한 번만 탭하면 알맞은 곳으로 자동 이동합니다">👆 원탭 이동</button>
          <button type="button" class="btn small icon-btn sound-toggle" id="btn-sound" aria-pressed="true" aria-label="효과음 끄기" title="효과음 끄기">🔊</button>
        </div>
        <div class="toolbar-group tb-extra">
          <div class="seg" role="group" aria-label="난이도 (수트 수)">
            <button type="button" class="seg-btn" id="btn-suit1" aria-pressed="true">1수트 쉬움</button>
            <button type="button" class="seg-btn" id="btn-suit2" aria-pressed="false">2수트 보통</button>
            <button type="button" class="seg-btn" id="btn-suit4" aria-pressed="false">4수트 어려움</button>
          </div>
        </div>
        <div class="toolbar-group tb-extra">
          <label class="sr-only" for="seed-input">게임 번호 (1~1,000,000)</label>
          <input class="num-input" id="seed-input" type="number" min="1" max="1000000" inputmode="numeric" placeholder="게임 번호">
          <button type="button" class="btn small ghost" id="btn-seed">번호로 시작</button>
        </div>
        {SETTINGS_BTN}
        <div class="toolbar-spacer"></div>
        <div class="toolbar-group tb-stats">
          <span class="stat-pill green tb-wide" id="stat-mode">1수트 (쉬움)</span>
          <span class="stat-pill green tb-wide" id="stat-game">게임 #</span>
          <span class="stat-pill tb-core">이동 <b id="stat-moves">0</b></span>
          <span class="stat-pill tb-core">시간 <b id="stat-time">00:00</b></span>
          <span class="stat-pill tb-wide">세트 <b id="stat-sets">0 / 8</b></span>
          <span class="stat-pill gold tb-wide" id="stat-wins">0승 · 연승 0</span>
        </div>
      </div>
      {SETTINGS_POP}
{BOARD_CARD.format(cls='spider')}
      <div class="status-line">{SOLVABLE_BADGE}<span class="hint-msg" id="status-msg"></span></div>
      <p class="note-text" style="margin-top:8px">같은 수트의 내림차순 묶음만 옮길 수 있으며, 놓여 있는 카드보다 1 높은 카드 위나 빈 열에 놓습니다. 덱을 누르면 10개 열에 1장씩 나누고(빈 열이 있으면 불가), 같은 수트 K→A 13장이 모이면 세트가 자동으로 완성됩니다.</p>"""

PLAY["sudoku"] = """
      <div class="game-toolbar">
        <div class="toolbar-group tb-primary">
          <div class="seg" role="group" aria-label="난이도">
            <button type="button" class="seg-btn" id="btn-easy" aria-pressed="true">쉬움</button>
            <button type="button" class="seg-btn" id="btn-medium" aria-pressed="false">보통</button>
            <button type="button" class="seg-btn" id="btn-hard" aria-pressed="false">어려움</button>
          </div>
          <button type="button" class="btn small" id="btn-hint">💡<span class="tb-hide"> 힌트</span></button>
          <button type="button" class="btn small primary" id="btn-new">새 퍼즐</button>
          <button type="button" class="btn small ghost tb-more" id="btn-tb-more" aria-expanded="false" aria-label="더 많은 조작 보기" title="더 많은 조작">⋯</button>
        </div>
        <div class="toolbar-group tb-extra">
          <button type="button" class="btn small" id="btn-daily">오늘의 퍼즐</button>
        </div>
        {SETTINGS_BTN}
      </div>
      {SETTINGS_POP}
      <div class="sudoku-layout">
        <div class="sudoku-board-card">
          <div class="sudoku-grid" id="sudokuGrid" role="grid" aria-label="스도쿠 퍼즐"></div>
          <div class="game-overlay" id="overlay" hidden></div>
        </div>
        <aside class="sudoku-side" aria-label="숫자 입력과 도구">
          <div class="sudoku-panel">
            <h3>숫자 입력</h3>
            <div class="numpad" id="numpad"></div>
            <div class="tool-toggle-row">
              <button type="button" class="toggle-btn gold" id="btn-memo" aria-pressed="false">✏️ 메모<span class="tb-hide"> (연필)</span></button>
              <button type="button" class="toggle-btn" id="btn-mistake" aria-pressed="true">✓ 실수 체크</button>
              <button type="button" class="toggle-btn" id="btn-undo">↶ 되돌리기</button>
              <button type="button" class="toggle-btn" id="btn-erase">지우기</button>
            </div>
          </div>
          <div class="sudoku-panel">
            <div class="sudoku-info-grid">
              <div class="sudoku-info"><span>난이도</span><b id="stat-level">오늘의 퍼즐</b></div>
              <div class="sudoku-info"><span>시간</span><b id="stat-time">00:00</b></div>
              <div class="sudoku-info"><span>실수</span><b id="stat-mistakes">0회</b></div>
              <div class="sudoku-info"><span>채운 칸</span><b id="stat-filled">0 / 81</b></div>
              <div class="sudoku-info"><span>승리</span><b id="stat-wins">0승</b></div>
            </div>
            <p class="sudoku-keys" style="margin-top:10px">키보드: <kbd>1</kbd>–<kbd>9</kbd> 입력 · <kbd>←</kbd><kbd>↑</kbd><kbd>↓</kbd><kbd>→</kbd> 이동 · <kbd>N</kbd> 메모 전환 · <kbd>Del</kbd> 지우기 · <kbd>Ctrl</kbd>+<kbd>Z</kbd> 되돌리기</p>
          </div>
        </aside>
      </div>
      <div class="status-line">{SOLVABLE_BADGE}<span class="hint-msg" id="status-msg"></span></div>
      <p class="note-text" style="margin-top:8px">가로 9칸, 세로 9칸, 3×3 박스마다 1부터 9까지 한 번씩 들어가도록 채우세요. 처음에 주어진 숫자는 바꿀 수 없으며, 모든 퍼즐은 해답이 하나뿐인지 검증해 출제됩니다.</p>"""

PLAY["minesweeper"] = """
      <div class="game-toolbar">
        <div class="toolbar-group tb-primary">
          <div class="seg" role="group" aria-label="난이도">
            <button type="button" class="seg-btn" id="btn-beginner" aria-pressed="true">초급 <span class="seg-dim">9×9</span></button>
            <button type="button" class="seg-btn" id="btn-intermediate" aria-pressed="false">중급 <span class="seg-dim">16×16</span></button>
            <button type="button" class="seg-btn" id="btn-expert" aria-pressed="false">고급 <span class="seg-dim">30×16</span></button>
          </div>
          <button type="button" class="btn small" id="btn-hint">💡<span class="tb-hide"> 힌트</span></button>
          <button type="button" class="toggle-btn ms-flag-toggle" id="btn-flag" aria-pressed="false">🚩 깃발<span class="tb-hide"> 모드</span></button>
          <button type="button" class="ms-face" id="ms-face" aria-label="새 게임 (같은 난이도로 다시 시작)">🙂</button>
          <button type="button" class="btn small ghost tb-more" id="btn-tb-more" aria-expanded="false" aria-label="더 많은 조작 보기" title="더 많은 조작">⋯</button>
        </div>
        {SETTINGS_BTN}
        <div class="toolbar-spacer"></div>
        <div class="toolbar-group tb-stats">
          <span class="stat-pill green tb-wide" id="stat-level">초급 9×9</span>
          <span class="stat-pill tb-core"><span class="tb-hide">남은 </span>지뢰 <b id="stat-mines">10</b></span>
          <span class="stat-pill tb-core"><span class="tb-hide">시간 </span><b id="stat-time">00:00</b></span>
          <span class="stat-pill gold tb-wide" id="stat-wins">0승 · 최고 —</span>
        </div>
      </div>
      {SETTINGS_POP}
      <div class="board-wrap ms-wrap">
        <div class="ms-scroll" id="msScroll">
          <div class="ms-board-shell">
            <div class="ms-board" id="msBoard" role="grid" aria-label="지뢰찾기 보드"></div>
          </div>
        </div>
        <div class="game-overlay" id="overlay" hidden></div>
      </div>
      <div class="status-line">{SOLVABLE_BADGE}<span class="hint-msg" id="status-msg"></span></div>
      <div class="ms-legend"><span>🖱️ 왼쪽 클릭: 칸 열기</span><span>🚩 오른쪽 클릭: 깃발</span><span>📱 모바일: 깃발 모드 켜고 탭</span><span>👆 열린 숫자 두 번 누르기: 주변 한 번에 열기</span></div>
      <p class="note-text" style="margin-top:8px">숫자는 주변 8칸에 있는 지뢰의 개수입니다. 첫 클릭(주변 8칸 포함)은 항상 안전하며, 지뢰가 없는 모든 칸을 열면 승리합니다.</p>"""


PLAY["mahjong"] = """
      <div class="game-toolbar">
        <div class="toolbar-group tb-primary">
          <button type="button" class="btn primary small" id="btn-new">새 게임</button>
          <button type="button" class="btn small" id="btn-undo">↶ 되돌리기</button>
          <button type="button" class="btn small" id="btn-hint">💡 힌트</button>
          <button type="button" class="btn small ghost tb-more" id="btn-tb-more" aria-expanded="false" aria-label="더 많은 조작 보기" title="더 많은 조작">⋯</button>
        </div>
        <div class="toolbar-group tb-extra">
          <button type="button" class="btn small" id="btn-daily">오늘의 도전</button>
          <button type="button" class="btn small" id="btn-shuffle">🔀 섞기</button>
          <div class="seg" role="group" aria-label="레이아웃">
            <button type="button" class="seg-btn" id="btn-lay-turtle" aria-pressed="true">거북이</button>
            <button type="button" class="seg-btn" id="btn-lay-fortress" aria-pressed="false">성</button>
            <button type="button" class="seg-btn" id="btn-lay-pyramid" aria-pressed="false">피라미드</button>
          </div>
        </div>
        <div class="toolbar-group tb-extra">
          <button type="button" class="toggle-btn" id="btn-hl" aria-pressed="true">✨ 열린 패 강조</button>
          <button type="button" class="toggle-btn" id="btn-same" aria-pressed="true">🎯 같은 패 표시</button>
          <button type="button" class="btn small icon-btn sound-toggle" id="btn-sound" aria-pressed="true" aria-label="효과음 끄기" title="효과음 끄기">🔊</button>
        </div>
        <div class="toolbar-group tb-extra">
          <label class="sr-only" for="seed-input">게임 번호 (1~1,000,000)</label>
          <input class="num-input" id="seed-input" type="number" min="1" max="1000000" inputmode="numeric" placeholder="게임 번호">
          <button type="button" class="btn small ghost" id="btn-seed">번호로 시작</button>
        </div>
        {SETTINGS_BTN}
        <div class="toolbar-spacer"></div>
        <div class="toolbar-group tb-stats">
          <span class="stat-pill green tb-wide" id="stat-layout">거북이 · 144패</span>
          <span class="stat-pill green tb-wide" id="stat-game">게임 #</span>
          <span class="stat-pill tb-wide">쌍 <b id="stat-pairs">0</b></span>
          <span class="stat-pill tb-core"><span class="tb-hide">남은 </span>패 <b id="stat-left">144</b></span>
          <span class="stat-pill tb-core">시간 <b id="stat-time">00:00</b></span>
          <span class="stat-pill gold tb-wide" id="stat-wins">0승 · 연승 0</span>
        </div>
      </div>
      {SETTINGS_POP}
      <div class="board-wrap mj-wrap">
        <div class="mj-scroll" id="mjScroll">
          <div class="mj-board" id="mjBoard" role="group" aria-label="마작 솔리테어 패판"></div>
        </div>
        <div class="game-overlay" id="overlay" hidden></div>
      </div>
      <div class="status-line">{SOLVABLE_BADGE}<span class="hint-msg" id="status-msg"></span><span class="mj-live" id="stat-live"></span></div>
      <div class="mj-legend"><span>🖱️ 밝게 빛나는 열린 패 두 장을 차례로 클릭</span><span>🌸 화패·계절패는 같은 무리끼리 짝</span><span>🔀 막히면 섞기 · 💡 힌트</span></div>
      <p class="note-text" style="margin-top:8px">위로 덮인 패가 없고 좌우 중 한쪽이라도 열려 있는 ‘열린 패’ 두 장이 같은 패이면 제거됩니다. 144장을 모두 제거하면 클리어 — 모든 판은 해법이 존재하는 패 배치만 생성됩니다.</p>"""


PLAY["shisensho"] = """
      <div class="game-toolbar">
        <div class="toolbar-group tb-primary">
          <button type="button" class="btn primary small" id="btn-new">새 게임</button>
          <button type="button" class="btn small" id="btn-undo">↶ 되돌리기</button>
          <button type="button" class="btn small" id="btn-hint">💡 힌트</button>
          <button type="button" class="btn small ghost tb-more" id="btn-tb-more" aria-expanded="false" aria-label="더 많은 조작 보기" title="더 많은 조작">⋯</button>
        </div>
        <div class="toolbar-group tb-extra">
          <button type="button" class="btn small" id="btn-daily">오늘의 도전</button>
          <button type="button" class="btn small" id="btn-shuffle">🔀 섞기</button>
          <button type="button" class="btn small icon-btn sound-toggle" id="btn-sound" aria-pressed="true" aria-label="효과음 끄기" title="효과음 끄기">🔊</button>
        </div>
        <div class="toolbar-group tb-extra">
          <label class="sr-only" for="seed-input">게임 번호 (1~1,000,000)</label>
          <input class="num-input" id="seed-input" type="number" min="1" max="1000000" inputmode="numeric" placeholder="게임 번호">
          <button type="button" class="btn small ghost" id="btn-seed">번호로 시작</button>
        </div>
        {SETTINGS_BTN}
        <div class="toolbar-spacer"></div>
        <div class="toolbar-group tb-stats">
          <span class="stat-pill green tb-wide" id="stat-shape">가로 18×8 · 144패</span>
          <span class="stat-pill green tb-wide" id="stat-game">게임 #</span>
          <span class="stat-pill tb-wide">쌍 <b id="stat-pairs">0</b></span>
          <span class="stat-pill tb-core"><span class="tb-hide">남은 </span>패 <b id="stat-left">144</b></span>
          <span class="stat-pill tb-core">시간 <b id="stat-time">00:00</b></span>
          <span class="stat-pill gold tb-wide" id="stat-wins">0승 · 연승 0</span>
        </div>
      </div>
      {SETTINGS_POP}
      <div class="board-wrap ss-wrap">
        <div class="ss-scroll" id="ssScroll">
          <div class="ss-board" id="ssBoard" role="group" aria-label="사천성 패판">
            <svg class="ss-beam-svg" id="ssBeam" aria-hidden="true"></svg>
          </div>
        </div>
        <div class="game-overlay" id="overlay" hidden></div>
      </div>
      <div class="status-line">{SOLVABLE_BADGE}<span class="hint-msg" id="status-msg"></span><span class="ss-live" id="stat-live"></span></div>
      <div class="ss-legend"><span>🖱️ 같은 패 두 장을 차례로 클릭 — 최대 2번 꺾임</span><span>↩ 보드 바깥 여백으로도 연결</span><span>🔀 막히면 섞기 · 💡 힌트</span></div>
      <p class="note-text" style="margin-top:8px">같은 패 두 장을 직선·1번 꺾임·2번 꺾임(최대 2회)으로 빈 칸만 지나 이으면 꺾은선 빔과 함께 사라집니다. 144장을 모두 없애면 클리어 — 모든 판은 해법이 존재하는 배치만 생성됩니다.</p>"""

PLAY["gomoku"] = """
      <div class="game-toolbar">
        <div class="toolbar-group tb-primary">
          <button type="button" class="btn primary small" id="btn-new">새 게임</button>
          <button type="button" class="btn small" id="btn-undo">↶ 무르기</button>
          <button type="button" class="btn small" id="btn-hint">💡 힌트</button>
          <button type="button" class="btn small ghost tb-more" id="btn-tb-more" aria-expanded="false" aria-label="더 많은 조작 보기" title="더 많은 조작">⋯</button>
        </div>
        <div class="toolbar-group tb-extra">
          <button type="button" class="btn small" id="btn-daily">오늘의 대결</button>
          <div class="seg" role="group" aria-label="대전 모드">
            <button type="button" class="seg-btn" id="btn-mode-ai" aria-pressed="true">AI 대전</button>
            <button type="button" class="seg-btn" id="btn-mode-two" aria-pressed="false">2인 대전</button>
          </div>
          <div class="seg" id="lvSeg" role="group" aria-label="AI 난이도">
            <button type="button" class="seg-btn" id="btn-lv-easy" aria-pressed="false">초급</button>
            <button type="button" class="seg-btn" id="btn-lv-medium" aria-pressed="true">중급</button>
            <button type="button" class="seg-btn" id="btn-lv-expert" aria-pressed="false">고급</button>
          </div>
        </div>
        <div class="toolbar-group tb-extra">
          <div class="seg" role="group" aria-label="내 돌 색">
            <button type="button" class="seg-btn" id="btn-color-black" aria-pressed="true">⚫ 흑 선공</button>
            <button type="button" class="seg-btn" id="btn-color-white" aria-pressed="false">⚪ 백 후공</button>
          </div>
          <button type="button" class="toggle-btn" id="btn-renju" aria-pressed="false">금수(렌주룰)</button>
          <button type="button" class="toggle-btn" id="btn-coords" aria-pressed="true">🔤 좌표</button>
          <button type="button" class="toggle-btn" id="btn-twotap" aria-pressed="false">👆 두 번 탭 확인</button>
          <button type="button" class="btn small icon-btn sound-toggle" id="btn-sound" aria-pressed="true" aria-label="효과음 끄기" title="효과음 끄기">🔊</button>
        </div>
        {SETTINGS_BTN}
        <div class="toolbar-spacer"></div>
        <div class="toolbar-group tb-stats">
          <span class="stat-pill green tb-wide" id="stat-mode">AI 중급 · ⚫ 흑 차례</span>
          <span class="stat-pill tb-core">수 <b id="stat-moves">0</b></span>
          <span class="stat-pill tb-core">시간 <b id="stat-time">00:00</b></span>
          <span class="stat-pill gold tb-wide" id="stat-wins">0승 0패</span>
        </div>
      </div>
      {SETTINGS_POP}
      <div class="board-wrap go-wrap" id="goWrap">
        <div class="go-frame" id="goFrame">
          <div class="go-coord go-coord-top" id="goCoordTop" aria-hidden="true"></div>
          <div class="go-coord go-coord-left" id="goCoordLeft" aria-hidden="true"></div>
          <div class="go-board" id="goBoard" role="group" aria-label="오목 바둑판 15×15">
            <svg class="go-lines" id="goLines" viewBox="0 0 15 15" preserveAspectRatio="none" aria-hidden="true"></svg>
            <div class="go-points" id="goPoints"></div>
          </div>
          <div class="go-coord go-coord-right" id="goCoordRight" aria-hidden="true"></div>
          <div class="go-coord go-coord-bottom" id="goCoordBottom" aria-hidden="true"></div>
        </div>
        <div class="game-overlay" id="overlay" hidden></div>
      </div>
      <div class="status-line"><span class="hint-msg" id="status-msg"></span></div>
      <div class="go-legend"><span>🖱️ 교차점 클릭으로 착수</span><span>⚫ 흑 선공 · ⚪ 백 후공</span><span>↶ 무르기 · 💡 힌트 · 🔄 한 게임 더</span></div>
      <p class="note-text" style="margin-top:8px">가로·세로·대각선으로 5개의 돌을 먼저 이으면 이깁니다. AI 대전(초급·중급·고급)과 2인 대전을 고를 수 있고, ‘금수(렌주룰)’를 켜면 흑은 3-3·4-4·장목을 둘 수 없습니다.</p>"""

# 일반 문자열 PLAY(스도쿠·지뢰찾기·마작·사천성·오목)에도 공통 설정 UI·배지 주입
for _k in list(PLAY.keys()):
    PLAY[_k] = (PLAY[_k].replace("{SETTINGS_BTN}", SETTINGS_BTN)
                .replace("{SETTINGS_POP}", SETTINGS_POP)
                .replace("{SOLVABLE_BADGE}", SOLVABLE_BADGE))


def build_game_page(gid):
    g = GAME_BY_ID[gid]
    group_label = "카드 게임" if g["group"] == "card" else "두뇌 퍼즐"
    main = f"""<main id="main">
    {game_head(g, group_label)}
    {tabs()}
    <section class="play-section" id="panel-play" role="tabpanel" aria-labelledby="tab-play" aria-label="{g['title']} 게임 플레이">
      <div class="wrap">{PLAY[gid]}
      </div>
    </section>
    <div class="wrap">
      <div class="article-section">
        {guide_panel(GUIDE[gid], f"<b>{g['title']}</b>의 규칙과 이기는 데 도움이 되는 공략, 조작 방법을 정리했습니다. 처음이라면 ‘게임 플레이’ 탭에서 바로 시작해 보고, 궁금할 때 이 탭을 열어 보세요.")}
        {faq_panel(FAQ[gid])}
      </div>
    </div>
  </main>"""
    return page_html(gid, g["title"], g["desc"], main, jsonld_game(g, FAQ[gid]))


# ---------------------------------------------------------------------------
# 홈 페이지
# ---------------------------------------------------------------------------
def build_home():
    cards = []
    for g in GAMES:
        chips = "".join(f'<span class="chip {cls}">{txt}</span>' for cls, txt in g["chips"][1:])
        cards.append(f"""<a class="game-card" href="{g['file']}" data-game-card="{g['id']}">
          <div class="game-card-top">
            <span class="gc-ico {g['cardIcoClass']}">{ICONS[g['ico']]}</span>
            <div><h3>{g['title']}</h3><span class="gc-sub">{g['sub']}</span></div>
          </div>
          <p>{g['cardDesc']}</p>
          <div class="game-card-meta">{chips}</div>
          <div class="game-card-foot"><span data-card-stat="{g['id']}">아직 기록 없음</span><span class="go">플레이 →</span></div>
        </a>""")
    cards_html = "\n        ".join(cards)

    faq_items = [
        ("MindDeck은 무료인가요?", "네. 8종 게임 모두 무료이며 회원가입이나 설치가 필요 없습니다. 브라우저에서 페이지만 열면 바로 플레이할 수 있습니다."),
        ("게임 기록은 어디에 저장되나요?", "승리 횟수, 연승, 최고 기록, 최근 플레이 기록은 서버가 아닌 지금 사용하는 브라우저의 로컬 저장소(localStorage)에만 저장됩니다. 다른 기기와 자동으로 동기화되지 않으며 브라우저 데이터를 지우면 함께 사라집니다."),
        ("스마트폰에서도 플레이할 수 있나요?", "네. 모바일 화면에 맞춘 레이아웃과 터치 드래그, 왼쪽 메뉴 드로어를 지원합니다. 브라우저 메뉴에서 ‘홈 화면에 추가’를 선택하면 앱처럼 전체 화면으로 실행할 수 있습니다."),
        ("오늘의 데일리 챌린지는 무엇인가요?", "매일 날짜를 기준으로 새 게임 번호가 정해지는 공용 도전입니다. 프리셀·클론다이크·스파이더·마작 솔리테어·사천성은 오늘의 번호로, 스도쿠는 오늘의 퍼즐로, 오목은 ‘오늘의 대결’(AI 중급·흑 선공)로 참여할 수 있으며, 같은 날에는 누구나 같은 문제를 풉니다."),
        ("인터넷 연결 없이도 되나요?", "한 번 방문한 뒤에는 서비스 워커가 페이지와 게임 파일을 브라우저에 저장하므로 오프라인에서도 대부분의 게임을 즐길 수 있습니다. 처음 방문할 때만 인터넷 연결이 필요합니다."),
        ("하트나 에너지 제한, 전면 동영상 광고가 있나요?", "없습니다. 전면 동영상 광고나 하트·에너지 제한 없이 원할 때 원하는 만큼 플레이할 수 있습니다. 큰 글씨 모드, 테이블 테마 4종, 빗소리·화이트노이즈 집중 사운드는 툴바의 ‘⚙️ 화면·테마’에서 켜고 끌 수 있습니다."),
        ("모든 판이 정말 풀 수 있나요?", "네. 프리셀은 해법 검증을 통과한 판만, 클론다이크·스파이더는 완성 상태에서 거꾸로 분배하고 해법을 검증한 판만 출제합니다. 스도쿠는 유일해 검증, 마작 솔리테어·사천성은 역산 방식으로 100% 풀리는 배치만 출제하며, 지뢰찾기는 첫 클릭 안전을 보장합니다. 게임 화면에 ‘✓ 풀리는 판 보장’ 배지가 표시됩니다. (오목은 AI 대전 퍼즐입니다.)"),
        ("문의는 어떻게 하나요?", f"contact.html의 문의 페이지나 이메일 {MAIL}로 보내 주세요."),
    ]
    ld = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "WebSite",
                "name": BRAND,
                "url": SITE,
                "inLanguage": "ko-KR",
                "description": DESC_SITE,
            },
            {
                "@type": "FAQPage",
                "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faq_items],
            },
        ],
    }
    main = f"""<main id="main">
    <section class="hero">
      <div class="wrap">
        <span class="hero-kicker">🃏 고전 카드 · 두뇌 게임 8종</span>
        <h1>손끝에서 바로 즐기는 <em>고전 카드·두뇌 게임</em></h1>
        <p class="hero-lead">{BRAND}은 프리셀, 클론다이크 솔리테어, 스파이더 솔리테어, 스도쿠, 지뢰찾기, 마작 솔리테어, 사천성, 오목 8종을 설치 없이 브라우저에서 바로 즐기는 무료 게임 사이트입니다. <b>전면 동영상 광고나 하트·에너지 제한 없이</b> 원할 때 원하는 만큼 즐길 수 있고, 모든 게임을 처음부터 직접 만들었으며 기록은 내 기기 브라우저에만 저장됩니다.</p>
        <div class="hero-actions">
          <a class="btn primary" href="#games">8종 게임 둘러보기</a>
          <a class="btn" href="#daily">오늘의 데일리 챌린지</a>
          <a class="btn ghost" href="#records">내 기록 보기</a>
        </div>
        <div class="hero-stats">
          <div class="hero-stat"><b>8종</b><span>카드 3종 + 두뇌 퍼즐 5종</span></div>
          <div class="hero-stat"><b>100%</b><span>무료 · 회원가입 없음</span></div>
          <div class="hero-stat"><b>0</b><span>설치 · 업로드 · 서버 저장</span></div>
          <div class="hero-stat"><b>0</b><span>전면 동영상 광고 · 하트 제한</span></div>
          <div class="hero-stat"><b>매일</b><span>오늘의 데일리 챌린지</span></div>
        </div>
      </div>
    </section>

    <section class="home-section" id="daily">
      <div class="wrap">
        <div class="daily-banner">
          <div class="daily-copy">
            <h2>오늘의 데일리 챌린지 · <span id="daily-date">오늘</span></h2>
            <p>매일 자정에 새로워지는 공용 게임 번호와 퍼즐입니다. 같은 날에는 누구나 같은 문제로 도전합니다.</p>
          </div>
          <div class="daily-links">
            <a class="daily-link" href="freecell.html" data-daily-link="freecell">프리셀 <small data-daily-num="freecell">도전</small></a>
            <a class="daily-link" href="klondike.html" data-daily-link="klondike">클론다이크 <small data-daily-num="klondike">도전</small></a>
            <a class="daily-link" href="spider.html" data-daily-link="spider">스파이더 <small data-daily-num="spider">도전</small></a>
            <a class="daily-link" href="sudoku.html" data-daily-link="sudoku">스도쿠 <small>오늘의 퍼즐</small></a>
            <a class="daily-link" href="mahjong.html" data-daily-link="mahjong">마작 <small data-daily-num="mahjong">도전</small></a>
            <a class="daily-link" href="shisensho.html" data-daily-link="shisensho">사천성 <small data-daily-num="shisensho">도전</small></a>
            <a class="daily-link" href="gomoku.html" data-daily-link="gomoku">오목 <small>오늘의 대결</small></a>
          </div>
        </div>
      </div>
    </section>

    <section class="home-section" id="games">
      <div class="wrap">
        <div class="section-head">
          <div><h2>게임 8종</h2><p>카드를 정리하는 카드 게임 3종과 논리·추리·매칭·연결·AI 대전을 즐기는 두뇌 퍼즐 5종입니다.</p></div>
        </div>
        <div class="games-grid">
        {cards_html}
        </div>
      </div>
    </section>

    <section class="home-section" id="records">
      <div class="wrap">
        <div class="section-head">
          <div><h2>내 기록</h2><p>승리 횟수·연승·최고 기록은 이 브라우저에만 저장됩니다.</p></div>
        </div>
        <div class="records-grid" id="recordsGrid"></div>
        <div class="recent-list" id="recentList" aria-live="polite"></div>
      </div>
    </section>

    <section class="home-section" id="about">
      <div class="wrap">
        <div class="section-head">
          <div><h2>{BRAND}은 이런 곳이에요</h2><p>군더더기 없이 게임에만 집중할 수 있도록 만들었습니다.</p></div>
        </div>
        <div class="info-grid">
          <div class="info-card"><h3>🃏 100% 자체 제작</h3><p>모든 카드·마작패·사천성 패 그림(SVG), 게임 규칙과 판정 로직, 스도쿠 퍼즐 생성기, 마작·사천성의 풀리는 배치 생성기, 오목 AI 엔진까지 외부 라이브러리나 타사 이미지 없이 직접 만들었습니다. 페이지를 열기만 하면 바로 게임이 시작됩니다.</p></div>
          <div class="info-card"><h3>🔒 기록은 내 기기 안에</h3><p>승리 횟수, 연승, 최고 기록, 오늘의 도전 완료 여부는 서버가 아니라 지금 쓰는 브라우저의 로컬 저장소에만 저장됩니다. 계정도, 업로드도 필요 없습니다.</p></div>
          <div class="info-card"><h3>🌙 눈이 편한 화면</h3><p>시스템 설정을 따르는 3단 테마(시스템·라이트·다크), 시니어·눈 편한 <b>큰 글씨 모드</b>, 테이블 테마 4종(클래식 그린·미드나잇 네이비·원목 우드·미니멀 화이트), 빗소리·화이트노이즈 <b>집중 사운드</b>를 ‘⚙️ 화면·테마’에서 바로 바꿀 수 있습니다. 스마트폰에서는 화면에 맞춰 카드 크기가 자동으로 조절됩니다.</p></div>
          <div class="info-card"><h3>🚫 전면 동영상 광고 · 하트/에너지 제한 없음</h3><p>게임 사이에 끼어드는 전면 동영상 광고도, 하트·에너지가 떨어지면 멈추는 제한도 없습니다. 기다림 없이 원할 때 끝까지 플레이하세요. 프리셀·클론다이크·스파이더·스도쿠·마작·사천성은 <b>풀리는 판·유일해를 검증해</b> 출제합니다. 게임이 끝나면 보드 위 <b>🔄 한 게임 더</b> 버튼으로 바로 다음 판을 시작하세요.</p></div>
          <div class="info-card"><h3>📅 오늘의 데일리 챌린지</h3><p>매일 날짜로 정해지는 공용 번호와 퍼즐로 도전해 보세요. 프리셀·클론다이크·스파이더·스도쿠·마작 솔리테어·사천성·오목을 오늘의 문제로 풀고 완료 표시를 확인할 수 있습니다.</p></div>
          <div class="info-card"><h3>📱 설치 없이, 홈 화면에 추가</h3><p>PWA를 지원합니다. 브라우저 메뉴에서 ‘홈 화면에 추가’를 선택하면 앱처럼 실행되고, 한 번 방문한 뒤에는 오프라인에서도 게임을 즐길 수 있습니다.</p></div>
          <div class="info-card"><h3>🧠 두뇌 훈련과 휴식</h3><p>잠깐의 휴식에는 클론다이크와 프리셀, 집중력과 논리를 기르고 싶을 때는 스파이더·스도쿠·지뢰찾기·마작 솔리테어·사천성·오목(AI 대전)을 추천합니다. 무제한 되돌리기와 <b>이유까지 알려주는 전략 힌트</b>로 부담 없이 도전해 보세요.</p></div>
        </div>
      </div>
    </section>

    <section class="home-section" id="home-faq">
      <div class="wrap">
        <div class="section-head">
          <div><h2>자주 묻는 질문</h2><p>{BRAND} 이용에 대해 자주 묻는 질문입니다.</p></div>
        </div>
        {faq_panel(faq_items)}
      </div>
    </section>
  </main>"""
    # 홈 FAQ 패널은 탭이 없으므로 hidden 제거
    main = main.replace('<div class="tool-panel" id="panel-faq" role="tabpanel" aria-labelledby="tab-faq" hidden>', '<div class="tool-panel">')
    return page_html("home", f"{BRAND} — 무료 고전 카드·두뇌 게임 8종 (프리셀·클론다이크·스파이더·스도쿠·지뢰찾기·마작 솔리테어·사천성·오목)", DESC_SITE, main, ld)


# ---------------------------------------------------------------------------
# 안내 페이지
# ---------------------------------------------------------------------------
def build_about():
    main = f"""<main id="main">
    <section class="game-head">
      <div class="wrap">
        <nav class="breadcrumb" aria-label="위치 경로"><a href="index.html">홈</a><span class="sep">›</span><span class="cur">사이트 소개</span></nav>
        <div class="game-title-row">
          <span class="game-title-ico">{ICONS['info']}</span>
          <div>
            <h1>{BRAND} 사이트 소개</h1>
            <p class="game-lead">프리셀·클론다이크·스파이더 솔리테어, 스도쿠, 지뢰찾기, 마작 솔리테어, 사천성, 오목 8종을 설치 없이 브라우저에서 즐기는 무료 고전 카드·두뇌 게임 사이트입니다.</p>
          </div>
        </div>
      </div>
    </section>
    <div class="wrap">
      <div class="article-section">
        <div class="prose">
          <div class="prose-card">
            <h2>{BRAND}을 만든 이유</h2>
            <p>고전 카드 게임과 두뇌 퍼즐은 잠깐의 휴식과 집중력 훈련에 좋지만, 인터넷에는 광고 팝업이 많거나 로그인을 요구하거나 설치를 강요하는 곳이 많습니다. {BRAND}은 누구나 부담 없이 열어 바로 즐길 수 있도록 다음과 같은 원칙으로 만들었습니다.</p>
            <ul>
              <li><b>100% 자체 제작</b> — 트럼프 카드 그림(SVG), 마작패·사천성 패 그림(SVG), 카드 이동 규칙, 스도쿠 퍼즐 생성기, 마작·사천성의 풀리는 배치 생성기, 오목 AI 엔진, 지뢰 배치와 판정까지 외부 게임 라이브러리나 타사 이미지·사운드 없이 처음부터 직접 구현했습니다.</li>
              <li><b>설치·회원가입 없음</b> — 페이지를 열면 바로 게임이 시작됩니다. 계정을 만들 필요도, 정보를 입력할 필요도 없습니다.</li>
              <li><b>기록은 내 기기 안에</b> — 승리 횟수, 연승, 최고 기록, 최근 기록, 오늘의 도전 완료 여부는 서버가 아닌 사용자의 브라우저 로컬 저장소에만 저장됩니다.</li>
              <li><b>전면 동영상 광고 · 하트/에너지 제한 없음</b> — 게임 사이에 전면 동영상 광고를 끼워 넣거나, 하트·에너지가 떨어지면 멈추는 제한을 두지 않습니다. 원할 때 원하는 만큼 플레이할 수 있습니다.</li>
              <li><b>눈이 편한 화면</b> — 시스템 설정을 따르는 3단 테마(시스템·라이트·다크), 시니어·눈 편한 <b>큰 글씨 모드</b>, 테이블 테마 4종(클래식 그린·미드나잇 네이비·원목 우드·미니멀 화이트), 100% Web Audio로 합성한 빗소리·화이트노이즈 <b>집중 사운드</b>, 모바일 화면에 맞춘 반응형 레이아웃을 갖췄습니다.</li>
              <li><b>풀리는 판 보장 · 이유 있는 힌트</b> — 프리셀은 해법 검증을 통과한 판만, 클론다이크·스파이더는 완성 상태에서 거꾸로 분산하고 해법을 검증한 판만 출제합니다(스도쿠 유일해, 마작·사천성 역산, 지뢰찾기 첫 클릭 안전). 💡 힌트는 수만 반짝이는 데서 끝나지 않고 <b>왜 그 수가 좋은지 한 줄 전략 이유</b>를 말풍선으로 알려 줍니다. 게임이 끝나면 보드 위 <b>🔄 한 게임 더</b> 버튼으로 바로 다음 판을 시작할 수 있습니다.</li>
              <li><b>오프라인 PWA</b> — 서비스 워커가 페이지와 게임 파일을 브라우저에 캐시하므로 한 번 방문한 뒤에는 오프라인에서도 게임을 즐길 수 있습니다.</li>
            </ul>

            <h2>수록 게임 8종</h2>
            <h3>프리셀 (FreeCell)</h3>
            <p>4개의 프리셀과 8개의 캐스케이드, 4개의 파운데이션으로 52장의 카드를 정리하는 전략형 카드 게임입니다. 모든 카드가 앞면으로 공개되어 수 읽기와 공간 활용이 핵심입니다. 모든 판은 자체 해법 검증기를 통과한 <b>풀리는 판</b>만 출제되며, 클릭·더블클릭·드래그 이동, 무제한 되돌리기, 이유까지 알려주는 전략 힌트, 자동 완성, 게임 번호와 오늘의 도전, 승수·연승 기록을 지원합니다.</p>
            <h3>클론다이크 솔리테어 (Klondike)</h3>
            <p>7개 열과 4개 파운데이션으로 카드를 정리하는 가장 널리 알려진 솔리테어입니다. 완성된 파운데이션에서 합법적인 역순으로 카드를 꺼내 7열과 스톡에 분배하고 해법을 검증하기 때문에 <b>모든 판을 풀 수 있습니다</b>. 1장 뽑기와 3장 뽑기를 전환할 수 있고, 클릭·더블클릭·드래그, 무제한 되돌리기, 전략 힌트, 자동 완성, 오늘의 도전을 지원합니다.</p>
            <h3>스파이더 솔리테어 (Spider)</h3>
            <p>104장의 카드로 같은 수트 K→A 세트 8개를 완성하는 게임입니다. 1수트(쉬움)·2수트(보통)·4수트(어려움) 모두 역산 분배와 해법 검증으로 <b>막히지 않는 풀리는 판</b>을 기본 제공합니다. 같은 수트의 내림차순 묶음만 옮길 수 있는 규칙과 무제한 되돌리기, 전략 힌트를 지원합니다.</p>
            <h3>스도쿠 (Sudoku)</h3>
            <p>9×9 격자에 1부터 9까지 숫자를 채우는 논리 퍼즐입니다. 쉬움·보통·어려움 난이도와 날짜를 시드로 매일 새로워지는 오늘의 퍼즐을 제공하며, 모든 퍼즐은 해답이 하나뿐인지 검증한 뒤 출제됩니다. 단독 후보·숨은 단독 후보를 짚어 주는 <b>전략 힌트</b>, 메모(연필) 모드, 숫자 하이라이트, 실수 체크, 되돌리기, 키보드 입력을 지원합니다.</p>
            <h3>지뢰찾기 (Minesweeper)</h3>
            <p>숫자 단서를 조합해 지뢰를 피하며 모든 안전한 칸을 여는 추리 게임입니다. 초급(9×9·지뢰 10개), 중급(16×16·40개), 고급(30×16·99개) 난이도와 첫 클릭 안전 보장, 깃발 수와 숫자로 안전·지뢰 칸을 짚어 주는 <b>전략 힌트</b>, 우클릭 깃발, 모바일용 깃발 모드, 타이머·남은 지뢰 수를 지원합니다.</p>
            <h3>마작 솔리테어 (Mahjong Solitaire)</h3>
            <p>144장의 전통 마작패(만수·통수·삭수·바람·삼원·화패·계절)가 쌓인 판에서 열린 패 두 장을 맞춰 모두 제거하는 클래식 퍼즐입니다. 거북이(Turtle)·성(Fortress)·피라미드(Pyramid) 세 가지 레이아웃과 제거 순서를 먼저 정하는 역산 방식으로 항상 풀 수 있는 패 배치를 생성하며, 무제한 되돌리기, 이유까지 알려주는 전략 힌트, 남은 패 재셔플, 열린 패 강조, 게임 번호와 오늘의 도전을 지원합니다.</p>
            <h3>사천성 (Shisen-Sho)</h3>
            <p>144장의 전통 마작패(36종 무리 × 4장)를 18×8(모바일 9×16) 격자에 펼쳐, 같은 패 두 장을 <b>2번 이하로 꺾이는 선</b>(직선·1번 꺾임·2번 꺾임)으로 이어 모두 제거하는 퍼즐입니다. 보드 바깥 외곽 여백을 지나는 연결도 가능하며, 꺾은선 빔 연출, <b>역산 방식으로 100% 풀리는 판 보장</b>, 무제한 되돌리기, 연결 꺾임 수와 이유를 알려 주는 전략 힌트, 남은 패 재셔플, 게임 번호와 오늘의 도전을 지원합니다.</p>
            <h3>오목 (Gomoku)</h3>
            <p>표준 15×15 바둑판(화점 5개)에서 가로·세로·대각선 5목을 먼저 만드는 클래식 보드 게임입니다. <b>초급·중급·고급 AI 대전</b>과 2인 로컬 대전, 흑·백 선택, 렌주룰 금수(3-3·4-4·장목 금지) 옵션을 제공합니다. 100% 자체 구현 AI 엔진(패턴 가중치 평가 + 위협 차단 + 3수 미니맥스 탐색), 원목 바둑판 질감과 테이블 테마 4종, 입체 흑·백 돌, 마지막 착수 표시와 5목 줄 하이라이트, 바둑알 놓는 소리, 무르기, 전략 힌트, ‘오늘의 대결’을 지원합니다.</p>

            <h2>이용 방법</h2>
            <ol>
              <li>홈에서 하고 싶은 게임을 고르거나, ‘오늘의 데일리 챌린지’에서 오늘의 문제를 시작합니다.</li>
              <li>‘게임 플레이’ 탭에서 게임을 즐기고, ‘규칙 및 공략’ 탭에서 규칙과 공략을 확인합니다.</li>
              <li>상단의 테마 단추(시스템·라이트·다크)로 화면 테마를 바꿀 수 있고, 게임 화면의 ‘⚙️ 화면·테마’에서 큰 글씨 모드·테이블 테마 4종·집중 사운드를 설정할 수 있습니다. 모바일에서는 왼쪽 위 ☰ 메뉴로 게임을 오갑니다.</li>
              <li>브라우저 메뉴의 ‘홈 화면에 추가’를 선택하면 앱처럼 실행할 수 있습니다.</li>
            </ol>

            <h2>문의</h2>
            <p>버그 신고, 기능 제안, 기타 문의는 <a href="contact.html">문의 페이지</a> 또는 <a href="mailto:{MAIL}">{MAIL}</a>로 보내 주세요.</p>
            <p class="prose-meta">최종 업데이트: 2026년 12월 22일</p>
          </div>
        </div>
      </div>
    </div>
  </main>"""
    desc = f"{BRAND} 소개 — 프리셀·클론다이크·스파이더·스도쿠·지뢰찾기·마작 솔리테어·사천성·오목 8종을 100% 자체 제작으로 제공하는 무료 고전 카드·두뇌 게임 사이트의 원칙과 이용 방법."
    return page_html("about", "사이트 소개", desc, main)


def build_privacy():
    main = f"""<main id="main">
    <section class="game-head">
      <div class="wrap">
        <nav class="breadcrumb" aria-label="위치 경로"><a href="index.html">홈</a><span class="sep">›</span><span class="cur">개인정보처리방침</span></nav>
        <div class="game-title-row">
          <span class="game-title-ico">{ICONS['note']}</span>
          <div>
            <h1>개인정보처리방침</h1>
            <p class="game-lead">{BRAND}은 이용자의 개인정보를 최소한으로 다루며, 게임 기록을 서버로 전송하지 않습니다.</p>
          </div>
        </div>
      </div>
    </section>
    <div class="wrap">
      <div class="article-section">
        <div class="prose">
          <div class="prose-card">
            <p class="prose-meta">시행일: 2026년 12월 22일</p>
            <h2>1. 수집하는 개인정보</h2>
            <p>{BRAND}은 회원가입 절차가 없으며, 이름·이메일·전화번호·주소 등 이용자를 식별할 수 있는 개인정보를 수집하지 않습니다. 게임은 모두 이용자의 브라우저 안에서 실행되며, 게임 플레이 내용이 서버로 전송되지 않습니다.</p>
            <h2>2. 브라우저에 저장되는 정보</h2>
            <p>게임 편의를 위해 아래 정보가 이용자의 브라우저 로컬 저장소(localStorage)에만 저장됩니다. 이 정보는 외부로 전송되지 않으며, 이용자가 브라우저의 사이트 데이터를 삭제하면 함께 지워집니다.</p>
            <ul>
              <li>화면 테마 설정 (시스템·라이트·다크), 큰 글씨 모드 설정, 테이블 테마(클래식 그린·미드나잇 네이비·원목 우드·미니멀 화이트), 집중 사운드(끔·빗소리·화이트노이즈) 설정</li>
              <li>게임별 승리 횟수, 연승, 최고 기록, 최근 플레이 기록</li>
              <li>오늘의 데일리 챌린지 완료 여부</li>
              <li>클론다이크 뽑기 방식(1장/3장), 스파이더 수트 수, 스도쿠 난이도, 지뢰찾기 난이도, 마작 레이아웃·열린 패 강조, 사천성 판 모양·게임 번호, 오목 모드·난이도·돌 색·렌주룰 금수 같은 최근 선택한 설정</li>
            </ul>
            <h2>3. 서비스 워커와 오프라인 캐시</h2>
            <p>오프라인에서도 게임을 이용할 수 있도록 서비스 워커가 페이지·스타일시트·스크립트·아이콘 파일을 브라우저 캐시에 저장합니다. 캐시에는 개인정보가 포함되지 않으며, 브라우저의 사이트 데이터 삭제로 언제든 제거할 수 있습니다.</p>
            <h2>4. 쿠키 및 분석 도구</h2>
            <p>현재 {BRAND}은 자체 쿠키를 사용하지 않으며, 방문 통계 분석 도구도 사용하지 않습니다. 향후 사이트 운영을 위해 광고(예: Google AdSense)를 도입하는 경우, Google 등 제3자 광고 사업자가 쿠키를 사용해 광고를 게재할 수 있습니다. 이 경우 이 방침을 갱신해 안내하며, 이용자는 브라우저 설정이나 <a href="https://adssettings.google.com" rel="noopener noreferrer" target="_blank">Google 광고 설정</a>에서 맞춤 광고를 거부할 수 있습니다.</p>
            <h2>5. 제3자 제공 및 위탁</h2>
            <p>{BRAND}은 이용자의 개인정보를 수집하지 않으므로 제3자에게 제공하거나 처리를 위탁하지 않습니다. 다만 사이트는 GitHub Pages의 정적 호스팅을 이용하므로, 페이지 접속 시 GitHub의 서버가 접속 로그(IP 주소, 브라우저 정보 등)를 자체 정책에 따라 처리할 수 있습니다.</p>
            <h2>6. 이용자의 권리</h2>
            <p>이용자는 브라우저 설정에서 사이트 데이터(로컬 저장소·캐시)를 언제든지 삭제할 수 있으며, 삭제 시 게임 기록과 설정이 함께 초기화됩니다.</p>
            <h2>7. 문의처</h2>
            <p>개인정보처리방침에 대한 문의는 <a href="mailto:{MAIL}">{MAIL}</a>로 보내 주세요.</p>
            <h2>8. 방침의 변경</h2>
            <p>본 방침의 내용이 변경되는 경우 이 페이지에 변경 내용과 시행일을 게시합니다.</p>
          </div>
        </div>
      </div>
    </div>
  </main>"""
    desc = f"{BRAND} 개인정보처리방침 — 수집하는 개인정보 없음, 게임 기록은 브라우저 로컬 저장소에만 저장, 서버 전송 없음, 쿠키·광고 관련 안내."
    return page_html("privacy", "개인정보처리방침", desc, main)


def build_contact():
    faq_items = [
        ("버그나 오류를 발견했어요. 무엇을 알려 주면 좋나요?", "어떤 게임에서, 어떤 화면(모바일/PC)에서, 어떤 순서로 조작했을 때 문제가 생겼는지 적어 주시면 빠르게 확인할 수 있습니다. 가능하다면 사용 중인 브라우저 이름과 화면 캡처를 함께 보내 주세요."),
        ("기록이 사라졌어요. 복구할 수 있나요?", "게임 기록은 서버가 아닌 브라우저의 로컬 저장소에만 저장되므로, 브라우저 데이터를 삭제했거나 다른 기기·다른 브라우저로 접속한 경우 복구할 수 없습니다. 양해 부탁드립니다."),
        ("새 게임이나 기능을 제안하고 싶어요.", "환영합니다. 원하는 게임 이름, 규칙, 있으면 좋겠는 기능(예: 힌트, 되돌리기, 난이도)을 적어 보내 주세요. 검토 후 반영 여부를 안내드립니다."),
    ]
    faq_ld = [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faq_items]
    ld = {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": faq_ld}
    main = f"""<main id="main">
    <section class="game-head">
      <div class="wrap">
        <nav class="breadcrumb" aria-label="위치 경로"><a href="index.html">홈</a><span class="sep">›</span><span class="cur">문의</span></nav>
        <div class="game-title-row">
          <span class="game-title-ico teal">{ICONS['note']}</span>
          <div>
            <h1>문의하기</h1>
            <p class="game-lead">버그 신고, 기능 제안, 게임 규칙에 대한 질문 등 무엇이든 이메일로 보내 주세요.</p>
          </div>
        </div>
      </div>
    </section>
    <div class="wrap">
      <div class="article-section">
        <div class="prose">
          <div class="prose-card">
            <h2>이메일 문의</h2>
            <p>아래 주소로 문의 내용을 보내 주시면 확인 후 답장드립니다. 보통 영업일 기준 2~3일 내에 답변드리며, 접수된 문의는 답변 목적으로만 사용하고 다른 용도로 저장하지 않습니다.</p>
            <div class="contact-box">
              <div>
                <a class="mail" href="mailto:{MAIL}?subject={BRAND}%20문의">{MAIL}</a>
                <p>제목에 게임 이름을 적어 주시면 확인이 빠릅니다. (예: [프리셀] 이동 오류)</p>
              </div>
              <div class="toolbar-group">
                <a class="btn primary" href="mailto:{MAIL}?subject={BRAND}%20문의">메일 보내기</a>
                <button type="button" class="btn" data-copy-mail="{MAIL}">주소 복사</button>
              </div>
            </div>
            <h2>문의 전에 확인해 보세요</h2>
            <ul>
              <li><b>게임 방법이 궁금할 때</b> — 각 게임 페이지의 ‘규칙 및 공략’ 탭과 <a href="index.html#home-faq">자주 묻는 질문</a>에 대부분의 답이 정리되어 있습니다.</li>
              <li><b>기록이 보이지 않을 때</b> — 기록은 브라우저 로컬 저장소에만 저장되어 기기나 브라우저를 바꾸면 이어지지 않습니다.</li>
              <li><b>개인정보 관련 질문</b> — <a href="privacy.html">개인정보처리방침</a>을 먼저 확인해 보세요.</li>
            </ul>
            {faq_panel(faq_items).replace(' id="panel-faq" role="tabpanel" aria-labelledby="tab-faq" hidden', '')}
            <p class="prose-meta">운영: {BRAND} · 문의 이메일: {MAIL}</p>
          </div>
        </div>
      </div>
    </div>
  </main>"""
    desc = f"{BRAND} 문의 페이지 — 버그 신고, 기능 제안, 게임 관련 질문을 이메일({MAIL})로 보내 주세요."
    return page_html("contact", "문의", desc, main, ld)


def build_all():
    outputs = {
        "index.html": build_home(),
        "about.html": build_about(),
        "privacy.html": build_privacy(),
        "contact.html": build_contact(),
    }
    for g in GAMES:
        outputs[g["file"]] = build_game_page(g["id"])
    for name, content in outputs.items():
        (ROOT / name).write_text(content, encoding="utf-8")
        print("wrote", name, len(content), "bytes")


if __name__ == "__main__":
    build_all()
