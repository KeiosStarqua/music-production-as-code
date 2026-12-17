---
name: music-crate-digging
description: Find or generate source music for sampling - Mozart/ACE AI source generation, local stem separation with Demucs, and evaluating loops/phrases/one-shots. Use when the user wants new samples or source audio, asks to generate with Mozart or ACE, or needs to choose regions from a reference.
---

# Music crate digging (source generation + selection)

## Paid source generation - rules

- Read `AGENTS.md` for current credentials/balance first. Never spend credits without telling the user the cost and getting confirmation. Run a dry-run/estimate before submitting and report the job id after submitting.
- Mozart: OpenCode MCP server `mozart` (`https://api.mozartai.com/mcp`) exposes `whoami`, `get_credit_balance`, `get_limits`, `create_song`, `create_cover`, `separate_stems`, etc. Check balance/plan first. `create_song` = 25 credits for 2 songs; cover = 27; `separate_stems` = 23 credits per started minute (only for library songs). MCP creation needs Creator+ plan (account was free as of 2026-12-17).
- Mozart REST (when `MOZART_API_KEY` is set in env or `.env`): base `https://api.mozartai.com/v1`, header `Authorization: Bearer $MOZART_API_KEY`, fresh `idempotency-key` on every write. Helper:
  - `python3 scripts/mozart_generate.py --prompt "..." [--lyrics ...|--instrumental] --dry-run`
  - then rerun without `--dry-run`; script waits and saves `mozart/<job>-1.mp3`, `-2.mp3`. Resume with `MOZART_JOB_ID`, retry ambiguous submissions with `MOZART_IDEMPOTENCY_KEY`.
  - Repo state: `MOZART_API_KEY` was not present in project `.env`; REST helper tests pass against fake API but live REST is unverified. OpenCode MCP session had 60 credits.
- ACE API: `$ACE_API_KEY` in gitignored `.env`; balance was $0 (HTTP 402) as of 2026-12-17, so live calls fail until topped up. `scripts/ace_generate.py` (song $0.12), `scripts/ace_transcribe.py` ($0.11 incl. upload).
- Never print/commit API keys. Prompts for sampling sources should favor clean, loopable soul/jazz/funk/drum-break material with space and minimal vocals unless vocals are wanted.
- Check provider terms and sample licensing before release; generation does not imply unrestricted commercial use.

## Local stem separation (preferred over paid separation for long tracks)

- Check GPU first: `nvidia-smi -L` (local box has GTX 1650 4 GB). Without GPU, Demucs CPU is very slow; run under `hc` and report ETA.
- Use a temporary env, not a persistent install:
  ```sh
  uv venv --python /home/keios/.local/bin/python3.12 /tmp/opencode/demucs-venv
  uv pip install --python /tmp/opencode/demucs-venv/bin/python demucs numpy
  hc run --bg --name demucs-stems --cwd <repo> bash -lc \
    "/tmp/opencode/demucs-venv/bin/demucs -n htdemucs -d cuda --int24 -o /tmp/opencode/stems-raw --filename '{stem}.wav' '<input>'"
  ```
- `hc wait <t>`, read output, then `hc kill <t>` + `hc rm <t>`.
- Demucs outputs 44.1 kHz; resample to project format: `ffmpeg -y -i /tmp/opencode/stems-raw/htdemucs/<stem>.wav -ar 48000 -c:a pcm_s24le <dest>/<stem>.wav`. Copy to `reference/stems/` or `samples/`.
- Clean up `/tmp/opencode/demucs-venv` and raw output when done.
- Stem separation is not sampling; it only prepares playable stems. For this project the split already exists in `reference/stems/`; don't redo it unless asked.

## Crate digging (picking material)

- Analyze and catalog before cutting: key, tempo, beat grid, section boundaries, waveform energy, loudness, transients (see `sample-chopping`). For the existing reference reuse `scores/say-you-will-sheetsage2/`.
- Good candidates: clean loopable 1-4 bar phrases, distinctive bassline, isolated drum break, memorable chord/melody phrase, or a single hit with a clean tail. Reject clipped, noisy, awkward-tail, or unloopable harmony clips.
- Keep a candidate list with path, source, start/end, key/BPM, reason, license status. Render short audition excerpts (e.g. 10-20 s) when the user must choose.
- Current reference: 191.7 s, project tempo 134 BPM, Db major. SheetSage2 finds chords `Eb:min7 | Ab:7 | F:min7 | Bb:7` and structure intro/interlude/verse/chorus/chorus/outro. Check against project progression notes before assuming chords.
- License note: the reference is titled `[FREE] ... Type Beat`; confirm usage terms before distributing, and check AI provider terms for generated sources.
