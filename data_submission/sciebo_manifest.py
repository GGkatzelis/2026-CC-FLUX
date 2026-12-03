"""Record the state of the CC-FLUX sciebo folder: one row per file with size,
modification time and SHA-256. Read-only on sciebo; the manifest is written locally.

    python sciebo_manifest.py <sciebo folder>                # write a new manifest
    python sciebo_manifest.py <sciebo folder> --verify <manifest.csv>

``--verify`` checks that every file of an earlier manifest still exists somewhere
in the folder with the same content (files are matched by checksum, so moved or
renamed files count as present). Run it after a restructuring step.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT_DIR = HERE / "sciebo_state"          # git-ignored: file names include people's names


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(4 * 1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def scan(root: Path) -> list[dict]:
    rows = []
    for p in sorted(root.rglob("*")):
        if p.is_file():
            st = p.stat()
            rows.append({
                "path": p.relative_to(root).as_posix(),
                "size_bytes": st.st_size,
                "modified_utc": dt.datetime.fromtimestamp(st.st_mtime, dt.timezone.utc)
                                  .strftime("%Y-%m-%d %H:%M:%S"),
                "sha256": sha256(p),
            })
    return rows


def write(rows: list[dict], root: Path) -> Path:
    OUT_DIR.mkdir(exist_ok=True)
    out = OUT_DIR / f"manifest_{dt.datetime.now():%Y%m%d-%H%M%S}.csv"
    with out.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["path", "size_bytes", "modified_utc", "sha256"])
        w.writeheader()
        w.writerows(rows)
    dirs = sorted(p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_dir())
    out.with_name(out.stem + "_folders.txt").write_text("\n".join(dirs), encoding="utf-8")
    return out


def verify(root: Path, manifest: Path) -> int:
    with manifest.open(encoding="utf-8") as f:
        before = list(csv.DictReader(f))
    now = scan(root)
    have = {}
    for r in now:
        have.setdefault(r["sha256"], []).append(r["path"])
    missing = [r for r in before if r["sha256"] not in have]
    moved = sum(1 for r in before if r["sha256"] in have and r["path"] not in have[r["sha256"]])
    known = {r["sha256"] for r in before}
    new = [r for r in now if r["sha256"] not in known]
    print(f"{len(before)} files in manifest, {len(now)} in folder now")
    print(f"  content still present: {len(before) - len(missing)}  (of these at a new path: {moved})")
    print(f"  content missing:       {len(missing)}")
    for r in missing[:50]:
        print(f"     {r['path']}")
    print(f"  new content since:     {len(new)}")
    for r in new[:50]:
        print(f"     {r['path']}")
    return 1 if missing else 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("root", type=Path)
    ap.add_argument("--verify", type=Path, metavar="MANIFEST")
    a = ap.parse_args()
    if a.verify:
        raise SystemExit(verify(a.root, a.verify))
    rows = scan(a.root)
    out = write(rows, a.root)
    total = sum(r["size_bytes"] for r in rows)
    print(f"{len(rows)} files, {total / 1e9:.2f} GB -> {out}")
