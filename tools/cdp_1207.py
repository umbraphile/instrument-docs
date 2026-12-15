"""Минимальный CDP-драйвер для ночных проб атласа.

Запуск: свой headless Chrome с remote-debugging-port, подключение по websockets
из venv браузерного стенда. Нужен, чтобы проба была воспроизводимой командой:

  "C:/.../venv/Scripts/python.exe" tools/cdp_1207.py --self-test

Зависимости: websockets (есть в venv стенда), стандартная библиотека.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request

CHROME_CANDIDATES = [
    r"C:/Program Files/Google/Chrome/Application/chrome.exe",
    r"C:/Program Files (x86)/Google/Chrome/Application/chrome.exe",
]


def _free_port() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


def _get(url: str) -> dict:
    with urllib.request.urlopen(url, timeout=5) as r:
        return json.loads(r.read().decode("utf-8"))


class Chrome:
    def __init__(self, url: str = "about:blank", width: int = 1280, height: int = 900,
                 profile_dir: str | None = None):
        exe = next((c for c in CHROME_CANDIDATES if os.path.exists(c)), None)
        if not exe:
            raise RuntimeError("chrome.exe не найден")
        self.port = _free_port()
        self.profile = profile_dir or tempfile.mkdtemp(prefix="cdp1207_")
        self.proc = subprocess.Popen([
            exe, "--headless=new", f"--remote-debugging-port={self.port}",
            f"--user-data-dir={self.profile}", "--no-first-run", "--no-default-browser-check",
            "--disable-background-networking", "--disable-extensions", "--mute-audio",
            f"--window-size={width},{height}", "--hide-scrollbars", "about:blank",
        ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.ws = None
        self._id = 0
        deadline = time.time() + 25
        while time.time() < deadline:
            try:
                _get(f"http://127.0.0.1:{self.port}/json/version")
                break
            except Exception:
                time.sleep(0.2)
        else:
            raise RuntimeError("Chrome не поднял порт отладки")

    def connect(self, url: str):
        import websockets

        target = None
        for _ in range(40):
            for t in _get(f"http://127.0.0.1:{self.port}/json/list"):
                if t.get("type") == "page":
                    target = t
                    break
            if target:
                break
            time.sleep(0.2)
        if not target:
            raise RuntimeError("нет page-таргета")
        self.ws_url = target["webSocketDebuggerUrl"]

        async def _open():
            self.ws = await websockets.connect(self.ws_url, max_size=64 * 1024 * 1024)
            return self.ws

        self._loop = asyncio.new_event_loop()
        self._loop.run_until_complete(_open())
        self.send("Page.enable")
        self.send("Runtime.enable")
        if url and url != "about:blank":
            self.nav(url)

    def send(self, method: str, **params):
        self._id += 1
        payload = json.dumps({"id": self._id, "method": method, "params": params})

        async def _call():
            await self.ws.send(payload)
            while True:
                raw = await asyncio.wait_for(self.ws.recv(), timeout=60)
                msg = json.loads(raw)
                if msg.get("id") == self._id:
                    if "error" in msg:
                        raise RuntimeError(f"{method}: {msg['error']}")
                    return msg.get("result", {})

        return self._loop.run_until_complete(_call())

    def eval(self, expr: str, await_promise: bool = True):
        r = self.send("Runtime.evaluate", expression=expr, returnByValue=True,
                      awaitPromise=await_promise, userGesture=True)
        if "exceptionDetails" in r:
            d = r["exceptionDetails"]
            msg = (d.get("exception") or {}).get("description") or d.get("text") or "js error"
            raise RuntimeError(msg.split("\n")[0] + " :: " + expr[:160])
        return r.get("result", {}).get("value")

    def nav(self, url: str, wait: float = 0.6):
        self.send("Page.navigate", url=url)
        deadline = time.time() + 20
        while time.time() < deadline:
            try:
                if self.eval("document.readyState") == "complete":
                    break
            except Exception:
                pass
            time.sleep(0.15)
        time.sleep(wait)

    def metrics(self, width: int, height: int = 900, mobile: bool = False):
        self.send("Emulation.setDeviceMetricsOverride", width=width, height=height,
                  deviceScaleFactor=1, mobile=mobile)

    def reset_metrics(self):
        self.send("Emulation.clearDeviceMetricsOverride")

    def shot(self, path: str):
        data = self.send("Page.captureScreenshot", format="png").get("data")
        import base64
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        with open(path, "wb") as f:
            f.write(base64.b64decode(data))
        return path

    def close(self):
        try:
            if self.ws:
                self._loop.run_until_complete(self.ws.close())
        except Exception:
            pass
        try:
            self.proc.terminate()
            self.proc.wait(timeout=5)
        except Exception:
            try:
                self.proc.kill()
            except Exception:
                pass
        shutil.rmtree(self.profile, ignore_errors=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--url", default="about:blank")
    a = ap.parse_args()
    if a.self_test:
        c = Chrome()
        c.connect(a.url)
        title = c.eval("document.title")
        print("connected", title, c.eval("1+1"))
        c.metrics(375, 900, True)
        print("w", c.eval("window.innerWidth"))
        c.close()
        return 0
    c = Chrome()
    c.connect(a.url)
    print(c.eval("document.title"))
    c.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
