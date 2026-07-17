"""
Suggest candidate orders for currently-UNMATCHED components, using looser
signals (part-number substring + product/manufacturer words + OCR order text)
so a human can confirm. Prints a table and writes suggestions.json.
Confirmed picks go into manual_links.json -> build_orders.py bakes them in.
"""
import json, os, re, sys
sys.stdout.reconfigure(encoding="utf-8")
HERE = os.path.dirname(os.path.abspath(__file__))
racks = json.load(open(os.path.join(HERE, "browser_data.json"), encoding="utf-8"))
orders = json.load(open(os.path.join(HERE, "orders.json"), encoding="utf-8"))

def squash(s): return re.sub(r"[^a-z0-9]", "", str(s).lower())
TOK = re.compile(r"[A-Za-z0-9][A-Za-z0-9/\.\-]{3,}")
STOP = {"rack","kabel","cable","zeppelin","gmbh","datenblatt","datasheet","bestellkopie",
        "lieferschein","angebot","order","copy","note","2024","2025","2026","system"}
def pn(*t):
    out=set()
    for x in t:
        for m in TOK.findall(str(x)):
            s=squash(m)
            if len(s)>=6 and any(c.isdigit() for c in s) and any(c.isalpha() for c in s): out.add(s)
    return out
def words(*t):
    out=set()
    for x in t:
        for m in re.findall(r"[A-Za-z]{5,}", str(x)):
            if m.lower() not in STOP: out.add(m.lower())
    return out

# precompute order search blobs
for o in orders:
    o["_hay"]=squash(" ".join([o.get("text",""),o.get("description",""),o.get("folder_name",""),
                               o.get("manufacturer","")]+[p["label"] for p in o["pdfs"]]))
    o["_w"]=words(o.get("text",""),o.get("description",""),o.get("folder_name",""),o.get("manufacturer",""))

SKIP = re.compile(r"-G-|schottver|verschraub|\bpfa\b|swagel|stopfen|reihenklemme|hutschiene|"
                  r"gleitschien|schraub|halbzeug|blindplat|einlegebod|t-stück|adapter\b", re.I)
INTERNAL = re.compile(r"^MRV1-([1-9]|1[0-7])$")  # Tofwerk VOCUS internals (one purchase)

sugg=[]
for r in racks:
    if r.get("is_index"): continue
    for c in r.get("components", []):
        if c.get("orders"): continue
        if SKIP.search(c["id"]+" "+c["type"]) or INTERNAL.match(c["id"]): continue
        ds=[f["label"] for f in c.get("ds_files",[])]
        cpn=pn(c["type"], c.get("ref",""), *ds); cw=words(c["type"], c.get("manufacturer",""))
        if not cpn and not cw: continue
        cand=[]
        for o in orders:
            if o["instrument"] not in (r["rack"],"general"): continue
            sp=sum(1 for t in cpn if t in o["_hay"])
            sw=len(cw & o["_w"])
            score=3*sp+sw
            if score>0: cand.append((score,sp,sw,o))
        cand.sort(key=lambda x:-x[0])
        if cand:
            top=cand[:2]
            sugg.append({"rack":r["rack"],"id":c["id"],"type":c["type"][:40],
                         "candidates":[{"no":o["no"],"why":f"pn{sp}+w{sw}","manufacturer":o["manufacturer"][:22],
                                        "desc":o["description"][:60],"pdfs":len(o["pdfs"])} for sc,sp,sw,o in top]})

json.dump(sugg, open(os.path.join(HERE,"suggestions.json"),"w",encoding="utf-8"), ensure_ascii=False, indent=1)
print(f"{len(sugg)} unmatched components have a candidate order:\n")
for s in sugg:
    c0=s["candidates"][0]
    print(f'  {s["rack"]:8} {s["id"]:14.14} {s["type"]:40.40} -> {c0["no"][:14]:14} [{c0["why"]}] {c0["manufacturer"]:20.20} {c0["pdfs"]}pdf')
    if len(s["candidates"])>1:
        c1=s["candidates"][1]; print(f'  {"":8} {"":14} {"(alt)":40} -> {c1["no"][:14]:14} [{c1["why"]}] {c1["manufacturer"]:20.20} {c1["pdfs"]}pdf')
