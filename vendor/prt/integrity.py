"""Hashes, manifests, protocol seals, write-once outputs and per-call receipts."""
import gzip
import hashlib
import json
import os
import subprocess
import time

# Build outputs and download caches are not package files: manifests, archives and batch ZIPs all leave them out.
SKIP_DIRS = {".git", "node_modules", ".venv", "__pycache__", ".pytest_cache", "dist-tmp", "cache", "target", ".taste-skill", ".site-verify"}


def sha256_file(path, chunk=1 << 20):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while block := f.read(chunk):
            h.update(block)
    return h.hexdigest()


def walk_files(root):
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS and not d.startswith((".venv", "venv-", "rerun-env")))
        for name in sorted(filenames):
            full = os.path.join(dirpath, name)
            if name == ".DS_Store" or (os.path.islink(full) and not os.path.exists(full)):
                continue  # dangling links (Chrome profile locks under .taste-skill) crashed the scans, 9 Dec
            yield os.path.relpath(full, root)


def write_manifest(root, out_name="MANIFEST.sha256"):
    lines = [f"{sha256_file(os.path.join(root, rel))}  {rel}" for rel in walk_files(root) if rel != out_name]
    with open(os.path.join(root, out_name), "w") as f:
        f.write("\n".join(lines) + "\n")
    return len(lines)


def verify_manifest(root, name="MANIFEST.sha256"):
    problems = []
    listed = set()
    with open(os.path.join(root, name)) as f:
        for line in f:
            if not line.strip():
                continue
            digest, rel = line.rstrip("\n").split("  ", 1)
            listed.add(rel)
            path = os.path.join(root, rel)
            if not os.path.exists(path):
                problems.append(f"missing: {rel}")
            elif sha256_file(path) != digest:
                problems.append(f"hash mismatch: {rel}")
    extra = [rel for rel in walk_files(root) if rel not in listed and rel != name]
    problems += [f"not in manifest: {rel}" for rel in extra]
    return problems


def open_new(path, mode="x"):
    """Open an output that must not exist yet; first results are never overwritten."""
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    return open(path, mode)


def seal(package_dir, files, out="results/freeze.json", label="protocol"):
    """Hash the files a run depends on. Refuses to replace an existing seal."""
    record = {
        "label": label,
        "sealed_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "files": {rel: sha256_file(os.path.join(package_dir, rel)) for rel in sorted(files)},
    }
    with open_new(os.path.join(package_dir, out)) as f:
        json.dump(record, f, indent=1)
        f.write("\n")
    return record


def check_seal(package_dir, seal_path="results/freeze.json"):
    with open(os.path.join(package_dir, seal_path)) as f:
        record = json.load(f)
    changed = []
    for rel, digest in record["files"].items():
        path = os.path.join(package_dir, rel)
        if not os.path.exists(path):
            changed.append(f"missing: {rel}")
        elif sha256_file(path) != digest:
            changed.append(f"changed: {rel}")
    return changed


def run_with_receipt(cmd, receipt_path, cwd=None, timeout=600, env=None, inputs=()):
    """Run one expensive call and keep everything about it in a compressed receipt."""
    started = time.time()
    timed_out = False
    try:
        proc = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout, env=env)
        rc, out, err = proc.returncode, proc.stdout, proc.stderr
    except subprocess.TimeoutExpired as exc:
        timed_out, rc = True, None
        out = exc.stdout.decode() if isinstance(exc.stdout, bytes) else (exc.stdout or "")
        err = exc.stderr.decode() if isinstance(exc.stderr, bytes) else (exc.stderr or "")
    receipt = {
        "cmd": cmd, "cwd": cwd, "returncode": rc, "timed_out": timed_out,
        "seconds": round(time.time() - started, 3), "stdout": out, "stderr": err,
        "input_sha256": {p: sha256_file(p) for p in inputs},
    }
    with open_new(receipt_path, "xb") as raw, gzip.GzipFile(fileobj=raw, mode="wb", mtime=0) as gz:
        gz.write(json.dumps(receipt).encode())
    return receipt


def append_progress(path, record):
    with open(path, "a") as f:
        f.write(json.dumps(record) + "\n")
