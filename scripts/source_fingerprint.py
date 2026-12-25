#!/usr/bin/env python3
"""Print a SHA-256 fingerprint of tracked and non-ignored project files."""
import hashlib
import subprocess
from pathlib import Path

root = Path(__file__).resolve().parents[1]
paths = subprocess.check_output(
    ["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"],
    cwd=root,
).split(b"\0")
files = sorted({Path(item.decode()) for item in paths if item})
digest = hashlib.sha256()
for relative in files:
    path = root / relative
    if path.is_file():
        digest.update(relative.as_posix().encode())
        digest.update(b"\0")
        digest.update(path.read_bytes())
        digest.update(b"\0")
print(digest.hexdigest())
