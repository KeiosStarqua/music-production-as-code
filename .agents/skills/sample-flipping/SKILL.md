---
name: sample-flipping
description: Transform chops and samples into new melodies - pitch shifting, time stretching, varispeed, reverse, resampling, harmonic/key matching, one-shot kits, and sample flip sequencing. Use when transposing samples to a key, changing speed or tempo, building flip variants, or sequencing chops into a new melody.
---

# Sample processing and flipping

## Concepts (do not conflate)

| Technique | Pitch | Tempo/length |
|---|---|---|
| Pitch shifting | changes | same length/time (when independent) |
| Time stretching | same | changes |
| Varispeed (tape) | changes | changes (same ratio) |
| Resampling | whatever you render | whatever you render |

Semitone ratio = `2^(n/12)`. Varispeed `+3 semitones` = `2^(3/12) = 1.189207` speed; 134 BPM becomes ~159.4 BPM; duration becomes 84.1% of original. Independent pitch shift does not change BPM.

## Commands (verified with local ffmpeg; rubberband filter available)

- Tape varispeed (`+3 st` example, 48 kHz source):
  ```sh
  ffmpeg -y -i in.wav -af "asetrate=48000*1.189207,aresample=48000" -c:a pcm_s24le out.wav
  ```
  Duration changes; resample restores 48 kHz output.
- Pitch shift preserving tempo:
  ```sh
  ffmpeg -y -i in.wav -af "rubberband=pitch=1.189207:tempo=1.0" -c:a pcm_s24le out.wav
  ```
  `pitch` is the scale factor = `2^(semitones/12)`.
- Time stretch preserving pitch: `ffmpeg -y -i in.wav -af "rubberband=tempo=1.25" -c:a pcm_s24le out.wav` (`tempo` > 1 is faster/shorter; `atempo` works for 0.5-2.0 per stage, chain for larger ratios).
- Combined pitch + tempo: set both `rubberband=pitch=<factor>:tempo=<factor>`.
- Reverse: `ffmpeg -y -i in.wav -af areverse -c:a pcm_s24le out.wav`.
- Resampling/lofi: process a chop (varispeed down, filter, saturate, bounce), then reload the rendered file as a new sample for further flips. Keep originals and record the transform.
- SoundCraft clip commands (test on a copy, inspect, `$SC describe <cmd>` for params):
  - `clip.conform_to_tempo={clips?, source_bpm?}` stretches audio to session tempo (first call records clip tempo).
  - `clip.elastic_properties={clips?, ratio?}` on Elastic Audio tracks gives pitch-preserving stretch; elsewhere varispeed.
  - `clip.remove_pitch_shift={clips?}` re-renders varispeed-stretched clips with pitch preserved.
  - `edit.tce_to_timeline={clip?, start?, end?}` stretches clip to fill timeline selection (pitch preserved).
  - `clip.quantize_to_grid={clips?}`, `clip.loop={clips?, count?, length?, fill?}`, `clip.gain={clips?, db}`.
  - `event.tempo={"bpm":134}` sets session tempo (new sessions default to 120).

## Harmonic matching / key

- Know source key and target key before transposing. Nearest semitone interval = `((target_root - source_root + 6) mod 12) - 6` (e.g. C -> C# = +1, C -> A = -3).
- Mode matters: transposition does not turn minor into major and does not guarantee chord/melody compatibility. Example: C minor -> C# minor is +1 semitone (pitch factor 1.059463).
- Pitch-shifting drums changes timbre; acceptable/desirable for lofi, but for clean drums prefer time alignment only.
- Validate processed sample by key analysis/transcription and by auditioning over the target progression; same key alone is not proof.
- Reference harmony: SheetSage2 found `Eb:min7 | Ab:7 | F:min7 | Bb:7` in Db major; project spec earlier noted `Db | Ab | Bbm | Gb`. Trust the audible result and verify before writing a new melody.

## Sample flip / sequencing

- Standardize a pad set (e.g. 8 or 16 chops `other_chop_01..16.wav`), then make several orders:
  - Original: `1 2 3 4 5 6 7 8`
  - Verse flip: `1 3 2 4 5 7 6 8`
  - Hook flip: `1 5 2 6 3 7 4 8` (or reverse groups/omit for space)
- Render each version separately so the user can audition and choose.
- Build the flip as audio clips on the SoundCraft timeline or as MIDI triggering sampler one-shots:
  - MIDI timing: 960 ticks/quarter; 16th = 240 ticks; 1 bar in 4/4 = 3840 ticks; at 134 BPM one bar = 85970.149 samples. Use `midi.new_clip` + `midi.note_add` (`pitch`, `start_ticks`, `length_ticks`, `velocity` 1-127).
  - Sampler: `mix.sampler_load={track?, path, params?}` loads a file into a track's built-in Sampler with root/key range params; for a multi-pad kit use separate tracks/pads or audio clips. Verify loaded source/root before programming.
- Keep chops on the target tempo grid and add fades to prevent clicks at chop boundaries. Produce 2-3 clearly named variants (e.g. `other_flip_a.wav`) rather than one.

## QA

- Check processed duration/BPM against the math (varispeed duration = original / speed); check start/end clicks and clipping; save variant bounces and report pitch shifts, speed, and chop order so the producer can choose.
