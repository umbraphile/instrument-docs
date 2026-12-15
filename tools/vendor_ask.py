"""Обёртка над vendor_cdp: повтор при infra, журнал попыток.

  python tools/vendor_ask.py --vendor qwen --prompt "..." --out file.md [--tries 3] [--timeout 180]
"""
import argparse, json, subprocess, sys, time, os

ACADEM = r"C:\Users\osakadrift\Documents\моё\academ"

def ask(vendor, prompt, out, tries=3, timeout=180, files=""):
    attempts = []
    for i in range(1, tries + 1):
        cmd = [sys.executable, "-m", "engine.bridge.vendor_cdp", "ask",
               "--vendor", vendor, "--prompt", prompt,
               "--timeout", str(timeout), "--out", out]
        if files:
            cmd += ["--files", files]
        if vendor == "gemini":
            cmd.append("--new")
        t0 = time.time()
        p = subprocess.run(cmd, cwd=ACADEM, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=timeout + 120)
        line = (p.stdout or "").strip().splitlines()[-1] if (p.stdout or "").strip() else "{}"
        try:
            res = json.loads(line)
        except Exception:
            res = {"ok": False, "статус": "infra", "причина": "не json: " + line[:120]}
        attempts.append({"попытка": i, "ok": res.get("ok"), "статус": res.get("статус"),
                         "секунд": res.get("секунд"), "длина": res.get("длина"),
                         "причина": res.get("причина", "")})
        if res.get("ok") and int(res.get("длина") or 0) >= 40:
            print(json.dumps({"vendor": vendor, "ok": True, "попыток": i,
                              "секунд": res.get("секунд"), "длина": res.get("длина"),
                              "out": out}, ensure_ascii=False))
            return True
        time.sleep(3)
    print(json.dumps({"vendor": vendor, "ok": False, "попыток": tries,
                      "attempts": attempts, "out": out}, ensure_ascii=False))
    return False

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--vendor", required=True)
    ap.add_argument("--prompt", default="")
    ap.add_argument("--prompt-file")
    ap.add_argument("--files", default="")
    ap.add_argument("--out", required=True)
    ap.add_argument("--tries", type=int, default=3)
    ap.add_argument("--timeout", type=int, default=180)
    a = ap.parse_args()
    q = a.prompt or open(a.prompt_file, encoding="utf-8").read()
    sys.exit(0 if ask(a.vendor, q, a.out, a.tries, a.timeout, a.files) else 2)
