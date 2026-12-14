# Installing a modded OTA through Wear Pro

Wear Pro asks the vendor server whether an update exists:

```
GET https://dt1pro.wanruxia.com/xky-api/firmware/checkUpdate?devicePlan=10&number=88120
```

The answer contains a version and a download URL. If we answer "a newer version exists, here is the file",
Wear Pro downloads our file and sends it to the watch over Bluetooth exactly like an official update.
`ota-relay/ota_relay.py` is a [mitmproxy](https://mitmproxy.org) addon that does this and lets every other request through.

Tested with Wear Pro on **iPhone**. Android should work the same way, but recent Android versions do not trust
user-installed certificates for apps by default, which may block this method.

> [!WARNING]
> While the proxy and its certificate are active, your phone's HTTPS traffic through that Wi-Fi goes through your PC.
> Only do this on your own phone and network, and **remove both** when you are done.

## Steps

1. **Build** your OTA: `python firmware/build.py ota_official_V1_55_13.bin -o ota_mod.bin --version-code 0x10001`
   (increase `--version-code` for every new install: `0x10002`, `0x10003`...).
2. **Start the relay** on the PC (same Wi-Fi as the phone):
   ```sh
   cd ota-relay
   set FW_FILE=..\firmware\ota_mod.bin      # Linux/macOS: export FW_FILE=../firmware/ota_mod.bin
   set FAKE_VER=V1.55.14                     # a NEW higher value each time: V1.55.15, V1.55.16...
   mitmdump -s ota_relay.py --listen-port 8080
   ```
   Allow port 8080 in your PC firewall for the local network only (and delete that rule afterwards).
3. **Phone**: Wi-Fi settings, manual HTTP proxy = your PC's local IP address, port 8080.
   Open `http://mitm.it` in the phone browser, install the mitmproxy certificate, and on iPhone also enable it in
   Settings, General, About, Certificate Trust Settings.
4. **Wear Pro**: open the firmware update screen of the watch. It should offer your `FAKE_VER`. Start the update,
   keep the phone close to the watch, wait for the watch to install and reboot (a few minutes).
   `ota-relay/ota_relay.log` shows the request and the file being served.
5. **Check** the mod (for example set an alarm two minutes ahead). Note: the watch keeps showing version 1.55.13,
   because only the OTA package version changes.
6. **Clean up**: stop mitmdump, remove the proxy from the phone's Wi-Fi settings, delete the mitmproxy profile/certificate
   from the phone, delete the firewall rule.

## Troubleshooting

- **Transfer stuck at 0 %**: happens when the same version is advertised twice, and sometimes even with official updates.
  Close Wear Pro, toggle the phone's Bluetooth off and on, reboot the watch, advertise a new `FAKE_VER`, try again.
- **Wear Pro says it is up to date**: the phone is not using the proxy, or the certificate is not trusted.
  Check `ota_relay.log` for a `checkUpdate` line.
- **The watch refuses the package**: use a higher `--version-code` than the last one you installed.

## Silent MP3 (optional)

The mods redirect the alarm and call ringtone to `/1:/ring/drain.mp3`, a path that already exists in the firmware's
ringtone list but whose file is absent on stock watches, so nothing plays. If you ever have a file with that name on
the system partition, replace it with `watch-files/ring/drain.mp3` (3 s of silence).
