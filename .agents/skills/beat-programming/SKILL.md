---
name: beat-programming
description: Program drums and bass and arrange a sampled beat in SoundCraft - 16-step patterns, swing, velocity, ghost notes, fills, humanization, basslines, sections and markers. Use when building rhythm patterns, adding bass, or arranging intro/verse/hook/outro.
---

# Beat programming + arrangement

## Groove basics

- 16 steps per bar = 16th notes (`1 e & a 2 e & a ...`). Build kick/snare/hat/clap layers independently.
- Swing: delay offbeat 16ths slightly (e.g. 54-60% swing feel) or program off-grid start ticks; humanize with small timing offsets and velocity variation.
- Velocity: main hits 90-120, ghost notes 20-40, vary hats for motion.
- Fills: last beat of a 4- or 8-bar phrase; add ghost snare, tom run, open-hat chokes, drops.
- SoundCraft MIDI resolution: 960 ticks/quarter; 16th = 240 ticks; 1 bar = 3840 ticks; samples/bar = `48000*60/BPM*4` (134 BPM = 85970.149...). Current project: Db major, 134 BPM, 4/4.
- Pattern starting points (adapt, do not just copy):
  - Boom bap: kick on 1 + syncopated 2&/3, snare/clap on 2 and 4, swung hats, ghost snare.
  - Trap: rolling hats (16th with 32nd/64th rolls), snare/clap on 3, sparse kick; sub bass follows kick.
  - Bedroom pop / indie: soft kick 1/3 or syncopated, snare/clap 2/4, steady 8th/16th hats, shaker/percussion; leave space.
  - Lo-fi: lower velocities, slight swing/late hits, filtered/noisy layers; avoid sterile quantization.

## SoundCraft drum programming

- Built-in `drum_synth` note map (`AGENTS.md`): 35/36 kick, 37/39 clap, 38/40 snare, 42/44 closed hat, 46 open hat, 41/43 floor tom, 45 low tom, 47/48 mid tom, 50 high tom, 49/57 crash, 51/59 ride.
- Create instrument/drum tracks with `track.new` (`kind:"instrument"`, `instrument` id); check `$SC plugins` and `$SC describe track.new` for current ids. Program with `midi.new_clip` + `midi.note_add`; use `midi.note_edit`/`midi.note_delete` for fixes.
- Or place extracted one-shot audio clips on tracks (see `sample-chopping`). `clip.quantize_to_grid` quantizes clips; for MIDI adjust `start_ticks` manually for swing/humanization. Keep groove intentional and reproducible in the saved session.

## Bass

- Prefer `reference/stems/bass.wav` or bass one-shots (see `sample-chopping`). Low-pass fallback: 140 Hz + `asoftclip=type=tanh`, but filtering a mix leaks kick/other low content; prefer isolated stem.
- Lock bass to kick grid and chord roots. Reference SheetSage2 chords: `Eb:min7 | Ab:7 | F:min7 | Bb:7`; project spec earlier noted `Db | Ab | Bbm | Gb`. Verify against audio before writing.
- Options: play `subtractive_synth` bass via MIDI; or map one clean bass one-shot across keys with Sampler (`mix.sampler_load`) / re-pitch. Record root notes and sample ranges. Watch low-end buildup with kick during mixing.

## Arrangement

- Build sections with distinct density: Intro (chops/pad), Verse (drums + bass, restrained), Hook/Chorus (full layers, flip/lead, drop-outs), Bridge/Breakdown (strip to one element), Outro (fade/remove elements).
- Work in 4/8-bar phrases and vary every 4-8 bars (fill, chop switch, add/remove layer, filter sweep) so the beat is not a 1-bar loop.
- Mark sections: `markers.add={name, at?|start?, end?, kind?: "marker"|"selection"}`. Existing session markers: Intro 0, Verse 171940, Chorus 687761, Outro 1203582 (134 BPM bar = 85970.149 samples; these are bars 1, 3, 9, 15 rounded). Use as convention, verify before editing.
- Example 16-bar bedroom beat layout (repo notes): Intro bars 1-2, Verse bars 3-8, Chorus bars 9-14, Outro bars 15-16; reveal the main flip in chorus, keep verse simpler; transitions via fills/reverse sweeps/risers rendered from chops.

## Verify

- Inspect tracks/clips/mute/solo state/markers after edits; bounce full and section checks; run `session.audio_health={}`. Let the producer audition and choose variants.
