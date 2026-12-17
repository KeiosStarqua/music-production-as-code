---
name: mix-master
description: Mix and master a SoundCraft beat - EQ, compression, saturation, chorus, delay/reverb sends, gain staging, limiting, loudness/peak checks, and final bounce. Use when balancing levels, adding inserts or sends, or rendering and verifying a final master.
---

# Mixing and mastering (SoundCraft)

## Rules

- Mix after arrangement is stable; keep a pre-mix copy (`cp session.scraft ...` or save to a new path). Never overwrite an approved bounce; write new file names.
- Verify with bounces and report measured `lufs`, `peak_db`, `true_peak_db`; do not claim it sounds good without the producer's ears.
- Read `soundcraft-session` for CLI save/verify mechanics. Existing project conventions (`AGENTS.md`): track inserts `eq_7band`, `compressor`, `saturator`, `chorus`, `mod_delay`; `Verb` aux bus with `plate_reverb` 100% wet; master chain `eq_7band` -> `maximizer` with ceiling about -0.8 dB. Use built-in plugin ids from `$SC plugins` and verify params with `$SC describe mix.insert`.

## Mix workflow

1. Gain staging: set track levels so chains/buses have headroom; avoid clipping before limiters. `mix.volume={tracks?, db}` or `mix.volume={tracks?, delta_db}`.
2. Clean up first: high-pass/rumble cut and subtractive EQ (`eq_7band`) on non-bass tracks; carve low end so kick and bass do not fight (watch ~100-140 Hz); keep kick/bass centered; pan supporting elements with `mix.pan={tracks?, pan: -1..1}`.
3. Dynamics/tone: light compression to control peaks/glue; saturation for warmth/edge; bypass inserts to compare. `mix.insert={track?, slot?, plugin: id, params?: {...}}`, `mix.insert_params={track?, slot?, params}`, `mix.insert_bypass`.
4. Space: use send/return, not reverb inserted on every track:
   - `mix.new_bus={"name":"Verb"}`
   - `track.new={"kind":"aux"}` then `track.input={"tracks":["Verb"],"input":"Verb"}`
   - `mix.insert={"track":"Verb","plugin":"plate_reverb","params":{"mix":100}}`
   - `mix.send={"track":"Keys","bus":"Verb","level_db":-12}` (slot optional; default level is silent -144 until set)
   - delay via `mod_delay` insert/send; keep wet/dry intentional.
5. Check in context: bounce full/section and read LUFS/peak; run `session.audio_health={}` to catch missing files/bad clip bounds.

## Master + bounce

- Master chain convention: `eq_7band` -> `maximizer`; conservative loudness for this project (last verified reference bounce: -16.5 LUFS, peak -0.87 dBFS, ceiling -0.8 dB in AGENTS). Do not blindly push loudness; check reported `true_peak_db` for clipping.
- Bounce via CLI: add `--bounce /tmp/opencode/<name>.wav` (optional `--start`/`--end`) to `$SC run ...`, or command `file.bounce_mix={path, format?: "wav", bit_depth?: 24, start?, end?}`. Bounce report includes bytes/lufs/peak_db/true_peak_db/seconds.
- Stem bounces: `file.bounce_stems={dir, format?: "wav", bit_depth?: 24, start?, end?, ...}`.
- Run long bounces under `hc run --bg --name sc-<slug> --cwd <repo> ...`, then `hc wait`; kill/remove terminal after.
- Final verification: inspect saved session, `session.audio_health` healthy, bounce report numbers, no command errors. Keep the `Audio Files/` folder beside the `.scraft`. Deliverables: editable `.scraft` + stereo `.wav` bounce (plus variants if choosing).
- Report paths and measured numbers; leave the artistic choice among variants to the producer; commit/push per repo rules when verified.
