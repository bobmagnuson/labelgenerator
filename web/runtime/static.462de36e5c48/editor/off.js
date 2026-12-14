const HEADER_RE = /^(?:C)?OFF$/;

function normalizeColorComponent(value) {
    if (value > 1) {
        return value / 255;
    }
    return value;
}

function parseColor(tokens, cursor, available) {
    if (available < 3) {
        return null;
    }
    const r = Number(tokens[cursor]);
    const g = Number(tokens[cursor + 1]);
    const b = Number(tokens[cursor + 2]);
    if (![r, g, b].every(Number.isFinite)) {
        return null;
    }
    return [
        normalizeColorComponent(r),
        normalizeColorComponent(g),
        normalizeColorComponent(b),
    ];
}

function tokenizeOffLines(text) {
    const lines = [];
    for (const line of text.split(/\r?\n/)) {
        const uncommented = line.replace(/#.*/, "").trim();
        if (uncommented) {
            lines.push(uncommented.split(/\s+/));
        }
    }
    return lines;
}

/**
 * Parse OFF/COFF text into non-indexed triangle data.
 *
 * OpenSCAD writes face colors at the end of face records for colored models.
 * COFF vertex colors are also supported so the parser remains useful for
 * generic colored OFF files.
 */
export function parseOffMesh(text) {
    const lines = tokenizeOffLines(text);
    if (lines.length === 0) {
        throw new Error("Empty OFF file");
    }

    const firstLine = lines.shift();
    const header = firstLine.shift();
    if (!HEADER_RE.test(header)) {
        throw new Error(`Unsupported OFF header: ${header}`);
    }
    const hasVertexColors = header.includes("C");

    const countsLine = firstLine.length > 0 ? firstLine : lines.shift();
    if (!countsLine) {
        throw new Error("Missing OFF counts");
    }
    const vertexCount = Number(countsLine[0]);
    const faceCount = Number(countsLine[1]);
    if (!Number.isInteger(vertexCount) || vertexCount < 0) {
        throw new Error("Invalid OFF vertex count");
    }
    if (!Number.isInteger(faceCount) || faceCount < 0) {
        throw new Error("Invalid OFF face count");
    }

    const vertices = [];
    const vertexColors = [];
    for (let i = 0; i < vertexCount; i++) {
        const line = lines.shift();
        if (!line) {
            throw new Error(`Missing OFF vertex ${i}`);
        }
        const x = Number(line[0]);
        const y = Number(line[1]);
        const z = Number(line[2]);
        if (![x, y, z].every(Number.isFinite)) {
            throw new Error(`Invalid OFF vertex ${i}`);
        }
        vertices.push([x, y, z]);
        if (hasVertexColors) {
            const color = parseColor(line, 3, line.length - 3);
            if (!color) {
                throw new Error(`Invalid OFF color for vertex ${i}`);
            }
            vertexColors.push(color);
        }
    }

    const positions = [];
    const colors = [];
    let hasColors = false;

    for (let i = 0; i < faceCount; i++) {
        const line = lines.shift();
        if (!line) {
            throw new Error(`Missing OFF face ${i}`);
        }
        let cursor = 0;
        const points = Number(line[cursor++]);
        if (!Number.isInteger(points) || points < 3) {
            throw new Error(`Invalid OFF face ${i}`);
        }
        const indices = [];
        for (let j = 0; j < points; j++) {
            const index = Number(line[cursor++]);
            if (!Number.isInteger(index) || index < 0 || index >= vertexCount) {
                throw new Error(`Invalid OFF vertex index ${index} in face ${i}`);
            }
            indices.push(index);
        }

        const remainingFaceTokens = line.length - cursor;
        const faceColor = parseColor(line, cursor, remainingFaceTokens);
        if (faceColor) {
            hasColors = true;
        } else if (hasVertexColors) {
            hasColors = true;
        }

        for (let j = 1; j < points - 1; j++) {
            for (const index of [indices[0], indices[j], indices[j + 1]]) {
                positions.push(...vertices[index]);
                const color = faceColor || vertexColors[index] || [1, 1, 1];
                colors.push(...color);
            }
        }
    }

    return {
        positions: new Float32Array(positions),
        colors: hasColors ? new Float32Array(colors) : null,
    };
}

function triangleNormal(positions, offset) {
    const ax = positions[offset];
    const ay = positions[offset + 1];
    const az = positions[offset + 2];
    const bx = positions[offset + 3];
    const by = positions[offset + 4];
    const bz = positions[offset + 5];
    const cx = positions[offset + 6];
    const cy = positions[offset + 7];
    const cz = positions[offset + 8];

    const ux = bx - ax;
    const uy = by - ay;
    const uz = bz - az;
    const vx = cx - ax;
    const vy = cy - ay;
    const vz = cz - az;

    let nx = uy * vz - uz * vy;
    let ny = uz * vx - ux * vz;
    let nz = ux * vy - uy * vx;
    const length = Math.hypot(nx, ny, nz);
    if (length > 0) {
        nx /= length;
        ny /= length;
        nz /= length;
    }
    return [nx, ny, nz];
}

export function offMeshToBinaryStl(mesh) {
    const positions = mesh.positions;
    if (positions.length % 9 !== 0) {
        throw new Error("OFF mesh positions are not triangulated");
    }
    const triangleCount = positions.length / 9;
    const bytes = new ArrayBuffer(84 + triangleCount * 50);
    const view = new DataView(bytes);
    const header = new TextEncoder().encode("Generated from OFF by web-openscad-editor");
    new Uint8Array(bytes, 0, Math.min(header.length, 80)).set(header.slice(0, 80));
    view.setUint32(80, triangleCount, true);

    let cursor = 84;
    for (let i = 0; i < positions.length; i += 9) {
        const normal = triangleNormal(positions, i);
        for (const value of normal) {
            view.setFloat32(cursor, value, true);
            cursor += 4;
        }
        for (let j = 0; j < 9; j++) {
            view.setFloat32(cursor, positions[i + j], true);
            cursor += 4;
        }
        view.setUint16(cursor, 0, true);
        cursor += 2;
    }

    return new Uint8Array(bytes);
}

// ── 3MF export: one mesh per colour, so a slicer can print each in its own filament ──

const CRC_TABLE = (() => {
    const table = new Uint32Array(256);
    for (let n = 0; n < 256; n++) {
        let c = n;
        for (let k = 0; k < 8; k++) {
            c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1;
        }
        table[n] = c >>> 0;
    }
    return table;
})();

function crc32(bytes) {
    let crc = 0xffffffff;
    for (let i = 0; i < bytes.length; i++) {
        crc = CRC_TABLE[(crc ^ bytes[i]) & 0xff] ^ (crc >>> 8);
    }
    return (crc ^ 0xffffffff) >>> 0;
}

// A zip with stored (uncompressed) entries, which is all a 3MF needs
function zipStore(files) {
    const encoder = new TextEncoder();
    const entries = files.map(({ name, text }) => {
        const nameBytes = encoder.encode(name);
        const data = encoder.encode(text);
        return { nameBytes, data, crc: crc32(data) };
    });
    let size = 22;
    for (const e of entries) {
        size += 30 + e.nameBytes.length + e.data.length + 46 + e.nameBytes.length;
    }
    const out = new Uint8Array(size);
    const view = new DataView(out.buffer);
    let pos = 0;
    const offsets = [];
    for (const e of entries) {
        offsets.push(pos);
        view.setUint32(pos, 0x04034b50, true);
        view.setUint16(pos + 4, 20, true);
        view.setUint16(pos + 6, 0x0800, true); // UTF-8 names
        view.setUint16(pos + 8, 0, true); // stored
        view.setUint16(pos + 10, 0, true);
        view.setUint16(pos + 12, 0x21, true); // 1980-01-01
        view.setUint32(pos + 14, e.crc, true);
        view.setUint32(pos + 18, e.data.length, true);
        view.setUint32(pos + 22, e.data.length, true);
        view.setUint16(pos + 26, e.nameBytes.length, true);
        view.setUint16(pos + 28, 0, true);
        out.set(e.nameBytes, pos + 30);
        out.set(e.data, pos + 30 + e.nameBytes.length);
        pos += 30 + e.nameBytes.length + e.data.length;
    }
    const centralStart = pos;
    entries.forEach((e, i) => {
        view.setUint32(pos, 0x02014b50, true);
        view.setUint16(pos + 4, 20, true);
        view.setUint16(pos + 6, 20, true);
        view.setUint16(pos + 8, 0x0800, true);
        view.setUint16(pos + 10, 0, true);
        view.setUint16(pos + 12, 0, true);
        view.setUint16(pos + 14, 0x21, true);
        view.setUint32(pos + 16, e.crc, true);
        view.setUint32(pos + 20, e.data.length, true);
        view.setUint32(pos + 24, e.data.length, true);
        view.setUint16(pos + 28, e.nameBytes.length, true);
        view.setUint32(pos + 42, offsets[i], true);
        out.set(e.nameBytes, pos + 46);
        pos += 46 + e.nameBytes.length;
    });
    view.setUint32(pos, 0x06054b50, true);
    view.setUint16(pos + 8, entries.length, true);
    view.setUint16(pos + 10, entries.length, true);
    view.setUint32(pos + 12, pos - centralStart, true);
    view.setUint32(pos + 16, centralStart, true);
    return out;
}

function hexColor(rgb) {
    return (
        "#" +
        rgb
            .map((v) =>
                Math.round(Math.min(1, Math.max(0, v)) * 255)
                    .toString(16)
                    .padStart(2, "0"),
            )
            .join("")
            .toUpperCase()
    );
}

/**
 * Build a 3MF from a parsed OFF mesh, in the form Bambu Studio / OrcaSlicer read
 * as a multi colour model with no extra work (the same layout MakerWorld uses):
 * one mesh whose triangles carry a paint_color, the first colour (the label) as
 * filament 1 and the second (icon and text) as filament 2, and a project config
 * that declares those filaments. Other slicers see it as a single plain mesh.
 */
export function offMeshTo3mf(mesh, name = "label") {
    const positions = mesh.positions;
    const triangleCount = positions.length / 9;
    const colors = []; // distinct colours in order of first appearance
    const triangleColor = new Uint8Array(triangleCount);
    for (let t = 0; t < triangleCount; t++) {
        const c = mesh.colors
            ? hexColor([mesh.colors[t * 9], mesh.colors[t * 9 + 1], mesh.colors[t * 9 + 2]])
            : "#CCCCCC";
        let i = colors.indexOf(c);
        if (i < 0) {
            i = colors.length;
            colors.push(c);
        }
        triangleColor[t] = i;
    }

    // Bambu's paint_color for filament n (1-based) is n << 2, written as hex
    const paint = (i) => (i === 0 ? "4" : i === 1 ? "8" : "0C");

    const f = (v) => String(Math.round(v * 10000) / 10000);
    const index = new Map();
    let vertices = "";
    let triangles = "";
    for (let t = 0; t < triangleCount; t++) {
        const ids = [];
        for (let k = 0; k < 3; k++) {
            const o = t * 9 + k * 3;
            const key = f(positions[o]) + " " + f(positions[o + 1]) + " " + f(positions[o + 2]);
            let id = index.get(key);
            if (id === undefined) {
                id = index.size;
                index.set(key, id);
                vertices += `<vertex x="${f(positions[o])}" y="${f(positions[o + 1])}" z="${f(positions[o + 2])}"/>`;
            }
            ids.push(id);
        }
        const p = colors.length > 1 && triangleColor[t] < 3 ? ` paint_color="${paint(triangleColor[t])}"` : "";
        triangles += `<triangle v1="${ids[0]}" v2="${ids[1]}" v3="${ids[2]}"${p}/>`;
    }

    const model =
        `<?xml version="1.0" encoding="UTF-8"?>\n` +
        `<model unit="millimeter" xml:lang="en-US" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">\n` +
        `<metadata name="Title">${name}</metadata>\n` +
        `<resources>\n<object id="1" name="${name}" type="model"><mesh><vertices>${vertices}</vertices>` +
        `<triangles>${triangles}</triangles></mesh></object>\n</resources>\n` +
        `<build><item objectid="1" printable="1"/></build>\n</model>\n`;

    // Declares the filaments, so paint_color 8 means something. Bambu fills in the rest.
    const n = Math.min(colors.length, 3);
    const list = (v) => "[" + Array.from({ length: n }, () => JSON.stringify(v)).join(", ") + "]";
    const filamentColours = "[" + colors.slice(0, n).map((c) => JSON.stringify(c + "FF")).join(", ") + "]";
    const settings = `{
    "filament_colour": ${filamentColours},
    "filament_type": ${list("PLA")},
    "filament_map": ${list("1")},
    "flush_volumes_matrix": [${Array.from({ length: n * n }, (_, i) => JSON.stringify(i % (n + 1) === 0 ? "0" : "90")).join(", ")}]
}
`;

    return zipStore([
        {
            name: "[Content_Types].xml",
            text: `<?xml version="1.0" encoding="UTF-8"?>\n<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/><Default Extension="config" ContentType="text/xml"/></Types>\n`,
        },
        {
            name: "_rels/.rels",
            text: `<?xml version="1.0" encoding="UTF-8"?>\n<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Target="/3D/3dmodel.model" Id="rel-1" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>\n`,
        },
        { name: "3D/3dmodel.model", text: model },
        { name: "Metadata/project_settings.config", text: settings },
    ]);
}
