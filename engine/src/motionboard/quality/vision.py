"""Apple Vision on the Mac: people, faces and animals in an image, and how far images drift from the first.

The helper is a small Swift program (vision.swift) built once with swiftc into ~/.motionboard/bin. It needs no
download and no Python package. Where swiftc or Vision is missing (Linux, CI), available() is False and callers
report the check as not run instead of failing.
"""

import hashlib
import json
import shutil
import subprocess
from pathlib import Path

from motionboard import config

SOURCE = Path(__file__).with_name("vision.swift")


def _binary() -> Path:
    digest = hashlib.sha256(SOURCE.read_bytes()).hexdigest()[:12]
    return config.home() / "bin" / f"mb-vision-{digest}"


def available() -> bool:
    return _binary().exists() or (shutil.which("swiftc") is not None and SOURCE.exists())


def build() -> Path:
    out = _binary()
    if out.exists():
        return out
    swiftc = shutil.which("swiftc")
    if not swiftc:
        raise RuntimeError("swiftc is not installed (Xcode command line tools)")
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(".tmp")
    res = subprocess.run([swiftc, "-O", str(SOURCE), "-o", str(tmp)], capture_output=True, text=True, timeout=600)
    if res.returncode != 0 or not tmp.exists():
        raise RuntimeError(f"building the vision helper failed: {res.stderr.strip()[-400:]}")
    tmp.rename(out)
    return out


def analyse(images: list[Path]) -> list[dict]:
    """One dict per image: humans, faces, animals (labels), distance (from the first image), or error."""
    if not images:
        return []
    exe = build()
    res = subprocess.run([str(exe), *[str(p) for p in images]], capture_output=True, text=True, timeout=300)
    if res.returncode != 0:
        raise RuntimeError(f"vision helper failed: {res.stderr.strip()[-400:]}")
    return json.loads(res.stdout)
