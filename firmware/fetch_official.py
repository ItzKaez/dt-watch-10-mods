"""
Download the OFFICIAL DT Watch 10 OTA V1.55.13 from the vendor's own update server and check its SHA-256.
The official firmware is not redistributed in this repository: each user downloads it from the vendor.

    python fetch_official.py            -> ota_official_V1_55_13.bin

How the URL was found: the Wear Pro app asks
  GET https://dt1pro.wanruxia.com/xky-api/firmware/checkUpdate?devicePlan=10&number=88120
and the answer points to the file below. Please do not hammer that API (it rate-limits).
"""
import hashlib, sys, urllib.request
from aota import OFFICIAL_URL, OFFICIAL_SHA256

OUT = sys.argv[1] if len(sys.argv) > 1 else 'ota_official_V1_55_13.bin'
data = urllib.request.urlopen(OFFICIAL_URL, timeout=60).read()
h = hashlib.sha256(data).hexdigest()
if h != OFFICIAL_SHA256:
    sys.exit(f'SHA-256 mismatch ({h}): the server sent another file, do not use it.')
open(OUT, 'wb').write(data)
print(f'OK -> {OUT} ({len(data)} bytes, sha256 verified)')
