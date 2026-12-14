# Label Studio

A local desktop app that makes batches of 3D-printable bin labels (text plus icon) and exports
multi-colour 3MF. Python 3.11 + PySide6; geometry is shapely 2-D turned into real solids with
manifold3d / trimesh. Everything works offline except the optional Claude icon generator.

![main window](docs/main-window.png)

## Run

```bat
run.bat                      # creates .venv on first run, then starts the app
run.bat --sample             # opens the sample batch (13 labels)
run.bat my-project.json
```

Tests, sample export, font table, icon contact sheet:

```bash
.venv/Scripts/python.exe -m pytest -q
.venv/Scripts/python.exe scripts/sample_batch.py        # -> export/sample/
.venv/Scripts/python.exe scripts/font_test.py
.venv/Scripts/python.exe scripts/icon_sheet.py sheet.png
```

**Start fresh** (button under Batch settings, or File > New) empties the batch and restores the default batch
settings after a confirm. Saved project files, exports, your icons, presets and API key are not touched.

## How a label is built

- **Print orientation.** Labels print **face down**. The model, the exports and the 3D preview are in print
  orientation: reading face at Z = 0, back up, and all text and icons **mirrored left-right**. The 2-D preview
  has a *reading view* (as it looks flipped over) and a *print view* (as it sits on the bed).
- **Recessed, filled** (default): the recess (0.4 mm = two 0.2 layers, snapped to the layer height, never more
  than 60 % of the plate) is filled flush by the content body, built from the same polygon so the bodies share
  their boundary with no gap. The label stays exactly the plate thickness. Colour change at Z = recess depth
  (written into the 3MF description and `*_notes.txt`).
  *Recessed, open* is a true pocket (one body); *raised* prints the content under the plate (adds up to 0.2 mm).
- **Text.** Line 1 (large), and line 2 = measurement + free text on one smaller line. Auto-fits: caps shrink to the
  3 mm minimum, then the app warns and offers the condensed font. Fonts and the choice are in `fonts/CHOICE.md`.
- **0.4 mm nozzle minimums** (live warnings, red = thin stroke, amber = narrow gap): stroke >= 0.8, gap >= 0.6,
  cap height >= 3.0, icon feature >= 0.8. *Thicken strokes* offsets the outline outward.
- **Export**: 3MF packed onto the bed (shelf packing, spacing, bed size in Batch settings) or one file per label,
  STL pairs (base + content), PNG/PDF preview sheet. **Every file is re-read and checked** (watertight, size,
  volume, body count, face on Z = 0, base + content volume = plate for *filled*); a mismatch fails the export loudly.

## M137 preset and the holder

Numbers are copied, not imported, from `mech/systainer-m137/bins/params.py` (lines 55-60, 71-73) into
`labelstudio/presets.py`: width 11.5, thickness 0.8, corner radius 0.9, length 35.8 (1u) / 77.8 (2u), ears 5.7 x 1.0.
Gridfinity 1x and 2x are the same plates (the holder's labels come from that format); other widths can be saved as
user presets (`%APPDATA%/LabelStudio/presets.json`). The 1.5 mm corner holes are off by default (the holder does not use them).

**Holder note (not changed here).** The holder was sized for 0.2 mm *raised* content: pocket depth
`LH_DEPTH_BIN` = 1.2 mm over a 0.8 mm plate (+0.2 content +0.2 clearance). Recessed labels stay 0.8 thick, so they sit
about 0.4 mm below the pocket lip with slack. If a snug fit matters, either raise the plate thickness to ~1.0-1.2
(editable per label) or make the pocket ~0.2-0.4 shallower. Decided 2026-11-08: keep 0.8 until a print says otherwise.

## Icons

300 icons at launch, listed in `icons/manifest.json` (written by `labelstudio.icons.library.write_library`) with
id, name, category, tags, aliases, source and licence; searchable by name, tag or alias ("hex bolt", "cap screw").
All geometry is original code in `labelstudio/icons/` (no third-party artwork): screws (17 head types x drives x
lengths, plus top views of the drives), nuts, washers and rings, bearings and motion parts, wiring, electronics and
general hardware. Parameters (head, drive, length, thread, teeth, pins, series...) are editable in the Icons tab.
Screw icons are side views with the drive drawn as a section cut into the head.

**Add your own:** *Import SVG* (sanitised, flattened to filled paths with strokes converted to outlines, checked
against the minimum feature size, saved to `%APPDATA%/LabelStudio/icons/`) and *Save icon as...* for a tweaked
parametric icon.

**Describe it:** type "I need a label for a 5mm flange coupler". The offline rule parser matches a family / alias and
size and suggests the label text. *Ask Claude* (or no match plus a stored key) calls the Anthropic API; the key lives
in the OS keychain (`keyring`; Settings > Claude API key), never in a project file or the repo; only the request text
is sent. Claude's answer is generator parameters or an SVG, which is validated and sanitised. Accept / Regenerate /
Refine; Accept saves SVG results to My icons. With no key or no network the parser says what it could not do.
Model id: Settings > Claude model id (default `claude-sonnet-5-5`).

## Layout of this folder

`labelstudio/` app (model, layout, meshing, export, fonts, checks, `icons/`, `ui/`), `fonts/` (OFL fonts + licences +
CHOICE.md), `icons/` (manifest + SVGs, generated), `tests/`, `scripts/`, `docs/` screenshots, `PROMPT.md` (the brief),
`HANDOFF.md`.
