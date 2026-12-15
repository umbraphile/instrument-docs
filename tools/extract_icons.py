"""Извлечение иконок интерфейсов из установленных программ.

Источники:
  KiCad   D:\\KiCad\\share\\kicad\\resources\\images.tar.gz  (png 16/24/32/48/64 + dark)
  KNIME   C:\\Program Files\\KNIME\\plugins\\*.jar          (png/gif в org.knime.*)
  ANSYS   D:\\ANSYS Inc\\v241\\...\\Ribbon\\images           (icon_<cmd>_<size>_<size>.png)

Пишет файлы в site/assets/icons/<product>/ и манифест data/icons.json.
"""
import io
import json
import os
import re
import shutil
import sys
import tarfile
import zipfile
from collections import defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ICONS = os.path.join(ROOT, "site", "assets", "icons")
DATA = os.path.join(ROOT, "data")

KICAD_TGZ = r"D:\KiCad\share\kicad\resources\images.tar.gz"
KNIME_PLUGINS = r"C:\Program Files\KNIME\plugins"
ANSYS_RIBBON = r"D:\ANSYS Inc\v241\aisol\DesignSpace\DSPages\Ribbon\images"
ANSYS_EXTRA = {
    "fluent": r"D:\ANSYS Inc\v241\fluent\fluent24.1.0\cortex\resources\images",
    "icepak": r"D:\ANSYS Inc\v241\Icepak\icepak24.1\lib\icons",
    "discovery": r"D:\ANSYS Inc\v241\Discovery\overlay\resources\gifs",
    "mechapdl": r"D:\ANSYS Inc\v241\ansys\gui\en-us\images",
}
MANIFEST = {}


def kicad():
    out = os.path.join(ICONS, "kicad")
    os.makedirs(out, exist_ok=True)
    names = []
    with tarfile.open(KICAD_TGZ, "r:gz") as tf:
        for m in tf.getmembers():
            if not m.isfile():
                continue
            base = os.path.basename(m.name)
            if not base.lower().endswith(".png"):
                continue
            with tf.extractfile(m) as src:
                data = src.read()
            with open(os.path.join(out, base), "wb") as f:
                f.write(data)
            names.append(base)
    MANIFEST["kicad"] = sorted(names)
    print("kicad", len(names))


def knime():
    out = os.path.join(ICONS, "knime")
    os.makedirs(out, exist_ok=True)
    got = []
    jars = [f for f in os.listdir(KNIME_PLUGINS)
            if f.endswith(".jar") and f.startswith("org.knime")]
    for jar in jars:
        try:
            with zipfile.ZipFile(os.path.join(KNIME_PLUGINS, jar)) as z:
                for info in z.infolist():
                    low = info.filename.lower()
                    if not low.endswith((".png", ".gif", ".svg")):
                        continue
                    if "/meta-inf/" in low or "/test" in low:
                        continue
                    if info.file_size > 400_000:
                        continue
                    slug = re.sub(r"[^a-z0-9]+", "_", low).strip("_")[-78:] + os.path.splitext(low)[1]
                    target = os.path.join(out, slug)
                    if os.path.exists(target):
                        continue
                    with z.open(info) as src:
                        data = src.read()
                    with open(target, "wb") as f:
                        f.write(data)
                    got.append(slug)
        except Exception as exc:  # noqa: BLE001
            print("jar skip", jar, exc, file=sys.stderr)
    MANIFEST["knime"] = sorted(got)
    print("knime", len(got))


def ansys():
    out = os.path.join(ICONS, "ansys")
    dark_out = os.path.join(out, "dark")
    os.makedirs(dark_out, exist_ok=True)
    got = []
    for f in os.listdir(ANSYS_RIBBON):
        p = os.path.join(ANSYS_RIBBON, f)
        if not os.path.isfile(p):
            continue
        low = f.lower()
        if not low.endswith((".png", ".bmp", ".gif", ".ico")):
            continue
        shutil.copy2(p, os.path.join(out, f))
        got.append(f)
    dark_src = os.path.join(ANSYS_RIBBON, "dark")
    dark = []
    if os.path.isdir(dark_src):
        for f in os.listdir(dark_src):
            p = os.path.join(dark_src, f)
            if os.path.isfile(p) and f.lower().endswith((".png", ".bmp", ".gif")):
                shutil.copy2(p, os.path.join(dark_out, f))
                dark.append(f)
    MANIFEST["ansys"] = sorted(got)
    MANIFEST["ansys_dark"] = sorted(dark)
    print("ansys", len(got), "dark", len(dark))
    for key, src in ANSYS_EXTRA.items():
        if not os.path.isdir(src):
            continue
        dst = os.path.join(ICONS, "ansys", key)
        os.makedirs(dst, exist_ok=True)
        n = 0
        for f in os.listdir(src):
            p = os.path.join(src, f)
            if os.path.isfile(p) and f.lower().endswith((".png", ".bmp", ".gif")):
                shutil.copy2(p, os.path.join(dst, f))
                n += 1
        MANIFEST["ansys_" + key] = n
        print(key, n)


if __name__ == "__main__":
    os.makedirs(DATA, exist_ok=True)
    kicad()
    knime()
    ansys()
    with open(os.path.join(DATA, "icons.json"), "w", encoding="utf-8") as f:
        json.dump(MANIFEST, f, ensure_ascii=False, indent=1)
    print("manifest", sum(len(v) for v in MANIFEST.values() if isinstance(v, list)))
