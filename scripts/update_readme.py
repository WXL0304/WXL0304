"""Refresh the skill numbers and recent releases in README.md from published data (standard library only).

Usage: python scripts/update_readme.py        writes README.md only when a number or a release changed
"""
import json
import os
import re
import urllib.error
import urllib.request
from pathlib import Path

HUB = "https://wxl0304.github.io/ai-skills-hub"
REPOS = ["ai-skills-hub", "local-meeting-copilot", "ai-publishing-pipeline", "ai-explainer-studio", "applied-ai-research"]
README = Path(__file__).resolve().parent.parent / "README.md"


def get(url):
    headers = {"User-Agent": "profile-readme"}
    if url.startswith("https://api.github.com/") and os.environ.get("GITHUB_TOKEN"):
        headers["Authorization"] = f"Bearer {os.environ['GITHUB_TOKEN']}"
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=30) as r:
        return json.load(r)


def stats(skills, workflows):
    s = [a for a in skills if a["asset_type"] == "Skill"]
    own = sum(a["source"] == "Custom" for a in s)
    rows = [(len(s), "Skills tracked"), (own, "Built here"), (len(s) - own, "Official or third-party"),
            (sum(a["test_status"] == "Verified" for a in s), "Verified by a real run"), (len(workflows), "Active workflows")]
    mine = sum(a["source"] == "Custom" and a["test_status"] == "Verified" for a in s)
    note = (f"\n\n{own} original skills, {mine} of them verified by a real run. The other {len(s) - own} are official or third-party skills I use, not my own work. "
            "[What \"verified\" means](https://wxl0304.github.io/ai-skills-hub/research/#evaluation).")
    return "| " + " | ".join(t for _, t in rows) + " |\n|" + ":---:|" * len(rows) + "\n| " + " | ".join(f"**{n}**" for n, _ in rows) + " |" + note


def releases(items, known):
    """Use the date shown on the dashboard when it has one, so both pages agree; otherwise GitHub's UTC date."""
    day = {r["url"]: r["date"] for r in known}
    items = sorted((x for x in items if not x["draft"] and not x["prerelease"]), key=lambda x: x["published_at"], reverse=True)[:5]
    return "\n".join(f"- [{x['repo']} {x['tag_name']}]({x['html_url']}), {day.get(x['html_url'], x['published_at'][:10])}" for x in items)


def replace(text, name, content):
    new, n = re.subn(rf"(<!-- {name} starts -->\n).*?(<!-- {name} ends -->)", lambda m: f"{m[1]}{content}\n{m[2]}", text, flags=re.S)
    if n != 1:
        raise SystemExit(f"README.md needs one {name} section, found {n}")
    return new


def main():
    old = README.read_text(encoding="utf-8")
    skills, workflows = get(f"{HUB}/data/skills.public.json")["assets"], get(f"{HUB}/data/workflows.public.json")["assets"]
    found = [{**x, "repo": r} for r in REPOS for x in get(f"https://api.github.com/repos/WXL0304/{r}/releases?per_page=5")]
    try:
        known = get(f"{HUB}/data/releases.json")
    except urllib.error.HTTPError:
        known = []
    if not skills or not found:
        raise SystemExit("The published data is empty, so README.md was left alone.")
    new = replace(replace(old, "stats", stats(skills, workflows)), "releases", releases(found, known))
    if new != old:
        README.write_text(new, encoding="utf-8", newline="\n")
    print("README updated." if new != old else "Nothing changed.")


if __name__ == "__main__":
    main()
