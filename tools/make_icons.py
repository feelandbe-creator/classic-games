#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Hey, My Brain! PWA 아이콘 PNG 생성 (PIL) — 192 · 512 · apple-touch 180"""
from pathlib import Path
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets"
S = 1024  # 4x supersampling for 512 배율


def rr(draw, box, radius, fill=None, outline=None, width=1):
    draw.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=width)


def make_icon():
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    # 그라데이션 배경
    for y in range(S):
        t = y / (S - 1)
        r = int(0x22 + (0x14 - 0x22) * t)
        g = int(0xa0 + (0x53 - 0xa0) * t)
        b = int(0x5c + (0x2d - 0x5c) * t)
        d.line([(0, y), (S, y)], fill=(r, g, b, 255))
    # 라운드 마스크
    mask = Image.new("L", (S, S), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, S - 1, S - 1], radius=int(S * 0.24), fill=255)
    img.putalpha(mask)
    d = ImageDraw.Draw(img)

    # 뒤 카드
    rr(d, [int(S * 0.40), int(S * 0.14), int(S * 0.80), int(S * 0.72)], int(S * 0.045),
       fill=(0xf6, 0xf2, 0xe6, 255), outline=(0x0b, 0x1a, 0x3a, 255), width=14)
    # 다이아
    cx, cy = int(S * 0.60), int(S * 0.43)
    dr = int(S * 0.105)
    d.polygon([(cx, cy - dr), (cx + dr * 0.82, cy), (cx, cy + dr), (cx - dr * 0.82, cy)], fill=(0xc8, 0x1e, 0x3a, 255))
    # 앞 카드
    rr(d, [int(S * 0.20), int(S * 0.28), int(S * 0.60), int(S * 0.86)], int(S * 0.045),
       fill=(0xff, 0xfd, 0xf7, 255), outline=(0x0b, 0x1a, 0x3a, 255), width=14)
    # 스페이드 (앞 카드)
    sx, sy = int(S * 0.40), int(S * 0.58)
    k = S * 0.13
    d.ellipse([sx - k * 0.75, sy - k * 0.72, sx + k * 0.05, sy + k * 0.12], fill=(0x14, 0x53, 0x2d, 255))
    d.ellipse([sx - k * 0.05, sy - k * 0.72, sx + k * 0.75, sy + k * 0.12], fill=(0x14, 0x53, 0x2d, 255))
    d.polygon([(sx, sy - k * 1.05), (sx + k * 0.5, sy - k * 0.1), (sx - k * 0.5, sy - k * 0.1)], fill=(0x14, 0x53, 0x2d, 255))
    d.polygon([(sx - k * 0.12, sy + k * 0.05), (sx + k * 0.12, sy + k * 0.05), (sx + k * 0.28, sy + k * 0.72),
               (sx - k * 0.28, sy + k * 0.72)], fill=(0x14, 0x53, 0x2d, 255))

    for size, name in [(512, "icon-512.png"), (192, "icon-192.png"), (180, "apple-touch-icon.png")]:
        img.resize((size, size), Image.LANCZOS).save(OUT / name, "PNG")
        print("wrote", name)


if __name__ == "__main__":
    make_icon()
