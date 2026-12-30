"""Verify the saved public viewer inputs without private research data."""
import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "public-viewer.sha256"
problems = []
count = 0
for line in MANIFEST.read_text().splitlines():
    digest, name = line.split("  ", 1)
    path = (ROOT / name).resolve()
    if not path.is_relative_to(ROOT):
        problems.append(f"Invalid path: {name}")
    elif not path.is_file():
        problems.append(f"Missing: {name}")
    elif hashlib.sha256(path.read_bytes()).hexdigest() != digest:
        problems.append(f"Changed: {name}")
    count += 1
if not count:
    problems.append("Empty viewer inventory")
if problems:
    raise SystemExit("\n".join(problems))
print(f"Public viewer input check PASS ({count} files). Research regeneration is a separate check.")
