#!/usr/bin/env python3
"""Install the Catalog app (catalog/) into a built web configurator.

The web configurator (see .github/workflows/web-configurator.yml) builds a
generated one-label form around the OpenSCAD render worker. This replaces the
form with the Catalog app, which uses that worker:

    python tools/install_catalog.py C:/Users/you/LabelGenerator/site

What it does to that folder, every step safe to repeat:

1. The generated form (index.html) is removed, and so is classic.html, where
   older versions of this script kept it. The Catalog does everything it did.
   The worker and the files it loads (openscad-wasm/, static.*/, cas/) stay.
2. The current gridfinity_bin_label.scad goes into cas/ under its sha256, and
   the render worker is pointed at it. The worker gets a new file name so a
   browser can never keep using a cached copy that points at the old one.
3. catalog/ is copied to <site>/catalog/, catalog/index.html becomes the
   front page, and the pictures in docs/gallery/ become the part tiles.
4. catalog/config.js is written with the worker and .scad the app must use.
5. The pages and the worker load three.js, model-viewer and Bootstrap from
   catalog/vendor/ instead of their CDNs, so the app works offline.
"""

import hashlib
import json
import os
import re
import shutil
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCAD = os.path.join(ROOT, "gridfinity_bin_label.scad")
CATALOG = os.path.join(ROOT, "catalog")
GALLERY = os.path.join(ROOT, "docs", "gallery")
SCAD_PATH = "/gridfinity_bin_label.scad"   # the path inside the worker's file system

# CDN files the built configurator loads, and the local copies in
# catalog/vendor/ that replace them, so nothing needs the internet. Paths are
# relative to the site root, where the pages and the worker live. The quotes
# are part of the match: the first three.js URL is a prefix of the second.
OFFLINE = [
    ('"https://esm.sh/three@0.160.0/examples/jsm/exporters/GLTFExporter.js"',
     '"./catalog/vendor/three/examples/jsm/exporters/GLTFExporter.js"'),
    ('"https://esm.sh/three@0.160.0"', '"./catalog/vendor/three/build/three.module.js"'),
    ('"https://ajax.googleapis.com/ajax/libs/model-viewer/4.0.0/model-viewer.min.js"',
     '"catalog/vendor/model-viewer/model-viewer.min.js"'),
    ('"https://cdn.jsdelivr.net/npm/bootstrap@5.3.8/dist/css/bootstrap.min.css"',
     '"catalog/vendor/bootstrap/bootstrap.min.css"'),
    ('"https://cdn.jsdelivr.net/npm/bootstrap@5.3.8/dist/js/bootstrap.bundle.min.js"',
     '"catalog/vendor/bootstrap/bootstrap.bundle.min.js"'),
]


def offline(text):
    for cdn, local in OFFLINE:
        text = text.replace(cdn, local)
    return text


def read(path, mode="r"):
    with open(path, mode, **({} if "b" in mode else {"encoding": "utf-8", "newline": ""})) as f:
        return f.read()


def write(path, data):
    mode = "wb" if isinstance(data, bytes) else "w"
    with open(path, mode, **({} if mode == "wb" else {"encoding": "utf-8", "newline": ""})) as f:
        f.write(data)


def main(site):
    if not os.path.isfile(os.path.join(site, "index.html")):
        sys.exit(f"No index.html in {site}: is this the built web configurator?")

    # 1. the generated form goes: the Catalog overwrites index.html in step 3
    # (not removed here, so a step that fails leaves a page in place)
    index = os.path.join(site, "index.html")
    if "__WOSE_MODEL__" in read(index):
        print("replacing the generated form")
    classic = os.path.join(site, "classic.html")
    if os.path.exists(classic):
        os.remove(classic)
        print("removed classic.html")

    # 2. the .scad, with Unix line endings (the OpenSCAD customizer parser wants them)
    scad = read(SCAD, "rb").replace(b"\r\n", b"\n")
    digest = hashlib.sha256(scad).hexdigest()
    write(os.path.join(site, "cas", digest), scad)

    workers = [f for f in os.listdir(site) if re.fullmatch(r"worker\.[0-9a-f]+\.js", f)]
    if len(workers) != 1:
        sys.exit(f"expected one worker.*.js in {site}, found {workers}")
    old_worker = workers[0]
    text = read(os.path.join(site, old_worker))
    entry = re.compile(r'(set\("' + re.escape(SCAD_PATH) + r'", \{\s*digest: ")([0-9a-f]{64})(",\s*url: `\./cas/)([0-9a-f]{64})(`)')
    if not entry.search(text):
        sys.exit("the worker has no entry for " + SCAD_PATH)
    text = entry.sub(lambda m: m.group(1) + digest + m.group(3) + digest + m.group(5), text)
    text = offline(text)
    new_worker = "worker." + hashlib.sha256(text.encode()).hexdigest()[:12] + ".js"
    if new_worker != old_worker:
        write(os.path.join(site, new_worker), text)
        os.remove(os.path.join(site, old_worker))
        for name in os.listdir(site):
            if name.endswith(".html"):
                p = os.path.join(site, name)
                html = read(p)
                if old_worker in html:
                    write(p, html.replace(old_worker, new_worker))
        print(f"worker: {old_worker} -> {new_worker}")

    # 3. the app and its tiles
    # Built complete beside the old one and swapped in, so a page loaded
    # while this runs never finds the app half copied.
    dest = os.path.join(site, "catalog")
    fresh, stale = dest + ".new", dest + ".old"
    for d in (fresh, stale):
        if os.path.isdir(d):
            shutil.rmtree(d)
    shutil.copytree(CATALOG, fresh, ignore=shutil.ignore_patterns("index.html"))
    shutil.copytree(GALLERY, os.path.join(fresh, "gallery"))

    # 4. what the app talks to
    config = {"workerUrl": "./" + new_worker, "scadUrl": "./cas/" + digest, "scadPath": SCAD_PATH}
    write(os.path.join(fresh, "config.js"),
          "// Written by tools/install_catalog.py, do not edit\nexport const CONFIG = "
          + json.dumps(config, indent=4) + ";\n")
    if os.path.isdir(dest):
        os.replace(dest, stale)
    os.replace(fresh, dest)
    if os.path.isdir(stale):
        shutil.rmtree(stale)
    shutil.copyfile(os.path.join(CATALOG, "index.html"), index)

    # 5. every page loads its libraries from catalog/vendor/, not a CDN
    for name in os.listdir(site):
        if name.endswith(".html"):
            p = os.path.join(site, name)
            html = read(p)
            if offline(html) != html:
                write(p, offline(html))
    left = [u for name in os.listdir(site) if name.endswith((".html", ".js"))
            for u in re.findall(r'https://(?:esm\.sh|ajax\.googleapis\.com|cdn\.jsdelivr\.net)[^"\'\s]*',
                                read(os.path.join(site, name)))]
    if left:
        print("WARNING: still loaded from the internet:", ", ".join(sorted(set(left))))
    print(f"installed the Catalog app into {site} (scad {digest[:12]})")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(os.path.abspath(sys.argv[1]))
