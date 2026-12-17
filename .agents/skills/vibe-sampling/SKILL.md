---
name: vibe-sampling
description: Sample-based music production workflow ("Vibe Sampling") in this repo - turn reference audio, stems, or AI-generated sources into a new beat with SoundCraft. Use when starting or planning a beat/sample flip, or deciding the next production step across crate digging, chopping, flipping, drum/bass programming, arrangement, and mixing.
---

# Vibe Sampling

The user is the producer: the agent does the technical work, renders options, and lets the user choose by ear. The output is an editable SoundCraft session plus bounce, not a one-shot generated song.

## Pipeline

| Stage | Do | Skill |
|---|---|---|
| 1 Generate source | Mozart/ACE or local audio; confirm cost before paid calls | `music-crate-digging` |
| 2 Crate dig | Pick loops, phrases, hits worth sampling | `music-crate-digging` |
| 3 Extract | Stems, one-shots, bass, MIDI | `sample-chopping` |
| 4 Chop | 8/16 chops by equal, beat, transient, phrase, note | `sample-chopping` |
| 5 Process | Pitch, stretch, varispeed, reverse, filter | `sample-flipping` |
| 6 Flip | Reorder chops into new melody/hook variants | `sample-flipping` |
| 7 Program | Drums + bass patterns, groove, humanize | `beat-programming` |
| 8 Arrange | Intro/verse/hook/bridge/outro, layers, fills | `beat-programming` |
| 9 Vocals | Write lyrics, generate/record, separate stems | `music-crate-digging` + `sample-chopping` |
| 10 Mix/master | EQ, comp, saturation, reverb sends, limit, bounce | `mix-master` |

Load `soundcraft-session` before any SoundCraft CLI work.

## Repo conventions

- Never modify the original reference or an approved bounce without a backup/copy. Work on copies and give each beat/variant its own file, e.g. `soundcraft/<beat-name>.scraft` + `.wav`.
- Analysis JSON goes to `analysis/`; cuts/one-shots to `samples/{drums,bass,melodic,vocals}/`. Keep WAVs 48 kHz / 24-bit for SoundCraft. Source stems stay in `reference/stems/`.
- Naming: `kick_01.wav`, `snare_01.wav`, `hihat_closed_01.wav`, `bass_note_01.wav`, `other_chop_01.wav`.
- No `music analyze/sample/...` CLI exists in this repo yet; the design notes' proposed commands are not implemented. Use `ffmpeg`, temporary `uv` environments, and `soundcraft-cli`.
- Run long audio/bounce jobs via `hc run --bg ...`, then `hc wait`; kill/remove terminals when done.

## Current reference assets (verify before relying on them)

- `reference/stems/{drums,bass,other,vocals}.wav` — 48k/24-bit stereo, 191.76 s Demucs `htdemucs` split of the 134 BPM / Db major reference. The vocals stem is very quiet (reference is near-instrumental).
- `scores/say-you-will-sheetsage2/` — SheetSage2 lead sheet/analysis (`score.abc`, `melody.mid`, `chords.mid`, `*.lab`). Key Db major, detected chords `Eb:min7 | Ab:7 | F:min7 | Bb:7`, 194 instrumental notes; sheet tempo quarter=66 is half-time of project 134.
- `soundcraft/say-you-will.scraft` — working session: `Ref Drums`, `Ref Bass`, `Ref Other`, `Master 1`; reference stems unmuted; original 16-bar instrument tracks and `Ref Vocals` were removed.
- `scripts/mozart_generate.py`, `scripts/ace_generate.py`, `scripts/ace_transcribe.py`; see `music-crate-digging`.

## Creative loop

1. Inspect the source and current session; state what you will sample and why.
2. Make 2-3 distinct technical variants (flip order, processing, groove) and bounce them separately for audition. Do not pick the artistic winner for the user unless asked.
3. After the user chooses, integrate into the session, verify (`session.audio_health`, bounce readings), and commit/push per repo rules.
4. Licensing: `[FREE]` in a title does not grant unlimited sampling/distribution rights, and AI-generated audio has provider terms. Flag this before release.
