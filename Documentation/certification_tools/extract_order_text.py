"""
Extract text from every order PDF under Offers_Orders -> order_text.json
(cache keyed by relpath+mtime). Digital text first; OCR fallback for scanned
pages (RapidOCR). Incremental: safe to stop/rerun; re-uses cached results.

Usage:
    python extract_order_text.py            # digital only (fast)
    python extract_order_text.py --ocr      # digital + OCR scanned pages
"""
import fitz, os, re, json, sys, time
sys.stdout.reconfigure(encoding="utf-8")

HERE = os.path.dirname(os.path.abspath(__file__))
CFG = json.load(open(os.path.join(HERE, "config.json"), encoding="utf-8"))
BASE = CFG["onedrive_base"]
OO = os.path.join(BASE, "Offers_Orders")
CACHE = os.path.join(HERE, "order_text.json")
DO_OCR = "--ocr" in sys.argv
MAXPAGES = 3

cache = {}
if os.path.exists(CACHE):
    cache = json.load(open(CACHE, encoding="utf-8"))

_ocr = None
def get_ocr():
    global _ocr
    if _ocr is None:
        import numpy as np
        from rapidocr_onnxruntime import RapidOCR
        _ocr = (RapidOCR(), np)
    return _ocr

def ocr_page(page):
    ocr, np = get_ocr()
    pix = page.get_pixmap(dpi=150)
    img = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)
    if pix.n >= 4: img = img[:, :, :3]
    res, _ = ocr(img)
    return "\n".join(t[1] for t in res) if res else ""

def rel(p): return os.path.relpath(p, BASE).replace(os.sep, "/")

pdfs = []
for dp, dn, fn in os.walk(OO):
    for f in fn:
        if f.lower().endswith(".pdf"):
            pdfs.append(os.path.join(dp, f))

n_digital = n_ocr = n_cached = n_empty = 0
t0 = time.time()
for i, p in enumerate(pdfs):
    r = rel(p)
    try:
        mt = os.path.getmtime(p)
    except OSError:
        continue
    ent = cache.get(r)
    if ent and ent.get("mtime") == mt:
        have_text = len(ent.get("text", "").strip()) >= 25
        # skip if already OCR'd, or (OCR off), or we already have good digital text
        if ent.get("mode") == "ocr" or not DO_OCR or have_text:
            n_cached += 1; continue
    try:
        d = fitz.open(p)
    except Exception:
        continue
    txt = []; used_ocr = False
    for pi, page in enumerate(d):
        if pi >= MAXPAGES: break
        t = page.get_text().strip()
        if len(t) < 25 and DO_OCR:
            o = ocr_page(page); used_ocr = True
            if len(o) > len(t): t = o
        txt.append(t)
    d.close()
    full = "\n".join(txt)
    cache[r] = {"mtime": mt, "mode": "ocr" if (DO_OCR and used_ocr) else "digital",
                "text": full[:4000]}
    if used_ocr: n_ocr += 1
    elif len(full.strip()) >= 25: n_digital += 1
    else: n_empty += 1
    if (i + 1) % 25 == 0:
        json.dump(cache, open(CACHE, "w", encoding="utf-8"), ensure_ascii=False)
        print(f"  {i+1}/{len(pdfs)}  digital={n_digital} ocr={n_ocr} empty={n_empty} cached={n_cached}  {time.time()-t0:.0f}s", flush=True)

json.dump(cache, open(CACHE, "w", encoding="utf-8"), ensure_ascii=False)
print(f"DONE {len(pdfs)} pdfs | new-digital={n_digital} ocr={n_ocr} empty={n_empty} cached={n_cached} | {time.time()-t0:.0f}s -> {CACHE}")
