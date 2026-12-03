"""Publish the public copy of the status page to GitHub Pages (settings.PAGES_URL).

The page goes to the gh-pages branch of settings.PAGES_REMOTE through a separate
clone in sciebo_state/pages, so the working copy of the code is never touched.
The public copy has no file lists, and it is refused if it contains the local
sciebo path or a sciebo share link.

    python pages.py          # build the public page and publish it
"""
from __future__ import annotations

import subprocess

import settings as S
import status_page

CLONE = S.STATE / "pages"


def _git(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(CLONE), *args], capture_output=True, text=True, timeout=120)


def _ensure_clone() -> None:
    if (CLONE / ".git").exists():
        return
    CLONE.mkdir(parents=True, exist_ok=True)
    _git("init", "-q")
    _git("remote", "add", "origin", S.PAGES_REMOTE)
    if _git("fetch", "-q", "--depth", "1", "origin", S.PAGES_BRANCH).returncode == 0:
        _git("checkout", "-q", "-B", S.PAGES_BRANCH, "FETCH_HEAD")
    else:                                        # first publish: new branch with no history
        _git("checkout", "-q", "--orphan", S.PAGES_BRANCH)
        (CLONE / ".nojekyll").write_text("")     # serve index.html as is


def publish(html_text: str) -> bool:
    if not S.PAGES_REMOTE:
        print("PAGES_REMOTE is not set in settings.py: nothing published.")
        return False
    private = [str(S.SCIEBO_ROOT), str(S.SCIEBO_ROOT).replace("\\", "/"), "sciebo.de/s/"]
    if any(v in html_text for v in private):
        print("NOT published: the page contains a private path or share link.")
        return False
    _ensure_clone()
    if _git("fetch", "-q", "--depth", "1", "origin", S.PAGES_BRANCH).returncode == 0:
        _git("reset", "-q", "--hard", "FETCH_HEAD")
    (CLONE / "index.html").write_text(html_text, encoding="utf-8", newline="\n")
    _git("add", "index.html", ".nojekyll")
    if _git("diff", "--cached", "--quiet").returncode != 0:
        r = _git("commit", "-q", "-m", "Status page update")
        if r.returncode != 0:
            print("commit failed:", r.stderr.strip()[:300])
            return False
    r = _git("push", "-q", "origin", f"HEAD:{S.PAGES_BRANCH}")
    if r.returncode != 0:
        print("push failed:", r.stderr.strip()[:300])
        return False
    return True


if __name__ == "__main__":
    ok = publish(status_page.build(public=True))
    print(("Published: " if ok else "Not published. ") + S.PAGES_URL)
