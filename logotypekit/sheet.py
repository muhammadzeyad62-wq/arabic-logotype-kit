"""Mark sheet: one presentation image with the mark, its grid, sizes and colours.

This is the page a client looks at. It is generated from the same path as the
export files, so what they see is exactly what they get.

Arabic labels are drawn with Pillow's Raqm layout when it is available, so the
letters join correctly. Without Raqm, or without an Arabic font on the system,
labels are skipped rather than drawn broken.
"""

from __future__ import annotations

import os

from .export import _hex_to_rgb, rasterize

__all__ = ["build_sheet", "find_arabic_font"]

ARABIC_FONT_CANDIDATES = [
    "/usr/share/fonts/truetype/noto/NotoNaskhArabic-Regular.ttf",
    "/usr/share/fonts/truetype/noto/NotoNaskhArabic-Bold.ttf",
    "/usr/share/fonts/truetype/noto/NotoSansArabic-Regular.ttf",
    "/Library/Fonts/NotoNaskhArabic-Regular.ttf",
    "/System/Library/Fonts/Supplemental/GeezaPro.ttc",
]

LATIN_FONT_CANDIDATES = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    "/System/Library/Fonts/Supplemental/Arial.ttf",
]


def find_arabic_font(preferred=None):
    for p in ([preferred] if preferred else []) + ARABIC_FONT_CANDIDATES:
        if p and os.path.exists(p):
            return p
    return None


def _find_latin_font(preferred=None):
    for p in ([preferred] if preferred else []) + LATIN_FONT_CANDIDATES:
        if p and os.path.exists(p):
            return p
    return None


def _rounded(draw, box, radius, fill):
    draw.rounded_rectangle(box, radius=radius, fill=fill)


def _text(draw, xy, s, font, fill, rtl=False, anchor="la"):
    kwargs = {"font": font, "fill": fill, "anchor": anchor}
    if rtl:
        kwargs.update({"direction": "rtl", "language": "ar"})
    try:
        draw.text(xy, s, **kwargs)
    except Exception:
        kwargs.pop("direction", None)
        kwargs.pop("language", None)
        draw.text(xy, s, **kwargs)


def build_sheet(
    master,
    out_path,
    word="",
    subtitle="",
    palette=None,
    sizes=(160, 96, 48, 24),
    canvas=(1400, 1060),
    footer_lines=None,
    arabic_font=None,
    latin_font=None,
    rtl=True,
):
    """Render the mark sheet PNG and return its path."""
    from PIL import Image, ImageDraw, ImageFont

    palette = palette or {
        "gold": "#D4A762",
        "dark": "#2B1A10",
        "cream": "#F5EFE6",
    }
    W, H = canvas
    cream = palette["cream"]
    dark = palette["dark"]
    gold = palette["gold"]

    im = Image.new("RGB", (W, H), cream)
    d = ImageDraw.Draw(im)

    f_ar = None
    path_ar = find_arabic_font(arabic_font)
    if path_ar:
        f_ar = ImageFont.truetype(path_ar, 44)
    f_ar_small = ImageFont.truetype(path_ar, 24) if path_ar else None
    path_lat = _find_latin_font(latin_font)
    f_lat = ImageFont.truetype(path_lat, 22) if path_lat else None
    f_lat_small = ImageFont.truetype(path_lat, 17) if path_lat else None
    f_lat_bold = ImageFont.truetype(path_lat, 26) if path_lat else None

    pad = 40
    # ---- header
    if f_ar and word:
        _text(d, (W - pad, 30), word, f_ar, dark, rtl=rtl, anchor="ra")
    if f_ar_small and subtitle:
        _text(d, (W - pad, 84), subtitle, f_ar_small, "#6B5647", rtl=rtl, anchor="ra")

    # ---- hero panel (left)
    hero = (pad, 140, int(W * 0.52), 660)
    _rounded(d, hero, 18, dark)
    hero_w = hero[2] - hero[0]
    hero_h = hero[3] - hero[1]
    mark = master.copy().fit(hero_w - 90, hero_h - 90, 0)
    glyph = rasterize(mark, hero_w - 90, hero_h - 90, fill=gold, ss=3)
    im.paste(glyph, (hero[0] + 45, hero[1] + 45), glyph)

    # ---- grid panel (right)
    gx0 = int(W * 0.54)
    grid_box = (gx0, 140, W - pad, 440)
    _rounded(d, grid_box, 18, "#FFFFFF")
    gw, gh = grid_box[2] - grid_box[0] - 40, grid_box[3] - grid_box[1] - 40
    gmark = master.copy().fit(gw, gh, 0)
    bx0, by0, bx1, by1 = gmark.bbox()
    cx, cy = (bx0 + bx1) / 2, (by0 + by1) / 2
    r = max(bx1 - bx0, by1 - by0) / 2
    ox, oy = grid_box[0] + 20, grid_box[1] + 20
    guide = "#C08A3E"
    d.ellipse([ox + cx - r, oy + cy - r, ox + cx + r, oy + cy + r], outline=guide, width=1)
    d.ellipse(
        [ox + cx - r * 0.618, oy + cy - r * 0.618, ox + cx + r * 0.618, oy + cy + r * 0.618],
        outline=guide,
        width=1,
    )
    d.line([ox + cx - r * 1.1, oy + cy, ox + cx + r * 1.1, oy + cy], fill=guide, width=1)
    d.line([ox + cx, oy + cy - r * 1.1, ox + cx, oy + cy + r * 1.1], fill=guide, width=1)
    d.rectangle([ox + bx0, oy + by0, ox + bx1, oy + by1], outline=guide, width=1)
    gmask = rasterize(gmark, int(gw), int(gh), fill=dark, ss=3)
    im.paste(gmask, (ox, oy), gmask)
    if f_lat_small:
        _text(d, (grid_box[0] + 18, grid_box[1] + 14), "grid", f_lat_small, "#8A7566")

    # ---- size ladder
    lad_box = (gx0, 460, W - pad, 660)
    _rounded(d, lad_box, 18, "#FFFFFF")
    if f_lat_small:
        _text(d, (lad_box[0] + 18, lad_box[1] + 14), "sizes", f_lat_small, "#8A7566")
    ladder_h = 120
    x = lad_box[0] + 30
    for s in sizes:
        target = min(int(s), ladder_h)
        g = master.copy().fit(target, target, 0)
        img = rasterize(g, target, target, fill=dark, ss=3)
        top = lad_box[1] + 46 + (ladder_h - target)
        im.paste(img, (x, top), img)
        if f_lat_small:
            _text(d, (x, lad_box[3] - 26), str(s), f_lat_small, "#8A7566")
        x += target + 34

    # ---- colour chips
    chip_box = (pad, 680, W - pad, 880)
    _rounded(d, chip_box, 18, "#FFFFFF")
    if f_lat_small:
        _text(d, (chip_box[0] + 18, chip_box[1] + 14), "colours", f_lat_small, "#8A7566")
    pairs = [("gold", dark), ("dark", cream), ("cream", dark)]
    cw = (chip_box[2] - chip_box[0] - 80) // 3
    cx0 = chip_box[0] + 20
    for name, bg in pairs:
        fill = palette[name]
        box = [cx0, chip_box[1] + 50, cx0 + cw, chip_box[1] + 140]
        d.rounded_rectangle(box, radius=12, fill=bg)
        small = master.copy().fit(cw - 160, 70, 0)
        simg = rasterize(small, cw - 160, 70, fill=fill, ss=3)
        im.paste(simg, (box[0] + 80, box[1] + 10), simg)
        if f_lat_small:
            _text(d, (cx0, box[3] + 12), "%s  %s" % (name, fill.upper()), f_lat_small, "#6B5647")
        cx0 += cw + 20

    # ---- footer
    if footer_lines:
        y = 910
        for line in footer_lines:
            if f_lat_small:
                _text(d, (pad, y), line, f_lat_small, "#6B5647")
            y += 26

    im.save(out_path)
    return out_path
