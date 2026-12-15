"""Замок записи для ночной сессии: один писатель на дерево.

Два круга ночного цикла могут работать одновременно. Перед любой сборкой или
правкой data/*.json волна берёт замок; вторая волна получает код 2 с именем
владельца и живёт чтением.

  python tools/night_lock.py acquire --wave F4 --note "сборка site"
  python tools/night_lock.py status
  python tools/night_lock.py release --wave F4
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOCK = os.path.join(ROOT, "out", "night1207", "WRITER.lock")
TTL = 20 * 60


def read():
    try:
        with open(LOCK, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def alive(pid):
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False
    except Exception:
        return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("action", choices=["acquire", "release", "status"])
    ap.add_argument("--wave", default="")
    ap.add_argument("--note", default="")
    a = ap.parse_args()
    cur = read()
    now = time.time()
    if a.action == "status":
        if not cur:
            print("замок свободен")
            return 0
        age = round((now - cur.get("epoch", 0)) / 60, 1)
        print(json.dumps({"holder": cur, "age_min": age, "stale": age > TTL / 60},
                         ensure_ascii=False, indent=1))
        return 0
    if a.action == "acquire":
        if cur and not (now - cur.get("epoch", 0) > TTL) and cur.get("wave") != a.wave:
            print(json.dumps({"статус": "занято", "владелец": cur}, ensure_ascii=False, indent=1))
            return 2
        with open(LOCK, "w", encoding="utf-8") as f:
            json.dump({"wave": a.wave, "pid": os.getpid(), "note": a.note,
                       "epoch": now, "ts": time.strftime("%Y-%m-%dT%H:%M:%S%z")}, f,
                      ensure_ascii=False)
        print(json.dumps({"статус": "взято", "wave": a.wave}, ensure_ascii=False))
        return 0
    if cur and cur.get("wave") == a.wave:
        os.remove(LOCK)
        print(json.dumps({"статус": "снято", "wave": a.wave}, ensure_ascii=False))
        return 0
    print(json.dumps({"статус": "не_мой", "владелец": cur}, ensure_ascii=False))
    return 2


if __name__ == "__main__":
    sys.exit(main())
