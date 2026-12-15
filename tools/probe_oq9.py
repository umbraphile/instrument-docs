"""OQ9: печать страницы модуля в PDF — число страниц и наличие заголовков.

Печатает modules/ansys/fluent.html через Page.printToPDF (A4, фон), затем pdftotext
проверяет: страниц ≤ 12, все h1/h2 страницы есть в текстовом слое, нет обрезанных заголовков.

Отрицательный контроль: печать страницы с принудительным `display:none` у одного заголовка —
проба обязана его не найти.

Запуск:
  "<venv>/Scripts/python.exe" tools/probe_oq9.py --base http://127.0.0.1:8099 --out out/night1207/oq9
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cdp_1207 import Chrome  # noqa: E402

PDFTOTEXT = r"C:/msys64/ucrt64/bin/pdftotext.exe"


def to_pdf(ch, path):
    data = ch.send("Page.printToPDF", printBackground=True, paperWidth=8.27, paperHeight=11.69,
                   marginTop=0.4, marginBottom=0.4, marginLeft=0.4, marginRight=0.4)["data"]
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "wb") as f:
        f.write(base64.b64decode(data))
    return path


def text_of(pdf):
    """Текст через pypdf: xpdf 4.06 теряет кириллицу на PDF от Chrome (проверено)."""
    helper = os.path.join(os.path.dirname(os.path.abspath(__file__)), "pdf_text.py")
    out = subprocess.run(["uv", "run", "--with", "pypdf", "python", helper, pdf],
                         capture_output=True, text=True, encoding="utf-8", timeout=180)
    if out.returncode != 0:
        raise RuntimeError(out.stderr[-300:])
    data = json.loads(out.stdout)
    return data["text"], data["pages"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8099")
    ap.add_argument("--out", default="out/night1207/oq9")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    ch = Chrome()
    ch.connect(a.base + "/index.html")
    ch.nav(a.base + "/modules/ansys/fluent.html", wait=0.8)
    heads = ch.eval("""(() => Array.from(document.querySelectorAll('h1, h2'))
        .map(h => h.textContent.trim()).filter(Boolean).slice(0, 20))()""")
    pdf = to_pdf(ch, f"{a.out}/fluent.pdf")
    text, pages = text_of(pdf)
    norm = " ".join(text.split())
    missing = [h for h in heads if " ".join(h.split()) not in norm]
    # контроль обоих знаков: свой заголовок появляется в PDF и исчезает, когда скрыт
    marker = "Контрольный заголовок 1207"
    ch.eval("""(() => { const h = document.createElement('h2'); h.id = 'ctl-h';
        h.textContent = '%s'; const main = document.querySelector('main') || document.body;
        main.insertBefore(h, main.firstChild); return 1; })()""" % marker)
    pdf_yes = to_pdf(ch, f"{a.out}/fluent_ctl_yes.pdf")
    text_yes, _ = text_of(pdf_yes)
    found_yes = " ".join(marker.split()) in " ".join(text_yes.split())
    ch.eval("document.getElementById('ctl-h').style.display = 'none'")
    pdf_no = to_pdf(ch, f"{a.out}/fluent_ctl_no.pdf")
    text_no, _ = text_of(pdf_no)
    found_no = " ".join(marker.split()) in " ".join(text_no.split())
    neg_missing = found_yes and not found_no
    ch.close()
    summary = {"страниц": pages, "порог_страниц": 12, "заголовков": len(heads),
               "не_найдено_в_pdf": missing, "контроль_пропажа_заголовка": neg_missing,
               "вердикт": "passed" if pages <= 12 and not missing and neg_missing else "failed"}
    with open(f"{a.out}/oq9.json", "w", encoding="utf-8") as f:
        json.dump({"summary": summary, "heads": heads}, f, ensure_ascii=False, indent=1)
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    return 0 if summary["вердикт"] == "passed" else 1


if __name__ == "__main__":
    sys.exit(main())
