"""Build every brand file from the masters and the tokens.

    python brand/scripts/build.py            # write brand/dist and brand/tokens/tokens.css
    python brand/scripts/build.py --sync     # also copy the files the sites and the desk use

Inputs: brand/sources/*-halftone.png (the halftone figures exactly as drawn on the
design canvas; each is read back as a grid of dots and written out as vector circles),
brand/masters/*.svg (one drawing per brand, filled with currentColor; flat marks),
brand/tokens/tokens.json, brand/fonts/oswald-latin-300-normal.woff (OFL; used only to
outline the wordmarks, so no font is needed to show them).

Needs: Python 3.11+, cairosvg, numpy, pillow, fonttools.
"""
from __future__ import annotations

import io
import json
import math
import re
import shutil
import sys
from pathlib import Path

import cairosvg
import numpy as np
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from PIL import Image, ImageFilter

BRAND = Path(__file__).resolve().parents[1]
REPO = BRAND.parent
DIST = BRAND / "dist"
TOKENS = json.loads((BRAND / "tokens" / "tokens.json").read_text())
FONT = BRAND / "fonts" / "oswald-latin-300-normal.woff"

C = {k: v["value"] for k, v in TOKENS["colour"].items()}
ACCENT = {k: v["night"] for k, v in TOKENS["accent"].items()}

BRANDS = {
    # name: (master for large sizes, master for small sizes, wordmark, tagline for the share card)
    "kzai": ("kzai", "kzai-compact", "KZAI", "From individual decisions to collective behaviour."),
    "kirke": ("kirke", "kirke", "KIRKE", "Real markets.\nSimulated investors.\nBehavioural finance."),
    "tiresias": ("tiresias", "tiresias", "TIRESIAS", "The seer."),
}

VIEW = 1024
DISC_R = 512
DOT_FIELD_R = 488  # dots stay inside this radius, leaving a dark rim inside the hairline


def master_path(name: str) -> str:
    s = (BRAND / "masters" / f"{name}.svg").read_text()
    return re.search(r'\sd="([^"]+)"', s).group(1)


def figure_mask(name: str, size: int = VIEW) -> np.ndarray:
    """The drawing as a 0..1 coverage array, white figure on black."""
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {VIEW} {VIEW}" width="{size}" height="{size}">'
           f'<rect width="{VIEW}" height="{VIEW}" fill="#000"/>'
           f'<path fill="#fff" fill-rule="evenodd" d="{master_path(name)}"/></svg>')
    png = cairosvg.svg2png(bytestring=svg.encode())
    return np.asarray(Image.open(io.BytesIO(png)).convert("L"), dtype=np.float32) / 255.0


HALFTONE_FIT = 0.96  # the figure fills 96% of the disc, as on the canvas


def _grid(alpha: np.ndarray, axis: int) -> tuple[float, float]:
    """Pitch and phase of the dot grid along one axis, from the coverage profile."""
    s = alpha.sum(axis)
    s = s - s.mean()
    n = np.arange(len(s))
    spec = np.abs(np.fft.rfft(s))
    freq = np.fft.rfftfreq(len(s))
    k = int(np.argmax(spec[20:])) + 20
    best = (0.0, 1 / freq[k], 0.0)
    for p in np.arange(1 / freq[k] - 1, 1 / freq[k] + 1, 0.005):
        z = (s * np.exp(-2j * np.pi * n / p)).sum()
        if abs(z) > best[0]:
            best = (abs(z), p, float(np.angle(z)))
    _, pitch, phase = best
    return pitch, (-phase / (2 * np.pi) * pitch) % pitch


def canvas_figure(brand: str, colour: str) -> str:
    """The canvas halftone at its own size (1200 square), no disc and no fit: for heroes."""
    im = Image.open(BRAND / "sources" / f"{brand}-halftone.png")
    w, h = im.size
    keep = VIEW * HALFTONE_FIT / max(w, h)
    off = (VIEW - max(w, h) * keep) / 2
    dots = "".join(
        f'<circle cx="{(x - off) / keep:.1f}" cy="{(y - off) / keep:.1f}" r="{r / keep:.2f}"/>' for x, y, r in canvas_dots(brand, clip=False)
    )
    return svg_doc(f'<g fill="{colour}">{dots}</g>', f"{brand} halftone", f"0 0 {w} {h}")


def canvas_dots(brand: str, clip: bool = True) -> list[tuple[float, float, float]]:
    """The canvas halftone as circles in the 1024 medallion space.

    Each grid cell's coverage becomes one circle of the same area, centred on the cell,
    so the vector file reproduces the canvas picture dot for dot.
    """
    im = Image.open(BRAND / "sources" / f"{brand}-halftone.png").convert("RGBA")
    alpha = np.asarray(im, dtype=np.float32)[:, :, 3] / 255.0
    h, w = alpha.shape
    px, ox = _grid(alpha, 0)
    py, oy = _grid(alpha, 1)
    pitch = (px + py) / 2
    scale = VIEW * HALFTONE_FIT / max(w, h)
    off = (VIEW - max(w, h) * scale) / 2
    dots = []
    for cy in np.arange(oy, h, pitch):
        for cx in np.arange(ox, w, pitch):
            y0, y1 = int(round(cy - pitch / 2)), int(round(cy + pitch / 2))
            x0, x1 = int(round(cx - pitch / 2)), int(round(cx + pitch / 2))
            cover = float(alpha[max(0, y0):y1, max(0, x0):x1].sum())
            if cover < 0.8:
                continue
            r = min(math.sqrt(cover / math.pi), pitch * 0.62)
            x, y = off + cx * scale, off + cy * scale
            if clip and math.hypot(x - DISC_R, y - DISC_R) > DOT_FIELD_R:
                continue
            dots.append((x, y, r * scale))
    return dots


def halftone_dots(name: str, cells: int = 84) -> list[tuple[float, float, float]]:
    """Dots on a square grid; each dot's area follows the drawing's local coverage.

    Kept for drawings that have no canvas halftone; the three brands use canvas_dots.

    The mask is blurred by about half a cell first, so the drawing's inner lines come out
    as smaller dots (the shading) instead of vanishing between grid points.
    """
    pitch = VIEW / cells
    mask = figure_mask(name)
    img = Image.fromarray((mask * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(pitch * 0.42))
    blurred = np.asarray(img, dtype=np.float32) / 255.0
    dots = []
    for j in range(cells):
        for i in range(cells):
            x = (i + 0.5) * pitch
            y = (j + 0.5) * pitch
            if math.hypot(x - DISC_R, y - DISC_R) > DOT_FIELD_R:
                continue
            v = float(blurred[min(VIEW - 1, int(y)), min(VIEW - 1, int(x))])
            r = pitch * 0.56 * math.sqrt(v)
            if r < pitch * 0.12:
                continue
            dots.append((x, y, min(r, pitch * 0.56)))
    return dots


def svg_doc(body: str, title: str, view: str = f"0 0 {VIEW} {VIEW}") -> str:
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{view}" role="img"><title>{title}</title>{body}</svg>\n'


_DOTS: dict[str, list[tuple[float, float, float]]] = {}


def medallion(name: str, dot: str, ground: str | None, ring: str | None) -> str:
    brand = name.split("-")[0]
    if brand not in _DOTS:
        _DOTS[brand] = canvas_dots(brand) if (BRAND / "sources" / f"{brand}-halftone.png").exists() else halftone_dots(name)
    dots = "".join(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r:.2f}"/>' for x, y, r in _DOTS[brand])
    disc = f'<circle cx="512" cy="512" r="512" fill="{ground}"/>' if ground else ""
    # 1px bone hairline at 260px on the canvas, so about 4 units here
    hair = f'<circle cx="512" cy="512" r="508" fill="none" stroke="{ring}" stroke-width="4"/>' if ring else ""
    return f'{disc}<g fill="{dot}">{dots}</g>{hair}'


def flat_mark(name: str, figure: str, ground: str) -> str:
    return (f'<clipPath id="m"><circle cx="512" cy="512" r="512"/></clipPath><g clip-path="url(#m)">'
            f'<rect width="1024" height="1024" fill="{ground}"/>'
            f'<path fill="{figure}" fill-rule="evenodd" d="{master_path(name)}"/></g>')


# Wordmarks: Oswald 300, outlined, tracked.
_font = TTFont(str(FONT))
_glyphs = _font.getGlyphSet()
_cmap = _font.getBestCmap()
_upm = _font["head"].unitsPerEm
_cap = _font["OS/2"].sCapHeight or 700


def outline_text(text: str, size: float, tracking_em: float, x0: float = 0, baseline: float = 0) -> tuple[str, float]:
    """SVG path data for text set at `size`, and its advance width (without the last tracking)."""
    scale = size / _upm
    x = x0
    parts = []
    for i, ch in enumerate(text):
        gname = _cmap.get(ord(ch))
        if gname is None:
            raise ValueError(f"no glyph for {ch!r}")
        pen = SVGPathPen(_glyphs)
        _glyphs[gname].draw(TransformPen(pen, (scale, 0, 0, -scale, x, baseline)))
        parts.append(pen.getCommands())
        x += _glyphs[gname].width * scale
        if i < len(text) - 1:
            x += tracking_em * size
    return " ".join(p for p in parts if p), x - x0


def wordmark(text: str, colour: str = "currentColor") -> str:
    size = 100.0
    cap = _cap * size / _upm
    d, w = outline_text(text, size, 0.22, 0, cap)
    return svg_doc(f'<path fill="{colour}" d="{d}"/>', text, f"0 0 {w:.1f} {cap:.1f}")


def lockup(brand: str, ink: str, halftone: bool) -> str:
    big, small, word, _ = BRANDS[brand]
    mark = medallion(big, C["bone"], C["ground"], C["bone"]) if halftone else flat_mark(big, C["ink"], C["paper"])
    size = 300.0
    cap = _cap * size / _upm
    d, w = outline_text(word, size, 0.22, 1024 + 180, 512 + cap / 2)
    width = 1024 + 180 + w
    return svg_doc(f'{mark}<path fill="{ink}" d="{d}"/>', word, f"0 0 {width:.1f} 1024")


def share_card(brand: str) -> str:
    big, _, word, tag = BRANDS[brand]
    W, H = 1200, 630
    s = 430 / VIEW
    med = medallion(big, C["bone"], C["ground"], C["bone"])
    lines = tag.split("\n")
    top = 50 if len(lines) > 1 else 0  # a tagline of several lines lifts the wordmark to stay centred
    wd, _ = outline_text(word, 120, 0.22, 80, 300 - top)
    if len(lines) > 1:
        td = "".join(outline_text(line.upper(), 34, 0.04, 82, 330 + 50 * i)[0] for i, line in enumerate(lines))
        rule_y = 480
    else:
        td, _ = outline_text(tag.upper() if len(tag) < 40 else tag, 34 if len(tag) < 40 else 30, 0.04, 82, 380)
        rule_y = 430
    rule = f'<rect x="80" y="{rule_y}" width="120" height="4" fill="{ACCENT[brand]}"/>'
    body = (f'<rect width="{W}" height="{H}" fill="{C["ground"]}"/>'
            f'<g transform="translate(700 100) scale({s:.4f})">{med}</g>'
            f'<path fill="{C["bone"]}" d="{wd}"/><path fill="rgba(242,233,216,0.7)" d="{td}"/>{rule}')
    return svg_doc(body, word, f"0 0 {W} {H}")


def png(svg: str, out: Path, size: int, height: int | None = None) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    cairosvg.svg2png(bytestring=svg.encode(), write_to=str(out), output_width=size, output_height=height or size)


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def tokens_css() -> str:
    lines = ["/* Generated by brand/scripts/build.py from tokens.json. Do not edit by hand. */", ":root {"]
    for k, v in C.items():
        lines.append(f"  --brand-{k}: {v};")
    for k, v in TOKENS["accent"].items():
        lines.append(f"  --brand-{k}: {v['night']};")
        lines.append(f"  --brand-{k}-light: {v['light']};")
    for k, v in TOKENS["archetype"].items():
        if k.startswith("$"):
            continue
        lines.append(f"  --arch-{k.replace('_', '-')}: {v['night']};")
        lines.append(f"  --arch-{k.replace('_', '-')}-light: {v['light']};")
    lines.append("  --font-display-v2: 'Oswald Variable', Oswald, 'Arial Narrow', sans-serif;")
    lines.append("  --font-sans-v2: 'Mona Sans Variable', 'Mona Sans', ui-sans-serif, system-ui, sans-serif;")
    lines.append("  --font-mono-v2: 'IBM Plex Mono', ui-monospace, monospace;")
    lines.append("}")
    return "\n".join(lines) + "\n"


def build() -> list[Path]:
    if DIST.exists():
        shutil.rmtree(DIST)
    made = []
    for brand, (big, small, word, _) in BRANDS.items():
        d = DIST / brand
        files = {
            "medallion.svg": svg_doc(medallion(big, C["bone"], C["ground"], C["bone"]), f"{word} medallion"),
            "medallion-bare.svg": svg_doc(medallion(big, C["bone"], None, None), f"{word} medallion, dots only"),
            "medallion-onlight.svg": svg_doc(medallion(big, C["ink"], None, None), f"{word} medallion for light grounds"),
            "mark.svg": svg_doc(flat_mark(big, C["bone"], C["ground"]), f"{word} mark"),
            "mark-accent.svg": svg_doc(flat_mark(big, ACCENT[brand], C["ground"]), f"{word} mark in its accent"),
            "mark-mono.svg": svg_doc(f'<path fill="currentColor" fill-rule="evenodd" d="{master_path(big)}"/>', f"{word} mark, one colour"),
            "wordmark.svg": wordmark(word),
            "lockup-night.svg": lockup(brand, C["bone"], True),
            "lockup-light.svg": lockup(brand, C["ink"], False),
            "share-card.svg": share_card(brand),
        }
        if (BRAND / "sources" / f"{brand}-halftone.png").exists():
            files["halftone-bone.svg"] = canvas_figure(brand, C["bone"])
            files["halftone-ink.svg"] = canvas_figure(brand, C["ink"])
        for fname, text in files.items():
            write(d / fname, text)
            made.append(d / fname)
        # rasters
        # Tiresias' small icons are flat saffron (decided on the favicon test board).
        mark = files["mark-accent.svg"] if brand == "tiresias" else files["mark.svg"]
        for px in (16, 32, 48, 180, 192, 512, 1024):
            png(mark, d / f"icon-{px}.png", px)
        ims = [Image.open(d / f"icon-{px}.png") for px in (16, 32, 48)]
        ims[2].save(d / "favicon.ico", sizes=[(16, 16), (32, 32), (48, 48)], append_images=ims[:2])
        png(files["medallion.svg"], d / "avatar-400.png", 400)
        png(files["share-card.svg"], d / "share-card-1200x630.png", 1200, 630)
        made += sorted(d.glob("*.png")) + [d / "favicon.ico"]
    write(BRAND / "tokens" / "tokens.css", tokens_css())
    return made


# Where the sites and the desk take their files from. Source paths are under brand/dist.
SYNC = {
    "kirke-site/public": {
        "favicon.svg": "kirke/mark.svg",
        "favicon.ico": "kirke/favicon.ico",
        "apple-touch-icon.png": "kirke/icon-180.png",
        "brand/kirke.svg": "kirke/mark.svg",
        "brand/kirke-medallion.svg": "kirke/medallion.svg",
        "brand/kirke-halftone.svg": "kirke/halftone-bone.svg",
        "brand/kirke-wordmark.svg": "kirke/wordmark.svg",
        "brand/kzai.svg": "kzai/mark.svg",
        "og/kirke-og.png": "kirke/share-card-1200x630.png",
    },
    "kzai-site/public": {
        "favicon.svg": "kzai/mark.svg",
        "favicon.ico": "kzai/favicon.ico",
        "apple-touch-icon.png": "kzai/icon-180.png",
        "brand/kzai-mark.svg": "kzai/mark.svg",
        "brand/kzai-medallion.svg": "kzai/medallion.svg",
        "brand/kzai-medallion-onlight.svg": "kzai/medallion-onlight.svg",
        "brand/kzai-ship-halftone-ink.svg": "kzai/halftone-ink.svg",
        "brand/kzai-wordmark.svg": "kzai/wordmark.svg",
        "brand/kzai-icon-512.png": "kzai/icon-512.png",
        "brand/kirke-mark.svg": "kirke/mark.svg",
        "brand/kirke-medallion.svg": "kirke/medallion.svg",
        "brand/tiresias-mark.svg": "tiresias/mark.svg",
        "brand/tiresias-medallion.svg": "tiresias/medallion.svg",
        "brand/kzai-share-card.png": "kzai/share-card-1200x630.png",
    },
    "kirke/app/documents/assets": {
        "kirke-seal.svg": "kirke/medallion.svg",
    },
}


def sync() -> None:
    for root, files in SYNC.items():
        for dest, src in files.items():
            target = REPO / root / dest
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(DIST / src, target)
            print(f"  {root}/{dest}  <-  brand/dist/{src}")


if __name__ == "__main__":
    made = build()
    sys.path.insert(0, str(Path(__file__).parent))
    import book  # noqa: E402  (reads brand/dist, so it runs after the build)

    book.build()
    print(f"built {len(made)} files in brand/dist, tokens.css and book/brand-book.html")
    if "--sync" in sys.argv:
        sync()
