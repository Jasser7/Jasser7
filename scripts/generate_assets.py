#!/usr/bin/env python3
"""Build the profile SVG cards from this account's real GitHub data.

Writes assets/heatmap.svg, assets/activity.svg and assets/languages.svg.
Everything comes from GitHub itself: the public contribution calendar,
the public events feed and each repository's language breakdown.
"""
import json
import os
import re
import sys
import urllib.request
from datetime import datetime

USER = "Jasser7"
OUT_DIR = "assets"
TOKEN = os.environ.get("GITHUB_TOKEN", "").strip()

BG = "#0b0b0b"
PANEL = "#0d0d0d"
BORDER = "#2a0b0b"
TEXT = "#e6e6e6"
DIM = "#8a8a8a"
RED = "#ff2d2d"
MONO = "ui-monospace,SFMono-Regular,Menlo,Consolas,monospace"
SANS = "-apple-system,BlinkMacSystemFont,Segoe UI,Helvetica,Arial,sans-serif"
LEVELS = ["#1b0d0d", "#4a1212", "#8f1d1d", "#d62828", "#ff4d4d"]


def _get(url, accept="application/vnd.github+json"):
    req = urllib.request.Request(url)
    req.add_header("User-Agent", "profile-assets")
    req.add_header("Accept", accept)
    if TOKEN:
        req.add_header("Authorization", "Bearer " + TOKEN)
    with urllib.request.urlopen(req, timeout=45) as resp:
        return resp.read().decode("utf-8", "replace")


def api(path):
    return json.loads(_get("https://api.github.com" + path))


def esc(value):
    return (
        str(value)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def write(name, body):
    os.makedirs(OUT_DIR, exist_ok=True)
    path = os.path.join(OUT_DIR, name)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(body)
    print("wrote %s (%d bytes)" % (path, len(body)))


def contributions():
    """Day-by-day counts from the public contribution calendar fragment."""
    html = _get("https://github.com/users/%s/contributions" % USER, accept="text/html")
    counts = {}
    for target, label in re.findall(
        r'<tool-tip[^>]*for="([^"]+)"[^>]*>([^<]*)</tool-tip>', html
    ):
        label = label.strip()
        if label.startswith("No contributions"):
            counts[target] = 0
        else:
            match = re.match(r"(\d+)\s+contribution", label)
            if match:
                counts[target] = int(match.group(1))
    days = []
    for tag in re.findall(r"<td[^>]*data-date=\"[^\"]+\"[^>]*>", html):
        date = re.search(r'data-date="([^"]+)"', tag)
        level = re.search(r'data-level="(\d)"', tag)
        cell_id = re.search(r'id="([^"]+)"', tag)
        if not (date and level and cell_id):
            continue
        days.append(
            {
                "date": date.group(1),
                "level": int(level.group(1)),
                "count": counts.get(cell_id.group(1), 0),
            }
        )
    if not days:
        raise SystemExit("no contribution cells parsed")
    days.sort(key=lambda d: d["date"])
    return days


def heatmap_svg(days):
    cell, gap = 13, 4
    pitch = cell + gap
    left, top = 62, 66
    weeks = []
    current = None
    for day in days:
        weekday = datetime.strptime(day["date"], "%Y-%m-%d").weekday()
        if current is None or weekday == 0:
            current = []
            weeks.append(current)
        current.append(day)
    width = left + len(weeks) * pitch + 34
    height = top + 7 * pitch + 74
    total = sum(d["count"] for d in days)
    first = days[0]["date"]
    last = days[-1]["date"]

    out = []
    out.append(
        '<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d" role="img" aria-label="Contribution heatmap">'
        % (width, height, width, height)
    )
    out.append(
        '<rect x="0.5" y="0.5" width="%d" height="%d" rx="12" fill="%s" stroke="%s"/>'
        % (width - 1, height - 1, BG, BORDER)
    )
    out.append(
        '<text x="24" y="36" font-family="%s" font-size="15" font-weight="600" fill="%s" letter-spacing="0.6">CONTRIBUTIONS</text>'
        % (MONO, RED)
    )
    out.append(
        '<text x="%d" y="36" text-anchor="end" font-family="%s" font-size="13" fill="%s">%d in the last year</text>'
        % (width - 24, MONO, DIM, total)
    )
    for row, name in ((0, "Mon"), (2, "Wed"), (4, "Fri")):
        out.append(
            '<text x="%d" y="%d" text-anchor="end" font-family="%s" font-size="11" fill="%s">%s</text>'
            % (left - 12, top + row * pitch + cell - 1, MONO, DIM, name)
        )
    seen = set()
    for index, week in enumerate(weeks):
        for day in week:
            month = day["date"][:7]
            if month not in seen:
                seen.add(month)
                label = datetime.strptime(day["date"], "%Y-%m-%d").strftime("%b")
                out.append(
                    '<text x="%d" y="%d" font-family="%s" font-size="11" fill="%s">%s</text>'
                    % (left + index * pitch, top - 12, MONO, DIM, label)
            )
            weekday = datetime.strptime(day["date"], "%Y-%m-%d").weekday()
            out.append(
                '<rect x="%d" y="%d" width="%d" height="%d" rx="3" fill="%s"><title>%s: %d</title></rect>'
                % (
                    left + index * pitch,
                    top + weekday * pitch,
                    cell,
                    cell,
                    LEVELS[min(day["level"], 4)],
                    day["date"],
                    day["count"],
                )
            )
    legend_y = top + 7 * pitch + 24
    out.append(
        '<text x="24" y="%d" font-family="%s" font-size="11" fill="%s">%s to %s</text>'
        % (legend_y + 12, MONO, DIM, first, last)
    )
    legend_x = width - 24 - (5 * (cell + 4)) - 78
    out.append(
        '<text x="%d" y="%d" text-anchor="end" font-family="%s" font-size="11" fill="%s">Less</text>'
        % (legend_x - 10, legend_y + 12, MONO, DIM)
    )
    for step, color in enumerate(LEVELS):
        out.append(
            '<rect x="%d" y="%d" width="%d" height="%d" rx="3" fill="%s"/>'
            % (legend_x + step * (cell + 4), legend_y, cell, cell, color)
        )
    out.append(
        '<text x="%d" y="%d" font-family="%s" font-size="11" fill="%s">More</text>'
        % (legend_x + 5 * (cell + 4) + 6, legend_y + 12, MONO, DIM)
    )
    out.append("</svg>")
    return "\n".join(out) + "\n"


def recent_commits():
    """Latest commits from the most recently pushed public repos."""
    repos = api("/users/%s/repos?per_page=100&sort=pushed" % USER)
    rows = []
    for repo in repos[:8]:
        if repo.get("fork"):
            continue
        short = repo["name"]
        if short.lower() == USER.lower():
            continue  # the profile repo itself is meta, not work
        try:
            commits = api("/repos/%s/commits?per_page=5" % repo["full_name"])
        except Exception as exc:  # noqa: BLE001
            print("skip commits for %s: %s" % (short, exc), file=sys.stderr)
            continue
        for item in commits[:2]:
            commit = item.get("commit") or {}
            author = item.get("author") or {}
            if author.get("login") and author["login"] != USER:
                continue
            date = ((commit.get("author") or {}).get("date") or "")[:10]
            message = (commit.get("message") or "").split("\n")[0].strip()
            if not (date and message):
                continue
            if len(message) > 74:
                message = message[:71].rstrip() + "..."
            rows.append((date, message, short))
    rows.sort(key=lambda r: r[0], reverse=True)
    deduped = []
    seen = set()
    for row in rows:
        key = (row[0], row[1])
        if key in seen:
            continue
        seen.add(key)
        deduped.append(row)
    return deduped[:7]


def activity_svg(rows):
    width = 1100
    row_h = 34
    height = 74 + row_h * max(len(rows), 1) + 18
    out = []
    out.append(
        '<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d" role="img" aria-label="Recent activity">'
        % (width, height, width, height)
    )
    out.append(
        '<rect x="0.5" y="0.5" width="%d" height="%d" rx="12" fill="%s" stroke="%s"/>'
        % (width - 1, height - 1, BG, BORDER)
    )
    out.append(
        '<text x="24" y="38" font-family="%s" font-size="15" font-weight="600" fill="%s" letter-spacing="0.6">RECENT ACTIVITY</text>'
        % (MONO, RED)
    )
    out.append(
        '<text x="%d" y="38" text-anchor="end" font-family="%s" font-size="13" fill="%s">latest commits, from the repos</text>'
        % (width - 24, MONO, DIM)
    )
    if not rows:
        out.append(
            '<text x="24" y="80" font-family="%s" font-size="13" fill="%s">No public activity yet.</text>'
            % (MONO, DIM)
        )
    for index, (date, label, repo) in enumerate(rows):
        y = 74 + index * row_h
        try:
            shown = datetime.strptime(date, "%Y-%m-%d").strftime("%b %d")
        except ValueError:
            shown = date
        out.append(
            '<text x="24" y="%d" font-family="%s" font-size="12" fill="%s">%s</text>'
            % (y, MONO, DIM, shown)
        )
        out.append('<circle cx="106" cy="%d" r="4" fill="%s"/>' % (y - 4, RED))
        out.append(
            '<text x="126" y="%d" font-family="%s" font-size="13" fill="%s">%s</text>'
            % (y, SANS, TEXT, esc(label))
        )
        out.append(
            '<text x="%d" y="%d" text-anchor="end" font-family="%s" font-size="12" fill="%s">%s</text>'
            % (width - 24, y, MONO, DIM, esc(repo))
        )
    out.append("</svg>")
    return "\n".join(out) + "\n"


def languages():
    repos = api("/users/%s/repos?per_page=100&sort=updated" % USER)
    totals = {}
    for repo in repos:
        if repo.get("fork"):
            continue
        try:
            langs = api("/repos/%s/languages" % repo["full_name"])
        except Exception as exc:  # noqa: BLE001
            print("skip %s: %s" % (repo["full_name"], exc), file=sys.stderr)
            continue
        for name, size in langs.items():
            totals[name] = totals.get(name, 0) + int(size)
    ranked = sorted(totals.items(), key=lambda kv: kv[1], reverse=True)[:8]
    return ranked, sum(totals.values())


def languages_svg(ranked, grand_total):
    width = 1100
    row_h = 36
    height = 74 + row_h * max(len(ranked), 1) + 16
    out = []
    out.append(
        '<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d" role="img" aria-label="Languages">'
        % (width, height, width, height)
    )
    out.append(
        '<rect x="0.5" y="0.5" width="%d" height="%d" rx="12" fill="%s" stroke="%s"/>'
        % (width - 1, height - 1, BG, BORDER)
    )
    out.append(
        '<text x="24" y="38" font-family="%s" font-size="15" font-weight="600" fill="%s" letter-spacing="0.6">LANGUAGES</text>'
        % (MONO, RED)
    )
    out.append(
        '<text x="%d" y="38" text-anchor="end" font-family="%s" font-size="13" fill="%s">by bytes across public repos</text>'
        % (width - 24, MONO, DIM)
    )
    bar_x, bar_w = 170, 700
    shades = ["#ff2d2d", "#e52323", "#c81d1d", "#a81818", "#8a1414", "#6d1010", "#520c0c", "#3a0808"]
    for index, (name, size) in enumerate(ranked):
        y = 74 + index * row_h
        pct = (size / grand_total * 100) if grand_total else 0
        length = max(int(bar_w * size / ranked[0][1]), 4) if ranked else 4
        out.append(
            '<text x="24" y="%d" font-family="%s" font-size="13" fill="%s">%s</text>'
            % (y, MONO, TEXT, esc(name))
        )
        out.append(
            '<rect x="%d" y="%d" width="%d" height="14" rx="7" fill="%s"/>'
            % (bar_x, y - 11, bar_w, "#1a0a0a")
        )
        out.append(
            '<rect x="%d" y="%d" width="%d" height="14" rx="7" fill="%s"/>'
            % (bar_x, y - 11, length, shades[min(index, len(shades) - 1)])
        )
        out.append(
            '<text x="%d" y="%d" font-family="%s" font-size="12" fill="%s">%.1f%%</text>'
            % (bar_x + bar_w + 16, y, MONO, DIM, pct)
        )
    out.append("</svg>")
    return "\n".join(out) + "\n"


def main():
    # Each card is independent: a transient GitHub API failure (for example a
    # rate limit) must not fail the whole workflow or lose the other cards.
    # On failure the previously committed card is kept as-is.
    failures = 0

    try:
        days = contributions()
        write("heatmap.svg", heatmap_svg(days))
        print("total contributions in window: %d" % sum(d["count"] for d in days))
    except Exception as exc:  # noqa: BLE001
        failures += 1
        print("heatmap unavailable, keeping existing card: %s" % exc, file=sys.stderr)

    try:
        rows = recent_commits()
        write("activity.svg", activity_svg(rows))
    except Exception as exc:  # noqa: BLE001
        failures += 1
        print("activity unavailable, keeping existing card: %s" % exc, file=sys.stderr)

    try:
        ranked, grand_total = languages()
        if not ranked:
            raise ValueError("no language data")
        write("languages.svg", languages_svg(ranked, grand_total))
    except Exception as exc:  # noqa: BLE001
        failures += 1
        print("languages unavailable, keeping existing card: %s" % exc, file=sys.stderr)

    if failures == 3:
        raise SystemExit("all profile cards failed to generate")


if __name__ == "__main__":
    main()
