#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""MindDeck — 정적 HTML 페이지 생성 스크립트 (공통 레이아웃 + 게임별 본문)

실행: python3 projects/classic-games/tools/build_pages.py
출력: projects/classic-games/*.html
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BRAND = "MindDeck"
SITE = "https://feelandbe-creator.github.io/classic-games/"
VERSION = "20261224h"
MAIL = "j2doc@naver.com"
OG_IMAGE = SITE + "assets/og-cover.png"
DESC_SITE = "프리셀·클론다이크·스파이더 카드 게임, 스도쿠, 지뢰찾기, 마작 솔리테어, 사천성, 오목, 블록 퍼즐 9종을 설치 없이 브라우저에서 무료로 즐기는 고전 카드·두뇌 게임 사이트입니다."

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
    "blockpuzzle": svg('<rect x="3" y="3" width="8" height="8" rx="1.8"/><rect x="13" y="3" width="8" height="8" rx="1.8"/><rect x="3" y="13" width="8" height="8" rx="1.8"/><rect x="13" y="13" width="8" height="8" rx="1.8" fill="currentColor" stroke="none"/>', 28),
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
    "blockpuzzle": '<rect x="3" y="3" width="8" height="8" rx="1.8"/><rect x="13" y="3" width="8" height="8" rx="1.8"/><rect x="3" y="13" width="8" height="8" rx="1.8"/><rect x="13" y="13" width="8" height="8" rx="1.8" fill="currentColor" stroke="none"/>',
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
    "minesweeper": [("beginner", "초급"), ("intermediate", "중급"), ("expert", "고급")],
    "mahjong": [("turtle", "거북이"), ("fortress", "성"), ("pyramid", "피라미드")],
    "shisensho": [("standard", "기본"), ("daily", "오늘의 도전")],
    "gomoku": [("easy", "AI 초급"), ("medium", "AI 중급"), ("expert", "AI 고급")],
    "block-puzzle": [("classic", "일반 10×10"), ("wide", "넓은 판 12×12"), ("challenge", "도전"), ("daily", "오늘의 도전")],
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
    {
        "id": "block-puzzle", "file": "block-puzzle.html", "group": "brain",
        "title": "블록 퍼즐 (Block Puzzle)", "short": "블록 퍼즐", "ico": "blockpuzzle", "icoClass": "violet",
        "sub": "두뇌 퍼즐 · 블록 맞추기",
        "lead": "10×10 격자 판 아래 주어지는 블록 조각 3개를 빈 칸에 채워 가로·세로 한 줄을 완성해 지우는 차분한 블록 퍼즐입니다. 떨어지는 블록도, 시간 압박도 없이 생각하며 놓습니다. 일반 10×10·넓은 판 12×12·도전 모드와 매일 같은 조각 순서로 겨루는 오늘의 도전을 제공합니다.",
        "desc": "블록 퍼즐(Block Puzzle)을 무료로 즐기세요. 10×10 격자(넓은 판 12×12), 3개 조각 세트, 가로·세로 한 줄 지우기와 동시 클리어 콤보 보너스, 드래그 앤 드롭과 눌러서 놓기, 반투명 미리보기와 줄 완성 예정 하이라이트, 되돌리기, 이유를 알려 주는 3단계 힌트, 오늘의 도전, 자동 저장을 지원합니다.",
        "chips": [("green", "🔒 설치·회원가입 없음"), ("violet", "10×10 · 12×12"), ("gold", "동시 클리어 콤보"), ("", "드래그 · 눌러서 놓기"), ("plain", "3단계 힌트 · 오늘의 도전")],
        "cardDesc": "10×10 격자에 주어진 블록 조각 3개를 채워 가로·세로 한 줄을 지웁니다. 넓은 판 12×12와 오늘의 도전이 있습니다.",
        "tags": ["블록", "10×10", "줄 지우기"],
        "cardIcoClass": "violet",
    },
]
GAME_BY_ID = {g["id"]: g for g in GAMES}
NAV_GROUPS = [
    ("card", "green", "카드 게임", ["freecell", "klondike", "spider"]),
    ("brain", "teal", "두뇌 퍼즐", ["sudoku", "minesweeper", "mahjong", "shisensho", "gomoku", "block-puzzle"]),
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
            "var bf=false,tt='green';try{var b=localStorage.getItem('md:bigfont');bf=(b==='true'||b==='1');tt=localStorage.getItem('md:table-theme')||'green';}catch(e2){}"
            "if(['green','navy','wood','white'].indexOf(tt)===-1){tt='green';}"
            "document.documentElement.dataset.bigfont=bf?'on':'off';document.documentElement.dataset.tableTheme=tt;"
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
  <meta property="og:image:alt" content="{BRAND} — 잠깐 쉬어가는 한 판, 막히면 이유까지 알려드립니다">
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
    "shisensho": "shisensho.html", "gomoku": "gomoku.html", "block-puzzle": "block-puzzle.html",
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
        <span class="logo-mark">{ICONS['logo']}</span>
        <span class="logo-text"><strong>{BRAND}</strong><small>Classic card &amp; brain games</small></span>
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
      <a class="sidebar-brand" href="index.html" aria-label="{BRAND} 홈"><span class="logo-mark">{ICONS['logo']}</span><strong>{BRAND}</strong></a>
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
    lead = f"<b>{g['title']}</b>의 규칙과 이기는 데 도움이 되는 공략, 조작 방법을 정리했습니다. 궁금할 때 펼쳐 보세요."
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
                 '<b>테이블 테마 4종</b>(클래식 그린·미드나잇 네이비·원목 우드·미니멀 화이트), '
                 '<b>집중 사운드</b>(100% Web Audio로 합성한 🌧️ 빗소리 · 🔥 화이트노이즈)를 켜고 끌 수 있습니다. 설정은 이 브라우저에 저장됩니다.</li>'
                 '<li><b>💡 단계별 힌트</b> — 힌트를 누르면 <b>① 어디를 볼지 → ② 왜 그런지(규칙·논리 이유) → ③ 정답 실행·강조</b> 순서로 말풍선의 <b>다음 단계</b> 버튼과 함께 안내합니다. 말풍선의 ✕로 언제든 닫을 수 있습니다.</li>'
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
  <li><b>오늘의 도전</b> — 매일 자정에 바뀌는 오늘의 번호로 시작합니다. 완료하면 홈의 데일리 챌린지에 표시됩니다.</li>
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
    ("게임 기록은 어디에 저장되나요?", "승수·연승·최고 기록·최근 기록은 서버가 아니라 지금 사용 중인 브라우저의 로컬 저장소(localStorage)에만 저장됩니다. 브라우저의 사이트 데이터를 지우면 기록도 함께 사라집니다. 다만 홈의 ‘💾 기록 백업·복원’에서 받은 기록 백업 코드를 저장해 두셨다면 언제든 복원할 수 있습니다."),
    ("모든 판이 정말 풀 수 있나요?", "네. 프리셀은 시작 배치에 해답이 있는지 자체 해법 검증기로 확인한 판만 출제합니다. 입력한 번호의 검증이 통과되지 않으면 미리 해법 검증을 마친 시드 풀에서 검증된 판을 대신 불러오므로, 어떤 번호를 넣어도 시작 배치에 해답이 있는 검증된 판만 열립니다. 같은 번호는 항상 같은 검증된 배치가 나옵니다."),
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
    ("기록은 어디에 저장되나요?", "승수·연승·최고 기록은 서버가 아니라 지금 쓰는 브라우저의 로컬 저장소에만 저장됩니다. 브라우저 데이터를 지우면 기록이 사라지며, 다른 기기와 자동으로 동기화되지 않습니다. 다만 홈의 ‘💾 기록 백업·복원’에서 받은 기록 백업 코드를 저장해 두셨다면 언제든 복원할 수 있습니다."),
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
    ("게임 기록은 어디에 저장되나요?", "승수·연승·최고 기록은 브라우저의 로컬 저장소에만 저장되며 서버로 전송되지 않습니다. 브라우저 데이터를 지우면 기록도 사라집니다. 다만 홈의 ‘💾 기록 백업·복원’에서 받은 기록 백업 코드를 저장해 두셨다면 언제든 복원할 수 있습니다."),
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
    ("스도쿠 기록도 저장되나요?", "네. 승리 횟수와 난이도별 최고 기록이 브라우저 로컬 저장소에 저장됩니다. 진행 중인 퍼즐은 숫자 입력·메모·지우기·경과 시간·실수 횟수·난이도/오늘의 퍼즐 여부를 입력할 때마다 자동 저장하므로, 페이지를 새로 고치거나 다시 접속해도 이어서 풀 수 있습니다. 완성하면 진행 저장이 정리됩니다. 다만 홈의 ‘💾 기록 백업·복원’에서 받은 기록 백업 코드를 저장해 두셨다면 언제든 복원할 수 있습니다."),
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
  <li><b>💡 확정 추론 힌트</b> — 단순히 아무 칸이나 찍지 않고, 제약 풀이(주변 숫자·남은 지뢰 수 조합)로 안전 또는 지뢰가 확정된 칸을 찾아 이유를 말해 줍니다. 남은 지뢰 수까지 함께 따지므로 ‘부분집합 추론’과 ‘가능한 배치 열기’ 결과도 알려 줍니다.</li>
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
    ("기록은 어디에 저장되나요?", "승리 횟수와 난이도별 최고 기록이 브라우저의 로컬 저장소에 저장됩니다. 서버로 전송되지 않으며 브라우저 데이터를 지우면 사라집니다. 다만 홈의 ‘💾 기록 백업·복원’에서 받은 기록 백업 코드를 저장해 두셨다면 언제든 복원할 수 있습니다."),
    ("힌트 버튼은 어떤 칸을 알려 주나요?", "‘💡 힌트’를 누르면 ① 어디를 볼지(칸 강조) → ② 왜 그런지(열린 숫자의 주변 깃발 수와 남은 빈 칸이 일치해 안전이 확정되는 식의 제약 풀이 이유 — 부분집합 추론·가능한 배치 열기 포함) → ③ 정답(안전이면 열기, 지뢰면 깃발) 순서로 말풍선의 ‘다음 단계’ 버튼과 함께 단계별로 안내합니다. 첫 클릭 전에는 ‘첫 클릭은 항상 안전해요’를 안내합니다."),
    ("추측 없는 판(No-Guess)이 정말 추측 없이 풀리나요?", "네. 추측 없는 판을 켜면 첫 클릭 안전 구역(첫 클릭 칸과 주변 8칸)을 피해 지뢰를 배치하고, 숫자만으로 끝까지 풀 수 있는지 제약 풀이 solver로 검증한 판만 냅니다. 빠른 탐색에서 좋은 배치를 찾지 못하면 미리 만들어 검증해 둔 무추측 배치 풀(대칭 변환으로 클릭한 칸에 맞춤)에서 가져오므로, 일반 무작위 판으로 넘어가는 일 없이 100% 추측 없는 판만 시작합니다."),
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
  <li><b>열린 패 강조</b> — ‘⋯’(더 보기) 안의 ‘✨ 열린 패 강조’를 켜면 지금 고를 수 있는 패만 밝게, 막힌 패는 살짝 어둡게 표시합니다. 끄면 모든 패가 같은 밝기로 보입니다.</li>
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
    ("막혔을 때는 어떻게 하나요?", "‘💡 힌트’로 지금 맞출 수 있는 쌍을 확인하거나, ‘↶ 되돌리기’로 이전 상태로 돌아가세요. 그때도 선택지가 없다면 ‘🔀 섞기’를 누르세요. 섞기는 남은 패만 다시 배치하며, 바뀐 배치도 항상 풀 수 있도록 재구성됩니다. 섞기 자체도 되돌리기로 취소할 수 있습니다. 막힌 상태에서는 ‘🔍 한 판 되짚기’ 버튼이 나타나 수순을 한 수씩 되짚으며 어느 수에서 짝이 고립됐는지 보여 줍니다."),
    ("레이아웃은 무엇이 다른가요?", "‘거북이’는 가장 널리 쓰이는 144패 클래식 판(87+36+16+4+1), ‘성’은 12×8 아래층(96패) 위에 8×6 성벽(48패)이 올라간 2층 판, ‘피라미드’는 9×8부터 3×2까지 계단을 쌓고 반 칸 어긋난 2×2 꼭대기를 올린 5층 판입니다. 세 레이아웃 모두 144패입니다."),
    ("기록은 어디에 저장되나요?", "승리 횟수·연승·최고 기록·최근 플레이·오늘의 도전 완료 여부는 서버가 아니라 지금 사용 중인 브라우저의 로컬 저장소(localStorage)에만 저장됩니다. 브라우저의 사이트 데이터를 지우면 기록도 함께 사라집니다. 다만 홈의 ‘💾 기록 백업·복원’에서 받은 기록 백업 코드를 저장해 두셨다면 언제든 복원할 수 있습니다."),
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
    ("모든 판이 정말 풀 수 있나요?", "네. 빈 판에서 패를 채우는 대신, 판에서 제거 가능한 두 칸을 차례로 비워 나가는 역산 방식으로 72쌍의 제거 순서를 먼저 정하고 그 순서대로 패 종류를 배정합니다. 그래서 모든 판에 해법이 존재합니다. 게임 번호가 같으면 같은 판 모양에서 항상 같은 배치가 나옵니다."),
    ("힌트는 무엇을 알려 주나요?", "지금 이을 수 있는 쌍 중에서 꺾임 횟수가 적고, 그 쌍을 지웠을 때 이을 수 있는 쌍이 가장 많이 늘어나는 수를 골라 두 패를 반짝이고 점선 경로로 보여 주며, ‘1번 꺾임으로 바로 지워 막힌 길을 여는 쌍이에요’ 같은 이유를 말풍선으로 알려 줍니다."),
    ("막혔을 때는 어떻게 하나요?", "‘💡 힌트’로 지금 이을 수 있는 쌍을 확인하거나 ‘↶ 되돌리기’로 이전 상태로 돌아가세요. 그래도 선택지가 없다면 ‘🔀 섞기’를 누르세요. 섞기는 남은 패만 다시 배치하며, 바뀐 배치도 항상 풀 수 있도록 재구성됩니다. 섞기 자체도 되돌리기로 취소할 수 있습니다. 막힌 상태에서는 ‘🔍 한 판 되짚기’ 버튼이 나타나 수순을 한 수씩 되짚으며 어느 수에서 남은 짝이 고립됐는지 보여 줍니다."),
    ("모바일에서 판 모양은 어떻게 되나요?", "컴퓨터에서는 가로 18×8 격자, 모바일(720px 이하)에서는 세로 9×16 격자로 자동 전환됩니다. 두 판 모두 144장이며, 화면 폭에 맞춰 타일 크기가 자동으로 조절되어 가로 스크롤이 생기지 않습니다."),
    ("기록은 어디에 저장되나요?", "승리 횟수·연승·최고 기록·최근 플레이·오늘의 도전 완료 여부는 서버가 아니라 지금 사용 중인 브라우저의 로컬 저장소(localStorage)에만 저장됩니다. 브라우저의 사이트 데이터를 지우면 기록도 함께 사라집니다. 다만 홈의 ‘💾 기록 백업·복원’에서 받은 기록 백업 코드를 저장해 두셨다면 언제든 복원할 수 있습니다."),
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
    ("한 판 되짚기(복기)는 무엇인가요?", "대국이 끝나면 결과 모달이나 ‘🔄 한 게임 더’ 배너의 ‘🔍 한 판 되짚기’로 수순을 한 수씩(또는 슬라이더로) 되짚어 볼 수 있습니다. 기록된 수순을 기존 평가 엔진으로 다시 계산해 가장 크게 형세가 기운 ‘패착’ 수와 그때 더 좋았던 ‘대안 자리’를 보드 위에 표시하고, 왜 그 자리가 좋았는지 한 줄로 설명합니다."),
    ("기록은 어디에 저장되나요?", "AI 대전의 승리·패배 횟수, 최고 기록, 최근 플레이, 오늘의 대결 완료 여부는 서버가 아니라 지금 사용 중인 브라우저의 로컬 저장소(localStorage)에만 저장됩니다. 다만 홈의 ‘💾 기록 백업·복원’에서 받은 기록 백업 코드를 저장해 두셨다면 언제든 복원할 수 있습니다."),
]

GUIDE["block-puzzle"] = [
    ("🧭", "블록 퍼즐 규칙", """
<p><b>블록 퍼즐</b>은 10×10 격자 판(넓은 판은 12×12) 아래에 주어지는 <b>블록 조각 3개</b>를 빈 칸에 맞춰 채우는 차분한 퍼즐입니다. 떨어지는 블록도, 시간 압박도, 조각 회전도 없습니다 — 주어진 모양 그대로 생각하며 놓는 것이 전부입니다.</p>
<p>조각을 놓아 <b>가로 한 줄(10칸)</b> 또는 <b>세로 한 줄(10칸)</b>이 꽉 차면 그 줄이 지워지고 점수를 얻습니다. 가로·세로가 동시에 차면 그만큼 여러 줄이 한 번에 지워집니다. 3개 조각을 모두 놓으면 새 3개 세트가 나오고, <b>남은 조각 중 어떤 것도 판의 빈 칸에 놓을 수 없게 되면</b> 한 판이 끝납니다.</p>"""),
    ("🎯", "점수와 콤보 보너스", """
<ul class="tip-list">
<li><b>조각 놓기</b> — 조각이 차지한 칸 수만큼 점수를 얻습니다(한 칸 조각 1점, 3×3 정사각형 9점).</li>
<li><b>줄 지우기</b> — 1줄 100점 · <b>2줄 동시 300점</b> · 3줄 600점 · 4줄 1,000점. 2줄 이상을 한 번에 지우면 <b>동시 클리어 콤보 보너스</b>가 붙습니다.</li>
<li><b>연속 콤보</b> — 줄을 지운 다음 수에서도 또 줄을 지우면 연속 콤보 보너스(+50점씩)가 쌓이고, 줄을 지우지 못한 수를 두면 초기화됩니다.</li>
<li>한 판이 끝나면 점수·지운 줄·놓은 조각을 결과 창에 보여 주고, 모드별 <b>최고 점수</b>를 이 기기에 저장합니다.</li>
</ul>"""),
    ("🖱️", "조작 방법", """
<ul class="tip-list">
<li><b>드래그 앤 드롭</b> — 아래 조각을 손가락이나 마우스로 끌어 보드에 놓습니다. 끄는 동안 조각이 손끝 위로 살짝 떠서 가리지 않고, 놓일 자리에는 반투명 <b>미리보기(고스트)</b>가 나타납니다.</li>
<li><b>눌러서 놓기</b> — 조각을 한 번 눌러 선택한 뒤 보드의 빈 칸을 누르면 그 칸을 왼쪽 위 기준으로 놓습니다. 마우스를 보드 위에서 움직이면 놓일 자리를 미리 보여 줍니다.</li>
<li><b>줄 완성 예정 하이라이트</b> — 놓았을 때 꽉 차서 지워질 가로줄·세로줄은 노란빛으로 강조됩니다.</li>
<li><b>되돌리기</b> — 직전 수를 점수·줄·조각 세트까지 그대로 되돌립니다. <kbd>Ctrl</kbd>+<kbd>Z</kbd> 로도 되돌릴 수 있고, <kbd>1</kbd>~<kbd>3</kbd> 키로 조각을 고를 수 있습니다.</li>
</ul>"""),
    ("💡", "단계별 힌트 · 모드 · 오늘의 도전", """
<ul class="tip-list">
<li><b>3단계 힌트</b> — ① 어떤 조각을 볼지 → ② 왜 그 자리가 좋은지(완성되는 줄과 점수, 가장 유리한 이유) → ③ 놓을 위치를 노란 테두리로 강조, 순서로 알려 줍니다.</li>
<li><b>모드</b> — <b>일반 10×10</b>, <b>넓은 판 12×12</b>, <b>도전</b>(큰 블록 조각이 더 자주 나옴)이 있습니다. 모드별 전적과 최고 점수는 따로 쌓입니다.</li>
<li><b>오늘의 도전</b> — 날짜로 정해지는 시드로 <b>매일 같은 조각 순서</b>가 나옵니다. ‘지난 도전’ 달력에서 지난 날짜의 조각 순서로 다시 도전할 수 있습니다.</li>
</ul>"""),
    ("📌", "자동 저장 · 장면 저장 · 공유", """
<ul class="tip-list">
<li><b>자동 저장</b> — 놓을 때마다 판·조각·점수·줄이 이 브라우저에 저장되어, 새로고침하거나 다시 열어도 이어집니다. 홈의 ‘하던 게임 이어하기’로도 들어올 수 있습니다.</li>
<li><b>이 장면 저장</b> — 지금 판을 저장해 홈의 ‘막힌 장면 다시 풀기’에서 다시 도전합니다.</li>
<li><b>이 판 공유하기</b> — 시드·모드·생성 버전(<code>gen=1</code>)을 링크에 고정해 같은 조각 순서로 친구와 겨룰 수 있습니다.</li>
</ul>"""),
]

FAQ["block-puzzle"] = [
    ("떨어지는 블록 게임과 무엇이 다른가요?", "이 게임은 블록을 위에서 떨어뜨려 쌓는 게임이 아닙니다. 회전·낙하 속도·시간 압박 없이, 판 아래에 주어진 3개 조각을 10×10 격자의 빈 칸에 맞춰 놓고 가로·세로 한 줄을 채우면 지워지는 차분한 배치 퍼즐입니다. 이름·조각·색상 체계·그래픽·소리까지 모두 이 사이트에서 직접 만들었습니다."),
    ("조각을 회전하거나 옮길 수 있나요?", "조각은 주어진 모양 그대로 놓입니다(회전 없음). 한 번 놓은 조각은 ‘되돌리기’로 직전 수까지만 되돌릴 수 있습니다."),
    ("점수는 어떻게 계산되나요?", "조각이 차지한 칸 수만큼 점수를 얻고, 줄을 지우면 1줄 100점·2줄 300점·3줄 600점·4줄 1,000점에 연속 콤보 보너스(수마다 +50점씩)가 더해집니다. 2줄 이상을 동시에 지우는 ‘동시 클리어 콤보 보너스’가 포함된 점수입니다."),
    ("게임이 끝나는 조건은 무엇인가요?", "3개 조각을 모두 놓으면 새 3개 세트가 나오고, 남은 조각 중 어떤 것도 판의 빈 칸에 들어가지 않으면 한 판이 끝납니다. 결과 창에서 점수·지운 줄·놓은 조각·최고 점수를 보여 주고 ‘한 게임 더’로 바로 새 판을 시작합니다."),
    ("오늘의 도전은 어떻게 다른가요?", "날짜를 시드로 조각 순서를 정하기 때문에 같은 날에는 누구나 같은 순서로 도전합니다. ‘지난 도전’ 달력에서 지난 날짜를 골라 그날의 조각 순서로 다시 해 볼 수 있고, 링크로 공유하면 친구도 같은 판에 도전합니다."),
    ("자동 저장과 최고 기록은 어디에 저장되나요?", "진행 중인 판(판·조각·점수·줄)·모드별 최고 점수·오늘·누적 전적은 서버가 아니라 지금 사용 중인 브라우저의 로컬 저장소(localStorage)에만 저장됩니다. 다만 홈의 ‘기록 백업·복원’에서 받은 기록 백업 코드를 저장해 두셨다면 언제든 복원할 수 있습니다."),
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
        <div class="sp-row">
          <div class="sp-label">{ui('shield', 14)} 큰 글씨 모드 (시니어·눈 편한 모드)</div>
          <button type="button" class="toggle-btn sp-bigfont" id="opt-bigfont" aria-pressed="false">{ui('bigText', 14)} 큰 글씨 모드</button>
          <p class="sp-desc">카드 숫자·문양, 스도쿠·지뢰찾기 숫자, 마작패·사천성 패 문양, 오목 좌표를 더 크고 굵게 보여 줍니다.</p>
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
          <div class="sp-label">{ui('palette', 14)} 테이블 테마</div>
          <div class="theme-swatches" role="radiogroup" aria-label="테이블 테마">
            <button type="button" class="theme-swatch" data-table-theme="green" data-label="클래식 그린" role="radio" aria-checked="true"><span class="sw-dot green"></span>클래식 그린</button>
            <button type="button" class="theme-swatch" data-table-theme="navy" data-label="미드나잇 네이비" role="radio" aria-checked="false"><span class="sw-dot navy"></span>미드나잇 네이비</button>
            <button type="button" class="theme-swatch" data-table-theme="wood" data-label="원목 우드" role="radio" aria-checked="false"><span class="sw-dot wood"></span>원목 우드</button>
            <button type="button" class="theme-swatch" data-table-theme="white" data-label="미니멀 화이트" role="radio" aria-checked="false"><span class="sw-dot white"></span>미니멀 화이트</button>
          </div>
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
      <div class="status-line"><span class="hint-msg" id="status-msg"></span></div>"""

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
      <div class="status-line"><span class="hint-msg" id="status-msg"></span></div>"""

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
      <div class="status-line"><span class="hint-msg" id="status-msg"></span></div>"""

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
      <div class="status-line"><span class="hint-msg" id="status-msg"></span></div>"""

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
      <div class="status-line"><span class="hint-msg" id="status-msg"></span></div>"""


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
      <div class="review-cta" id="reviewCta" hidden>
        <span class="rc-text">{ui('faceSad', 16)} 더 이상 맞출 수 있는 쌍이 없어 막혔어요</span>
        <button type="button" class="btn small primary" id="btn-review">{ui('search', 14)} 한 판 되짚기</button>
      </div>
      <div class="status-line"><span class="hint-msg" id="status-msg"></span><span class="mj-live" id="stat-live"></span></div>"""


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
      <div class="review-cta" id="reviewCta" hidden>
        <span class="rc-text">{ui('faceSad', 16)} 더 이상 이을 수 있는 쌍이 없어 막혔어요</span>
        <button type="button" class="btn small primary" id="btn-review">{ui('search', 14)} 한 판 되짚기</button>
      </div>
      <div class="status-line"><span class="hint-msg" id="status-msg"></span><span class="ss-live" id="stat-live"></span></div>"""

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
      <div class="status-line"><span class="hint-msg" id="status-msg"></span></div>"""

PLAY["block-puzzle"] = f"""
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
          <div class="seg" role="group" aria-label="난이도·판 크기">
            <button type="button" class="seg-btn" id="btn-mode-classic" aria-pressed="true">일반 10×10</button>
            <button type="button" class="seg-btn" id="btn-mode-wide" aria-pressed="false">넓은 판 12×12</button>
            <button type="button" class="seg-btn" id="btn-mode-challenge" aria-pressed="false">도전</button>
          </div>
          <button type="button" class="btn small icon-btn sound-toggle" id="btn-sound" aria-pressed="true" aria-label="효과음 끄기" title="효과음 끄기">{ui('soundOn', 16)}</button>
        </div>
        <div class="toolbar-spacer"></div>
        <div class="toolbar-group tb-stats">
          <span class="stat-pill green tb-wide" id="stat-mode">일반 10×10</span>
          <span class="stat-pill tb-core">점수 <b id="stat-score">0</b></span>
          <span class="stat-pill tb-core">줄 <b id="stat-lines">0</b></span>
          <span class="stat-pill gold tb-wide" id="stat-best">최고 0점</span>
        </div>
      </div>
      {SETTINGS_POP}
      <div class="bp-layout" id="bpLayout">
        <div class="bp-board-card">
          <div class="bp-board" id="bpBoard" role="grid" aria-label="블록 퍼즐 10×10 판" data-n="10">
            <div class="bp-cells" id="bpCells"></div>
            <div class="bp-preview" id="bpPreview" aria-hidden="true"></div>
          </div>
          <div class="game-overlay" id="overlay" hidden></div>
        </div>
        <div class="bp-tray" id="bpTray" role="group" aria-label="블록 조각 3개"></div>
      </div>
      <div class="status-line"><span class="hint-msg" id="status-msg"></span></div>"""

# 일반 문자열 PLAY에도 공통 설정 UI · 더 보기 · 저장/공유 주입
#  (PLAY f-문자열은 정의 시점에 SETTINGS_BTN · MORE_BTN이 이미 치환되어 있으므로 실제 HTML로 치환한다)
for _k in list(PLAY.keys()):
    PLAY[_k] = (PLAY[_k].replace("{SETTINGS_BTN}", SETTINGS_BTN)
                .replace("{SETTINGS_POP}", SETTINGS_POP)
                .replace(MORE_BTN, MORE_BTN + "\n        " + SHARE_SCENE_GROUP)
                .replace("{MORE_BTN}", MORE_BTN + "\n        " + SHARE_SCENE_GROUP)
                .replace("{SHARE_SCENE_GROUP}", SHARE_SCENE_GROUP))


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
def mini_card(x, y, w, h, color):
    return (f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="1.6" fill="#fbfdff" stroke="#c8d3df" stroke-width="0.6"/>'
            f'<circle cx="{x + w / 2:.1f}" cy="{y + h / 2:.1f}" r="{min(w, h) * 0.17:.1f}" fill="{color}"/>')


def game_preview_svg(gid):
    """작은 실제 게임판 미리보기 (홈 카드용 · 160×92)"""
    W, H = 160, 92
    p = []
    if gid == "freecell":
        p.append(f'<rect x="0" y="0" width="{W}" height="{H}" rx="10" fill="#1a6b4d"/>')
        for i in range(4):
            p.append(f'<rect x="{8 + i * 15}" y="6" width="11" height="15" rx="2" fill="#14573f" stroke="#2f8a67" stroke-width="0.8"/>')
            p.append(f'<rect x="{91 + i * 15}" y="6" width="11" height="15" rx="2" fill="#f2f7fb" stroke="#c8d3df" stroke-width="0.8"/>')
        cols = [["r", "k", "r"], ["k", "r"], ["r", "k", "r", "k"], ["k", "r", "k"], ["r", "k", "r"], ["k", "r"], ["r", "k", "r", "k"], ["k", "r"]]
        for c, col in enumerate(cols):
            x = 8 + c * 18.5
            for k, color in enumerate(col):
                p.append(mini_card(x, 28 + k * 11, 13, 18, "#c8283c" if color == "r" else "#1f2937"))
    elif gid == "klondike":
        p.append(f'<rect x="0" y="0" width="{W}" height="{H}" rx="10" fill="#1a6b4d"/>')
        p.append('<rect x="8" y="6" width="12" height="17" rx="2" fill="#2d5b9e" stroke="#9fbbe6" stroke-width="0.8"/>')
        p.append('<rect x="24" y="6" width="12" height="17" rx="2" fill="#14573f" stroke="#2f8a67" stroke-width="0.8" stroke-dasharray="2 1.5"/>')
        for i in range(4):
            p.append(f'<rect x="{92 + i * 16}" y="6" width="12" height="17" rx="2" fill="#f2f7fb" stroke="#c8d3df" stroke-width="0.8"/>')
        for c in range(7):
            x = 10 + c * 20.4
            for k in range(c):
                p.append(f'<rect x="{x}" y="{29 + k * 6}" width="14" height="20" rx="1.8" fill="#2d5b9e" stroke="#9fbbe6" stroke-width="0.6"/>')
            p.append(mini_card(x, 29 + c * 6, 14, 20, "#c8283c" if c % 2 else "#1f2937"))
    elif gid == "spider":
        p.append(f'<rect x="0" y="0" width="{W}" height="{H}" rx="10" fill="#1a6b4d"/>')
        p.append('<rect x="7" y="5" width="10" height="14" rx="1.6" fill="#4b3f8a" stroke="#a99ee0" stroke-width="0.7"/>')
        p.append('<rect x="140" y="5" width="12" height="15" rx="1.6" fill="#14573f" stroke="#2f8a67" stroke-width="0.7"/>')
        lens = [5, 4, 5, 4, 5, 4, 5, 4, 5, 4]
        for c, n in enumerate(lens):
            x = 7 + c * 14.6
            for k in range(n):
                col = "#c8283c" if (k + c) % 2 else "#1f2937"
                p.append(mini_card(x, 24 + k * 12, 10.5, 15, col))
    elif gid == "sudoku":
        p.append(f'<rect x="0" y="0" width="{W}" height="{H}" rx="10" fill="#e7f5f1"/>')
        bx, by, s = 45, 4, 84
        p.append(f'<rect x="{bx}" y="{by}" width="{s}" height="{s}" rx="4" fill="#ffffff" stroke="#6aa79c" stroke-width="1"/>')
        for i in range(1, 9):
            lw = 1.3 if i % 3 == 0 else 0.45
            x = bx + s * i / 9
            y = by + s * i / 9
            p.append(f'<path d="M{x:.1f} {by}V{by + s}M{bx} {y:.1f}H{bx + s}" stroke="#4d7f76" stroke-width="{lw}" opacity="{0.9 if i % 3 == 0 else 0.45}"/>')
        nums = "53.7.6.4..2...8.7..46.9....1..924.85.7...8....3..1.6..9.....4.2....3.65.8.7.9..3"
        for i in range(81):
            ch = nums[i] if i < len(nums) else "."
            if ch != ".":
                r, c = divmod(i, 9)
                p.append(f'<text x="{bx + s * (c + 0.5) / 9:.1f}" y="{by + s * (r + 0.78) / 9:.1f}" font-size="6.6" font-weight="800" text-anchor="middle" fill="#12463d">{ch}</text>')
        p.append('<rect x="112" y="26" width="40" height="40" rx="8" fill="#ffffff" stroke="#a9d5cc" stroke-width="1"/>')
        for i, d in enumerate("123456789"):
            r, c = divmod(i, 3)
            p.append(f'<text x="{116 + 15 + c * 11}" y="{37 + r * 12}" font-size="8" font-weight="800" text-anchor="middle" fill="#12463d">{d}</text>')
    elif gid == "minesweeper":
        p.append(f'<rect x="0" y="0" width="{W}" height="{H}" rx="10" fill="#e9eef8"/>')
        gx, gy, cs = 43, 4, 9.3
        mined = {5, 14, 22, 37, 48, 66, 71, 28, 58, 19}
        rev = {0, 1, 2, 3, 4, 8, 10, 11, 12, 13, 16, 17, 18, 20, 21, 26, 27, 29, 30, 31, 32, 38, 39, 40, 41, 44, 45, 46, 47, 54, 62, 63, 64}
        num_at = {0: "", 1: "1", 2: "1", 4: "1", 8: "2", 10: "1", 11: "1", 12: "2", 16: "1", 17: "2", 26: "2", 29: "1", 30: "2", 32: "1", 38: "1", 41: "2", 46: "1", 54: "1", 63: "1"}
        for i in range(81):
            r, c = divmod(i, 9)
            x, y = gx + c * (cs + 0.7), gy + r * (cs + 0.7)
            if i in rev:
                p.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{cs}" height="{cs}" rx="1.4" fill="#ffffff" stroke="#c5d0e3" stroke-width="0.5"/>')
                if num_at.get(i):
                    p.append(f'<text x="{x + cs / 2:.1f}" y="{y + cs * 0.76:.1f}" font-size="6" font-weight="800" text-anchor="middle" fill="#2f5fb3">{num_at[i]}</text>')
            else:
                p.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{cs}" height="{cs}" rx="1.4" fill="#b7c4dc" stroke="#96a6c4" stroke-width="0.5"/>')
        p.append('<path d="M124 14v12M118 20h12M119.5 15.5l9 9M128.5 15.5l-9 9" stroke="#1f2937" stroke-width="1.8" stroke-linecap="round"/><circle cx="124" cy="20" r="3" fill="#1f2937"/>')
        p.append('<path d="M128 42v13M128 40l9 3.2-9 3.2" fill="#c8283c" stroke="#c8283c" stroke-width="1.6" stroke-linejoin="round"/>')
    elif gid == "mahjong":
        p.append(f'<rect x="0" y="0" width="{W}" height="{H}" rx="10" fill="#1a6b4d"/>')
        rows = [(14, 0, 9), (11, 1, 8), (8, 2, 7), (5, 3, 6), (2, 4, 4)]
        glyph = ["一", "二", "三", "中", "發", "白", "東", "南"]
        idx = 0
        for y, z, n in rows:
            x0 = (W - n * 13) / 2
            for k in range(n):
                x = x0 + k * 13
                yy = 12 + y + (z * 1.6)
                p.append(f'<rect x="{x:.1f}" y="{yy:.1f}" width="11.5" height="15" rx="2" fill="#f4f7f2" stroke="#b7c8bf" stroke-width="0.7"/>')
                p.append(f'<rect x="{x + 0.8:.1f}" y="{yy + 0.8:.1f}" width="9.9" height="2.4" rx="1" fill="#d8e4dc"/>')
                p.append(f'<text x="{x + 5.7:.1f}" y="{yy + 12.2:.1f}" font-size="7.2" font-weight="800" text-anchor="middle" fill="#155e45">{glyph[(idx + k) % len(glyph)]}</text>')
            idx += 1
    elif gid == "shisensho":
        p.append(f'<rect x="0" y="0" width="{W}" height="{H}" rx="10" fill="#f3ead8"/>')
        cols, rows, ts = 6, 4, 16
        x0, y0 = 20, 12
        for r in range(rows):
            for c in range(cols):
                if (r == 1 and c == 2) or (r == 1 and c == 3) or (r == 2 and c == 1) or (r == 0 and c == 4):
                    continue
                x, y = x0 + c * (ts + 2), y0 + r * (ts + 2)
                p.append(f'<rect x="{x}" y="{y}" width="{ts}" height="{ts}" rx="3" fill="#fffdf6" stroke="#c9b893" stroke-width="0.8"/>')
                p.append(f'<circle cx="{x + ts / 2:.1f}" cy="{y + ts / 2:.1f}" r="4" fill="none" stroke="#2f6f5b" stroke-width="1.3"/>')
        p.append(f'<path d="M{x0 + ts / 2:.1f} {y0 + ts + 1.6:.1f}V{y0 + ts + 2 - 4:.1f}h{2 * (ts + 2):.1f}V{4:.1f}" fill="none" stroke="#15803d" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" opacity="0.9"/>')
        p.append(f'<circle cx="{x0 + ts / 2:.1f}" cy="{y0 + ts + 1.6:.1f}" r="3" fill="#15803d"/>')
    elif gid == "gomoku":
        p.append(f'<rect x="0" y="0" width="{W}" height="{H}" rx="10" fill="#d8a55f"/>')
        gx, gy, cs = 26, 4, 9.2
        for i in range(11):
            p.append(f'<path d="M{gx + i * cs:.1f} {gy}V{gy + 10 * cs:.1f}M{gx} {gy + i * cs:.1f}H{gx + 10 * cs:.1f}" stroke="#7a5322" stroke-width="0.55" opacity="0.75"/>')
        blacks = [(3, 3), (4, 4), (5, 5), (5, 3), (6, 4), (4, 6)]
        whites = [(4, 3), (5, 4), (6, 5), (3, 4), (6, 3), (7, 6)]
        for r, c in blacks:
            p.append(f'<circle cx="{gx + c * cs:.1f}" cy="{gy + r * cs:.1f}" r="3.7" fill="#1f2937"/>')
        for r, c in whites:
            p.append(f'<circle cx="{gx + c * cs:.1f}" cy="{gy + r * cs:.1f}" r="3.7" fill="#fbfdff" stroke="#94a3b8" stroke-width="0.6"/>')
        p.append(f'<circle cx="{gx + 3 * cs:.1f}" cy="{gy + 3 * cs:.1f}" r="1.1" fill="#fbbf24"/>')
    elif gid == "block-puzzle":
        p.append(f'<rect x="0" y="0" width="{W}" height="{H}" rx="10" fill="#1a6b4d"/>')
        cs, gp = 5.2, 0.9
        bw = 10 * cs + 9 * gp
        bx0, by0 = (W - bw) / 2, 4
        p.append(f'<rect x="{bx0 - 1.6:.1f}" y="{by0 - 1.6:.1f}" width="{bw + 3.2:.1f}" height="{bw + 3.2:.1f}" rx="3.2" fill="#0d3f2c" opacity="0.75"/>')
        bp_cols = {1: "#8fc0a3", 2: "#8fb0d8", 3: "#e0b579", 4: "#d69cb0", 5: "#a9c17f", 6: "#aa9fd8", 7: "#e2a08a"}
        bp_filled = [
            (2, 3, 3), (2, 4, 3), (2, 5, 3),
            (3, 2, 1), (3, 3, 1), (4, 2, 1), (4, 3, 1),
            (5, 6, 6), (5, 7, 6), (6, 5, 6), (6, 6, 6), (6, 7, 6), (7, 5, 4), (7, 6, 4),
            (8, 0, 5), (8, 1, 5), (8, 2, 5), (8, 5, 3), (8, 6, 3), (8, 7, 3), (8, 8, 3),
            (9, 0, 2), (9, 1, 2), (9, 2, 2), (9, 3, 2), (9, 4, 2), (9, 5, 2), (9, 6, 2),
        ]
        bp_map = {(r, c): col for r, c, col in bp_filled}
        for i in range(100):
            r, c = divmod(i, 10)
            x = bx0 + c * (cs + gp); y = by0 + r * (cs + gp)
            col = bp_map.get((r, c))
            if col is None:
                p.append(f'<rect x="{x:.2f}" y="{y:.2f}" width="{cs:.2f}" height="{cs:.2f}" rx="1.1" fill="rgba(255,255,255,0.09)"/>')
            else:
                p.append(f'<rect x="{x:.2f}" y="{y:.2f}" width="{cs:.2f}" height="{cs:.2f}" rx="1.1" fill="{bp_cols[col]}"/>')
        # 아래 조각대: 2×2 정사각형 · 가로 세 칸 · 꺾인 세 칸
        ty = by0 + bw + 5.2
        tcs, tgp = 4.0, 0.6
        bp_cells = [
            (52.0, [(0, 0, 3), (0, 1, 3), (1, 0, 3), (1, 1, 3)]),
            (70.0, [(0, 0, 5), (0, 1, 5), (0, 2, 5)]),
            (91.0, [(0, 0, 4), (1, 0, 4), (1, 1, 4)]),
        ]
        for px, cells_p in bp_cells:
            p.append(f'<rect x="{px - 3.2:.1f}" y="{ty - 2.2:.1f}" width="{3 * (tcs + tgp) + 5.2:.1f}" height="{3 * (tcs + tgp) + 3.4:.1f}" rx="2.4" fill="#0d3f2c" opacity="0.55"/>')
            for rr, cc, col in cells_p:
                p.append(f'<rect x="{px + cc * (tcs + tgp):.2f}" y="{ty + rr * (tcs + tgp):.2f}" width="{tcs:.2f}" height="{tcs:.2f}" rx="0.9" fill="{bp_cols[col]}"/>')
    return f'<svg class="gc-preview-svg" viewBox="0 0 {W} {H}" role="img" aria-label="{gid} 판 미리보기">{chr(10).join(p)}</svg>'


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
                          ("sudoku", "sudoku.html", "스도쿠"), ("mahjong", "mahjong.html", "마작"), ("shisensho", "shisensho.html", "사천성"), ("gomoku", "gomoku.html", "오목"), ("block-puzzle", "block-puzzle.html", "블록 퍼즐")]:
        today_menu.append(f'<a class="daily-chip" href="{file}?daily=TODAY">{nm} 오늘의 도전</a>')
    today_menu_html = "".join(today_menu)

    # 게임 전적 — 게임별 난이도(모드) 행: 난이도 | 오늘 | 누적 (home.js가 기록을 채운다)
    stat_cards = []
    for g in GAMES:
        title_html = g["title"].split(" (", 1)[0]
        rows = []
        for mid, mname in STAT_MODES[g["id"]]:
            rows.append(f"""<div class="stat-row" data-stat-row="{g['id']}:{mid}">
              <span class="sm-mode">{mname}</span>
              <span class="sm-today" data-stat-cell="{g['id']}:{mid}:today">—</span>
              <span class="sm-all" data-stat-cell="{g['id']}:{mid}:all">—</span>
            </div>""")
        rows_html = "\n            ".join(rows)
        stat_cards.append(f"""<article class="stat-card" data-stat-game="{g['id']}" aria-label="{title_html} 난이도별 전적">
          <div class="stat-game-head">
            <span class="gc-ico stat-ico {g['cardIcoClass']}" aria-hidden="true">{ICONS[g['ico']]}</span>
            <h3>{title_html}</h3>
            <span class="stat-total" data-stat-total="{g['id']}">오늘 0승 · 누적 0승</span>
          </div>
          <div class="stat-table">
            <div class="stat-row stat-row-head" aria-hidden="true"><span>난이도</span><span>오늘</span><span>누적</span></div>
            {rows_html}
          </div>
        </article>""")
    stat_cards_html = "\n        ".join(stat_cards)

    ld = {
        "@context": "https://schema.org",
        "@type": "WebSite",
        "name": BRAND,
        "url": SITE,
        "inLanguage": "ko-KR",
        "description": DESC_SITE,
    }
    main = f"""<main id="main">
    <section class="home-quick" id="quickPlay" aria-label="3초 만에 바로 한 판">
      <div class="wrap">
        <div class="quick-card" id="quickCard">
          <span class="quick-ico" id="quickIco" aria-hidden="true">{ui('bolt', 24)}</span>
          <div class="quick-copy">
            <span class="quick-kicker" id="quickKicker">3초 만에 바로 한 판</span>
            <b class="quick-title" id="quickTitle">오늘의 추천 한 판</b>
            <span class="quick-note" id="quickNote">한 번 누르면 바로 판이 깔립니다</span>
          </div>
          <a class="quick-go" id="quickGo" href="daily-puzzle.html">{ui('play', 14)}<span id="quickGoText">바로 시작</span></a>
        </div>
        <div class="quick-meta">
          <a class="quick-chip" id="quick3min" href="daily-puzzle.html">{ui('bolt', 13)} 오늘의 3분 한 수</a>
          <a class="quick-chip" id="quickDaily" href="freecell.html?daily=TODAY">{ui('calendar', 13)} <span id="quickDailyText">오늘의 도전</span></a>
          <span class="quick-chip streak" id="homeStreak">{ui('flame', 13)} <span id="homeStreakText">0일 연속</span></span>
          <button type="button" class="quick-chip badges" id="homeBadges" aria-haspopup="dialog">{ui('trophy', 13)} 배지 <span class="qc-n" id="homeBadgesText">0 / 12</span></button>
        </div>
      </div>
    </section>
    <section class="home-hero" aria-label="{BRAND} 시작">
      <div class="wrap">
        <h1 class="home-title">{BRAND} <span aria-hidden="true">·</span> <em>고전 카드·두뇌 게임</em></h1>
        <p class="home-tagline">잠깐 쉬어가는 한 판, 막히면 이유까지 알려드립니다.</p>
        <div class="hero-actions">
          <a class="btn primary hero-main-cta" id="btn-3min" href="daily-puzzle.html">{ui('bolt', 16)} 오늘의 3분 한 수 시작</a>
          <button type="button" class="btn hero-sub-cta" id="btn-today-daily" aria-expanded="false" aria-controls="todayDailyMenu">{ui('calendar', 16)} 오늘의 도전</button>
        </div>
        <div class="today-daily-menu" id="todayDailyMenu" hidden>{today_menu_html}</div>
      </div>
    </section>

    <section class="home-continue" id="continueArea" aria-label="하던 게임 이어하기 · 막힌 장면 다시 풀기" hidden>
      <div class="wrap">
        <div class="continue-head" id="progressHead"><h2>하던 게임 이어하기</h2><span class="continue-sub">멈춘 자리에서 바로 이어서</span></div>
        <div class="continue-grid" id="continueGrid"></div>
        <div class="continue-head scene-head" id="sceneHead" hidden><h2>막힌 장면 다시 풀기</h2><span class="continue-sub">{ui('pin', 13)} 저장해 둔 장면을 그대로 다시 도전</span></div>
        <div class="continue-grid" id="sceneGrid"></div>
      </div>
    </section>
    <section class="home-first" id="firstVisit" aria-label="첫 방문 안내">
      <div class="wrap">
        <p class="first-line">아직 진행 중인 판이 없어요 — <a href="daily-puzzle.html">{ui('bolt', 15)} 오늘의 3분 한 수</a>로 가볍게 시작하거나, 아래에서 게임을 골라 바로 첫 한 판을 시작해 보세요.</p>
      </div>
    </section>

    <section class="home-games" id="games" aria-label="게임 9종">
      <div class="wrap">
        <p class="home-learn-note"><span class="hln-ico" aria-hidden="true">{ui('learn', 15)}</span><span>처음이신가요? 게임 화면 위의 <b>배우기</b> 버튼을 누르면 실제 판에서 한 수씩 직접 눌러 가며 규칙과 이유를 차근차근 알려드려요.</span></p>
        <div class="games-grid">
        {cards_html}
        </div>
      </div>
    </section>

    <section class="home-diff" aria-label="차별점">
      <div class="wrap">
        <p class="diff-line"><span>{ui('bigText', 14)} 큰 글씨</span><span aria-hidden="true">·</span><span>{ui('bulb', 14)} 설명하는 힌트</span><span aria-hidden="true">·</span><span>{ui('user', 14)} 가입 없이 바로</span></p>
      </div>
    </section>

    <section class="home-bottom" aria-label="전적 · 공략 · 업데이트">
      <div class="wrap">
        <a class="home-guide-link" href="guides.html">
          <b>{ui('book', 16)} 공략 바로가기</b>
          <span>프리셀 여러 장 이동, 스도쿠 메모, 사천성 바깥 연결, 오목 3-3 금수 — 직접 눌러 보며 익혀요.</span>
        </a>
        <section class="home-stats" id="stats" aria-label="내 전적">
          <details class="stats-details" id="statsDetails">
            <summary>
              <span class="sd-title">{ui('chart', 16)} 내 전적</span>
              <span class="sd-sum" id="stats-summary">첫 한 판을 시작해 보세요</span>
              <span class="sd-arrow" aria-hidden="true">{ui('next', 14)}</span>
            </summary>
            <div class="stats-head">
              <span class="stats-sub">난이도별 오늘 · 누적</span>
              <span class="stats-date" id="stats-date"></span>
              <span class="stats-actions">
                <button type="button" class="btn small" id="btn-daily-cal" aria-haspopup="dialog">{ui('calendarCheck', 14)} 지난 도전</button>
                <button type="button" class="btn small" id="btn-backup" aria-haspopup="dialog">{ui('save', 14)} 기록 백업·복원</button>
              </span>
            </div>
            <div class="stats-badges-row" id="statsBadgesRow">
              <span class="sb-streak" id="statsStreak">{ui('flame', 13)} <span>0일 연속</span></span>
              <span class="sb-count" id="statsBadgeCount">배지 0 / 12</span>
              <button type="button" class="btn small" id="btn-badges-stats">{ui('trophy', 13)} 배지 보기</button>
            </div>
            <div class="stats-grid">
            {stat_cards_html}
            </div>
            <p class="stats-note">기록은 이 기기의 브라우저에만 저장됩니다.</p>
          </details>
        </section>
        <section class="home-updates" id="updates" aria-label="업데이트 소식">
          <h2>업데이트 소식</h2>
          <ul class="update-list">
            <li><b>2026-12-24</b><span>도파민 업그레이드 — 승리 카드 폭포·팡파레, 콤보 음정 상승·플로팅 점수(+스도쿠 숫자 9칸 완성 반짝임·‘숫자 N 완성!’ 배지), 연속 달성(스트릭)·배지 12종, 새 최고 기록 강조·‘아깝다’ 격려, 홈 ‘3초 만에 바로 한 판’, 선택형 무힌트 챌린지·3분 타임어택.</span></li>
            <li><b>2026-12-24</b><span>새 게임 — 9번째 게임 ‘블록 퍼즐(10×10)’: 3조각 세트·줄 지우기·동시 콤보 보너스, 일반 10×10·넓은 판 12×12·도전·오늘의 도전, 드래그·누르기 배치, 3단계 힌트.</span></li>
            <li><b>2026-12-24</b><span>새 기능 — 오늘의 3분 한 수, 이유를 보여주는 단계별 힌트, 막힌 장면 저장 · 같은 판 공유 링크, 스도쿠 자동 저장.</span></li>
            <li><b>2026-12-23</b><span>실감 트럼프 카드 아트, 모바일 가로 꽉 채우기, 열별 간격 압축, 스파이더 촤라락 배분.</span></li>
            <li><b>2026-12-22</b><span>4색 카드, 테이블 테마 4종, 집중 사운드, 한 판 되짚기(복기), 지뢰찾기 무추측 판.</span></li>
          </ul>
        </section>
      </div>
    </section>
  </main>"""
    return page_html("home", f"{BRAND} — 무료 고전 카드·두뇌 게임 9종 (프리셀·클론다이크·스파이더·스도쿠·지뢰찾기·마작 솔리테어·사천성·오목·블록 퍼즐)", DESC_SITE, main, ld)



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
            <p class="game-lead">프리셀·클론다이크·스파이더 솔리테어, 스도쿠, 지뢰찾기, 마작 솔리테어, 사천성, 오목, 블록 퍼즐 9종을 설치 없이 브라우저에서 즐기는 무료 고전 카드·두뇌 게임 사이트입니다.</p>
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
              <li><b>눈이 편한 화면</b> — 기기 설정을 기본으로 따르는 라이트·다크 2단 테마, 시니어·눈 편한 <b>큰 글씨 모드</b>, 테이블 테마 4종(클래식 그린·미드나잇 네이비·원목 우드·미니멀 화이트), 100% Web Audio로 합성한 빗소리·화이트노이즈 <b>집중 사운드</b>, 모바일 화면에 맞춘 반응형 레이아웃을 갖췄습니다.</li>
              <li><b>풀리는 판 보장 · 설명하는 단계별 힌트</b> — 프리셀·클론다이크·스파이더는 시작 배치에 해법이 있는지 검증기를 통과한 판만 출제하며(검증 실패 시 사전 검증된 시드 풀에서 검증된 판만 제공), 지뢰찾기 무추측 판은 제한 시간 안에 찾지 못해도 미리 검증해 둔 무추측 풀에서 반드시 추측 없는 판을 가져옵니다. 💡 힌트는 <b>① 어디를 볼지 → ② 왜 그런지(규칙·논리 이유) → ③ 정답 실행·강조</b> 순서로 말풍선과 ‘다음 단계’ 버튼으로 안내합니다. 게임이 끝나면 보드 위 <b>🔄 한 게임 더</b> 버튼으로 바로 다음 판을 시작할 수 있습니다.</li>
              <li><b>매일 가볍게 · 이어하기</b> — ⚡ <b>오늘의 3분 한 수</b>에서 매일 바뀌는 스도쿠 결정적 한 칸 찾기·오목 결정적 한 수 찾기를 1~3분 만에 풀 수 있습니다. 스도쿠는 입력할 때마다 자동 저장되어 새로고침해도 이어지고, 다른 게임도 홈의 <b>하던 게임 이어하기</b>와 <b>📌 이 장면 저장 → 막힌 장면 다시 풀기</b>, <b>🔗 이 판 공유하기</b>(문제·난이도·규칙·생성 버전을 링크에 고정)를 지원합니다.</li>
              <li><b>인터랙티브 공략</b> — 자주 막히는 네 가지(프리셀 여러 장 이동, 스도쿠 메모, 사천성 바깥 연결, 오목 3-3 금수)를 직접 눌러 보는 작은 데모 보드로 익히는 <a href="guides.html">공략 페이지</a>를 제공합니다.</li>
              <li><b>오프라인 PWA</b> — 서비스 워커가 페이지와 게임 파일을 브라우저에 캐시하므로 한 번 방문한 뒤에는 오프라인에서도 게임을 즐길 수 있습니다.</li>
            </ul>

            <h2>수록 게임 9종</h2>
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
            <h3>블록 퍼즐 (Block Puzzle)</h3>
            <p>10×10 격자 판(넓은 판 12×12) 아래 주어지는 블록 조각 3개를 빈 칸에 채워 가로·세로 한 줄을 완성해 지우는 차분한 퍼즐입니다. 3조각을 모두 놓으면 새 세트가 나오고, 남은 조각 중 어떤 것도 놓을 수 없으면 게임이 끝납니다. 조각·색상·판·효과음까지 100% 자체 제작이며, 떨어지는 블록·회전·시간 압박 없이 생각하며 놓습니다. 드래그 앤 드롭과 눌러서 놓기, 반투명 미리보기와 줄 완성 예정 하이라이트, 되돌리기, 이유를 알려 주는 3단계 힌트, 동시 2줄 이상 지우는 콤보 보너스, 일반 10×10·넓은 판 12×12·도전 모드, 매일 같은 조각 순서의 오늘의 도전, 자동 저장을 지원합니다.</p>

            <h2>이용 방법</h2>
            <ol>
              <li>홈에서 하고 싶은 게임을 고르거나 <b>⚡ 오늘의 3분 한 수 시작</b>으로 매일의 짧은 문제를 풉니다. 게임 화면 툴바의 ‘오늘의 도전’으로 그 게임의 오늘 문제를 시작합니다.</li>
              <li>게임 화면에서 바로 게임을 즐기고, 게임판 아래 ‘규칙 · 공략 · FAQ’를 펼쳐 규칙과 공략을 확인합니다.</li>
              <li>상단의 테마 단추(라이트·다크)로 화면 테마를 바꿀 수 있고, 게임 화면의 ‘⚙️ 화면·테마’에서 큰 글씨 모드·테이블 테마 4종·집중 사운드를 설정할 수 있습니다. 모바일에서는 왼쪽 위 ☰ 메뉴로 게임을 오갑니다.</li>
              <li>브라우저 메뉴의 ‘홈 화면에 추가’를 선택하면 앱처럼 실행할 수 있습니다.</li>
            </ol>

            <h2>문의</h2>
            <p>버그 신고, 기능 제안, 기타 문의는 <a href="contact.html">문의 페이지</a> 또는 <a href="mailto:{MAIL}">{MAIL}</a>로 보내 주세요.</p>
            <p class="prose-meta">최종 업데이트: 2026년 12월 24일</p>
          </div>
        </div>
      </div>
    </div>
  </main>"""
    desc = f"{BRAND} 소개 — 프리셀·클론다이크·스파이더·스도쿠·지뢰찾기·마작 솔리테어·사천성·오목·블록 퍼즐 9종을 100% 자체 제작으로 제공하는 무료 고전 카드·두뇌 게임 사이트의 원칙과 이용 방법."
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
            <p>{BRAND}은 회원가입 절차가 없으며, 이름·이메일·전화번호·주소 등 이용자를 식별할 수 있는 개인정보를 수집하지 않습니다. 게임은 모두 이용자의 브라우저 안에서 실행되며, 게임 플레이 내용이 서버로 전송되지 않습니다. 다만 이용자가 문의 이메일({MAIL})로 보낸 주소·문의 내용은 답변 목적으로만 처리며, 다른 용도로 저장하거나 제3자에게 제공하지 않습니다. 문의 답변을 위해 필요한 기간 동안만 보관합니다.</p>
            <h2>2. 브라우저에 저장되는 정보</h2>
            <p>게임 편의를 위해 아래 정보가 이용자의 브라우저 로컬 저장소(localStorage)에만 저장됩니다. 이 정보는 외부로 전송되지 않으며, 이용자가 브라우저의 사이트 데이터를 삭제하면 함께 지워집니다.</p>
            <ul>
              <li>화면 테마 설정 (라이트·다크 · 저장 전에는 기기 설정을 따름), 큰 글씨 모드 설정, 테이블 테마(클래식 그린·미드나잇 네이비·원목 우드·미니멀 화이트), 집중 사운드(끔·빗소리·화이트노이즈) 설정</li>
              <li>게임별 승리 횟수, 연승, 최고 기록, 최근 플레이 기록</li>
              <li>오늘의 데일리 챌린지 완료 여부, 오늘의 3분 한 수 완료 기록</li>
              <li>진행 중인 게임의 자동 저장(스도쿠 퍼즐 입력·메모·시간)과 하던 게임 이어하기 진행, 📌 저장해 둔 막힌 장면</li>
              <li>클론다이크 뽑기 방식(1장/3장), 스파이더 수트 수, 스도쿠 난이도, 지뢰찾기 난이도, 마작 레이아웃·열린 패 강조, 사천성 판 모양·게임 번호, 오목 모드·난이도·돌 색·렌주룰 금수, 블록 퍼즐 난이도·최고 점수 같은 최근 선택한 설정</li>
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
        ("기록이 사라졌어요. 복구할 수 있나요?", "게임 기록은 서버가 아닌 브라우저의 로컬 저장소에만 저장되므로, 브라우저 데이터를 삭제했거나 다른 기기·다른 브라우저로 접속하면 기록이 보이지 않습니다. 다만 홈의 ‘💾 기록 백업·복원’에서 받은 기록 백업 코드를 저장해 두셨다면 언제든 복원할 수 있습니다. 새 기록을 시작하는 경우에도 백업 코드로 기록을 되돌릴 수 있으니, 기록이 중요한 분은 백업 코드를 메모해 두시길 권합니다."),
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
              <li><b>게임 방법이 궁금할 때</b> — 각 게임 페이지 아래의 ‘규칙 · 공략 · FAQ’와 아래 자주 묻는 질문에 대부분의 답이 정리되어 있습니다.</li>
              <li><b>기록이 보이지 않을 때</b> — 기록은 브라우저 로컬 저장소에만 저장되어 기기나 브라우저를 바꾸면 이어지지 않습니다. 홈의 ‘💾 기록 백업·복원’에서 기록 백업 코드를 저장해 두셨다면 언제든 복원할 수 있습니다.</li>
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

    <div class="wrap">
      <div class="article-section">
        <section class="guide-faq" aria-label="오늘의 3분 한 수 안내">
          <details class="guide-faq-box" id="guideFaq">
            <summary><span class="gf-ico" aria-hidden="true">{ui('book', 16)}</span><span class="gf-title">오늘의 3분 한 수 · 규칙과 공략</span><span class="gf-hint">펼쳐 보기</span></summary>
            <div class="gf-body">
              <div class="tool-panel" id="panel-guide">
                <p class="lead-para"><b>오늘의 3분 한 수</b>는 매일 날짜를 시드로 새 문제가 만들어지는 짧은 퍼즐입니다. 같은 날에는 누가 풀어도 같은 문제가 나오며, 완료 기록은 이 기기의 브라우저에만 저장됩니다.</p>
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
                  <p>‘🔗 오늘의 문제 친구에게 보내기’를 누르면 오늘 날짜와 문제가 그대로 고정된 링크(<code>daily-puzzle.html?date=YYYY-MM-DD&gen=1</code>)가 복사됩니다. 친구도 같은 문제를 풀 수 있어요. 지난 날짜 문제는 링크의 날짜를 바꾸거나 지난 도전 달력에서 열 수 있습니다.</p>
                </section>
              </div>
            </div>
          </details>
        </section>
      </div>
    </div>
  </main>"""
    desc = "오늘의 3분 한 수 — 매일 바뀌는 스도쿠 ‘결정적 한 칸 찾기’와 오목 ‘결정적 한 수 찾기’를 1~3분 만에 풀는 짧은 퍼즐. 정답을 맞히면 발견한 논리와 이유를 알려 드리고, 같은 문제 링크를 친구에게 보낼 수 있습니다."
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
             "<p>프리셀은 <b>슈퍼무브</b> 규칙 때문에 한 번에 옮길 수 있는 장수가 정해져 있습니다. 빈 프리셀과 빈 열을 얼마나 비워 두었는지에 따라 달라집니다.</p>"
             "<p>공식은 <b>(빈 프리셀 수 + 1) × 2^(빈 열 수)</b>이고, <b>목적지가 빈 열이면 그 열은 2배 계산에서 빠집니다</b>. 아래에서 프리셀을 눌러 비우거나 차지게 하고, <b>♠8 ♥7 ♣6</b> 묶음을 눌러 옮겨 보세요.</p>",
             freecell_ctrl),
        demo("sudoku", 2, "스도쿠 메모(연필)를 쓰는 방법",
             "<p>후보가 2개 이상으로 보이는 칸에는 바로 숫자를 쓰지 말고 <b>메모(연필) 모드</b>로 후보 숫자를 작게 적어 두세요.</p>"
             "<p>메모 모드에서 숫자를 누르면 켜지고 다시 누르면 지워집니다. 정답 숫자를 넣으면 그 칸 메모가 지워지고, <b>같은 행·열·3×3 박스의 메모에서도 그 숫자가 자동으로 지워져요</b>. 아래 보드에서 직접 눌러 보세요.</p>",
             sudoku_ctrl),
        demo("shisensho", 3, "사천성에서 바깥쪽으로 연결되는 조건",
             "<p>사천성은 <b>보드 테두리 바깥의 외곽 1칸 여백</b>을 길로 쓸 수 있습니다. 보드 안에서 막힌 두 패도 바깥 여백으로 돌아가면 <b>2번 이하의 꺾임</b>으로 이어질 수 있어요.</p>"
             "<p>아래에서 <b>여백 연결</b>을 켜고 끄며 두 패가 어떻게 이어지는지 비교해 보세요. 경로 중간에 다른 패가 있으면 그 길은 못 씁니다.</p>",
             shisensho_ctrl),
        demo("gomoku", 4, "오목 3-3 금수와 일반(자유) 오목의 차이",
             "<p>렌주룰에서는 흑에게만 <b>3-3(이중 삼)·4-4(이중 사)·장목</b> 금수가 적용됩니다. 한 수로 <b>열린 3을 두 개</b> 만들면 흑은 그 자리에 둘 수 없어요.</p>"
             "<p>자유 오목(금수 없음)에서는 같은 자리에 둘 수 있습니다. 아래에서 <b>금수(렌주룰)</b>을 켜고 끄며 가운데 교차점을 눌러 보세요.</p>",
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
            <p class="game-lead">자주 막히는 네 가지를 글만 읽지 말고, 옆의 작은 데모 보드를 직접 누르며 익혀 보세요.</p>
          </div>
        </div>
      </div>
    </section>
    <div class="wrap">
      <div class="article-section">
        <div class="guides-list">
          {demos}
        </div>
        <p class="note-text guides-note">규칙 전체를 보려면 <a href="index.html#games">게임 선택</a>에서 게임 이름을 고르고, 게임 화면 아래의 ‘📖 규칙 · 공략 · FAQ’를 펼쳐 보세요.</p>
      </div>
    </div>
  </main>"""
    desc = "MindDeck 인터랙티브 공략 — 프리셀에서 여러 장이 안 옮겨지는 이유(슈퍼무브), 스도쿠 메모(연필) 쓰는 법, 사천성 바깥 여백 연결 조건, 오목 3-3 금수와 자유 오목의 차이를 직접 눌러 보는 데모 보드로 설명합니다."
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
