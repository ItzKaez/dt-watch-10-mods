"""
Build a modded OTA for the DT Watch 10 (DTNO.1, C182/T66) from the OFFICIAL OTA V1.55.13.

This script only writes a file on your PC. It never talks to the watch.

    python build.py ota_official_V1_55_13.bin -o ota_mod.bin
    python build.py ota_official_V1_55_13.bin -o ota_mod.bin --no-calls --no-long-press

Mods (all enabled by default, each can be turned off):
  alarm        progressive VIBRATION-only alarm: no sound, intensity ramps up over 30 s, then
               irregular strong pulses until 90 s; screen stays on (patches/alarm_ramp_screen.py)
  calls        incoming calls vibrate only, the watch no longer plays a ringtone (patches/call_silent.py)
  long-press   the alarm only stops after holding a finger on the screen for 1.5 s (a short tap or swipe
               does nothing); the side button still stops it (patches/alarm_long_press.py)
  call-leave   during a call, swipe right to leave the call screen and use the watch; the call goes on
               on the phone (patches/call_leave.py)

Every patch first checks the exact original bytes it replaces and the script checks that no byte
outside the expected zones changed, so it refuses to run on any other firmware.

--version-code must be HIGHER than the package version already on the watch (official = 0x10000),
otherwise the watch may refuse the update. Bump it each time you install a new build.
"""
import argparse, hashlib, os, struct, sys, time, zlib
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import aota as m
from patches import alarm_ramp_screen as pa, call_silent as cs, alarm_long_press as st, call_leave as cl

B = m.BASE


def patch_alarm(a):
    """Progressive vibration alarm, ~90 s, screen kept on. Returns the modified ranges (file offsets)."""
    zones = []
    def put(addr, orig, new):
        o = addr - B
        assert bytes(a[o:o + len(orig)]) == orig, f'{addr:#x}: unexpected bytes {bytes(a[o:o+len(orig)]).hex()}'
        a[o:o + len(new)] = new
        zones.append((o, o + max(len(orig), len(new))))
    # 1) alarm ring type 1: "alarm.act" -> "/1:/ring/drain.mp3" (string already in the firmware, file absent on stock
    #    watches -> nothing plays). Safety net only: the patched alarm screen no longer starts the ring.
    put(0x100ef3d8, struct.pack('<I', 0x10293590), struct.pack('<I', 0x1029359a))
    # 2) AlarmRemindScreen close threshold 30 s -> ~90 s
    put(pa.THR_ADDR, pa.THR_ORIG, pa.assemble_threshold())
    # 2b) 30 s hrtimer started by AlarmRemindScreen::onCreate -> ~90 s
    put(0x100895ca, bytes.fromhex('47f23051'), pa.assemble_mov_r1_90s())
    # 2c) onPause (screen off) no longer kills the 200 ms timer
    put(0x1008964c, bytes.fromhex('59f150bb'), bytes.fromhex('704700bf'))
    # 2d) onPause: turn the backlight back on instead of logging
    put(pa.PAUSE_START, pa.PAUSE_ORIG, pa.assemble_pause())
    # 2e) small pwm(intensity) helper stored in onCreate's log call slot
    put(pa.HELP_START, pa.HELP_ORIG, pa.assemble_helper())
    # 3) 200 ms timer block: drive the vibration motor (ramp + pulses) instead of restarting the ringtone
    o0, o1 = pa.BLK_START - B, pa.BLK_END - B
    assert bytes(a[o0:o0 + 4]) == bytes.fromhex('0723d4f8'), a[o0:o0 + 4].hex()
    a[o0:o1] = pa.assemble_block()
    zones.append((o0, o1))
    return zones


def build(ota, mods, version_code, version_name):
    hdr, ents, tot = m.aota_parse(ota)
    assert m.aota_build(hdr, m.aota_parse(ota)[1], 0x200, tot) == ota, 'AOTA rebuild is not byte-identical'
    temp_c = {e[0]: e[1] for e in ents}['TEMP.bin']
    temp_raw = m.lzma_unpack(temp_c)
    assert m.lzma_pack(temp_raw, 0x40000) == temp_c, 'LZMA recompression is not byte-identical'
    ihdr, iens, itot = m.aota_parse(temp_raw)
    app = {e[0]: e[1] for e in iens}['app.bin']
    assert m.app_fix_sums(app) == app, 'app.bin checksum formula mismatch'

    a = bytearray(app)
    zones = [(0x1c, 0x24)]                                   # app header checksums
    if 'alarm' in mods: zones += patch_alarm(a)
    if 'calls' in mods: zones += cs.apply(a)
    if 'long-press' in mods: zones += st.apply(a)
    if 'call-leave' in mods: zones += cl.apply(a)
    app2 = m.app_fix_sums(bytes(a))
    diff = [i for i in range(len(app)) if app[i] != app2[i]]
    bad = [hex(B + i) for i in diff if not any(x0 <= i < x1 for x0, x1 in zones)]
    assert not bad, f'bytes changed outside the patch zones: {bad[:10]}'
    print(f'app.bin: {len(diff)} bytes changed ({", ".join(sorted(mods)) or "no mod"})')

    bump = (version_code, version_name)
    iens = [[n, app2 if n == 'app.bin' else d, off] for n, d, off in iens]
    temp_raw2 = m.aota_build(ihdr, iens, 0x200, itot, {'app.bin': (len(app2), len(app2), zlib.crc32(app2))}, bump)
    temp_c2 = m.lzma_pack(temp_raw2, 0x40000)
    ents = [[n, temp_c2 if n == 'TEMP.bin' else d, off] for n, d, off in ents]
    ota2 = m.aota_build(hdr, ents, 0x200, tot, {'TEMP.bin': (len(temp_c2), len(temp_c2), zlib.crc32(temp_c2))}, bump)
    # read back what we produced
    _, e2, _ = m.aota_parse(ota2)
    t2 = m.lzma_unpack({e[0]: e[1] for e in e2}['TEMP.bin'])
    _, ie2, _ = m.aota_parse(t2)
    assert {e[0]: e[1] for e in ie2}['app.bin'] == app2
    return ota2


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('official', help='official OTA V1.55.13 (see fetch_official.py)')
    p.add_argument('-o', '--out', default='ota_mod.bin')
    p.add_argument('--no-alarm', action='store_true')
    p.add_argument('--no-calls', action='store_true')
    p.add_argument('--no-long-press', action='store_true')
    p.add_argument('--no-call-leave', action='store_true')
    p.add_argument('--version-code', type=lambda s: int(s, 0), default=0x10001,
                   help='OTA package version, must be > the one installed (official 0x10000). Default 0x10001')
    p.add_argument('--version-name', default='1.00_' + time.strftime('%y%m%d%H%M'),
                   help='15 characters like the official "1.00_2505171200"')
    args = p.parse_args()

    ota = open(args.official, 'rb').read()
    h = hashlib.sha256(ota).hexdigest()
    if h != m.OFFICIAL_SHA256:
        sys.exit(f'Not the official V1.55.13 OTA (sha256 {h}). Refusing to patch an unknown firmware.')
    assert len(args.version_name) == 15, 'version name must be 15 characters, e.g. 1.00_2612142200'
    mods = {'alarm', 'calls', 'long-press', 'call-leave'}
    if args.no_alarm: mods.discard('alarm')
    if args.no_calls: mods.discard('calls')
    if args.no_long_press: mods.discard('long-press')
    if args.no_call_leave: mods.discard('call-leave')
    ota2 = build(ota, mods, args.version_code, args.version_name)
    open(args.out, 'wb').write(ota2)
    print(f'OK -> {args.out}  {len(ota2)} bytes  crc32 {zlib.crc32(ota2):#010x}  package version {args.version_code:#x}')


if __name__ == '__main__':
    main()
