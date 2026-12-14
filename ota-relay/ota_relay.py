"""
mitmproxy addon: makes the Wear Pro app believe a firmware update exists for the DT Watch 10
(devicePlan=10, number=88120) and serves YOUR modded OTA file instead. The app then sends it
to the watch over Bluetooth like a normal update. Every other request passes through untouched.

    set FW_FILE=..\\firmware\\ota_mod.bin
    set FAKE_VER=V1.55.14
    mitmdump -s ota_relay.py --listen-port 8080

FW_FILE   OTA file to serve (required)
FAKE_VER  version advertised to the app, e.g. V1.55.14. Use a NEW, higher value for every install
          (re-advertising the same version can leave the transfer stuck at 0 %).
FAKE_VERNUM  numeric form, default derived from FAKE_VER (V1.55.14 -> 650014)
Log: ota_relay.log next to this file.
"""
import json, os, time, zlib
from mitmproxy import http

HERE = os.path.dirname(os.path.abspath(__file__))
FW_FILE = os.environ['FW_FILE']
FAKE_VER = os.environ.get('FAKE_VER', 'V1.55.14')
FAKE_VERNUM = int(os.environ.get('FAKE_VERNUM', 650000 + int(FAKE_VER.rsplit('.', 1)[-1])))
LOG = os.path.join(HERE, 'ota_relay.log')
WATCH_NUMBER = '88120'          # DT Watch 10 code reported over Bluetooth (firmware 1.55.13)


def log(msg):
    with open(LOG, 'a', encoding='utf-8') as f:
        f.write(time.strftime('%H:%M:%S ') + msg + '\n')


FW = open(FW_FILE, 'rb').read()
# a different URL per file, so the app never reuses an older cached download
FAKE_URL = f'https://assets2.dt1pro.cn/fw/mod/ota_C182_T66_mod_{zlib.crc32(FW):08x}.bin'
log(f'start: serving {os.path.basename(FW_FILE)} ({len(FW)} bytes, crc32 {zlib.crc32(FW):#010x}) as {FAKE_VER}')


def request(flow: http.HTTPFlow):
    if flow.request.pretty_url.split('?')[0] == FAKE_URL:
        flow.response = http.Response.make(200, FW, {'Content-Type': 'application/octet-stream',
                                                     'Content-Length': str(len(FW))})
        log(f'>>> modded firmware served ({len(FW)} bytes)')


def response(flow: http.HTTPFlow):
    r = flow.request
    if 'firmware/checkUpdate' not in r.path:
        return
    log(f'checkUpdate devicePlan={r.query.get("devicePlan")} number={r.query.get("number")}')
    if r.query.get('number') != WATCH_NUMBER:
        return
    try:
        body = json.loads(flow.response.text)
    except Exception:
        return
    data = body.get('data') or {}
    data.update({
        'id': data.get('id', 866), 'name': 'C182T66', 'version': FAKE_VER, 'versionNum': FAKE_VERNUM,
        'file': FAKE_URL, 'fileSize': len(FW), 'originFileName': f'ota_C182_T66_{FAKE_VER}_mod.bin',
        'forceUpdate': False, 'description': 'Custom firmware', 'devicePlan': 10, 'number': int(WATCH_NUMBER),
    })
    body.update({'code': 200, 'success': True, 'fail': False, 'data': data})
    flow.response.text = json.dumps(body, ensure_ascii=False)
    log('>>> checkUpdate answer replaced')
