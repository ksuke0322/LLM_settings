#!/usr/bin/env python3
"""Check that the diorama storage (the TP-Share network disk) is ready before any work writes to it.

Usage: python3 storage.py      prints the temp folder and exits 0, or prints the reason and exits 1

~/Documents/image-to-3d/diorama is a link to the network disk. When the disk is not mounted the link dangles,
and some tools then fall back to the internal disk without an error, so queue_run.py runs this check first.
"""
import os
import shutil
import sys
import tempfile

VOLUME = "/Volumes/TP-Share"
TMP = f"{VOLUME}/IsometricPomodoro/tmp"
LINK = os.path.expanduser("~/Documents/image-to-3d/diorama")
NEED_GB = 20             # free space on the network disk
NEED_INTERNAL_GB = 5     # free space on the internal disk
NEED_INTERNAL_3D_GB = 20  # 3D generation uses about 25GB of memory; what does not fit is swapped to the internal disk


def check(internal_gb=NEED_INTERNAL_GB):
    """Return the temp folder to use, or stop with the reason."""
    if not os.path.ismount(VOLUME):
        sys.exit(f"STORAGE NG: {VOLUME} がつながっていない。Finder で TP-Share に接続してからやり直す")
    if not os.path.realpath(LINK).startswith(VOLUME + "/") or not os.path.isdir(LINK):
        sys.exit(f"STORAGE NG: {LINK} が {VOLUME} 内のフォルダを指していない")
    for path, need in ((LINK, NEED_GB), (os.path.expanduser("~"), internal_gb)):
        free = shutil.disk_usage(path).free / 1e9
        if free < need:
            sys.exit(f"STORAGE NG: {path} の空きが {free:.0f}GB しかない（{need}GB 以上必要）")
    for folder in (TMP, LINK):
        try:
            with tempfile.TemporaryFile(dir=folder) as fh:
                fh.write(b"ok")
        except OSError as e:
            sys.exit(f"STORAGE NG: {folder} に書き込めない（{e}）")
    return TMP


if __name__ == "__main__":
    print(check())
