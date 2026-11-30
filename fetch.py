#!/usr/bin/env python3
"""Fetch the public CurseForge comments of every Aipickk project.

Relève les commentaires CurseForge publics de tous les projets d'Aipickk.

Writes / écrit :
  data/comments.json  - every project with its comments (newest first)
  data/status.json    - last check time and per-project counts
"""
import json
import re
import sys
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

MEMBER = "aipickk"
BASE = "https://www.curseforge.com"
UA = "Mozilla/5.0 (X11; Linux x86_64) AddonComments/1.0 (+https://github.com/Aipickk/AddonComments)"
DATA = Path(__file__).resolve().parent / "data"


def get(url, tries=3):
    for attempt in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*"})
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.read().decode("utf-8")
        except Exception as e:  # noqa: BLE001
            if attempt == tries - 1:
                raise
            print(f"retry {url}: {e}", file=sys.stderr)
            time.sleep(5 * (attempt + 1))


def projects():
    html = get(f"{BASE}/members/{MEMBER}/projects")
    flat = html.replace('\\\\\\"', '"').replace('\\"', '"')
    found = {}
    for m in re.finditer(r'\{"id":(\d+),"name":"([^"]+)","slug":"([^"]+)","gameId":(\d+),"gameSlug":"([^"]+)"', flat):
        pid, name, slug, _game, game_slug = m.groups()
        rest = flat[m.end():m.end() + 1500]
        dl = re.search(r'"downloads":(\d+)', rest)
        found[int(pid)] = {
            "id": int(pid),
            "name": name,
            "slug": slug,
            "url": f"{BASE}/{game_slug}/addons/{slug}",
            "downloads": int(dl.group(1)) if dl else None,
        }
    if not found:
        raise SystemExit("No project found on the member page (page layout changed?)")
    return sorted(found.values(), key=lambda p: p["name"])


def comments(pid):
    out, page, size = [], 0, 50
    while True:
        js = json.loads(get(f"{BASE}/api/v1/mods/{pid}/comments?page={page}&size={size}"))
        data = js.get("data") or []
        out.extend(data)
        total = (js.get("pagination") or {}).get("totalCount", len(out))
        if not data or len(out) >= total or page > 50:
            return out, total
        page += 1
        time.sleep(1)


def main():
    DATA.mkdir(exist_ok=True)
    now = datetime.now(timezone.utc)
    result = []
    for p in projects():
        c, total = comments(p["id"])
        result.append({**p, "commentCount": total, "comments": c})
        time.sleep(1)

    comments_path = DATA / "comments.json"
    new_text = json.dumps({"projects": result}, ensure_ascii=False, indent=2) + "\n"
    old_text = comments_path.read_text("utf-8") if comments_path.exists() else ""
    changed = new_text != old_text
    if changed:
        comments_path.write_text(new_text, "utf-8")

    status_path = DATA / "status.json"
    old_status = json.loads(status_path.read_text("utf-8")) if status_path.exists() else {}
    last_change = now.isoformat(timespec="seconds") if changed else old_status.get("lastChange")
    same_day = (old_status.get("checkedAt") or "")[:10] == now.date().isoformat()
    # status.json is rewritten when something changed, or once a day (keeps the repo active).
    if changed or not same_day:
        status = {
            "checkedAt": now.isoformat(timespec="seconds"),
            "lastChange": last_change,
            "projects": {p["slug"]: {"comments": p["commentCount"], "downloads": p["downloads"]} for p in result},
        }
        status_path.write_text(json.dumps(status, ensure_ascii=False, indent=2) + "\n", "utf-8")

    for p in result:
        print(f'{p["name"]}: {p["commentCount"]} comment(s), {p["downloads"]} download(s)')
    print("changed" if changed else "no change")


if __name__ == "__main__":
    main()
