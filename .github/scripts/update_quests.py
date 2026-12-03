#!/usr/bin/env python3
"""Fetch GitHub repo stars, contributor rank, commit count, and line stats to render pixel quest cards."""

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
        "icon": ICON_SWORD,
        "accent": "#9d84e8",
    },
    {
        "filename": "quest-magpie-plugins.svg",
        "quest_no": "QUEST 02 // CONTRIBUTOR",
        "repo": "magpie-community/plugins",
        "summary": "Community-maintained OpenCode provider plugins for coding-plan subscriptions",
        "icon": ICON_PLUG,
        "accent": "#d9754f",
    },
    {
        "filename": "quest-magpie.svg",
        "quest_no": "QUEST 03 // ECOSYSTEM",
        "repo": "yetone/magpie",
        "summary": "Pool every AI coding plan you pay for and use them across any agent",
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


def format_compact(count: int) -> str:
    """Format large integer concisely (e.g. 157686 -> 157.7k)."""
    if count >= 1000:
        return f"{count / 1000:.1f}k"
    return f"{count:,}"


def escape_xml(text: str) -> str:
    """Escape special XML characters for SVG text nodes."""
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def fetch_contributor_rank(repo: str, username: str, max_pages: int = 10) -> tuple[int | None, int]:
    """Return (1-based rank, commit contributions) for username in repo."""
    target = username.lower()
    for page in range(1, max_pages + 1):
        url = f"https://api.github.com/repos/{repo}/contributors?per_page=100&page={page}"
        try:
            data = github_get(url)
        except urllib.error.HTTPError:
            return None, 0
        if not isinstance(data, list) or not data:
            break
        for idx, entry in enumerate(data, start=1 + (page - 1) * 100):
            if str(entry.get("login", "")).lower() == target:
                return idx, int(entry.get("contributions", 0))
        if len(data) < 100:
            break
    return None, 0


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


def fetch_commit_line_stats(repo: str, username: str) -> tuple[int, int, int]:
    """Return (commit_count, additions, deletions) authored by username in repo."""
    url = f"https://api.github.com/repos/{repo}/commits?author={urllib.parse.quote(username)}&per_page=100"
    try:
        commits = github_get(url)
    except urllib.error.HTTPError:
        return 0, 0, 0
    if not isinstance(commits, list):
        return 0, 0, 0

    additions = 0
    deletions = 0
    for item in commits:
        sha = item.get("sha")
        if not sha:
            continue
        detail = github_get(f"https://api.github.com/repos/{repo}/commits/{sha}")
        stats = detail.get("stats") or {}
        additions += int(stats.get("additions", 0))
        deletions += int(stats.get("deletions", 0))
    return len(commits), additions, deletions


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


def render_badge(x: float, y: float, text: str, bg: str, border: str, fg: str) -> str:
    """Render a pixel-bordered header badge."""
    w = len(text) * 7 + 16
    return (
        f'<g>'
        f'<rect x="{x}" y="{y}" width="{w}" height="20" fill="{bg}" stroke="{border}" stroke-width="1.5" />'
        f'<text x="{x + w / 2}" y="{y + 13.5}" fill="{fg}" font-family="{FONT}" '
        f'font-size="10.5" font-weight="700" text-anchor="middle">{escape_xml(text)}</text>'
        f'</g>'
    )


def render_stat_box(
    x: float,
    y: float,
    w: float,
    h: float,
    label: str,
    value_svg: str,
    border: str = "#2c3246",
) -> str:
    """Render one KPI metric box in the quest card."""
    return (
        f'<g>'
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="#11131e" stroke="{border}" stroke-width="1.5" />'
        f'<rect x="{x + 2}" y="{y + 2}" width="{w - 4}" height="2" fill="#07080d" />'
        f'<text x="{x + 12}" y="{y + 19}" fill="#8b949e" font-family="{FONT}" '
        f'font-size="10" font-weight="700" letter-spacing="0.8">{escape_xml(label)}</text>'
        f'{value_svg}'
        f'</g>'
    )


def generate_card(quest: dict[str, Any]) -> str:
    """Fetch live metrics for one quest and return its quantitative SVG card."""
    repo = quest["repo"]
    repo_info = github_get(f"https://api.github.com/repos/{repo}")
    stars_num = int(repo_info.get("stargazers_count", 0))
    stars_str = format_compact(stars_num)

    rank, contrib_commits = fetch_contributor_rank(repo, USERNAME)
    merged_prs, open_prs = fetch_pr_counts(repo, USERNAME)
    commit_count, additions, deletions = fetch_commit_line_stats(repo, USERNAME)
    effective_commits = max(commit_count, contrib_commits)

    w = 800
    h = 158
    accent = quest["accent"]

    # Header badges (right-aligned)
    header_badges: list[tuple[str, str, str, str]] = []
    if merged_prs > 0:
        header_badges.append((f"{merged_prs} MERGED", "#10281b", "#2ea043", "#56d364"))
    if open_prs > 0:
        header_badges.append((f"{open_prs} OPEN", "#2b1a14", "#d9754f", "#f0883e"))
    if not header_badges:
        header_badges.append(("ECOSYSTEM", "#1d1836", "#9d84e8", "#c4b5fd"))

    badge_svg: list[str] = []
    cur_x = 778.0
    for text, bg, border, fg in reversed(header_badges):
        bw = len(text) * 7 + 16
        cur_x -= bw
        badge_svg.append(render_badge(cur_x, 20, text, bg, border, fg))
        cur_x -= 8

    # 4 KPI metric boxes: x=96..778 (total width 682, 3 gaps of 10 -> 163 each)
    box_y = 88
    box_w = 163
    box_h = 52
    gap = 10

    # 1. REPO STARS
    stars_val = (
        f'<text x="{96 + 12}" y="{box_y + 41}" fill="#e3b341" font-family="{FONT}" '
        f'font-size="18" font-weight="700">★ {escape_xml(stars_str)}</text>'
    )
    box1 = render_stat_box(96, box_y, box_w, box_h, "REPO STARS", stars_val)

    # 2. MY RANK
    x2 = 96 + (box_w + gap)
    if rank is not None:
        rank_color = "#f2cc60" if rank <= 10 else "#c4b5fd"
        rank_border = "#e3b341" if rank <= 10 else "#9d84e8"
        rank_text = f"#{rank}"
    else:
        rank_color = "#58d1c9"
        rank_border = "#2c3246"
        rank_text = "ECOSYSTEM"
    rank_val = (
        f'<text x="{x2 + 12}" y="{box_y + 41}" fill="{rank_color}" font-family="{FONT}" '
        f'font-size="18" font-weight="700">{escape_xml(rank_text)}</text>'
    )
    box2 = render_stat_box(x2, box_y, box_w, box_h, "MY RANK", rank_val, border=rank_border)

    # 3. COMMITS
    x3 = 96 + 2 * (box_w + gap)
    commits_text = f"{effective_commits}" if effective_commits > 0 else "0 (PLUGIN)"
    commits_color = "#f0f6fc" if effective_commits > 0 else "#8b949e"
    commits_size = "18" if effective_commits > 0 else "14"
    commits_val = (
        f'<text x="{x3 + 12}" y="{box_y + 41}" fill="{commits_color}" font-family="{FONT}" '
        f'font-size="{commits_size}" font-weight="700">{escape_xml(commits_text)}</text>'
    )
    box3 = render_stat_box(x3, box_y, box_w, box_h, "COMMITS", commits_val)

    # 4. LINES (+/-)
    x4 = 96 + 3 * (box_w + gap)
    if additions > 0 or deletions > 0:
        lines_val = (
            f'<text x="{x4 + 12}" y="{box_y + 40}" font-family="{FONT}" font-size="14" font-weight="700">'
            f'<tspan fill="#56d364">+{additions:,}</tspan>'
            f'<tspan fill="#8b949e"> / </tspan>'
            f'<tspan fill="#f85149">-{deletions:,}</tspan>'
            f'</text>'
        )
    else:
        lines_val = (
            f'<text x="{x4 + 12}" y="{box_y + 40}" fill="#8b949e" font-family="{FONT}" '
            f'font-size="14" font-weight="700">via plugins</text>'
        )
    box4 = render_stat_box(x4, box_y, box_w, box_h, "LINES (+/-)", lines_val)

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

  {"".join(badge_svg)}
  {box1}
  {box2}
  {box3}
  {box4}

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
