#!/usr/bin/env python3
# =============================================================================
# gen_application.py — Application factory for connected desktop applications.
# By Anthony Matarazzo (c) 2026 · MIT · single file, stdlib + PyYAML.
#
# Reads one YAML application definition and manufactures:
#   • a gen_container data layer (via gen_data_component)
#   • one or more plugin components (data entry, POS, graphs, reporting, calc)
#   • a cppux application shell with a Material-icon toolbar bound to events
#   • inline .ps / .cx scripts (compiled to bytecode when a VM is present)
#   • publishing views (XHTML + XSLT/XSL transforms fed by gen_container)
#   • a live-data interface descriptor
#   • application + document security policy (copy/clip/paste guards)
#   • integrated search + AI (local service + cloud AI for the current dataset)
#   • a spreadsheet formula / set model
#   • a synchronization framework descriptor
#   • a cppux binary-stream presentation output (and a .ps VM web component)
#
# The storage API is ubiquitous: every feature reads/writes through the
# gen_container component generated from the same definition.
#
# Exit codes: 0 ok · 1 validation · 2 usage · 4 build/compile · 6 emit ·
#             10 missing dependency.
# =============================================================================

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

VERSION = "1.0.0"
SCHEMA_PREFIX = "genapp/v1"

EXIT_OK, EXIT_VALIDATION, EXIT_USAGE, EXIT_BUILD = 0, 1, 2, 4
EXIT_EMIT, EXIT_MISSING_DEP = 6, 10

try:
    import yaml
except ImportError:
    sys.stderr.write("E900: PyYAML is required. install: pip install pyyaml\n")
    sys.exit(EXIT_MISSING_DEP)


# ---------------------------------------------------------------------------
# 1. Diagnostics
# ---------------------------------------------------------------------------

class Fail(Exception):
    def __init__(self, code: int, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


class Diag:
    def __init__(self, strict: bool = False):
        self.strict = strict
        self.items: List[Tuple[str, str, str]] = []

    def error(self, code: str, msg: str):
        self.items.append(("error", code, msg))

    def warn(self, code: str, msg: str):
        self.items.append(("error" if self.strict else "warning", code, msg))

    def note(self, msg: str):
        self.items.append(("note", "----", msg))

    @property
    def errors(self) -> int:
        return sum(1 for s, _, _ in self.items if s == "error")

    def ok(self) -> bool:
        return self.errors == 0

    def render(self, as_json: bool = False):
        if as_json:
            print(json.dumps([{"severity": s, "code": c, "message": m}
                              for s, c, m in self.items if s != "note"], indent=2))
            return
        for sev, code, msg in self.items:
            if sev != "note":
                sys.stderr.write("%s %s: %s\n" % (sev, code, msg))


# ---------------------------------------------------------------------------
# 2. Utilities
# ---------------------------------------------------------------------------

_SIZE_RE = re.compile(r"^\s*([0-9]+(?:\.[0-9]+)?)\s*([KMGTP]?i?B?)\s*$", re.I)
_SIZE_MULT = {"": 1, "B": 1, "K": 1000, "KB": 1000, "KI": 1024, "KIB": 1024,
              "M": 1000**2, "MB": 1000**2, "MI": 1024**2, "MIB": 1024**2,
              "G": 1000**3, "GB": 1000**3, "GI": 1024**3, "GIB": 1024**3,
              "T": 1000**4, "TB": 1000**4, "TI": 1024**4, "TIB": 1024**4}


def parse_size(v: Any) -> int:
    if isinstance(v, int):
        return v
    if not isinstance(v, str):
        return 0
    m = _SIZE_RE.match(v)
    if not m:
        return 0
    mult = _SIZE_MULT.get(m.group(2).upper(), 1)
    return int(float(m.group(1)) * mult)


def sha256_text(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def read_yaml(p: Path) -> Dict:
    try:
        data = yaml.safe_load(p.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as e:
        raise Fail(EXIT_VALIDATION, "A001: cannot read %s: %s" % (p, e))
    if not isinstance(data, dict):
        raise Fail(EXIT_VALIDATION, "A002: %s must contain a YAML mapping" % p)
    return data


def write_yaml(p: Path, obj: Any):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(yaml.safe_dump(obj, sort_keys=False, default_flow_style=False,
                                allow_unicode=True, width=110), encoding="utf-8")


def write_json(p: Path, obj: Any):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, indent=2, default=str) + "\n", encoding="utf-8")


def write_text(p: Path, text: str):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


def deep_merge(base: Dict, overlay: Dict) -> Dict:
    out = dict(base or {})
    for k, v in (overlay or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = deep_merge(out[k], v)
        elif isinstance(v, list) and isinstance(out.get(k), list):
            out[k] = list(out[k]) + list(v)
        else:
            out[k] = v
    return out


# ---------------------------------------------------------------------------
# 3. Material icon registry
# ---------------------------------------------------------------------------
# A curated subset of Material Design icon names. Toolbar icons are validated
# against this set; unknown names warn (Material has thousands).

MATERIAL_ICONS = set("""
add remove delete done check close clear save open new edit undo redo
copy cut paste duplicate share download upload print preview refresh
search filter sort group list grid view_comfy view_list view_module
dashboard home menu more_vert more_horiz expand_more expand_less
chevron_left chevron_right chevron_up chevron_down arrow_back
arrow_forward arrow_upward arrow_downward first_page last_page
fullscreen fullscreen_exit settings tune build code terminal
folder folder_open file_copy description insert_drive_file note
note_add create_new_folder archive cloud cloud_upload cloud_download
cloud_sync cloud_done cloud_off sync sync_problem cached history
update schedule event event_available calendar_today date_range
alarm timer hourglass_empty hourglass_full person people group
account_circle face contact_page badge lock lock_open key security
shield verified_user admin_panel_settings visibility visibility_off
favorite favorite_border star star_border thumb_up thumb_down
bookmark bookmark_border flag label tag notifications notifications_active
chat chat_bubble message email send reply forward call phone
attach_file attachment link link_off image photo camera videocam
video_library movie play_arrow play_circle pause stop skip_next
skip_previous fast_forward fast_rewind volume_up volume_down
volume_off mic mic_off headset queue_music library_music equalizer
shopping_cart shopping_bag store storefront point_of_sale payments
credit_card account_balance receipt receipt_long request_quote
currency_exchange calculate functions data_object analytics
insights query_stats bar_chart pie_chart stacked_bar_chart
multiline_chart show_chart area_chart scatter_plot bubble_chart
schema table chart rows columns format_list_numbered format_list_bulleted
format_bold format_italic format_underlined format_align_left
format_align_center format_align_right format_align_justify
format_size format_color_text format_paint format_quote title
text_fields spellcheck translate language public globe map place
location_on navigation directions route traffic layers terrain
park restaurant local_cafe local_bar local_grocery_store
local_hospital local_library school menu_book auto_stories
bookmark_added collections collections_bookmark photo_library
crop rotate_left rotate_right flip tune brightness_6 contrast
palette brush draw gesture edit_note draw edit_note hand_drawn
task task_alt check_circle check_circle_outline cancel cancel_schedule_send
warning warning_amber error error_outline info info_outline help
help_outline question_mark lightbulb lightbulb_outline tips_and_updates
rocket_launch science psychology biotech health_and_safety ec
recycling compost energy_savings_leaf solar_power wind_power
water_drop air waves wb_sunny wb_cloudy raining snowing thunderstorm
psychology_alt smart_toy hub lan router wifi wifi_off bluetooth
bluetooth_connected signal_cellular_alt network_check speed
storage database database_add backup memory sd_card sim_card
sim_card_download usb usb_off developer_board integration_instructions
api extension widgets view_in_ar box boxes inventory inventory_2
category sell loyalty redeem card_giftcase workspace_premium
military_tech emoji_events trophy workspace_premium grade
school science biotech architecture engineering construction
handyman hardware build_circle plumbing electrical hvac
cleaning_services pest_control lawn_mower
""".split())


def icon_ok(name: str) -> bool:
    return str(name).lower() in MATERIAL_ICONS


# ---------------------------------------------------------------------------
# 4. Component registry (UI components gen_app knows how to compose)
# ---------------------------------------------------------------------------

COMPONENT_REGISTRY = {
    # layout
    "toolbar":       {"category": "layout",   "cpp": "toolbar",       "plugin": False},
    "sidebar":       {"category": "layout",   "cpp": "sidebar",       "plugin": False},
    "statusbar":     {"category": "layout",   "cpp": "statusbar",     "plugin": False},
    "tab_bar":       {"category": "layout",   "cpp": "tab_bar",       "plugin": False},
    "split_view":    {"category": "layout",   "cpp": "split_view",    "plugin": False},
    "panel":         {"category": "layout",   "cpp": "panel",         "plugin": False},
    "dialog":        {"category": "layout",   "cpp": "dialog",        "plugin": False},
    # editors
    "text_editor":         {"category": "editor",  "cpp": "text_editor",   "plugin": True},
    "code_editor":         {"category": "editor",  "cpp": "code_editor",   "plugin": True},
    "spreadsheet_editor":  {"category": "editor",  "cpp": "spreadsheet",   "plugin": True},
    "markdown_editor":     {"category": "editor",  "cpp": "markdown",      "plugin": True},
    "form_editor":         {"category": "editor",  "cpp": "form_editor",   "plugin": True},
    # views
    "list_view":     {"category": "view", "cpp": "list_view",    "plugin": True},
    "grid_view":     {"category": "view", "cpp": "grid_view",    "plugin": True},
    "table_view":    {"category": "view", "cpp": "table_view",   "plugin": True},
    "tree_view":     {"category": "view", "cpp": "tree_view",    "plugin": True},
    "calendar_view": {"category": "view", "cpp": "calendar",     "plugin": True},
    "timeline_view": {"category": "view", "cpp": "timeline",     "plugin": True},
    "kanban_view":   {"category": "view", "cpp": "kanban",       "plugin": True},
    # charts
    "chart_view":          {"category": "chart", "cpp": "chart_view",   "plugin": True},
    "graph_renderer":      {"category": "chart", "cpp": "graph",        "plugin": True},
    "presentation_view":   {"category": "chart", "cpp": "presentation", "plugin": True},
    "map_view":            {"category": "chart", "cpp": "map_view",     "plugin": True},
    "diagram_view":        {"category": "chart", "cpp": "diagram",      "plugin": True},
    # AI
    "ai_assistant":      {"category": "ai", "cpp": "ai_assistant", "plugin": True},
    "ai_suggestion_bar": {"category": "ai", "cpp": "ai_suggest",   "plugin": True},
    "ai_review_panel":   {"category": "ai", "cpp": "ai_review",    "plugin": True},
    # navigation
    "file_explorer":      {"category": "nav", "cpp": "file_explorer", "plugin": True},
    "search_panel":       {"category": "nav", "cpp": "search_panel",  "plugin": True},
    "version_history":    {"category": "nav", "cpp": "version_hist",  "plugin": True},
    # POS
    "pos_terminal":   {"category": "pos", "cpp": "pos_terminal", "plugin": True},
    "product_grid":   {"category": "pos", "cpp": "product_grid", "plugin": True},
    "cart_view":      {"category": "pos", "cpp": "cart_view",    "plugin": True},
    "payment_panel":  {"category": "pos", "cpp": "payment",      "plugin": True},
    "receipt_view":   {"category": "pos", "cpp": "receipt",      "plugin": True},
    "inventory_view": {"category": "pos", "cpp": "inventory",    "plugin": True},
    # reading
    "book_reader":       {"category": "reading", "cpp": "book_reader",  "plugin": True},
    "library_view":      {"category": "reading", "cpp": "library_view", "plugin": True},
    "annotation_panel":  {"category": "reading", "cpp": "annotation",   "plugin": True},
    # community
    "feed_view":      {"category": "community", "cpp": "feed_view",  "plugin": True},
    "chat_panel":     {"category": "community", "cpp": "chat_panel", "plugin": True},
    "event_calendar": {"category": "community", "cpp": "event_cal",  "plugin": True},
}

PLUGIN_KINDS = {
    "data_entry":   "source_component",
    "calculation":  "library_component",
    "spreadsheet":  "service_component",
    "graph":        "widget_component",
    "reporting":    "service_component",
    "pos":          "service_component",
    "data_set":     "source_component",
    "sync":         "service_component",
    "generic":      "library_component",
}


# ---------------------------------------------------------------------------
# 5. Context
# ---------------------------------------------------------------------------

@dataclass
class Ctx:
    spec: Dict
    spec_dir: Path
    out: Path
    args: Any
    diag: Diag
    dry: bool = False
    compile: bool = False
    gdc: str = "gen_data_component.py"
    gcgen: str = "gcgen.py"
    gen_desktop: str = "gen-desktop"
    manifest: Dict = field(default_factory=dict)


def run_tool(ctx: Ctx, cmd: List[str], cwd: Optional[Path] = None) -> int:
    print("  $ " + " ".join(str(c) for c in cmd))
    if ctx.dry:
        return 0
    proc = subprocess.run([str(c) for c in cmd], cwd=str(cwd) if cwd else None)
    return proc.returncode


# ---------------------------------------------------------------------------
# 6. Validation
# ---------------------------------------------------------------------------

VALID_CATEGORIES = {"office", "media", "productivity", "utility", "community",
                    "commerce", "reading", "creative", "information"}
VALID_BACKENDS = {"mapdb", "sqlite", "postgresql", "mysql", "memory",
                  "csv", "json", "xml", "yaml", "ini"}
VALID_OUTPUTS = {"glob_component", "cppux_plugin", "binary_stream", "web_component"}
VALID_TOOLBAR_STYLES = {"ribbon", "classic", "minimal", "adaptive"}
VALID_SIDEBAR_POSITIONS = {"left", "right"}
VALID_THEMES = {"modern", "classic", "minimal", "dark"}
VALID_PUBLISH_FORMATS = {"xhtml", "xslt", "json", "csv", "xml", "html"}
VALID_SCRIPT_EXTS = {".ps", ".cx", ".py", ".lowl"}


def validate_app(ctx: Ctx):
    spec = ctx.spec
    d = ctx.diag

    api = str(spec.get("apiVersion", ""))
    if not api.startswith(SCHEMA_PREFIX):
        d.error("A002", "apiVersion must be %s.x, got '%s'" % (SCHEMA_PREFIX, api))
    if spec.get("kind") != "application":
        d.error("A003", "kind must be 'application'")

    meta = spec.get("metadata") or {}
    name = str(meta.get("name", ""))
    if not re.fullmatch(r"[a-z][a-z0-9_]{0,63}", name):
        d.error("A010", "metadata.name must be [a-z][a-z0-9_], 1..64 chars")
    cat = str(meta.get("category", ""))
    if cat and cat not in VALID_CATEGORIES:
        d.warn("A011", "metadata.category '%s' is not a known category" % cat)

    # window
    win = spec.get("window") or {}
    theme = str(win.get("theme", "modern"))
    if theme not in VALID_THEMES:
        d.warn("A012", "window.theme '%s' unknown (using modern)" % theme)

    # layout / toolbar
    layout = spec.get("layout") or {}
    tb = layout.get("toolbar") or {}
    style = str(tb.get("style", "ribbon"))
    if style not in VALID_TOOLBAR_STYLES:
        d.warn("A013", "layout.toolbar.style '%s' unknown" % style)
    for gi, grp in enumerate(tb.get("groups") or []):
        if not grp.get("name"):
            d.error("A014", "toolbar.groups[%d] missing name" % gi)
        for ii, item in enumerate(grp.get("items") or []):
            it = item if isinstance(item, dict) else {"icon": item, "id": str(item)}
            icon = it.get("icon")
            if icon and not icon_ok(icon):
                d.warn("A015", "toolbar icon '%s' not in Material registry" % icon)
            act = it.get("action") or it.get("id") or ""
            if not act:
                d.warn("A016", "toolbar item %d in group '%s' has no action"
                       % (ii, grp.get("name")))

    sb = layout.get("sidebar") or {}
    if sb and sb.get("position", "left") not in VALID_SIDEBAR_POSITIONS:
        d.warn("A017", "sidebar.position must be left|right")

    # components
    comps = spec.get("components") or []
    if not comps:
        d.warn("A020", "no components defined; application has no functional blocks")
    for ci, comp in enumerate(comps):
        ref = comp.get("ref")
        if not ref:
            d.error("A021", "components[%d] missing ref" % ci)
            continue
        if ref not in COMPONENT_REGISTRY:
            d.warn("A022", "components[%d].ref '%s' not in registry" % (ci, ref))
        slot = comp.get("slot", "main")
        if slot not in {"main", "panel", "sidebar", "dialog", "embedded",
                        "toolbar", "statusbar", "sidebar_section"}:
            d.warn("A023", "components[%d].slot '%s' unknown" % (ci, slot))

    # data
    data = spec.get("data") or {}
    backend = str(data.get("backend", "mapdb"))
    if backend not in VALID_BACKENDS:
        d.error("A030", "data.backend '%s' must be one of %s"
                % (backend, ", ".join(sorted(VALID_BACKENDS))))
    schema = data.get("schema") or {}
    tables = schema.get("tables") or {}
    if isinstance(tables, dict):
        for tname, tdef in tables.items():
            cols = (tdef or {}).get("columns") or []
            if not cols:
                d.warn("A031", "table '%s' has no columns" % tname)
            pk = [c for c in cols if c.get("primary_key")]
            if not pk:
                d.warn("A032", "table '%s' has no primary_key column" % tname)

    # plugins
    for pi, plug in enumerate(spec.get("plugins") or []):
        kind = plug.get("kind", "generic")
        if kind not in PLUGIN_KINDS:
            d.warn("A040", "plugins[%d].kind '%s' unknown (using generic)" % (pi, kind))
        if not plug.get("name"):
            d.error("A041", "plugins[%d] missing name" % pi)

    # scripts
    for si, sc in enumerate(spec.get("scripts") or []):
        src = sc.get("source") or ""
        inline = sc.get("inline")
        if not src and not inline:
            d.error("A050", "scripts[%d] needs source or inline" % si)
        if src:
            ext = os.path.splitext(src)[1].lower()
            if ext not in VALID_SCRIPT_EXTS:
                d.warn("A051", "scripts[%d] source '%s' is not .ps/.cx/.py/.lowl"
                       % (si, src))

    # publish
    pub = spec.get("publish") or {}
    for vi, view in enumerate(pub.get("views") or []):
        fmt = str(view.get("format", "xhtml"))
        if fmt not in VALID_PUBLISH_FORMATS:
            d.warn("A060", "publish.views[%d].format '%s' unknown" % (vi, fmt))

    # build
    build = spec.get("build") or {}
    for o in build.get("output") or []:
        if o not in VALID_OUTPUTS:
            d.warn("A070", "build.output '%s' unknown" % o)


# ---------------------------------------------------------------------------
# 7. Data layer generation (gen_container via gen_data_component)
# ---------------------------------------------------------------------------

def emit_data_layer(ctx: Ctx):
    """Generate the gen_container data-layer component definition.

    This is the ubiquitous storage API. Every other feature reads and writes
    through this single component."""
    spec = ctx.spec
    meta = spec.get("metadata") or {}
    data = spec.get("data") or {}
    name = meta.get("name", "app")

    backend = data.get("backend", "mapdb")
    path = data.get("path", "/var/lib/lowl/%s/" % name)
    schema = data.get("schema") or {}
    tables = schema.get("tables") or {}
    mem = data.get("memory") or {}
    cloud = data.get("cloud_sync") or {}

    # Build sources: one per table (a gen_container query over mapdb/udb).
    sources = []
    for tname, tdef in (tables.items() if isinstance(tables, dict) else []):
        sources.append({
            "name": "rows_%s" % tname,
            "type": "sql",
            "backend": "primary",
            "sql": "SELECT * FROM %s" % tname,
            "params": [],
        })

    # Publish ABI: generic CRUD + named table accessors.
    methods = [
        {"name": "list_tables", "signature": "() -> object", "async": False},
        {"name": "query", "signature": "(string, object) -> object", "async": True},
        {"name": "execute", "signature": "(string, object) -> bool", "async": False},
    ]
    for tname in (tables.keys() if isinstance(tables, dict) else []):
        methods.append({
            "name": "read_%s" % tname,
            "signature": "(object) -> object", "async": True,
            "sources": ["rows_%s" % tname],
        })
        methods.append({
            "name": "write_%s" % tname,
            "signature": "(object) -> bool", "async": False,
            "update": {"backend": "primary",
                       "sql": "INSERT INTO %s VALUES (...)" % tname},
        })

    backends = [{"name": "primary", "driver": backend, "uri": path}]
    # Optional enterprise secondary backend
    secondary = data.get("secondary")
    if isinstance(secondary, dict) and secondary.get("enabled", False):
        backends.append({
            "name": "secondary",
            "driver": secondary.get("driver", "postgresql"),
            "uri": secondary.get("uri", ""),
            "credentials_env": secondary.get("credentials_env", {}),
        })

    mem_block = {
        "budget_bytes": parse_size(mem.get("budget_bytes", "128MiB")),
        "cache_rows": int(mem.get("cache_rows", 50000)),
        "eviction": mem.get("eviction", "lru"),
        "on_overflow": mem.get("on_overflow", "spill"),
    }

    deps = ["gencontainer", "cppux"]
    if backend == "mapdb":
        deps.insert(1, "mapdb")
    else:
        deps.insert(1, "universal_db")

    doc = {
        "metadata": {
            "name": "%s_data" % name,
            "version": str(meta.get("version", "1.0.0")),
            "kind": "service_component",
            "description": "gen_container data layer for %s (ubiquitous storage API)." % name,
        },
        "memory": mem_block,
        "backends": backends,
        "sources": sources,
        "transforms": [
            {"name": "table_json", "inputs": ["rows"],
             "output_format": "json",
             "template": "{ \"rows\": {{rows}} }"},
        ],
        "publish": {"abi": {"methods": methods}},
        "build": {
            "target": (spec.get("build") or {}).get("target", "linux"),
            "compiler": (spec.get("build") or {}).get("compiler", "gcc"),
            "configuration": (spec.get("build") or {}).get("configuration", "Release"),
            "output_type": "shared",
            "cppux_version": 1,
            "dependencies": deps,
        },
    }

    # Record cloud sync as metadata for the sync framework, not in the ABI.
    if cloud.get("enabled"):
        doc["metadata"]["description"] += " Cloud sync: %s." % cloud.get("provider", "s3")

    dest = ctx.out / "data" / ("%s_data.yaml" % name)
    write_yaml(dest, doc)
    ctx.diag.note("data layer -> %s" % dest)
    ctx.manifest["data_layer"] = str(dest)
    return dest


# ---------------------------------------------------------------------------
# 8. Plugin component generation (multiple plugin types)
# ---------------------------------------------------------------------------

def emit_plugins(ctx: Ctx):
    """Generate one gen_data_component definition per declared plugin.

    Plugin kinds: data_entry, calculation, spreadsheet, graph, reporting,
    pos, data_set, sync, generic."""
    spec = ctx.spec
    meta = spec.get("metadata") or {}
    build = spec.get("build") or {}
    app_name = meta.get("name", "app")
    plugins = spec.get("plugins") or []
    emitted = []

    for plug in plugins:
        pname = plug.get("name")
        if not pname:
            continue
        kind = plug.get("kind", "generic")
        gdc_kind = PLUGIN_KINDS.get(kind, "library_component")

        backends = plug.get("backends") or [{"name": "primary",
                                             "driver": "mapdb",
                                             "uri": "/var/lib/lowl/%s/" % app_name}]
        sources = plug.get("sources") or []
        transforms = plug.get("transforms") or []
        methods = plug.get("methods") or []

        # Provide sensible default ABI methods per kind.
        if not methods:
            if kind == "calculation":
                methods = [{"name": "evaluate", "signature": "(string, object) -> object",
                            "async": False},
                           {"name": "evaluate_set", "signature": "(string, object) -> object",
                            "async": True}]
            elif kind == "graph":
                methods = [{"name": "render", "signature": "(object) -> object",
                            "async": True}]
            elif kind == "reporting":
                methods = [{"name": "run_report", "signature": "(string, object) -> object",
                            "async": True},
                           {"name": "export", "signature": "(string, string) -> bool",
                            "async": False}]
            elif kind == "pos":
                methods = [{"name": "open_sale", "signature": "() -> object", "async": False},
                           {"name": "add_item", "signature": "(object) -> bool", "async": False},
                           {"name": "take_payment", "signature": "(object) -> object", "async": True}]
            elif kind == "data_set":
                methods = [{"name": "load", "signature": "(object) -> object", "async": True},
                           {"name": "filter", "signature": "(object) -> object", "async": True}]
            elif kind == "sync":
                methods = [{"name": "push", "signature": "(object) -> bool", "async": True},
                           {"name": "pull", "signature": "(object) -> bool", "async": True},
                           {"name": "resolve_conflict", "signature": "(object) -> object",
                            "async": False}]
            elif kind == "data_entry":
                methods = [{"name": "validate", "signature": "(object) -> object", "async": False},
                           {"name": "submit", "signature": "(object) -> bool", "async": True}]
            else:
                methods = [{"name": "run", "signature": "(object) -> object", "async": False}]

        doc = {
            "metadata": {
                "name": pname,
                "version": str(plug.get("version", "1.0.0")),
                "kind": gdc_kind,
                "description": plug.get("description",
                                        "%s plugin (%s) for %s" % (pname, kind, app_name)),
            },
            "memory": plug.get("memory", {"budget_bytes": 67108864,
                                          "cache_rows": 20000,
                                          "eviction": "lru",
                                          "on_overflow": "spill"}),
            "backends": backends,
            "sources": sources,
            "transforms": transforms,
            "publish": {"abi": {"methods": methods}},
            "build": {
                "target": build.get("target", "linux"),
                "compiler": build.get("compiler", "gcc"),
                "configuration": build.get("configuration", "Release"),
                "output_type": plug.get("output_type", "shared"),
                "cppux_version": 1,
                "dependencies": plug.get("dependencies",
                                         ["gencontainer", "mapdb", "cppux"]),
            },
        }

        dest = ctx.out / "plugins" / ("%s.yaml" % pname)
        write_yaml(dest, doc)
        ctx.diag.note("plugin '%s' (%s) -> %s" % (pname, kind, dest))
        emitted.append({"name": pname, "kind": kind, "definition": str(dest)})

    ctx.manifest["plugins"] = emitted
    return emitted


# ---------------------------------------------------------------------------
# 9. Inline scripts (.ps / .cx / .py / .lowl)
# ---------------------------------------------------------------------------

def emit_scripts(ctx: Ctx):
    """Copy inline scripts and compile .ps to bytecode when a VM is present."""
    spec = ctx.spec
    scripts = spec.get("scripts") or []
    out_scripts = ctx.out / "scripts"
    out_scripts.mkdir(parents=True, exist_ok=True)
    emitted = []

    for sc in scripts:
        name = sc.get("name") or "script"
        src = sc.get("source")
        inline = sc.get("inline")
        mode = sc.get("mode", "vm")

        # Materialize the script file.
        if src:
            spath = (ctx.spec_dir / src).resolve()
            if not spath.is_file():
                ctx.diag.warn("A052", "script source not found: %s" % spath)
                continue
            dest = out_scripts / spath.name
            if not ctx.dry:
                shutil.copyfile(spath, dest)
        elif inline is not None:
            ext = sc.get("ext", ".ps")
            dest = out_scripts / (name + ext)
            if not ctx.dry:
                write_text(dest, str(inline))
        else:
            continue

        ext = dest.suffix.lower()
        rec = {"name": name, "source": str(dest), "mode": mode}

        # Compile .ps to .cxb via gen_desktop bytecode when available.
        if ext == ".ps" and mode in ("vm", "hybrid"):
            cxb = out_scripts / (dest.stem + ".cxb")
            rc = run_tool(ctx, [ctx.gen_desktop, "bytecode", str(dest), "-o", str(cxb)])
            if rc == 0:
                rec["bytecode"] = str(cxb)
            else:
                ctx.diag.warn("A053", "could not compile %s to bytecode (no VM?)" % dest.name)

        emitted.append(rec)

    ctx.manifest["scripts"] = emitted
    return emitted


# ---------------------------------------------------------------------------
# 10. UI shell generation (cppux app with Material toolbar + events)
# ---------------------------------------------------------------------------

def _toolbar_items_flat(spec: Dict) -> List[Dict]:
    layout = spec.get("layout") or {}
    tb = layout.get("toolbar") or {}
    items = []
    for grp in tb.get("groups") or []:
        gname = grp.get("name", "")
        for it in grp.get("items") or []:
            if isinstance(it, dict):
                rec = dict(it)
            else:
                rec = {"id": str(it), "icon": str(it), "action": str(it)}
            rec.setdefault("group", gname)
            rec.setdefault("id", rec.get("action") or rec.get("icon") or "item")
            rec.setdefault("icon", rec.get("id"))
            rec.setdefault("action", rec.get("id"))
            items.append(rec)
    return items


def _action_target(ctx: Ctx, action: str) -> Tuple[str, str]:
    """Resolve an action string to (kind, target).

    action forms:
      save                      -> ("builtin", "save")
      script:my_macro           -> ("script", "my_macro")
      plugin:calc.evaluate      -> ("plugin", "calc.evaluate")
      component:text_editor.bold-> ("component", "text_editor.bold")
    """
    if action.startswith("script:"):
        return ("script", action[len("script:"):])
    if action.startswith("plugin:"):
        return ("plugin", action[len("plugin:"):])
    if action.startswith("component:"):
        return ("component", action[len("component:"):])
    return ("builtin", action)


def emit_ui_shell(ctx: Ctx):
    """Generate the cppux application shell: window + Material toolbar +
    event dispatch to scripts, plugin components, and builtins."""
    spec = ctx.spec
    meta = spec.get("metadata") or {}
    win = spec.get("window") or {}
    name = meta.get("name", "app")
    cap = name.capitalize()

    items = _toolbar_items_flat(spec)
    toolbar_style = ((spec.get("layout") or {}).get("toolbar") or {}).get("style", "ribbon")
    accent = win.get("accent_color", "#4A90D9")

    # Build the action dispatch table as C++ initializers.
    dispatch_lines = []
    for it in items:
        kind, target = _action_target(ctx, str(it.get("action", it.get("id"))))
        dispatch_lines.append(
            '    { "%s", { "%s", "%s", "%s" } },'
            % (it.get("id"), it.get("icon", ""), kind, target))

    dispatch_block = "\n".join(dispatch_lines) or "    // no toolbar items"

    # Composed component list (for the shell to instantiate).
    comp_lines = []
    for comp in spec.get("components") or []:
        ref = comp.get("ref", "")
        info = COMPONENT_REGISTRY.get(ref)
        if not info:
            continue
        comp_lines.append('    registry.load("%s");   // %s' % (info["cpp"], ref))
    comp_block = "\n".join(comp_lines) or "    // no components"

    header = f'''// =============================================================================
// {name}_shell.hpp — cppux application shell (generated by gen_application)
// =============================================================================
#pragma once
#include <string>
#include <vector>
#include <unordered_map>
#include <cppux/plugin_sdk.h>
#include <cppux/widget.hpp>
#include <cppux/window.hpp>
#include <cppux/icon.hpp>

namespace {name} {{

struct ToolbarAction {{
    std::string icon;      // Material icon name
    std::string kind;      // builtin | script | plugin | component
    std::string target;    // action target
}};

class AppShell {{
public:
    AppShell();
    bool initialize();
    void run();
    void shutdown();
    void dispatch(const std::string& action_id);

private:
    void build_toolbar();
    void bind_events();
    void run_script(const std::string& name);
    void call_plugin(const std::string& target);
    void call_component(const std::string& target);

    cppux::Window* window_;
    std::unordered_map<std::string, ToolbarAction> actions_;
}};

}} // namespace {name}
'''

    impl = f'''// =============================================================================
// {name}_shell.cpp — cppux application shell (generated by gen_application)
// Toolbar style: {toolbar_style} · accent: {accent}
// =============================================================================
#include "{name}_shell.hpp"
#include <iostream>

namespace {name} {{

// Material-icon toolbar action table.
static const std::unordered_map<std::string, ToolbarAction> kActions = {{
{dispatch_block}
}};

AppShell::AppShell() : window_(nullptr) {{}}

bool AppShell::initialize() {{
    window_ = new cppux::Window();
    window_->set_title("{win.get('title', cap)}");
    window_->set_size({int(win.get('width', 1280))}, {int(win.get('height', 800))});

    // Load composed components from the registry.
    cppux::ComponentRegistry& registry = cppux::ComponentRegistry::instance();
{comp_block}

    build_toolbar();
    bind_events();
    return true;
}}

void AppShell::build_toolbar() {{
    // Populate the toolbar from the Material action table.
    for (const auto& [id, act] : kActions) {{
        // toolbar.add_button(id, act.icon, act.tooltip);
        actions_[id] = act;
    }}
}}

void AppShell::bind_events() {{
    // Every toolbar button dispatches through AppShell::dispatch.
}}

void AppShell::dispatch(const std::string& action_id) {{
    auto it = actions_.find(action_id);
    if (it == actions_.end()) {{
        std::cerr << "unknown action: " << action_id << "\\n";
        return;
    }}
    const ToolbarAction& a = it->second;
    if (a.kind == "script") {{
        run_script(a.target);
    }} else if (a.kind == "plugin") {{
        call_plugin(a.target);
    }} else if (a.kind == "component") {{
        call_component(a.target);
    }} else {{
        // builtin handled by the runtime
    }}
}}

void AppShell::run_script(const std::string& name) {{
    // Invoke the .ps/.cx VM with the named script.
    cppux::ScriptVM::instance().run(name);
}}

void AppShell::call_plugin(const std::string& target) {{
    // target = "<plugin>.<method>"; route through gen_container ABI.
    cppux::ComponentRegistry::instance().invoke(target);
}}

void AppShell::call_component(const std::string& target) {{
    cppux::ComponentRegistry::instance().invoke(target);
}}

void AppShell::run() {{
    if (window_) window_->show();
    cppux::Application::run();
}}

void AppShell::shutdown() {{
    delete window_;
    window_ = nullptr;
}}

}} // namespace {name}

int main(int, char**) {{
    {name}::AppShell app;
    if (!app.initialize()) return 1;
    app.run();
    app.shutdown();
    return 0;
}}
'''

    write_text(ctx.out / "ui" / ("%s_shell.hpp" % name), header)
    write_text(ctx.out / "ui" / ("%s_shell.cpp" % name), impl)

    # Emit the icon set used by this app, for bundling.
    icons = sorted({str(it.get("icon")) for it in items if icon_ok(it.get("icon"))})
    write_json(ctx.out / "ui" / ("%s_icons.json" % name), {"icons": icons})

    ctx.diag.note("ui shell -> %s (%d toolbar actions)" % (ctx.out / "ui", len(items)))
    ctx.manifest["ui"] = {
        "shell": str(ctx.out / "ui" / ("%s_shell.cpp" % name)),
        "toolbar_style": toolbar_style,
        "actions": len(items),
    }


# ---------------------------------------------------------------------------
# 11. Publishing / transform (XHTML + XSLT fed by gen_container)
# ---------------------------------------------------------------------------

def emit_publish(ctx: Ctx):
    """Generate publishing views: XHTML pages + XSLT transforms that render
    gen_container data for display or reporting."""
    spec = ctx.spec
    meta = spec.get("metadata") or {}
    pub = spec.get("publish") or {}
    name = meta.get("name", "app")
    views = pub.get("views") or []

    if not views:
        ctx.manifest["publish"] = []
        return []

    emitted = []
    for view in views:
        vname = view.get("name", "view")
        fmt = str(view.get("format", "xhtml"))
        source = view.get("source", "data")       # gen_container table/query
        title = view.get("title", vname)
        columns = view.get("columns") or []

        pub_dir = ctx.out / "publish"

        if fmt in ("xhtml", "html"):
            # XHTML page that reads gen_container JSON and renders a table.
            col_headers = "".join("<th>%s</th>" % c for c in columns) or "<th>value</th>"
            xhtml = f'''<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml">
<head>
  <meta charset="utf-8"/>
  <title>{title}</title>
  <style>
    body {{ font-family: Inter, sans-serif; margin: 2rem; }}
    table {{ border-collapse: collapse; width: 100%; }}
    th, td {{ border: 1px solid #e0e0e0; padding: 8px 12px; text-align: left; }}
    th {{ background: #f5f5f5; }}
  </style>
</head>
<body>
  <h1>{title}</h1>
  <!-- Populated from gen_container source: {source} -->
  <table id="report">
    <thead><tr>{col_headers}</tr></thead>
    <tbody>
      <!-- gen_container rows injected here by the runtime -->
    </tbody>
  </table>
  <script>
    // The cppux runtime calls publish_render(json) with gen_container data.
    function publish_render(rows) {{
      var tbody = document.querySelector('#report tbody');
      tbody.innerHTML = '';
      rows.forEach(function(r) {{
        var tr = document.createElement('tr');
        Object.values(r).forEach(function(v) {{
          var td = document.createElement('td');
          td.textContent = v;
          tr.appendChild(td);
        }});
        tbody.appendChild(tr);
      }});
    }}
  </script>
</body>
</html>
'''
            dest = pub_dir / ("%s.xhtml" % vname)
            write_text(dest, xhtml)
            emitted.append({"name": vname, "format": fmt, "file": str(dest),
                            "source": source})

        elif fmt == "xslt":
            # XSLT that transforms a gen_container XML export into XHTML.
            col_apply = "".join("<td><xsl:value-of select=\"%s\"/></td>" % c
                                for c in columns) or "<td><xsl:value-of select=\".\"/></td>"
            xslt = f'''<?xml version="1.0" encoding="UTF-8"?>
<xsl:stylesheet version="1.0" xmlns:xsl="http://www.w3.org/1999/XSL/Transform">
  <xsl:output method="html" indent="yes"/>
  <xsl:template match="/">
    <html><head><title>{title}</title></head>
    <body>
      <h1>{title}</h1>
      <table border="1">
        <tr>{"".join("<th>%s</th>" % c for c in columns)}</tr>
        <xsl:for-each select="rows/row">
          <tr>{col_apply}</tr>
        </xsl:for-each>
      </table>
    </body></html>
  </xsl:template>
</xsl:stylesheet>
'''
            dest = pub_dir / ("%s.xslt" % vname)
            write_text(dest, xslt)
            emitted.append({"name": vname, "format": fmt, "file": str(dest),
                            "source": source})

        else:
            # json/csv/xml pass-through descriptor
            dest = pub_dir / ("%s.%s" % (vname, fmt))
            write_json(dest, {"name": vname, "format": fmt, "source": source,
                              "columns": columns})
            emitted.append({"name": vname, "format": fmt, "file": str(dest),
                            "source": source})

    write_json(ctx.out / "publish" / "publish.json",
               {"app": name, "views": emitted,
                "engine": "gen_container",
                "note": "Views render gen_container data for display/reporting."})
    ctx.diag.note("publish -> %d view(s)" % len(emitted))
    ctx.manifest["publish"] = emitted
    return emitted


# ---------------------------------------------------------------------------
# 12. Live data interface
# ---------------------------------------------------------------------------

def emit_live(ctx: Ctx):
    """Generate a live-data interface descriptor (input + output streams)."""
    spec = ctx.spec
    live = spec.get("live") or {}
    if not live.get("enabled"):
        ctx.manifest["live"] = None
        return None

    name = (spec.get("metadata") or {}).get("name", "app")
    desc = {
        "app": name,
        "enabled": True,
        "inputs": live.get("inputs", []),
        "outputs": live.get("outputs", []),
        "transport": live.get("transport", "cppux_binary"),
        "port": live.get("port", 9092),
        "rate_hz": live.get("rate_hz", 30),
        "backpressure": live.get("backpressure", "drop_oldest"),
    }
    dest = ctx.out / "live" / "live.json"
    write_json(dest, desc)
    ctx.diag.note("live interface -> %s" % dest)
    ctx.manifest["live"] = desc
    return desc


# ---------------------------------------------------------------------------
# 13. Security policy (app + document: copy/clip/paste guards)
# ---------------------------------------------------------------------------

def emit_security(ctx: Ctx):
    spec = ctx.spec
    sec = spec.get("security") or {}
    name = (spec.get("metadata") or {}).get("name", "app")

    policy = {
        "app": name,
        "application": {
            "allow_clipboard_read": sec.get("allow_clipboard_read", True),
            "allow_clipboard_write": sec.get("allow_clipboard_write", True),
            "allow_print": sec.get("allow_print", True),
            "allow_export": sec.get("allow_export", True),
            "session_timeout": sec.get("session_timeout", 0),
            "require_auth": sec.get("require_auth", False),
        },
        "document": {
            "copy": sec.get("document", {}).get("copy", "allow"),
            "cut": sec.get("document", {}).get("cut", "allow"),
            "paste": sec.get("document", {}).get("paste", "allow"),
            "print": sec.get("document", {}).get("print", "allow"),
            "watermark": sec.get("document", {}).get("watermark", False),
            "drm": sec.get("document", {}).get("drm", False),
        },
        "encryption": {
            "at_rest": sec.get("encryption", {}).get("at_rest", False),
            "in_transit": sec.get("encryption", {}).get("in_transit", True),
            "cipher_component": sec.get("encryption", {}).get("cipher_component"),
        },
        "roles": sec.get("roles", []),
    }
    dest = ctx.out / "security" / "security.json"
    write_json(dest, policy)
    ctx.diag.note("security policy -> %s" % dest)
    ctx.manifest["security"] = str(dest)
    return policy


# ---------------------------------------------------------------------------
# 14. Search + AI (local service + cloud AI for the current dataset)
# ---------------------------------------------------------------------------

def emit_search_ai(ctx: Ctx):
    spec = ctx.spec
    search = spec.get("search") or {}
    ai = spec.get("ai") or {}
    name = (spec.get("metadata") or {}).get("name", "app")

    desc = {
        "app": name,
        "search": {
            "enabled": search.get("enabled", True),
            "index_backend": search.get("index_backend", "local"),
            "sources": search.get("sources", ["data"]),
            "fields": search.get("fields", []),
            "fuzzy": search.get("fuzzy", True),
            "local_service": True,
        },
        "ai": {
            "enabled": ai.get("enabled", False),
            "provider": ai.get("provider", {}),
            "scope": "current_dataset",
            "capabilities": ai.get("capabilities", []),
            "cloud": ai.get("cloud", {}),
            "note": "AI operates over the current gen_container dataset.",
        },
    }
    dest = ctx.out / "search" / "search.json"
    write_json(dest, desc)
    ctx.diag.note("search + AI -> %s" % dest)
    ctx.manifest["search_ai"] = str(dest)
    return desc


# ---------------------------------------------------------------------------
# 15. Formula / set model (spreadsheet calculation)
# ---------------------------------------------------------------------------

def emit_formulas(ctx: Ctx):
    spec = ctx.spec
    formulas = spec.get("formulas") or {}
    if not formulas:
        ctx.manifest["formulas"] = None
        return None

    name = (spec.get("metadata") or {}).get("name", "app")
    model = {
        "app": name,
        "engine": formulas.get("engine", "calc"),
        "functions": formulas.get("functions", []),
        "sets": formulas.get("sets", []),
        "named_ranges": formulas.get("named_ranges", []),
        "dependencies": formulas.get("dependencies", []),
        "recalc": formulas.get("recalc", "auto"),
        "backend": formulas.get("backend", "data"),   # gen_container source
    }
    dest = ctx.out / "formulas" / "formulas.json"
    write_json(dest, model)
    ctx.diag.note("formula model -> %s" % dest)
    ctx.manifest["formulas"] = str(dest)
    return model


# ---------------------------------------------------------------------------
# 16. Sync framework
# ---------------------------------------------------------------------------

def emit_sync(ctx: Ctx):
    spec = ctx.spec
    data = spec.get("data") or {}
    sync = spec.get("sync") or data.get("cloud_sync") or {}
    name = (spec.get("metadata") or {}).get("name", "app")

    if not sync.get("enabled"):
        ctx.manifest["sync"] = None
        return None

    desc = {
        "app": name,
        "enabled": True,
        "provider": sync.get("provider", "s3"),
        "mode": sync.get("mode", sync.get("sync_mode", "bidirectional")),
        "conflict_resolution": sync.get("conflict_resolution", "ask_user"),
        "schedule": sync.get("schedule", "*/5 * * * *"),
        "endpoints": sync.get("endpoints", {}),
        "tables": sync.get("tables", []),
        "framework": "gen_container_sync",
    }
    dest = ctx.out / "sync" / "sync.json"
    write_json(dest, desc)
    ctx.diag.note("sync framework -> %s" % dest)
    ctx.manifest["sync"] = str(dest)
    return desc


# ---------------------------------------------------------------------------
# 17. Binary stream / presentation output
# ---------------------------------------------------------------------------

def emit_stream(ctx: Ctx):
    """Generate the cppux binary-stream presentation output (a gen_webserver
    definition) and, optionally, a .ps VM web component."""
    spec = ctx.spec
    build = spec.get("build") or {}
    stream = spec.get("stream") or {}
    outputs = set(build.get("output") or [])
    name = (spec.get("metadata") or {}).get("name", "app")

    wants_stream = ("binary_stream" in outputs) or stream.get("enabled")
    wants_web = "web_component" in outputs

    if not wants_stream and not wants_web:
        ctx.manifest["stream"] = None
        return None

    desc = {
        "server": {"name": "%s_stream" % name, "version": "1.0.0", "language": "c++"},
        "listeners": [{
            "protocol": "cppux_binary",
            "port": stream.get("port", 9091),
            "bind": stream.get("bind", "127.0.0.1"),
            "binary_format": stream.get("protocol", "cppux/v2"),
            "compression": stream.get("compression", "zstd"),
            "max_frame_size": stream.get("max_frame_size", "16MiB"),
        }],
        "binary_routes": [
            {"path": "/ux/app_state", "handler": "app_state", "stream_type": "render"},
            {"path": "/ux/presentation", "handler": "presentation", "stream_type": "render"},
            {"path": "/ux/events", "handler": "events", "stream_type": "events"},
        ],
        "browser": {
            "engine": "embedded",
            "output": "application",
            "target": {"server_host": "localhost", "binary_port": stream.get("port", 9091)},
            "embedded": {
                "window": {"title": stream.get("title", name),
                           "width": stream.get("width", 800),
                           "height": stream.get("height", 600)},
                "panels": [{"id": "main", "type": "cppux_stream",
                            "port": stream.get("port", 9091),
                            "path": "/ux/presentation"}],
            },
        },
        "build": {"language": "c++", "target": build.get("target", "linux"),
                  "compiler": build.get("compiler", "gcc"),
                  "configuration": "Release", "output_type": "binary"},
    }
    dest = ctx.out / "stream" / ("%s_stream.yaml" % name)
    write_yaml(dest, desc)
    ctx.diag.note("binary stream -> %s" % dest)

    # Web component compiled from a .ps script for the web server.
    web = None
    if wants_web:
        web_def = {
            "app": name,
            "type": "web_component",
            "runtime": "ps_vm",
            "script": stream.get("web_script", "scripts/web.ps"),
            "mount": stream.get("web_mount", "/app"),
            "note": "Runs on gen_webserver as a .ps-VM compiled component.",
        }
        web = ctx.out / "stream" / ("%s_web.json" % name)
        write_json(web, web_def)
        ctx.diag.note("web component -> %s" % web)

    ctx.manifest["stream"] = {"definition": str(dest),
                              "web": str(web) if web else None}
    return dest


# ---------------------------------------------------------------------------
# 18. Manifest + emission pipeline
# ---------------------------------------------------------------------------

def emit_manifest(ctx: Ctx):
    spec = ctx.spec
    meta = spec.get("metadata") or {}
    manifest = {
        "generator": "gen_application " + VERSION,
        "apiVersion": spec.get("apiVersion"),
        "kind": spec.get("kind"),
        "application": meta.get("name"),
        "version": meta.get("version"),
        "category": meta.get("category"),
        "spec_hash": sha256_text(json.dumps(spec, sort_keys=True, default=str)),
        "features": ctx.manifest,
    }
    dest = ctx.out / "app_manifest.json"
    write_json(dest, manifest)
    return dest


def emit_all(ctx: Ctx):
    ctx.out.mkdir(parents=True, exist_ok=True)

    emit_data_layer(ctx)        # ubiquitous storage API
    emit_plugins(ctx)           # plugin components (calc/graph/report/POS/...)
    emit_scripts(ctx)           # inline .ps/.cx/.py scripts
    emit_ui_shell(ctx)          # cppux shell + Material toolbar + events
    emit_publish(ctx)           # publishing views (XHTML/XSLT)
    emit_live(ctx)              # live data interface
    emit_security(ctx)          # app + document security
    emit_search_ai(ctx)         # search + AI
    emit_formulas(ctx)          # formula/set model
    emit_sync(ctx)              # sync framework
    emit_stream(ctx)            # binary stream + web component
    manifest = emit_manifest(ctx)
    ctx.diag.note("manifest -> %s" % manifest)


# ---------------------------------------------------------------------------
# 19. Build orchestration (invokes gen_data_component / gcgen)
# ---------------------------------------------------------------------------

def build_all(ctx: Ctx):
    if not ctx.compile:
        ctx.diag.note("compile skipped (use --compile to build components)")
        return True

    ok = True

    # Build the data layer.
    data_def = ctx.manifest.get("data_layer")
    if data_def and Path(data_def).is_file():
        rc = run_tool(ctx, [sys.executable, ctx.gdc, data_def, "--build",
                            "--out", str(ctx.out / "build" / "data")])
        if rc != 0:
            ctx.diag.error("A080", "data layer build failed (%d)" % rc)
            ok = False

    # Build each plugin.
    for plug in ctx.manifest.get("plugins") or []:
        dfn = plug.get("definition")
        if dfn and Path(dfn).is_file():
            rc = run_tool(ctx, [sys.executable, ctx.gdc, dfn, "--build",
                                "--out", str(ctx.out / "build" / plug["name"])])
            if rc != 0:
                ctx.diag.error("A081", "plugin '%s' build failed (%d)"
                               % (plug["name"], rc))
                ok = False

    return ok


# ---------------------------------------------------------------------------
# 20. CLI commands
# ---------------------------------------------------------------------------

def make_ctx(args) -> Ctx:
    spec_path = Path(args.definition).resolve()
    spec = read_yaml(spec_path)
    name = (spec.get("metadata") or {}).get("name", "app")
    out = Path(args.out) if getattr(args, "out", None) else (spec_path.parent / "gen" / name)
    ctx = Ctx(spec=spec, spec_dir=spec_path.parent, out=out.resolve(),
              args=args, diag=Diag(getattr(args, "strict", False)),
              dry=getattr(args, "dry_run", False),
              compile=getattr(args, "compile", False))
    ctx.gdc = getattr(args, "gdc", "gen_data_component.py") or "gen_data_component.py"
    ctx.gcgen = getattr(args, "gcgen", "gcgen.py") or "gcgen.py"
    ctx.gen_desktop = getattr(args, "gen_desktop", "gen-desktop") or "gen-desktop"
    return ctx


def cmd_build(args) -> int:
    ctx = make_ctx(args)
    validate_app(ctx)
    if not ctx.diag.ok():
        ctx.diag.render(getattr(args, "report", "text") == "json")
        return EXIT_VALIDATION

    emit_all(ctx)
    build_all(ctx)

    ctx.diag.render(getattr(args, "report", "text") == "json")
    if not ctx.diag.ok():
        return EXIT_BUILD
    print("\nemitted -> %s" % ctx.out)
    return EXIT_OK


def cmd_lint(args) -> int:
    ctx = make_ctx(args)
    validate_app(ctx)
    ctx.diag.render(getattr(args, "report", "text") == "json")
    if ctx.diag.ok():
        print("lint: OK  (%s)" % (ctx.spec.get("metadata") or {}).get("name"))
        return EXIT_OK
    return EXIT_VALIDATION


def cmd_template(args) -> int:
    if args.list:
        print("available application templates:")
        for k in sorted(TEMPLATES):
            print("  %-18s %s" % (k, TEMPLATES[k]["summary"]))
        return EXIT_OK
    kind = args.kind
    if kind not in TEMPLATES:
        raise Fail(EXIT_USAGE, "A090: unknown template '%s' (have: %s)"
                   % (kind, ", ".join(sorted(TEMPLATES))))
    body = TEMPLATES[kind]["yaml"].replace("@NAME@", args.name or kind)
    dest = Path(args.output)
    if dest.exists() and not args.force:
        raise Fail(EXIT_USAGE, "A091: %s exists; pass --force to overwrite" % dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(body, encoding="utf-8")
    print("template '%s' -> %s" % (kind, dest))
    return EXIT_OK


def cmd_components(args) -> int:
    cats = {}
    for name, info in COMPONENT_REGISTRY.items():
        cats.setdefault(info["category"], []).append(name)
    for cat in sorted(cats):
        if args.category and args.category != cat:
            continue
        print("%s:" % cat)
        for name in sorted(cats[cat]):
            plug = "plugin" if COMPONENT_REGISTRY[name]["plugin"] else "shell"
            print("  %-22s [%s]" % (name, plug))
    return EXIT_OK


def cmd_icons(args) -> int:
    icons = sorted(MATERIAL_ICONS)
    if args.search:
        term = args.search.lower()
        icons = [i for i in icons if term in i]
    for i in icons:
        print(i)
    print("\n%d icons" % len(icons))
    return EXIT_OK


def cmd_schema(args) -> int:
    print(EXAMPLE_YAML)
    return EXIT_OK


# ---------------------------------------------------------------------------
# 21. Templates
# ---------------------------------------------------------------------------

TEMPLATES: Dict[str, Dict[str, str]] = {
    "word_processor": {
        "summary": "Rich text editor with AI + publishing",
        "yaml": '''apiVersion: genapp/v1
kind: application
metadata:
  name: @NAME@
  version: 1.0.0
  category: office
window: { title: "Writer", width: 1280, height: 800, theme: modern }
layout:
  toolbar:
    style: ribbon
    groups:
      - { name: file, items: [
          { id: new, icon: note_add, action: new },
          { id: open, icon: folder_open, action: open },
          { id: save, icon: save, action: "script:autosave" },
          { id: export, icon: download, action: export } ] }
      - { name: edit, items: [
          { id: undo, icon: undo, action: undo },
          { id: redo, icon: redo, action: redo },
          { id: copy, icon: content_copy, action: copy },
          { id: paste, icon: content_paste, action: paste } ] }
      - { name: ai, items: [
          { id: summarize, icon: summarize, action: "plugin:ai.summarize" },
          { id: rewrite, icon: edit_note, action: "plugin:ai.rewrite" } ] }
  sidebar:
    position: left
    width: 260
    sections:
      - { name: pages, widget: list_view, binds_to: document.pages }
components:
  - { ref: text_editor, slot: main, config: { spell_check: true, auto_save: true } }
  - { ref: ai_assistant, slot: panel }
data:
  backend: mapdb
  path: /var/lib/lowl/@NAME@/
  schema:
    tables:
      documents:
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: title, type: text }
          - { name: content, type: blob }
plugins:
  - { name: ai, kind: generic }
scripts:
  - name: autosave
    ext: .ps
    inline: |
      /autosave script
security:
  document: { copy: allow, paste: allow, print: allow }
publish:
  views:
    - { name: document_report, format: xhtml, source: documents,
        columns: [title] }
search: { enabled: true }
ai: { enabled: true }
build:
  output: [glob_component, cppux_plugin, binary_stream]
  target: linux
  compiler: gcc
''',
    },
    "spreadsheet": {
        "summary": "Spreadsheet with formulas, graphs, reporting",
        "yaml": '''apiVersion: genapp/v1
kind: application
metadata:
  name: @NAME@
  version: 1.0.0
  category: office
window: { title: "Sheets", width: 1280, height: 800, theme: modern }
layout:
  toolbar:
    style: ribbon
    groups:
      - { name: calc, items: [
          { id: sum, icon: functions, action: "plugin:calc.sum" },
          { id: chart, icon: bar_chart, action: "component:graph.render" } ] }
components:
  - { ref: spreadsheet_editor, slot: main }
  - { ref: chart_view, slot: panel }
data:
  backend: sqlite
  path: /var/lib/lowl/@NAME@/
  schema:
    tables:
      sheets:
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: cells, type: blob }
plugins:
  - { name: calc, kind: calculation }
  - { name: graph, kind: graph }
  - { name: report, kind: reporting }
formulas:
  engine: calc
  functions: [SUM, AVG, COUNT, MIN, MAX, IF, VLOOKUP]
  recalc: auto
publish:
  views:
    - { name: summary_report, format: xslt, source: sheets }
build:
  output: [cppux_plugin, binary_stream]
  target: linux
  compiler: gcc
''',
    },
    "pos_terminal": {
        "summary": "Point of sale with cart, payment, inventory",
        "yaml": '''apiVersion: genapp/v1
kind: application
metadata:
  name: @NAME@
  version: 1.0.0
  category: commerce
window: { title: "POS", width: 1024, height: 768, theme: modern }
layout:
  toolbar:
    style: minimal
    groups:
      - { name: sale, items: [
          { id: new_sale, icon: point_of_sale, action: "plugin:pos.open_sale" },
          { id: scan, icon: qr_code_scanner, action: scan } ] }
components:
  - { ref: product_grid, slot: main }
  - { ref: cart_view, slot: sidebar }
  - { ref: payment_panel, slot: panel }
  - { ref: inventory_view, slot: dialog }
data:
  backend: sqlite
  path: /var/lib/lowl/@NAME@/
  schema:
    tables:
      products:
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: sku, type: text }
          - { name: price, type: decimal }
plugins:
  - { name: pos, kind: pos }
security:
  require_auth: true
build:
  output: [cppux_plugin]
  target: linux
  compiler: gcc
''',
    },
    "book_reader": {
        "summary": "Book reader with library + annotations",
        "yaml": '''apiVersion: genapp/v1
kind: application
metadata:
  name: @NAME@
  version: 1.0.0
  category: reading
window: { title: "Reader", width: 900, height: 700, theme: minimal }
layout:
  toolbar:
    style: minimal
    groups:
      - { name: library, items: [
          { id: open_library, icon: menu_book, action: open_library },
          { id: import, icon: upload, action: import } ] }
components:
  - { ref: book_reader, slot: main }
  - { ref: library_view, slot: sidebar }
  - { ref: annotation_panel, slot: panel }
data:
  backend: mapdb
  path: /var/lib/lowl/@NAME@/
  schema:
    tables:
      books:
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: title, type: text }
build:
  output: [cppux_plugin, binary_stream]
  target: linux
  compiler: gcc
''',
    },
}


# ---------------------------------------------------------------------------
# 22. Example schema
# ---------------------------------------------------------------------------

EXAMPLE_YAML = '''# application.yaml — genapp/v1 full schema example
apiVersion: genapp/v1
kind: application

metadata:
  name: my_app
  version: 1.0.0
  category: office
  description: Example application

window:
  title: "My App"
  width: 1280
  height: 800
  theme: modern
  accent_color: "#4A90D9"

layout:
  toolbar:
    style: ribbon
    groups:
      - name: file
        items:
          - { id: new, icon: note_add, action: new, tooltip: "New" }
          - { id: save, icon: save, action: "script:autosave" }
  sidebar:
    position: left
    width: 260
    sections:
      - { name: nav, widget: tree_view, binds_to: project.structure }
  statusbar:
    items:
      - { type: label, binds_to: document.word_count }

components:
  - { ref: text_editor, slot: main, config: { spell_check: true } }
  - { ref: ai_assistant, slot: panel }

data:
  backend: mapdb
  path: /var/lib/lowl/my_app/
  schema:
    tables:
      documents:
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: title, type: text }
          - { name: content, type: blob }
  cloud_sync: { enabled: true, provider: s3, sync_mode: bidirectional }

plugins:
  - { name: calc, kind: calculation }
  - { name: graph, kind: graph }

scripts:
  - name: autosave
    ext: .ps
    inline: |
      /autosave

publish:
  views:
    - { name: report, format: xhtml, source: documents, columns: [title] }

live:
  enabled: true
  transport: cppux_binary
  port: 9092

security:
  allow_clipboard_read: true
  document: { copy: allow, paste: allow, print: allow }

search: { enabled: true, fuzzy: true }
ai: { enabled: true, scope: current_dataset }

formulas:
  engine: calc
  functions: [SUM, AVG]

sync: { enabled: true, provider: s3, mode: bidirectional }

stream:
  enabled: true
  port: 9091

build:
  output: [glob_component, cppux_plugin, binary_stream, web_component]
  target: linux
  compiler: gcc
  configuration: Release
'''


# ---------------------------------------------------------------------------
# 23. Entry point
# ---------------------------------------------------------------------------

def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(prog="gen_application",
        description="Application factory for connected desktop applications.")
    ap.add_argument("--version", action="version", version=VERSION)
    sub = ap.add_subparsers(dest="cmd", required=True)

    def common(p):
        p.add_argument("definition")
        p.add_argument("-o", "--out", help="output directory")
        p.add_argument("--dry-run", action="store_true")
        p.add_argument("--compile", action="store_true",
                       help="invoke gen_data_component to build")
        p.add_argument("--gdc", default="gen_data_component.py")
        p.add_argument("--gcgen", default="gcgen.py")
        p.add_argument("--gen-desktop", default="gen-desktop")
        p.add_argument("--strict", action="store_true")
        p.add_argument("--report", choices=["text", "json"], default="text")

    p = sub.add_parser("build", help="emit + optionally build an application")
    common(p)
    p.set_defaults(fn=cmd_build)

    p = sub.add_parser("lint", help="validate a definition")
    p.add_argument("definition")
    p.add_argument("--strict", action="store_true")
    p.add_argument("--report", choices=["text", "json"], default="text")
    p.set_defaults(fn=cmd_lint)

    p = sub.add_parser("template", help="emit an application template")
    p.add_argument("--kind", default="word_processor")
    p.add_argument("--name", help="metadata.name override")
    p.add_argument("-o", "--output", default="application.yaml")
    p.add_argument("--list", action="store_true")
    p.add_argument("--force", action="store_true")
    p.set_defaults(fn=cmd_template)

    p = sub.add_parser("components", help="list the component registry")
    p.add_argument("--category", help="filter by category")
    p.set_defaults(fn=cmd_components)

    p = sub.add_parser("icons", help="list Material icons")
    p.add_argument("--search", help="filter icons")
    p.set_defaults(fn=cmd_icons)

    p = sub.add_parser("schema", help="print the full schema example")
    p.set_defaults(fn=cmd_schema)

    args = ap.parse_args(argv)
    try:
        return args.fn(args)
    except Fail as f:
        sys.stderr.write("\n%s\n" % f.message)
        return f.code
    except KeyboardInterrupt:
        sys.stderr.write("\ninterrupted\n")
        return EXIT_USAGE


if __name__ == "__main__":
    sys.exit(main())
