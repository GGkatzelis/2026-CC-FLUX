# CC-FLUX 2026: Data Submission and File Format

**Draft 0.1, 3 December 2026. For discussion at the data meeting; nothing here is binding yet.**

This document describes how data from all CC-FLUX platforms reach the common archive: where to upload, how to name files, and what format they must be in. It is adapted from the format used for SAPHFIRE 2026.

Every submitted file is read by a tool that checks it and writes a harmonised copy that everyone can use. The tool can only do that if the files are predictable. A file that breaks a rule is not repaired by hand: its team gets a short list of what to fix and uploads it again.

Points that still need a decision are collected in section 9.

## 1. Where to upload

All data go to the shared Sciebo folder.

| Folder | What it is for |
|---|---|
| `1_Data/Incoming - Upload` | Where you put your files, every time. This is the only folder you write to. |
| `1_Data/Archive - Download` | Where the checked data appear. Read from here; do not upload here. |
| `_Prelim (as uploaded)` | The files uploaded before this format existed, unchanged. They stay until their owner has delivered them in the common format. |

Do not create subfolders inside `Incoming - Upload`. The file name carries the date, platform and instrument, and the tool sorts everything into the archive.

For your first upload, send **one single day** and say so, before converting the whole campaign.

## 2. Which rules apply to your data

| Class | Typical data | What you deliver |
|---|---|---|
| **Time series** | Vocus, Picarro, MIRO, kOH, Partector, OPC, FLOX, noseboom, container instruments, MobiLab, UAS NO2 | CSV as in sections 3 and 4 |
| **Samples** | GC sorbent tubes, cartridges | CSV as in sections 3 and 5 |
| **Geospatial** | FLIR, MicaSense, land cover, NDVI, tree species | Your own format, as in section 6 |
| **External standard** | Loobos and Wüstebach ICOS files; VITAL-II and UAS wind (linked, kept in their own archives) | As delivered, as in section 6 |

Flux products (wavelet fluxes along flight legs, footprints) are not covered yet. Their format will be defined once the first flux calculations exist.

## 3. File names

One file per instrument per UTC calendar day. The name has five fields separated by periods:

```
YYYY-MM-DD.PLATFORM.INSTRUMENT.INSTITUTION.csv

2026-08-06.ZEP.VOCUS.FZJ.csv
2026-08-06.ZEP.GC.FZJ.csv
2026-08-07.MOBILAB.PTRMS.FZJ.csv
2026-08-09.CONT.SMPS.KIT.csv
```

- The date is the UTC day of the data in the file. Zeppelin flights never cross midnight, so one file is one flight. You do not cut your data at take-off and landing; the tool does that from the flight log.
- Use the tokens below. No periods or spaces anywhere else in the name.
- If your instrument is missing from the table below, or you need more than one file per day, ask for a token instead of inventing one.

**File names for every data stream.** Use exactly these names; the platform, instrument and institution tokens are fixed so that every team spells them the same way. `<INSTRUMENT>` and `<SENSOR>` are placeholders for tokens still to be agreed with that team.

<!-- NAMES:START -->
| Platform | Data stream | Data file | Metadata file |
|---|---|---|---|
| Zeppelin | Noseboom | `YYYY-MM-DD.ZEP.NOSEBOOM.FZJ.csv` | `Metadata.ZEP.NOSEBOOM.FZJ.txt` |
| Zeppelin | Vocus PTR-ToF-MS | `YYYY-MM-DD.ZEP.VOCUS.FZJ.csv` | `Metadata.ZEP.VOCUS.FZJ.txt` |
| Zeppelin | Picarro | `YYYY-MM-DD.ZEP.PICARRO.FZJ.csv` | `Metadata.ZEP.PICARRO.FZJ.txt` |
| Zeppelin | MIRO MGA | `YYYY-MM-DD.ZEP.MIRO.FZJ.csv` | `Metadata.ZEP.MIRO.FZJ.txt` |
| Zeppelin | kOH-LIF | `YYYY-MM-DD.ZEP.KOH.FZJ.csv` | `Metadata.ZEP.KOH.FZJ.txt` |
| Zeppelin | GC sorbent tube sampler | `YYYY-MM-DD.ZEP.GC.FZJ.csv` | `Metadata.ZEP.GC.FZJ.txt` |
| Zeppelin | Partector 2 Pro | `YYYY-MM-DD.ZEP.PARTECTOR.GUF.csv` | `Metadata.ZEP.PARTECTOR.GUF.txt` |
| Zeppelin | OPC-N3 (x2) | `YYYY-MM-DD.ZEP.OPC.FZJ.csv` | `Metadata.ZEP.OPC.FZJ.txt` |
| Zeppelin | AirFLOX | `YYYY-MM-DD.ZEP.FLOX.FZJ.csv` | `Metadata.ZEP.FLOX.FZJ.txt` |
| Zeppelin | FLIR thermal camera | `Flight_CCMMDD_FLIR_<product>_<resolution>.tif` | `README per product` |
| Zeppelin | MicaSense RedEdge-P | `Flight_CCMMDD_MICASENSE_<product>_<resolution>.tif` | `README per product` |
| Zeppelin | GoPro | `Imagery stays with the owner` | `README per product` |
| Zeppelin | Land cover | `Flight_CCMMDD_CCFLUX_LULC_corridor_1000m_10m.tif` | `README per product` |
| Zeppelin | NDVI | `Flight_CCMMDD_CCFLUX_NDVI_<period>_corridor_1000m_10m.tif` | `README per product` |
| Zeppelin | Tree species | `Flight_CCMMDD_TS_<product>_10m.tif, Flight_CCMMDD_TreeSpecies.gpkg` | `README per product` |
| Cologne container | Ozone (2B Tech 211) | `YYYY-MM-DD.CONT.O3.FZJ.csv` | `Metadata.CONT.O3.FZJ.txt` |
| Cologne container | ICAD 1042 | `YYYY-MM-DD.CONT.ICAD-NOX.FZJ.csv` | `Metadata.CONT.ICAD-NOX.FZJ.txt` |
| Cologne container | ICAD 1062 | `YYYY-MM-DD.CONT.ICAD-HONO.FZJ.csv` | `Metadata.CONT.ICAD-HONO.FZJ.txt` |
| Cologne container | Picarro G2401 | `YYYY-MM-DD.CONT.PICARRO-GHG.FZJ.csv` | `Metadata.CONT.PICARRO-GHG.FZJ.txt` |
| Cologne container | Picarro G2307 | `YYYY-MM-DD.CONT.PICARRO-HCHO.FZJ.csv` | `Metadata.CONT.PICARRO-HCHO.FZJ.txt` |
| Cologne container | OH reactivity (LIF) | `YYYY-MM-DD.CONT.KOH.FZJ.csv` | `Metadata.CONT.KOH.FZJ.txt` |
| Cologne container | Cartridge sampler | `YYYY-MM-DD.CONT.CARTRIDGE.FZJ.csv` | `Metadata.CONT.CARTRIDGE.FZJ.txt` |
| Cologne container | Fusion PTR-MS with CHARON | `YYYY-MM-DD.CONT.PTRMS.KIT.csv` | `Metadata.CONT.PTRMS.KIT.txt` |
| Cologne container | Meteorology | `YYYY-MM-DD.CONT.METEO.KIT.csv` | `Metadata.CONT.METEO.KIT.txt` |
| Cologne container | O3, NH3, NO2 (optional) | `YYYY-MM-DD.CONT.TRACEGAS.KIT.csv` | `Metadata.CONT.TRACEGAS.KIT.txt` |
| Cologne container | CPC 3756 | `YYYY-MM-DD.CONT.CPC.KIT.csv` | `Metadata.CONT.CPC.KIT.txt` |
| Cologne container | FIDAS 200 | `YYYY-MM-DD.CONT.FIDAS.KIT.csv` | `Metadata.CONT.FIDAS.KIT.txt` |
| Cologne container | SMPS | `YYYY-MM-DD.CONT.SMPS.KIT.csv` | `Metadata.CONT.SMPS.KIT.txt` |
| Cologne container | Aethalometer AE33 (optional) | `YYYY-MM-DD.CONT.AE33.KIT.csv` | `Metadata.CONT.AE33.KIT.txt` |
| Loobos tower | ICOS eddy-covariance fluxes | `YYYY-MM-DD.LOOBOS.FLUXES.WUR.csv` | `Metadata.LOOBOS.FLUXES.WUR.txt` |
| Loobos tower | ICOS meteorology | `YYYY-MM-DD.LOOBOS.METEO.WUR.csv` | `Metadata.LOOBOS.METEO.WUR.txt` |
| Loobos tower | ICOS meteorology, single sensors | `YYYY-MM-DD.LOOBOS.METEOSENS.WUR.csv` | `Metadata.LOOBOS.METEOSENS.WUR.txt` |
| Loobos tower | ICOS auxiliary data | `YYYY-MM-DD.LOOBOS.AUXDATA.WUR.csv` | `Metadata.LOOBOS.AUXDATA.WUR.txt` |
| Loobos tower | Ozone | `YYYY-MM-DD.LOOBOS.O3.WUR.csv` | `Metadata.LOOBOS.O3.WUR.txt` |
| Loobos tower | NO2 (LGR) | `YYYY-MM-DD.LOOBOS.NO2.WUR.csv` | `Metadata.LOOBOS.NO2.WUR.txt` |
| Loobos tower | VOC (PTR-MS) | `YYYY-MM-DD.LOOBOS.VOC.UU.csv` | `Metadata.LOOBOS.VOC.UU.txt` |
| Mobile, Wüstebach and UAS | MobiLab: inorganic trace gases | `YYYY-MM-DD.MOBILAB.<INSTRUMENT>.FZJ.csv` | `Metadata.MOBILAB.<INSTRUMENT>.FZJ.txt` |
| Mobile, Wüstebach and UAS | MobiLab: particles | `YYYY-MM-DD.MOBILAB.<INSTRUMENT>.FZJ.csv` | `Metadata.MOBILAB.<INSTRUMENT>.FZJ.txt` |
| Mobile, Wüstebach and UAS | MobiLab: VOCs (GC) | `YYYY-MM-DD.MOBILAB.<INSTRUMENT>.FZJ.csv` | `Metadata.MOBILAB.<INSTRUMENT>.FZJ.txt` |
| Mobile, Wüstebach and UAS | Wüstebach tower | `YYYY-MM-DD.WUEST.PTRMS.KIT.csv` | `Metadata.WUEST.PTRMS.KIT.txt` |
| Mobile, Wüstebach and UAS | UAS Sinthern: wind | `Link to the Tübingen archive` | `README per product` |
| Mobile, Wüstebach and UAS | UAS Sinthern: NO2 profiles | `YYYY-MM-DD.UAS.NO2.BAST.csv` | `Metadata.UAS.NO2.BAST.txt` |
| Mobile, Wüstebach and UAS | BASt: additional measurements | `YYYY-MM-DD.MOBILAB.<INSTRUMENT>.BAST.csv` | `Metadata.MOBILAB.<INSTRUMENT>.BAST.txt` |
| Mobile, Wüstebach and UAS | FLOX at the airfield | `YYYY-MM-DD.AIRFIELD.FLOX.FZJ.csv` | `Metadata.AIRFIELD.FLOX.FZJ.txt` |
| Mobile, Wüstebach and UAS | FLOX Selhausen | `YYYY-MM-DD.SELHAUSEN.FLOX.FZJ.csv` | `Metadata.SELHAUSEN.FLOX.FZJ.txt` |
| Mobile, Wüstebach and UAS | Bicycle sensors | `YYYY-MM-DD.BIKE.<SENSOR>.FZJ.csv` | `Metadata.BIKE.<SENSOR>.FZJ.txt` |
| Mobile, Wüstebach and UAS | VITAL-II | `Link to the VITAL-II data` | `README per product` |

**Platform tokens:** `ZEP` (Zeppelin), `CONT` (Cologne container), `MOBILAB` (MobiLab), `UAS` (UAS at Sinthern), `AIRFIELD` (Airfield (ground)), `SELHAUSEN` (Selhausen site), `BIKE` (Bicycle sensors), `WUEST` (Wüstebach tower), `LOOBOS` (Loobos tower).

**Institution tokens:** `FZJ` (Forschungszentrum Jülich), `KIT` (Karlsruhe Institute of Technology), `GUF` (Goethe University Frankfurt), `UOC` (University of Cologne), `UT` (University of Tübingen), `BAST` (Federal Highway Research Institute), `WUR` (Wageningen University), `UU` (Utrecht University).
<!-- NAMES:END -->

## 4. Time series

**Rule 1. CSV, HDF5 or NetCDF.** CSV is comma separated with a period as the decimal separator: no semicolons, no decimal commas, no tab-separated or Excel files. HDF5 (`.h5`) and NetCDF (`.nc`) are accepted as well, with the same file name and the layout used for SAPHIR and SAPHFIRE (flat, one dataset or variable per quantity, a `units` attribute on each). An HDF5 or NetCDF file carries its metadata inside, as global attributes with the keys of section 7, so no separate metadata file is needed. The archive provides every time series as CSV and as NetCDF4 (`.nc`), written on our side from whichever format was submitted. A NetCDF4 file is an HDF5 file, so the same file opens with NetCDF tools and with HDF5 tools. It holds a `time` coordinate (seconds since 1970-01-01 00:00:00 UTC), one variable per quantity with `units` and `long_name`, and every field of the metadata file of section 7 as a global attribute, together with the source file and the conversion history. The data and the description of the instrument therefore travel in one file.

**Rule 2. Time is UTC.** The first column is named `time_utc`:

```
time_utc
2026-08-06 09:30:00
2026-08-06 09:30:00.100      (decimal seconds are allowed)
```

No local time, no offset column. If your values are averages, the metadata file says whether the timestamp is the start or the centre of the interval (`time_reference`).

**Rule 3. Native time resolution.** Deliver the data at the rate the instrument recorded them (10 Hz stays 10 Hz). Do not average or interpolate onto another instrument's time axis. Flux calculations need the original resolution.

**Rule 4. Every variable carries its unit.** The column name is the quantity, a space, and the unit in square brackets. ASCII only.

```
time_utc,NO [ppbv],NO2 [ppbv],O3 [ppbv]
time_utc,w [m s-1],T [degC],p [hPa]
time_utc,C10H16 [ppbv],C5H8 [ppbv]
```

For a quantity without a unit, write `1` or `a.u.`, never a blank. For mass spectrometry, name the column by the formula of the neutral molecule, not by the ion mass.

**Rule 5. Missing data are declared.** Leave the field blank or write `NaN`. Never use -999, 0 or a software fill value: every number in the file is treated as a measurement.

**Rule 6. Comments.** Any line starting with `#` is skipped. Use it at the top of the file for notes about that day.

**Rule 7. Position.**

- **Zeppelin instruments do not add their own latitude, longitude or altitude.** The noseboom file is the single reference for position and wind, and every other Zeppelin file is matched to it by time.
- **Platforms with their own GPS** (MobiLab, UAS, bicycles) include `lat [deg]`, `lon [deg]` and, where measured, `alt [m]` as columns.

**Rule 8. Lag time.** For Zeppelin instruments, the metadata file states whether the inlet delay has already been removed from `time_utc` and how large it is (`lag_corrected`, `lag_s`). Both are accepted; leaving it unstated is not.

## 5. Samples

Offline samples follow the same CSV rules, with one row per sample:

```
time_utc,time_utc_end,sample_id,alpha-pinene [pptv],beta-pinene [pptv]
2026-08-06 09:30:00,2026-08-06 10:00:00,1009627,152,88
```

- `time_utc` and `time_utc_end` are the start and end of sampling, in UTC.
- `sample_id` is the tube or cartridge ID, so the row can be traced to the sampler log in `2_Logs`.
- Blanks and failed samples stay in the file, with empty values and a `#` comment or a `flag [1]` column.

## 6. Geospatial products and external standards

These are not converted.

**Geospatial products** (FLIR, MicaSense, land cover, NDVI, tree species) stay in GeoTIFF or GeoPackage. The naming already used for the land-surface products is the model:

```
Flight_CC0806_<product>_<resolution>.tif        per flight
CCFLUX_<product>_<period>_<resolution>.tif      campaign-wide
```

Each product comes with a short README stating the source data, the coordinate reference system, the processing steps and the contact. Raw imagery is too large for Sciebo and stays with its owner; the README says where.

**External standards** (ICOS files from Loobos and Wüstebach, VITAL-II products) are accepted as delivered, together with their data description file. Upload them to `Incoming - Upload` like every other file. Where the description file gives a unit for every column and states the time zone, we convert the files to the time-series format on our side (daily files, `time_utc`, units in the header) and keep the files as delivered in `_Originals`. Files that cannot be converted this way stay as delivered.

## 7. The metadata file

One plain-text file per instrument, uploaded once and again only when something changes. Name it `Metadata.PLATFORM.INSTRUMENT.INSTITUTION.txt`.

```
# Metadata.ZEP.VOCUS.FZJ.txt
platform           = ZEP
instrument         = VOCUS
institution        = FZJ
data_level         = preliminary        # preliminary or final
instrument_long    = Vocus PTR-ToF-MS, Tofwerk
instrument_serial  = serial number or other unique identifier of the instrument
measured_quantities = VOCs and OVOCs, mixing ratios
pi_name            = Firstname Lastname
pi_email           = f.lastname@institute.org
coauthors          = Name Two <n.two@inst.org>; Name Three <n.three@inst.org>;
integration_time_s = 0.1
time_reference     = start              # start or centre, required if averaged
lag_corrected      = yes                # yes or no, Zeppelin instruments
lag_s              = 1.8
inlet              = heated PFA, 4 m, 5 lpm
calibration        = gas standard before and after each flight
uncertainty        = 15 percent for calibrated species
comments           = No data on CC0813 after 08:20 UTC.
```

The `coauthors` line is how author lists for data papers are built. Please give full names and working email addresses.

## 8. Checklist before you upload

| Check | Pass condition |
|---|---|
| File name | Five fields, periods between them, tokens from section 3 |
| One day per file | Data cover one UTC calendar day |
| Format | CSV, comma separated, decimal point |
| Time | First column `time_utc`, `YYYY-MM-DD hh:mm:ss`, UTC |
| Resolution | As recorded, not averaged |
| Units | Quantity, space, unit in square brackets; never blank |
| Missing data | Blank or `NaN`; no numeric fill values |
| Position | None in Zeppelin files; `lat`, `lon` columns on GPS platforms |
| Samples | `time_utc_end` and `sample_id` columns |
| Metadata | Uploaded once, with `data_level`, lag information and co-authors |
| Destination | `1_Data/Incoming - Upload`, no subfolders |

## 9. Open points

1. **File naming.** Is a separate platform field acceptable, or should platform and instrument be one token?
2. **Position reference.** Who owns the noseboom data, and is the raw or the processed version the reference?
3. **HDF5 and NetCDF layout.** Agreed at the data meeting on 4 December 2026 that both are accepted for input and output with the metadata inside. The archive writes NetCDF4 as described under rule 1 (`to_netcdf.py`); the Loobos files are the first case. Open: whether submitted HDF5 and NetCDF files must use exactly these attribute names.
4. **Lag time.** Should teams deliver lag-corrected data, or should lags be determined centrally against the vertical wind?
5. **Release.** The white paper commits to release through FZJ and earth-data.de. If that portal prescribes a format or metadata set, the archive format should carry those fields from the start.
6. **Deadlines.** Expected submission dates were collected at the data meeting on 4 December 2026 and are shown on the status page. Open: Partector, Fusion PTR-MS, Wüstebach, BASt.
