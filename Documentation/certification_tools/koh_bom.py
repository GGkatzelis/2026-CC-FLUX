"""
Extract koH's BOM (from KOH-003 Technisch) and cable list (from KOH-004 Elektrik),
which are embedded as tables in the stamped release PDFs (koH has no Bauteilliste
xlsx). Writes koh_bom.json = {"components":[...], "cables":[...]} consumed by
build_browser.py.  Digital PDFs -> no OCR needed.
"""
import fitz, os, re, json, sys
sys.stdout.reconfigure(encoding="utf-8")
HERE = os.path.dirname(os.path.abspath(__file__))
CFG = json.load(open(os.path.join(HERE, "config.json"), encoding="utf-8"))
BASE = CFG["onedrive_base"]
FU = os.path.join(BASE, r"Instruments\07_koh\Freigabeunterlagen\Freigegeben durch ZLT")
TECH = os.path.join(FU, "KOH-003_Technisch_A_gestempelt.pdf")
ELEK = os.path.join(FU, "KOH-004_Elektrik_A_gestempelt.pdf")

def clean(c): return " ".join(str(c).split()) if c is not None else ""
def find_col(hdr, *keys):
    for j, h in enumerate(hdr):
        hl = clean(h).lower()
        if any(k in hl for k in keys): return j
    return None

# ---------------- components ----------------
# koH BOM tables consistently use columns: [Kürzel/Rackside, Component, Manufacturer, ...]
HDRWORD = re.compile(r"^(kürzel|kurzel|rackseite|baukomponente|sub-bau|forschungszentrum)", re.I)
SIDE = re.compile(r"^(Rück|Ruck|Front|Vorder)", re.I)
comps = []
d = fitz.open(TECH)
last_kuerzel = ""
for pi in range(4, 12):
    for t in d[pi].find_tables().tables:
        rows = t.extract()
        if not rows or len(rows) < 2 or len(rows[0]) < 3: continue
        if "forschungszentrum" in clean(rows[0][0]).lower():  # page-header table
            continue
        for r in rows:
            col0 = clean(r[0]); name = clean(r[1]); herst = clean(r[2])
            if not name or not herst: continue
            if HDRWORD.match(col0) or HDRWORD.match(name) or "hersteller" in herst.lower():
                continue  # header row
            if re.match(r"k?OH-\w", col0, re.I):
                last_kuerzel = col0.upper(); cid = col0.upper()
            elif SIDE.match(col0):
                cid = "KOH-Rack (" + col0 + ") · " + name
            else:
                cid = (last_kuerzel + " · " + name) if last_kuerzel else name
            comps.append({"id": cid, "type": name, "manufacturer": herst})
d.close()
# de-dup (same id+type)
seen = set(); uniq = []
for c in comps:
    key = (c["id"], c["type"])
    if key in seen: continue
    seen.add(key); uniq.append(c)
comps = uniq

# ---------------- cables ----------------
cables = []
d = fitz.open(ELEK)
for pi in range(2, 6):
    for t in d[pi].find_tables().tables:
        rows = t.extract()
        if not rows or len(rows) < 2: continue
        hdr = [clean(c) for c in rows[0]]
        c1 = find_col(hdr, "bezeichner 1", "bezeichner1")
        c2 = find_col(hdr, "bezeichner 2", "bezeichner2")
        ck = find_col(hdr, "kabelbez", "kabel-", "kabel bez")
        if c1 is None or c2 is None: continue
        for r in rows[1:]:
            von = clean(r[c1]) if c1 < len(r) else ""
            zu = clean(r[c2]) if c2 < len(r) else ""
            kab = clean(r[ck]) if ck is not None and ck < len(r) else ""
            if von or zu:
                cables.append({"von": von, "zu": zu, "cable": kab})
d.close()

json.dump({"components": comps, "cables": cables},
          open(os.path.join(HERE, "koh_bom.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
print(f"koH components: {len(comps)} | cables: {len(cables)}")
for c in comps:
    print(f"   {c['id'][:26]:26} | {c['type'][:26]:26} | {c['manufacturer'][:34]}")
print("--- cables (first 6) ---")
for c in cables[:6]:
    print(f"   {c['von'][:26]:26} -> {c['zu'][:26]:26} [{c['cable']}]")
