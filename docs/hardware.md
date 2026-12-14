# Hardware, USB modes and AT commands

## Identification

| | |
|---|---|
| Product | DTNO.1 **DT Watch 10**, internal code **C182**, board `A5S27GLY`, product string `C182T66` |
| SoC | Actions **ATS3085S** ("leopard" family, Cortex-M, Thumb-2) |
| OS | Zephyr RTOS, Glyphix UI framework (QuickJS apps), some native LVGL/C++ screens |
| Storage | ~3.7 GB eMMC: a FAT32 user partition (music, recordings) and a hidden FAT system partition `/1:` (apps, fonts, health data, settings files) |
| Firmware tested | **1.55.13** (`1.55.13.5513-R`) |
| Companion app | **Wear Pro** (`com.dtno1.WearPro`), Bluetooth protocol "FRK" (AA/55 framing), Wear Pro device type `devicePlan=10`, watch code `88120` |

## USB modes

The magnetic USB cable gives two modes, chosen on the watch screen when you plug it in:

- **Mass storage** (`10D6:B00B`): only the user partition appears as a removable disk (`/0:` inside the firmware).
- **Charge** (`10D6:B00A`): a USB CDC serial port appears, **2,000,000 baud**, accepting `AT+WRX=...` commands.
  No logs come out of it (logs go to a physical UART inside the watch).

### Reaching the hidden system partition

In Charge mode, with `tools/at.py` (replace COM4 with your port):

```sh
python tools/at.py COM4 1 "AT+WRX=always" "AT+WRX=realUpan" "AT+WRX=mass"
```

The watch reconnects as a USB disk that now also shows the system partition (apps in `gui/`, data in `data/`, ring tones in `ring/`).
This sequence was used many times without problems on the test watch. Reboot the watch to go back to normal.

## AT commands: be careful

Known `AT+WRX=` keywords found in the firmware: `always, realUpan, partUpan, mergeUpan, hideUpan, mass, showlog, dump, adfu, reboot, clearInfo, nvram, sleepData, ...`

| Command | Effect | Verdict |
|---|---|---|
| `always` | keep the serial link open, answers `OK` | safe |
| `realUpan` then `mass` | expose the whole disk (both partitions) over USB | safe (used often) |
| `reboot` | reboot | safe |
| **`partUpan`** | **repartitions and REFORMATS the storage**: user partition resized and emptied, system partition recreated almost empty (apps, fonts, `PKGS.DB`, health history gone) | **destructive, never use** |
| `hideUpan`, `mergeUpan`, `clearInfo`, `nvram` | change partitions or settings, not analysed | do not use |
| `sleepData` | test injector reading `/0:/<n>.txt`, not a dump | do not use |
| `adfu` | switches to the Actions ADFU flashing mode (vendor "Config Tool") | not needed here |

Rule of thumb: never send a command whose handler you have not disassembled first.

## Backups

Do this **before** any experiment:

1. Mass storage mode: copy everything from the USB disk.
2. Charge mode + `realUpan` + `mass` (see above): copy everything from both partitions, in particular `gui/` (apps, `PKGS.DB`), `data/` (health history, app data, `FILES/com.dtno1.app-store/`) and `res/`.
3. Ideally also a **raw, read-only** image of the whole disk while it is exposed in `realUpan` mode (for example `dd` on Linux, or any raw disk imaging tool on Windows run as administrator). A raw image is what allowed the full recovery after the `partUpan` accident: the old FAT system partition was still intact further on the disk and could be extracted, and the deleted MP3s could be carved back.

## Firmware updates

- The watch boots, then `ota_app_init` deletes `/1:/ota.bin` **before** the SD-card OTA backend starts, so dropping a file on the disk does **not** install anything.
- The working route is a normal Bluetooth OTA from Wear Pro (see [install-ota.md](install-ota.md)).
- The bootloader (`mbrec`) only checks the app header CRC and data checksum: no signature.
