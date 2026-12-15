"""Извлечение текста PDF через pypdf (запускается через `uv run --with pypdf`).

Печатает JSON: {"pages": N, "text": "..."} в stdout.

  uv run --with pypdf python tools/pdf_text.py <файл.pdf>
"""
from __future__ import annotations

import json
import sys

import pypdf


def main():
    path = sys.argv[1]
    r = pypdf.PdfReader(path)
    pages = [p.extract_text() or "" for p in r.pages]
    print(json.dumps({"pages": len(r.pages), "text": "\n\f\n".join(pages)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
