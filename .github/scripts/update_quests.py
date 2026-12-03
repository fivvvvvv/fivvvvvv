#!/usr/bin/env python3
"""Fetch GitHub contribution stats and rank, then regenerate pixel quest SVG cards."""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

USERNAME = "fivvvvvv"
ROOT = Path(__file__).resolve().parents[2]
ASSETS_DIR = ROOT / "assets"

FONT = "ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, 'Liberation Mono', monospace"

ICON_SWORD = [
    "..........PP",
    ".........PPP",
    "........PPOP",
    ".......PPOP.",
    "......PPOP..",
    "..OO.PPOP...",
    "...OOPOP....",
    "....OOO.....",
    "...OOOOO....",
    "..OO..OO....",
    ".PP.........",
    "PP..........",
]

ICON_PLUG = [
    "....PP..PP..",
    "....PP..PP..",
    "...PPPPPPPP.",
    "...POOOOOOP.",
    "...POOOOOOP.",
    "....PPPPPP..",
    ".....PPPP...",
    "......OO....",
    "......OO....",
    ".....OO.....",
    "....OO......",
    "...OO.......",
]

ICON_CORE = [
    "....PPPP....",
    "..PPPOOPPP..",
    ".PPOOOOOOPP.",
    ".POOOCCOOOP.",
    "PPOOCCCCCOPP",
    "POOOCCCCCOOP",
    "POOOCCCCCOOP",
    "PPOOCCCCCOPP",
    ".POOOCCOOOP.",
    ".PPOOOOOOPP.",
    "..PPPOOPPP..",
    "....PPPP....",
]

PALETTE = {
    "P": "#9d84e8",
    "O": "#d9754f",
    "C": "#58d1c9",
}

QUESTS = [
    {
        "filename": "quest-ui-ux-pro-max.svg",
        "quest_no": "QUEST 01 // CONTRIBUTOR",
        "repo": "nextlevelbuilder/ui-ux-pro-max-skill",
        "summary": "AI skill providing design intelligence for building professional UI/UX",
        "bullets": [
            ("feat(motion)", "Add ambient & continuous decoration presets", "PR #604", "#9d84e8"),
            ("fix(cli/ui)", "Pad terminal box lines by display width & validate CLI flags", "#628 #629", "#d9754f"),
            ("docs(i18n)", "Author & sync Chinese README with bilingual support", "#173 #403 #603", "#58d1c9"),
            ("wip(search)", "Add common Chinese & Japanese product search aliases", "PR #630", "#f0883e"),
        ],
        "tags": ["Python", "Design System", "Motion Presets", "CLI", "i18n"],
        "icon": ICON_SWORD,
        "accent": "#9d84e8",
    },
    {
        "filename": "quest-magpie-plugins.svg",
        "quest_no": "QUEST 02 // CONTRIBUTOR",
        "repo": "magpie-community/plugins",
        "summary": "Community-maintained OpenCode provider plugins for coding-plan subscriptions",
        "bullets": [
            ("fix(cursor)", "Dedupe callsOf across pages in Cursor 0.2.64 plugin", "PR #1838", "#d9754f"),
            ("feat(config)", "Add report_calls opt-out flag for usage reporting", "PR #1838", "#9d84e8"),
        ],
        "tags": ["JavaScript", "OpenCode", "Cursor Plugin", "Usage Tracking"],
        "icon": ICON_PLUG,
        "accent": "#d9754f",
    },
    {
        "filename": "quest-magpie.svg",
        "quest_no": "QUEST 03 // ECOSYSTEM",
        "repo": "yetone/magpie",
        "summary": "Pool every AI coding plan you pay for and use them across any agent",
        "bullets": [
            ("ecosystem", "Contributed Cursor provider fixes via magpie-community/plugins", "PR #1838", "#58d1c9"),
            ("integration", "Multi-agent subscription pooling & plugin compatibility testing", "Go / JS", "#9d84e8"),
        ],
        "tags": ["Go", "AI Agents", "Provider Pool", "Magpie Ecosystem"],
        "icon": ICON_CORE,
        "accent": "#58d1c9",
    },
]


def github_get(url: str) -> Any:
    """Send an authenticated GET request to GitHub REST API if GITHUB_TOKEN is set."""
    headers = {
        "User-Agent": "fivvvvvv-profile-quest-updater",
        "Accept": "application/vnd.github+json",
    }
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"

    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def format_stars(count: int) -> str:
    """Format star count concisely (e.g. 157686 -> 157.7k)."""
    if count >= 1000:
        return f"{count / 1000:.1f}k"
    return str(count)


def escape_xml(text: str) -> str:
    """Escape special XML characters for SVG text nodes."""
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def fetch_contributor_rank(repo: str, username: str, max_pages: int = 10) -> tuple[int | None, int | None]:
    """Return (1-based rank, commit contributions) for username in repo, or (None, None)."""
    target = username.lower()
    for page in range(1, max_pages + 1):
        url = f"https://api.github.com/repos/{repo}/contributors?per_page=100&page={page}"
        try:
            data = github_get(url)
        except urllib.error.HTTPError:
            return None, None
        if not isinstance(data, list) or not data:
            break
        for idx, entry in enumerate(data, start=1 + (page - 1) * 100):
            if str(entry.get("login", "")).lower() == target:
                return idx, int(entry.get("contributions", 0))
        if len(data) < 100:
            break
    return None, None


def fetch_pr_counts(repo: str, username: str) -> tuple[int, int]:
    """Return (merged_count, open_count) of PRs authored by username in repo."""
    q = urllib.parse.quote(f"type:pr author:{username} repo:{repo}")
    url = f"https://api.github.com/search/issues?q={q}&per_page=100"
    data = github_get(url)
    merged = 0
    opened = 0
    for item in data.get("items", []):
        pr = item.get("pull_request") or {}
        if pr.get("merged_at"):
            merged += 1
        elif item.get("state") == "open":
            opened += 1
    return merged, opened


def render_icon(grid: list[str], ox: int, oy: int, scale: int = 3) -> str:
    """Render a 12x12 pixel grid into SVG <rect> elements."""
    rects = []
    for r, row in enumerate(grid):
        for c, ch in enumerate(row):
            color = PALETTE.get(ch)
            if color:
                rects.append(
                    f'<rect x="{ox + c * scale}" y="{oy + r * scale}" '
                    f'width="{scale}" height="{scale}" fill="{color}" />'
                )
    return "\n    ".join(rects)


def render_badge(x: float, y: float, text: str, bg: str, border: str, fg: str) -> tuple[str, float]:
    """Render a pixel-bordered badge and return (svg_markup, width)."""
    w = len(text) * 7 + 16
    svg = (
        f'<g>'
        f'<rect x="{x}" y="{y}" width="{w}" height="20" fill="{bg}" stroke="{border}" stroke-width="1.5" />'
        f'<text x="{x + w / 2}" y="{y + 13.5}" fill="{fg}" font-family="{FONT}" '
        f'font-size="10.5" font-weight="700" text-anchor="middle">{escape_xml(text)}</text>'
        f'</g>'
    )
    return svg, w


def build_status_badges(stars: str, rank: int | None, merged: int, opened: int) -> list[tuple[str, str, str, str]]:
    """Build ordered list of (text, bg, border, fg) badges for the card header."""
    badges: list[tuple[str, str, str, str]] = [
        (f"★ {stars}", "#161926", "#3a4158", "#e3b341"),
    ]
    if rank is not None:
        if rank <= 10:
            badges.append((f"RANK #{rank}", "#2b2310", "#e3b341", "#f2cc60"))
        else:
            badges.append((f"RANK #{rank}", "#1d1836", "#9d84e8", "#c4b5fd"))
    else:
        badges.append(("ECOSYSTEM", "#1d1836", "#9d84e8", "#c4b5fd"))

    if merged > 0:
        badges.append((f"{merged} MERGED", "#10281b", "#2ea043", "#56d364"))
    if opened > 0:
        badges.append((f"{opened} OPEN", "#2b1a14", "#d9754f", "#f0883e"))
    return badges


def generate_card(quest: dict[str, Any]) -> str:
    """Fetch live metrics for one quest and return its complete SVG string."""
    repo = quest["repo"]
    repo_info = github_get(f"https://api.github.com/repos/{repo}")
    stars = format_stars(int(repo_info.get("stargazers_count", 0)))
    rank, _ = fetch_contributor_rank(repo, USERNAME)
    merged, opened = fetch_pr_counts(repo, USERNAME)

    badges = build_status_badges(stars, rank, merged, opened)

    w = 800
    line_h = 22
    bullets = quest["bullets"]
    h = 104 + len(bullets) * line_h + 34

    badge_svg: list[str] = []
    cur_x = 776.0
    for text, bg, border, fg in reversed(badges):
        bw = len(text) * 7 + 16
        cur_x -= bw
        markup, _ = render_badge(cur_x, 20, text, bg, border, fg)
        badge_svg.append(markup)
        cur_x -= 8

    bullet_svg: list[str] = []
    by = 92
    for prefix, desc, pr_tag, p_color in bullets:
        px = 96
        bullet_svg.append(f'<rect x="{px}" y="{by - 7}" width="5" height="5" fill="{p_color}" />')
        prefix_w = len(prefix) * 7.2 + 8
        bullet_svg.append(
            f'<text x="{px + 12}" y="{by}" fill="{p_color}" font-family="{FONT}" '
            f'font-size="11.5" font-weight="700">{escape_xml(prefix)}</text>'
        )
        bullet_svg.append(
            f'<text x="{px + 12 + prefix_w}" y="{by}" fill="#c9d1d9" font-family="{FONT}" '
            f'font-size="11.5">{escape_xml(desc)}</text>'
        )
        if pr_tag:
            tw = len(pr_tag) * 6.5 + 12
            tx = 776 - tw
            bullet_svg.append(
                f'<rect x="{tx}" y="{by - 12}" width="{tw}" height="16" fill="#161926" stroke="#30363d" stroke-width="1" />'
                f'<text x="{tx + tw / 2}" y="{by - 1}" fill="#8b949e" font-family="{FONT}" '
                f'font-size="10" text-anchor="middle">{escape_xml(pr_tag)}</text>'
            )
        by += line_h

    tag_svg: list[str] = []
    tx = 96.0
    ty = h - 32
    for tag in quest["tags"]:
        tw = len(tag) * 6.5 + 14
        tag_svg.append(
            f'<rect x="{tx}" y="{ty}" width="{tw}" height="18" fill="#11131e" stroke="#2c3246" stroke-width="1" />'
            f'<text x="{tx + tw / 2}" y="{ty + 12.5}" fill="#8b949e" font-family="{FONT}" '
            f'font-size="10" text-anchor="middle">{escape_xml(tag)}</text>'
        )
        tx += tw + 8

    accent = quest["accent"]
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}">
  <defs>
    <pattern id="crt" width="4" height="4" patternUnits="userSpaceOnUse">
      <rect width="4" height="2" fill="rgba(0, 0, 0, 0.22)" />
      <rect y="2" width="4" height="2" fill="rgba(255, 255, 255, 0.02)" />
    </pattern>
  </defs>

  <rect x="2" y="2" width="{w - 4}" height="{h - 4}" fill="#0b0c14" stroke="#3a4158" stroke-width="2" />
  <rect x="4" y="4" width="5" height="{h - 8}" fill="{accent}" />
  <rect x="2" y="2" width="6" height="6" fill="{accent}" />
  <rect x="{w - 8}" y="2" width="6" height="6" fill="{accent}" />
  <rect x="2" y="{h - 8}" width="6" height="6" fill="{accent}" />
  <rect x="{w - 8}" y="{h - 8}" width="6" height="6" fill="{accent}" />

  <rect x="22" y="20" width="56" height="56" fill="#11131e" stroke="#3a4158" stroke-width="2" />
  <rect x="24" y="22" width="52" height="2" fill="#07080d" />
  <rect x="24" y="22" width="2" height="52" fill="#07080d" />
  <g>
    {render_icon(quest["icon"], 32, 30, scale=3)}
  </g>

  <text x="96" y="34" fill="#8b949e" font-family="{FONT}" font-size="10.5" font-weight="700" letter-spacing="1">{escape_xml(quest["quest_no"])}</text>
  <text x="96" y="54" fill="#f0f6fc" font-family="{FONT}" font-size="16" font-weight="700">{escape_xml(repo)}</text>
  <text x="96" y="72" fill="#8b949e" font-family="{FONT}" font-size="11">{escape_xml(quest["summary"])}</text>

  <line x1="96" y1="80" x2="776" y2="80" stroke="#21262d" stroke-width="1" stroke-dasharray="4 3" />

  {"".join(badge_svg)}
  {"".join(bullet_svg)}
  {"".join(tag_svg)}

  <rect x="2" y="2" width="{w - 4}" height="{h - 4}" fill="url(#crt)" opacity="0.32" pointer-events="none" />
</svg>'''


def main() -> None:
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    for quest in QUESTS:
        svg = generate_card(quest)
        out = ASSETS_DIR / quest["filename"]
        out.write_text(svg, encoding="utf-8")
        print(f"Updated {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
