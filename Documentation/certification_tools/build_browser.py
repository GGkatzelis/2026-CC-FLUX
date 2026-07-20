"""
CC-FLUX Certification Browser - data + HTML generator (CLOUD / portable).

Reads the shared OneDrive folder (path from config.json -> onedrive_base),
scans each instrument's release documentation, joins purchase orders, verifies
that every linked file exists, and writes:
    ../CC-FLUX_Certification_Browser.html   (self-contained, relative links)
    ./browser_data.json                     (raw model)
    ./link_report.txt                       (broken-link audit)

Paths are stored RELATIVE to onedrive_base so the same app runs on any
computer: each user only edits onedrive_base in config.json.

Run with the project venv:
    <repo>/.venv/Scripts/python.exe build_browser.py
"""
import openpyxl, os, re, json, sys, warnings
warnings.simplefilter("ignore")
sys.stdout.reconfigure(encoding="utf-8")

HERE = os.path.dirname(os.path.abspath(__file__))
CFG = json.load(open(os.path.join(HERE, "config.json"), encoding="utf-8"))
BASE = CFG["onedrive_base"]
_crp = os.path.join(HERE, "corrections.json")
CORR = json.load(open(_crp, encoding="utf-8")) if os.path.exists(_crp) else {}
DS_OVERRIDE = {k: v for k, v in CORR.get("datasheet_override", {}).items() if not k.startswith("_")}
OUT_HTML = os.path.abspath(os.path.join(HERE, "..", "CC-FLUX_Certification_Browser.html"))
OUT_JSON = os.path.join(HERE, "browser_data.json")
OUT_LINKS = os.path.join(HERE, "link_report.txt")

def ap(rel):  return os.path.join(BASE, rel.replace("/", os.sep))
def rel(absp): return os.path.relpath(absp, BASE).replace(os.sep, "/")
def norm(s):  return re.sub(r"\s+", " ", str(s).strip().lower().strip('"\'')).strip()
def col_by(H, *keys):
    for j, h in enumerate(H):
        if any(norm(h).startswith(norm(k)) for k in keys): return j
    return None
FILE_RE = re.compile(r"\.(pdf|jpg|jpeg|png|docx?|xlsx?|txt|step|stp)$", re.I)
def is_file(s):
    s = s.strip().strip('"\'')
    return bool(FILE_RE.search(s)) and "vorhanden" not in s.lower()

BROKEN = []
def fentry(absp, why=""):
    ok = os.path.exists(absp)
    if not ok: BROKEN.append((why, absp))
    return {"label": os.path.basename(absp), "rel": rel(absp),
            "ext": os.path.splitext(absp)[1].lower().lstrip("."), "ok": ok}

# ---------------------------------------------------------------- instrument config
# Authoritative = released set ("Freigegeben"/"...durch ZLT"); newer versions flagged.
I = "Instruments"
INSTR = [
 {"key":"MIRO","title":"MIRO","prefix":"MIRO","drawing":"07 931 3620","status":"Released (Rev B docs)",
  "released_dirs":[f"{I}/01_MIRO/Freigabeunterlagen/Aenderungsfreigabe durch ZLT",
                   f"{I}/01_MIRO/Freigabeunterlagen/Freigegeben durch ZLT"],
  "partlist":f"{I}/01_MIRO/documents/Abweichungen/2025_Bauteilliste_MIRO-Rack_v1_5-for_Rev_B_error_report.xlsx",
  "cablelist":f"{I}/01_MIRO/documents/Abweichungen/2025_Kabel_Steckerliste_MIRO-Rack_v1_44 - for_Rev_B_Error_report.xlsx",
  "fluid_table_note":"Fluid scheme + fluid table are inside 'MIRO-002 Beschreibung des Fluid Systems_B_ZLT.pdf' (see Certification documents).",
  "extra_drawings":[f"{I}/01_MIRO/documents/Abweichungen/2026_07_03_01_MIRO-Rack_V2.2_error_reports_final.pdf"],
  "datasheets":[f"{I}/01_MIRO"],
  "deviations_unreleased":f"{I}/01_MIRO/documents/Abweichungen",
  "orders":f"Offers_Orders/01_MIRO",
  "newer":"Latest Rev B: part list v1.5 + cable list v1.44 (from documents/Abweichungen); the stamped Rev A release was v1.42."},
 {"key":"MRV1","title":"MRV1 / MR_VOCUS_1","prefix":"MRV1","drawing":"07 931 3900","status":"Released",
  "released_dirs":[f"{I}/05_MR_Vocus_1/documents/Freigabeunterlagen/Freigegeben durch ZLT"],
  "partlist":f"{I}/05_MR_Vocus_1/documents/Abweichungen/error report 06.07.2026/2026_Bauteilliste_MR_VOCUS_1_Rack_v3_error_report.xlsx",
  "cablelist":f"{I}/05_MR_Vocus_1/documents/Abweichungen/error report 06.07.2026/2026_Kabel_Steckerliste_MR_VOCUS_1_Rack_v3_error_report.xlsx",
  "fluid_table":f"{I}/05_MR_Vocus_1/documents/Abweichungen/error report 06.07.2026/2025_Fluid_MR_VOCUS_1_Rack_v1.1_error_report.xlsx",
  "extra_drawings":[f"{I}/05_MR_Vocus_1/documents/Vorbereitung Freigabeunterlagen/MRV1-002 FLUID/flow scheme/02_VOCUS_flow_scheme 20260702.pdf"],
  "datasheets":[f"{I}/05_MR_Vocus_1"],
  "deviations_released":f"{I}/05_MR_Vocus_1/documents/Freigabeunterlagen/Freigegeben durch ZLT/Abweichungen",
  "deviations_unreleased":f"{I}/05_MR_Vocus_1/documents/Abweichungen",
  "orders":f"Offers_Orders/02_MR_VOCUS_1",
  "newer":"Latest components: part list v3 + cable list v3 (from documents/Abweichungen/error report 06.07.2026)."},
 {"key":"MRV2","title":"MRV2 / MR_VOCUS_2","prefix":"MRV2","drawing":"07 931 4000","status":"Released",
  "released_dirs":[f"{I}/02_MR_Vocus_2/Freigabeunterlagen/Freigegeben durch ZLT"],
  "partlist":f"{I}/02_MR_Vocus_2/documents/Abweichungen/FB_excel_sheets/2026_Bauteilliste_MR_VOCUS_2_Rack_v2_7_error_report.xlsx",
  "cablelist":f"{I}/02_MR_Vocus_2/documents/Abweichungen/FB_excel_sheets/2026_Kabel_Steckerliste_MR_VOCUS_2_Rack_v2_7_error_report.xlsx",
  "fluid_table":f"{I}/02_MR_Vocus_2/documents/Abweichungen/FB_excel_sheets/2025_Fluid_MR_VOCUS_2_Rack_v1.1_error_report.xlsx",
  "extra_drawings":[f"{I}/02_MR_Vocus_2/documents/flow scheme/MRV2_flow_scheme_20260417.pdf"],
  "subsections":[{"name":"GC-Sampler (inside MRV2 rack)",
                  "note":"System scheme for the GC-Sampler mounted in the MRV2 rack.",
                  "files":[f"{I}/00_overview/system_overview/02_MR_VOCUS_2/2025_03_20_GC-Sampler_V2_4.pdf"]}],
  "datasheets":[f"{I}/02_MR_Vocus_2"],
  "deviations_unreleased":f"{I}/02_MR_Vocus_2/documents/Abweichungen",
  "orders":f"Offers_Orders/02_MR_VOCUS_2",
  "newer":"Latest components: part list + cable list v2.7 (from documents/Abweichungen/FB_excel_sheets)."},
 {"key":"koH","title":"koH","prefix":"KOH","drawing":"07 931 3800","status":"Released",
  "released_dirs":[f"{I}/07_koh/Freigabeunterlagen/Freigegeben durch ZLT",
                   f"{I}/07_koh/Freigabeunterlagen/Aenderungsfreigabe durch ZLT"],
  "partlist":f"{I}/07_koh/Freigabeunterlagen/Freigegeben durch ZLT/KOH-003_Technisch_A_gestempelt.pdf",
  "cablelist":f"{I}/07_koh/Freigabeunterlagen/Freigegeben durch ZLT/KOH-004_Elektrik_A_gestempelt.pdf",
  "fluid_table_note":"Fluid scheme + fluid table are inside 'KOH-002_Fluid_A_gestempelt.pdf' (see Certification documents).",
  "koh_pdf_bom":True,
  "subsections":[{"name":"koh-Pump (released by ZLT)",
                  "note":"Released pump documents: drawings, STEP models and datasheets (Scrollvac vacuum pump, "
                         "Drahtseilfeder, Metallspannband). Order 42378197 (C19 / IEC-LOCK connector) is the pump connector.",
                  "dir":f"{I}/07_koh/Freigabeunterlagen/Freigegeben durch ZLT/kOH Pumpe"}],
  "datasheets":[f"{I}/07_koh"],
  "deviations_unreleased":f"{I}/07_koh/documents/Abweichungen",
  "orders":f"Offers_Orders/07_koH",
  "newer":"BOM tabulated from the stamped KOH-003 Technisch PDF (koH has no Bauteilliste xlsx); datasheets resolved by model name. Cable list is inside KOH-004 Elektrik."},
 {"key":"hatchbox","title":"hatchbox / HBX","prefix":"HBX","drawing":"07 931 411x","status":"Released",
  "released_dirs":[f"{I}/13_hatchbox/Freigabeunterlagen/Freigegeben durch ZLT",
                   f"{I}/13_hatchbox/Freigabeunterlagen/Freigegeben durch ZLT/2026_04_21"],
  "na_docs":["002"],  # hatchbox has no fluid system - not applicable
  "partlist":f"{I}/13_hatchbox/13_0_general_system_c/documents/Kabel_Bauteilliste/2025_Bauteilliste_hatchbox_v1_8.xlsx",
  # v1_8 of the cable list only exists as the error-report copy under Abweichungen
  # (Kabel_Bauteilliste stops at v1_7).
  "cablelist":f"{I}/13_hatchbox/13_0_general_system_c/documents/Abweichungen/2025_Kabel_Steckerliste_hatchbox_v1_8_error_report.xlsx",
  "fluid_table_note":"Not applicable - hatchbox has no fluid system.",
  "extra_drawings":[f"{I}/13_hatchbox/13_0_general_system_c/documents/Abweichungen/2026_07_09_13_hatchbox_scheme_v3_8_error_reportl.pdf"],
  "datasheets":[f"{I}/13_hatchbox"],
  "deviations_unreleased":f"{I}/13_hatchbox/13_0_general_system_c/documents/Abweichungen",
  "orders":f"Offers_Orders/13_hatchbox",
  "newer":"Cable list v1.8 is the error-report copy under documents/Abweichungen (Kabel_Bauteilliste holds only up to v1.7)."},
]

# Cabin-level documents that belong to no single rack. Curated file-by-file: the
# Cabin tree also holds ~150 photos/CAD sources that must not land in the browser.
GENERAL = {
 "key":"Cabin","title":"General / Cabin","prefix":"GEN","drawing":"00_overview","status":"General documents",
 "is_general":True,
 "subsections":[
   {"name":"Cabin layout (released by ZLT)",
    "files":[f"{I}/00_overview/Cabin/Freigegeben durch ZLT/000-Kabinenlayout-1.pdf"]},
   {"name":"Signal Caution",
    "files":[f"{I}/00_overview/Signal Caution/2026_06_29_Signal_Caution_final.pdf"]},
   {"name":"Pilot checklist",
    "files":[f"{I}/00_overview/Cabin/documents/Pilot_checklist_start.xlsx"]},
   {"name":"Power measurement (Strommessung)",
    "dir":f"{I}/general/documents/Strommessungen"},
   {"name":"Risk analysis (Risikobeurteilung)",
    "files":[f"{I}/general/documents/risk analysis/Risikobeurteilung_Racks_0.8.docx"]},
   {"name":"Noseboom inlets (datasheets)",
    "dir":f"{I}/09_Nose_boom_inlets/datasheets"},
 ]}

DOC_PARTS = [("001 Kurzbeschreibung","001",["kurzbeschreib","brief"]),
             ("002 Fluid","002",["fluid"]),
             ("003 Technisch","003",["technisch"]),
             ("004 Elektrik","004",["elektri"])]  # 'elektri' matches Elektrik + elektrischen
CODE = lambda code: rf"(?<!\d){code}(?!\d)"       # NNN not embedded in a longer number

def collect_docs(released_dirs, na_codes=()):
    parts = {name: [] for name,_,_ in DOC_PARTS}
    for rd in released_dirs:
        d = ap(rd)
        if not os.path.isdir(d): continue
        for f in os.listdir(d):
            fl = f.lower()
            if not fl.endswith((".pdf",".docx")): continue
            for name,code,keys in DOC_PARTS:
                if re.search(CODE(code), fl) and any(k in fl for k in keys):
                    parts[name].append(os.path.join(d,f)); break
    out = []
    for name,code,keys in DOC_PARTS:
        if code in na_codes:
            out.append({"name":name,"status":"na","files":[]}); continue
        files = sorted(set(parts[name]))
        if not files:
            out.append({"name":name,"status":"missing","files":[]}); continue
        signed = any("signed" in f.lower() or "gestempel" in f.lower() or "_zlt" in f.lower() for f in files)
        out.append({"name":name,"status":"signed" if signed else "present",
                    "files":[fentry(f, name) for f in files]})
    return out

def collect_drawings(released_dirs):
    res = []
    for rd in released_dirs:
        d = ap(rd)
        if not os.path.isdir(d): continue
        for f in sorted(os.listdir(d)):
            fl = f.lower()
            is_doc = any(re.search(CODE(c),fl) and k in fl for _,c,ks in DOC_PARTS for k in ks)
            if fl.endswith((".pdf",".step",".stp")) and not is_doc:
                res.append(fentry(os.path.join(d,f),"drawing"))
    return res

DEV_EXCLUDE = re.compile(r"bauteilliste|steckerliste|_fluid|scheme|system_", re.I)
def collect_deviation_files(reldir, exclude=(), cap=120):
    """Deviation docs (PDF/DOCX) under a folder, minus the part/cable lists,
    schemes and any files already shown elsewhere (exclude)."""
    d = ap(reldir); out = []; exl = set(exclude)
    if not os.path.isdir(d): return out
    for dp, dn, fn in os.walk(d):
        for f in fn:
            if f.startswith("~$") or f.lower() == "desktop.ini": continue
            if not f.lower().endswith((".pdf", ".docx")): continue
            if DEV_EXCLUDE.search(f) or f in exl: continue
            out.append(os.path.join(dp, f))
            if len(out) >= cap: break
    return [fentry(x, "deviation") for x in sorted(out)]

def collect_dir_files(reldir, exts=(".pdf",".xlsx",".docx",".7z",".zip",".step"), why="file", cap=400):
    d = ap(reldir); out = []
    if not os.path.isdir(d): return out
    for dp,dn,fn in os.walk(d):
        for f in fn:
            if f.startswith("~$") or f.lower()=="desktop.ini": continue
            if f.lower().endswith(exts):
                out.append(os.path.join(dp,f))
                if len(out) >= cap: return [fentry(x,why) for x in sorted(out)]
    return [fentry(x,why) for x in sorted(out)]

def collect_subsections(cfg):
    """Named groups of files shown as their own section (koh-Pump, GC-Sampler,
    Cabin docs). Either a whole 'dir' or an explicit curated 'files' list."""
    out = []
    for s in cfg.get("subsections", []):
        files = []
        if s.get("dir"):
            files += collect_dir_files(s["dir"], exts=(".pdf",".step",".stp",".xlsx",".docx"),
                                       why=s["name"])
        files += [fentry(ap(f), s["name"]) for f in s.get("files", [])]
        out.append({"name": s["name"], "note": s.get("note",""), "files": files})
    return out

DS_EXTS = (".pdf",".jpg",".jpeg",".png",".txt",".docx",".xlsx")
def build_ds_pool(datasheet_dirs):
    pool = {}
    for rd in datasheet_dirs:
        d = ap(rd)
        if not os.path.isdir(d): continue
        for dp,dn,fn in os.walk(d):
            for f in fn:
                if f.startswith("~$") or not f.lower().endswith(DS_EXTS): continue
                pool.setdefault(norm(f), os.path.join(dp,f))
    return pool

def resolve_ds(ref, pool):
    k = norm(os.path.basename(ref.replace("\\","/")))
    if k in pool: return pool[k]
    c = [pool[x] for x in pool if k and (k in x or x in k)]
    return c[0] if c else None

def parse_components(cfg, pool, orders_idx):
    src = ap(cfg["partlist"])
    if not os.path.exists(src):
        BROKEN.append(("partlist", src)); return [], ""
    wb = openpyxl.load_workbook(src, data_only=True, read_only=True)
    ws = wb[wb.sheetnames[0]]; rows = list(ws.iter_rows(values_only=True))
    hdr = next(i for i,r in enumerate(rows) if any(str(c).strip()=="Anzahl" for c in r if c))
    H = [("" if c is None else str(c)) for c in rows[hdr]]
    ci_typ=col_by(H,"Baukomponente"); ci_bez=col_by(H,"Bezeichnung")
    ci_her=col_by(H,"Hersteller"); ci_anz=col_by(H,"Anzahl"); ci_ref=col_by(H,"Dateireferenz")
    ver=""
    for r in rows[:hdr]:
        for a,b in zip(r,r[1:]):
            if str(a).strip().lower()=="version": ver=str(b).strip()
    NOISE=re.compile(r"^\d{4}-\d{2}-\d{2}|^v ?\d|^summe|nderungsverlauf",re.I)
    SUNDRY=("summe","kabel","schrauben","halbzeuge","gleitschienen","einlegeboden")
    comps=[]
    for r in rows[hdr+1:]:
        g=lambda i:(str(r[i]).strip() if i is not None and i<len(r) and r[i] is not None else "")
        typ=g(ci_typ); bez=g(ci_bez)
        if not typ and not bez: continue
        if NOISE.search(bez) or typ.lower() in SUNDRY: continue
        ref=g(ci_ref); ds_files=[]; status="none"
        if ref:
            parts=[x.strip().strip('"\'').strip() for x in re.split(r"[\n;,]| und ",ref)]
            real=[x for x in parts if is_file(x)]; notes=[x for x in parts if x and not is_file(x)]
            if real:
                status="ok"; miss=False
                for x in real:
                    rp=resolve_ds(x,pool)
                    if rp: ds_files.append(fentry(rp,"datasheet"))
                    else: miss=True
                if miss and not ds_files: status="missing"
                elif miss: status="partial"
            elif notes: status="note"
        order=match_order(typ, g(ci_her), orders_idx)
        comps.append({"id":bez.replace("\n"," ") or "-","manufacturer":g(ci_her),
                      "type":typ.replace("\n"," "),"qty":g(ci_anz),
                      "ds_status":status,"ds_files":ds_files,"ref":ref.replace("\n"," "),
                      "order":order})
    wb.close()
    return comps, ver

# ---------------------------------------------------------------- orders
def squash(s): return re.sub(r"[^a-z0-9]","",str(s).lower())
TOKEN_RE=re.compile(r"[A-Za-z0-9][A-Za-z0-9/\.\-]{4,}")
def ptokens(*fields):
    out=set()
    for f in fields:
        for t in TOKEN_RE.findall(str(f)):
            sq=squash(t)
            if len(sq)>=5 and any(c.isdigit() for c in sq) and not re.match(r"^(miro|mrv1|mrv2|hbx|koh)",t,re.I):
                out.add(sq)
    return out

def load_orders_index():
    p = ap("Offers_Orders/Zeppelin_Orders.xlsx")
    if not os.path.exists(p):
        BROKEN.append(("orders master", p)); return []
    wb=openpyxl.load_workbook(p,data_only=True,read_only=True); idx=[]
    for sn in wb.sheetnames:
        if "ebanf" not in sn.lower() and "peripheral" not in sn.lower(): continue
        for r in wb[sn].iter_rows(values_only=True):
            cells=[("" if c is None else str(c)) for c in r]
            if not any(cells): continue
            order_no=cells[0].strip() if cells else ""
            desc=" ".join(cells[1:4])
            delivered=""
            for c in cells:
                m=re.search(r"20\d\d-\d\d-\d\d",c)
                if m: delivered=m.group(0)
            toks=ptokens(desc, order_no)
            if order_no and (toks or desc.strip()):
                idx.append({"no":order_no[:40],"desc":re.sub(r'\s+',' ',desc)[:120],
                            "delivered":delivered,"toks":toks})
    wb.close(); return idx

def match_order(typ, her, idx):
    toks=ptokens(typ, her)
    if not toks: return None
    for o in idx:
        if toks & o["toks"]:
            return {"no":o["no"],"delivered":o["delivered"],"desc":o["desc"]}
    return None

# ---------------------------------------------------------------- build
def resolve_model(model, pool):
    """koH BOM has no Dateireferenz - resolve a datasheet by the model name."""
    for t in re.findall(r"[A-Za-z0-9][A-Za-z0-9\-/.]{3,}", str(model)):
        nt = norm(t)
        if len(nt) < 4: continue
        for k, path in pool.items():
            if nt in k: return path
    return None

def parse_components_koh(pool):
    bomf = os.path.join(HERE, "koh_bom.json")
    if not os.path.exists(bomf): return []
    data = json.load(open(bomf, encoding="utf-8"))
    comps = []
    for c in data.get("components", []):
        model = c.get("manufacturer", "")
        rp = resolve_model(model, pool)
        comps.append({"id": c["id"], "manufacturer": model, "type": c["type"], "qty": "1",
                      "ds_status": "ok" if rp else "none",
                      "ds_files": [fentry(rp, "datasheet")] if rp else [], "ref": model})
    return comps

orders_idx = load_orders_index()
dossiers=[]
for cfg in INSTR:
    d={"rack":cfg["key"],"title":cfg["title"],"drawing":cfg["drawing"],"status":cfg["status"],
       "newer":cfg.get("newer"),"partlist_ver":"","docs":[],"drawings":[],"lists":[],
       "components":[],"deviations":{},"orders_dir":None,"meters":{},"notes":[]}
    d["docs"]=collect_docs(cfg["released_dirs"], cfg.get("na_docs", []))
    d["drawings"]=collect_drawings(cfg["released_dirs"])
    for xp in cfg.get("extra_drawings", []):     # explicit extra drawings/schemes
        d["drawings"].append(fentry(ap(xp), "drawing"))
    d["subsections"]=collect_subsections(cfg)
    lists=[]
    for nm,key in (("Bauteilliste (part list)","partlist"),
                   ("Kabel / Steckerliste","cablelist"),
                   ("Fluid table","fluid_table")):
        if cfg.get(key):
            lists.append({"name":nm,"files":[fentry(ap(cfg[key]),nm)],"note":""})
        elif cfg.get(key+"_note"):
            lists.append({"name":nm,"files":[],"note":cfg[key+"_note"]})
    d["lists"]=lists
    pool=build_ds_pool(cfg["datasheets"])
    d["ds_pool_size"]=len(pool)
    if cfg.get("koh_pdf_bom"):
        d["components"]=parse_components_koh(pool); d["partlist_ver"]="KOH-003 (PDF)"
    elif cfg.get("partlist"):
        comps,ver=parse_components(cfg,pool,orders_idx); d["components"]=comps; d["partlist_ver"]=ver
    for c in d["components"]:                 # QA-corrections: force the correct datasheet
        if c["id"] in DS_OVERRIDE:
            c["ds_files"]=[fentry(ap(DS_OVERRIDE[c["id"]]), "datasheet")]
            c["ds_status"]="ok" if c["ds_files"][0]["ok"] else "missing"
    excl = {os.path.basename(ap(cfg[k])) for k in ("partlist","cablelist") if cfg.get(k)}
    excl |= {os.path.basename(ap(x)) for x in cfg.get("extra_drawings", [])}
    for label, key in (("Released","deviations_released"), ("Not released","deviations_unreleased")):
        if cfg.get(key):
            fs = collect_deviation_files(cfg[key], exclude=excl)
            if fs: d["deviations"][label] = fs
    if cfg.get("orders") and os.path.isdir(ap(cfg["orders"])):
        d["orders_dir"]=fentry(ap(cfg["orders"]),"orders")
    # meters
    present=sum(1 for x in d["docs"] if x["status"] in ("signed","present"))
    signed=sum(1 for x in d["docs"] if x["status"]=="signed")
    ok=sum(1 for c in d["components"] if c["ds_status"]=="ok")
    refd=sum(1 for c in d["components"] if c["ds_status"] in ("ok","missing","partial"))
    miss=sum(1 for c in d["components"] if c["ds_status"] in ("missing","partial"))
    ordered=sum(1 for c in d["components"] if c.get("order"))
    d["meters"]={"docs_present":present,"docs_signed":signed,
                 "docs_total":sum(1 for x in d["docs"] if x["status"]!="na"),
                 "ds_ok":ok,"ds_refd":refd,"ds_missing":miss,"n_comp":len(d["components"]),
                 "ordered":ordered}
    dossiers.append(d)

# cabin-level documents (no BOM, no released 001-004 set of its own)
dossiers.append({"rack":GENERAL["key"],"title":GENERAL["title"],"drawing":GENERAL["drawing"],
                 "status":GENERAL["status"],"is_general":True,"newer":None,"partlist_ver":"",
                 "docs":[],"drawings":[],"lists":[],"components":[],"deviations":{},
                 "subsections":collect_subsections(GENERAL),"orders_dir":None,
                 "meters":{},"notes":[]})

json.dump(dossiers, open(OUT_JSON,"w",encoding="utf-8"), ensure_ascii=False, indent=1)
with open(OUT_LINKS,"w",encoding="utf-8") as f:
    f.write(f"Link audit - {len(BROKEN)} broken/missing references\n"+"="*60+"\n")
    for why,p in BROKEN: f.write(f"[{why}] {p}\n")

DATA = json.dumps({"base":BASE,"racks":dossiers}, ensure_ascii=False)
TEMPLATE = open(os.path.join(HERE,"browser_template.html"),encoding="utf-8").read()
open(OUT_HTML,"w",encoding="utf-8").write(TEMPLATE.replace("__DATA__",DATA))

print("Instruments:", ", ".join(f"{d['rack']}({len(d['components'])}c/{d['meters'].get('ordered',0)}ord)" for d in dossiers))
print("Broken/missing links:", len(BROKEN), "->", OUT_LINKS)
print("HTML:", OUT_HTML)
