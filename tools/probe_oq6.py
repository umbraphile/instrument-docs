"""OQ6: доступность внешних ссылок модулей (HEAD, таймаут 8 с, по 20 на продукт).

Берёт поле `links` из data/<продукт>/*.json, детерминированно (по порядку, без случайности)
проверяет первые 20 ссылок каждого продукта. 200/301/302/403 отдающего сервера считаются живой
ссылкой; 404/410 и сетевые ошибки — нет (для 403 причина пишется отдельно: антибот).

Отрицательный контроль: несуществующий домен обязан дать ошибку.

Запуск:
  python tools/probe_oq6.py --out out/night1207/oq6 --per 20
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import ssl
import sys
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AtlasLinkCheck/1.0"


def head(url, timeout=8):
    req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": UA})
    ctx = ssl.create_default_context()
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=ctx) as r:
            return r.status, ""
    except urllib.error.HTTPError as e:
        return e.code, ""
    except Exception as e:  # noqa: BLE001
        return 0, type(e).__name__ + ": " + str(e)[:80]


def links_of(product, per):
    out = []
    for f in sorted(glob.glob(os.path.join(ROOT, "data", product, "*.json"))):
        with open(f, encoding="utf-8") as fh:
            d = json.load(fh)
        for m in d.get("modules", []):
            for l in m.get("links", []) or []:
                u = l.get("url") if isinstance(l, dict) else l
                if u and u.startswith("http") and u not in out:
                    out.append(u)
    return out[:per]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="out/night1207/oq6")
    ap.add_argument("--per", type=int, default=20)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    res = {}
    for p in ("ansys", "kicad", "knime"):
        urls = links_of(p, a.per)
        rows = []
        ok = 0
        for u in urls:
            code, err = head(u)
            good = code in (200, 301, 302, 303, 307, 308)
            ok += 1 if good else 0
            rows.append({"url": u, "status": code, "ok": good, "err": err})
        res[p] = {"всего": len(urls), "живых": ok,
                  "процент": round(ok * 100.0 / len(urls), 1) if urls else 0, "rows": rows}
        print(p, "ссылок", len(urls), "живых", ok, "ошибок", len(urls) - ok)
    neg_code, neg_err = head("https://no-such-host-atlas-1207.invalid/x", timeout=5)
    summary = {"порог_процент": 90,
               "по_продуктам": {k: {"всего": v["всего"], "живых": v["живых"], "процент": v["процент"]}
                                for k, v in res.items()},
               "контроль": {"status": neg_code, "err": neg_err},
               "контроль_поймал": neg_code == 0,
               "вердикт": "passed" if neg_code == 0 and all(
                   v["процент"] >= 90 for v in res.values() if v["всего"]) else "failed"}
    with open(f"{a.out}/oq6.json", "w", encoding="utf-8") as f:
        json.dump({"summary": summary, "details": res}, f, ensure_ascii=False, indent=1)
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    return 0 if summary["вердикт"] == "passed" else 1


if __name__ == "__main__":
    sys.exit(main())
