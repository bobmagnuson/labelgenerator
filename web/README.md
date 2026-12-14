# The web app

`python tools/build_web.py <folder>` builds the Catalog app as a plain static
site in `<folder>`, ready to copy to any web server (droidfx.app builds it into
`/label-generator/` with `site/scripts/copy-label-generator.mjs`). It needs
nothing but Python and this repo.

## runtime/

What renders the labels in the browser, taken from a build of the web
configurator (`.github/workflows/web-configurator.yml`) so a build needs no
network and no GitHub Action:

| File | What it is | Licence |
|---|---|---|
| `openscad-wasm/` | OpenSCAD compiled to WebAssembly | GPL-2.0-or-later |
| `worker.*.js` | the render worker that runs it ([web-openscad-editor](https://github.com/yawkat/web-openscad-editor)) | see that project |
| `static.*/editor/off.js` | turns OpenSCAD's output into STL and 3MF, from the same project | see that project |
| `cas/` | the files the worker gives OpenSCAD, named by their SHA-256: the Liberation fonts (SIL OFL 1.1), their `fonts.conf`, and `gridfinity_box_label.scad` | as named |

`build_web.py` copies it, then runs `tools/install_catalog.py` on the copy,
which adds the current `gridfinity_bin_label.scad` and points the worker at it.

To move to a newer configurator: build one (the Action's artifact), run
`install_catalog.py` on it, then replace `runtime/` with its `worker.*.js`,
`openscad-wasm/`, `static.*/editor/off.js` and the `cas/` files that worker
lists, except `gridfinity_bin_label.scad`'s.
