# CC-FLUX Certification Browser

A self-contained web page for browsing the CC-FLUX rack certification package
during certification: released documents (001–004), part / cable / fluid lists,
drawings & schemes, the component BOM, deviations, and matched purchase orders —
for **MIRO, MRV1, MRV2, koH, hatchbox** plus a **General / Cabin** section.

> **The certification documents are NOT in this repository.** They live in the
> shared Teams / OneDrive **“General”** folder (the one containing `Instruments`
> and `Offers_Orders`). This repo holds only the *tool* and the generated viewer,
> which link to the documents on **your own machine**. Everyone this is shared
> with already has that Teams folder synced locally.

## Just want to use the viewer?

1. Make sure the Teams **“General”** folder is synced locally on your PC.
2. Open **`Documentation/CC-FLUX_Certification_Browser.html`** in a browser.
3. Top-right, click the **`files:`** indicator (it shows ⚠ until set) and paste
   your local path to the **General** folder, e.g.
   `C:\Users\you\Forschungszentrum Jülich GmbH\General _ Zeppelin`.
   It’s remembered by your browser. Every document link now opens your local copy.

Prefer setting it in a file instead of the button? Copy
`Documentation/ccflux_config.example.js` to `Documentation/ccflux_config.js`,
put your path in it, and open the HTML. (Precedence: button > `ccflux_config.js`
> built-in default. `ccflux_config.js` is git-ignored, so your path stays local.)

## Rebuilding from the source documents

Needs Python 3 with `openpyxl`, and a synced copy of the **General** folder.

1. Edit **`Documentation/certification_tools/config.json`** → set `onedrive_base`
   to *your* absolute path of the **General** folder.
2. From `Documentation/certification_tools/`, run both stages in order:
   ```
   python build_browser.py     # scans docs, lists, BOM; writes the HTML + link audit
   python build_orders.py      # scans orders + delivery notes; links them to the BOM
   ```
   Outputs: `../CC-FLUX_Certification_Browser.html`, plus `browser_data.json`,
   `orders.json`, and `link_report.txt` (broken-link audit — should read `0`).

### What each stage links
- **build_browser.py** — released 001–004 docs, part/cable/**fluid** lists,
  drawings & schemes, per-rack subsections (koh-Pump, GC-Sampler, Cabin docs),
  the BOM, and datasheets. All file paths are stored relative to `onedrive_base`.
- **build_orders.py** — scans `Offers_Orders/` **and** the kOH delivery-note tree
  (`Instruments/07_koh/Lieferscheine/`, where each filename carries the component
  ID and the order number) and links orders to BOM components.

## Layout

```
Documentation/
  CC-FLUX_Certification_Browser.html   generated, self-contained viewer (open this)
  CC-FLUX_Certification_QA_Report.md   QA / verification notes
  ccflux_config.example.js             copy to ccflux_config.js and set your path
  certification_tools/
    config.json            per-user: onedrive_base (your local General path)
    build_browser.py       stage 1 (docs / lists / BOM / drawings)
    build_orders.py        stage 2 (orders + delivery notes -> BOM)
    browser_template.html  HTML template (__DATA__ is replaced at build)
    koh_bom.json           koH BOM (koH has no Bauteilliste xlsx)
    manual_links.json      user-confirmed component -> order links
    *.json                 build outputs / caches
```
