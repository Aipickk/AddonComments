#!/usr/bin/env python3
"""Fetch the public CurseForge comments of every Aipickk project.

Relève les commentaires CurseForge publics de tous les projets d'Aipickk.

Writes / écrit :
  data/comments.json  - every project with its comments (newest first)
  data/status.json    - last check time and per-project counts
"""
import json
import os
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


API = "https://api.curseforge.com/v1"


def api_download_counts(items, key):
    """Download counts from the official CurseForge API (needs an API key).

    Nombre de téléchargements depuis l'API officielle de CurseForge (clé
    d'API dans le secret GitHub CURSEFORGE_API_KEY).
    """
    errors = []
    for p in items:
        try:
            req = urllib.request.Request(
                f"{API}/mods/{p['id']}",
                headers={"x-api-key": key, "Accept": "application/json", "User-Agent": UA},
            )
            with urllib.request.urlopen(req, timeout=30) as r:
                mod = json.loads(r.read().decode("utf-8")).get("data") or {}
            if isinstance(mod.get("downloadCount"), (int, float)):
                p["downloads"] = int(mod["downloadCount"])
            if mod.get("name"):
                p["name"] = mod["name"]
            # A renamed project keeps its id but gets a new address: follow it.
            # Un projet renommé garde son numéro mais change d'adresse : la suivre.
            if mod.get("slug"):
                p["slug"] = mod["slug"]
            url = (mod.get("links") or {}).get("websiteUrl")
            if url:
                p["url"] = url
        except Exception as e:  # noqa: BLE001
            # Never print the key: only the project and the error.
            errors.append(f'{p.get("slug")}: CurseForge API {getattr(e, "code", "") or type(e).__name__}')
        time.sleep(0.5)
    return errors


def known_projects():
    """Projects already seen (data/projects.json, data/comments.json).

    Projets déjà vus, utilisés si la page de membre est bloquée.
    """
    known = {}
    for name in ("comments.json", "projects.json"):
        path = DATA / name
        if not path.exists():
            continue
        try:
            items = json.loads(path.read_text("utf-8")).get("projects") or []
        except ValueError:
            continue
        for p in items:
            if p.get("id"):
                known.setdefault(int(p["id"]), {k: p.get(k) for k in ("id", "name", "slug", "url", "downloads")})
    return known


def main():
    DATA.mkdir(exist_ok=True)
    now = datetime.now(timezone.utc)
    errors = []
    known = known_projects()
    try:
        listed = projects()
        source = "member page"
        for p in listed:
            known[p["id"]] = p
    except Exception as e:  # noqa: BLE001
        errors.append(f"member page: {e}")
        source = "known projects (member page blocked)"
    print(f"projects from {source}: {len(known)}")

    key = os.environ.get("CURSEFORGE_API_KEY", "").strip()
    if key:
        api_errors = api_download_counts(known.values(), key)
        errors.extend(api_errors)
        print(f"download counts from the CurseForge API: {len(known) - len(api_errors)}/{len(known)}")
        if len(api_errors) < len(known):
            # The member page is only needed for the counts the API now gives.
            errors = [e for e in errors if not e.startswith("member page:")]
    else:
        print("no CURSEFORGE_API_KEY: download counts from the member page only")

    old_comments = {}
    if (DATA / "comments.json").exists():
        for p in json.loads((DATA / "comments.json").read_text("utf-8")).get("projects") or []:
            old_comments[p["id"]] = p

    result, fresh = [], 0
    for p in sorted(known.values(), key=lambda x: x["name"] or ""):
        try:
            c, total = comments(p["id"])
            result.append({**p, "commentCount": total, "comments": c})
            fresh += 1
        except Exception as e:  # noqa: BLE001
            if "404" in str(e):
                errors.append(f'{p["slug"]}: not public yet (404)')
            else:
                errors.append(f'{p["slug"]}: {e}')
            old = old_comments.get(p["id"])
            if old:
                result.append(old)
        time.sleep(1)

    (DATA / "projects.json").write_text(json.dumps({"projects": list(known.values())}, ensure_ascii=False, indent=2) + "\n", "utf-8")
    for e in errors:
        print("ERROR", e)
    if fresh == 0:
        raise SystemExit("CurseForge refused every request")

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
    if changed or not same_day or old_status.get("errors", []) != errors:
        status = {
            "checkedAt": now.isoformat(timespec="seconds"),
            "lastChange": last_change,
            "errors": errors,
            "projects": {p["slug"]: {"comments": p["commentCount"], "downloads": p["downloads"]} for p in result},
        }
        status_path.write_text(json.dumps(status, ensure_ascii=False, indent=2) + "\n", "utf-8")

    for p in result:
        print(f'{p["name"]}: {p["commentCount"]} comment(s), {p["downloads"]} download(s)')
    print("changed" if changed else "no change")


if __name__ == "__main__":
    main()
