"""Rebuild data only with idna 3.22 installed in the development environment."""

import json
from importlib.metadata import distribution
from pathlib import Path

from idna import idnadata, uts46data

dist = distribution("idna")
if dist.version != "3.22":
    raise RuntimeError("Expected idna 3.22 / Unicode 18")
root = Path(__file__).parent / "urlens"
license_text = dist.read_text("licenses/LICENSE.md")
if not license_text:
    raise RuntimeError("Missing table license")
(root / "IDNA-LICENSE.md").write_text(license_text, encoding="utf8", newline="\n")
# Store half-open joining ranges as alternating starts and ends.
joining = {
    key: [n for pair in ranges for n in (pair >> 32, pair & 0xFFFFFFFF)]
    for key, ranges in idnadata.joining_types.items()
}
tables = [
    list(uts46data.uts46_starts),
    uts46data.uts46_statuses.decode(),
    uts46data.uts46_replacements,
    joining,
]
(root / "unicode18.json").write_text(
    json.dumps(tables, separators=(",", ":")) + "\n", encoding="ascii", newline="\n"
)
