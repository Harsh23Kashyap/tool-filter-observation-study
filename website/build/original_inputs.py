"""Resolve original inputs withheld from a publication copy, without hash aliases.

The standalone site does not use this module. Rebuilding its saved projection
requires the original sealed inputs named by ORIGINAL_INPUTS.json. Publication
copies and external originals are both checked before an original is read.
"""
import hashlib
import json
import os
from pathlib import Path


def _digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def source_path(package, path):
    package = Path(package).resolve()
    path = Path(path).resolve()
    rel = path.relative_to(package).as_posix()
    manifest = package / "ORIGINAL_INPUTS.json"
    if not manifest.exists():
        return path
    record = json.loads(manifest.read_text())
    if record.get("schema") != 1:
        raise ValueError("Unsupported original-input manifest")
    entry = record["files"].get(rel)
    if entry is None:
        return path
    published_hash = entry["publication_sha256"]
    if published_hash is None:
        if path.exists():
            raise ValueError(f"Withheld input unexpectedly present in release: {rel}")
    elif not path.is_file() or _digest(path) != published_hash:
        raise ValueError(f"Publication input changed: {rel}")
    root = os.environ.get("TOOL_FILTER_INPUTS_DIR")
    if not root:
        raise ValueError("Projection rebuild requires TOOL_FILTER_INPUTS_DIR; see SOURCE_INPUTS.md")
    root = Path(root).resolve(strict=True)
    original = (root / rel).resolve(strict=True)
    if not original.is_relative_to(root) or not original.is_file():
        raise ValueError(f"Original input is outside the supplied directory: {rel}")
    if _digest(original) != entry["original_sha256"]:
        raise ValueError(f"Original input changed: {rel}")
    return original
