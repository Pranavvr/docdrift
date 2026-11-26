"""Create or update DocDrift's single comment on a pull request (SPEC §10). Plumbing only.

- comment file exists  -> update DocDrift's earlier comment, or create one
- no comment file      -> if an earlier comment exists, mark it resolved; otherwise post nothing

Needs: GITHUB_TOKEN, GITHUB_REPOSITORY ("owner/repo"), PR_NUMBER. Standard library only.
Usage: python3 integration/post_comment.py comment.md
"""

import json
import os
import sys
import urllib.request
from pathlib import Path

MARKER = "<!-- docdrift -->"
RESOLVED = MARKER + "\n### 📄 DocDrift: no documentation affected now\n\nThe latest changes don't affect the docs.\n"


def api(method: str, path: str, body: dict | None = None):
    url = os.environ.get("GITHUB_API_URL", "https://api.github.com") + path
    req = urllib.request.Request(url, method=method, data=json.dumps(body).encode() if body else None, headers={
        "Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}",
        "Accept": "application/vnd.github+json",
        "Content-Type": "application/json",
    })
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read() or "null")


def find_existing(repo: str, pr: str) -> int | None:
    for page in range(1, 11):  # up to 1000 comments
        comments = api("GET", f"/repos/{repo}/issues/{pr}/comments?per_page=100&page={page}")
        for c in comments:
            if MARKER in (c.get("body") or ""):
                return c["id"]
        if len(comments) < 100:
            return None
    return None


def main() -> int:
    repo, pr = os.environ["GITHUB_REPOSITORY"], os.environ["PR_NUMBER"]
    path = Path(sys.argv[1])
    body = path.read_text(encoding="utf-8") if path.exists() else None
    existing = find_existing(repo, pr)

    if body is None and existing is None:
        print("Nothing to report; no comment posted.")
    elif body is None:
        api("PATCH", f"/repos/{repo}/issues/comments/{existing}", {"body": RESOLVED})
        print("Earlier comment marked as resolved.")
    elif existing is None:
        api("POST", f"/repos/{repo}/issues/{pr}/comments", {"body": body})
        print("Comment posted.")
    else:
        api("PATCH", f"/repos/{repo}/issues/comments/{existing}", {"body": body})
        print("Comment updated.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
