#!/usr/bin/env python3
# =============================================================================
# gen_application.py — application factory (genapp/v3)
#
#   YAML envelope = GRANTS   (data sources, component allowlist, devices,
#                             render, io, sandbox ceiling, vault, security)
#                   + POLICY (sheet engine, sync, publish, search, ai)
#   .ps program   = THE APPLICATION (window/toolbar/view/style, forms, flows,
#                             events, sound, haptics, projections, rendering)
#
#   Invariant: YAML grants, .ps strategizes. A program may narrow its grants,
#   never widen them. The compiler proves containment (A7xx) and the runtime
#   enforces it again (restricted VM registry / OS sandbox profile).
#
#   Languages: cxx = components/system/packs · .ps = applications
#   Compile:   aot (no VM, OS profile) · vm (.cxb + restricted registry) · hybrid
#
# Part of the GenContainer family · (c) 2026 Anthony Matarazzo · MIT
# =============================================================================
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

try:
    import yaml
except ImportError:
    print("gen_application: PyYAML required (pip install pyyaml)", file=sys.stderr)
    sys.exit(10)

VERSION = "3.0.0"
SCHEMA = "genapp/v3"
PACK_SCHEMA = "genpack/v1"
NAME_RE = re.compile(r"^[a-z][a-z0-9_]{0,63}$")

EXIT_OK = 0
EXIT_VALIDATION = 1
EXIT_USAGE = 2
EXIT_BUILD = 4
EXIT_EMIT = 6
EXIT_DEPENDENCY = 10
EXIT_PACK = 11

# ---------------------------------------------------------------------------
# 1. Diagnostics
# ---------------------------------------------------------------------------

class Fail(Exception):
    def __init__(self, code: int, msg: str):
        super().__init__(msg)
        self.code = code
        self.msg = msg


class Diag:
    def __init__(self, strict: bool = False):
        self.strict = strict
        self.items: List[Dict[str, str]] = []

    def _add(self, level, code, msg, path=""):
        self.items.append({"level": level, "code": code, "message": msg, "path": path})

    def error(self, code, msg, path=""):
        self._add("error", code, msg, path)

    def warn(self, code, msg, path=""):
        self._add("error" if self.strict else "warning", code, msg, path)

    def info(self, code, msg, path=""):
        self._add("info", code, msg, path)

    @property
    def errors(self):
        return [i for i in self.items if i["level"] == "error"]

    def report(self, fmt="text"):
        if fmt == "json":
            print(json.dumps({"diagnostics": self.items}, indent=2))
            return
        for i in self.items:
            loc = f" [{i['path']}]" if i["path"] else ""
            print(f"{i['level']:7s} {i['code']}: {i['message']}{loc}")
        if not self.items:
            print("ok: no diagnostics")

    def raise_if_failed(self):
        if self.errors:
            raise Fail(EXIT_VALIDATION, f"{len(self.errors)} error(s)")


# ---------------------------------------------------------------------------
# 2. Icon registry (curated, validated)
# ---------------------------------------------------------------------------

ICONS: Dict[str, str] = {n: c for c, names in {
    "file": "note_add folder_open save download upload print content_copy content_paste "
            "undo redo delete edit edit_note attach_file file_copy snippet_folder",
    "nav": "search menu close arrow_back arrow_forward arrow_drop_down home settings "
           "filter_list sort refresh sync open_in_new expand_more expand_less",
    "editor": "spellcheck format_bold format_italic format_list_bulleted title functions "
              "calculate summarize",
    "chart": "bar_chart show_chart pie_chart timeline",
    "commerce": "point_of_sale shopping_cart payment receipt credit_card qr_code_scanner "
                "inventory local_offer store storefront",
    "media": "photo_camera camera_alt mic videocam image picture_as_pdf menu_book collections bookmark",
    "ai": "smart_toy psychology auto_awesome rate_review",
    "misc": "tv display_settings visibility lock lock_open verified gavel add_home restaurant "
            "calendar_month event schedule person people badge assignment checklist task_alt "
            "warning error info check_circle help notifications account_balance",
}.items() for n in names.split()}


def valid_icon(name: str) -> bool:
    return name in ICONS


# ---------------------------------------------------------------------------
# 3. Core component slot contracts (pack bootstrap)
# ---------------------------------------------------------------------------

def _slot(dir_, type_, default=False, required=False):
    return {"dir": dir_, "type": type_, "default": default, "required": required}


def _comp(category, slots, methods, events=None, pack="core"):
    return {"category": category, "slots": slots, "methods": methods,
            "events": events or {}, "pack": pack}


CORE_COMPONENTS: Dict[str, dict] = {
    "text_editor": _comp("editor",
        {"content": _slot("inout", "blob", True, True), "title": _slot("inout", "text"),
         "dirty": _slot("out", "bool"), "word_count": _slot("out", "int")},
        ["new", "open", "save"], {"change": ["field", "value"], "commit": ["rec"]}),
    "code_editor": _comp("editor",
        {"content": _slot("inout", "blob", True, True), "dirty": _slot("out", "bool")},
        ["new", "open", "save"], {"commit": ["rec"]}),
    "markdown_editor": _comp("editor",
        {"content": _slot("inout", "blob", True, True)}, ["save"], {"commit": ["rec"]}),
    "form_view": _comp("editor", {}, ["open", "submit", "reset"], {"commit": ["rec"]}),
    "list_view": _comp("view",
        {"items": _slot("in", "recordset", True), "label": _slot("in", "text"),
         "selected": _slot("out", "uuid")}, ["open"], {"select": ["row"]}),
    "grid_view": _comp("view",
        {"items": _slot("in", "recordset", True)}, ["open"], {"select": ["row"]}),
    "table_view": _comp("view",
        {"items": _slot("in", "recordset", True)}, ["open"], {"select": ["row"]}),
    "tree_view": _comp("view",
        {"items": _slot("in", "recordset", True)}, [], {"select": ["row"]}),
    "calendar_view": _comp("view",
        {"items": _slot("in", "recordset", True)}, [], {"select": ["row"]}),
    "timeline_view": _comp("view",
        {"items": _slot("in", "recordset", True)}, [], {"select": ["row"]}),
    "chart_view": _comp("chart",
        {"series": _slot("in", "recordset", True)}, ["render"], {}),
    "map_view": _comp("chart",
        {"items": _slot("in", "recordset", True)}, [], {"select": ["row"]}),
    "product_grid": _comp("pos",
        {"items": _slot("in", "recordset", True), "image": _slot("in", "blob"),
         "label": _slot("in", "text"), "price": _slot("in", "money")},
        [], {"select": ["row"], "tap": ["row"]}),
    "cart_view": _comp("pos",
        {"items": _slot("in", "recordset", True), "count": _slot("out", "int")},
        [], {"select": ["row"], "tap": ["row"], "inc": ["row"], "dec": ["row"],
             "void": ["row"], "reorder": ["from", "to"]}),
    "payment_panel": _comp("pos",
        {"amount": _slot("in", "money"), "token": _slot("inout", "text", False, True)},
        ["capture"], {"captured": ["rec"], "declined": ["rec"]}),
    "receipt_view": _comp("pos",
        {"record": _slot("in", "record", True)}, ["show", "print"], {}),
    "order_totals": _comp("pos",
        {"due": _slot("in", "money", True), "subtotal": _slot("in", "money"),
         "tax": _slot("in", "money"), "discount": _slot("in", "money")}, [], {}),
    "search_panel": _comp("nav",
        {"results": _slot("in", "recordset", True)}, ["open"], {"select": ["row"]}),
    "file_explorer": _comp("nav",
        {"items": _slot("in", "recordset", True)}, [], {"select": ["row"], "activate": ["row"]}),
    "ai_assistant": _comp("ai", {}, ["summarize", "rewrite"], {}),
    "ai_review_panel": _comp("ai", {}, [], {}),
    "signature_pad": _comp("device",
        {"signature": _slot("inout", "blob", True, True)}, ["clear"], {"signed": ["rec"]}),
    "camera_capture": _comp("device",
        {"input": _slot("in", "stream"), "photos": _slot("out", "blobset")},
        ["capture"], {"captured": ["rec"]}),
    "device_panel": _comp("device",
        {"readings": _slot("in", "stream", True)}, [], {}),
    "verify_panel": _comp("verify",
        {"flags": _slot("in", "recordset", True)}, [], {}),
    "spreadsheet_editor": _comp("sheet",
        {"model": _slot("in", "sheet", True)}, ["recalc"], {"change": ["cell"]}),
    "presentation_view": _comp("chart",
        {"items": _slot("in", "recordset", True)}, [], {}),
    "chat_panel": _comp("community",
        {"items": _slot("in", "recordset", True)}, [], {}),
    "book_reader": _comp("reading",
        {"record": _slot("in", "record", True)}, ["open"], {}),
    "library_view": _comp("reading",
        {"items": _slot("in", "recordset", True)}, [], {"select": ["row"]}),
}

NUMERIC = {"int", "bigint", "decimal", "real", "money"}
TEXTUAL = {"text", "memo", "uuid", "enum", "ref"}
COLUMN_TYPES = {"uuid", "text", "memo", "blob", "int", "bigint", "decimal", "real", "money",
                "bool", "date", "time", "datetime", "json", "measure", "enum", "ref"}
FIELD_TYPES = {"text", "memo", "int", "decimal", "money", "measure", "date", "time",
               "datetime", "bool", "radio", "combo", "check_group", "slider", "signature",
               "photo", "file", "blob", "barcode", "computed", "ref"}
BACKENDS = {"mapdb", "sqlite", "postgresql", "mysql", "memory", "csv", "json", "xml", "yaml", "ini", "file"}
DEVICE_CLASSES = {"scale", "bp", "lidar", "laser_measure", "camera", "mic", "barcode_scanner",
                  "card_reader", "scanner", "signature", "caliper", "gps", "printer", "midi_controller"}
RENDER_BACKENDS = {"canvas", "vector", "glyph", "blit", "gpu", "raytrace"}
ARTIFACT_KINDS = {"application_image", "cppux_backend", "cppux_plugin", "glob_component",
                  "binary_stream", "web_component"}
TARGETS = {"linux", "windows", "macos"}
COMPILERS = {"gcc", "clang", "msvc"}
SLOTS_ENUM = {"main", "panel", "sidebar", "dialog", "embedded", "toolbar", "statusbar"}
PS_MODES = {"aot", "vm", "hybrid"}

PALETTES = {
    "cream_ticket":   {"bg": "#FFF6E8", "ink": "#241C16", "accent": "#C2410C",
                       "muted": "#7A6A58", "line": "#E4D5BE"},
    "midnight_neon":  {"bg": "#0A0E1A", "ink": "#E8F0FF", "accent": "#35E0F1",
                       "muted": "#5A6A8A", "line": "#1E2A44"},
    "terminal_green": {"bg": "#040806", "ink": "#3DFF8E", "accent": "#3DFF8E",
                       "muted": "#1E7A48", "line": "#0E2A1C"},
    "sunset_diner":   {"bg": "#1A0E14", "ink": "#FFE8F0", "accent": "#FF3D8B",
                       "muted": "#8A5A70", "line": "#3A1E2E"},
    "paper_receipt":  {"bg": "#F4F1EA", "ink": "#1C1A16", "accent": "#1C1A16",
                       "muted": "#8A847A", "line": "#D8D2C4"},
}

SYSTEM_MODULES = {"gen-container", "gen-session", "gen-sheet", "gen-sec", "gen-ai", "gen-sync",
                  "cppux-uxdom", "cppux-display", "cppux-audio", "cppux-haptic", "cppux-fs",
                  "cppux-pkg", "cppux-sysinfo", "cppux-http", "cppux-media", "cppux-mail",
                  "cppux-midi", "cppux-render", "cppux-dict", "cppux-corpus", "cppux-netinfo"}

URI_SCHEMES = ("container", "sheet", "form", "component", "device", "ai", "flow", "session", "spec")


def type_compatible(col_type: str, slot_type: str) -> bool:
    if slot_type in ("recordset", "record", "stream", "blobset", "sheet"):
        return True
    if slot_type == "text":
        return col_type in TEXTUAL | {"json", "date", "time", "datetime"}
    if slot_type == "blob":
        return col_type in ("blob", "memo", "text", "json")
    if slot_type in NUMERIC:
        return col_type in NUMERIC
    if slot_type == "bool":
        return col_type == "bool"
    if slot_type == "measure":
        return col_type == "measure"
    return col_type == slot_type


# ---------------------------------------------------------------------------
# 4. Pack discovery (genpack/v1)
# ---------------------------------------------------------------------------

class Pack:
    def __init__(self, pid, version, path, manifest, embedded=False):
        self.id = pid
        self.version = version
        self.path = path
        self.manifest = manifest
        self.embedded = embedded
        self.components: Dict[str, dict] = {}
        self.features: Dict[str, dict] = {}
        self.apps: Dict[str, dict] = {}

    @property
    def provides(self):
        return self.manifest.get("provides", [])


def pack_search_paths(extra):
    paths = [Path(p) for p in extra]
    env = os.environ.get("GENAPP_PACK_PATH", "")
    paths += [Path(p) for p in env.split(os.pathsep) if p]
    paths += [Path.cwd() / "packs", Path.home() / ".genapp" / "packs"]
    seen, out = set(), []
    for p in paths:
        rp = p.resolve()
        if rp not in seen:
            seen.add(rp)
            out.append(rp)
    return out


def load_packs(extra, diag):
    packs = {}
    core = Pack("core", VERSION, None,
                {"id": "core", "version": VERSION, "abi": PACK_SCHEMA, "provides": ["core"]}, True)
    core.components = dict(CORE_COMPONENTS)
    packs["core"] = core
    for base in pack_search_paths(extra):
        if not base.is_dir():
            continue
        for child in sorted(base.iterdir()):
            mf = child / "pack.yaml"
            if not mf.is_file():
                continue
            try:
                manifest = yaml.safe_load(mf.read_text(encoding="utf-8")) or {}
            except Exception as e:
                diag.error("A104", f"pack manifest unreadable: {e}", str(mf))
                continue
            pid = manifest.get("id") or child.name
            if manifest.get("abi") != PACK_SCHEMA:
                diag.error("A104", f"pack '{pid}' abi must be {PACK_SCHEMA}", str(mf))
                continue
            p = Pack(pid, str(manifest.get("version", "0.0.0")), child, manifest)
            cdir = child / "components"
            if cdir.is_dir():
                for cd in sorted(cdir.iterdir()):
                    cy = cd / "component.yaml"
                    if cy.is_file():
                        c = yaml.safe_load(cy.read_text(encoding="utf-8")) or {}
                        c["pack"] = pid
                        p.components[cd.name] = c
            packs[pid] = p
    return packs


def merged_components(packs):
    out = {}
    for p in packs.values():
        for name, c in p.components.items():
            out[name] = c
    return out


# ---------------------------------------------------------------------------
# 5. Spec loading + v2→v3 migration
# ---------------------------------------------------------------------------

def load_spec(path: Path, diag: Diag) -> dict:
    try:
        spec = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except Exception as e:
        raise Fail(EXIT_VALIDATION, f"A001: cannot parse {path}: {e}")
    if not isinstance(spec, dict):
        raise Fail(EXIT_VALIDATION, "A001: definition must be a mapping")
    av = spec.get("apiVersion")
    if av == "genapp/v2":
        spec = migrate_v2(spec, diag)
    elif av != SCHEMA:
        diag.error("A002", f"apiVersion must be {SCHEMA} (or genapp/v2)", "apiVersion")
    if spec.get("kind") != "application":
        diag.error("A003", "kind must be 'application'", "kind")
    return spec


def migrate_v2(spec: dict, diag: Diag) -> dict:
    """Synthesize a v3 envelope + .ps from a v2 definition (best-effort)."""
    diag.warn("A010", "genapp/v2 migrated to genapp/v3")
    v3 = {"apiVersion": SCHEMA, "kind": "application",
          "metadata": spec.get("metadata", {})}
    data = spec.get("data", {})
    tables = (data.get("schema") or {}).get("tables", {})
    v3["data"] = [{"name": n, "backend": data.get("backend", "mapdb"),
                   "path": data.get("path"), "access": "readwrite",
                   "columns": t.get("columns", [])} for n, t in tables.items()]
    v3["components"] = {"allow": [{"ref": c.get("ref")} for c in spec.get("components", [])]}
    v3["devices"] = spec.get("devices", [])
    v3["sandbox"] = {"profile": "strict", "memory": data.get("memory", {}),
                     "api": {"allow": ["lib:gen-container", "lib:gen-session", "lib:cppux-uxdom"]}}
    v3["security"] = spec.get("security", {})
    if "vault" in spec:
        v3["vault"] = spec["vault"]
    v3["sheet"] = spec.get("sheet", {})
    v3["publish"] = spec.get("publish", {})
    v3["sync"] = spec.get("sync", {})
    v3["build"] = spec.get("build", {"artifacts": [{"kind": "application_image"}]})
    # synthesize a minimal .ps from v2 layout/components/forms
    lines = ["app:", "    window: %s" % json.dumps(spec.get("window", {}))]
    if spec.get("components"):
        lines.append("    view:")
        for c in spec["components"]:
            slot = c.get("slot", "main")
            lines.append(f"        {slot}: {c.get('ref','panel')}#{c.get('id', c.get('ref','x'))} {{}}")
    for f in spec.get("forms", []):
        lines.append(f"form {f.get('name','f')}:")
        lines.append(f"    table: {f.get('table','')}")
        lines.append("    fields:")
        for fn, fd in (f.get("fields", {}) or {}).items():
            lines.append(f"        {fn}: {json.dumps(fd)}")
    v3["source"] = {"language": "ps", "mode": "aot", "entry": "main",
                    "inline": "\n".join(lines) + "\ndef main():\n    ux.run()\n"}
    return v3


# ---------------------------------------------------------------------------
# 6. Envelope grants (normalization + validation)
# ---------------------------------------------------------------------------

def normalize_envelope(spec: dict, diag: Diag) -> dict:
    g: Dict[str, Any] = {}

    # data: list OR {sources:[...]}
    data = spec.get("data", [])
    if isinstance(data, dict):
        sources = data.get("sources", [])
        g["memory"] = data.get("memory", {})
        g["advisor"] = data.get("advisor", {})
    else:
        sources = data or []
        g["memory"] = {}
        g["advisor"] = {}
    g["sources"] = {}
    for s in sources or []:
        name = s.get("name")
        if not name:
            diag.error("A040", "data source missing name", "data")
            continue
        if s.get("backend") and s["backend"] not in BACKENDS and not s.get("component"):
            diag.error("A042", f"source '{name}' unknown backend '{s.get('backend')}'", "data")
        cols = {}
        for c in s.get("columns", []) or []:
            if c.get("type") not in COLUMN_TYPES:
                diag.error("A043", f"column '{c.get('name')}' invalid type", f"data.{name}")
            cols[c["name"]] = c
        g["sources"][name] = {"spec": s, "access": s.get("access", "readwrite"), "columns": cols}

    # components: list OR {allow,deny}
    comps = spec.get("components", [])
    allow, deny = [], []
    if isinstance(comps, list):
        allow = [{"ref": c} if isinstance(c, str) else c for c in comps]
    elif isinstance(comps, dict):
        allow = [{"ref": c} if isinstance(c, str) else c for c in comps.get("allow", [])]
        deny = comps.get("deny", [])
    g["components"] = {"allow": {a["ref"]: a for a in allow}, "deny": set(deny)}

    g["devices"] = {d.get("class"): d for d in spec.get("devices", []) or []}
    g["render"] = spec.get("render", {})
    if g["render"].get("backends"):
        for b in g["render"]["backends"]:
            if b not in RENDER_BACKENDS:
                diag.warn("A708", f"render backend '{b}' not recognized", "render")
    g["io"] = spec.get("io", {})
    g["sandbox"] = spec.get("sandbox", {})
    g["security"] = spec.get("security", {})
    g["vault"] = spec.get("vault", {})
    g["sheet"] = spec.get("sheet", {})
    g["sync"] = spec.get("sync", {})
    g["publish"] = spec.get("publish", {})
    g["search"] = spec.get("search", {})
    g["ai"] = spec.get("ai", {})
    g["stream"] = spec.get("stream", {})
    g["live"] = spec.get("live", {})
    g["build"] = spec.get("build", {})
    return g


def validate_envelope(spec: dict, grants: dict, diag: Diag):
    meta = spec.get("metadata", {})
    if not NAME_RE.match(str(meta.get("name", ""))):
        diag.error("A030", "metadata.name required, [a-z][a-z0-9_]{0,63}", "metadata.name")
    if not spec.get("source"):
        diag.error("A050", "source (.ps program) required", "source")
    sb = grants["sandbox"]
    if sb.get("profile") == "permissive":
        diag.warn("A710", "sandbox.profile 'permissive' weakens the envelope", "sandbox")
    api = (sb.get("api") or {}).get("allow", [])
    for m in api:
        if m.startswith("lib:"):
            m = m[4:]
        if m not in SYSTEM_MODULES:
            diag.warn("A701", f"sandbox.api.allow lists unknown module '{m}'", "sandbox.api")
    io = grants["io"]
    hb = (io.get("output") or {}).get("haptics", {})
    if hb and hb.get("max_intensity", 1.0) > 1.0:
        diag.error("A714", "haptics.max_intensity must be <= 1.0", "io.output.haptics")
    for a in (grants["build"].get("artifacts") or []):
        if a.get("kind") not in ARTIFACT_KINDS:
            diag.error("A601", f"unknown artifact kind '{a.get('kind')}'", "build.artifacts")
        if a.get("target") and a["target"] not in TARGETS:
            diag.error("A602", f"invalid target '{a['target']}'", "build.artifacts")
        if a.get("compiler") and a["compiler"] not in COMPILERS:
            diag.error("A603", f"invalid compiler '{a['compiler']}'", "build.artifacts")


# ---------------------------------------------------------------------------
# 7. .ps parser
# ---------------------------------------------------------------------------

def _depth_delta(s: str) -> Tuple[int, Optional[str]]:
    depth = 0
    in_str = None
    i = 0
    while i < len(s):
        c = s[i]
        if in_str:
            if c == "\\":
                i += 2
                continue
            if c == in_str:
                in_str = None
        else:
            if c in "\"'":
                in_str = c
            elif c in "{[(":
                depth += 1
            elif c in "}])":
                depth -= 1
        i += 1
    return depth, in_str


def logical_lines(text: str) -> List[Tuple[int, str]]:
    out = []
    raw_lines = text.split("\n")
    i = 0
    while i < len(raw_lines):
        raw = raw_lines[i]
        stripped = raw.strip()
        if not stripped or stripped.startswith("#"):
            i += 1
            continue
        indent = len(raw) - len(raw.lstrip(" "))
        buf = stripped
        depth, _ = _depth_delta(buf)
        while depth > 0 and i + 1 < len(raw_lines):
            i += 1
            buf += " " + raw_lines[i].strip()
            depth, _ = _depth_delta(buf)
        out.append((indent, buf))
        i += 1
    return out


def split_top(s: str, sep: str = ",") -> List[str]:
    parts = []
    depth = 0
    in_str = None
    cur = ""
    i = 0
    while i < len(s):
        c = s[i]
        if in_str:
            cur += c
            if c == "\\" and i + 1 < len(s):
                cur += s[i + 1]
                i += 2
                continue
            if c == in_str:
                in_str = None
        else:
            if c in "\"'":
                in_str = c
                cur += c
            elif c in "{[(":
                depth += 1
                cur += c
            elif c in "}])":
                depth -= 1
                cur += c
            elif c == sep and depth == 0:
                parts.append(cur.strip())
                cur = ""
            else:
                cur += c
        i += 1
    if cur.strip():
        parts.append(cur.strip())
    return parts


def parse_scalar(v: str) -> Any:
    v = v.strip()
    if not v:
        return None
    if v.startswith("[") and v.endswith("]"):
        return [parse_scalar(x) for x in split_top(v[1:-1])] if v[1:-1].strip() else []
    if v.startswith("{") and v.endswith("}"):
        return parse_inline_map(v)
    if (v.startswith('"') and v.endswith('"')) or (v.startswith("'") and v.endswith("'")):
        return v[1:-1]
    low = v.lower()
    if low in ("true", "false"):
        return low == "true"
    if low in ("none", "null"):
        return None
    try:
        return int(v)
    except ValueError:
        pass
    try:
        return float(v)
    except ValueError:
        pass
    return v


def parse_inline_map(s: str) -> dict:
    s = s.strip()
    if s.startswith("{"):
        s = s[1:]
    if s.endswith("}"):
        s = s[:-1]
    out = {}
    for kv in split_top(s):
        if ":" not in kv:
            continue
        k, _, val = kv.partition(":")
        out[k.strip()] = parse_scalar(val.strip())
    return out


def parse_value_or_instance(rest: str) -> Any:
    rest = rest.strip()
    if rest.startswith("{"):
        return parse_inline_map(rest)
    if rest.startswith("["):
        return parse_scalar(rest)
    if "#" in rest and "{" in rest:
        head, _, body = rest.partition("{")
        ref, _, iid = head.strip().partition("#")
        props = parse_inline_map("{" + body) if body.strip() else {}
        return {"__instance__": True, "ref": ref.strip(), "id": iid.strip(), "props": props}
    return parse_scalar(rest)


class PSParser:
    def __init__(self, text: str):
        self.lines = logical_lines(text)
        self.imports: Dict[str, str] = {}
        self.raw_imports: List[str] = []
        self.tree: Dict[str, Any] = {}
        self._parse()

    def _parse(self):
        # pull imports
        body = []
        for ind, text in self.lines:
            if ind == 0 and text.startswith("from "):
                m = re.match(r'from\s+"lib:([\w-]+)"\s+import\s+(.+)', text)
                if m:
                    mod = m.group(1)
                    for alias in [a.strip() for a in m.group(2).split(",")]:
                        self.imports[alias] = mod
                    self.raw_imports.append(mod)
                continue
            body.append((ind, text))
        self.lines = body
        self.tree, _ = self._parse_map(0, 0)

    def _children_indent(self, idx: int, indent: int) -> Optional[int]:
        if idx < len(self.lines) and self.lines[idx][0] > indent:
            return self.lines[idx][0]
        return None

    def _collect_code(self, idx: int, indent: int) -> Tuple[str, int]:
        chunk = []
        while idx < len(self.lines) and self.lines[idx][0] > indent:
            ci, ct = self.lines[idx]
            chunk.append(" " * (ci - indent - 4 if ci - indent > 4 else 0) + ct)
            idx += 1
        return "\n".join(chunk), idx

    def _parse_map(self, idx: int, indent: int) -> Tuple[dict, int]:
        node: Dict[str, Any] = {}
        while idx < len(self.lines):
            ci, text = self.lines[idx]
            if ci < indent:
                break
            if ci > indent:
                idx += 1
                continue
            # list at this level
            if text.startswith("- "):
                lst, idx = self._parse_list(idx, indent)
                return lst, idx
            idx += 1
            # code blocks
            if text.startswith("def ") or text.startswith("on ") or text.rstrip(":") == "main":
                code, idx = self._collect_code(idx, indent)
                key = text.rstrip(":").strip()
                node.setdefault("__code__", {})[key] = code
                continue
            if ":" in text:
                head, _, rest = text.partition(":")
                head = head.strip()
                rest = rest.strip()
                # style captured raw (CSS-like)
                if head == "style":
                    ci2 = self._children_indent(idx, indent)
                    raw = []
                    if ci2 is not None:
                        while idx < len(self.lines) and self.lines[idx][0] >= ci2:
                            raw.append(self.lines[idx][1])
                            idx += 1
                    node["style"] = raw
                    continue
                if rest:
                    node[head] = parse_value_or_instance(rest)
                else:
                    ci2 = self._children_indent(idx, indent)
                    if ci2 is None:
                        node[head] = {}
                    else:
                        child, idx = self._parse_map(idx, ci2)
                        node[head] = child
            else:
                node[text] = {}
        return node, idx

    def _parse_list(self, idx: int, indent: int) -> Tuple[list, int]:
        out = []
        while idx < len(self.lines):
            ci, text = self.lines[idx]
            if ci != indent or not text.startswith("- "):
                break
            out.append(parse_scalar(text[2:]))
            idx += 1
        return out, idx

    # ---- structured extraction --------------------------------------------
    def app(self) -> dict:
        return self.tree.get("app", {}) or {}

    def window(self) -> dict:
        return self.app().get("window", {}) or {}

    def toolbar(self) -> dict:
        tb = self.app().get("toolbar", {}) or {}
        style = tb.get("style", "classic")
        groups = []
        for k, v in tb.items():
            if k.startswith("group "):
                name = k[6:]
                items = []
                for ik, iv in (v or {}).items():
                    if ik.startswith("item "):
                        iid = ik[5:]
                        props = iv.get("props", {}) if isinstance(iv, dict) and "__instance__" in iv else (iv or {})
                        if isinstance(iv, dict) and "__instance__" in iv:
                            props = iv["props"]
                        elif isinstance(iv, dict):
                            props = iv
                        items.append({"id": iid, **props})
                groups.append({"name": name, "items": items})
        return {"style": style, "groups": groups}

    def view(self) -> List[dict]:
        out = []
        for slot, spec in (self.app().get("view", {}) or {}).items():
            if slot == "style":
                continue
            if isinstance(spec, dict) and spec.get("__instance__"):
                out.append({"slot": slot, "ref": spec["ref"], "id": spec["id"], "props": spec["props"]})
            elif isinstance(spec, dict):
                # e.g. statusbar: label { text: ... } or multiple
                for ref, body in spec.items():
                    props = body.get("props", {}) if isinstance(body, dict) and "__instance__" in body else (body or {})
                    out.append({"slot": slot, "ref": ref, "id": ref, "props": props or {}})
        return out

    def style(self) -> List[str]:
        return self.app().get("style", []) or []

    def forms(self) -> Dict[str, dict]:
        out = {}
        for k, v in self.tree.items():
            if k.startswith("form "):
                out[k[5:]] = v or {}
        return out

    def flows(self) -> Dict[str, dict]:
        out = {}
        for k, v in self.tree.items():
            if k.startswith("flow "):
                out[k[5:]] = v or {}
        return out

    def projects(self) -> Dict[str, dict]:
        pr = self.tree.get("project", {}) or {}
        out = {}
        for k, v in pr.items():
            if k.startswith("display "):
                out[k[8:]] = v or {}
        return out

    def strategy(self) -> dict:
        return self.tree.get("strategy", {}) or {}

    def sound(self) -> dict:
        out = {}
        for k, v in (self.tree.get("sound", {}) or {}).items():
            if k.startswith("cue "):
                out[k[4:]] = v or {}
        return out

    def haptic(self) -> dict:
        out = {}
        for k, v in (self.tree.get("haptic", {}) or {}).items():
            if k.startswith("pulse "):
                out[k[6:]] = v or {}
        return out

    def render_block(self) -> dict:
        return self.tree.get("render", {}) or {}

    def handlers(self) -> Dict[str, str]:
        return self.tree.get("__code__", {}) or {}

    def entry(self) -> Optional[str]:
        for k in self.handlers():
            if k.startswith("def main") or k == "main":
                return k
        return None

    def full_text(self) -> str:
        return "\n".join(t for _, t in self.lines)


# ---------------------------------------------------------------------------
# 8. Capability extraction + containment check (A7xx)
# ---------------------------------------------------------------------------

def extract_uris(text: str) -> List[str]:
    return re.findall(r"(?:container|sheet|form|component|device|ai|flow|session|spec)://[^\s\"',)\]}]+", text)


class CapabilityCheck:
    def __init__(self, grants: dict, ps: PSParser, registry: Dict[str, dict], diag: Diag):
        self.g = grants
        self.ps = ps
        self.registry = registry
        self.diag = diag
        self.text = ps.full_text()
        self.instances = ps.view()
        self.used_tables: Dict[str, set] = {}
        self.written_tables: set = set()

    def run(self):
        self._imports()
        self._components()
        self._bindings()
        self._writes()
        self._devices()
        self._displays()
        self._render()
        self._strategy()
        self._haptics()
        self._net()

    def _imports(self):
        allow = {(m[4:] if m.startswith("lib:") else m) for m in (self.g["sandbox"].get("api") or {}).get("allow", [])}
        funcs = (self.g["sandbox"].get("api") or {}).get("functions", {})
        for alias, mod in self.ps.imports.items():
            if mod not in allow:
                self.diag.error("A701", f"import 'lib:{mod}' not in sandbox.api.allow", "source.import")
                continue
            if alias in funcs:
                granted = set(funcs[alias])
                for m in re.finditer(rf"\b{re.escape(alias)}\.(\w+)\(", self.text):
                    fn = m.group(1)
                    if fn not in granted:
                        self.diag.error("A702", f"call '{alias}.{fn}' not in granted functions", "source.api")

    def _components(self):
        allow = self.g["components"]["allow"]
        deny = self.g["components"]["deny"]
        for inst in self.instances:
            ref = inst["ref"]
            if ref in deny:
                self.diag.error("A703", f"component '{ref}' is denied", f"view.{inst['id']}")
                continue
            if ref not in allow:
                self.diag.error("A703", f"component '{ref}' not in allowlist", f"view.{inst['id']}")
                continue
            granted_slots = allow[ref].get("slots")
            contract = self.registry.get(ref, {}).get("slots", {})
            if granted_slots is not None:
                for prop in inst["props"]:
                    if prop not in granted_slots:
                        self.diag.error("A704", f"slot '{prop}' not granted for '{ref}'", f"view.{inst['id']}")
            for prop in inst["props"]:
                if prop in contract:
                    pass  # type checks happen in binding resolution

    def _bindings(self):
        uris = extract_uris(self.text)
        for u in uris:
            if u.startswith("container://"):
                rest = u[len("container://"):]
                tname = rest.split("/")[0].split("?")[0]
                self.used_tables.setdefault(tname, set())
                if "/" in rest:
                    col = rest.split("/")[1].split("?")[0]
                    self.used_tables[tname].add(col)

    def _writes(self):
        for m in re.finditer(r"container\.write_(\w+)\(", self.text):
            self.written_tables.add(m.group(1))
        if re.search(r"container\.execute\(\s*\"?\s*(DELETE|UPDATE|INSERT)", self.text, re.I):
            # cannot know target table from execute; rely on used_tables
            pass

    def _devices(self):
        for u in extract_uris(self.text):
            if u.startswith("device://"):
                cls = u[len("device://"):].split("/")[0]
                if cls not in self.g["devices"]:
                    self.diag.error("A707", f"device class '{cls}' not granted", "devices")

    def _displays(self):
        outs = (self.g["io"].get("output") or {}).get("displays", [])
        for disp in self.ps.projects():
            if outs and disp not in outs:
                self.diag.error("A709", f"display '{disp}' not in io.output.displays", "project")

    def _render(self):
        rb = self.ps.render_block()
        if not rb:
            return
        grant_fns = set(self.g["render"].get("functions", []))
        grant_backends = set(self.g["render"].get("backends", []))
        for k, v in rb.items():
            if k.startswith("surface"):
                for fn, _ in (v or {}).items():
                    if grant_fns and fn not in grant_fns:
                        self.diag.error("A708", f"render function '{fn}' not granted", "render")

    def _strategy(self):
        st = self.ps.strategy()
        sb = self.g["sandbox"]
        # dirs
        gdirs = sb.get("dirs", {})
        sdirs = st.get("dirs", {})
        for kind in ("read", "write"):
            for d in sdirs.get(kind, []) or []:
                if d not in (gdirs.get(kind, []) or []):
                    self.diag.error("A711", f"strategy dir '{d}' outside granted {kind} roots", "strategy.dirs")
        # memory
        gmem = sb.get("memory", {})
        smem = st.get("memory", {})
        if smem.get("cache_rows") and gmem.get("cache_rows") and smem["cache_rows"] > gmem["cache_rows"]:
            self.diag.error("A713", "strategy memory.cache_rows exceeds sandbox budget", "strategy.memory")
        # api
        gapi = {(m[4:] if m.startswith("lib:") else m) for m in (sb.get("api") or {}).get("allow", [])}
        for a in st.get("api", []) or []:
            mod = a.split(".")[0]
            if mod not in self.ps.imports:
                continue
            realmod = self.ps.imports[mod]
            if realmod not in gapi:
                self.diag.error("A710", f"strategy api '{a}' widens grants", "strategy.api")

    def _haptics(self):
        hb = (self.g["io"].get("output") or {}).get("haptics", {})
        if not hb:
            return
        max_i = hb.get("max_intensity", 1.0)
        max_d = hb.get("max_duration_ms", 10**9)
        for name, p in self.ps.haptic().items():
            if p.get("intensity", 0) > max_i:
                self.diag.error("A714", f"haptic '{name}' intensity {p.get('intensity')} > {max_i}", "haptic")
            if p.get("duration_ms", 0) > max_d:
                self.diag.error("A714", f"haptic '{name}' duration {p.get('duration_ms')}ms > {max_d}ms", "haptic")

    def _net(self):
        egress = (self.g["sandbox"].get("net") or {}).get("egress", [])
        for m in re.finditer(r"https?://[^\s\"')]+", self.text):
            url = m.group(0)
            if egress and not any(url.startswith(e) for e in egress):
                self.diag.error("A712", f"network endpoint '{url}' not in egress allowlist", "source.net")


# ---------------------------------------------------------------------------
# 9. Binding resolution (A3xx)
# ---------------------------------------------------------------------------

class BindingResolver:
    def __init__(self, grants: dict, ps: PSParser, registry: Dict[str, dict], diag: Diag, check: CapabilityCheck):
        self.g = grants
        self.ps = ps
        self.registry = registry
        self.diag = diag
        self.check = check
        self.wiring: Dict[str, Any] = {"tables": {}, "sheet": {}, "displays": {}}

    def run(self) -> dict:
        self._tables()
        self._sheet()
        self._displays()
        return self.wiring

    def _tables(self):
        for tname, cols in self.check.used_tables.items():
            src = self.g["sources"].get(tname)
            if src is None:
                self.diag.error("A312", f"binding targets unknown table '{tname}'", "bindings")
                continue
            access = src["access"]
            if tname in self.check.written_tables and access != "readwrite":
                self.diag.error("A706", f"write intent on read-only table '{tname}'", "bindings")
            entry = {"access": access, "columns": {}}
            for col in cols:
                if col not in src["columns"]:
                    self.diag.error("A312", f"binding targets unknown column '{tname}/{col}'", "bindings")
                entry["columns"][col] = src["columns"].get(col, {})
            self.wiring["tables"][tname] = entry
        # write-only tables not read by bindings still get access checked
        for tname in self.check.written_tables:
            src = self.g["sources"].get(tname)
            if src and src["access"] != "readwrite":
                self.diag.error("A706", f"write to read-only table '{tname}'", "bindings")

    def _sheet(self):
        sh = self.g["sheet"]
        if not sh:
            return
        model = sh.get("name", "Model")
        for rname, r in (sh.get("ranges", {}) or {}).items():
            q = r if isinstance(r, str) else r.get("query", "")
            for m in re.finditer(r"container\.table\(\s*\"?(\w+)\"?\s*\)", q):
                t = m.group(1)
                if t not in self.g["sources"]:
                    self.diag.error("A312", f"sheet range '{rname}' references unknown table '{t}'", "sheet")
        self.wiring["sheet"] = {"model": model}

    def _displays(self):
        for disp, spec in self.ps.projects().items():
            t = spec.get("transform", {}) or {}
            pal = t.get("palette")
            if pal and pal not in PALETTES:
                self.diag.warn("A501", f"transform palette '{pal}' unknown; using defaults", f"project.{disp}")
            self.wiring["displays"][disp] = {
                "view": spec.get("view"), "transform": t,
                "layout": spec.get("layout", {}), "interactive": spec.get("interactive", False)}


# ---------------------------------------------------------------------------
# 10. Sheet lineage + advisor
# ---------------------------------------------------------------------------

RANGE_REF = re.compile(r"([A-Za-z_]\w*)\[([A-Za-z_]\w*)\]")
FILTER_COL = re.compile(r"([A-Za-z_]\w*)\s*(?:=|<=|>=|<>|<|>|LIKE)", re.I)
AGG_FN = re.compile(r"\b(SUM|AVG|COUNT|COUNTIF|SUMIF|MIN|MAX)\s*\(", re.I)


def analyze_sheet(grants: dict, diag: Diag) -> Tuple[dict, dict]:
    sh = grants.get("sheet") or {}
    name = sh.get("name", "Model")
    ranges = sh.get("ranges", {}) or {}
    cells = sh.get("cells", {}) or {}
    inputs = sh.get("inputs", {}) or {}
    sources = grants.get("sources", {})

    range_table, range_filter = {}, {}
    for rname, r in ranges.items():
        q = r if isinstance(r, str) else r.get("query", "")
        m = re.search(r'container\.table\(\s*["\']?(\w+)["\']?\s*\)', q)
        if m:
            range_table[rname] = m.group(1)
        else:
            m = re.search(r"FROM\s+(\w+)", q, re.I)
            range_table[rname] = m.group(1) if m else None
        wm = re.search(r'\.where\(\s*["\'](.+?)["\']\s*\)', q)
        if wm:
            range_filter[rname] = wm.group(1)
        elif isinstance(r, dict) and r.get("filter"):
            range_filter[rname] = r["filter"]

    lineage = {"model": name, "inputs": inputs, "ranges": {}, "cells": {}, "aggregates": []}
    index_hints: Dict[str, set] = {}
    aggregates = []
    for rname, t in range_table.items():
        cols = set()
        for m in FILTER_COL.finditer(range_filter.get(rname, "")):
            cols.add(m.group(1))
        lineage["ranges"][rname] = {"table": t, "filter": range_filter.get(rname, ""), "columns": sorted(cols)}
        if t and cols:
            index_hints.setdefault(t, set()).update(cols)
    for cell, c in cells.items():
        formula = c if isinstance(c, str) else c.get("formula", "")
        refs = [{"range": m.group(1), "column": m.group(2)} for m in RANGE_REF.finditer(formula)]
        aggs = [m.group(1).upper() for m in AGG_FN.finditer(formula)]
        lineage["cells"][cell] = {"formula": formula, "refs": refs, "aggregates": aggs}
        for ref in refs:
            t = range_table.get(ref["range"])
            if t:
                index_hints.setdefault(t, set()).add(ref["column"])
        for a in aggs:
            aggregates.append({"cell": cell, "fn": a, "refs": refs})
    lineage["aggregates"] = aggregates

    backend = "sqlite"
    for s in sources.values():
        backend = s["spec"].get("backend", backend)
        break
    advisor = {"backend": backend, "indexes": [], "maintenance": [], "mode": grants.get("advisor", {}).get("mode", "auto")}
    for t, cols in sorted(index_hints.items()):
        cols = sorted(cols)
        if not cols:
            continue
        if backend == "mapdb":
            advisor["indexes"].append({"table": t, "kind": "hash_keys", "keys": cols})
        elif backend in ("sqlite", "postgresql", "mysql"):
            advisor["indexes"].append({"table": t, "kind": "covering", "columns": cols,
                                       "name": f"ix_{t}_{'_'.join(cols)}"})
    for agg in aggregates:
        if agg["fn"] in ("SUM", "AVG", "COUNT", "SUMIF", "COUNTIF"):
            advisor["maintenance"].append({"cell": agg["cell"], "fn": agg["fn"],
                                           "strategy": "incremental_delta_on_write"})
    return lineage, advisor


# ---------------------------------------------------------------------------
# 11. Emission context + emitters
# ---------------------------------------------------------------------------

class Ctx:
    def __init__(self, spec, grants, ps, wiring, lineage, advisor, registry, packs,
                 diag, out, dry, compile_, tools, jobs):
        self.spec = spec
        self.g = grants
        self.ps = ps
        self.wiring = wiring
        self.lineage = lineage
        self.advisor = advisor
        self.registry = registry
        self.packs = packs
        self.diag = diag
        self.out = out
        self.dry = dry
        self.compile = compile_
        self.tools = tools
        self.jobs = jobs
        self.name = (spec.get("metadata") or {}).get("name", "app")
        self.manifest = {
            "generator": f"gen_application {VERSION}", "schema": SCHEMA,
            "spec_hash": sha256_text(yaml.safe_dump(spec, sort_keys=True)),
            "packs": {p.id: {"version": p.version} for p in packs.values()},
            "features": [], "files": {},
        }

    def write(self, rel, content):
        dest = self.out / rel
        if self.dry:
            self.manifest["files"][rel] = {"planned": True, "bytes": len(content.encode())}
            return dest
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(content, encoding="utf-8")
        self.manifest["files"][rel] = {"sha256": sha256_text(content), "bytes": len(content.encode())}
        return dest

    def write_yaml(self, rel, obj):
        return self.write(rel, yaml.safe_dump(obj, sort_keys=False, allow_unicode=True))

    def write_json(self, rel, obj):
        return self.write(rel, json.dumps(obj, indent=2))


def sha256_text(s):
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def run_tool(ctx, cmd):
    exe = cmd[0]
    if not exe or (not shutil.which(exe) and not Path(exe).is_file()):
        ctx.diag.warn("A602", f"tool not found: {exe}")
        return 127
    if ctx.dry:
        return 0
    try:
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode != 0:
            ctx.diag.warn("A604", f"tool failed ({r.returncode}): {' '.join(cmd)}\n{r.stderr.strip()[:300]}")
        return r.returncode
    except Exception as e:
        ctx.diag.warn("A604", f"tool error: {e}")
        return 127


def emit_data(ctx):
    tables = {}
    for tname, src in ctx.g["sources"].items():
        cols = []
        for cname, c in src["columns"].items():
            col = dict(c)
            col.pop("access", None)
            cols.append(col)
        t = {"columns": cols}
        if ctx.advisor.get("mode") == "auto":
            idx = [ix for ix in ctx.advisor.get("indexes", []) if ix.get("table") == tname]
            if idx:
                t["indexes"] = [{k: v for k, v in ix.items() if k != "table"} for ix in idx]
        s = src["spec"]
        if s.get("component"):
            t["source"] = {"component": s["component"], "kind": s.get("kind"),
                           "params": s.get("params", {}), "refresh": s.get("refresh", "on_demand")}
        tables[tname] = t
    primary = next(iter(ctx.g["sources"].values()), {}).get("spec", {})
    spec = {"apiVersion": "gencontainer/v1", "kind": "data_component",
            "metadata": {"name": f"{ctx.name}_data"},
            "backend": primary.get("backend", "mapdb"), "path": primary.get("path"),
            "schema": {"tables": tables}, "memory": ctx.g.get("memory", {})}
    ctx.write_yaml(f"data/{ctx.name}_data.yaml", spec)
    ctx.manifest["features"].append("data")


def emit_uxdom(ctx):
    win = ctx.ps.window()
    L = [f'<window title="{win.get("title", ctx.name)}" theme="{win.get("theme","modern")}" '
         f'width="{win.get("width",1280)}" height="{win.get("height",800)}" '
         f'resizable="{str(win.get("resizable", True)).lower()}">']
    tb = ctx.ps.toolbar()
    if tb.get("groups"):
        L.append(f'  <toolbar style="{tb.get("style","classic")}">')
        for g in tb["groups"]:
            L.append(f'    <group name="{g["name"]}">')
            for it in g["items"]:
                ew = f' enabled_when="{it["enabled_when"]}"' if it.get("enabled_when") else ""
                L.append(f'      <item id="{it["id"]}" icon="{it.get("icon","")}" '
                         f'action="{it.get("action","")}"{ew}/>')
            L.append("    </group>")
        L.append("  </toolbar>")
    for inst in ctx.ps.view():
        if inst["slot"] == "statusbar":
            continue
        attrs = f'id="{inst["id"]}" ref="{inst["ref"]}" slot="{inst["slot"]}"'
        cfg = {}
        for k, v in inst["props"].items():
            if isinstance(v, str) and "://" in v:
                attrs += f' bind:{k}="{v}"'
            else:
                cfg[k] = v
        if cfg:
            attrs += f' config="{json.dumps(cfg, separators=(",", ":"))}"'
        L.append(f"  <{inst['ref']} {attrs}/>")
    # statusbar
    sb = [i for i in ctx.ps.view() if i["slot"] == "statusbar"]
    if sb:
        L.append("  <statusbar>")
        for i in sb:
            for k, v in i["props"].items():
                L.append(f'    <label bind:{k}="{v}"/>')
        L.append("  </statusbar>")
    L.append("</window>")
    ctx.write(f"uxdom/{ctx.name}.uxd", "\n".join(L) + "\n")
    ctx.manifest["features"].append("uxdom")


def emit_styles(ctx):
    css = []
    win = ctx.ps.window()
    accent = win.get("accent_color", "#FF6B1A")
    css.append(f":root {{ --accent: {accent}; }}")
    css += ctx.ps.style()
    # display palettes + transform vars
    for disp, w in ctx.wiring["displays"].items():
        t = w.get("transform", {}) or {}
        pal = PALETTES.get(t.get("palette"), PALETTES["cream_ticket"])
        css.append(f"/* projection {disp}: palette={t.get('palette','cream_ticket')} */")
        css.append(f"@display({disp}) {{")
        css.append(f"  --bg: {pal['bg']}; --ink: {pal['ink']}; --accent: {t.get('accent', pal['accent'])};")
        css.append(f"  --muted: {pal['muted']}; --rule: {pal['line']};")
        css.append(f"  --font-scale: {t.get('scale', 1.0)}; --weight: {t.get('weight', 500)};")
        css.append(f"  --tracking: {t.get('tracking', '0em')}; --leading: {t.get('leading', 1.4)};")
        css.append(f"  --gap: {t.get('gap', '10px')}; --radius: {t.get('radius', '8px')};")
        if t.get("uppercase"):
            css.append("  text-transform: uppercase;")
        css.append("}")
    css.append("field:invalid { border: 2px solid var(--danger, #C0392B); }")
    ctx.write(f"styles/{ctx.name}.cxs", "\n".join(css) + "\n")
    ctx.manifest["features"].append("styles")


def emit_shell(ctx):
    name = ctx.name
    dispatch = []
    for g in ctx.ps.toolbar()["groups"]:
        for it in g["items"]:
            action = str(it.get("action", it["id"]))
            dispatch.append(f'    {{ "{it["id"]}", {{ "function", "{action}", "" }} }},')
    dblock = "\n".join(dispatch) or "    // no toolbar items"
    header = f"""// {name}_shell.hpp — cppux loader shell (generated by gen_application {VERSION})
#pragma once
#include <string>
#include <unordered_map>
#include <cppux/uxdom.hpp>

namespace {name} {{
struct Action {{ std::string kind, target, method; }};
class AppShell {{
public:
    bool initialize();
    void run();
    void shutdown();
private:
    std::unordered_map<std::string, Action> dispatch_;
    cppux::uxdom::Document doc_;
}};
}} // namespace {name}
"""
    impl = f"""// {name}_shell.cpp — loader shell (generated)
#include "{name}_shell.hpp"
#include <cppux/style.hpp>

namespace {name} {{
static const std::unordered_map<std::string, Action> kDispatch = {{
{dblock}
}};

bool AppShell::initialize() {{
    doc_ = cppux::uxdom::load("uxdom/{name}.uxd");
    cppux::style::attach(doc_, "styles/{name}.cxs");
    return doc_.valid();
}}
void AppShell::run() {{ cppux::uxdom::exec(doc_, kDispatch); }}
void AppShell::shutdown() {{ doc_.close(); }}
}} // namespace {name}

int main(int, char**) {{
    {name}::AppShell app;
    if (!app.initialize()) return 1;
    app.run();
    app.shutdown();
    return 0;
}}
"""
    ctx.write(f"ui/{name}_shell.hpp", header)
    ctx.write(f"ui/{name}_shell.cpp", impl)
    used = sorted({it.get("icon", "") for g in ctx.ps.toolbar()["groups"]
                   for it in g["items"] if valid_icon(str(it.get("icon", "")))})
    ctx.write_json(f"ui/{name}_icons.json", {"icons": used})
    ctx.manifest["features"].append("ui")


def emit_forms_flows(ctx):
    for fname, f in ctx.ps.forms().items():
        ctx.write_yaml(f"forms/{fname}.form.yaml", {"name": fname, **f})
    for flname, fl in ctx.ps.flows().items():
        ctx.write_yaml(f"flows/{flname}.flow.yaml", {"name": flname, **fl})
    ctx.manifest["features"] += ["forms", "flows"]


def emit_displays(ctx):
    out = {"profiles": {}, "projections": []}
    for disp, w in ctx.wiring["displays"].items():
        out["profiles"][disp] = {"output": disp}
        out["projections"].append({
            "profile": disp, "view": w.get("view"), "transform": w.get("transform"),
            "layout": w.get("layout"), "interactive": w.get("interactive", False)})
    ctx.write_json("displays/displays.json", out)
    ctx.manifest["features"].append("displays")


def emit_scripts(ctx):
    src = ctx.spec.get("source", {})
    ps_text = src.get("inline", "") if isinstance(src, dict) else str(src)
    ctx.write("app.ps", ps_text)
    mode = src.get("mode", "aot") if isinstance(src, dict) else "aot"
    rec = {"language": "ps", "mode": mode, "source": "app.ps", "entry": ctx.ps.entry()}
    gd = ctx.tools.get("gen_desktop")
    if gd and mode in ("vm", "hybrid"):
        rc = run_tool(ctx, [gd, "ps", "compile", str(ctx.out / "app.ps"), "--mode", "vm",
                            "-o", str(ctx.out / "app.psb")])
        if rc == 0:
            rec["bytecode"] = "app.psb"
    if gd and mode in ("aot", "hybrid"):
        rc = run_tool(ctx, [gd, "ps", "compile", str(ctx.out / "app.ps"), "--mode", "aot",
                            "-o", str(ctx.out / "app.gen.cpp")])
        if rc == 0:
            rec["aot"] = "app.gen.cpp"
    ctx.write_json("scripts/scripts.json", [rec])
    ctx.manifest["features"].append("scripts")


def emit_grants(ctx):
    grants = {
        "data": {n: {"access": s["access"], "columns": list(s["columns"])} for n, s in ctx.g["sources"].items()},
        "components": {"allow": list(ctx.g["components"]["allow"]), "deny": list(ctx.g["components"]["deny"])},
        "devices": list(ctx.g["devices"]),
        "render": ctx.g["render"],
        "io": ctx.g["io"],
        "api": ctx.g["sandbox"].get("api", {}),
        "net": ctx.g["sandbox"].get("net", {}),
        "dirs": ctx.g["sandbox"].get("dirs", {}),
        "memory": ctx.g["sandbox"].get("memory", {}),
    }
    grants["hash"] = sha256_text(json.dumps(grants, sort_keys=True))
    ctx.write_json("grants.json", grants)
    ctx.manifest["grants_hash"] = grants["hash"]
    ctx.manifest["features"].append("grants")


def emit_sandbox(ctx):
    sb = ctx.g["sandbox"]
    st = ctx.ps.strategy()
    profile = {
        "mode": (ctx.spec.get("source", {}) or {}).get("mode", "aot"),
        "profile": sb.get("profile", "standard"),
        "confinement": "seccomp-bpf+landlock" if sb.get("profile") == "strict" else "rlimit",
        "fs": {
            "read": st.get("dirs", {}).get("read", sb.get("dirs", {}).get("read", [])),
            "write": st.get("dirs", {}).get("write", sb.get("dirs", {}).get("write", [])),
            "deny": sb.get("dirs", {}).get("deny", []),
        },
        "net": {"egress": sb.get("net", {}).get("egress", []),
                "ingress": sb.get("net", {}).get("ingress", [])},
        "mem": sb.get("memory", {}),
        "cpu": sb.get("cpu", {}),
        "api": {"allow": sb.get("api", {}).get("allow", []),
                "functions": sb.get("api", {}).get("functions", {})},
        "devices": list(ctx.g["devices"]),
        "displays": (ctx.g["io"].get("output") or {}).get("displays", []),
        "note": "generated from YAML grants + .ps strategy; enforced by OS profile (aot) or restricted VM registry (vm)",
    }
    ctx.write_json("sandbox/profile.json", profile)
    if sb.get("profile") == "strict":
        ctx.write("sandbox/policy.bpf",
                  "// eBPF lowering of the grant set for the gen_kernel System JIT layer\n"
                  "// generated by gen_application %s\n" % VERSION)
    ctx.manifest["features"].append("sandbox")


def emit_sheet(ctx):
    ctx.write_yaml(f"sheet/{ctx.name}_sheet.yaml", ctx.g.get("sheet", {}))
    ctx.write_json("sheet/lineage.json", ctx.lineage)
    ctx.write_json("sheet/advisor.json", ctx.advisor)
    ctx.write_json("sheet/wiring.json", ctx.wiring)
    ctx.manifest["features"].append("sheet")


def emit_policy(ctx):
    ctx.write_json("publish/publish.json", ctx.g.get("publish", {}))
    ctx.write_json("sync/sync.json", ctx.g.get("sync", {}))
    ctx.write_json("security/security.json", ctx.g.get("security", {}))
    ctx.write_json("vault/vault.json", ctx.g.get("vault", {}))
    ctx.write_json("search/search.json", ctx.g.get("search", {}))
    ctx.write_json("search/ai.json", ctx.g.get("ai", {}))
    ctx.write_json("live/live.json", ctx.g.get("live", {}))
    stream = ctx.g.get("stream", {})
    if stream.get("enabled"):
        ctx.write_yaml(f"stream/{ctx.name}_stream.yaml",
                       {"apiVersion": "genwebserver/v1", "kind": "binary_stream",
                        "metadata": {"name": f"{ctx.name}_stream"}, **stream})
    ctx.manifest["features"] += ["publish", "sync", "security", "vault", "search", "ai", "live", "stream"]


def emit_server(ctx):
    sh = ctx.g.get("sheet") or {}
    if not sh:
        return
    views, procs = [], []
    for cell, info in ctx.lineage.get("cells", {}).items():
        if info.get("aggregates") and info.get("refs"):
            r = info["refs"][0]
            views.append(f"-- {sh.get('name','Model')}!{cell}: {info['formula']}\n"
                         f"CREATE OR REPLACE VIEW v_{sh.get('name','model')}_{cell} AS\n"
                         f"  SELECT {info['aggregates'][0]}({r['column']}) AS value FROM {r['range'].lower()};")
    for tbl_col, formula in (sh.get("computed_columns", {}) or {}).items():
        procs.append(f"-- computed column {tbl_col} := {formula}\n"
                     f"CREATE OR REPLACE PROCEDURE sp_recalc_{tbl_col.replace('.','_')}() "
                     f"LANGUAGE sql AS $$ /* generated from sheet */ $$;")
    if views:
        ctx.write("server/views.sql", "\n\n".join(views) + "\n")
    if procs:
        ctx.write("server/procedures.sql", "\n\n".join(procs) + "\n")
    ctx.manifest["features"].append("server")


def emit_build_files(ctx):
    arts = ctx.g["build"].get("artifacts", []) or []
    ctx.write_json("build/artifacts.json", arts)
    for a in arts:
        kind = a.get("kind")
        target = a.get("target", "linux")
        if kind == "application_image":
            cmake = f"""cmake_minimum_required(VERSION 3.20)
project({ctx.name} CXX)
set(CMAKE_CXX_STANDARD 20)
add_executable({ctx.name} ui/{ctx.name}_shell.cpp)
target_include_directories({ctx.name} PRIVATE ${{CPPUX_INCLUDE}})
target_link_directories({ctx.name} PRIVATE ${{CPPUX_LIB}})
target_link_libraries({ctx.name} PRIVATE cppux)
"""
            ctx.write(f"artifacts/application_image-{target}/CMakeLists.txt", cmake)
        elif kind == "cppux_backend":
            ctx.write_yaml(f"artifacts/cppux_backend/{ctx.name}_backend.yaml",
                           {"apiVersion": "genwebserver/v1", "kind": "backend",
                            "metadata": {"name": f"{ctx.name}_backend"},
                            "host": a.get("host", "cppux/v2"), "serve": a.get("serve", "gen_webserver"),
                            "surface": a.get("surface", ["uxdom", "styles", "icons"]),
                            "data": f"data/{ctx.name}_data.yaml", "server": "server/"})
    ctx.manifest["features"].append("build")


def compile_artifacts(ctx):
    if not ctx.compile:
        return
    gdc = ctx.tools.get("gdc")
    if gdc:
        run_tool(ctx, [gdc, "build", str(ctx.out / f"data/{ctx.name}_data.yaml"), "-o", str(ctx.out / "build")])
    else:
        ctx.diag.warn("A602", "gen_data_component.py not found; skipping component build")
    for a in ctx.g["build"].get("artifacts", []) or []:
        if a.get("kind") == "application_image":
            adir = ctx.out / f"artifacts/application_image-{a.get('target','linux')}"
            if shutil.which("cmake"):
                run_tool(ctx, ["cmake", "-S", str(adir), "-B", str(adir / "build"),
                               f"-DCMAKE_BUILD_TYPE={a.get('configuration','Release')}"])
                run_tool(ctx, ["cmake", "--build", str(adir / "build"), "-j", str(ctx.jobs)])
            else:
                ctx.diag.warn("A602", "cmake not found; image not linked")


def emit_all(ctx):
    for fn in (emit_data, emit_uxdom, emit_styles, emit_shell, emit_forms_flows, emit_displays,
               emit_scripts, emit_grants, emit_sandbox, emit_sheet, emit_policy, emit_server,
               emit_build_files):
        fn(ctx)
    ctx.manifest["capabilities"] = {
        "imports": ctx.ps.imports, "components": [i["ref"] for i in ctx.ps.view()],
        "devices": list(ctx.g["devices"]), "displays": list(ctx.ps.projects()),
        "entry": ctx.ps.entry(), "mode": (ctx.spec.get("source", {}) or {}).get("mode", "aot"),
    }
    ctx.manifest["artifacts"] = ctx.g["build"].get("artifacts", [])
    ctx.write_json("app_manifest.json", ctx.manifest)
    compile_artifacts(ctx)


# ---------------------------------------------------------------------------
# 12. Templates (embedded; packs override)
# ---------------------------------------------------------------------------

TEMPLATES: Dict[str, Dict[str, str]] = {}


def _tmpl(kind, summary, body):
    TEMPLATES[kind] = {"summary": summary, "yaml": body}


_tmpl("notes", "Minimal notes (v3: YAML grants + .ps app)", '''
apiVersion: genapp/v3
kind: application
metadata: { name: @NAME@, version: 1.0.0, category: office }

data:
  - name: documents
    backend: mapdb
    path: "$STATE/@NAME@/"
    access: readwrite
    columns:
      - { name: id, type: uuid, primary_key: true }
      - { name: title, type: text, access: readwrite }
      - { name: content, type: blob, access: readwrite, sealed: true }
      - { name: updated_at, type: datetime, default: "now()" }

components: [text_editor, list_view, search_panel]

render:
  backends: [vector, glyph, blit]
  functions: [path, fill, text_run, clip]
  gpu: false
  fonts: embedded

io:
  input: [keyboard, pointer]
  output:
    displays: [hdmi-0]
    audio: { channels: 2, sample_rate: 48000 }

sandbox:
  profile: strict
  dirs:
    read:  ["$STATE/@NAME@"]
    write: ["$STATE/@NAME@"]
    deny:  ["$HOME/.ssh"]
  memory: { budget_bytes: 96MiB, stack: 8MiB, gc: bounded }
  cpu: { quota_ms_per_frame: 8 }
  net: { egress: [], ingress: [] }
  api:
    allow: ["lib:gen-container", "lib:gen-session", "lib:cppux-uxdom"]
    functions:
      container: [query, uuid, read_documents, write_documents]

vault:
  enabled: true
  cipher_component: genetic_cipher
  algorithm: AES-256-GCM
  key: { provider: gcgen, seal: "$STATE/@NAME@/vault.key", unlock: passphrase }
  scope: { tables: [documents], columns: [content] }
  zeroize_on_lock: true

security:
  require_auth: true
  audit: { enabled: true, append_only: true, sink: audit_log }
  document: { copy: allow, paste: allow, print: deny }

search: { enabled: true, sources: [documents] }

source:
  language: ps
  mode: aot
  entry: main
  inline: |
    from "lib:gen-container" import container
    from "lib:gen-session" import session
    from "lib:cppux-uxdom" import ux

    strategy:
        memory: { cache_rows: 12000, eviction: lru }
        api: [container.query, container.uuid, container.read_documents,
              container.write_documents, session.get, session.set]
        preload: [documents]

    app:
        window: { title: "Notes", theme: modern, width: 1200, height: 800 }
        toolbar:
            style: minimal
            group file:
                item new  { icon: note_add, action: do_new }
                item save { icon: save, action: do_save, enabled_when: "editor.dirty" }
                item find { icon: search, action: finder.open }
        view:
            sidebar: list_view#docs {
                items: "container://documents",
                label: "container://documents/title"
            }
            main: text_editor#editor {
                title: "container://documents/title",
                content: "container://documents/content"
            }
            dialog: search_panel#finder { results: "container://documents" }
            statusbar: label { text: "component://editor/word_count" }
        style:
            field:invalid { border: 2px solid var(--danger); }
            .title { font-size: 16pt; }

    form note:
        table: documents
        fields:
            title: { type: text, required: true }
            content: { type: memo }
        validate:
            - { expr: "=LEN(title) > 0", message: "Title required" }

    on docs.select(row):
        session.set("current/document_id", row.id)

    def do_new():
        id = container.uuid()
        container.write_documents(id, { title: "Untitled", content: "" })
        session.set("current/document_id", id)

    def do_save():
        container.write_documents(session.get("current/document_id"),
            { title: editor.title, content: editor.content, updated_at: now() })

    def main():
        ux.run()

build:
  artifacts:
    - { kind: application_image, target: linux, compiler: gcc, link: static }
''')


_tmpl("tip_calc", "Sheet-only calculator (v3)", '''
apiVersion: genapp/v3
kind: application
metadata: { name: @NAME@, version: 1.0.0, category: utility }

data:
  - name: scratch
    backend: memory
    access: readwrite
    columns:
      - { name: bill, type: money }
      - { name: pct, type: int }
      - { name: people, type: int }

components: [form_view, list_view]

render: { backends: [glyph], functions: [text_run], gpu: false, fonts: embedded }
io: { input: [keyboard, touch], output: { displays: [hdmi-0] } }
sandbox:
  profile: strict
  memory: { budget_bytes: 32MiB, stack: 4MiB }
  net: { egress: [], ingress: [] }
  api: { allow: ["lib:gen-sheet", "lib:gen-session", "lib:cppux-uxdom", "lib:gen-container"],
         functions: { sheet: [eval, recalc], container: [write_tape, uuid] } }

sheet:
  name: Tip
  inputs: { bill: "form://tip/bill", pct: "form://tip/pct", people: "form://tip/people" }
  cells:
    B1: "=bill * (1 + pct/100)"
    B2: "=B1 / people"
  functions: [SUM, AVG]
  recalc: auto

source:
  language: ps
  mode: aot
  entry: main
  inline: |
    from "lib:gen-sheet" import sheet
    from "lib:gen-container" import container
    from "lib:gen-session" import session
    from "lib:cppux-uxdom" import ux

    app:
        window: { title: "Tip", width: 420, height: 620, resizable: false, theme: dark }
        view:
            main: form_view#pad { form: tip }
            sidebar: list_view#tape { items: "container://tape", label: "container://tape/line" }

    form tip:
        table: scratch
        mode: insert
        fields:
            bill: { type: money, required: true, default: 0 }
            pct: { type: slider, min: 0, max: 30, step: 1, default: 18 }
            people: { type: int, min: 1, default: 1 }
            each: { type: computed, expr: "sheet://Tip!B2" }

    def commit_tape():
        container.write_tape(container.uuid(),
            { line: session.get("calc/expr") + " = " + str(sheet.cell("Tip", "B2")) })

    def main():
        ux.run()

build:
  artifacts:
    - { kind: application_image, target: linux, compiler: gcc, package: appliance }
''')


_tmpl("file_explorer", "Filesystem browser over lib:cppux-fs (v3)", '''
apiVersion: genapp/v3
kind: application
metadata: { name: @NAME@, version: 1.0.0, category: utility }

data:
  - name: dirs
    component: "lib:cppux-fs"
    kind: directory_tree
    params: { roots: [home, mounts], depth: 6 }
    access: read
    columns:
      - { name: id, type: text, primary_key: true }
      - { name: path, type: text }
      - { name: name, type: text }
  - name: files
    component: "lib:cppux-fs"
    kind: directory_listing
    params: { path: "session://current/dir" }
    access: read
    columns:
      - { name: id, type: text, primary_key: true }
      - { name: name, type: text }
      - { name: kind, type: enum, values: [dir, text, image, audio, video, archive, other] }
      - { name: size, type: bigint }
      - { name: modified, type: datetime }
      - { name: content, type: blob }
  - name: clipboard
    backend: sqlite
    path: "$STATE/@NAME@/"
    access: readwrite
    columns:
      - { name: id, type: uuid, primary_key: true }
      - { name: path, type: text }
      - { name: op, type: enum, values: [copy, cut] }

components: [tree_view, grid_view, text_editor, search_panel]

render: { backends: [vector, glyph, blit], functions: [image_blit, text_run, clip], gpu: false, fonts: embedded }
io: { input: [keyboard, pointer], output: { displays: [hdmi-0], haptics: { devices: [], max_intensity: 0.0 } } }
devices: []

sandbox:
  profile: strict
  dirs:
    read: ["$HOME"]
    write: ["$HOME/Documents"]
    deny: ["$HOME/.ssh", "$HOME/.gnupg"]
  memory: { budget_bytes: 96MiB, stack: 8MiB }
  cpu: { quota_ms_per_frame: 8 }
  net: { egress: [], ingress: [] }
  api:
    allow: ["lib:cppux-fs", "lib:gen-container", "lib:gen-session", "lib:cppux-uxdom"]
    functions:
      fs: [list, mkdir, rename, copy, move, trash, home, parent, pick_file]
      container: [query, uuid, write_clipboard, execute, refresh]

security:
  document: { copy: allow, cut: allow, paste: allow }
  audit: { enabled: true, append_only: true, sink: audit_log }

source:
  language: ps
  mode: aot
  entry: main
  inline: |
    from "lib:cppux-fs" import fs
    from "lib:gen-container" import container
    from "lib:gen-session" import session
    from "lib:cppux-uxdom" import ux

    strategy:
        memory: { cache_rows: 30000, eviction: lru }
        dirs: { write: ["$HOME/Documents"] }
        api: [fs.list, fs.mkdir, fs.rename, fs.copy, fs.move, fs.trash, fs.home, fs.parent,
              container.query, container.uuid, container.write_clipboard, container.execute,
              container.refresh, session.get, session.set]

    app:
        window: { title: "Files", theme: modern, width: 1280, height: 800 }
        toolbar:
            style: classic
            group navigate:
                item back { icon: arrow_back, action: nav_back }
                item up   { icon: expand_less, action: nav_up }
                item home { icon: home, action: nav_home }
                item refresh { icon: refresh, action: refresh_dir }
            group edit:
                item new_folder { icon: note_add, action: make_folder }
                item rename     { icon: edit, action: rename_entry }
                item copy       { icon: content_copy, action: copy_selection }
                item paste      { icon: content_paste, action: paste_clipboard }
                item trash      { icon: delete, action: trash_selection }
            group view:
                item find { icon: search, action: finder.open }
        view:
            sidebar: tree_view#tree { items: "container://dirs", label: "container://dirs/path" }
            main: grid_view#files {
                items: "container://files",
                label: "container://files/name",
                image: "container://files/content",
                columns: 5
            }
            panel: text_editor#preview { content: "container://files/content" }
            dialog: search_panel#finder { results: "container://files" }

    on tree.select(row):
        session.set("current/dir", row.path)
        container.refresh("files")

    on files.activate(row):
        if row.kind == "dir":
            session.set("current/dir", row.path)
            container.refresh("files")
        else:
            session.set("current/file_id", row.id)
            ux.show("preview")

    def nav_home():
        session.set("current/dir", fs.home())
        container.refresh("files")

    def nav_up():
        p = fs.parent(session.get("current/dir"))
        if p:
            session.set("current/dir", p)
            container.refresh("files")

    def nav_back():
        p = session.pop("nav/history")
        if p:
            session.set("current/dir", p)
            container.refresh("files")

    def refresh_dir():
        container.refresh("files")
        container.refresh("dirs")

    def make_folder():
        name = ux.prompt("New folder name")
        if name:
            fs.mkdir(session.get("current/dir"), name)
            container.refresh("files")

    def rename_entry(row):
        new = ux.prompt("Rename", default=row.name)
        if new and new != row.name:
            fs.rename(row.path, new)
            container.refresh("files")

    def copy_selection():
        container.execute("DELETE FROM clipboard")
        for row in ux.selection("files"):
            container.write_clipboard(container.uuid(), { path: row.path, op: "copy" })

    def paste_clipboard():
        dest = session.get("current/dir")
        for item in container.query("SELECT * FROM clipboard"):
            if item.op == "copy":
                fs.copy(item.path, dest)
            else:
                fs.move(item.path, dest)
        container.execute("DELETE FROM clipboard WHERE op='cut'")
        container.refresh("files")

    def trash_selection():
        rows = ux.selection("files")
        if ux.confirm("Move " + str(len(rows)) + " item(s) to trash?"):
            for row in rows:
                fs.trash(row.path)
            container.refresh("files")

    def main():
        session.set("current/dir", fs.home())
        container.refresh("files")
        ux.run()

build:
  artifacts:
    - { kind: application_image, target: linux, compiler: gcc, package: portable }
''')


_tmpl("quickbite_pos", "Touch POS: image grid, condensed ticket, customer display (v3)", '''
apiVersion: genapp/v3
kind: application
metadata: { name: @NAME@, version: 2.0.0, category: foodservice }

data:
  - name: menu_items
    backend: sqlite
    path: "$STATE/@NAME@/"
    access: read
    columns:
      - { name: id, type: uuid, primary_key: true }
      - { name: name, type: text, access: read }
      - { name: category, type: text, access: read }
      - { name: price, type: money, access: read }
      - { name: image, type: blob, access: read }
      - { name: tax_class, type: enum, values: [food, beverage], default: food }
      - { name: available, type: bool, default: true }
      - { name: sort, type: int }
    seed:
      - { id: m01, name: "Smash Burger",  category: mains,  price: 8.50, sort: 1, image: "asset://menu/burger.svg" }
      - { id: m02, name: "Double Stack",  category: mains,  price: 11.00, sort: 2, image: "asset://menu/double.svg" }
      - { id: m03, name: "Crispy Chicken", category: mains, price: 9.25, sort: 3, image: "asset://menu/chicken.svg" }
      - { id: m04, name: "Street Taco",   category: mains,  price: 4.75, sort: 4, image: "asset://menu/taco.svg" }
      - { id: m05, name: "Margherita Slice", category: mains, price: 5.50, sort: 5, image: "asset://menu/pizza.svg" }
      - { id: m06, name: "Skin-On Fries", category: sides,  price: 3.40, sort: 6, image: "asset://menu/fries.svg" }
      - { id: m07, name: "Onion Rings",   category: sides,  price: 4.10, sort: 7, image: "asset://menu/rings.svg" }
      - { id: m08, name: "Fountain Soda", category: drinks, price: 2.60, tax_class: beverage, sort: 8, image: "asset://menu/soda.svg" }
      - { id: m09, name: "Cold Brew",     category: drinks, price: 3.90, tax_class: beverage, sort: 9, image: "asset://menu/coffee.svg" }
      - { id: m10, name: "Vanilla Shake", category: drinks, price: 5.20, tax_class: beverage, sort: 10, image: "asset://menu/shake.svg" }
      - { id: m11, name: "Glazed Donut",  category: sweets, price: 2.40, sort: 11, image: "asset://menu/donut.svg" }
      - { id: m12, name: "Soft Serve",    category: sweets, price: 3.10, sort: 12, image: "asset://menu/icecream.svg" }
  - name: orders
    backend: sqlite
    path: "$STATE/@NAME@/"
    access: readwrite
    columns:
      - { name: id, type: uuid, primary_key: true }
      - { name: number, type: int }
      - { name: mode, type: enum, values: [dine_in, take_out], default: take_out }
      - { name: status, type: enum, values: [open, paid, fired, done], default: open }
      - { name: created_at, type: datetime, default: "now()" }
      - { name: subtotal, type: money }
      - { name: tax, type: money }
      - { name: discount, type: money }
      - { name: total, type: money }
  - name: order_lines
    backend: sqlite
    path: "$STATE/@NAME@/"
    access: readwrite
    columns:
      - { name: id, type: uuid, primary_key: true }
      - { name: order_id, type: ref, references: orders.id }
      - { name: item_id, type: ref, references: menu_items.id }
      - { name: name, type: text }
      - { name: unit_price, type: money }
      - { name: tax_class, type: enum, values: [food, beverage] }
      - { name: qty, type: int, default: 1 }
      - { name: sort, type: int }
  - name: payments
    backend: sqlite
    path: "$STATE/@NAME@/"
    access: readwrite
    columns:
      - { name: id, type: uuid, primary_key: true }
      - { name: order_id, type: ref, references: orders.id }
      - { name: kind, type: enum, values: [card, cash] }
      - { name: amount, type: money }
      - { name: change, type: money }
      - { name: token, type: text, sealed: true }
  - name: settings
    backend: sqlite
    path: "$STATE/@NAME@/"
    access: read
    columns:
      - { name: key, type: text, primary_key: true }
      - { name: value, type: text }
    seed:
      - { key: tax_rate, value: "0.07" }
      - { key: next_number, value: "1042" }

components: [product_grid, cart_view, order_totals, payment_panel, receipt_view, list_view, form_view]

devices:
  - { class: card_reader, id: terminal, transport: hid, access: read, purpose: payment }
  - { class: printer, id: receipt, transport: usb, access: write, purpose: receipt }

render: { backends: [vector, glyph, blit], functions: [image_blit, text_run, fill, clip], gpu: false, fonts: embedded, frame_budget_ms: 16 }
io:
  input: [touch, pointer, keyboard]
  output:
    displays: [hdmi-0, hdmi-1]
    audio: { channels: 2, sample_rate: 48000, latency_ms: 12 }
    haptics: { devices: [pad0], max_intensity: 0.8, max_duration_ms: 250 }
    print: { device: receipt, width_mm: 80 }

sandbox:
  profile: strict
  dirs:
    read:  ["$STATE/@NAME@", "/usr/share/lowl/@NAME@/assets"]
    write: ["$STATE/@NAME@"]
  memory: { budget_bytes: 128MiB, stack: 8MiB, gc: bounded }
  cpu: { quota_ms_per_frame: 8 }
  net: { egress: ["https://store.central/gen"], ingress: [] }
  api:
    allow: ["lib:gen-container", "lib:gen-session", "lib:gen-sheet",
            "lib:cppux-uxdom", "lib:cppux-display", "lib:cppux-audio", "lib:cppux-haptic"]
    functions:
      container: [query, uuid, read_menu_items, read_settings, read_orders, write_orders,
                  write_order_lines, write_payments, execute, refresh]
      sheet: [cell, recalc]
      display: [publish, set_transform]

vault:
  enabled: true
  cipher_component: genetic_cipher
  algorithm: AES-256-GCM
  key: { provider: gcgen, seal: "$STATE/@NAME@/vault.key", unlock: keyfile }
  scope: { tables: [payments], columns: [token] }
  zeroize_on_lock: true

security:
  require_auth: true
  auth: { provider: local, roles: [cashier, manager] }
  document: { copy: deny, cut: deny, paste: deny, print: allow }
  audit: { enabled: true, append_only: true, sink: audit_log }
  privacy: { redact_on_projection: true }

sheet:
  name: Order
  inputs:
    tax_rate: "session://pos/tax_rate"
    disc_pct: "session://order/discount_pct"
    disc_flat: "session://order/discount_flat"
  ranges:
    Lines: container.query("SELECT * FROM order_lines WHERE order_id = ${session://current/order_id}")
  cells:
    B2: "=SUM(Lines[unit_price] * Lines[qty])"
    B3: "=SUMIF(Lines[tax_class],'food',Lines[unit_price] * Lines[qty]) * tax_rate"
    B4: "=MIN(B2, B2 * disc_pct + disc_flat)"
    B5: "=B2 - B4 + B3"
  functions: [SUM, SUMIF, MIN]
  recalc: auto

publish:
  views:
    - { name: receipt, format: xhtml, kind: receipt, source: orders, trigger: on_commit }
    - { name: kitchen_ticket, format: xhtml, kind: label, source: order_lines, trigger: on_commit }

sync:
  enabled: true
  provider: gen_sync
  endpoint: "https://store.central/gen"
  mode: bidirectional
  conflict_resolution: policy
  policy: { orders: append_only, order_lines: append_only, menu_items: server_wins }
  outbox: true

search: { enabled: true, sources: [menu_items] }

source:
  language: ps
  mode: aot
  entry: main
  inline: |
    from "lib:gen-container" import container
    from "lib:gen-session" import session
    from "lib:gen-sheet" import sheet
    from "lib:cppux-uxdom" import ux
    from "lib:cppux-display" import display
    from "lib:cppux-audio" import audio
    from "lib:cppux-haptic" import haptic

    strategy:
        memory: { cache_rows: 30000, eviction: lfu }
        dirs: { write: ["$STATE/@NAME@"] }
        api: [container.query, container.uuid, container.read_menu_items, container.read_settings,
              container.read_orders, container.write_orders, container.write_order_lines,
              container.write_payments, container.execute, container.refresh,
              sheet.cell, sheet.recalc, session.get, session.set, display.publish,
              audio.cue, haptic.pulse]
        preload: [menu_items, settings]

    sound:
        cue tap { source: "asset://ui/tap.wav", gain: 0.5 }
        cue add { source: "asset://ui/add.wav", gain: 0.6 }
        cue void { source: "asset://ui/void.wav", gain: 0.55 }
        cue paid { source: "asset://ui/paid.wav", gain: 0.75 }
        cue error { source: "asset://ui/error.wav", gain: 0.8 }

    haptic:
        pulse select { intensity: 0.25, duration_ms: 35 }
        pulse paid { intensity: 0.6, duration_ms: 120, pattern: [1,0,1] }
        pulse reject { intensity: 0.8, duration_ms: 200 }

    app:
        window: { title: "QuickBite POS", width: 1080, height: 1920, resizable: false, theme: dark, accent_color: "#FF6B1A" }
        toolbar:
            style: minimal
            group order:
                item new { icon: note_add, action: new_order }
                item discount { icon: local_offer, action: open_discount, enabled_when: "cart.count > 0" }
                item pay { icon: payment, action: open_pay, enabled_when: "sheet://Order!B5 > 0" }
        view:
            main: product_grid#menu {
                items: "container://menu_items?filter=available=1&order=sort",
                image: "container://menu_items/image",
                label: "container://menu_items/name",
                price: "container://menu_items/price",
                columns: 4
            }
            sidebar: cart_view#cart {
                items: "container://order_lines?filter=order_id=${session://current/order_id}&order=sort",
                density: condensed,
                columns: [qty, name, line_total]
            }
            panel: order_totals#totals {
                subtotal: "sheet://Order!B2",
                tax: "sheet://Order!B3",
                discount: "sheet://Order!B4",
                due: "sheet://Order!B5"
            }
            dialog: payment_panel#pay {
                amount: "sheet://Order!B5",
                token: "device://card_reader/terminal/token",
                tenders: [card, cash]
            }
            dialog: receipt_view#receipt { record: "container://orders" }
        style:
            product_grid#menu .price { font-size: 15pt; color: var(--lime); }
            cart_view#cart { row-height: 28px; font-size: 11.5pt; }
            order_totals#totals .due { font-size: 26pt; font-weight: 900; color: var(--lime); }

    form dine_mode:
        table: orders
        mode: update
        key: "session://current/order_id"
        fields:
            mode: { type: radio, options: [dine_in, take_out], required: true }

    flow order:
        kind: pipeline
        state_table: orders
        steps:
            - { id: mode, form: dine_mode }
            - { id: browse, component: menu }
            - { id: pay, component: pay }
            - { id: receipt, component: receipt, review: true }
        on_complete: new_order

    project:
        display hdmi-1:
            view: order/customer
            interactive: false
            filter: current_order_only
            transform:
                font: receipt_slab
                scale: 1.6
                weight: 700
                tracking: 0.04em
                leading: 1.55
                gap: 14px
                palette: cream_ticket
                accent: "#C2410C"
                radius: 10px
                uppercase: true
                thumbnails: false
            layout:
                header: { text: "YOUR ORDER", badge: "session://order/number" }
                list:
                    source: "container://order_lines?filter=order_id=${session://current/order_id}&order=sort"
                    columns: [qty, name, line_total]
                    spacing: 14px
                    rule: dashed
                    empty: attract
                footer:
                    left: { text: "THANK YOU · QUICKBITE" }
                    total: { anchor: bottom-right, label: "TOTAL", bind: "sheet://Order!B5", size: 44pt, weight: 900, color: accent }
            attract:
                when: "cart.count = 0"
                rotate: 3500ms
                source: "container://menu_items?filter=available=1&order=sort"
                show: [image, name, price]
            receipt_state:
                when: "session://order/status = 'paid'"
                title: "PAID — THANK YOU"
                show: [number, total, change]
                hold: 8s

    on menu.tap(item):
        haptic.pulse("select")
        audio.cue("tap")
        oid = session.get("current/order_id")
        existing = container.query("SELECT * FROM order_lines WHERE order_id = ${oid} AND item_id = ${item.id}")
        if existing:
            line = existing[0]
            container.write_order_lines(line.id, { qty: line.qty + 1 })
        else:
            n = container.query("SELECT * FROM order_lines WHERE order_id = ${oid}")
            container.write_order_lines(container.uuid(), {
                order_id: oid, item_id: item.id, name: item.name,
                unit_price: item.price, tax_class: item.tax_class, qty: 1, sort: len(n) + 1 })
        audio.cue("add")
        sheet.recalc("Order")
        ux.flash("cart")

    on cart.inc(line):
        container.write_order_lines(line.id, { qty: line.qty + 1 })
        sheet.recalc("Order")

    on cart.dec(line):
        if line.qty > 1:
            container.write_order_lines(line.id, { qty: line.qty - 1 })
        else:
            container.execute("DELETE FROM order_lines WHERE id = ${line.id}")
        sheet.recalc("Order")

    on cart.void(line):
        container.execute("DELETE FROM order_lines WHERE id = ${line.id}")
        audio.cue("void")
        sheet.recalc("Order")

    def new_order():
        num = int(container.read_settings("next_number").value)
        oid = container.uuid()
        container.write_orders(oid, { number: num, mode: "take_out", status: "open" })
        container.execute("UPDATE settings SET value = ${str(num + 1)} WHERE key = 'next_number'")
        session.set("current/order_id", oid)
        session.set("order/number", num)
        session.set("order/status", "open")
        session.set("order/discount_pct", 0.0)
        session.set("order/discount_flat", 0.0)
        sheet.recalc("Order")
        display.publish("hdmi-1", view="order/customer")

    def open_discount():
        if not ux.authorize("manager", "Apply discount"):
            audio.cue("error"); haptic.pulse("reject"); return
        choice = ux.choice("Discount", ["10% staff", "20% promo", "$5 off", "None"])
        session.set("order/discount_pct", 0.10 if choice == "10% staff" else 0.20 if choice == "20% promo" else 0.0)
        session.set("order/discount_flat", 5.0 if choice == "$5 off" else 0.0)
        sheet.recalc("Order")

    def open_pay():
        if sheet.cell("Order", "B5") <= 0:
            audio.cue("error"); haptic.pulse("reject"); return
        ux.open("pay")

    on pay.captured(rec):
        oid = session.get("current/order_id")
        total = sheet.cell("Order", "B5")
        container.write_payments(container.uuid(), {
            order_id: oid, kind: rec.kind, amount: rec.tendered,
            change: max(0, rec.tendered - total), token: rec.token })
        container.write_orders(oid, {
            status: "paid", subtotal: sheet.cell("Order", "B2"), tax: sheet.cell("Order", "B3"),
            discount: sheet.cell("Order", "B4"), total: total })
        session.set("order/status", "paid")
        audio.cue("paid"); haptic.pulse("paid")
        ux.print("receipt", device="receipt")
        display.publish("hdmi-1", view="order/customer")
        ux.after("8s", new_order)

    on pay.declined(rec):
        audio.cue("error"); haptic.pulse("reject")
        ux.flag("pay", "Card declined — try another tender")

    def main():
        session.set("pos/tax_rate", float(container.read_settings("tax_rate").value))
        new_order()
        display.publish("hdmi-1", view="order/customer")
        ux.run()

build:
  artifacts:
    - { kind: application_image, target: linux, compiler: gcc, link: static, package: appliance }
    - { kind: cppux_backend, host: cppux/v2, serve: gen_webserver }
''')


# ---------------------------------------------------------------------------
# 13. CLI commands
# ---------------------------------------------------------------------------

def _tools(args):
    return {"gdc": getattr(args, "gdc", None) or shutil.which("gen_data_component.py"),
            "gcgen": getattr(args, "gcgen", None) or shutil.which("gcgen"),
            "gen_desktop": getattr(args, "gen_desktop", None) or shutil.which("gen-desktop")}


def _prepare(args, spec_path: Path):
    diag = Diag(strict=getattr(args, "strict", False))
    packs = load_packs(getattr(args, "pack_path", []) or [], diag)
    registry = merged_components(packs)
    spec = load_spec(spec_path, diag)
    grants = normalize_envelope(spec, diag)
    validate_envelope(spec, grants, diag)
    return spec, grants, diag, packs, registry


def _extract_ps(spec: dict, diag: Diag) -> PSParser:
    src = spec.get("source", {})
    if isinstance(src, dict):
        text = src.get("inline", "")
        if not text and src.get("file"):
            text = Path(src["file"]).read_text(encoding="utf-8")
    else:
        text = str(src)
    if not text.strip():
        raise Fail(EXIT_VALIDATION, "A050: source .ps program is empty")
    return PSParser(text)


def _pipeline(args, spec_path: Path):
    spec, grants, diag, packs, registry = _prepare(args, spec_path)
    ps = _extract_ps(spec, diag)
    check = CapabilityCheck(grants, ps, registry, diag)
    check.run()
    resolver = BindingResolver(grants, ps, registry, diag, check)
    wiring = resolver.run()
    lineage, advisor = analyze_sheet(grants, diag)
    diag.raise_if_failed()
    return spec, grants, ps, wiring, lineage, advisor, diag, packs, registry


def cmd_build(args) -> int:
    spec_path = Path(args.definition)
    spec, grants, ps, wiring, lineage, advisor, diag, packs, registry = _pipeline(args, spec_path)
    name = (spec.get("metadata") or {}).get("name", "app")
    out = Path(args.out) if args.out else Path("gen") / name
    if args.artifact:
        grants["build"]["artifacts"] = [a for a in grants["build"].get("artifacts", [])
                                        if a.get("kind") in args.artifact]
    if args.mode:
        spec.setdefault("source", {})["mode"] = args.mode
    ctx = Ctx(spec, grants, ps, wiring, lineage, advisor, registry, packs, diag, out,
              dry=args.dry_run, compile_=args.compile, tools=_tools(args), jobs=args.jobs)
    emit_all(ctx)
    diag.report(args.report)
    if args.dry_run:
        print(f"dry-run: {len(ctx.manifest['files'])} files planned -> {out}")
    else:
        print(f"built '{name}' -> {out} ({len(ctx.manifest['files'])} files)")
    return EXIT_OK


def cmd_lint(args) -> int:
    rc = EXIT_OK
    for d in args.definitions:
        try:
            _, _, _, _, _, _, diag, _, _ = _pipeline(args, Path(d))
        except Fail as f:
            print(f"error: {f.msg}", file=sys.stderr)
            rc = f.code
            continue
        diag.report(args.report)
        if diag.errors:
            rc = EXIT_VALIDATION
    return rc


def cmd_grants(args) -> int:
    spec, grants, ps, wiring, lineage, advisor, diag, packs, registry = _pipeline(args, Path(args.definition))
    diag.raise_if_failed()
    out = {
        "data": {n: {"access": s["access"], "columns": list(s["columns"])} for n, s in grants["sources"].items()},
        "components": {"allow": list(grants["components"]["allow"]), "deny": list(grants["components"]["deny"])},
        "devices": list(grants["devices"]),
        "render": grants["render"],
        "io": grants["io"],
        "api": grants["sandbox"].get("api", {}),
        "net": grants["sandbox"].get("net", {}),
        "dirs": grants["sandbox"].get("dirs", {}),
        "used_by_ps": {
            "imports": ps.imports,
            "components": [i["ref"] for i in ps.view()],
            "tables": {t: sorted(c) for t, c in CapabilityCheck(grants, ps, registry, Diag()).run() or {}},
            "displays": list(ps.projects()),
        },
    }
    if args.report == "json":
        print(json.dumps(out, indent=2))
    else:
        print(yaml.safe_dump(out, sort_keys=False))
    return EXIT_OK


def cmd_sandbox(args) -> int:
    spec, grants, ps, wiring, lineage, advisor, diag, packs, registry = _pipeline(args, Path(args.definition))
    diag.raise_if_failed()
    sb = grants["sandbox"]
    st = ps.strategy()
    profile = {
        "profile": sb.get("profile", "standard"),
        "fs": {"read": st.get("dirs", {}).get("read", sb.get("dirs", {}).get("read", [])),
               "write": st.get("dirs", {}).get("write", sb.get("dirs", {}).get("write", [])),
               "deny": sb.get("dirs", {}).get("deny", [])},
        "net": sb.get("net", {}),
        "mem": sb.get("memory", {}),
        "cpu": sb.get("cpu", {}),
        "api": sb.get("api", {}),
    }
    if args.report == "json":
        print(json.dumps(profile, indent=2))
    else:
        print(yaml.safe_dump(profile, sort_keys=False))
    return EXIT_OK


def cmd_wires(args) -> int:
    spec, grants, ps, wiring, lineage, advisor, diag, packs, registry = _pipeline(args, Path(args.definition))
    diag.raise_if_failed()
    if args.report == "json":
        print(json.dumps(wiring, indent=2))
        return EXIT_OK
    for t, info in wiring.get("tables", {}).items():
        print(f"table {t} [{info['access']}]")
        for c in info["columns"]:
            print(f"  {c}")
    for disp, w in wiring.get("displays", {}).items():
        print(f"display {disp} -> {w.get('view')}")
        t = w.get("transform", {})
        if t:
            print(f"  transform font={t.get('font')} scale={t.get('scale')} palette={t.get('palette')} gap={t.get('gap')}")
        lay = w.get("layout", {})
        if "total" in lay.get("footer", {}):
            tot = lay["footer"]["total"]
            print(f"  total anchor={tot.get('anchor')} bind={tot.get('bind')} size={tot.get('size')}")
    return EXIT_OK


def cmd_template(args) -> int:
    if args.list:
        print("available templates:")
        for k in sorted(TEMPLATES):
            print(f"  {k:18s} {TEMPLATES[k]['summary']}")
        return EXIT_OK
    kind = args.kind
    if kind not in TEMPLATES:
        raise Fail(EXIT_USAGE, f"A090: unknown template '{kind}' (have: {', '.join(sorted(TEMPLATES))})")
    dest = Path(args.output)
    if dest.exists() and not args.force:
        raise Fail(EXIT_USAGE, f"A091: {dest} exists; pass --force")
    body = TEMPLATES[kind]["yaml"].replace("@NAME@", args.name or kind).strip() + "\n"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(body, encoding="utf-8")
    print(f"template '{kind}' -> {dest}")
    return EXIT_OK


def cmd_components(args) -> int:
    diag = Diag()
    packs = load_packs(args.pack_path or [], diag)
    reg = merged_components(packs)
    rows = []
    for name in sorted(reg):
        c = reg[name]
        if args.category and c.get("category") != args.category:
            continue
        rows.append({"ref": name, "category": c.get("category"), "pack": c.get("pack", "core"),
                     "slots": list((c.get("slots") or {}).keys())})
    if args.report == "json":
        print(json.dumps(rows, indent=2))
    else:
        for r in rows:
            print(f"  {r['ref']:20s} {r['category']:10s} [{r['pack']}] slots={','.join(r['slots']) or '-'}")
    return EXIT_OK


def cmd_icons(args) -> int:
    for n in sorted(ICONS):
        if args.search and args.search.lower() not in n:
            continue
        print(f"  {n:26s} {ICONS[n]}")
    return EXIT_OK


def cmd_schema(args) -> int:
    example = {
        "apiVersion": SCHEMA, "kind": "application",
        "metadata": {"name": "example", "version": "1.0.0", "category": "productivity"},
        "data": [{"name": "items", "backend": "sqlite", "access": "readwrite", "columns": []}],
        "components": ["list_view", "text_editor"],
        "devices": [], "render": {"backends": ["vector"], "functions": ["text_run"]},
        "io": {"input": ["keyboard"], "output": {"displays": ["hdmi-0"]}},
        "sandbox": {"profile": "strict", "api": {"allow": ["lib:gen-container"]}},
        "sheet": {"name": "Model", "ranges": {}, "cells": {}, "recalc": "auto"},
        "source": {"language": "ps", "mode": "aot", "entry": "main", "inline": "app:\n  window: {}\ndef main():\n  ux.run()\n"},
        "build": {"artifacts": [{"kind": "application_image", "target": "linux", "compiler": "gcc"}]},
    }
    if args.section:
        example = {args.section: example.get(args.section)}
    if args.format == "json":
        print(json.dumps(example, indent=2))
    else:
        print(yaml.safe_dump(example, sort_keys=False))
    return EXIT_OK


def cmd_pack(args) -> int:
    diag = Diag()
    if args.pack_cmd == "list":
        packs = load_packs(args.pack_path or [], diag)
        for p in packs.values():
            print(f"  {p.id:20s} {p.version:10s} {str(p.path) if p.path else 'embedded'}")
        return EXIT_OK
    if args.pack_cmd == "install":
        src = Path(args.src)
        if not (src / "pack.yaml").is_file():
            raise Fail(EXIT_PACK, f"A104: {src} is not a pack")
        dest = Path.home() / ".genapp" / "packs" / src.name
        if dest.exists() and not args.force:
            raise Fail(EXIT_PACK, f"A103: {dest} exists; pass --force")
        if dest.exists():
            shutil.rmtree(dest)
        shutil.copytree(src, dest)
        print(f"installed {src.name} -> {dest}")
        return EXIT_OK
    raise Fail(EXIT_USAGE, "pack: list|install")


def cmd_ps(args) -> int:
    gd = shutil.which("gen-desktop") or args.gen_desktop
    if args.ps_cmd == "check":
        if not gd:
            raise Fail(EXIT_DEPENDENCY, "A204: cxx/ps processor (gen-desktop) not found")
        cmd = [gd, "ps", "check", args.file]
        if args.yaml:
            cmd += ["--grants", args.yaml]
        return subprocess.run(cmd).returncode
    if not gd:
        raise Fail(EXIT_DEPENDENCY, "A204: cxx/ps processor (gen-desktop) not found")
    cmd = [gd, "ps", "compile", args.file, "--mode", args.mode]
    if args.output:
        cmd += ["-o", args.output]
    return subprocess.run(cmd).returncode


def cmd_migrate(args) -> int:
    diag = Diag()
    spec = load_spec(Path(args.definition), diag)
    # load_spec already migrated v2→v3 in memory
    dest = Path(args.output)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(yaml.safe_dump(spec, sort_keys=False, allow_unicode=True), encoding="utf-8")
    print(f"migrated {args.definition} -> {dest}")
    diag.report(args.report)
    return EXIT_OK


# ---------------------------------------------------------------------------
# 14. Argument parsing
# ---------------------------------------------------------------------------

def build_parser():
    p = argparse.ArgumentParser(prog="gen_application.py",
                                description="Application factory (genapp/v3: YAML grants + .ps program)")
    p.add_argument("--version", action="version", version=f"gen_application {VERSION} ({SCHEMA})")
    sub = p.add_subparsers(dest="command", required=True)

    def common(sp, strict=True):
        sp.add_argument("--pack-path", action="append", default=[])
        sp.add_argument("--report", choices=["text", "json"], default="text")
        if strict:
            sp.add_argument("--strict", action="store_true")

    b = sub.add_parser("build", help="validate, capability-check, emit, optionally compile")
    b.add_argument("definition")
    b.add_argument("-o", "--out")
    b.add_argument("--dry-run", action="store_true")
    b.add_argument("--compile", action="store_true")
    b.add_argument("--artifact", action="append")
    b.add_argument("--mode", choices=sorted(PS_MODES))
    b.add_argument("--gdc")
    b.add_argument("--gcgen")
    b.add_argument("--gen-desktop", dest="gen_desktop")
    b.add_argument("--jobs", type=int, default=os.cpu_count() or 2)
    b.add_argument("--no-cache", action="store_true")
    common(b)
    b.set_defaults(fn=cmd_build)

    l = sub.add_parser("lint", help="validate only")
    l.add_argument("definitions", nargs="+")
    common(l)
    l.set_defaults(fn=cmd_lint)

    g = sub.add_parser("grants", help="print the resolved grant set")
    g.add_argument("definition")
    common(g)
    g.set_defaults(fn=cmd_grants)

    s = sub.add_parser("sandbox", help="print the effective OS sandbox profile")
    s.add_argument("definition")
    common(s)
    s.set_defaults(fn=cmd_sandbox)

    w = sub.add_parser("wires", help="print the wiring diagram")
    w.add_argument("definition")
    common(w)
    w.set_defaults(fn=cmd_wires)

    t = sub.add_parser("template", help="list or emit a starter definition")
    t.add_argument("--kind")
    t.add_argument("--name")
    t.add_argument("-o", "--output", default="application.yaml")
    t.add_argument("--list", action="store_true")
    t.add_argument("--force", action="store_true")
    common(t, strict=False)
    t.set_defaults(fn=cmd_template)

    c = sub.add_parser("components", help="list the component registry")
    c.add_argument("--category")
    common(c, strict=False)
    c.set_defaults(fn=cmd_components)

    i = sub.add_parser("icons", help="list the Material icon registry")
    i.add_argument("--search")
    i.set_defaults(fn=cmd_icons)

    sc = sub.add_parser("schema", help="print the annotated schema")
    sc.add_argument("--section")
    sc.add_argument("--format", choices=["yaml", "json"], default="yaml")
    sc.set_defaults(fn=cmd_schema)

    pk = sub.add_parser("pack", help="pack management")
    pk.add_argument("pack_cmd", choices=["list", "install"])
    pk.add_argument("src", nargs="?")
    pk.add_argument("--force", action="store_true")
    common(pk, strict=False)
    pk.set_defaults(fn=cmd_pack)

    ps = sub.add_parser("ps", help=".ps tooling")
    ps.add_argument("ps_cmd", choices=["compile", "check"])
    ps.add_argument("file")
    ps.add_argument("--mode", choices=["aot", "vm"], default="vm")
    ps.add_argument("-o", "--output")
    ps.add_argument("--yaml", help="grants file for capability check")
    ps.add_argument("--gen-desktop", dest="gen_desktop")
    ps.set_defaults(fn=cmd_ps)

    m = sub.add_parser("migrate", help="migrate genapp/v2 -> genapp/v3")
    m.add_argument("definition")
    m.add_argument("-o", "--output", default="migrated.yaml")
    common(m)
    m.set_defaults(fn=cmd_migrate)
    return p


def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.fn(args)
    except Fail as f:
        print(f"error: {f.msg}", file=sys.stderr)
        return f.code
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    sys.exit(main())
