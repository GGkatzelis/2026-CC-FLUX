"""Write a NetCDF4 file next to every campaign-format CSV, with the metadata inside.

A NetCDF4 file is an HDF5 file, so the same file opens with NetCDF tools (xarray,
netCDF4, Panoply, ncdump) and with HDF5 tools (h5py, HDFView, Igor, MATLAB).

    YYYY-MM-DD.PLATFORM.INSTRUMENT.INSTITUTION.csv   +   Metadata.PLATFORM.INSTRUMENT.INSTITUTION.txt
 -> YYYY-MM-DD.PLATFORM.INSTRUMENT.INSTITUTION.nc

  * dimension and coordinate  time  (seconds since 1970-01-01 00:00:00 UTC)
  * one variable per CSV column, with  units  and  long_name  (the CSV column name)
  * every field of the metadata file as a global attribute, plus Conventions,
    title, source_file and history

    python to_netcdf.py <folder with CSV files>            # dry run
    python to_netcdf.py <folder with CSV files> --apply
"""
from __future__ import annotations

import csv
import datetime as dt
import re
import sys
from pathlib import Path

import netCDF4
import numpy as np

import settings

METADATA = settings.ARCHIVE / "Metadata"
NAME = re.compile(r"^(?P<date>\d{4}-\d\d-\d\d)\.(?P<stem>[^.]+\.[^.]+\.[^.]+)\.csv$")
COLUMN = re.compile(r"^(?P<name>.*?)\s*\[(?P<unit>.*)\]$")
EPOCH = dt.datetime(1970, 1, 1)
TIME_FORMATS = ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M:%S.%f", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%dT%H:%M:%S.%f")


def read_metadata(path: Path) -> dict[str, str]:
    """The 'key = value' lines of a metadata file, in file order."""
    meta = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        meta[key.strip()] = value.strip()
    return meta


def parse_time(text: str) -> float:
    for fmt in TIME_FORMATS:
        try:
            return (dt.datetime.strptime(text.strip(), fmt) - EPOCH).total_seconds()
        except ValueError:
            pass
    raise ValueError(f"time not understood: {text!r}")


def variable_name(column: str) -> str:
    """A name every NetCDF and HDF5 tool accepts; the CSV name is kept as long_name."""
    name = re.sub(r"[^A-Za-z0-9_]", "_", column)
    return name if name[:1].isalpha() or name[:1] == "_" else "_" + name


def to_number(text: str) -> float:
    try:
        return float(text)
    except ValueError:
        return float("nan")


def convert(src: Path, meta_dir: Path = METADATA) -> Path:
    """Write the .nc file next to src and return its path."""
    m = NAME.match(src.name)
    if not m:
        raise ValueError(f"{src.name}: not a campaign file name")
    meta_path = meta_dir / f"Metadata.{m['stem']}.txt"
    if not meta_path.exists():
        raise FileNotFoundError(f"{src.name}: {meta_path.name} is missing, not written")
    meta = read_metadata(meta_path)

    with src.open(newline="", encoding="utf-8-sig") as f:
        lines = [line for line in f if line.strip()]
    notes = [line.lstrip("# ").strip() for line in lines if line.startswith("#")]
    rows = list(csv.reader(line for line in lines if not line.startswith("#")))
    header, body = rows[0], rows[1:]
    if header[0].split("[")[0].strip() != "time_utc":
        raise ValueError(f"{src.name}: the first column is not time_utc")

    out = src.with_suffix(".nc")
    with netCDF4.Dataset(out, "w", format="NETCDF4") as nc:
        nc.createDimension("time", len(body))
        t = nc.createVariable("time", "f8", ("time",), zlib=True)
        t.units = "seconds since 1970-01-01 00:00:00"
        t.calendar = "proleptic_gregorian"
        t.standard_name = "time"
        t.long_name = "time_utc, UTC, " + meta.get("time_reference", "start") + " of the interval"
        t[:] = np.array([parse_time(r[0]) for r in body])

        used = {"time"}
        for i, column in enumerate(header[1:], start=1):
            cm = COLUMN.match(column)
            csv_name, unit = (cm["name"], cm["unit"]) if cm else (column, "")
            name = variable_name(csv_name)
            while name in used:
                name += "_"
            used.add(name)
            text = [r[i].strip() if i < len(r) else "" for r in body]
            numbers = np.array([to_number(v) for v in text])
            is_text = any(v and v.lower() != "nan" and np.isnan(x) for v, x in zip(text, numbers))
            if is_text:
                v = nc.createVariable(name, str, ("time",))
                v[:] = np.array(text, dtype=object)
            else:
                v = nc.createVariable(name, "f8", ("time",), zlib=True, fill_value=np.nan)
                v[:] = numbers
            v.long_name = csv_name
            if unit:
                v.units = unit

        nc.Conventions = "CF-1.8"
        nc.title = f"CC-FLUX 2026, {meta.get('platform', '')} {meta.get('instrument', '')}, {m['date']}"
        nc.campaign = "CC-FLUX 2026"
        for key, value in meta.items():
            nc.setncattr(key, value)
        nc.source_file = src.name
        nc.metadata_file = meta_path.name
        if notes:
            nc.file_notes = " ".join(notes)
        nc.history = f"{dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC: written from {src.name} and {meta_path.name} by to_netcdf.py"
    return out


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if not args:
        raise SystemExit(__doc__)
    files = sorted(p for p in Path(args[0]).iterdir() if NAME.match(p.name))
    print(f"{len(files)} campaign CSV files in {args[0]}")
    if "--apply" not in sys.argv:
        raise SystemExit("Dry run. Nothing was written; add --apply.")
    for p in files:
        try:
            print("  " + convert(p).name)
        except (ValueError, FileNotFoundError) as e:
            print(f"  skipped: {e}")
