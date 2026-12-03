"""What is on sciebo today: every file is matched against the stream rules in
campaign.py and counted per stream and flight (or day). Read-only.

    python inventory.py          # print the matrices and the unmatched files
"""
from __future__ import annotations

import datetime as dt
import re
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

import campaign as C
import settings

RANK = {lv: i for i, lv in enumerate(C.LEVELS)}
DATA_ROOTS = ("_Prelim (as uploaded)/", "3_Quicklooks/", "1_Data/")


@dataclass
class Hit:
    level: str
    path: str
    size: int


def _keys(match: re.Match, extra: dict, unit: str) -> tuple[list, bool]:
    """Columns a matched file belongs to, and whether it carried a usable key."""
    if "keys" in extra:
        ids = extra["keys"]
        dates = [C.FLIGHT_BY_ID[i].date for i in ids]
    elif "range" in extra:
        a, b = extra["range"]
        dates = [a + dt.timedelta(days=i) for i in range((b - a).days + 1)]
    else:
        g = match.groupdict()
        if g.get("fid"):
            fl = C.FLIGHT_BY_ID.get(g["fid"])
            dates = [fl.date] if fl else []
        else:
            y = int(g["y"]) if g.get("y") else (2000 + int(g["yy"]) if g.get("yy") else C.YEAR)
            m = int(g["m"]) if g.get("m") else extra.get("month")
            try:
                dates = [dt.date(y, m, int(g["d"]))]
            except (TypeError, ValueError, KeyError):
                dates = []
    if unit == "flight":
        cols = [C.FLIGHT_BY_DATE[d].id for d in dates if d in C.FLIGHT_BY_DATE]
    else:
        cols = [d for d in dates if d in C.DAYS]
    return cols, bool(dates)


def scan(root: Path | None = None):
    """Returns (cells, off_grid, unmatched, n_files).

    cells[(platform key, stream token, column)] -> list of Hit
    off_grid -> matched a stream but not one of its flights / days
    unmatched -> data files no stream rule recognises
    """
    root = Path(root or settings.SCIEBO_ROOT)
    compiled = [(pk, unit, s, [(re.compile(r[0]), r[1], r[2] if len(r) > 2 else {}) for r in s.rules])
                for pk, _, unit, streams in C.PLATFORMS for s in streams]
    cells, off_grid, unmatched = defaultdict(list), [], []
    n = 0
    for p in sorted(root.rglob("*")):
        if not p.is_file() or p.parent in (root, root / "1_Data", settings.ARCHIVE / "Metadata"):
            # status page, PDF, format draft; metadata files
            continue
        n += 1
        rel = p.relative_to(root).as_posix()
        size = p.stat().st_size
        matched = False
        for pk, unit, s, rules in compiled:
            for rx, level, extra in rules:
                m = rx.match(rel)
                if not m:
                    continue
                matched = True
                cols, _ = _keys(m, extra, unit)
                if cols:
                    for c in cols:
                        cells[(pk, s.token, c)].append(Hit(level, rel, size))
                else:
                    off_grid.append((s.name, rel, size))
                break                      # first matching rule of a stream wins
        if not matched and rel.startswith(DATA_ROOTS):
            unmatched.append((rel, size))
    return cells, off_grid, unmatched, n


def best(hits: list[Hit]) -> str:
    return max((h.level for h in hits), key=RANK.get) if hits else "none"


if __name__ == "__main__":
    cells, off_grid, unmatched, n = scan()
    print(f"{n} files under {settings.SCIEBO_ROOT}")
    for pk, title, unit, streams in C.PLATFORMS:
        cols = [f.id for f in C.FLIGHTS] if unit == "flight" else C.DAYS
        head = [c[2:] if unit == "flight" else f"{c:%m%d}" for c in cols]
        print(f"\n{title}\n{'':34s}" + " ".join(f"{h:>4s}" for h in head))
        for s in streams:
            row = [C.LEVEL_SHORT[best(cells.get((pk, s.token, c), []))] or "." for c in cols]
            print(f"{s.name[:33]:34s}" + " ".join(f"{r:>4s}" for r in row))
    print(f"\nMatched a stream but no flight/day column: {len(off_grid)}")
    for name, rel, _ in off_grid:
        print(f"   [{name}] {rel}")
    by_dir = defaultdict(lambda: [0, 0])
    for rel, size in unmatched:
        d = "/".join(rel.split("/")[:3])
        by_dir[d][0] += 1
        by_dir[d][1] += size
    print(f"\nData files no stream rule recognises: {len(unmatched)}")
    for d, (k, size) in sorted(by_dir.items()):
        print(f"   {k:4d} files {size / 1e6:8.0f} MB  {d}")
