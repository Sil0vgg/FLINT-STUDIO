"""Generates FLINT's icons and installer artwork. Run: python tools/make_assets.py (needs Pillow)."""
import os
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS = os.path.join(ROOT, "flint", "assets")
INSTALLER = os.path.join(ROOT, "installer")
BG, SURF, BORDER, ACC, ACC_HI, DIM, SPARK = "#101114", "#17191E", "#2A2D34", "#6B8AB8", "#9DB6D8", "#9298A2", "#E8D8A8"
S = 1024     # draw large, downsample for crisp edges


def rounded(d, box, r, fill, outline=None, width=0):
    d.rounded_rectangle(box, r, fill=fill, outline=outline, width=width)


def draw_mark(d, x, y, size, color=ACC, spark=True):
    """The FLINT mark: a faceted 'F' with a chipped corner and a spark."""
    u = size / 100.0
    P = lambda *pts: [(x + a * u, y + b * u) for a, b in pts]
    d.polygon(P((22, 14), (74, 14), (82, 24), (82, 32), (40, 32), (40, 46), (70, 46), (70, 58), (40, 58),
                (40, 86), (22, 86)), fill=color)                              # F body, chipped top-right
    d.polygon(P((40, 32), (82, 32), (76, 40), (40, 40)), fill=ACC_HI)         # lit facet on the top arm
    if spark:
        cx, cy, r = x + 80 * u, y + 20 * u, 9 * u
        d.polygon([(cx, cy - r), (cx + r * .45, cy - r * .45), (cx + r, cy), (cx + r * .45, cy + r * .45),
                   (cx, cy + r), (cx - r * .45, cy + r * .45), (cx - r, cy), (cx - r * .45, cy - r * .45)], fill=SPARK)


def app_icon():
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    rounded(d, (40, 40, S - 40, S - 40), 210, BG, BORDER, 14)
    rounded(d, (70, 70, S - 70, S - 70), 185, SURF)
    draw_mark(d, 150, 150, 724)
    return im


def file_icon():
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    x0, y0, x1, y1, fold = 170, 70, 854, 954, 210
    d.polygon([(x0, y0 + 40), (x0 + 40, y0), (x1 - fold, y0), (x1, y0 + fold), (x1, y1 - 40), (x1 - 40, y1), (x0 + 40, y1), (x0, y1 - 40)], fill=SURF, outline=BORDER)
    d.polygon([(x1 - fold, y0), (x1, y0 + fold), (x1 - fold, y0 + fold)], fill=BORDER)
    draw_mark(d, 262, 190, 420, spark=False)
    for i, w in enumerate((420, 300, 360)):                                  # code lines
        yy = 640 + i * 78
        rounded(d, (262, yy, 262 + w, yy + 34), 17, "#3A4150" if i != 1 else ACC)
    rounded(d, (170, 880, 854, 954), 36, ACC)
    return im


def save_ico(im, name, sizes=(16, 24, 32, 48, 64, 128, 256)):
    im.resize((256, 256), Image.LANCZOS).save(os.path.join(ASSETS, name), format="ICO", sizes=[(s, s) for s in sizes])


def font(size):
    for f in ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "C:/Windows/Fonts/segoeuib.ttf"):
        if os.path.exists(f): return ImageFont.truetype(f, size)
    return ImageFont.load_default()


def wizard():
    W, H = 164 * 3, 314 * 3
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
    for i in range(H):                                                        # subtle vertical depth
        c = 16 + int(10 * i / H)
        d.line([(0, i), (W, i)], fill=(c, c + 1, c + 4))
    mark = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    draw_mark(ImageDraw.Draw(mark), 0, 0, S)
    mark = mark.resize((300, 300), Image.LANCZOS)
    im.paste(mark, ((W - 300) // 2, 190), mark)
    f = font(88)
    d.text((W // 2, 560), "FLINT", font=f, fill="#F1F3F5", anchor="mm")
    d.text((W // 2, 650), "Programming language\n& Studio IDE", font=font(30), fill=DIM, anchor="ma", align="center")
    d.rectangle((0, H - 8, W, H), fill=ACC)
    im.resize((164, 314), Image.LANCZOS).save(os.path.join(INSTALLER, "wizard.bmp"))
    sm = Image.new("RGB", (55, 55), SURF)
    m2 = app_icon().resize((55, 55), Image.LANCZOS)
    sm.paste(m2, (0, 0), m2)
    sm.save(os.path.join(INSTALLER, "wizard_small.bmp"))


if __name__ == "__main__":
    a, f = app_icon(), file_icon()
    save_ico(a, "flint.ico"); save_ico(f, "flint-file.ico")
    a.resize((256, 256), Image.LANCZOS).save(os.path.join(ASSETS, "flint.png"))
    f.resize((256, 256), Image.LANCZOS).save(os.path.join(ASSETS, "flint-file.png"))
    wizard()
    print("assets written")
