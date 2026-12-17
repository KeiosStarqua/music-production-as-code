# say-you-will — project notes for agents

Indie x bedroom pop beat for the song **"Say You Will"**, made with **SoundCraft 0.21.0**.

**Rule: make the music in this repo.** Any music/beat work for this project happens here
(edit the session, bounce here, update notes/files in this repo) — not in another folder.

## Agent skills

Reusable project skills live in `.agents/skills/<name>/SKILL.md` (discovered by OpenCode/Codex):

- `vibe-sampling` — overall sampling workflow/router
- `music-crate-digging` — AI source generation, crate digging, stem separation
- `sample-chopping` — audio analysis, one-shots, chopping, bass extraction
- `sample-flipping` — pitch/tempo/resampling, key matching, flip sequencing
- `beat-programming` — drums, bass, arrangement
- `mix-master` — mixing, mastering, bounce checks
- `soundcraft-session` — SoundCraft CLI/session editing/output

Load the relevant skill before doing that part of the work. The `music ...` command sketch from the
sampling notes is not implemented; use `ffmpeg`, temporary `uv` envs, and `soundcraft-cli`.

## Notes index

- `vibe-sampling-2026-12-17-15-19-23/NOTES.md` — Ardour session rebuilt from the reference
  sample chops: tracks/regions, section markers, rebuild and `ardour9-export` verification
  commands, audio-file/git state, and Ardour XML/superclock gotchas.
- `samples/ref/README.md` — reusable reference chop library (`samples/ref/manifest.json`):
  grid, layout, reconstruction and reuse.
- `analysis/ref-grid.json` — 134 BPM grid fit (offset 0.119 s) and SheetSage2
  section/chord analysis for the reference beat.

## Layout

- `.agents/skills/` — reusable agent skills (see above)
- `samples/ref/` — reference chop samples + manifest/README (see Notes index)
- `vibe-sampling-2026-12-17-15-19-23/` — Ardour session rebuilt from those samples; see
  `vibe-sampling-2026-12-17-15-19-23/NOTES.md`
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

## Mozart AI API (song generation)

Docs read 2026-12-17: https://mozartai.com/llms.txt, `/developers/docs/setup`, `/reference`.
MCP server: `https://api.mozartai.com/mcp` (OAuth sign-in with a Mozart account). Added to
project `opencode.json` (OpenCode), Claude Code local config, and Codex global config.

- **REST**: base `https://api.mozartai.com/v1`, key from `MOZART_API_KEY` env var (`.env`
  fallback like the ACE scripts), header `Authorization: Bearer $MOZART_API_KEY`. Every write
  sends a fresh `idempotency-key` header.
- **Price**: `POST /v1/songs` costs **25 credits** and makes **2 songs** with Hans 2.0
  (`hans-2`, duration ≤ 300 s). `dry_run: true` (still needs an idempotency-key) returns the
  estimate and spends nothing. Wait with `POST /v1/jobs/wait` (`job_ids`, `until: "complete"`,
  `wait_seconds` ≤ 25) until `all_settled`; then `POST /v1/songs/{song_id}/download`
  (`{"format":"mp3"}`) or use job outputs. Errors use `{"error": {type, code, message, ...}}`;
  `INSUFFICIENT_CREDITS` / `PUBLIC_API_CREDITS_REQUIRED` are not retryable.
- **Script**: `scripts/mozart_generate.py --prompt "..." --dry-run` prices it first;
  `python3 scripts/mozart_generate.py --prompt "..." [--lyrics ...|--instrumental] [--title ...]
  [--duration-seconds N] [--format mp3] [--out-dir mozart]` submits, prints the job id, waits,
  and saves `mozart/<job_id>-1.mp3`, `-2.mp3`. Resume with `MOZART_JOB_ID=<job_id>` or retry an
  unresolved submission with `MOZART_IDEMPOTENCY_KEY=<key>` (same inputs, within 24 h).
  Test: `python3 scripts/test_mozart_generate.py`. **MCP connected** in OpenCode (user signed
  in: plan free, 60 credits, test_mode false on 2026-12-17); MCP cover `dry_run` on a 5 s
  reference upload quoted 27 credits, and no paid job was started. **Pending**: no
  `MOZART_API_KEY` in `.env` yet — REST dry-run and live test song not run; add key then run.
- **MCP capabilities (2026-12-17)**: no song-identification/fingerprint tool (cannot say what
  old song a clip is), no direct chord/key/pitch analysis. `audio_to_midi` converts a song or
  uploaded audio to MIDI notes (pitch/timing/duration), 16 credits/job regardless of length;
  upload with `create_upload_link(purpose="midi")` then PUT the file to `upload_url`, then
  `audio_to_midi(upload_id=...)` + `get_job`. `get_waveform` is loudness outline only;
  `separate_stems` splits stems; `create_cover` preserves melody but does not identify it.
- **MCP audio_to_midi BLOCKED as of 2026-12-17**: account has 60 credits but MCP is on the free
  plan; `audio_to_midi` returns `payment_required` / `PUBLIC_MCP_PLAN_REQUIRED` ("Making music
  over Mozart MCP needs Creator or above, or an API plan"). Upgrade:
  https://mozartai.com/app/developer/upgrade?entry=mcp . The
  `reference/stems/other.wav` upload (purpose `midi`) succeeded, the job was rejected, no job
  created and no credits charged. Do not retry before upgrading. Request kept: MIDI for the
  melody-bearing `samples/ref/other/*` clips. Existing local SheetSage2
  `melody.mid` / `melody_instrumental.mid` are still available; splitting them into 54
  per-sample MIDIs was offered but not done.

## Reference stems (2026-12-17)

- Reference beat `reference/[...].mp3` (191.7 s) was split locally with Demucs 4.1.0
  (`htdemucs`, GPU; temporary venv under `/tmp/opencode`, not persistent) into four stems:
  `reference/stems/{drums,bass,other,vocals}.wav` — 48 kHz / 24-bit stereo, 191.76 s.
- Imported into `soundcraft/say-you-will.scraft` as audio tracks named `Ref Drums`,
  `Ref Bass`, `Ref Other`, `Ref Vocals`. SoundCraft copied them to
  `soundcraft/Audio Files/*.wav`; keep that folder with the session. The timeline is now
  full-length 191.76 s (9204480 samples). Whole-session bounce check:
  −16.54 LUFS, peak −0.87 dBFS.
- Current state after commit `181ecf7`: the old 16-bar instrument tracks and `Ref Vocals`
  were removed; only `Ref Drums`, `Ref Bass`, `Ref Other` (unmuted) and `Master 1` remain
  over the full reference length. Groups `Reference Stems` and `Group 2` both list tracks
  23/26/29; verify live before editing.
- Reusable chops of all four stems live in `samples/ref/`: intro + 53 two-bar phrase
  samples per stem (bars 2–107, 134 BPM, grid offset 0.119 s), with
  `samples/ref/manifest.json` (`bars`, `section`, `chord`, file paths, PCM hashes) and
  `samples/ref/README.md`. WAVs are gitignored (211 MB locally). Rebuild/verify with
  `scripts/chop_reference_samples.py`: concatenating clips in manifest order reconstructs
  each source stem bit-exactly, and summing the four reconstructed stems reproduces the
  full mix (`renders/ref-reconstructed-from-samples.wav`). Grid analysis:
  `analysis/ref-grid.json`.
- Ardour session `vibe-sampling-2026-12-17-15-19-23/` is rebuilt from those samples:
  4 tracks (`Ref Drums`, `Ref Bass`, `Ref Other`, `Ref Vocals`), 54 regions each (intro +
  phrase_01..53) at exact sample positions, tempo 134 BPM, all unmuted, region fades off;
  sample WAVs copied into `interchange/<session>/audiofiles/` (gitignored). Rebuild with
  `python3 scripts/build_ardour_sample_session.py --manifest samples/ref/manifest.json
  --session-dir vibe-sampling-2026-12-17-15-19-23`. Verified with
  `ardour9-export -b 24`: exported audio is bit-identical (float sample comparison) to
  `renders/ref-reconstructed-from-samples.wav`, 191.76 s, mean −14.6 dB / peak −0.6 dB.
- Section range markers added (commit `d30a7f0`): Intro 0:00–0:31, Verse 1 0:31–1:28,
  Chorus 1 1:28–1:57, Verse 2 1:57–2:26, Chorus 2 2:26–2:54, Outro 2:54–3:11.76; flags
  `IsRangeMarker`, exact seconds at 48 kHz. Existing user marker `mark1` at 24.09 s kept.
- Mozart `separate_stems` cannot split this reference directly: it needs a library song
  (cover first) and bills 23 credits per started minute (92 credits for 191.7 s vs 60
  balance). So the split stayed local.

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
