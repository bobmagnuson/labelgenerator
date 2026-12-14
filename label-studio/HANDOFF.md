# Handoff: Label Studio (2026-11-08)

State: built, runs, tests pass. **Nothing has been printed.** All files here are **uncommitted** on branch
`fastener-case-320` (the checkout was shared with unrelated work); choose the branch and commit yourself.

## Decisions you gave (open items 0-3)

- Thickness: keep **0.8** (holder note in README). Per-label editable.
- Corner holes: **off** by default, per-label checkbox.
- Widths: M137 1u / 2u and Gridfinity 1x / 2x. (1x = 35.8 and 2x = 77.8, identical to the M137 plates.) 3x/4x not shipped; save as presets.
- Colours: base **#151515** (black), content **#F2F2F2** (white).

## Verified (automated, `pytest -q`: 46 passed; `scripts/sample_batch.py`: 13 labels exported and verified)

- Preset geometry vs the M137 numbers; ears 5.7 x 1.0; holes optional.
- Text fit and 3.0 mm cap floor; overflow is a hard export error. Minimum-feature checker (stroke, gap).
- SVG sanitiser rejects script, event attributes, images, external `url()`, DOCTYPE/ENTITY, `use`, hostile nesting
  (found and fixed a recursion bug), oversize files.
- Every parametric family builds for all 300 library entries: valid, non-empty, inside the 0..100 box; no icon has more
  than 20 % of its area under 0.8 mm at 8.5 mm height.
- Mirroring: the model is the exact mirror of the reading view (checked with `b` vs `d` stem/bowl sides and an
  asymmetric icon); mesh content at Z = 0..depth, flush with the face.
- 3MF round trip for filled / open / raised, packed and per-label: re-read with an independent parser, watertight,
  body count, size, volumes, face on Z = 0, filled: base + content volume equals the plate volume exactly (no gap, no
  overlap); packed items do not overlap. Tampering with expected volumes makes verification raise.
- Describe-an-icon: rule parser (5mm flange coupler, M3 pan head phillips, M8 hex nut); Claude path against a
  **fake client** (only the request text is sent; bad SVG / unknown family rejected); offline fallback message.
- GUI smoke test (offscreen) and real window screenshots: `docs/main-window.png`, `docs/icons-tab.png`.
  `run.bat --sample --screenshot x.png` launches the app.

## Not verified

- **No real print.** Nothing tested on your 0.4 mm nozzle. Whether stems of 0.6 mm (3 mm caps) print cleanly even with
  +0.1 mm thicken, whether the filled recess fuses with the base, and how the label seats in the holder are all open.
- **Slicers.** The 3MF was only read back by this app's own reader and trimesh, not opened in Bambu Studio, Orca or
  PrusaSlicer. Colours are in `basematerials` plus a Bambu/Orca-style `Metadata/model_settings.config` (one object per
  label, two parts with extruder 1 = base, 2 = content). Whether each slicer assigns the colours on open is untested;
  if not, assign the content part to the second filament by hand and set the colour change at the recess depth.
- **Fonts:** measured on outlines only (`fonts/CHOICE.md`). At 3 mm caps every candidate has stems below 0.8 mm
  (Roboto Condensed Bold 0.60), so labels at the minimum size will show thin-stroke warnings until thickened. No kerning.
- **Icon art quality.** The 300 icons are generated silhouettes I only eyeballed on a contact sheet; some are crude
  (flange coupler, e-clip, U-bolt, saws) and a few carry fine details the app flags. Screw drives are shown as section
  cuts. Expect to tune or replace some with SVG imports.
- **Claude API and keychain:** no live call was made (no key used); `keyring` read/write not exercised.
- **First-run venv creation via `run.bat`:** the venv was built with the same `venv` + `pip install -r requirements.txt`
  steps by hand; `run.bat` itself was run only with the venv present.
- **Reference site not opened.** The brief says to study laurensguijt.github.io/Label-Generator-Gridfinity first; I
  did not, and relied on the repo's own notes on its format (`params.py`, `labels.py`). Compare controls and sizes.
- The brief's "commit in small steps on a new branch" was not done (instructed to leave everything uncommitted).

## Print the sample

`export/sample/` (gitignored): `sample-batch.3mf` (one plate, 13 labels), `stl/`, `sample-batch_preview.png/pdf`,
`sample-batch_notes.txt`. Regenerate with `scripts/sample_batch.py`. Check on the print: legibility of 3 mm text,
whether strokes and the 0.4 mm recess are continuous with 0.1 mm thicken, recess flush and the colour change at layer 3
(Z 0.4), fit of 1u and 2u labels in the holder with the ears, the *open* label (07 Ring lugs) and the *raised* one (13 Hex
keys, which grows to 1.0 thick, so do not slide it into the holder). Labels 5 uses Barlow Condensed because
"Flange coupler" does not fit at 3 mm caps in Roboto Condensed.

## Next

Print the sample plate; settle thicken default and font; decide holder pocket vs plate thickness; replace weak icons.
