#!/usr/bin/env python3
"""Build the Catalog app as a static web site, ready to put on a web server.

    python tools/build_web.py <folder>

<folder> is emptied and filled with the app: web/runtime/ (the OpenSCAD render
worker, see web/README.md), then tools/install_catalog.py on top of it, which
adds the current .scad, catalog/ and the part pictures. Every path in it is
relative, so it works served from any folder (e.g. /label-generator/).

On the way it makes the copy safe to cache:
  - the app's own files (app.js, app.css, config.js, sizes.js) get
    ?v=<hash of the build> on the URLs that load them, so a returning visitor
    never runs an old app.js against a new config.js;
  - the worker and the .scad are already named by their hash.

The licences go with it (LICENSE, NOTICES.md).
"""

import hashlib
import os
import re
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import install_catalog  # noqa: E402

ROOT = install_catalog.ROOT
RUNTIME = os.path.join(ROOT, "web", "runtime")
read, write = install_catalog.read, install_catalog.write

NOTICES = """# Notices

This app is the Label Generator for Gridfinity, licensed under the GNU GPL
version 3 (LICENSE). Its code, and the inspiration for this app, come from
3DLG on MakerWorld: https://makerworld.com/en/@3DLG

Everything the app runs is in this folder as readable source, the .scad
under cas/ by its SHA-256.

It also carries:
- OpenSCAD (openscad-wasm/), GPL-2.0-or-later: https://openscad.org
- the render worker and off.js from web-openscad-editor:
  https://github.com/yawkat/web-openscad-editor
- three.js (catalog/vendor/three/), MIT, licence beside it
- model-viewer (catalog/vendor/model-viewer/), Apache-2.0, licence beside it
- Bootstrap (catalog/vendor/bootstrap/), MIT, licence beside it
- the Liberation fonts (in cas/), SIL Open Font License 1.1
"""


def main(out):
    if os.path.abspath(out) in (ROOT, os.path.dirname(ROOT)) or os.path.exists(os.path.join(out, ".git")):
        sys.exit(f"refusing to empty {out}")
    if os.path.isdir(out):
        shutil.rmtree(out)
    shutil.copytree(RUNTIME, out)
    # install_catalog.py wants a page to replace
    write(os.path.join(out, "index.html"), "<!-- __WOSE_MODEL__ -->\n")
    install_catalog.main(out)

    shutil.copyfile(os.path.join(ROOT, "LICENSE"), os.path.join(out, "LICENSE"))
    write(os.path.join(out, "NOTICES.md"), NOTICES)

    # one version over the app's own files
    cat = os.path.join(out, "catalog")
    own = ["app.js", "app.css", "config.js", "sizes.js"]
    h = hashlib.sha256()
    for f in own:
        h.update(f.encode())
        h.update(read(os.path.join(cat, f), "rb"))
    v = h.hexdigest()[:10]

    index = os.path.join(out, "index.html")
    html = read(index)
    html2 = re.sub(r'((?:href|src)="catalog/app\.(?:css|js))"', rf'\1?v={v}"', html)
    if html2.count(f"?v={v}") != 2:
        sys.exit("index.html no longer loads catalog/app.css and catalog/app.js the way this script expects")
    write(index, html2)

    app = os.path.join(cat, "app.js")
    js = read(app)
    js2 = re.sub(r'(from "\./(?:config|sizes)\.js)"', rf'\1?v={v}"', js)
    if js2.count(f"?v={v}") != 2:
        sys.exit("catalog/app.js no longer imports ./config.js and ./sizes.js the way this script expects")
    write(app, js2)

    files = [os.path.join(d, f) for d, _, fs in os.walk(out) for f in fs]
    size = sum(os.path.getsize(p) for p in files)
    print(f"built the web app in {out}: {len(files)} files, {size / 1024 / 1024:.1f} MB, version {v}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(os.path.abspath(sys.argv[1]))
