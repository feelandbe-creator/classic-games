#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Hey, My Brain! PWA 아이콘 PNG 생성 (PIL)

2026-12-25 3안(아이보리 타일 & 스페이드) 적용:
- 원본 도안 `tools/icon-source-1024.png` (1024×1024, 딥 포레스트 그린 배경 + 아이보리 타일 + 에메랄드 스페이드 & 금빛 스파크)
- 512 · 192 · 180(apple-touch-icon) 규격으로 Pillow LANCZOS 리샘플링해 `assets/`에 덮어쓴다.
- 전체 채움(배경까지 가득)이라 maskable 아이콘 안전 영역(가운데 80% 원) 안에 타일·스페이드가 들어옵니다.

실행: python3 projects/classic-games/tools/make_icons.py
"""
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets"
SRC = Path(__file__).resolve().parent / "icon-source-1024.png"
SIZES = [(512, "icon-512.png"), (192, "icon-192.png"), (180, "apple-touch-icon.png")]


def make_icons():
    src = Image.open(SRC).convert("RGB")
    if src.size != (1024, 1024):
        raise SystemExit(f"원본 도안은 1024×1024여야 합니다: {src.size}")
    for size, name in SIZES:
        src.resize((size, size), Image.LANCZOS).save(OUT / name, "PNG")
        print("wrote", name)


if __name__ == "__main__":
    make_icons()
