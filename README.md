# README.md

```markdown
<p align="center">
  <img src="https://img.shields.io/badge/version-1.0.0-blue" alt="Version">
  <img src="https://img.shields.io/badge/license-MIT-green" alt="License">
  <img src="https://img.shields.io/badge/python-3.9%2B-yellow" alt="Python 3.9+">
  <img src="https://img.shields.io/badge/schema-genapp%2Fv1-orange" alt="Schema">
  <img src="https://img.shields.io/badge/components-40%2B-brightgreen" alt="Components">
  <img src="https://img.shields.io/badge/targets-linux%20%7C%20windows%20%7C%20macos-lightgrey" alt="Targets">
</p>

<h1 align="center">gen_application</h1>

<p align="center">
  <strong>Application factory for connected desktop applications.</strong><br>
  One YAML definition &rarr; a composed application: data layer, plugin components,<br>
  a Material-icon toolbar shell, inline scripts, publishing views, search + AI,<br>
  formulas, sync, and a binary-stream presentation output.
</p>

<p align="center">
  <a href="#quick-start">Quick Start</a> &bull;
  <a href="#cli-reference">CLI</a> &bull;
  <a href="#yaml-schema">Schema</a> &bull;
  <a href="#component-library">Components</a> &bull;
  <a href="#templates">Templates</a> &bull;
  <a href="#integration">Integration</a>
</p>

---

## What it does

`gen_application.py` reads a single YAML definition and **manufactures a complete
application** by emitting the definitions and source for every layer an app needs.
It does not hand-write each app — it composes one from reusable pieces:

```
application.yaml
     |
     v
gen_application.py
     |
     +-- data/          gen_container data layer  (ubiquitous storage API)
     +-- plugins/       plugin components         (calc, graph, report, POS, sync, ...)
     +-- ui/            cppux app shell           (Material toolbar + event dispatch)
     +-- scripts/       inline .ps/.cx scripts    (compiled to bytecode when a VM exists)
     +-- publish/       XHTML + XSLT views        (fed by gen_container data)
     +-- live/          live data interface
     +-- security/      app + document security   (copy / clip / paste guards)
     +-- search/        search + AI config        (over the current dataset)
     +-- formulas/      spreadsheet formula/set model
     +-- sync/          synchronization framework
     +-- stream/        cppux binary-stream output + .ps web component
     +-- app_manifest.json
```

Every feature reads and writes through the **same gen_container component**, so
storage is ubiquitous: local MapDB today, SQLite for a single file, PostgreSQL for
enterprise, cloud object storage for sync — all from one definition.

### Why use it

- **Compose, don't code.** Applications are assembled from a registry of 40+ components.
- **One storage API.** Data access is generated once and shared by every feature.
- **Icons that just work.** Toolbars use a curated Material Design icon registry with validation.
- **Events wired for you.** Toolbar actions dispatch to builtins, scripts, plugins, or components.
- **Publishing built in.** XHTML/XSLT views render gen_container data for display or reporting.
- **Stream output.** The same app can present through a cppux binary-stream browser widget.

---

## The pipeline

| Stage | Produces | Backed by |
|-------|----------|-----------|
| `data` | gen_container data layer | gen_data_component |
| `plugins` | plugin components (calc/graph/report/POS/sync/...) | gen_data_component |
| `scripts` | inline scripts, `.cxb` bytecode when a VM is present | gen_desktop / lowl VM |
| `ui` | cppux shell with Material toolbar + event dispatch | cppux |
| `publish` | XHTML/XSLT reporting views | gen_container data |
| `live` | live data interface descriptor | cppux binary stream |
| `security` | app + document security policy | runtime enforcement |
| `search` | search + AI over the current dataset | local index + cloud AI |
| `formulas` | spreadsheet formula/set model | calc plugin |
| `sync` | sync framework descriptor | gen_container_sync |
| `stream` | binary-stream presentation + web component | gen_webserver |

> `gen_application` **emits** definitions and source. With `--compile` it invokes
> `gen_data_component.py` to actually build the data layer and each plugin.

---

## Installation

```bash
git clone https://github.com/amatarazzoconsulting/gen_application.git
cd gen_application
pip install pyyaml

python gen_application.py --version
# gen_application 1.0.0
```

**Requirements:** Python 3.9+, PyYAML.
**For `--compile`:** a C++20 toolchain, CMake, and `gen_data_component.py` on the path.

**Sibling tools (optional, enable more output):**

| Tool | Enables |
|------|---------|
| [gen_data_component](https://github.com/amatarazzoconsulting/gen_data_component) | building the data layer + plugins |
| [genetic_cipher](https://github.com/amatarazzoconsulting/genetic_cipher) | sealed / encrypted output |
| [cppux](https://github.com/amatarazzoconsulting/cppux) | running the generated shell |
| gen_desktop / `.ps` VM | compiling inline scripts to bytecode |

---

## Quick Start

```bash
# 1. See what's available
python gen_application.py template --list
python gen_application.py components

# 2. Generate a starter definition
python gen_application.py template --kind word_processor -o writer.yaml

# 3. Validate it
python gen_application.py lint writer.yaml

# 4. Emit everything (no compilation)
python gen_application.py build writer.yaml -o gen/ --dry-run

# 5. Emit for real
python gen_application.py build writer.yaml -o gen/

# 6. Emit and compile the data layer + plugins
python gen_application.py build writer.yaml -o gen/ --compile
```

---

## CLI Reference

```
gen_application.py <command> [options]
```

| Command | Purpose |
|---------|---------|
| `build DEFINITION` | Validate, emit all layers, optionally compile |
| `lint DEFINITION` | Validate only; report errors/warnings |
| `template` | List or emit a starter definition |
| `components` | List the component registry |
| `icons` | List the Material icon registry |
| `schema` | Print a full annotated schema example |

### `build` options

| Option | Meaning |
|--------|---------|
| `-o, --out DIR` | Output directory (default `gen/<name>`) |
| `--dry-run` | Validate + plan without writing files |
| `--compile` | Invoke `gen_data_component.py` to build components |
| `--gdc PATH` | Path to `gen_data_component.py` |
| `--gcgen PATH` | Path to `gcgen.py` |
| `--gen-desktop PATH` | Path to the `.ps` bytecode compiler |
| `--strict` | Treat warnings as errors |
| `--report text\|json` | Diagnostic output format |

### `template` options

| Option | Meaning |
|--------|---------|
| `--kind NAME` | Template to emit (see below) |
| `--name NAME` | Override `metadata.name` |
| `-o, --output PATH` | Output file |
| `--list` | List available templates |
| `--force` | Overwrite an existing file |

---

## YAML Schema

### Top level

```yaml
apiVersion: genapp/v1
kind: application

metadata: { name, version, category, description }
window:   { title, width, height, theme, accent_color }
layout:   { toolbar, sidebar, statusbar }
components: [ ... ]
data:     { ... }
plugins:  [ ... ]
scripts:  [ ... ]
publish:  { views }
live:     { ... }
security: { ... }
search:   { ... }
ai:       { ... }
formulas: { ... }
sync:     { ... }
stream:   { ... }
build:    { output, target, compiler, configuration }
```

### `metadata`

| Key | Type | Notes |
|-----|------|-------|
| `name` | string | **Required.** `[a-z][a-z0-9_]{0,63}` |
| `version` | string | Semantic version |
| `category` | string | `office` `media` `productivity` `utility` `community` `commerce` `reading` `creative` `information` |
| `description` | string | Free text |

### `window`

| Key | Default | Notes |
|-----|---------|-------|
| `title` | app name | Window title |
| `width` / `height` | 1280 / 800 | Initial size |
| `theme` | `modern` | `modern` `classic` `minimal` `dark` |
| `accent_color` | `#4A90D9` | Accent color |

### `layout.toolbar` — Material-icon toolbar

```yaml
layout:
  toolbar:
    style: ribbon          # ribbon | classic | minimal | adaptive
    groups:
      - name: file
        items:
          - { id: new,  icon: note_add,    action: new,                 tooltip: "New" }
          - { id: save, icon: save,        action: "script:autosave" }
          - { id: chart,icon: bar_chart,   action: "component:graph.render" }
```

Icons are validated against the built-in Material registry (`gen_application.py icons`).

**Action forms** — how a toolbar item is wired to behavior:

| Form | Dispatches to |
|------|---------------|
| `save` | A runtime builtin |
| `script:autosave` | An inline script named `autosave` |
| `plugin:calc.sum` | A plugin component method |
| `component:graph.render` | A composed UI component method |

### `layout.sidebar` / `layout.statusbar`

```yaml
sidebar:
  position: left           # left | right
  width: 260
  sections:
    - { name: nav, widget: tree_view, binds_to: project.structure }
statusbar:
  items:
    - { type: label, binds_to: document.word_count }
```

### `components` — the composition list

```yaml
components:
  - { ref: text_editor,   slot: main,   config: { spell_check: true } }
  - { ref: chart_view,    slot: panel }
  - { ref: ai_assistant,  slot: panel }
```

`slot` is one of `main`, `panel`, `sidebar`, `dialog`, `embedded`, `toolbar`, `statusbar`.
See the [component library](#component-library) for valid `ref` values.

### `data` — the ubiquitous storage API

```yaml
data:
  backend: mapdb           # mapdb|sqlite|postgresql|mysql|memory|csv|json|xml|yaml|ini
  path: /var/lib/lowl/my_app/
  schema:
    tables:
      documents:
        columns:
          - { name: id,      type: uuid, primary_key: true }
          - { name: title,   type: text }
          - { name: content, type: blob }
  memory: { budget_bytes: 128MiB, cache_rows: 50000, eviction: lru, on_overflow: spill }
  cloud_sync: { enabled: true, provider: s3, sync_mode: bidirectional }
  secondary: { enabled: false, driver: postgresql, uri: "..." }
```

This becomes a **gen_container** component with `query`/`execute` plus per-table
`read_*`/`write_*` ABI methods. Everything else in the app uses it.

### `plugins` — generated plugin components

```yaml
plugins:
  - { name: calc,  kind: calculation }
  - { name: graph, kind: graph }
  - { name: pos,   kind: pos }
  - { name: report, kind: reporting, output_type: shared }
```

`kind` selects sensible default ABI methods:

| Kind | Default ABI |
|------|-------------|
| `data_entry` | `validate`, `submit` |
| `calculation` | `evaluate`, `evaluate_set` |
| `graph` | `render` |
| `reporting` | `run_report`, `export` |
| `pos` | `open_sale`, `add_item`, `take_payment` |
| `data_set` | `load`, `filter` |
| `sync` | `push`, `pull`, `resolve_conflict` |
| `generic` | `run` |

Override with an explicit `methods:`, `sources:`, `transforms:`, `backends:`.

### `scripts` — inline scripting

```yaml
scripts:
  - name: autosave
    ext: .ps               # .ps | .cx | .py | .lowl
    mode: vm               # vm | hybrid | aot
    inline: |
      /autosave script body
  # or reference an external file:
  - { name: report_macro, source: scripts/report.ps, mode: vm }
```

`.ps` scripts are compiled to `.cxb` bytecode when the gen_desktop VM is available.

### `publish` — transformed views

```yaml
publish:
  views:
    - { name: report,  format: xhtml, source: documents, columns: [title, created_at] }
    - { name: export,  format: xslt,  source: documents, columns: [title] }
```

`format`: `xhtml` `xslt` `html` `json` `csv` `xml`. XHTML/XSLT views render
gen_container data for display or reporting.

### `live` — live data interface

```yaml
live:
  enabled: true
  transport: cppux_binary
  port: 9092
  rate_hz: 30
  inputs:  [sensor_a]
  outputs: [display_state]
  backpressure: drop_oldest
```

### `security` — application + document guards

```yaml
security:
  allow_clipboard_read: true
  allow_clipboard_write: true
  require_auth: false
  document: { copy: allow, cut: allow, paste: allow, print: allow, watermark: false, drm: false }
  encryption: { at_rest: false, in_transit: true }
```

### `search` + `ai`

```yaml
search: { enabled: true, index_backend: local, fuzzy: true, sources: [data] }
ai:     { enabled: true, scope: current_dataset, capabilities: [summarize, rewrite] }
```

AI operates over the **current gen_container dataset**, with local service search
and optional cloud AI.

### `formulas` — spreadsheet model

```yaml
formulas:
  engine: calc
  functions: [SUM, AVG, COUNT, MIN, MAX, IF, VLOOKUP]
  sets: [region, quarter]
  recalc: auto
  backend: data
```

### `sync`

```yaml
sync:
  enabled: true
  provider: s3
  mode: bidirectional
  conflict_resolution: ask_user
  schedule: "*/5 * * * *"
```

### `stream` — binary-stream + web output

```yaml
stream:
  enabled: true
  port: 9091
  protocol: cppux/v2
  compression: zstd
  title: "My App"
  web_script: scripts/web.ps     # .ps VM web component for gen_webserver
  web_mount: /app
```

### `build`

```yaml
build:
  output: [glob_component, cppux_plugin, binary_stream, web_component]
  target: linux          # linux | windows | macos
  compiler: gcc          # gcc | clang | msvc
  configuration: Release
```

---

## Component Library

Inspect with `python gen_application.py components`.

| Category | Components |
|----------|-----------|
| **layout** | `toolbar` `sidebar` `statusbar` `tab_bar` `split_view` `panel` `dialog` |
| **editor** | `text_editor` `code_editor` `spreadsheet_editor` `markdown_editor` `form_editor` |
| **view** | `list_view` `grid_view` `table_view` `tree_view` `calendar_view` `timeline_view` `kanban_view` |
| **chart** | `chart_view` `graph_renderer` `presentation_view` `map_view` `diagram_view` |
| **ai** | `ai_assistant` `ai_suggestion_bar` `ai_review_panel` |
| **nav** | `file_explorer` `search_panel` `version_history` |
| **pos** | `pos_terminal` `product_grid` `cart_view` `payment_panel` `receipt_view` `inventory_view` |
| **reading** | `book_reader` `library_view` `annotation_panel` |
| **community** | `feed_view` `chat_panel` `event_calendar` |

Items marked `[plugin]` are emitted as gen_data_component plugins; `[shell]` items
are part of the cppux shell chrome.

---

## Templates

```bash
python gen_application.py template --list
```

| Template | Summary |
|----------|---------|
| `word_processor` | Rich text editor with AI + publishing |
| `spreadsheet` | Formulas, graphs, and reporting |
| `pos_terminal` | Cart, payment, inventory |
| `book_reader` | Library + annotations |

```bash
python gen_application.py template --kind spreadsheet -o sheets.yaml
```

---

## Examples

### Minimal editor

```yaml
apiVersion: genapp/v1
kind: application
metadata: { name: notes, version: 1.0.0, category: office }
window: { title: "Notes", theme: modern }
layout:
  toolbar:
    style: minimal
    groups:
      - name: file
        items:
          - { id: save, icon: save, action: save }
          - { id: find, icon: search, action: "component:search_panel.open" }
components:
  - { ref: text_editor, slot: main, config: { spell_check: true } }
data:
  backend: mapdb
  path: /var/lib/lowl/notes/
  schema:
    tables:
      documents:
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: title, type: text }
          - { name: content, type: blob }
build: { output: [cppux_plugin], target: linux, compiler: gcc }
```

### Spreadsheet with formulas + reporting

```yaml
apiVersion: genapp/v1
kind: application
metadata: { name: sheets, version: 1.0.0, category: office }
layout:
  toolbar:
    style: ribbon
    groups:
      - name: calc
        items:
          - { id: sum,   icon: functions, action: "plugin:calc.sum" }
          - { id: chart, icon: bar_chart, action: "component:graph.render" }
components:
  - { ref: spreadsheet_editor, slot: main }
  - { ref: chart_view, slot: panel }
data:
  backend: sqlite
  path: /var/lib/lowl/sheets/
  schema:
    tables:
      sheets:
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: cells, type: blob }
plugins:
  - { name: calc,   kind: calculation }
  - { name: graph,  kind: graph }
  - { name: report, kind: reporting }
formulas:
  engine: calc
  functions: [SUM, AVG, COUNT, MIN, MAX, IF]
  recalc: auto
publish:
  views:
    - { name: summary, format: xslt, source: sheets }
build: { output: [cppux_plugin, binary_stream], target: linux, compiler: gcc }
```

---

## Output Structure

```
gen/<name>/
  app_manifest.json              # generator, spec hash, feature map
  data/<name>_data.yaml          # gen_container data layer definition
  plugins/<plugin>.yaml          # one definition per plugin
  ui/<name>_shell.hpp            # cppux shell header
  ui/<name>_shell.cpp            # shell + Material toolbar + dispatch
  ui/<name>_icons.json           # icons used by this app
  scripts/*.ps, *.cx             # inline scripts
  scripts/*.cxb                  # compiled bytecode (if VM present)
  publish/*.xhtml, *.xslt        # publishing views
  publish/publish.json           # publishing manifest
  live/live.json                 # live data interface
  security/security.json         # security policy
  search/search.json             # search + AI config
  formulas/formulas.json         # formula model
  sync/sync.json                 # sync framework
  stream/<name>_stream.yaml      # binary-stream server definition
  stream/<name>_web.json         # .ps web component descriptor
  build/                         # compiled output (with --compile)
```

---

## Integration

| With | How |
|------|-----|
| **gen_data_component** | `--compile` builds `data/` and each `plugins/*.yaml` |
| **gen_container** | Every feature reads/writes through the generated data layer |
| **genetic_cipher** | Set `security.encryption.cipher_component` for sealed storage |
| **cppux** | The generated `ui/` shell is a cppux application |
| **gen_webserver** | `stream/` emits a gen_webserver definition for binary-stream + `.ps` web serving |
| **gen_desktop** | Used to compile `.ps` scripts to `.cxb` bytecode |

---

## Exit Codes

| Code | Meaning |
|------|---------|
| 0 | Success |
| 1 | Validation failed |
| 2 | Usage error |
| 4 | Build/compile failed |
| 6 | Emission failed |
| 10 | Missing dependency |

Diagnostic codes (`A0xx`) are reported by `lint` and `build`; use `--report json`
for machine-readable output.

---

## Contributing

Pull requests welcome. Validate before submitting:

```bash
python gen_application.py lint examples/*.yaml
```

---

## License

MIT &mdash; see [LICENSE](LICENSE).

---

## Related

| Project | Description |
|---------|-------------|
| [gen_data_component](https://github.com/amatarazzoconsulting/gen_data_component) | YAML &rarr; C++ data components + gen_container |
| [genetic_cipher](https://github.com/amatarazzoconsulting/genetic_cipher) | Sealed cipher components |
| [gen_kernel](https://github.com/amatarazzoconsulting/gen_kernel) | YAML-driven OS build factory |
| [gen_webserver](https://github.com/amatarazzoconsulting/gen_webserver) | YAML-driven web server factory |
| [cppux](https://github.com/amatarazzoconsulting/cppux) | Cross-platform C++ GUI runtime |

---

<p align="center">
  <sub>Part of the GenContainer family &middot; &copy; 2026 Anthony Matarazzo</sub>
</p>
```

This README is written directly against what `gen_application.py` actually implements:

- **Accurate CLI** — `build`, `lint`, `template`, `components`, `icons`, `schema` with their real flags.
- **Honest pipeline** — clearly states it *emits* definitions/source and only compiles with `--compile` via `gen_data_component.py`.
- **Complete schema** — every YAML section the code reads, with valid values and defaults matching `validate_app`.
- **The four action forms** (`builtin` / `script:` / `plugin:` / `component:`) that drive the toolbar event model.
- **Real output structure** matching what `emit_all` writes.
- **Templates and component registry** pulled from the actual `TEMPLATES` and `COMPONENT_REGISTRY` dictionaries.

Want me to also drop in a matching `assets/` note (for the logo referenced in badges) or generate the four template files as separate `examples/*.yaml` so the repo has runnable samples on the front page?
