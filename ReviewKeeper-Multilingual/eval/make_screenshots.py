# -*- coding: utf-8 -*-
"""生成评测用的虚构"差评截图"（PNG）。

仅用于生成测试集图片，运行需要 Pillow（仅本脚本需要，主程序不需要）：
    python eval/make_screenshots.py

所有评价文字、用户名、日期都是虚构的，图片带"虚构评测样本"水印。
"""
import os
import re
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "screenshots")
os.makedirs(OUT, exist_ok=True)

FONTS = r"C:\Windows\Fonts"
W = 900
BG = "#edf1ef"
INK = "#22332c"
MUTED = "#6c7d74"
ACCENT = "#126a56"
STAR = "#e8981c"


def font(size, kind="cjk"):
    if kind == "latin":
        return ImageFont.truetype(os.path.join(FONTS, "arial.ttf"), size)
    if kind == "latin_bold":
        return ImageFont.truetype(os.path.join(FONTS, "arialbd.ttf"), size)
    if kind == "bold":
        return ImageFont.truetype(os.path.join(FONTS, "msyhbd.ttc"), size)
    if kind == "sym":
        return ImageFont.truetype(os.path.join(FONTS, "seguisym.ttf"), size)
    return ImageFont.truetype(os.path.join(FONTS, "msyh.ttc"), size)


def wrap(draw, text, fnt, max_width, latin=False):
    lines = []
    for para in text.split("\n"):
        if latin:
            cur = ""
            for word in re.findall(r"\S+\s*", para):
                if draw.textlength((cur + word).rstrip(), font=fnt) > max_width and cur:
                    lines.append(cur.rstrip())
                    cur = word
                else:
                    cur += word
            if cur.strip():
                lines.append(cur.rstrip())
            continue
        cur = ""
        for ch in para:
            if draw.textlength(cur + ch, font=fnt) > max_width and cur:
                lines.append(cur)
                cur = ch
            else:
                cur += ch
        if cur:
            lines.append(cur)
    return lines


def shot(filename, header, body, rating, kind="cjk", footer=None):
    latin = kind == "latin"
    if footer is None:
        footer = ("Fictional evaluation sample · not a real review" if latin
                  else "虚构评测样本 · 非真实评价")
    meta_line = "Anonymous diner / 2026-12-20" if latin else "匿名顾客 / 2026-12-20"

    f_header = font(24, "latin_bold" if latin else "bold")
    f_body = font(36, kind)
    f_star = font(34, "sym")

    pad = 44
    dummy = Image.new("RGB", (W, 10), BG)
    d = ImageDraw.Draw(dummy)
    max_text_w = W - pad * 2 - 60
    lines = wrap(d, body, f_body, max_text_w, latin=latin)
    line_h = 54
    header_h = 80
    footer_h = 62
    H = pad + header_h + 30 + len(lines) * line_h + 40 + footer_h + pad

    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)

    # 卡片
    card = [pad, pad, W - pad, H - pad]
    d.rounded_rectangle(card, radius=26, fill="#ffffff", outline="#d8e0db", width=2)

    # 顶部标签
    x0, y0 = pad + 30, pad + 28
    d.ellipse([x0, y0, x0 + 44, y0 + 44], fill="#dff0e5")
    d.text((x0 + 22, y0 + 22), "评", font=font(22, "bold"), fill=ACCENT, anchor="mm")
    d.text((x0 + 58, y0 + 2), header, font=f_header, fill=ACCENT)
    d.text((x0 + 58, y0 + 26), meta_line, font=font(20, kind), fill=MUTED)

    # 星级
    stars = "★" * rating + "☆" * (5 - rating)
    d.text((W - pad - 34, y0 - 2), stars, font=f_star, fill=STAR, anchor="ra")

    # 正文
    ty = y0 + header_h + 10
    for i, line in enumerate(lines):
        d.text((pad + 34, ty + i * line_h), line, font=f_body, fill=INK)

    # 底部
    fy = H - pad - footer_h + 16
    d.line([(pad + 30, fy), (W - pad - 30, fy)], fill="#e1e8e4", width=2)
    d.text((pad + 34, fy + 14), footer, font=font(20, kind), fill=MUTED)
    d.text((W - pad - 34, fy + 14), "FICTIONAL TEST DATA", font=font(20, "latin_bold"), fill="#b0bdb6", anchor="ra")

    path = os.path.join(OUT, filename)
    img.save(path, "PNG", optimize=True)
    print("saved:", filename, img.size)
    return path


SPECS = [
    dict(filename="sh_zh_wait.png", header="顾客评价", kind="cjk", rating=1,
         body="等了快一个小时才上菜，饿得不行了。"),
    dict(filename="sh_en_hygiene.png", header="Customer review", kind="latin", rating=1,
         body="Found a long hair in my soup. Absolutely disgusting."),
    dict(filename="sh_zh_hair.png", header="顾客评价", kind="cjk", rating=1,
         body="汤里有一根头发，恶心死了。"),
    dict(filename="sh_zh_env_price.png", header="顾客评价", kind="cjk", rating=2,
         body="店里太吵了，桌子也油腻腻的，价格还贵得离谱。"),
    dict(filename="sh_yue_taste.png", header="顧客評價", kind="cjk", rating=1,
         body="碗湯鹹到不得了，飲咗一啖就擺低。"),
    dict(filename="sh_fr_slow.png", header="Avis client", kind="latin", rating=1,
         body="Nous avons attendu 45 minutes avant d'être servis. Le serveur était désagréable."),
    dict(filename="sh_fr_price.png", header="Avis client", kind="latin", rating=2,
         body="Trop cher pour la quantité servie. Je ne reviendrai pas."),
]

if __name__ == "__main__":
    for spec in SPECS:
        shot(**spec)
