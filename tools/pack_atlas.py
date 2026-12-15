"""Сборка архива атласа: site/, data/, tools/, docs/, корневые md + опись sha256.

Запуск:
  python tools/pack_atlas.py --out instrument-docs-atlas-v4.zip
  python tools/pack_atlas.py --list            # только показать состав

Исключения: __pycache__, out/, scratch/, .git, сам архив, site/_mut, *.pyc.
Опись кладётся в архив как MANIFEST.sha256 и рядом — MANIFEST.sha256.txt.
"""
from __future__ import annotations

import argparse
import hashlib
import os
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INCLUDE_DIRS = ("site", "data", "tools", "docs")
INCLUDE_ROOT_MD = True
SKIP_DIRS = {"__pycache__", "out", "scratch", ".git", "_mut", "node_modules"}
SKIP_EXT = {".pyc", ".zip"}


def files():
    out = []
    for d in INCLUDE_DIRS:
        base = os.path.join(ROOT, d)
        if not os.path.isdir(base):
            continue
        for dirpath, dirnames, filenames in os.walk(base):
            dirnames[:] = [x for x in dirnames if x not in SKIP_DIRS]
            for fn in filenames:
                ext = os.path.splitext(fn)[1].lower()
                if ext in SKIP_EXT:
                    continue
                out.append(os.path.relpath(os.path.join(dirpath, fn), ROOT))
    if INCLUDE_ROOT_MD:
        for fn in sorted(os.listdir(ROOT)):
            if fn.lower().endswith(".md") and os.path.isfile(os.path.join(ROOT, fn)):
                out.append(fn)
    return sorted(out)


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="instrument-docs-atlas-v4.zip")
    ap.add_argument("--list", action="store_true")
    a = ap.parse_args()
    items = files()
    if a.list:
        for p in items[:50]:
            print(p)
        print("всего", len(items))
        return 0
    manifest = []
    out_path = os.path.join(ROOT, a.out)
    with zipfile.ZipFile(out_path, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for rel in items:
            full = os.path.join(ROOT, rel)
            z.write(full, rel)
            manifest.append(f"{sha256(full)}  {rel}")
        z.writestr("MANIFEST.sha256", "\n".join(manifest) + "\n")
    with open(out_path + ".txt", "w", encoding="utf-8") as f:
        f.write("\n".join(manifest) + "\n")
    size = os.path.getsize(out_path)
    print(f"{a.out}: файлов {len(items)}, опись {len(manifest)} строк, "
          f"размер {size // 1024} КБ, sha256 архива {sha256(out_path)[:16]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
