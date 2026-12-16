"""Lukis chip (tag) dan sarikata sebagai PNG lut sinar."""
import os, re
from PIL import Image, ImageDraw, ImageFont
from vs_config import hex_to_rgb

FONT_DIRS = ["/usr/share/fonts/truetype/google-fonts", "/usr/share/fonts/truetype/dejavu",
             "C:/Windows/Fonts", "/System/Library/Fonts", "/Library/Fonts"]
FONT_BOLD = ["Poppins-Bold.ttf", "Montserrat-Bold.ttf", "Arial Bold.ttf", "arialbd.ttf", "DejaVuSans-Bold.ttf"]
FONT_MED = ["Poppins-Medium.ttf", "Montserrat-Medium.ttf", "Arial.ttf", "arial.ttf", "DejaVuSans.ttf"]

def _font(names, size):
    root = os.path.dirname(os.path.abspath(__file__))
    for d in [root, os.path.join(root, "fonts")] + FONT_DIRS:
        for n in names:
            p = os.path.join(d, n)
            if os.path.exists(p):
                return ImageFont.truetype(p, size)
    return ImageFont.load_default()

_tmp = ImageDraw.Draw(Image.new("RGBA", (10, 10)))

def _is_hl(word, style):
    w = re.sub(r"[^\w]", "", word.lower())
    for h in style["highlight_words"]:
        if w == re.sub(r"[^\w]", "", h.lower().replace(" ", "")):
            return True
    return False

def parse_marked(text):
    """'DEPAN *SULAM* LOGO' -> [('DEPAN ',False),('SULAM',True),(' LOGO',False)]"""
    parts, hl = [], False
    for chunk in text.split("*"):
        if chunk:
            parts.append((chunk, hl))
        hl = not hl
    return parts

def make_chip(path, text, style):
    c = style["chip"]; acc = hex_to_rgb(style["accent"]); f = _font(FONT_BOLD, c["size"])
    parts = parse_marked(text)
    # auto-highlight perkataan dalam senarai
    segs = []
    for t, hl in parts:
        for tok in re.split(r"(\s+)", t):
            if tok:
                segs.append((tok, hl or (tok.strip() != "" and _is_hl(tok, style))))
    tw = sum(_tmp.textlength(t, font=f) for t, _ in segs)
    W = int(tw) + 120; H = int(c["size"] * 2.0)
    im = Image.new("RGBA", (W + 40, H + 40), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle([20, 24, 20 + W, 24 + H], radius=H // 2, fill=(0, 0, 0, 140))
    d.ellipse([50, 20 + H / 2 - 4, 66, 20 + H / 2 + 12], fill=acc)
    x = 86
    for t, hl in segs:
        d.text((x, 24 + H / 2), t, font=f, fill=acc if hl else (255, 255, 255), anchor="lm")
        x += _tmp.textlength(t, font=f)
    im.save(path)
    return im.size

def make_caption(path, words, style):
    c = style["caption"]; acc = hex_to_rgb(style["accent"]); size = c["size"]
    while True:
        f = _font(FONT_MED, size)
        sp = _tmp.textlength(" ", font=f)
        ws = [_tmp.textlength(w, font=f) for w in words]
        tot = sum(ws) + sp * (len(words) - 1)
        if tot < 900 or size < 30:
            break
        size -= 4
    W = int(tot) + 80; H = int(size * 1.9)
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im); x = 40
    for w, wl in zip(words, ws):
        hl = _is_hl(w, style)
        d.text((x, H / 2 - 6), w, font=f, fill=acc if hl else (255, 255, 255), anchor="lm",
               stroke_width=4, stroke_fill=(0, 0, 0, 235))
        if hl:
            d.rounded_rectangle([x, H / 2 + size * 0.55, x + wl, H / 2 + size * 0.55 + 7], radius=3, fill=acc)
        x += wl + sp
    im.save(path)
    return im.size
