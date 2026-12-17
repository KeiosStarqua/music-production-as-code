# say-you-will — project notes for agents

Indie x bedroom pop beat for the song **"Say You Will"**, made with **SoundCraft 0.21.0**.

**Rule: make the music in this repo.** Any music/beat work for this project happens here
(edit the session, bounce here, update notes/files in this repo) — not in another folder.

## Layout

- `soundcraft/` — SoundCraft session and bounce (the default engine)
- `muser/` — muser version (JSON project + bounce)
- `reference/` — reference audio:
  `[FREE] Indie x Bedroom Pop Type Beat - ＂say you will＂.mp3` (191.7 s)
- `scripts/` — ACE Music API helpers + local fake-API tests
- `scores/` — score transcriptions:
  - `scores/say-you-will-sheetsage2/` — SheetSage2 output for the reference beat
    (score.abc, MIDI, annotations, rendered sheet PDF/PNG + piano preview) — see its README
  - `scores/say-you-will/` — target output for `scripts/ace_transcribe.py` (not
    created yet; ACE account balance is $0)

## Deliverables

- `soundcraft/say-you-will.scraft` — editable SoundCraft session (JSON)
- `soundcraft/say-you-will.wav` — stereo bounce, 48 kHz / 24-bit, ~28.66 s
- `muser/say-you-will.muser.json` + `muser/say-you-will.muser.wav` — muser version

## Song spec

- Tempo: **134 BPM**, 4/4
- Key: **Db major** (5 flats: Db Eb F Gb Ab Bb C)
- Length: 16 bars
- Markers: Intro (bar 1), Verse (bar 3), Chorus (bar 9), Outro (bar 15)
- Progression (1 bar each, looped): `Db | Ab | Bbm | Gb`

## Tracks / signal flow

| Track | Source | Inserts | Notes |
|---|---|---|---|
| Drums | `drum_synth` | eq_7band → compressor → saturator | kick/snare/clap |
| Hats | `drum_synth` | eq_7band → saturator | closed/open hats, crash; send to Reverb |
| Bass | `subtractive_synth` | eq_7band → compressor → saturator | roots Db2/Ab2/Bb2/Gb2 |
| Keys | `subtractive_synth` | chorus → eq_7band → saturator | syncopated chord comp; send to Reverb |
| Pad | `subtractive_synth` | chorus → eq_7band | sustained triads; send to Reverb |
| Pluck | `subtractive_synth` | eq_7band → mod_delay → chorus | 8th-note arpeggio; send to Reverb |
| Lead | `subtractive_synth` | eq_7band → mod_delay → saturator | melody in chorus/outro; send to Reverb |
| Verb | aux track | plate_reverb (100% wet) | fed by bus `Verb` |
| Master 1 | master | eq_7band → maximizer | ceiling −0.8 dB |

Last bounce: −16.5 LUFS, peak −0.87 dBFS.

## SoundCraft workflow

The GUI launcher is `soundcraft` on PATH. The headless CLI is **not** on PATH; use:

```sh
SC=/nix/store/mh2wxyilkijlyh8ii7m7wxcs423s4skp-soundcraft-0.21.0-extracted/usr/bin/soundcraft-cli
```

Useful commands:

```sh
$SC commands --json          # all engine commands + params
$SC describe <command>       # one command's JSON schema
$SC plugins                  # built-in plugin ids
$SC run --in soundcraft/say-you-will.scraft --inspect --compact
$SC run --cmd 'session.new={"name":"X"}'
```

Script files (`$SC script file.sc`) take one `ID JSON` per line (no `=`).
`run --cmd` takes `ID=JSON`.

Edit + re-render (saving over the input needs `--in-place`), from the repo root:

```sh
$SC run --in soundcraft/say-you-will.scraft --in-place \
  --cmd 'mix.volume={"tracks":["Drums"],"db":-3}' \
  --save soundcraft/say-you-will.scraft \
  --bounce soundcraft/say-you-will.wav
```

### SoundCraft facts learned the hard way

- `session.new` defaults to 120 BPM — always set `event.tempo {"bpm":134}`.
- MIDI resolution is **960 ticks per quarter note** ⇒ 960/quarter, 240/16th, 3840 ticks/bar in 4/4.
- Clip `start`/`length` are in **samples**; note `start_ticks`/`length_ticks` are in ticks relative to the clip.
  At 134 BPM / 48 kHz one bar is `48000*60/134*4 = 85970.149...` samples (round when needed).
- In `midi.note_add`: pitch is a MIDI note number, velocity 1–127.
- `drum_synth` note map: 35/36 kick, 37/39 clap, 38/40 snare, 42/44 closed hat,
  46 open hat, 41/43 floor tom, 45 low tom, 47/48 mid tom, 50 high tom, 49/57 crash, 51/59 ride.
- Creating a master track (`kind:"master"`) always names it `Master 1`.
- Reverb aux setup: `mix.new_bus {"name":"Verb"}` → add `kind:"aux"` track →
  `track.input {"tracks":["Verb"],"input":"Verb"}` → `mix.insert` plate_reverb with `mix:100` →
  `mix.send {"track":"...","bus":"Verb","level_db":-12}`.
- `mix.insert` accepts `params`; `mix.insert_params` sets params after the fact.
- `session.inspect` does not show key signatures or plugin params in summary mode; `track.inspect`
  shows params and the saved `.scraft` file stores `key_signatures`.
- To bounce: `file.bounce_mix` or `$SC script/run --bounce out.wav`; bounce output reports
  LUFS, peak, and true peak.
- SoundCraft stores sessions as plain JSON (`.scraft`) and created a `.git` repo in this folder.

## ACE Music API (song generation + score transcription)

Docs: https://acemusic.ai/api-docs/ (Markdown pages: append `.md`, index at
https://acemusic.ai/api-docs/llms.txt; OpenAPI at `/api-docs/openapi.json`).
Base URL `https://api.acemusic.ai`, auth `Authorization: Bearer $ACE_API_KEY`.

- **Key**: `.env` in the repo root holds `ACE_API_KEY` and is gitignored. The scripts
  load `.env` from the **current directory**; already-exported env vars win. Never
  print or commit the key. Optional env: `ACE_API_BASE_URL`, `ACE_IDEMPOTENCY_KEY`,
  `ACE_TASK_ID`, `ACE_AUDIO_URL` (resume/reuse without re-uploading/re-submitting).
- **Billing — BLOCKED as of 2026-12-17**: account balance is **$0.00**. Live calls fail
  at the first paid step with `HTTP 402 insufficient_credit` and are **not charged**
  (`... this task costs $0.12/$0.01, available $0.00`). Top up in the AceMusic console
  before retrying. Prices: `acemusic1.0` song $0.12; transcription $0.10; audio upload
  $0.01 (transcribe = $0.11 total).
- **Workflow**: async. Upload audio (`POST /v1/uploads`, multipart field `file`; mp3/wav/
  flac/ogg/m4a, ≤64 MB, ≤480 s; link valid 7 days) → `POST /v1/tasks` with header
  `Idempotency-Key` → poll `GET /v1/tasks/{task_id}` every ~5 s until `succeeded` /
  `failed` → download result URLs (valid 7 days, no API key needed). Decide retry by
  `error.retryable`; reuse the same key + body after an interrupted submission; use a
  new key for a new task after a confirmed failure. Scripts have a 900 s wait limit.
- **Song generation**: `scripts/ace_generate.py --style "..." --lyrics $'[Verse]\n...' --out song.mp3`
  submits `{"capability":"song_generate","params":{"model":"acemusic1.0","caption":...,"lyrics":...,
  "formats":["mp3"]}}`; result MP3 is `result.songs[0].audio_url`. Test:
  `python3 scripts/test_ace_generate.py`.
- **Score transcription**: `scripts/ace_transcribe.py 'reference/…mp3' --out-dir scores/say-you-will`
  uploads then submits `{"capability":"score_transcribe","params":{"audio_url":url}}`.
  Saves `result.json`, `score.abc`, `melody.abc`, `melody.mid`, `full.mid` when present.
  Result fields: `bpm` (0 if <2 beats found), `beats`, `downbeats`, `chords[]` (`E:maj7`
  colon notation), `keys[]`, `structures[]`, `abc`/`abc_melody` (may be null), MIDI URLs.
  Test: `python3 scripts/test_ace_transcribe.py`. **Pending**: no score for the reference
  beat yet — upload failed with 402 at $0.00 balance; rerun after top-up.

## SheetSage2 (audio → lead sheet via Colab)

SheetSage2 (`m-a-p/SheetSage2`, 57M adapter over 2.5GB MERT-v2-FullSong) works via the
`colab` CLI with a T4 session (~65 s for the 191.7 s reference, peak 3.2 GB VRAM):

- Create session: `colab new -s sgpu --gpu T4`; upload audio with `colab upload -s sgpu <mp3> /content/reference.mp3`.
- On the VM, `snapshot_download("m-a-p/SheetSage2", local_dir="/content/SheetSage2")`
  and the MERT-v2 parent to `/content/MERT-v2-FullSong`; `pip install pretty_midi mido mir_eval`.
  Colab's Python 3.13 / torch 2.14 / transformers 5.24 work fine with the current repo code
  using `--dtype fp32` (T4 has no native BF16).
- Run `python infer.py /content/reference.mp3 --model /content/SheetSage2 --output /content/out --device cuda --dtype fp32`.
  Rendering: `python setup_render.py --with-deps` then `render.py --input /content/out --output /content/rendered --audio --score pdf,svg,png`.
- Outputs: `score.abc`, `transcription.mid`, `melody*.mid`, `chords.mid`, `events.json`,
  `*.lab`, `tokens.json`, `playback.json`; render adds PDF/SVG/PNG sheet music and `piano_mix.wav`.
- Always `colab stop -s sgpu` when done. Result for the reference lives in `scores/say-you-will-sheetsage2/`.

## Verification

After any change: inspect the session, re-bounce, and check the reported peak/LUFS and that no
commands failed. Manual listening in the SoundCraft app is still the final check.
