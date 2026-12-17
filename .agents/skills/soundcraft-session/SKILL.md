---
name: soundcraft-session
description: Operate SoundCraft .scraft sessions from the headless CLI in this repo - inspect, edit tracks and clips, add MIDI, import audio, set tempo/markers, bounce and verify audio health. Use before any SoundCraft session edit or render, or when troubleshooting CLI save/bounce behavior.
---

# SoundCraft session workflow

## CLI

- Headless binary (not on PATH):
  `SC=/nix/store/mh2wxyilkijlyh8ii7m7wxcs423s4skp-soundcraft-0.21.0-extracted/usr/bin/soundcraft-cli`
- Discover commands: `$SC commands --json`, `$SC describe <command-id>`, `$SC plugins`.
- Run pattern:
  ```sh
  $SC run --in soundcraft/<x>.scraft --inspect --compact \
    --cmd 'ID={"param":"value"}' \
    --save /tmp/opencode/out.scraft
  ```
  - `--inspect` is required with `--cmd`; `--compact` keeps JSON one-line.
  - `--save` to another path; saving over the `--in` session requires `--in-place`.
  - Bounce: add `--bounce /tmp/opencode/out.wav` (optional `--start`/`--end`), or `--cmd 'file.bounce_mix={"path":"..."}'`. Bounce output is a JSON line with bytes/lufs/peak_db/true_peak_db/seconds.
  - Each command prints one JSON line, then final session JSON if `--inspect`. If a command errors (e.g. unavailable command), the save is skipped; check exit code and output.
- Long jobs/bounces: `hc run --bg --name sc-<slug> --cwd <repo> bash -lc "<cmd>"`, then `hc wait <t>`, `hc read`, and `hc kill`/`hc rm` the terminal when done.
- Script files: `$SC script file.sc` takes one `ID JSON` per line (no `=`); useful for larger edits.

## Editing basics

- Inspect first and keep backups: `cp soundcraft/<x>.scraft /tmp/opencode/<x>.backup.scraft`, or work to a new path until verified.
- Inspect: `track.inspect={track: id|name}`, `clip.inspect={clip: id}`, or read the `.scraft` directly (plain JSON: `tracks`, `sources`, `busses`, `markers`, `groups`, `tempo`, `key_signatures`, `edit`).
- `session.new={name?, sample_rate?: 48000, bit_depth?: 24, template?: "blank|demo"}` defaults to **120 BPM**; always follow with `event.tempo={"bpm":134}` for this project.
- Timing: 960 ticks/quarter; 240 ticks/16th; 3840 ticks/bar in 4/4; bar samples = `48000*60/BPM*4` (134 BPM = 85970.149...). Key signature is stored in `key_signatures` (e.g. `[[0,"Db major"]]`); `session.inspect` summary can hide key/plugin params.
- Import audio: `file.import_audio={"paths":[...],"new_tracks":true}` (or `path`, `track?`, `at?`). Files are copied into `Audio Files/` next to the saved session; keep that folder with the `.scraft` (`Audio Files/` is gitignored).
- MIDI: `midi.new_clip={track, start?, end?|length?}`, `midi.note_add={clip, pitch, start_ticks, length_ticks?, velocity?}`.
- Markers: `markers.add={name, at?|start?, end?, kind?: "marker"|"selection"}`, `markers.edit`, `markers.delete`.
- Mix: `mix.mute={tracks?, value?}`, `mix.solo`, `mix.volume={tracks?, db}`, `mix.pan`, `mix.insert={track?, slot?, plugin, params?}`, `mix.send={track?, bus, level_db?}`, `mix.new_bus={name}`; route aux with `track.input={tracks?, input}`.
- Clip commands include `edit.select`, `edit.separate_on_grid`, `edit.separate_at_transients`, `edit.strip_silence`, `edit.heal`, `edit.undo`, `clip.rename`, `clip.gain`, `clip.loop`, `clip.quantize_to_grid`, `file.export_clips`, `file.bounce_stems`. Always `$SC describe <id>` before using unfamiliar params.

## Gotchas learned here

- `edit.select` with `tracks` by name/ID did not restrict edits in headless tests: `edit.separate_on_grid` cut all audio tracks in the selection range. Verify resulting clip counts; isolate with ffmpeg when single-track precision matters.
- `clip.auto_rename` fails headless with "not available: select a clip in the Clip List" when no clip is selected in the Clip List. Rename by inspected clip id with `clip.rename` or use ffmpeg naming.
- `session.inspect` summary vs saved JSON: inspect output may omit key signatures/plugin params; read saved JSON or `track.inspect`.
- Bounce reports are the verification: check `lufs`, `peak_db`, `true_peak_db`, `seconds`, and `session.audio_health={}` (`healthy:true`, issue count 0). Full-reference bounce previously: -16.54 LUFS, peak -0.87 dBFS.
- Read `.scraft` before editing; preserve unrelated user changes; keep backups (`Backups/` is gitignored).

## Current `soundcraft/say-you-will.scraft` (2026-12-17; verify live)

- 48 kHz, Int24, stereo; tempo 134 BPM, 4/4, key Db major; length 9204480 samples = 191.76 s.
- Tracks: `Ref Drums` (id 23), `Ref Bass` (id 26), `Ref Other` (id 29), `Master 1` (id 10). Original 16-bar instrument tracks and `Ref Vocals` were removed; the three reference stems are unmuted. Groups `Reference Stems` (id 34) and `Group 2` (id 35) both list 23/26/29. Sources include vocals.wav even though no track uses it.
- Markers: Intro 0, Verse 171940, Chorus 687761, Outro 1203582.
- Existing `soundcraft/say-you-will.wav` and `Backups/` are gitignored; don't overwrite them unless asked. Verify with `$SC run --in soundcraft/say-you-will.scraft --inspect --compact --cmd 'session.audio_health={}'`.

## Before finishing

- Inspect saved session, run `session.audio_health={}`, bounce a test/export file and check numbers/no errors. Update `AGENTS.md` if you learn a reusable engine fact. Commit/push per repo instructions.
