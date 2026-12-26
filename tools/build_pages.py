#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Hey, My Brain! — 정적 HTML 페이지 생성 스크립트 (공통 레이아웃 + 게임별 본문)

실행: python3 projects/classic-games/tools/build_pages.py
출력: projects/classic-games/*.html
"""
import json
import re
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent.parent
BRAND = "Hey, My Brain!"
SLOGAN = "잠든 뇌를 깨우다."
SITE = "https://feelandbe-creator.github.io/classic-games/"
VERSION = "20261226d"
MAIL = "j2doc@naver.com"
MAIL_SUBJECT = quote(BRAND + " 문의")
OG_IMAGE = SITE + "assets/og-cover.png"
DESC_SITE = "잠든 뇌를 깨우다. 프리셀·클론다이크·스파이더·피라미드 솔리테어 카드 게임, 스도쿠, 지뢰찾기, 마작 솔리테어, 사천성, 오목, 크로스 섬, 노노그램, 기억력 짝 맞추기까지 12종을 설치 없이 브라우저에서 무료로 즐기는 고전 카드·두뇌 게임 사이트입니다."

# ---------------------------------------------------------------------------
# SVG 아이콘 (전부 직접 작성 · 외부 이미지 없음)
# ---------------------------------------------------------------------------
def svg(inner, size=24, stroke=True, extra=""):
    if stroke:
        return (f'<svg viewBox="0 0 24 24" width="{size}" height="{size}" fill="none" stroke="currentColor" '
                f'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"{extra}>{inner}</svg>')
    return f'<svg viewBox="0 0 24 24" width="{size}" height="{size}" fill="currentColor" aria-hidden="true"{extra}>{inner}</svg>'


# ---------------------------------------------------------------------------
# 브랜드 로고 마크 (20261225f · 아이콘 3안 '아이보리 타일 & 스페이드')
#  favicon.svg·웹앱 아이콘과 같은 도안을 64×64 인라인 SVG로 재구성합니다:
#  딥 포레스트 그린 배경 + 둥근 아이보리 타일 + 에메랄드 스페이드 + 금빛 별 스파크.
#  헤더와 사이드바 두 곳에 들어가므로 그라데이션 id에 자리별 접미사(sfx)를 붙여
#  한 문서 안에서 id가 겹치지 않게 합니다.
# ---------------------------------------------------------------------------
LOGO_SPADE = "M32 22.2C30 24.4 23.4 27.8 23.4 33C23.4 35.7 25.5 37.7 28.1 37.7C29.5 37.7 30.7 37.1 31.5 36.2C31.3 38.3 30.4 39.9 28.9 40.8C28.5 41.1 28.7 41.8 29.2 41.8H34.8C35.3 41.8 35.5 41.1 35.1 40.8C33.6 39.9 32.7 38.3 32.5 36.2C33.3 37.1 34.5 37.7 35.9 37.7C38.5 37.7 40.6 35.7 40.6 33C40.6 27.8 34 24.4 32 22.2Z"
LOGO_SPARK = "M38.8 21.4C39.1 23 39.8 23.7 41.4 24C39.8 24.3 39.1 25 38.8 26.6C38.5 25 37.8 24.3 36.2 24C37.8 23.7 38.5 23 38.8 21.4Z"


def logo_mark(sfx):
    p = f"hmb-logo-{sfx}"
    return (
        f'<svg class="logo-svg" viewBox="0 0 64 64" width="40" height="40" aria-hidden="true" focusable="false">'
        f'<defs>'
        f'<linearGradient id="{p}-bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#246b4b"/><stop offset="1" stop-color="#11352b"/></linearGradient>'
        f'<linearGradient id="{p}-tile" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fbf7ea"/><stop offset="1" stop-color="#ece3cb"/></linearGradient>'
        f'<linearGradient id="{p}-spade" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#358a63"/><stop offset="1" stop-color="#16543c"/></linearGradient>'
        f'<linearGradient id="{p}-spark" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#f6dc96"/><stop offset="1" stop-color="#c99e52"/></linearGradient>'
        f'</defs>'
        f'<rect width="64" height="64" fill="url(#{p}-bg)"/>'
        f'<rect x="11" y="12.6" width="42" height="42" rx="10" fill="#0a2a20" opacity=".34"/>'
        f'<rect x="11" y="11" width="42" height="42" rx="10" fill="url(#{p}-tile)" stroke="#d8ccad" stroke-width="1"/>'
        f'<rect x="12.2" y="12.2" width="39.6" height="39.6" rx="9" fill="none" stroke="#fffdf5" stroke-width="1" opacity=".75"/>'
        f'<path d="{LOGO_SPADE}" transform="translate(32 32) scale(1.07) translate(-32 -32)" fill="url(#{p}-spade)"/>'
        f'<path d="{LOGO_SPARK}" transform="translate(39 23.8) scale(1.15) translate(-38.8 -24)" fill="url(#{p}-spark)"/>'
        f'</svg>'
    )


ICONS = {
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
        "kakuro": svg('<rect x="3" y="3" width="18" height="18" rx="2.4"/><path d="M3 9h18M3 15h18M9 3v18M15 3v18"/><path d="m10.2 13.8 1.6 1.6 3-3.2"/>', 28),
    "pyramid": svg('<path d="M12 3.4 3.4 20.6h17.2L12 3.4Z"/><path d="M8.6 12.6h6.8M6.6 16.6h10.8M10.6 8.6h2.8"/>', 28),
    "nonogram": svg('<rect x="3" y="3" width="18" height="18" rx="2.2"/><path d="M9 3v18M15 3v18M3 9h18M3 15h18"/><rect x="4.2" y="4.2" width="3.6" height="3.6" rx=".5" fill="currentColor" stroke="none"/><rect x="16.2" y="16.2" width="3.6" height="3.6" rx=".5" fill="currentColor" stroke="none"/>', 28),
        "memory": svg('<rect x="3" y="5" width="11" height="14" rx="2"/><rect x="10" y="4" width="11" height="14" rx="2" transform="rotate(8 15.5 11)"/><path d="M14.6 12.2c-.8-1-2.3-.7-2.3.6 0 1.2 2.3 2.6 2.3 2.6s2.3-1.4 2.3-2.6c0-1.3-1.5-1.6-2.3-.6Z" fill="currentColor" stroke="none"/>', 28),
    "note":svg('<path d="M5 4h10l4 4v12H5Z"/><path d="M15 4v4h4M8 12h8M8 16h6"/>', 28),
}


# ---------------------------------------------------------------------------
# 자체 제작 UI 선형 SVG 아이콘 세트 (2026-12-24b) · 24×24 · stroke 1.8 · round
#  games-common.js 의 ICON_PATHS 와 같은 도형 데이터입니다.
# ---------------------------------------------------------------------------
UI_PATHS = {
    "undo": '<path d="M9 14.5 4.5 10 9 5.5"/><path d="M4.5 10h9.8a5.2 5.2 0 0 1 0 10.4H10"/>',
    "redo": '<path d="m15 14.5 4.5-4.5L15 5.5"/><path d="M19.5 10h-9.8a5.2 5.2 0 0 0 0 10.4H14"/>',
    "bulb": '<path d="M9.2 18.2h5.6"/><path d="M10.2 21h3.6"/><path d="M12 3.2a6.2 6.2 0 0 0-3.7 11.2c.5.4.8 1 .9 1.6l.1.4h5.4l.1-.4c.1-.6.4-1.2.9-1.6A6.2 6.2 0 0 0 12 3.2Z"/>',
    "calendar": '<rect x="3.5" y="5" width="17" height="15.5" rx="2.6"/><path d="M3.5 9.7h17M8 3v4M16 3v4"/>',
    "calendarCheck": '<rect x="3.5" y="5" width="17" height="15.5" rx="2.6"/><path d="M3.5 9.7h17M8 3v4M16 3v4"/><path d="m8.5 14.7 2.3 2.3 4.7-4.6"/>',
    "calendarBack": '<rect x="3.5" y="5" width="17" height="15.5" rx="2.6"/><path d="M3.5 9.7h17M8 3v4M16 3v4"/><path d="M12 12.2v5.6M9.4 15l2.6 2.8 2.6-2.8"/>',
    "gear": '<circle cx="12" cy="12" r="3.2"/><path d="M10.4 3.4h3.2l.5 2.1 1.2.7 1.9-.7 1.6 2.8-1.5 1.4v1.4l1.5 1.4-1.6 2.8-1.9-.7-1.2.7-.5 2.1h-3.2l-.5-2.1-1.2-.7-1.9.7-1.6-2.8 1.5-1.4v-1.4L4.1 11.8l1.6-2.8 1.9.7 1.2-.7.6-2.1Z"/>',
    "refresh": '<path d="M19.6 12a7.6 7.6 0 1 1-2.2-5.4"/><path d="M19.6 4.2v4.2h-4.2"/>',
    "pin": '<path d="M9.2 3.8h5.6l-.9 5.1 2.8 2.6H7.3l2.8-2.6-.9-5.1Z"/><path d="M12 11.5v8"/>',
    "bookmark": '<path d="M7 4.2h10a1 1 0 0 1 1 1v15l-6-4-6 4v-15a1 1 0 0 1 1-1Z"/>',
    "link": '<path d="M10.2 13.8a4.2 4.2 0 0 0 5.9 0l2.4-2.4a4.2 4.2 0 0 0-5.9-5.9l-1.2 1.2"/><path d="M13.8 10.2a4.2 4.2 0 0 0-5.9 0l-2.4 2.4a4.2 4.2 0 0 0 5.9 5.9l1.2-1.2"/>',
    "bolt": '<path d="M13.2 2.8 5.4 13.2h5.7L11 21.2l7.6-10.4h-5.6l.2-8Z"/>',
    "book": '<path d="M12 6.6C10.2 5.2 8 4.6 4.8 4.6v12.8c3.2 0 5.4.6 7.2 2 1.8-1.4 4-2 7.2-2V4.6c-3.2 0-5.4.6-7.2 2Z"/><path d="M12 6.6v12.8"/>',
    "soundOn": '<path d="M4 9.4v5.2h3.3L12 18.6V5.4L7.3 9.4H4Z"/><path d="M15.2 9.2a4 4 0 0 1 0 5.6"/><path d="M17.9 6.6a7.7 7.7 0 0 1 0 10.8"/>',
    "soundOff": '<path d="M4 9.4v5.2h3.3L12 18.6V5.4L7.3 9.4H4Z"/><path d="m15.6 9.6 4.6 4.8M20.2 9.6l-4.6 4.8"/>',
    "close": '<path d="M6.2 6.2l11.6 11.6M17.8 6.2 6.2 17.8"/>',
    "more": '<circle cx="5.2" cy="12" r="1.7" fill="currentColor" stroke="none"/><circle cx="12" cy="12" r="1.7" fill="currentColor" stroke="none"/><circle cx="18.8" cy="12" r="1.7" fill="currentColor" stroke="none"/>',
    "flag": '<path d="M6.2 21V3.8"/><path d="M6.2 4.8c2.8-1.5 5.7 1.4 8.5 0v7.8c-2.8 1.4-5.7-1.5-8.5 0"/>',
    "tap": '<circle cx="12" cy="12" r="3"/><path d="M12 5.6V3.2M12 20.8v-2.4M5.6 12H3.2M20.8 12h-2.4M7.5 7.5 5.8 5.8M18.2 18.2l-1.7-1.7M16.5 7.5l1.7-1.7M5.8 18.2l1.7-1.7"/>',
    "wand": '<path d="m4.4 19.6 10.8-10.8"/><path d="m13.6 7.2 3.2 3.2"/><path d="M17.6 3.2v3M16.1 4.7h3M20.4 9v2.4M19.2 10.2h2.4M5.6 4.4v2M4.6 5.4h2"/>',
    "bigText": '<path d="m3.2 19.2 4.6-12.4h1l4.6 12.4"/><path d="M4.9 15h7"/><path d="M18.8 19.2v-5.4a2.6 2.6 0 0 0-5.2 0v.3"/><path d="M18.8 16.2a2.6 2.6 0 1 0-4.9-1.1"/>',
    "palette": '<path d="M12 3.2a8.8 8.8 0 1 0 0 17.6h1.1a1.7 1.7 0 0 0 1.2-2.9 1.7 1.7 0 0 1 1.2-2.9h1.5a4 4 0 0 0 4-4 8.8 8.8 0 0 0-9-7.8Z"/><circle cx="7.8" cy="11.6" r="1.05" fill="currentColor" stroke="none"/><circle cx="10.4" cy="7.8" r="1.05" fill="currentColor" stroke="none"/><circle cx="15" cy="8.2" r="1.05" fill="currentColor" stroke="none"/>',
    "phone": '<rect x="6.5" y="2.6" width="11" height="18.8" rx="2.4"/><path d="M10.6 18.4h2.8"/>',
    "compass": '<circle cx="12" cy="12" r="8.8"/><path d="m15.4 8.6-1.9 4.9-4.9 1.9 1.9-4.9 4.9-1.9Z"/>',
    "check": '<path d="m5 12.6 4.4 4.4L19 7.4"/>',
    "lock": '<rect x="5" y="10.4" width="14" height="10.2" rx="2.2"/><path d="M8.2 10.4V7.8a3.8 3.8 0 0 1 7.6 0v2.6"/>',
    "share": '<path d="M12 15.2V4"/><path d="m8 7.8 4-4 4 4"/><path d="M5 13v5.4A1.6 1.6 0 0 0 6.6 20h10.8a1.6 1.6 0 0 0 1.6-1.6V13"/>',
    "rain": '<path d="M7.2 15.4a4 4 0 0 1 .5-7.9 5.4 5.4 0 0 1 10.2 1.3 3.5 3.5 0 0 1-.6 6.6H7.2Z"/><path d="M8.4 18.4v1.8M12 18.4v1.8M15.6 18.4v1.8"/>',
    "flame": '<path d="M12 21a6 6 0 0 0 6-6c0-3.4-2.3-5.1-3.5-7.6C13.8 5.8 13.2 4.2 12 2.6c-.6 2.7-2.9 4.4-3.8 7-.7 1.8-2.2 3.3-2.2 5.4A6 6 0 0 0 12 21Z"/>',
    "trophy": '<path d="M8 4.4h8v5.1a4 4 0 0 1-8 0V4.4Z"/><path d="M8 6H4.8v1.6a3.2 3.2 0 0 0 3.2 3.2M16 6h3.2v1.6A3.2 3.2 0 0 1 16 10.8"/><path d="M12 13.5v3.6M8.4 20.4h7.2M10 17.1h4"/>',
    "search": '<circle cx="11" cy="11" r="6.4"/><path d="m15.8 15.8 4.4 4.4"/>',
    "play": '<path d="M8 5.4 18.6 12 8 18.6Z"/>',
    "first": '<path d="M6.4 5.4v13.2"/><path d="m17.6 6.2-5.8 5.8 5.8 5.8"/>',
    "prev": '<path d="m14.8 6.2-5.8 5.8 5.8 5.8"/>',
    "next": '<path d="m9.2 6.2 5.8 5.8-5.8 5.8"/>',
    "last": '<path d="M17.6 5.4v13.2"/><path d="m6.4 6.2 5.8 5.8-5.8 5.8"/>',
    "pencil": '<path d="M4.6 19.4 5.5 15 15.8 4.7a1.7 1.7 0 0 1 2.4 0l1.1 1.1a1.7 1.7 0 0 1 0 2.4L9 18.5l-4.4.9Z"/><path d="m14.2 6.3 3.5 3.5"/>',
    "shuffle": '<path d="M4 7h3.2c1.4 0 2.5.7 3.2 1.9l3.2 6.2c.7 1.2 1.8 1.9 3.2 1.9H20"/><path d="m17.4 14.4 2.6 2.6-2.6 2.6"/><path d="M4 17h3.2c1.4 0 2.5-.7 3.2-1.9l3.2-6.2c.7-1.2 1.8-1.9 3.2-1.9H20"/><path d="m17.4 4.4 2.6 2.6-2.6 2.6"/>',
    "sparkle": '<path d="M12 3.2 13.8 9l5.8 1.8-5.8 1.8L12 18.4l-1.8-5.8L4.4 10.8 10.2 9 12 3.2Z"/><path d="M18.6 16.2v3.4M16.9 17.9h3.4"/>',
    "target": '<circle cx="12" cy="12" r="8.4"/><circle cx="12" cy="12" r="4.4"/><circle cx="12" cy="12" r="1.2" fill="currentColor" stroke="none"/>',
    "faceHappy": '<circle cx="12" cy="12" r="8.8"/><path d="M8.2 14.2a4.6 4.6 0 0 0 7.6 0"/><circle cx="9" cy="9.6" r="1" fill="currentColor" stroke="none"/><circle cx="15" cy="9.6" r="1" fill="currentColor" stroke="none"/>',
    "faceSad": '<circle cx="12" cy="12" r="8.8"/><path d="M8.4 16a4.5 4.5 0 0 1 7.2 0"/><circle cx="9" cy="9.8" r="1" fill="currentColor" stroke="none"/><circle cx="15" cy="9.8" r="1" fill="currentColor" stroke="none"/>',
    "mine": '<circle cx="12" cy="13.4" r="5.4"/><path d="M12 4.6V6M4.6 13.4H6M18 13.4h1.4M6.8 8l1.5 1.5M18.8 7l-1.4 1.4M12 5.6l4.6 4.6"/><circle cx="10.2" cy="11.8" r="1" fill="currentColor" stroke="none"/>',
    "draw": '<circle cx="8.4" cy="12" r="4"/><circle cx="15.6" cy="12" r="4"/>',
    "stoneBlack": '<circle cx="12" cy="12" r="7.6" fill="currentColor" stroke="none"/>',
    "stoneWhite": '<circle cx="12" cy="12" r="7.6" fill="#ffffff" stroke="currentColor" stroke-width="1.8"/>',
    "type": '<path d="M4.4 6.2h15.2M12 6.2v12.6M8.6 18.8h6.8"/>',
    "shield": '<path d="M12 3.4 19 6v5.4c0 4.2-2.9 7.5-7 9.2-4.1-1.7-7-5-7-9.2V6l7-2.6Z"/>',
    "user": '<circle cx="12" cy="8" r="3.6"/><path d="M5.2 20a6.8 6.8 0 0 1 13.6 0"/>',
    "chart": '<path d="M4 20V4"/><path d="M4 20h16"/><path d="M8 16v-4M12 16V8M16 16v-7"/>',
    "save": '<path d="M5 4.6h11l3 3V19a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V5.6a1 1 0 0 1 1-1Z"/><path d="M8 4.6v5h7v-5M8 20v-5.6h8V20"/>',
    "copy": '<rect x="8.5" y="8.5" width="11" height="11" rx="2"/><path d="M15.5 8.5v-2a2 2 0 0 0-2-2h-7a2 2 0 0 0-2 2v7a2 2 0 0 0 2 2h2"/>',
    "warn": '<path d="M12 4 21 19.5H3L12 4Z"/><path d="M12 9.8v4.4"/><circle cx="12" cy="16.9" r=".9" fill="currentColor" stroke="none"/>',
    "gamepad": '<path d="M7.4 8.6h9.2a4 4 0 0 1 3.9 3.2l.8 4.4a2.4 2.4 0 0 1-4.2 2l-1.9-2H8.8l-1.9 2a2.4 2.4 0 0 1-4.2-2l.8-4.4a4 4 0 0 1 3.9-3.2Z"/><path d="M8 11.2v2.8M6.6 12.6h2.8"/><circle cx="15.6" cy="11.8" r=".9" fill="currentColor" stroke="none"/><circle cx="17.2" cy="13.6" r=".9" fill="currentColor" stroke="none"/>',
    "help": '<circle cx="12" cy="12" r="8.8"/><path d="M9.4 9.4a2.8 2.8 0 0 1 5.4 1c0 1.8-2.6 2.1-2.6 3.8"/><circle cx="12" cy="17.2" r="1" fill="currentColor" stroke="none"/>',
    "freecell": '<rect x="3" y="3.5" width="5.5" height="7" rx="1.2"/><rect x="15.5" y="3.5" width="5.5" height="7" rx="1.2"/><rect x="3" y="13.5" width="5.5" height="7" rx="1.2"/><rect x="15.5" y="13.5" width="5.5" height="7" rx="1.2"/><path d="M10 7h4M10 17h4"/>',
    "klondike": '<rect x="4" y="4.5" width="11" height="15" rx="2"/><path d="M8 4.5V4a2 2 0 0 1 2-2h8a2 2 0 0 1 2 2v11.5a2 2 0 0 1-2 2h-1"/>',
    "spider": '<circle cx="12" cy="12" r="3.4"/><path d="M12 8.6V4.2M8.8 10 5 6.8M15.2 10 19 6.8M8.8 14 5 17.2M15.2 14 19 17.2M9 12H4.2M15 12h4.8M12 15.4v4.4"/>',
    "sudoku": '<rect x="3" y="3" width="18" height="18" rx="2.2"/><path d="M9 3v18M15 3v18M3 9h18M3 15h18"/><circle cx="6" cy="6" r="1.1" fill="currentColor" stroke="none"/><circle cx="12" cy="12" r="1.1" fill="currentColor" stroke="none"/><circle cx="18" cy="18" r="1.1" fill="currentColor" stroke="none"/>',
    "minesweeper": '<circle cx="12" cy="13" r="5.2"/><path d="M12 4.2V6M5 7l1.5 1.3M19 7l-1.5 1.3M3.5 13H5M19 13h1.5M12 5.5l5.5 5.5M12 5.5 6.5 11"/><circle cx="10.3" cy="11.3" r="1" fill="currentColor" stroke="none"/>',
    "mahjong": '<rect x="5.5" y="2.6" width="13" height="18.8" rx="2.6"/><circle cx="12" cy="8" r="1.35" fill="currentColor" stroke="none"/><circle cx="12" cy="12" r="1.35" fill="currentColor" stroke="none"/><circle cx="12" cy="16" r="1.35" fill="currentColor" stroke="none"/>',
    "shisensho": '<rect x="2.6" y="2.6" width="7.6" height="7.6" rx="1.6"/><rect x="13.8" y="2.6" width="7.6" height="7.6" rx="1.6"/><rect x="2.6" y="13.8" width="7.6" height="7.6" rx="1.6"/><rect x="13.8" y="13.8" width="6" height="6" rx="1.4" stroke-dasharray="2 2"/><path d="M6.4 12h11.2M12 6.4v11.2M17.6 12v-1.6"/>',
    "gomoku": '<rect x="2.8" y="2.8" width="18.4" height="18.4" rx="2.2"/><path d="M8.5 2.8v18.4M15.5 2.8v18.4M2.8 8.5h18.4M2.8 15.5h18.4"/><circle cx="8.5" cy="8.5" r="2.3" fill="currentColor" stroke="none"/><circle cx="15.5" cy="15.5" r="2.1"/>',
    "kakuro": '<rect x="3" y="3" width="18" height="18" rx="2.4"/><path d="M3 9h18M3 15h18M9 3v18M15 3v18"/><path d="m10.2 13.8 1.6 1.6 3-3.2"/>',
    "memory": '<rect x="3" y="5" width="11" height="14" rx="2"/><rect x="10" y="4" width="11" height="14" rx="2" transform="rotate(8 15.5 11)"/><path d="M14.6 12.2c-.8-1-2.3-.7-2.3.6 0 1.2 2.3 2.6 2.3 2.6s2.3-1.4 2.3-2.6c0-1.3-1.5-1.6-2.3-.6Z" fill="currentColor" stroke="none"/>',
    "learn": '<path d="M3.2 9.2 12 5l8.8 4.2L12 13.4 3.2 9.2Z"/><path d="M6.4 11.2v4.2c1.6 1.4 3.4 2.1 5.6 2.1s4-.7 5.6-2.1v-4.2"/><path d="M20.8 9.4v4.6"/>'
}


def ui(name, size=15, cls="ui-svg"):
    p = UI_PATHS.get(name, "")
    return (f'<svg class="{cls}" viewBox="0 0 24 24" width="{size}" height="{size}" fill="none" stroke="currentColor" '
            f'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{p}</svg>')


# UI 이모지 → 자체 아이콘 이름 (가이드 본문 아이콘·정리용)
UI_EMOJI_TO_NAME = {
    "🧭": "compass", "🎯": "target", "🖱️": "tap", "⚙️": "gear", "❓": "help", "🔢": "sudoku",
    "⚫": "stoneBlack", "⚪": "stoneWhite", "📖": "book", "💡": "bulb", "📅": "calendar",
    "🗓️": "calendar", "🔄": "refresh", "🔁": "refresh", "↩️": "undo", "↶": "undo", "🔗": "link",
    "⚡": "bolt", "📌": "pin", "🔊": "soundOn", "🔇": "soundOff", "🚩": "flag", "🙂": "faceHappy",
    "😎": "trophy", "😵": "mine", "🔀": "shuffle", "✨": "sparkle", "✏️": "pencil", "👆": "tap",
    "🔤": "type", "📊": "chart", "💾": "save", "🔒": "lock", "🎨": "palette", "📱": "phone",
    "🪄": "wand", "🔠": "bigText", "🛡️": "shield", "🌧️": "rain", "🔥": "flame", "🎧": "soundOn",
    "🕊": "user", "🔍": "search", "📤": "share", "🎉": "sparkle", "🃏": "sparkle", "🏆": "trophy",
    "🕷️": "spider", "🎮": "gamepad", "😢": "faceSad", "🤝": "draw",
}


def plain_ui(text):
    """가이드·FAQ 본문에 남은 UI 이모지를 깔끔한 글자로 바꾸고 이모지 문자를 제거합니다(카드 무늬·화살표는 유지)."""
    if not isinstance(text, str):
        return text
    t = text
    for a, b in [
        ("⚙️ 화면·테마", "화면·테마"), ("🪄 자동 도우미", "자동 도우미"), ("💡 힌트", "힌트"), ("💡 확정 추론 힌트", "확정 추론 힌트"),
        ("🔀 섞기", "섞기"), ("↶ 되돌리기", "되돌리기"), ("↶ 무르기", "무르기"), ("🔍 한 판 되짚기", "한 판 되짚기"),
        ("🔄 한 게임 더", "한 게임 더"), ("📌 이 장면 저장", "이 장면 저장"), ("🔗 이 판 공유하기", "이 판 공유하기"),
        ("📖 규칙 · 공략 · FAQ", "규칙 · 공략 · FAQ"), ("💾 기록 백업·복원", "기록 백업·복원"), ("📅 지난 도전", "지난 도전"),
        ("⚡ 자동 완성", "자동 완성"), ("⚡ 오늘의 3분 한 수 시작", "오늘의 3분 한 수 시작"), ("⚡ 오늘의 3분 한 수", "오늘의 3분 한 수"),
        ("🚩 깃발 모드", "깃발 모드"), ("🔤 좌표", "좌표"), ("👆 두 번 탭 확인", "두 번 탭 확인"), ("✨ 열린 패 강조", "열린 패 강조"),
        ("🎯 같은 패 표시", "같은 패 표시"), ("✏️ 메모(연필)", "메모(연필)"), ("📱 엄지 조작 바", "엄지 조작 바"),
        ("🔢 스도쿠", "스도쿠"), ("⚫ 오목", "오목"), ("🎨 4색 카드", "4색 카드"), ("🧭 추측 없는 판", "추측 없는 판"),
        ("🌧️ 빗소리", "빗소리"), ("🔥 화이트노이즈", "화이트노이즈"), ("🛡️ 큰 글씨 모드", "큰 글씨 모드"), ("🔠 큰 글씨", "큰 글씨"),
        ("📌 저장해 둔 막힌 장면", "저장해 둔 막힌 장면"), ("📌 이 장면 저장 → 막힌 장면 다시 풀기", "이 장면 저장 → 막힌 장면 다시 풀기"),
        ("🔗 이 판 공유하기", "이 판 공유하기"), ("😵 더 이상 맞출 수 있는 쌍이 없어 막혔어요", "더 이상 맞출 수 있는 쌍이 없어 막혔어요"),
        ("😵 더 이상 이을 수 있는 쌍이 없어 막혔어요", "더 이상 이을 수 있는 쌍이 없어 막혔어요"),
        ("🙂", "웃는 얼굴"), ("😵", "찡그린 얼굴"), ("🕊 ", ""), ("⋯", "⋯"),
    ]:
        t = t.replace(a, b)
    # 카드 무늬·기본 화살표는 보존하고 나머지 이모지/특수 기호만 제거
    keep = {"♠": "\uE001", "♥": "\uE002", "♦": "\uE003", "♣": "\uE004", "→": "\uE005", "←": "\uE006", "↑": "\uE007", "↓": "\uE008"}
    for k, v in keep.items():
        t = t.replace(k, v)
    t = re.sub(r"[\U0001F000-\U0001FAFF\u2190-\u21FF\u2300-\u23FF\u25A0-\u25FF\u2600-\u27BF\u2B00-\u2BFF\uFE0E\uFE0F]", "", t)
    for k, v in keep.items():
        t = t.replace(v, k)
    return t

# ---------------------------------------------------------------------------
# 홈 '게임 전적' — 게임별 난이도·모드 구분 (assets/games-common.js GAME_MODES와 동일)
# ---------------------------------------------------------------------------
STAT_MODES = {
    "freecell": [("standard", "기본"), ("daily", "오늘의 도전")],
    "klondike": [("1", "1장"), ("3", "3장")],
    "spider": [("1", "1무늬"), ("2", "2무늬"), ("4", "4무늬")],
    "sudoku": [("easy", "쉬움"), ("medium", "보통"), ("hard", "어려움")],

    "kakuro": [("easy", "입문 5×5"), ("medium", "보통 7×7"), ("hard", "어려움 9×9"), ("daily", "오늘의 도전")],
    "memory": [("easy", "쉬움 4×3"), ("normal", "보통 4×4"), ("hard", "어려움 6×4"), ("daily", "오늘의 도전")],
    "minesweeper": [("beginner", "초급"), ("intermediate", "중급"), ("expert", "고급")],
    "mahjong": [("turtle", "거북이"), ("fortress", "성"), ("pyramid", "피라미드")],
    "shisensho": [("standard", "기본"), ("daily", "오늘의 도전")],
    "gomoku": [("easy", "AI 초급"), ("medium", "AI 중급"), ("expert", "AI 고급")],
    "pyramid": [("standard", "기본"), ("daily", "오늘의 도전")],
    "nonogram": [("easy", "입문 5×5"), ("medium", "보통 10×10"), ("hard", "어려움 15×15")],
}

# ---------------------------------------------------------------------------
# 게임 메타 정보
# ---------------------------------------------------------------------------
GAMES = [
    {
        "id": "freecell", "file": "freecell.html", "group": "card",
        "title": "프리셀 (FreeCell)", "short": "프리셀", "ico": "freecell", "icoClass": "",
        "sub": "카드 게임 · 전략 퍼즐",
        "lead": "빈칸 4개와 8개 열로 52장 카드를 정리하는 카드 게임이에요. 카드가 모두 앞면이라 운보다 수 읽기와 빈칸 활용이 중요해요.",
        "desc": "프리셀(FreeCell)을 브라우저에서 무료로 즐기세요. 4개 프리셀·4개 파운데이션·8개 캐스케이드, 클릭·더블클릭·드래그 이동, 무제한 되돌리기, 힌트, 자동 완성, 게임 번호와 오늘의 도전을 지원합니다.",
        "chips": [("green", "🔒 설치·회원가입 없음"), ("gold", "✓ 해법 검증된 판"), ("", "무제한 되돌리기"), ("", "힌트 · 자동 완성"), ("plain", "오늘의 도전")],
        "cardDesc": "빈칸 4개와 8개 열로 52장을 정리해요. 카드가 모두 앞면이라 수 읽기와 빈칸 활용이 핵심이에요.",
        "tags": ["전략", "52장", "난이도 중상"],
        "cardIcoClass": "",
    },
    {
        "id": "klondike", "file": "klondike.html", "group": "card",
        "title": "클론다이크 솔리테어", "short": "클론다이크", "ico": "klondike", "icoClass": "gold",
        "sub": "카드 게임 · 솔리테어",
        "lead": "가장 사랑받는 고전 솔리테어예요. 1장 뽑기와 3장 뽑기를 자유롭게 오가며 7개 열의 카드를 A부터 K까지 정리해 보세요.",
        "desc": "클론다이크 솔리테어를 무료로 즐기세요. 1장 뽑기와 3장 뽑기 전환, 클릭·더블클릭·드래그 이동, 무제한 되돌리기, 힌트, 자동 완성, 오늘의 도전을 지원합니다.",
        "chips": [("green", "🔒 설치·회원가입 없음"), ("gold", "✓ 해법 검증된 판"), ("gold", "1장 / 3장 뽑기"), ("", "무제한 되돌리기"), ("plain", "자동 완성")],
        "cardDesc": "7개 열과 4개 홈칸으로 카드를 정리하는 대표 솔리테어예요. 1장 뽑기와 3장 뽑기를 오갈 수 있어요.",
        "tags": ["고전", "52장", "1장 / 3장"],
        "cardIcoClass": "gold",
    },
    {
        "id": "spider", "file": "spider.html", "group": "card",
        "title": "스파이더 솔리테어", "short": "스파이더", "ico": "spider", "icoClass": "red",
        "sub": "카드 게임 · 104장",
        "lead": "104장 카드로 같은 무늬 K→A 세트 8개를 완성하는 솔리테어예요. 1수트(쉬움)부터 4수트(어려움)까지 원하는 난이도로 도전해 보세요.",
        "desc": "스파이더 솔리테어를 무료로 즐기세요. 1수트(쉬움)·2수트(보통)·4수트(어려움) 난이도, 클릭·드래그 이동, 무제한 되돌리기, 힌트, 자동 세트 제거, 오늘의 도전을 지원합니다.",
        "chips": [("green", "🔒 설치·회원가입 없음"), ("gold", "✓ 해법 검증된 판"), ("", "1·2·4수트 난이도"), ("", "무제한 되돌리기"), ("plain", "힌트")],
        "cardDesc": "104장 카드로 같은 무늬 K→A 세트 8개를 완성해요. 1수트·2수트·4수트 난이도를 고를 수 있어요.",
        "tags": ["104장", "3단계 난이도", "집중력"],
        "cardIcoClass": "red",
    },
    {
        "id": "pyramid", "file": "pyramid.html", "group": "card",
        "title": "피라미드 솔리테어 (Pyramid Solitaire)", "short": "피라미드", "ico": "pyramid", "icoClass": "gold",
        "sub": "카드 게임 · 합 13 만들기",
        "lead": "28장 카드를 7줄 피라미드로 쌓고, 두 장의 숫자 합이 13이 되는 카드(또는 K 한 장)를 짝지어 모두 없애는 솔리테어예요. 덱에서 한 장씩 뽑아 버린 카드 더미의 맨 위 카드와도 짝을 지을 수 있어요.",
        "desc": "피라미드 솔리테어를 무료로 즐기세요. 28장 7줄 피라미드와 덱·버린 카드 더미, 합이 13이 되는 두 장 제거(K는 한 장), 재활용 2회·5회, 되돌리기, 이유를 알려 주는 3단계 힌트, 오늘의 도전, 자동 저장을 지원합니다.",
        "chips": [("green", "🔒 설치·회원가입 없음"), ("gold", "합이 13 · K 한 장"), ("", "재활용 2회·5회"), ("", "무제한 되돌리기 · 힌트"), ("plain", "오늘의 도전")],
        "cardDesc": "7줄 피라미드에서 합이 13이 되는 두 장(또는 K 한 장)을 짝지어 모두 없애요. 덱을 돌리며 버린 카드 더미와도 짝을 지어요.",
        "tags": ["합 13", "52장", "재활용 2회"],
        "cardIcoClass": "gold",
    },
    {
        "id": "sudoku", "file": "sudoku.html", "group": "brain",
        "title": "스도쿠 (Sudoku)", "short": "스도쿠", "ico": "sudoku", "icoClass": "teal",
        "sub": "두뇌 퍼즐 · 논리",
        "lead": "9×9 칸에 1부터 9까지 숫자를 채우는 논리 퍼즐이에요. 쉬움·보통·어려움 난이도와 매일 새로워지는 오늘의 퍼즐이 있어요.",
        "desc": "스도쿠를 무료로 즐기세요. 쉬움·보통·어려움 난이도와 유일해가 보장되는 오늘의 퍼즐, 메모(연필) 모드, 숫자 하이라이트, 실수 체크, 되돌리기, 키보드 입력을 지원합니다.",
        "chips": [("green", "🔒 설치·회원가입 없음"), ("gold", "✓ 유일해 검증 퍼즐"), ("teal", "메모(연필) 모드"), ("", "숫자 하이라이트"), ("plain", "실수 체크 · 되돌리기")],
        "cardDesc": "9×9 칸에 1~9를 채우는 논리 퍼즐이에요. 메모 모드와 실수 체크, 답이 하나뿐인 오늘의 퍼즐이 있어요.",
        "tags": ["논리", "3단계 난이도", "오늘의 퍼즐"],
        "cardIcoClass": "teal",
    },
    {
        "id": "minesweeper", "file": "minesweeper.html", "group": "brain",
        "title": "지뢰찾기 (Minesweeper)", "short": "지뢰찾기", "ico": "minesweeper", "icoClass": "violet",
        "sub": "두뇌 퍼즐 · 추리",
        "lead": "숫자 단서를 모아 지뢰를 피하고 모든 칸을 여는 추리 게임이에요. 초급·중급·고급 난이도가 있고, 첫 클릭은 항상 안전해요.",
        "desc": "지뢰찾기를 무료로 즐기세요. 초급(9×9·10개)·중급(16×16·40개)·고급(30×16·99개) 난이도, 첫 클릭 안전 보장, 우클릭 깃발, 모바일 깃발 모드, 타이머와 남은 지뢰 수를 지원합니다.",
        "chips": [("green", "🔒 설치·회원가입 없음"), ("gold", "✓ 추측 없는 판 검증"), ("violet", "첫 클릭 안전"), ("", "초급·중급·고급"), ("plain", "깃발 모드 · 타이머")],
        "cardDesc": "숫자 단서를 읽고 지뢰를 피해 모든 칸을 여는 추리 게임이에요. 초급 9×9부터 고급 30×16까지 있어요.",
        "tags": ["추리", "3단계 난이도", "첫 클릭 안전"],
        "cardIcoClass": "violet",
    },
    {
        "id": "mahjong", "file": "mahjong.html", "group": "brain",
        "title": "마작 솔리테어 (Mahjong Solitaire)", "short": "마작 솔리테어", "ico": "mahjong", "icoClass": "gold",
        "sub": "두뇌 퍼즐 · 카드 맞추기",
        "lead": "144장 마작패가 층층이 쌓인 판에서 같은 패 두 장을 맞춰 모두 없애는 퍼즐이에요. 거북이·성·피라미드 세 가지 모양이고, 없앨 순서를 거꾸로 정해 만든 해법 검증 배치만 내요.",
        "desc": "마작 솔리테어를 무료로 즐기세요. 전통 마작패 144장(만수·통수·삭수·바람·삼원·화패·계절), 거북이·성·피라미드 레이아웃, 역산으로 만든 해법 검증 배치, 무제한 되돌리기, 힌트, 섞기, 게임 번호와 오늘의 도전을 지원합니다.",
        "chips": [("green", "🔒 설치·회원가입 없음"), ("gold", "✓ 해법 검증된 배치"), ("gold", "144패 · 3가지 레이아웃"), ("", "역산 배치 생성"), ("plain", "힌트 · 섞기 · 되돌리기")],
        "cardDesc": "144장 마작패에서 열린 같은 패 두 장을 맞춰 모두 없애요. 거북이·성·피라미드 모양이고, 해법을 검증한 배치만 내요.",
        "tags": ["매칭", "144패", "3가지 레이아웃"],
        "cardIcoClass": "gold",
    },
    {
        "id": "shisensho", "file": "shisensho.html", "group": "brain",
        "title": "사천성 (Shisen-Sho)", "short": "사천성", "ico": "shisensho", "icoClass": "red",
        "sub": "두뇌 퍼즐 · 패 연결",
        "lead": "144장 마작패를 18×8 판(모바일은 9×16)에 펼쳐, 같은 패 두 장을 두 번 이하로 꺾이는 선으로 이어 모두 없애는 퍼즐이에요. 보드 바깥 여백으로도 이을 수 있고, 해법을 검증한 배치만 내요.",
        "desc": "사천성(Shisen-Sho)을 무료로 즐기세요. 전통 마작패 144장, 같은 패를 직선·1번 꺾임·2번 꺾임으로 이어 제거하는 꺾은선 빔 연출, 해법을 검증한 배치만 출제, 무제한 되돌리기, 힌트, 남은 패 섞기, 게임 번호와 오늘의 도전을 지원합니다.",
        "chips": [("green", "🔒 설치·회원가입 없음"), ("gold", "✓ 해법 검증된 배치"), ("red", "144패 · 36종"), ("", "직선·2번 꺾임 연결"), ("plain", "힌트 · 섞기 · 되돌리기")],
        "cardDesc": "144장 마작패에서 같은 패 두 장을 두 번 이하로 꺾이는 선으로 이어 없애요. 보드 바깥 여백으로도 이을 수 있고, 해법을 검증한 배치만 내요.",
        "tags": ["연결", "144패", "꺾은선 퍼즐"],
        "cardIcoClass": "red",
    },
    {
        "id": "gomoku", "file": "gomoku.html", "group": "brain",
        "title": "오목 (Gomoku)", "short": "오목", "ico": "gomoku", "icoClass": "teal",
        "sub": "두뇌 퍼즐 · AI 대전",
        "lead": "15×15 바둑판에서 다섯 알을 먼저 이으면 이기는 보드 게임이에요. 초급·중급·고급 AI와 2인 대전, 흑·백 선택, 렌주룰 금수 옵션, 무르기·힌트가 있어요.",
        "desc": "오목(Gomoku)을 무료로 즐기세요. 15×15 바둑판, AI 대전(초급·중급·고급)과 2인 대전, 흑·백 선택, 렌주룰 금수(3-3·4-4·장목) 옵션, 무르기, 이유를 알려 주는 전략 힌트, 5목 하이라이트와 승리 연출을 지원합니다.",
        "chips": [("green", "🔒 설치·회원가입 없음"), ("teal", "AI 3단계 · 2인 대전"), ("gold", "15×15 · 렌주룰 옵션"), ("", "무르기 · 힌트"), ("plain", "오늘의 대결")],
        "cardDesc": "15×15 바둑판에서 다섯 알을 먼저 이으면 이겨요. 초급·중급·고급 AI와 2인 대전, 렌주룰 금수 옵션, 무르기·힌트가 있어요.",
        "tags": ["AI 대전", "15×15", "2인 대전"],
        "cardIcoClass": "teal",
    },
    {
        "id": "kakuro", "file": "kakuro.html", "group": "brain",
        "title": "크로스 섬 (Cross Sums · 숫자 합계 퍼즐)", "short": "크로스 섬", "ico": "kakuro", "icoClass": "violet",
        "sub": "두뇌 퍼즐 · 숫자 합계",
        "lead": "검은 단서 칸에 적힌 합계 숫자에 맞춰 흰 칸에 1~9를 채우는 고전 퍼즐이에요. 입문 5×5, 보통 7×7, 어려움 9×9까지 있고, 모든 퍼즐은 유일한 정답과 논리 풀이 가능성을 미리 검증해 두었어요.",
        "desc": "크로스 섬(숫자 합계 퍼즐)을 무료로 즐기세요. 입문 5×5·보통 7×7·어려움 9×9, 유일해·논리 풀이 검증 퍼즐 뱅크, 숫자 패드·키보드·메모(후보 숫자), 합계 초과·중복 즉시 경고, 이유를 알려 주는 3단계 힌트, 배우기 튜토리얼, 오늘의 도전, 자동 저장을 지원합니다.",
        "chips": [("green", "🔒 설치·회원가입 없음"), ("gold", "✓ 유일해·논리 풀이 검증"), ("violet", "5×5 · 7×7 · 9×9"), ("", "숫자 패드 · 메모 · 경고"), ("plain", "3단계 이유 힌트")],
        "cardDesc": "검은 칸의 합계에 맞게 흰 칸에 1~9를 채워요. 입문 5×5부터 어려움 9×9까지, 메모와 3단계 힌트가 있어요.",
        "tags": ["숫자 합계", "3단계 난이도", "메모 · 힌트"],
        "cardIcoClass": "violet",
    },
    {
        "id": "nonogram", "file": "nonogram.html", "group": "brain",
        "title": "노노그램 (Nonogram)", "short": "노노그램", "ico": "nonogram", "icoClass": "teal",
        "sub": "두뇌 퍼즐 · 픽셀 그림",
        "lead": "행과 열의 숫자 단서를 읽고 칸을 칠해 숨은 픽셀 그림을 완성하는 네모로직 퍼즐이에요. 입문 5×5부터 보통 10×10, 어려움 15×15까지 있고, 완성하면 컬러 그림과 제목이 공개돼요.",
        "desc": "노노그램(네모로직)을 무료로 즐기세요. 입문 5×5·보통 10×10·어려움 15×15, 직접 만든 픽셀 그림 도안, 우클릭·토글 X 표시, 드래그 연속 칠하기, 완성된 줄 숫자 자동 회색 처리, 이유를 알려 주는 3단계 논리 힌트, 오늘의 퍼즐, 자동 저장을 지원합니다.",
        "chips": [("green", "🔒 설치·회원가입 없음"), ("gold", "✓ 유일해 검증 도안"), ("teal", "5×5 · 10×10 · 15×15"), ("", "드래그 칠하기 · X 표시"), ("plain", "완성 그림 공개")],
        "cardDesc": "행과 열의 숫자 단서대로 칸을 칠해 숨은 픽셀 그림을 완성해요. 입문 5×5부터 어려움 15×15까지 있어요.",
        "tags": ["네모로직", "3단계 난이도", "픽셀 그림"],
        "cardIcoClass": "teal",
    },
    {
        "id": "memory", "file": "memory.html", "group": "brain",
        "title": "기억력 카드 짝 맞추기 (Memory)", "short": "기억력 짝 맞추기", "ico": "memory", "icoClass": "rose",
        "sub": "두뇌 퍼즐 · 기억력",
        "lead": "뒤집힌 자체 제작 트럼프 카드를 두 장씩 뒤집어 같은 짝을 모두 찾는 전통 기억력 게임이에요. 쉬움 4×3(12장), 보통 4×4(16장), 어려움 6×4(24장)이 있고, 해금한 카드 뒷면 5종을 그대로 쓸 수 있어요.",
        "desc": "기억력 카드 짝 맞추기를 무료로 즐기세요. 쉬움 4×3·보통 4×4·어려움 6×4, 부드러운 카드 뒤집기 3D 애니메이션, 연속 콤보 보너스, 이유를 알려 주는 3단계 힌트, 배우기 튜토리얼, 오늘의 도전, 자동 저장, 판 번호 공유를 지원합니다.",
        "chips": [("green", "🔒 설치·회원가입 없음"), ("rose", "4×3 · 4×4 · 6×4"), ("gold", "3단계 이유 힌트"), ("", "연속 콤보 보너스"), ("plain", "카드 뒷면 5종")],
        "cardDesc": "카드를 두 장씩 뒤집어 같은 짝을 모두 찾아요. 쉬움 12장부터 어려움 24장까지, 콤보와 3단계 힌트가 있어요.",
        "tags": ["기억력", "3단계 난이도", "트럼프 카드"],
        "cardIcoClass": "rose",
    },
]
GAME_BY_ID = {g["id"]: g for g in GAMES}
NAV_GROUPS = [
    ("card", "green", "카드 게임", ["freecell", "klondike", "spider", "pyramid"]),
    ("brain", "teal", "두뇌 퍼즐", ["sudoku", "kakuro", "minesweeper", "mahjong", "shisensho", "gomoku", "memory", "nonogram"]),
]

# ---------------------------------------------------------------------------
# 공통 레이아웃
# ---------------------------------------------------------------------------
def esc(s):
    return (s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))


def theme_script():
    # 저장된 값(light·dark)이 없으면 기기(시스템) 설정을 따르고, 스위치는 라이트·다크 2단만 표시한다.
    return ("<script>(function(){var t=null;try{t=localStorage.getItem('md:theme');}catch(e){}"
            "var d=(t==='dark')||(t!=='light'&&window.matchMedia&&window.matchMedia('(prefers-color-scheme: dark)').matches);"
            "var c=d?'dark':'light';"
            "document.documentElement.dataset.themeChoice=c;document.documentElement.dataset.theme=c;"
            "var bf=false,tt='green',cb='classic';try{var b=localStorage.getItem('md:bigfont');bf=(b==='true'||b==='1');tt=localStorage.getItem('md:table-theme')||'green';cb=localStorage.getItem('md:cardback')||'classic';}catch(e2){}"
            "if(['green','navy','emerald','wood','sky','white','gold'].indexOf(tt)===-1){tt='green';}"
            "if(['classic','hanji','emerald','nightsky','gold'].indexOf(cb)===-1){cb='classic';}"
            "document.documentElement.dataset.bigfont=bf?'on':'off';document.documentElement.dataset.tableTheme=tt;document.documentElement.dataset.cardback=cb;"
            "var fc=false,tb=true;try{var fv=localStorage.getItem('md:fourcolor');fc=(fv==='true'||fv==='1'||fv==='\"1\"'||fv==='\"true\"');"
            "var tv=localStorage.getItem('md:thumbbar');tb=!(tv==='false'||tv==='0'||tv==='\"0\"'||tv==='\"false\"');}catch(e3){}"
            "document.documentElement.dataset.fourcolor=fc?'on':'off';document.documentElement.dataset.thumbbar=tb?'on':'off';})();</script>")


def head(title, desc, page, jsonld=None):
    full_title = title if page == "home" else f"{title} | {BRAND}"
    canonical = SITE + ('' if page == "home" else PAGE_FILE[page])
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
  <link rel="canonical" href="{canonical}">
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
  <meta property="og:url" content="{canonical}">
  <meta property="og:image" content="{OG_IMAGE}">
  <meta property="og:image:width" content="1200">
  <meta property="og:image:height" content="630">
  <meta property="og:image:alt" content="{BRAND} — {SLOGAN}">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="{full_title}">
  <meta name="twitter:description" content="{esc(desc)}">
  <meta name="twitter:image" content="{OG_IMAGE}">
  <link rel="icon" type="image/svg+xml" href="assets/favicon.svg?v={VERSION}">
  {theme_script()}
  <link rel="stylesheet" href="assets/styles.css?v={VERSION}">{ld}
</head>"""


PAGE_FILE = {
    "home": "index.html", "about": "about.html", "privacy": "privacy.html", "contact": "contact.html",
    "freecell": "freecell.html", "klondike": "klondike.html", "spider": "spider.html",
    "sudoku": "sudoku.html", "minesweeper": "minesweeper.html", "mahjong": "mahjong.html",
    "shisensho": "shisensho.html", "gomoku": "gomoku.html", "kakuro": "kakuro.html",
    "pyramid": "pyramid.html", "nonogram": "nonogram.html", "memory": "memory.html",
    "daily": "daily-puzzle.html", "guides": "guides.html",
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
        <span class="logo-mark">{logo_mark('h')}</span>
        <span class="logo-text"><strong>{BRAND}</strong><small>{SLOGAN}</small></span>
      </a>
      <button type="button" class="nav-toggle" id="nav-toggle" aria-expanded="false" aria-controls="site-sidebar" aria-label="메뉴 열기"><span></span></button>
      <nav class="site-nav" id="site-nav" aria-label="주요 메뉴">{nav}</nav>
      <div class="theme-switch" id="theme-switch" role="radiogroup" aria-label="화면 테마">
        <span class="theme-switch-thumb" aria-hidden="true"></span>
        <button type="button" class="theme-switch-btn" role="radio" data-theme-value="light" aria-checked="true" tabindex="0">라이트</button>
        <button type="button" class="theme-switch-btn" role="radio" data-theme-value="dark" aria-checked="false" tabindex="-1">다크</button>
      </div>
    </div>
  </header>
  <div class="sidebar-backdrop" id="sidebar-backdrop" hidden></div>
  <aside class="sidebar" id="site-sidebar" aria-label="게임 메뉴">
    <div class="sidebar-head">
      <a class="sidebar-brand" href="index.html" aria-label="{BRAND} 홈"><span class="logo-mark">{logo_mark('s')}</span><span class="sidebar-brand-text"><strong>{BRAND}</strong><small>{SLOGAN}</small></span></a>
      <button type="button" class="sidebar-close" id="sidebar-close" aria-label="메뉴 닫기">{ui('close', 14)}</button>
    </div>
    <nav class="side-nav" aria-label="전체 메뉴">
      <a class="side-link side-home" href="index.html"{" aria-current=\"page\"" if page == "home" else ""}>{ICONS['home']}<span>홈 · 전체 게임</span></a>
      <div class="side-group">
        <div class="side-group-title gold">매일 · 공략</div>
        <a class="side-link" href="daily-puzzle.html"{" aria-current=\"page\"" if page == "daily" else ""}>{ui('bolt', 15)} 오늘의 3분 한 수</a>
        <a class="side-link" href="guides.html"{" aria-current=\"page\"" if page == "guides" else ""}>{ui('book', 15)} 인터랙티브 공략</a>
      </div>
      {sidebar_groups(page)}
      <div class="side-group">
        <div class="side-group-title violet">안내</div>
        <a class="side-link" href="about.html"{" aria-current=\"page\"" if page == "about" else ""}>사이트 소개</a>
        <a class="side-link" href="contact.html"{" aria-current=\"page\"" if page == "contact" else ""}>문의</a>
        <a class="side-link" href="privacy.html"{" aria-current=\"page\"" if page == "privacy" else ""}>개인정보처리방침</a>
      </div>
    </nav>
    <div class="side-foot" aria-label="사이트 안내">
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
    # 초슬림 2줄 푸터: 안내 링크 한 줄 + 저작권 한 줄
    return f"""<footer class="site-footer">
    <div class="site-footer-inner">
      <nav class="site-footer-links" aria-label="사이트 안내">
        <a href="about.html">사이트 소개</a><span class="sep" aria-hidden="true">·</span><a href="contact.html">문의</a><span class="sep" aria-hidden="true">·</span><a href="privacy.html">개인정보처리방침</a>
      </nav>
      <div class="site-footer-bottom">
        <span>© <span data-year>2026</span> <b>{BRAND}</b> · 문의 {MAIL}</span>
      </div>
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
        extra = f'\n  <script src="js/{page}.js?v={VERSION}" defer></script>'
        if page == "minesweeper":
            extra = f'\n  <script src="js/minesweeper-pool.js?v={VERSION}" defer></script>' + extra
        if page == "kakuro":
            extra = f'\n  <script src="js/kakuro-puzzles.js?v={VERSION}" defer></script>' + extra
        return extra
    if page == "home":
        return f'\n  <script src="js/home.js?v={VERSION}" defer></script>'
    if page == "daily":
        return f'\n  <script src="js/daily-puzzle.js?v={VERSION}" defer></script>'
    if page == "guides":
        return f'\n  <script src="js/guides.js?v={VERSION}" defer></script>'
    return ""


def page_html(page, title, desc, main_html, jsonld=None):
    doc = head(title, desc, page, jsonld) + "\n" + header(page) + "\n" + main_html + "\n" + footer()
    doc = doc.replace("{extra_scripts}", scripts_for(page))
    return doc


# ---------------------------------------------------------------------------
# 게임 페이지 부품
# ---------------------------------------------------------------------------
def game_bar(g):
    tt = g['title']
    if ' (' in tt:
        ko_t, en_t = tt.split(' (', 1)
        title_html = f'{ko_t}<span class="gb-en"> ({en_t}</span>'
    else:
        title_html = tt
    return f"""<section class="game-bar" id="gameBar" aria-label="{g['short']} 게임 머리">
      <div class="wrap game-bar-inner">
        <div class="game-bar-title">
          <span class="game-bar-ico {g['icoClass']}" aria-hidden="true">{ICONS[g['ico']]}</span>
          <h1>{title_html}</h1>
        </div>
        <button type="button" class="btn small game-bar-learn" id="btn-learn" aria-pressed="false" title="실제 게임판에서 한 수씩 눌러 보며 규칙을 배웁니다">{ui('learn', 14)} <span class="tb-learn-label">배우기</span></button>
        <button type="button" class="btn small ghost game-bar-guide" id="btn-guide-faq" aria-controls="guideFaq" aria-expanded="false">{ui('book', 14)} 규칙·FAQ</button>
      </div>
    </section>"""


def guide_faq(gid, g):
    lead = f"<b>{g['title']}</b>의 규칙과 이기는 데 도움이 되는 공략, 조작 방법을 정리했어요. 궁금할 때 펼쳐 보세요."
    return f"""<section class="guide-faq" aria-label="{g['short']} 규칙·공략·FAQ">
      <details class="guide-faq-box" id="guideFaq">
        <summary><span class="gf-ico" aria-hidden="true">{ui('book', 16)}</span><span class="gf-title">규칙 · 공략 · FAQ</span><span class="gf-hint">펼쳐 보기</span></summary>
        <div class="gf-body">
          {guide_panel(GUIDE[gid], lead)}
          {faq_panel(FAQ[gid])}
        </div>
      </details>
    </section>"""


def guide_panel(sections, lead):
    parts = ['<div class="tool-panel" id="panel-guide">']
    if lead:
        parts.append(f'<p class="lead-para">{lead}</p>')
    for icon_ch, title, body in sections:
        parts.append(f'<section><h2><span class="h-ico" aria-hidden="true">{ui(UI_EMOJI_TO_NAME.get(icon_ch, "book"), 18)}</span>{title}</h2>{body}</section>')
    parts.append(f'<section><h2><span class="h-ico" aria-hidden="true">{ui("gear", 18)}</span>화면·테마·힌트</h2>'
                 '<ul class="tip-list"><li><b>⚙️ 화면·테마</b> — 툴바의 ‘⚙️ 화면·테마’ 버튼에서 <b>큰 글씨 모드</b>(카드·숫자·마작패·사천성 패·오목 좌표를 더 크고 굵게), '
                 '<b>테이블 테마 7종</b>(클래식 그린·미드나잇 네이비·다크 에메랄드·원목 우드·밤하늘·미니멀 화이트·로얄 골드)·<b>카드 뒷면 5종</b>, '
                 '<b>집중 사운드</b>(100% Web Audio로 합성한 🌧️ 빗소리 · 🔥 화이트노이즈)를 켜고 끌 수 있어요. 설정은 이 브라우저에 저장돼요.</li>'
                 '<li><b>💡 단계별 힌트</b> — 힌트를 누르면 <b>① 어디를 볼지 → ② 왜 그런지(규칙·논리 이유) → ③ 정답 실행·강조</b> 순서로 말풍선의 <b>다음 단계</b> 버튼과 함께 안내해요. 말풍선의 ✕로 언제든 닫을 수 있어요.</li>'
                 '<li><b>📌 이 장면 저장 · 🔗 이 판 공유하기</b> — ⋯(더 보기) 안의 ‘📌 이 장면 저장’은 지금 장면을 저장해 홈의 ‘막힌 장면 다시 풀기’에서 다시 도전하게 하고, ‘🔗 이 판 공유하기’는 문제 번호·난이도·규칙·생성 버전(<code>gen=1</code>)을 URL에 고정한 링크를 복사해 친구에게 같은 판을 보내 줍니다. 큰 글씨 모드를 켜면 카드·패·숫자와 버튼 터치 영역, 간격, 대비까지 함께 커집니다.</li></ul></section>')
    parts.append("</div>")
    return "\n        ".join(parts)


def faq_panel(items):
    parts = ['<div class="tool-panel" id="panel-faq">',
             f'<section><h2><span class="h-ico" aria-hidden="true">{ui("help", 18)}</span>자주 묻는 질문 (FAQ)</h2><div class="faq-list">']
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
  <li><b>캐스케이드</b>는 내림차순이면서 빨간색(♥♦)과 검정색(♠♣)이 번갈아 놓인 카드 묶음이면 옮길 수 있습니다. 예를 들어 ♠8 위에 ♥7, 그 위에 ♣6이 놓인 묶음은 함께 움직일 수 있습니다.</li>
  <li><b>빈 캐스케이드 줄</b>에는 어떤 카드나 묶음이든 놓을 수 있습니다.</li>
  <li><b>묶음 이동(슈퍼무브)</b> — 한 번에 옮길 수 있는 장수는 <b>(빈 프리셀 수 + 1) × 2^(빈 열 수)</b>입니다. 목적지가 빈 열이면 그 열은 2배 계산에서 빠집니다. (예: 빈 프리셀 2칸·빈 열 1개 → 3×2 = 6장)</li>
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
  <li>A·2처럼 더 이상 받침으로 쓰이지 않는 <b>안전한 카드</b>는 다음 수를 두면 파운데이션으로 자동으로 올라가고, 모든 카드가 파운데이션으로 올라갈 수 있는 상태가 되면 <b>자동 완성</b>이 자동으로 시작됩니다. (⚙️ 화면·테마 → 🪄 자동 도우미에서 끄고 켤 수 있습니다)</li>
</ul>
"""),
    ("🖱️", "조작 방법", """
<ol class="guide-steps">
  <li><b>원탭(1-Tap) 이동</b> — <b>원탭 이동</b>이 데스크톱·모바일 모두 기본으로 켜져 있어 카드를 한 번만 누르면 ① 파운데이션 → ② 이어 붙일 수 있는 열 → ③ 빈 열·빈 프리셀 순으로 가장 알맞은 곳으로 즉시 이동합니다. 상단 ‘⋯’(더 보기) 안의 ‘원탭 이동’ 단추로 끄고 켤 수 있습니다.</li>
  <li><b>클릭 이동</b> — 원탭 이동을 끈 상태에서는 옮길 카드(또는 묶음의 맨 위 카드)를 클릭해 선택한 뒤, 목적지 줄·프리셀·파운데이션을 클릭합니다.</li>
  <li><b>더블클릭</b> — 원탭 이동을 끈 상태에서 카드를 두 번 누르면 파운데이션 → 이어 붙일 수 있는 열 → 빈 프리셀 순으로 자동 이동합니다. (원탭 이동이 켜져 있으면 첫 클릭에서 이미 이동합니다)</li>
  <li><b>드래그 앤 드롭</b> — 카드를 꾹 누른 채 목적지까지 끌어 놓습니다. 마우스와 터치 모두 지원합니다.</li>
  <li><b>게임 번호</b> — 1부터 1,000,000 사이의 번호를 입력하면 같은 번호에서 항상 같은 카드 배치가 나옵니다.</li>
  <li><b>오늘의 도전</b> — 매일 자정에 바뀌는 오늘의 번호로 시작합니다. 완료하면 ‘지난 도전’ 달력과 게임 전적에 ✓로 표시됩니다.</li>
</ol>
<p class="note-text">승수·연승·최고 기록은 이 브라우저의 로컬 저장소에만 저장되며 서버로 전송되지 않습니다.</p>
"""),
]
FAQ["freecell"] = [
    ("프리셀과 클론다이크의 차이는 무엇인가요?", "클론다이크는 뒤집힌 카드를 하나씩 열어 가며 덱에서 카드를 뽑는 방식이고, 프리셀은 처음부터 52장 전부가 앞면으로 공개되어 4개의 임시 공간(프리셀)을 활용해 카드를 정리하는 퍼즐형 게임입니다. 프리셀은 거의 모든 판이 이론적으로 풀 수 있는 것으로 알려져 있습니다."),
    ("한 번에 여러 장의 카드 묶음을 옮길 수 있나요?", "네. 빨간색과 검정색이 번갈아 가며 내림차순으로 놓인 묶음(예: ♠8 ♥7 ♣6)이면 한 번에 목적지까지 옮길 수 있습니다. 한 번에 옮길 수 있는 장수는 (빈 프리셀 수 + 1) × 2^(빈 열 수)이며, 목적지가 빈 열이면 그 열은 2배 계산에서 빠집니다. 묶음의 맨 위 카드를 클릭하거나 드래그하면 묶음 전체가 움직입니다."),
    ("힌트는 어떤 기준으로 알려 주나요?", "① 파운데이션으로 바로 올릴 수 있는 카드, ② 프리셀에 있는 카드를 캐스케이드로 옮기는 수, ③ 캐스케이드 사이의 유효한 이동 순으로 찾고, 그중 앞면 카드를 드러내거나 빈 줄을 만들기 유리한 수를 우선 추천합니다."),
    ("자동 완성은 언제 동작하나요?", "남은 카드를 모두 파운데이션에 순서대로 올릴 수 있는 상태가 되면 별도 버튼 없이 자동으로 시작됩니다. 또 A·2처럼 안전한 카드(반대 색 두 수트의 바로 아래 숫자가 이미 파운데이션에 올라가 더 이상 받침으로 쓰이지 않는 카드)는 다음 수를 두면 파운데이션으로 자동으로 올라갑니다. ⚙️ 화면·테마의 🪄 자동 도우미에서 두 기능을 각각 끌 수 있고, ‘⋯’(더 보기) 안의 ‘⚡ 자동 완성’ 버튼으로 직접 시작할 수도 있습니다. 자동 이동 전 상태로는 되돌리기 한 번으로 돌아갈 수 있습니다."),
    ("게임 번호와 오늘의 도전은 어떻게 다른가요?", "게임 번호는 1~1,000,000 사이의 숫자로 카드 배치를 정하는 시드입니다. 같은 번호는 항상 같은 배치가 나옵니다. 오늘의 도전은 날짜를 기준으로 매일 새 번호가 정해지는 공용 게임 번호입니다."),
    ("게임 기록은 어디에 저장되나요?", "승수·연승·최고 기록·최근 기록은 서버가 아니라 지금 사용 중인 브라우저의 로컬 저장소(localStorage)에만 저장됩니다. 브라우저의 사이트 데이터를 지우면 기록도 함께 사라집니다. 다만 게임 화면의 ‘⚙️ 화면·테마’ 설정 안 ‘기록 백업·복원’에서 받은 기록 백업 코드를 저장해 두셨다면 언제든 복원할 수 있습니다."),
    ("모든 판이 정말 풀 수 있나요?", "네. 프리셀은 끝까지 풀 수 있는지 미리 확인한 판만 내요. 입력한 번호가 확인을 통과하지 못하면 미리 확인해 둔 판 목록에서 풀리는 판을 대신 불러오므로, 어떤 번호를 넣어도 풀리는 판만 열려요. 같은 번호는 항상 같은 판이 나와요."),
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
  <li><b>파운데이션</b>에는 같은 수트의 다음 숫자만 올릴 수 있습니다. A부터 시작합니다. 파운데이션 맨 위의 카드는 타블로(이어 붙일 수 있는 열, K는 빈 열)로 다시 내릴 수 있습니다.</li>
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
  <li>막히면 <b>되돌리기</b>와 <b>힌트</b>를 활용하세요. 모든 타블로 카드가 앞면이 되면 남은 카드를 모두 파운데이션에 올릴 수 있는지 판단해 <b>자동 완성</b>이 저절로 시작됩니다.</li>
</ul>
"""),
    ("🖱️", "조작 방법", """
<ol class="guide-steps">
  <li><b>덱 누르기</b> — 덱(또는 빈 덱 자리)을 누르면 카드를 뽑거나 버린 카드를 되돌립니다. 키보드 <b>Space</b>로도 뽑을 수 있습니다.</li>
  <li><b>원탭(1-Tap) 이동</b> — <b>원탭 이동</b>이 데스크톱·모바일 모두 기본으로 켜져 있어 카드·버린 카드·파운데이션 카드를 한 번만 누르면 ① 파운데이션 → ② 이어 붙일 수 있는 열 → ③ 빈 열(K) 순으로 가장 알맞은 곳으로 즉시 이동합니다. ‘⋯’(더 보기) 안의 ‘원탭 이동’ 단추로 끄고 켤 수 있습니다.</li>
  <li><b>클릭 이동</b> — 원탭 이동을 끈 상태에서는 카드를 클릭해 선택한 뒤 목적지를 클릭합니다.</li>
  <li><b>더블클릭</b> — 원탭 이동을 끈 상태에서 카드를 두 번 누르면 파운데이션(또는 옮길 수 있는 타블로 줄)으로 자동 이동합니다.</li>
  <li><b>드래그 앤 드롭</b> — 카드(묶음)를 끌어 목적지에 놓습니다. 마우스와 터치를 모두 지원합니다.</li>
  <li><b>1장 / 3장 뽑기</b> — ‘⋯’(더 보기) 안의 ‘1장 뽑기 / 3장 뽑기’ 단추로 전환합니다. 전환하면 같은 번호로 새 게임이 시작됩니다.</li>
  <li><b>되돌리기</b> — 이전 수를 몇 번이든 되돌릴 수 있습니다. (<b>Ctrl+Z</b>)</li>
</ol>
"""),
]
FAQ["klondike"] = [
    ("1장 뽑기와 3장 뽑기는 무엇이 다른가요?", "1장 뽑기는 덱을 누를 때마다 카드 1장이 버린 카드 더미로 넘어가고, 3장 뽑기는 최대 3장이 한 번에 넘어갑니다. 3장 뽑기는 같은 덱을 돌 때 선택지가 좁아져 난이도가 높습니다. 상단의 단추로 언제든 전환할 수 있습니다."),
    ("빈 타블로 줄에는 어떤 카드를 놓을 수 있나요?", "K(킹)만 놓을 수 있습니다. K 위에는 Q, J, 10처럼 빨간색과 검정색이 번갈아 가며 내림차순으로 이어지는 카드를 쌓을 수 있습니다."),
    ("덱이 비면 어떻게 하나요?", "버린 카드 더미가 남아 있으면 빈 덱 자리를 누르는 것만으로 버린 카드를 뒤집어 다시 덱으로 되돌립니다. 몇 번이든 반복할 수 있습니다."),
    ("더블클릭하면 어떻게 되나요?", "파운데이션에 올릴 수 있는 카드면 파운데이션으로 올라가고, 그렇지 않으면 옮길 수 있는 타블로 줄이 있는 경우 그곳으로 자동 이동합니다. 이동할 곳이 없으면 아무 일도 일어나지 않습니다."),
    ("자동 완성은 언제 시작되나요?", "모든 타블로 카드가 앞면으로 공개되면, 덱을 넘기며 가장 낮은 카드부터 올리는 것으로 남은 카드를 모두 정리할 수 있는지 판단해 별도 버튼 없이 자동으로 시작됩니다. A·2처럼 안전한 카드는 다음 수를 두면 파운데이션으로 자동으로 올라갑니다. ⚙️ 화면·테마의 🪄 자동 도우미에서 두 기능을 각각 끌 수 있고, ‘자동 완성’ 버튼으로 직접 시작할 수도 있습니다."),
    ("파운데이션에 올린 카드를 다시 내릴 수 있나요?", "네. 파운데이션 맨 위 카드를 클릭(또는 드래그)하면 타블로의 이어 붙일 수 있는 열로 내려옵니다. K는 빈 열로 내릴 수 있습니다."),
    ("기록은 어디에 저장되나요?", "승수·연승·최고 기록은 서버가 아니라 지금 쓰는 브라우저의 로컬 저장소에만 저장됩니다. 브라우저 데이터를 지우면 기록이 사라지며, 다른 기기와 자동으로 동기화되지 않습니다. 다만 게임 화면의 ‘⚙️ 화면·테마’ 설정 안 ‘기록 백업·복원’에서 받은 기록 백업 코드를 저장해 두셨다면 언제든 복원할 수 있습니다."),
    ("모든 판이 정말 풀 수 있나요?", "네. 1장 뽑기·3장 뽑기 모두 시작 배치에 해답이 있는지 자체 해법 검증기를 통과한 판만 출제합니다. 검증을 통과하지 못한 번호는 미리 검증해 둔 시드 풀의 판으로 대체되므로, 어떤 번호를 넣어도 해답이 있는 검증된 판만 열립니다."),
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
  <li><b>원탭(1-Tap) 이동</b> — <b>원탭 이동</b>이 데스크톱·모바일 모두 기본으로 켜져 있어 카드를 한 번만 누르면 같은 수트로 이어 붙일 수 있는 열을 우선으로, 이어 붙일 수 있는 다른 열이나 빈 열로 즉시 이동합니다. ‘⋯’(더 보기) 안의 ‘원탭 이동’ 단추로 끄고 켤 수 있습니다.</li>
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
    ("모든 판이 정말 풀 수 있나요?", "네. 1수트·2수트·4수트 모두 시작 배치에 해답이 있는지 자체 해법 검증기로 확인한 판만 출제합니다. 검증을 통과하지 못하면 미리 검증해 둔 시드 풀에서 검증된 판만 제공하므로, 어떤 번호를 넣어도 해답이 있는 시작 배치만 열립니다."),
    ("게임 기록은 어디에 저장되나요?", "승수·연승·최고 기록은 브라우저의 로컬 저장소에만 저장되며 서버로 전송되지 않습니다. 브라우저 데이터를 지우면 기록도 사라집니다. 다만 게임 화면의 ‘⚙️ 화면·테마’ 설정 안 ‘기록 백업·복원’에서 받은 기록 백업 코드를 저장해 두셨다면 언제든 복원할 수 있습니다."),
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
    ("스도쿠 기록도 저장되나요?", "네. 승리 횟수와 난이도별 최고 기록이 브라우저 로컬 저장소에 저장됩니다. 진행 중인 퍼즐은 숫자 입력·메모·지우기·경과 시간·실수 횟수·난이도/오늘의 퍼즐 여부를 입력할 때마다 자동 저장하므로, 페이지를 새로 고치거나 다시 접속해도 이어서 풀 수 있습니다. 완성하면 진행 저장이 정리됩니다. 다만 게임 화면의 ‘⚙️ 화면·테마’ 설정 안 ‘기록 백업·복원’에서 받은 기록 백업 코드를 저장해 두셨다면 언제든 복원할 수 있습니다."),
    ("스도쿠 진행 중인 퍼즐은 자동 저장되나요?", "네. 숫자를 넣거나 메모·지우기·되돌리기를 할 때마다 지금 퍼즐의 칸 값·메모·실수 횟수·경과 시간·난이도(또는 오늘의 퍼즐 여부)를 브라우저에 즉시 자동 저장합니다. 새로고침이나 재접속 시 그대로 복원되고, 새 퍼즐을 시작하면 그 판으로 덮어쓰며, 완성하면 진행 저장을 정리합니다."),
    ("키보드로만 풀 수 있나요?", "네. 화살표 키로 칸을 이동하고 1~9로 숫자를 입력하며, Backspace/Delete로 지우고, N으로 메모 모드를 전환하고, Ctrl+Z로 되돌릴 수 있습니다."),
    ("힌트 버튼은 무엇을 알려 주나요?", "‘💡 힌트’를 누르면 ① 어디를 볼지(칸 강조) → ② 왜 그런지(행·열·3×3 박스 소거로 단독 후보, 또는 행·열·박스에서 하나뿐인 숨은 단독 후보인지 논리 이유) → ③ 정답 실행(정답 숫자를 칸에 넣기) 순서로 말풍선의 ‘다음 단계’ 버튼과 함께 단계별로 안내합니다. 단독 후보가 없으면 후보가 가장 적은 칸을 안내합니다."),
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
  <li><b>🧭 추측 없는 판(No-Guess · 기본 켜짐)</b> — 첫 클릭 안전 구역 뒤로는 운에 맡겨 찍어야 하는 50:50 구역 없이, 주변 숫자만으로 끝까지 풀 수 있는 배치만 냅니다. ⚙️ 화면·테마에서 끄면 일반 무작위 배치로 진행합니다.</li>
  <li><b>💡 확정 추론 힌트</b> — 아무 칸이나 찍지 않고, 주변 숫자와 남은 지뢰 수를 함께 따져서 안전하거나 지뢰가 확정된 칸을 찾아 이유를 말해 줘요. 여러 숫자를 겹쳐 보거나 남은 지뢰 수까지 따진 결과도 알려 줘요.</li>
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
    ("고급 난이도는 화면이 작은 기기에서도 되나요?", "네. 고급(30×16) 보드는 화면 폭이 좁은 모바일·세로 화면에서 가로로 잘리지 않도록 16열 × 30행 세로 배치로 자동 회전해 보여 줍니다. 가로 화면·PC에서는 30×16 그대로 보이고, 가로로 스크롤할 수도 있습니다."),
    ("기록은 어디에 저장되나요?", "승리 횟수와 난이도별 최고 기록이 브라우저의 로컬 저장소에 저장됩니다. 서버로 전송되지 않으며 브라우저 데이터를 지우면 사라집니다. 다만 게임 화면의 ‘⚙️ 화면·테마’ 설정 안 ‘기록 백업·복원’에서 받은 기록 백업 코드를 저장해 두셨다면 언제든 복원할 수 있습니다."),
    ("힌트 버튼은 어떤 칸을 알려 주나요?", "‘💡 힌트’를 누르면 ① 어디를 볼지(칸 강조) → ② 왜 그런지(주변 숫자와 깃발, 남은 지뢰 수를 따져 안전이나 지뢰가 확정된 이유) → ③ 정답(안전이면 열기, 지뢰면 깃발) 순서로 말풍선의 ‘다음 단계’ 버튼과 함께 단계별로 안내합니다. 첫 클릭 전에는 ‘첫 클릭은 항상 안전해요’를 안내합니다."),
    ("추측 없는 판(No-Guess)이 정말 추측 없이 풀리나요?", "네. 추측 없는 판을 켜면 첫 클릭 안전 구역(첫 클릭 칸과 주변 8칸)을 피해 지뢰를 배치하고, 숫자만으로 끝까지 풀 수 있는지 계산으로 확인한 판만 냅니다. 빠른 탐색에서 좋은 배치를 찾지 못하면 미리 만들어 검증해 둔 무추측 배치 풀(대칭 변환으로 클릭한 칸에 맞춤)에서 가져오므로, 일반 무작위 판으로 넘어가는 일 없이 100% 추측 없는 판만 시작합니다."),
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
  <li>144장을 모두 제거하면 승리합니다. 이 사이트의 판은 모두 <b>해법을 검증한 배치</b>만 냅니다.</li>
</ol>
"""),
    ("🎯", "공략 팁", """
<ul class="tip-list">
  <li><b>높은 층부터</b> — 위층 패를 먼저 치우면 아래층 패의 위를 덮고 있는 패가 빠져 열린 패가 쉽게 늘어납니다.</li>
  <li><b>가장자리·긴 줄을 살리세요</b> — 양끝이 열려 있는 긴 줄의 패는 서로를 막지 않아 고를 수 있는 선택지가 많습니다.</li>
  <li><b>같은 패 4장의 짝을 골라 쓰세요.</b> 한쪽 짝을 먼저 없애고 남은 두 장이 서로 막히지 않는지도 확인하세요.</li>
  <li><b>화패·계절패는 아껴 두세요.</b> 화패(4장)와 계절패(4장)는 서로 짝이 돼서, 어느 쪽이 열려도 남은 두 장을 정리하기 쉬워요.</li>
  <li><b>중앙 기둥은 마지막에</b> — 거북이·피라미드는 가운데 탑이 높습니다. 탑을 먼저 허물면 아래층이 드러나 한결 쉬워집니다.</li>
  <li><b>막혔을 때</b> — 💡 힌트로 가능한 쌍을 확인하거나, ↶ 되돌리기로 이전 상태로 돌아가세요. 그래도 안 되면 🔀 섞기로 <b>남은 패만</b> 다시 풀 수 있는 배치로 바꿀 수 있습니다.</li>
</ul>
"""),
    ("🖱️", "조작 방법 · 레이아웃", """
<ol class="guide-steps">
  <li><b>패 두 장 고르기</b> — 밝게 빛나는 열린 패를 클릭(탭)하고, 같은 패 한 장을 더 클릭하면 두 패가 사라집니다. 첫 번째 패를 고르면 짝이 되는 열린 패가 초록빛으로 표시됩니다.</li>
  <li><b>열린 패 강조</b> — ‘⋯’(더 보기) 안의 ‘✨ 열린 패 강조’를 켜면 지금 고를 수 있는 패만 밝게, 막힌 패는 살짝 어둡게 표시합니다. 끄면 모든 패가 같은 밝기로 보입니다.</li>
  <li><b>힌트</b> — ‘💡 힌트’를 누르면 지금 바로 맞출 수 있는 두 패가 반짝입니다.</li>
  <li><b>되돌리기</b> — 제거한 패를 몇 번이든 되돌릴 수 있습니다. (<b>Ctrl+Z</b>, 모바일에서는 ‘⋯’ 안의 ↶ 되돌리기)</li>
  <li><b>섞기</b> — ‘🔀 섞기’는 남은 패만 다시 섞어 <b>해법을 검증한 배치</b>로 재구성합니다. 섞기도 되돌리기로 취소할 수 있습니다.</li>
  <li><b>레이아웃 3종</b> — ‘거북이(144패 기본)’, ‘성(Fortress)’, ‘피라미드(Pyramid)’ 단추로 판 모양을 바꿉니다. 같은 게임 번호로 새 판이 시작됩니다.</li>
  <li><b>게임 번호 · 오늘의 도전</b> — 1~1,000,000 사이의 번호를 넣으면 같은 번호에서 항상 같은 패 배치가 나옵니다. ‘오늘의 도전’은 매일 자정에 새로 정해지는 공용 번호입니다.</li>
</ol>
<p class="note-text">승리 횟수·연승·최고 기록·오늘의 도전 완료 여부는 이 브라우저의 로컬 저장소에만 저장됩니다.</p>
"""),
]
FAQ["mahjong"] = [
    ("어떤 패 두 장을 맞출 수 있나요?", "같은 모양의 패 두 장(예: 만수 3과 만수 3, 동풍과 동풍)을 맞출 수 있습니다. 화패(매·난·국·죽)는 화패끼리, 계절패(봄·여름·가을·겨울)는 계절패끼리 내용이 달라도 서로 짝이 됩니다."),
    ("‘열린 패’는 무슨 뜻인가요?", "위에 다른 패가 덮여 있지 않고, 같은 층에서 바로 왼쪽과 오른쪽이 둘 다 막혀 있지 않은 패입니다. 즉 한쪽 옆면이라도 비어 있으면 열린 패입니다. 밝게 빛나는 패가 지금 고를 수 있는 열린 패입니다."),
    ("모든 판이 정말 풀 수 있나요?", "네. 빈 판에 패를 놓는 대신, 없앨 수 있는 두 패를 차례로 비워 나가며 72쌍의 순서를 먼저 정하고 그 순서대로 패를 배치하기 때문에 모든 판에 해법이 있어요. 게임 번호가 같으면 같은 모양에서 항상 같은 판이 나오고, 오늘의 도전도 날짜마다 같은 방식으로 만들어져요."),
    ("힌트는 무엇을 알려 주나요?", "지금 제거할 수 있는 쌍 중 윗층 패를 우선으로 골라 두 패를 반짝이며 보여 주고, ‘윗층을 누르고 있거나 좌우가 열려 다음 패들을 풀어주는 우선 패예요.’ 같은 한 줄 전략 이유를 말풍선으로 함께 알려 줍니다."),
    ("막혔을 때는 어떻게 하나요?", "‘💡 힌트’로 지금 맞출 수 있는 쌍을 확인하거나, ‘↶ 되돌리기’로 이전 상태로 돌아가세요. 그때도 선택지가 없다면 ‘🔀 섞기’를 누르세요. 섞기는 남은 패만 다시 배치하며, 바뀐 배치도 항상 풀 수 있도록 재구성됩니다. 섞기 자체도 되돌리기로 취소할 수 있습니다. 막힌 상태에서는 ‘🔍 한 판 되짚기’ 버튼이 나타나 수순을 한 수씩 되짚으며 어느 수에서 짝이 고립됐는지 보여 줍니다."),
    ("레이아웃은 무엇이 다른가요?", "‘거북이’는 가장 널리 쓰이는 144패 클래식 판(87+36+16+4+1), ‘성’은 12×8 아래층(96패) 위에 8×6 성벽(48패)이 올라간 2층 판, ‘피라미드’는 9×8부터 3×2까지 계단을 쌓고 반 칸 어긋난 2×2 꼭대기를 올린 5층 판입니다. 세 레이아웃 모두 144패입니다."),
    ("기록은 어디에 저장되나요?", "승리 횟수·연승·최고 기록·최근 플레이·오늘의 도전 완료 여부는 서버가 아니라 지금 사용 중인 브라우저의 로컬 저장소(localStorage)에만 저장됩니다. 브라우저의 사이트 데이터를 지우면 기록도 함께 사라집니다. 다만 게임 화면의 ‘⚙️ 화면·테마’ 설정 안 ‘기록 백업·복원’에서 받은 기록 백업 코드를 저장해 두셨다면 언제든 복원할 수 있습니다."),
    ("큰 글씨 모드와 집중 사운드는 어디에서 켜나요?", "툴바의 ‘⚙️ 화면·테마’에서 큰 글씨 모드, 테이블 테마 7종(클래식 그린·미드나잇 네이비·다크 에메랄드·원목 우드·밤하늘·미니멀 화이트·로얄 골드), 카드 뒷면 5종, 집중 사운드(빗소리·화이트노이즈)와 화면 보기 옵션(큰 보드 모드·보드 줌·전체화면·왼손잡이 모드)을 켜고 끌 수 있습니다. 설정은 이 브라우저에 저장됩니다."),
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
  <li>144장을 모두 제거하면 클리어 — 이 사이트의 판은 모두 <b>해법을 검증한 배치</b>만 냅니다.</li>
</ol>
"""),
    ("🎯", "공략 팁", """
<ul class="tip-list">
  <li><b>바깥쪽 패부터</b> — 가장자리 패는 외곽 여백으로 바로 이어지기 쉬워 초반 선택지가 됩니다.</li>
  <li><b>직선·1번 꺾임을 우선</b> — 돌아서 2번 꺾는 것보다 짧은 경로로 지우는 편이 빈 길을 많이 남깁니다.</li>
  <li><b>가운데를 비워 통로를 만드세요</b> — 중앙의 패를 지울 수 있는 직선 통로가 생기면 사방의 패가 서로 이어지기 쉬워집니다.</li>
  <li><b>같은 패 4장을 활용</b> — 한 종류에 4장이 있으니 안쪽 두 장이 막혀 있으면 바깥쪽 짝부터 지워 길을 열어 보세요.</li>
  <li><b>화패·계절패는 서로 짝</b> — 매·난·국·죽은 화패끼리, 봄·여름·가을·겨울은 계절패끼리 맞습니다.</li>
  <li><b>막혔을 때</b> — 💡 힌트로 지금 이을 수 있는 쌍과 꺾임 수·이유를 확인하거나, ↶ 되돌리기로 이전 상태로 돌아가세요. 그래도 안 되면 🔀 섞기로 <b>남은 패만</b> 다시 풀 수 있는 배치로 바꿀 수 있습니다.</li>
</ul>
"""),
    ("🖱️", "조작 방법 · 꺾은선 연결", """
<ol class="guide-steps">
  <li><b>패 두 장 고르기</b> — 같은 패 한 장을 클릭(탭)하고 다른 한 장을 클릭하면 두 패를 잇는 <b>꺾은선 빔</b>이 번쩍 그려진 뒤 두 패가 사라집니다.</li>
  <li><b>힌트</b> — ‘💡 힌트’를 누르면 지금 이을 수 있는 쌍 두 장을 반짝이며 보여 주고, 연결 경로를 점선으로 미리 보여 주며, 말풍선에 <b>몇 번 꺾는 연결인지·왜 좋은 수인지</b>를 알려 줍니다. (예: ‘직선 또는 1번 꺾임으로 바로 지워 막힌 길을 여는 쌍이에요’)</li>
  <li><b>되돌리기</b> — 제거한 패나 섞은 배치를 몇 번이든 되돌릴 수 있습니다. (<b>Ctrl+Z</b>)</li>
  <li><b>섞기</b> — ‘🔀 섞기’는 남은 패만 다시 섞어 <b>해법을 검증한 배치</b>로 재구성합니다. 섞기도 되돌리기로 취소할 수 있습니다.</li>
  <li><b>판 모양</b> — 컴퓨터에서는 가로 18×8, 모바일(가로 720px 이하)에서는 세로 9×16 격자로 자동 전환되어 좁은 화면에 꼭 맞습니다.</li>
  <li><b>게임 번호 · 오늘의 도전</b> — 1~1,000,000 사이의 번호를 넣으면 같은 번호에서 항상 같은 패 배치가 나옵니다. ‘오늘의 도전’은 매일 자정에 새로 정해지는 공용 번호입니다.</li>
  <li><b>큰 글씨 · 테마 · 사운드 · 화면 보기</b> — ‘⚙️ 화면·테마’에서 큰 글씨 모드, 테이블 테마 7종, 카드 뒷면 5종, 집중 사운드와 함께 큰 보드 모드(기본 켜짐)·보드 줌(75~200%)·전체화면·왼손잡이 모드를 켜고 끌 수 있습니다.</li>
</ol>
<p class="note-text">승리 횟수·연승·최고 기록·오늘의 도전 완료 여부는 이 브라우저의 로컬 저장소에만 저장됩니다.</p>
"""),
]
FAQ["shisensho"] = [
    ("사천성은 어떤 규칙의 게임인가요?", "144장의 마작패를 격자에 펼쳐 놓고 같은 패 두 장을 빈 길로 이어 제거하는 퍼즐입니다. 선은 직선·1번 꺾임·2번 꺾임(최대 2회 꺾기)까지 가능하며, 보드 테두리 바깥의 외곽 여백을 지나는 연결도 허용됩니다."),
    ("왜 점선 경로와 빔이 보이다가 패가 사라지나요?", "두 패가 연결되면 그 경로를 따라 잠시 꺾은선 빔이 번쩍 그려지고, 곧 두 패가 사라집니다. 힌트를 누르면 추천 쌍의 연결 경로를 점선으로 미리 보여 줍니다."),
    ("모든 판이 정말 풀 수 있나요?", "네. 빈 판에 패를 채우는 대신, 없앨 수 있는 두 패를 차례로 비워 나가며 72쌍의 순서를 먼저 정하고 그 순서대로 패를 배치해요. 그래서 모든 판에 해법이 있어요. 게임 번호가 같으면 같은 판 모양에서 항상 같은 배치가 나와요."),
    ("힌트는 무엇을 알려 주나요?", "지금 이을 수 있는 쌍 중에서 꺾임 횟수가 적고, 그 쌍을 지웠을 때 이을 수 있는 쌍이 가장 많이 늘어나는 수를 골라 두 패를 반짝이고 점선 경로로 보여 주며, ‘1번 꺾임으로 바로 지워 막힌 길을 여는 쌍이에요’ 같은 이유를 말풍선으로 알려 줍니다."),
    ("막혔을 때는 어떻게 하나요?", "‘💡 힌트’로 지금 이을 수 있는 쌍을 확인하거나 ‘↶ 되돌리기’로 이전 상태로 돌아가세요. 그래도 선택지가 없다면 ‘🔀 섞기’를 누르세요. 섞기는 남은 패만 다시 배치하며, 바뀐 배치도 항상 풀 수 있도록 재구성됩니다. 섞기 자체도 되돌리기로 취소할 수 있습니다. 막힌 상태에서는 ‘🔍 한 판 되짚기’ 버튼이 나타나 수순을 한 수씩 되짚으며 어느 수에서 남은 짝이 고립됐는지 보여 줍니다."),
    ("모바일에서 판 모양은 어떻게 되나요?", "컴퓨터에서는 가로 18×8 격자, 모바일(720px 이하)에서는 세로 9×16 격자로 자동 전환됩니다. 두 판 모두 144장이며, 화면 폭에 맞춰 타일 크기가 자동으로 조절되어 가로 스크롤이 생기지 않습니다."),
    ("기록은 어디에 저장되나요?", "승리 횟수·연승·최고 기록·최근 플레이·오늘의 도전 완료 여부는 서버가 아니라 지금 사용 중인 브라우저의 로컬 저장소(localStorage)에만 저장됩니다. 브라우저의 사이트 데이터를 지우면 기록도 함께 사라집니다. 다만 게임 화면의 ‘⚙️ 화면·테마’ 설정 안 ‘기록 백업·복원’에서 받은 기록 백업 코드를 저장해 두셨다면 언제든 복원할 수 있습니다."),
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
  <li><b>렌주룰 금수 · 좌표 · 큰 글씨</b> — ‘금수(렌주룰)’ 틀기, ‘🔤 좌표’ 표시, ‘⚙️ 화면·테마’의 큰 글씨 모드(좌표를 크게 표시)·테이블 테마 7종·보드 줌을 제공합니다.</li>
  <li><b>무르기</b> — ‘↶ 무르기’는 AI대전에서 내 수와 AI 수를 함께 되돌립니다. (<b>Ctrl+Z</b>)</li>
</ol>
<p class="note-text">승리·패배·최고 기록·오늘의 대결 완료 여부는 이 브라우저의 로컬 저장소에만 저장됩니다.</p>
"""),
]
FAQ["gomoku"] = [
    ("AI 대전 난이도는 어떻게 다른가요?", "초급은 공격 성향이 강하고 가끔 상대의 위협을 놓쳐요. 중급은 5목 완성·4목·열린 3을 차단하며 1수 위협 계산으로 둡니다. 고급은 상대의 최선 응수와 내 후속수까지 견주는 3수 미니맥스 탐색과 이중 위협 차단으로 더 영리하게 둡니다."),
    ("렌주룰 금수는 무엇인가요?", "공식 렌주 규칙에서 흑에게만 적용되는 반칙입니다. 한 수로 열린 3을 두 개 만들면 3-3, 4목을 두 개 만들면 4-4, 6목 이상을 이으면 장목이 되어 흑은 그 자리에 둘 수 없습니다. 이 사이트는 기본적으로 자유 오목(금수 없음)이며, ‘금수(렌주룰)’ 버튼으로 켜고 끌 수 있습니다."),
    ("흑과 백을 바꿔서 둘 수 있나요?", "네. 툴바의 ‘흑 선공 / 백 후공’에서 고를 수 있습니다. 백을 고르면 AI(흑)가 먼저 첫 수를 둔 뒤 플레이어가 응수합니다. 2인 대전에서는 흑부터 번갈아 둡니다."),
    ("무르기는 어떻게 동작하나요?", "AI 대전에서는 내 최근 한 수와 그에 대한 AI의 응수를 함께 되돌리고 다시 내 차례로 돌아갑니다. 2인 대전에서는 직전 한 수만 되돌립니다."),
    ("힌트는 무엇을 알려 주나요?", "고급 AI 분석으로 지금 가장 좋은 자리 하나를 골라 청록색 고리로 표시하고, ‘상대의 열린 3을 막으면서 동시에 내 3줄을 잇는 자리예요’ 같은 이유를 말풍선으로 알려 줍니다."),
    ("마지막 착수와 5목은 어떻게 표시되나요?", "마지막으로 놓은 돌 중앙에 빨간 점이 표시되고, 5목이 완성되면 그 5개의 돌이 금빛으로 반짝입니다. 승리하면 색종이 연출과 함께 결과 모달(수·시간·점수·전적)이 뜨고, 보드의 ‘🔄 한 게임 더’ 배너로 바로 새 대국을 시작할 수 있습니다."),
    ("한 판 되짚기(복기)는 무엇인가요?", "대국이 끝나면 결과 모달이나 ‘🔄 한 게임 더’ 배너의 ‘🔍 한 판 되짚기’로 수순을 한 수씩(또는 슬라이더로) 되짚어 볼 수 있습니다. 기록된 수순을 기존 평가 엔진으로 다시 계산해 가장 크게 형세가 기운 ‘패착’ 수와 그때 더 좋았던 ‘대안 자리’를 보드 위에 표시하고, 왜 그 자리가 좋았는지 한 줄로 설명합니다."),
    ("기록은 어디에 저장되나요?", "AI 대전의 승리·패배 횟수, 최고 기록, 최근 플레이, 오늘의 대결 완료 여부는 서버가 아니라 지금 사용 중인 브라우저의 로컬 저장소(localStorage)에만 저장됩니다. 다만 게임 화면의 ‘⚙️ 화면·테마’ 설정 안 ‘기록 백업·복원’에서 받은 기록 백업 코드를 저장해 두셨다면 언제든 복원할 수 있습니다."),
]

GUIDE["kakuro"] = [
    ("🧭", "크로스 섬 규칙", """
<p><b>크로스 섬</b>은 검은 단서 칸에 적힌 <b>합계 숫자</b>에 맞춰 흰 칸에 <b>1~9</b>를 채우는 숫자 퍼즐입니다. 가로·세로로 이어진 흰 칸 한 구간에는 <b>같은 숫자를 두 번 쓸 수 없고</b>, 그 합이 단서 칸의 숫자와 같아야 합니다.</p>
<h3>단서 칸 읽는 법</h3>
<ul class="tip-list">
  <li><b>오른쪽 아래 숫자</b> — 그 칸 오른쪽으로 이어진 흰 칸들의 가로 합</li>
  <li><b>왼쪽 위 숫자</b> — 그 칸 아래쪽으로 이어진 흰 칸들의 세로 합</li>
</ul>
<h3>풀이 요령</h3>
<ul class="tip-list">
  <li>합이 작거나 큰 구간은 조합이 거의 정해집니다. 예: 합 3(2칸) → 1+2, 합 4(2칸) → 1+3, 합 17(2칸) → 8+9</li>
  <li>가로 구간과 세로 구간이 만나는 칸은 두 조건을 함께 만족하는 숫자 하나로 좁혀집니다</li>
  <li>확정되지 않은 칸은 <b>메모</b>로 후보 숫자를 작게 적어 두세요</li>
</ul>
<h3>난이도</h3>
<ul class="tip-list">
  <li><b>입문 5×5</b> · <b>보통 7×7</b> · <b>어려움 9×9</b> — 모든 퍼즐은 유일한 정답과 논리 풀이 가능성을 미리 검증했습니다</li>
  <li><b>오늘의 도전</b> — 날짜 시드로 매일 같은 보통(7×7) 퍼즐이 정해집니다</li>
</ul>"""),
    ("🔎", "화면과 조작", """
<ul class="tip-list">
  <li><b>숫자 패드(1~9 · 지우기)</b> — 칸을 누르고 숫자를 누르면 들어갑니다. 키보드 <kbd>1</kbd>~<kbd>9</kbd>, <kbd>Backspace</kbd>, 방향키 이동도 됩니다</li>
  <li><b>메모(연필)</b> — 켜 두면 숫자가 후보로 작게 적힙니다. 키보드 <kbd>N</kbd></li>
  <li><b>즉시 경고</b> — 구간 합을 넘거나 같은 숫자가 겹치면 칸이 붉게 표시됩니다</li>
  <li><b>되돌리기</b> — <kbd>Ctrl</kbd>+<kbd>Z</kbd> 또는 되돌리기 단추</li>
  <li><b>3단계 이유 힌트</b> — 1단계: 어느 칸인지 → 2단계: 왜 그 숫자인지 → 3단계: 숫자 채우기</li>
</ul>"""),
]
FAQ["kakuro"] = [
    ("한 구간에 같은 숫자를 두 번 써도 되나요?", "아니요. 가로 또는 세로로 이어진 흰 칸 한 구간에는 1~9 중 서로 다른 숫자만 들어갈 수 있습니다. 같은 숫자가 겹치면 칸이 붉게 표시됩니다."),
    ("합계를 넘으면 어떻게 되나요?", "구간에 들어간 숫자의 합이 단서 숫자를 넘으면 바로 경고가 표시됩니다. 되돌리기(Ctrl+Z)로 지우고 다시 넣으면 됩니다."),
    ("모든 퍼즐에 답이 하나뿐인가요?", "네. 수록된 모든 퍼즐은 파이썬 솔버로 유일한 정답(유일해)과 조합 후보 소거 논리만으로 끝까지 풀리는지를 미리 검증했습니다."),
    ("힌트는 어떻게 알려 주나요?", "1단계에서 지금 바로 넣을 수 있는 칸을 강조하고, 2단계에서 그 이유(예: ‘가로 합이 4이고 2칸이면 1+3만 가능해요. 세로 합 때문에 이 칸은 1이에요!’)를 설명하며, 3단계에서 숫자를 채워 줍니다."),
    ("오늘의 도전은 어떻게 다른가요?", "날짜를 시드로 오늘의 퍼즐이 정해져, 같은 날에는 누구나 같은 보통(7×7) 퍼즐에 도전합니다. ‘지난 도전’ 달력에서 지난 날짜를 골라 풀 수도 있습니다."),
    ("자동 저장은 되나요?", "칸에 숫자를 넣거나 메모할 때마다 진행 상태를 자동 저장합니다. 다른 게임에 다녀오거나 새로고침해도 이어서 풀 수 있습니다."),
    ("기록은 어디에 저장되나요?", "완성 횟수·최고 시간은 서버가 아니라 지금 사용 중인 브라우저의 로컬 저장소에만 보관됩니다."),
]

GUIDE["pyramid"] = [
    ("🧭", "피라미드 솔리테어 규칙", """
<p>피라미드 솔리테어는 52장 카드 중 <b>28장을 7줄 피라미드</b>로 깔고, 남은 24장은 덱(스톡)에 둡니다. 피라미드의 카드를 모두 없애면 이기는 카드 게임입니다.</p>
<h3>게임판 구성</h3>
<ul class="tip-list">
  <li><b>피라미드 7줄</b> — 맨 윗줄 1장부터 맨 아랫줄 7장까지 모두 28장입니다.</li>
  <li><b>열린 카드</b> — 아직 남아 있는 카드 중, 아래 두 칸(왼쪽·오른쪽)이 모두 비어 있는 카드만 열려 있습니다. 맨 아랫줄 카드는 처음부터 모두 열려 있습니다.</li>
  <li><b>덱(스톡)</b> — 남은 24장이 뒤집힌 채 쌓여 있습니다. 누를 때마다 맨 위 한 장을 뽑습니다.</li>
  <li><b>버린 카드 더미(웨이스트)</b> — 덱에서 뽑은 카드가 앞면으로 놓입니다. 맨 위 카드 한 장만 열려 있습니다.</li>
</ul>
<h3>짝 맞추기 규칙</h3>
<ol class="guide-steps">
  <li>열린 카드 두 장의 <b>숫자 합이 13</b>이면 두 장을 함께 없앨 수 있습니다. A=1, J=11, Q=12, K=13입니다.</li>
  <li>짝 예시: Q+A, J+2, 10+3, 9+4, 8+5, 7+6.</li>
  <li><b>K(13)는 한 장만으로</b> 없앨 수 있습니다.</li>
  <li>피라미드의 열린 카드끼리, 또는 피라미드 카드와 버린 카드 더미의 맨 위 카드를 짝지을 수 있습니다.</li>
  <li><b>버린 카드 더미의 맨 위 카드는 한 장뿐</b>이라, 그 카드가 가려지면 다음 카드를 뽑아야 합니다.</li>
  <li><b>재활용</b> — 덱이 비면 버린 카드 더미를 뒤집어 다시 덱으로 돌릴 수 있습니다. 기본은 <b>2회</b>, ‘재활용 5회’로 바꿀 수 있습니다.</li>
</ol>
"""),
    ("🎯", "공략 팁", """
<ul class="tip-list">
  <li><b>K는 보이면 바로 없애세요.</b> K는 다른 카드를 기다리지 않고 혼자 없앨 수 있어요.</li>
  <li><b>아래 카드를 드러내는 짝</b>을 우선하세요. 피라미드에서 카드를 없애면 그 위 카드가 새로 열립니다.</li>
  <li><b>덱을 뽑기 전에</b> 지금 없앨 수 있는 짝이 없는지 먼저 살펴보세요. 버린 카드 더미는 맨 위 한 장만 쓰므로 순서가 중요합니다.</li>
  <li><b>버린 카드 더미 맨 위</b>와 피라미드 카드를 짝지으면 덱을 덜 쓰고도 피라미드를 비울 수 있어요.</li>
  <li><b>재활용 횟수</b>를 다 써 버리면 더는 덱을 돌릴 수 없으니, 마지막 재활용 전에 짝을 최대한 정리해 두세요.</li>
  <li>막히면 <b>되돌리기</b>로 이전 수로 돌아가 다른 짝을 시도하거나 <b>힌트</b>의 3단계 안내를 따라가 보세요.</li>
</ul>
"""),
    ("🖱️", "조작 방법", """
<ol class="guide-steps">
  <li><b>짝 없애기</b> — 카드를 한 장 누르면 노란 테두리로 선택됩니다. 이어서 합이 13이 되는 다른 열린 카드를 누르면 두 장이 함께 사라집니다. K는 한 번 누르면 바로 없어집니다.</li>
  <li><b>선택 취소</b> — 선택한 카드를 다시 누르거나 <b>Esc</b>를 누르면 선택이 풀립니다.</li>
  <li><b>덱 뽑기</b> — 덱(또는 빈 덱 자리)을 누르면 카드를 한 장 뽑고, 덱이 비어 있으면 재활용합니다. <b>Space</b>로도 뽑을 수 있습니다.</li>
  <li><b>되돌리기</b> — <b>Ctrl+Z</b> 또는 ‘되돌리기’ 버튼으로 몇 번이든 되돌릴 수 있습니다.</li>
  <li><b>힌트</b> — ① 어느 카드인지 강조 → ② 왜 그 짝이 좋은지(합 13·새로 열리는 카드) → ③ 실행 안내 순서로 알려 줍니다.</li>
</ol>
"""),
]
FAQ["pyramid"] = [
    ("짝이 되는 숫자는 어떻게 되나요?", "A=1, 2~10은 숫자 그대로, J=11, Q=12, K=13입니다. 두 장의 합이 13이면 짝이 됩니다. Q(12)+A(1), J(11)+2, 10+3, 9+4, 8+5, 7+6이 모두 짝이고, K(13)는 한 장만으로 없앨 수 있습니다."),
    ("어떤 카드를 없앨 수 있나요?", "다른 카드에 가려지지 않은 ‘열린 카드’만 없앨 수 있습니다. 피라미드에서는 아래 두 칸이 모두 비어 있는 카드가 열린 카드이고, 덱에서 뽑은 카드는 버린 카드 더미의 맨 위 한 장만 열려 있습니다."),
    ("덱은 몇 번까지 돌릴 수 있나요?", "기본은 2회이고, 툴바의 ‘재활용 2회 / 재활용 5회’로 바꿀 수 있습니다. 덱이 비었을 때 덱 자리를 누르면 버린 카드 더미를 뒤집어 다시 덱으로 돌립니다."),
    ("점수와 기록은 어떻게 계산되나요?", "짝을 없앨 때마다 점수를 얻고, 피라미드 28장을 모두 없애면 승리합니다. 승수·연승·최고 시간은 난이도별로 이 브라우저에 저장됩니다."),
    ("오늘의 도전은 어떻게 다른가요?", "날짜를 시드로 카드 배치를 정하기 때문에 같은 날에는 누구나 같은 배치로 도전합니다. ‘지난 도전’ 달력에서 지난 날짜의 판을 다시 열 수 있고, ‘이 판 공유하기’로 같은 판 링크를 보낼 수 있습니다."),
    ("자동 저장은 되나요?", "짝을 없애거나 덱을 뽑을 때마다 진행 상태를 자동 저장합니다. 다른 게임에 다녀오거나 새로고침해도 하던 판을 그대로 이어서 열 수 있어요."),
    ("모든 판이 풀리나요?", "피라미드 솔리테어는 카드 배치에 따라 막히는 판이 나올 수 있습니다. 막히면 되돌리기로 다른 짝을 시도하거나 새 게임으로 새 배치에 도전해 보세요."),
]

GUIDE["nonogram"] = [
    ("🧭", "노노그램 규칙", """
<p>노노그램(네모로직)은 <b>행과 열의 숫자 단서</b>를 읽고 칸을 칠해 숨은 픽셀 그림을 완성하는 논리 퍼즐입니다. 모든 퍼즐은 <b>답이 하나뿐임을 확인한 도안</b>만 냅니다.</p>
<h3>단서 읽는 법</h3>
<ul class="tip-list">
  <li><b>행 단서</b> — 왼쪽의 숫자는 그 행에서 <b>이어서 칠해야 하는 칸 수</b>를 순서대로 나타냅니다. 예를 들어 <b>3 1</b>은 세 칸 이어서, 한 칸 띄우고, 한 칸을 칠한다는 뜻입니다.</li>
  <li><b>열 단서</b> — 위쪽의 숫자도 같은 규칙으로 그 열에 적용됩니다.</li>
  <li>서로 다른 숫자 덩어리 사이에는 <b>반드시 한 칸 이상 빈칸(X)</b>이 있습니다.</li>
  <li>단서 순서는 바뀌지 않습니다. 칠한 칸이 단서와 맞으면 그 줄의 숫자가 <b>자동으로 회색</b>이 됩니다.</li>
</ul>
<h3>난이도</h3>
<ul class="tip-list">
  <li><b>입문 5×5</b> — 처음 시작하기 좋은 작은 그림.</li>
  <li><b>보통 10×10</b> — 기본 난이도. 오늘의 퍼즐도 이 크기입니다.</li>
  <li><b>어려움 15×15</b> — 한 줄에 숫자가 여러 개인 큰 그림.</li>
</ul>
"""),
    ("🎯", "공략 팁", """
<ul class="tip-list">
  <li><b>다 채울 수 있는 줄부터</b> — 예를 들어 5칸 줄에 단서가 <b>5</b>면 다섯 칸 모두 칠합니다. <b>4</b>면 어느 위치든 가운데 세 칸은 반드시 칠해집니다.</li>
  <li><b>X도 단서예요</b> — 칠하지 않을 칸에 X를 표시해 두면 다음 추리가 쉬워집니다. PC에서는 <b>오른쪽 클릭</b>, 모바일·태블릿에서는 <b>X 표시</b> 버튼을 켜고 누르세요.</li>
  <li><b>줄이 겹치는 곳을 보세요</b> — 행에서 칠한 칸은 열 단서에도 힌트가 됩니다. 칠한 칸을 기준으로 열을 다시 보면 확정되는 칸이 자주 나옵니다.</li>
  <li><b>확정되지 않은 칸은 비워 두세요.</b> 짐작으로 칠하기보다 확실한 칸만 칠하는 편이 빠릅니다.</li>
  <li>막히면 <b>힌트</b>를 누르세요. 지금 확정할 수 있는 줄과 칸을 이유와 함께 알려 줍니다.</li>
</ul>
"""),
    ("🖱️", "조작 방법", """
<ol class="guide-steps">
  <li><b>채우기 / X 표시</b> — 아래 도구에서 ‘채우기’ 또는 ‘X 표시’를 고르고 칸을 누릅니다. 이미 표시된 칸을 같은 모드로 다시 누르면 지워집니다.</li>
  <li><b>PC 마우스</b> — 왼쪽 클릭은 채우기, <b>오른쪽 클릭은 X 표시</b>입니다. 누른 채 끌면 지나간 칸이 연속으로 칠해집니다.</li>
  <li><b>모바일 드래그</b> — 손가락으로 누른 채 끌면 지나간 칸이 연속으로 칠해집니다.</li>
  <li><b>되돌리기</b> — <b>Ctrl+Z</b> 또는 ‘되돌리기’ 버튼으로 이전 상태로 돌아갑니다.</li>
  <li><b>완성</b> — 모든 칸이 정답과 같아지면 숨은 그림이 컬러로 공개되고 제목이 나타납니다.</li>
</ol>
"""),
]
FAQ["nonogram"] = [
    ("노노그램과 네모로직은 같은 게임인가요?", "네. 같은 퍼즐을 부르는 다른 이름입니다. 숫자 단서대로 칸을 칠해 숨은 그림을 완성한다는 점도 같습니다."),
    ("답이 여러 개인 퍼즐은 없나요?", "없습니다. 출제하는 모든 도안은 답이 정확히 하나뿐인지 컴퓨터로 확인한 그림입니다."),
    ("실수로 잘못 칠하면 알려 주나요?", "노노그램은 정답을 직접 알려 주지 않고 논리로 푸는 퍼즐이라, 칠한 칸이 틀렸다고 바로 표시하지 않습니다. 대신 힌트가 지금 확정할 수 있는 칸을 이유와 함께 알려 주고, 되돌리기로 언제든 되돌릴 수 있습니다."),
    ("완성하면 무엇이 나오나요?", "각 퍼즐에는 직접 만든 픽셀 그림과 제목이 있습니다. 모든 칸을 정확히 맞추면 흑백 칸이 컬러 그림으로 바뀌며 제목이 공개됩니다."),
    ("오늘의 퍼즐은 어떻게 다른가요?", "날짜를 기준으로 매일 같은 10×10 퍼즐이 정해집니다. ‘지난 도전’ 달력에서 지난 날짜의 퍼즐을 다시 열 수 있고, ‘이 판 공유하기’로 같은 퍼즐 링크를 보낼 수 있습니다."),
    ("자동 저장은 되나요?", "칸을 칠하거나 X를 표시할 때마다 진행 상태를 자동 저장합니다. 다른 게임에 다녀오거나 새로고침해도 하던 퍼즐을 그대로 이어서 풀 수 있어요."),
    ("기록은 어디에 저장되나요?", "완성 횟수·최고 시간은 서버가 아니라 지금 사용 중인 브라우저의 로컬 저장소에만 저장됩니다. ‘⚙️ 화면·테마’ 설정 안의 ‘기록 백업·복원’으로 다른 기기에 옮길 수 있습니다."),
]

GUIDE["memory"] = [
    ("🧭", "기억력 카드 짝 맞추기 규칙", """
<p><b>기억력 카드 짝 맞추기</b>는 뒤집힌 트럼프 카드를 <b>두 장씩 뒤집어</b> 같은 카드 두 장(짝)을 모두 찾아내는 전통 기억력 게임입니다.</p>
<h3>게임판과 규칙</h3>
<ul class="tip-list">
  <li>카드 <b>두 장</b>을 차례로 뒤집어요. 무늬와 숫자가 같으면 짝이 맞아 반짝이며 그대로 열린 채 남습니다</li>
  <li>짝이 아니면 잠깐 보여준 뒤 다시 뒤집혀요. 이때 <b>어떤 카드가 어디에 있었는지</b> 기억해 두는 것이 핵심이에요</li>
  <li>짝을 연달아 맞히면 <b>연속 콤보</b> 보너스로 최고 콤보가 기록됩니다</li>
  <li>모든 짝을 맞히면 승리! 뒤집기 횟수와 시간으로 기록을 남깁니다</li>
</ul>
<h3>난이도</h3>
<ul class="tip-list">
  <li><b>쉬움 4×3</b> (12장 · 6쌍) · <b>보통 4×4</b> (16장 · 8쌍) · <b>어려움 6×4</b> (24장 · 12쌍)</li>
  <li><b>오늘의 도전</b> — 날짜 시드로 매일 같은 보통(4×4) 판이 정해집니다</li>
</ul>"""),
    ("🔎", "화면과 조작", """
<ul class="tip-list">
  <li><b>카드 뒤집기</b> — 카드를 누르면(또는 키보드 <kbd>1</kbd>~<kbd>9</kbd>로 칸 번호) 부드럽게 뒤집힙니다</li>
  <li><b>카드 뒷면 5종</b> — ‘화면·테마’ 설정에서 해금한 카드 뒷면(클래식 블루·한지 아이보리·다크 에메랄드·밤하늘·로얄 골드)을 그대로 쓸 수 있어요</li>
  <li><b>3단계 이유 힌트</b> — 1단계: 기억해 둔 짝 카드 두 곳 강조 → 2단계: 왜 그 두 장이 짝인지 설명 → 3단계: 짝 하나 채우기</li>
  <li><b>되돌리기</b> — 직전 동작을 되돌립니다 (<kbd>Ctrl</kbd>+<kbd>Z</kbd>)</li>
  <li><b>배우기</b> — 첫 카드 뒤집기 → 짝 카드 찾기 → 다른 카드 기억하기 → 기억으로 짝 맞히기</li>
</ul>"""),
]
FAQ["memory"] = [
    ("짝 카드 두 장은 어떤 기준으로 맞추나요?", "무늬(스페이드·하트·다이아·클럽)와 숫자가 모두 같은 카드 두 장이 짝입니다."),
    ("짝이 아닌 두 카드는 어떻게 되나요?", "잠깐 보여준 뒤 약 0.8초 후 다시 뒤집힙니다. 그동안 다른 카드는 누를 수 없어요."),
    ("연속 콤보는 어떻게 오르나요?", "짝을 맞힐 때마다 콤보가 1씩 오르고, 틀리면 0으로 돌아갑니다. 가장 큰 콤보가 기록에 남습니다."),
    ("힌트는 어떻게 알려 주나요?", "1단계에서 아까 열어 본 짝 카드 두 곳을 반짝이며 보여 주고, 2단계에서 ‘아까 열었던 하트 7과 같은 짝이 이 근처에 있어요’처럼 이유를 설명하며, 3단계에서 짝 하나를 채워 줍니다."),
    ("오늘의 도전은 어떻게 다른가요?", "날짜를 시드로 오늘의 판이 정해져, 같은 날에는 누구나 같은 4×4 판에 도전합니다. ‘지난 도전’ 달력에서 지난 날짜를 골라 풀 수도 있습니다."),
    ("자동 저장은 되나요?", "카드를 뒤집을 때마다 진행 상태를 자동 저장합니다. 다른 게임에 다녀오거나 새로고침해도 이어서 할 수 있습니다."),
    ("기록은 어디에 저장되나요?", "완성 횟수·최고 시간은 서버가 아니라 지금 사용 중인 브라우저의 로컬 저장소에만 보관됩니다."),
]

# ---------------------------------------------------------------------------
# 게임별 플레이 영역 HTML
# ---------------------------------------------------------------------------
BOARD_CARD = """
      <div class="board-wrap">
        <div class="board-scroll">
          <div class="game-board {cls}" id="board">
            <div class="board-inner" id="boardInner">
              <div class="side-panel side-left" id="sideLeft"></div>
              <div class="top-row" id="topRow"></div>
              <div class="tableau-row" id="tabRow"></div>
              <div class="side-panel side-right" id="sideRight"></div>
            </div>
          </div>
        </div>
        <div class="game-overlay" id="overlay" hidden></div>
      </div>"""

# ---------------------------------------------------------------------------
# 화면·테마 설정 (큰 글씨 모드 · 테이블 테마 4종 · 집중 사운드)
# ---------------------------------------------------------------------------
SETTINGS_BTN = f"""<div class="toolbar-group tb-desk tb-settings-group">
          <button type="button" class="btn small settings-btn" id="btn-settings" aria-haspopup="true" aria-expanded="false" aria-controls="settingsPop" aria-label="화면·테마 설정" title="화면·테마 설정">{ui('gear', 14)}<span class="tb-hide"> 화면·테마</span></button>
        </div>"""

MORE_BTN = f"""<div class="toolbar-group tb-more-group">
          <button type="button" class="btn small ghost tb-more" id="btn-tb-more" aria-expanded="false" aria-label="더 많은 조작 보기" title="더 많은 조작">{ui('more', 16)}</button>
        </div>"""

# 모든 게임 공통: 막힌 장면 저장 + 같은 판 공유 링크(?seed=&mode=&gen=1)
SHARE_SCENE_GROUP = f"""<div class="toolbar-group tb-extra">
          <button type="button" class="btn small" id="btn-save-scene" title="지금 장면을 저장해 홈에서 다시 도전">{ui('pin', 14)} 이 장면 저장</button>
          <button type="button" class="btn small" id="btn-share" title="같은 판 링크 복사">{ui('link', 14)} 이 판 공유하기</button>
          <button type="button" class="btn small" id="btn-share-num" title="판 번호와 링크를 복사해 보내기">{ui('share', 14)} 판 번호 공유</button>
          <button type="button" class="btn small" id="btn-share-kakao" title="카카오톡 등으로 공유 (모바일 공유 창 · PC는 링크 복사)">{ui('share', 14)} 카카오톡 공유</button>
        </div>"""

SETTINGS_POP = f"""<div class="settings-pop" id="settingsPop" hidden role="dialog" aria-label="화면·테마 설정">
        <div class="sp-row sp-mineonly">
          <div class="sp-label">{ui('compass', 14)} 추측 없는 판 (No-Guess)</div>
          <button type="button" class="toggle-btn sp-noguess" id="opt-noguess" aria-pressed="true">{ui('compass', 14)} 추측 없는 판</button>
          <p class="sp-desc">첫 클릭 안전 구역 뒤로는 운에 맡겨 찍어야 하는 50:50 구역 없이, 논리만으로 끝까지 풀 수 있는 지뢰 배치만 냅니다. 끄면 일반 무작위 배치로 진행합니다.</p>
        </div>
        <div class="sp-row sp-challenge">
          <div class="sp-label">{ui('flame', 14)} 챌린지 모드 (선택 — 끄면 느긋한 기본 플레이)</div>
          <button type="button" class="toggle-btn sp-nohint" id="opt-nohint" aria-pressed="false">{ui('shield', 14)} 무힌트 챌린지</button>
          <button type="button" class="toggle-btn sp-timer" id="opt-timer" aria-pressed="false">{ui('bolt', 14)} 3분 타임어택</button>
          <p class="sp-desc">켜면 힌트 버튼이 잠기거나 3:00 카운트다운이 시작됩니다. 기본 플레이는 그대로이고, 새 게임을 시작하면 타이머도 3:00으로 돌아갑니다.</p>
        </div>
        <div class="sp-row sp-badge-row">
          <div class="sp-label">{ui('trophy', 14)} 달성 배지 · 연속 달성</div>
          <button type="button" class="btn small" id="btn-badge-open">{ui('trophy', 14)} 내 배지 보기</button>
          <p class="sp-desc">한 판 클리어·콤보·오늘의 도전을 이어 가면 배지가 모입니다. 획득 현황과 연속 일수를 확인해 보세요.</p>
        </div>
        <div class="sp-row sp-backup-row">
          <div class="sp-label">{ui('save', 14)} 기록 백업·복원</div>
          <button type="button" class="btn small" id="btn-backup" aria-haspopup="dialog">{ui('save', 14)} 기록 백업·복원</button>
          <p class="sp-desc">기록은 이 브라우저에만 저장됩니다. 아래 ‘기록 백업·복원’에서 받은 백업 코드(MD1…)로 다른 기기·브라우저에 옮기거나 합칠 수 있어요.</p>
        </div>
        <div class="sp-row">
          <div class="sp-label">{ui('shield', 14)} 큰 글씨 모드 (시니어·눈 편한 모드)</div>
          <button type="button" class="toggle-btn sp-bigfont" id="opt-bigfont" aria-pressed="false">{ui('bigText', 14)} 큰 글씨 모드</button>
          <p class="sp-desc">카드 숫자·문양, 스도쿠·지뢰찾기 숫자, 마작패·사천성 패 문양, 오목 좌표를 더 크고 굵게 보여 줍니다.</p>
        </div>
        <div class="sp-row sp-view-row">
          <div class="sp-label">{ui('tap', 14)} 화면 보기 · 보드 조작 <span class="sp-sub">(큰 보드 · 줌 · 전체화면 · 왼손)</span></div>
          <div class="view-controls">
            <button type="button" class="toggle-btn sp-bigboard" id="opt-bigboard" aria-pressed="true" title="게임 화면 폭을 넓혀 보드를 더 크게 보여 줍니다 (기본 켜짐)">{ui('bigText', 14)} 큰 보드 모드</button>
            <button type="button" class="toggle-btn sp-lefthand" id="opt-lefthand" aria-pressed="false" title="아래 버튼과 보드 좌우를 왼손 기준으로 바꿉니다">{ui('tap', 14)} 왼손잡이 모드</button>
            <button type="button" class="btn small" id="btn-fs" aria-pressed="false" title="브라우저 전체화면으로 게임판을 크게 봅니다">{ui('share', 14)} <span class="fs-txt">전체화면</span></button>
            <span class="zoom-ctl" role="group" aria-label="보드 줌">
              <button type="button" class="btn small" id="btn-zoom-out" aria-label="보드 축소" title="보드 축소">−</button>
              <b id="zoomVal" aria-live="polite">100%</b>
              <button type="button" class="btn small" id="btn-zoom-in" aria-label="보드 확대" title="보드 확대">+</button>
            </span>
          </div>
          <p class="sp-desc">큰 보드 모드(기본 켜짐)는 데스크톱에서 게임 화면을 넓혀 카드·보드를 더 크게 보여 줍니다. 줌은 보드만 75~200%로 키우며, 키운 보드는 좌우로 밀어 볼 수 있어요(모바일 지뢰찾기 고급·사천성 칸이 작을 때 유용).</p>
        </div>
        <div class="sp-row">
          <div class="sp-label">{ui('wand', 14)} 자동 도우미 (프리셀·클론다이크)</div>
          <button type="button" class="toggle-btn sp-autofound" id="opt-autofound" aria-pressed="true">{ui('sparkle', 14)} 안전한 카드 자동 올리기</button>
          <button type="button" class="toggle-btn sp-autocomplete" id="opt-autocomplete" aria-pressed="true">{ui('bolt', 14)} 자동 완성 자동 시작</button>
          <p class="sp-desc">A·2처럼 더 이상 받침으로 쓰이지 않는 안전한 카드는 파운데이션으로 자동으로 올라가고, 남은 카드를 모두 정리할 수 있게 되면 자동 완성이 시작됩니다.</p>
        </div>
        <div class="sp-row sp-cardonly">
          <div class="sp-label">{ui('palette', 14)} 4색 카드 (♠검 ♥빨 ♦파 ♣초)</div>
          <button type="button" class="toggle-btn sp-fourcolor" id="opt-fourcolor" aria-pressed="false">{ui('palette', 14)} 4색 카드</button>
          <p class="sp-desc">다이아몬드(♦)를 선명한 파랑, 클럽(♣)을 선명한 초록으로 표시해 무늬를 더 쉽게 구분합니다.</p>
        </div>
        <div class="sp-row sp-phoneonly">
          <div class="sp-label">{ui('phone', 14)} 모바일 엄지 조작 바</div>
          <button type="button" class="toggle-btn sp-thumbbar" id="opt-thumbbar" aria-pressed="true">{ui('phone', 14)} 엄지 조작 바</button>
          <p class="sp-desc">모바일(720px 이하) 화면 아래에 되돌리기·힌트·새 게임 버튼을 고정해 엄지로 바로 누를 수 있게 합니다.</p>
        </div>
        <div class="sp-row">
          <div class="sp-label">{ui('palette', 14)} 테이블 테마 <span class="sp-sub">(승리·연속 달성으로 해금)</span></div>
          <div class="theme-swatches" role="radiogroup" aria-label="테이블 테마">
            <button type="button" class="theme-swatch" data-table-theme="green" data-label="클래식 그린" role="radio" aria-checked="true"><span class="sw-dot green"></span>클래식 그린</button>
            <button type="button" class="theme-swatch" data-table-theme="navy" data-label="미드나잇 네이비" role="radio" aria-checked="false"><span class="sw-dot navy"></span>미드나잇 네이비</button>
            <button type="button" class="theme-swatch" data-table-theme="emerald" data-label="다크 에메랄드" role="radio" aria-checked="false"><span class="sw-dot emerald"></span>다크 에메랄드</button>
            <button type="button" class="theme-swatch" data-table-theme="wood" data-label="원목 우드" role="radio" aria-checked="false"><span class="sw-dot wood"></span>원목 우드</button>
            <button type="button" class="theme-swatch" data-table-theme="sky" data-label="밤하늘" role="radio" aria-checked="false"><span class="sw-dot sky"></span>밤하늘</button>
            <button type="button" class="theme-swatch" data-table-theme="white" data-label="미니멀 화이트" role="radio" aria-checked="false"><span class="sw-dot white"></span>미니멀 화이트</button>
            <button type="button" class="theme-swatch" data-table-theme="gold" data-label="로얄 골드" role="radio" aria-checked="false"><span class="sw-dot gold"></span>로얄 골드</button>
          </div>
          <p class="sp-desc">기본 ‘클래식 그린’은 바로 쓸 수 있고, 나머지 테마는 누적 승리·3일 연속·5종 클리어·골드 티어를 달성하면 해금됩니다. 잠긴 테마에는 해금 조건과 현재 진행도가 보여요.</p>
        </div>
        <div class="sp-row sp-cardback-row">
          <div class="sp-label">{ui('sparkle', 14)} 카드 뒷면 <span class="sp-sub">(보상 해금)</span></div>
          <div class="theme-swatches back-swatches" role="radiogroup" aria-label="카드 뒷면">
            <button type="button" class="theme-swatch back-swatch" data-cardback="classic" data-label="클래식 블루" role="radio" aria-checked="true"><span class="sw-dot cb-classic"></span>클래식 블루</button>
            <button type="button" class="theme-swatch back-swatch" data-cardback="hanji" data-label="한지 아이보리" role="radio" aria-checked="false"><span class="sw-dot cb-hanji"></span>한지 아이보리</button>
            <button type="button" class="theme-swatch back-swatch" data-cardback="emerald" data-label="다크 에메랄드" role="radio" aria-checked="false"><span class="sw-dot cb-emerald"></span>다크 에메랄드</button>
            <button type="button" class="theme-swatch back-swatch" data-cardback="nightsky" data-label="밤하늘" role="radio" aria-checked="false"><span class="sw-dot cb-nightsky"></span>밤하늘</button>
            <button type="button" class="theme-swatch back-swatch" data-cardback="gold" data-label="로얄 골드" role="radio" aria-checked="false"><span class="sw-dot cb-gold"></span>로얄 골드</button>
          </div>
          <p class="sp-desc">카드 뒤집힌 면의 무늬를 바꿉니다. 누적 3승(한지) · 3일 연속(다크 에메랄드) · 누적 7승(밤하늘) · 누적 10승(로얄 골드)에 차례로 열립니다.</p>
        </div>
        <div class="sp-row">
          <div class="sp-label">{ui('soundOn', 14)} 집중 사운드 (100% Web Audio 합성)</div>
          <div class="ambient-opts" role="radiogroup" aria-label="집중 사운드">
            <button type="button" class="ambient-opt" data-ambient="off" role="radio" aria-checked="true">끔</button>
            <button type="button" class="ambient-opt" data-ambient="rain" role="radio" aria-checked="false">{ui('rain', 13)} 빗소리</button>
            <button type="button" class="ambient-opt" data-ambient="noise" role="radio" aria-checked="false">{ui('flame', 13)} 화이트노이즈</button>
          </div>
          <p class="sp-desc">외부 오디오 파일 없이 합성한 앰비언트입니다. 첫 터치·클릭 후에 재생되며, 효과음과 따로 켜고 끌 수 있습니다.</p>
        </div>
      </div>"""

PLAY = {}

PLAY["freecell"] = f"""
      <div class="game-toolbar">
        <div class="toolbar-group tb-primary">
          <button type="button" class="btn primary small" id="btn-new">{ui('refresh', 14)} 새 게임</button>
          <button type="button" class="btn small" id="btn-undo">{ui('undo', 14)} 되돌리기</button>
          <button type="button" class="btn small" id="btn-hint">{ui('bulb', 14)} 힌트</button>
        </div>
        <div class="toolbar-group tb-desk">
          <button type="button" class="btn small" id="btn-daily">{ui('calendar', 14)} 오늘의 도전</button>
          <button type="button" class="btn small" id="btn-cal" aria-haspopup="dialog" title="지난 도전 달력">{ui('calendarBack', 14)} <span class="tb-cal-label">지난 도전</span></button>
        </div>
        {SETTINGS_BTN}
        {MORE_BTN}
        <div class="toolbar-group tb-extra">
          <button type="button" class="btn small" id="btn-auto">{ui('bolt', 14)} 자동 완성</button>
          <button type="button" class="toggle-btn onetap-toggle" id="btn-onetap" aria-pressed="true" title="카드를 한 번만 탭하면 알맞은 곳으로 자동 이동합니다">{ui('tap', 14)} 원탭 이동</button>
          <button type="button" class="btn small icon-btn sound-toggle" id="btn-sound" aria-pressed="true" aria-label="효과음 끄기" title="효과음 끄기">{ui('soundOn', 16)}</button>
        </div>
        <div class="toolbar-group tb-extra">
          <label class="sr-only" for="seed-input">게임 번호 (1~1,000,000)</label>
          <input class="num-input" id="seed-input" type="number" min="1" max="1000000" inputmode="numeric" placeholder="게임 번호">
          <button type="button" class="btn small ghost" id="btn-seed">번호로 시작</button>
        </div>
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
      <div class="status-line"><span class="hint-msg" id="status-msg"></span><span class="status-stats" id="statusStats"></span></div>"""

PLAY["klondike"] = f"""
      <div class="game-toolbar">
        <div class="toolbar-group tb-primary">
          <button type="button" class="btn primary small" id="btn-new">{ui('refresh', 14)} 새 게임</button>
          <button type="button" class="btn small" id="btn-undo">{ui('undo', 14)} 되돌리기</button>
          <button type="button" class="btn small" id="btn-hint">{ui('bulb', 14)} 힌트</button>
        </div>
        <div class="toolbar-group tb-desk">
          <button type="button" class="btn small" id="btn-daily">{ui('calendar', 14)} 오늘의 도전</button>
          <button type="button" class="btn small" id="btn-cal" aria-haspopup="dialog" title="지난 도전 달력">{ui('calendarBack', 14)} <span class="tb-cal-label">지난 도전</span></button>
        </div>
        {SETTINGS_BTN}
        {MORE_BTN}
        <div class="toolbar-group tb-extra">
          <button type="button" class="btn small" id="btn-auto">{ui('bolt', 14)} 자동 완성</button>
          <button type="button" class="toggle-btn onetap-toggle" id="btn-onetap" aria-pressed="true" title="카드를 한 번만 탭하면 알맞은 곳으로 자동 이동합니다">{ui('tap', 14)} 원탭 이동</button>
          <button type="button" class="btn small icon-btn sound-toggle" id="btn-sound" aria-pressed="true" aria-label="효과음 끄기" title="효과음 끄기">{ui('soundOn', 16)}</button>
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
      <div class="status-line"><span class="hint-msg" id="status-msg"></span><span class="status-stats" id="statusStats"></span></div>"""

PLAY["spider"] = f"""
      <div class="game-toolbar">
        <div class="toolbar-group tb-primary">
          <button type="button" class="btn primary small" id="btn-new">{ui('refresh', 14)} 새 게임</button>
          <button type="button" class="btn small" id="btn-undo">{ui('undo', 14)} 되돌리기</button>
          <button type="button" class="btn small" id="btn-hint">{ui('bulb', 14)} 힌트</button>
        </div>
        <div class="toolbar-group tb-desk">
          <button type="button" class="btn small" id="btn-daily">{ui('calendar', 14)} 오늘의 도전</button>
          <button type="button" class="btn small" id="btn-cal" aria-haspopup="dialog" title="지난 도전 달력">{ui('calendarBack', 14)} <span class="tb-cal-label">지난 도전</span></button>
        </div>
        {SETTINGS_BTN}
        {MORE_BTN}
        <div class="toolbar-group tb-extra">
          <button type="button" class="toggle-btn onetap-toggle" id="btn-onetap" aria-pressed="true" title="카드를 한 번만 탭하면 알맞은 곳으로 자동 이동합니다">{ui('tap', 14)} 원탭 이동</button>
          <button type="button" class="btn small icon-btn sound-toggle" id="btn-sound" aria-pressed="true" aria-label="효과음 끄기" title="효과음 끄기">{ui('soundOn', 16)}</button>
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
      <div class="status-line"><span class="hint-msg" id="status-msg"></span><span class="status-stats" id="statusStats"></span></div>"""

PLAY["sudoku"] = f"""
      <div class="game-toolbar">
        <div class="toolbar-group tb-primary">
          <div class="seg" role="group" aria-label="난이도">
            <button type="button" class="seg-btn" id="btn-easy" aria-pressed="true">쉬움</button>
            <button type="button" class="seg-btn" id="btn-medium" aria-pressed="false">보통</button>
            <button type="button" class="seg-btn" id="btn-hard" aria-pressed="false">어려움</button>
          </div>
          <button type="button" class="btn small" id="btn-hint">{ui('bulb', 14)}<span class="tb-hide"> 힌트</span></button>
          <button type="button" class="btn small primary" id="btn-new">{ui('refresh', 14)} 새 퍼즐</button>
        </div>
        <div class="toolbar-group tb-desk">
          <button type="button" class="btn small" id="btn-daily">{ui('calendar', 14)} 오늘의 퍼즐</button>
          <button type="button" class="btn small" id="btn-cal" aria-haspopup="dialog" title="지난 도전 달력">{ui('calendarBack', 14)} <span class="tb-cal-label">지난 도전</span></button>
        </div>
        {SETTINGS_BTN}
        {MORE_BTN}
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
              <button type="button" class="toggle-btn gold" id="btn-memo" aria-pressed="false">{ui('pencil', 14)} 메모<span class="tb-hide"> (연필)</span></button>
              <button type="button" class="toggle-btn" id="btn-mistake" aria-pressed="true">{ui('check', 14)} 실수 체크</button>
              <button type="button" class="toggle-btn" id="btn-undo">{ui('undo', 14)} 되돌리기</button>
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
      <div class="status-line"><span class="hint-msg" id="status-msg"></span><span class="status-stats" id="statusStats"></span></div>"""

PLAY["minesweeper"] = f"""
      <div class="game-toolbar">
        <div class="toolbar-group tb-primary">
          <div class="seg" role="group" aria-label="난이도">
            <button type="button" class="seg-btn" id="btn-beginner" aria-pressed="true">초급 <span class="seg-dim">9×9</span></button>
            <button type="button" class="seg-btn" id="btn-intermediate" aria-pressed="false">중급 <span class="seg-dim">16×16</span></button>
            <button type="button" class="seg-btn" id="btn-expert" aria-pressed="false">고급 <span class="seg-dim">30×16</span></button>
          </div>
          <button type="button" class="btn small" id="btn-hint">{ui('bulb', 14)}<span class="tb-hide"> 힌트</span></button>
          <button type="button" class="toggle-btn ms-flag-toggle" id="btn-flag" aria-pressed="false">{ui('flag', 14)} 깃발<span class="tb-hide"> 모드</span></button>
          <button type="button" class="ms-face" id="ms-face" aria-label="새 게임 (같은 난이도로 다시 시작)">{ui('faceHappy', 20)}</button>
        </div>
        {SETTINGS_BTN}
        {MORE_BTN}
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
      <div class="below-bar" id="belowBar" hidden></div>
      <div class="status-line"><span class="hint-msg" id="status-msg"></span><span class="status-stats" id="statusStats"></span></div>"""


PLAY["mahjong"] = f"""
      <div class="game-toolbar">
        <div class="toolbar-group tb-primary">
          <button type="button" class="btn primary small" id="btn-new">{ui('refresh', 14)} 새 게임</button>
          <button type="button" class="btn small" id="btn-undo">{ui('undo', 14)} 되돌리기</button>
          <button type="button" class="btn small" id="btn-hint">{ui('bulb', 14)} 힌트</button>
        </div>
        <div class="toolbar-group tb-desk">
          <button type="button" class="btn small" id="btn-daily">{ui('calendar', 14)} 오늘의 도전</button>
          <button type="button" class="btn small" id="btn-cal" aria-haspopup="dialog" title="지난 도전 달력">{ui('calendarBack', 14)} <span class="tb-cal-label">지난 도전</span></button>
        </div>
        {SETTINGS_BTN}
        {MORE_BTN}
        <div class="toolbar-group tb-extra">
          <button type="button" class="btn small" id="btn-shuffle">{ui('shuffle', 14)} 섞기</button>
          <div class="seg" role="group" aria-label="레이아웃">
            <button type="button" class="seg-btn" id="btn-lay-turtle" aria-pressed="true">거북이</button>
            <button type="button" class="seg-btn" id="btn-lay-fortress" aria-pressed="false">성</button>
            <button type="button" class="seg-btn" id="btn-lay-pyramid" aria-pressed="false">피라미드</button>
          </div>
        </div>
        <div class="toolbar-group tb-extra">
          <button type="button" class="toggle-btn" id="btn-hl" aria-pressed="true">{ui('sparkle', 14)} 열린 패 강조</button>
          <button type="button" class="toggle-btn" id="btn-same" aria-pressed="true">{ui('target', 14)} 같은 패 표시</button>
          <button type="button" class="btn small icon-btn sound-toggle" id="btn-sound" aria-pressed="true" aria-label="효과음 끄기" title="효과음 끄기">{ui('soundOn', 16)}</button>
        </div>
        <div class="toolbar-group tb-extra">
          <label class="sr-only" for="seed-input">게임 번호 (1~1,000,000)</label>
          <input class="num-input" id="seed-input" type="number" min="1" max="1000000" inputmode="numeric" placeholder="게임 번호">
          <button type="button" class="btn small ghost" id="btn-seed">번호로 시작</button>
        </div>
        <div class="toolbar-spacer"></div>
        <div class="toolbar-group tb-stats">
          <span class="stat-pill green tb-wide" id="stat-layout">거북이 · 144패</span>
          <span class="stat-pill green tb-wide" id="stat-game">게임 #</span>
          <span class="stat-pill tb-wide">쌍 <b id="stat-pairs">0</b></span>
          <span class="stat-pill tb-core tb-m-hide"><span class="tb-hide">남은 </span>패 <b id="stat-left">144</b></span>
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
      <div class="review-cta" id="reviewCta" hidden>
        <span class="rc-text">{ui('faceSad', 16)} 더 이상 맞출 수 있는 쌍이 없어 막혔어요</span>
        <button type="button" class="btn small primary" id="btn-review">{ui('search', 14)} 한 판 되짚기</button>
      </div>
      <div class="status-line"><span class="hint-msg" id="status-msg"></span><span class="mj-live" id="stat-live"></span><span class="status-stats" id="statusStats"></span></div>"""


PLAY["shisensho"] = f"""
      <div class="game-toolbar">
        <div class="toolbar-group tb-primary">
          <button type="button" class="btn primary small" id="btn-new">{ui('refresh', 14)} 새 게임</button>
          <button type="button" class="btn small" id="btn-undo">{ui('undo', 14)} 되돌리기</button>
          <button type="button" class="btn small" id="btn-hint">{ui('bulb', 14)} 힌트</button>
        </div>
        <div class="toolbar-group tb-desk">
          <button type="button" class="btn small" id="btn-daily">{ui('calendar', 14)} 오늘의 도전</button>
          <button type="button" class="btn small" id="btn-cal" aria-haspopup="dialog" title="지난 도전 달력">{ui('calendarBack', 14)} <span class="tb-cal-label">지난 도전</span></button>
        </div>
        {SETTINGS_BTN}
        {MORE_BTN}
        <div class="toolbar-group tb-extra">
          <button type="button" class="btn small" id="btn-shuffle">{ui('shuffle', 14)} 섞기</button>
          <button type="button" class="btn small icon-btn sound-toggle" id="btn-sound" aria-pressed="true" aria-label="효과음 끄기" title="효과음 끄기">{ui('soundOn', 16)}</button>
        </div>
        <div class="toolbar-group tb-extra">
          <label class="sr-only" for="seed-input">게임 번호 (1~1,000,000)</label>
          <input class="num-input" id="seed-input" type="number" min="1" max="1000000" inputmode="numeric" placeholder="게임 번호">
          <button type="button" class="btn small ghost" id="btn-seed">번호로 시작</button>
        </div>
        <div class="toolbar-spacer"></div>
        <div class="toolbar-group tb-stats">
          <span class="stat-pill green tb-wide" id="stat-shape">가로 18×8 · 144패</span>
          <span class="stat-pill green tb-wide" id="stat-game">게임 #</span>
          <span class="stat-pill tb-wide">쌍 <b id="stat-pairs">0</b></span>
          <span class="stat-pill tb-core tb-m-hide"><span class="tb-hide">남은 </span>패 <b id="stat-left">144</b></span>
          <span class="stat-pill tb-core">시간 <b id="stat-time">00:00</b></span>
          <span class="stat-pill gold tb-wide" id="stat-wins">0승 · 연승 0</span>
        </div>
      </div>
      {SETTINGS_POP}
      <div class="board-wrap ss-wrap">
        <div class="ss-pickbar" id="ssPickBar" hidden aria-live="polite">
          <span class="spb-chip" id="ssPickChip" aria-hidden="true"></span>
          <span class="spb-txt"><b id="ssPickName">선택한 패</b><small>같은 패 한 장을 고르세요</small></span>
          <button type="button" class="spb-x" id="ssPickCancel" aria-label="선택 취소">✕</button>
        </div>
        <div class="ss-scroll" id="ssScroll">
          <div class="ss-board" id="ssBoard" role="group" aria-label="사천성 패판">
            <svg class="ss-beam-svg" id="ssBeam" aria-hidden="true"></svg>
          </div>
        </div>
        <div class="game-overlay" id="overlay" hidden></div>
      </div>
      <div class="review-cta" id="reviewCta" hidden>
        <span class="rc-text">{ui('faceSad', 16)} 더 이상 이을 수 있는 쌍이 없어 막혔어요</span>
        <button type="button" class="btn small primary" id="btn-review">{ui('search', 14)} 한 판 되짚기</button>
      </div>
      <div class="status-line"><span class="hint-msg" id="status-msg"></span><span class="ss-live" id="stat-live"></span><span class="status-stats" id="statusStats"></span></div>"""

PLAY["gomoku"] = f"""
      <div class="game-toolbar">
        <div class="toolbar-group tb-primary">
          <button type="button" class="btn primary small" id="btn-new">{ui('refresh', 14)} 새 게임</button>
          <button type="button" class="btn small" id="btn-undo">{ui('undo', 14)} 무르기</button>
          <button type="button" class="btn small" id="btn-hint">{ui('bulb', 14)} 힌트</button>
        </div>
        <div class="toolbar-group tb-desk">
          <button type="button" class="btn small" id="btn-daily">{ui('calendar', 14)} 오늘의 대결</button>
          <button type="button" class="btn small" id="btn-cal" aria-haspopup="dialog" title="지난 도전 달력">{ui('calendarBack', 14)} <span class="tb-cal-label">지난 도전</span></button>
        </div>
        {SETTINGS_BTN}
        {MORE_BTN}
        <div class="toolbar-group tb-extra">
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
            <button type="button" class="seg-btn" id="btn-color-black" aria-pressed="true">{ui('stoneBlack', 14)} 흑 선공</button>
            <button type="button" class="seg-btn" id="btn-color-white" aria-pressed="false">{ui('stoneWhite', 14)} 백 후공</button>
          </div>
          <button type="button" class="toggle-btn" id="btn-renju" aria-pressed="false">금수(렌주룰)</button>
          <button type="button" class="toggle-btn" id="btn-coords" aria-pressed="true">{ui('type', 14)} 좌표</button>
          <button type="button" class="toggle-btn" id="btn-twotap" aria-pressed="false">{ui('tap', 14)} 두 번 탭 확인</button>
          <button type="button" class="btn small icon-btn sound-toggle" id="btn-sound" aria-pressed="true" aria-label="효과음 끄기" title="효과음 끄기">{ui('soundOn', 16)}</button>
        </div>
        <div class="toolbar-spacer"></div>
        <div class="toolbar-group tb-stats">
          <span class="stat-pill green tb-wide" id="stat-mode">AI 중급 · 흑 차례</span>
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
      <div class="status-line"><span class="hint-msg" id="status-msg"></span><span class="status-stats" id="statusStats"></span></div>"""

PLAY["pyramid"] = f"""
      <div class="game-toolbar">
        <div class="toolbar-group tb-primary">
          <button type="button" class="btn primary small" id="btn-new">{ui('refresh', 14)} 새 게임</button>
          <button type="button" class="btn small" id="btn-undo">{ui('undo', 14)} 되돌리기</button>
          <button type="button" class="btn small" id="btn-hint">{ui('bulb', 14)} 힌트</button>
        </div>
        <div class="toolbar-group tb-desk">
          <button type="button" class="btn small" id="btn-daily">{ui('calendar', 14)} 오늘의 도전</button>
          <button type="button" class="btn small" id="btn-cal" aria-haspopup="dialog" title="지난 도전 달력">{ui('calendarBack', 14)} <span class="tb-cal-label">지난 도전</span></button>
        </div>
        {SETTINGS_BTN}
        {MORE_BTN}
        <div class="toolbar-group tb-extra">
          <div class="seg" role="group" aria-label="덱 재활용 횟수">
            <button type="button" class="seg-btn" id="btn-rec2" aria-pressed="true">재활용 2회</button>
            <button type="button" class="seg-btn" id="btn-rec5" aria-pressed="false">재활용 5회</button>
          </div>
          <button type="button" class="btn small icon-btn sound-toggle" id="btn-sound" aria-pressed="true" aria-label="효과음 끄기" title="효과음 끄기">{ui('soundOn', 16)}</button>
        </div>
        <div class="toolbar-group tb-extra">
          <label class="sr-only" for="seed-input">게임 번호 (1~1,000,000)</label>
          <input class="num-input" id="seed-input" type="number" min="1" max="1000000" inputmode="numeric" placeholder="게임 번호">
          <button type="button" class="btn small ghost" id="btn-seed">번호로 시작</button>
        </div>
        <div class="toolbar-spacer"></div>
        <div class="toolbar-group tb-stats">
          <span class="stat-pill green tb-wide" id="stat-mode">기본</span>
          <span class="stat-pill green tb-wide" id="stat-game">게임 #</span>
          <span class="stat-pill tb-core"><span class="tb-hide">남은 </span>카드 <b id="stat-left">52</b></span>
          <span class="stat-pill tb-core">이동 <b id="stat-moves">0</b></span>
          <span class="stat-pill tb-core">시간 <b id="stat-time">00:00</b></span>
          <span class="stat-pill gold tb-wide" id="stat-wins">0승 · 연승 0</span>
        </div>
      </div>
      {SETTINGS_POP}
      <div class="board-wrap py-wrap">
        <div class="board-scroll">
          <div class="game-board pyramid" id="board">
            <div class="board-inner py-inner" id="boardInner">
              <div class="side-panel side-left" id="sideLeft"></div>
              <div class="top-row py-top" id="topRow"></div>
              <div class="pyramid-rows" id="pyramid" role="group" aria-label="피라미드 7줄"></div>
              <div class="side-panel side-right" id="sideRight"></div>
            </div>
          </div>
        </div>
        <div class="game-overlay" id="overlay" hidden></div>
      </div>
      <div class="status-line"><span class="hint-msg" id="status-msg"></span><span class="status-stats" id="statusStats"></span></div>"""

PLAY["kakuro"] = f"""
      <div class="game-toolbar">
        <div class="toolbar-group tb-primary">
          <div class="seg" role="group" aria-label="난이도">
            <button type="button" class="seg-btn" id="btn-easy" aria-pressed="false">입문 <span class="seg-dim">5×5</span></button>
            <button type="button" class="seg-btn" id="btn-medium" aria-pressed="true">보통 <span class="seg-dim">7×7</span></button>
            <button type="button" class="seg-btn" id="btn-hard" aria-pressed="false">어려움 <span class="seg-dim">9×9</span></button>
          </div>
          <button type="button" class="btn small" id="btn-hint">{ui('bulb', 14)}<span class="tb-hide"> 힌트</span></button>
          <button type="button" class="toggle-btn gold" id="btn-memo" aria-pressed="false">{ui('pencil', 14)} 메모<span class="tb-hide"> (연필)</span></button>
          <button type="button" class="btn small primary" id="btn-new">{ui('refresh', 14)} 새 퍼즐</button>
        </div>
        <div class="toolbar-group tb-desk">
          <button type="button" class="btn small" id="btn-daily">{ui('calendar', 14)} 오늘의 퍼즐</button>
          <button type="button" class="btn small" id="btn-cal" aria-haspopup="dialog" title="지난 도전 달력">{ui('calendarBack', 14)} <span class="tb-cal-label">지난 도전</span></button>
        </div>
        {SETTINGS_BTN}
        {MORE_BTN}
      </div>
      {SETTINGS_POP}
      <div class="kk-layout">
        <div class="kk-card">
          <div class="kk-grid" id="kkGrid" role="grid" aria-label="크로스 섬 퍼즐"></div>
          <div class="game-overlay" id="overlay" hidden></div>
        </div>
        <aside class="kk-side" aria-label="숫자 입력과 기록">
          <div class="kk-side-panel">
            <h3>숫자 입력</h3>
            <div class="numpad" id="kkNumpad"></div>
            <div class="tool-toggle-row">
              <button type="button" class="toggle-btn" id="btn-undo">{ui('undo', 14)} 되돌리기</button>
            </div>
          </div>
          <div class="kk-side-panel">
            <div class="kk-info-row">
              <div class="kk-info"><span>난이도</span><b id="stat-level">보통 7×7</b></div>
              <div class="kk-info"><span>시간</span><b id="stat-time">00:00</b></div>
              <div class="kk-info"><span>실수</span><b id="stat-mistakes">0회</b></div>
              <div class="kk-info"><span>채운 칸</span><b id="stat-filled">0 / 0</b></div>
              <div class="kk-info"><span>승리</span><b id="stat-wins">0승</b></div>
            </div>
            <p class="sudoku-keys" style="margin-top:10px">키보드: <kbd>1</kbd>–<kbd>9</kbd> 입력 · <kbd>←</kbd><kbd>↑</kbd><kbd>↓</kbd><kbd>→</kbd> 이동 · <kbd>N</kbd> 메모 전환 · <kbd>Del</kbd> 지우기 · <kbd>Ctrl</kbd>+<kbd>Z</kbd> 되돌리기</p>
          </div>
        </aside>
      </div>
      <div class="status-line"><span class="hint-msg" id="status-msg"></span><span class="status-stats" id="statusStats"></span></div>"""

PLAY["nonogram"] = f"""
      <div class="game-toolbar">
        <div class="toolbar-group tb-primary">
          <div class="seg" role="group" aria-label="난이도">
            <button type="button" class="seg-btn" id="btn-easy" aria-pressed="false">입문</button>
            <button type="button" class="seg-btn" id="btn-medium" aria-pressed="true">보통</button>
            <button type="button" class="seg-btn" id="btn-hard" aria-pressed="false">어려움</button>
          </div>
          <button type="button" class="btn small" id="btn-hint">{ui('bulb', 14)}<span class="tb-hide"> 힌트</span></button>
          <button type="button" class="btn small primary" id="btn-new">{ui('refresh', 14)} 새 퍼즐</button>
        </div>
        <div class="toolbar-group tb-desk">
          <button type="button" class="btn small" id="btn-daily">{ui('calendar', 14)} 오늘의 퍼즐</button>
          <button type="button" class="btn small" id="btn-cal" aria-haspopup="dialog" title="지난 도전 달력">{ui('calendarBack', 14)} <span class="tb-cal-label">지난 도전</span></button>
        </div>
        {SETTINGS_BTN}
        {MORE_BTN}
        <div class="toolbar-group tb-extra">
          <button type="button" class="toggle-btn" id="btn-xmode" aria-pressed="false">{ui('close', 14)} X 표시 모드</button>
          <button type="button" class="btn small icon-btn sound-toggle" id="btn-sound" aria-pressed="true" aria-label="효과음 끄기" title="효과음 끄기">{ui('soundOn', 16)}</button>
        </div>
        <div class="toolbar-spacer"></div>
        <div class="toolbar-group tb-stats">
          <span class="stat-pill green tb-wide" id="stat-mode">보통 10×10</span>
          <span class="stat-pill tb-core">시간 <b id="stat-time">00:00</b></span>
          <span class="stat-pill tb-wide">채운 칸 <b id="stat-filled">0/100</b></span>
          <span class="stat-pill gold tb-wide" id="stat-wins">0승</span>
        </div>
      </div>
      {SETTINGS_POP}
      <div class="ng-layout" id="ngLayout">
        <div class="ng-board-card" id="ngCard">
          <div class="ng-grid-wrap" id="ngWrap">
            <div class="ng-corner" id="ngCorner" aria-hidden="true"></div>
            <div class="ng-clues-top" id="ngCluesTop" aria-hidden="true"></div>
            <div class="ng-clues-left" id="ngCluesLeft" aria-hidden="true"></div>
            <div class="ng-grid" id="ngGrid" role="grid" aria-label="노노그램 퍼즐"></div>
          </div>
          <div class="game-overlay" id="overlay" hidden></div>
        </div>
        <div class="ng-tools" id="ngTools" role="group" aria-label="칠하기 도구">
          <button type="button" class="toggle-btn on" id="btn-fill" aria-pressed="true">{ui('pencil', 14)} 채우기</button>
          <button type="button" class="toggle-btn" id="btn-cross" aria-pressed="false">{ui('close', 14)} X 표시</button>
          <button type="button" class="toggle-btn" id="btn-undo">{ui('undo', 14)} 되돌리기</button>
          <button type="button" class="btn small ng-gallery-btn" id="btn-ng-gallery" aria-haspopup="dialog">{ui('gallery', 14)} 그림 도감 <span id="ngGalleryCount">0 / 29</span></button>
          <span class="ng-tools-note">PC: 왼쪽 클릭 채우기 · 오른쪽 클릭 X · 드래그로 연속 칠하기</span>
        </div>
      </div>
      <div class="status-line"><span class="hint-msg" id="status-msg"></span><span class="status-stats" id="statusStats"></span></div>"""

_ARR_UP = '<svg class="ui-svg" viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m6 14 6-6 6 6"/></svg>'
_ARR_DOWN = '<svg class="ui-svg" viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m6 10 6 6 6-6"/></svg>'
_ARR_LEFT = '<svg class="ui-svg" viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m14 6-6 6 6 6"/></svg>'
_ARR_RIGHT = '<svg class="ui-svg" viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m10 6 6 6-6 6"/></svg>'

PLAY["memory"] = f"""
      <div class="game-toolbar">
        <div class="toolbar-group tb-primary">
          <div class="seg" role="group" aria-label="난이도">
            <button type="button" class="seg-btn" id="btn-easy" aria-pressed="false">쉬움 <span class="seg-dim">4×3</span></button>
            <button type="button" class="seg-btn" id="btn-medium" aria-pressed="true">보통 <span class="seg-dim">4×4</span></button>
            <button type="button" class="seg-btn" id="btn-hard" aria-pressed="false">어려움 <span class="seg-dim">6×4</span></button>
          </div>
          <button type="button" class="btn small" id="btn-hint">{ui('bulb', 14)}<span class="tb-hide"> 힌트</span></button>
          <button type="button" class="btn small primary" id="btn-new">{ui('refresh', 14)} 새 판</button>
        </div>
        <div class="toolbar-group tb-desk">
          <button type="button" class="btn small" id="btn-daily">{ui('calendar', 14)} 오늘의 도전</button>
          <button type="button" class="btn small" id="btn-cal" aria-haspopup="dialog" title="지난 도전 달력">{ui('calendarBack', 14)} <span class="tb-cal-label">지난 도전</span></button>
        </div>
        {SETTINGS_BTN}
        {MORE_BTN}
        <div class="toolbar-spacer"></div>
        <div class="toolbar-group tb-stats">
          <span class="stat-pill green tb-wide" id="stat-level">보통</span>
          <span class="stat-pill tb-core"><span class="tb-hide">쌍 </span><b id="stat-pairs">0 / 8</b></span>
          <span class="stat-pill tb-core"><span class="tb-hide">뒤집기 </span><b id="stat-moves">0</b></span>
          <span class="stat-pill tb-core"><span class="tb-hide">콤보 </span><b id="stat-combo">0</b></span>
          <span class="stat-pill tb-core"><span class="tb-hide">시간 </span><b id="stat-time">00:00</b></span>
          <span class="stat-pill gold tb-wide">최고 <b id="stat-best">—</b></span>
        </div>
      </div>
      {SETTINGS_POP}
      <div class="mem-layout">
        <div class="mem-board" id="memBoard" role="grid" aria-label="기억력 카드 짝 맞추기 판"></div>
        <div class="game-overlay" id="overlay" hidden></div>
      </div>
      <p class="mem-legend">카드를 두 장씩 뒤집어 같은 무늬·숫자 짝을 모두 찾으세요 · 키보드 <kbd>1</kbd>~<kbd>9</kbd>로도 뒤집을 수 있어요 · 카드 뒷면은 ‘화면·테마’ 설정에서 바꿀 수 있어요</p>
      <div class="status-line"><span class="hint-msg" id="status-msg"></span><span class="status-stats" id="statusStats"></span></div>"""

# 일반 문자열 PLAY에도 공통 설정 UI · 더 보기 · 저장/공유 주입
#  (PLAY f-문자열은 정의 시점에 SETTINGS_BTN · MORE_BTN이 이미 치환되어 있으므로 실제 HTML로 치환한다)
HINT_BAR = '<div class="hint-bar" id="hintBar" aria-live="polite"></div>'

for _k in list(PLAY.keys()):
    PLAY[_k] = (PLAY[_k].replace("{SETTINGS_BTN}", SETTINGS_BTN)
                .replace("{SETTINGS_POP}", SETTINGS_POP)
                .replace(MORE_BTN, MORE_BTN + "\n        " + SHARE_SCENE_GROUP)
                .replace("{MORE_BTN}", MORE_BTN + "\n        " + SHARE_SCENE_GROUP)
                .replace("{SHARE_SCENE_GROUP}", SHARE_SCENE_GROUP))
    # 20261226b · 힌트 안내바 — 보드 바로 아래(상태 줄 위)에 두어 힌트가 보드를 가리지 않게 합니다.
    PLAY[_k] = PLAY[_k].replace('<div class="status-line">', HINT_BAR + '\n      <div class="status-line">', 1)


# 2026-12-24g · PC 툴바 두 줄 고정 구조
#  `.game-toolbar` 안의 직계 자식을 세 무리로 나눕니다.
#   · .tb-main         — 핵심 조작 버튼(새 게임·되돌리기·힌트·오늘의 도전·화면·테마·⋯·여백)
#   · .tb-extra-panel  — '⋯ 더 보기' 부가 조작(자동 완성·원탭·효과음·게임 번호·레이아웃 등)
#   · .tb-stats        — 시간·이동·점수 등 동적 통계 줄(그대로 직계 자식)
#  데스크톱(>720px)에서는 1행 = .tb-main / 2행 = .tb-stats 로 고정해 숫자가 바뀌어도 줄바꿈이
#  오가지 않게 하고, .tb-extra-panel 은 툴바 아래에 겹쳐 뜨는 팝오버로 띄웁니다.
#  모바일(≤720px)에서는 두 래퍼가 display:contents 로 풀려 기존 1줄 컴팩트 툴바 배치가 그대로 유지됩니다.
def _split_top_level_divs(inner):
    out = []
    k, n = 0, len(inner)
    tag_re = re.compile(r"<div\b|</div>")
    while k < n:
        if inner.startswith("<div", k):
            depth = 0
            for m in tag_re.finditer(inner, k):
                depth += -1 if m.group(0).startswith("</") else 1
                if depth == 0:
                    out.append(inner[k:m.end()])
                    k = m.end()
                    break
            else:
                raise ValueError("game-toolbar: 닫히지 않은 <div>")
        else:
            k += 1
    return out


def _restructure_toolbar(html):
    marker = '<div class="game-toolbar">'
    i = html.index(marker)
    start = i + len(marker)
    depth = 1
    end = None
    for m in re.finditer(r"<div\b|</div>", html[start:]):
        depth += -1 if m.group(0).startswith("</") else 1
        if depth == 0:
            end = start + m.start()
            break
    if end is None:
        raise ValueError("game-toolbar: 끝을 찾지 못했습니다")
    inner = html[start:end]
    main_parts, extra_parts, stats_parts = [], [], []
    for child in _split_top_level_divs(inner):
        cm = re.match(r'<div[^>]*class="([^"]*)"', child)
        cls = (cm.group(1) if cm else "").split()
        if "tb-extra" in cls:
            extra_parts.append(child)
        elif "tb-stats" in cls:
            stats_parts.append(child)
        else:
            main_parts.append(child)
    pad = "\n          "
    blocks = ['<div class="tb-main">' + pad + pad.join(main_parts) + "\n        </div>"]
    blocks.append('<div class="tb-extra-panel">' + pad + pad.join(extra_parts) + "\n        </div>")
    blocks.extend(stats_parts)
    new_inner = "\n        " + "\n        ".join(blocks) + "\n      "
    return html[:start] + new_inner + html[end:]


for _k in list(PLAY.keys()):
    PLAY[_k] = _restructure_toolbar(PLAY[_k])


def game_stats_block(gid):
    """게임 페이지 — 게임판(#status-msg) 아래 · 접힌 규칙/FAQ 위의 컴팩트 전적 블록."""
    g = GAME_BY_ID[gid]
    title_html = g["title"].split(" (", 1)[0]
    rows = []
    for mid, mname in STAT_MODES[gid]:
        rows.append(f"""<div class="gs-row" data-gs-row="{mid}">
            <span class="gs-mode">{mname}</span>
            <span class="gs-today" data-gs-cell="{mid}:today">—</span>
            <span class="gs-all" data-gs-cell="{mid}:all">—</span>
          </div>""")
    rows_html = "\n          ".join(rows)
    return f"""<div class="game-stats" id="gameStats" data-game-stats="{gid}" aria-label="{title_html} 오늘·누적 전적">
        <div class="gs-head">
          <h2>게임 전적</h2>
          <span class="gs-date" data-gs-date></span>
          <span class="gs-total" data-gs-total>오늘 0승 · 누적 0승</span>
        </div>
        <div class="gs-table">
          <div class="gs-row gs-row-head" aria-hidden="true"><span>난이도</span><span>오늘</span><span>누적</span></div>
          {rows_html}
        </div>
        <div class="gs-brain" data-gs-brain aria-label="두뇌 점수와 티어"></div>
      </div>"""


def build_game_page(gid):
    g = GAME_BY_ID[gid]
    main = f"""<main id="main">
    {game_bar(g)}
    <section class="play-section" id="panel-play" aria-label="{g['title']} 게임 플레이">
      <div class="wrap">{PLAY[gid]}
        {game_stats_block(gid)}
      </div>
    </section>
    <div class="wrap">
      <div class="article-section">
        {guide_faq(gid, g)}
      </div>
    </div>
  </main>"""
    return page_html(gid, g["title"], g["desc"], main, jsonld_game(g, FAQ[gid]))


# ---------------------------------------------------------------------------
# 홈 페이지
# ---------------------------------------------------------------------------
# ---------------------------------------------------------------------------
# 홈 — 게임판 미리보기 SVG (100% 자체 제작 · 외부 이미지 없음)
# ---------------------------------------------------------------------------
PV_W, PV_H = 320, 184
PV_SUIT = {"S": "♠", "H": "♥", "D": "♦", "C": "♣"}
PV_RED = {"H", "D"}


def _pv_back_pattern(pid):
    return ('<pattern id="%s-bk" width="5" height="5" patternUnits="userSpaceOnUse">'
            '<rect width="5" height="5" fill="#2a4f96"/>'
            '<path d="M0 0 5 5M5 0 0 5" stroke="#7d9bd6" stroke-width="0.6" opacity="0.55"/>'
            '<circle cx="2.5" cy="2.5" r="0.7" fill="#b7c9ec" opacity="0.45"/>'
            '</pattern>') % pid


def _pv_shell(pid, extra_defs=""):
    """초록 펠트 배경(+윗쪽 빛) 공통 껍데기."""
    return ('<defs>'
            '<linearGradient id="%s-felt" x1="0" y1="0" x2="0" y2="1">'
            '<stop offset="0" stop-color="#237d5e"/><stop offset="0.55" stop-color="#1a674b"/><stop offset="1" stop-color="#0f4c37"/>'
            '</linearGradient>'
            '<radialGradient id="%s-glow" cx="0.5" cy="0.06" r="0.9">'
            '<stop offset="0" stop-color="#ffffff" stop-opacity="0.16"/><stop offset="0.55" stop-color="#ffffff" stop-opacity="0"/>'
            '</radialGradient>%s</defs>'
            '<rect width="%d" height="%d" rx="10" fill="url(#%s-felt)"/>'
            '<rect width="%d" height="%d" rx="10" fill="url(#%s-glow)"/>') % (pid, pid, extra_defs, PV_W, PV_H, pid, PV_W, PV_H, pid)


def _pv_card(x, y, w, h, rank, suit, lift=True):
    """앞면 카드 한 장: 종이 + 그림자 + 좌상단 랭크·무늬 인덱스 + 가운데 큰 무늬."""
    red = suit in PV_RED
    col = "#c8283c" if red else "#1e293b"
    r = round(w * 0.115, 2)
    o = []
    if lift:
        o.append('<rect x="%.2f" y="%.2f" width="%.2f" height="%.2f" rx="%.2f" fill="#000" opacity="0.26"/>'
                 % (x + 0.9, y + 1.3, w, h, r))
    o.append('<rect x="%.2f" y="%.2f" width="%.2f" height="%.2f" rx="%.2f" fill="#fcfdf7" stroke="#b9c7d2" stroke-width="%.2f"/>'
             % (x, y, w, h, r, max(0.6, w * 0.03)))
    o.append('<rect x="%.2f" y="%.2f" width="%.2f" height="%.2f" rx="%.2f" fill="none" stroke="#ffffff" stroke-opacity="0.85" stroke-width="0.55"/>'
             % (x + 0.6, y + 0.6, w - 1.2, h - 1.2, max(1.2, r - 0.5)))
    ch = str(rank)
    fr = h * 0.30
    fs = fr if len(ch) == 1 else fr * 0.76
    o.append('<text x="%.2f" y="%.2f" font-size="%.2f" font-weight="800" fill="%s">%s</text>'
             % (x + w * 0.09, y + h * 0.30, fs, col, ch))
    o.append('<text x="%.2f" y="%.2f" font-size="%.2f" fill="%s" text-anchor="middle">%s</text>'
             % (x + w * (0.60 if len(ch) == 1 else 0.66), y + h * 0.305, h * 0.25, col, PV_SUIT[suit]))
    if ch in ("J", "Q", "K"):
        o.append('<rect x="%.2f" y="%.2f" width="%.2f" height="%.2f" rx="%.2f" fill="none" stroke="#c9a44a" stroke-width="0.7" opacity="0.85"/>'
                 % (x + w * 0.30, y + h * 0.24, w * 0.62, h * 0.62, max(1.0, r * 0.45)))
    o.append('<text x="%.2f" y="%.2f" font-size="%.2f" fill="%s" text-anchor="middle" opacity="0.96">%s</text>'
             % (x + w / 2 + w * 0.05, y + h * 0.715, h * 0.40, col, PV_SUIT[suit]))
    return "".join(o)


def _pv_back(x, y, w, h, pid, lift=True):
    """뒷면 카드: 남색 격자 패턴 + 흰 테두리 + 가운데 다이아몬드."""
    r = round(w * 0.115, 2)
    cx, cy = x + w / 2, y + h / 2
    d = min(w, h) * 0.26
    o = []
    if lift:
        o.append('<rect x="%.2f" y="%.2f" width="%.2f" height="%.2f" rx="%.2f" fill="#000" opacity="0.24"/>'
                 % (x + 0.8, y + 1.2, w, h, r))
    o.append('<rect x="%.2f" y="%.2f" width="%.2f" height="%.2f" rx="%.2f" fill="url(#%s-bk)" stroke="#dbe4f4" stroke-width="%.2f"/>'
             % (x, y, w, h, r, pid, max(0.6, w * 0.035)))
    o.append('<rect x="%.2f" y="%.2f" width="%.2f" height="%.2f" rx="%.2f" fill="none" stroke="#e8eefb" stroke-opacity="0.6" stroke-width="0.55"/>'
             % (x + w * 0.14, y + h * 0.12, w * 0.72, h * 0.76, max(0.9, r * 0.5)))
    o.append('<path d="M%.2f %.2fL%.2f %.2fL%.2f %.2fL%.2f %.2fZ" fill="#d9c58e" opacity="0.92"/>'
             % (cx, cy - d, cx + d * 0.72, cy, cx, cy + d, cx - d * 0.72, cy))
    o.append('<path d="M%.2f %.2fL%.2f %.2fL%.2f %.2fL%.2f %.2fZ" fill="#2a4f96"/>'
             % (cx, cy - d * 0.5, cx + d * 0.36, cy, cx, cy + d * 0.5, cx - d * 0.36, cy))
    return "".join(o)


def _pv_suit_slot(x, y, w, h, s):
    """빈 홈칸: 무늬 워터마크 + A."""
    o = ['<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" rx="4" fill="#11523a" stroke="#2f8a67" stroke-width="1"/>' % (x, y, w, h),
         '<text x="%.1f" y="%.1f" font-size="%.1f" text-anchor="middle" fill="#ffffff" opacity="0.20">%s</text>'
         % (x + w / 2, y + h * 0.63, h * 0.46, PV_SUIT[s]),
         '<text x="%.1f" y="%.1f" font-size="8.5" font-weight="800" text-anchor="end" fill="#ffffff" opacity="0.40">A</text>'
         % (x + w - 4.5, y + h - 4.5)]
    return "".join(o)


def _pv_freecell():
    pid = "pvfc"
    p = [_pv_shell(pid, _pv_back_pattern(pid))]
    cw, ch, gap = 32, 44, 4
    x0 = (PV_W - (8 * cw + 7 * gap)) / 2
    ytop = 9
    for i in range(4):
        x = x0 + i * (cw + gap)
        p.append('<rect x="%.1f" y="%d" width="%d" height="%d" rx="4" fill="#11523a" stroke="#2f8a67" stroke-width="1"/>' % (x, ytop, cw, ch))
        p.append('<path d="M%.1f %d h9 M%.1f %d v9" stroke="#3f9e78" stroke-width="1.7" stroke-linecap="round"/>'
                 % (x + cw / 2 - 4.5, ytop + ch // 2, x + cw / 2, ytop + ch // 2 - 4.5))
    for i, s in enumerate("SHDC"):
        p.append(_pv_suit_slot(x0 + (4 + i) * (cw + gap), ytop, cw, ch, s))
    cols = [
        [("7", "S"), ("4", "S"), ("3", "D"), ("4", "C"), ("2", "D")],
        [("8", "S"), ("K", "D"), ("10", "C"), ("A", "C"), ("K", "H")],
        [("3", "C"), ("A", "D"), ("10", "D"), ("9", "C"), ("5", "S")],
        [("5", "D"), ("10", "S"), ("9", "D"), ("8", "H"), ("6", "H")],
        [("7", "H"), ("10", "H"), ("J", "S"), ("9", "S"), ("4", "H"), ("J", "H")],
        [("5", "H"), ("K", "S"), ("2", "H"), ("Q", "D"), ("Q", "C")],
        [("Q", "S"), ("7", "D"), ("K", "C"), ("2", "C"), ("6", "D"), ("A", "S")],
        [("4", "D"), ("5", "C"), ("6", "S"), ("7", "C"), ("2", "S")],
    ]
    ytab, off = 62, 11
    for c, col in enumerate(cols):
        x = x0 + c * (cw + gap)
        for k, (rk, st) in enumerate(col):
            p.append(_pv_card(x, ytab + k * off, cw, ch, rk, st))
    return "".join(p)


def _pv_klondike():
    pid = "pvkl"
    p = [_pv_shell(pid, _pv_back_pattern(pid))]
    cw, ch, gap = 36, 50, 5
    x0 = (PV_W - (7 * cw + 6 * gap)) / 2
    ytop = 8
    # 스톡(뒤집힌 더미) + 남은 장수 배지
    p.append(_pv_back(x0 - 1.6, ytop - 1.6, cw, ch, pid, lift=False))
    p.append(_pv_back(x0, ytop, cw, ch, pid))
    p.append('<rect x="%.1f" y="%.1f" width="17" height="13" rx="4" fill="#1e3a6e" stroke="#9fbbe6" stroke-width="0.6"/>'
             % (x0 + cw - 16.5, ytop + ch - 14.5))
    p.append('<text x="%.1f" y="%.1f" font-size="8.2" font-weight="800" text-anchor="middle" fill="#ffffff">24</text>'
             % (x0 + cw - 8, ytop + ch - 5.2))
    # 버린 더미(앞면 1장)
    p.append(_pv_card(x0 + (cw + gap), ytop, cw, ch, "7", "H"))
    # 빈칸 자리(점선)
    p.append('<rect x="%.1f" y="%d" width="%d" height="%d" rx="4" fill="none" stroke="#5aa386" stroke-width="1.1" stroke-dasharray="3 2.4"/>'
             % (x0 + 2 * (cw + gap), ytop, cw, ch))
    for i, s in enumerate("SHDC"):
        p.append(_pv_suit_slot(x0 + (3 + i) * (cw + gap), ytop, cw, ch, s))
    tab = [
        (0, [("7", "D")]),
        (0, [("J", "S")]),
        (2, [("10", "C")]),
        (3, [("4", "C")]),
        (4, [("3", "D")]),
        (5, [("4", "S")]),
        (6, [("5", "D")]),
    ]
    ytab = 66
    for c, (nd, ups) in enumerate(tab):
        x = x0 + c * (cw + gap)
        y = ytab
        for _ in range(nd):
            p.append(_pv_back(x, y, cw, ch, pid))
            y += 6.5
        for (rk, st) in ups:
            p.append(_pv_card(x, y, cw, ch, rk, st))
            y += 12.5
    return "".join(p)


def _pv_spider():
    pid = "pvsp"
    p = [_pv_shell(pid, _pv_back_pattern(pid))]
    cw, ch, gap = 28, 41, 3
    x0 = (PV_W - (10 * cw + 9 * gap)) / 2
    # 왼쪽 위 스톡 더미(뒷면 겹침)
    for i in range(4):
        p.append(_pv_back(x0 - 0.9 + i * 1.4, 6.2 - i * 1.3, cw, ch, pid, lift=(i == 0)))
    downs = [4, 4, 4, 4, 5, 4, 4, 4, 4, 4]
    ups = [
        [("Q", "S")], [("5", "S")], [("A", "S")], [("9", "S")], [("J", "S")],
        [("2", "S")], [("10", "S"), ("9", "S"), ("8", "S")], [("2", "S")], [("Q", "S")], [("A", "S")],
    ]
    ytab = 54
    for c in range(10):
        x = x0 + c * (cw + gap)
        y = ytab
        for _ in range(downs[c]):
            p.append(_pv_back(x, y, cw, ch, pid))
            y += 6.2
        for (rk, st) in ups[c]:
            p.append(_pv_card(x, y, cw, ch, rk, st))
            y += 10.5
    return "".join(p)


def _pv_sudoku():
    pid = "pvsu"
    s = 19.4
    bx = (PV_W - s * 9) / 2
    by = (PV_H - s * 9) / 2
    p = ['<defs><linearGradient id="%s-bg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#eef7f4"/><stop offset="1" stop-color="#d6ebe3"/></linearGradient></defs>' % pid,
         '<rect width="%d" height="%d" rx="10" fill="url(#%s-bg)"/>' % (PV_W, PV_H, pid)]
    p.append('<rect x="%.2f" y="%.2f" width="%.2f" height="%.2f" rx="7" fill="#ffffff" stroke="#9fc9bd" stroke-width="1.4"/>'
             % (bx - 5, by - 5, s * 9 + 10, s * 9 + 10))
    # 3×3 상자 옅은 음영
    for br in range(3):
        for bc in range(3):
            if (br + bc) % 2 == 0:
                p.append('<rect x="%.2f" y="%.2f" width="%.2f" height="%.2f" fill="#f2f9f7"/>'
                         % (bx + bc * 3 * s, by + br * 3 * s, 3 * s, 3 * s))
    # 선택 칸 (2,3) — 행·열 옅은 파랑 + 칸 강조
    sel_r, sel_c = 2, 3
    p.append('<rect x="%.2f" y="%.2f" width="%.2f" height="%.2f" fill="#dbeafe"/>' % (bx, by + sel_r * s, 9 * s, s))
    p.append('<rect x="%.2f" y="%.2f" width="%.2f" height="%.2f" fill="#dbeafe"/>' % (bx + sel_c * s, by, s, 9 * s))
    p.append('<rect x="%.2f" y="%.2f" width="%.2f" height="%.2f" fill="#93c5fd"/>' % (bx + sel_c * s, by + sel_r * s, s, s))
    p.append('<rect x="%.2f" y="%.2f" width="%.2f" height="%.2f" fill="none" stroke="#1d4ed8" stroke-width="1.7"/>'
             % (bx + sel_c * s, by + sel_r * s, s, s))
    # 격자선
    for i in range(1, 9):
        w = 1.5 if i % 3 == 0 else 0.5
        op = 0.95 if i % 3 == 0 else 0.55
        p.append('<path d="M%.2f %.2fV%.2fM%.2f %.2fH%.2f" stroke="#42786e" stroke-width="%.2f" opacity="%.2f"/>'
                 % (bx + s * i, by, by + s * 9, bx, by + s * i, bx + s * 9, w, op))
    p.append('<rect x="%.2f" y="%.2f" width="%.2f" height="%.2f" fill="none" stroke="#2d5f56" stroke-width="1.7"/>' % (bx, by, s * 9, s * 9))
    rows = [
        ["u4", "u2", "", "9", "", "", "3", "7", ""],
        ["", "1", "", "", "", "", "5", "", "8"],
        ["3", "u7", "5", "", "6", "", "", "", "2"],
        ["", "", "", "", "4", "", "", "9", "7"],
        ["7", "", "3", "", "1", "", "8", "", "4"],
        ["9", "4", "", "5", "", "", "", "", ""],
        ["4", "", "", "", "5", "", "7", "", "3"],
        ["6", "", "7", "", "", "", "", "8", ""],
        ["", "8", "1", "", "", "", "7", "", ""],
    ]
    for r, row in enumerate(rows):
        for c, v in enumerate(row):
            cx = bx + (c + 0.5) * s
            cy = by + (r + 0.86) * s
            if v == "":
                continue
            if v.startswith("u"):
                p.append('<text x="%.2f" y="%.2f" font-size="13.2" font-weight="800" text-anchor="middle" fill="#2563eb">%s</text>'
                         % (cx, cy, v[1:]))
            else:
                p.append('<text x="%.2f" y="%.2f" font-size="13.2" font-weight="800" text-anchor="middle" fill="#1e293b">%s</text>'
                         % (cx, cy, v))
    # 메모(연필) 칸 (8,4): 작은 숫자 1·4·5·6
    nr, nc = 8, 4
    for txt, dr, dc in (("1", 0, 0), ("4", 0, 2), ("5", 1, 1), ("6", 2, 2)):
        p.append('<text x="%.2f" y="%.2f" font-size="6.2" font-weight="700" text-anchor="middle" fill="#64748b">%s</text>'
                 % (bx + nc * s + (dc + 0.5) * s / 3, by + nr * s + (dr + 0.92) * s / 3, txt))
    return "".join(p)


def _pv_minesweeper():
    pid = "pvms"
    p = ['<defs><linearGradient id="%s-t" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#dbe4f1"/><stop offset="1" stop-color="#adbbd2"/></linearGradient></defs>' % pid,
         '<rect width="%d" height="%d" rx="10" fill="#e6ecf7"/>' % (PV_W, PV_H)]
    n, cs, gp = 9, 17.2, 1.8
    side = n * cs + (n - 1) * gp
    x0 = (PV_W - side) / 2
    y0 = (PV_H - side) / 2
    mines = {(0, 1), (0, 5), (0, 7), (1, 4), (1, 5), (2, 2), (2, 6), (4, 0), (4, 3), (5, 0), (5, 6), (6, 8), (7, 2), (8, 5)}
    flags = {(1, 4), (6, 8), (8, 5)}
    exploded = (4, 3)
    opened = set()
    for r in range(4):
        for c in range(9):
            opened.add((r, c))
    for cell in [(4, 0), (4, 1), (4, 2), (4, 4), (4, 5), (5, 1), (5, 2), (5, 4), (5, 5),
                 (6, 1), (6, 2), (7, 0), (7, 1), (7, 6), (7, 7), (8, 6), (8, 7)]:
        opened.add(cell)
    opened -= mines
    opened.add(exploded)
    numcol = {1: "#1d4ed8", 2: "#15803d", 3: "#dc2626", 4: "#6d28d9", 5: "#b91c1c", 6: "#0e7490", 7: "#374151", 8: "#64748b"}

    def count(r, c):
        k = 0
        for dr in (-1, 0, 1):
            for dc in (-1, 0, 1):
                if dr == 0 and dc == 0:
                    continue
                if (r + dr, c + dc) in mines:
                    k += 1
        return k

    for r in range(n):
        for c in range(n):
            x = x0 + c * (cs + gp)
            y = y0 + r * (cs + gp)
            if (r, c) in opened:
                if (r, c) == exploded:
                    p.append('<rect x="%.2f" y="%.2f" width="%.2f" height="%.2f" rx="2.6" fill="#f87171" stroke="#dc2626" stroke-width="0.7"/>' % (x, y, cs, cs))
                    mx, my = x + cs / 2, y + cs / 2
                    p.append('<path d="M%.2f %.2fV%.2fM%.2f %.2fH%.2fM%.2f %.2fL%.2f %.2fM%.2f %.2fL%.2f %.2f" stroke="#1f2937" stroke-width="1.9" stroke-linecap="round"/>'
                             % (mx, my - 5.4, my + 5.4, mx - 5.4, my, mx + 5.4,
                                mx - 3.8, my - 3.8, mx + 3.8, my + 3.8, mx + 3.8, my - 3.8, mx - 3.8, my + 3.8))
                    p.append('<circle cx="%.2f" cy="%.2f" r="3.6" fill="#111827"/>' % (mx, my))
                    p.append('<circle cx="%.2f" cy="%.2f" r="1.1" fill="#ffffff" opacity="0.85"/>' % (mx - 1.2, my - 1.3))
                else:
                    p.append('<rect x="%.2f" y="%.2f" width="%.2f" height="%.2f" rx="2.2" fill="#f2f5fb" stroke="#c3cfe0" stroke-width="0.7"/>' % (x, y, cs, cs))
                    k = count(r, c)
                    if k:
                        p.append('<text x="%.2f" y="%.2f" font-size="11.4" font-weight="800" text-anchor="middle" fill="%s">%d</text>'
                                 % (x + cs / 2, y + cs * 0.76, numcol[k], k))
            else:
                p.append('<rect x="%.2f" y="%.2f" width="%.2f" height="%.2f" rx="2.6" fill="url(#%s-t)" stroke="#8ea1bd" stroke-width="0.8"/>' % (x, y, cs, cs, pid))
                # 베벨 하이라이트(왼쪽·위 흰 선 / 오른쪽·아래 짙은 선)
                p.append('<path d="M%.2f %.2fV%.2fH%.2f" fill="none" stroke="#ffffff" stroke-width="1.5" stroke-opacity="0.85" stroke-linecap="round"/>'
                         % (x + 1.6, y + cs - 1.8, y + 1.6, x + cs - 1.8))
                p.append('<path d="M%.2f %.2fV%.2fH%.2f" fill="none" stroke="#7f93b2" stroke-width="1.2" stroke-opacity="0.55" stroke-linecap="round"/>'
                         % (x + cs - 1.6, y + 2.0, y + cs - 1.6, x + 2.0))
            if (r, c) in flags:
                fx, fy = x + cs / 2, y + cs / 2
                p.append('<path d="M%.2f %.2fV%.2f" stroke="#1f2937" stroke-width="1.6" stroke-linecap="round"/>' % (fx - 2.4, fy - 5.4, fy + 5.4))
                p.append('<path d="M%.2f %.2fL%.2f %.2fL%.2f %.2fZ" fill="#dc2626"/>' % (fx - 2.4, fy - 5.4, fx + 5.0, fy - 2.6, fx - 2.4, fy + 0.2))
                p.append('<path d="M%.2f %.2fH%.2f" stroke="#1f2937" stroke-width="1.7" stroke-linecap="round"/>' % (fx - 5.0, fy + 5.4, fx + 0.6))
    return "".join(p)


_PV_PIN_POS = {
    1: [(0, 0)],
    2: [(0, -0.55), (0, 0.55)],
    3: [(-0.55, -0.5), (0, 0), (0.55, 0.5)],
    4: [(-0.5, -0.5), (0.5, -0.5), (-0.5, 0.5), (0.5, 0.5)],
    5: [(-0.5, -0.5), (0.5, -0.5), (0, 0), (-0.5, 0.5), (0.5, 0.5)],
    6: [(-0.45, -0.6), (0.45, -0.6), (-0.45, 0), (0.45, 0), (-0.45, 0.6), (0.45, 0.6)],
    7: [(-0.45, -0.62), (0.45, -0.62), (-0.45, -0.2), (0.45, -0.2), (0, 0.2), (-0.45, 0.62), (0.45, 0.62)],
    8: [(-0.42, -0.66), (0.42, -0.66), (-0.42, -0.22), (0.42, -0.22), (-0.42, 0.22), (0.42, 0.22), (-0.42, 0.66), (0.42, 0.66)],
    9: [(-0.52, -0.55), (0, -0.55), (0.52, -0.55), (-0.52, 0), (0, 0), (0.52, 0), (-0.52, 0.55), (0, 0.55), (0.52, 0.55)],
}
_PV_PIN_COL = {1: "#b91c1c", 2: "#15803d", 3: "#1d4ed8", 4: "#1d4ed8", 5: "#b91c1c", 6: "#15803d", 7: "#1d4ed8", 8: "#1d4ed8", 9: "#b91c1c"}


def _pv_mj_face(x, y, w, h, kind, val):
    """마작패 앞면 그림 — kind: wan(만수)·pin(통수)·sou(삭수)·honor(자패)·flower(화패)."""
    cx = x + w / 2
    o = []
    if kind == "wan":
        o.append('<text x="%.1f" y="%.1f" font-size="11.6" font-weight="800" text-anchor="middle" fill="#23408f">%s</text>' % (cx, y + h * 0.44, val))
        o.append('<text x="%.1f" y="%.1f" font-size="12.2" font-weight="800" text-anchor="middle" fill="#c8283c">萬</text>' % (cx, y + h * 0.84))
    elif kind == "pin":
        n = int(val)
        col = _PV_PIN_COL.get(n, "#1d4ed8")
        rad = 6.3 if n == 1 else (2.9 if n <= 4 else 2.3)
        for (ux, uy) in _PV_PIN_POS[n]:
            px = cx + ux * (w * 0.33)
            py = y + h * 0.5 + uy * (h * 0.36)
            o.append('<circle cx="%.1f" cy="%.1f" r="%.1f" fill="none" stroke="%s" stroke-width="%.1f"/>' % (px, py, rad, col, 1.15))
            o.append('<circle cx="%.1f" cy="%.1f" r="%.1f" fill="%s"/>' % (px, py, rad * 0.42, col))
    elif kind == "sou":
        n = int(val)
        col = "#15803d" if n % 2 else "#1e40af"
        layout = {2: [(0, -0.5), (0, 0.5)], 3: [(-0.45, -0.42), (0.45, -0.42), (0, 0.42)],
                  4: [(-0.45, -0.45), (0.45, -0.45), (-0.45, 0.45), (0.45, 0.45)],
                  5: [(-0.45, -0.55), (0.45, -0.55), (0, 0), (-0.45, 0.55), (0.45, 0.55)]}.get(n, [(0, 0)])
        for (ux, uy) in layout:
            px = cx + ux * (w * 0.34)
            py = y + h * 0.5 + uy * (h * 0.34)
            o.append('<rect x="%.1f" y="%.1f" width="3.4" height="%.1f" rx="1.5" fill="%s"/>' % (px - 1.7, py - 5.2, 10.4 if n != 5 else 7.4, col))
            o.append('<path d="M%.1f %.1fV%.1f" stroke="#ffffff" stroke-width="0.8" opacity="0.5"/>' % (px, py - 3.6, py + (2.4 if n != 5 else 0.6)))
    elif kind == "honor":
        if val == "白":
            o.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" rx="2.2" fill="none" stroke="#1e40af" stroke-width="1.9"/>'
                     % (x + w * 0.23, y + h * 0.17, w * 0.54, h * 0.66))
            o.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" rx="1.2" fill="none" stroke="#1e40af" stroke-width="0.8"/>'
                     % (x + w * 0.32, y + h * 0.26, w * 0.36, h * 0.48))
        else:
            col = "#c8283c" if val == "中" else ("#15803d" if val == "發" else "#1e3a8a")
            o.append('<text x="%.1f" y="%.1f" font-size="17.5" font-weight="800" text-anchor="middle" fill="%s">%s</text>' % (cx, y + h * 0.70, col, val))
    elif kind == "flower":
        col = "#15803d" if val in ("春", "竹", "蘭") else ("#c8283c" if val in ("夏", "梅", "菊") else "#b45309")
        o.append('<text x="%.1f" y="%.1f" font-size="14.5" font-weight="800" text-anchor="middle" fill="%s">%s</text>' % (cx, y + h * 0.66, col, val))
        o.append('<circle cx="%.1f" cy="%.1f" r="1.5" fill="#f59e0b"/>' % (x + w * 0.24, y + h * 0.2))
    return "".join(o)


def _pv_mj_tile(x, y, w, h, kind, val):
    r = w * 0.16
    o = ['<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" rx="%.1f" fill="#000" opacity="0.32"/>' % (x + 1.7, y + 2.4, w, h, r),
         '<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" rx="%.1f" fill="#9a8f6f"/>' % (x + 1.1, y + 1.5, w, h, r),
         '<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" rx="%.1f" fill="#f7f3e3" stroke="#a99d7c" stroke-width="0.8"/>' % (x, y, w, h, r),
         '<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" rx="%.1f" fill="none" stroke="#ffffff" stroke-width="0.6" opacity="0.9"/>'
         % (x + 0.9, y + 0.9, w - 1.8, h - 1.8, max(1.0, r - 0.7))]
    o.append(_pv_mj_face(x, y, w, h, kind, val))
    return "".join(o)


def _pv_mahjong():
    pid = "pvmj"
    p = [_pv_shell(pid)]
    tw, th = 26, 33
    # (앞면) 목록 — 자패·만수·통수·삭수·화패를 고루
    faces = [
        ("sou", 3), ("sou", 5), ("pin", 6), ("pin", 9), ("wan", 9), ("pin", 8), ("flower", "春"), ("pin", 5), ("wan", 5), ("sou", 2),
        ("pin", 4), ("wan", 2), ("wan", 8), ("honor", "北"), ("wan", 6), ("sou", 3), ("honor", "中"), ("wan", 4), ("pin", 9),
        ("wan", 7), ("wan", 9), ("pin", 2), ("honor", "中"), ("pin", 4), ("wan", 2), ("pin", 3), ("honor", "南"), ("pin", 1), ("wan", 6),
        ("wan", 8), ("sou", 8), ("honor", "發"), ("wan", 4), ("wan", 6), ("pin", 3), ("honor", "東"), ("honor", "東"), ("honor", "白"),
        ("wan", 4), ("honor", "發"), ("pin", 7), ("honor", "白"), ("honor", "北"), ("flower", "秋"), ("honor", "白"),
        ("honor", "發"), ("honor", "中"), ("wan", 3), ("wan", 4), ("honor", "北"), ("pin", 5), ("flower", "秋"), ("honor", "白"), ("honor", "北"), ("pin", 8),
    ]
    fi = [0]

    def nxt():
        f = faces[fi[0] % len(faces)]
        fi[0] += 1
        return f

    # 아래층(맨 밑) — 위(먼) 행부터 그려 아래(가까운) 행이 겹쳐 보이게
    layer0_rows = [(34, 6), (62, 7), (90, 7), (118, 6)]
    for (ry, cnt) in layer0_rows:
        wid = (cnt - 1) * 27.5 + tw
        rx0 = (PV_W - wid) / 2
        for k in range(cnt):
            kind, val = nxt()
            p.append(_pv_mj_tile(rx0 + k * 27.5, ry, tw, th, kind, val))
    # 가운데층
    layer1_rows = [(30, 4), (58, 5), (86, 4)]
    for (ry, cnt) in layer1_rows:
        wid = (cnt - 1) * 27.5 + tw
        rx0 = (PV_W - wid) / 2 - 3
        for k in range(cnt):
            kind, val = nxt()
            p.append(_pv_mj_tile(rx0 + k * 27.5, ry, tw, th, kind, val))
    # 꼭대기층
    p.append(_pv_mj_tile(PV_W / 2 - tw / 2 - 3, 52, tw, th, "honor", "中"))
    p.append(_pv_mj_tile(PV_W / 2 - tw / 2 - 3 + 27.5, 52, tw, th, "honor", "發"))
    return "".join(p)


def _pv_ss_tile(x, y, tw, th, kind, val, hi=None):
    """사천성 패 한 장 — 입체 베벨(i아이보리) + 무늬. hi: 'sel' | 'match' | None"""
    r = 3.4
    o = ['<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" rx="%.1f" fill="#000" opacity="0.30"/>' % (x + 1.8, y + 2.2, tw, th, r),
         '<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" rx="%.1f" fill="#b6a983"/>' % (x + 1.2, y + 1.5, tw, th, r),
         '<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" rx="%.1f" fill="#faf5e6" stroke="#a99b77" stroke-width="0.8"/>' % (x, y, tw, th, r),
         '<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" rx="%.1f" fill="none" stroke="#ffffff" stroke-width="0.6" opacity="0.85"/>'
         % (x + 0.9, y + 0.9, tw - 1.8, th - 1.8, r - 0.6)]
    o.append(_pv_mj_face(x, y, tw, th, kind, val))
    if hi == "sel":
        o.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" rx="%.1f" fill="none" stroke="#f59e0b" stroke-width="2.4"/>' % (x - 0.8, y - 0.8, tw + 1.6, th + 1.6, r + 0.6))
    elif hi == "match":
        o.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" rx="%.1f" fill="none" stroke="#22c55e" stroke-width="2.2"/>' % (x - 0.8, y - 0.8, tw + 1.6, th + 1.6, r + 0.6))
    return "".join(o)


def _pv_shisensho():
    pid = "pvss"
    p = [_pv_shell(pid)]
    tw, th, gp = 32, 30, 2.4
    cols, rows = 8, 5
    wid = cols * tw + (cols - 1) * gp
    hgt = rows * th + (rows - 1) * gp
    x0 = (PV_W - wid) / 2
    y0 = (PV_H - hgt) / 2
    holes = {(1, 3), (1, 4), (2, 4), (3, 4), (1, 5), (3, 6)}
    grid = [
        [("wan", 5), ("wan", 8), ("wan", 9), ("flower", "冬"), ("flower", "春"), ("pin", 1), ("pin", 1), ("wan", 9)],
        [("sou", 2), ("wan", 8), ("honor", "中"), ("", ""), ("", ""), ("honor", "西"), ("pin", 6), ("wan", 3)],
        [("honor", "白"), ("wan", 5), ("wan", 5), ("pin", 2), ("", ""), ("pin", 3), ("wan", 8), ("wan", 8)],
        [("flower", "秋"), ("flower", "夏"), ("honor", "中"), ("wan", 7), ("", ""), ("wan", 7), ("honor", "白"), ("wan", 4)],
        [("wan", 4), ("sou", 2), ("honor", "北"), ("pin", 3), ("pin", 6), ("honor", "發"), ("wan", 7), ("wan", 2)],
    ]
    # 연결선(2번 꺾임): A(1,2) → 오른쪽 → 아래 → 오른쪽 → B(3,5)
    ax = x0 + 2 * (tw + gp) + tw
    acx = x0 + 2 * (tw + gp) + tw / 2
    acy = y0 + 1 * (th + gp) + th / 2
    bcx = x0 + 5 * (tw + gp) + tw / 2
    bcy = y0 + 3 * (th + gp) + th / 2
    midx = x0 + 4 * (tw + gp) + tw / 2
    for r in range(rows):
        for c in range(cols):
            kind, val = grid[r][c]
            if not kind:
                continue
            x = x0 + c * (tw + gp)
            y = y0 + r * (th + gp)
            hi = None
            if (r, c) == (1, 2):
                hi = "sel"
            if (r, c) == (3, 5):
                hi = "match"
            p.append(_pv_ss_tile(x, y, tw, th, kind, val, hi))
    # 초록 꺾은선 + 빛무리 (2번 꺾임)
    path = "M%.1f %.1fH%.1fV%.1fH%.1f" % (ax - 1, acy, midx, bcy, bcx - tw / 2 - 1.5)
    p.append('<path d="%s" fill="none" stroke="#fde047" stroke-width="7" stroke-linecap="round" stroke-linejoin="round" opacity="0.35"/>' % path)
    p.append('<path d="%s" fill="none" stroke="#16a34a" stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round"/>' % path)
    p.append('<circle cx="%.1f" cy="%.1f" r="3.4" fill="#16a34a" stroke="#fde047" stroke-width="1.2"/>' % (ax - 1, acy))
    p.append('<circle cx="%.1f" cy="%.1f" r="3.4" fill="#16a34a" stroke="#fde047" stroke-width="1.2"/>' % (bcx - tw / 2 - 1.5, bcy))
    return "".join(p)


def _pv_gomoku():
    pid = "pvgo"
    side = 172
    bx = (PV_W - side) / 2
    by = (PV_H - side) / 2
    defs = ('<defs>'
            '<linearGradient id="pvgo-wood" x1="0" y1="0" x2="1" y2="1">'
            '<stop offset="0" stop-color="#e6b25e"/><stop offset="0.5" stop-color="#dba245"/><stop offset="1" stop-color="#c98c31"/></linearGradient>'
            '<radialGradient id="pvgo-b" cx="0.36" cy="0.3" r="0.85">'
            '<stop offset="0" stop-color="#5d6878"/><stop offset="0.5" stop-color="#232a35"/><stop offset="1" stop-color="#0a0e14"/></radialGradient>'
            '<radialGradient id="pvgo-w" cx="0.36" cy="0.3" r="0.9">'
            '<stop offset="0" stop-color="#ffffff"/><stop offset="0.62" stop-color="#eef1f5"/><stop offset="1" stop-color="#b3bcc9"/></radialGradient>'
            '</defs>')
    p = [defs,
         '<rect width="%d" height="%d" rx="10" fill="#1a5d46"/>' % (PV_W, PV_H),
         '<rect x="%.1f" y="%.1f" width="%d" height="%d" rx="8" fill="url(#pvgo-wood)" stroke="#9c6a22" stroke-width="1.6"/>' % (bx - 1, by - 1, side + 2, side + 2)]
    cell = side / 15.0
    gx0 = bx + cell * 0.5
    gy0 = by + cell * 0.5
    # 나뭇결
    for i, off in enumerate((0.16, 0.34, 0.52, 0.71, 0.86)):
        yy = by + side * off
        p.append('<path d="M%.1f %.1fC%.1f %.1f %.1f %.1f %.1f %.1f" fill="none" stroke="#b97e26" stroke-width="0.8" opacity="0.35"/>'
                 % (bx + 4, yy, bx + side * 0.3, yy - 4 + i, bx + side * 0.65, yy + 5 - i, bx + side - 4, yy))
    # 격자
    for i in range(15):
        p.append('<path d="M%.2f %.2fV%.2fM%.2f %.2fH%.2f" stroke="#6b4318" stroke-width="0.72" opacity="0.82"/>'
                 % (gx0 + i * cell, gy0, gy0 + 14 * cell, gx0, gy0 + i * cell, gx0 + 14 * cell))
    # 화점 5개
    for (sr, sc) in ((3, 3), (3, 11), (7, 7), (11, 3), (11, 11)):
        p.append('<circle cx="%.2f" cy="%.2f" r="2.3" fill="#4a2c0c"/>' % (gx0 + sc * cell, gy0 + sr * cell))
    black = [(7, 5), (7, 6), (7, 7), (7, 8), (5, 5), (6, 6), (8, 6), (6, 9), (9, 5), (4, 7)]
    white = [(7, 4), (7, 9), (6, 5), (8, 5), (5, 6), (9, 7), (8, 8), (6, 3), (10, 6)]
    last = (7, 8)
    r = cell * 0.43
    for (sr, sc) in black + white:
        cx, cy = gx0 + sc * cell, gy0 + sr * cell
        p.append('<circle cx="%.2f" cy="%.2f" r="%.2f" fill="#000" opacity="0.28"/>' % (cx + 0.5, cy + 0.9, r))
        fill = "url(#pvgo-b)" if (sr, sc) in black else "url(#pvgo-w)"
        p.append('<circle cx="%.2f" cy="%.2f" r="%.2f" fill="%s" stroke="%s" stroke-width="%.2f"/>'
                 % (cx, cy, r, fill, "#0b1017" if (sr, sc) in black else "#8f99a8", 0.5))
    lx, ly = gx0 + last[1] * cell, gy0 + last[0] * cell
    p.append('<circle cx="%.2f" cy="%.2f" r="%.2f" fill="none" stroke="#ef4444" stroke-width="1.9"/>' % (lx, ly, r * 0.52))
    p.append('<circle cx="%.2f" cy="%.2f" r="1.5" fill="#ef4444"/>' % (lx, ly))
    return "".join(p)


_PV_BP = {1: ("#8fc0a3", "#67a184"), 2: ("#8fb0d8", "#6a8dbb"), 3: ("#e0b579", "#c2924f"), 4: ("#d69cb0", "#b2778e"),
          5: ("#a9c17f", "#86a35b"), 6: ("#aa9fd8", "#887cc0"), 7: ("#e2a08a", "#c47d65")}


def _pv_bp_block(x, y, c, col, hi=False):
    c1, c2 = _PV_BP[col]
    o = ['<rect x="%.2f" y="%.2f" width="%.2f" height="%.2f" rx="2.6" fill="%s"/>' % (x, y, c, c, c2),
         '<rect x="%.2f" y="%.2f" width="%.2f" height="%.2f" rx="2.6" fill="%s"/>' % (x, y, c, c * 0.72, c1),
         '<rect x="%.2f" y="%.2f" width="%.2f" height="1.5" rx="0.75" fill="#ffffff" opacity="0.45"/>' % (x + 2, y + 1.6, c - 4)]
    if hi:
        o.append('<rect x="%.2f" y="%.2f" width="%.2f" height="%.2f" rx="2.8" fill="none" stroke="#fde047" stroke-width="1.6"/>' % (x - 0.6, y - 0.6, c + 1.2, c + 1.2))
    return "".join(o)


def _pv_kakuro():
    pid = "pvkk"
    n = 5
    cell = 26.0
    bx = (PV_W - cell * n) / 2.0
    by = (PV_H - cell * n) / 2.0 - 4
    p = ['<defs><linearGradient id="%s-bg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#eef7f4"/><stop offset="1" stop-color="#d6ebe3"/></linearGradient></defs>' % pid,
         '<rect width="%d" height="%d" rx="10" fill="url(#%s-bg)"/>' % (PV_W, PV_H, pid)]
    p.append('<rect x="%.2f" y="%.2f" width="%.2f" height="%.2f" rx="7" fill="#ffffff" stroke="#9fc9bd" stroke-width="1.4"/>' % (bx - 5, by - 5, cell * n + 10, cell * n + 10))
    black = {(0, 0): (None, None), (0, 1): ("4", None), (0, 2): ("6", None), (0, 4): (None, None),
             (1, 0): (None, "3"), (1, 3): (None, None),
             (2, 0): (None, None), (2, 3): ("7", None),
             (3, 0): (None, "11"), (3, 2): ("5", None), (4, 0): (None, None), (4, 1): (None, "4")}
    sol = {(1, 1): "1", (1, 2): "2", (1, 4): "8", (2, 1): "9", (2, 2): "3", (2, 4): "9",
           (3, 1): "2", (3, 4): "8", (4, 2): "1", (4, 3): "3", (4, 4): "7"}
    for r in range(n):
        for c in range(n):
            x = bx + c * cell; y = by + r * cell
            if (r, c) in black:
                d, a = black[(r, c)]
                p.append('<rect x="%.2f" y="%.2f" width="%.2f" height="%.2f" rx="3.5" fill="#1e293b"/>' % (x + 1, y + 1, cell - 2, cell - 2))
                if d: p.append('<text x="%.2f" y="%.2f" font-size="8.4" font-weight="800" fill="#f8fafc">%s</text>' % (x + 4, y + 10.5, d))
                if a: p.append('<text x="%.2f" y="%.2f" font-size="8.4" font-weight="800" fill="#f8fafc" text-anchor="end">%s</text>' % (x + cell - 4, y + cell - 3, a))
            else:
                sel = (r, c) == (2, 2)
                p.append('<rect x="%.2f" y="%.2f" width="%.2f" height="%.2f" rx="3.5" fill="%s" stroke="%s" stroke-width="%s"/>' % (x + 1, y + 1, cell - 2, cell - 2, "#fef3c7" if sel else "#ffffff", "#f59e0b" if sel else "#cfe2dc", 1.8 if sel else 0.8))
                if (r, c) in sol:
                    p.append('<text x="%.2f" y="%.2f" font-size="13" font-weight="800" fill="%s" text-anchor="middle">%s</text>' % (x + cell / 2, y + cell / 2 + 4.6, "#b45309" if sel else "#1d4ed8", sol[(r, c)]))
    p.append('<text x="160" y="181" font-size="8.4" font-weight="800" fill="#0f5132" text-anchor="middle">합계에 맞게 1~9를 채우는 숫자 퍼즐</text>')
    return "".join(p)


def _pv_pyramid():
    pid = "pvpy"
    p = [_pv_shell(pid)]
    cw, ch = 21.5, 29.0
    xs, ys = cw * 0.74, 14.8
    rows = [
        [("K", "C")],
        [("Q", "H"), ("A", "S")],
        [("J", "D"), ("2", "C"), ("9", "H")],
        [("10", "S"), ("4", "H"), ("7", "D"), ("8", "C")],
        [("6", "S"), ("3", "D"), ("Q", "C"), ("5", "H"), ("9", "S")],
        [("A", "D"), ("10", "H"), ("8", "S"), ("4", "C"), ("J", "H"), ("6", "D")],
        [("2", "H"), ("7", "S"), ("6", "H"), ("7", "D"), ("9", "C"), ("3", "S"), ("5", "D")],
    ]
    removed = {(2, 0), (3, 3), (4, 0), (5, 4), (6, 0), (6, 6)}
    hi = {(6, 2), (6, 3)}
    y0 = 5.0
    for r, row in enumerate(rows):
        cnt = len(row)
        total = (cnt - 1) * xs + cw
        x0 = (PV_W - total) / 2.0
        y = y0 + r * ys
        for c, (rk, st) in enumerate(row):
            x = x0 + c * xs
            if (r, c) in removed:
                p.append('<rect x="%.2f" y="%.2f" width="%.2f" height="%.2f" rx="2.5" fill="#0e4532" stroke="#2c7a5b" stroke-width="0.7" stroke-dasharray="2 1.6" opacity="0.9"/>' % (x, y, cw, ch))
                continue
            if (r, c) in hi:
                p.append('<rect x="%.2f" y="%.2f" width="%.2f" height="%.2f" rx="4" fill="#fde047" opacity="0.36"/>' % (x - 2.4, y - 2.4, cw + 4.8, ch + 4.8))
            p.append(_pv_card(x, y, cw, ch, rk, st))
            if (r, c) in hi:
                p.append('<rect x="%.2f" y="%.2f" width="%.2f" height="%.2f" rx="3.2" fill="none" stroke="#fde047" stroke-width="1.7"/>' % (x - 1.0, y - 1.0, cw + 2.0, ch + 2.0))
    by = 150.0
    p.append(_pv_back(112, by, cw, ch, pid))
    p.append('<rect x="108.4" y="146.6" width="28.2" height="35.8" rx="3" fill="none" stroke="#ffffff" stroke-opacity="0.28" stroke-width="0.8"/>')
    p.append('<text x="%.1f" y="%.1f" font-size="6.4" text-anchor="middle" fill="#ffffff" opacity="0.85">덱 24</text>' % (126.2, 180.5))
    p.append(_pv_card(166, by, cw, ch, "4", "D"))
    p.append(_pv_card(186, by, cw, ch, "2", "H"))
    p.append('<text x="%.1f" y="%.1f" font-size="9" text-anchor="middle" fill="#fde68a" font-weight="800">6 + 7 = 13</text>' % (244, 175.5))
    return "".join(p)


def _pv_nonogram():
    p = ['<rect width="%d" height="%d" rx="10" fill="#f7f4ea"/>' % (PV_W, PV_H),
         '<rect width="%d" height="%d" rx="10" fill="none" stroke="#dcd5c2" stroke-width="1.2"/>' % (PV_W, PV_H)]
    n, cs = 10, 11.4
    clue_w, clue_h = 44.0, 40.0
    gx, gy = 84.0, 40.0
    grid_w = n * cs
    p.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" rx="4" fill="#efe9d8"/>' % (gx - clue_w, gy - clue_h, clue_w + grid_w + 4, clue_h + grid_w + 4))
    art = [
        "..##..##..",
        ".########.",
        ".########.",
        ".########.",
        "..######..",
        "...####...",
        "....##....",
        "..........",
        "..........",
        "..........",
    ]
    filled = set()
    for r in range(6):
        for c in range(10):
            if art[r][c] == "#":
                filled.add((r, c))
    row_clues = [[2, 2], [8], [8], [8], [6], [4], [2], [], [], []]
    col_clues = [[4], [6], [8], [8], [8], [8], [8], [8], [6], [4]]
    fs = 5.6
    for r in range(n):
        for k, v in enumerate(row_clues[r]):
            tx = gx - clue_w + 8 + k * 11.5
            ty = gy + r * cs + cs * 0.78
            p.append('<text x="%.1f" y="%.1f" font-size="%.1f" font-weight="800" fill="#334155">%d</text>' % (tx, ty, fs, v))
    for c in range(n):
        for k, v in enumerate(col_clues[c]):
            tx = gx + c * cs + cs * 0.62
            ty = gy - clue_h + 10 + k * 11.5
            p.append('<text x="%.1f" y="%.1f" font-size="%.1f" font-weight="800" fill="#334155">%d</text>' % (tx, ty, fs, v))
    shown_fill = {(r, c) for (r, c) in filled if r <= 5 and not (r in (4, 5) and c in (0, 7, 8, 9)) and not (r == 5 and c in (1, 2, 3, 6, 7))}
    xs = {(1, 0), (4, 0), (5, 0), (4, 1), (5, 1), (6, 0), (6, 1), (6, 2), (0, 0), (0, 1), (0, 8), (0, 9), (1, 9)}
    for r in range(n):
        for c in range(n):
            x = gx + c * cs
            y = gy + r * cs
            if (r, c) in shown_fill:
                p.append('<rect x="%.2f" y="%.2f" width="%.2f" height="%.2f" rx="1.6" fill="#1f8a5a"/>' % (x + 0.5, y + 0.5, cs - 1.0, cs - 1.0))
                p.append('<rect x="%.2f" y="%.2f" width="%.2f" height="%.2f" rx="1.4" fill="#2fa36d" opacity="0.55"/>' % (x + 1.6, y + 1.6, cs - 3.2, cs * 0.34))
            else:
                p.append('<rect x="%.2f" y="%.2f" width="%.2f" height="%.2f" rx="1.6" fill="#ffffff" stroke="#cfc7b2" stroke-width="0.55"/>' % (x + 0.5, y + 0.5, cs - 1.0, cs - 1.0))
            if (r, c) in xs:
                p.append('<path d="M%.2f %.2f l%.2f %.2f M%.2f %.2f l%.2f %.2f" stroke="#b45309" stroke-width="1.15" stroke-linecap="round"/>' % (
                    x + 3.1, y + 3.1, cs - 6.2, cs - 6.2, x + cs - 3.1, y + 3.1, -(cs - 6.2), cs - 6.2))
    p.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" fill="none" stroke="#475569" stroke-width="1.2"/>' % (gx, gy, grid_w, grid_w))
    p.append('<text x="%.1f" y="%.1f" font-size="9.4" font-weight="800" fill="#1e293b">노노그램</text>' % (14, 20))
    p.append('<text x="%.1f" y="%.1f" font-size="6.8" fill="#64748b">단서를 읽고 칸을 칠해요</text>' % (14, 30))
    p.append('<text x="%.1f" y="%.1f" font-size="8.2" font-weight="700" fill="#1f8a5a">완성하면 그림이!</text>' % (14, 166))
    return "".join(p)


def _pv_memory():
    pid = "pvmm"
    p = [_pv_shell(pid, _pv_back_pattern(pid))]
    cw, ch = 30.0, 42.0
    gap = 7.0
    cols, rows = 4, 3
    totalW = cols * cw + (cols - 1) * gap
    x0 = (PV_W - totalW) / 2.0
    y0 = (PV_H - (rows * ch + (rows - 1) * gap)) / 2.0 - 6
    faces = {(0, 1): ("Q", "S"), (1, 0): ("7", "H"), (1, 3): ("A", "D"), (2, 2): ("7", "H"), (2, 0): ("Q", "S")}
    matched = {(0, 1), (1, 0), (2, 2), (1, 3), (2, 0)}
    for r in range(rows):
        for c in range(cols):
            x = x0 + c * (cw + gap); y = y0 + r * (ch + gap)
            if (r, c) in faces:
                rk, st = faces[(r, c)]
                p.append(_pv_card(x, y, cw, ch, rk, st))
                if (r, c) in matched:
                    p.append('<rect x="%.2f" y="%.2f" width="%.2f" height="%.2f" rx="4" fill="none" stroke="#fde047" stroke-width="2.2"/>' % (x - 2, y - 2, cw + 4, ch + 4))
            else:
                p.append('<rect x="%.2f" y="%.2f" width="%.2f" height="%.2f" rx="4" fill="url(#%s-bk)" stroke="#f7f3e6" stroke-width="1.6"/>' % (x, y, cw, ch, pid))
                p.append('<rect x="%.2f" y="%.2f" width="%.2f" height="%.2f" rx="2.4" fill="none" stroke="#d9bc72" stroke-width="0.7" opacity="0.8"/>' % (x + 3.4, y + 3.4, cw - 6.8, ch - 6.8))
    p.append('<text x="160" y="181" font-size="8.4" font-weight="800" fill="#fde68a" text-anchor="middle">두 장씩 뒤집어 같은 짝을 찾아요!</text>')
    return "".join(p)


def game_preview_svg(gid):
    """홈 카드용 — 실제 게임 화면을 축소한 320×184 미리보기 SVG (표시 비율 160/92와 동일)."""
    builders = {
        "freecell": _pv_freecell, "klondike": _pv_klondike, "spider": _pv_spider, "sudoku": _pv_sudoku,
        "minesweeper": _pv_minesweeper, "mahjong": _pv_mahjong, "shisensho": _pv_shisensho,
        "gomoku": _pv_gomoku, "kakuro": _pv_kakuro,
        "pyramid": _pv_pyramid, "nonogram": _pv_nonogram, "memory": _pv_memory,
    }
    inner = builders[gid]()
    return f'<svg class="gc-preview-svg" viewBox="0 0 {PV_W} {PV_H}" role="img" aria-label="{gid} 판 미리보기">{inner}</svg>'


# ---------------------------------------------------------------------------
# 홈 페이지 (2026-12-24 개편)
# ---------------------------------------------------------------------------
def build_home():
    cards = []
    for g in GAMES:
        title_html = g["title"].split(" (", 1)[0]
        cards.append(f"""<a class="game-card" href="{g['file']}" data-game-card="{g['id']}">
          <div class="game-card-top">
            <span class="gc-ico {g['cardIcoClass']}">{ICONS[g['ico']]}</span>
            <div class="gc-title"><h3>{title_html}</h3><span class="gc-sub">{g['sub']}</span></div>
          </div>
          <div class="gc-preview" aria-hidden="true">{game_preview_svg(g['id'])}</div>
          <p class="gc-line">{g['cardDesc']}</p>
          <div class="game-card-foot"><span data-card-stat="{g['id']}">아직 기록 없음</span></div>
        </a>""")
    cards_html = "\n        ".join(cards)

    # 오늘의 도전 메뉴 (보조 버튼)
    today_menu = []
    for gid, file, nm in [("freecell", "freecell.html", "프리셀"), ("klondike", "klondike.html", "클론다이크"), ("spider", "spider.html", "스파이더"),
                          ("sudoku", "sudoku.html", "스도쿠"), ("mahjong", "mahjong.html", "마작"), ("shisensho", "shisensho.html", "사천성"), ("gomoku", "gomoku.html", "오목"), ("kakuro", "kakuro.html", "크로스 섬"),
                          ("pyramid", "pyramid.html", "피라미드"), ("nonogram", "nonogram.html", "노노그램"), ("memory", "memory.html", "기억력 짝 맞추기")]:
        today_menu.append(f'<a class="daily-chip" href="{file}?daily=TODAY">{nm} 오늘의 도전</a>')
    today_menu_html = "".join(today_menu)

    ld = {
        "@context": "https://schema.org",
        "@type": "WebSite",
        "name": BRAND,
        "url": SITE,
        "inLanguage": "ko-KR",
        "description": DESC_SITE,
    }
    main = f"""<main id="main">
    <section class="home-quick" id="quickPlay" aria-label="지금 바로 한 판">
      <div class="wrap">
        <div class="quick-card" id="quickCard">
          <span class="quick-ico" id="quickIco" aria-hidden="true">{ui('bolt', 24)}</span>
          <div class="quick-copy">
            <span class="quick-kicker" id="quickKicker">지금 바로 한 판</span>
            <b class="quick-title" id="quickTitle">오늘의 추천 한 판</b>
            <span class="quick-note" id="quickNote">누르면 바로 시작해요</span>
          </div>
          <a class="quick-go" id="quickGo" href="daily-puzzle.html">{ui('play', 14)}<span id="quickGoText">바로 시작</span></a>
        </div>
        <div class="quick-meta">
          <a class="quick-chip" id="quick3min" href="daily-puzzle.html">{ui('bolt', 13)} 오늘의 3분 한 수</a>
          <a class="quick-chip" id="quickDaily" href="freecell.html?daily=TODAY">{ui('calendar', 13)} <span id="quickDailyText">오늘의 도전</span></a>
          <span class="quick-chip streak" id="homeStreak">{ui('flame', 13)} <span id="homeStreakText">0일 연속</span></span>
          <button type="button" class="quick-chip badges" id="homeBadges" aria-haspopup="dialog">{ui('trophy', 13)} 배지 <span class="qc-n" id="homeBadgesText">0 / 12</span></button>
          <button type="button" class="quick-chip tier" id="homeTier" aria-haspopup="dialog" title="두뇌 점수와 티어"><span class="qc-ico" aria-hidden="true">{ui('brain', 13)}</span> <span id="homeTierText">브론즈</span> <span class="qc-n" id="homeTierScore">0점</span> <span class="qc-bar" aria-hidden="true"><i id="homeTierBar" style="width:0%"></i></span></button>
        </div>
      </div>
    </section>
    <section class="home-hero" aria-label="{BRAND} 시작">
      <div class="wrap">
        <h1 class="home-title">{BRAND} <span aria-hidden="true">·</span> <em>{SLOGAN}</em></h1>
        <p class="home-tagline">가볍게 즐기는 두뇌 게임 12종, 막힐 때는 차근차근 이유까지.</p>
        <div class="hero-actions">
          <a class="btn primary hero-main-cta" id="btn-3min" href="daily-puzzle.html">{ui('bolt', 16)} 오늘의 3분 한 수 시작</a>
          <button type="button" class="btn hero-sub-cta" id="btn-today-daily" aria-expanded="false" aria-controls="todayDailyMenu">{ui('calendar', 16)} 오늘의 도전</button>
        </div>
        <div class="today-daily-menu" id="todayDailyMenu" hidden>{today_menu_html}</div>
      </div>
    </section>

    <section class="home-continue" id="sceneArea" aria-label="막힌 장면 다시 풀기" hidden>
      <div class="wrap">
        <div class="continue-head scene-head" id="sceneHead" hidden><h2>막힌 장면 다시 풀기</h2><span class="continue-sub">{ui('pin', 13)} 저장해 둔 장면을 그대로 다시 도전</span></div>
        <div class="continue-grid" id="sceneGrid"></div>
      </div>
    </section>
    <section class="home-first" id="firstVisit" aria-label="첫 방문 안내">
      <div class="wrap">
        <p class="first-line"><a href="daily-puzzle.html">{ui('bolt', 15)} 오늘의 3분 한 수</a>로 가볍게 시작하거나, 아래에서 하고 싶은 게임을 골라 바로 시작해 보세요.</p>
      </div>
    </section>

    <section class="home-games" id="games" aria-label="게임 12종">
      <div class="wrap">
        <p class="home-learn-note"><span class="hln-ico" aria-hidden="true">{ui('learn', 15)}</span><span>처음이신가요? 게임 화면 위의 <b>배우기</b>를 누르면 실제 판에서 한 수씩 눌러 보며 규칙과 요령을 차근차근 알려드려요.</span></p>
        <div class="games-grid">
        {cards_html}
        </div>
      </div>
    </section>

    <section class="home-diff" aria-label="차별점">
      <div class="wrap">
        <p class="diff-line"><span>{ui('bulb', 14)} 3단계 이유 설명 힌트</span><span aria-hidden="true">·</span><span>{ui('shield', 14)} 방해(광고·팝업) 없음</span><span aria-hidden="true">·</span><span>{ui('stoneBlack', 14)} 한국 로컬 게임(오목·사천성)</span><span aria-hidden="true">·</span><span>{ui('bigText', 14)} 큰 글씨</span><span aria-hidden="true">·</span><span>{ui('user', 14)} 가입 없이 바로</span></p>
      </div>
    </section>

    <section class="home-bottom" aria-label="공략 · 업데이트">
      <div class="wrap">
        <a class="home-guide-link" href="guides.html">
          <b>{ui('book', 16)} 공략 바로가기</b>
          <span>프리셀 묶음 이동, 스도쿠 메모, 사천성 바깥 연결, 오목 3-3 금수 — 직접 눌러 보며 익혀요.</span>
        </a>
        <section class="home-updates" id="updates" aria-label="업데이트 소식">
          <details class="updates-details" id="updatesDetails">
            <summary>
              <span class="ud-title">{ui('sparkle', 15)} 업데이트 소식</span>
              <span class="ud-hint">눌러서 보기</span>
              <span class="ud-arrow" aria-hidden="true">{ui('next', 14)}</span>
            </summary>
            <ul class="update-list">
              <li><b>2026-12-26</b><span>게임 교체 — 2048과 블록 퍼즐을 빼고 <b>크로스 섬(Cross Sums · 숫자 합계 퍼즐)</b>과 <b>기억력 카드 짝 맞추기(Memory)</b>를 새로 넣었어요. 크로스 섬은 입문 5×5·보통 7×7·어려움 9×9(유일해·논리 풀이 검증), 기억력 짝 맞추기는 쉬움 4×3·보통 4×4·어려움 6×4이며 둘 다 3단계 이유 힌트·배우기 튜토리얼·오늘의 도전·자동 저장을 갖췄어요.</span></li>
              <li><b>2026-12-26</b><span>뮤즈 점검 반영 — 힌트 안내를 보드 아래 안내바로 내리고 토스트를 화면 위로 옮겨 게임판을 가리지 않게 했어요. 문구·조사(을/를·이/가) 전수 교정, 스파이더 힌트 품질 개선, 피라미드 수 세기 정확성 점검, 스도쿠 ‘지우기’ 중복 정리, 모바일 지뢰찾기·사천성 칸 확대(줌·가로 스크롤), 큰 보드 모드(기본 켜짐)·보드 줌·전체화면·왼손잡이 모드, 판 번호·카카오톡 공유 버튼, 12종 ‘배우기’ 초보자 눈높이 개편을 담았어요.</span></li>
              <li><b>2026-12-25</b><span>도파민 보상 4종 — 🧠 두뇌 점수·티어 승급(브론즈→실버→골드→플래티넘→마스터), 승리·연속 달성으로 여는 카드 뒷면·보드 테마 12종 해금, 노노그램 완성 그림 도감(29종), 직전 기록을 넘어서면 ‘신기록 갱신! 👑’ 크라운 배지·보드 반짝임·실시간 페이스 비교까지 더했어요. 기록 백업에 두뇌 점수·해금 테마·도감을 모두 담고, 백업 파일(.json) 저장·불러오기도 추가했어요.</span></li>
              <li><b>2026-12-25</b><span>새 게임 3종 — 피라미드 솔리테어(합이 13이 되는 짝 맞추기), 노노그램(숫자 단서로 픽셀 그림 완성), 2048(숫자 타일 합치기)을 더해 카드 게임 4종·두뇌 퍼즐 8종, 모두 12종이 되었어요.</span></li>
              <li><b>2026-12-25</b><span>문구 다듬기 — 홈 태그라인을 새 문구로 바꾸고, 사이트 곳곳의 안내 문구를 더 쉽고 간단하게 다듬었어요. 휴대폰 가로 화면에서도 공략·소개·문의·개인정보 페이지를 그대로 볼 수 있어요.</span></li>
              <li><b>2026-12-24</b><span>도파민 업그레이드 — 승리 카드 폭포·팡파레, 콤보 음정 상승·플로팅 점수(+스도쿠 숫자 9칸 완성 반짝임·‘숫자 N 완성!’ 배지), 연속 달성(스트릭)·배지 12종, 새 최고 기록 강조·‘아깝다’ 격려, 선택형 무힌트 챌린지·3분 타임어택.</span></li>
              <li><b>2026-12-24</b><span>새 게임 — 9번째 게임 ‘블록 퍼즐(10×10)’: 3조각 세트·줄 지우기·동시 콤보 보너스, 일반 10×10·넓은 판 12×12·도전·오늘의 도전, 드래그·누르기 배치, 3단계 힌트.</span></li>
              <li><b>2026-12-24</b><span>새 기능 — 오늘의 3분 한 수, 이유를 보여주는 단계별 힌트, 막힌 장면 저장 · 같은 판 공유 링크, 스도쿠 자동 저장, 게임별 ‘배우기’ 튜토리얼.</span></li>
              <li><b>2026-12-24</b><span>브랜드·슬로건 — Hey, My Brain! · 잠든 뇌를 깨우다.로 새 단장. 게임에 들어가면 멈췄던 판을 자동으로 이어서 엽니다.</span></li>
              <li><b>2026-12-23</b><span>실감 트럼프 카드 아트, 모바일 가로 꽉 채우기, 열별 간격 압축, 스파이더 촤라락 배분.</span></li>
              <li><b>2026-12-22</b><span>4색 카드, 테이블 테마 4종, 집중 사운드, 한 판 되짚기(복기), 지뢰찾기 무추측 판.</span></li>
            </ul>
          </details>
        </section>
      </div>
    </section>
  </main>"""
    return page_html("home", f"{BRAND} — {SLOGAN} 무료 고전 카드·두뇌 게임 12종", DESC_SITE, main, ld)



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
            <p class="game-lead">{SLOGAN} 프리셀·클론다이크·스파이더·피라미드 솔리테어, 스도쿠, 지뢰찾기, 마작 솔리테어, 사천성, 오목, 크로스 섬, 노노그램, 기억력 짝 맞추기까지 12종을 설치 없이 브라우저에서 즐기는 무료 고전 카드·두뇌 게임 사이트입니다.</p>
          </div>
        </div>
      </div>
    </section>
    <div class="wrap">
      <div class="article-section">
        <div class="prose">
          <div class="prose-card">
            <h2>{BRAND}을 만든 이유</h2>
            <p>사이트 이름 ‘{BRAND}’과 슬로건 ‘{SLOGAN}’에는 하루 몇 분, 가벼운 한 판으로 잠든 머리를 깨워 기분 좋게 하루를 시작하시길 바라는 마음을 담았어요. 고전 카드 게임과 두뇌 퍼즐은 잠깐 쉬어 가기 좋지만, 광고 팝업이 뜨거나 로그인·설치를 요구하는 곳도 많죠. {BRAND}은 누구나 부담 없이 열어 바로 즐길 수 있도록 아래 원칙으로 만들었어요.</p>
            <ul>
              <li><b>이유를 알려 주는 3단계 힌트</b> — 막히면 ‘힌트’를 눌러 <b>① 어디를 볼지 → ② 왜 그런지 → ③ 정답</b> 순서로 이유까지 알려 줘요. 정답만 알려 주는 힌트가 아니라, 다음에 같은 상황을 스스로 풀 수 있게 돕습니다.</li>
              <li><b>방해(광고·팝업) 없음</b> — 게임을 가리는 팝업·전면 광고·로그인 요구·하트 제한이 없어요. 처음부터 끝까지 게임판만 차분하게 보여 줍니다.</li>
              <li><b>한국 로컬 게임</b> — 오목(렌주룰 금수 옵션)·사천성·마작 솔리테어처럼 우리에게 익숙한 놀이를 우리 말 해요체 안내와 한국식 표기로 다듬어 담았어요.</li>
              <li><b>100% 자체 제작</b> — 카드 그림, 마작패·사천성 패 그림, 노노그램 픽셀 그림 도안, 게임 규칙, 퍼즐과 판 만들기, 오목 AI까지 외부 게임 라이브러리나 남의 이미지·소리 없이 직접 만들었어요.</li>
              <li><b>설치·회원가입 없음</b> — 페이지를 열면 바로 게임이 시작돼요. 계정도, 입력할 정보도 필요 없어요.</li>
              <li><b>기록은 내 기기 안에</b> — 승리 횟수, 연승, 최고 기록, 최근 기록, 오늘의 도전 완료 여부는 서버가 아니라 내 브라우저에만 저장돼요.</li>
              <li><b>전면 동영상 광고 · 하트/에너지 제한 없음</b> — 게임 사이에 전면 동영상 광고를 끼워 넣거나, 하트·에너지가 떨어지면 멈추는 제한이 없어요. 하고 싶을 때 얼마든지 즐길 수 있어요.</li>
              <li><b>눈이 편한 화면</b> — 기기 설정을 따르는 라이트·다크 테마, <b>큰 글씨 모드</b>, 테이블 테마 7종(클래식 그린·미드나잇 네이비·다크 에메랄드·원목 우드·밤하늘·미니멀 화이트·로얄 골드), 카드 뒷면 5종(클래식 블루·한지 아이보리·다크 에메랄드·밤하늘·로얄 골드), 직접 합성한 빗소리·화이트노이즈 <b>집중 사운드</b>, 큰 보드 모드(기본 켜짐)·보드 줌(75~200%)·전체화면·왼손잡이 모드, 휴대폰 화면에 맞춘 반응형 화면을 갖췄어요.</li>
              <li><b>해법 검증된 판</b> — 프리셀·클론다이크·스파이더는 자체 해법 검증기를 통과한 판만 내고, 지뢰찾기 ‘추측 없는 판’도 논리만으로 풀리는지 계산으로 확인한 판만 내요. 마작·사천성은 없앨 순서를 거꾸로 정해 만든 배치, 스도쿠·노노그램은 답이 하나뿐인지 확인한 문제만 냅니다. 판이 끝나면 <b>한 게임 더</b>로 바로 다음 판을 시작할 수 있어요.</li>
              <li><b>보상과 기록</b> — 승리하면 두뇌 점수가 쌓여 브론즈→실버→골드→플래티넘→마스터 티어로 오르고, 승리·연속 달성으로 테마 7종·카드 뒷면 5종이 열려요. 배지 12종, 노노그램 완성 그림 도감 106종, 직전 기록 추월 크라운·실시간 페이스 비교도 있어요. 기록은 서버 없이 브라우저에만 저장되고, 백업 코드·백업 파일(.json)로 옮길 수 있습니다.</li>
              <li><b>매일 가볍게 · 이어하기</b> — <b>오늘의 3분 한 수</b>에서 매일 바뀌는 스도쿠·오목 한 수를 1~3분 안에 풀어 볼 수 있어요. 스도쿠는 입력할 때마다 자동 저장되고, 다른 게임도 다시 들어오면 하던 판을 그대로 이어서 열어요. <b>이 장면 저장</b>으로 막힌 장면을 다시 도전하거나, <b>이 판 공유하기</b>로 같은 판 링크를 보낼 수도 있어요.</li>
              <li><b>인터랙티브 공략</b> — 자주 막히는 네 가지(프리셀 여러 장 이동, 스도쿠 메모, 사천성 바깥 연결, 오목 3-3 금수)를 작은 데모 보드에서 직접 눌러 보며 익히는 <a href="guides.html">공략 페이지</a>가 있어요.</li>
              <li><b>오프라인 실행</b> — 한 번 방문하면 페이지와 게임 파일이 브라우저에 저장되어, 오프라인에서도 게임을 즐길 수 있어요.</li>
            </ul>

            <h2>수록 게임 12종</h2>
            <h3>프리셀 (FreeCell)</h3>
            <p>빈칸 4개(프리셀)와 8개 열, 홈칸 4개로 52장 카드를 정리하는 카드 게임이에요. 카드가 모두 앞면이라 수 읽기와 빈칸 활용이 핵심이에요. 자체 해법 검증기를 통과한 <b>해법 검증된 판</b>만 내고, 클릭·더블클릭·드래그 이동, 무제한 되돌리기, 이유까지 알려 주는 전략 힌트, 자동 완성, 게임 번호와 오늘의 도전, 승수·연승 기록이 있어요.</p>
            <h3>클론다이크 솔리테어 (Klondike)</h3>
            <p>7개 열과 홈칸 4개로 카드를 정리하는 가장 널리 알려진 솔리테어예요. 1장 뽑기·3장 뽑기 모두 해법 검증기를 통과한 판만 내고, 두 방식을 오갈 수 있어요. 클릭·더블클릭·드래그, 무제한 되돌리기, 전략 힌트, 자동 완성, 오늘의 도전이 있어요.</p>
            <h3>스파이더 솔리테어 (Spider)</h3>
            <p>104장 카드로 같은 무늬 K→A 세트 8개를 완성하는 게임이에요. 1수트(쉬움)·2수트(보통)·4수트(어려움) 모두 해법 검증기를 통과한 <b>해법 검증된 판</b>만 내요. 같은 무늬의 내림차순 묶음만 옮길 수 있고, 무제한 되돌리기와 전략 힌트가 있어요.</p>
            <h3>스도쿠 (Sudoku)</h3>
            <p>9×9 칸에 1부터 9까지 숫자를 채우는 논리 퍼즐이에요. 쉬움·보통·어려움 난이도와 매일 새로워지는 오늘의 퍼즐이 있고, 모든 퍼즐은 답이 하나뿐인지 확인한 뒤 출제해요. 단독 후보·숨은 단독 후보를 짚어 주는 <b>전략 힌트</b>, 메모(연필) 모드, 숫자 하이라이트, 실수 체크, 되돌리기, 키보드 입력이 있어요.</p>
            <h3>지뢰찾기 (Minesweeper)</h3>
            <p>숫자 단서를 모아 지뢰를 피하고 모든 안전한 칸을 여는 추리 게임이에요. 초급(9×9·지뢰 10개), 중급(16×16·40개), 고급(30×16·99개) 난이도가 있고 첫 클릭은 항상 안전해요. 안전·지뢰 칸을 짚어 주는 <b>전략 힌트</b>, 우클릭 깃발, 모바일용 깃발 모드, 타이머·남은 지뢰 수 표시가 있어요.</p>
            <h3>마작 솔리테어 (Mahjong Solitaire)</h3>
            <p>144장 마작패가 층층이 쌓인 판에서 열린 패 두 장을 맞춰 모두 없애는 퍼즐이에요. 거북이(Turtle)·성(Fortress)·피라미드(Pyramid) 세 가지 모양이고, 없앨 순서를 거꾸로 정해 만든 해법 검증 배치만 내요. 무제한 되돌리기, 이유까지 알려 주는 전략 힌트, 남은 패 섞기, 열린 패 강조, 게임 번호와 오늘의 도전이 있어요.</p>
            <h3>사천성 (Shisen-Sho)</h3>
            <p>144장 마작패(36종 × 4장)를 18×8 판(모바일은 9×16)에 펼쳐, 같은 패 두 장을 <b>두 번 이하로 꺾이는 선</b>으로 이어 모두 없애는 퍼즐이에요. 보드 바깥 여백으로도 이을 수 있고, 해법을 검증한 배치만 내요. 꺾은선 빔 연출, 무제한 되돌리기, 꺾임 수와 이유를 알려 주는 전략 힌트, 남은 패 섞기, 게임 번호와 오늘의 도전이 있어요.</p>
            <h3>오목 (Gomoku)</h3>
            <p>15×15 바둑판(화점 5개)에서 가로·세로·대각선으로 다섯 알을 먼저 이으면 이기는 보드 게임이에요. <b>초급·중급·고급 AI 대전</b>과 2인 대전, 흑·백 선택, 렌주룰 금수(3-3·4-4·장목 금지) 옵션이 있어요. 직접 만든 AI, 원목 바둑판과 테이블 테마 7종, 입체 흑·백 돌, 마지막 착수 표시와 5목 줄 강조, 바둑알 소리, 무르기, 전략 힌트, ‘오늘의 대결’이 있어요.</p>
            <h3>크로스 섬 (Cross Sums · 숫자 합계 퍼즐)</h3>
            <p>검은 단서 칸에 적힌 합계 숫자에 맞춰 흰 칸에 1~9를 채우는 고전 숫자 퍼즐이에요. 한 구간 안에서는 같은 숫자를 두 번 쓸 수 없고, 합계를 넘거나 숫자가 겹치면 바로 경고가 떠요. 입문 5×5·보통 7×7·어려움 9×9 모든 퍼즐은 파이썬 솔버로 유일한 정답과 논리 풀이 가능성을 미리 검증했고, 숫자 패드·메모(후보 숫자)·3단계 이유 힌트·배우기 튜토리얼·오늘의 도전·자동 저장을 지원해요.</p>
            <h3>피라미드 솔리테어 (Pyramid Solitaire)</h3>
            <p>28장 카드를 7줄 피라미드로 쌓고, 열린 두 카드의 숫자 합이 13이 되면(또는 K 한 장) 짝지어 없애는 카드 게임이에요. 덱에서 한 장씩 뽑아 버린 카드 더미 맨 위 카드와도 짝을 지을 수 있고, 덱은 기본 2회(또는 5회)까지 재활용해요. 무제한 되돌리기, 이유를 알려 주는 3단계 힌트, 오늘의 도전, 자동 저장이 있어요.</p>
            <h3>노노그램 (Nonogram)</h3>
            <p>행과 열의 숫자 단서를 읽고 칸을 칠해 숨은 픽셀 그림을 완성하는 논리 퍼즐이에요. 입문 5×5·보통 10×10·어려움 15×15 난이도가 있고, 모든 도안은 답이 하나뿐인지 확인한 직접 만든 그림이에요. PC 우클릭·모바일 X 표시, 드래그 연속 칠하기, 완성된 줄 숫자 자동 회색 처리, 이유를 알려 주는 3단계 논리 힌트, 완성 시 컬러 그림 공개, 오늘의 퍼즐, 자동 저장이 있어요.</p>
            <h3>기억력 카드 짝 맞추기 (Memory)</h3>
            <p>뒤집힌 자체 제작 트럼프 카드를 두 장씩 뒤집어 같은 무늬·숫자 짝을 모두 찾는 전통 기억력 게임이에요. 쉬움 4×3(12장)·보통 4×4(16장)·어려움 6×4(24장)이 있고, 부드러운 카드 뒤집기 3D 애니메이션·연속 콤보 보너스·3단계 이유 힌트·배우기 튜토리얼·오늘의 도전·자동 저장·판 번호 공유를 지원해요. ‘화면·테마’에서 해금한 카드 뒷면 5종을 그대로 쓸 수 있어요.</p>

            <h2>이용 방법</h2>
            <ol>
              <li>홈에서 하고 싶은 게임을 고르거나 <b>오늘의 3분 한 수 시작</b>으로 매일의 짧은 문제를 풀어 보세요. 게임 화면의 ‘오늘의 도전’으로 그 게임의 오늘 문제를 시작할 수 있어요.</li>
              <li>게임 화면에서 바로 즐기고, 게임판 아래 ‘규칙 · 공략 · FAQ’를 펼치면 규칙과 공략을 볼 수 있어요.</li>
              <li>오른쪽 위 테마 단추(라이트·다크)로 화면 테마를 바꿀 수 있고, 게임 화면의 ‘화면·테마’에서 큰 글씨 모드·테이블 테마 7종·카드 뒷면 5종·집중 사운드와 함께 큰 보드 모드·보드 줌·전체화면·왼손잡이 모드를 설정할 수 있어요. 모바일에서는 왼쪽 위 메뉴로 게임을 오갈 수 있어요.</li>
              <li>브라우저 메뉴의 ‘홈 화면에 추가’를 고르면 앱처럼 열 수 있어요.</li>
            </ol>

            <h2>문의</h2>
            <p>버그 신고, 기능 제안, 기타 문의는 <a href="contact.html">문의 페이지</a> 또는 <a href="mailto:{MAIL}">{MAIL}</a>로 보내 주세요.</p>
            <p class="prose-meta">최종 업데이트: 2026년 12월 26일</p>
          </div>
        </div>
      </div>
    </div>
  </main>"""
    desc = f"{BRAND} 소개 — {SLOGAN} 프리셀·클론다이크·스파이더·피라미드 솔리테어·스도쿠·지뢰찾기·마작 솔리테어·사천성·오목·크로스 섬·노노그램·기억력 짝 맞추기 12종을 100% 자체 제작으로 제공하는 무료 고전 카드·두뇌 게임 사이트의 원칙과 이용 방법."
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
            <p class="prose-meta">시행일: 2026년 12월 24일</p>
            <h2>1. 수집하는 개인정보</h2>
            <p>{BRAND}은 회원가입 절차가 없으며, 이름·이메일·전화번호·주소 등 이용자를 식별할 수 있는 개인정보를 수집하지 않습니다. 게임은 모두 이용자의 브라우저 안에서 실행되며, 게임 플레이 내용이 서버로 전송되지 않습니다. 다만 이용자가 문의 이메일({MAIL})로 보낸 주소·문의 내용은 답변 목적으로만 처리하며, 다른 용도로 저장하거나 제3자에게 제공하지 않습니다. 문의 답변을 위해 필요한 기간 동안만 보관합니다.</p>
            <h2>2. 브라우저에 저장되는 정보</h2>
            <p>게임 편의를 위해 아래 정보가 이용자의 브라우저 로컬 저장소(localStorage)에만 저장됩니다. 이 정보는 외부로 전송되지 않으며, 이용자가 브라우저의 사이트 데이터를 삭제하면 함께 지워집니다.</p>
            <ul>
              <li>화면 테마 설정 (라이트·다크 · 저장 전에는 기기 설정을 따름), 큰 글씨 모드 설정, 테이블 테마(클래식 그린·미드나잇 네이비·원목 우드·미니멀 화이트), 집중 사운드(끔·빗소리·화이트노이즈) 설정</li>
              <li>게임별 승리 횟수, 연승, 최고 기록, 최근 플레이 기록</li>
              <li>오늘의 도전 완료 여부, 오늘의 3분 한 수 완료 기록</li>
              <li>진행 중인 게임의 자동 저장(스도쿠 퍼즐 입력·메모·시간)과 이어하기 진행 상태, 📌 저장해 둔 막힌 장면</li>
              <li>클론다이크 뽑기 방식(1장/3장), 스파이더 수트 수, 스도쿠 난이도, 지뢰찾기 난이도, 마작 레이아웃·열린 패 강조, 사천성 판 모양·게임 번호, 오목 모드·난이도·돌 색·렌주룰 금수, 크로스 섬·기억력 짝 맞추기 난이도 같은 최근 선택한 설정</li>
            </ul>
            <h2>3. 서비스 워커와 오프라인 캐시</h2>
            <p>오프라인에서도 게임을 이용할 수 있도록 서비스 워커가 페이지·스타일시트·스크립트·아이콘 파일을 브라우저 캐시에 저장합니다. 캐시에는 개인정보가 포함되지 않으며, 브라우저의 사이트 데이터 삭제로 언제든 제거할 수 있습니다.</p>
            <h2>4. 쿠키 및 분석 도구</h2>
            <p>현재 {BRAND}은 자체 쿠키를 사용하지 않으며, 방문 통계 분석 도구도 사용하지 않습니다. 향후 사이트 운영과 서비스 개선을 위해 광고(예: Google AdSense)나 접속 통계 분석 도구를 도입할 경우, Google 등 제3자 사업자가 쿠키를 사용해 광고를 게재하거나 방문 통계를 수집할 수 있습니다. 이 경우 이 방침을 갱신해 시행 전에 안내하며, 이용자는 브라우저 설정이나 <a href="https://adssettings.google.com" rel="noopener noreferrer" target="_blank">Google 광고 설정</a>에서 맞춤 광고를 거부할 수 있습니다.</p>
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
        ("기록이 사라졌어요. 복구할 수 있나요?", "게임 기록은 서버가 아닌 브라우저의 로컬 저장소에만 저장되므로, 브라우저 데이터를 삭제했거나 다른 기기·다른 브라우저로 접속하면 기록이 보이지 않습니다. 다만 게임 화면의 ‘⚙️ 화면·테마’ 설정 안 ‘기록 백업·복원’에서 받은 기록 백업 코드를 저장해 두셨다면 언제든 복원할 수 있습니다. 새 기록을 시작하는 경우에도 백업 코드로 기록을 되돌릴 수 있으니, 기록이 중요한 분은 백업 코드를 메모해 두시길 권합니다."),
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
                <a class="mail" href="mailto:{MAIL}?subject={MAIL_SUBJECT}">{MAIL}</a>
                <p>제목에 게임 이름을 적어 주시면 확인이 빠릅니다. (예: [프리셀] 이동 오류)</p>
              </div>
              <div class="toolbar-group">
                <a class="btn primary" href="mailto:{MAIL}?subject={MAIL_SUBJECT}">메일 보내기</a>
                <button type="button" class="btn" data-copy-mail="{MAIL}">주소 복사</button>
              </div>
            </div>
            <h2>문의 전에 확인해 보세요</h2>
            <ul>
              <li><b>게임 방법이 궁금할 때</b> — 각 게임 페이지 아래의 ‘규칙 · 공략 · FAQ’와 아래 자주 묻는 질문에 대부분의 답이 정리되어 있습니다.</li>
              <li><b>기록이 보이지 않을 때</b> — 기록은 브라우저 로컬 저장소에만 저장되어 기기나 브라우저를 바꾸면 이어지지 않습니다. 게임 화면의 ‘⚙️ 화면·테마’ 설정 안 ‘기록 백업·복원’에서 기록 백업 코드를 저장해 두셨다면 언제든 복원할 수 있습니다.</li>
              <li><b>개인정보 관련 질문</b> — <a href="privacy.html">개인정보처리방침</a>을 먼저 확인해 보세요.</li>
            </ul>
            {faq_panel(faq_items)}
            <p class="prose-meta">운영: {BRAND} · 문의 이메일: {MAIL}</p>
          </div>
        </div>
      </div>
    </div>
  </main>"""
    desc = f"{BRAND} 문의 페이지 — 버그 신고, 기능 제안, 게임 관련 질문을 이메일({MAIL})로 보내 주세요."
    return page_html("contact", "문의", desc, main, ld)


def build_daily_puzzle():
    main = f"""<main id="main">
    <section class="dp-head">
      <div class="wrap">
        <nav class="breadcrumb" aria-label="위치 경로"><a href="index.html">홈</a><span class="sep">›</span><span class="cur">오늘의 3분 한 수</span></nav>
        <div class="dp-title-row">
          <span class="dp-title-ico" aria-hidden="true">{ui('bolt', 24)}</span>
          <div>
            <h1>오늘의 3분 한 수</h1>
            <p class="game-lead">매일 바뀌는 짧은 문제 한 판 — 스도쿠 ‘결정적 한 칸’과 오목 ‘결정적 한 수’를 1~3분 만에 풀어 보세요.</p>
          </div>
          <span class="dp-date" id="dpDate" aria-live="polite"></span>
        </div>
      </div>
    </section>

    <section class="dp-section" aria-label="오늘의 문제">
      <div class="wrap">
        <div class="dp-tabs seg" role="tablist" aria-label="오늘의 문제 종류">
          <button type="button" class="seg-btn dp-tab" id="dpTabSudoku" role="tab" aria-selected="true" aria-controls="dpPanelSudoku">{ui('sudoku', 15)} 스도쿠 · 결정적 한 칸</button>
          <button type="button" class="seg-btn dp-tab" id="dpTabGomoku" role="tab" aria-selected="false" aria-controls="dpPanelGomoku">{ui('stoneBlack', 15)} 오목 · 결정적 한 수</button>
        </div>

        <div class="dp-panel" id="dpPanelSudoku" role="tabpanel" aria-labelledby="dpTabSudoku">
          <div class="dp-card">
            <p class="dp-prompt"><b>오늘의 스도쿠</b> — 지금 보드에서 <b>바로 확정할 수 있는 ‘단 한 칸’</b>을 찾아 누르세요. 정답이면 어떤 논리로 확정되는지 알려드려요.</p>
            <div class="dp-sudoku-wrap">
              <div class="dp-sudoku" id="dpSudokuBoard" role="grid" aria-label="오늘의 스도쿠 보드"></div>
              <div class="dp-side">
                <div class="dp-result" id="dpSudokuResult" aria-live="polite" hidden></div>
                <p class="dp-msg" id="dpSudokuMsg" aria-live="polite">빈칸 중 ‘지금 확정할 수 있는 칸’을 눌러 보세요.</p>
                <p class="dp-help">정답: <b id="dpSudokuTechnique">—</b> · 시도 <b id="dpSudokuTries">0</b>회</p>
              </div>
            </div>
          </div>
        </div>

        <div class="dp-panel" id="dpPanelGomoku" role="tabpanel" aria-labelledby="dpTabGomoku" hidden>
          <div class="dp-card">
            <p class="dp-prompt"><b>오늘의 오목</b> — <b>흑 차례</b>입니다. 상대 위협을 막거나 내 돌을 잇는 <b>결정적인 한 수</b>를 교차점에서 찾아 누르세요.</p>
            <div class="dp-gomoku-wrap">
              <div class="dp-go-board" id="dpGoBoard" role="group" aria-label="오늘의 오목 보드 15×15"></div>
              <div class="dp-side">
                <div class="dp-result" id="dpGomokuResult" aria-live="polite" hidden></div>
                <p class="dp-msg" id="dpGomokuMsg" aria-live="polite">흑돌을 놓을 결정적인 한 교차점을 눌러 보세요.</p>
                <p class="dp-help">정답 유형: <b id="dpGomokuType">—</b> · 시도 <b id="dpGomokuTries">0</b>회</p>
              </div>
            </div>
          </div>
        </div>

        <div class="dp-foot">
          <div class="dp-record" id="dpRecord" aria-live="polite"></div>
          <div class="toolbar-group">
            <button type="button" class="btn small primary" id="dpShare">{ui('link', 14)} 오늘의 문제 친구에게 보내기</button>
            <a class="btn small" href="guides.html">{ui('book', 14)} 공략 바로가기</a>
          </div>
        </div>
      </div>
    </section>

    <div class="md-modal" id="dpDoneModal" hidden role="dialog" aria-modal="true" aria-labelledby="dpDoneTitle">
      <div class="md-modal-card dp-done-card">
        <button type="button" class="md-modal-close" id="dpDoneClose" aria-label="닫기">✕</button>
        <span class="dp-done-badge" id="dpDoneBadge">스도쿠 · 결정적 한 칸</span>
        <h3 id="dpDoneTitle">오늘의 3분 한 수 완료!</h3>
        <p class="dp-done-sum" id="dpDoneSummary"></p>
        <p class="dp-done-meta" id="dpDoneMeta"></p>
        <div class="dp-done-actions">
          <button type="button" class="btn small primary" id="dpDoneShare">{ui('link', 14)} 결과 공유</button>
          <button type="button" class="btn small" id="dpDoneCopy">{ui('check', 14)} 결과 복사</button>
          <button type="button" class="btn small ghost" id="dpDoneOther">다른 문제 풀기</button>
        </div>
      </div>
    </div>

    <div class="wrap">
      <div class="article-section">
        <section class="guide-faq" aria-label="오늘의 3분 한 수 안내">
          <details class="guide-faq-box" id="guideFaq">
            <summary><span class="gf-ico" aria-hidden="true">{ui('book', 16)}</span><span class="gf-title">오늘의 3분 한 수 · 규칙과 공략</span><span class="gf-hint">펼쳐 보기</span></summary>
            <div class="gf-body">
              <div class="tool-panel" id="panel-guide">
                <p class="lead-para"><b>오늘의 3분 한 수</b>는 매일 날짜마다 새 문제가 만들어지는 짧은 퍼즐이에요. 같은 날에는 누가 풀어도 같은 문제가 나오고, 완료 기록은 이 기기의 브라우저에만 저장돼요.</p>
                <section><h2><span class="h-ico" aria-hidden="true">{ui('sudoku', 18)}</span>스도쿠 · 결정적 한 칸 찾기</h2>
                  <ul class="tip-list">
                    <li><b>단독 후보</b> — 그 칸이 속한 행·열·3×3 박스에 이미 8가지 숫자가 있어 들어갈 숫자가 하나뿐인 칸입니다.</li>
                    <li><b>숨은 단독 후보</b> — 한 행·열·3×3 박스에서 특정 숫자가 들어갈 수 있는 칸이 하나뿐인 경우입니다.</li>
                    <li>오늘 보드에서 <b>바로 확정할 수 있는 칸은 단 하나</b>입니다. 그 칸을 누르면 어떤 논리로 확정되는지 알려 드려요.</li>
                  </ul>
                </section>
                <section><h2><span class="h-ico" aria-hidden="true">{ui('stoneBlack', 18)}</span>오목 · 결정적 한 수 찾기</h2>
                  <ul class="tip-list">
                    <li><b>4 막기</b> — 상대가 다음 수에 5목을 만들 수 있는 4목, 막을 수 있는 자리는 하나뿐입니다.</li>
                    <li><b>열린 3 막기</b> — 상대가 열린 4목을 만들 수 있는 자리를 막으면서, 동시에 내 3줄을 잇는 자리가 정답입니다.</li>
                    <li><b>4 만들기</b> — 한 수로 열린 4목(또는 이중 4)을 만들어 다음 수에 반드시 이기는 자리입니다.</li>
                    <li><b>5목 완성</b> — 바로 5목을 완성하는 유일한 자리입니다.</li>
                  </ul>
                </section>
                <section><h2><span class="h-ico" aria-hidden="true">{ui('link', 18)}</span>공유와 링크</h2>
                  <p>‘🔗 오늘의 문제 친구에게 보내기’를 누르면 오늘 날짜와 문제가 그대로 담긴 링크(<code>daily-puzzle.html?date=YYYY-MM-DD&gen=1</code>)가 복사돼요. 친구도 같은 문제를 풀 수 있어요. 지난 날짜 문제는 링크의 날짜를 바꿔서 열 수 있어요.</p>
                </section>
              </div>
            </div>
          </details>
        </section>
      </div>
    </div>
  </main>"""
    desc = f"{BRAND} 오늘의 3분 한 수 — {SLOGAN} 매일 바뀌는 스도쿠 ‘결정적 한 칸 찾기’와 오목 ‘결정적 한 수 찾기’를 1~3분 만에 푸는 짧은 퍼즐. 정답을 맞히면 발견한 논리와 이유를 알려 드리고, 같은 문제 링크를 친구에게 보낼 수 있습니다."
    return page_html("daily", "오늘의 3분 한 수 (스도쿠 · 오목 결정적 한 수)", desc, main)


def build_guides():
    def demo(id_, num, q, body, ctrl):
        return f"""<section class="guide-demo" id="demo-{id_}" data-demo="{id_}" aria-label="{q}">
          <div class="gd-text">
            <h2><span class="gd-num">{num}</span>{q}</h2>
            {body}
          </div>
          <div class="gd-stage">
            <div class="gd-board" id="gdBoard-{id_}">{ctrl}</div>
            <p class="gd-live" id="gdLive-{id_}" aria-live="polite"></p>
          </div>
        </section>"""

    freecell_ctrl = """<div class="gd-fc">
              <div class="gd-fc-top">
                <div class="gd-free" id="gdFree" aria-label="프리셀 4칸">
                  <button type="button" class="gd-slot" data-fc-free="0" aria-label="프리셀 1"></button>
                  <button type="button" class="gd-slot" data-fc-free="1" aria-label="프리셀 2"></button>
                  <button type="button" class="gd-slot" data-fc-free="2" aria-label="프리셀 3"></button>
                  <button type="button" class="gd-slot" data-fc-free="3" aria-label="프리셀 4"></button>
                </div>
                <label class="gd-check"><input type="checkbox" id="gdFcEmptyCol"> 빈 열 1개도 있음</label>
              </div>
              <div class="gd-fc-tableau">
                <div class="gd-col gd-fc-src" id="gdFcStack" role="button" tabindex="0" aria-label="♠8 ♥7 ♣6 3장 묶음 옮겨 보기">
                  <span class="gd-c red">♥7</span><span class="gd-c blk">♣6</span><span class="gd-c blk">♠8</span>
                </div>
                <div class="gd-col gd-fc-dst" id="gdFcDst" aria-label="목적지 열"><span class="gd-slot-note" id="gdFcDstNote">비어 있음</span></div>
              </div>
              <p class="gd-formula" id="gdFcFormula"></p>
            </div>"""

    sudoku_ctrl = f"""<div class="gd-sd">
              <div class="gd-sd-grid" id="gdSudokuGrid" role="grid" aria-label="스도쿠 메모 데모 보드"></div>
              <div class="gd-sd-tools">
                <button type="button" class="toggle-btn gold" id="gdSudokuMemo" aria-pressed="true">{ui('pencil', 14)} 메모(연필) 모드</button>
                <div class="gd-sd-pad" id="gdSudokuPad"></div>
                <button type="button" class="btn small ghost" id="gdSudokuReset">다시 세우기</button>
              </div>
            </div>"""

    shisensho_ctrl = """<div class="gd-ss">
              <svg class="gd-ss-svg" id="gdSsSvg" viewBox="0 0 8 6" aria-hidden="true"></svg>
              <div class="gd-ss-grid" id="gdShisenshoGrid"></div>
              <div class="gd-ss-tools">
                <button type="button" class="toggle-btn" id="gdSsMargin" aria-pressed="true">여백 연결 허용</button>
                <button type="button" class="btn small primary" id="gdSsTry">두 패 연결해 보기</button>
              </div>
            </div>"""

    gomoku_ctrl = """<div class="gd-go">
              <div class="gd-sd-grid gd-go-grid" id="gdGomokuGrid" role="group" aria-label="오목 3-3 금수 데모 보드"></div>
              <div class="gd-go-tools">
                <button type="button" class="toggle-btn" id="gdGoRenju" aria-pressed="true">금수(렌주룰) 켜기</button>
                <button type="button" class="btn small ghost" id="gdGoReset">다시 세우기</button>
              </div>
            </div>"""

    demos = "\n".join([
        demo("freecell", 1, "프리셀에서 여러 장이 한 번에 안 옮겨지는 이유",
             "<p>프리셀은 한 번에 옮길 수 있는 카드 장수가 정해져 있어요. 빈 프리셀과 빈 열을 얼마나 비워 두었는지에 따라 달라져요.</p>"
             "<p>한 번에 옮길 수 있는 장수는 <b>(빈 프리셀 수 + 1) × 2^(빈 열 수)</b>예요. <b>목적지가 빈 열이면 그 열은 계산에서 빠져요</b>. 아래에서 프리셀을 눌러 비우거나, <b>♠8 ♥7 ♣6</b> 묶음을 눌러 옮겨 보세요.</p>",
             freecell_ctrl),
        demo("sudoku", 2, "스도쿠 메모(연필)를 쓰는 방법",
             "<p>후보가 2개 이상으로 보이는 칸에는 바로 숫자를 쓰지 말고 <b>메모(연필) 모드</b>로 후보 숫자를 작게 적어 두세요.</p>"
             "<p>메모 모드에서 숫자를 누르면 켜지고 다시 누르면 지워집니다. 정답 숫자를 넣으면 그 칸 메모가 지워지고, <b>같은 행·열·3×3 박스의 메모에서도 그 숫자가 자동으로 지워져요</b>. 아래 보드에서 직접 눌러 보세요.</p>",
             sudoku_ctrl),
        demo("shisensho", 3, "사천성에서 바깥쪽으로 연결되는 조건",
             "<p>사천성은 <b>보드 테두리 바깥의 1칸 여백</b>도 길로 쓸 수 있어요. 보드 안에서 막힌 두 패도 바깥 여백으로 돌아가면 <b>두 번 이하로 꺾어</b> 이을 수 있어요.</p>"
             "<p>아래에서 <b>여백 연결</b>을 켜고 끄며 두 패가 어떻게 이어지는지 비교해 보세요. 경로 중간에 다른 패가 있으면 그 길은 못 씁니다.</p>",
             shisensho_ctrl),
        demo("gomoku", 4, "오목 3-3 금수와 일반(자유) 오목의 차이",
             "<p>렌주룰에서는 흑에게만 <b>3-3(이중 삼)·4-4(이중 사)·장목</b> 금수가 있어요. 한 수로 <b>열린 3을 두 개</b> 만들면 흑은 그 자리에 둘 수 없어요.</p>"
             "<p>자유 오목(금수 없음)에서는 같은 자리에 둘 수 있어요. 아래에서 <b>금수(렌주룰)</b>을 켜고 끄며 가운데 교차점을 눌러 보세요.</p>",
             gomoku_ctrl),
    ])

    main = f"""<main id="main">
    <section class="game-head">
      <div class="wrap">
        <nav class="breadcrumb" aria-label="위치 경로"><a href="index.html">홈</a><span class="sep">›</span><span class="cur">인터랙티브 공략</span></nav>
        <div class="game-title-row">
          <span class="game-title-ico gold">{ICONS['note']}</span>
          <div>
            <h1>인터랙티브 공략</h1>
            <p class="game-lead">자주 막히는 네 가지를 작은 데모 보드를 직접 눌러 보며 익혀 보세요.</p>
          </div>
        </div>
      </div>
    </section>
    <div class="wrap">
      <div class="article-section">
        <div class="guides-list">
          {demos}
        </div>
        <section class="guides-all" aria-label="12종 게임 공략 한눈에 보기">
          <h2 class="guides-all-title">12종 게임 공략 한눈에 보기</h2>
          <ul class="guides-all-list">
            <li><a href="freecell.html"><b>프리셀</b></a> — 빈 프리셀과 빈 열을 아끼고 A·2부터 홈으로</li>
            <li><a href="klondike.html"><b>클론다이크</b></a> — 뒤집힌 카드를 드러내는 수를 먼저, K는 빈 열에</li>
            <li><a href="spider.html"><b>스파이더</b></a> — 같은 무늬 내림차순 묶음을 만들어 한 세트씩 K→A로</li>
            <li><a href="pyramid.html"><b>피라미드 솔리테어</b></a> — 합이 13이 되는 두 장, K는 한 장으로 바로 제거</li>
            <li><a href="sudoku.html"><b>스도쿠</b></a> — 단독 후보와 숨은 단독 후보부터, 후보는 메모로</li>
            <li><a href="minesweeper.html"><b>지뢰찾기</b></a> — 숫자 주변의 지뢰 수를 세어 안전한 칸과 지뢰를 확정</li>
            <li><a href="mahjong.html"><b>마작 솔리테어</b></a> — 열린 패 두 장을 맞추고 막히면 섞기</li>
            <li><a href="shisensho.html"><b>사천성</b></a> — 두 번 이하로 꺾이는 선, 바깥 여백도 길로 사용</li>
            <li><a href="gomoku.html"><b>오목</b></a> — 상대 4목을 막고 내 열린 3을 만들기, 렌주룰 금수 주의</li>
            <li><a href="kakuro.html"><b>크로스 섬</b></a> — 합계가 작거나 큰 구간부터 조합을 좁히고, 가로·세로가 만나는 칸에서 확정하기</li>
            <li><a href="nonogram.html"><b>노노그램</b></a> — 다 채울 수 있는 줄과 겹치는 줄부터, X도 단서로</li>
            <li><a href="memory.html"><b>기억력 짝 맞추기</b></a> — 짝이 아닌 카드 두 장의 위치를 먼저 기억하고, 열린 짝부터 맞히기</li>
          </ul>
        </section>
        <p class="note-text guides-note">규칙 전체를 보려면 <a href="index.html#games">게임 선택</a>에서 게임 이름을 고르고, 게임 화면 아래의 ‘📖 규칙 · 공략 · FAQ’를 펼쳐 보세요.</p>
      </div>
    </div>
  </main>"""
    desc = f"{BRAND} 인터랙티브 공략 — 프리셀에서 여러 장이 안 옮겨지는 이유(슈퍼무브), 스도쿠 메모(연필) 쓰는 법, 사천성 바깥 여백 연결 조건, 오목 3-3 금수와 자유 오목의 차이를 직접 눌러 보는 데모 보드로 설명하고, 12종 게임 공략을 한눈에 정리했습니다."
    return page_html("guides", "인터랙티브 공략 — 직접 눌러 익히는 4가지", desc, main)


def build_all():
    outputs = {
        "index.html": build_home(),
        "about.html": build_about(),
        "privacy.html": build_privacy(),
        "contact.html": build_contact(),
        "daily-puzzle.html": build_daily_puzzle(),
        "guides.html": build_guides(),
    }
    for g in GAMES:
        outputs[g["file"]] = build_game_page(g["id"])
    for name, content in outputs.items():
        content = plain_ui(content)  # 본문에 남은 UI 이모지 정리(무늬·화살표 유지)
        (ROOT / name).write_text(content, encoding="utf-8")
        print("wrote", name, len(content), "bytes")


if __name__ == "__main__":
    build_all()
