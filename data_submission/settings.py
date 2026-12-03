"""Local paths (machine specific). Private values live in settings_local.py,
which is git-ignored: copy settings_local.example.py and fill it in."""
from __future__ import annotations

from pathlib import Path

HERE = Path(__file__).resolve().parent

try:
    from settings_local import SCIEBO_ROOT
except ImportError:                       # fresh clone: harmless placeholder
    SCIEBO_ROOT = HERE / "_sciebo_not_configured"
SCIEBO_ROOT = Path(SCIEBO_ROOT)

DATA = SCIEBO_ROOT / "1_Data"
INCOMING = DATA / "Incoming - Upload"
ARCHIVE = DATA / "Archive - Download"
LOGS = SCIEBO_ROOT / "2_Logs"
QUICKLOOKS = SCIEBO_ROOT / "3_Quicklooks"
PRELIM = SCIEBO_ROOT / "_Prelim (as uploaded)"

STATE = HERE / "sciebo_state"             # git-ignored: manifests, move logs, tracks
TRACKS_JSON = STATE / "flight_tracks.json"
STATUS_HTML_LOCAL = HERE / "output" / "CC-FLUX_2026_Data_Status.html"
FORMAT_DRAFT = HERE / "CC-FLUX_2026_Data_Submission_Format_DRAFT.md"
EDGE = Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")

# Public copy of the status page on GitHub Pages, as for SAPHFIRE: pushed to the gh-pages
# branch of this repository through a separate clone in sciebo_state/pages. The public copy
# has no file lists. The repository itself is private; Pages must be enabled for it.
PAGES_REMOTE = "https://github.com/GGkatzelis/2026-CC-FLUX.git"
PAGES_BRANCH = "gh-pages"
PAGES_URL = "https://ggkatzelis.github.io/2026-CC-FLUX/"
