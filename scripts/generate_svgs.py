#!/usr/bin/env python3
"""Generate the SVG assets used by the GitHub profile README.

The script is intentionally dependency-free so it can be run by GitHub Actions
with a bare Python 3.11 installation. It resolves the repository root from its
own location, which makes it safe to invoke from any working directory.

Environment variables:
    STATUS_TEXT: Status line rendered on the status card.
    LAST_PUSH_REPO: Repository name rendered on the status card.
"""

from __future__ import annotations

import html
import os
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

REPO_ROOT: Path = Path(__file__).resolve().parent.parent
ASSETS_DIR: Path = REPO_ROOT / "assets"
BANNER_PATH: Path = ASSETS_DIR / "banner.svg"
STATUS_CARD_PATH: Path = ASSETS_DIR / "status-card.svg"

DEFAULT_STATUS_TEXT: str = "Building AI agents & MCP tools"
DEFAULT_LAST_PUSH_REPO: str = "cantopedia"

# Fixed contribution-grid shades: deterministic across runs and machines.
GRID_SHADES: tuple[str, ...] = (
    "#161B22", "#0E4429", "#006D32", "#26A641", "#39D353",
    "#006D32", "#0E4429", "#161B22", "#26A641", "#39D353",
    "#006D32", "#0E4429", "#161B22", "#39D353", "#26A641",
    "#006D32", "#161B22", "#0E4429", "#006D32", "#39D353",
    "#26A641",
)


def _escape(value: str, quote: bool = False) -> str:
    """Escape dynamic text before embedding it into SVG markup.

    Text nodes keep apostrophes literal so 'Hi, I'm Mac' remains greppable;
    attribute values request quote escaping explicitly.
    """
    return html.escape(value, quote=quote)


def _calgary_time() -> str:
    """Return the current Calgary time, falling back to UTC when tzdata is absent."""
    try:
        now = datetime.now(ZoneInfo("America/Edmonton"))
        return f"{now:%Y-%m-%d %H:%M} {now.tzname()}"
    except (ZoneInfoNotFoundError, KeyError, OSError):
        now = datetime.now(timezone.utc)
        return f"{now:%Y-%m-%d %H:%M} UTC"


def _contribution_grid() -> str:
    """Build the 7x3 decorative contribution grid on the left of the banner."""
    start_x: int = 44
    start_y: int = 184
    cell: int = 12
    gap: int = 4
    cells: list[str] = []
    for row in range(3):
        for column in range(7):
            index: int = row * 7 + column
            x: int = start_x + column * (cell + gap)
            y: int = start_y + row * (cell + gap)
            cells.append(
                f'<rect x="{x}" y="{y}" width="{cell}" height="{cell}" rx="2" '
                f'fill="{GRID_SHADES[index]}" opacity="0.9"/>'
            )
    return "\n  ".join(cells)


def build_banner() -> str:
    """Return the complete banner SVG document."""
    title: str = _escape("Hi, I'm Mac")
    subtitle: str = _escape("Researcher · AI Application Developer · Calgary, Canada")
    tagline: str = _escape("Designing & shipping LLM-powered tools")
    grid: str = _contribution_grid()
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 240" width="1200" height="240" role="img" aria-label="{_escape(title, quote=True)}">
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#0D1117"/>
      <stop offset="100%" stop-color="#161B22"/>
    </linearGradient>
    <linearGradient id="accent" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#58A6FF"/>
      <stop offset="55%" stop-color="#3FB950"/>
      <stop offset="100%" stop-color="#A371F7"/>
    </linearGradient>
    <linearGradient id="titleFade" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#58A6FF"/>
      <stop offset="100%" stop-color="#A371F7"/>
    </linearGradient>
  </defs>
  <rect width="1200" height="240" fill="url(#bg)"/>
  <circle cx="1080" cy="40" r="150" fill="#58A6FF" opacity="0.05"/>
  <circle cx="930" cy="210" r="110" fill="#A371F7" opacity="0.04"/>
  <line x1="760" y1="28" x2="760" y2="212" stroke="#30363D" stroke-width="1" opacity="0.6"/>
  <text x="812" y="118" font-family="Segoe UI, -apple-system, sans-serif" font-size="86" font-weight="700" fill="#58A6FF" opacity="0.10">&lt;/&gt;</text>
  <text x="1010" y="196" font-family="Segoe UI, -apple-system, sans-serif" font-size="76" font-weight="700" fill="#A371F7" opacity="0.09">{{ }}</text>
  <rect x="796" y="52" width="42" height="42" rx="8" fill="none" stroke="#3FB950" stroke-width="2" opacity="0.22"/>
  <rect x="1130" y="66" width="30" height="30" rx="15" fill="none" stroke="#58A6FF" stroke-width="2" opacity="0.25"/>
  {grid}
  <text x="180" y="92" font-family="Segoe UI, -apple-system, sans-serif" font-size="48" font-weight="700" fill="url(#titleFade)">{title}</text>
  <text x="182" y="134" font-family="Segoe UI, -apple-system, sans-serif" font-size="23" font-weight="600" fill="#C9D1D9">{subtitle}</text>
  <text x="182" y="172" font-family="Segoe UI, -apple-system, sans-serif" font-size="18" fill="#8B949E">{tagline}</text>
  <rect x="0" y="236" width="1200" height="4" fill="url(#accent)"/>
</svg>
'''


def build_status_card(status_text: str, last_push_repo: str) -> str:
    """Return the status card SVG document for the supplied dynamic values."""
    clock: str = _escape(_calgary_time())
    status: str = _escape(status_text)
    last_push: str = _escape(f"Last push: {last_push_repo}")
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 180" width="900" height="180" role="img" aria-label="Mac status card">
  <defs>
    <linearGradient id="cardBg" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#0D1117"/>
      <stop offset="100%" stop-color="#161B22"/>
    </linearGradient>
  </defs>
  <rect x="1" y="1" width="898" height="178" rx="14" fill="url(#cardBg)" stroke="#30363D" stroke-width="2"/>
  <circle cx="44" cy="52" r="7" fill="#3FB950">
    <animate attributeName="opacity" values="1;0.25;1" dur="2s" repeatCount="indefinite"/>
  </circle>
  <circle cx="44" cy="52" r="13" fill="none" stroke="#3FB950" stroke-width="1" opacity="0.35">
    <animate attributeName="r" values="9;18;9" dur="2s" repeatCount="indefinite"/>
    <animate attributeName="opacity" values="0.45;0;0.45" dur="2s" repeatCount="indefinite"/>
  </circle>
  <text x="68" y="59" font-family="Segoe UI, -apple-system, sans-serif" font-size="22" font-weight="600" fill="#C9D1D9">{clock}</text>
  <text x="42" y="109" font-family="Segoe UI, -apple-system, sans-serif" font-size="24" font-weight="700" fill="#58A6FF">{status}</text>
  <text x="42" y="147" font-family="Segoe UI, -apple-system, sans-serif" font-size="16" fill="#8B949E">{last_push}</text>
  <rect x="42" y="164" width="816" height="2" rx="1" fill="#30363D"/>
</svg>
'''


def main() -> None:
    """Generate both SVG files in the repository's assets directory."""
    status_text: str = os.environ.get("STATUS_TEXT", DEFAULT_STATUS_TEXT)
    last_push_repo: str = os.environ.get("LAST_PUSH_REPO", DEFAULT_LAST_PUSH_REPO)

    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    BANNER_PATH.write_text(build_banner(), encoding="utf-8")
    STATUS_CARD_PATH.write_text(build_status_card(status_text, last_push_repo), encoding="utf-8")

    print(f"Wrote {BANNER_PATH.relative_to(REPO_ROOT)}")
    print(f"Wrote {STATUS_CARD_PATH.relative_to(REPO_ROOT)}")


if __name__ == "__main__":
    main()
