#!/usr/bin/env python3
"""Build the self-contained bilingual headline SVGs used by the profile README.

Why this exists
---------------
GitHub strips inline ``style`` attributes from README HTML, so an ``<h1>`` can
only ever be bold sans-serif. An SVG lets us control typeface, tracking and
leading exactly, and -- because the glyphs are embedded as base64 woff2 -- the
result renders identically on macOS, Windows, Linux and mobile.

Fonts (both SIL Open Font License 1.1, embedding permitted)
    - Noto Serif SC  (Google Fonts, notofonts/noto-cjk)
    - EB Garamond    (Google Fonts, octaviopardo/EBGaramond12)

Pipeline
    1. Load the upstream variable TTF, pin ``wght`` to 400.
    2. Subset to just the characters the headline uses (a few dozen glyphs).
    3. Serialise the subset as woff2, base64 it, and inline it in an
       ``@font-face`` block inside the SVG.
    4. Measure ink extents from the real outlines and lay out two baselines so
       nothing -- ascender or descender -- is ever clipped.

Usage (requires ``fonttools`` and ``brotli``)::

    python scripts/build_headline_svgs.py --font-dir /path/to/downloaded/ttfs

The generated files are committed to ``assets/``; CI does not need to run this.
"""

from __future__ import annotations

import argparse
import base64
import io
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Sequence

from fontTools.pens.boundsPen import BoundsPen
from fontTools.subset import Options, Subsetter
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

REPO_ROOT: Path = Path(__file__).resolve().parent.parent
ASSETS_DIR: Path = REPO_ROOT / "assets"

# Layout constants. 880px matches the width of a GitHub README body on desktop.
SVG_WIDTH: int = 880
PADDING_X: int = 12
PADDING_Y: int = 12
WEIGHT_AXIS: int = 400

LIGHT_INK: str = "#1f2328"
DARK_INK: str = "#e6edf3"

ZH_LINES: tuple[str, ...] = (
    "在「零」与「一」中感受造物秩序",
    "在数据与代码中践行文化使命",
)
EN_LINES: tuple[str, ...] = (
    "In zero and one, I trace the order of creation.",
    "In data and code, I practice the cultural mandate.",
)

ZH_FONT_SIZE: float = 44.0
ZH_LINE_HEIGHT: float = 1.55
EN_FONT_SIZE: float = 40.0
EN_LINE_HEIGHT: float = 1.35


@dataclass(frozen=True)
class Metrics:
    """Ink measurements for one text run, expressed in pixels."""

    width: float
    ascent: float
    descent: float


@dataclass(frozen=True)
class Face:
    """An embedded font ready to be dropped into an ``@font-face`` rule."""

    family: str
    mime: str
    base64_payload: str
    font: TTFont

    @property
    def data_uri(self) -> str:
        return f"data:{self.mime};base64,{self.base64_payload}"

    def measure(self, lines: Sequence[str], font_size: float) -> Metrics:
        """Return the widest line plus the deepest ink above/below the baseline."""
        upem: float = float(self.font["head"].unitsPerEm)
        scale: float = font_size / upem
        glyph_set = self.font.getGlyphSet()
        cmap = self.font.getBestCmap()
        hmtx = self.font["hmtx"]

        widest: float = 0.0
        ascent: float = 0.0
        descent: float = 0.0
        for line in lines:
            advance: float = 0.0
            for char in line:
                glyph_name: str | None = cmap.get(ord(char))
                if glyph_name is None:
                    raise SystemExit(f"Glyph missing for {char!r} in {self.family}")
                advance += hmtx[glyph_name][0]
                pen = BoundsPen(glyph_set)
                glyph_set[glyph_name].draw(pen)
                if pen.bounds is not None:
                    _, y_min, _, y_max = pen.bounds
                    ascent = max(ascent, y_max)
                    descent = max(descent, -y_min)
            widest = max(widest, advance)
        return Metrics(
            width=widest * scale,
            ascent=ascent * scale,
            descent=descent * scale,
        )


def _pin_weight(source: Path) -> TTFont:
    """Load a variable font and pin the weight axis to ``WEIGHT_AXIS``."""
    font = TTFont(str(source))
    # Keep the upstream timestamps so repeated builds are byte-identical.
    font.recalcTimestamp = False
    if "fvar" in font:
        instantiateVariableFont(font, {"wght": WEIGHT_AXIS}, inplace=True, updateFontNames=True)
    return font


def _subset_to_woff2(font: TTFont, text: str, family: str) -> Face:
    """Subset ``font`` to ``text`` and return it as a base64 woff2 face."""
    options = Options()
    options.flavor = "woff2"
    options.desubroutinize = True
    options.recalc_bounds = True
    options.name_IDs = ["*"]
    options.name_legacy = True
    options.name_languages = ["*"]
    options.layout_features = ["kern", "liga", "calt", "ccmp", "locl", "mark", "mkmk"]
    options.drop_tables += ["DSIG", "MVAR", "HVAR", "STAT", "fvar", "gvar", "avar"]

    subsetter = Subsetter(options=options)
    subsetter.populate(text=text)
    subsetter.subset(font)

    buffer = io.BytesIO()
    font.recalcTimestamp = False
    font.flavor = "woff2"
    font.save(buffer)
    payload: str = base64.b64encode(buffer.getvalue()).decode("ascii")
    return Face(family=family, mime="font/woff2", base64_payload=payload, font=font)


def _render(
    *,
    lines: Sequence[str],
    face: Face,
    font_size: float,
    line_height: float,
    ink: str,
    aria_label: str,
) -> str:
    """Compose one self-contained headline SVG document."""
    metrics: Metrics = face.measure(lines, font_size)
    available: float = SVG_WIDTH - 2 * PADDING_X
    if metrics.width > available:
        raise SystemExit(
            f"{aria_label}: line is {metrics.width:.1f}px wide, only {available:.0f}px available"
        )

    leading: float = font_size * line_height
    first_baseline: float = PADDING_Y + metrics.ascent
    height: float = first_baseline + leading * (len(lines) - 1) + metrics.descent + PADDING_Y
    height_int: int = int(round(height))

    text_nodes: list[str] = []
    for index, line in enumerate(lines):
        baseline: float = first_baseline + leading * index
        text_nodes.append(
            f'  <text x="{PADDING_X}" y="{baseline:.2f}" font-family="{face.family}, serif" '
            f'font-size="{font_size:g}" fill="{ink}">{_xml_escape(line)}</text>'
        )

    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{SVG_WIDTH}" height="{height_int}" '
        f'viewBox="0 0 {SVG_WIDTH} {height_int}" role="img" aria-label="{_xml_escape(aria_label)}">\n'
        f"  <title>{_xml_escape(aria_label)}</title>\n"
        f"  <style>\n"
        f"    @font-face {{\n"
        f"      font-family: '{face.family}';\n"
        f"      font-style: normal;\n"
        f"      font-weight: {WEIGHT_AXIS};\n"
        f"      src: url({face.data_uri}) format('woff2');\n"
        f"    }}\n"
        f"  </style>\n"
        + "\n".join(text_nodes)
        + "\n</svg>\n"
    )


def _xml_escape(value: str) -> str:
    """Escape the five XML entities that can appear inside text or attributes."""
    return (
        value.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
        .replace("'", "&apos;")
    )


def _write(path: Path, content: str) -> None:
    # Explicit LF keeps the committed bytes identical on Windows and POSIX.
    path.write_text(content, encoding="utf-8", newline="\n")
    print(f"Wrote {path.relative_to(REPO_ROOT)} ({path.stat().st_size / 1024:.1f} KB)")


def build(font_dir: Path) -> None:
    """Generate all four headline variants into ``assets/``."""
    sc_source: Path = font_dir / "NotoSerifSC-var.ttf"
    en_source: Path = font_dir / "EBGaramond-var.ttf"
    for source in (sc_source, en_source):
        if not source.exists():
            raise SystemExit(f"Missing font: {source}")

    zh_text: str = "".join(ZH_LINES)
    en_text: str = "".join(EN_LINES)

    zh_face: Face = _subset_to_woff2(_pin_weight(sc_source), zh_text, "HeadlineSC")
    en_face: Face = _subset_to_woff2(_pin_weight(en_source), en_text, "HeadlineEN")

    ASSETS_DIR.mkdir(parents=True, exist_ok=True)

    variants: Iterable[tuple[str, Sequence[str], Face, float, float, str]] = (
        ("headline-zh-light.svg", ZH_LINES, zh_face, ZH_FONT_SIZE, ZH_LINE_HEIGHT, LIGHT_INK),
        ("headline-zh-dark.svg", ZH_LINES, zh_face, ZH_FONT_SIZE, ZH_LINE_HEIGHT, DARK_INK),
        ("headline-en-light.svg", EN_LINES, en_face, EN_FONT_SIZE, EN_LINE_HEIGHT, LIGHT_INK),
        ("headline-en-dark.svg", EN_LINES, en_face, EN_FONT_SIZE, EN_LINE_HEIGHT, DARK_INK),
    )

    for filename, lines, face, size, line_height, ink in variants:
        aria_label: str = " ".join(lines)
        _write(
            ASSETS_DIR / filename,
            _render(
                lines=lines,
                face=face,
                font_size=size,
                line_height=line_height,
                ink=ink,
                aria_label=aria_label,
            ),
        )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--font-dir",
        type=Path,
        default=Path(__file__).resolve().parent / "fonts",
        help="Directory holding NotoSerifSC-var.ttf and EBGaramond-var.ttf.",
    )
    build(parser.parse_args().font_dir.resolve())


if __name__ == "__main__":
    main()
