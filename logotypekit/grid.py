"""Construction grid: the geometry a mark was built on, drawn as a guide layer.

The grid is generated from the mark's own bounding box, so it always fits the
word it belongs to: outer circle on the mark's widest dimension, golden-ratio
inner circle, centre crosshair, baseline and ascender lines, and the box
diagonals used to line up the letters.
"""

from __future__ import annotations

from .export import _esc, _num

__all__ = ["grid_svg", "write_grid"]

PHI = 0.6180339887


def grid_svg(
    master,
    width,
    height,
    ink="#2B1A10",
    guide="#C08A3E",
    bg=None,
    show_mark=True,
    label=None,
):
    """Return an SVG document: the mark over its construction geometry."""
    x0, y0, x1, y1 = master.bbox()
    cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
    r = max(x1 - x0, y1 - y0) / 2.0
    ri = r * PHI

    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="%s" height="%s" '
        'viewBox="0 0 %s %s" shape-rendering="geometricPrecision">'
        % (_num(width), _num(height), _num(width), _num(height))
    ]
    if label:
        parts.append("<title>%s</title>" % _esc(label))
    if bg:
        parts.append(
            '<rect x="0" y="0" width="%s" height="%s" fill="%s"/>'
            % (_num(width), _num(height), bg)
        )

    g = ['<g fill="none" stroke="%s" stroke-width="1.2" opacity="0.55">' % guide]
    # construction circles
    g.append('<circle cx="%s" cy="%s" r="%s"/>' % (_num(cx), _num(cy), _num(r)))
    g.append('<circle cx="%s" cy="%s" r="%s"/>' % (_num(cx), _num(cy), _num(ri)))
    # centre crosshair
    g.append(
        '<path d="M%s %s H%s M%s %s V%s"/>'
        % (
            _num(cx - r * 1.12),
            _num(cy),
            _num(cx + r * 1.12),
            _num(cx),
            _num(cy - r * 1.12),
            _num(cy + r * 1.12),
        )
    )
    # bounding box, dashed
    g.append(
        '<rect x="%s" y="%s" width="%s" height="%s" stroke-dasharray="6 6"/>'
        % (_num(x0), _num(y0), _num(x1 - x0), _num(y1 - y0))
    )
    # baseline / ascender lines
    g.append(
        '<path d="M%s %s H%s M%s %s H%s" stroke-dasharray="3 7"/>'
        % (_num(x0), _num(y1), _num(x1), _num(x0), _num(y0), _num(x1))
    )
    # box diagonals
    g.append(
        '<path d="M%s %s L%s %s M%s %s L%s %s" stroke-dasharray="2 8"/>'
        % (
            _num(x0),
            _num(y0),
            _num(x1),
            _num(y1),
            _num(x1),
            _num(y0),
            _num(x0),
            _num(y1),
        )
    )
    g.append("</g>")
    parts.extend(g)

    if show_mark:
        parts.append(
            '<path d="%s" fill="%s" fill-rule="evenodd"/>'
            % (master.to_d(3), ink)
        )
    parts.append("</svg>")
    return "\n".join(parts)


def write_grid(master, out_path, width, height, **kwargs):
    with open(out_path, "w", encoding="utf-8") as fh:
        fh.write(grid_svg(master, width, height, **kwargs))
    return out_path
