# Writing Glyphix apps

The watch UI runs **Glyphix** apps: `.pkg` bundles with plain JavaScript (QuickJS, Vue/QuickApp-like) and binary,
pre-compiled screen templates. No SDK is public; everything below was decoded from the stock apps and the firmware.

## Quick start

```sh
cd apps/examples/counter
python build.py                                   # -> com.example.counter.pkg + icon.png
# expose the system partition (docs/hardware.md), say it is drive F:
set WATCH_SYS=F:
python ../../installer.py com.example.counter.pkg icon.png
# remove: python ../../installer.py --remove com.example.counter
```

Then reboot the watch. Examples: `examples/counter` (events, binding, if/else, for, vibration), `examples/torch` (brightness).

## Install rules (all three are needed)

1. The `.pkg` in **both** `/gui/pkgs/<appid>.pkg` and `/gui/apps/<appid>.pkg` (at boot, `pkgs` is restored from `apps`).
2. An entry in `/gui/pkgs/PKGS.DB` (JSON): `"<appid>": {"path": "/gui/pkgs/<appid>.pkg", "uri": "pkg://<appid>"}`.
3. A launcher icon file `/data/FILES/com.dtno1.app-store/ICON/<appid>.jpg`. Without it the vendor launcher **uninstalls**
   the app at every boot (log: `package changed: <appid>, false`). Despite the extension it is not a JPEG:
   16-byte header + 256-colour BGRA palette + 92×92 8-bit pixels (`glyphix_pkg.store_icon`).

`installer.py` does all three. The manifest must name its entry page explicitly (`entry='Opening'`).
Apps run in a 320 × 384 px area; the screen corners are rounded, so keep ~10-16 dp margins (`ui.Screen` does it).

## .pkg container

`'CR\0\0'`, u32 file count, 24 zero bytes, then a table of 16-byte entries `fnv1a32(relative path), offset, size, 0`
sorted by hash, then the data. No checksum, no signature.

Files: `manifest.json` (binary), `app.js`, `pages/<dir>/<Page>.js` (plain JS), the compiled template of each page
(stored under the hash of its page path), `i18n/default` and `i18n/<locale>` (u16 count + length-prefixed key/value
strings), images in **PGF** format, MP3 sounds.

## Manifest (binary)

`ae b5 68 01`, `00000000`, `01 00 02 01`, u32 flags (0x16 works), then length-prefixed strings: appid, `0000`, version,
icon path; a block of names per locale (`''` and `zh-CN`); a block with the entry page name and the page list
`[flags (0xc0 = launch page), name, path]`; trailer `01 00 00 00 00 00 00`. See `glyphix_pkg.manifest`.

## Screens (templates, magic `42 b7`)

Fully decoded: `tpl_parse.py` reads all stock templates to the last byte and `tpl_build.py` writes them back byte-identical.
`ui.py` is a small Python DSL that compiles a tree to a template:

```python
E('Div', {'click': ev('this.onTap')}, style=dict(width=PCT(100), backgroundColor=0xff000000), kids=[
    E('Text', style=dict(color=0xffffffff, fontSize=DP(20)), kids=[T(expr('this.count'))]),
    E('Text', if_='this.count >= 10', kids=[T('Bravo')]),
    E('Text', for_=('this.list', 'item'), kids=[T(expr('item'))]),
])
```

Layout: order is header, imports, page script name, style rules, style lists, string table, node tree.
Values in the string table start with a type byte: literal, expression (`{{ }}`), event handler.
Directives (`if`, `elif`, `else`, `for`) are attributes with an empty name.

Lengths are u32 with a 4-bit unit: **2 = dp × 100** (screen ≈ 212 dp wide, 1 dp ≈ 1.51 px), **3 = % × 100** of the parent,
5 = em × 100 (1 em ≈ 24 dp). Confirmed style roles: backgroundColor (ARGB), color, width, height, fontSize, margin,
padding, borderRadius, alignItems / justifyContent (4 = center), textAlign (0x44 = centered), flexDirection.
The other role numbers in `ui.ROLE` follow an alphabetical hypothesis and still need testing on a watch.

Elements seen in stock apps: Div, Text, Span, Image, Button, Switch, Slider, Progress, ProgressArc, Scroll, Stack, Swiper,
TextField, Marquee, Qrcode, Block.

## PGF images

Header 0x2a bytes (`PGF\0`, at `0x1c`: width, height, stride, format; at `0x24`: palette count, data size), then 8-bit
indexed pixels (stride aligned to 16), then the BGRA palette. Format 6 is supported by `pgf.py` (to PNG) and
`glyphix_pkg.pgf_indexed` (from pixels).

## JavaScript modules

Found in the firmware: `@system.router, storage, vibrate, brightness, media, audiokit, canvas, file, fetch, request,
notification, calendar, battery, device, compass, geolocation, network, package, prompt, websocketfactory`...
No accelerometer module. Pages use `export default { data: {...}, onInit(), onShow(), onDestroy(), myHandler() {} }`
and `this.x` bindings; `console.info` goes to `/1:/logs/gx.log`, which is very handy for debugging.
