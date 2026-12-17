---
name: sample-chopping
description: Analyze audio and turn it into samples - BPM/key/beat/transient/note analysis, stem extraction, one-shot drum kits, bass extraction, and chopping by equal, beat, transient, manual, phrase, or note methods. Use when slicing audio, extracting drum hits or bass, or getting timing and pitch data for sampling.
---

# Audio analysis + sample chopping

## Ground rules

- Keep originals untouched; write cuts to `samples/{drums,bass,melodic,vocals}/` as 48 kHz / 24-bit WAV. Work on copies when editing in SoundCraft.
- There is no `music analyze/sample` CLI yet; do not call the proposed names. Use `ffprobe`, `ffmpeg`, temporary `uv` env libraries, and SoundCraft commands.
- If analysis already exists (e.g. `scores/say-you-will-sheetsage2/` for the reference), read it before recomputing.

## Analyze

- Format/duration: `ffprobe -v error -show_entries stream=codec_name,sample_rate,channels,bits_per_sample:format=duration -of compact=p=0:nk=1 file.wav`
- Loudness/peak: `ffmpeg -hide_banner -i file.wav -af ebur128=peak=true -f null - 2>&1 | tail -30` (integrated LUFS, sample peak, true peak).
- Silence: `ffmpeg -hide_banner -i file.wav -af silencedetect=noise=-40dB:d=0.3 -f null - 2>&1 | grep silence`
- Tempo/beats/onsets/pitch with librosa in a temporary env:
  ```sh
  uv run --with librosa python - <<'PY'
  import librosa, json
  path = "reference/stems/other.wav"
  y, sr = librosa.load(path, sr=None, mono=True)
  tempo, beats = librosa.beat.beat_track(y=y, sr=sr)
  onsets = librosa.onset.onset_detect(y=y, sr=sr, units="time")
  # save tempo, beat/onset times, key/key-estimate result and method to analysis/<name>-*.json
  PY
  ```
- Audio -> MIDI: SoundCraft `edit.copy_audio_as_midi={track?, start?, end?}` for monophonic audio on the selected range (verify result), or Basic Pitch via a temporary uv env (`uv run --with basic-pitch basic-pitch <out-dir> <audio>`; check its `--help` first). Save MIDI in `analysis/` or `scores/`.
- Existing reference score: `scores/say-you-will-sheetsage2/` has `beat.lab`/`downbeat.lab` (times), `chord.lab`, `key.lab` (`Db:major`), `structure.lab`, `melody_instrumental.lab`/`.mid`, `chords.mid`, `score.abc`. Sheet tempo quarter=66 = half-time of project 134 BPM.

## Chopping methods

| Method | When | How |
|---|---|---|
| Equal slicing | quick pads/one-shots on unwritten audio | split duration into N equal pieces; sample-accurate ffmpeg loop |
| Beat slicing | loops that should stay on grid | derive from BPM; 16th = beat/4; at 134 BPM bar = 85970.149 samples, 16th = 5373.13 samples |
| Transient slicing | drum breaks / hits | detect onsets; cut just before each hit; add short fades |
| Manual chopping | musical phrasing / clean tails | use timestamps from listening/analysis; verify each boundary |
| Phrase chopping | 1-4 bar musical phrases | cut at downbeats/section markers |
| Note chopping | monophonic melody/bass | detect notes/pitches; cut per note or transcribe to MIDI |

- Sample-accurate ffmpeg cut (0.5 s chop example at 48 kHz, 24-bit, tiny fades):
  ```sh
  ffmpeg -y -i input.wav -af "atrim=start_sample=0:end_sample=24000,asetpts=PTS-STARTPTS,afade=t=in:st=0:d=0.003,afade=t=out:st=0.47:d=0.03" -ar 48000 -c:a pcm_s24le samples/melodic/other_chop_01.wav
  ```
- SoundCraft slicing commands (run on a copy and verify saved JSON; `$SC describe <id>` for full params):
  - `edit.separate_on_grid={tracks?, start?, end?}` - split at session grid (16th default).
  - `edit.separate_at_transients={sensitivity?: 0..1}` - split on transients.
  - `edit.separate={tracks?, at? | start?, end?}` - split at cursor/selection.
  - `edit.strip_silence={threshold_db?: -48, min_length_ms?: 50, pad_before_ms?: 5, pad_after_ms?: 20, mode?: "strip|extract|separate", ...}` - trim/keep/separate at silence.
  - `file.export_clips={dir, clips?, format?: "wav"}` - export separated clips; `clip.rename={clip?, name}` after inspecting ids.
  - `edit.heal={tracks?, start?, end?}` - rejoin a separation.
  - `clip.auto_rename` needs a Clip List selection and fails headless without one; prefer ffmpeg cuts for deterministic naming.
- In headless tests `edit.select` with a `tracks` filter still let `edit.separate_on_grid` cut all audio tracks; inspect clip counts and isolate/cut with ffmpeg if single-track precision matters.

## One-shot drum extraction

- Best source: `reference/stems/drums.wav` or a generated drum break. Separate on transients, then trim each hit to its tail without overlapping the next hit.
- Apply 1-5 ms fade-in and 20-100 ms fade-out to prevent clicks; keep sensible headroom, no clipping. Export as `samples/drums/kick_01.wav`, `snare_01.wav`, `hihat_closed_01.wav`, `clap_01.wav`, etc. (keep several variations for ghost notes).
- SoundCraft alternative: `edit.strip_silence` with `mode:"separate"`, then `file.export_clips`; verify count and durations. One-shots can later be loaded into the built-in Sampler (`mix.sampler_load`) per track/note range.

## Bass extraction

- Prefer `reference/stems/bass.wav` (isolated Demucs bass) over filtering a mix.
- Low-pass fallback:
  ```sh
  ffmpeg -y -i bass.wav -af "lowpass=f=140,asoftclip=type=tanh:threshold=0.7" -c:a pcm_s24le out.wav
  ```
  140 Hz cutoff leaves kick and other low content; this does not guarantee only bass. Verify by analysis/audition.
- For playable bass samples: find a clean sustained note, determine its root note/pitch (transcription/analysis), trim to one note, then map across MIDI range on a sampler or re-pitch (see `sample-flipping`). Record root note and length.

## Before moving on

- Chops are right length, non-overlapping or intentionally layered, click-free at boundaries, not clipping, same format. List output files and flag uncertain boundaries for producer audition.
