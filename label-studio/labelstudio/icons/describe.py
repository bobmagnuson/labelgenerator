"""'Describe it, get an icon': offline rule-based parser first, optional Claude API second."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field

from ..model import IconRef
from . import fasteners
from .library import Library, get_library
from .registry import FAMILIES
from .svgio import SvgError, import_svg, validate_icon

KEYRING_SERVICE = "LabelStudio"
KEYRING_USER = "anthropic-api-key"
DEFAULT_MODEL = "claude-sonnet-5-5"       # newest Sonnet at the time of writing; configurable in Settings

SIZE_RES = [
    re.compile(r"\bM\s?\d+(?:\.\d+)?(?:\s*[x×]\s*\d+(?:\.\d+)?)?\b", re.I),     # M3, M3 x 10
    re.compile(r"\b\d+(?:\.\d+)?\s*mm\b", re.I),                                  # 5mm
    re.compile(r"\b\d+/\d+\s*(?:in|inch|\")?(?:\s*[x×]\s*\d+(?:/\d+)?)?", re.I),  # 1/4 x 20
    re.compile(r"#\d+(?:-\d+)?(?:\s*[x×]\s*[\d/.]+)?", re.I),                     # #6-32
]


@dataclass
class Suggestion:
    icon: IconRef | None = None
    svg_geom: object = None            # shapely geometry when Claude returned a raw SVG
    line1: str = ""
    measurement: str = ""
    source: str = "rules"              # rules | claude
    matched: bool = False
    notes: list = field(default_factory=list)
    raw: dict | None = None            # Claude's JSON, kept for Refine


def find_size(text: str) -> str:
    for r in SIZE_RES:
        m = r.search(text)
        if m:
            s = re.sub(r"\s+", " ", m.group(0).strip())
            s = re.sub(r"\s*[x×]\s*", " x ", s)
            s = re.sub(r"^(\d+(?:\.\d+)?)\s*mm$", r"\1 mm", s, flags=re.I)
            return s
    return ""


def _norm(t: str) -> str:
    return re.sub(r"[^a-z0-9/ ]+", " ", t.lower()).replace("  ", " ")


def parse_rules(text: str, lib: Library | None = None) -> Suggestion:
    """Match a known family/alias and size; fill generator parameters. Never needs a network."""
    lib = lib or get_library()
    t = " " + _norm(text) + " "
    out = Suggestion()
    size = find_size(text)
    out.measurement = size
    # screws: head + drive + length words
    heads = []
    for h, als in fasteners.HEAD_ALIASES.items():
        for a in als + [fasteners.HEAD_NAMES[h].lower()]:
            if f" {_norm(a)} " in t:
                heads.append((len(a), h))
    drive = next((d for d in fasteners.DRIVES if d != "none" and f" {d} " in t), None)
    if "hex socket" in t or "allen" in t:
        drive = "allen"
    if heads or (drive and re.search(r"\bscrew|bolt\b", t)):
        h = max(heads)[1] if heads else "pan"
        d = drive or (fasteners.ALLOWED[h][0] if fasteners.ALLOWED[h] else "none")
        ln = "long" if " long " in t else "short" if " short " in t else "medium"
        p = dict(head=h, drive=d, length=ln)
        base = f"screw:{h}-{d}-{ln}"
        e = lib.get(base)
        out.icon = IconRef("screw:default" if e is None else e.id, {**FAMILIES["screw"].defaults(), **p} if e is None else dict(e.params))
        if e is None:                      # a head/drive combination not enumerated: use any variant of the head
            alt = next((x for x in lib.entries if x.family == "screw" and x.params.get("head") == h), None)
            if alt is not None:
                out.icon = IconRef(alt.id, {**alt.params, "drive": d, "length": ln})
        out.line1 = fasteners.HEAD_NAMES[h].replace(" screw", "").replace(" (countersunk)", "")
        out.matched = True
        out.notes.append(f"Recognised a {fasteners.HEAD_NAMES[h].lower()}" + (f" with a {d} drive" if d != "none" else ""))
        return out
    # everything else: longest alias / name found in the text
    best = None
    for e in lib.entries:
        if e.family in ("screw", "screw-top") or e.user:
            continue
        for a in [*e.aliases, e.name]:
            na = _norm(a).strip()
            if na and f" {na} " in t and (best is None or len(na) > best[0]):
                best = (len(na), e, a)
    if best:
        _, e, a = best
        out.icon = IconRef(e.id, dict(e.params))
        out.line1 = e.name
        out.matched = True
        out.notes.append(f"Matched '{a}' -> {e.name}")
    else:
        words = [w for w in re.findall(r"[a-z0-9]+", t) if len(w) > 2 and w not in
                 {"need", "label", "for", "the", "and", "with", "some", "box", "bin", "my", "mm"}]
        hits = lib.search(" ".join(words)) if words else []
        if not hits and words:
            for w in words:
                hits = lib.search(w)
                if hits:
                    break
        if hits:
            e = hits[0]
            out.icon = IconRef(e.id, dict(e.params))
            out.line1 = e.name
            out.matched = True
            out.notes.append(f"Closest library match: {e.name} (check it is the right part)")
        else:
            out.notes.append("The offline parser did not recognise a part in that description. "
                             "Add a Claude API key (Settings) to generate one, or search the library.")
    if out.matched and size:
        out.notes.append(f"Size '{size}' goes in the measurement field")
    return out


# ------------------------------------------------------------------ Claude
def get_api_key() -> str | None:
    try:
        import keyring
        return keyring.get_password(KEYRING_SERVICE, KEYRING_USER)
    except Exception:
        return None


def set_api_key(key: str) -> None:
    import keyring
    keyring.set_password(KEYRING_SERVICE, KEYRING_USER, key)


def _catalogue() -> str:
    lines = []
    for fid, fam in FAMILIES.items():
        ps = ", ".join(f"{k}={v['choices'] if v['type'] == 'choice' else v['type']}" for k, v in fam.params.items())
        lines.append(f"- {fid}: {fam.name}; params: {ps}")
    return "\n".join(lines)


SYSTEM = (
    "You help make 3D-printable bin labels for hardware parts. Reply with ONE JSON object and nothing else. "
    "Either {\"type\":\"params\",\"family\":<family id>,\"params\":{...},\"line1\":<short name>,\"measurement\":<size or ''>} "
    "using one of the parametric families below, or {\"type\":\"svg\",\"svg\":\"<svg ...>\",\"line1\":...,\"measurement\":...} "
    "where the SVG is a bold FILLED silhouette on viewBox 0 0 100 100 with minimal interior detail, features at least "
    "10 units wide, only <path>/<rect>/<circle>/<polygon> elements, no strokes, scripts, styles, images or external references.\n"
    "Families:\n" + _catalogue()
)


def _extract_json(text: str) -> dict:
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        raise ValueError("no JSON in the reply")
    return json.loads(m.group(0))


def suggestion_from_json(d: dict, lib: Library | None = None) -> Suggestion:
    """Validate Claude's JSON. Raises ValueError / SvgError with a readable message."""
    lib = lib or get_library()
    s = Suggestion(source="claude", line1=str(d.get("line1", ""))[:60], measurement=str(d.get("measurement", ""))[:30],
                   raw=d, matched=True)
    typ = d.get("type")
    if typ == "params":
        fid = d.get("family")
        if fid not in FAMILIES:
            raise ValueError(f"unknown family '{fid}'")
        fam = FAMILIES[fid]
        params = {}
        for k, v in (d.get("params") or {}).items():
            spec = fam.params.get(k)
            if spec is None:
                continue
            if spec["type"] == "choice" and v not in spec["choices"]:
                raise ValueError(f"{k}={v!r} is not one of {spec['choices']}")
            if spec["type"] in ("float", "int"):
                v = max(spec["min"], min(spec["max"], float(v)))
                v = int(v) if spec["type"] == "int" else v
            params[k] = v
        e = next((x for x in lib.entries if x.family == fid and all(x.params.get(k) == v for k, v in params.items())), None)
        if e is None:
            e = next((x for x in lib.entries if x.family == fid), None)
        if e is None:
            raise ValueError("family has no library entry")
        s.icon = IconRef(e.id, {**e.params, **params})
    elif typ == "svg":
        g, rep = import_svg(str(d.get("svg", "")))
        s.svg_geom = g
        s.notes.append(rep["message"])
    else:
        raise ValueError("reply has no valid 'type'")
    return s


def ask_claude(text: str, lib: Library | None = None, model: str = DEFAULT_MODEL, previous: Suggestion | None = None,
               refine: str = "", client=None, api_key: str | None = None) -> Suggestion:
    """Send ONLY the request text (and, when refining, the previous JSON) to the Anthropic API."""
    if client is None:
        key = api_key or get_api_key()
        if not key:
            raise RuntimeError("no API key stored (Settings > Claude API key)")
        import anthropic
        client = anthropic.Anthropic(api_key=key, timeout=60.0)
    msgs = [{"role": "user", "content": text}]
    if previous is not None and previous.raw is not None and refine:
        msgs = [{"role": "user", "content": text},
                {"role": "assistant", "content": json.dumps(previous.raw)},
                {"role": "user", "content": f"Change it: {refine}. Reply with the full JSON object again."}]
    resp = client.messages.create(model=model, max_tokens=4000, system=SYSTEM, messages=msgs)
    body = "".join(getattr(b, "text", "") for b in resp.content)
    return suggestion_from_json(_extract_json(body), lib)


def describe(text: str, use_claude: bool = False, lib: Library | None = None, **kw) -> Suggestion:
    """Rules first; Claude when asked (or when rules found nothing and a key exists). Falls back offline."""
    s = parse_rules(text, lib)
    want = use_claude or (not s.matched and get_api_key() is not None)
    if not want:
        return s
    try:
        c = ask_claude(text, lib, **kw)
        c.notes = [*c.notes, "Generated by Claude" if c.icon is None else "Parameters chosen by Claude"]
        return c
    except Exception as e:                     # no key, no network, bad reply: say so, keep the offline result
        s.notes.append(f"Claude unavailable ({type(e).__name__}: {e}); showing the offline result.")
        return s
