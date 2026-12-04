"""Convert the Loobos files to the campaign format, keeping the originals.

The Loobos team delivers one file per product for the whole period, in CET, with
the units in a description workbook. This script

  1. moves the delivered files (data, description workbook, figures) to  Archive - Download/_Originals/Loobos/
     (rename only, logged to sciebo_state/moves_<time>.csv), and
  2. writes one file per UTC day and product to  Archive - Download/Ground/Loobos/,
     as CSV and as NetCDF4 with the metadata inside (see to_netcdf.py),
     plus one metadata file per product to  Archive - Download/Metadata/.

Only products whose columns all have a unit in the workbook are converted. Units are
never guessed: the ICOS files stay as delivered until their units are known.

    python convert_loobos.py            # dry run: says what it would do
    python convert_loobos.py --apply
"""
from __future__ import annotations

import csv
import datetime as dt
import sys
from collections import defaultdict

import openpyxl

import campaign as C
import settings
import to_netcdf

GROUND = settings.ARCHIVE / "Ground" / "Loobos"
ORIGINALS = settings.ARCHIVE / "_Originals" / "Loobos"
METADATA = settings.ARCHIVE / "Metadata"
WORKBOOK = "CC-Flux_NL-Loo_DataDescription_and_References.xlsx"
PREFIX = "CC-Flux_NL-Loo_"
CET_OFFSET = dt.timedelta(hours=1)           # CET = UTC + 1 h, no daylight saving
MISSING = {"", "-9999", "-9999.0", "nan", "NaN"}
UNIT_ALIASES = {"-": "1", "integer": "1", "degrees": "deg", "nondimensional": "1"}

# token: (delivered file, workbook sheet, long name, columns to keep or None for all,
#         units the workbook leaves out {column: (unit, why)})
PRODUCTS = {
    "VOC": ("VOC_fluxes_2026_08.csv", "VOC", "PTR-MS, eddy covariance", 79, {}),
    "NO2": ("NO2.csv", "NO2", "LGR NO2 analyser", None, {}),
    "O3": ("O3_fluxes_2026_08.csv", "O3", "Absolute ozone monitor and fast ozone sensor", None,
           {"O3_abs_block_avg": ("ug/m3", "as O3_abs"), "O3_abs_block_std": ("ug/m3", "as O3_abs")}),
}
NOT_CONVERTED = ["ICOSETC_FLUXES_INTERIM_L2.csv", "ICOSETC_METEO_INTERIM_L2.csv",
                 "ICOSETC_METEOSENS_INTERIM_L2.csv", "ICOSETC_AUXDATA_INTERIM_L2.csv"]


def workbook_units(sheet: str) -> tuple[dict, str]:
    """{variable: unit} and the one-line description of a product."""
    wb = openpyxl.load_workbook(ORIGINALS / WORKBOOK, read_only=True)
    rows = list(wb[sheet].iter_rows(values_only=True))
    units = {str(r[2]).strip(): str(r[3]).strip() for r in rows
             if len(r) > 3 and r[1] is not None and str(r[1]).strip().isdigit() and r[3] not in (None, "")}
    about = next((str(r[0]).strip() for r in rows[1:3] if r and r[0]), "")
    return units, about


def stream(token: str) -> C.Stream:
    return next(s for s in C.LOOBOS if s.token == token)


def names(token: str) -> tuple[str, str]:
    """(daily file name with a {date} field, metadata file name)."""
    data, meta = C.file_names("loobos", stream(token))
    return data.replace("YYYY-MM-DD", "{date}"), meta


def move_originals(apply: bool) -> None:
    files = sorted(p for p in GROUND.iterdir() if p.is_file() and not p.name[:4].isdigit())
    if not files:
        return
    print(f"{len(files)} delivered files -> {ORIGINALS}")
    if not apply:
        return
    ORIGINALS.mkdir(parents=True, exist_ok=True)
    settings.STATE.mkdir(exist_ok=True)
    log = settings.STATE / f"moves_{dt.datetime.now():%Y%m%d-%H%M%S}.csv"
    with log.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["from", "to", "files", "bytes"])
        for p in files:
            target = ORIGINALS / p.name
            size = p.stat().st_size
            p.rename(target)
            w.writerow([p.relative_to(settings.SCIEBO_ROOT).as_posix(),
                        target.relative_to(settings.SCIEBO_ROOT).as_posix(), 1, size])
    print(f"   moved, log: {log.name}")


def convert(token: str, apply: bool) -> None:
    fname, sheet, long_name, keep, extra_units = PRODUCTS[token]
    src = ORIGINALS / (PREFIX + fname)
    if not src.exists():
        src = GROUND / (PREFIX + fname)          # dry run before the move
    units, about = workbook_units(sheet)
    with src.open(newline="", encoding="utf-8-sig") as f:
        rows = list(csv.reader(f))
    header, body = rows[0][:keep], [r[:keep] for r in rows[1:]]

    assumed, renamed, out_header = [], [], ["time_utc"]
    for col in header[1:]:
        unit = units.get(col)
        if unit is None and col in extra_units:
            unit, why = extra_units[col]
            assumed.append(f"{col} [{unit}] ({why})")
        if unit is None:
            raise SystemExit(f"{token}: no unit for column {col!r}, not converted")
        name = col.replace(" ", "_")
        if name != col:
            renamed.append(col)
        out_header.append(f"{name} [{UNIT_ALIASES.get(unit, unit)}]")

    days = defaultdict(list)
    for r in body:
        t = dt.datetime.strptime(r[0], "%Y-%m-%d %H:%M:%S") - CET_OFFSET
        days[t.date()].append([f"{t:%Y-%m-%d %H:%M:%S}"] + ["NaN" if v.strip() in MISSING else v.strip() for v in r[1:]])

    pattern, meta_name = names(token)
    first, last = min(days), max(days)
    print(f"{token}: {src.name} -> {len(days)} daily files {pattern.format(date=first)} ... {last}, "
          f"{len(out_header) - 1} variables" + (f" (first {keep} columns of {len(rows[0])})" if keep else ""))
    if not apply:
        return
    for day, lines in sorted(days.items()):
        with (GROUND / pattern.format(date=day)).open("w", newline="", encoding="utf-8") as f:
            f.write(f"# Converted from {src.name}. time_utc = delivered time (CET) - 1 h, start of the 30 min interval.\n")
            w = csv.writer(f)
            w.writerow(out_header)
            w.writerows(lines)

    plat, instr, inst = meta_name.removeprefix("Metadata.").removesuffix(".txt").split(".")
    comments = [f"Converted on our side from {src.name}; the file as delivered is in _Originals/Loobos.",
                "Delivered time is CET; time_utc = CET - 1 h. Missing values written as NaN."]
    if keep:
        comments.append(f"Only the first {keep} columns, as the description workbook recommends; "
                        "the later columns (spike detection, coordinate rotation) are in the original.")
    if renamed:
        comments.append("Spaces in column names replaced by underscores: " + ", ".join(renamed[:6])
                        + (" and others." if len(renamed) > 6 else "."))
    if assumed:
        comments.append("Unit not stated in the workbook, assumed: " + "; ".join(assumed) + ".")
    METADATA.mkdir(parents=True, exist_ok=True)
    (METADATA / meta_name).write_text("\n".join([
        f"# {meta_name}",
        f"platform           = {plat}",
        f"instrument         = {instr}",
        f"institution        = {inst}",
        "data_level         = preliminary",
        f"instrument_long    = {long_name}",
        f"measured_quantities = {about or stream(token).measures}",
        f"pi_name            = {C.LOO_OWNER}",
        "pi_email           = not stated in the delivery",
        "integration_time_s = 1800",
        "time_reference     = start",
        "licence            = CC BY 4.0",
        f"references         = see _Originals/Loobos/{WORKBOOK}, sheet Description",
        "comments           = " + " ".join(comments),
        ""]), encoding="utf-8")
    for day in sorted(days):                     # the same data as NetCDF4, metadata inside
        to_netcdf.convert(GROUND / pattern.format(date=day), METADATA)


if __name__ == "__main__":
    apply = "--apply" in sys.argv
    move_originals(apply)
    for token in PRODUCTS:
        convert(token, apply)
    print("Not converted (units missing in the workbook): " + ", ".join(NOT_CONVERTED))
    if not apply:
        print("Dry run. Nothing was changed; add --apply.")
