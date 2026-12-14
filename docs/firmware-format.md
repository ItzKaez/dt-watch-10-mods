# Firmware format (official OTA 1.55.13)

Official file: `ota_A5S27GLY_C182_T66-2025-05-17-12-00_V1_55_13.bin`, 2,788,352 bytes,
SHA-256 `f7bb3ab4094b8c9f2a4b70af2c7a6164b23d6ca856c029321ee57d70c8052ba7`
(download with `firmware/fetch_official.py`).

## Structure

```
OTA file                 AOTA container: ota.xml + 5 partitions
├─ TEMP.bin   (LZMA)     another AOTA container
│   ├─ app.bin           Zephyr system image, ACTHHTCA header, plain Thumb-2 code, loaded at 0x10000000
│   └─ sdfs.bin          small resource filesystem (alarm.act ...)
├─ sdfs_a.bin (LZMA)     resources (sdfs)
├─ sdfs_k.bin (LZMA)     resources (sdfs)
├─ mbrec.bin  (LZMA)     bootloader (ACTHHTCA)
└─ param.bin  (LZMA)     partition table (ACPT)
```

Tools: `extract_aota.py <ota> <dir>`, `unpack_lzma_blocks.py <dir>/*.bin`, `sdfs_tool.py list|extract <sdfs> [dir]`.

## AOTA container

- `0x000` magic `AOTA`; `+0x04` = crc32(bytes 0x008..0x3ff); `+0x14` = total length; `+0x18` = crc32(bytes 0x400..end).
- `0x200`: table of 32-byte entries: name[16], offset u32, size u32, 0, crc32(data). First entry is `ota.xml`.
- `ota.xml` lists each file with `file_size`, `orig_size`, `checksum` (crc32 of the stored data) and the package
  `version_code` (official `0x10000`) / `version_name` (`1.00_2505171200`). The watch wants a higher `version_code`
  to accept a new package.
- Data is aligned to 0x200.

## LZMA block chains

A partition `.bin` is a chain of blocks: `'LZMA'`, header size (16), compressed size, raw size, then a standard
**XZ** stream (LZMA2 preset 6, dict 8 MiB, CRC64). Block size 0x8000 for sdfs, 0x40000 for TEMP.
Python's `lzma` module with these settings reproduces the official blocks byte for byte.

## app.bin (ACTHHTCA)

- `+0x18` = code size; `+0x1c` = `~sum32(words of [0x200, 0x200+size))`; `+0x20` = `~sum32(the 128 header words, with word 8 set to 0)`.
- Load address `0x10000000`, Thumb-2. Strings are plain text, so finding functions by their log strings works well.
- No signature anywhere: the bootloader only checks these sums and CRCs.

## sdfs

Header `sdfs.bin`, u32 count at `+0x0c`, total at `+0x10`; 32-byte entries from `0x20`: name[12], offset, size, ..., checksum.
`.act` files are Actions audio (seem XOR-obfuscated).

## Rebuilding

`firmware/aota.py` implements all of the above. `firmware/build.py` asserts that rebuilding the untouched official file
gives it back **byte for byte** before applying any patch, and that no byte outside the declared patch zones changed.
