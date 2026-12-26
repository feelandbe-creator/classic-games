#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Hey, My Brain! — OG 대표 이미지(1200×630) 생성 (PIL)

- 브랜드: Hey, My Brain!
- 슬로건: 잠든 뇌를 깨우다.
- 100% 자체 제작 (외부 이미지·아이콘 폰트 없음 · 시스템 글꼴만 사용)
실행: python3 projects/classic-games/tools/make_og.py
출력: projects/classic-games/assets/og-cover.png
"""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets" / "og-cover.png"
ICON = ROOT / "assets" / "icon-192.png"

W, H = 1200, 630
SANS = "/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.ttf"
SERIF_BOLD = "/usr/share/fonts/truetype/liberation/LiberationSerif-Bold.ttf"

BRAND = "Hey, My Brain!"
SLOGAN = "잠든 뇌를 깨우다."
SUBLINE = "고전 카드·두뇌 게임 12종 · 무료"
HEAD1_A, HEAD1_B = "잠든 뇌를 ", "깨우다."
HEAD2 = "가볍게 즐기는 두뇌 게임 12종, 막힐 때는 차근차근 이유까지."
FEATURES = "큰 글씨 · 설명하는 단계별 힌트 · 가입 없이 바로 · 설치 없이 브라우저에서"
GAMES_ROW1 = ["프리셀", "클론다이크", "스파이더", "피라미드", "스도쿠", "노노그램"]
GAMES_ROW2 = ["지뢰찾기", "마작", "사천성", "오목", "크로스 섬", "기억력 짝"]


def font(path, size):
    return ImageFont.truetype(path, size)


def bg():
    img = Image.new("RGB", (W, H), (10, 54, 34))
    px = img.load()
    for y in range(H):
        for x in range(0, W, 4):
            t = (x / W) * 0.45 + (y / H) * 0.55
            r = int(0x1d + (0x06 - 0x1d) * t)
            g = int(0x79 + (0x37 - 0x79) * t)
            b = int(0x4f + (0x22 - 0x4f) * t)
            for k in range(4):
                if x + k < W:
                    px[x + k, y] = (r, g, b)
    # 우상단 은은한 밝은 초록 빛
    glow = Image.new("RGB", (W, H), (0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse([W - 520, -360, W + 200, 240], fill=(40, 92, 44))
    glow = glow.filter(ImageFilter.GaussianBlur(120))
    img = Image.blend(img, glow, 0.35)
    return img


def rounded(draw, box, radius, fill=None, outline=None, width=1):
    draw.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=width)


def text_bold(draw, xy, s, fnt, fill, stroke=2):
    draw.text(xy, s, font=fnt, fill=fill, stroke_width=stroke, stroke_fill=fill)


def chips(draw, labels, x0, y0):
    # 12종 칩이 오른쪽 트럼프 카드(x=816~)와 겹치지 않도록 크기를 맞춥니다.
    f = font(SANS, 21)
    pad, gap, h = 34, 10, 44
    x = x0
    for lab in labels:
        tw = draw.textlength(lab, font=f)
        w = int(tw) + pad
        rounded(draw, [x, y0, x + w, y0 + h], 22, fill=(16, 50, 36), outline=(96, 160, 128), width=2)
        draw.text((x + pad / 2, y0 + 8), lab, font=f, fill=(214, 238, 224))
        x += w + gap


def suits(draw):
    # 오른쪽 아래 자체 제작 트럼프 카드 4장 (♠ ♥ ♣ ♦)
    f = font(SANS, 46)
    cards = [((816, 478), "♠", (20, 26, 40)), ((902, 470), "♥", (200, 40, 60)),
             ((988, 478), "♣", (20, 26, 40)), ((1074, 470), "♦", (200, 40, 60))]
    for (x, y), sym, col in cards:
        rounded(draw, [x, y, x + 68, y + 98], 10, fill=(250, 248, 240), outline=(226, 222, 210), width=2)
        tw = draw.textlength(sym, font=f)
        draw.text((x + (68 - tw) / 2, y + 22), sym, font=f, fill=col)


def main():
    img = bg().convert("RGBA")
    # 아이콘 (자체 제작 icon-192.png)
    if ICON.exists():
        ic = Image.open(ICON).convert("RGBA").resize((92, 92), Image.LANCZOS)
        img.alpha_composite(ic, (58, 60))
    d = ImageDraw.Draw(img)

    # 브랜드
    f_brand = font(SERIF_BOLD, 52)
    d.text((166, 58), BRAND, font=f_brand, fill=(255, 255, 255))
    f_sub = font(SANS, 22)
    text_bold(d, (168, 118), SUBLINE, f_sub, (176, 220, 198), stroke=1)

    # 슬로건 헤드라인
    f_h = font(SANS, 66)
    x = 60
    text_bold(d, (x, 168), HEAD1_A, f_h, (255, 255, 255), stroke=2)
    w1 = d.textlength(HEAD1_A, font=f_h)
    text_bold(d, (x + w1, 168), HEAD1_B, f_h, (255, 214, 74), stroke=2)

    f_h2 = font(SANS, 34)
    text_bold(d, (64, 272), HEAD2, f_h2, (224, 242, 232), stroke=1)

    f_ft = font(SANS, 22)
    d.text((64, 336), FEATURES, font=f_ft, fill=(170, 214, 192))

    # 게임 칩 9종 (2줄)
    chips(d, GAMES_ROW1, 62, 452)
    chips(d, GAMES_ROW2, 62, 510)
    suits(d)

    img.convert("RGB").save(OUT, "PNG")
    print("wrote", OUT)


if __name__ == "__main__":
    main()
