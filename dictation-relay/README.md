# Dictation relay

Tiny HTTPS endpoint used by the **Dictation** watch app (`apps/examples/dictation`).
The watch cannot upload multipart files (its JS runtime only has `fetch` with a text body), and the Groq / OpenAI
Whisper APIs need a multipart upload, so this relay receives the audio as base64 JSON and forwards it.

```
POST /api/transcrire   {"audio": "<base64>", "format": "opus" | "mp3" | "pcm", "langue": "fr"}
                       header X-Dictee-Token: <your token>      (if DICTEE_TOKEN is set)
-> {"ok": true, "texte": "..."}
```

## Audio formats from the watch

The firmware recorder (`media.createAudioRecord()`) only offers three formats, picked from the file extension,
with no bitrate setting:

| Format | What the watch writes | Size | Transcription |
|---|---|---|---|
| `opus` | raw Opus packets, *opus_demo* framing: 4-byte big-endian length, 4-byte final range, packet (SILK wideband, 20 ms, about 16 kbit/s) | ~2.4 KB/s | best usable option; the relay rewraps it into Ogg Opus (`lib/opus.js`) |
| `mp3` | MPEG-2 Layer III, 16 kHz mono, 16 kbit/s | ~2 KB/s | OK up close, poor when speaking fast or from a distance |
| `pcm` | raw signed 16-bit little-endian, 16 kHz mono | ~32 KB/s | best, but the watch reboots (out of memory) past about 3 s; the relay adds a WAV header |

Other findings: `file.read()` returns at most 4096 bytes per call, so the app reads the file in a loop; `fetch` rejects
(instead of resolving) on 4xx/5xx responses.

## Deploy on Vercel (free)

1. Create a Vercel project from this folder (`vercel deploy --prod` from `dictation-relay/`, or import the repo and set
   the root directory to `dictation-relay`).
2. In *Settings > Environment Variables* add:
   - `GROQ_API_KEY`: your key from https://console.groq.com (the relay uses Whisper large-v3 by default (`WHISPER_MODEL` to change it);
     the free plan is enough for personal dictation).
   - `DICTEE_TOKEN`: any long random string. It stops strangers from spending your Groq quota.
3. Redeploy so the variables are picked up, then build the watch app with your URL and token.

Never put the key or the token in the code or in a published `.pkg`.

## Why not a relay on your PC?

`relay_local.py` does the same thing with only the Python standard library, which is handy to test on your computer.
But on iPhone the watch's traffic goes through Wear Pro, and in our tests requests to a local network address never
arrived; a public HTTPS endpoint works anywhere (Wi-Fi or mobile data).
