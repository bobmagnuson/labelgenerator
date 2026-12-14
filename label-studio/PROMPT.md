# Prompt: Label Studio, a local batch label maker for Gridfinity-style bins

Paste everything below the line into a new Claude Code session in the DroidFX repo.

---

Build a local desktop app, **Label Studio**, in `mech/label-app/`. It makes
batches of 3D-printable bin labels (text + icon) and exports multi-color 3MF.
Model it on https://laurensguijt.github.io/Label-Generator-Gridfinity/ (open it
in the browser first and note its controls, label sizes, and output). Do not
touch anything outside `mech/label-app/`.

## Read first

- `mech/systainer-m137/bins/params.py` lines 55-86 and `bins/labels.py`: the real
  label geometry my holders accept. Import nothing from it at runtime; copy the
  numbers into the app's preset file and cite the source line.
  M137 preset: width 11.5, thickness 0.8, corner radius 0.9, length 35.8 (1u) or
  77.8 (2u), slide-in ears 5.7 wide x 1.0 long. The holder was sized for 0.2 mm
  raised content (pocket depth 1.0 + 0.2 clearance); my labels are now recessed,
  so they stay 0.8 thick and sit with slack in that pocket. Say so in the
  README, and flag whether the holder needs a thicker plate or a shallower
  pocket as a note, but don't change the holder.
- `bins/labelholder.py` and `trays/build.py` for how the labels are consumed.
- `mech/systainer-m137/README.md` for repo conventions. Keep a short `README.md`
  and a `HANDOFF.md` in the new folder.

## Stack and running

- Python 3.11 + PySide6 desktop window. `requirements.txt`, a venv, and a
  `run.bat` that creates the venv on first run and launches the app.
- Geometry in build123d or trimesh (shapely for 2D). Real solids, not a bitmap.
- Everything works offline except the optional Claude icon generator.

## Label model

A **batch** is a list of labels, saved/loaded as a project JSON. Each label has:

- **Size**: preset (M137 1u / 2u, Gridfinity 1x/2x/3x/4x widths, plus any
  presets I add) or custom width x height x thickness x corner radius, and
  optional slide-in ears as above.
- **Line 1** (large) and **line 2** (smaller, e.g. the measurement or quantity),
  both optional. Separate fields for **measurement** (e.g. `M3 x 10`, `5 mm`) and
  free text so the layout can place them.
- **Icon**: one from the library, or none. Size/offset adjustable.
- **Layout**: icon left with 1-2 text lines right (default); also icon-only,
  text-only, icon right, icon repeated at both ends. Auto-fit text to the space
  (shrink to the minimum legible size, then warn and offer a condensed font).
- **Style**: **recessed and reversed** (the only default; see "Print
  orientation" below). Text and icon are cut into the label's reading face and
  **mirrored in the model**, because the label prints **face down on the bed**
  and reads correctly once it is flipped over. Per-batch setting with
  per-label override for: *recessed, filled* (default: the recess is filled
  flush with the content colour, so the face is flat and the colour change
  happens in the first layers), *recessed, open* (true engraving, a real
  pocket), and *raised* (kept only as an option).
- Batch tools: add / duplicate / delete / reorder, bulk-edit a field across the
  selected labels, import from CSV (columns: line1, line2, measurement, icon,
  size), and "duplicate with next size" (M3x8, M3x10, M3x12 ...).

## UI

Left: batch list. Centre: live preview of the selected label (2D, to scale, with
the mm grid and the 0.4 nozzle line width drawn), plus a 3D preview toggle.
Right: the editor for the selected label, then the icon browser. A bottom bar
with export buttons. Dark and light themes. Keyboard-friendly.

## Print quality for a 0.4 mm nozzle (this is a hard requirement)

- Ship 4 open-licensed bold fonts and one default, chosen by testing, with the
  licence files in `fonts/`. Candidates: Overpass Mono Bold, Barlow Condensed
  Semi/Bold, Roboto Condensed Bold, Atkinson Hyperlegible Bold. Render each at
  3, 4, 5 mm cap height and judge stroke width and counters against 0.4 mm
  lines; record the result in `fonts/CHOICE.md` and justify the default.
- Enforce minimums, with live warnings on the preview: stroke >= 0.8 mm (two
  lines), gap >= 0.6 mm, text cap height >= 3 mm, icon feature >= 0.8 mm.
  Offer "thicken strokes" (offset the outline outward) for thin glyphs.
- **Print orientation.** The label prints face down: the reading face is on the
  bed, so the text and icon are in the first layers and the smooth bed surface
  is the visible face. The model is built, exported and previewed in print
  orientation (face at Z=0, back up), with all content mirrored left-right. The
  preview has a "reading view" (as it looks flipped over, unmirrored) and a
  "print view" (as it sits on the bed). Ears, the corner hole and any
  chamfer are built for this orientation, with no supports needed.
- **Recess depth** defaults to 0.4 mm (two 0.2 layers), editable, snapped to
  the layer height setting (default 0.2) and never more than 60% of the plate
  thickness. With a flat face there is no raised content, so the label stays
  exactly the plate thickness (0.8 for M137) and the holder's depth is
  unaffected. Colour layer change heights are written into the 3MF/notes.
- Mirroring: check it with a test (a known glyph pair like `bd` or `pq` and an
  asymmetric icon) that the model, flipped, reads correctly.
- Remove self-intersections, tiny islands and slivers below the minimum feature
  size; simplify curves so the mesh stays small.

## Export

- **3MF, multi-color** (default): one object per label with two bodies/materials
  (base plate, content) named and coloured, openable in Bambu Studio / Orca /
  PrusaSlicer with the colours assigned. One file per label, or one **packed
  plate** for the whole batch (auto-arranged, with spacing, to a configurable
  bed size).
- Also STL (base and content as separate files) and a PNG/PDF preview sheet.
- For *recessed, filled*, the content body exactly fills the recess in the
  plate: base has the cut-out, content is the same shape, flush with the face
  and touching with no gap (overlap 0.01 mm or shared vertices) so slicers
  don't leave a hole. Bodies are positioned in print orientation.
- Verify: after export, reload each file, check watertight, dimensions, body
  count and volume against the model. Fail the export loudly if any check fails.

## Icon library (large) and generators

Icons are SVG paths normalised to a square viewBox, drawn as a **bold silhouette
with minimal interior detail**, so they print at 0.4 mm. They live in
`icons/` by category as a manifest (id, name, category, tags, aliases, source)
plus SVG files, and are searchable by name, tag, alias ("hex bolt", "cap screw").

Built-in parametric families, with the parameters exposed in the UI so I can set
size, length, head, and drive:

- **Screws and bolts**: hex, socket cap (SHCS), button head (BHCS), flat head
  (countersunk), pan, truss, set screw, shoulder, wood, self-tapping, machine,
  thumb screw, carriage bolt, eye bolt, U-bolt, threaded rod, stud. Drives:
  Phillips, slotted, Torx, Allen/hex, Pozidriv, square, tamper.
- **Nuts**: hex, nyloc, flange, wing, cap/acorn, square, T-nut, heat-set insert,
  coupling, lock, jam, slotted/castle, weld.
- **Washers and rings**: flat, fender, spring, split lock, star/tooth, wave,
  O-ring, circlip/e-clip, retaining ring, cotter pin, spacers, standoffs.
- **Bearings and motion**: ball bearing, flanged bearing, linear bearing,
  bushing, pulley (GT2), gear, sprocket, shaft collar, flange coupler, rigid /
  flex coupler, leadscrew nut.
- **Wiring**: ring / fork / spade / butt / bullet / blade terminals, ferrule,
  JST (XH, PH, SH, VH), Dupont, Molex, Deutsch, XT30/60/90, Anderson, WAGO lever,
  screw terminal, barrel jack, USB (A, B, C, micro), RJ45, banana, ring
  connector, heat shrink, zip tie, wire, fuse, relay.
- **Electronics**: resistor, capacitor, LED, diode, transistor, IC, MCU board,
  servo, motor, battery, switch, button, potentiometer, sensor.
- **General**: tools, adhesives, tape, drill bits, blades, magnets, springs,
  hooks, hinges, brackets, clips, rivets, nails, dowels, pins.

Aim for several hundred distinct icons at launch, produced by the parametric
generators (so 'M3 pan head Phillips' and 'M8 hex nut' are generated, not
hand-drawn) plus hand-written SVG for the rest. Record every icon's source and
licence; no copyrighted artwork copied from other libraries.

**Add your own**: import any SVG (it is flattened to filled paths, the strokes
converted to outlines, validated against the minimum features, and saved to a
user library in `%APPDATA%/LabelStudio/icons/`), and a "save current icon as" for
tweaked parametric ones.

**Describe it, get an icon**: a text box, e.g. "I need a label for a 5mm flange
coupler". Flow:

1. A rule-based parser first: if it names a known family and size, it fills the
   generator parameters and shows the icon with the label text suggested
   (e.g. `5 mm`, `Flange coupler`).
2. Otherwise, or on request, ask Claude through the Anthropic API (key kept in
   the OS keychain via `keyring`, never in the repo or a project file; model
   id configurable, default the newest Sonnet; only the request text is sent).
   Claude returns either generator params or a bold SVG path. Validate and
   sanitise the SVG (no scripts, no external refs, bounded size), flatten it,
   check the minimum features, and render a preview.
3. Show the result with Accept / Regenerate / Refine ("make the flange wider"),
   and on Accept save it to the user library.
4. Fully offline fallback: if there's no key or no network, the rule-based
   parser handles what it can and says clearly what it couldn't.

## Tests and verification

- Unit tests (pytest) for: preset geometry vs the M137 numbers, text fit,
  minimum-feature checker, SVG sanitiser, parametric icon outputs (every
  family builds, is a valid closed polygon, passes minimum features), 3MF
  round-trip.
- A script that generates a sample batch (a dozen labels covering each family)
  and exports it, so I can print a test plate. Report the files and what to
  check on the print.
- Run the app and look at it: screenshot the main window with a sample batch
  and attach it.

## Rules for working

- Ask me before choosing anything I haven't specified that changes the look.
- Use Edit or a Python script for text with escapes; do not use `sed` on
  strings containing backslashes (I have been burned by this).
- Commit in small steps on a new branch off `main`. Don't touch `hardware/`.
- When done, say what was verified (the automated checks) and what was not
  (a real print on my 0.4 mm nozzle).

## Open items for you to raise with me, not guess

0. Whether the label thickness should grow (e.g. 1.0) to hold the holder's
   pocket snugly now that the content is recessed.
1. Whether labels need the corner hole (`LABEL_HOLE_D` 1.5) in the exported shape.
2. Which Gridfinity widths beyond 1u / 2u I actually use.
3. The default colours for base and content.
