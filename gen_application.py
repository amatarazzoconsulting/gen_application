#!/usr/bin/env python3
# =============================================================================
# gen_application.py — application factory for connected desktop applications
# Schema: genapp/v2 · Packs: genpack/v1 · Scripting: cxx (CXScript, ABI 2)
#
# One YAML definition -> data layer, plugins, UXDOM + stylesheets, cxx scripts,
# forms, flows, devices, verify channels, display projections, a sheet-directed
# data engine, publishing, search/AI, sync, streaming, and build artifacts
# (application_image | cppux_backend | cppux_plugin | glob_component |
#  binary_stream | web_component).
#
# Binding rule: SOURCES NAME THEIR CONSUMERS. Container wiring lives in the
# data section (control/controls, current/set_by); sheet cells/ranges, devices,
# and verify rules declare their consumers at their own site. Components
# declare behavior only; packs declare typed slot contracts once.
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
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

try:
    import yaml
except ImportError:  # pragma: no cover
    print("gen_application: PyYAML is required (pip install pyyaml)", file=sys.stderr)
    sys.exit(10)

VERSION = "2.0.0"
SCHEMA = "genapp/v2"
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

    def _add(self, level: str, code: str, msg: str, path: str = ""):
        self.items.append({"level": level, "code": code, "message": msg, "path": path})

    def error(self, code: str, msg: str, path: str = ""):
        self._add("error", code, msg, path)

    def warn(self, code: str, msg: str, path: str = ""):
        if self.strict:
            self._add("error", code, msg, path)
        else:
            self._add("warning", code, msg, path)

    def info(self, code: str, msg: str, path: str = ""):
        self._add("info", code, msg, path)

    @property
    def errors(self):
        return [i for i in self.items if i["level"] == "error"]

    @property
    def warnings(self):
        return [i for i in self.items if i["level"] == "warning"]

    def report(self, fmt: str = "text"):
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
# 2. Material icon registry (curated, validated)
# ---------------------------------------------------------------------------

ICONS: Dict[str, str] = {n: c for c, names in {
    "file": "note_add folder_open save download upload print content_copy content_paste "
            "undo redo delete edit edit_note attach_file file_copy snippet_folder",
    "nav": "search menu close arrow_back arrow_forward arrow_drop_down home settings "
           "filter_list sort refresh sync open_in_new expand_more expand_less",
    "editor": "spellcheck format_bold format_italic format_underlined format_list_bulleted "
              "format_list_numbered title functions calculate summarize",
    "chart": "bar_chart show_chart pie_chart timeline scatter_plot area_chart",
    "commerce": "point_of_sale shopping_cart payment receipt credit_card qr_code_scanner "
                "inventory local_offer store storefront",
    "media": "photo_camera camera_alt mic videocam image picture_as_pdf menu_book "
             "collections bookmark",
    "ai": "smart_toy psychology auto_awesome summarize edit_note rate_review",
    "misc": "tv display_settings monitor visibility visibility_off lock lock_open "
            "verified gavel add_home restaurant calendar_month event schedule person "
            "people group badge assignment checklist task_alt warning error info "
            "check_circle help notifications account_balance wallet savings",
}.items() for n in names.split()}


def valid_icon(name: str) -> bool:
    return name in ICONS


# ---------------------------------------------------------------------------
# 3. Core component registry (embedded bootstrap pack)
#    Slots are the pack-level contract; apps never redeclare them.
# ---------------------------------------------------------------------------

def _slot(dir_: str, type_: str, default: bool = False, required: bool = False):
    return {"dir": dir_, "type": type_, "default": default, "required": required}


def _comp(category: str, kind: str, slots: Dict[str, dict], methods: List[str],
          events: Optional[Dict[str, list]] = None, pack: str = "core"):
    return {"category": category, "kind": kind, "slots": slots, "methods": methods,
            "events": events or {}, "pack": pack}


CORE_COMPONENTS: Dict[str, dict] = {
    # layout / chrome
    "toolbar": _comp("layout", "shell", {}, []),
    "sidebar": _comp("layout", "shell", {}, []),
    "statusbar": _comp("layout", "shell", {}, []),
    "tab_bar": _comp("layout", "shell", {}, []),
    "split_view": _comp("layout", "shell", {}, []),
    "panel": _comp("layout", "shell", {}, []),
    "dialog": _comp("layout", "shell", {}, []),
    # editors
    "text_editor": _comp("editor", "shell",
        {"content": _slot("inout", "blob", True, True), "title": _slot("inout", "text"),
         "dirty": _slot("out", "bool"), "word_count": _slot("out", "int")},
        ["new", "open", "save"], {"change": ["field", "value"], "commit": ["rec"]}),
    "code_editor": _comp("editor", "shell",
        {"content": _slot("inout", "blob", True, True), "dirty": _slot("out", "bool")},
        ["new", "open", "save"], {"change": ["field", "value"], "commit": ["rec"]}),
    "spreadsheet_editor": _comp("editor", "shell",
        {"model": _slot("in", "sheet")}, ["recalc"], {"change": ["cell"]}),
    "markdown_editor": _comp("editor", "shell",
        {"content": _slot("inout", "blob", True, True)}, ["save"], {"commit": ["rec"]}),
    "form_editor": _comp("editor", "shell", {}, ["design"], {}),
    "form_view": _comp("editor", "shell", {}, ["open", "submit", "reset"],
                       {"commit": ["rec"]}),
    # views
    "list_view": _comp("view", "shell",
        {"items": _slot("in", "recordset", True), "label": _slot("in", "text"),
         "selected": _slot("out", "uuid")}, ["open"], {"select": ["row"]}),
    "grid_view": _comp("view", "shell",
        {"items": _slot("in", "recordset", True)}, ["open"], {"select": ["row"]}),
    "table_view": _comp("view", "shell",
        {"items": _slot("in", "recordset", True)}, ["open"], {"select": ["row"]}),
    "tree_view": _comp("view", "shell",
        {"items": _slot("in", "recordset", True)}, [], {"select": ["row"]}),
    "calendar_view": _comp("view", "shell",
        {"items": _slot("in", "recordset", True)}, [], {"select": ["row"]}),
    "timeline_view": _comp("view", "shell",
        {"items": _slot("in", "recordset", True)}, [], {"select": ["row"]}),
    "kanban_view": _comp("view", "shell",
        {"items": _slot("in", "recordset", True)}, [], {"select": ["row"]}),
    # charts
    "chart_view": _comp("chart", "plugin",
        {"series": _slot("in", "recordset", True)}, ["render"], {}),
    "graph_renderer": _comp("chart", "plugin",
        {"series": _slot("in", "recordset", True)}, ["render"], {}),
    "presentation_view": _comp("chart", "shell",
        {"items": _slot("in", "recordset", True)}, [], {}),
    "map_view": _comp("chart", "shell",
        {"items": _slot("in", "recordset", True)}, [], {"select": ["row"]}),
    "diagram_view": _comp("chart", "shell",
        {"items": _slot("in", "recordset", True)}, ["render"], {}),
    # ai
    "ai_assistant": _comp("ai", "shell", {}, ["summarize", "rewrite"], {}),
    "ai_suggestion_bar": _comp("ai", "shell", {}, [], {}),
    "ai_review_panel": _comp("ai", "shell", {}, [], {}),
    # nav
    "file_explorer": _comp("nav", "shell",
        {"items": _slot("in", "recordset", True)}, [], {"select": ["row"]}),
    "search_panel": _comp("nav", "shell",
        {"results": _slot("in", "recordset", True)}, ["open"], {"select": ["row"]}),
    "version_history": _comp("nav", "shell",
        {"items": _slot("in", "recordset", True)}, [], {"select": ["row"]}),
    # pos
    "pos_terminal": _comp("pos", "plugin", {}, ["open_sale", "take_payment"], {}),
    "product_grid": _comp("pos", "shell",
        {"items": _slot("in", "recordset", True), "label": _slot("in", "text")},
        [], {"select": ["row"]}),
    "cart_view": _comp("pos", "shell",
        {"items": _slot("in", "recordset", True)}, [], {"select": ["row"], "remove": ["row"]}),
    "payment_panel": _comp("pos", "shell",
        {"amount": _slot("in", "money"), "token": _slot("inout", "text", False, True)},
        ["capture"], {"captured": ["rec"]}),
    "receipt_view": _comp("pos", "shell",
        {"record": _slot("in", "record", True)}, ["show", "print"], {}),
    "inventory_view": _comp("pos", "shell",
        {"items": _slot("in", "recordset", True)}, [], {"select": ["row"]}),
    # reading / community
    "book_reader": _comp("reading", "shell",
        {"record": _slot("in", "record", True)}, ["open"], {}),
    "library_view": _comp("reading", "shell",
        {"items": _slot("in", "recordset", True)}, [], {"select": ["row"]}),
    "annotation_panel": _comp("reading", "shell",
        {"items": _slot("in", "recordset", True)}, [], {}),
    "feed_view": _comp("community", "shell",
        {"items": _slot("in", "recordset", True)}, [], {}),
    "chat_panel": _comp("community", "shell",
        {"items": _slot("in", "recordset", True)}, [], {}),
    "event_calendar": _comp("community", "shell",
        {"items": _slot("in", "recordset", True)}, [], {"select": ["row"]}),
    # forms / flows / devices / verify
    "flow_wizard": _comp("flow", "shell", {}, ["open", "next", "back"], {}),
    "sheet_grid": _comp("sheet", "shell",
        {"model": _slot("in", "sheet", True)}, ["recalc"], {}),
    "device_panel": _comp("device", "shell",
        {"readings": _slot("in", "stream", True)}, [], {}),
    "verify_panel": _comp("verify", "shell",
        {"flags": _slot("in", "recordset", True)}, [], {}),
    "signature_pad": _comp("device", "shell",
        {"signature": _slot("inout", "blob", True, True)}, ["clear"], {"signed": ["rec"]}),
    "camera_capture": _comp("device", "shell",
        {"input": _slot("in", "stream"), "photos": _slot("out", "blobset")},
        ["capture"], {"captured": ["rec"]}),
    "doc_scanner": _comp("device", "shell",
        {"input": _slot("in", "stream")}, ["scan"], {"captured": ["rec"]}),
    "projection_view": _comp("display", "shell",
        {"items": _slot("in", "recordset", True)}, [], {}),
    # solution panels (embedded bootstrap; real packs override)
    "quote_panel": _comp("finance", "shell",
        {"premium": _slot("in", "money", True), "risk": _slot("in", "real")},
        [], {}, pack="solutions/insurance"),
    "underwriting_panel": _comp("finance", "shell",
        {"payment": _slot("in", "money"), "dti": _slot("in", "real", True),
         "ltv": _slot("in", "real"), "verdict": _slot("in", "text")},
        [], {}, pack="solutions/lending"),
    "cma_panel": _comp("realestate", "shell",
        {"suggested": _slot("in", "money", True), "compcount": _slot("in", "int"),
         "comps": _slot("in", "recordset")}, [], {}, pack="solutions/realty"),
    "order_totals": _comp("foodservice", "shell",
        {"due": _slot("in", "money", True), "subtotal": _slot("in", "money"),
         "tax": _slot("in", "money"), "discount": _slot("in", "money")},
        [], {}, pack="solutions/kiosk"),
}

SLOTS_ENUM = {"main", "panel", "sidebar", "dialog", "embedded", "toolbar", "statusbar"}
BACKENDS = {"mapdb", "sqlite", "postgresql", "mysql", "memory", "csv", "json", "xml", "yaml", "ini"}
COLUMN_TYPES = {"uuid", "text", "memo", "blob", "int", "bigint", "decimal", "real", "money",
                "bool", "date", "time", "datetime", "json", "measure", "enum", "ref"}
FIELD_TYPES = {"text", "memo", "int", "decimal", "money", "measure", "date", "time",
               "datetime", "bool", "radio", "combo", "check_group", "slider", "signature",
               "photo", "file", "blob", "barcode", "computed", "ref"}
PLUGIN_KINDS = {"data_entry", "calculation", "graph", "reporting", "pos", "data_set", "sync", "generic"}
PLUGIN_ABI = {"data_entry": ["validate", "submit"], "calculation": ["evaluate", "evaluate_set"],
              "graph": ["render"], "reporting": ["run_report", "export"],
              "pos": ["open_sale", "add_item", "take_payment"], "data_set": ["load", "filter"],
              "sync": ["push", "pull", "resolve_conflict"], "generic": ["run"]}
SCRIPT_EXTS = {".cx", ".ps", ".py", ".lowl"}
SCRIPT_MODES = {"aot", "vm", "hybrid"}
ARTIFACT_KINDS = {"application_image", "cppux_backend", "cppux_plugin", "glob_component",
                  "binary_stream", "web_component"}
TARGETS = {"linux", "windows", "macos"}
COMPILERS = {"gcc", "clang", "msvc"}
BUILTINS = {"new", "open", "save", "export", "undo", "redo", "copy", "paste", "print",
            "scan", "import", "open_library"}
DEVICE_CLASSES = {"scale", "bp", "lidar", "laser_measure", "camera", "mic", "barcode_scanner",
                  "card_reader", "scanner", "signature", "caliper", "gps", "printer"}
URI_SCHEMES = ("container", "sheet", "form", "component", "device", "ai", "flow", "session", "spec")

NUMERIC = {"int", "bigint", "decimal", "real", "money"}
TEXTUAL = {"text", "memo", "uuid", "enum", "ref"}


def type_compatible(col_type: str, slot_type: str) -> bool:
    if slot_type in ("recordset", "record", "stream", "blobset", "sheet"):
        return True  # structural slots checked by source kind, not column type
    if slot_type == "text":
        return col_type in TEXTUAL | {"json", "date", "time", "datetime"}
    if slot_type == "blob":
        return col_type in ("blob", "memo", "text", "json")
    if slot_type in NUMERIC:
        return col_type in NUMERIC
    if slot_type == "bool":
        return col_type == "bool"
    if slot_type == "uuid":
        return col_type in ("uuid", "text", "ref")
    if slot_type == "measure":
        return col_type == "measure"
    return col_type == slot_type


# ---------------------------------------------------------------------------
# 4. Pack discovery and loading (genpack/v1)
# ---------------------------------------------------------------------------

class Pack:
    def __init__(self, pid: str, version: str, path: Optional[Path], manifest: dict,
                 embedded: bool = False):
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


def pack_search_paths(extra: List[str]) -> List[Path]:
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


def load_packs(extra: List[str], diag: Diag) -> Dict[str, Pack]:
    packs: Dict[str, Pack] = {}
    core = Pack("core", VERSION, None,
                {"id": "core", "version": VERSION, "abi": PACK_SCHEMA, "provides": ["core"]},
                embedded=True)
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
                        try:
                            c = yaml.safe_load(cy.read_text(encoding="utf-8")) or {}
                            c["pack"] = pid
                            c["cxx"] = str(cd / "component.cxx") if (cd / "component.cxx").is_file() else None
                            c["style"] = str(cd / "default.cxs") if (cd / "default.cxs").is_file() else None
                            p.components[cd.name] = c
                        except Exception as e:
                            diag.error("A104", f"component '{cd.name}' unreadable: {e}", str(cy))
            fdir = child / "features"
            if fdir.is_dir():
                for fd in sorted(fdir.iterdir()):
                    fy = fd / "feature.yaml"
                    if fy.is_file():
                        f = yaml.safe_load(fy.read_text(encoding="utf-8")) or {}
                        f["pack"] = pid
                        f["cxx"] = str(fd / "feature.cxx") if (fd / "feature.cxx").is_file() else None
                        p.features[fd.name] = f
            adir = child / "apps"
            if adir.is_dir():
                for ad in sorted(adir.iterdir()):
                    ty = ad / "template.yaml"
                    tc = ad / "template.cxx"
                    if ty.is_file() or tc.is_file():
                        p.apps[ad.name] = {"pack": pid,
                                           "yaml": str(ty) if ty.is_file() else None,
                                           "cxx": str(tc) if tc.is_file() else None,
                                           "summary": (yaml.safe_load(ty.read_text()) or {}).get("summary", "")
                                           if ty.is_file() else ""}
            if pid in packs and not packs[pid].embedded:
                diag.warn("A103", f"pack '{pid}' shadowed by {child}")
            packs[pid] = p
    return packs


def merged_components(packs: Dict[str, Pack]) -> Dict[str, dict]:
    out: Dict[str, dict] = {}
    for p in packs.values():
        for name, c in p.components.items():
            out[name] = c
    return out


def merged_apps(packs: Dict[str, Pack]) -> Dict[str, dict]:
    out: Dict[str, dict] = {}
    for kind, t in TEMPLATES.items():
        out[kind] = {"pack": "core", "yaml": None, "cxx": None, "embedded": t,
                     "summary": t["summary"]}
    for p in packs.values():
        for name, a in p.apps.items():
            out[name] = a
    return out


# ---------------------------------------------------------------------------
# 5. Spec loading and v1 migration
# ---------------------------------------------------------------------------

def load_spec(path: Path, diag: Diag) -> dict:
    try:
        spec = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except Exception as e:
        raise Fail(EXIT_VALIDATION, f"A001: cannot parse {path}: {e}")
    if not isinstance(spec, dict):
        raise Fail(EXIT_VALIDATION, "A001: definition must be a mapping")
    av = spec.get("apiVersion")
    if av == "genapp/v1":
        spec = migrate_v1(spec, diag)
    elif av != SCHEMA:
        diag.error("A002", f"apiVersion must be {SCHEMA} (or genapp/v1)", "apiVersion")
    if spec.get("kind") != "application":
        diag.error("A003", "kind must be 'application'", "kind")
    return spec


def migrate_v1(spec: dict, diag: Diag) -> dict:
    diag.warn("A010", "genapp/v1 migrated to genapp/v2")
    spec["apiVersion"] = SCHEMA
    if "formulas" in spec and "sheet" not in spec:
        f = spec.pop("formulas")
        spec["sheet"] = {"name": "Model", "engine": f.get("engine", "calc"),
                         "functions": f.get("functions", []), "sets": f.get("sets", []),
                         "recalc": f.get("recalc", "auto"), "ranges": {}, "cells": {}}
    b = spec.get("build") or {}
    if "artifacts" not in b:
        arts = []
        for o in b.get("output", ["cppux_plugin"]):
            if o == "cppux_plugin":
                arts.append({"kind": "application_image", "target": b.get("target", "linux"),
                             "compiler": b.get("compiler", "gcc"),
                             "configuration": b.get("configuration", "Release")})
            elif o in ARTIFACT_KINDS:
                arts.append({"kind": o})
        b["artifacts"] = arts or [{"kind": "application_image"}]
        b.pop("output", None)
        spec["build"] = b
    return spec


# ---------------------------------------------------------------------------
# 6. Validation (A0xx)
# ---------------------------------------------------------------------------

def _req_map(spec, key, diag, path=""):
    v = spec.get(key)
    if v is not None and not isinstance(v, dict):
        diag.error("A020", f"'{key}' must be a mapping", path or key)
        return {}
    return v or {}


def _req_list(spec, key, diag, path=""):
    v = spec.get(key)
    if v is not None and not isinstance(v, list):
        diag.error("A021", f"'{key}' must be a list", path or key)
        return []
    return v or []


def validate_app(spec: dict, diag: Diag, registry: Dict[str, dict]):
    meta = _req_map(spec, "metadata", diag)
    name = meta.get("name", "")
    if not NAME_RE.match(str(name)):
        diag.error("A030", "metadata.name required, [a-z][a-z0-9_]{0,63}", "metadata.name")
    win = _req_map(spec, "window", diag)
    if win.get("theme") and win["theme"] not in {"modern", "classic", "minimal", "dark"}:
        diag.error("A031", "window.theme invalid", "window.theme")
    if win.get("icon") and not valid_icon(win["icon"]):
        diag.error("A032", f"unknown icon '{win['icon']}'", "window.icon")

    layout = _req_map(spec, "layout", diag)
    tb = _req_map(layout, "toolbar", diag, "layout.toolbar")
    if tb.get("style") and tb["style"] not in {"ribbon", "classic", "minimal", "adaptive"}:
        diag.error("A033", "toolbar.style invalid", "layout.toolbar.style")
    ids = set()
    for g in tb.get("groups", []) or []:
        for it in g.get("items", []) or []:
            iid = it.get("id")
            if not iid or iid in ids:
                diag.error("A034", "toolbar item id missing/duplicate", "layout.toolbar")
            ids.add(iid)
            if not valid_icon(str(it.get("icon", ""))):
                diag.error("A035", f"unknown icon '{it.get('icon')}'", f"toolbar.{iid}")
            if not it.get("action"):
                diag.error("A036", "toolbar item action required", f"toolbar.{iid}")

    for c in _req_list(spec, "components", diag):
        ref = c.get("ref")
        if ref not in registry:
            diag.error("A040", f"unknown component ref '{ref}'", "components")
        if c.get("slot", "main") not in SLOTS_ENUM:
            diag.error("A041", f"invalid slot '{c.get('slot')}'", f"components.{ref}")

    data = _req_map(spec, "data", diag)
    if data.get("backend") and data["backend"] not in BACKENDS:
        diag.error("A042", f"unknown backend '{data['backend']}'", "data.backend")
    for tname, t in (_req_map(data, "schema", diag).get("tables", {}) or {}).items():
        for col in t.get("columns", []) or []:
            if col.get("type") not in COLUMN_TYPES:
                diag.error("A043", f"column '{col.get('name')}' invalid type", f"data.{tname}")
            if col.get("type") == "measure" and not col.get("unit"):
                diag.warn("A044", f"measure column '{col.get('name')}' has no unit", f"data.{tname}")

    for p in _req_list(spec, "plugins", diag):
        if p.get("kind") not in PLUGIN_KINDS:
            diag.error("A045", f"plugin '{p.get('name')}' invalid kind", "plugins")

    for s in _req_list(spec, "scripts", diag):
        if s.get("ext", ".cx") not in SCRIPT_EXTS:
            diag.error("A046", f"script '{s.get('name')}' invalid ext", "scripts")
        if s.get("mode", "vm") not in SCRIPT_MODES:
            diag.error("A047", f"script '{s.get('name')}' invalid mode", "scripts")
        if s.get("inline") is None and not s.get("source"):
            diag.warn("A048", f"script '{s.get('name')}' has no body", "scripts")

    for f in _req_list(spec, "forms", diag):
        if not f.get("name") or not f.get("table"):
            diag.error("A050", "form requires name and table", "forms")
        for fname, fd in (f.get("fields", {}) or {}).items():
            if fd.get("type") not in FIELD_TYPES:
                diag.error("A051", f"field '{fname}' invalid type", f"forms.{f.get('name')}")
            if fd.get("type") == "computed" and not fd.get("expr"):
                diag.error("A052", f"computed field '{fname}' needs expr", f"forms.{f.get('name')}")
            if fd.get("type") == "measure" and not fd.get("unit"):
                diag.warn("A053", f"measure field '{fname}' has no unit", f"forms.{f.get('name')}")

    for fl in _req_list(spec, "flows", diag):
        if fl.get("kind") not in {"wizard", "checklist", "pipeline"}:
            diag.error("A054", f"flow '{fl.get('name')}' invalid kind", "flows")
        if not fl.get("steps"):
            diag.error("A055", f"flow '{fl.get('name')}' has no steps", "flows")

    for d in _req_list(spec, "devices", diag):
        if d.get("class") not in DEVICE_CLASSES:
            diag.warn("A403", f"device class '{d.get('class')}' not in embedded registry (pack-provided?)", "devices")

    for v in _req_list(spec, "verify", diag):
        if v.get("comparator") not in {"exact", "fuzzy", "regex", "range", "sheet"}:
            diag.error("A056", f"verify '{v.get('name')}' invalid comparator", "verify")
        if v.get("policy") not in {"flag", "confirm", "block"}:
            diag.error("A057", f"verify '{v.get('name')}' invalid policy", "verify")
        if v.get("auto_write", False):
            diag.warn("A058", f"verify '{v.get('name')}' auto_write=true (discouraged)", "verify")

    sh = _req_map(spec, "sheet", diag)
    if sh.get("recalc") and sh["recalc"] not in {"auto", "on_commit", "batch", "manual"}:
        diag.error("A059", "sheet.recalc invalid", "sheet.recalc")

    for a in _req_list(_req_map(spec, "build", diag), "artifacts", diag, "build.artifacts"):
        if a.get("kind") not in ARTIFACT_KINDS:
            diag.error("A601", f"unknown artifact kind '{a.get('kind')}'", "build.artifacts")
        if a.get("target") and a["target"] not in TARGETS:
            diag.error("A602", f"invalid target '{a['target']}'", "build.artifacts")
        if a.get("compiler") and a["compiler"] not in COMPILERS:
            diag.error("A603", f"invalid compiler '{a['compiler']}'", "build.artifacts")


# ---------------------------------------------------------------------------
# 7. Binding resolution (A3xx) — the data-anchored model
# ---------------------------------------------------------------------------

def parse_control(ref: str, registry_entry: dict) -> Tuple[str, Optional[str]]:
    if "." in ref:
        cid, slot = ref.split(".", 1)
        return cid, slot
    return ref, None


def default_slot(entry: dict) -> Optional[str]:
    for name, s in (entry.get("slots", {}) or {}).items():
        if s.get("default"):
            return name
    return None


class Resolver:
    def __init__(self, spec: dict, registry: Dict[str, dict], diag: Diag):
        self.spec = spec
        self.registry = registry
        self.diag = diag
        self.instances: Dict[str, dict] = {}
        self.tables: Dict[str, dict] = {}
        self.forms: Dict[str, dict] = {}
        self.flows: Dict[str, dict] = {}
        self.plugins: Dict[str, dict] = {}
        self.scripts: Dict[str, dict] = {}
        self.sheet = spec.get("sheet") or {}
        self.wiring: Dict[str, Any] = {"tables": {}, "sheet": {}, "devices": [], "verify": []}
        self.slot_source: Dict[Tuple[str, str], str] = {}
        self.capabilities: Dict[str, dict] = {}

    def index(self):
        for c in self.spec.get("components", []) or []:
            cid = c.get("id") or c.get("ref")
            if cid in self.instances:
                self.diag.error("A041", f"duplicate component id '{cid}'", "components")
            entry = self.registry.get(c.get("ref"), {})
            self.instances[cid] = {"spec": c, "entry": entry}
        data = self.spec.get("data") or {}
        self.tables = ((data.get("schema") or {}).get("tables", {}) or {})
        self.forms = {f["name"]: f for f in self.spec.get("forms", []) or [] if f.get("name")}
        self.flows = {f["name"]: f for f in self.spec.get("flows", []) or [] if f.get("name")}
        self.plugins = {p["name"]: p for p in self.spec.get("plugins", []) or [] if p.get("name")}
        self.scripts = {s["name"]: s for s in self.spec.get("scripts", []) or [] if s.get("name")}

    def _slot(self, cid: str, slot: Optional[str], path: str) -> Optional[Tuple[str, dict]]:
        inst = self.instances.get(cid)
        if not inst:
            self.diag.error("A312", f"control '{cid}' is not composed", path)
            return None
        slots = inst["entry"].get("slots", {}) or {}
        sname = slot or default_slot(inst["entry"])
        if not sname:
            self.diag.error("A321", f"control '{cid}' has no default slot", path)
            return None
        if sname not in slots:
            self.diag.error("A321", f"slot '{sname}' not in contract of '{cid}'", path)
            return None
        return sname, slots[sname]

    def _bind_slot(self, cid: str, sname: str, sdef: dict, source: str, access: str, path: str):
        key = (cid, sname)
        if key in self.slot_source and access == "readwrite" and self.slot_source[key] != source:
            self.diag.error("A322", f"writable slot '{cid}.{sname}' bound to two sources", path)
        self.slot_source[key] = source
        if sdef["dir"] == "out" and access == "readwrite":
            self.diag.error("A315", f"slot '{cid}.{sname}' is out; cannot readwrite", path)
        if sdef["dir"] == "in" and access == "readwrite":
            self.diag.error("A315", f"slot '{cid}.{sname}' is in; cannot readwrite", path)

    def resolve_data(self):
        for tname, t in self.tables.items():
            tw: Dict[str, Any] = {"current": None, "rowset": [], "columns": {}}
            cur = t.get("current")
            if isinstance(cur, str):
                cur = {"key": cur}
            if cur:
                tw["current"] = cur
                sb = cur.get("set_by")
                if sb:
                    if "." not in sb:
                        self.diag.error("A323", "current.set_by must be <control>.<event>", f"data.{tname}")
                    else:
                        cid, ev = sb.split(".", 1)
                        inst = self.instances.get(cid)
                        if not inst:
                            self.diag.error("A312", f"set_by control '{cid}' not composed", f"data.{tname}")
                        elif ev not in (inst["entry"].get("events", {}) or {}):
                            self.diag.error("A323", f"control '{cid}' does not emit '{ev}'", f"data.{tname}")
            for c in t.get("controls", []) or []:
                rich = c if isinstance(c, dict) else {"id": c}
                cid, slot = parse_control(rich["id"], {})
                got = self._slot(cid, slot, f"data.{tname}.controls")
                if got:
                    sname, sdef = got
                    if sdef["type"] not in ("recordset",):
                        self.diag.error("A314", f"table consumer '{cid}.{sname}' must accept recordset", f"data.{tname}")
                    self._bind_slot(cid, sname, sdef, f"container://{tname}", "read", f"data.{tname}")
                    tw["rowset"].append({"control": cid, "slot": sname,
                                         **{k: v for k, v in rich.items() if k != "id"}})
            has_rw = False
            for col in t.get("columns", []) or []:
                cname = col.get("name")
                entries = []
                if "control" in col:
                    entries.append(col["control"])
                entries += col.get("controls", []) or []
                for e in entries:
                    rich = e if isinstance(e, dict) else {"id": e}
                    cid, slot = parse_control(rich["id"], {})
                    got = self._slot(cid, slot, f"data.{tname}.{cname}")
                    if not got:
                        continue
                    sname, sdef = got
                    access = rich.get("access", "readwrite" if sdef["dir"] == "inout" else "read")
                    if not type_compatible(col.get("type", "text"), sdef["type"]):
                        self.diag.error("A314", f"column '{cname}' ({col.get('type')}) incompatible with slot '{cid}.{sname}' ({sdef['type']})", f"data.{tname}")
                    self._bind_slot(cid, sname, sdef, f"container://{tname}/{cname}", access, f"data.{tname}.{cname}")
                    tw["columns"].setdefault(cname, []).append({"control": cid, "slot": sname, "access": access})
                    if access == "readwrite":
                        has_rw = True
            if has_rw and not tw["current"]:
                self.diag.error("A317", f"table '{tname}' has editable column controls but no current key", f"data.{tname}")
            self.wiring["tables"][tname] = tw

    def resolve_forms(self):
        for fname, f in self.forms.items():
            tname = f.get("table")
            t = self.tables.get(tname)
            if t is None:
                self.diag.error("A318", f"form '{fname}' targets unknown table '{tname}'", f"forms.{fname}")
                continue
            cols = {c["name"]: c for c in t.get("columns", []) or []}
            for fieldname, fd in (f.get("fields", {}) or {}).items():
                if fd.get("store") is False or fd.get("type") == "computed":
                    continue
                cname = fd.get("column", fieldname)
                if cname not in cols:
                    self.diag.error("A318", f"form '{fname}' field '{fieldname}' has no column '{cname}'", f"forms.{fname}")
            if f.get("mode") == "update" and not f.get("key"):
                self.diag.error("A317", f"form '{fname}' mode=update requires key", f"forms.{fname}")

    def resolve_sheet(self):
        sh = self.sheet
        sw: Dict[str, Any] = {"inputs": sh.get("inputs", {}), "ranges": {}, "cells": {}}
        for rname, r in (sh.get("ranges", {}) or {}).items():
            rich = r if isinstance(r, dict) else {"query": r}
            for c in rich.get("controls", []) or []:
                cid, slot = parse_control(c if isinstance(c, str) else c["id"], {})
                got = self._slot(cid, slot, f"sheet.ranges.{rname}")
                if got:
                    sname, sdef = got
                    self._bind_slot(cid, sname, sdef, f"sheet://{sh.get('name','Model')}!{rname}", "read", f"sheet.{rname}")
                    sw["ranges"][rname] = {"control": cid, "slot": sname}
        for cell, c in (sh.get("cells", {}) or {}).items():
            rich = c if isinstance(c, dict) else {"formula": c}
            for ctl in rich.get("controls", []) or []:
                cid, slot = parse_control(ctl if isinstance(ctl, str) else ctl["id"], {})
                got = self._slot(cid, slot, f"sheet.cells.{cell}")
                if got:
                    sname, sdef = got
                    self._bind_slot(cid, sname, sdef, f"sheet://{sh.get('name','Model')}!{cell}", "read", f"sheet.{cell}")
                    sw["cells"].setdefault(cell, []).append({"control": cid, "slot": sname})
        self.wiring["sheet"] = sw

    def resolve_devices_verify(self):
        for d in self.spec.get("devices", []) or []:
            bind = d.get("bind")
            if bind and bind.startswith("component://"):
                rest = bind[len("component://"):]
                cid, _, slot = rest.partition("/")
                got = self._slot(cid, slot or None, "devices")
                if got:
                    sname, sdef = got
                    self._bind_slot(cid, sname, sdef, f"device://{d.get('class')}/{d.get('id','')}", 
                                    "readwrite" if sdef["dir"] == "inout" else "read", "devices")
            self.wiring["devices"].append(d)
        for v in self.spec.get("verify", []) or []:
            field = v.get("field", "")
            if field.startswith("form://"):
                rest = field[len("form://"):]
                fn, _, fld = rest.partition("/")
                if fn not in self.forms or fld not in (self.forms[fn].get("fields", {}) or {}):
                    self.diag.error("A312", f"verify field '{field}' unresolved", "verify")
            for c in v.get("controls", []) or []:
                got = self._slot(c, None, "verify")
                if got:
                    sname, sdef = got
                    self._bind_slot(c, sname, sdef, f"verify://{v.get('name')}", "read", "verify")
            self.wiring["verify"].append(v)

    def resolve_actions(self):
        layout = self.spec.get("layout") or {}
        for g in (layout.get("toolbar") or {}).get("groups", []) or []:
            for it in g.get("items", []) or []:
                self._check_action(str(it.get("action", "")), f"toolbar.{it.get('id')}")
        for f in self.forms.values():
            if f.get("on_commit"):
                self._check_action(f["on_commit"], f"forms.{f['name']}.on_commit")
        for fl in self.flows.values():
            if fl.get("on_complete"):
                self._check_action(fl["on_complete"], f"flows.{fl['name']}.on_complete")
            for step in fl.get("steps", []) or []:
                if step.get("form") and step["form"] not in self.forms:
                    self.diag.error("A319", f"flow step form '{step['form']}' not defined", f"flows.{fl['name']}")
                if step.get("component") and step["component"] not in self.instances:
                    self.diag.error("A319", f"flow step component '{step['component']}' not composed", f"flows.{fl['name']}")

    def _check_action(self, action: str, path: str):
        if action in BUILTINS:
            return
        if ":" not in action:
            self.diag.error("A319", f"unknown builtin '{action}'", path)
            return
        kind, _, target = action.partition(":")
        if kind == "component":
            cid, _, method = target.partition(".")
            inst = self.instances.get(cid)
            if not inst:
                self.diag.error("A319", f"action target '{cid}' not composed", path)
            elif method and method not in (inst["entry"].get("methods", []) or []):
                self.diag.error("A319", f"component '{cid}' has no method '{method}'", path)
        elif kind == "form":
            fn, _, verb = target.partition(".")
            if fn not in self.forms:
                self.diag.error("A319", f"action form '{fn}' not defined", path)
        elif kind == "flow":
            fn, _, verb = target.partition(".")
            if fn not in self.flows:
                self.diag.error("A319", f"action flow '{fn}' not defined", path)
        elif kind == "plugin":
            pn, _, method = target.partition(".")
            if pn not in self.plugins:
                self.diag.error("A319", f"action plugin '{pn}' not defined", path)
        elif kind == "script":
            if target not in self.scripts:
                self.diag.error("A319", f"action script '{target}' not defined", path)
        elif kind == "sheet":
            if self.sheet and target.split(".")[0] != self.sheet.get("name"):
                self.diag.warn("A312", f"action sheet model '{target}' mismatch", path)
        elif kind == "display":
            prof = target.split(".")[0]
            profiles = ((self.spec.get("displays") or {}).get("profiles", {}) or {})
            if prof not in profiles:
                self.diag.error("A501", f"display profile '{prof}' not defined", path)
        elif kind == "set":
            if "=" not in target or not target.split("=")[0].startswith(URI_SCHEMES):
                self.diag.error("A312", f"set action needs <uri>=<expr>", path)
        else:
            self.diag.error("A319", f"unknown action kind '{kind}'", path)

    def resolve_required_slots(self):
        for cid, inst in self.instances.items():
            for sname, sdef in (inst["entry"].get("slots", {}) or {}).items():
                if sdef.get("required") and (cid, sname) not in self.slot_source:
                    self.diag.error("A316", f"required slot '{cid}.{sname}' is unwired", "components")

    def resolve_capabilities(self):
        req = self.spec.get("requires", {}) or {}
        for cap, rule in req.items():
            rule = rule or {}
            self.capabilities[cap] = {"required": not rule.get("optional", False),
                                      "fallback": rule.get("fallback")}
            if rule.get("optional"):
                self.diag.info("A402", f"optional capability '{cap}' -> fallback '{rule.get('fallback')}'", "requires")

    def run(self) -> dict:
        self.index()
        self.resolve_data()
        self.resolve_forms()
        self.resolve_sheet()
        self.resolve_devices_verify()
        self.resolve_actions()
        self.resolve_required_slots()
        self.resolve_capabilities()
        return self.wiring


# ---------------------------------------------------------------------------
# 8. Sheet lineage + advisor (A3xx)
# ---------------------------------------------------------------------------

RANGE_REF = re.compile(r"([A-Za-z_]\w*)\[([A-Za-z_]\w*)\]")
FILTER_COL = re.compile(r"([A-Za-z_]\w*)\s*(?:=|<=|>=|<>|<|>|LIKE)", re.I)
AGG_FN = re.compile(r"\b(SUM|AVG|COUNT|COUNTIF|SUMIF|MIN|MAX)\s*\(", re.I)


def analyze_sheet(spec: dict, diag: Diag) -> Tuple[dict, dict]:
    sh = spec.get("sheet") or {}
    name = sh.get("name", "Model")
    ranges = sh.get("ranges", {}) or {}
    cells = sh.get("cells", {}) or {}
    inputs = sh.get("inputs", {}) or {}
    tables = ((spec.get("data") or {}).get("schema") or {}).get("tables", {}) or {}

    range_table: Dict[str, Optional[str]] = {}
    range_filter: Dict[str, str] = {}
    for rname, r in ranges.items():
        q = r if isinstance(r, str) else r.get("query", "")
        m = re.search(r'container\.table\(\s*["\'](\w+)["\']', q)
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
        filt = range_filter.get(rname, "")
        for m in FILTER_COL.finditer(filt):
            cols.add(m.group(1))
        lineage["ranges"][rname] = {"table": t, "filter": filt, "columns": sorted(cols)}
        if t and cols:
            index_hints.setdefault(t, set()).update(cols)
    for cell, c in cells.items():
        formula = c if isinstance(c, str) else c.get("formula", "")
        refs = [{"range": m.group(1), "column": m.group(2)} for m in RANGE_REF.finditer(formula)]
        aggs = [m.group(1).upper() for m in AGG_FN.finditer(formula)]
        lineage["cells"][cell] = {"formula": formula, "refs": refs, "aggregates": aggs,
                                  "inputs": sorted(set(re.findall(r"\b([A-Za-z_]\w*)\b", formula)) & set(inputs))}
        for ref in refs:
            t = range_table.get(ref["range"])
            if t:
                index_hints.setdefault(t, set()).add(ref["column"])
        for a in aggs:
            aggregates.append({"cell": cell, "fn": a, "refs": refs})
    lineage["aggregates"] = aggregates

    backend = (spec.get("data") or {}).get("backend", "mapdb")
    advisor = {"backend": backend, "indexes": [], "maintenance": [], "notes": []}
    for t, cols in sorted(index_hints.items()):
        cols = sorted(cols)
        if not cols:
            continue
        if backend == "mapdb":
            advisor["indexes"].append({"table": t, "kind": "hash_keys", "keys": cols,
                                       "note": "instantiate GenContainer<T, Keys...> with these keys"})
        elif backend in ("sqlite", "postgresql", "mysql"):
            advisor["indexes"].append({"table": t, "kind": "covering", "columns": cols,
                                       "name": f"ix_{t}_{'_'.join(cols)}"})
        else:
            advisor["notes"].append(f"backend '{backend}': index hints advisory only")
    for agg in aggregates:
        if agg["fn"] in ("SUM", "AVG", "COUNT", "SUMIF", "COUNTIF"):
            advisor["maintenance"].append({"cell": agg["cell"], "fn": agg["fn"],
                                           "strategy": "incremental_delta_on_write"})
    mode = ((spec.get("data") or {}).get("advisor") or {}).get("mode", "auto")
    advisor["mode"] = mode
    return lineage, advisor


# ---------------------------------------------------------------------------
# 9. Emission context + helpers
# ---------------------------------------------------------------------------

class Ctx:
    def __init__(self, spec: dict, spec_path: Path, out: Path, diag: Diag, wiring: dict,
                 lineage: dict, advisor: dict, registry: Dict[str, dict], packs: Dict[str, Pack],
                 dry: bool, compile_: bool, tools: Dict[str, Optional[str]], jobs: int):
        self.spec = spec
        self.spec_path = spec_path
        self.spec_dir = spec_path.parent
        self.out = out
        self.diag = diag
        self.wiring = wiring
        self.lineage = lineage
        self.advisor = advisor
        self.registry = registry
        self.packs = packs
        self.dry = dry
        self.compile = compile_
        self.tools = tools
        self.jobs = jobs
        self.manifest: Dict[str, Any] = {
            "generator": f"gen_application {VERSION}", "schema": SCHEMA,
            "spec_hash": sha256_text(yaml.safe_dump(spec, sort_keys=True)),
            "packs": {p.id: {"version": p.version, "path": str(p.path) if p.path else "embedded"}
                      for p in packs.values()},
            "features": [], "files": {},
        }
        self.name = (spec.get("metadata") or {}).get("name", "app")

    def write(self, rel: str, content: str):
        dest = self.out / rel
        if self.dry:
            self.manifest["files"][rel] = {"planned": True, "bytes": len(content.encode())}
            return dest
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(content, encoding="utf-8")
        self.manifest["files"][rel] = {"sha256": sha256_text(content), "bytes": len(content.encode())}
        return dest

    def write_yaml(self, rel: str, obj: Any):
        return self.write(rel, yaml.safe_dump(obj, sort_keys=False, allow_unicode=True))

    def write_json(self, rel: str, obj: Any):
        return self.write(rel, json.dumps(obj, indent=2))


def sha256_text(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def run_tool(ctx: Ctx, cmd: List[str]) -> int:
    exe = cmd[0]
    if not exe or not shutil.which(exe) and not Path(exe).is_file():
        ctx.diag.warn("A602", f"tool not found: {exe}")
        return 127
    if ctx.dry:
        return 0
    try:
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode != 0:
            ctx.diag.warn("A604", f"tool failed ({r.returncode}): {' '.join(cmd)}\n{r.stderr.strip()[:400]}")
        return r.returncode
    except Exception as e:
        ctx.diag.warn("A604", f"tool error: {e}")
        return 127


# ---------------------------------------------------------------------------
# 10. Emitters
# ---------------------------------------------------------------------------

def emit_data(ctx: Ctx):
    data = dict(ctx.spec.get("data") or {})
    schema = data.get("schema") or {}
    tables = schema.get("tables", {}) or {}
    if ctx.advisor.get("mode") == "auto":
        for ix in ctx.advisor.get("indexes", []):
            t = tables.get(ix["table"])
            if t is None:
                continue
            idxs = t.setdefault("indexes", [])
            if ix["kind"] == "covering":
                idxs.append({"name": ix["name"], "columns": ix["columns"]})
            else:
                idxs.append({"name": f"hx_{ix['table']}", "kind": "hash_keys", "keys": ix["keys"]})
    spec = {"apiVersion": "gencontainer/v1", "kind": "data_component",
            "metadata": {"name": f"{ctx.name}_data"},
            "backend": data.get("backend", "mapdb"), "path": data.get("path"),
            "uri": data.get("uri"), "schema": schema,
            "memory": data.get("memory", {}), "secondary": data.get("secondary", {}),
            "cloud_sync": data.get("cloud_sync", {})}
    ctx.write_yaml(f"data/{ctx.name}_data.yaml", spec)
    ctx.manifest["features"].append("data")


def emit_plugins(ctx: Ctx):
    for p in ctx.spec.get("plugins", []) or []:
        kind = p.get("kind", "generic")
        spec = {"apiVersion": "gendata/v1", "kind": "plugin",
                "metadata": {"name": p["name"]}, "plugin_kind": kind,
                "methods": p.get("methods", PLUGIN_ABI.get(kind, ["run"])),
                "sources": p.get("sources", [{"type": "container", "component": f"{ctx.name}_data"}]),
                "transforms": p.get("transforms", []), "backends": p.get("backends", []),
                "output_type": p.get("output_type", "shared"), "config": p.get("config", {})}
        ctx.write_yaml(f"plugins/{p['name']}.yaml", spec)
    ctx.manifest["features"].append("plugins")


def emit_scripts(ctx: Ctx):
    out = []
    for s in ctx.spec.get("scripts", []) or []:
        name = s.get("name", "script")
        ext = s.get("ext", ".cx")
        mode = s.get("mode", "vm")
        if s.get("source"):
            src = (ctx.spec_dir / s["source"]).resolve()
            if not src.is_file():
                ctx.diag.warn("A048", f"script source not found: {src}")
                continue
            body = src.read_text(encoding="utf-8")
            dest = f"scripts/{src.name}"
        else:
            body = str(s.get("inline", ""))
            dest = f"scripts/{name}{ext}"
        ctx.write(dest, body)
        rec = {"name": name, "source": dest, "mode": mode}
        gd = ctx.tools.get("gen_desktop")
        if gd and ext in (".cx", ".ps") and mode in ("vm", "hybrid"):
            cxb = f"scripts/{name}.cxb"
            rc = run_tool(ctx, [gd, "cxx", "compile", str(ctx.out / dest), "--mode", "vm",
                                "-o", str(ctx.out / cxb)])
            if rc == 0:
                rec["bytecode"] = cxb
        if gd and ext == ".cx" and mode in ("aot", "hybrid"):
            gencpp = f"scripts/{name}.gen.cpp"
            rc = run_tool(ctx, [gd, "cxx", "compile", str(ctx.out / dest), "--mode", "aot",
                                "-o", str(ctx.out / gencpp)])
            if rc == 0:
                rec["aot"] = gencpp
        out.append(rec)
    ctx.write_json("scripts/scripts.json", out)
    ctx.manifest["features"].append("scripts")


def _reverse_bindings(ctx: Ctx) -> Dict[str, Dict[str, str]]:
    """control id -> {slot: source URI}, from the wiring map."""
    out: Dict[str, Dict[str, str]] = {}
    for tname, tw in ctx.wiring.get("tables", {}).items():
        for r in tw.get("rowset", []):
            out.setdefault(r["control"], {})[r["slot"]] = f"container://{tname}"
        for cname, entries in tw.get("columns", {}).items():
            for e in entries:
                out.setdefault(e["control"], {})[e["slot"]] = f"container://{tname}/{cname}"
    for rname, r in ctx.wiring.get("sheet", {}).get("ranges", {}).items():
        out.setdefault(r["control"], {})[r["slot"]] = f"sheet://{ctx.lineage['model']}!{rname}"
    for cell, entries in ctx.wiring.get("sheet", {}).get("cells", {}).items():
        for e in entries:
            out.setdefault(e["control"], {})[e["slot"]] = f"sheet://{ctx.lineage['model']}!{cell}"
    return out


def emit_uxdom(ctx: Ctx):
    spec = ctx.spec
    win = spec.get("window") or {}
    layout = spec.get("layout") or {}
    binds = _reverse_bindings(ctx)
    lines = [f'<window title="{win.get("title", ctx.name)}" theme="{win.get("theme","modern")}" '
             f'width="{win.get("width",1280)}" height="{win.get("height",800)}">']
    tb = layout.get("toolbar") or {}
    if tb:
        lines.append(f'  <toolbar style="{tb.get("style","ribbon")}">')
        for g in tb.get("groups", []) or []:
            lines.append(f'    <group name="{g.get("name","")}">')
            for it in g.get("items", []) or []:
                ew = f' enabled_when="{it["enabled_when"]}"' if it.get("enabled_when") else ""
                lines.append(f'      <item id="{it["id"]}" icon="{it.get("icon","")}" '
                             f'action="{it.get("action","")}"{ew}/>')
            lines.append("    </group>")
        lines.append("  </toolbar>")
    for c in spec.get("components", []) or []:
        cid = c.get("id") or c.get("ref")
        ref = c.get("ref")
        slot = c.get("slot", "main")
        attrs = f'id="{cid}" ref="{ref}" slot="{slot}"'
        for sname, uri in binds.get(cid, {}).items():
            attrs += f' bind:{sname}="{uri}"'
        tw = None
        for tname, t in ctx.wiring.get("tables", {}).items():
            cur = t.get("current")
            if cur and cur.get("set_by", "").startswith(cid + "."):
                attrs += f' on:select="set:{cur["key"]}=$row.id"'
        cfg = c.get("config") or {}
        if cfg:
            attrs += f' config="{json.dumps(cfg, separators=(",",":"))}"'
        lines.append(f"  <{ref} {attrs}/>")
    sb = layout.get("statusbar") or {}
    if sb.get("items"):
        lines.append("  <statusbar>")
        for it in sb["items"]:
            b = (it.get("bind") or {}).get("text", "")
            lines.append(f'    <label bind:text="{b}"/>')
        lines.append("  </statusbar>")
    lines.append("</window>")
    ctx.write(f"uxdom/{ctx.name}.uxd", "\n".join(lines) + "\n")
    ctx.manifest["features"].append("uxdom")


def emit_styles(ctx: Ctx):
    win = ctx.spec.get("window") or {}
    accent = win.get("accent_color", "#4A90D9")
    css = [f":root {{ --accent: {accent}; --danger: #C0392B; --font-body: 12pt; }}",
           "field { font: var(--font-body); padding: 8px; }",
           "field:invalid { border: 2px solid var(--danger); }",
           "field[readonly] { opacity: 0.7; }"]
    for prof in ((ctx.spec.get("displays") or {}).get("projections", []) or []):
        style = prof.get("style")
        if style:
            css.append(f"/* projection style: {style} */")
    for pname, p in ((ctx.spec.get("displays") or {}).get("profiles", {}) or {}).items():
        if p.get("role") == "audience":
            dist = p.get("distance_m", 2)
            css.append(f"@display(role == audience, distance >= {dist}m) {{")
            css.append("  field label { font-size: 28pt; } field value { font-size: 34pt; }")
            css.append("  toolbar, sidebar { visibility: hidden; }")
            css.append("}")
        if p.get("compact"):
            css.append("@display(compact) { form { columns: 1; } }")
    ctx.write(f"styles/{ctx.name}.cxs", "\n".join(css) + "\n")
    ctx.manifest["features"].append("styles")


def emit_shell(ctx: Ctx):
    name = ctx.name
    cap = name.capitalize()
    items = []
    for g in ((ctx.spec.get("layout") or {}).get("toolbar") or {}).get("groups", []) or []:
        for it in g.get("items", []) or []:
            items.append(it)
    dispatch = []
    for it in items:
        action = str(it.get("action", it.get("id")))
        if ":" in action:
            kind, _, target = action.partition(":")
            if "." in target:
                tgt, _, method = target.partition(".")
            else:
                tgt, method = target, ""
        else:
            kind, tgt, method = "builtin", action, ""
        dispatch.append(f'    {{ "{it["id"]}", {{ "{kind}", "{tgt}", "{method}" }} }},')
    dblock = "\n".join(dispatch) or "    // no toolbar items"
    header = f"""// {name}_shell.hpp — cppux loader shell (generated by gen_application {VERSION})
#pragma once
#include <string>
#include <unordered_map>
#include <cppux/plugin_sdk.h>
#include <cppux/window.hpp>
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
#include <cppux/uxdom.hpp>
#include <cppux/style.hpp>

namespace {name} {{
static const std::unordered_map<std::string, Action> kDispatch = {{
{dblock}
}};

bool AppShell::initialize() {{
    dispatch_ = kDispatch;
    doc_ = cppux::uxdom::load("uxdom/{name}.uxd");
    cppux::style::attach(doc_, "styles/{name}.cxs");
    return doc_.valid();
}}
void AppShell::run() {{ cppux::uxdom::exec(doc_, dispatch_); }}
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
    used = sorted({it.get("icon", "") for it in items if valid_icon(str(it.get("icon", "")))})
    ctx.write_json(f"ui/{name}_icons.json", {"icons": used})
    ctx.manifest["features"].append("ui")


def emit_forms_flows(ctx: Ctx):
    for f in ctx.spec.get("forms", []) or []:
        ctx.write_yaml(f"forms/{f['name']}.form.yaml", f)
    for fl in ctx.spec.get("flows", []) or []:
        ctx.write_yaml(f"flows/{fl['name']}.flow.yaml", fl)
    ctx.manifest["features"] += ["forms", "flows"]


def emit_devices_verify_displays(ctx: Ctx):
    ctx.write_json("devices/devices.json", ctx.spec.get("devices", []))
    ctx.write_json("verify/verify.json", ctx.spec.get("verify", []))
    ctx.write_json("displays/displays.json", ctx.spec.get("displays", {}))
    ctx.manifest["features"] += ["devices", "verify", "displays"]


def emit_sheet(ctx: Ctx):
    ctx.write_yaml(f"sheet/{ctx.name}_sheet.yaml", ctx.spec.get("sheet", {}))
    ctx.write_json("sheet/lineage.json", ctx.lineage)
    ctx.write_json("sheet/advisor.json", ctx.advisor)
    ctx.write_json("sheet/wiring.json", ctx.wiring)
    ctx.manifest["features"].append("sheet")


def emit_publish(ctx: Ctx):
    pub = ctx.spec.get("publish") or {}
    views = pub.get("views", []) or []
    for v in views:
        fmt = v.get("format", "xhtml")
        name = v.get("name", "view")
        if fmt == "xslt":
            body = f"""<?xml version="1.0"?>
<xsl:stylesheet version="1.0" xmlns:xsl="http://www.w3.org/1999/XSL/Transform">
  <xsl:template match="/"><html><body><h1>{name}</h1>
    <table><xsl:for-each select="row"><tr>
      <xsl:for-each select="*"><td><xsl:value-of select="."/></td></xsl:for-each>
    </tr></xsl:for-each></table></body></html></xsl:template>
</xsl:stylesheet>
"""
            ctx.write(f"publish/{name}.xslt", body)
        else:
            ctx.write(f"publish/{name}.{fmt}", f"<!-- {name}: source={v.get('source','')} -->\n")
    ctx.write_json("publish/publish.json", {"views": views})
    ctx.manifest["features"].append("publish")


def emit_simple_sections(ctx: Ctx):
    for key, rel in (("live", "live/live.json"), ("security", "security/security.json"),
                     ("search", "search/search.json"), ("ai", "search/ai.json"),
                     ("sync", "sync/sync.json")):
        ctx.write_json(rel, ctx.spec.get(key, {}))
    stream = ctx.spec.get("stream") or {}
    if stream.get("enabled"):
        ctx.write_yaml(f"stream/{ctx.name}_stream.yaml",
                       {"apiVersion": "genwebserver/v1", "kind": "binary_stream",
                        "metadata": {"name": f"{ctx.name}_stream"}, **stream})
        ctx.write_json(f"stream/{ctx.name}_web.json",
                       {"web_script": stream.get("web_script"), "web_mount": stream.get("web_mount", "/app")})
    ctx.manifest["features"] += ["live", "security", "search", "ai", "sync", "stream"]


def emit_server(ctx: Ctx):
    sh = ctx.spec.get("sheet") or {}
    if not sh:
        return
    views, procs = [], []
    for cell, info in ctx.lineage.get("cells", {}).items():
        if info.get("aggregates"):
            refs = info.get("refs", [])
            if refs:
                r = refs[0]
                views.append(f"-- {sh.get('name')}!{cell}: {info['formula']}\n"
                             f"CREATE OR REPLACE VIEW v_{sh.get('name','model')}_{cell} AS\n"
                             f"  SELECT {info['aggregates'][0]}({r['column']}) AS value "
                             f"FROM {r['range'].lower()};")
    for tbl_col, formula in (sh.get("computed_columns", {}) or {}).items():
        procs.append(f"-- computed column {tbl_col} := {formula}\n"
                     f"CREATE OR REPLACE PROCEDURE sp_recalc_{tbl_col.replace('.','_')}() "
                     f"LANGUAGE sql AS $$ /* generated from sheet */ $$;")
    if views:
        ctx.write("server/views.sql", "\n\n".join(views) + "\n")
    if procs:
        ctx.write("server/procedures.sql", "\n\n".join(procs) + "\n")
    ctx.manifest["features"].append("server")


def emit_build_files(ctx: Ctx):
    artifacts = (ctx.spec.get("build") or {}).get("artifacts", []) or []
    ctx.write_json("build/artifacts.json", artifacts)
    for a in artifacts:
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


def compile_artifacts(ctx: Ctx):
    if not ctx.compile:
        return
    gdc = ctx.tools.get("gdc")
    if gdc:
        run_tool(ctx, [gdc, "build", str(ctx.out / f"data/{ctx.name}_data.yaml"),
                       "-o", str(ctx.out / "build")])
        for p in ctx.spec.get("plugins", []) or []:
            run_tool(ctx, [gdc, "build", str(ctx.out / f"plugins/{p['name']}.yaml"),
                           "-o", str(ctx.out / "build")])
    else:
        ctx.diag.warn("A602", "gen_data_component.py not found; skipping component build")
    for a in (ctx.spec.get("build") or {}).get("artifacts", []) or []:
        if a.get("kind") == "application_image":
            target = a.get("target", "linux")
            adir = ctx.out / f"artifacts/application_image-{target}"
            if shutil.which("cmake"):
                run_tool(ctx, ["cmake", "-S", str(adir), "-B", str(adir / "build"),
                               f"-DCMAKE_BUILD_TYPE={a.get('configuration','Release')}"])
                run_tool(ctx, ["cmake", "--build", str(adir / "build"), "-j", str(ctx.jobs)])
            else:
                ctx.diag.warn("A602", "cmake not found; image not linked")


def emit_all(ctx: Ctx):
    for fn in (emit_data, emit_plugins, emit_scripts, emit_uxdom, emit_styles, emit_shell,
               emit_forms_flows, emit_devices_verify_displays, emit_sheet, emit_publish,
               emit_simple_sections, emit_server, emit_build_files):
        fn(ctx)
    ctx.manifest["capabilities"] = ctx.spec.get("requires", {})
    ctx.manifest["artifacts"] = (ctx.spec.get("build") or {}).get("artifacts", [])
    ctx.write_json("app_manifest.json", ctx.manifest)
    compile_artifacts(ctx)


# ---------------------------------------------------------------------------
# 11. cxx template execution (gen host, delegated) + embedded fallback
# ---------------------------------------------------------------------------

def execute_template_cxx(ctx_tools: Dict[str, Optional[str]], cxx_path: str, spec_out: Path,
                         name: str, diag: Diag, dry: bool) -> bool:
    gd = ctx_tools.get("gen_desktop")
    if not gd:
        diag.warn("A204", "cxx processor not found; using embedded template fallback")
        return False
    cmd = [gd, "run", "--host", "gen", cxx_path, "--out", str(spec_out), "--arg", f"name={name}"]
    if dry:
        return True
    try:
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode != 0:
            diag.warn("A201", f"template.cxx failed: {r.stderr.strip()[:300]}")
            return False
        return True
    except Exception as e:
        diag.warn("A201", f"template.cxx error: {e}")
        return False


# ---------------------------------------------------------------------------
# 12. Embedded templates (bootstrap; packs override)
# ---------------------------------------------------------------------------

TEMPLATES: Dict[str, Dict[str, str]] = {}


def _tmpl(kind: str, summary: str, body: str):
    TEMPLATES[kind] = {"summary": summary, "yaml": body}


_tmpl("notes", "Minimal editor — currency, port wiring, dirty-state toolbar", '''
apiVersion: genapp/v2
kind: application
metadata: { name: @NAME@, category: office }
window: { title: "Notes", theme: modern }
layout:
  toolbar:
    style: minimal
    groups:
      - name: file
        items:
          - { id: new, icon: note_add, action: "component:editor.new" }
          - { id: save, icon: save, action: "component:editor.save",
              enabled_when: "component://editor/dirty = true" }
          - { id: find, icon: search, action: "component:finder.open" }
  statusbar:
    items:
      - { type: label, bind: { text: "component://editor/word_count" } }
components:
  - { id: docs, ref: list_view, slot: sidebar }
  - { id: editor, ref: text_editor, slot: main, config: { spell_check: true } }
  - { id: finder, ref: search_panel, slot: dialog }
data:
  backend: mapdb
  path: /var/lib/lowl/@NAME@/
  schema:
    tables:
      documents:
        current: { key: "session://current/document_id", set_by: docs.select }
        controls: [docs, { id: finder, filter: "title LIKE ${query} OR content LIKE ${query}" }]
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: title, type: text, controls: [editor.title, docs.label] }
          - { name: content, type: blob, control: editor }
          - { name: updated_at, type: datetime, default: "now()" }
search: { enabled: true, sources: [documents] }
build:
  artifacts:
    - { kind: application_image, target: linux, compiler: gcc }
''')

_tmpl("tip_calc", "Sheet-only calculator, memory backend", '''
apiVersion: genapp/v2
kind: application
metadata: { name: @NAME@, category: utility }
window: { title: "Tip", width: 420, height: 360, resizable: false, theme: minimal }
components:
  - { id: tip_form, ref: form_view, slot: main, config: { form: tip } }
forms:
  - name: tip
    table: scratch
    mode: insert
    fields:
      bill: { type: money, required: true, default: 0 }
      pct: { type: slider, min: 0, max: 30, step: 1, default: 18 }
      people: { type: int, min: 1, default: 1 }
      each: { type: computed, expr: "sheet://Tip!B2" }
sheet:
  name: Tip
  inputs: { bill: "form://tip/bill", pct: "form://tip/pct", people: "form://tip/people" }
  cells:
    B1: "=bill * (1 + pct/100)"
    B2: "=B1 / people"
  recalc: auto
data:
  backend: memory
  schema:
    tables:
      scratch:
        columns:
          - { name: bill, type: money }
          - { name: pct, type: int }
          - { name: people, type: int }
build:
  artifacts:
    - { kind: application_image, target: linux, compiler: gcc, package: portable }
''')

_tmpl("expense_tracker", "Forms, cascading combos, sheet indexes, reporting, sync", '''
apiVersion: genapp/v2
kind: application
metadata: { name: @NAME@, category: finance }
window: { title: "Expenses", theme: modern }
layout:
  toolbar:
    style: classic
    groups:
      - name: entry
        items:
          - { id: add, icon: add, action: "form:expense.open" }
          - { id: save, icon: save, action: "form:expense.submit" }
          - { id: report, icon: summarize, action: "plugin:report.run_report" }
  statusbar:
    items:
      - { type: label, bind: { text: "sheet://Spend!B2" } }
components:
  - { id: rows, ref: table_view, slot: main }
  - { id: chart, ref: chart_view, slot: panel }
  - { id: entry, ref: form_view, slot: dialog, config: { form: expense } }
forms:
  - name: expense
    table: expenses
    mode: insert
    fields:
      date: { type: date, required: true, default: "today()" }
      vendor: { type: text, required: true }
      dept: { type: combo, store: false, options: [ops, eng, sales] }
      category: { type: combo, required: true,
                  source: { query: "SELECT id,name FROM categories WHERE active=1" } }
      project: { type: combo,
                 source: { query: "SELECT id,name FROM projects WHERE dept=${form://expense/dept}",
                           params: { dept: "form://expense/dept" }, refresh_on: [dept] } }
      amount: { type: money, required: true, min: 0 }
      receipt: { type: photo, purpose: receipt }
    validate:
      - { expr: "=amount > 0", message: "Amount must be positive" }
data:
  backend: sqlite
  path: /var/lib/lowl/@NAME@/
  schema:
    tables:
      expenses:
        current: { key: "session://current/expense_id", set_by: rows.select }
        controls: [rows]
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: date, type: date, required: true }
          - { name: vendor, type: text }
          - { name: category_id, type: ref, references: categories.id }
          - { name: amount, type: money, required: true }
          - { name: receipt, type: blob }
      categories:
        columns: [ { name: id, type: uuid, primary_key: true }, { name: name, type: text },
                   { name: active, type: bool, default: true } ]
      projects:
        columns: [ { name: id, type: uuid, primary_key: true }, { name: name, type: text },
                   { name: dept, type: text } ]
  memory: { budget_bytes: 64MiB, cache_rows: 20000, eviction: lru }
sheet:
  name: Spend
  ranges:
    Expenses: container.table("expenses")
    ThisMonth: Expenses.where("date >= DATE('now','start of month')")
    ByCategory:
      query: container.query("SELECT category_id, SUM(amount) AS total FROM expenses GROUP BY category_id")
      controls: [chart.series]
  cells:
    B2: "=SUM(ThisMonth[amount])"
  recalc: on_commit
plugins: [ { name: report, kind: reporting } ]
publish:
  views:
    - { name: monthly, format: xslt, source: ByCategory }
    - { name: export, format: csv, source: expenses, kind: export }
sync: { enabled: true, provider: webdav, mode: bidirectional, schedule: "*/10 * * * *" }
search: { enabled: true, sources: [expenses] }
build:
  artifacts:
    - { kind: application_image, target: linux, compiler: gcc }
''')

_tmpl("word_processor", "Rich text editor with AI + publishing", '''
apiVersion: genapp/v2
kind: application
metadata: { name: @NAME@, category: office }
window: { title: "Writer", theme: modern }
layout:
  toolbar:
    style: ribbon
    groups:
      - name: file
        items:
          - { id: new, icon: note_add, action: "component:editor.new" }
          - { id: save, icon: save, action: "component:editor.save" }
          - { id: export, icon: download, action: export }
components:
  - { id: editor, ref: text_editor, slot: main, config: { spell_check: true } }
  - { id: ai, ref: ai_assistant, slot: panel }
data:
  backend: mapdb
  path: /var/lib/lowl/@NAME@/
  schema:
    tables:
      documents:
        current: { key: "session://current/document_id", set_by: editor.commit }
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: title, type: text, controls: [editor.title] }
          - { name: content, type: blob, control: editor }
plugins: [ { name: ai, kind: generic } ]
publish:
  views: [ { name: doc_report, format: xhtml, source: documents } ]
search: { enabled: true }
ai: { enabled: true }
build:
  artifacts: [ { kind: application_image, target: linux, compiler: gcc } ]
''')

_tmpl("spreadsheet", "Spreadsheet with formulas, graphs, reporting", '''
apiVersion: genapp/v2
kind: application
metadata: { name: @NAME@, category: office }
window: { title: "Sheets", theme: modern }
components:
  - { id: grid, ref: spreadsheet_editor, slot: main, config: { model: Model } }
  - { id: chart, ref: chart_view, slot: panel }
data:
  backend: sqlite
  path: /var/lib/lowl/@NAME@/
  schema:
    tables:
      sheets:
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: cells, type: blob }
sheet:
  name: Model
  ranges:
    Data: container.table("sheets")
  cells:
    B2: "=COUNT(Data[id])"
  recalc: auto
plugins:
  - { name: calc, kind: calculation }
  - { name: graph, kind: graph }
  - { name: report, kind: reporting }
publish:
  views: [ { name: summary, format: xslt, source: sheets } ]
build:
  artifacts: [ { kind: application_image, target: linux, compiler: gcc } ]
''')

_tmpl("pos_terminal", "Point of sale with cart, payment, inventory", '''
apiVersion: genapp/v2
kind: application
metadata: { name: @NAME@, category: commerce }
window: { title: "POS", width: 1024, height: 768, theme: modern }
components:
  - { id: products, ref: product_grid, slot: main }
  - { id: cart, ref: cart_view, slot: sidebar }
  - { id: pay, ref: payment_panel, slot: panel }
data:
  backend: sqlite
  path: /var/lib/lowl/@NAME@/
  schema:
    tables:
      products:
        controls: [products]
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: sku, type: text }
          - { name: price, type: money }
      sales:
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: total, type: money }
      sale_lines:
        controls: [cart]
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: sale_id, type: ref, references: sales.id }
          - { name: product_id, type: ref, references: products.id }
          - { name: qty, type: int }
plugins: [ { name: pos, kind: pos } ]
security: { require_auth: true }
build:
  artifacts: [ { kind: application_image, target: linux, compiler: gcc } ]
''')

_tmpl("book_reader", "Book reader with library + annotations", '''
apiVersion: genapp/v2
kind: application
metadata: { name: @NAME@, category: reading }
window: { title: "Reader", width: 900, height: 700, theme: minimal }
components:
  - { id: library, ref: library_view, slot: sidebar }
  - { id: reader, ref: book_reader, slot: main }
  - { id: notes, ref: annotation_panel, slot: panel }
data:
  backend: mapdb
  path: /var/lib/lowl/@NAME@/
  schema:
    tables:
      books:
        current: { key: "session://current/book_id", set_by: library.select }
        controls: [library]
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: title, type: text }
          - { name: content, type: blob, controls: [reader.record] }
      annotations:
        controls: [notes]
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: book_id, type: ref, references: books.id }
          - { name: note, type: text }
build:
  artifacts: [ { kind: application_image, target: linux, compiler: gcc } ]
''')

_tmpl("guardline_auto", "Car insurance — FNOL wizard, quoting, OCR verify, desk projection", '''
apiVersion: genapp/v2
kind: application
metadata: { name: @NAME@, category: insurance, version: 2.1.0 }
window: { title: "Guardline Agent", theme: modern, accent_color: "#0B5FA5" }
layout:
  toolbar:
    style: ribbon
    groups:
      - name: claim
        items:
          - { id: fnol, icon: note_add, action: "flow:fnol.open" }
          - { id: quote, icon: calculate, action: "plugin:quote.evaluate" }
          - { id: desk, icon: tv, action: "display:desk.toggle" }
components:
  - { id: claims_grid, ref: table_view, slot: main }
  - { id: docs, ref: list_view, slot: sidebar }
  - { id: quote, ref: quote_panel, slot: panel }
  - { id: checks, ref: verify_panel, slot: panel }
  - { id: photos, ref: camera_capture, slot: dialog, config: { device: damage_cam, min: 4 } }
  - { id: policy_form, ref: form_view, slot: dialog, config: { form: policy_lookup } }
  - { id: incident_form, ref: form_view, slot: dialog, config: { form: incident_detail } }
  - { id: quote_form, ref: form_view, slot: dialog, config: { form: quote_inputs } }
  - { id: review_form, ref: form_view, slot: dialog, config: { form: review_submit } }
requires:
  device.camera: {}
  ai.ocr: { optional: true, fallback: manual_entry }
  display.multi: { optional: true, fallback: single_surface }
flows:
  - name: fnol
    kind: wizard
    state_table: flow_state
    steps:
      - { id: policy, form: policy_lookup }
      - { id: incident, form: incident_detail }
      - { id: photos, component: photos }
      - { id: review, form: review_submit, review: true }
    on_complete: "plugin:claims.file"
forms:
  - name: policy_lookup
    table: policies
    mode: update
    key: "session://current/policy_id"
    fields:
      policy_no: { type: text, required: true, mask: "AA-#######" }
      vin: { type: text, required: true, pattern: "^[A-HJ-NPR-Z0-9]{17}$" }
  - name: quote_inputs
    table: policies
    mode: update
    key: "session://current/policy_id"
    on_commit: "script:quote_commit"
    fields:
      base_rate: { type: money, required: true, min: 0 }
      territory_factor: { type: real, default: 1.0 }
      driver_factor: { type: real, default: 1.0 }
      claims_3y: { type: int, default: 0 }
  - name: incident_detail
    table: claims
    mode: insert
    fields:
      occurred_at: { type: datetime, required: true, max: "now()" }
      location: { type: text, required: true }
      injury: { type: bool, default: false }
      description: { type: memo, required: true }
      estimate: { type: money, min: 0 }
  - name: review_submit
    table: claims
    mode: update
    key: "session://current/claim_id"
    review: true
    fields:
      consent: { type: bool, required: true, label: "Customer confirms accuracy" }
devices:
  - { class: camera, id: damage_cam, transport: usb, purpose: damage }
  - { class: camera, id: doc_cam, transport: usb, purpose: documents }
  - { class: mic, id: customer_mic, transport: system, channel: customer }
verify:
  - { name: vin_ocr, channel: "ai://ocr(doc_cam)", field: "form://policy_lookup/vin",
      comparator: exact, policy: confirm, audit: true, controls: [checks] }
  - { name: spoken_location, channel: "ai://stt(customer_mic)", field: "form://incident_detail/location",
      comparator: fuzzy, tolerance: 0.85, policy: flag, auto_write: false, controls: [checks] }
data:
  backend: sqlite
  path: /var/lib/lowl/@NAME@/
  secondary: { enabled: true, driver: postgresql, uri: "postgres://claims.central/guardline", role: central }
  schema:
    tables:
      policies:
        current: { key: "session://current/policy_id", set_by: policy_form.commit }
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: policy_no, type: text, unique: true, required: true }
          - { name: vin, type: text, required: true }
          - { name: base_rate, type: money }
          - { name: territory_factor, type: real, default: 1.0 }
          - { name: driver_factor, type: real, default: 1.0 }
          - { name: claims_3y, type: int, default: 0 }
          - { name: premium, type: money, controls: [quote.premium] }
          - { name: risk_score, type: real, controls: [quote.risk] }
      claims:
        current: { key: "session://current/claim_id", set_by: claims_grid.select }
        controls: [claims_grid]
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: policy_id, type: ref, references: policies.id }
          - { name: status, type: enum, values: [draft, filed, assigned, closed], default: draft }
          - { name: occurred_at, type: datetime }
          - { name: location, type: text }
          - { name: injury, type: bool }
          - { name: description, type: memo }
          - { name: estimate, type: money }
          - { name: reserve, type: money }
          - { name: consent, type: bool }
      claim_docs:
        controls: [ { id: docs, filter: "claim_id = ${session://current/claim_id}" } ]
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: claim_id, type: ref, references: claims.id }
          - { name: kind, type: enum, values: [photo, police_report, medical, other], controls: [docs.label] }
          - { name: blob, type: blob, sealed: true }
      customers:
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: full_name, type: text }
          - { name: ssn, type: text, sealed: true }
      flow_state:
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: flow, type: text }
          - { name: step, type: text }
          - { name: answers, type: json }
  memory: { budget_bytes: 256MiB, cache_rows: 100000, eviction: lru }
sheet:
  name: Quote
  inputs:
    base_rate: "form://quote_inputs/base_rate"
    territory_factor: "form://quote_inputs/territory_factor"
    driver_factor: "form://quote_inputs/driver_factor"
    claims_3y: "form://quote_inputs/claims_3y"
  ranges:
    OpenClaims: container.query("SELECT * FROM claims WHERE status <> 'closed'")
  cells:
    B2: "=base_rate * territory_factor * driver_factor"
    B3: "=IF(claims_3y >= 2, B2 * 1.25, B2)"
    C2: "=AVG(OpenClaims[reserve])"
  computed_columns:
    policies.risk_score: "=IF(claims_3y >= 2, 1.5, 1.0) * territory_factor"
  recalc: on_commit
  server: { lower: auto, refresh: "*/15 * * * *" }
scripts:
  - name: quote_commit
    ext: .cx
    mode: aot
    inline: |
      from "lib:gen-container" import container
      from "lib:gen-sheet" import sheet
      def run(rec):
          container.write_policies(rec.id, { "premium": sheet.cell("Quote", "B3") })
plugins:
  - { name: quote, kind: calculation }
  - { name: claims, kind: generic, methods: [file, assign] }
  - { name: report, kind: reporting }
displays:
  profiles:
    desk: { output: hdmi-1, role: audience, distance_m: 1.2, size_in: 24 }
  projections:
    - { profile: desk, view: fnol/review, style: desk_review, filter: current_record_only, interactive: false }
publish:
  views:
    - { name: claim_receipt, format: xhtml, kind: receipt, source: claims, trigger: on_commit }
    - { name: declarations, format: xhtml, kind: form_print, source: policies }
    - { name: adjuster_report, format: xslt, source: OpenClaims }
sync:
  enabled: true
  provider: gen_sync
  endpoint: "https://claims.central/gen"
  mode: bidirectional
  conflict_resolution: policy
  policy: { claims: append_only, policies: server_wins }
  outbox: true
security:
  require_auth: true
  auth: { provider: oidc, roles: [agent, adjuster, admin] }
  encryption: { at_rest: true, in_transit: true, cipher_component: genetic_cipher }
  audit: { enabled: true, append_only: true, sink: audit_log }
  privacy: { consent_field: "form://review_submit/consent", retention: "P7Y", redact_on_projection: true }
ai:
  enabled: true
  provider: hybrid
  capabilities: [ocr, stt, compare]
  channels:
    customer: { source: "device://mic/customer_mic", capability: stt, on_device: true }
search: { enabled: true, sources: [claims, policies] }
build:
  artifacts:
    - { kind: application_image, target: windows, compiler: msvc, link: static, scripts: hybrid }
    - { kind: cppux_backend, host: cppux/v2, serve: gen_webserver }
''')

_tmpl("meridian_lending", "Lending — origination, DTI/LTV/PMT underwriting, OCR verify, e-sign", '''
apiVersion: genapp/v2
kind: application
metadata: { name: @NAME@, category: finance, version: 3.0.0 }
window: { title: "Meridian Origination", theme: modern }
layout:
  toolbar:
    style: ribbon
    groups:
      - name: loan
        items:
          - { id: new, icon: note_add, action: "flow:application.open" }
          - { id: underwrite, icon: calculate, action: "sheet:Underwrite.recalc" }
          - { id: decide, icon: gavel, action: "plugin:decision.run" }
components:
  - { id: apps_grid, ref: table_view, slot: main }
  - { id: uw, ref: underwriting_panel, slot: panel }
  - { id: checks, ref: verify_panel, slot: panel }
  - { id: sign, ref: signature_pad, slot: dialog }
  - { id: borrower_form, ref: form_view, slot: dialog, config: { form: borrower } }
  - { id: loan_form, ref: form_view, slot: dialog, config: { form: loan_terms } }
  - { id: income_form, ref: form_view, slot: dialog, config: { form: income } }
  - { id: assets_form, ref: form_view, slot: dialog, config: { form: assets_debts } }
  - { id: disclose_form, ref: form_view, slot: dialog, config: { form: disclosures } }
requires:
  device.scanner: {}
  device.signature: {}
  ai.ocr: { optional: true, fallback: manual_entry }
flows:
  - name: application
    kind: wizard
    state_table: flow_state
    steps:
      - { id: borrower, form: borrower }
      - { id: loan, form: loan_terms }
      - { id: income, form: income }
      - { id: assets, form: assets_debts }
      - { id: disclose, form: disclosures, review: true }
    on_complete: "plugin:decision.queue"
forms:
  - name: borrower
    table: applicants
    mode: insert
    fields:
      full_name: { type: text, required: true }
      ssn: { type: text, required: true, sealed: true, mask: "###-##-####" }
      dob: { type: date, required: true }
  - name: loan_terms
    table: applications
    mode: insert
    fields:
      amount: { type: money, required: true, min: 1000 }
      term_years: { type: int, required: true, min: 1, max: 40 }
      rate: { type: decimal, required: true, precision: 4 }
      appraisal: { type: money, required: true }
      product: { type: combo, source: { query: "SELECT id,name FROM products WHERE active=1" } }
  - name: income
    table: income_docs
    mode: insert
    fields:
      self_employed: { type: bool, default: false }
      monthly_gross: { type: money, required: true }
      paystub: { type: photo, purpose: income_doc }
  - name: assets_debts
    table: debts
    mode: insert
    fields:
      monthly_debt: { type: money, required: true }
      assets: { type: money, required: true }
  - name: disclosures
    table: applications
    mode: update
    key: "session://current/application_id"
    review: true
    fields:
      consent: { type: bool, required: true }
      signature: { type: signature, purpose: e_sign }
devices:
  - { class: scanner, id: doc_scan, transport: usb, purpose: documents }
  - { class: signature, bind: "form://disclosures/signature", transport: hid }
verify:
  - { name: income_ocr, channel: "ai://ocr(doc_scan)", field: "form://income/monthly_gross",
      comparator: fuzzy, tolerance: 0.90, policy: confirm, audit: true, controls: [checks] }
data:
  backend: sqlite
  path: /var/lib/lowl/@NAME@/
  secondary: { enabled: true, driver: postgresql, uri: "postgres://uw.central/meridian", role: central }
  schema:
    tables:
      applicants:
        current: { key: "session://current/applicant_id", set_by: borrower_form.commit }
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: full_name, type: text, required: true }
          - { name: ssn, type: text, sealed: true }
          - { name: dob, type: date }
      applications:
        current: { key: "session://current/application_id", set_by: apps_grid.select }
        controls: [apps_grid]
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: applicant_id, type: ref, references: applicants.id }
          - { name: amount, type: money }
          - { name: term_years, type: int }
          - { name: rate, type: decimal }
          - { name: appraisal, type: money }
          - { name: status, type: enum, values: [draft, submitted, uw, approved, denied], default: draft }
          - { name: dti, type: real }
          - { name: ltv, type: real }
          - { name: consent, type: bool }
          - { name: signature, type: blob, sealed: true, controls: [sign] }
      income_docs:
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: application_id, type: ref, references: applications.id }
          - { name: self_employed, type: bool }
          - { name: monthly_gross, type: money }
          - { name: paystub, type: blob, sealed: true }
      debts:
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: application_id, type: ref, references: applications.id }
          - { name: monthly_debt, type: money }
          - { name: assets, type: money }
      products:
        columns: [ { name: id, type: uuid, primary_key: true }, { name: name, type: text },
                   { name: active, type: bool, default: true } ]
      flow_state:
        columns: [ { name: id, type: uuid, primary_key: true }, { name: flow, type: text },
                   { name: step, type: text }, { name: answers, type: json } ]
  advisor: { enabled: true, mode: auto }
sheet:
  name: Underwrite
  inputs:
    amount: "form://loan_terms/amount"
    term_years: "form://loan_terms/term_years"
    rate: "form://loan_terms/rate"
    appraisal: "form://loan_terms/appraisal"
    monthly_debt: "form://assets_debts/monthly_debt"
    monthly_gross: "form://income/monthly_gross"
  ranges:
    InUW: container.query("SELECT * FROM applications WHERE status='uw'")
  cells:
    B2: { formula: "=PMT(rate/12, term_years*12, -amount)", controls: [uw.payment] }
    B3: { formula: "=(B2 + monthly_debt) / monthly_gross", controls: [uw.dti] }
    B4: { formula: "=amount / appraisal", controls: [uw.ltv] }
    B5: { formula: "=IF(AND(B3 <= 0.43, B4 <= 0.80), 'QUALIFY', 'REVIEW')", controls: [uw.verdict] }
  computed_columns:
    applications.dti: "=B3"
    applications.ltv: "=B4"
  functions: [SUM, AVG, IF, AND, OR, PMT, ABS, ROUND]
  recalc: on_commit
  server: { lower: procedures, refresh: "0 2 * * *" }
plugins:
  - { name: decision, kind: generic, methods: [queue, run, explain] }
  - { name: report, kind: reporting }
publish:
  views:
    - { name: loan_estimate, format: xhtml, kind: form_print, source: applications }
    - { name: disclosures, format: xhtml, kind: form_print, source: applications, trigger: on_commit }
    - { name: decision_letter, format: xslt, source: applications }
sync:
  enabled: true
  provider: gen_sync
  endpoint: "https://uw.central/gen"
  mode: bidirectional
  conflict_resolution: policy
  policy: { applications: server_wins, income_docs: append_only }
  outbox: true
security:
  require_auth: true
  auth: { provider: oidc, roles: [officer, underwriter, admin] }
  document: { copy: audit, paste: allow, print: audit, watermark: true }
  encryption: { at_rest: true, in_transit: true, cipher_component: genetic_cipher }
  audit: { enabled: true, append_only: true, sink: audit_log }
  privacy: { consent_field: "form://disclosures/consent", retention: "P7Y", redact_on_projection: true }
ai: { enabled: true, provider: hybrid, capabilities: [ocr, compare] }
build:
  artifacts:
    - { kind: application_image, target: windows, compiler: msvc, scripts: hybrid }
    - { kind: cppux_backend, host: cppux/v2, serve: gen_webserver }
''')

_tmpl("harbor_realty", "Real estate — live CMA, MLS sync, flyers, office-TV gallery", '''
apiVersion: genapp/v2
kind: application
metadata: { name: @NAME@, category: realestate, version: 1.4.0 }
window: { title: "Harbor Realty", theme: modern, accent_color: "#1B6E5A" }
layout:
  toolbar:
    style: classic
    groups:
      - name: listing
        items:
          - { id: new, icon: add_home, action: "flow:listing_intake.open" }
          - { id: cma, icon: calculate, action: "sheet:CMA.recalc" }
          - { id: flyer, icon: print, action: "plugin:report.run_report" }
components:
  - { id: listings_grid, ref: grid_view, slot: main }
  - { id: cma, ref: cma_panel, slot: panel }
  - { id: cal, ref: calendar_view, slot: panel }
  - { id: map, ref: map_view, slot: dialog }
  - { id: photos, ref: camera_capture, slot: dialog, config: { device: listing_cam, min: 6 } }
  - { id: property_form, ref: form_view, slot: dialog, config: { form: property } }
  - { id: rooms_form, ref: form_view, slot: dialog, config: { form: rooms } }
  - { id: pricing_form, ref: form_view, slot: dialog, config: { form: pricing } }
requires:
  device.camera: { optional: true, fallback: file_picker }
  device.laser_measure: { optional: true, fallback: manual_entry }
  display.multi: { optional: true, fallback: single_surface }
flows:
  - name: listing_intake
    kind: wizard
    state_table: flow_state
    steps:
      - { id: property, form: property }
      - { id: rooms, form: rooms }
      - { id: photos, component: photos }
      - { id: pricing, form: pricing, review: true }
    on_complete: "plugin:mls.push"
forms:
  - name: property
    table: listings
    mode: insert
    fields:
      address: { type: text, required: true }
      city: { type: text, required: true }
      beds: { type: int, min: 0, max: 20 }
      baths: { type: decimal, precision: 1, min: 0 }
      sqft: { type: int, min: 100 }
      list_price: { type: money, required: true }
      status: { type: radio, options: [draft, active, pending, sold], default: draft }
  - name: rooms
    table: rooms
    mode: insert
    fields:
      name: { type: text, required: true }
      length: { type: measure, unit: m, bind: "device://laser_measure/distance", manual_override: true }
      width: { type: measure, unit: m, bind: "device://laser_measure/distance", manual_override: true }
      area: { type: computed, expr: "=length * width" }
  - name: pricing
    table: listings
    mode: update
    key: "session://current/listing_id"
    review: true
    fields:
      list_price: { type: money, required: true }
devices:
  - { class: camera, id: listing_cam, transport: usb, purpose: photos }
  - { class: laser_measure, transport: ble, sample_hz: 2 }
data:
  backend: sqlite
  path: /var/lib/lowl/@NAME@/
  schema:
    tables:
      listings:
        current: { key: "session://current/listing_id", set_by: listings_grid.select }
        controls: [listings_grid, { id: map, filter: "status='active'" }]
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: address, type: text, required: true }
          - { name: city, type: text }
          - { name: beds, type: int }
          - { name: baths, type: decimal }
          - { name: sqft, type: int }
          - { name: list_price, type: money }
          - { name: status, type: enum, values: [draft, active, pending, sold] }
          - { name: lat, type: real }
          - { name: lon, type: real }
      rooms:
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: listing_id, type: ref, references: listings.id }
          - { name: name, type: text }
          - { name: length, type: measure, unit: m }
          - { name: width, type: measure, unit: m }
      comps:
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: address, type: text }
          - { name: beds, type: int }
          - { name: baths, type: decimal }
          - { name: sqft, type: int }
          - { name: sold_price, type: money }
          - { name: sold_at, type: date }
          - { name: distance_km, type: real }
      showings:
        controls: [cal]
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: listing_id, type: ref, references: listings.id }
          - { name: client_id, type: ref, references: clients.id }
          - { name: at, type: datetime }
      clients:
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: full_name, type: text }
          - { name: email, type: text }
          - { name: phone, type: text, sealed: true }
      flow_state:
        columns: [ { name: id, type: uuid, primary_key: true }, { name: flow, type: text },
                   { name: step, type: text }, { name: answers, type: json } ]
sheet:
  name: CMA
  inputs:
    sqft: "form://property/sqft"
    beds: "form://property/beds"
  ranges:
    Comps: container.table("comps")
    Nearby: Comps.where("distance_km <= 3 AND sold_at >= TODAY() - 180")
    Similar:
      query: Nearby.where("beds = ${beds} AND ABS(sqft - ${sqft}) <= 300")
      controls: [cma.comps]
  cells:
    B2: "=AVG(Similar[sold_price] / Similar[sqft])"
    B3: { formula: "=B2 * sqft", controls: [cma.suggested] }
    B4: "=B3 * 0.97"
    B5: "=B3 * 1.03"
    C2: { formula: "=COUNT(Similar[id])", controls: [cma.compcount] }
  recalc: auto
plugins:
  - { name: mls, kind: sync, methods: [push, pull] }
  - { name: report, kind: reporting }
publish:
  views:
    - { name: flyer, format: xhtml, kind: form_print, source: listings, template: templates/flyer.xhtml }
    - { name: portal_page, format: html, source: listings, trigger: on_commit }
    - { name: signin_sheet, format: xhtml, kind: form_print, source: showings }
displays:
  profiles:
    office_tv: { output: hdmi-1, role: audience, distance_m: 3, size_in: 43 }
  projections:
    - { profile: office_tv, view: listings/gallery, style: tv_large, filter: "status='active'", interactive: false }
sync:
  enabled: true
  provider: rest
  endpoint: "https://mls.example/api"
  mode: bidirectional
  conflict_resolution: policy
  policy: { comps: server_wins, listings: client_wins }
  schedule: "*/30 * * * *"
security:
  require_auth: true
  auth: { provider: local, roles: [agent, broker] }
  encryption: { at_rest: true, cipher_component: genetic_cipher }
  privacy: { redact_on_projection: true }
search: { enabled: true, fuzzy: true, sources: [listings] }
build:
  artifacts:
    - { kind: application_image, target: macos, compiler: clang, package: app_bundle }
    - { kind: cppux_backend, host: cppux/v2, serve: gen_webserver }
    - { kind: web_component }
''')

_tmpl("quickbite_kiosk", "Restaurant kiosk — menu/cart/POS, sheet totals, kitchen projection", '''
apiVersion: genapp/v2
kind: application
metadata: { name: @NAME@, category: foodservice, version: 2.0.0 }
window: { title: "QuickBite", width: 1080, height: 1920, resizable: false, theme: dark }
layout:
  toolbar:
    style: minimal
    groups:
      - name: order
        items:
          - { id: start, icon: restaurant, action: "flow:order.open" }
          - { id: pay, icon: payment, action: "plugin:pos.take_payment",
              enabled_when: "sheet://Order!B2 > 0" }
components:
  - { id: menu, ref: product_grid, slot: main }
  - { id: cart, ref: cart_view, slot: sidebar }
  - { id: totals, ref: order_totals, slot: panel }
  - { id: pay, ref: payment_panel, slot: dialog }
  - { id: receipt, ref: receipt_view, slot: dialog }
  - { id: mode_form, ref: form_view, slot: dialog, config: { form: dine_mode } }
  - { id: mod_form, ref: form_view, slot: dialog, config: { form: modifiers } }
requires:
  device.card_reader: {}
  device.barcode_scanner: { optional: true, fallback: manual_entry }
  display.multi: { optional: true, fallback: single_surface }
flows:
  - name: order
    kind: pipeline
    state_table: flow_state
    steps:
      - { id: mode, form: dine_mode }
      - { id: browse, component: menu }
      - { id: customize, form: modifiers }
      - { id: pay, component: pay }
      - { id: receipt, component: receipt, review: true }
    on_complete: "plugin:pos.close_sale"
forms:
  - name: dine_mode
    table: orders
    mode: insert
    fields:
      mode: { type: radio, options: [dine_in, take_out], required: true }
  - name: modifiers
    table: order_lines
    mode: insert
    fields:
      item: { type: ref, references: menu_items.id, readonly: true }
      size: { type: radio, options: [small, medium, large], default: medium }
      extras: { type: check_group, column: modifiers,
                source: { query: "SELECT id,name,price FROM modifiers WHERE item_id=${form://modifiers/item}",
                          params: { item: "form://modifiers/item" }, refresh_on: [item] } }
      no_allergens: { type: check_group, store: false, options: [no_nuts, no_dairy, no_gluten] }
      qty: { type: int, min: 1, max: 20, default: 1 }
devices:
  - { class: card_reader, id: terminal, transport: hid, bind: "component://pay/token" }
  - { class: barcode_scanner, id: loyalty, transport: hid, purpose: loyalty }
data:
  backend: sqlite
  path: /var/lib/lowl/@NAME@/
  secondary: { enabled: true, driver: postgresql, uri: "postgres://store.central/quickbite", role: central }
  schema:
    tables:
      menu_items:
        controls: [ { id: menu, filter: "available=1" } ]
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: name, type: text, required: true, controls: [menu.label] }
          - { name: category, type: text }
          - { name: price, type: money, required: true }
          - { name: tax_class, type: enum, values: [food, beverage, alcohol], default: food }
          - { name: available, type: bool, default: true }
      orders:
        current: { key: "flow://order/current_id", set_by: mode_form.commit }
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: mode, type: enum, values: [dine_in, take_out] }
          - { name: status, type: enum, values: [open, paid, fired, done], default: open }
          - { name: created_at, type: datetime, default: "now()" }
      order_lines:
        controls: [ { id: cart, filter: "order_id = ${flow://order/current_id}" } ]
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: order_id, type: ref, references: orders.id }
          - { name: item_id, type: ref, references: menu_items.id }
          - { name: qty, type: int, default: 1 }
          - { name: unit_price, type: money }
          - { name: modifiers, type: json }
      payments:
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: order_id, type: ref, references: orders.id }
          - { name: token, type: text, sealed: true }
          - { name: amount, type: money }
          - { name: kind, type: enum, values: [card, cash, loyalty] }
      modifiers:
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: item_id, type: ref, references: menu_items.id }
          - { name: name, type: text }
          - { name: price, type: money }
      flow_state:
        columns: [ { name: id, type: uuid, primary_key: true }, { name: flow, type: text },
                   { name: step, type: text }, { name: answers, type: json } ]
  memory: { budget_bytes: 128MiB, cache_rows: 50000, eviction: lru }
sheet:
  name: Order
  ranges:
    Lines: container.query("SELECT * FROM order_lines WHERE order_id = ${flow://order/current_id}")
  cells:
    B2: { formula: "=SUM(Lines[unit_price] * Lines[qty])", controls: [totals.subtotal] }
    B3: { formula: "=SUMIF(Lines[tax_class],'food',Lines[unit_price]) * 0.07", controls: [totals.tax] }
    B4: "=B2 + B3"
    B5: { formula: "=IF(B2 >= 25, B2 * 0.10, 0)", controls: [totals.discount] }
    B6: { formula: "=B4 - B5", controls: [totals.due, pay.amount] }
  recalc: auto
plugins:
  - { name: pos, kind: pos, methods: [open_sale, add_item, take_payment, close_sale] }
  - { name: report, kind: reporting }
displays:
  profiles:
    kitchen: { output: hdmi-1, role: audience, distance_m: 2, size_in: 32 }
  projections:
    - { profile: kitchen, view: orders/queue, style: kitchen_large,
        filter: "status='paid' OR status='fired'", interactive: false }
publish:
  views:
    - { name: receipt, format: xhtml, kind: receipt, source: orders, trigger: on_commit }
    - { name: kitchen_ticket, format: xhtml, kind: label, source: order_lines, trigger: on_commit }
    - { name: sales_eod, format: csv, kind: export, source: orders, trigger: schedule, schedule: "0 23 * * *" }
sync:
  enabled: true
  provider: gen_sync
  endpoint: "https://store.central/gen"
  mode: bidirectional
  conflict_resolution: policy
  policy: { orders: append_only, menu_items: server_wins }
  outbox: true
security:
  require_auth: false
  document: { copy: deny, cut: deny, paste: deny, print: allow }
  encryption: { at_rest: true, in_transit: true, cipher_component: genetic_cipher }
  audit: { enabled: true, append_only: true, sink: audit_log }
stream: { enabled: true, port: 9091, protocol: cppux/v2, compression: zstd }
build:
  artifacts:
    - { kind: application_image, target: linux, compiler: gcc, link: static, scripts: aot, package: appliance }
    - { kind: cppux_backend, host: cppux/v2, serve: gen_webserver }
''')


# ---------------------------------------------------------------------------
# 13. CLI commands
# ---------------------------------------------------------------------------

def _tools(args) -> Dict[str, Optional[str]]:
    return {"gdc": getattr(args, "gdc", None) or shutil.which("gen_data_component.py"),
            "gcgen": getattr(args, "gcgen", None) or shutil.which("gcgen"),
            "gen_desktop": getattr(args, "gen_desktop", None) or shutil.which("gen-desktop")}


def _prepare(args, spec_path: Path) -> Tuple[dict, Diag, Dict[str, Pack], Dict[str, dict]]:
    diag = Diag(strict=getattr(args, "strict", False))
    packs = load_packs(getattr(args, "pack_path", []) or [], diag)
    registry = merged_components(packs)
    spec = load_spec(spec_path, diag)
    validate_app(spec, diag, registry)
    return spec, diag, packs, registry


def cmd_build(args) -> int:
    spec_path = Path(args.definition)
    spec, diag, packs, registry = _prepare(args, spec_path)
    resolver = Resolver(spec, registry, diag)
    wiring = resolver.run()
    lineage, advisor = analyze_sheet(spec, diag)
    diag.raise_if_failed()
    name = (spec.get("metadata") or {}).get("name", "app")
    out = Path(args.out) if args.out else Path("gen") / name
    ctx = Ctx(spec, spec_path, out, diag, wiring, lineage, advisor, registry, packs,
              dry=args.dry_run, compile_=args.compile, tools=_tools(args), jobs=args.jobs)
    if args.artifact:
        arts = (spec.get("build") or {}).get("artifacts", [])
        spec.setdefault("build", {})["artifacts"] = [a for a in arts if a.get("kind") in args.artifact]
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
        spec, diag, packs, registry = _prepare(args, Path(d))
        Resolver(spec, registry, diag).run()
        analyze_sheet(spec, diag)
        diag.report(args.report)
        if diag.errors:
            rc = EXIT_VALIDATION
    return rc


def cmd_wires(args) -> int:
    spec, diag, packs, registry = _prepare(args, Path(args.definition))
    wiring = Resolver(spec, registry, diag).run()
    diag.raise_if_failed()
    if args.report == "json":
        print(json.dumps(wiring, indent=2))
        return EXIT_OK
    for tname, tw in wiring.get("tables", {}).items():
        cur = tw.get("current")
        print(f"table {tname}" + (f"  current={cur['key']} set_by={cur.get('set_by')}" if cur else ""))
        for r in tw.get("rowset", []):
            print(f"  rowset -> {r['control']}.{r['slot']}" + (f"  filter={r['filter']}" if r.get("filter") else ""))
        for cname, entries in tw.get("columns", {}).items():
            for e in entries:
                print(f"  {cname} -> {e['control']}.{e['slot']} [{e['access']}]")
    sh = wiring.get("sheet", {})
    for rname, r in sh.get("ranges", {}).items():
        print(f"sheet range {rname} -> {r['control']}.{r['slot']}")
    for cell, entries in sh.get("cells", {}).items():
        for e in entries:
            print(f"sheet cell {cell} -> {e['control']}.{e['slot']}")
    return EXIT_OK


def cmd_template(args) -> int:
    diag = Diag()
    packs = load_packs(args.pack_path or [], diag)
    apps = merged_apps(packs)
    if args.list:
        print("available application templates:")
        for k in sorted(apps):
            print(f"  {k:20s} [{apps[k].get('pack','core')}] {apps[k].get('summary','')}")
        return EXIT_OK
    kind = args.kind
    if kind not in apps:
        raise Fail(EXIT_USAGE, f"A090: unknown template '{kind}' (have: {', '.join(sorted(apps))})")
    dest = Path(args.output)
    if dest.exists() and not args.force:
        raise Fail(EXIT_USAGE, f"A091: {dest} exists; pass --force")
    entry = apps[kind]
    name = args.name or kind
    body = None
    if entry.get("cxx"):
        if execute_template_cxx(_tools(args), entry["cxx"], dest, name, diag, dry=False):
            print(f"template '{kind}' (cxx) -> {dest}")
            return EXIT_OK
    if entry.get("yaml"):
        body = Path(entry["yaml"]).read_text(encoding="utf-8")
    elif entry.get("embedded"):
        body = entry["embedded"]["yaml"]
    if body is None:
        raise Fail(EXIT_DEPENDENCY, "A204: no cxx processor and no embedded fallback")
    body = body.replace("@NAME@", name).strip() + "\n"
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
        rows.append({"ref": name, "category": c.get("category"), "kind": c.get("kind"),
                     "pack": c.get("pack", "core"),
                     "slots": list((c.get("slots") or {}).keys()),
                     "methods": c.get("methods", [])})
    if args.report == "json":
        print(json.dumps(rows, indent=2))
    else:
        for r in rows:
            print(f"  {r['ref']:22s} {r['category']:12s} {r['kind']:7s} [{r['pack']}] "
                  f"slots={','.join(r['slots']) or '-'}")
    return EXIT_OK


def cmd_icons(args) -> int:
    for n in sorted(ICONS):
        if args.search and args.search.lower() not in n:
            continue
        print(f"  {n:28s} {ICONS[n]}")
    return EXIT_OK


def cmd_schema(args) -> int:
    example = {
        "apiVersion": SCHEMA, "kind": "application",
        "metadata": {"name": "example", "version": "1.0.0", "category": "productivity"},
        "window": {"title": "Example", "width": 1280, "height": 800, "theme": "modern"},
        "layout": {"toolbar": {"style": "ribbon", "groups": []}, "sidebar": {}, "statusbar": {}},
        "packs": [{"id": "core", "version": "^2"}],
        "requires": {"device.camera": {"optional": True, "fallback": "file_picker"}},
        "components": [{"id": "view", "ref": "table_view", "slot": "main"}],
        "data": {"backend": "sqlite", "schema": {"tables": {}}},
        "plugins": [], "scripts": [], "forms": [], "flows": [], "devices": [], "verify": [],
        "displays": {"profiles": {}, "projections": []},
        "sheet": {"name": "Model", "inputs": {}, "ranges": {}, "cells": {}, "recalc": "on_commit"},
        "publish": {"views": []}, "live": {}, "security": {}, "search": {}, "ai": {},
        "sync": {}, "stream": {},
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
            loc = str(p.path) if p.path else "embedded"
            print(f"  {p.id:20s} {p.version:10s} {loc}  provides={','.join(p.provides)}")
        return EXIT_OK
    if args.pack_cmd == "show":
        packs = load_packs(args.pack_path or [], diag)
        p = packs.get(args.id)
        if not p:
            raise Fail(EXIT_PACK, f"A101: pack '{args.id}' not found")
        print(yaml.safe_dump({"id": p.id, "version": p.version, "manifest": p.manifest,
                              "components": list(p.components), "features": list(p.features),
                              "apps": list(p.apps)}, sort_keys=False))
        return EXIT_OK
    if args.pack_cmd == "verify":
        path = Path(args.path)
        mf = path / "pack.yaml"
        if not mf.is_file():
            raise Fail(EXIT_PACK, f"A104: {mf} not found")
        manifest = yaml.safe_load(mf.read_text()) or {}
        if manifest.get("abi") != PACK_SCHEMA:
            diag.error("A104", f"abi must be {PACK_SCHEMA}")
        for cd in (path / "components").glob("*/component.cxx") if (path / "components").is_dir() else []:
            gd = shutil.which("gen-desktop")
            if gd:
                subprocess.run([gd, "cxx", "check", str(cd)])
            else:
                diag.warn("A204", f"cxx processor missing; skipped check {cd}")
        diag.report("text")
        return EXIT_VALIDATION if diag.errors else EXIT_OK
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
    raise Fail(EXIT_USAGE, "pack: list|show|verify|install")


def cmd_cxx(args) -> int:
    gd = shutil.which("gen-desktop") or args.gen_desktop
    if not gd:
        raise Fail(EXIT_DEPENDENCY, "A204: cxx processor (gen-desktop) not found")
    if args.cxx_cmd == "check":
        return subprocess.run([gd, "cxx", "check", args.file]).returncode
    cmd = [gd, "cxx", "compile", args.file, "--mode", args.mode]
    if args.output:
        cmd += ["-o", args.output]
    return subprocess.run(cmd).returncode


# ---------------------------------------------------------------------------
# 14. Argument parsing
# ---------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="gen_application.py",
                                description="Application factory (genapp/v2)")
    p.add_argument("--version", action="version", version=f"gen_application {VERSION} ({SCHEMA})")
    sub = p.add_subparsers(dest="command", required=True)

    def common(sp, strict=True):
        sp.add_argument("--pack-path", action="append", default=[])
        sp.add_argument("--report", choices=["text", "json"], default="text")
        if strict:
            sp.add_argument("--strict", action="store_true")

    b = sub.add_parser("build", help="validate, emit, optionally compile")
    b.add_argument("definition")
    b.add_argument("-o", "--out")
    b.add_argument("--dry-run", action="store_true")
    b.add_argument("--compile", action="store_true")
    b.add_argument("--artifact", action="append")
    b.add_argument("--target", choices=sorted(TARGETS))
    b.add_argument("--compiler", choices=sorted(COMPILERS))
    b.add_argument("--configuration", default="Release")
    b.add_argument("--gdc")
    b.add_argument("--gcgen")
    b.add_argument("--gen-desktop", dest="gen_desktop")
    b.add_argument("--jobs", type=int, default=os.cpu_count() or 2)
    b.add_argument("--no-cache", action="store_true")
    common(b)
    b.set_defaults(fn=cmd_build)

    l = sub.add_parser("lint", help="validate only")
    l.add_argument("definitions", nargs="+")
    l.add_argument("--artifact")
    common(l)
    l.set_defaults(fn=cmd_lint)

    w = sub.add_parser("wires", help="print the wiring diagram")
    w.add_argument("definition")
    common(w, strict=False)
    w.set_defaults(fn=cmd_wires)

    t = sub.add_parser("template", help="list or emit a starter definition")
    t.add_argument("--kind")
    t.add_argument("--pack")
    t.add_argument("--name")
    t.add_argument("-o", "--output", default="application.yaml")
    t.add_argument("--list", action="store_true")
    t.add_argument("--force", action="store_true")
    t.add_argument("--gen-desktop", dest="gen_desktop")
    common(t, strict=False)
    t.set_defaults(fn=cmd_template)

    c = sub.add_parser("components", help="list the component registry")
    c.add_argument("--pack")
    c.add_argument("--category")
    common(c, strict=False)
    c.set_defaults(fn=cmd_components)

    i = sub.add_parser("icons", help="list the Material icon registry")
    i.add_argument("--search")
    i.set_defaults(fn=cmd_icons)

    s = sub.add_parser("schema", help="print the annotated schema")
    s.add_argument("--section")
    s.add_argument("--format", choices=["yaml", "json"], default="yaml")
    s.set_defaults(fn=cmd_schema)

    pk = sub.add_parser("pack", help="pack management")
    pk.add_argument("pack_cmd", choices=["list", "show", "verify", "install"])
    pk.add_argument("id", nargs="?")
    pk.add_argument("path", nargs="?")
    pk.add_argument("src", nargs="?")
    pk.add_argument("--force", action="store_true")
    common(pk, strict=False)
    pk.set_defaults(fn=cmd_pack)

    cx = sub.add_parser("cxx", help="standalone cxx tooling")
    cx.add_argument("cxx_cmd", choices=["compile", "check"])
    cx.add_argument("file")
    cx.add_argument("--mode", choices=["aot", "vm"], default="vm")
    cx.add_argument("-o", "--output")
    cx.add_argument("--gen-desktop", dest="gen_desktop")
    cx.set_defaults(fn=cmd_cxx)
    return p


def main(argv: Optional[List[str]] = None) -> int:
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
