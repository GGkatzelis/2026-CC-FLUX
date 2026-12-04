"""Build the CC-FLUX 2026 data status page (one self-contained HTML file).

    python status_page.py             # write output/CC-FLUX_2026_Data_Status.html
    python status_page.py --publish   # also copy page, PDF and format draft into the sciebo folder

The page shows the flights, what every platform has on sciebo per flight or
day, the folder structure and the proposed submission format. It reads file
names only; the campaign definition and the matching rules are in campaign.py.
"""
from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import math
import shutil
import subprocess
from collections import defaultdict

import campaign as C
import inventory
import settings

E = html.escape
TEMPLATE = settings.HERE / "status_template.html"


def day_label(d: dt.date) -> str:
    return f"{d.day} {d:%b}"


# --- maps --------------------------------------------------------------------
def projector(tracks, width, pad=10):
    pts = [p for t in tracks.values() for p in t] + [[v[1], v[0]] for v in C.SITES.values()]
    lons, lats = [p[0] for p in pts], [p[1] for p in pts]
    k = math.cos(math.radians(sum(lats) / len(lats)))
    x0, x1, y0, y1 = min(lons) * k, max(lons) * k, min(lats), max(lats)
    s = (width - 2 * pad) / (x1 - x0)
    height = (y1 - y0) * s + 2 * pad

    def proj(lon, lat):
        return round(pad + (lon * k - x0) * s, 1), round(pad + (y1 - lat) * s, 1)
    return proj, round(height)


def path_d(track, proj):
    return "M" + " L".join("{},{}".format(*proj(lon, lat)) for lon, lat in track)


def overview_map(tracks, width=360):
    proj, h = projector(tracks, width, pad=26)
    out = [f'<svg class="map" viewBox="0 0 {width} {h}" role="img" '
           f'aria-label="Tracks of all ten flights with the ground sites">']
    for fid, t in tracks.items():
        out.append(f'<path class="trk all" d="{path_d(t, proj)}"><title>{fid}</title></path>')
    for name, (lat, lon, show) in C.SITES.items():
        x, y = proj(lon, lat)
        out.append(f'<circle class="site" cx="{x}" cy="{y}" r="4"><title>{E(name)}</title></circle>')
        if show:
            anchor, dx = ("end", -8) if x > width * 0.6 else ("start", 8)
            out.append(f'<text class="sitelabel" x="{x + dx}" y="{y + 4}" text-anchor="{anchor}">{E(name)}</text>')
    out.append("</svg>")
    return "".join(out)


def mini_map(tracks, fid, width=150):
    proj, h = projector(tracks, width, pad=6)
    out = [f'<svg class="map mini" viewBox="0 0 {width} {h}" role="img" aria-label="Track of {fid}">']
    out += [f'<path class="trk ghost" d="{path_d(t, proj)}"/>' for k, t in tracks.items() if k != fid]
    if fid in tracks:
        out.append(f'<path class="trk one" d="{path_d(tracks[fid], proj)}"/>')
    for name, (lat, lon, _) in C.SITES.items():
        x, y = proj(lon, lat)
        out.append(f'<circle class="site" cx="{x}" cy="{y}" r="2.2"><title>{E(name)}</title></circle>')
    out.append("</svg>")
    return "".join(out)


def flights_section(tracks):
    cards = []
    for f in C.FLIGHTS:
        note = f'<p class="fnote">{E(f.note)}</p>' if f.note else ""
        cards.append(
            f'<article class="fcard"><header><b>{f.id}</b><span>{day_label(f.date)}</span></header>'
            f'{mini_map(tracks, f.id) if tracks else ""}'
            f'<p class="ftimes">{f.takeoff}&ndash;{f.landing} UTC &middot; {f.hours:.1f} h</p>'
            f'<p class="ftarget">{E(f.target)}</p>{note}</article>')
    over = overview_map(tracks) if tracks else "<p>Run flight_tracks.py to add the maps.</p>"
    return f'<div class="flights"><figure class="overview">{over}<figcaption>All ten tracks. ' \
           f'Dots are the airfield and the ground sites.</figcaption></figure>' \
           f'<div class="fgrid">{"".join(cards)}</div></div>'


# --- matrices ----------------------------------------------------------------
def matrix(pk, unit, streams, cells, detail, public=False):
    cols = [f.id for f in C.FLIGHTS] if unit == "flight" else C.DAYS
    head = ['<th class="rowh" scope="col">Data stream</th><th class="own" scope="col">Responsible</th>'
            '<th class="exp" scope="col">Expected submission</th>']
    for c in cols:
        if unit == "flight":
            f = C.FLIGHT_BY_ID[c]
            head.append(f'<th scope="col"><b>{c}</b><span>{day_label(f.date)}</span></th>')
        else:
            fl = C.FLIGHT_BY_DATE.get(c)
            mark = f'<i title="Flight {fl.id}">&#9992;</i>' if fl else ""
            head.append(f'<th scope="col" class="{"fday" if fl else ""}"><b>{c.day}</b><span>{c:%b}</span>{mark}</th>')
    rows = []
    for s in streams:
        note = f'<small class="snote">{E(s.note)}</small>' if s.note else ""
        tds = [f'<th class="rowh" scope="row"><b>{E(s.name)}</b><small>{E(s.measures)}</small>{note}</th>'
               f'<td class="own">{E(s.owner)}</td>'
               + (f'<td class="exp">{E(exp)}</td>' if (exp := C.EXPECTED_SUBMISSION.get((pk, s.token)))
                  else '<td class="exp tba">to be agreed</td>')]
        for c in cols:
            hits = cells.get((pk, s.token, c), [])
            lv = inventory.best(hits)
            col = c if unit == "flight" else day_label(c)
            if hits:
                cid = f"{pk}|{s.token}|{c}"
                detail[cid] = {"t": f"{s.name} · {col}", "lv": C.LEVEL_LABEL[lv],
                               "f": [[h.level, h.path, h.size] for h in
                                     sorted(hits, key=lambda h: (-inventory.RANK[h.level], h.path))]}
                attrs = "" if public else f' tabindex="0" data-c="{E(cid)}"'
                tds.append(f'<td class="c lv-{lv}"{attrs} '
                           f'title="{E(s.name)} · {col}: {C.LEVEL_LABEL[lv]}, {len(hits)} file(s)">'
                           f'{C.LEVEL_SHORT[lv]}</td>')
            else:
                tds.append(f'<td class="c lv-none" title="{E(s.name)} · {col}: nothing on Sciebo">&ndash;</td>')
        rows.append("<tr>" + "".join(tds) + "</tr>")
    return (f'<div class="mwrap"><table class="matrix {unit}"><thead><tr>{"".join(head)}</tr></thead>'
            f'<tbody>{"".join(rows)}</tbody></table></div>'
            + ("" if public else f'<div class="detail" id="detail-{pk}" aria-live="polite">'
               f'<p class="hint">Select a coloured cell to list its files.</p></div>'))


def legend():
    items = "".join(f'<li><span class="sw lv-{lv}">{C.LEVEL_SHORT[lv] or "&ndash;"}</span>{C.LEVEL_LABEL[lv]}</li>'
                    for lv in reversed(C.LEVELS))
    return f'<ul class="legend">{items}</ul>'


def summary(cells):
    """One 100 % bar per platform: share of its stream x flight (or day) cells at each status."""
    rows = []
    for pk, title, unit, streams in C.PLATFORMS:
        cols = [f.id for f in C.FLIGHTS] if unit == "flight" else C.DAYS
        count = defaultdict(int)
        for s in streams:
            for c in cols:
                count[inventory.best(cells.get((pk, s.token, c), []))] += 1
        total = len(streams) * len(cols)
        segs = []
        for lv in reversed(C.LEVELS):
            n = count[lv]
            if not n:
                continue
            pct = 100 * n / total
            label = f"{pct:.0f}%" if pct >= 6 else ""
            segs.append(f'<span class="seg lv-{lv}" style="flex:{n} 1 0" '
                        f'title="{C.LEVEL_LABEL[lv]}: {n} of {total} ({pct:.0f}%)">{label}</span>')
        with_files = 100 * (total - count["none"]) / total
        what = "flights" if unit == "flight" else "days"
        rows.append(
            f'<div class="sb-row"><div class="sb-name"><b>{E(title)}</b>'
            f'<small>{len(streams)} streams &times; {len(cols)} {what}</small></div>'
            f'<div class="sb-bar" role="img" aria-label="{E(title)}: {with_files:.0f}% with files, '
            f'{100 * count["archived"] / total:.0f}% archived">{"".join(segs)}</div>'
            f'<div class="sb-val"><b>{with_files:.0f}%</b><small>with files on Sciebo</small></div></div>')
    return ('<div class="sbars"><h3>How complete is each platform</h3>'
            '<p class="sub">Share of all stream and flight (or day) combinations at each status.</p>'
            + "".join(rows) + legend() + "</div>")


def findings(cells, off_grid, unmatched):
    streams = [(pk, s) for pk, _, _, ss in C.PLATFORMS for s in ss]
    have = {(pk, tok) for pk, tok, _ in cells}
    empty = [s.name for pk, s in streams if (pk, s.token) not in have]
    zep = [s for pk, s in streams if pk == "zeppelin"]
    ql_only = [s.name for s in zep
               if (lv := {inventory.best(cells.get(("zeppelin", s.token, f.id), [])) for f in C.FLIGHTS} - {"none"})
               and lv <= {"quicklook", "log"}]
    oct_ids = [f.id for f in C.FLIGHTS if f.date.month == 10]
    no_oct = [s.name for s in zep if ("zeppelin", s.token) in have
              and not any(cells.get(("zeppelin", s.token, i)) for i in oct_ids)]
    big = sorted(unmatched, key=lambda u: -u[1])[:3]
    li = [
        f"<b>{len(have)} of {len(streams)} data streams</b> have at least one file on Sciebo. "
        f"In the archive so far: the land-surface products and the Loobos tower files, which keep "
        f"their own format. No time-series data has been checked or archived yet.",
        f"<b>Quicklooks or logs only</b> (no data files): {E(', '.join(ql_only))}." if ql_only else "",
        f"<b>No files at all:</b> {E(', '.join(empty))}." if empty else "",
        f"<b>Nothing for the October flights:</b> {E(', '.join(no_oct))}." if no_oct else "",
        f"<b>{len(off_grid)} files</b> belong to a known stream but to a day without a flight "
        f"(for example 1 August, or tube logs dated 12 and 15 August and 5 October).",
        f"<b>{len(unmatched)} files</b> are not assigned to any stream: combined or example files, "
        f"campaign-wide layers, figures and code. The largest are "
        + ", ".join(f"{E(p.split('/')[-1])} ({s / 1e9:.1f} GB)" for p, s in big) + ".",
    ]
    return "<ul class='findings'>" + "".join(f"<li>{x}</li>" for x in li if x) + "</ul>"


def names_rows():
    for pk, title, _, streams in C.PLATFORMS:
        for s in streams:
            yield (title, s.name, *C.file_names(pk, s))


def names_html() -> str:
    out, last = [], None
    for title, name, data, meta in names_rows():
        plat = f"<b>{E(title)}</b>" if title != last else ""
        last = title
        out.append(f"<tr><td>{plat}</td><td>{E(name)}</td><td><code>{E(data)}</code></td>"
                   f"<td><code>{E(meta)}</code></td></tr>")
    return ('<table class="plain names"><tr><th>Platform</th><th>Data stream</th><th>Data file</th>'
            '<th>Metadata file</th></tr>' + "".join(out) + "</table>")


def names_markdown() -> str:
    lines = ["| Platform | Data stream | Data file | Metadata file |", "|---|---|---|---|"]
    lines += [f"| {t} | {n} | `{d}` | `{m}` |" for t, n, d, m in names_rows()]
    lines += ["", "**Platform tokens:** " + ", ".join(f"`{k}` ({v})" for k, v in C.PLATFORM_TOKENS.items()) + ".",
              "", "**Institution tokens:** " + ", ".join(f"`{k}` ({v})" for k, v in C.INSTITUTION_TOKENS.items()) + "."]
    return "\n".join(lines)


def update_format_draft() -> None:
    """Keep the name table in the format document identical to the one on the page."""
    start, end = "<!-- NAMES:START -->", "<!-- NAMES:END -->"
    text = settings.FORMAT_DRAFT.read_text(encoding="utf-8")
    if start in text and end in text:
        a, b = text.index(start) + len(start), text.index(end)
        settings.FORMAT_DRAFT.write_text(text[:a] + "\n" + names_markdown() + "\n" + text[b:], encoding="utf-8")


def build(public: bool = False) -> str:
    """public=True leaves out the file lists (folder and file names stay on sciebo)."""
    cells, off_grid, unmatched, n_files = inventory.scan()
    tracks = json.loads(settings.TRACKS_JSON.read_text(encoding="utf-8")) if settings.TRACKS_JSON.exists() else {}
    detail: dict = {}
    sections = {pk: matrix(pk, unit, streams, cells, detail, public) for pk, _, unit, streams in C.PLATFORMS}
    if public:
        detail = {}
    n_streams = sum(len(ss) for *_, ss in C.PLATFORMS)
    n_have = len({(pk, tok) for pk, tok, _ in cells})
    by_class = defaultdict(list)
    for *_, ss in C.PLATFORMS:
        for s in ss:
            by_class[s.data_class].append(s.name)
    page = TEMPLATE.read_text(encoding="utf-8")
    repl = {
        "{{GENERATED}}": f"{dt.datetime.now():%d %B %Y, %H:%M}",
        "{{PAGES_URL}}": settings.PAGES_URL,
        "{{N_FILES}}": f"{n_files:,}",
        "{{N_FLIGHTS}}": str(len(C.FLIGHTS)),
        "{{HOURS}}": f"{sum(f.hours for f in C.FLIGHTS):.0f}",
        "{{N_STREAMS}}": str(n_streams),
        "{{N_HAVE}}": str(n_have),
        "{{N_ARCH}}": str(len({(pk, tok) for (pk, tok, _), hits in cells.items()
                               if inventory.best(hits) == "archived"})),
        "{{FLIGHTS}}": flights_section(tracks),
        "{{LEGEND}}": legend(),
        "{{FILENAMES}}": names_html(),
        "{{SUMMARY}}": summary(cells),
        "{{FINDINGS}}": findings(cells, off_grid, unmatched),
        "{{M_ZEPPELIN}}": sections["zeppelin"],
        "{{M_CONTAINER}}": sections["container"],
        "{{M_LOOBOS}}": sections["loobos"],
        "{{M_GROUND}}": sections["ground"],
        "{{DETAIL_JSON}}": json.dumps(detail, ensure_ascii=False).replace("</", "<\\/"),
        "{{LEVEL_LABELS}}": json.dumps(C.LEVEL_LABEL),
    }
    for k, v in repl.items():
        page = page.replace(k, v)
    return page


def to_pdf(page, pdf) -> bool:
    """Print the page to PDF with headless Edge (sciebo's web viewer shows PDFs, not HTML)."""
    if not settings.EDGE.exists():
        return False
    pdf.unlink(missing_ok=True)
    subprocess.run([str(settings.EDGE), "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
                    f"--print-to-pdf={pdf}", page.as_uri()],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=180)
    return pdf.exists()


def redirect_page() -> str:
    """The HTML on sciebo: it opens the online page, so it is never out of date."""
    url = E(settings.PAGES_URL)
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta http-equiv="refresh" content="0; url={url}">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>CC-FLUX 2026 Data Status</title>
<script>location.replace("{url}");</script>
<style>body{{font-family:Segoe UI,Arial,sans-serif;margin:40px 16px;background:#fff;color:#1f2328}}
a{{color:#0b5cad}}</style></head>
<body><h1>CC-FLUX 2026 data status</h1>
<p>Opening the live status page: <a href="{url}">{url}</a></p></body></html>
"""


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--publish", action="store_true", help="also copy the page into the sciebo folder")
    a = ap.parse_args()
    out = settings.STATUS_HTML_LOCAL
    out.parent.mkdir(exist_ok=True)
    update_format_draft()
    out.write_text(build(), encoding="utf-8")
    print(f"wrote {out}")
    pdf = out.with_suffix(".pdf")
    made_pdf = to_pdf(out, pdf)
    print(f"wrote {pdf}" if made_pdf else "PDF not written (Edge not found or printing failed)")
    if a.publish:
        dest = settings.DATA                     # next to Incoming and Archive
        todo = [out, settings.FORMAT_DRAFT] + ([pdf] if made_pdf else [])
        for src in todo:
            if src == out:      # as for SAPHFIRE: the sciebo HTML only forwards to the online page
                (dest / src.name).write_text(redirect_page(), encoding="utf-8")
            else:
                shutil.copyfile(src, dest / src.name)
            print(f"copied to {dest / src.name}")
            stale = settings.SCIEBO_ROOT / src.name      # earlier copies sat in the root
            if stale.exists():
                stale.unlink()
                print(f"removed earlier copy {stale}")
