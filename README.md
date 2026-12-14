# DT Watch 10 mods

Custom firmware patches, an install method and an app SDK for the **DTNO.1 DT Watch 10**
(internal code C182 / T66, Actions ATS3085S SoC, Zephyr RTOS, Glyphix UI, companion app **Wear Pro**).

*Version française : [README.fr.md](README.fr.md)*

> [!CAUTION]
> **You can brick your watch or lose its data. Everything here is done at your own risk.**
>
> - This is unofficial reverse engineering, not supported by DTNO.1. Installing a modified firmware may void your warranty.
> - Only tested on **one** DT Watch 10 running firmware **1.55.13** (Wear Pro on iPhone). Other versions or look-alike watches are **not** supported. The build script refuses any file that is not the exact official 1.55.13 OTA.
> - **Never send random `AT+WRX=...` commands.** `AT+WRX=partUpan` silently **repartitions and reformats** the watch storage: music, videos and the hidden system partition (apps, fonts, health history) were wiped on the test watch and had to be recovered from a raw disk image. Also avoid `hideUpan`, `mergeUpan`, `clearInfo`, `nvram`, `sleepData`. See [docs/hardware.md](docs/hardware.md).
> - Before touching anything, back up both storage partitions (see [docs/hardware.md](docs/hardware.md#backups)).
> - The OTA install method uses a man-in-the-middle proxy on your own phone. Remove the proxy setting and the proxy certificate from your phone when you are done.

## What works

| Mod | What it does | Status |
|---|---|---|
| Vibration alarm | The alarm makes **no sound**. Vibration starts gently, ramps up over 30 s, then gives irregular strong pulses (so you don't get used to it) until 90 s. The screen stays on. | Daily use |
| Silent calls | Incoming calls only **vibrate**; the watch never plays a ringtone. | Daily use |
| Long-press stop | The alarm stops only after holding a finger on the screen for **1.5 s**; a brief touch or swipe does nothing. The side button still stops it. | Tested |
| Voice dictation | **Dictation** app: tap, speak up to 30 s, tap again; the text appears on the watch. Audio goes through Wear Pro to your own free relay (Vercel) and Whisper (Groq). See [dictation-relay/](dictation-relay/README.md). | Tested (≈95 % words right up close, ≈80 % fast and from a distance) |
| Talk to your AI agent | **Hermes** app: it listens as soon as it opens and sends by itself when you stop talking; the reply from your own [Hermes Agent](https://github.com/NousResearch/hermes-agent) (or any OpenAI-compatible API) scrolls on the watch and is **read aloud** (free neural voice), then it listens again. The conversation keeps its context. Same relay, routes `/api/hermes` and `/api/voix`. See [dictation-relay/](dictation-relay/README.md#talk-to-your-hermes-agent). | Tested (reply in 5 to 15 s) |
| Leave the call screen | During a phone call, **swipe right** to leave the call screen and use the watch normally (the call goes on). | Built, not yet tested on the watch |
| Custom apps | Write your own Glyphix apps (JS + a Python DSL for the screens) and install them with your own app ID. | Tested (counter, torch) |

Not done / not working yet: brightness and volume sliders in the control center (native code), a sleep-phase "smart alarm" (an attempt is described in [docs/firmware-notes.md](docs/firmware-notes.md) but it did not work).

## How it works (short version)

1. **Firmware.** The official OTA is an Actions `AOTA` container with LZMA-compressed partitions. `app.bin` (the Zephyr system image) is plain Thumb-2 code, protected only by checksums, **no signature**. `firmware/build.py` unpacks it, applies small assembly patches at known addresses, fixes every checksum and repacks it. Rebuilding without patches gives back the official file byte for byte.
2. **Install.** The watch only installs firmware sent by Wear Pro over Bluetooth. A [mitmproxy](https://mitmproxy.org) addon answers Wear Pro's "is there an update?" request with "yes, here", and serves your modded file. Wear Pro then flashes it like any official update. See [docs/install-ota.md](docs/install-ota.md).
3. **Apps.** Apps are Glyphix `.pkg` bundles: plain JavaScript (Vue/QuickApp-like) plus binary screen templates, which were fully decoded. `apps/` contains a package builder, a template compiler and an installer. See [docs/glyphix-apps.md](docs/glyphix-apps.md).

## Quick start (firmware)

```sh
pip install -r requirements.txt
cd firmware
python fetch_official.py                          # official OTA from the vendor server, SHA-256 checked
python build.py ota_official_V1_55_13.bin -o ota_mod.bin --version-code 0x10001
```

Options: `--no-alarm`, `--no-calls`, `--no-long-press`, `--no-call-leave`. Use a higher `--version-code` each time you install a new build.
Then follow [docs/install-ota.md](docs/install-ota.md).

**Going back to stock:** build with `--no-alarm --no-calls --no-long-press --no-call-leave` and a higher `--version-code` (official code, new package version: the watch may refuse a package older than the installed one) and install it the same way.

## Repository layout

```
firmware/         fetch_official.py, build.py, AOTA/LZMA/sdfs tools, patches/ (one file per mod)
ota-relay/        mitmproxy addon that serves your OTA to Wear Pro
apps/             Glyphix .pkg builder, screen template compiler (ui.py), installer, examples/ (counter, torch, dictation, hermes)
dictation-relay/  serverless relay (Vercel) between the Dictation / Hermes apps and Whisper (+ your agent), + a local test version
tools/            AT command sender, Thumb disassembly helpers
watch-files/      small silent MP3 (optional, see docs)
docs/             hardware, firmware format, install, apps, reverse-engineering notes
```

No official firmware, dump or backup is included: you download the official OTA yourself from the vendor's server.

## Contributing

Issues and pull requests are welcome, especially: other firmware versions (send the version and the SHA-256 of your OTA, not the file), the control-center sliders, more Glyphix components and style properties confirmed on a real watch.

## License

MIT for the code and docs in this repository. DTNO.1, Wear Pro, Actions and Glyphix are trademarks of their owners; this project is not affiliated with them.
