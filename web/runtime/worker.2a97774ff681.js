import OpenSCAD from "./openscad-wasm/openscad.js"
import * as THREE from "./catalog/vendor/three/build/three.module.js"
import {GLTFExporter} from "./catalog/vendor/three/examples/jsm/exporters/GLTFExporter.js"
import {offMeshToBinaryStl, offMeshTo3mf, parseOffMesh} from "./static.462de36e5c48/editor/off.js"

console.log("Worker started")

const DEFAULT_TOP_COLOR = new THREE.Color(0x63696f)
const DEFAULT_BOTTOM_COLOR = new THREE.Color(0xc4d0dd)

const MAX_LOG_CHARS = 1024 * 1024
let currentLog = ""
let currentLogTruncated = false

function stringifyLogValue(v) {
    if (v instanceof Error) {
        return v && v.stack ? String(v.stack) : String(v)
    }
    if (typeof v === "string") {
        return v
    }
    if (v === null) {
        return "null"
    }
    if (v === undefined) {
        return "undefined"
    }
    try {
        return JSON.stringify(v)
    } catch (e) {
        return String(v)
    }
}

function appendLogLine(line) {
    if (!line) {
        line = ""
    }
    currentLog += String(line) + "\n"
    if (currentLog.length > MAX_LOG_CHARS) {
        currentLog = currentLog.slice(currentLog.length - MAX_LOG_CHARS)
        if (!currentLogTruncated) {
            currentLogTruncated = true
            currentLog = "[log truncated]\n" + currentLog
        }
    }
}

function logToConsoleAndBuffer(level, ...args) {
    const line = args.map(stringifyLogValue).join(" ")
    appendLogLine(line)
    const fn = console[level] || console.log
    fn.apply(console, args)
}

function logInfo(...args) {
    logToConsoleAndBuffer("log", ...args)
}

function logError(...args) {
    logToConsoleAndBuffer("error", ...args)
}

function formatErrorForMessage(e) {
    if (e instanceof Error) {
        return String(e && e.message ? e.message : e)
    }
    if (typeof e === "string") {
        return e
    }
    if (!e || typeof e !== "object") {
        return String(e)
    }

    const message = typeof e.message === "string" ? e.message.trim() : ""
    if (message) {
        return message
    }
    if (typeof e.name === "string" && e.name) {
        if (typeof e.errno === "number") {
            return `${e.name} (errno ${e.errno})`
        }
        return e.name
    }
    if (typeof e.errno === "number") {
        return `Error (errno ${e.errno})`
    }
    try {
        return JSON.stringify(e)
    } catch (err) {
        return String(e)
    }
}

let runQueue = Promise.resolve()
// OpenSCAD's WASM build aborts its runtime after a render.
// Create a fresh instance for each render.

let cachedInputFiles = null
let preloadAllInputsPromise = null

function getCachedInputFiles() {
    if (cachedInputFiles !== null) {
        return cachedInputFiles
    }
    cachedInputFiles = new Map()
    
    cachedInputFiles.set("/gridfinity_bin_label.scad", {
        digest: "a4dce8268df8336d51d3c86053907eae4a6a2084da44744e045e463d67c73fb6",
        url: `./cas/a4dce8268df8336d51d3c86053907eae4a6a2084da44744e045e463d67c73fb6`,
    })
    
    cachedInputFiles.set("/gridfinity_box_label.scad", {
        digest: "6260d6235e14d1ae5e9cb9471e7758163db78da716fd6e176f5986dc461a1f7e",
        url: `./cas/6260d6235e14d1ae5e9cb9471e7758163db78da716fd6e176f5986dc461a1f7e`,
    })
    
    cachedInputFiles.set("/fonts/fonts.conf", {
        digest: "e9d89a77da733501cda58d12f3c6d522412c56ecab83e2ebf2a7e544558eada4",
        url: `./cas/e9d89a77da733501cda58d12f3c6d522412c56ecab83e2ebf2a7e544558eada4`,
    })
    
    cachedInputFiles.set("/fonts/LiberationSans-Regular.ttf", {
        digest: "e5b0af421ea2bfbc1ac8d251d647268087ae82786234c57f757d1f0b90fa8b49",
        url: `./cas/e5b0af421ea2bfbc1ac8d251d647268087ae82786234c57f757d1f0b90fa8b49`,
    })
    
    cachedInputFiles.set("/fonts/LiberationSans-Bold.ttf", {
        digest: "d723d5a272970aedf296ef6fc628180df6074bce7769701ea9e0d222c052668c",
        url: `./cas/d723d5a272970aedf296ef6fc628180df6074bce7769701ea9e0d222c052668c`,
    })
    
    cachedInputFiles.set("/fonts/LiberationSans-Italic.ttf", {
        digest: "e27e6da1f5bbba630d635b8cc2916f84f195735865ea539687df962ae5a98e72",
        url: `./cas/e27e6da1f5bbba630d635b8cc2916f84f195735865ea539687df962ae5a98e72`,
    })
    
    cachedInputFiles.set("/fonts/LiberationSans-BoldItalic.ttf", {
        digest: "24b7cf0d06040c9a1b16efc528dc2966a407288938dfa169ee7fe584140a3393",
        url: `./cas/24b7cf0d06040c9a1b16efc528dc2966a407288938dfa169ee7fe584140a3393`,
    })
    
    cachedInputFiles.set("/fonts/LiberationSerif-Regular.ttf", {
        digest: "26cd653d3312cee66f1d4f2c1065ba2ad324abd411b298f771bf7057e213d723",
        url: `./cas/26cd653d3312cee66f1d4f2c1065ba2ad324abd411b298f771bf7057e213d723`,
    })
    
    cachedInputFiles.set("/fonts/LiberationSerif-Bold.ttf", {
        digest: "7a68170c1129e294639770c83f79033baaa59e384d561e979bbfc5ce11fc9854",
        url: `./cas/7a68170c1129e294639770c83f79033baaa59e384d561e979bbfc5ce11fc9854`,
    })
    
    cachedInputFiles.set("/fonts/LiberationMono-Regular.ttf", {
        digest: "a9b21391536aec1c8fad37f2d5f24750e7f2d63cd86bccbb2463b6e17005f52e",
        url: `./cas/a9b21391536aec1c8fad37f2d5f24750e7f2d63cd86bccbb2463b6e17005f52e`,
    })
    
    cachedInputFiles.set("/fonts/LiberationMono-Bold.ttf", {
        digest: "51024fd54bd726167996a9ed45ceb2ccae93be89a848045dd6b715856cb1561d",
        url: `./cas/51024fd54bd726167996a9ed45ceb2ccae93be89a848045dd6b715856cb1561d`,
    })
    
    return cachedInputFiles
}

async function fetchBytes(url) {
    const r = await fetch(url)
    if (!r.ok) {
        throw new Error(`Failed to fetch ${url}: ${r.status} ${r.statusText}`)
    }
    return new Uint8Array(await r.arrayBuffer())
}

async function preloadAllInputFiles() {
    if (preloadAllInputsPromise) {
        await preloadAllInputsPromise
        return
    }

    const files = getCachedInputFiles()
    preloadAllInputsPromise = Promise.all(
        Array.from(files.values()).map(async (entry) => {
            if (!entry.bytes) {
                entry.bytes = await fetchBytes(entry.url)
            }
        }),
    ).then(() => undefined)

    await preloadAllInputsPromise
}

function loadInputFileIntoInstance(instance, virtualPath, bytes) {
    const fullPath = virtualPath
    const parent = fullPath.substring(0, fullPath.lastIndexOf("/"))
    if (parent) {
        instance.FS.mkdirTree(parent)
    }
    instance.FS.writeFile(fullPath, bytes)
    try {
        // Make input read-only inside the FS
        instance.FS.chmod(fullPath, 0o444)
    } catch (e) {
        // ignore
    }
}

async function populateInstanceInputFiles(instance) {
    await preloadAllInputFiles()

    const files = getCachedInputFiles()
    for (const [virtualPath, entry] of files.entries()) {
        if (!entry.bytes) {
            throw new Error(`Input not loaded: ${virtualPath}`)
        }
        loadInputFileIntoInstance(instance, virtualPath, entry.bytes)
    }
}

function applyDepthCueing(geometry, previewStyle) {
    const pos = geometry.getAttribute("position")
    if (!pos || pos.count < 3) {
        return
    }
    const baseColors = geometry.getAttribute("color")
    const useFaceColors = previewStyle === "colors"

    let minZ = Infinity
    let maxZ = -Infinity
    for (let i = 0; i < pos.count; i++) {
        const z = pos.getZ(i)
        if (z < minZ) minZ = z
        if (z > maxZ) maxZ = z
    }

    const range = maxZ - minZ
    if (!isFinite(range) || range <= 0) {
        return
    }

    const colors = new Float32Array(pos.count * 3)
    for (let i = 0; i < pos.count; i++) {
        const z = pos.getZ(i)
        const t = (z - minZ) / range
        const k = i * 3

        if (useFaceColors && baseColors) {
            const r = baseColors.getX(i)
            const g = baseColors.getY(i)
            const b = baseColors.getZ(i)
            // Keep the OpenSCAD color hue, but vary luminance with Z so
            // pockets and vertical surfaces remain readable. Colored
            // models need a narrower luminance range than the default
            // gray preview or saturated colors wash out.
            colors[k] = (r + (1 - r) * 0.08) * (1 - t) + (r * 0.78) * t
            colors[k + 1] = (g + (1 - g) * 0.08) * (1 - t) + (g * 0.78) * t
            colors[k + 2] = (b + (1 - b) * 0.08) * (1 - t) + (b * 0.78) * t
        } else {
            const c = DEFAULT_BOTTOM_COLOR.clone().lerp(DEFAULT_TOP_COLOR, t)
            colors[k] = c.r
            colors[k + 1] = c.g
            colors[k + 2] = c.b
        }
    }
    geometry.setAttribute("color", new THREE.BufferAttribute(colors, 3))
}

async function geometryToGlb(geometry, previewStyle) {
    if (geometry.index) {
        // Keep vertex colors stable for per-face colored geometry.
        geometry = geometry.toNonIndexed()
    }
    if (!geometry.getAttribute("normal")) {
        geometry.computeVertexNormals()
    }

    const neutralLighting = previewStyle === "colors"
    const material = new THREE.MeshStandardMaterial({
        color: 0xc4d0dd,
        metalness: neutralLighting ? 0.0 : 0.8,
        roughness: neutralLighting ? 0.55 : 0.4,
        flatShading: true,
        vertexColors: true,
    })
    const mesh = new THREE.Mesh(geometry, material)
    // OpenSCAD uses mm; glTF uses meters.
    mesh.scale.setScalar(0.001)

    const scene = new THREE.Scene()
    scene.add(mesh)

    // Add a few basic lights so the exported GLB shades nicely even without an HDR environment.
    const lightA = new THREE.DirectionalLight(neutralLighting ? 0xffffff : 0xd6629e, neutralLighting ? 4 : 20) // top right
    lightA.position.set(1000, 1000, 1000) // north east, top
    lightA.lookAt(0, 0, 0)
    scene.add(lightA)

    const lightB = new THREE.DirectionalLight(neutralLighting ? 0xffffff : 0x5571a8, neutralLighting ? 2.5 : 20) // top left
    lightB.position.set(-1000, 1000, 1000) // north west, top
    lightB.lookAt(0, 0, 0)
    scene.add(lightB)

    const lightC = new THREE.DirectionalLight(neutralLighting ? 0xffffff : 0xbf86bb, neutralLighting ? 1 : 15) // bottom
    lightC.position.set(0, -1000, -1000) // south, bottom
    lightC.lookAt(0, 0, 0)
    scene.add(lightC)

    const lightD = new THREE.DirectionalLight(neutralLighting ? 0xffffff : 0xbf86bb, neutralLighting ? 1.5 : 15) // front
    lightD.position.set(0, -1000, 1000) // south, top
    lightD.lookAt(0, 0, 0)
    scene.add(lightD)

    return await new Promise((resolve, reject) => {
        const exporter = new GLTFExporter()
        exporter.parse(
            scene,
            (result) => {
                if (result instanceof ArrayBuffer) {
                    resolve(result)
                } else {
                    reject(new Error("Expected binary glTF (ArrayBuffer)"))
                }
            },
            (error) => reject(error),
            { binary: true },
        )
    })
}

function offBytesToMesh(offBytes) {
    const text = new TextDecoder().decode(offBytes)
    return parseOffMesh(text)
}

async function offMeshToGlb(mesh, previewStyle) {
    const geometry = new THREE.BufferGeometry()
    geometry.setAttribute("position", new THREE.BufferAttribute(mesh.positions, 3))
    if (mesh.colors) {
        geometry.setAttribute("color", new THREE.BufferAttribute(mesh.colors, 3))
    }
    applyDepthCueing(geometry, previewStyle)
    return geometryToGlb(geometry, previewStyle)
}

async function createInstance() {
    const instance = await OpenSCAD({
        noInitialRun: true,
        print: logInfo,
        printErr: logInfo,
    })

    // OpenSCAD uses fontconfig for text() rendering.
    // In WASM there is no system fontconfig, so we ship a small config + fonts.
    // The Emscripten runtime exposes process environment via instance.ENV.
    // Set this before calling into OpenSCAD.
    if (instance.ENV) {
        instance.ENV.FONTCONFIG_PATH = "/fonts"
        instance.ENV.FONTCONFIG_FILE = "/fonts/fonts.conf"
        instance.ENV.HOME = "/tmp"
    }
    instance.FS.mkdirTree("/tmp/fontconfig")
    return instance
}

async function renderOnce({ input, normalParams, additionalParams, previewStyle }) {
    const instance = await createInstance()

    // Eagerly fetch all inputs once (parallel), then materialize them in each
    // fresh OpenSCAD instance.
    if (!getCachedInputFiles().has(input)) {
        throw new Error(`Unknown input file: ${input}`)
    }
    await populateInstanceInputFiles(instance)

    const stringifiedParameters = {}
    for (const [k, v] of Object.entries(normalParams)) {
        // Parameter set files use unquoted strings for string parameters.
        stringifiedParameters[k] = typeof v === "string" ? v : JSON.stringify(v)
    }
    logInfo("Parameters:", stringifiedParameters)
    instance.FS.writeFile(
        "/parameters.json",
        JSON.stringify({
            fileFormatVersion: 1,
            parameterSets: {
                single: stringifiedParameters,
            },
        }),
    )

    const output = "/output.off"
    try {
        instance.FS.unlink(output)
    } catch (e) {
        // ignore
    }
    try {
        instance.FS.unlink("/camera-summary.json")
    } catch (e) {
        // ignore
    }
    const args = [
        input,
        "-o",
        output,
        
        "--export-format=off",
        "-p",
        "/parameters.json",
        "-P",
        "single",
        "--summary",
        "camera",
        "--summary-file",
        "/camera-summary.json",
    ]
    for (const [k, v] of Object.entries(additionalParams)) {
        // -D expects an OpenSCAD expression; JSON happens to be close enough for our value types.
        if (k === "batch_label_data") {
            // raw OpenSCAD list entries, wrapped in brackets; only used by the batch exporter
            args.push("-D", `batch_label_data=[${v}]`)
            continue
        }
        args.push("-D", `${k}=${JSON.stringify(v)}`)
    }
    logInfo("Line:", args)
    try {
        instance.callMain(args)
        const offBytes = instance.FS.readFile(output)
        const mesh = offBytesToMesh(offBytes)
        const glb = await offMeshToGlb(mesh, previewStyle || "shaded")
        const stl = offMeshToBinaryStl(mesh)
        const threemf = offMeshTo3mf(mesh)
        let camera = null
        try {
            const summaryBytes = instance.FS.readFile("/camera-summary.json", { encoding: "utf8" })
            const summary = JSON.parse(summaryBytes)
            if (summary && summary.camera) {
                camera = summary.camera
            }
        } catch (e) {
            logInfo("No camera summary available:", e)
        }
        self.postMessage({
            type: "ok",
            glb: glb,
            stl: stl,
            threemf: threemf,
            camera: camera,
        })
    } catch (e) {
        logError(e)
        self.postMessage({
            type: "error",
            error: formatErrorForMessage(e),
            stack: String(e && e.stack ? e.stack : ""),
            log: currentLog,
        })
    }
}

self.addEventListener("message", (event) => {
    const msg = event && event.data
    if (!msg || typeof msg !== "object") {
        return
    }

    // Serialize OpenSCAD runs to avoid concurrent FS/wasm access.
    runQueue = runQueue.then(async () => {
        if (msg.type !== "render") {
            return
        }
        currentLog = ""
        currentLogTruncated = false
        await renderOnce({
            input: msg.input,
            normalParams: msg.normalParams,
            additionalParams: msg.additionalParams,
            previewStyle: msg.previewStyle,
        })
    })
    runQueue.catch((e) => {
        logError(e)
        self.postMessage({
            type: "error",
            error: formatErrorForMessage(e),
            stack: String(e && e.stack ? e.stack : ""),
            log: currentLog,
        })
    })
})