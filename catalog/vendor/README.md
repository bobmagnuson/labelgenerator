# Vendored libraries

Local copies so the Label Generator works with no internet connection. Taken
unchanged from the npm registry, except that the two three.js example modules
import `../../../build/three.module.js` instead of the bare name `three`
(a browser cannot resolve a bare name without an import map).

| Library | Version | Files | Licence |
|---|---|---|---|
| three | 0.160.0 | build/three.module.js, examples/jsm/exporters/GLTFExporter.js, examples/jsm/utils/TextureUtils.js | MIT, three/LICENSE |
| @google/model-viewer | 4.0.0 | dist/model-viewer.min.js | Apache-2.0, model-viewer/LICENSE |
| bootstrap | 5.3.8 | dist/css/bootstrap.min.css, dist/js/bootstrap.bundle.min.js | MIT, bootstrap/LICENSE |

tools/install_catalog.py copies them into the built site and points the
pages and the render worker at them instead of the CDNs.
