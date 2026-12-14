# Reverse-engineering notes (app.bin 1.55.13)

Addresses are virtual (`app.bin` loaded at `0x10000000`, Thumb). They are only valid for firmware 1.55.13.
`tools/disrange.py app.bin <start> <end>` disassembles a range with literal strings; `tools/blscan.py app.bin <addr>...`
finds `bl`/`b.w` callers.

## Alarm

- User alarms: 5 × 8 bytes at RAM `0x3810ba28` (bits 0-6 repeat days, bits 14-19 minute, bits 20-24 hour, byte 5 bit 0 enabled).
- Minute tick `0x1003f3fc` calls `check_alarm(h, m, wday, &idx)` = `0x100eb3e0`, which opens **AlarmRemindScreen**.
- AlarmRemindScreen: vtable `0x1025330c`; `onCreate 0x100895a8` (starts a 30 s hrtimer `0x100e6c14(1, 0x7530)`),
  `onPause 0x10089628` (kills the 200 ms timer), `onDestroy 0x10089658`, `onKeyEvent 0x10088990` (side key → finish `0x101f1b96`),
  `onTouchEvent 0x100874cc` (types: 2 down, 1 up, 3 move, 0x54 back gesture).
- 200 ms UI timer `0x101e2d28`: every 7 ticks it restarts ring type 1 (sound + vibration series), which resets the
  vibration (constant intensity), and closes the screen after 30 000 ms.
- Ring function `0x100ef210`: type 1 = `alarm.act`, 2 `find.act`, 3 `callring`, 4 `siren.act`, 6-10 = `/1:/ring/{drain,gun,plam,dice,sword}.mp3`.
- Vibration motor PWM: handle at `0x38125bb0`, `pwm_set(handle, duty)` = `0x101f5a74`. Generic vibration repeat routine `0x100f13d0`.
- Backlight: `0x100ddf3c()` returns the backlight object, `turnonBacklight(obj, 1)` = `0x100de070`.
- Millisecond tick: `0x101f5504`. The stock alarm has no snooze.

The **vibration alarm** patch (`patches/alarm_ramp_screen.py`) replaces the timer block with a ramp that drives the PWM
directly, raises both 30 s limits to ~90 s and keeps the timer and backlight on in `onPause`.
The **long-press** patch (`patches/alarm_long_press.py`) replaces `onTouchEvent` with code placed in unused Zephyr shell
test handlers (`0x100abc84`); the press time is kept in free RAM `0x2ff68f8c`.

## Calls

Incoming call `0x100557cc` (BT HFP): vibration through `0x10040f52 → 0x100f13d0` if call mode `[0x38125444+0x59b] != 0`;
plays `/SD:A/callring.act` in a loop if mode == 2. `patches/call_silent.py` points the 4 literals that reference
that file (`0x10055560, 0x100558fc, 0x10055a80, 0x100ef408`) to `/1:/ring/drain.mp3`.

## Sleep tracking (for a future smart alarm)

- Accelerometer DA267 / mir3da "Mira algo"; event dispatcher `0x100b75ca` (1 step, 2 fall, 3 sleep, 8 raise, 10 shake).
- Live sleep state byte at `0x2ff68f88` (0xff = none). Confirmed against the watch's sleep screen:
  **0 awake, 1 light, 2 deep, 3 REM**.
- History file `/1:/data/his_sleep.hex`: records `[yy-2000, month, day, count]` then `count × [state, hour, min, 1]`.
- A smart alarm patch (ring up to 30 min early when not in deep sleep) was written and passed emulation tests but did
  not trigger on the watch. Not included; help welcome.

## Settings and USB

- Settings struct around `0x38125444`; USB mode byte at `+0x18` (getter `0x100efb44`, setter `0x100efb50`).
- Firmware OTA: `ota_app_init 0x10058678` deletes `/1:/ota.bin` at boot, before the SD-card OTA backend starts.
