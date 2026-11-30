#!/usr/bin/env python3
"""Copy the GitHub issues and comments of every public Aipickk repository.

Recopie les fiches (issues) et commentaires GitHub de chaque dépôt public
d'Aipickk, pour qu'on puisse tout lire au même endroit.

Writes / écrit :
  data/github.json - per repository: recent issues and comments (newest first),
                     plus "checkedAt" and "lastChange".
"""
import json
import os
import sys
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

OWNER = "Aipickk"
SKIP = {"AddonComments"}
API = "https://api.github.com"
DATA = Path(__file__).resolve().parent / "data"
TOKEN = os.environ.get("GITHUB_TOKEN", "")
BODY_MAX = 3000


def get(path, tries=3):
    for attempt in range(tries):
        try:
            headers = {"Accept": "application/vnd.github+json", "User-Agent": "AddonComments"}
            if TOKEN:
                headers["Authorization"] = f"Bearer {TOKEN}"
            req = urllib.request.Request(API + path, headers=headers)
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.loads(r.read().decode("utf-8"))
        except Exception as e:  # noqa: BLE001
            if attempt == tries - 1:
                raise
            print(f"retry {path}: {e}", file=sys.stderr)
            time.sleep(5 * (attempt + 1))


def short(text):
    text = text or ""
    return text if len(text) <= BODY_MAX else text[:BODY_MAX] + " [...]"


def repos():
    names = []
    page = 1
    while True:
        batch = get(f"/users/{OWNER}/repos?type=owner&per_page=100&page={page}")
        names += [r["name"] for r in batch if not r.get("private") and not r.get("archived") and r["name"] not in SKIP]
        if len(batch) < 100:
            return sorted(names)
        page += 1


def feed(repo):
    issues = get(f"/repos/{OWNER}/{repo}/issues?state=all&sort=updated&direction=desc&per_page=30")
    comments = get(f"/repos/{OWNER}/{repo}/issues/comments?sort=updated&direction=desc&per_page=50")
    return {
        "url": f"https://github.com/{OWNER}/{repo}",
        "issues": [{
            "number": i["number"],
            "title": i["title"],
            "state": i["state"],
            "pullRequest": "pull_request" in i,
            "author": (i.get("user") or {}).get("login"),
            "createdAt": i["created_at"],
            "updatedAt": i["updated_at"],
            "url": i["html_url"],
            "body": short(i.get("body")),
        } for i in issues],
        "comments": [{
            "author": (c.get("user") or {}).get("login"),
            "createdAt": c["created_at"],
            "updatedAt": c["updated_at"],
            "url": c["html_url"],
            "issueUrl": c.get("issue_url", "").replace(API + "/repos/", "https://github.com/"),
            "body": short(c.get("body")),
        } for c in comments],
    }


def main():
    DATA.mkdir(exist_ok=True)
    now = datetime.now(timezone.utc)
    result = {}
    for repo in repos():
        result[repo] = feed(repo)
        print(f'{repo}: {len(result[repo]["issues"])} issue(s), {len(result[repo]["comments"])} comment(s)')
        time.sleep(1)

    path = DATA / "github.json"
    old = json.loads(path.read_text("utf-8")) if path.exists() else {}
    changed = old.get("repos") != result
    same_day = (old.get("checkedAt") or "")[:10] == now.date().isoformat()
    # Rewritten when something changed, or once a day (shows the feed still runs).
    if changed or not same_day:
        out = {
            "checkedAt": now.isoformat(timespec="seconds"),
            "lastChange": now.isoformat(timespec="seconds") if changed else old.get("lastChange"),
            "repos": result,
        }
        path.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", "utf-8")
    print("changed" if changed else "no change")


if __name__ == "__main__":
    main()
