# Font choice

Four open (SIL OFL 1.1) bold fonts ship in this folder, each with its licence file
(`OFL-*.txt`). Static Bold instances: Roboto Condensed and Overpass Mono were instanced
from the variable fonts at wght=700 with `scripts/prepare_fonts.py`. Source:
github.com/google/fonts (`ofl/`). Barlow Condensed ships Bold and SemiBold.

`scripts/font_test.py` produced the table below: it renders each font at 3, 4 and 5 mm
cap height and measures the outlines against the 0.4 mm nozzle limits (stroke >= 0.8 mm,
gap >= 0.6 mm). Sample string: `M3 x 10 Hex nut 608ZZ Flange coupler`. "Stem I" is the
width of a capital I (slab-ended in Atkinson and Overpass Mono, so those two read wide);
"Bar" is the horizontal stroke (hyphen height); "counter" is the smallest enclosed hole
in e, 8, a. The spot counts are the number of distinct thin or narrow places found by
morphological opening / closing in the sample.

| Font | Cap mm | Stem I | Bar - | Min counter | Sample width mm | Thin spots <0.8 | Gaps <0.6 |
|---|---|---|---|---|---|---|---|
| Roboto Condensed Bold | 3 | 0.60 | 0.48 | 0.46 | 65.1 | 29 | 33 |
| Roboto Condensed Bold | 4 | 0.80 | 0.64 | 0.61 | 86.8 | 35 | 17 |
| Roboto Condensed Bold | 5 | 1.00 | 0.80 | 0.77 | 108.5 | 21 | 6 |
| Barlow Condensed Bold | 3 | 0.60 | 0.52 | 0.41 | 57.4 | 35 | 55 |
| Barlow Condensed Bold | 4 | 0.81 | 0.69 | 0.54 | 76.6 | 38 | 44 |
| Barlow Condensed Bold | 5 | 1.01 | 0.86 | 0.68 | 95.7 | 5 | 26 |
| Barlow Condensed SemiBold | 3 | 0.50 | 0.43 | 0.51 | 56.2 | 29 | 46 |
| Barlow Condensed SemiBold | 4 | 0.66 | 0.57 | 0.68 | 75.0 | 53 | 26 |
| Barlow Condensed SemiBold | 5 | 0.83 | 0.71 | 0.85 | 93.7 | 26 | 15 |
| Overpass Mono Bold | 3 | 1.77 | 0.48 | 0.48 | 95.0 | 29 | 11 |
| Overpass Mono Bold | 4 | 2.35 | 0.63 | 0.64 | 126.7 | 29 | 5 |
| Overpass Mono Bold | 5 | 2.94 | 0.79 | 0.80 | 158.4 | 39 | 4 |
| Atkinson Hyperlegible Bold | 3 | 1.54 | 0.58 | 0.43 | 82.8 | 30 | 28 |
| Atkinson Hyperlegible Bold | 4 | 2.06 | 0.77 | 0.58 | 110.3 | 41 | 17 |
| Atkinson Hyperlegible Bold | 5 | 2.57 | 0.97 | 0.72 | 137.9 | 13 | 8 |

## Reading the numbers

- **Nothing passes at 3 mm cap unmodified.** Every font has strokes of 0.5-0.6 mm there
  (two lines wide only at 4 mm and above for the vertical stems; horizontal strokes
  reach 0.8 only near 5 mm cap). The app therefore flags it and offers **Thicken strokes**
  (offset outward, 0.1 mm per side takes a 0.6 mm stem to 0.8). Thickening also closes
  counters and gaps, so it is a trade, not a free fix; the default sample batch uses 0.1.
- Narrowest for its weight, and so the most text per mm: Barlow Condensed (sample width
  57 mm at 3 mm cap) then Roboto Condensed (65 mm). Overpass Mono is 95 mm and Atkinson 83 mm:
  they will not fit two lines beside an icon on a 1u label.
- Barlow Condensed Bold has the smallest counters (0.41 mm at 3 mm) and the most gap
  warnings: tight apertures fill in on a 0.4 nozzle.
- Roboto Condensed Bold has the best counters of the condensed pair (0.46 / 0.61 / 0.77)
  and the most even stroke weights.

## Default: Roboto Condensed Bold

Chosen on the numbers above: condensed enough to hold "Flange coupler"-length text next
to an icon on a 1u (35.8 mm) label at 3 mm caps (Atkinson and Overpass Mono cannot), with
larger counters and fewer narrow gaps than Barlow Condensed. **Barlow Condensed Bold** is
the "condensed font" the app offers when text will not fit at 3 mm caps (it saves ~12 %
width). **Not judged by a print**: these are outline measurements, not photographs of a
printed 0.4 mm nozzle result.
