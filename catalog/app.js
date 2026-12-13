// Label Generator, Catalog.
//
// The parts (categories, types, bolt drives and tips) and the way each part's
// label text is written come from gridfinity_bin_label.scad itself: its
// customizer dropdowns and its "parts" table. The sizes offered come from
// sizes.js. Labels are rendered by the configurator's own OpenSCAD worker:
// one label for the preview, the whole tray through the .scad's batch
// exporter for the plate.

import { CONFIG } from "./config.js";
import { sizesFor } from "./sizes.js";

const STORE = "labelgen.catalog.v1";
const TRAYS = "labelgen.catalog.trays.v1";
const BED = 250;              // usable plate, mm (a 256 mm bed less a margin)
const GAP = 3;                // between labels on the plate, as the .scad lays them out
const ROW = 12;               // row pitch of the .scad's batch layout
const LABEL_LEN = { 1: 35.8, 2: 77.8, 3: 119.8 };
const HEADS_WITHOUT_DRIVE = ["Hex head"];
const HEADS_WITHOUT_TIP = ["Grub screw"];

const $ = (id) => document.getElementById(id);
const el = (tag, attrs = {}, ...kids) => {
    const n = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs)) {
        if (v === undefined || v === null || v === false) continue;
        if (k === "class") n.className = v;
        else if (k.startsWith("on")) n.addEventListener(k.slice(2), v);
        else if (k === "text") n.textContent = v;
        else n.setAttribute(k, v === true ? "" : v);
    }
    for (const kid of kids.flat()) if (kid !== null && kid !== undefined && kid !== false)
        n.append(kid instanceof Node ? kid : document.createTextNode(String(kid)));
    return n;
};
const slug = (s) => String(s).toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_|_$/g, "");
const fmtLen = (n) => (Math.round(n * 10) / 10).toString();

// ------------------------------------------------------------------ the .scad
let SCAD = null;   // { dd: {param: {def, options}}, typeParam: {cat: param}, styles: {"Cat/Type": style} }

function parseScad(src) {
    const dd = {};
    const reDrop = /^(\w+)\s*=\s*(?:"([^"]*)"|([-\d.]+))\s*;\s*\/\/\s*\[([^\]\n]*)\]/gm;
    for (const m of src.matchAll(reDrop)) {
        dd[m[1]] = { def: m[2] !== undefined ? m[2] : Number(m[3]), options: m[4].split(",").map((s) => s.trim()) };
    }
    const typeParam = {};
    for (const m of src.matchAll(/\(Category == "(\w+)"\)\s*\?\s*\["\1",\s*(\w+)/g)) typeParam[m[1]] = m[2];
    const fallback = src.match(/\[\s*"(\w+)",\s*(\w+)\s*\];\s*\n\s*\n?\s*part\s*=/);
    if (fallback) typeParam[fallback[1]] = fallback[2];
    const styles = {};
    const block = src.match(/^parts\s*=\s*\[([\s\S]*?)^\];/m);
    if (block) for (const m of block[1].matchAll(/\[\s*"([^"]+)",\s*"([^"]+)",\s*[^,]+,\s*"(\w+)"/g))
        styles[m[1] + "/" + m[2]] = m[3];
    if (!dd.Category) throw new Error("No Category dropdown found in the .scad");
    for (const c of dd.Category.options) if (!typeParam[c]) typeParam[c] = c + "_type";
    return { dd, typeParam, styles, fields: parseFields(src) };
}

// Every customizer field above [Hidden], with its section, default, kind and
// the comment above it, read the way OpenSCAD's customizer reads them:
// "// [a, b]" a dropdown, "// [min:step:max]" a slider, "// color" a colour.
function parseFields(src) {
    const fields = {};
    let section = "", help = [];
    for (const raw of src.split(/\r?\n/)) {
        const line = raw.trim();
        const sec = line.match(/^\/\*\s*\[([^\]]+)\]\s*\*\/$/);
        if (sec) { section = sec[1]; help = []; if (section === "Hidden") break; continue; }
        if (!line) { help = []; continue; }
        if (line.startsWith("//")) { help.push(line.replace(/^\/\/\s*/, "")); continue; }
        const m = line.match(/^(\$?\w+)\s*=\s*("([^"]*)"|true|false|-?[\d.]+)\s*;\s*(?:\/\/\s*(.*))?$/);
        if (m) {
            const [, name, rawv, str, note = ""] = m;
            const def = str !== undefined ? str : rawv === "true" ? true : rawv === "false" ? false : Number(rawv);
            const f = { name, section, def, help: help.join(" ") };
            const ann = note.trim();
            const range = ann.match(/^\[\s*(-?[\d.]+)\s*:\s*(-?[\d.]+)\s*(?::\s*(-?[\d.]+)\s*)?\]$/);
            if (ann === "color") f.kind = "color";
            else if (range) {
                f.kind = "number";
                f.min = Number(range[1]);
                if (range[3] !== undefined) { f.step = Number(range[2]); f.max = Number(range[3]); } else f.max = Number(range[2]);
            } else if (/^\[.*\]$/.test(ann)) {
                f.kind = "select";
                f.options = ann.slice(1, -1).split(",").map((s) => s.trim()).filter(Boolean).map((s) => {
                    const value = typeof def === "number" ? Number(s.split(":")[0]) : s;
                    const text = typeof def === "number" ? (s.split(":")[1] || s.split(":")[0]) : (s.includes(":") ? s.slice(s.indexOf(":") + 1) : s);
                    return { value, text };
                });
            } else f.kind = typeof def === "number" ? "number" : typeof def === "boolean" ? "bool" : "text";
            fields[name] = f;
        }
        help = [];
    }
    return fields;
}

const categories = () => SCAD.dd.Category.options;
const typesOf = (cat) => (SCAD.dd[SCAD.typeParam[cat]] || { options: [] }).options;
const styleOf = (cat, type) => SCAD.styles[cat + "/" + type] || SCAD.styles[cat + "/*"] || "size";

// "grid": diameter x length, "list": diameter only, "text": custom lines
function modeOf(cat, type) {
    const s = styleOf(cat, type);
    if (s === "custom") return "text";
    if (s === "diameter") return "list";
    return "grid";
}

function labelText(it) {
    const s = styleOf(it.cat, it.type);
    if (s === "custom") return [it.l1, it.l2].filter(Boolean).join(" / ") || "(blank)";
    if (s === "diameter") return it.d;
    if (s === "optional" && !(it.len > 0)) return it.d;
    return it.d + "x" + fmtLen(it.len);
}


// ------------------------------------------------------------------ state
const state = {
    cat: null,
    type: {},            // last type picked per category
    drive: null, tip: null,
    tray: [],            // {cat, type, drive, tip, d, len, l1, l2}
    extra: {},           // sizes typed in, per part: {dias: [], lens: []}
    settings: {},
    fmt: "threemf",
    preview: "label",
    selected: null,      // key of the tray label last previewed
};

// ------------------------------------------------------------------ customization
// The fields of these sections of the .scad (its customizer settings other than
// the part itself), so a field added there shows up here too.
const CUSTOM_GROUPS = [
    { title: "Label", sections: ["Label customization"], extra: ["Icon_length"] },
    { title: "Text", sections: ["Text customization"] },
    { title: "Shape and detail", sections: ["Settings for nerds"], folded: true },
];
const NICE = {
    Y_units: "Label size", Icon_position: "Icon", Icon_parts: "Icon shows", Icon_length: "Icon length", Head_icon: "Head icon", Drive_icon: "Drive icon",
    Label_color: "Label colour", Content_color: "Text and icon colour",
    text_font: "Font", Font_Style: "Font style", text_type: "Text", text_size: "Text size",
    raised_text_height: "Raised height", flush_text_depth: "Inlay depth", width: "Label width", height: "Label thickness",
    radius: "Corner radius", champfer: "Chamfer", $fs: "Smallest facet", $fa: "Facet angle",
};
const OPT_TEXT = {
    Y_units: { 1: "1u", 2: "2u", 3: "3u" },
    Icon_position: { Center: "Above", Left: "Left", "No icon": "None" },
    Icon_parts: { "Whole icon": "Whole", "First part only": "First view" },
    Icon_length: { Fixed: "Fixed", "Real length": "Real" },
    text_type: { "Raised Text": "Raised", "Flush Text": "Flush", "Face down": "Face down" },
};
const UNIT = { text_size: "mm", raised_text_height: "mm", flush_text_depth: "mm", width: "mm", height: "mm", radius: "mm", champfer: "mm", $fs: "mm", $fa: "°" };
// The app's OpenSCAD only carries these fonts (the .scad's list is MakerWorld's,
// and any font missing here quietly falls back to Liberation Sans).
const FONTS = {
    "Liberation Sans": ["Bold", "Regular", "Italic", "Bold Italic"],
    "Liberation Serif": ["Bold", "Regular"],
    "Liberation Mono": ["Bold", "Regular"],
};

function customFields() {
    return CUSTOM_GROUPS.map((g) => {
        const all = Object.values(SCAD.fields);
        const list = all.filter((f) => g.sections.includes(f.section) && f.kind !== "text" && f.kind !== "bool");
        for (const name of g.extra || []) {
            const f = SCAD.fields[name];
            if (!f || list.includes(f)) continue;
            // next to its kin: Icon_length after the last Icon_ field
            const prefix = name.split("_")[0] + "_";
            let at = -1;
            list.forEach((x, i) => { if (x.name.startsWith(prefix)) at = i; });
            list.splice(at < 0 ? list.length : at + 1, 0, f);
        }
        return { ...g, fields: list };
    });
}

function fieldOptions(f) {
    if (f.name === "text_font") return Object.keys(FONTS).map((v) => ({ value: v, text: v.replace("Liberation ", "") }));
    if (f.name === "Font_Style") {
        const have = FONTS[state.settings.text_font] || FONTS["Liberation Sans"];
        return have.map((v) => ({ value: v, text: v }));
    }
    return (f.options || []).map((o) => ({ value: o.value, text: OPT_TEXT[f.name]?.[o.value] || o.text }));
}

function settingDefault(f) {
    if (f.name === "text_font") return FONTS[f.def] ? f.def : "Liberation Sans";
    return f.def;
}

// a stored value that the field no longer offers falls back to the default
function cleanSetting(f, v) {
    if (v === undefined || v === null) return settingDefault(f);
    if (f.kind === "select") {
        const opts = fieldOptions(f);
        const hit = opts.find((o) => String(o.value) === String(v));
        return hit ? hit.value : (opts.find((o) => String(o.value) === String(settingDefault(f)))?.value ?? opts[0]?.value);
    }
    if (f.kind === "number") { const n = Number(v); return Number.isFinite(n) ? n : f.def; }
    if (f.kind === "color") return /^#[0-9a-f]{6}$/i.test(v) ? String(v).toUpperCase() : f.def;
    return v;
}

function cleanSettings(saved = {}) {
    const out = {};
    // the font first: the styles offered depend on it
    const order = customFields().flatMap((g) => g.fields).sort((a, b) => (a.name === "text_font" ? -1 : b.name === "text_font" ? 1 : 0));
    state.settings = out;
    for (const f of order) out[f.name] = cleanSetting(f, saved[f.name]);
    return out;
}

function save() {
    try {
        localStorage.setItem(STORE, JSON.stringify({
            cat: state.cat, type: state.type, drive: state.drive, tip: state.tip, tray: state.tray,
            extra: state.extra, settings: state.settings, fmt: state.fmt,
        }));
    } catch (e) { /* private window or full: the tray just is not remembered */ }
}

function load() {
    let s = {};
    try { s = JSON.parse(localStorage.getItem(STORE) || "{}"); } catch (e) { s = {}; }
    state.cat = categories().includes(s.cat) ? s.cat : categories()[0];
    state.type = s.type && typeof s.type === "object" ? s.type : {};
    state.drive = s.drive || SCAD.dd.Drive?.def || null;
    state.tip = s.tip || SCAD.dd.Tip?.def || null;
    state.tray = Array.isArray(s.tray) ? s.tray.filter((it) => it && it.cat && it.type) : [];
    state.extra = s.extra && typeof s.extra === "object" ? s.extra : {};
    cleanSettings(s.settings && typeof s.settings === "object" ? s.settings : {});
    state.fmt = s.fmt === "stl" ? "stl" : "threemf";
}

const curType = () => {
    const t = state.type[state.cat];
    const opts = typesOf(state.cat);
    return opts.includes(t) ? t : opts[0];
};
const isBolt = (cat) => cat === "Bolt";
const driveFor = (head) => HEADS_WITHOUT_DRIVE.includes(head) ? "Hex socket" : state.drive;
const tipFor = (head) => HEADS_WITHOUT_TIP.includes(head) ? "Machine" : state.tip;

function partNow() {
    const type = curType();
    return isBolt(state.cat)
        ? { cat: state.cat, type, drive: driveFor(type), tip: tipFor(type) }
        : { cat: state.cat, type, drive: "", tip: "" };
}
const partKey = (it) => [it.cat, it.type, it.drive || "", it.tip || ""].join("|");
const itemKey = (it) => [partKey(it), it.d, it.len || 0, it.l1 || "", it.l2 || ""].join("|");
const inTray = (it) => state.tray.some((t) => itemKey(t) === itemKey(it));

function addItems(items, previewLast = true) {
    let last = null;
    for (const it of items) if (!inTray(it)) { state.tray.push(it); last = it; }
    if (last && previewLast) previewItem(last);
    changed();
}
function removeItems(items) {
    const keys = new Set(items.map(itemKey));
    state.tray = state.tray.filter((t) => !keys.has(itemKey(t)));
    changed();
}
function changed() { save(); renderAll(); }

// ------------------------------------------------------------------ icons for the rail
const RAIL_ICON = {
    Bolt: '<rect x="0" y="3" width="10" height="18" rx="1"/><rect x="10" y="8" width="52" height="8"/>',
    Nut: '<path d="M32 1l9.5 5.5v11L32 23l-9.5-5.5v-11zM32 7.5a4.5 4.5 0 1 0 0 9a4.5 4.5 0 1 0 0-9z" fill-rule="evenodd"/>',
    Washer: '<path d="M32 1a11 11 0 1 1 0 22a11 11 0 1 1 0-22zm0 6a5 5 0 1 0 0 10a5 5 0 1 0 0-10z" fill-rule="evenodd"/>',
    Standoff: '<rect x="8" y="5" width="40" height="14"/><rect x="48" y="9" width="10" height="6"/>',
    Furniture: '<rect x="10" y="8" width="44" height="8" rx="4"/>',
    Bearing: '<path d="M32 1a11 11 0 1 1 0 22a11 11 0 1 1 0-22zm0 4a7 7 0 1 0 0 14a7 7 0 1 0 0-14zm0 3a4 4 0 1 1 0 8a4 4 0 1 1 0-8z" fill-rule="evenodd"/>',
    Magnet: '<rect x="20" y="6" width="24" height="12" rx="2"/>',
    Other: '<rect x="14" y="5" width="36" height="3"/><rect x="14" y="11" width="36" height="3"/><rect x="14" y="17" width="22" height="3"/>',
};
function railIcon(cat) {
    const ns = "http://www.w3.org/2000/svg";
    const svg = document.createElementNS(ns, "svg");
    svg.setAttribute("viewBox", "0 0 64 24");
    svg.setAttribute("aria-hidden", "true");
    svg.innerHTML = RAIL_ICON[cat] || '<rect x="16" y="6" width="32" height="12" rx="3"/>';
    return svg;
}

// ------------------------------------------------------------------ rendering the page
function renderRail() {
    const box = $("rail");
    box.replaceChildren(...categories().map((cat) => {
        const n = state.tray.filter((t) => t.cat === cat).length;
        return el("button", {
            type: "button", class: "railbtn", "aria-current": cat === state.cat ? "true" : "false",
            onclick: () => { state.cat = cat; save(); renderAll(); },
        }, railIcon(cat), cat, n ? el("span", { class: "count", text: n }) : null);
    }));
}

function tileImage(cat, type) {
    if (isBolt(cat)) return `catalog/gallery/bolt_${slug(type)}_${slug(driveFor(type))}_${slug(tipFor(type))}.png`;
    return `catalog/gallery/${slug(cat)}_${slug(type)}.png`;
}

function renderPart() {
    const cat = state.cat, type = curType();
    $("partTitle").textContent = cat + " · " + (isBolt(cat) ? "head" : "type");
    $("tiles").replaceChildren(...typesOf(cat).map((t) => {
        const n = state.tray.filter((it) => it.cat === cat && it.type === t).length;
        const img = el("img", { src: tileImage(cat, t), alt: "", loading: "lazy" });
        img.addEventListener("error", () => img.remove(), { once: true });
        return el("button", {
            type: "button", class: "tile", "aria-pressed": t === type ? "true" : "false",
            onclick: () => { state.type[cat] = t; save(); renderAll(); },
        }, img, t, n ? el("span", { class: "count", text: n }) : null);
    }));

    const opts = $("opts");
    opts.replaceChildren();
    if (isBolt(cat) && SCAD.dd.Drive && SCAD.dd.Tip) {
        const noDrive = HEADS_WITHOUT_DRIVE.includes(type), noTip = HEADS_WITHOUT_TIP.includes(type);
        opts.append(el("span", { class: "lab", text: "Drive" }),
            ...SCAD.dd.Drive.options.map((d) => el("button", {
                type: "button", class: "chip", disabled: noDrive,
                "aria-pressed": driveFor(type) === d ? "true" : "false",
                onclick: () => { state.drive = d; save(); renderAll(); },
            }, d)),
            el("span", { class: "sep" }),
            el("span", { class: "lab", text: "Tip" }),
            ...SCAD.dd.Tip.options.map((t) => el("button", {
                type: "button", class: "chip", disabled: noTip,
                "aria-pressed": tipFor(type) === t ? "true" : "false",
                onclick: () => { state.tip = t; save(); renderAll(); },
            }, t)));
    }
}

function sizesNow() {
    const p = partNow();
    const base = sizesFor(p.cat, p.type);
    const ex = state.extra[p.cat + "/" + p.type] || {};
    const dias = [...new Set([...(base.dias || []), ...(ex.dias || [])])];
    const lens = [...new Set([...(base.lens || []), ...(ex.lens || [])])].sort((a, b) => a - b);
    // labels already in the tray for this part keep their row and column
    for (const t of state.tray) if (partKey(t) === partKey(p)) {
        if (!dias.includes(t.d)) dias.push(t.d);
        if (modeOf(p.cat, p.type) === "grid" && !lens.includes(t.len)) lens.push(t.len);
    }
    lens.sort((a, b) => a - b);
    return { dias, lens };
}

function cellState(it) {
    if (inTray(it)) return "on";
    const sameSize = state.tray.some((t) => t.cat === it.cat && t.d === it.d && (t.len || 0) === (it.len || 0));
    return sameSize ? "had" : "";
}

// drag across cells: the first cell decides whether the drag adds or removes
let paint = null;
function cellHandlers(it) {
    return {
        onpointerdown: (e) => {
            if (e.button !== 0) return;
            e.preventDefault();
            paint = { add: !inTray(it), done: new Set() };
            applyPaint(it);
        },
        onkeydown: (e) => {
            if (e.key === "Enter" || e.key === " ") { e.preventDefault(); inTray(it) ? removeItems([it]) : addItems([it]); }
        },
    };
}
function applyPaint(it) {
    if (!paint || paint.done.has(itemKey(it))) return;
    paint.done.add(itemKey(it));
    if (paint.add) addItems([it], true); else removeItems([it]);
}
document.addEventListener("pointermove", (e) => {
    if (!paint) return;
    const c = document.elementFromPoint(e.clientX, e.clientY)?.closest?.(".cell");
    if (c && c._item) applyPaint(c._item);
});
document.addEventListener("pointerup", () => { paint = null; });
document.addEventListener("pointercancel", () => { paint = null; });

function makeCell(it, text, label) {
    const st = cellState(it);
    const b = el("button", {
        type: "button", class: "cell" + (st ? " " + st : ""), "aria-pressed": st === "on" ? "true" : "false",
        "aria-label": label, ...cellHandlers(it),
    }, text !== undefined ? text : (st === "on" ? "✓" : st === "had" ? "•" : ""));
    b._item = it;
    return b;
}

function toggleAll(items) {
    if (items.every(inTray)) removeItems(items); else addItems(items);
}

function renderGrid() {
    const p = partNow();
    const mode = modeOf(p.cat, p.type);
    const detail = isBolt(p.cat) ? `${p.type}, ${p.drive.toLowerCase()}${p.tip === "Wood" ? ", wood" : ""}` : p.type;
    $("sizeTitle").textContent = (mode === "text" ? "Text · " : "Sizes · ") + detail;
    const grid = $("grid"), adder = $("adder");
    adder.replaceChildren();
    $("legend").hidden = mode === "text";

    if (mode === "text") {
        $("sizeHint").textContent = "Each label gets its own text, one or two lines";
        grid.replaceChildren(el("p", { class: "hint", style: "margin:0" },
            "Type the text and add it. Every custom label in the tray keeps its own text."));
        const l1 = el("input", { class: "inp", "aria-label": "First line", placeholder: "First line", style: "width:180px" });
        const l2 = el("input", { class: "inp", "aria-label": "Second line (optional)", placeholder: "Second line (optional)", style: "width:180px" });
        adder.append(l1, l2, el("button", { class: "btn pri", type: "submit" }, "Add label"));
        adder.onsubmit = (e) => {
            e.preventDefault();
            const a = l1.value.trim(), b = l2.value.trim();
            if (!a && !b) { l1.focus(); return; }
            addItems([{ ...p, d: "", len: 0, l1: a, l2: b }]);
            l1.value = l2.value = "";
            $("adder").querySelector("input")?.focus();
        };
        return;
    }

    const { dias, lens } = sizesNow();
    const mk = (d, len) => ({ ...p, d, len: mode === "grid" ? len : 0 });

    if (mode === "list") {
        $("sizeHint").textContent = "Click a size, or drag across several";
        grid.replaceChildren(el("div", { class: "listgrid" },
            dias.map((d) => makeCell(mk(d, 0), d, d))));
    } else {
        $("sizeHint").textContent = "Click a cell, drag across several, or click a size or a length for the whole row";
        const g = el("div", { class: "sgrid", style: `grid-template-columns: 64px repeat(${lens.length}, minmax(40px, 1fr)); min-width: ${64 + lens.length * 46}px` });
        g.append(el("span", { class: "axis", text: "mm →" }));
        for (const len of lens) g.append(el("button", {
            type: "button", class: "hdr col", title: `Every size at ${len === 0 ? "no length" : fmtLen(len) + " mm"}`,
            onclick: () => toggleAll(dias.map((d) => mk(d, len))),
        }, len === 0 ? "—" : fmtLen(len)));
        for (const d of dias) {
            g.append(el("button", {
                type: "button", class: "hdr", title: `Every length of ${d}`,
                onclick: () => toggleAll(lens.map((len) => mk(d, len))),
            }, d));
            for (const len of lens) g.append(makeCell(mk(d, len), undefined, `${d} × ${len === 0 ? "no length" : fmtLen(len) + " mm"}`));
        }
        grid.replaceChildren(g);
    }

    // another size: added to the grid and ticked
    const dIn = el("input", { class: "inp", "aria-label": "Size", placeholder: mode === "grid" ? "Size, e.g. M3 or 1/4-20" : "Size, e.g. M3", style: "width:150px" });
    const lIn = mode === "grid" ? el("input", { class: "inp", "aria-label": "Length in mm", placeholder: "Length", type: "number", min: "0", step: "0.1", style: "width:90px" }) : null;
    adder.append(...[el("span", { class: "lab", text: "Another size" }), dIn, lIn, el("button", { class: "btn", type: "submit" }, "Add")].filter(Boolean));
    adder.onsubmit = (e) => {
        e.preventDefault();
        const d = dIn.value.trim();
        const len = lIn ? parseFloat(lIn.value) : 0;
        if (!d) { dIn.focus(); return; }
        if (lIn && !(len >= 0)) { lIn.focus(); return; }
        const k = p.cat + "/" + p.type;
        const ex = state.extra[k] || (state.extra[k] = { dias: [], lens: [] });
        if (!ex.dias.includes(d) && !dias.includes(d)) ex.dias.push(d);
        if (lIn && !ex.lens.includes(len) && !lens.includes(len)) ex.lens.push(len);
        addItems([mk(d, len)]);
    };
}

function groupsOfTray() {
    const groups = new Map();
    for (const it of state.tray) {
        const k = partKey(it);
        if (!groups.has(k)) groups.set(k, []);
        groups.get(k).push(it);
    }
    const num = (d) => { const m = String(d).match(/[\d.]+/); return m ? parseFloat(m[0]) : Infinity; };
    for (const items of groups.values()) items.sort((a, b) => num(a.d) - num(b.d) || String(a.d).localeCompare(String(b.d)) || (a.len || 0) - (b.len || 0));
    return [...groups.values()];
}

function renderTray() {
    const n = state.tray.length;
    const cats = new Set(state.tray.map((t) => t.cat)).size;
    $("trayCount").textContent = n ? `${n} label${n === 1 ? "" : "s"} · ${cats} categor${cats === 1 ? "y" : "ies"}` : "empty";
    const list = $("trayList");
    if (!n) {
        list.replaceChildren(el("div", { class: "trayempty" },
            "Nothing here yet. Pick a part on the left and tick its sizes; every ticked size lands here, from any number of categories."));
    } else {
        list.replaceChildren(...groupsOfTray().map((items) => {
            const f = items[0];
            const name = f.cat === "Other" ? f.type : f.cat;
            const detail = isBolt(f.cat) ? `${f.type} · ${f.drive.toLowerCase()}${f.tip === "Wood" ? " · wood" : ""}` : (f.cat === "Other" ? "" : f.type);
            return el("div", { class: "group" },
                el("div", { class: "ghead" },
                    el("button", {
                        type: "button", class: "gname", title: "Show this part",
                        onclick: () => {
                            state.cat = f.cat; state.type[f.cat] = f.type;
                            if (isBolt(f.cat)) {
                                if (!HEADS_WITHOUT_DRIVE.includes(f.type)) state.drive = f.drive;
                                if (!HEADS_WITHOUT_TIP.includes(f.type)) state.tip = f.tip;
                            }
                            save(); renderAll();
                        },
                    }, el("b", { text: name }), detail ? el("span", { text: detail }) : null),
                    el("button", { type: "button", class: "x", "aria-label": `Remove all ${name} ${detail}`, onclick: () => removeItems(items) }, "×")),
                el("div", { class: "minis" }, items.map((it) => {
                    const txt = labelText(it);
                    return el("span", { class: "mini" + (state.selected === itemKey(it) ? " sel" : "") },
                        el("button", { type: "button", title: "Preview " + txt, onclick: () => previewItem(it) }, txt),
                        el("button", { type: "button", class: "rm", "aria-label": "Remove " + txt, onclick: () => removeItems([it]) }, "×"));
                })));
        }));
    }
    $("customNote").textContent = n
        ? "Changes apply to every label in the tray: the preview renders again, and the next export uses them."
        : "These apply to every label you add.";
    const plates = plan().length;
    $("exportBtn").disabled = !n || busyExport;
    $("exportBtn").textContent = n ? `Export ${n} label${n === 1 ? "" : "s"}${plates > 1 ? ` · ${plates} plates` : ""}` : "Export";
    if (!busyExport) {
        const note = $("exportNote");
        note.classList.remove("err");
        const cols = columns();
        note.textContent = n ? `${plates > 1 ? plates + " plates" : "One plate"}, ${cols} label${cols === 1 ? "" : "s"} across, ${state.fmt === "stl" ? "one STL per plate (single colour)" : "a two colour 3MF per plate for Bambu Studio or OrcaSlicer"}.` : "";
    }
    document.querySelectorAll(".export [data-fmt]").forEach((b) => b.classList.toggle("on", b.dataset.fmt === state.fmt));
}

function renderSavedTrays() {
    const sel = $("openTray");
    const trays = savedTrays();
    sel.replaceChildren(el("option", { value: "" }, Object.keys(trays).length ? "Open…" : "No saved trays"),
        ...Object.keys(trays).sort().map((name) => el("option", { value: name }, `${name} (${trays[name].length})`)));
}

function renderAll() {
    renderRail();
    renderPart();
    renderGrid();
    renderTray();
}

// ------------------------------------------------------------------ customization card
const folded = {};   // group title -> open, for this visit
function setSetting(name, value) {
    if (state.settings[name] === value) return;
    state.settings[name] = value;
    // a font without the chosen style falls back to one it has
    if (name === "text_font") state.settings.Font_Style = cleanSetting(SCAD.fields.Font_Style || { kind: "select", name: "Font_Style", def: "Bold" }, state.settings.Font_Style);
    save();
    renderCustom();
    renderTray();      // the plate layout and the tray swatches follow the label
    refreshPreview();  // and the label or plate on show is rendered again
}

function fieldControl(f) {
    const v = state.settings[f.name];
    const label = NICE[f.name] || f.name.replace(/^\$/, "").replace(/_/g, " ");
    if (f.kind === "select") {
        const opts = fieldOptions(f);
        // the font style list changes with the font, so it stays one kind of control
        const short = f.name !== "Font_Style" && opts.length <= 3 && opts.every((o) => String(o.text).length <= 10);
        return short
            ? el("div", { class: "seg", role: "group", "aria-label": label }, opts.map((o) => el("button", {
                type: "button", class: String(o.value) === String(v) ? "on" : "",
                onclick: () => setSetting(f.name, o.value),
            }, o.text)))
            : el("select", {
                class: "inp sm", "aria-label": label,
                onchange: (e) => { const o = opts[e.target.selectedIndex]; if (o) setSetting(f.name, o.value); },
            }, opts.map((o) => el("option", { selected: String(o.value) === String(v) }, o.text)));
    }
    if (f.kind === "color") return el("input", {
        class: "inp", type: "color", value: v, "aria-label": label,
        onchange: (e) => setSetting(f.name, e.target.value.toUpperCase()),
    });
    // a number: typed or stepped, applied when the value is committed
    const inp = el("input", {
        class: "inp sm", type: "number", value: v, "aria-label": label + (UNIT[f.name] ? " in " + UNIT[f.name] : ""),
        min: f.min, max: f.max, step: f.step ?? (Math.abs(f.def) < 1 ? 0.01 : 0.1),
        onchange: (e) => {
            const n = parseFloat(e.target.value);
            const ok = Number.isFinite(n) && n > 0 && !(f.min !== undefined && n < f.min) && !(f.max !== undefined && n > f.max);
            if (ok) setSetting(f.name, n); else e.target.value = state.settings[f.name];
        },
    });
    return el("span", { class: "numwrap" }, inp, UNIT[f.name] ? el("span", { class: "dim", text: UNIT[f.name] }) : null);
}

function renderCustom() {
    const box = $("custom");
    const s = state.settings;
    box.querySelectorAll("details[data-g]").forEach((d) => { folded[d.dataset.g] = d.open; });
    box.replaceChildren(...customFields().filter((g) => g.fields.length).map((g) => {
        const rows = g.fields.map((f) => {
            const changedHere = String(s[f.name]) !== String(settingDefault(f));
            return el("div", { class: "frow" + (changedHere ? " changed" : "") },
                el("span", { class: "lab", title: f.help || null, text: NICE[f.name] || f.name.replace(/^\$/, "").replace(/_/g, " ") }),
                fieldControl(f));
        });
        if (!g.folded) return el("div", { class: "fgroup" }, el("div", { class: "gcap", text: g.title }), rows);
        return el("details", { class: "fgroup fold", "data-g": g.title, open: !!folded[g.title] },
            el("summary", { class: "gcap", text: g.title }), rows);
    }));
    const changedCount = customFields().flatMap((g) => g.fields).filter((f) => String(s[f.name]) !== String(settingDefault(f))).length;
    $("customReset").disabled = !changedCount;
    // the tray's little labels take the label's colours
    document.documentElement.style.setProperty("--label-bg", s.Label_color || "#000000");
    document.documentElement.style.setProperty("--label-fg", s.Content_color || "#FFFFFF");
}

$("customReset").addEventListener("click", () => {
    cleanSettings({});
    save(); renderCustom(); renderTray(); refreshPreview();
});

// ------------------------------------------------------------------ OpenSCAD
const worker = new Worker(CONFIG.workerUrl, { type: "module" });
let queue = Promise.resolve();
function render(normalParams, additionalParams = {}) {
    const job = queue.then(() => new Promise((resolve, reject) => {
        const done = () => { worker.removeEventListener("message", onMsg); worker.removeEventListener("error", onErr); };
        const onMsg = (e) => {
            const d = e.data;
            if (!d || typeof d !== "object") return;
            if (d.type === "ok") { done(); resolve(d); }
            if (d.type === "error") { done(); const err = new Error(d.error || "Render failed"); err.log = d.log; reject(err); }
        };
        const onErr = (e) => { done(); reject(new Error(e.message || "The OpenSCAD worker stopped")); };
        worker.addEventListener("message", onMsg);
        worker.addEventListener("error", onErr);
        worker.postMessage({ type: "render", input: CONFIG.scadPath, previewStyle: "colors", normalParams, additionalParams });
    }));
    queue = job.catch(() => {});
    return job;
}

// The customization as render parameters. Two kinds go on the command line
// (-D) instead of the parameter set: $fs and $fa, which a parameter set cannot
// reach, and a dropdown value that is not in the .scad's own list (the fonts:
// the .scad lists MakerWorld's, the app offers the ones it carries), which
// OpenSCAD drops from a parameter set without a word, keeping the default.
function styleParams() {
    const normal = {}, extra = {};
    for (const f of customFields().flatMap((g) => g.fields)) {
        const v = state.settings[f.name];
        if (v === undefined) continue;
        const offList = f.kind === "select" && !(f.options || []).some((o) => String(o.value) === String(v));
        (f.name.startsWith("$") || offList ? extra : normal)[f.name] = typeof f.def === "number" ? Number(v) : v;
    }
    return [normal, extra];
}

function labelParams(it) {
    const [style, extra] = styleParams();
    const p = { ...style, batch_export: false, Category: it.cat, diameter: it.d, hardware_length: Number(it.len) || 0 };
    p[SCAD.typeParam[it.cat]] = it.type;
    if (isBolt(it.cat)) { p.Head = it.type; p.Drive = it.drive; p.Tip = it.tip; }
    if (styleOf(it.cat, it.type) === "custom") { p.custom_text = it.l1 || ""; p.custom_text_line2 = it.l2 || ""; }
    return [p, extra];
}

const scadString = (s) => '"' + String(s).replace(/\\/g, "\\\\").replace(/"/g, '\\"') + '"';
function batchEntry(it) {
    const part = isBolt(it.cat) ? [it.cat, it.type, it.drive, it.tip] : [it.cat, it.type];
    const fields = ["[" + part.map(scadString).join(", ") + "]", scadString(it.d), String(Number(it.len) || 0)];
    if (styleOf(it.cat, it.type) === "custom") fields.push(scadString(it.l1 || ""), scadString(it.l2 || ""));
    return "[" + fields.join(", ") + "]";
}

function columns() {
    const len = LABEL_LEN[state.settings.Y_units] || LABEL_LEN[1];
    return Math.max(1, Math.floor((BED + GAP) / (len + GAP)));
}
function plan() {
    // the plates, in tray order grouped by part
    const items = groupsOfTray().flat();
    const perPlate = columns() * (Math.floor((BED - 11.5) / ROW) + 1);
    const plates = [];
    for (let i = 0; i < items.length; i += perPlate) plates.push(items.slice(i, i + perPlate));
    return plates;
}
function plateParams(items) {
    // batch_columns is a hidden variable in the .scad, which a parameter set
    // cannot reach, so it goes on the command line (-D) with the label list
    const [style, extra] = styleParams();
    return [{ ...style, batch_export: true },
        { ...extra, batch_columns: Math.min(columns(), items.length), batch_label_data: items.map(batchEntry).join(", ") }];
}

// ------------------------------------------------------------------ preview
const viewer = $("viewer");
let pvWant = null, pvBusy = false;
// Look at the label's face from a little in front, framed to fit, every time
// a new model arrives (a plate is much bigger than a label). That is from
// above, or from below for a label printed face down (its top is the back).
viewer.addEventListener("load", () => {
    try {
        viewer.cameraTarget = "auto auto auto";
        viewer.cameraOrbit = state.settings.text_type === "Face down" ? "0deg 150deg auto" : "0deg 30deg auto";
        viewer.updateFraming?.();
        viewer.jumpCameraToGoal?.();
    } catch (e) { /* keep whatever view it has */ }
});

function setPv(text, err = false) { const s = $("pvState"); s.textContent = text; s.classList.toggle("err", err); }

function previewItem(it) {
    state.selected = itemKey(it);
    state.preview = "label";
    pvWant = { kind: "label", item: it };
    syncPvButtons();
    runPreview();
    document.querySelectorAll(".mini").forEach((m) => m.classList.remove("sel"));
}
function refreshPreview() {
    if (state.preview === "plate") pvWant = { kind: "plate" };
    else {
        // the label on show, or else the last one added
        const it = state.tray.find((t) => itemKey(t) === state.selected) || state.tray[state.tray.length - 1];
        if (!it) return;
        state.selected = itemKey(it);
        pvWant = { kind: "label", item: it };
    }
    runPreview();
}
function syncPvButtons() {
    $("pvLabel").classList.toggle("on", state.preview === "label");
    $("pvPlate").classList.toggle("on", state.preview === "plate");
}

async function runPreview() {
    if (pvBusy || !pvWant) return;
    const want = pvWant; pvWant = null;
    let normal, extra = {}, name;
    if (want.kind === "plate") {
        const plates = plan();
        if (!plates.length) { $("pvName").textContent = "The tray is empty"; return; }
        [normal, extra] = plateParams(plates[0]);
        name = plates.length > 1 ? `Plate 1 of ${plates.length} · ${plates[0].length} labels` : `Plate · ${plates[0].length} label${plates[0].length === 1 ? "" : "s"}`;
    } else {
        [normal, extra] = labelParams(want.item);
        name = labelText(want.item) + " · " + (isBolt(want.item.cat) ? want.item.type + ", " + want.item.drive.toLowerCase() : want.item.type);
    }
    $("pvName").textContent = name;
    pvBusy = true;
    viewer.classList.add("busy");
    const t0 = performance.now();
    const tick = setInterval(() => setPv(`Rendering… ${Math.round((performance.now() - t0) / 1000)} s`), 500);
    setPv("Rendering…");
    try {
        const res = await render(normal, extra);
        if (!pvWant) {
            // An attribute, not the src property: the viewer script loads async
            // and may not have upgraded the element yet, and a property set
            // before that would hide the viewer's own src from it for good.
            const old = viewer.getAttribute("src");
            viewer.setAttribute("src", URL.createObjectURL(new Blob([res.glb], { type: "model/gltf-binary" })));
            if (old && old.startsWith("blob:")) setTimeout(() => URL.revokeObjectURL(old), 2000);
            setPv(`${((performance.now() - t0) / 1000).toFixed(1)} s`);
        }
    } catch (e) {
        console.error(e, e.log);
        setPv("Render failed: " + e.message, true);
    } finally {
        clearInterval(tick);
        pvBusy = false;
        viewer.classList.remove("busy");
        renderTray();
        if (pvWant) runPreview();
    }
}

$("pvLabel").addEventListener("click", () => { state.preview = "label"; syncPvButtons(); refreshPreview(); });
$("pvPlate").addEventListener("click", () => { state.preview = "plate"; syncPvButtons(); pvWant = { kind: "plate" }; runPreview(); });

// ------------------------------------------------------------------ export
let busyExport = false;
function download(bytes, name, mime) {
    const a = el("a", { href: URL.createObjectURL(new Blob([bytes], { type: mime })), download: name });
    document.body.append(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 10000);
}

$("exportBtn").addEventListener("click", async () => {
    const plates = plan();
    if (!plates.length || busyExport) return;
    busyExport = true;
    $("exportBtn").disabled = true;
    const note = $("exportNote");
    note.classList.remove("err");
    const fmt = state.fmt, ext = fmt === "stl" ? "stl" : "3mf";
    const stamp = new Date().toISOString().slice(0, 10);
    try {
        for (let i = 0; i < plates.length; i++) {
            const t0 = performance.now();
            const tick = setInterval(() => {
                note.textContent = `Rendering ${plates.length > 1 ? `plate ${i + 1} of ${plates.length}, ` : ""}${plates[i].length} labels… ${Math.round((performance.now() - t0) / 1000)} s`;
            }, 500);
            try {
                const [normal, extra] = plateParams(plates[i]);
                const res = await render(normal, extra);
                const name = `labels-${stamp}${plates.length > 1 ? `-plate${i + 1}` : ""}.${ext}`;
                download(fmt === "stl" ? res.stl : res.threemf, name, fmt === "stl" ? "model/stl" : "model/3mf");
            } finally { clearInterval(tick); }
        }
        note.textContent = `Saved ${plates.length > 1 ? plates.length + " plates" : "the plate"} to your downloads.`;
    } catch (e) {
        console.error(e, e.log);
        note.classList.add("err");
        note.textContent = "Export failed: " + e.message;
    } finally {
        busyExport = false;
        $("exportBtn").disabled = !state.tray.length;
    }
});
document.querySelectorAll(".export [data-fmt]").forEach((b) => b.addEventListener("click", () => {
    state.fmt = b.dataset.fmt; save(); renderTray();
}));

// ------------------------------------------------------------------ saved trays
function savedTrays() {
    try { return JSON.parse(localStorage.getItem(TRAYS) || "{}") || {}; } catch (e) { return {}; }
}
$("saveTray").addEventListener("click", () => {
    if (!state.tray.length) return;
    const name = (prompt("Save this tray as", "") || "").trim();
    if (!name) return;
    const trays = savedTrays();
    if (trays[name] && !confirm(`Replace the saved tray "${name}"?`)) return;
    trays[name] = state.tray;
    localStorage.setItem(TRAYS, JSON.stringify(trays));
    renderSavedTrays();
});
$("openTray").addEventListener("change", (e) => {
    const name = e.target.value;
    e.target.value = "";
    if (!name) return;
    const trays = savedTrays();
    if (!trays[name]) return;
    if (state.tray.length && !confirm(`Replace the tray with "${name}"? The current tray is not saved.`)) return;
    state.tray = trays[name].filter((it) => it && it.cat && it.type);
    changed();
});
$("clearTray").addEventListener("click", () => {
    if (state.tray.length && confirm(`Remove all ${state.tray.length} labels from the tray?`)) { state.tray = []; changed(); }
});

// ------------------------------------------------------------------ start
(async function start() {
    try {
        const r = await fetch(CONFIG.scadUrl);
        if (!r.ok) throw new Error(`${r.status} ${r.statusText}`);
        SCAD = parseScad(await r.text());
    } catch (e) {
        document.querySelector(".cols").replaceChildren(el("div", { class: "card", style: "max-width:640px" },
            el("b", { text: "The label generator could not load its parts list." }),
            el("p", { class: "hint", text: String(e.message || e) })));
        return;
    }
    try {
        load();
        renderAll();
        renderCustom();
        renderSavedTrays();
    } catch (e) {
        // a tray saved by an older version, or anything else: start clean rather than show nothing
        console.error(e);
        try { localStorage.removeItem(STORE); } catch (e2) { /* ignore */ }
        load();
        renderAll();
        renderCustom();
        renderSavedTrays();
    }
    const first = state.tray[state.tray.length - 1];
    if (first) previewItem(first);
})().catch((e) => {
    console.error(e);
    const box = $("rail");
    if (box) box.replaceChildren(el("p", { id: "startFail", class: "hint", style: "padding:0 10px;margin:0" },
        "The app stopped while starting: " + (e.message || e) + ". Reload the page (Ctrl+R)."));
});
