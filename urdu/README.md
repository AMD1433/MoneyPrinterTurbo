# Free Urdu videos with MoneyPrinterTurbo

This folder adds a free Urdu voice to MoneyPrinterTurbo. No paid API key is needed.

## 1. Start the Urdu voice server

It wraps the OmniVoice Urdu model (`mlwithabdullah/omnivoice-urdu-12000`, Apache-2.0) in an
OpenAI-compatible `/v1/audio/speech` endpoint on `127.0.0.1:4123`.

```bash
python -m venv .venv-urdu
.venv-urdu/bin/pip install omnivoice soundfile fastapi uvicorn
.venv-urdu/bin/python urdu/urdu_tts_server.py
```

Voices: `urdu_male`, `urdu_female`. On CPU a short Reel takes about 2–4 minutes; a GPU is much faster.

## 2. Point MoneyPrinterTurbo at it (`config.toml`)

```toml
subtitle_provider = "whisper"   # Urdu subtitles timed from the audio

[chatterbox]
base_url = "http://127.0.0.1:4123/v1"
api_key = ""
model_id = "omnivoice-urdu"
timeout = 900                   # seconds; the CPU voice can be slow
voices = ["urdu_male-Male", "urdu_female-Female"]
```

## 3. Urdu subtitles and music

- Fonts: `resource/fonts/NotoNastaliqUrdu.ttf` (Nastaliq) and `NotoNaskhArabic.ttf` (OFL licence).
- Music: copy `urdu/bgm/*.mp3` into `storage/bgm/`. `ambient_pad_calm.mp3` is a soft pad;
  `wind_soundscape.mp3` has no musical instruments. Both were generated for this project.

## Example

```bash
python cli.py --video-script "ایک دن یہ سانس رک جائے گی۔ ..." --video-language ur-PK \
  --video-source local --video-materials bg1.mp4,bg2.mp4 --video-aspect 9:16 \
  --voice-name "chatterbox:urdu_male-Male" \
  --bgm-type custom --bgm-file storage/bgm/ambient_pad_calm.mp3 --bgm-volume 0.25 \
  --font-name NotoNastaliqUrdu.ttf --font-size 72 --subtitle-position center
```

## Dua Reels (`urdu/dua_reel/`)

`make_dua_reel.py` builds a 9:16 Dua Reel from a JSON file: an Urdu hook, a qari's recitation with the
Arabic line being recited highlighted in gold, the Urdu translation line by line, a spoken reference, and a
closing line. Background music plays under the Urdu speech and fades out during the Quran recitation.

```bash
python urdu/dua_reel/make_dua_reel.py urdu/dua_reel/example_rabbana_atina.json
```

Recitations per ayah: `https://everyayah.com/data/Alafasy_128kbps/SSSAAA.mp3` (surah and ayah, 3 digits each).
Urdu lines come from `urdu/urdu_tts_server.py`. Add diacritics where the voice mispronounces a word
(for example `صَحِیح بُخاری`).
