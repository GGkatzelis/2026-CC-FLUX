"""
CC-FLUX - build a local folder of order documents ("delivery notes") grouped by
rack, mirroring the certification browser's clean structure, plus the master
orders spreadsheet.

Reads orders.json (the de-duplicated all-orders model produced by
build_orders.py) and lays out, under  <repo>/Order_Delivery_Notes/ :

    Order_Delivery_Notes/
      Zeppelin_Orders.xlsx                 <- master order list (copy)
      Order_Index.csv                      <- rack / order / manufacturer / #docs
      MIRO/  MRV1/  MRV2/  koH/  hatchbox/  General/  ZLT/
          <order-no> - <manufacturer>/
              <all documents of that order>

Each order is filed ONCE, under the rack it belongs to (its instrument; ZLT /
Zeppelin service orders under ZLT; everything rack-less under General) - the same
grouping the browser's per-rack "Orders" sections use. All of an order's
documents are copied. The folder is wiped and rebuilt on every run.

    <repo>/.venv/Scripts/python.exe build_delivery_notes.py
"""
import os, re, json, csv, shutil, sys, collections
sys.stdout.reconfigure(encoding="utf-8")

HERE = os.path.dirname(os.path.abspath(__file__))
CFG = json.load(open(os.path.join(HERE, "config.json"), encoding="utf-8"))
BASE = CFG["onedrive_base"]
ORDERS = json.load(open(os.path.join(HERE, "orders.json"), encoding="utf-8"))
OUT = os.path.abspath(os.path.join(HERE, "..", "..", "Order_Delivery_Notes"))
XLSX = os.path.join(BASE, "Offers_Orders", "Zeppelin_Orders.xlsx")

# rack folder per order (nav order); ZLT wins, general -> "General"
RACK_DIR = {"MIRO": "MIRO", "MRV1": "MRV1", "MRV2": "MRV2", "koH": "koH",
            "hatchbox": "hatchbox", "general": "General"}
RACK_ORDER = ["MIRO", "MRV1", "MRV2", "koH", "hatchbox", "General", "ZLT"]

def rack_of(o):
    if o.get("zlt"): return "ZLT"
    return RACK_DIR.get(o.get("instrument", ""), "General")

def sanitize(s, n=90):
    s = re.sub(r'[\\/:*?"<>|\r\n\t]+', "_", str(s))
    s = re.sub(r"\s+", " ", s).strip().strip(". ")
    return s[:n].strip() or "order"

def order_dirname(o):
    who = re.sub(r"\s+", " ", (o.get("manufacturer") or o.get("folder_name") or "")).strip()
    return sanitize(o["no"] if not who else f"{o['no']} - {who}")

def ap(rel): return os.path.join(BASE, rel.replace("/", os.sep))

# ---- clean rebuild -----------------------------------------------------------
if os.path.isdir(OUT):
    shutil.rmtree(OUT)
os.makedirs(OUT, exist_ok=True)

if os.path.exists(XLSX):
    shutil.copy2(XLSX, os.path.join(OUT, os.path.basename(XLSX)))
else:
    print("WARNING: master spreadsheet not found:", XLSX)

copied = missing = 0
per_rack = collections.Counter()
index_rows = []

for o in ORDERS:
    pdfs = o.get("pdfs") or []
    if not pdfs:
        continue
    rk = rack_of(o)
    dest = os.path.join(OUT, rk, order_dirname(o))
    os.makedirs(dest, exist_ok=True)
    used = set()
    ndocs = 0
    for p in pdfs:
        src = ap(p["rel"])
        if not os.path.exists(src):
            missing += 1
            continue
        name = sanitize(os.path.basename(src), 150)
        key = name.lower()
        if key in used:                      # filenames are pre-deduped, guard anyway
            continue
        used.add(key)
        shutil.copy2(src, os.path.join(dest, name))
        copied += 1
        ndocs += 1
    per_rack[rk] += 1
    who = re.sub(r"\s+", " ", (o.get("manufacturer") or o.get("folder_name") or "")).strip()
    index_rows.append((rk, o["no"], who[:60], o.get("delivered", ""), ndocs))

# ---- index csv ---------------------------------------------------------------
index_rows.sort(key=lambda r: (RACK_ORDER.index(r[0]) if r[0] in RACK_ORDER else 99, r[1]))
with open(os.path.join(OUT, "Order_Index.csv"), "w", newline="", encoding="utf-8-sig") as f:
    w = csv.writer(f)
    w.writerow(["Rack", "Order", "Manufacturer/Folder", "Delivered", "Documents"])
    w.writerows(index_rows)

# ---- readme ------------------------------------------------------------------
with open(os.path.join(OUT, "README.txt"), "w", encoding="utf-8") as f:
    f.write("CC-FLUX - Order documents grouped by rack (auto-generated)\n")
    f.write("=" * 58 + "\n\n")
    f.write("Regenerate with:  Documentation/certification_tools/build_delivery_notes.py\n")
    f.write("Do NOT edit by hand - the folder is wiped and rebuilt on every run.\n\n")
    f.write("Layout:\n  <Rack>/<order-no> - <manufacturer>/<documents>\n")
    f.write("  Zeppelin_Orders.xlsx  - master order list\n")
    f.write("  Order_Index.csv       - rack / order / #documents\n\n")
    for rk in RACK_ORDER:
        if per_rack.get(rk):
            f.write(f"  {rk:10} {per_rack[rk]:3} orders\n")

print("Order_Delivery_Notes ->", OUT)
print(f"orders: {sum(per_rack.values())} | documents copied: {copied} | missing sources: {missing}")
for rk in RACK_ORDER:
    if per_rack.get(rk):
        print(f"  {rk:10} {per_rack[rk]:3} orders")
