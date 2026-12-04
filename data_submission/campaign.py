"""CC-FLUX 2026 campaign definition: flights, days, sites and the data streams
each platform is expected to deliver, with the rules that recognise their files
in the sciebo folder.

Flight times are derived from the 10 Hz noseboom files (flight_tracks.py), not
from an official flight log: airborne = more than 40 m above, or 1.5 km away
from, the start position. Targets follow the titles of the quicklook decks
where one exists, otherwise the track. Streams and responsibilities follow the
campaign white paper (doi:10.5281/zenodo.21359720), which is a plan from July
2026: both need confirming by the teams.
"""
from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, field

YEAR = 2026


@dataclass
class Flight:
    id: str
    date: dt.date
    takeoff: str            # UTC, HH:MM
    landing: str
    hours: float
    target: str
    note: str = ""


def _f(fid, m, d, to, ld, h, target, note=""):
    return Flight(fid, dt.date(YEAR, m, d), to, ld, h, target, note)


FLIGHTS = [
    _f("CC0803", 8, 3, "11:43", "13:23", 1.7, "Ruhr area east: Bochum, Dortmund",
       "Short flight (1.7 h)."),
    _f("CC0806", 8, 6, "08:58", "15:59", 7.0, "Ruhr area north: Dortmund to Duisburg"),
    _f("CC0807", 8, 7, "08:40", "15:30", 6.8, "Eifel and Jülich: Wüstebach, UAS Sinthern",
       "Wind file is cut to 08:40-15:30 and starts in the air: take-off is earlier."),
    _f("CC0808", 8, 8, "08:28", "15:53", 7.4, "Bergisches Land: Remscheid, Wuppertal"),
    _f("CC0809", 8, 9, "07:27", "14:01", 6.6, "Netherlands: Loobos tower, Speulderbos"),
    _f("CC0811", 8, 11, "08:23", "15:23", 7.0, "Eifel National Park: Wüstebach, UAS Sinthern"),
    _f("CC0813", 8, 13, "07:59", "08:34", 0.6, "Duisburg", "Short flight (0.6 h)."),
    _f("CC1002", 10, 2, "10:03", "15:18", 5.3, "Düsseldorf, Cologne, Königsforst"),
    _f("CC1003", 10, 3, "09:28", "15:43", 6.2, "Düsseldorf, Cologne, Königsforst"),
    _f("CC1004", 10, 4, "09:01", "15:46", 6.8, "Eifel: Düren, Wüstebach"),
]
FLIGHT_BY_ID = {f.id: f for f in FLIGHTS}
FLIGHT_BY_DATE = {f.date: f for f in FLIGHTS}

# Ground platforms are tracked per UTC day over both phases.
DAYS = ([dt.date(YEAR, 8, d) for d in range(1, 17)]
        + [dt.date(YEAR, 10, d) for d in range(2, 5)])

SITES = {   # name: (lat, lon, show label on the maps)
    "Essen/Mülheim airfield": (51.4069, 6.9391, True),
    "Cologne container": (50.9301, 6.9321, True),
    "UAS Sinthern": (50.9808, 6.7636, False),
    "Loobos tower": (52.1666, 5.7436, True),
    "Wüstebach tower": (50.504, 6.331, True),
    "Selhausen": (50.866, 6.447, False),
}

# --- status levels, lowest to highest ---------------------------------------
LEVELS = ["none", "log", "quicklook", "raw", "processed", "archived"]
LEVEL_LABEL = {
    "none": "Nothing on Sciebo",
    "log": "Log only",
    "quicklook": "Quicklook only",
    "raw": "Raw or preliminary data",
    "processed": "Processed data",
    "archived": "In the archive",
}
LEVEL_SHORT = {"none": "", "log": "LOG", "quicklook": "QL", "raw": "RAW",
               "processed": "PROC", "archived": "ARCH"}

Q = "3_Quicklooks/"
P = "_Prelim \\(as uploaded\\)/"
RS = P + "Remote_sensing_data_Biplob/"
A = "1_Data/Archive - Download/"
CW = A + "Campaign-wide/"
DATE = r"(?P<y>\d{4})-(?P<m>\d\d)-(?P<d>\d\d)"


@dataclass
class Stream:
    token: str              # proposed instrument token for file names
    name: str
    measures: str
    owner: str              # as named in the white paper
    data_class: str         # time series | samples | geospatial | external
    rules: list = field(default_factory=list)   # (regex, level[, extra])
    note: str = ""


def S(token, name, measures, owner, data_class, rules=(), note=""):
    return Stream(token, name, measures, owner, data_class, list(rules), note)


# A rule is (regex on the path relative to the sciebo root, level, extra).
# The regex names what the file belongs to: (?P<fid>CC0806), or a date as
# y/m/d, m/d or yy/m/d groups. extra can fix the keys instead:
# {"keys": [...]} or {"range": (first day, last day)}.
ZEPPELIN = [
    S("NOSEBOOM", "Noseboom", "3D wind, T, RH, p, position (10 Hz)",
      "Pfannerstill", "time series", [
          (P + r"Noseboom_10Hz/Flight_(?P<fid>CC\d{4})_.*_processed(_legs)?\.csv", "processed"),
          (P + r"Noseboom_10Hz/Flight_(?P<fid>CC\d{4})_.*\.csv", "raw"),
      ]),
    S("VOCUS", "Vocus PTR-ToF-MS", "(O)VOCs (10 Hz)", "Pfannerstill, Gkatzelis", "time series", [
        (Q + r"\d{8}/Quicklooks_(?P<fid>CC\d{4})\.odp", "quicklook"),
        (Q + r"\d{8}/Vocus_(?P<m>\d\d)(?P<d>\d\d)_", "quicklook"),
        (Q + r"\d{8}/Quicklooks(?P<m>\d\d)(?P<d>\d\d)_Vocus", "quicklook"),
    ]),
    S("PICARRO", "Picarro", "CO2, CH4, H2O (10 Hz)", "Dey, Tillmann", "time series", [
        (Q + r"\d{8}/" + DATE + r"\.Zepplin2026\.miro_picarro_analysis", "quicklook"),
        (P + r"GC Samples/" + DATE + r"\.Miro_Picarro\.", "quicklook"),
    ]),
    S("MIRO", "MIRO MGA", "NO, NO2, CO, O3, CO2, CH4, NH3, SO2, N2O, H2O (1 Hz)",
      "Dey, Tillmann", "time series", [
          (P + r"MIRO_example_data/" + DATE + r" MGA", "raw"),
          (Q + r"\d{8}/" + DATE + r"\.Zepplin2026\.miro_picarro_analysis", "quicklook"),
          (Q + r"\d{8}/Flight_(?P<fid>CC\d{4})_MIRO_", "quicklook"),
          (P + r"GC Samples/" + DATE + r"\.Miro_Picarro\.", "quicklook"),
      ]),
    S("KOH", "kOH-LIF", "Total OH reactivity (1 Hz)", "Fuchs, Novelli", "time series", [
        (Q + r"\d{8}/" + DATE + r"_KOH_timeseries", "quicklook"),
        (Q + r"\d{8}/2026_10_02_03_KOH_quicklook", "quicklook", {"keys": ["CC1002", "CC1003"]}),
    ]),
    S("GC", "GC sorbent tube sampler", "Speciated monoterpenes, sesquiterpenes (offline GC-MS)",
      "Tillmann", "samples", [
          (P + r"GC Samples/quicklooks/(?P<fid>CC\d{4})_GC_samples", "quicklook"),
          (P + r"GC Samples/logfiles/gc_" + DATE, "log"),
          (P + r"GC Samples/tube IDs/CCFLUX_tube_ID_log_(?P<m>\d\d)(?P<d>\d\d)\.txt", "log"),
      ], note="Sampler logs and tube IDs only; no GC-MS results yet."),
    S("PARTECTOR", "Partector 2 Pro", "Particle number, size, LDSA", "Vogel (Frankfurt)",
      "time series", [
          (P + r"Partector_Pro/.*Raw_data_txt/(?P<y>\d{4})_(?P<m>\d\d)_(?P<d>\d\d)/", "raw"),
          (P + r"Partector_Pro/.*CSV_Formate/partector_(?P<m>\d\d)_(?P<d>\d)\.csv", "raw"),
          (Q + r"\d{8}/Flight_(?P<fid>CC\d{4})_Partector_", "quicklook"),
      ]),
    S("OPC", "OPC-N3 (x2)", "Particle size distribution", "Dey; Frankfurt team to be confirmed", "time series"),
    S("FLOX", "AirFLOX", "Solar-induced fluorescence (SIF)", "Dey (Bendig, Rascher)", "time series", [
        (P + r"SIF_Data/(FLUO|FULL)/(?P<yy>\d\d)(?P<m>\d\d)(?P<d>\d\d)/", "raw"),
        (P + r"SIF_Data/Raw_data/(FLUO|FULL)_(?P<yy>\d\d)(?P<m>\d\d)(?P<d>\d\d)/", "raw"),
        (P + r"SIF_Data/Raw_data/Telemetry_data/Aug_(?P<d>\d\d)_2026_FLOX", "log", {"month": 8}),
    ]),
    S("FLIR", "FLIR thermal camera", "Land surface temperature", "Dey", "geospatial", [
        (RS + r"FLIR_LST/Flights/Flight_(?P<fid>CC\d{4})/", "processed"),
    ]),
    S("MICASENSE", "MicaSense RedEdge-P", "Multispectral imagery", "Bendig", "geospatial"),
    S("GOPRO", "GoPro", "Visual imagery", "Dey", "geospatial"),
]

NOT_COMPLETE = "Processed products; the flight of 9 August is not complete."
SURFACE = [   # derived products along the flight tracks
    S("LULC", "Land cover", "Land use / land cover in a 1 km corridor", "Dey", "geospatial",
      [(CW + r"Land Cover data/Flights/Flight_(?P<fid>CC\d{4})/", "processed"),
       (RS + r"Land Cover data/Flights/Flight_(?P<fid>CC\d{4})/", "processed")], note=NOT_COMPLETE),
    S("NDVI", "NDVI", "Sentinel-2 NDVI in a 1 km corridor", "Dey", "geospatial",
      [(CW + r"NDVI/Flights/Flight_(?P<fid>CC\d{4})/", "processed"),
       (RS + r"NDVI/Flights/Flight_(?P<fid>CC\d{4})/", "processed")], note=NOT_COMPLETE),
    S("TREES", "Tree species", "Tree species maps along the track", "Dey", "geospatial",
      [(CW + r"Tree_species/Flights/Flight_(?P<fid>CC\d{4})/", "processed"),
       (RS + r"Tree_species/Flights/Flight_(?P<fid>CC\d{4})/", "processed")], note=NOT_COMPLETE),
]

AUG = (dt.date(YEAR, 8, 1), dt.date(YEAR, 8, 15))
MOBI_OWNER = "Wegener, Adam"
MOBI_QL = [(Q + r"\d{8}/CCFLUX_MOBILAB_quicklook_" + DATE, "quicklook")]
GROUND = [
    # one quicklook per day covers all MobiLab rows; the instrument list is still to come
    S("MOBILAB-GAS", "MobiLab: inorganic trace gases", "Inorganic trace gases (mobile)", MOBI_OWNER,
      "time series", MOBI_QL),
    S("MOBILAB-PARTICLES", "MobiLab: particles", "Particle measurements (mobile)", MOBI_OWNER,
      "time series", MOBI_QL),
    S("MOBILAB-VOC", "MobiLab: VOCs (GC)", "VOCs by gas chromatography (mobile)", MOBI_OWNER,
      "time series", MOBI_QL),
    S("WUESTEBACH", "Wüstebach tower", "PTR-MS 4000 VOCs (ICOS CO2 and H2O fluxes as delivered)",
      "Bogena; Saathoff (KIT)", "time series"),
    S("UAS-WIND", "UAS Sinthern: wind", "3D wind profiles", "Platis, Bange (Tübingen)",
      "external", note="All drone data are archived by the Tübingen team; we link to them."),
    S("UAS-NO2", "UAS Sinthern: NO2 profiles", "NO2 profiles", "Sobotta (BASt)", "time series"),
    S("BAST-EXTRA", "BASt: additional measurements",
      "Further measurements related to the MobiLab drives, to be specified",
      "Sobotta (BASt)", "time series"),
    # three FLOX systems: one on the Zeppelin (AirFLOX) and two on the ground
    S("FLOX-AIRFIELD", "FLOX at the airfield", "SIF ground reference at the airfield",
      "Dey (Bendig, Rascher)", "time series",
      [(P + r"SIF_Data/Raw_data/Airfield_FLOX/(?P<yy>\d\d)(?P<m>\d\d)(?P<d>\d\d)/", "raw")]),
    S("FLOX-SELHAUSEN", "FLOX Selhausen", "SIF ground reference near Forschungszentrum Jülich",
      "Bendig, Rascher", "time series"),
    S("BIKES", "Bicycle sensors", "Low-cost air pollutant sensors", "Nölscher", "time series"),
    S("VITAL", "VITAL-II", "Doppler lidars, radiometers, profiling", "Löhnert (Cologne)",
      "external", note="VITAL-II keeps its own data archive; we link to it."),
]

# Cologne container, one row per instrument. The FZJ rack rows follow what the
# daily rack quicklooks plot; the KIT rows and the last two FZJ rows follow
# Figure 6 of the white paper. One rack quicklook PDF covers all rack rows.
RACK_QL = [(Q + r"\d{8}/Container_Cologne_ACTRIS_Rack_" + DATE + r"\.pdf", "quicklook")]
RACK_OWNER = "Wegener, Adam"
CONTAINER = [
    S("O3", "Ozone (2B Tech 211)", "O3", RACK_OWNER, "time series", RACK_QL),
    S("ICAD-NOX", "ICAD 1042", "NO, NO2, NOx, glyoxal", RACK_OWNER, "time series", RACK_QL),
    S("ICAD-HONO", "ICAD 1062", "HONO", RACK_OWNER, "time series", RACK_QL),
    S("PICARRO-GHG", "Picarro G2401", "CO2, CO, CH4, H2O", RACK_OWNER, "time series", RACK_QL),
    S("PICARRO-HCHO", "Picarro G2307", "HCHO", RACK_OWNER, "time series", RACK_QL),
    S("KOH", "OH reactivity (LIF)", "Total OH reactivity", "Fuchs, Novelli", "time series"),
    S("CARTRIDGE", "Cartridge sampler", "Offline VOC analysis", "Nölscher", "samples"),
    S("PTRMS", "Fusion PTR-MS with CHARON", "VOC and particle composition (H3O+, NH4+)",
      "Saathoff (KIT)", "time series"),
    S("METEO", "Meteorology", "Wind, radiation, T, RH, rain", "Saathoff (KIT)", "time series"),
    S("GAS-KIT", "O3, NH3, NO2 (optional)", "O3, NH3, NO2", "Saathoff (KIT)", "time series"),
    S("CPC", "CPC 3756", "Particle number above 2.5 nm", "Saathoff (KIT)", "time series"),
    S("FIDAS", "FIDAS 200", "Particle size 0.2 to 18 um", "Saathoff (KIT)", "time series"),
    S("SMPS", "SMPS", "Particle size 14 to 800 nm", "Saathoff (KIT)", "time series"),
    S("AE33", "Aethalometer AE33 (optional)", "Black carbon", "Saathoff (KIT)", "time series"),
]


# Loobos tower (ICOS NL-Loo), one row per delivered file. The files cover 1 to 15
# August in half-hourly steps; their timestamps are CET, not UTC (see the data
# description workbook delivered with them). NH3/NO and the hyperspectral radiometer of
# the white paper are left out: decided at the data meeting on 4 December 2026.
LOO = A + "_Originals/Loobos/CC-Flux_NL-Loo_"      # as delivered: one file per product, CET
LOO_DAILY = A + r"Ground/Loobos/(?P<y>\d{4})-(?P<m>\d\d)-(?P<d>\d\d)\.LOOBOS\."   # converted, see convert_loobos.py
LOO_OWNER = "Fry, van der Molen, Ganzeveld, Holzinger (WUR / Utrecht)"
AUG_VOC = (dt.date(YEAR, 8, 3), dt.date(YEAR, 8, 15))


def _loo(token, name, measures, pattern, span=AUG, extra_rules=()):
    return S(token, name, measures, LOO_OWNER, "time series",
             [(LOO_DAILY + token + r"\.", "archived"),
              (LOO + pattern, "processed", {"range": span}), *extra_rules])


LOOBOS = [
    _loo("FLUXES", "ICOS eddy-covariance fluxes", "CO2, H2O and heat fluxes, footprint",
         r"ICOSETC_FLUXES_INTERIM_L2\.csv"),
    _loo("METEO", "ICOS meteorology", "Radiation, T, RH, wind, precipitation, soil (aggregated)",
         r"ICOSETC_METEO_INTERIM_L2\.csv"),
    _loo("METEOSENS", "ICOS meteorology, single sensors", "The same quantities per sensor",
         r"ICOSETC_METEOSENS_INTERIM_L2\.csv"),
    _loo("AUXDATA", "ICOS auxiliary data", "Instrument diagnostics, spikes, flow rates",
         r"ICOSETC_AUXDATA_INTERIM_L2\.csv"),
    _loo("O3", "Ozone", "O3 concentration and flux (fast ozone sensor)", r"O3_fluxes_2026_08\.csv",
         extra_rules=[(Q + r"(?P<y>\d{4})(?P<m>\d\d)(?P<d>\d\d)/Loobos_Ozone", "quicklook")]),
    _loo("NO2", "NO2 (LGR)", "NO2 concentration", r"NO2\.csv"),
    _loo("VOC", "VOC (PTR-MS)", "VOC concentrations and fluxes, 19 compounds",
         r"VOC_fluxes_2026_08\.csv", span=AUG_VOC),
]


PLATFORMS = [
    ("zeppelin", "Zeppelin", "flight", ZEPPELIN + SURFACE),
    ("container", "Cologne container", "day", CONTAINER),
    ("loobos", "Loobos tower", "day", LOOBOS),
    ("ground", "Mobile, Wüstebach and UAS", "day", GROUND),
]

# --- file names ----------------------------------------------------------------
# One naming scheme for every platform: YYYY-MM-DD.PLATFORM.INSTRUMENT.INSTITUTION.ext
# The instrument token is the stream token unless NAME_PARTS says otherwise.
PLATFORM_TOKEN = {"zeppelin": "ZEP", "container": "CONT", "loobos": "LOOBOS"}
PLATFORM_TOKENS = {   # token: what it stands for (shown in the format document)
    "ZEP": "Zeppelin", "CONT": "Cologne container", "MOBILAB": "MobiLab",
    "UAS": "UAS at Sinthern", "AIRFIELD": "Airfield (ground)", "SELHAUSEN": "Selhausen site",
    "BIKE": "Bicycle sensors", "WUEST": "Wüstebach tower", "LOOBOS": "Loobos tower",
}
INSTITUTION_TOKENS = {
    "FZJ": "Forschungszentrum Jülich", "KIT": "Karlsruhe Institute of Technology",
    "GUF": "Goethe University Frankfurt", "UOC": "University of Cologne",
    "UT": "University of Tübingen", "BAST": "Federal Highway Research Institute",
    "WUR": "Wageningen University", "UU": "Utrecht University",
}
KIT_ROWS = ("PTRMS", "METEO", "GAS-KIT", "CPC", "FIDAS", "SMPS", "AE33")
NAME_PARTS = {   # (platform key, stream token): (platform, instrument, institution)
    ("zeppelin", "PARTECTOR"): ("ZEP", "PARTECTOR", "GUF"),
    **{("container", t): ("CONT", "TRACEGAS" if t == "GAS-KIT" else t, "KIT") for t in KIT_ROWS},
    ("loobos", "VOC"): ("LOOBOS", "VOC", "UU"),
    ("ground", "MOBILAB-GAS"): ("MOBILAB", "<INSTRUMENT>", "FZJ"),
    ("ground", "MOBILAB-PARTICLES"): ("MOBILAB", "<INSTRUMENT>", "FZJ"),
    ("ground", "MOBILAB-VOC"): ("MOBILAB", "<INSTRUMENT>", "FZJ"),
    ("ground", "WUESTEBACH"): ("WUEST", "PTRMS", "KIT"),
    ("ground", "UAS-WIND"): ("UAS", "WIND", "UT"),
    ("ground", "UAS-NO2"): ("UAS", "NO2", "BAST"),
    ("ground", "BAST-EXTRA"): ("MOBILAB", "<INSTRUMENT>", "BAST"),
    ("ground", "FLOX-AIRFIELD"): ("AIRFIELD", "FLOX", "FZJ"),
    ("ground", "FLOX-SELHAUSEN"): ("SELHAUSEN", "FLOX", "FZJ"),
    ("ground", "BIKES"): ("BIKE", "<SENSOR>", "FZJ"),
}
OWN_FORMAT = {   # geospatial and external streams keep their own names
    "LULC": "Flight_CCMMDD_CCFLUX_LULC_corridor_1000m_10m.tif",
    "NDVI": "Flight_CCMMDD_CCFLUX_NDVI_<period>_corridor_1000m_10m.tif",
    "TREES": "Flight_CCMMDD_TS_<product>_10m.tif, Flight_CCMMDD_TreeSpecies.gpkg",
    "FLIR": "Flight_CCMMDD_FLIR_<product>_<resolution>.tif",
    "MICASENSE": "Flight_CCMMDD_MICASENSE_<product>_<resolution>.tif",
    "GOPRO": "Imagery stays with the owner",
    "VITAL": "Link to the VITAL-II data",
    "UAS-WIND": "Link to the Tübingen archive",
}


def file_names(pk: str, s: Stream) -> tuple[str, str]:
    """(data file name, metadata file name) a stream is expected to use."""
    if s.token in OWN_FORMAT:
        return OWN_FORMAT[s.token], "README per product"
    plat, instr, inst = NAME_PARTS.get((pk, s.token), (PLATFORM_TOKEN.get(pk, "?"), s.token, "WUR" if pk == "loobos" else "FZJ"))
    return f"YYYY-MM-DD.{plat}.{instr}.{inst}.csv", f"Metadata.{plat}.{instr}.{inst}.txt"


# Expected date of submission per stream, as the teams reply. Key = (platform
# key, stream token), value = free text such as "15 Jan 2027". Empty = not agreed.
EXPECTED_SUBMISSION: dict[tuple[str, str], str] = {   # data meeting, 4 December 2026
    ('zeppelin', 'NOSEBOOM'): 'March 2027',
    ('zeppelin', 'VOCUS'): 'March 2027',
    ('zeppelin', 'PICARRO'): 'March 2027',
    ('zeppelin', 'MIRO'): 'March 2027',
    ('zeppelin', 'KOH'): 'March 2027',
    ('zeppelin', 'GC'): 'March 2027',
    ('zeppelin', 'PARTECTOR'): 'TBD, aim January 2027',
    ('zeppelin', 'OPC'): 'March 2027',
    ('zeppelin', 'FLOX'): 'March 2027',
    ('zeppelin', 'FLIR'): 'January 2027',
    ('zeppelin', 'MICASENSE'): 'March 2027',
    ('zeppelin', 'GOPRO'): 'January 2027',
    ('container', 'O3'): 'February 2027',
    ('container', 'ICAD-NOX'): 'February 2027',
    ('container', 'ICAD-HONO'): 'February 2027',
    ('container', 'PICARRO-GHG'): 'February 2027',
    ('container', 'PICARRO-HCHO'): 'February 2027',
    ('container', 'KOH'): 'March 2027',
    ('container', 'CARTRIDGE'): 'March 2027',
    ('container', 'PTRMS'): 'TBD',
    ('container', 'METEO'): 'January 2027',
    ('container', 'GAS-KIT'): 'January 2027',
    ('container', 'CPC'): 'January 2027',
    ('container', 'FIDAS'): 'January 2027',
    ('container', 'SMPS'): 'January 2027',
    ('container', 'AE33'): 'January 2027',
    ('ground', 'MOBILAB-GAS'): 'February 2027',
    ('ground', 'MOBILAB-PARTICLES'): 'February 2027',
    ('ground', 'MOBILAB-VOC'): 'April 2027',
    ('ground', 'WUESTEBACH'): 'TBD',
    ('ground', 'UAS-WIND'): 'Archived in Tübingen; link to follow',
    ('ground', 'UAS-NO2'): 'Pending',
    ('ground', 'BAST-EXTRA'): 'Pending',
    ('ground', 'VITAL'): 'Own archive; link to follow',
    **{('loobos', t): 'February 2027 (final)'
       for t in ('FLUXES', 'METEO', 'METEOSENS', 'AUXDATA', 'O3', 'NO2', 'VOC')},
    ('ground', 'FLOX-SELHAUSEN'): 'Can be provided',
    ('ground', 'BIKES'): 'March 2027',
}


if __name__ == "__main__":
    for f in FLIGHTS:
        print(f"{f.id}  {f.date}  {f.takeoff}-{f.landing} UTC  {f.hours:4.1f} h  {f.target}")
    print(f"{len(FLIGHTS)} flights, {sum(f.hours for f in FLIGHTS):.1f} h")
