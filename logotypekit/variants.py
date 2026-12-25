"""Colourways: the same outline in every approved colour pairing.

A logotype is delivered as a small set of approved versions (positive,
negative, one-colour, greyscale). Because every version comes from one master
path, they can never drift apart.
"""

from __future__ import annotations

from .export import svg_text

__all__ = ["DEFAULT_PALETTE", "colourways", "write_colourways"]

# The sample palette used by the "دار" mark. Replace it with your own.
DEFAULT_PALETTE = {
    "gold": "#D4A762",
    "dark": "#2B1A10",
    "cream": "#F5EFE6",
    "white": "#FFFFFF",
    "black": "#000000",
}

# name -> (fill, background). background None means transparent.
DEFAULT_SET = {
    "gold-on-dark": ("gold", "dark"),
    "dark-on-cream": ("dark", "cream"),
    "cream-on-dark": ("cream", "dark"),
    "black-on-white": ("black", "white"),
    "white-on-transparent": ("white", None),
    "black-on-transparent": ("black", None),
}


def _resolve(value, palette):
    if value is None:
        return None
    if value.startswith("#"):
        return value
    if value not in palette:
        raise KeyError("colour %r is not in the palette" % value)
    return palette[value]


def colourways(master, width, height, palette=None, pairs=None):
    """Return an ordered dict of name -> SVG document string."""
    palette = dict(DEFAULT_PALETTE, **(palette or {}))
    pairs = pairs or DEFAULT_SET
    out = {}
    for name, (fill, bg) in pairs.items():
        out[name] = svg_text(
            master,
            width,
            height,
            fill=_resolve(fill, palette),
            background=_resolve(bg, palette),
            title="logotype %s" % name,
        )
    return out


def write_colourways(master, out_dir, width, height, palette=None, pairs=None, prefix="mark"):
    import os

    os.makedirs(out_dir, exist_ok=True)
    written = []
    for name, svg in colourways(master, width, height, palette, pairs).items():
        path = os.path.join(out_dir, "%s-%s.svg" % (prefix, name))
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(svg)
        written.append(path)
    return written
