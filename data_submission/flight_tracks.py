"""Flight log and thinned tracks from the raw 10 Hz noseboom files (read-only).

    python flight_tracks.py      # print the log, write sciebo_state/flight_tracks.json

Airborne = more than 40 m above, or 1.5 km away from, the start position. The
tracks (one point every 20 s while airborne) feed the maps on the status page;
the times are what campaign.FLIGHTS was filled from.
"""
from __future__ import annotations

import json
import re

import numpy as np
import pandas as pd

import settings

COLS = ["TIMESTAMP", "INS_Filter_LLHPos_Latitude_deg", "INS_Filter_LLHPos_Longitude_deg",
        "INS_Filter_LLHPos_ElipsoidHeight_m"]


def dist_km(lat, lon, lat0, lon0):
    la, lo, la0, lo0 = map(np.radians, (lat, lon, lat0, lon0))
    a = np.sin((la - la0) / 2) ** 2 + np.cos(la) * np.cos(la0) * np.sin((lo - lo0) / 2) ** 2
    return 6371 * 2 * np.arcsin(np.sqrt(a))


def main():
    src = settings.PRELIM / "Noseboom_10Hz"
    files = sorted(f for f in src.glob("Flight_CC*_noseboom_10Hz_*.csv")
                   if "processed" not in f.name and "(1)" not in f.name)
    out = {}
    for f in files:
        fid = re.search(r"Flight_(CC\d{4})", f.name).group(1)
        d = pd.read_csv(f, usecols=COLS)
        d.columns = ["t", "lat", "lon", "h"]
        d["t"] = pd.to_datetime(d["t"], errors="coerce")
        d = d.dropna()
        h0 = d.h.iloc[:600].median()
        lat0, lon0 = d.lat.iloc[:600].median(), d.lon.iloc[:600].median()
        air = (d.h.values > h0 + 40) | (dist_km(d.lat.values, d.lon.values, lat0, lon0) > 1.5)
        ia = np.flatnonzero(air)
        a = d.iloc[ia[0]:ia[-1] + 1]
        hours = (a.t.iloc[-1] - a.t.iloc[0]).total_seconds() / 3600
        print(f"{fid}  {a.t.iloc[0]:%Y-%m-%d %H:%M} - {a.t.iloc[-1]:%H:%M} UTC  {hours:4.1f} h  "
              f"log starts {d.t.iloc[0]:%H:%M}, first row {'airborne' if ia[0] == 0 else 'on ground'}")
        thin = a.iloc[::200]
        out[fid] = [[round(x, 4), round(y, 4)] for x, y in zip(thin.lon, thin.lat)]
    settings.STATE.mkdir(exist_ok=True)
    settings.TRACKS_JSON.write_text(json.dumps(out), encoding="utf-8")
    print(f"tracks -> {settings.TRACKS_JSON}")


if __name__ == "__main__":
    main()
