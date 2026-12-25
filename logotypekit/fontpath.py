"""Text to paths: turn a word set in a font into an SVG outline.

This is the other way into the pipeline. Tracing (trace.py) starts from a
drawing or a rendered image; this module starts from a real typeface, which is
what you want when the word already has a good skeleton in a font and the job
is to refine it, not to draw it from nothing.

Arabic is cursive: letters change shape by position and join their neighbours,
so the text must be shaped before its glyphs are outlined. Shaping uses
HarfBuzz (uharfbuzz); outlines come from fontTools. Without uharfbuzz this
module refuses to run rather than quietly placing isolated glyphs in the wrong
order, which is the classic way an Arabic logo comes out wrong.

Output is the same Path object the rest of the pipeline uses, so a shaped word
can be fitted, put on a grid and exported exactly like a traced mark.
"""

from __future__ import annotations

from .svgpath import Path

__all__ = ["word_to_path", "available", "shaping_available"]


def shaping_available():
    try:
        import uharfbuzz  # noqa: F401

        return True
    except Exception:
        return False


available = shaping_available


def word_to_path(
    text,
    font_path,
    font_index=0,
    direction="rtl",
    script="Arab",
    language="ar",
    upem_scale=None,
    tracking=0.0,
):
    """Shape `text` and return a Path of its outlines (font units, y down).

    upem_scale: scale so that the font's em square becomes this many units.
                Default None keeps font units.
    tracking:   extra advance between shaped clusters, in font units.
    """
    if not shaping_available():
        raise RuntimeError(
            "Arabic shaping needs uharfbuzz: pip install uharfbuzz "
            "(see requirements.txt)"
        )

    import uharfbuzz as hb
    from fontTools.pens.svgPathPen import SVGPathPen
    from fontTools.ttLib import TTFont

    with open(font_path, "rb") as fh:
        data = fh.read()

    face = hb.Face(data, font_index)
    font = hb.Font(face)
    buf = hb.Buffer()
    buf.add_str(text)
    buf.direction = direction
    buf.script = script
    buf.language = language
    hb.shape(font, buf, {"kern": True, "liga": True, "calt": True})

    tt = TTFont(font_path, fontNumber=font_index)
    glyph_set = tt.getGlyphSet()
    order = tt.getGlyphOrder()
    upem = tt["head"].unitsPerEm
    scale = (upem_scale / upem) if upem_scale else 1.0

    subpaths = []
    pen_x = 0.0
    for info, pos in zip(buf.glyph_infos, buf.glyph_positions):
        if info.codepoint < len(order):
            name = order[info.codepoint]
            spen = SVGPathPen(glyph_set, ntos=lambda v: repr(float(v)))
            glyph_set[name].draw(spen)
            d = spen.getCommands()
            if d:
                glyph = Path.from_d(d)
                # font space is y up; flip to y down, offset to the pen position
                glyph.transform(1, 0, 0, -1, 0, 0)
                glyph.transform(scale, 0, 0, scale, (pen_x + pos.x_offset) * scale, -pos.y_offset * scale)
                subpaths.extend(glyph.subpaths)
        pen_x += pos.x_advance + tracking

    return Path(subpaths)
