"""Restructure the CC-FLUX sciebo folder into the agreed layout.

    python sciebo_restructure.py <sciebo folder> --skeleton          # create the empty folders
    python sciebo_restructure.py <sciebo folder>                     # dry run: list the moves
    python sciebo_restructure.py <sciebo folder> --apply             # move, and log every move
    python sciebo_restructure.py <sciebo folder> --undo <moves.csv>  # move everything back

Only moves (renames) are done, never copies or deletions, and nothing is
overwritten: a move whose destination already exists is skipped and reported.
Write a manifest first (sciebo_manifest.py) and verify against it afterwards.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
from pathlib import Path

HERE = Path(__file__).resolve().parent
STATE = HERE / "sciebo_state"

DATA, LOGS, QUICK, PLAN, MEET, MEDIA = ("1_Data", "2_Logs", "3_Quicklooks", "4_Planning",
                                         "5_Meetings", "6_Media")
PRELIM = "_Prelim (as uploaded)"
INCOMING = f"{DATA}/Incoming - Upload"
ARCHIVE = f"{DATA}/Archive - Download"

SKELETON = [
    INCOMING,
    f"{ARCHIVE}/Zeppelin",
    f"{ARCHIVE}/Ground/Cologne container",
    f"{ARCHIVE}/Ground/MobiLab",
    f"{ARCHIVE}/Ground/Loobos",
    f"{ARCHIVE}/Ground/Wuestebach",
    f"{ARCHIVE}/Ground/UAS Sinthern",
    f"{ARCHIVE}/Campaign-wide",
    f"{ARCHIVE}/Metadata",
    f"{ARCHIVE}/_Originals",
    LOGS, QUICK, PLAN, MEET, MEDIA, PRELIM,
]

OLD_QUICKLOOK = "CC-FLUX2026_Campaign quicklook"

# (source, destination folder, mode). "folder": the source folder itself is moved
# into the destination. "children": each item inside the source is moved into the
# destination and the emptied source folder is removed.
RULES = [
    # non-data material
    ("Photos", MEDIA, "folder"),
    ("Logo", MEDIA, "folder"),
    ("Presentations", MEET, "children"),
    ("EURADIM_forecasts", PLAN, "folder"),
    ("Flight_Routes_20260723", PLAN, "folder"),
    ("MobiLab Routes", PLAN, "folder"),
    ("BeFast Bicycle", PLAN, "folder"),
    # the 10 Hz wind data sits inside the quicklook folder: data first, then the rest
    (f"{OLD_QUICKLOOK}/Noseboom_10Hz", PRELIM, "folder"),
    (OLD_QUICKLOOK, QUICK, "children"),
    # data as uploaded, unchanged, until it has gone through the submission check
    ("Example_data_noseboom", PRELIM, "folder"),
    ("GC Samples", PRELIM, "folder"),
    ("Loobos_data_20260809", PRELIM, "folder"),
    ("MIRO_example_data", PRELIM, "folder"),
    ("Partector_Pro", PRELIM, "folder"),
    ("Remote_sensing_data_Biplob", PRELIM, "folder"),
    ("SIF_Data", PRELIM, "folder"),
    ("SIF_Example_Data", PRELIM, "folder"),
]


def plan(root: Path) -> tuple[list[tuple[Path, Path]], list[str], list[Path]]:
    moves, notes, emptied = [], [], []
    claimed = set()
    for src, dest, mode in RULES:
        s = root / src
        if not s.exists():
            notes.append(f"not found (already moved?): {src}")
            continue
        if mode == "folder":
            moves.append((s, root / dest / s.name))
            claimed.add(s)
        else:
            for child in sorted(s.iterdir()):
                if child not in claimed:
                    moves.append((child, root / dest / child.name))
            emptied.append(s)
    handled = {r[0].split("/")[0] for r in RULES} | {p.split("/")[0] for p in SKELETON}
    for p in sorted(root.iterdir()):
        if p.name not in handled:
            notes.append(f"no rule, left where it is: {p.name}")
    return moves, notes, emptied


def size_of(p: Path) -> tuple[int, int]:
    files = [f for f in p.rglob("*") if f.is_file()] if p.is_dir() else [p]
    return len(files), sum(f.stat().st_size for f in files)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("root", type=Path)
    ap.add_argument("--skeleton", action="store_true")
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--undo", type=Path, metavar="MOVES_CSV")
    a = ap.parse_args()
    root = a.root

    if a.skeleton:
        for rel in SKELETON:
            (root / rel).mkdir(parents=True, exist_ok=True)
            print(f"  folder ready: {rel}")
        return 0

    if a.undo:
        with a.undo.open(encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        for r in reversed(rows):
            src, dest = root / r["to"], root / r["from"]
            if not src.exists() or dest.exists():
                print(f"  SKIPPED {r['to']}")
                continue
            dest.parent.mkdir(parents=True, exist_ok=True)
            src.rename(dest)
            print(f"  back: {r['from']}")
        return 0

    moves, notes, emptied = plan(root)
    log = []
    for s, d in moves:
        n, size = size_of(s)
        line = f"{s.relative_to(root).as_posix():62s} -> {d.relative_to(root).as_posix()}  [{n} files, {size / 1e6:,.0f} MB]"
        if d.exists():
            print(f"  SKIPPED, destination exists: {line}")
            continue
        if a.apply:
            d.parent.mkdir(parents=True, exist_ok=True)
            s.rename(d)
            log.append({"from": s.relative_to(root).as_posix(), "to": d.relative_to(root).as_posix(),
                        "files": n, "bytes": size})
        print(f"  {'moved' if a.apply else 'would move'}: {line}")
    for e in emptied:
        if a.apply and e.exists() and not any(e.iterdir()):
            e.rmdir()
            print(f"  removed empty folder: {e.name}")
        elif not a.apply:
            print(f"  would remove once empty: {e.name}")
    for n in notes:
        print(f"  note: {n}")
    if a.apply and log:
        STATE.mkdir(exist_ok=True)
        out = STATE / f"moves_{dt.datetime.now():%Y%m%d-%H%M%S}.csv"
        with out.open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=["from", "to", "files", "bytes"])
            w.writeheader()
            w.writerows(log)
        print(f"{len(log)} moves logged in {out}")
    elif not a.apply:
        print("Dry run: nothing was changed. Add --apply to move.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
