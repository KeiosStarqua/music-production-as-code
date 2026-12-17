# SheetSage2 transcription — reference beat

Generated with [`m-a-p/SheetSage2`](https://huggingface.co/m-a-p/SheetSage2) on a Google Colab T4
session via the `colab` CLI (FP32, 65 s total, 3.2 GB peak VRAM).

Input: `reference/[FREE] Indie x Bedroom Pop Type Beat - ＂say you will＂.mp3` (191.7 s).

Remote run (fresh session, uploaded mp3 as `/content/reference.mp3`):

```sh
colab new -s sgpu --gpu T4
colab upload -s sgpu "reference/….mp3" /content/reference.mp3
# snapshot_download m-a-p/SheetSage2 -> /content/SheetSage2,
# m-a-p/MERT-v2-FullSong -> /content/MERT-v2-FullSong,
# pip install pretty_midi mido mir_eval
colab exec -s sgpu <<'PY'
# cd /content/SheetSage2
# python infer.py /content/reference.mp3 --model /content/SheetSage2 \
#   --output /content/out --device cuda --dtype fp32 --export-logits --export-embeddings
# python setup_render.py --with-deps
# python render.py --input /content/out --output /content/rendered --audio --score pdf,svg,png
PY
colab stop -s sgpu
```

## What it detected

- Key: **Db major** (matches the project spec)
- Tempo from ABC: **quarter = 66** (half-time feel vs 134 BPM project tempo)
- Chords (cycles of 4): `Ebm7 | Ab7 | Fm7 | Bb7` (different from the SoundCraft
  `Db | Ab | Bbm | Gb` progression; the reference audio likely has a different harmony)
- Structure: intro → interlude → verse → chorus → interlude → chorus → outro
- Melody: **194 instrumental notes**, 0 vocal notes (instrumental beat, as expected)

## Files

- `score.abc` — lead sheet (Vocal + Ins staves, chord symbols)
- `transcription.mid` — melody + chords; `melody*.mid`, `chords.mid` — separate parts
- `events.json`, `events.tsv`, `tokens.json`, `playback.json` — timed annotations / tokens
- `key.lab`, `chord.lab`, `beat.lab`, `downbeat.lab`, `structure.lab`, `rhythm_events.lab` — annotations
- `rendered/score.pdf`, `rendered/score_00{1..4}.png` — printable sheet music
- `rendered/piano_mix.wav` — piano playback preview
