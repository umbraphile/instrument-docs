
import sys, time
sys.path.insert(0, r"C:/Users/osakadrift/Documents/моё/surrogates/instrument-docs/tools")
from cdp_1207 import Chrome
import base64, os
out = r"C:/Users/osakadrift/Documents/моё/surrogates/instrument-docs/out/night1207/n34"
os.makedirs(out, exist_ok=True)
pages = [("index", "/index.html"), ("ansys", "/products/ansys.html"), ("kicad", "/products/kicad.html"),
         ("knime", "/products/knime.html"), ("module", "/modules/ansys/fluent.html"), ("icons", "/icons/kicad.html")]
ch = Chrome()
ch.connect("http://127.0.0.1:8099/index.html")
for name, url in pages:
    ch.send("Emulation.setDeviceMetricsOverride", width=1440, height=1000, deviceScaleFactor=1, mobile=False)
    ch.nav("http://127.0.0.1:8099" + url, wait=1.0)
    data = ch.send("Page.captureScreenshot", format="png")
    b = base64.b64decode(data["data"])
    p = os.path.join(out, name + ".png")
    open(p, "wb").write(b)
    print(name, len(b))
ch.close()
