"""
Generate cohesive, editorial light-theme, animated, colourful SVG assets for
Ishwari Bhoyar's GitHub Profile README (https://github.com/ishwaribhoyar).

Self-contained (zero external fonts or images), works on both GitHub Light and
GitHub Dark themes, and auto-updates via GitHub Actions using GITHUB_TOKEN /
PROFILE_TOKEN + cached snapshot data/stats.json.
"""

from __future__ import annotations

import collections
import datetime as dt
import html
import json
import math
import os
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ASSETS_DIR = ROOT / "assets"
DATA_DIR = ROOT / "data"
ASSETS_DIR.mkdir(parents=True, exist_ok=True)
DATA_DIR.mkdir(parents=True, exist_ok=True)

USERNAME = "ishwaribhoyar"
FONT_SANS = "'Segoe UI', 'Inter', -apple-system, BlinkMacSystemFont, Roboto, Helvetica, Arial, sans-serif"
FONT_MONO = "'JetBrains Mono', 'Cascadia Code', 'Fira Code', ui-monospace, SFMono-Regular, Menlo, Consolas, monospace"


def esc(text: str) -> str:
    return html.escape(str(text), quote=True)


def fetch_live_stats() -> dict | None:
    token = os.getenv("PROFILE_TOKEN") or os.getenv("GITHUB_TOKEN")
    if not token:
        return None
    query = """
    query($login: String!) {
      user(login: $login) {
        followers { totalCount }
        following { totalCount }
        repositories(first: 100, privacy: PUBLIC) {
          totalCount
          nodes {
            name
            isPrivate
            stargazerCount
            forkCount
            languages(first: 20, orderBy: {field: SIZE, direction: DESC}) {
              edges { size node { name } }
            }
          }
        }
        starredRepositories { totalCount }
        contributionsCollection {
          totalCommitContributions
          totalPullRequestContributions
          totalIssueContributions
          totalRepositoryContributions
          restrictedContributionsCount
          contributionCalendar {
            totalContributions
            weeks {
              contributionDays { date contributionCount }
            }
          }
        }
      }
    }
    """
    payload = json.dumps({"query": query, "variables": {"login": USERNAME}}).encode("utf-8")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=payload,
        headers={
            "Authorization": f"bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "ishwaribhoyar-profile-svg-generator",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        if "errors" in data and "data" not in data:
            return None
        return data
    except Exception:
        return None


def load_stats() -> dict:
    live = fetch_live_stats()
    stats_path = DATA_DIR / "stats.json"
    if live and live.get("data", {}).get("user"):
        if stats_path.exists():
            cached = json.loads(stats_path.read_text(encoding="utf-8"))
            u_live = live["data"]["user"]["contributionsCollection"]
            u_old = cached.get("data", {}).get("user", {}).get("contributionsCollection", {})
            if u_live.get("restrictedContributionsCount", 0) == 0 and u_old.get("restrictedContributionsCount", 0) > 0:
                u_live["restrictedContributionsCount"] = u_old["restrictedContributionsCount"]
        stats_path.write_text(json.dumps(live, indent=2), encoding="utf-8")
        return live
    if stats_path.exists():
        return json.loads(stats_path.read_text(encoding="utf-8"))
    raise FileNotFoundError("data/stats.json not found and no GitHub token available.")


def compute_metrics(stats: dict) -> dict:
    u = stats["data"]["user"]
    cc = u["contributionsCollection"]
    weeks = cc["contributionCalendar"]["weeks"]
    days = [d for w in weeks for d in w["contributionDays"]]
    active_days = sum(1 for d in days if d["contributionCount"] > 0)
    max_day = max(days, key=lambda d: d["contributionCount"]) if days else {"date": "", "contributionCount": 0}
    cur = 0
    best = 0
    for d in days:
        if d["contributionCount"] > 0:
            cur += 1
            best = max(best, cur)
        else:
            cur = 0

    by_month = collections.OrderedDict()
    for d in days:
        ym = d["date"][:7]
        by_month[ym] = by_month.get(ym, 0) + d["contributionCount"]
    month_items = list(by_month.items())[-12:]
    peak_month = max(month_items, key=lambda x: x[1]) if month_items else ("", 0)

    lang_totals = stats.get("_lang_totals") or {}
    total_stars = stats.get("_total_stars")
    public_repos = stats.get("_public_repos")
    if "nodes" in u.get("repositories", {}):
        nodes = u["repositories"]["nodes"]
        public_repos = len([n for n in nodes if not n.get("isPrivate")])
        total_stars = sum(n.get("stargazerCount", 0) for n in nodes if not n.get("isPrivate"))
        lt: dict[str, int] = {}
        for n in nodes:
            if n.get("isPrivate"):
                continue
            for edge in n.get("languages", {}).get("edges", []):
                lname = edge["node"]["name"]
                lt[lname] = lt.get(lname, 0) + edge["size"]
        if lt:
            lang_totals = lt
    if public_repos is None:
        public_repos = 15
    if total_stars is None:
        total_stars = 18

    return {
        "total_contributions": cc["contributionCalendar"]["totalContributions"],
        "commits": cc["totalCommitContributions"],
        "prs": cc["totalPullRequestContributions"],
        "issues": cc["totalIssueContributions"],
        "repos_created": cc["totalRepositoryContributions"],
        "private_contribs": cc["restrictedContributionsCount"],
        "starred": u["starredRepositories"]["totalCount"],
        "public_repos": public_repos,
        "total_stars": total_stars,
        "active_days": active_days,
        "max_day": max_day,
        "longest_streak": best,
        "current_streak": cur,
        "month_items": month_items,
        "peak_month": peak_month,
        "weeks": weeks,
        "lang_totals": lang_totals,
    }


def dot_paper_pattern(pid: str = "paperDots", color: str = "#cbd5e1", step: int = 24, r: float = 1.0) -> str:
    return (
        f'<pattern id="{pid}" width="{step}" height="{step}" patternUnits="userSpaceOnUse">'
        f'<circle cx="1.5" cy="1.5" r="{r}" fill="{color}" opacity="0.65"/></pattern>'
    )


# ---------------------------------------------------------------------------
# 1. HERO BANNER — Editorial Sunlit Studio (Light, Human, Colourful)
# ---------------------------------------------------------------------------
def build_hero_banner(m: dict) -> str:
    W, H = 1200, 392

    # Cycling role lines in refined jewel tones
    roles = [
        ("Applied AI Engineer  ·  Hybrid RAG & Retrieval Systems", "#0284c7", "#e0f2fe"),
        ("SIH 2025 Grand Finalist  ·  Top 5 / 68,000+ Teams", "#b45309", "#fef3c7"),
        ("IJRASET '26 Co-Author  ·  IVERI-Hyperion SLM Research", "#be185d", "#fce7f3"),
        ("PIC 2025 Winner  ·  Patent Gems of Vidarbha", "#047857", "#d1fae5"),
        ("AI Engineer Intern @ Cerevora Technologies Pvt. Ltd.", "#6d28d9", "#ede9fe"),
    ]
    total_dur = 20.0
    slot = total_dur / len(roles)
    role_svgs = []
    for idx, (txt, fg, bg) in enumerate(roles):
        start_f = (idx * slot) / total_dur
        fade_in = start_f + 0.025
        hold_end = ((idx + 1) * slot) / total_dur - 0.03
        end_f = ((idx + 1) * slot) / total_dur
        if idx == 0:
            kts = f"0;{fade_in:.3f};{hold_end:.3f};{end_f:.3f};1"
            vals = "0;1;1;0;0"
            ty_vals = "8;0;0;-8;-8"
        else:
            kts = f"0;{start_f:.3f};{fade_in:.3f};{hold_end:.3f};{end_f:.3f};1"
            vals = "0;0;1;1;0;0"
            ty_vals = "8;8;0;0;-8;-8"
        role_svgs.append(f'''
    <g opacity="0">
      <animate attributeName="opacity" values="{vals}" keyTimes="{kts}" dur="{total_dur:.1f}s" repeatCount="indefinite"/>
      <animateTransform attributeName="transform" type="translate" values="{ty_vals}" keyTimes="{kts}" dur="{total_dur:.1f}s" repeatCount="indefinite"/>
      <rect x="64" y="210" width="540" height="36" rx="10" fill="{bg}" stroke="{fg}" stroke-opacity="0.24" stroke-width="1"/>
      <circle cx="84" cy="228" r="4.5" fill="{fg}"/>
      <text x="99" y="233" fill="{fg}" font-family="{FONT_SANS}" font-size="14.5" font-weight="700">{esc(txt)}</text>
    </g>''')

    # Clean flat bottom KPI tiles
    pills = [
        ("SIH '25", "Top 5 / 68K+", "#d97706", "#fffbeb"),
        ("IJRASET '26", "DOI #85419", "#db2777", "#fdf2f8"),
        ("PUBLIC REPOS", f"{m['public_repos']} Projects", "#0284c7", "#f0f9ff"),
        ("HACKATHONS", "11+ Wins", "#059669", "#ecfdf5"),
        ("ACTIVITY", f"{m['total_contributions']}+ / yr", "#7c3aed", "#f5f3ff"),
        ("B.TECH CGPA", "7.82 / 10", "#ea580c", "#fff7ed"),
    ]
    pill_svgs = []
    px = 64
    for i, (k, v, col, tint) in enumerate(pills):
        pw = 104
        pill_svgs.append(f'''
    <g transform="translate({px}, 304)">
      <rect width="{pw}" height="52" rx="12" fill="#ffffff" stroke="#e2e8f0" stroke-width="1.2" filter="url(#softShadowSm)"/>
      <rect x="10" y="0" width="{pw-20}" height="3" rx="1.5" fill="{col}" opacity="0.9"/>
      <text x="12" y="21" fill="#64748b" font-family="{FONT_MONO}" font-size="8.8" font-weight="700" letter-spacing="0.6">{k}</text>
      <text x="12" y="40" fill="#0f172a" font-family="{FONT_SANS}" font-size="13.2" font-weight="800">{v}</text>
    </g>''')
        px += pw + 10

    # Top editorial rainbow ribbon segments
    ribbon = [
        (0, 240, "#6366f1"),
        (240, 240, "#ec4899"),
        (480, 240, "#f59e0b"),
        (720, 240, "#10b981"),
        (960, 240, "#06b6d4"),
    ]
    ribbon_svg = "".join(
        f'<rect x="{rx}" y="0" width="{rw}" height="6" fill="{rc}"/>' for rx, rw, rc in ribbon
    )

    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="Ishwari Bhoyar — Applied AI Engineer &amp; RAG Systems Architect">
  <defs>
    <linearGradient id="paperBg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#fffdf9"/>
      <stop offset="52%" stop-color="#f8f9ff"/>
      <stop offset="100%" stop-color="#f2fbff"/>
    </linearGradient>
    <radialGradient id="washPink" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#fbcfe8" stop-opacity="0.48"/>
      <stop offset="100%" stop-color="#fbcfe8" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="washSky" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#bae6fd" stop-opacity="0.52"/>
      <stop offset="100%" stop-color="#bae6fd" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="washAmber" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#fde68a" stop-opacity="0.40"/>
      <stop offset="100%" stop-color="#fde68a" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="washMint" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#a7f3d0" stop-opacity="0.38"/>
      <stop offset="100%" stop-color="#a7f3d0" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="accentUnderline" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#6366f1"/>
      <stop offset="35%" stop-color="#ec4899"/>
      <stop offset="70%" stop-color="#f59e0b"/>
      <stop offset="100%" stop-color="#10b981"/>
    </linearGradient>
    {dot_paper_pattern("heroDots", "#cbd5e1", 26, 0.95)}
    <filter id="softShadow" x="-12%" y="-12%" width="124%" height="132%">
      <feDropShadow dx="0" dy="10" stdDeviation="14" flood-color="#0f172a" flood-opacity="0.09"/>
    </filter>
    <filter id="softShadowSm" x="-12%" y="-18%" width="124%" height="150%">
      <feDropShadow dx="0" dy="3" stdDeviation="4" flood-color="#0f172a" flood-opacity="0.055"/>
    </filter>
    <clipPath id="heroClip"><rect x="1" y="1" width="{W-2}" height="{H-2}" rx="22"/></clipPath>
  </defs>

  <g clip-path="url(#heroClip)">
    <!-- Soft Warm Paper Base -->
    <rect width="{W}" height="{H}" fill="url(#paperBg)"/>
    <!-- Gentle Drifting Watercolor Washes -->
    <circle cx="150" cy="80" r="240" fill="url(#washPink)">
      <animate attributeName="cx" values="150;210;150" dur="14s" repeatCount="indefinite"/>
      <animate attributeName="cy" values="80;115;80" dur="12s" repeatCount="indefinite"/>
    </circle>
    <circle cx="960" cy="120" r="270" fill="url(#washSky)">
      <animate attributeName="cx" values="960;900;960" dur="15s" repeatCount="indefinite"/>
    </circle>
    <circle cx="620" cy="340" r="220" fill="url(#washAmber)">
      <animate attributeName="cx" values="620;560;620" dur="16s" repeatCount="indefinite"/>
    </circle>
    <circle cx="1090" cy="320" r="200" fill="url(#washMint)">
      <animate attributeName="cy" values="320;275;320" dur="13s" repeatCount="indefinite"/>
    </circle>

    <!-- Subtle Notebook Dot Grid -->
    <rect width="{W}" height="{H}" fill="url(#heroDots)" opacity="0.55"/>

    <!-- Top Editorial Color Ribbon -->
    {ribbon_svg}

    <!-- Status Pill (Top Left) -->
    <g transform="translate(64, 42)">
      <rect width="346" height="30" rx="15" fill="#ffffff" stroke="#a7f3d0" stroke-width="1.3" filter="url(#softShadowSm)"/>
      <circle cx="18" cy="15" r="4.5" fill="#10b981"/>
      <circle cx="18" cy="15" r="4.5" fill="none" stroke="#10b981" stroke-width="1.5">
        <animate attributeName="r" values="4.5;10" dur="2s" repeatCount="indefinite"/>
        <animate attributeName="opacity" values="0.8;0" dur="2s" repeatCount="indefinite"/>
      </circle>
      <text x="32" y="19.5" fill="#065f46" font-family="{FONT_MONO}" font-size="10.5" font-weight="700" letter-spacing="0.5">OPEN TO AI / ML &amp; APM ROLES · DEC 2026</text>
    </g>

    <!-- Location Eyebrow -->
    <text x="64" y="106" fill="#64748b" font-family="{FONT_MONO}" font-size="12" font-weight="600" letter-spacing="1.4">NAGPUR, INDIA  ·  B.TECH IT '27  ·  PCE</text>

    <!-- Clean Human Editorial Name -->
    <text x="62" y="176" fill="#0f172a" font-family="{FONT_SANS}" font-size="68" font-weight="800" letter-spacing="-2.2">Ishwari Bhoyar<tspan fill="#ec4899">.</tspan></text>

    <!-- Subtle Animated Colorful Underline Bar -->
    <rect x="64" y="190" width="210" height="5" rx="2.5" fill="url(#accentUnderline)">
      <animate attributeName="width" values="185;255;185" dur="7s" repeatCount="indefinite"/>
    </rect>

    <!-- Smooth Cycling Role Chip -->
    {''.join(role_svgs)}

    <!-- Concise Human Summary -->
    <text x="64" y="278" fill="#334155" font-family="{FONT_SANS}" font-size="15.5" font-weight="500">Building grounded RAG pipelines, document intelligence &amp; reliable products.</text>

    <!-- Bottom Flat Metric Cards -->
    {''.join(pill_svgs)}

    <!-- Right-side Sunlit Floating Code Card (Real Engineer Aesthetic) -->
    <g transform="translate(778, 62)">
      <animateTransform attributeName="transform" type="translate" values="778 62;778 54;778 62" dur="5.5s" repeatCount="indefinite"/>

      <!-- Main Window Card -->
      <rect width="368" height="252" rx="16" fill="#ffffff" stroke="#e2e8f0" stroke-width="1.4" filter="url(#softShadow)"/>
      <!-- Header Bar -->
      <path d="M0,16 Q0,0 16,0 L352,0 Q368,0 368,16 L368,40 L0,40 Z" fill="#f8fafc"/>
      <line x1="0" y1="40" x2="368" y2="40" stroke="#e2e8f0" stroke-width="1"/>
      <circle cx="20" cy="20" r="5.5" fill="#fb7185"/>
      <circle cx="38" cy="20" r="5.5" fill="#fbbf24"/>
      <circle cx="56" cy="20" r="5.5" fill="#34d399"/>
      <text x="184" y="24" text-anchor="middle" fill="#475569" font-family="{FONT_MONO}" font-size="11.5" font-weight="600">ishwari_profile.py</text>
      <rect x="312" y="11" width="44" height="18" rx="9" fill="#ecfdf5" stroke="#a7f3d0" stroke-width="1"/>
      <text x="334" y="23.5" text-anchor="middle" fill="#059669" font-family="{FONT_MONO}" font-size="9" font-weight="700">LIVE</text>

      <!-- Code Lines -->
      <g font-family="{FONT_MONO}" font-size="12">
        <text x="20" y="68"><tspan fill="#94a3b8">1</tspan>  <tspan fill="#7c3aed" font-weight="700">profile</tspan><tspan fill="#334155"> = &#123;</tspan></text>
        <text x="20" y="92"><tspan fill="#94a3b8">2</tspan>    <tspan fill="#0284c7">"role"</tspan><tspan fill="#334155">: </tspan><tspan fill="#059669">"AI Intern @ Cerevora"</tspan><tspan fill="#334155">,</tspan></text>
        <text x="20" y="116"><tspan fill="#94a3b8">3</tspan>    <tspan fill="#0284c7">"focus"</tspan><tspan fill="#334155">: [</tspan><tspan fill="#db2777">"RAG"</tspan><tspan fill="#334155">, </tspan><tspan fill="#d97706">"IDP"</tspan><tspan fill="#334155">, </tspan><tspan fill="#7c3aed">"SLM"</tspan><tspan fill="#334155">],</tspan></text>
        <text x="20" y="140"><tspan fill="#94a3b8">4</tspan>    <tspan fill="#0284c7">"recall@5"</tspan><tspan fill="#334155">: </tspan><tspan fill="#059669" font-weight="700">0.720</tspan><tspan fill="#94a3b8">  # +2.9% lift</tspan></text>
        <text x="20" y="164"><tspan fill="#94a3b8">5</tspan>    <tspan fill="#0284c7">"halluc."</tspan><tspan fill="#334155">: </tspan><tspan fill="#db2777">"8.0% → 2.0%"</tspan><tspan fill="#334155">,</tspan></text>
        <text x="20" y="188"><tspan fill="#94a3b8">6</tspan>    <tspan fill="#0284c7">"honors"</tspan><tspan fill="#334155">: </tspan><tspan fill="#d97706">"SIH '25 · PIC '25"</tspan><tspan fill="#334155">,</tspan></text>
        <text x="20" y="212"><tspan fill="#94a3b8">7</tspan>    <tspan fill="#0284c7">"paper"</tspan><tspan fill="#334155">: </tspan><tspan fill="#6366f1">"IJRASET #85419"</tspan></text>
        <text x="20" y="234"><tspan fill="#94a3b8">8</tspan>  <tspan fill="#334155">&#125;</tspan><tspan fill="#ec4899" font-weight="800">|<animate attributeName="opacity" values="1;0;1" dur="1.1s" repeatCount="indefinite"/></tspan></text>
      </g>
    </g>

    <!-- Playful Floating Sticker Chip 1 (Top Right) -->
    <g transform="translate(1038, 36)">
      <animateTransform attributeName="transform" type="translate" values="1038 36;1038 31;1038 36" dur="4.2s" repeatCount="indefinite"/>
      <rect width="122" height="28" rx="14" fill="#fef3c7" stroke="#f59e0b" stroke-width="1.2" filter="url(#softShadowSm)"/>
      <text x="61" y="18" text-anchor="middle" fill="#92400e" font-family="{FONT_SANS}" font-size="11" font-weight="700">★ SIH '25 Top 5</text>
    </g>

    <!-- Playful Floating Sticker Chip 2 (Bottom Right) -->
    <g transform="translate(752, 304)">
      <animateTransform attributeName="transform" type="translate" values="752 304;752 309;752 304" dur="4.8s" repeatCount="indefinite"/>
      <rect width="146" height="28" rx="14" fill="#fce7f3" stroke="#ec4899" stroke-width="1.2" filter="url(#softShadowSm)"/>
      <text x="73" y="18" text-anchor="middle" fill="#9d174d" font-family="{FONT_SANS}" font-size="11" font-weight="700">◈ Zero-Halluc. RAG</text>
    </g>

    <!-- Subtle Signature Mark (Bottom Right) -->
    <g transform="translate(970, 326)">
      <text x="176" y="0" text-anchor="end" fill="#64748b" font-family="{FONT_MONO}" font-size="10" font-weight="600">github.com/ishwaribhoyar</text>
    </g>
  </g>

  <!-- Crisp Editorial Hairline Frame -->
  <rect x="1" y="1" width="{W-2}" height="{H-2}" rx="22" fill="none" stroke="#e2e8f0" stroke-width="1.6"/>
</svg>'''


# ---------------------------------------------------------------------------
# 2. PASTEL SPECTRUM DIVIDER
# ---------------------------------------------------------------------------
def build_divider() -> str:
    W, H = 1200, 14
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="presentation">
  <defs>
    <linearGradient id="divGrad" x1="0%" y1="0%" x2="200%" y2="0%">
      <stop offset="0%" stop-color="#6366f1" stop-opacity="0.18"/>
      <stop offset="22%" stop-color="#6366f1"/>
      <stop offset="42%" stop-color="#ec4899"/>
      <stop offset="62%" stop-color="#f59e0b"/>
      <stop offset="82%" stop-color="#10b981"/>
      <stop offset="100%" stop-color="#6366f1" stop-opacity="0.18"/>
      <animateTransform attributeName="gradientTransform" type="translate" from="-1 0" to="0 0" dur="5.5s" repeatCount="indefinite"/>
    </linearGradient>
  </defs>
  <rect x="24" y="5.5" width="{W-48}" height="3" rx="1.5" fill="url(#divGrad)"/>
  <circle cy="7" r="4" fill="#ffffff" stroke="#ec4899" stroke-width="2">
    <animate attributeName="cx" values="40;{W-40};40" dur="7s" repeatCount="indefinite"/>
    <animate attributeName="stroke" values="#6366f1;#ec4899;#f59e0b;#10b981;#6366f1" dur="7s" repeatCount="indefinite"/>
  </circle>
</svg>'''


# ---------------------------------------------------------------------------
# 3. ABOUT SPOTLIGHT BENTO CARDS (Light Theme)
# ---------------------------------------------------------------------------
def build_about_spotlight() -> str:
    W, H = 1200, 178
    cards = [
        ("HYBRID RAG PRECISION", "0.720", "Recall@5 (+2.9% vs dense)", "Hallucinations cut 8.0% → 2.0%", "#0284c7", "#e0f2fe", "bars"),
        ("PUBLISHED RESEARCH", "#85419", "IJRASET 2026 · Crossref DOI", "DPIIT Copyright Form XIV Filed", "#db2777", "#fce7f3", "atom"),
        ("NATIONAL RECOGNITION", "Top 5", "SIH 2025 · Out of 68K+ Teams", "PIC '25 Winner · Hon. N. Gadkari", "#d97706", "#fef3c7", "star"),
        ("PRODUCTION VELOCITY", "35x", "Latency Cut (48.5s → 1.38s)", "500+ Automated Tests Passing", "#059669", "#d1fae5", "pulse"),
    ]
    gap = 18
    cw = (W - 24 - gap * 3) / 4
    items = []
    for i, (label, big, sub1, sub2, fg, bg, icon) in enumerate(cards):
        x = 12 + i * (cw + gap)
        if icon == "bars":
            graphic = f'''
      <g transform="translate({cw-64}, 42)">
        <rect x="0" y="34" width="10" height="18" rx="3" fill="{fg}" opacity="0.45">
          <animate attributeName="height" values="18;36;18" dur="2.1s" repeatCount="indefinite"/>
          <animate attributeName="y" values="34;16;34" dur="2.1s" repeatCount="indefinite"/>
        </rect>
        <rect x="14" y="18" width="10" height="34" rx="3" fill="{fg}" opacity="0.72">
          <animate attributeName="height" values="34;46;34" dur="1.7s" repeatCount="indefinite"/>
          <animate attributeName="y" values="18;6;18" dur="1.7s" repeatCount="indefinite"/>
        </rect>
        <rect x="28" y="8" width="10" height="44" rx="3" fill="{fg}">
          <animate attributeName="height" values="44;26;44" dur="2.4s" repeatCount="indefinite"/>
          <animate attributeName="y" values="8;26;8" dur="2.4s" repeatCount="indefinite"/>
        </rect>
      </g>'''
        elif icon == "atom":
            graphic = f'''
      <g transform="translate({cw-44}, 66)">
        <ellipse rx="22" ry="8" fill="none" stroke="{fg}" stroke-width="1.8" transform="rotate(0)">
          <animateTransform attributeName="transform" type="rotate" from="0" to="360" dur="8s" repeatCount="indefinite"/>
        </ellipse>
        <ellipse rx="22" ry="8" fill="none" stroke="#8b5cf6" stroke-width="1.6" opacity="0.75" transform="rotate(60)">
          <animateTransform attributeName="transform" type="rotate" from="60" to="-300" dur="10s" repeatCount="indefinite"/>
        </ellipse>
        <ellipse rx="22" ry="8" fill="none" stroke="{fg}" stroke-width="1.5" opacity="0.5" transform="rotate(120)">
          <animateTransform attributeName="transform" type="rotate" from="120" to="480" dur="12s" repeatCount="indefinite"/>
        </ellipse>
        <circle r="4.5" fill="{fg}"/>
      </g>'''
        elif icon == "star":
            graphic = f'''
      <g transform="translate({cw-44}, 66)">
        <polygon points="0,-20 5,-6 19,-6 8,3 12,17 0,9 -12,17 -8,3 -19,-6 -5,-6" fill="{bg}" stroke="{fg}" stroke-width="1.8">
          <animateTransform attributeName="transform" type="scale" values="0.93;1.07;0.93" dur="2.6s" repeatCount="indefinite"/>
        </polygon>
        <circle r="3.5" fill="{fg}"/>
      </g>'''
        else:
            graphic = f'''
      <g transform="translate({cw-76}, 42)">
        <path id="ecgPath{i}" d="M0,30 L12,30 L18,10 L26,46 L34,20 L42,30 L56,30" fill="none" stroke="{fg}" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/>
        <circle r="4" fill="#ffffff" stroke="{fg}" stroke-width="2">
          <animateMotion dur="2.2s" repeatCount="indefinite"><mpath href="#ecgPath{i}"/></animateMotion>
        </circle>
      </g>'''

        items.append(f'''
    <g transform="translate({x:.1f}, 12)">
      <rect width="{cw:.1f}" height="154" rx="18" fill="#ffffff" stroke="#e2e8f0" stroke-width="1.4" filter="url(#abSh)"/>
      <rect x="16" y="0" width="{cw-32:.1f}" height="4" rx="2" fill="{fg}"/>
      <text x="20" y="34" fill="{fg}" font-family="{FONT_MONO}" font-size="10.5" font-weight="700" letter-spacing="1.0">{label}</text>
      <text x="20" y="88" fill="#0f172a" font-family="{FONT_SANS}" font-size="38" font-weight="800" letter-spacing="-1">{big}</text>
      <text x="20" y="116" fill="#1e293b" font-family="{FONT_SANS}" font-size="13" font-weight="700">{esc(sub1)}</text>
      <text x="20" y="137" fill="#64748b" font-family="{FONT_SANS}" font-size="12">{esc(sub2)}</text>
      {graphic}
    </g>''')

    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="Key Impact Metrics">
  <defs>
    <filter id="abSh" x="-8%" y="-12%" width="116%" height="132%">
      <feDropShadow dx="0" dy="4" stdDeviation="6" flood-color="#0f172a" flood-opacity="0.06"/>
    </filter>
  </defs>
  {''.join(items)}
</svg>'''


# ---------------------------------------------------------------------------
# 4. ANIMATED HYBRID RAG ARCHITECTURE DIAGRAM (Light Whiteboard Style)
# ---------------------------------------------------------------------------
def build_rag_pipeline() -> str:
    W, H = 1200, 392
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="Animated Hybrid RAG Pipeline — IntelliRAG Architecture">
  <defs>
    {dot_paper_pattern("ragDots", "#cbd5e1", 22, 0.9)}
    <filter id="ndSh" x="-10%" y="-12%" width="120%" height="130%">
      <feDropShadow dx="0" dy="4" stdDeviation="6" flood-color="#0f172a" flood-opacity="0.065"/>
    </filter>
    <path id="pathDense" d="M 192 148 C 232 148, 224 94, 270 94 L 460 94 C 504 94, 496 148, 536 148" />
    <path id="pathSparse" d="M 192 148 C 232 148, 224 202, 270 202 L 460 202 C 504 202, 496 148, 536 148" />
    <path id="pathRRF" d="M 692 148 L 734 148" />
    <path id="pathPass" d="M 910 148 C 942 148, 938 94, 974 94" />
    <path id="pathBlock" d="M 910 148 C 942 148, 938 202, 974 202" />
  </defs>

  <rect x="1" y="1" width="{W-2}" height="{H-2}" rx="22" fill="#fcfdff" stroke="#e2e8f0" stroke-width="1.6"/>
  <rect x="1" y="1" width="{W-2}" height="{H-2}" rx="22" fill="url(#ragDots)" opacity="0.55"/>

  <!-- Header -->
  <circle cx="34" cy="30" r="5" fill="#0284c7">
    <animate attributeName="opacity" values="1;0.35;1" dur="1.8s" repeatCount="indefinite"/>
  </circle>
  <text x="48" y="34" fill="#0f172a" font-family="{FONT_MONO}" font-size="12" font-weight="700" letter-spacing="1.4">LIVE HYBRID RAG ARCHITECTURE · INTELLIRAG</text>
  <text x="{W-30}" y="34" text-anchor="end" fill="#64748b" font-family="{FONT_MONO}" font-size="11" font-weight="600">DATASET A · 60–80 EVAL QUERIES · 40+ ENDPOINTS</text>
  <line x1="28" y1="48" x2="{W-28}" y2="48" stroke="#e2e8f0" stroke-width="1.2"/>

  <!-- Animated Dashed Wires -->
  <use href="#pathDense" fill="none" stroke="#0ea5e9" stroke-opacity="0.55" stroke-width="2.4" stroke-dasharray="6 6">
    <animate attributeName="stroke-dashoffset" values="24;0" dur="1.2s" repeatCount="indefinite"/>
  </use>
  <use href="#pathSparse" fill="none" stroke="#ec4899" stroke-opacity="0.55" stroke-width="2.4" stroke-dasharray="6 6">
    <animate attributeName="stroke-dashoffset" values="24;0" dur="1.2s" repeatCount="indefinite"/>
  </use>
  <use href="#pathRRF" fill="none" stroke="#f59e0b" stroke-opacity="0.7" stroke-width="2.8" stroke-dasharray="6 6">
    <animate attributeName="stroke-dashoffset" values="24;0" dur="0.9s" repeatCount="indefinite"/>
  </use>
  <use href="#pathPass" fill="none" stroke="#10b981" stroke-opacity="0.65" stroke-width="2.4" stroke-dasharray="6 6">
    <animate attributeName="stroke-dashoffset" values="24;0" dur="1.0s" repeatCount="indefinite"/>
  </use>
  <use href="#pathBlock" fill="none" stroke="#f43f5e" stroke-opacity="0.65" stroke-width="2.4" stroke-dasharray="6 6">
    <animate attributeName="stroke-dashoffset" values="24;0" dur="1.4s" repeatCount="indefinite"/>
  </use>

  <!-- Node 1: User Query -->
  <g transform="translate(28, 108)" filter="url(#ndSh)">
    <rect width="164" height="80" rx="14" fill="#eff6ff" stroke="#3b82f6" stroke-width="1.6"/>
    <rect x="14" y="0" width="136" height="3.5" rx="1.75" fill="#2563eb"/>
    <text x="82" y="29" text-anchor="middle" fill="#1d4ed8" font-family="{FONT_MONO}" font-size="10" font-weight="700" letter-spacing="0.9">INPUT STAGE</text>
    <text x="82" y="50" text-anchor="middle" fill="#0f172a" font-family="{FONT_SANS}" font-size="15" font-weight="800">User Query</text>
    <text x="82" y="68" text-anchor="middle" fill="#475569" font-family="{FONT_MONO}" font-size="9.5">Intent Router · PDF/Doc</text>
  </g>

  <!-- Node 2A: Dense FAISS -->
  <g transform="translate(270, 62)" filter="url(#ndSh)">
    <rect width="190" height="64" rx="13" fill="#e0f2fe" stroke="#0284c7" stroke-width="1.6"/>
    <text x="14" y="23" fill="#0369a1" font-family="{FONT_MONO}" font-size="10" font-weight="700" letter-spacing="0.8">DENSE SEMANTIC</text>
    <text x="14" y="42" fill="#0f172a" font-family="{FONT_SANS}" font-size="14" font-weight="800">FAISS Vector Index</text>
    <text x="14" y="56" fill="#475569" font-family="{FONT_MONO}" font-size="9.5">all-MiniLM-L6-v2 · 384d</text>
  </g>

  <!-- Node 2B: Sparse BM25 -->
  <g transform="translate(270, 170)" filter="url(#ndSh)">
    <rect width="190" height="64" rx="13" fill="#fce7f3" stroke="#db2777" stroke-width="1.6"/>
    <text x="14" y="23" fill="#be185d" font-family="{FONT_MONO}" font-size="10" font-weight="700" letter-spacing="0.8">SPARSE LEXICAL</text>
    <text x="14" y="42" fill="#0f172a" font-family="{FONT_SANS}" font-size="14" font-weight="800">BM25 Keyword Search</text>
    <text x="14" y="56" fill="#475569" font-family="{FONT_MONO}" font-size="9.5">Exact Tokens · Docling Trees</text>
  </g>

  <!-- Node 3: RRF Fusion -->
  <g transform="translate(536, 108)" filter="url(#ndSh)">
    <rect width="156" height="80" rx="14" fill="#fef3c7" stroke="#d97706" stroke-width="1.8"/>
    <rect x="14" y="0" width="128" height="3.5" rx="1.75" fill="#d97706"/>
    <text x="78" y="29" text-anchor="middle" fill="#b45309" font-family="{FONT_MONO}" font-size="10" font-weight="700" letter-spacing="0.8">RANK FUSION</text>
    <text x="78" y="50" text-anchor="middle" fill="#0f172a" font-family="{FONT_SANS}" font-size="15" font-weight="800">RRF Merger</text>
    <text x="78" y="68" text-anchor="middle" fill="#92400e" font-family="{FONT_MONO}" font-size="9.5">1 / (k + rank_i)</text>
  </g>

  <!-- Node 4: Conditional Cross-Encoder -->
  <g transform="translate(734, 104)" filter="url(#ndSh)">
    <rect width="176" height="88" rx="14" fill="#ede9fe" stroke="#7c3aed" stroke-width="1.8"/>
    <rect x="14" y="0" width="148" height="3.5" rx="1.75" fill="#7c3aed"/>
    <text x="88" y="27" text-anchor="middle" fill="#6d28d9" font-family="{FONT_MONO}" font-size="10" font-weight="700" letter-spacing="0.8">CONDITIONAL GATE</text>
    <text x="88" y="48" text-anchor="middle" fill="#0f172a" font-family="{FONT_SANS}" font-size="14" font-weight="800">Cross-Encoder</text>
    <text x="88" y="65" text-anchor="middle" fill="#5b21b6" font-family="{FONT_MONO}" font-size="9.5">Triggers &lt; 0.65 conf</text>
    <text x="88" y="79" text-anchor="middle" fill="#64748b" font-family="{FONT_MONO}" font-size="9">p95 Latency -45%</text>
  </g>

  <!-- Node 5A: Grounded Answer -->
  <g transform="translate(974, 62)" filter="url(#ndSh)">
    <rect width="198" height="64" rx="13" fill="#d1fae5" stroke="#059669" stroke-width="1.6"/>
    <text x="14" y="23" fill="#047857" font-family="{FONT_MONO}" font-size="10" font-weight="700" letter-spacing="0.7">HIGH TRUST · 95.7%</text>
    <text x="14" y="42" fill="#0f172a" font-family="{FONT_SANS}" font-size="14" font-weight="800">Grounded Answer</text>
    <text x="14" y="56" fill="#065f46" font-family="{FONT_MONO}" font-size="9.5">Page &amp; BBox Citations</text>
  </g>

  <!-- Node 5B: Fallback Guardrail -->
  <g transform="translate(974, 170)" filter="url(#ndSh)">
    <rect width="198" height="64" rx="13" fill="#ffe4e6" stroke="#e11d48" stroke-width="1.6"/>
    <text x="14" y="23" fill="#be123c" font-family="{FONT_MONO}" font-size="10" font-weight="700" letter-spacing="0.7">HALLUCINATION BLOCK</text>
    <text x="14" y="42" fill="#0f172a" font-family="{FONT_SANS}" font-size="14" font-weight="800">Safe Fallback Gate</text>
    <text x="14" y="56" fill="#9f1239" font-family="{FONT_MONO}" font-size="9.5">0-Token / Human Escalate</text>
  </g>

  <!-- Traveling Data Dots -->
  <circle r="5" fill="#0284c7" stroke="#ffffff" stroke-width="1.8">
    <animateMotion dur="2.6s" repeatCount="indefinite"><mpath href="#pathDense"/></animateMotion>
  </circle>
  <circle r="5" fill="#db2777" stroke="#ffffff" stroke-width="1.8">
    <animateMotion dur="2.6s" begin="0.4s" repeatCount="indefinite"><mpath href="#pathSparse"/></animateMotion>
  </circle>
  <circle r="5" fill="#d97706" stroke="#ffffff" stroke-width="1.8">
    <animateMotion dur="1.1s" repeatCount="indefinite"><mpath href="#pathRRF"/></animateMotion>
  </circle>
  <circle r="5" fill="#059669" stroke="#ffffff" stroke-width="1.8">
    <animateMotion dur="1.8s" begin="0.2s" repeatCount="indefinite"><mpath href="#pathPass"/></animateMotion>
  </circle>
  <circle r="4.5" fill="#e11d48" stroke="#ffffff" stroke-width="1.8">
    <animateMotion dur="2.5s" begin="0.8s" repeatCount="indefinite"><mpath href="#pathBlock"/></animateMotion>
  </circle>

  <!-- Bottom Ablation Metrics Strip -->
  <rect x="28" y="264" width="{W-56}" height="102" rx="16" fill="#ffffff" stroke="#e2e8f0" stroke-width="1.3" filter="url(#ndSh)"/>
  <text x="50" y="289" fill="#6d28d9" font-family="{FONT_MONO}" font-size="11" font-weight="700" letter-spacing="1.2">EMPIRICAL ABLATION BENCHMARKS (BM25 vs. FAISS vs. HYBRID RRF)</text>

  <g transform="translate(50, 306)">
    <text x="0" y="13" fill="#0f172a" font-family="{FONT_SANS}" font-size="12" font-weight="700">Recall@5 (Hybrid RRF)</text>
    <text x="235" y="13" text-anchor="end" fill="#0284c7" font-family="{FONT_MONO}" font-size="12" font-weight="700">0.720 (+2.9%)</text>
    <rect x="0" y="21" width="235" height="11" rx="5.5" fill="#e2e8f0"/>
    <rect x="0" y="21" width="169" height="11" rx="5.5" fill="#0ea5e9">
      <animate attributeName="width" values="0;169" dur="1.5s" fill="freeze"/>
    </rect>
    <text x="0" y="48" fill="#64748b" font-family="{FONT_MONO}" font-size="10">Dense: 0.700 · BM25: 0.655</text>
  </g>

  <g transform="translate(325, 306)">
    <text x="0" y="13" fill="#0f172a" font-family="{FONT_SANS}" font-size="12" font-weight="700">Hallucination Rate</text>
    <text x="235" y="13" text-anchor="end" fill="#059669" font-family="{FONT_MONO}" font-size="12" font-weight="700">8.0% → 2.0%</text>
    <rect x="0" y="21" width="235" height="11" rx="5.5" fill="#e2e8f0"/>
    <rect x="0" y="21" width="47" height="11" rx="5.5" fill="#10b981">
      <animate attributeName="width" values="188;47" dur="2s" fill="freeze"/>
    </rect>
    <text x="0" y="48" fill="#64748b" font-family="{FONT_MONO}" font-size="10">75% relative error reduction</text>
  </g>

  <g transform="translate(600, 306)">
    <text x="0" y="13" fill="#0f172a" font-family="{FONT_SANS}" font-size="12" font-weight="700">High-Conf Calibration</text>
    <text x="235" y="13" text-anchor="end" fill="#d97706" font-family="{FONT_MONO}" font-size="12" font-weight="700">95.7% Acc</text>
    <rect x="0" y="21" width="235" height="11" rx="5.5" fill="#e2e8f0"/>
    <rect x="0" y="21" width="225" height="11" rx="5.5" fill="#f59e0b">
      <animate attributeName="width" values="0;225" dur="1.7s" fill="freeze"/>
    </rect>
    <text x="0" y="48" fill="#64748b" font-family="{FONT_MONO}" font-size="10">MRR: 0.793 · Recall@3: 0.598</text>
  </g>

  <g transform="translate(875, 306)">
    <text x="0" y="13" fill="#0f172a" font-family="{FONT_SANS}" font-size="12" font-weight="700">p95 Query Latency</text>
    <text x="265" y="13" text-anchor="end" fill="#db2777" font-family="{FONT_MONO}" font-size="12" font-weight="700">45% Faster</text>
    <rect x="0" y="21" width="265" height="11" rx="5.5" fill="#e2e8f0"/>
    <rect x="0" y="21" width="146" height="11" rx="5.5" fill="#ec4899">
      <animate attributeName="width" values="265;146" dur="1.8s" fill="freeze"/>
    </rect>
    <text x="0" y="48" fill="#64748b" font-family="{FONT_MONO}" font-size="10">Conditional rerank skips clear hits</text>
  </g>
</svg>'''


# ---------------------------------------------------------------------------
# 5. IVERI-HYPERION RESEARCH PAPER SHOWCASE (Distill.pub / Light Paper Style)
# ---------------------------------------------------------------------------
def build_hyperion_bench() -> str:
    W, H = 1200, 232
    circ = 2 * math.pi * 34
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="IVERI-Hyperion IJRASET 2026 Research Benchmarks">
  <defs>
    <linearGradient id="hypBg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#fffdf9"/>
      <stop offset="60%" stop-color="#fdf4ff"/>
      <stop offset="100%" stop-color="#f0f9ff"/>
    </linearGradient>
    <linearGradient id="hypTop" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#ec4899"/>
      <stop offset="50%" stop-color="#8b5cf6"/>
      <stop offset="100%" stop-color="#0ea5e9"/>
    </linearGradient>
    <filter id="hSh" x="-8%" y="-12%" width="116%" height="130%">
      <feDropShadow dx="0" dy="3" stdDeviation="5" flood-color="#0f172a" flood-opacity="0.055"/>
    </filter>
    <clipPath id="hypClip"><rect x="1" y="1" width="{W-2}" height="{H-2}" rx="20"/></clipPath>
  </defs>

  <g clip-path="url(#hypClip)">
    <rect width="{W}" height="{H}" fill="url(#hypBg)"/>
    <rect width="{W}" height="5" fill="url(#hypTop)"/>

    <rect x="26" y="20" width="290" height="26" rx="13" fill="#fce7f3" stroke="#ec4899" stroke-width="1"/>
    <text x="171" y="37" text-anchor="middle" fill="#be185d" font-family="{FONT_MONO}" font-size="10.8" font-weight="700" letter-spacing="0.6">IJRASET 2026 · ACCEPTED ID: 85419</text>
    <text x="334" y="37" fill="#64748b" font-family="{FONT_MONO}" font-size="11" font-weight="600">DOI: 10.22214/ijraset.2026.85419 · ISSN 2321-9653 · DPIIT Copyright Form XIV</text>
    <text x="26" y="72" fill="#0f172a" font-family="{FONT_SANS}" font-size="20" font-weight="800">IVERI-HYPERION — Entropy-Driven Byte-Level Mamba-2 + Titans Neural Memory SLM</text>
    <text x="26" y="92" fill="#475569" font-family="{FONT_SANS}" font-size="12.5">Co-Author &amp; Evaluation Specialist · Dept. of IT Group 13, PCE Nagpur · 5:1 Mamba-2 / Attention Hybrid · Zero-Dictionary Dynamic Bytes</text>

    <!-- Card 1: VRAM Comparison -->
    <g transform="translate(26, 112)" filter="url(#hSh)">
      <rect width="340" height="98" rx="14" fill="#ffffff" stroke="#e2e8f0" stroke-width="1.3"/>
      <text x="18" y="24" fill="#059669" font-family="{FONT_MONO}" font-size="10" font-weight="700" letter-spacing="0.9">32K CONTEXT MEMORY FOOTPRINT</text>
      <text x="18" y="48" fill="#475569" font-family="{FONT_MONO}" font-size="10.5">Transformer KV-Cache</text>
      <text x="322" y="48" text-anchor="end" fill="#e11d48" font-family="{FONT_MONO}" font-size="11" font-weight="700">120.4 MB</text>
      <rect x="18" y="54" width="304" height="9" rx="4.5" fill="#e2e8f0"/>
      <rect x="18" y="54" width="304" height="9" rx="4.5" fill="#fb7185"/>
      <text x="18" y="78" fill="#0f172a" font-family="{FONT_MONO}" font-size="10.5" font-weight="700">IVERI Hyperion O(1)</text>
      <text x="322" y="78" text-anchor="end" fill="#059669" font-family="{FONT_MONO}" font-size="11" font-weight="700">0.30 MB FLAT</text>
      <rect x="18" y="83" width="304" height="9" rx="4.5" fill="#e2e8f0"/>
      <rect x="18" y="83" width="9" height="9" rx="4.5" fill="#10b981">
        <animate attributeName="opacity" values="0.65;1;0.65" dur="1.6s" repeatCount="indefinite"/>
      </rect>
    </g>

    <!-- Card 2: 32k Passkey Radial Gauge -->
    <g transform="translate(388, 112)" filter="url(#hSh)">
      <rect width="248" height="98" rx="14" fill="#ffffff" stroke="#e2e8f0" stroke-width="1.3"/>
      <g transform="translate(62, 49)">
        <circle r="34" fill="none" stroke="#e2e8f0" stroke-width="8"/>
        <circle r="34" fill="none" stroke="#0ea5e9" stroke-width="8" stroke-linecap="round"
                stroke-dasharray="{circ:.1f}" stroke-dashoffset="0" transform="rotate(-90)">
          <animate attributeName="stroke-dashoffset" values="{circ:.1f};0" dur="1.6s" fill="freeze"/>
        </circle>
        <text y="5" text-anchor="middle" fill="#0f172a" font-family="{FONT_SANS}" font-size="15.5" font-weight="800">100%</text>
      </g>
      <text x="116" y="34" fill="#0284c7" font-family="{FONT_MONO}" font-size="10" font-weight="700" letter-spacing="0.8">NEEDLE RECALL</text>
      <text x="116" y="57" fill="#0f172a" font-family="{FONT_SANS}" font-size="18" font-weight="800">32,000 Bytes</text>
      <text x="116" y="77" fill="#64748b" font-family="{FONT_SANS}" font-size="11.5">Verified Passkey</text>
    </g>

    <!-- Card 3: Loss Reduction -->
    <g transform="translate(658, 112)" filter="url(#hSh)">
      <rect width="248" height="98" rx="14" fill="#ffffff" stroke="#e2e8f0" stroke-width="1.3"/>
      <text x="20" y="27" fill="#db2777" font-family="{FONT_MONO}" font-size="10" font-weight="700" letter-spacing="0.9">LOSS DELTA</text>
      <text x="20" y="70" fill="#0f172a" font-family="{FONT_SANS}" font-size="40" font-weight="800">83.4%</text>
      <text x="166" y="64" fill="#db2777" font-family="{FONT_SANS}" font-size="28" font-weight="800">↓</text>
      <text x="20" y="88" fill="#64748b" font-family="{FONT_SANS}" font-size="11.5">Validated 10M→390M scaling</text>
    </g>

    <!-- Card 4: Triton Speedup -->
    <g transform="translate(928, 112)" filter="url(#hSh)">
      <rect width="246" height="98" rx="14" fill="#ffffff" stroke="#e2e8f0" stroke-width="1.3"/>
      <text x="20" y="27" fill="#d97706" font-family="{FONT_MONO}" font-size="10" font-weight="700" letter-spacing="0.9">TRITON 3.0 SRAM SCAN</text>
      <text x="20" y="70" fill="#0f172a" font-family="{FONT_SANS}" font-size="40" font-weight="800">24.8x</text>
      <text x="155" y="64" fill="#d97706" font-family="{FONT_SANS}" font-size="24" font-weight="800">⚡</text>
      <text x="20" y="88" fill="#64748b" font-family="{FONT_SANS}" font-size="11.5">Fused GPU kernel speedup</text>
    </g>
  </g>
  <rect x="1" y="1" width="{W-2}" height="{H-2}" rx="20" fill="none" stroke="#e2e8f0" stroke-width="1.6"/>
</svg>'''


# ---------------------------------------------------------------------------
# 6. LIVE GITHUB STATS DASHBOARD (Light Analytics Style)
# ---------------------------------------------------------------------------
def build_stats_dashboard(m: dict) -> str:
    W, H = 1200, 336

    months = m["month_items"]
    max_val = max((v for _, v in months), default=1) or 1
    bar_colors = ["#6366f1", "#0ea5e9", "#06b6d4", "#8b5cf6", "#cbd5e1", "#10b981", "#059669", "#f59e0b", "#ec4899", "#a855f7", "#f97316", "#e11d48"]
    bars_svg = []
    chart_x, chart_y, chart_h = 398, 250, 152
    step = 34
    for i, (ym, val) in enumerate(months):
        bx = chart_x + i * step
        bh = max(5 if val > 0 else 2, (val / max_val) * chart_h)
        by = chart_y - bh
        col = bar_colors[i % len(bar_colors)] if val > 0 else "#e2e8f0"
        mlabel = dt.datetime.strptime(ym, "%Y-%m").strftime("%b")
        bars_svg.append(f'''
      <rect x="{bx}" y="{by:.1f}" width="22" height="{bh:.1f}" rx="5" fill="{col}">
        <animate attributeName="height" values="0;{bh:.1f}" dur="{0.85 + i*0.05:.2f}s" fill="freeze"/>
        <animate attributeName="y" values="{chart_y};{by:.1f}" dur="{0.85 + i*0.05:.2f}s" fill="freeze"/>
      </rect>
      <text x="{bx+11}" y="{by-6:.1f}" text-anchor="middle" fill="#334155" font-family="{FONT_MONO}" font-size="9.5" font-weight="700">{val if val > 0 else ''}</text>
      <text x="{bx+11}" y="{chart_y+16}" text-anchor="middle" fill="#64748b" font-family="{FONT_MONO}" font-size="9.5" font-weight="600">{mlabel}</text>''')

    lt = m["lang_totals"] or {"Python": 713, "TypeScript": 232, "JavaScript": 13, "HTML": 10, "C++": 7, "Other": 25}
    total_bytes = sum(lt.values()) or 1
    top_langs = sorted(lt.items(), key=lambda x: -x[1])[:5]
    other_bytes = total_bytes - sum(v for _, v in top_langs)
    if other_bytes > 0:
        top_langs.append(("TeX/Shell/Other", other_bytes))

    lang_colors = {
        "Python": "#0ea5e9",
        "TypeScript": "#8b5cf6",
        "JavaScript": "#f59e0b",
        "HTML": "#f43f5e",
        "C++": "#10b981",
        "TeX/Shell/Other": "#ec4899",
    }
    palette_fb = ["#0ea5e9", "#8b5cf6", "#f59e0b", "#f43f5e", "#10b981", "#ec4899"]
    radius = 60
    circ = 2 * math.pi * radius
    offset = 0.0
    donut_svg = []
    legend_svg = []
    for i, (lname, lbytes) in enumerate(top_langs):
        frac = lbytes / total_bytes
        seg = frac * circ
        col = lang_colors.get(lname, palette_fb[i % len(palette_fb)])
        donut_svg.append(
            f'<circle r="{radius}" fill="none" stroke="{col}" stroke-width="18" '
            f'stroke-dasharray="{seg:.2f} {circ:.2f}" stroke-dashoffset="{-offset:.2f}" '
            f'transform="rotate(-90)"/>'
        )
        offset += seg
        pct = frac * 100
        ly = 132 + i * 24
        legend_svg.append(f'''
      <rect x="996" y="{ly-9}" width="10" height="10" rx="3" fill="{col}"/>
      <text x="1014" y="{ly}" fill="#1e293b" font-family="{FONT_SANS}" font-size="11.5" font-weight="600">{esc(lname)}</text>
      <text x="1152" y="{ly}" text-anchor="end" fill="{col}" font-family="{FONT_MONO}" font-size="11" font-weight="700">{pct:.1f}%</text>''')

    kpis = [
        ("TOTAL CONTRIBS", str(m["total_contributions"]), "#0284c7", "#f0f9ff"),
        ("COMMITS", str(m["commits"]), "#db2777", "#fdf2f8"),
        ("PUBLIC REPOS", str(m["public_repos"]), "#7c3aed", "#f5f3ff"),
        ("TOTAL STARS", str(m["total_stars"]), "#d97706", "#fffbeb"),
        ("PRIVATE CONTRIBS", str(m["private_contribs"]), "#059669", "#ecfdf5"),
        ("ACTIVE DAYS", str(m["active_days"]), "#ea580c", "#fff7ed"),
    ]
    kpi_svg = []
    for i, (k, v, col, bg) in enumerate(kpis):
        col_i = i % 2
        row_i = i // 2
        kx = 34 + col_i * 162
        ky = 84 + row_i * 72
        kpi_svg.append(f'''
      <g transform="translate({kx}, {ky})">
        <rect width="148" height="60" rx="12" fill="{bg}" stroke="{col}" stroke-opacity="0.28" stroke-width="1.2"/>
        <text x="14" y="21" fill="#475569" font-family="{FONT_MONO}" font-size="9.2" font-weight="700" letter-spacing="0.6">{k}</text>
        <text x="14" y="47" fill="{col}" font-family="{FONT_SANS}" font-size="26" font-weight="800">{v}</text>
      </g>''')

    pm_name = dt.datetime.strptime(m["peak_month"][0], "%Y-%m").strftime("%b %Y") if m["peak_month"][0] else "—"
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="Live GitHub Analytics Dashboard">
  <defs>
    <linearGradient id="stTop" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#0ea5e9"/>
      <stop offset="33%" stop-color="#ec4899"/>
      <stop offset="66%" stop-color="#f59e0b"/>
      <stop offset="100%" stop-color="#10b981"/>
    </linearGradient>
    <clipPath id="stClip"><rect x="1" y="1" width="{W-2}" height="{H-2}" rx="22"/></clipPath>
  </defs>

  <g clip-path="url(#stClip)">
    <rect width="{W}" height="{H}" fill="#ffffff"/>
    <rect width="{W}" height="5" fill="url(#stTop)"/>

    <circle cx="34" cy="30" r="5" fill="#10b981">
      <animate attributeName="opacity" values="1;0.35;1" dur="1.8s" repeatCount="indefinite"/>
    </circle>
    <text x="48" y="34" fill="#0f172a" font-family="{FONT_MONO}" font-size="12" font-weight="700" letter-spacing="1.2">GITHUB TELEMETRY · @ISHWARIBHOYAR · AUTO-SYNCED</text>
    <text x="{W-30}" y="34" text-anchor="end" fill="#64748b" font-family="{FONT_MONO}" font-size="10.8" font-weight="600">PEAK MONTH: {pm_name.upper()} ({m['peak_month'][1]}) · MAX DAY: {m['max_day']['contributionCount']} ({m['max_day']['date']})</text>
    <line x1="28" y1="50" x2="{W-28}" y2="50" stroke="#e2e8f0" stroke-width="1.2"/>

    <text x="34" y="72" fill="#0f172a" font-family="{FONT_SANS}" font-size="13.5" font-weight="800">Live Activity Snapshot</text>
    {''.join(kpi_svg)}
    <text x="34" y="309" fill="#64748b" font-family="{FONT_MONO}" font-size="9.8" font-weight="600">PRs: {m['prs']} · Repos: {m['repos_created']} · Starred: {m['starred']} · Streak: {m['longest_streak']}d</text>

    <line x1="368" y1="68" x2="368" y2="306" stroke="#e2e8f0" stroke-width="1.2"/>

    <text x="398" y="72" fill="#0f172a" font-family="{FONT_SANS}" font-size="13.5" font-weight="800">Monthly Contribution Velocity (Last 12 Months)</text>
    <line x1="392" y1="250" x2="804" y2="250" stroke="#cbd5e1" stroke-width="1.2"/>
    {''.join(bars_svg)}
    <text x="398" y="295" fill="#64748b" font-family="{FONT_MONO}" font-size="10" font-weight="600">Includes public &amp; restricted contributions · Peak sprint: Nov 2026 (116)</text>

    <line x1="824" y1="68" x2="824" y2="306" stroke="#e2e8f0" stroke-width="1.2"/>

    <text x="850" y="72" fill="#0f172a" font-family="{FONT_SANS}" font-size="13.5" font-weight="800">Codebase Languages (By Bytes)</text>
    <g transform="translate(918, 188)">
      {''.join(donut_svg)}
      <circle r="43" fill="#ffffff"/>
      <text y="-2" text-anchor="middle" fill="#0284c7" font-family="{FONT_SANS}" font-size="20" font-weight="800">{top_langs[0][1]/total_bytes*100:.0f}%</text>
      <text y="14" text-anchor="middle" fill="#475569" font-family="{FONT_MONO}" font-size="10" font-weight="600">{esc(top_langs[0][0])}</text>
    </g>
    {''.join(legend_svg)}
  </g>
  <rect x="1" y="1" width="{W-2}" height="{H-2}" rx="22" fill="none" stroke="#e2e8f0" stroke-width="1.6"/>
</svg>'''


# ---------------------------------------------------------------------------
# 7. SUNSET PASTEL CONTRIBUTION HEATMAP (Light Theme)
# ---------------------------------------------------------------------------
def build_contribution_heatmap(m: dict) -> str:
    weeks = m["weeks"][-53:]
    W, H = 1200, 246
    cell = 15.5
    gap = 4.5
    ox, oy = 62, 68

    def level_color(c: int) -> str:
        if c == 0:
            return "#f1f5f9"
        if c <= 3:
            return "#c4b5fd"
        if c <= 8:
            return "#a855f7"
        if c <= 16:
            return "#ec4899"
        if c <= 26:
            return "#f59e0b"
        return "#0ea5e9"

    cells = []
    month_labels = []
    prev_m = ""
    for wi, week in enumerate(weeks):
        x = ox + wi * (cell + gap)
        for di, day in enumerate(week["contributionDays"]):
            y = oy + di * (cell + gap)
            cnt = day["contributionCount"]
            col = level_color(cnt)
            if di == 0:
                mm = day["date"][:7]
                if mm != prev_m:
                    prev_m = mm
                    ml = dt.datetime.strptime(mm, "%Y-%m").strftime("%b")
                    month_labels.append(f'<text x="{x:.1f}" y="{oy-12}" fill="#64748b" font-family="{FONT_MONO}" font-size="10.5" font-weight="600">{ml}</text>')
            anim = ""
            if cnt >= 17:
                anim = f'<animate attributeName="opacity" values="0.72;1;0.72" dur="{2.0 + (wi % 5)*0.3:.1f}s" repeatCount="indefinite"/>'
            cells.append(
                f'<rect x="{x:.1f}" y="{y:.1f}" width="{cell}" height="{cell}" rx="4" fill="{col}" '
                f'stroke="{"#e2e8f0" if cnt == 0 else col}" stroke-opacity="{"0.9" if cnt == 0 else "0.25"}" stroke-width="0.7">{anim}</rect>'
            )

    day_labels = [(1, "Mon"), (3, "Wed"), (5, "Fri")]
    dlabels_svg = "".join(
        f'<text x="48" y="{oy + idx*(cell+gap) + 12:.1f}" text-anchor="end" fill="#64748b" font-family="{FONT_MONO}" font-size="10" font-weight="600">{lbl}</text>'
        for idx, lbl in day_labels
    )

    end_x = ox + len(weeks) * (cell + gap) - 10
    legend_cols = ["#f1f5f9", "#c4b5fd", "#a855f7", "#ec4899", "#f59e0b", "#0ea5e9"]
    legend = "".join(
        f'<rect x="{972 + i*20}" y="212" width="13" height="13" rx="3" fill="{c}" stroke="#cbd5e1" stroke-width="0.5"/>'
        for i, c in enumerate(legend_cols)
    )

    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="Contribution Spectrum Heatmap">
  <defs>
    <linearGradient id="hmTop" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#8b5cf6"/>
      <stop offset="35%" stop-color="#ec4899"/>
      <stop offset="70%" stop-color="#f59e0b"/>
      <stop offset="100%" stop-color="#0ea5e9"/>
    </linearGradient>
    <linearGradient id="scanLight" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#0ea5e9" stop-opacity="0"/>
      <stop offset="50%" stop-color="#0ea5e9" stop-opacity="0.16"/>
      <stop offset="100%" stop-color="#0ea5e9" stop-opacity="0"/>
    </linearGradient>
    <clipPath id="hmClip"><rect x="{ox}" y="{oy}" width="{end_x-ox+8}" height="{7*(cell+gap)}"/></clipPath>
    <clipPath id="hmCard"><rect x="1" y="1" width="{W-2}" height="{H-2}" rx="20"/></clipPath>
  </defs>
  <g clip-path="url(#hmCard)">
    <rect width="{W}" height="{H}" fill="#ffffff"/>
    <rect width="{W}" height="5" fill="url(#hmTop)"/>
    <text x="28" y="32" fill="#0f172a" font-family="{FONT_MONO}" font-size="11.5" font-weight="700" letter-spacing="1.2">CONTRIBUTION SPECTRUM · {m['total_contributions']} CONTRIBUTIONS IN THE LAST YEAR</text>
    <text x="{W-28}" y="32" text-anchor="end" fill="#0284c7" font-family="{FONT_MONO}" font-size="10.5" font-weight="700">AUTO-UPDATED DAILY</text>
    {''.join(month_labels)}
    {dlabels_svg}
    {''.join(cells)}
    <g clip-path="url(#hmClip)">
      <rect x="{ox}" y="{oy-4}" width="64" height="{7*(cell+gap)+8}" fill="url(#scanLight)">
        <animate attributeName="x" values="{ox-64};{end_x+20};{ox-64}" dur="9s" repeatCount="indefinite"/>
      </rect>
    </g>
    <text x="28" y="223" fill="#64748b" font-family="{FONT_MONO}" font-size="10" font-weight="600">Peak Day: {m['max_day']['date']} ({m['max_day']['contributionCount']} contributions) · Active Days: {m['active_days']}</text>
    <text x="938" y="223" fill="#64748b" font-family="{FONT_MONO}" font-size="10" font-weight="600">Less</text>
    {legend}
    <text x="1096" y="223" fill="#64748b" font-family="{FONT_MONO}" font-size="10" font-weight="600">More</text>
  </g>
  <rect x="1" y="1" width="{W-2}" height="{H-2}" rx="20" fill="none" stroke="#e2e8f0" stroke-width="1.6"/>
</svg>'''


# ---------------------------------------------------------------------------
# 8. CAREER & MILESTONE TIMELINE (Clean Light Editorial)
# ---------------------------------------------------------------------------
def build_experience_timeline() -> str:
    W, H = 1200, 250
    milestones = [
        ("2024", "Eureka Zonal", "IIT Bombay E-Cell\n& NIIT Cert.", "#6366f1", True),
        ("FEB '25", "PIC '25 Winner", "Patent Gems · Hon.\nNitin Gadkari", "#d97706", False),
        ("FEB '25", "ComputSav 2×", "2nd Prize Paper\n& Project", "#db2777", True),
        ("DEC '25", "SIH '25 Top 5", "1st Runner-Up\n68K+ Teams", "#0284c7", False),
        ("FEB '26", "ITNetworkZ", "AI / QA Intern\n(Nagpur)", "#059669", True),
        ("Q1 '26", "CODEX & Sprint", "2nd & 1st\nRunner-Ups", "#ea580c", False),
        ("OCT '26", "IJRASET #85419", "IVERI-Hyperion\nPaper + DOI", "#7c3aed", True),
        ("DEC '26", "Cerevora Tech", "AI Engineer\nIntern (Present)", "#e11d48", False),
    ]
    x0, x1 = 92, W - 92
    y_line = 138
    step = (x1 - x0) / (len(milestones) - 1)
    nodes = []
    for i, (date, title, desc, col, top) in enumerate(milestones):
        cx = x0 + i * step
        d_lines = desc.split("\n")
        if top:
            stem_y1, stem_y2 = y_line - 12, y_line - 34
            txt_y_date = y_line - 84
            txt_y_title = y_line - 66
            txt_y_d1 = y_line - 49
            txt_y_d2 = y_line - 36
        else:
            stem_y1, stem_y2 = y_line + 12, y_line + 34
            txt_y_date = y_line + 50
            txt_y_title = y_line + 68
            txt_y_d1 = y_line + 84
            txt_y_d2 = y_line + 97
        nodes.append(f'''
    <line x1="{cx:.1f}" y1="{stem_y1}" x2="{cx:.1f}" y2="{stem_y2}" stroke="{col}" stroke-width="2" stroke-opacity="0.55"/>
    <circle cx="{cx:.1f}" cy="{y_line}" r="11" fill="#ffffff" stroke="{col}" stroke-width="2.6"/>
    <circle cx="{cx:.1f}" cy="{y_line}" r="4.5" fill="{col}">
      <animate attributeName="r" values="3.5;5.6;3.5" dur="{2.2 + i*0.25:.2f}s" repeatCount="indefinite"/>
    </circle>
    <text x="{cx:.1f}" y="{txt_y_date}" text-anchor="middle" fill="{col}" font-family="{FONT_MONO}" font-size="10.2" font-weight="700">{esc(date)}</text>
    <text x="{cx:.1f}" y="{txt_y_title}" text-anchor="middle" fill="#0f172a" font-family="{FONT_SANS}" font-size="13.5" font-weight="800">{esc(title)}</text>
    <text x="{cx:.1f}" y="{txt_y_d1}" text-anchor="middle" fill="#475569" font-family="{FONT_SANS}" font-size="10.5">{esc(d_lines[0])}</text>
    <text x="{cx:.1f}" y="{txt_y_d2}" text-anchor="middle" fill="#64748b" font-family="{FONT_SANS}" font-size="10.5">{esc(d_lines[1])}</text>''')

    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="Experience and Milestone Timeline 2024 to 2026">
  <defs>
    <linearGradient id="tlSpine" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#6366f1"/>
      <stop offset="25%" stop-color="#f59e0b"/>
      <stop offset="50%" stop-color="#0ea5e9"/>
      <stop offset="75%" stop-color="#8b5cf6"/>
      <stop offset="100%" stop-color="#e11d48"/>
    </linearGradient>
    <clipPath id="tlClip"><rect x="1" y="1" width="{W-2}" height="{H-2}" rx="20"/></clipPath>
  </defs>
  <g clip-path="url(#tlClip)">
    <rect width="{W}" height="{H}" fill="#ffffff"/>
    <rect width="{W}" height="5" fill="url(#tlSpine)"/>
    <text x="28" y="29" fill="#0f172a" font-family="{FONT_MONO}" font-size="11.2" font-weight="700" letter-spacing="1.2">EXPERIENCE &amp; MILESTONE TIMELINE · 2024 → 2026</text>
    <rect x="{x0}" y="{y_line-2}" width="{x1-x0}" height="4" rx="2" fill="url(#tlSpine)"/>
    <circle cy="{y_line}" r="6" fill="#0f172a" stroke="#ffffff" stroke-width="2">
      <animate attributeName="cx" values="{x0};{x1};{x0}" dur="7.5s" repeatCount="indefinite"/>
    </circle>
    {''.join(nodes)}
  </g>
  <rect x="1" y="1" width="{W-2}" height="{H-2}" rx="20" fill="none" stroke="#e2e8f0" stroke-width="1.6"/>
</svg>'''


# ---------------------------------------------------------------------------
# 9. ANIMATED SKILLS SPECTRUM (Light Pastel Chips — Perfectly Centered!)
# ---------------------------------------------------------------------------
def build_skills_spectrum() -> str:
    W, H = 1200, 148
    rows = [
        [
            ("Hybrid RAG", "#0284c7", "#e0f2fe"),
            ("FAISS", "#2563eb", "#dbeafe"),
            ("BM25", "#be123c", "#ffe4e6"),
            ("RRF Fusion", "#b45309", "#fef3c7"),
            ("Cross-Encoders", "#6d28d9", "#ede9fe"),
            ("ChromaDB", "#c2410c", "#ffedd5"),
            ("Laya Guardrails", "#be185d", "#fce7f3"),
            ("Mamba-2 SSM", "#047857", "#d1fae5"),
            ("Titans Memory", "#7e22ce", "#f3e8ff"),
        ],
        [
            ("Python", "#0284c7", "#e0f2fe"),
            ("FastAPI", "#047857", "#d1fae5"),
            ("PyTorch", "#c2410c", "#ffedd5"),
            ("Triton 3.0", "#6d28d9", "#ede9fe"),
            ("TypeScript", "#1d4ed8", "#dbeafe"),
            ("React 18/19", "#0369a1", "#e0f2fe"),
            ("Next.js 14", "#334155", "#f1f5f9"),
            ("C++ / Kotlin", "#0f766e", "#ccfbf1"),
            ("Docker", "#0284c7", "#e0f2fe"),
            ("Gemini & GPT", "#be185d", "#fce7f3"),
        ],
    ]
    elements = []
    for ri, row in enumerate(rows):
        y = 48 + ri * 46
        widths = [max(74, len(t) * 6.9 + 34) for t, _, _ in row]
        gap = 8
        total_w = sum(widths) + gap * (len(row) - 1)
        x = (W - total_w) / 2
        for ci, ((label, fg, bg), pw) in enumerate(zip(row, widths)):
            dur = 2.8 + (ci % 4) * 0.4 + ri * 0.3
            elements.append(f'''
    <g transform="translate({x:.1f}, {y})">
      <rect width="{pw:.1f}" height="34" rx="17" fill="{bg}" stroke="{fg}" stroke-opacity="0.35" stroke-width="1.2"/>
      <circle cx="14" cy="17" r="3.6" fill="{fg}">
        <animate attributeName="opacity" values="0.5;1;0.5" dur="{dur:.2f}s" repeatCount="indefinite"/>
      </circle>
      <text x="24" y="21.2" fill="{fg}" font-family="{FONT_MONO}" font-size="11" font-weight="700">{esc(label)}</text>
    </g>''')
            x += pw + gap

    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="Core Engineering Arsenal">
  <defs>
    <linearGradient id="skTop" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#0ea5e9"/>
      <stop offset="33%" stop-color="#8b5cf6"/>
      <stop offset="66%" stop-color="#ec4899"/>
      <stop offset="100%" stop-color="#10b981"/>
    </linearGradient>
    <clipPath id="skClip"><rect x="1" y="1" width="{W-2}" height="{H-2}" rx="18"/></clipPath>
  </defs>
  <g clip-path="url(#skClip)">
    <rect width="{W}" height="{H}" fill="#fcfdff"/>
    <rect width="{W}" height="5" fill="url(#skTop)"/>
    <text x="{W/2}" y="30" text-anchor="middle" fill="#475569" font-family="{FONT_MONO}" font-size="10.8" font-weight="700" letter-spacing="1.8">CORE ENGINEERING ARSENAL · RETRIEVAL · FOUNDATIONS · FULL-STACK</text>
    {''.join(elements)}
  </g>
  <rect x="1" y="1" width="{W-2}" height="{H-2}" rx="18" fill="none" stroke="#e2e8f0" stroke-width="1.6"/>
</svg>'''


# ---------------------------------------------------------------------------
# 10. WARM SUNLIT WAVE FOOTER (Light Theme)
# ---------------------------------------------------------------------------
def build_footer_wave() -> str:
    W, H = 1200, 174
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="Footer Wave">
  <defs>
    <linearGradient id="fBg" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#fffdf9"/>
      <stop offset="50%" stop-color="#f8f9ff"/>
      <stop offset="100%" stop-color="#f2fbff"/>
    </linearGradient>
    <linearGradient id="w1" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#a5b4fc" stop-opacity="0.72"/>
      <stop offset="50%" stop-color="#f9a8d4" stop-opacity="0.72"/>
      <stop offset="100%" stop-color="#fde68a" stop-opacity="0.72"/>
    </linearGradient>
    <linearGradient id="w2" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#7dd3fc" stop-opacity="0.78"/>
      <stop offset="50%" stop-color="#c4b5fd" stop-opacity="0.78"/>
      <stop offset="100%" stop-color="#6ee7b7" stop-opacity="0.78"/>
    </linearGradient>
    <linearGradient id="w3" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#4f46e5"/>
      <stop offset="45%" stop-color="#db2777"/>
      <stop offset="100%" stop-color="#0284c7"/>
    </linearGradient>
    <clipPath id="fClip"><rect x="1" y="1" width="{W-2}" height="{H-2}" rx="20"/></clipPath>
  </defs>
  <g clip-path="url(#fClip)">
    <rect width="{W}" height="{H}" fill="url(#fBg)"/>
    <path d="M0,98 Q200,66 400,98 T800,98 T1200,98 L1200,174 L0,174 Z" fill="url(#w1)">
      <animate attributeName="d" values="M0,98 Q200,66 400,98 T800,98 T1200,98 L1200,174 L0,174 Z;M0,112 Q200,136 400,102 T800,110 T1200,94 L1200,174 L0,174 Z;M0,98 Q200,66 400,98 T800,98 T1200,98 L1200,174 L0,174 Z" dur="8s" repeatCount="indefinite"/>
    </path>
    <path d="M0,114 Q250,144 500,112 T1000,116 T1200,110 L1200,174 L0,174 Z" fill="url(#w2)">
      <animate attributeName="d" values="M0,114 Q250,144 500,112 T1000,116 T1200,110 L1200,174 L0,174 Z;M0,106 Q250,82 500,116 T1000,98 T1200,116 L1200,174 L0,174 Z;M0,114 Q250,144 500,112 T1000,116 T1200,110 L1200,174 L0,174 Z" dur="6.5s" repeatCount="indefinite"/>
    </path>
    <path d="M0,134 Q300,118 600,136 T1200,130 L1200,174 L0,174 Z" fill="url(#w3)">
      <animate attributeName="d" values="M0,134 Q300,118 600,136 T1200,130 L1200,174 L0,174 Z;M0,130 Q300,146 600,126 T1200,138 L1200,174 L0,174 Z;M0,134 Q300,118 600,136 T1200,130 L1200,174 L0,174 Z" dur="5.5s" repeatCount="indefinite"/>
    </path>
    <text x="{W/2}" y="48" text-anchor="middle" fill="#0f172a" font-family="{FONT_SANS}" font-size="19" font-weight="800" letter-spacing="-0.2">Let&apos;s build accountable, human-centered AI systems together.</text>
    <text x="{W/2}" y="72" text-anchor="middle" fill="#64748b" font-family="{FONT_MONO}" font-size="11" font-weight="600" letter-spacing="1">OPEN TO APPLIED AI · ML SYSTEMS · PRODUCT MANAGEMENT · RESEARCH COLLABS</text>
    <text x="{W/2}" y="159" text-anchor="middle" fill="#ffffff" font-family="{FONT_MONO}" font-size="10.8" font-weight="700" letter-spacing="0.9">BUILT BY ISHWARI BHOYAR · NAGPUR, INDIA · STAR REPOS YOU FIND USEFUL</text>
  </g>
  <rect x="1" y="1" width="{W-2}" height="{H-2}" rx="20" fill="none" stroke="#e2e8f0" stroke-width="1.6"/>
</svg>'''


def main() -> None:
    stats = load_stats()
    m = compute_metrics(stats)
    outputs = {
        "hero-banner.svg": build_hero_banner(m),
        "divider-aurora.svg": build_divider(),
        "about-spotlight.svg": build_about_spotlight(),
        "rag-pipeline.svg": build_rag_pipeline(),
        "hyperion-bench.svg": build_hyperion_bench(),
        "stats-dashboard.svg": build_stats_dashboard(m),
        "contribution-heatmap.svg": build_contribution_heatmap(m),
        "experience-timeline.svg": build_experience_timeline(),
        "skills-spectrum.svg": build_skills_spectrum(),
        "footer-wave.svg": build_footer_wave(),
    }
    for fname, content in outputs.items():
        (ASSETS_DIR / fname).write_text(content, encoding="utf-8")
        print(f"Generated assets/{fname} ({len(content):,} bytes)")


if __name__ == "__main__":
    main()
