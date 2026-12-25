"""Command line entry point.

    python -m logotypekit trace   flat.png -o out/mark.svg
    python -m logotypekit build   examples/dar.json

Every subcommand reads or writes the same master path, so the SVG, the PNGs
and the print PDF can never disagree.
"""

from __future__ import annotations

import argparse
import json
import os
import sys

from . import export, grid, sheet, variants
from .svgpath import Path

DEFAULT_CANVAS = 1024


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------
def load_master(path, size=None, margin=None):
    """Load a master path from an SVG file and fit it to a square canvas."""
    from .svgpath import parse_path

    with open(path, "r", encoding="utf-8") as fh:
        text = fh.read()
    marker = "<path"
    idx = text.find(marker)
    if idx < 0:
        raise SystemExit("%s has no <path> element" % path)
    dstart = text.find('d="', idx)
    if dstart < 0:
        raise SystemExit("%s: first <path> has no d attribute" % path)
    dend = text.find('"', dstart + 3)
    p = Path(parse_path(text[dstart + 3 : dend]))
    if size:
        m = margin if margin is not None else round(size * 0.06)
        p.fit(size, size, m)
    return p


def _mkdir(path):
    os.makedirs(path, exist_ok=True)
    return path


# --------------------------------------------------------------------------
# subcommands
# --------------------------------------------------------------------------
def cmd_trace(args):
    from .trace import trace_png

    report = {}
    p = trace_png(
        args.input,
        threshold=args.threshold,
        invert=args.invert,
        min_area=args.min_area,
        tolerance=args.tolerance,
        corner_deg=args.corner,
        tension=args.tension,
        report=report,
    )
    if not p.subpaths:
        raise SystemExit("nothing traced: check the threshold or --invert")
    margin = args.margin if args.margin is not None else round(args.size * 0.06)
    p.fit(args.size, args.size, margin)
    _mkdir(os.path.dirname(os.path.abspath(args.out)))
    export.write_svg(
        p,
        args.out,
        args.size,
        args.size,
        fill=args.fill,
        background=args.background,
        title=args.title or os.path.basename(args.out),
    )
    if args.json:
        print(json.dumps({"out": args.out, "subpaths": p.subpath_count(), **report}, indent=2))
    else:
        print(
            "%s: %d contours -> %d subpaths, %d nodes, threshold %d"
            % (args.out, report["contours"], report["subpaths"], report["nodes"], report["threshold"])
        )
    return 0


def cmd_fontpath(args):
    from .fontpath import word_to_path

    p = word_to_path(
        args.text,
        args.font,
        direction=args.direction,
        script=args.script,
        language=args.language,
        tracking=args.tracking,
    )
    margin = args.margin if args.margin is not None else round(args.size * 0.08)
    p.fit(args.size, args.size, margin)
    _mkdir(os.path.dirname(os.path.abspath(args.out)))
    export.write_svg(p, args.out, args.size, args.size, fill=args.fill, background=args.background)
    print("%s: %d subpaths from %r" % (args.out, p.subpath_count(), args.text))
    return 0


def cmd_variants(args):
    p = load_master(args.master, args.size, args.margin)
    palette = json.loads(args.palette) if args.palette else None
    written = variants.write_colourways(p, args.outdir, args.size, args.size, palette=palette)
    for w in written:
        print(w)
    return 0


def cmd_grid(args):
    p = load_master(args.master, args.size, args.margin)
    _mkdir(os.path.dirname(os.path.abspath(args.out)))
    grid.write_grid(p, args.out, args.size, args.size, ink=args.ink, guide=args.guide, bg=args.background)
    print(args.out)
    return 0


def cmd_export(args):
    p = load_master(args.master, None, None)
    _mkdir(args.outdir)
    sizes = [int(s) for s in args.sizes.split(",")]
    for s in sizes:
        q = p.copy().fit(s, s, round(s * 0.06))
        out = os.path.join(args.outdir, "mark-%d.png" % s)
        export.write_png(q, out, s, s, fill=args.fill, background=args.background)
        print(out)
    return 0


def cmd_pdf(args):
    p = load_master(args.master, None, None)
    w_mm, h_mm = [float(v) for v in args.size_mm.split("x")]
    p.fit(w_mm * export.MM, h_mm * export.MM, args.margin_mm * export.MM)
    _mkdir(os.path.dirname(os.path.abspath(args.out)))
    export.write_pdf_mm(
        p, args.out, w_mm, h_mm, fill=args.fill, background=args.background, title=args.title
    )
    print(args.out)
    return 0


def cmd_sheet(args):
    p = load_master(args.master, None, None)
    palette = json.loads(args.palette) if args.palette else None
    sizes = [int(s) for s in args.sizes.split(",")]
    _mkdir(os.path.dirname(os.path.abspath(args.out)))
    sheet.build_sheet(
        p,
        args.out,
        word=args.word,
        subtitle=args.subtitle,
        palette=palette,
        sizes=sizes,
        arabic_font=args.arabic_font,
        footer_lines=args.footer.split("|") if args.footer else None,
    )
    print(args.out)
    return 0


def cmd_build(args):
    """Run a whole job from a JSON config (see examples/dar.json)."""
    with open(args.config, "r", encoding="utf-8") as fh:
        cfg = json.load(fh)

    outdir = cfg.get("outdir", "out")
    _mkdir(outdir)
    canvas = cfg.get("canvas", DEFAULT_CANVAS)
    margin = cfg.get("margin", round(canvas * 0.06))
    palette = cfg.get("palette")
    fill = cfg.get("fill", "#000000")

    src = cfg.get("source", {})
    if src.get("kind") == "png":
        from .trace import trace_png

        report = {}
        master = trace_png(
            src["path"],
            threshold=src.get("threshold"),
            invert=src.get("invert", False),
            min_area=src.get("min_area", 40),
            tolerance=src.get("tolerance", 1.2),
            corner_deg=src.get("corner", 48),
            report=report,
        )
        print("traced %s: %d subpaths, %d nodes" % (src["path"], report["subpaths"], report["nodes"]))
    else:
        master = load_master(src["path"], canvas, margin)

    master.fit(canvas, canvas, margin)

    made = []
    made.append(export.write_svg(master, os.path.join(outdir, "mark.svg"), canvas, canvas, fill=fill))

    if cfg.get("grid", True):
        made.append(
            grid.write_grid(
                master,
                os.path.join(outdir, "mark-grid.svg"),
                canvas,
                canvas,
                ink=fill,
                guide=cfg.get("guide", "#C08A3E"),
            )
        )

    if palette:
        made += variants.write_colourways(master, os.path.join(outdir, "colourways"), canvas, canvas, palette=palette)

    for s in cfg.get("sizes", []):
        q = master.copy().fit(int(s), int(s), round(int(s) * 0.06))
        made.append(export.write_png(q, os.path.join(outdir, "mark-%d.png" % int(s)), int(s), int(s), fill=fill))

    for w_mm in cfg.get("print_mm", []):
        q = master.copy()
        q.fit(w_mm * export.MM, w_mm * export.MM, 0)
        made.append(
            export.write_pdf_mm(
                q,
                os.path.join(outdir, "mark-print-%gmm.pdf" % w_mm),
                w_mm,
                w_mm,
                fill=fill,
                title=cfg.get("word") or "logotype",
            )
        )

    if cfg.get("sheet"):
        made.append(
            sheet.build_sheet(
                master,
                os.path.join(outdir, "mark-sheet.png"),
                word=cfg.get("word", ""),
                subtitle=cfg.get("subtitle", ""),
                palette=palette,
                sizes=cfg.get("sheet_sizes", [160, 96, 48, 24]),
                footer_lines=cfg.get("sheet_footer"),
            )
        )

    print("\n".join(made))
    return 0


# --------------------------------------------------------------------------
def build_parser():
    ap = argparse.ArgumentParser(
        prog="logotype",
        description="Arabic word to vector logotype: trace, clean, grid, colourways, exports.",
    )
    sub = ap.add_subparsers(dest="cmd", required=True)

    t = sub.add_parser("trace", help="trace a flat black-on-white PNG into one clean SVG path")
    t.add_argument("input")
    t.add_argument("-o", "--out", required=True)
    t.add_argument("--size", type=int, default=DEFAULT_CANVAS)
    t.add_argument("--margin", type=int)
    t.add_argument("--threshold", type=int, help="ink/paper cut-off (default: Otsu)")
    t.add_argument("--invert", action="store_true", help="ink is light on a dark background")
    t.add_argument("--min-area", type=int, default=40, help="drop blobs smaller than this many pixels")
    t.add_argument("--tolerance", type=float, default=1.2, help="simplification, in pixels")
    t.add_argument("--corner", type=float, default=48.0, help="corner threshold in degrees")
    t.add_argument("--tension", type=float, default=1.0)
    t.add_argument("--fill", default="#000000")
    t.add_argument("--background")
    t.add_argument("--title")
    t.add_argument("--json", action="store_true")
    t.set_defaults(func=cmd_trace)

    f = sub.add_parser("fontpath", help="shape a word in a font and outline it")
    f.add_argument("text")
    f.add_argument("--font", required=True)
    f.add_argument("-o", "--out", required=True)
    f.add_argument("--size", type=int, default=DEFAULT_CANVAS)
    f.add_argument("--margin", type=int)
    f.add_argument("--direction", default="rtl")
    f.add_argument("--script", default="Arab")
    f.add_argument("--language", default="ar")
    f.add_argument("--tracking", type=float, default=0.0)
    f.add_argument("--fill", default="#000000")
    f.add_argument("--background")
    f.set_defaults(func=cmd_fontpath)

    v = sub.add_parser("variants", help="write the approved colourways")
    v.add_argument("master")
    v.add_argument("--outdir", default="out/colourways")
    v.add_argument("--size", type=int, default=DEFAULT_CANVAS)
    v.add_argument("--margin", type=int)
    v.add_argument("--palette", help='JSON, e.g. {"gold":"#D4A762"}')
    v.set_defaults(func=cmd_variants)

    g = sub.add_parser("grid", help="write the construction grid")
    g.add_argument("master")
    g.add_argument("-o", "--out", default="out/mark-grid.svg")
    g.add_argument("--size", type=int, default=DEFAULT_CANVAS)
    g.add_argument("--margin", type=int)
    g.add_argument("--ink", default="#2B1A10")
    g.add_argument("--guide", default="#C08A3E")
    g.add_argument("--background")
    g.set_defaults(func=cmd_grid)

    e = sub.add_parser("export", help="write PNGs at the given sizes")
    e.add_argument("master")
    e.add_argument("--sizes", default="1024,512,128,32")
    e.add_argument("--outdir", default="out/png")
    e.add_argument("--fill", default="#000000")
    e.add_argument("--background")
    e.set_defaults(func=cmd_export)

    p_ = sub.add_parser("pdf", help="write a one-page print PDF")
    p_.add_argument("master")
    p_.add_argument("-o", "--out", default="out/mark-print.pdf")
    p_.add_argument("--size-mm", default="120x120")
    p_.add_argument("--margin-mm", type=float, default=8.0)
    p_.add_argument("--fill", default="#000000")
    p_.add_argument("--background")
    p_.add_argument("--title")
    p_.set_defaults(func=cmd_pdf)

    s = sub.add_parser("sheet", help="write the presentation mark sheet PNG")
    s.add_argument("master")
    s.add_argument("-o", "--out", default="out/mark-sheet.png")
    s.add_argument("--word", default="")
    s.add_argument("--subtitle", default="")
    s.add_argument("--palette")
    s.add_argument("--sizes", default="160,96,48,24")
    s.add_argument("--arabic-font")
    s.add_argument("--footer")
    s.set_defaults(func=cmd_sheet)

    b = sub.add_parser("build", help="run a whole job from a JSON config")
    b.add_argument("config")
    b.set_defaults(func=cmd_build)

    return ap


def main(argv=None):
    ap = build_parser()
    args = ap.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
