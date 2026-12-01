#!/usr/bin/env python3
"""Non-interactive Windows patcher for Antigravity 2.x language_server.exe.

Fork-specific addition: targets the Antigravity Agentic Desktop layout
(resources/bin/language_server.exe), verifies the x64 gate signature is unique,
creates a .agybak backup, patches hasValidAuth=true, and can restore.

Usage:
  python patch_manager_windows.py patch
  python patch_manager_windows.py status
  python patch_manager_windows.py restore
"""
import os
import re
import sys
import shutil
import hashlib

DEFAULT_PATH = os.path.join(
    os.environ.get("LOCALAPPDATA", ""),
    "Programs", "Antigravity", "resources", "bin", "language_server.exe",
)
SIG_UNPATCHED = re.compile(rb"\x80\x78\x08\x00\x74.\x48\x8b.\x24.\x48\x89.\x60", re.S)
SIG_PATCHED = re.compile(rb"\xc6\x40\x08\x01\x90\x90\x48\x8b.\x24.\x48\x89.\x60", re.S)
PATCH_BYTES = b"\xc6\x40\x08\x01\x90\x90"
BAK_EXT = ".agybak"


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def resolve_path():
    p = sys.argv[2] if len(sys.argv) > 2 else DEFAULT_PATH
    p = os.path.abspath(os.path.expandvars(os.path.expanduser(p)))
    if not os.path.isfile(p):
        raise SystemExit(f"Target not found: {p}")
    return p


def locate(data):
    patched = list(SIG_PATCHED.finditer(data))
    unpatched = list(SIG_UNPATCHED.finditer(data))
    if patched and not unpatched:
        return "patched", patched[0].start()
    if unpatched and not patched and len(unpatched) == 1:
        return "unpatched", unpatched[0].start()
    raise SystemExit(
        f"Gate state ambiguous: unpatched={len(unpatched)} patched={len(patched)}. "
        "Unsupported version or already modified — aborting."
    )


def main():
    if len(sys.argv) < 2 or sys.argv[1] not in ("patch", "status", "restore"):
        raise SystemExit(__doc__)
    action = sys.argv[1]
    path = resolve_path()
    data = open(path, "rb").read()
    print(f"Target: {path}")
    print(f"Size:   {len(data)}")

    if action == "status":
        state, off = locate(data)
        print(f"State:  {state} @ 0x{off:x}")
        print(f"SHA256: {sha256(path)}")
        return

    if action == "patch":
        state, off = locate(data)
        if state == "patched":
            print("Already patched — nothing to do.")
            return
        bak = path + BAK_EXT
        if not os.path.exists(bak):
            shutil.copy2(path, bak)
            print(f"Backup: {bak}")
        else:
            print(f"Backup exists (kept): {bak}")
        before = sha256(path)
        new = bytearray(data)
        new[off:off + len(PATCH_BYTES)] = PATCH_BYTES
        with open(path, "r+b") as f:
            f.seek(0)
            f.write(new)
            f.flush()
            os.fsync(f.fileno())
        print(f"Patched @ 0x{off:x}")
        print(f"Before: {before}")
        print(f"After:  {sha256(path)}")
        return

    if action == "restore":
        bak = path + BAK_EXT
        if not os.path.isfile(bak):
            raise SystemExit(f"No backup found: {bak}")
        shutil.copy2(bak, path)
        print(f"Restored from {bak}")
        print(f"SHA256: {sha256(path)}")


if __name__ == "__main__":
    main()
