"""
CC-FLUX orders builder + linker  (run AFTER build_browser.py).

1. Scans the whole Offers_Orders tree -> groups PDFs into orders (by purchase
   subfolder / leading order number), typed (order copy / delivery note / offer
   / content), and enriched from Zeppelin_Orders.xlsx (manufacturer, price,
   delivered date, use-for-project).
2. Links each order to BOM components using, in priority:
      (a) component ID found in the order folder/filename  (strongest)
      (b) part-number token overlap (component TYPE + its DATASHEET filenames
          vs order description/filenames)   <- the signal that was missing
      (c) manufacturer / product-name overlap
3. Writes orders.json, injects per-component order links + a per-instrument
   Orders list into browser_data.json, and re-emits the HTML.

    <repo>/.venv/Scripts/python.exe build_orders.py
"""
import openpyxl, os, re, json, sys, warnings, hashlib
warnings.simplefilter("ignore")
sys.stdout.reconfigure(encoding="utf-8")

_HASH = {}
def file_hash(absp):
    """Content hash (size-keyed cache) to spot the same document filed under
    several folders / under different names."""
    try: st = os.path.getsize(absp)
    except OSError: return None
    k = (absp, st)
    if k in _HASH: return _HASH[k]
    h = hashlib.md5()
    try:
        with open(absp, "rb") as f:
            for chunk in iter(lambda: f.read(1 << 16), b""): h.update(chunk)
    except OSError: return None
    _HASH[k] = h.hexdigest(); return _HASH[k]

# a trailing "_2" / " (2)" / "kopie2" marks a second copy of the same document,
# but a filename simply ending in digits (…_SP4000224) must not be touched.
_COPY_SUFFIX = re.compile(r"(?:[_\-\s]+\(?\d{1,2}\)?|(?<=[A-Za-z])\d)$")
def norm_name(path):
    stem, ext = os.path.splitext(os.path.basename(path).lower())
    return _COPY_SUFFIX.sub("", stem) + ext

def tag_key(path):
    """Component IDs carried by the filename. The SAME delivery note is often
    filed once per component (KOH-3_… and KOH-8_… of one Setra shipment); those
    copies must both survive so each component can show its own."""
    return frozenset(comp_ids(os.path.basename(path)))

def dedup_paths(paths):
    """Drop duplicate copies of a document within ONE order, keeping the first
    (sorted) copy. A duplicate = same content, or same (copy-suffix-normalised)
    filename - but only when both copies carry the SAME component tag."""
    out, seen_hash, seen_name = [], set(), set()
    for p in paths:
        hh, tag = file_hash(p), tag_key(p)
        hk, nk = (hh, tag), (norm_name(p), tag)
        if (hh is not None and hk in seen_hash) or nk in seen_name: continue
        if hh is not None: seen_hash.add(hk)
        seen_name.add(nk)
        out.append(p)
    return out

HERE = os.path.dirname(os.path.abspath(__file__))
CFG = json.load(open(os.path.join(HERE, "config.json"), encoding="utf-8"))
BASE = CFG["onedrive_base"]
DATA_JSON = os.path.join(HERE, "browser_data.json")
OUT_ORDERS = os.path.join(HERE, "orders.json")
_otpath = os.path.join(HERE, "order_text.json")
ORDER_TEXT = json.load(open(_otpath, encoding="utf-8")) if os.path.exists(_otpath) else {}
_mlpath = os.path.join(HERE, "manual_links.json")   # {"MRV1-53":"42395789", ...} user-confirmed
MANUAL = json.load(open(_mlpath, encoding="utf-8")) if os.path.exists(_mlpath) else {}
MANUAL = {k: v for k, v in MANUAL.items() if not k.startswith("_")}
_crpath = os.path.join(HERE, "corrections.json")    # human-verified QA corrections
CORR = json.load(open(_crpath, encoding="utf-8")) if os.path.exists(_crpath) else {}
NBM = CORR.get("no_bom_match", {})
SUPPRESS = {k: v for k, v in CORR.get("component_suppress_orders", {}).items() if not k.startswith("_")}
DROP_FILES = {k: v for k, v in CORR.get("drop_order_files", {}).items() if not k.startswith("_")}
ORDER_INSTR = {k.lower(): v for k, v in CORR.get("order_instrument", {}).items() if not k.startswith("_")}

_NBM_NO = {s.lower() for s in NBM.get("order_no", [])}
def order_blocked_from_bom(o):
    """True if a correction says this order must not auto-link to any component."""
    if str(o.get("no", "")).lower() in _NBM_NO: return True
    fl = (o.get("folder", "") or "").lower()
    if any(s.lower() in fl for s in NBM.get("folder_substr", [])): return True
    labels = " ".join(p.get("label", "") for p in o.get("pdfs", [])).lower()
    if any(s.lower() in labels for s in NBM.get("file_substr", [])): return True
    return False

OUT_HTML = os.path.abspath(os.path.join(HERE, "..", "CC-FLUX_Certification_Browser.html"))
OO = "Offers_Orders"

# Delivery-note ("Lieferschein") trees that live OUTSIDE Offers_Orders. Each
# filename embeds the component ID (KOH-8, KOH-3 ...) AND the purchase-order
# number, so every PDF is treated as its own order, grouped by that number.
# Instrument comes from the second path segment (e.g. Instruments/07_koh/...).
DELIVERY_ROOTS = ["Instruments/07_koh/Lieferscheine"]

# ZLT / Zeppelin orders: payments & services to the integrator (certification,
# feasibility study, Zeppelin-placed shipments) rather than rack components.
# They get their OWN section and are kept OUT of BOM component matching, where
# their scanned-PDF text otherwise produces spurious part-number hits.
ZLT_FOLDER_MARKERS = ("00_general/certification", "00_general/machbarkeitsstudie",
                      "zeppelin shipments")
def is_zlt_order(folder_rel, manufacturer):
    f = (folder_rel or "").lower()
    if any(m in f for m in ZLT_FOLDER_MARKERS): return True
    m = (manufacturer or "").strip().lower()
    return m == "zlt" or m.startswith("zlt ") or m == "zeppelin"

def ap(rel): return os.path.join(BASE, rel.replace("/", os.sep))
def rel(absp): return os.path.relpath(absp, BASE).replace(os.sep, "/")
def squash(s): return re.sub(r"[^a-z0-9]", "", str(s).lower())

INSTR_FOLDER = {"01_miro":"MIRO","02_mr_vocus_1":"MRV1","02_mr_vocus_2":"MRV2",
                "02_1_gc-sampler":"MRV2",   # GC-Sampler lives inside the MRV2 (VOCUS 2) rack
                "07_koh":"koH","13_hatchbox":"hatchbox"}
ID_RE = re.compile(r"\b(MIRO|MRV1|MRV2|MRV|HBX|KOH)[-_ ]?(\d+)", re.I)
def comp_ids(*texts):
    out = set()
    for t in texts:
        for m in ID_RE.finditer(str(t)):
            pref = m.group(1).upper(); pref = "MRV1" if pref == "MRV" else pref
            out.add(f"{pref}-{int(m.group(2))}")
    return out

STOP = {"bestellkopie","lieferschein","angebot","bestellung","order","quote","offer",
        "agb","rechnung","invoice","datenblatt","datasheet","2024","2025","2026",
        "kabel","cable","rack","zeppelin","gmbh","pdf"}
TOK = re.compile(r"[A-Za-z0-9][A-Za-z0-9/\.\-]{3,}")
def pn_tokens(*texts):
    """part-number-ish tokens, chosen for precision:
       alphanumeric mix >=5 chars (e.g. g2311, sf270, sp2000224), OR
       pure-digit >=7 (e.g. 00313911, 1551697) to avoid coincidental short numbers."""
    out = set()
    for t in texts:
        for m in TOK.findall(str(t)):
            if ID_RE.match(m): continue
            sq = squash(m)
            has_d = any(c.isdigit() for c in sq); has_a = any(c.isalpha() for c in sq)
            if (has_d and has_a and len(sq) >= 5) or (has_d and not has_a and len(sq) >= 7):
                out.add(sq)
    return out
def seek_tokens(*texts):
    """Distinctive part-number tokens to seek verbatim inside order text.
       Splits on separators so 'X-Y' yields both 'X' and 'XY' (catches suffix
       mismatches like 5SV1316-7KK0 vs 5SV1316). Alphanumeric-mixed >=5, or
       pure-digit >=6 (e.g. datasheet numbers like 952200). Pure words excluded
       to avoid manufacturer cross-contamination (e.g. 'picarro')."""
    out = set()
    for t in texts:
        for chunk in re.split(r"[\s,;]+", str(t)):
            parts = set(re.findall(r"[A-Za-z0-9]+", chunk)) | {squash(chunk)}
            for s in (p.lower() for p in parts):
                if ID_RE.match(s): continue
                has_d = any(c.isdigit() for c in s); has_a = any(c.isalpha() for c in s)
                if (has_d and has_a and len(s) >= 5) or (has_d and not has_a and 6 <= len(s) <= 10):
                    out.add(s)
    return out

def nm_tokens(*texts):
    """distinctive alpha names (manufacturer/product), len>=5."""
    out = set()
    for t in texts:
        for m in re.findall(r"[A-Za-z]{5,}", str(t)):
            ml = m.lower()
            if ml not in STOP: out.add(ml)
    return out

def pdf_type(fn):
    l = fn.lower()
    if "lieferschein" in l: return "delivery note"
    if "bestellkopie" in l or "bestellung" in l: return "order copy"
    if "angebot" in l or "quote" in l or "offer" in l: return "offer"
    if "agb" in l: return "terms"
    if "rechnung" in l or "invoice" in l: return "invoice"
    return "content"
def lead_token(fn):
    m = re.match(r"^(PR\d+(?:_\d+)?|\d{6,}(?:_\d{6,})?|20\d{5,})", fn)
    return m.group(1) if m else None

def infer_instrument(*texts):
    t = " ".join(str(x) for x in texts).lower()
    if re.search(r"vocus[_ ]?2|mrv2|vocus 2", t): return "MRV2"
    if re.search(r"vocus[_ ]?1|mrv1|vocus 1", t): return "MRV1"
    if "hatchbox" in t or "bodenluke" in t: return "hatchbox"
    if re.search(r"\bkoh\b|k-oh|kOH", t): return "koH"
    if "miro" in t: return "MIRO"
    return "general"

# ---- Zeppelin_Orders.xlsx -> (index by order token, list of order rows) ----
def load_xlsx():
    p = ap(f"{OO}/Zeppelin_Orders.xlsx"); idx = {}; rows = []
    if not os.path.exists(p): return idx, rows
    wb = openpyxl.load_workbook(p, data_only=True, read_only=True)
    for sn in wb.sheetnames:
        if "ebanf" not in sn.lower() and "peripheral" not in sn.lower() and sn.lower() != "qm": continue
        for r in wb[sn].iter_rows(values_only=True):
            c = [("" if x is None else str(x)) for x in r]
            if not any(c): continue
            ono = c[0].strip()
            if not ono or ono.lower() == "order": continue
            delivered = ""
            for cell in c:
                m = re.search(r"20\d\d-\d\d-\d\d", cell)
                if m: delivered = m.group(0); break
            desc = re.sub(r"\s+", " ", " ".join(c[1:4]))[:220]
            use = c[11].strip() if len(c) > 11 else ""
            row = {"no": ono[:60], "manufacturer": c[1].strip() if len(c) > 1 else "",
                   "description": desc, "price": c[4].strip() if len(c) > 4 else "",
                   "delivered": delivered, "use": use,
                   "instrument": infer_instrument(use, desc, ono)}
            rows.append(row)
            for tok in re.findall(r"PR\d+|\d{6,}", ono):
                idx.setdefault(tok, row)
    wb.close(); return idx, rows

# ---- scan Offers_Orders PDFs -> order groups ----
def scan_orders(xlsx_idx, xlsx_rows):
    root = ap(OO); orders = []
    groups = {}  # key -> list[abspath]
    for dp, dn, fn in os.walk(root):
        for f in fn:
            if not f.lower().endswith(".pdf"): continue
            full = os.path.join(dp, f); parent = os.path.dirname(full)
            if "zeppelin shipments" in full.lower():
                # Zeppelin-placed orders: split by Zeppelin order number.
                # (?<!\d)...(?!\d) treats '_' as a boundary (\b would not).
                m20 = re.search(r"(?<!\d)(20\d{3})(?!\d)", f)
                digs = re.findall(r"\d{6,}", f)
                if m20:            znum = "ZLT-" + m20.group(1)          # 20983, 20963
                elif "zlt" in f.lower() and digs: znum = "ZLT-" + digs[0]
                elif digs:         znum = digs[0]
                else:              znum = "Zeppelin " + os.path.basename(parent)
                key = ("zep", znum)
            elif os.path.abspath(parent) == os.path.abspath(root):
                key = ("tok", lead_token(f) or f)
            else:
                # Split a purchase folder into one order PER order-number found at
                # the start of the filename (each PDF usually carries its own PO
                # number). Files with no detectable number stay grouped by folder.
                lt = lead_token(f)
                key = ("ord", lt) if lt else ("dir", parent)
            groups.setdefault(key, []).append(full)
    # delivery-note trees (order number lives in the filename)
    for droot in DELIVERY_ROOTS:
        dr = ap(droot)
        if not os.path.isdir(dr): continue
        for dp, dn, fn in os.walk(dr):
            for f in fn:
                if not f.lower().endswith(".pdf"): continue
                nums = re.findall(r"PR\d+|\d{6,}", f)
                key = ("ls", nums[0]) if nums else ("ls", os.path.splitext(f)[0])
                groups.setdefault(key, []).append(os.path.join(dp, f))
    for (kind, kv), paths in groups.items():
        paths = dedup_paths(sorted(paths))   # collapse the same file filed in >1 folder
        names = [os.path.basename(p) for p in paths]
        folder = os.path.dirname(paths[0])
        folder_name = os.path.basename(folder)
        # instrument from top folder under Offers_Orders
        rp = rel(paths[0]).split("/")
        top = rp[1].lower() if len(rp) > 1 else ""
        instrument = INSTR_FOLDER.get(top, "general")
        # order number: most frequent leading token
        toks = [lead_token(n) for n in names if lead_token(n)]
        if kind in ("zep", "ls", "ord"):
            ono = kv
        else:
            ono = max(set(toks), key=toks.count) if toks else (kv if kind == "tok" else folder_name)
        # xlsx enrich
        meta = {}
        for t in re.findall(r"PR\d+|\d{6,}", " ".join([ono] + names)):
            if t in xlsx_idx: meta = xlsx_idx[t]; break
        _drop = DROP_FILES.get(str(ono), [])                      # QA-corrections: stale files
        pdfs = [{"type": pdf_type(n), "label": n, "rel": rel(p), "ok": os.path.exists(p)}
                for n, p in zip(names, paths)
                if not any(s.lower() in rel(p).lower() for s in _drop)]
        # extracted PDF text (digital/OCR) for these order files
        otext = " ".join(ORDER_TEXT.get(rel(p), {}).get("text", "") for p in paths)
        cids = comp_ids(folder_name, *names, otext)
        # tokens from the CURATED folder/filenames + the PDF text (part numbers).
        # NOT the broad xlsx description (lists destinations/other parts -> false links)
        clean_names = [re.sub(r"_(bestellkopie|lieferschein|angebot|bestellung|quote)", "", n, flags=re.I) for n in names]
        pn = pn_tokens(folder_name, meta.get("manufacturer", ""), otext, *clean_names)
        nm = nm_tokens(folder_name, *clean_names)
        inst = instrument if instrument != "general" else infer_instrument(folder_name, meta.get("use",""), meta.get("description",""))
        # delivery notes are rarely in the orders xlsx -> build a readable, searchable
        # label from the filename (keeps the embedded order numbers for search).
        desc = meta.get("description", ""); manu = meta.get("manufacturer", "")
        if kind == "ls" and not desc:
            desc = re.sub(r"\s+", " ", re.sub(r"[_]+", " ",
                          re.sub(r"\.pdf$", "", names[0], flags=re.I)).replace("Lieferschein", "")).strip()
        hay = squash(" ".join([folder_name, manu, desc, otext] + names))
        srch = re.sub(r"\s+", " ", (folder_name + " " + desc + " " + otext + " " + " ".join(names)))[:700]
        orders.append({"no": str(ono), "instrument": inst, "folder": rel(folder),
                       "folder_name": folder_name, "manufacturer": manu,
                       "description": desc, "price": meta.get("price", ""),
                       "delivered": meta.get("delivered", ""), "use": meta.get("use", ""),
                       "zlt": is_zlt_order(rel(folder), manu),
                       "pdfs": pdfs, "comp_ids": sorted(cids), "text": srch,
                       "_pn": pn, "_nm": nm, "_hay": hay})
    # order-number tokens already covered by a filed PDF group
    covered = set()
    for o in orders:
        for t in re.findall(r"PR\d+|\d{6,}", o["no"]): covered.add(t)
    # add xlsx-only orders (rows with no filed PDF folder) so components still match
    for row in xlsx_rows:
        toks = set(re.findall(r"PR\d+|\d{6,}", row["no"]))
        if toks & covered: continue
        orders.append({"no": row["no"], "instrument": row["instrument"], "folder": "",
                       "folder_name": "", "manufacturer": row["manufacturer"],
                       "description": row["description"], "price": row["price"],
                       "delivered": row["delivered"], "use": row["use"],
                       "zlt": is_zlt_order("", row["manufacturer"]), "pdfs": [],
                       "comp_ids": sorted(comp_ids(row["description"], row["use"])),
                       "text": re.sub(r"\s+", " ", row["description"])[:700],
                       "_pn": pn_tokens(row["description"], row["manufacturer"]),
                       "_nm": nm_tokens(row["description"], row["manufacturer"]),
                       "_hay": squash(row["description"] + " " + row["manufacturer"])})
    return orders

# ---- link ----
def files_for(o, cid_set):
    """One order often covers parts for several components (a Setra shipment for
    KOH-3 and KOH-8, a Newport order for KOH-4 and KOH-8). Show a component only
    the files that name IT; files carrying no component ID (a shared Bestellkopie
    / Lieferschein) are always kept."""
    tagged = [(p, comp_ids(p["label"])) for p in o["pdfs"]]
    if not any(ids for _, ids in tagged): return o["pdfs"]
    out = [p for p, ids in tagged if not ids or (ids & cid_set)]
    return out or o["pdfs"]

def link(components_by_rack, orders):
    # component token sets
    for rk, comps in components_by_rack.items():
        for c in comps:
            ds = [f["label"] for f in c.get("ds_files", [])]
            c["_id"] = comp_ids(c["id"]) or {c["id"]}
            c["_pn"] = pn_tokens(c["type"], c.get("manufacturer", ""), c["ref"], *ds)
            c["_nm"] = nm_tokens(c["type"], *ds)   # product words from type + datasheet names
            # product/manufacturer words incl. the maker name (thorlabs, setra, ...);
            # used only to rank the SPECIFIC delivery note above sibling group-id hits
            c["_nmfull"] = nm_tokens(c["type"], c.get("manufacturer", ""), *ds)
            # distinctive PNs to seek verbatim inside order text/filenames (incl.
            # split part-number prefixes + datasheet numbers)
            c["_sub"] = seek_tokens(c["type"], c.get("manufacturer", ""), c["ref"], *ds)
            # "KOH-8 · RH-Sensor" is a NAMED sub-part of an assembly: a bare
            # group-ID hit (any KOH-8 note) is not evidence for it.
            c["_subpart"] = "·" in c["id"]
            c["orders"] = []
    for o in orders:
        o["linked"] = []
        if o.get("zlt"): continue          # ZLT/Zeppelin service orders: never link to BOM
        if order_blocked_from_bom(o): continue   # QA-corrections: carts / GC / over-matchers
        for rk, comps in components_by_rack.items():
            # only match orders to same instrument or general
            if o["instrument"] not in (rk, "general"): continue
            for c in comps:
                score = 0; why = ""
                if o["comp_ids"] and (set(o["comp_ids"]) & c["_id"]):
                    # does the order ALSO name this component's product/part?
                    specific = bool((o["_pn"] & c["_pn"]) or (o["_nm"] & c["_nmfull"])
                                    or (c["_sub"] and any(t in o["_hay"] for t in c["_sub"])))
                    # named sub-part: the group ID alone is not enough evidence
                    if c["_subpart"] and not specific: continue
                    score = 4 if specific else 3; why = "id"
                elif o["_pn"] & c["_pn"]:
                    score = 2; why = "part-no"
                elif c["_sub"] and any(t in o["_hay"] for t in c["_sub"]):
                    score = 2; why = "part-no"   # exact PN found verbatim in order text/files
                elif o["_nm"] & c["_nm"]:
                    # product-word overlap, but only from curated order folder/filenames
                    score = 1; why = "product"
                if score:
                    entry = {"no": o["no"], "why": why, "delivered": o["delivered"],
                             "manufacturer": o["manufacturer"], "description": o["description"],
                             "pdfs": files_for(o, c["_id"]), "folder": o["folder"]}
                    # keep best few per component
                    c["orders"].append((score, entry))
                    o["linked"].append(f"{rk}:{c['id']}")
    # finalize: sort/dedupe per component, inject user-confirmed manual links first
    order_by_no = {o["no"]: o for o in orders}
    for rk, comps in components_by_rack.items():
        for c in comps:
            seen = {}
            man = MANUAL.get(c["id"])
            if man and man in order_by_no:
                o = order_by_no[man]
                seen[man] = {"no": o["no"], "why": "manual", "delivered": o["delivered"],
                             "manufacturer": o["manufacturer"], "description": o["description"],
                             "pdfs": files_for(o, c["_id"]), "folder": o["folder"]}
            for score, e in sorted(c["orders"], key=lambda x: -x[0]):
                if e["no"] not in seen: seen[e["no"]] = e
            drop = set(SUPPRESS.get(c["id"], []))               # QA-corrections: wrong orders
            c["orders"] = [e for e in seen.values() if e["no"] not in drop][:4]
            for k in ("_id", "_pn", "_nm", "_nmfull", "_sub"): c.pop(k, None)

# ---- cross-order de-duplication ----
def dedup_across_orders(orders):
    """A document filed in several places (e.g. a COTEK offer under both the MIRO
    and MRV2 folders, or the same file under a different name) should appear in ONE
    order only. Real PO-numbered orders claim their documents first; numberless
    folder-name groups yield. Orders left with nothing (pure duplicates) are dropped."""
    def pri(o): return 0 if re.match(r"^(PR\d|\d{5,}|ZLT-)", str(o["no"])) else 1
    claimed_h, claimed_ns = set(), set()
    for o in sorted(orders, key=pri):
        o["_had"] = len(o["pdfs"]); keep = []
        for p in o["pdfs"]:
            absp = ap(p["rel"]); hh = file_hash(absp); tag = tag_key(absp)
            try: sz = os.path.getsize(absp)
            except OSError: sz = -1
            hk = (hh, tag); ns = (os.path.basename(p["rel"]).lower(), sz, tag)
            if (hh and hk in claimed_h) or ns in claimed_ns: continue
            if hh: claimed_h.add(hk)
            claimed_ns.add(ns); keep.append(p)
        o["pdfs"] = keep
    kept = [o for o in orders if not (o.get("_had") and not o["pdfs"])]
    for o in kept: o.pop("_had", None)
    return kept

# ---- run ----
data = json.load(open(DATA_JSON, encoding="utf-8"))
racks = data["racks"] if isinstance(data, dict) else data
racks = [r for r in racks if not r.get("is_index")]   # idempotent: drop prior 'All orders' index
comps_by = {d["rack"]: d.get("components", []) for d in racks}
xlsx_idx, xlsx_rows = load_xlsx()
orders = dedup_across_orders(scan_orders(xlsx_idx, xlsx_rows))
# drop artifact orders with no documents AND no real PO number (e.g. "MIRO_RACK");
# xlsx-only rows keep a real order number, so they survive.
orders = [o for o in orders if o["pdfs"] or re.match(r"^(PR\d|\d{5,}|ZLT-)", str(o["no"]))]
for o in orders:                                    # QA-corrections: fix rack assignment
    if str(o["no"]).lower() in ORDER_INSTR: o["instrument"] = ORDER_INSTR[str(o["no"]).lower()]
link(comps_by, orders)

# per-instrument orders list + meters
OKEYS = ("no","instrument","folder_name","manufacturer","description",
         "delivered","price","pdfs","comp_ids","linked","text")
for d in racks:
    d_orders = [o for o in orders if not o.get("zlt") and
                (o["instrument"] == d["rack"]
                 or any(l.startswith(d["rack"] + ":") for l in o.get("linked", [])))]
    d["orders"] = [{k: o.get(k) for k in OKEYS} for o in d_orders]
    n = len(d.get("components", []))
    matched = sum(1 for c in d.get("components", []) if c.get("orders"))
    d["meters"]["ordered"] = matched
    d["meters"]["n_orders"] = len(d_orders)

# dedicated ZLT / Zeppelin orders section (services & payments to the integrator)
zlt_orders = [o for o in orders if o.get("zlt")]
racks.append({"rack": "ZLT / Zeppelin", "title": "ZLT / Zeppelin orders", "drawing": "",
              "status": f"{len(zlt_orders)} orders", "is_index": True, "newer": None,
              "docs": [], "drawings": [], "lists": [], "components": [], "deviations": [],
              "orders_dir": None, "meters": {}, "partlist_ver": "",
              "all_orders": [{k: o.get(k) for k in OKEYS} for o in zlt_orders]})

# searchable "All orders" index (every order, full text) as a pseudo-rack
_zx = ap("Offers_Orders/Zeppelin_Orders.xlsx")
master_file = {"label": os.path.basename(_zx), "rel": rel(_zx),
               "ext": "xlsx", "ok": os.path.exists(_zx)}
racks.append({"rack": "All orders", "title": "All orders (searchable)", "drawing": "",
              "status": f"{len(orders)} orders", "is_index": True, "newer": None,
              "docs": [], "drawings": [], "lists": [], "components": [], "deviations": [],
              "orders_dir": None, "meters": {}, "partlist_ver": "", "master_file": master_file,
              "all_orders": [{k: o.get(k) for k in OKEYS} for o in orders]})

# clean private fields from global orders.json
clean = [{k: v for k, v in o.items() if not k.startswith("_")} for o in orders]
json.dump(clean, open(OUT_ORDERS, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
json.dump(racks, open(DATA_JSON, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

TEMPLATE = open(os.path.join(HERE, "browser_template.html"), encoding="utf-8").read()
html_data = {"base": BASE, "racks": racks}
open(OUT_HTML, "w", encoding="utf-8").write(TEMPLATE.replace("__DATA__", json.dumps(html_data, ensure_ascii=False)))

tot = sum(len(d.get("components", [])) for d in racks)
mat = sum(sum(1 for c in d.get("components", []) if c.get("orders")) for d in racks)
print(f"Orders scanned: {len(orders)} | order PDFs: {sum(len(o['pdfs']) for o in orders)}")
print("Coverage (components with >=1 order):")
for d in racks:
    if d.get("is_index"): continue
    n = len(d.get("components", [])); m = sum(1 for c in d.get("components", []) if c.get("orders"))
    print(f"  {d['rack']:9} {m:3}/{n:3}  | orders in folder: {d['meters'].get('n_orders', 0)}")
print(f"TOTAL matched {mat}/{tot}")
print("orders.json ->", OUT_ORDERS)
