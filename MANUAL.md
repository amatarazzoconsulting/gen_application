# gen_application — Production Manual

**Version 1.0.0 · Schema `genapp/v1`**

---

## Table of Contents

1. [Overview](#1-overview)
2. [Installation](#2-installation)
3. [Directory Structure](#3-directory-structure)
4. [The genapp/v1 Format](#4-the-genappv1-format)
5. [Complete YAML Reference](#5-complete-yaml-reference)
6. [Forms Reference](#6-forms-reference)
7. [Sheet Engine](#7-sheet-engine)
8. [`.ps` Scripting Language](#8-ps-scripting-language)
9. [CLI Reference](#9-cli-reference)
10. [Diagnostics](#10-diagnostics)
11. [Worked Examples](#11-worked-examples)
12. [Appendices](#12-appendices)

---

## 1. Overview

### 1.1 What gen_application does

`gen_application.py` is an application factory that manufactures complete desktop, kiosk, and server applications from a single YAML definition file. It reads one specification and emits every layer an application needs: data definitions, plugin components, UXDOM user interfaces with stylesheets, `.ps` scripts, forms, flows, device bindings, display projections, sheet models, publishing views, and build artifacts.

With `--compile`, it invokes sibling tools to produce native application images linked against cppux for the selected operating system, or backend services that project the same application to any cppux frontend.

### 1.2 Architecture

```
application.yaml (genapp/v1)
      │
      ▼
gen_application.py
      │
      ├── data/          gen_container data layer definition
      ├── plugins/       plugin component definitions
      ├── uxdom/         UI documents (.uxd)
      ├── styles/        stylesheets (.cxs)
      ├── ui/            cppux shell (loader + dispatch)
      ├── scripts/       .ps scripts + compiled bytecode
      ├── forms/         resolved form definitions
      ├── flows/         resolved flow definitions
      ├── devices/       device binding descriptors
      ├── displays/      projection profiles + transforms
      ├── sheet/         sheet model + lineage + advisor
      ├── publish/       XHTML/XSLT/CSV export views
      ├── security/      security policy descriptor
      ├── sync/          synchronization descriptor
      ├── stream/        binary stream + web component
      ├── app_manifest.json
      └── build/         compiled output (with --compile)
```

### 1.3 Design principles

- **One definition, every layer.** A single YAML file produces the complete application. Nothing is hand-written after generation.
- **Compose, don't code.** Applications are assembled from a registry of reusable components. The YAML declares *what*; components and scripts declare *how*.
- **One storage API.** Every feature reads and writes through the same gen_container component. MapDB, SQLite, PostgreSQL, memory, files — all from one definition.
- **Data-anchored binding.** Controls are named where their data lives. The schema is the wiring diagram.
- **The sheet directs the engine.** Dynamic ranges declare the workload. The advisor derives indexes locally and stored procedures on the server.
- **Projections are restyled views.** Multi-display output uses the same UXDOM document with different stylesheets and filters.

---

## 2. Installation

### 2.1 Requirements

| Component | Requirement |
|---|---|
| Python | 3.9 or newer |
| PyYAML | required (`pip install pyyaml`) |
| C++ toolchain | C++20: gcc 10+, clang 12+, or MSVC 19.29+ (for `--compile`) |
| CMake | 3.20+ (for image linking) |
| cppux | headers + libraries for the selected target |

### 2.2 Sibling tools

| Tool | Flag | Enables |
|---|---|---|
| `gen_data_component.py` | `--gdc` | Building the data layer and plugins |
| `gen-desktop` | `--gen-desktop` | `.ps` compilation to bytecode or AOT C++ |
| `gcgen` | `--gcgen` | Sealed components via genetic_cipher |
| cppux runtime | — | Running generated images |
| gen_webserver | — | Backend web mounts |

Missing tools produce warnings, not failures. Emission always succeeds; compilation degrades gracefully.

### 2.3 Install

```bash
git clone https://github.com/amatarazzoconsulting/gen_application.git
cd gen_application
pip install pyyaml
python gen_application.py --version
# gen_application 1.0.0 (genapp/v1)
```

---

## 3. Directory Structure

### 3.1 Repository layout

```
gen_application/
├── gen_application.py          # Main orchestrator (this program)
├── MANUAL.md                   # This document
├── README.md                   # Front-page summary
├── LICENSE                     # MIT license
├── packs/                      # Pack search root
│   └── core/                   # Embedded bootstrap pack
│       ├── pack.yaml
│       └── components/
│           ├── text_editor/
│           │   ├── component.yaml
│           │   ├── component.cxx
│           │   └── default.cxs
│           ├── list_view/
│           ├── table_view/
│           ├── grid_view/
│           ├── tree_view/
│           ├── search_panel/
│           ├── chart_view/
│           ├── form_view/
│           ├── product_grid/
│           ├── cart_view/
│           ├── payment_panel/
│           ├── receipt_view/
│           ├── order_totals/
│           ├── spreadsheet_editor/
│           ├── camera_capture/
│           ├── signature_pad/
│           ├── verify_panel/
│           ├── device_panel/
│           ├── map_view/
│           ├── calendar_view/
│           ├── timeline_view/
│           ├── presentation_view/
│           ├── book_reader/
│           ├── library_view/
│           ├── chat_panel/
│           └── ai_assistant/
├── examples/                   # Example application definitions
│   ├── notes.yaml
│   ├── tip_calc.yaml
│   ├── expense_tracker.yaml
│   ├── analog_clock.yaml
│   └── quickbite_pos.yaml
└── templates/                  # Starter template fragments
    └── ...
```

### 3.2 Generated output structure

When you run `build`, the following tree is produced under `gen/<name>/`:

```
gen/<name>/
├── app_manifest.json               # Generator version, spec hash, feature map, file hashes
│
├── data/
│   └── <name>_data.yaml            # gen_container data layer definition
│
├── plugins/
│   ├── <plugin>.yaml               # One definition per declared plugin
│   └── ...
│
├── uxdom/
│   └── <name>.uxd                  # Generated UXDOM document (XML)
│
├── styles/
│   └── <name>.cxs                  # Generated stylesheet
│
├── ui/
│   ├── <name>_shell.hpp            # cppux loader shell header
│   ├── <name>_shell.cpp            # cppux loader shell implementation
│   └── <name>_icons.json           # Material icons used by this app
│
├── scripts/
│   ├── <name>.ps                   # Extracted/copied .ps source
│   ├── <name>.cxb                  # Compiled bytecode (vm/hybrid mode)
│   ├── <name>.gen.cpp              # AOT-lowered C++ (aot/hybrid mode)
│   └── scripts.json                # Script manifest
│
├── forms/
│   ├── <form_name>.form.yaml       # Resolved form definition
│   └── ...
│
├── flows/
│   ├── <flow_name>.flow.yaml       # Resolved flow definition
│   └── ...
│
├── devices/
│   └── devices.json                # Device binding descriptors
│
├── displays/
│   └── displays.json               # Projection profiles + transforms
│
├── sheet/
│   ├── <name>_sheet.yaml           # Sheet model definition
│   ├── lineage.json                # Cell → range → column dependency graph
│   ├── advisor.json                # Derived indexes + incremental maintenance
│   └── wiring.json                 # Complete binding map
│
├── publish/
│   ├── <view>.xhtml                # Published XHTML views
│   ├── <view>.xslt                 # XSLT transforms
│   ├── <view>.csv                  # CSV exports
│   └── publish.json                # Publishing manifest
│
├── security/
│   └── security.json               # Security policy descriptor
│
├── sync/
│   └── sync.json                   # Synchronization descriptor
│
├── search/
│   ├── search.json                 # Search configuration
│   └── ai.json                     # AI configuration
│
├── live/
│   └── live.json                   # Live data interface descriptor
│
├── stream/
│   ├── <name>_stream.yaml          # Binary stream server definition
│   └── <name>_web.json             # Web component descriptor
│
├── server/
│   ├── views.sql                   # Generated SQL views
│   └── procedures.sql              # Generated stored procedures
│
└── build/                          # Compiled output (only with --compile)
    ├── lib<name>_data.so           # Data layer shared library
    ├── lib<plugin>.so              # Plugin shared libraries
    └── <name>                      # Linked executable (application_image)
```

### 3.3 Pack directory structure

Each pack follows this layout:

```
packs/<pack_id>/
├── pack.yaml                       # Pack manifest (id, version, abi, provides)
├── components/
│   └── <component_name>/
│       ├── component.yaml          # Slot contract, methods, events, config schema
│       ├── component.cxx           # cxx generator / runtime code
│       └── default.cxs             # Default stylesheet fragment
├── features/
│   └── <feature_name>/
│       ├── feature.yaml
│       └── feature.cxx
└── apps/
    └── <template_name>/
        ├── template.yaml           # Starter YAML definition
        └── template.cxx            # Optional cxx template generator
```

### 3.4 User pack paths

Packs are discovered in this order (later paths shadow earlier):

1. `--pack-path` CLI arguments
2. `$GENAPP_PACK_PATH` environment variable (colon-separated)
3. `./packs` (relative to working directory)
4. `~/.genapp/packs` (user home)
5. Embedded `core` pack (always present)

---

## 4. The genapp/v1 Format

### 4.1 Top-level structure

Every `genapp/v1` definition is a single YAML file with this structure:

```yaml
apiVersion: genapp/v1              # Required. Must be exactly "genapp/v1"
kind: application                  # Required. Must be exactly "application"

metadata: { ... }                  # Required. Application identity
window: { ... }                    # Optional. Window chrome
layout: { ... }                    # Optional. Toolbar, sidebar, statusbar
components: [ ... ]                # Optional. Composed component instances
data: { ... }                      # Optional. Storage backend + schema
plugins: [ ... ]                   # Optional. Plugin components
scripts: [ ... ]                   # Optional. Inline or external scripts
forms: [ ... ]                     # Optional. Data entry form definitions
flows: [ ... ]                     # Optional. Wizard/checklist/pipeline flows
devices: [ ... ]                   # Optional. Hardware device bindings
displays: { ... }                  # Optional. Multi-display projections
sheet: { ... }                     # Optional. Spreadsheet model
publish: { ... }                   # Optional. Report/export views
live: { ... }                      # Optional. Live data streaming
security: { ... }                  # Optional. Auth, encryption, audit
search: { ... }                    # Optional. Search configuration
ai: { ... }                        # Optional. AI capabilities
sync: { ... }                      # Optional. Data synchronization
stream: { ... }                    # Optional. Binary stream output
build: { ... }                     # Optional. Artifact configuration
```

Only `apiVersion`, `kind`, and `metadata.name` are strictly required. All other sections are optional and compose independently.

### 4.2 Binding model

Bindings connect UI controls to data sources. The format uses URI-based references:

| URI Scheme | Resolves To | Example |
|---|---|---|
| `container://<table>[/<col>]` | Database table or column | `container://expenses/vendor` |
| `sheet://<Model>!<cell>` | Sheet cell value | `sheet://Spend!B2` |
| `sheet://<Model>/<Range>` | Sheet range recordset | `sheet://Spend/ByCategory` |
| `form://<form>/<field>` | Form field current value | `form://expense/amount` |
| `component://<id>/<slot>` | Component slot value | `component://editor/dirty` |
| `device://<class>/<channel>` | Device data stream | `device://scale/weight` |
| `session://<key>` | Session state variable | `session://current/order_id` |
| `spec://<path>` | Read-only spec value | `spec://window/title` |

Bindings appear in component `config`, toolbar `enabled_when`, form field `source`, display `filter`, and statusbar `text` attributes.

### 4.3 Action dispatch grammar

Toolbar items and event handlers use action strings:

| Form | Dispatches To |
|---|---|
| `<builtin>` | Runtime builtin: `new open save export undo redo copy paste print` |
| `script:<name>` | Named script |
| `plugin:<name>.<method>` | Plugin ABI method |
| `component:<id>.<method>` | Component instance method |
| `form:<name>.<verb>` | Form engine: `open submit next back reset` |
| `flow:<name>.<verb>` | Flow engine: `open next back` |
| `sheet:<Model>.<op>` | Sheet engine: `recalc refresh` |
| `display:<profile>.<op>` | Display projection: `show hide toggle` |

---

## 5. Complete YAML Reference

### 5.1 `metadata`

| Key | Type | Required | Default | Description |
|---|---|---|---|---|
| `name` | string | **Yes** | — | Application identifier. `[a-z][a-z0-9_]{0,63}`. Used for namespaces, paths, artifact names |
| `version` | semver | No | `1.0.0` | Application version string |
| `category` | token | No | `productivity` | Classification token: `office media productivity utility community commerce reading creative information finance insurance realestate foodservice` |
| `description` | string | No | `""` | Human-readable description |
| `author` | string | No | `""` | Author name |
| `license` | string | No | `MIT` | License identifier |
| `icon` | icon id | No | — | Material icon name, validated against registry |

### 5.2 `window`

| Key | Type | Default | Description |
|---|---|---|---|
| `title` | string | metadata.name | Window title bar text |
| `width` | int | 1280 | Initial window width in pixels |
| `height` | int | 800 | Initial window height in pixels |
| `min_width` | int | 640 | Minimum resizable width |
| `min_height` | int | 480 | Minimum resizable height |
| `resizable` | bool | true | Whether window can be resized |
| `theme` | enum | `modern` | Theme preset: `modern classic minimal dark` |
| `accent_color` | color | `#FF6B1A` | Primary accent color (hex). Becomes `var(--accent)` in stylesheets |
| `icon` | icon id | metadata.icon | Window icon override |

### 5.3 `layout`

#### `layout.toolbar`

| Key | Type | Default | Description |
|---|---|---|---|
| `style` | enum | `classic` | Toolbar style: `ribbon classic minimal adaptive` |
| `groups` | list | `[]` | Toolbar button groups |

Each group:

| Key | Type | Description |
|---|---|---|
| `name` | string | Group label |
| `items` | list | Toolbar buttons in this group |

Each item:

| Key | Type | Required | Description |
|---|---|---|---|
| `id` | string | Yes | Unique button identifier |
| `icon` | icon id | Yes | Material icon name |
| `action` | string | Yes | Action dispatch string (§4.3) |
| `tooltip` | string | No | Hover tooltip text |
| `shortcut` | string | No | Keyboard shortcut label (e.g., `Ctrl+S`) |
| `enabled_when` | expression | No | Boolean expression; button disables when false |

#### `layout.sidebar`

| Key | Type | Default | Description |
|---|---|---|---|
| `position` | enum | `left` | `left` or `right` |
| `width` | int | 260 | Sidebar width in pixels |
| `sections` | list | `[]` | Sidebar widget sections |

Each section: `{ name, widget, binds_to }`.

#### `layout.statusbar`

| Key | Type | Description |
|---|---|---|
| `items` | list | Status bar widgets |

Each item: `{ type: label, bind: { text: "<binding URI>" } }`.

### 5.4 `components`

List of composed component instances:

```yaml
components:
  - ref: text_editor           # Registry name (from pack)
    id: editor                 # Instance id (defaults to ref)
    slot: main                 # Placement slot
    config:                    # Component-specific configuration
      spell_check: true
    events:                    # Event → action mapping
      change: "script:mark_dirty"
    when: "session://mode/edit = true"   # Visibility condition
```

| Key | Type | Required | Description |
|---|---|---|---|
| `ref` | string | Yes | Component registry name |
| `id` | string | No | Instance identifier (defaults to `ref`) |
| `slot` | enum | No | Placement: `main panel sidebar dialog embedded toolbar statusbar` (default: `main`) |
| `config` | map | No | Component-specific configuration (validated against pack schema) |
| `events` | map | No | Event name → action string mapping |
| `when` | expression | No | Visibility condition |

### 5.5 `data`

```yaml
data:
  backend: sqlite               # Storage backend
  path: /var/lib/lowl/app/      # File path (mapdb/sqlite/memory/csv/json/xml/yaml/ini)
  uri: "postgres://host/db"     # Connection URI (postgresql/mysql)
  schema:
    tables:
      <table_name>:
        columns: [ ... ]
        indexes: [ ... ]
  memory:
    budget_bytes: 128MiB
    cache_rows: 50000
    eviction: lru               # lru | lfu | fifo
    on_overflow: spill          # spill | evict | error
  advisor:
    enabled: true
    mode: auto                  # auto | suggest | off
  secondary:
    enabled: false
    driver: postgresql
    uri: "postgres://host/db"
    role: central               # central | replica
  cloud_sync:
    enabled: false
    provider: s3
    sync_mode: bidirectional
```

**Backends:** `mapdb sqlite postgresql mysql memory csv json xml yaml ini`

**Column definition:**

| Key | Type | Required | Description |
|---|---|---|---|
| `name` | string | Yes | Column name |
| `type` | enum | Yes | `uuid text memo blob int bigint decimal real money bool date time datetime json measure enum ref` |
| `primary_key` | bool | No | Marks primary key |
| `required` | bool | No | NOT NULL constraint |
| `unique` | bool | No | UNIQUE constraint |
| `default` | any | No | Default value or expression (`today()`, `now()`) |
| `sealed` | bool | No | Encrypt at rest via vault |
| `references` | string | No | Foreign key target (`table.column`) |
| `values` | list | No | Allowed values for `enum` type |
| `unit` | string | No | Unit for `measure` type (`kg`, `mmHg`, `m`) |
| `controls` | list | No | Bound control declarations |
| `control` | string | No | Single bound control (shorthand) |

**Index definition:**

| Key | Type | Description |
|---|---|---|
| `name` | string | Index name |
| `columns` | list | Column names |
| `unique` | bool | Unique index |
| `covering` | list | Covering columns (SQLite) |
| `kind` | enum | `hash_keys` (MapDB) or `covering` (SQL) |

### 5.6 `plugins`

```yaml
plugins:
  - name: calc
    kind: calculation           # Plugin kind
    methods: [evaluate, evaluate_set]   # Override default ABI
    sources: [ ... ]            # Hybrid data sources
    transforms: [ ... ]         # Data transformation pipelines
    backends: [ ... ]           # Backend implementations
    output_type: shared         # shared | static
    config: { ... }             # Plugin-specific configuration
```

**Plugin kinds and default ABI methods:**

| Kind | Default Methods |
|---|---|
| `data_entry` | `validate`, `submit` |
| `calculation` | `evaluate`, `evaluate_set` |
| `graph` | `render` |
| `reporting` | `run_report`, `export` |
| `pos` | `open_sale`, `add_item`, `take_payment` |
| `data_set` | `load`, `filter` |
| `sync` | `push`, `pull`, `resolve_conflict` |
| `generic` | `run` |

### 5.7 `scripts`

```yaml
scripts:
  - name: autosave
    ext: .ps                    # .ps | .cx | .py | .lowl
    mode: vm                    # aot | vm | hybrid
    inline: |                   # Inline script body
      def run():
          container.execute("UPDATE docs SET saved=1")
  - name: nightly
    source: scripts/nightly.ps  # External file reference
    mode: aot
```

| Key | Type | Description |
|---|---|---|
| `name` | string | Script identifier |
| `ext` | enum | File extension: `.ps .cx .py .lowl` |
| `mode` | enum | Compilation mode: `aot` (C++), `vm` (bytecode), `hybrid` (both) |
| `inline` | string | Inline script body (mutually exclusive with `source`) |
| `source` | string | Path to external script file |

### 5.8 `forms`

See [§6 Forms Reference](#6-forms-reference) for complete documentation.

### 5.9 `flows`

```yaml
flows:
  - name: intake
    kind: wizard                # wizard | checklist | pipeline
    state_table: flow_state     # Table for persisting flow state
    steps:
      - id: identity
        form: demographics      # Reference to form name
      - id: injury
        form: injury_detail
        when: "form://incident/injury = TRUE"   # Conditional step
      - id: photos
        component: photos       # Reference to component instance id
      - id: review
        form: review_submit
        review: true            # Render read-only summary
    branch:
      - when: "sheet://Triage!B2 = TRUE"
        goto: urgent
    on_complete: "plugin:claims.file"
```

| Key | Type | Required | Description |
|---|---|---|---|
| `name` | string | Yes | Flow identifier |
| `kind` | enum | Yes | `wizard checklist pipeline` |
| `state_table` | string | Yes | Table name for state persistence |
| `steps` | list | Yes | Ordered step definitions |
| `branch` | list | No | Conditional branching rules |
| `on_complete` | string | No | Action on flow completion |

Step keys: `id` (required), `form` / `component` / `script` (one required), `when` (condition), `review` (bool), `next` (override next step).

### 5.10 `devices`

```yaml
devices:
  - class: scale                # Device class token
    id: bench                   # Instance id (optional)
    bind: "form://vitals/weight"   # Target binding URI
    transport: serial           # hid | serial | usb | ble | network | camera | mic | system
    manual_override: true       # Allow manual input fallback
    provenance: true            # Record {value, source, ts, operator}
    sample_hz: 10               # Sampling rate for streaming devices
```

**Device classes:** `scale bp lidar laser_measure camera mic barcode_scanner card_reader scanner signature caliper gps printer midi_controller`

### 5.11 `displays`

```yaml
displays:
  profiles:
    operator:
      output: hdmi-0
      role: operator            # operator | audience | supervisor
    customer:
      output: hdmi-1
      role: audience
      distance_m: 2.5
      size_in: 32
  projections:
    - profile: customer
      view: order/customer      # UXDOM view name
      style: tv_large           # Stylesheet overlay name
      filter: current_record_only
      interactive: false
      transport: local          # local | cppux_binary
```

### 5.12 `sheet`

See [§7 Sheet Engine](#7-sheet-engine) for complete documentation.

### 5.13 `publish`

```yaml
publish:
  views:
    - name: receipt
      format: xhtml             # xhtml | xslt | html | json | csv | xml
      kind: receipt             # report | receipt | label | form_print | review | export
      source: orders            # Table name, sheet range, or server view
      trigger: on_commit        # manual | on_commit | schedule
      columns: [id, total, created_at]
      template: templates/receipt.xhtml
      transform: transforms/receipt.xslt
```

### 5.14 `security`

```yaml
security:
  require_auth: true
  auth:
    provider: oidc              # local | oidc | pam
    roles: [agent, adjuster, admin]
  allow_clipboard_read: false
  allow_clipboard_write: true
  document:
    copy: allow                 # allow | deny | audit
    cut: allow
    paste: allow
    print: audit
    watermark: true
    drm: false
  encryption:
    at_rest: true
    in_transit: true
    cipher_component: genetic_cipher
  audit:
    enabled: true
    append_only: true
    sink: audit_log
  privacy:
    consent_field: "form://review/consent"
    retention: "P7Y"
    redact_on_projection: true
```

### 5.15 `search`

```yaml
search:
  enabled: true
  index_backend: local          # local | server
  fuzzy: true
  sources: [documents, expenses]
```

### 5.16 `ai`

```yaml
ai:
  enabled: true
  provider: hybrid              # local | cloud | hybrid
  scope: current_dataset
  capabilities: [summarize, rewrite, suggest, compare, classify, stt, ocr]
  channels:
    customer:
      source: "device://mic/customer_mic"
      capability: stt
      on_device: true
```

### 5.17 `sync`

```yaml
sync:
  enabled: true
  provider: gen_sync            # s3 | webdav | gen_sync | postgres | rest
  endpoint: "https://central.example/gen"
  mode: bidirectional           # bidirectional | push | pull
  conflict_resolution: policy   # ask_user | policy | server_wins | client_wins
  policy:
    observations: append_only
    customers: clerk_wins
  schedule: "*/5 * * * *"       # Cron expression
  outbox: true                  # Store-and-forward queue
```

### 5.18 `stream`

```yaml
stream:
  enabled: true
  port: 9091
  protocol: cppux/v2
  compression: zstd             # zstd | none
  title: "My App"
  web_script: scripts/web.ps
  web_mount: /app
```

### 5.19 `live`

```yaml
live:
  enabled: true
  transport: cppux_binary
  port: 9092
  rate_hz: 30
  inputs: [sensor_a]
  outputs: [display_state]
  backpressure: drop_oldest     # drop_oldest | block | latest
```

### 5.20 `build`

```yaml
build:
  artifacts:
    - kind: application_image   # application_image | cppux_backend | cppux_plugin
                                # glob_component | binary_stream | web_component
      target: linux             # linux | windows | macos
      compiler: gcc             # gcc | clang | msvc
      configuration: Release    # Release | Debug | RelWithDebInfo
      link: static              # static | shared
      scripts: hybrid           # Default script mode for this artifact
      package: portable         # portable | appimage | msi | app_bundle | appliance
    - kind: cppux_backend
      host: cppux/v2
      serve: gen_webserver
      surface: [uxdom, styles, icons]
```

---

## 6. Forms Reference

Forms are the primary mechanism for structured data entry. Each form binds to a database table and defines typed fields with validation, dynamic filtering, and commit behavior.

### 6.1 Form definition

```yaml
forms:
  - name: expense               # Form identifier (referenced by actions/flows)
    table: expenses             # Target database table
    mode: insert                # insert | update | upsert
    key: "session://current/expense_id"   # Row key for update/upsert
    title: "New Expense"        # Display title
    layout: grid                # grid | stack | columns
    columns: 2                  # Column count for grid/columns layout
    fields:
      <field_name>: { ... }     # Field definitions (see below)
    validate:
      - expr: "=amount > 0"
        message: "Amount must be positive"
    on_commit: "script:after_save"   # Action after successful commit
    publish: [receipt]          # Publish views triggered on commit
    review: false               # Render as read-only summary
```

### 6.2 Field definition

Each field is a map keyed by field name:

```yaml
fields:
  vendor:
    type: text                  # Field type (required)
    label: "Vendor Name"        # Display label (defaults to field name)
    required: true              # Must have non-empty value
    unique: false               # Unique within table
    default: ""                 # Default value
    placeholder: "Enter vendor" # Input placeholder text
    help: "The business or person paid"   # Help text
    readonly: false             # Non-editable
    sealed: false               # Encrypt at rest
    visible_when: "form://expense/mode = 'business'"   # Conditional visibility
    column: vendor_name         # Override column name (defaults to field name)
    store: true                 # Set false for transient/computed fields
```

### 6.3 Field types

| Type | Description | Extra Keys |
|---|---|---|
| `text` | Single-line text | `mask pattern max_len` |
| `memo` | Multi-line text | `max_len` |
| `int` | Integer | `min max` |
| `decimal` | Fixed-point number | `min max precision` |
| `money` | Currency amount | `min max` |
| `measure` | Typed measurement | `unit min max` |
| `date` | Calendar date | `min max` |
| `time` | Time of day | `min max` |
| `datetime` | Date and time | `min max` |
| `bool` | Boolean checkbox | — |
| `radio` | Single-select radio group | `options` or `source` |
| `combo` | Dropdown select | `options` or `source` |
| `check_group` | Multi-select checkboxes | `options` or `source` |
| `slider` | Range slider | `min max step` |
| `signature` | Signature capture pad | `purpose max_bytes` |
| `photo` | Camera/image capture | `purpose max_bytes` |
| `file` | File attachment | `purpose max_bytes` |
| `blob` | Raw binary data | — |
| `barcode` | Barcode scan/input | `symbologies` |
| `computed` | Derived value (never stored) | `expr` (required) |
| `ref` | Foreign key lookup | `references display_field` |

### 6.4 Static options

For `radio`, `combo`, and `check_group` with fixed choices:

```yaml
category:
  type: combo
  required: true
  options: [Food, Travel, Software, Office]
```

### 6.5 Dynamic options (database-driven)

For options loaded from a database query:

```yaml
category:
  type: combo
  required: true
  source:
    query: "SELECT id, name FROM categories WHERE active = 1 ORDER BY name"
    params: {}                  # Query parameters
    refresh_on: []              # Field names that trigger re-query
```

### 6.6 Cascading dynamic options

Options that depend on another field's value:

```yaml
project:
  type: combo
  source:
    query: "SELECT id, name FROM projects WHERE dept = ${form://expense/dept}"
    params:
      dept: "form://expense/dept"
    refresh_on: [dept]          # Re-query when dept changes
```

The `${form://expense/dept}` syntax interpolates the current value of the `dept` field into the query at execution time. When any field listed in `refresh_on` changes, the query re-executes and the dropdown repopulates.

### 6.7 Computed fields

Fields derived from expressions, never stored:

```yaml
line_total:
  type: computed
  expr: "=qty * unit_price"
  readonly: true
```

Computed fields may reference other form fields by name and sheet cells via `sheet://Model!Cell`.

### 6.8 Validation

Validation rules are sheet expressions evaluated before commit:

```yaml
validate:
  - expr: "=amount > 0"
    message: "Amount must be positive"
  - expr: "=LEN(vendor) >= 2"
    message: "Vendor name too short"
  - expr: "=OR(LEN(email) > 0, LEN(phone) > 0)"
    message: "Email or phone required"
```

All validation expressions must evaluate to `TRUE` for the form to commit. Failed validations display the associated message and prevent the write.

### 6.9 Commit pipeline

When a form submits:

```
1. Evaluate all validate expressions
2. If any fail → display errors, abort
3. Write row to container (insert/update/upsert)
4. Execute on_commit action (if defined)
5. Trigger publish views (if defined)
6. Recalc sheet (if recalc: on_commit)
7. Emit form commit event
```

The entire pipeline runs inside a single container transaction.

### 6.10 Form actions

Forms are opened and submitted via action strings:

| Action | Effect |
|---|---|
| `form:<name>.open` | Open form dialog for new entry |
| `form:<name>.submit` | Submit currently open form |
| `form:<name>.next` | Advance to next step (in flow context) |
| `form:<name>.back` | Return to previous step |
| `form:<name>.reset` | Clear form fields to defaults |

---

## 7. Sheet Engine

### 7.1 Overview

The sheet engine provides spreadsheet-like computation over database data. Named ranges bind to container queries with dynamic extent. Cells contain formulas that reference ranges, inputs, and other cells. The engine integrates with the data layer: computed columns write back to tables, and the advisor derives physical database optimizations from formula lineage.

### 7.2 Sheet definition

```yaml
sheet:
  name: Spend                   # Model name (referenced in bindings)
  inputs:                       # Named inputs scoping bare identifiers
    tax_rate: "session://pos/tax_rate"
    disc_pct: "session://order/discount_pct"
  ranges:                       # Named data ranges
    ThisMonth: "container.query(\"SELECT * FROM expenses WHERE date >= date('now','start of month')\")"
    ByCategory: "container.query(\"SELECT category_id, SUM(amount) AS total FROM expenses GROUP BY category_id\")"
  cells:                        # Named formula cells
    B2: "=SUM(ThisMonth[amount])"
    B3: "=COUNT(ThisMonth[id])"
    B4: "=AVG(ThisMonth[amount])"
  computed_columns:             # Derived columns written back to container
    expenses.monthly_total: "=B2"
  functions: [SUM, COUNT, AVG, IF, MIN, MAX, LEN, ROUND]
  sets: [region, quarter]       # Named grouping sets
  recalc: on_commit             # auto | on_commit | batch | manual
  advisor:
    enabled: true
    mode: auto                  # auto | suggest | off
  server:
    lower: auto                 # auto | procedures | views | handlers | off
    refresh: "*/15 * * * *"     # Materialized view refresh schedule
```

### 7.3 Ranges

Ranges are named queries with dynamic extent. They grow and shrink with the underlying data.

```yaml
ranges:
  Policies: container.table("policies")
  AtRisk: Policies.where("claims_3y >= 2")
  ByRegion: "container.query(\"SELECT region, SUM(premium) FROM policies GROUP BY region\")"
```

Reference columns using structured reference syntax: `Range[column]`.

### 7.4 Cells and formulas

Cells contain formulas that reference inputs, ranges, and other cells:

```yaml
cells:
  B2: "=base_rate * territory_factor"
  B3: "=IF(claims_3y >= 2, B2 * 1.25, B2)"
  B4: "=SUM(AtRisk[reserve])"
```

Bare identifiers resolve through `inputs:`. Range column references use `Range[col]`. Cell references use cell names directly.

### 7.5 Computed columns

Computed columns derive values from sheet formulas and write them back to the container table:

```yaml
computed_columns:
  policies.risk_score: "=IF(claims_3y >= 2, 1.5, 1.0) * territory_factor"
  expenses.monthly_total: "=B2"
```

The advisor generates triggers or materialized columns for these. Server lowering emits stored procedures.

### 7.6 Recalc modes

| Mode | Behavior |
|---|---|
| `auto` | Recalculate on every referenced data change |
| `on_commit` | Recalculate inside the write transaction (atomic) |
| `batch` | Recalculate on explicit `sheet:<Model>.recalc` action |
| `manual` | Never auto-recalculate |

### 7.7 Advisor

The advisor analyzes formula lineage (cell → range → column/filter/aggregate) and generates:

- **Local:** MapDB hash-index key selection, SQLite covering indexes, incrementally maintained aggregates
- **Server:** SQL views, materialized views with refresh schedules, stored procedures

`mode: auto` applies recommendations to the emitted data definition. `mode: suggest` writes recommendations to `sheet/advisor.json` without applying. `mode: off` disables analysis.

### 7.8 Function library

`SUM AVG COUNT COUNTIF SUMIF MIN MAX IF AND OR NOT LEN REPLACE TODAY NOW ABS ROUND POW SQRT LOG LN SIN COS TAN PI EVAL VLOOKUP PMT NPV IRR MOD QUANTIZE EUCLID SCALE_SNAP ARPEGGIATE`

---

## 8. `.ps` Scripting Language

### 8.1 Overview

`.ps` is a Python-like scripting language used for application logic. Scripts access the gen_container data layer, session state, sheet engine, UXDOM runtime, and device APIs through imported modules.

### 8.2 Module imports

```python
from "lib:gen-container" import container
from "lib:gen-session" import session
from "lib:gen-sheet" import sheet
from "lib:cppux-uxdom" import ux
from "lib:cppux-display" import display
from "lib:cppux-audio" import audio
from "lib:cppux-haptic" import haptic
from "lib:cppux-fs" import fs
```

### 8.3 Container API

```python
container.query("SELECT * FROM expenses WHERE amount > 100")
container.uuid()                                    # Generate new UUID
container.read_<table>(key)                         # Read single row
container.write_<table>(key, {col: val, ...})       # Insert or update row
container.execute("DELETE FROM expenses WHERE id = ${id}")
container.refresh("<table>")                        # Re-query virtual tables
container.max("<table>", "<column>")                # Aggregate helper
```

### 8.4 Session API

```python
session.get("current/order_id")
session.set("current/order_id", new_id)
session.push("nav/history", path)
session.pop("nav/history")
```

### 8.5 Sheet API

```python
sheet.cell("Spend", "B2")                           # Read cell value
sheet.recalc("Spend")                               # Force recalculation
sheet.eval("=SUM(range[col])")                      # Evaluate expression
```

### 8.6 UXDOM API

```python
ux.run()                                            # Start event loop
ux.open("<dialog_id>")                              # Open dialog
ux.prompt("Message", default="")                    # Text input dialog
ux.confirm("Are you sure?")                         # Confirmation dialog
ux.choice("Title", ["Option A", "Option B"])        # Selection dialog
ux.selection("<component_id>")                      # Get selected rows
ux.current("<component_id>")                        # Get current row
ux.flash("<component_id>")                          # Visual flash feedback
ux.export("<publish_view>")                         # Trigger export
ux.authorize("role", "Action description")          # Role check
ux.after("8s", callback)                            # Delayed callback
ux.print("<view>", device="<printer>")              # Print to device
ux.flag("<component>", "message")                   # Show validation flag
```

### 8.7 Display API

```python
display.publish("hdmi-1", view="order/customer")
display.set_transform("hdmi-1", {font: "...", scale: 1.5})
```

### 8.8 Audio and haptic API

```python
audio.cue("tap")
haptic.pulse("select")
```

### 8.9 Script modes

| Mode | Output | Use Case |
|---|---|---|
| `aot` | C++ compiled into application | Production kiosks, appliances |
| `vm` | Bytecode (`.cxb`) with embedded VM | Hot reload, user extensions |
| `hybrid` | Core AOT + periphery bytecode | Fast native core, extensible edge |

---

## 9. CLI Reference

### 9.1 Commands

```
gen_application.py <command> [options]
```

| Command | Purpose |
|---|---|
| `build DEFINITION` | Validate, emit all layers, optionally compile |
| `lint DEFINITION...` | Validate only; report errors/warnings |
| `wires DEFINITION` | Print the wiring diagram |
| `template` | List or emit a starter definition |
| `components` | List the component registry |
| `icons` | List/search the Material icon registry |
| `schema` | Print the annotated schema |
| `pack` | `list` · `install` |

### 9.2 `build` options

| Option | Default | Description |
|---|---|---|
| `-o, --out DIR` | `gen/<name>` | Output directory |
| `--dry-run` | off | Validate and plan without writing files |
| `--compile` | off | Invoke sibling tools to build artifacts |
| `--artifact KIND` | all | Select artifact kind(s); repeatable |
| `--target OS` | per artifact | `linux windows macos` |
| `--compiler C` | per artifact | `gcc clang msvc` |
| `--configuration C` | `Release` | `Release Debug RelWithDebInfo` |
| `--pack-path DIR` | — | Additional pack search path; repeatable |
| `--gdc PATH` | `$PATH` | Path to gen_data_component.py |
| `--gcgen PATH` | `$PATH` | Path to gcgen |
| `--gen-desktop PATH` | `$PATH` | Path to gen-desktop |
| `--jobs N` | CPU count | Parallel compile jobs |
| `--strict` | off | Treat warnings as errors |
| `--report FMT` | `text` | `text json` diagnostic output format |

### 9.3 Exit codes

| Code | Meaning |
|---|---|
| 0 | Success |
| 1 | Validation failed |
| 2 | Usage error |
| 4 | Build/compile failed |
| 6 | Emission failed |
| 10 | Missing dependency |
| 11 | Pack resolution failed |

---

## 10. Diagnostics

### 10.1 Diagnostic codes

| Block | Area | Examples |
|---|---|---|
| `A0xx` | Spec/validation | A001 parse error, A002 bad apiVersion, A030 bad name, A043 bad column type |
| `A1xx` | Pack resolution | A101 pack not found, A103 shadowed, A104 bad manifest |
| `A2xx` | Script execution | A201 compile failed, A204 processor not found |
| `A3xx` | Bindings | A312 unresolved URI, A314 type mismatch, A316 required slot unwired, A318 field/column mismatch |
| `A4xx` | Capabilities/devices | A402 optional fallback, A403 unknown device class |
| `A5xx` | Displays | A501 undefined profile |
| `A6xx` | Artifacts/build | A601 unknown kind, A602 tool missing, A604 tool failed |

### 10.2 Output formats

```bash
# Human-readable (default)
python gen_application.py lint app.yaml

# Machine-readable JSON
python gen_application.py lint app.yaml --report json
```

JSON output: `{ "diagnostics": [ { "level": "error", "code": "A312", "message": "...", "path": "..." } ] }`

---

## 11. Worked Examples

### 11.1 Simple — Notes

A minimal text editor with list navigation, search, and dirty-state tracking.

```yaml
apiVersion: genapp/v1
kind: application
metadata: { name: notes, version: 1.0.0, category: office }

window: { title: "Notes", theme: modern, width: 1200, height: 800 }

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
  - { ref: list_view, id: docs, slot: sidebar }
  - { ref: text_editor, id: editor, slot: main, config: { spell_check: true } }
  - { ref: search_panel, id: finder, slot: dialog }

data:
  backend: mapdb
  path: "$STATE/notes/"
  schema:
    tables:
      documents:
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: title, type: text }
          - { name: content, type: blob }
          - { name: updated_at, type: datetime, default: "now()" }

scripts:
  - name: nav_select
    ext: .ps
    mode: vm
    inline: |
      from "lib:gen-session" import session
      from "lib:gen-container" import container
      def run(row):
          session.set("current/document_id", row.id)
          container.refresh("editor")

search: { enabled: true, sources: [documents] }

build:
  artifacts:
    - { kind: application_image, target: linux, compiler: gcc }
```

### 11.2 Medium — Expense Tracker

Demonstrates forms with dynamic combos, validation, sheet totals, chart binding, secondary display projection, publishing, and sync.

```yaml
apiVersion: genapp/v1
kind: application
metadata: { name: expense_tracker, version: 1.0.0, category: finance }

window: { title: "Expenses", theme: modern, width: 1280, height: 840 }

layout:
  toolbar:
    style: classic
    groups:
      - name: entry
        items:
          - { id: add, icon: note_add, action: "form:expense.open" }
          - { id: save, icon: save, action: "form:expense.submit" }
          - { id: report, icon: summarize, action: "plugin:report.run_report" }
      - name: view
        items:
          - { id: find, icon: search, action: "component:finder.open" }
          - { id: board, icon: tv, action: "display:customer.toggle" }
  statusbar:
    items:
      - { type: label, bind: { text: "sheet://Spend!B2" } }

components:
  - { ref: table_view, id: rows, slot: main }
  - { ref: list_view, id: cats, slot: sidebar }
  - { ref: chart_view, id: chart, slot: panel }
  - { ref: form_view, id: entry, slot: dialog, config: { form: expense } }
  - { ref: search_panel, id: finder, slot: dialog }

forms:
  - name: expense
    table: expenses
    mode: insert
    title: "New Expense"
    layout: grid
    columns: 2
    fields:
      date:
        type: date
        required: true
        default: "today()"
        label: "Date"
      vendor:
        type: text
        required: true
        label: "Vendor"
        placeholder: "Business or person"
        help: "Who received the payment"
      category:
        type: combo
        required: true
        label: "Category"
        source:
          query: "SELECT id, name FROM categories WHERE active = 1 ORDER BY name"
      department:
        type: combo
        label: "Department"
        store: false
        options: [Operations, Engineering, Sales, Marketing]
      project:
        type: combo
        label: "Project"
        source:
          query: "SELECT id, name FROM projects WHERE dept = ${form://expense/department}"
          params:
            dept: "form://expense/department"
          refresh_on: [department]
      amount:
        type: money
        required: true
        min: 0
        label: "Amount"
      receipt:
        type: photo
        label: "Receipt Photo"
        purpose: receipt
      notes:
        type: memo
        label: "Notes"
        placeholder: "Optional details"
    validate:
      - { expr: "=amount > 0", message: "Amount must be positive" }
      - { expr: "=LEN(vendor) >= 2", message: "Vendor name too short" }
    on_commit: "script:after_save"

data:
  backend: sqlite
  path: "$STATE/expenses/"
  schema:
    tables:
      expenses:
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: date, type: date, required: true }
          - { name: vendor, type: text, required: true }
          - { name: category_id, type: ref, references: categories.id }
          - { name: amount, type: money, required: true }
          - { name: receipt, type: blob }
          - { name: notes, type: memo }
        indexes:
          - { name: ix_date, columns: [date] }
          - { name: ix_category, columns: [category_id] }
      categories:
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: name, type: text }
          - { name: budget, type: money }
          - { name: active, type: bool, default: true }
      projects:
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: name, type: text }
          - { name: dept, type: text }
  memory: { budget_bytes: 64MiB, cache_rows: 20000, eviction: lru }
  advisor: { enabled: true, mode: auto }

sheet:
  name: Spend
  ranges:
    ThisMonth: "container.query(\"SELECT * FROM expenses WHERE date >= date('now','start of month')\")"
    ByCategory: "container.query(\"SELECT category_id, SUM(amount) AS total FROM expenses GROUP BY category_id\")"
  cells:
    B2: "=SUM(ThisMonth[amount])"
    B3: "=COUNT(ThisMonth[id])"
    B4: "=AVG(ThisMonth[amount])"
  functions: [SUM, COUNT, AVG]
  recalc: on_commit

plugins:
  - { name: report, kind: reporting }

displays:
  profiles:
    customer:
      output: hdmi-1
      role: audience
      distance_m: 2.5
      size_in: 32
  projections:
    - profile: customer
      view: spend/board
      style: audience_large
      filter: current_month_only
      interactive: false

publish:
  views:
    - { name: monthly, format: xslt, source: ByCategory }
    - { name: export, format: csv, source: expenses, kind: export }

sync:
  enabled: true
  provider: webdav
  mode: bidirectional
  schedule: "*/10 * * * *"

search: { enabled: true, sources: [expenses] }

scripts:
  - name: after_save
    ext: .ps
    mode: vm
    inline: |
      from "lib:gen-sheet" import sheet
      from "lib:cppux-display" import display
      def run(rec):
          sheet.recalc("Spend")
          display.publish("customer", view="spend/board")

build:
  artifacts:
    - { kind: application_image, target: linux, compiler: gcc }
    - { kind: cppux_backend, host: cppux/v2, serve: gen_webserver }
```

### 11.3 Analog Clock with Bible Verse

A full-screen analog clock displaying the current day and time, with a rotating Bible verse at the bottom. Uses the `render` surface for custom drawing, the sheet engine for time-derived values, and a display projection for wall-mounted output.

```yaml
apiVersion: genapp/v1
kind: application
metadata:
  name: analog_clock
  version: 1.0.0
  category: utility
  description: "Large analog clock with day, time, and Bible verse"

window:
  title: "Analog Clock"
  width: 1920
  height: 1080
  resizable: false
  theme: dark
  accent_color: "#D4AF37"

layout:
  toolbar:
    style: minimal
    groups:
      - name: controls
        items:
          - { id: prev_verse, icon: arrow_back, action: "script:prev_verse" }
          - { id: next_verse, icon: arrow_forward, action: "script:next_verse" }
          - { id: fullscreen, icon: display_settings, action: "script:toggle_fullscreen" }

components:
  - ref: panel
    id: clock_face
    slot: main

data:
  backend: memory
  schema:
    tables:
      verses:
        columns:
          - { name: id, type: int, primary_key: true }
          - { name: reference, type: text }
          - { name: text, type: memo }
        seed:
          - { id: 1, reference: "Psalm 46:10", text: "Be still, and know that I am God." }
          - { id: 2, reference: "Proverbs 3:5-6", text: "Trust in the LORD with all your heart and lean not on your own understanding; in all your ways submit to him, and he will make your paths straight." }
          - { id: 3, reference: "Isaiah 40:31", text: "But those who hope in the LORD will renew their strength. They will soar on wings like eagles; they will run and not grow weary, they will walk and not be faint." }
          - { id: 4, reference: "Jeremiah 29:11", text: "For I know the plans I have for you, declares the LORD, plans to prosper you and not to harm you, plans to give you hope and a future." }
          - { id: 5, reference: "Romans 8:28", text: "And we know that in all things God works for the good of those who love him, who have been called according to his purpose." }
          - { id: 6, reference: "Philippians 4:13", text: "I can do all this through him who gives me strength." }
          - { id: 7, reference: "Joshua 1:9", text: "Have I not commanded you? Be strong and courageous. Do not be afraid; do not be discouraged, for the LORD your God will be with you wherever you go." }
          - { id: 8, reference: "Psalm 23:1", text: "The LORD is my shepherd, I lack nothing." }
          - { id: 9, reference: "Matthew 6:33", text: "But seek first his kingdom and his righteousness, and all these things will be given to you as well." }
          - { id: 10, reference: "John 3:16", text: "For God so loved the world that he gave his one and only Son, that whoever believes in him shall not perish but have eternal life." }
          - { id: 11, reference: "Psalm 118:24", text: "This is the day the LORD has made; let us rejoice and be glad in it." }
          - { id: 12, reference: "Ecclesiastes 3:1", text: "There is a time for everything, and a season for every activity under the heavens." }
      clock_state:
        columns:
          - { name: key, type: text, primary_key: true }
          - { name: value, type: int }
        seed:
          - { key: "verse_index", value: 0 }

sheet:
  name: Clock
  ranges:
    Verses: container.table("verses")
  cells:
    H1: "=HOUR(NOW())"
    M1: "=MINUTE(NOW())"
    S1: "=SECOND(NOW())"
    D1: "=TEXT(NOW(), 'dddd')"
    T1: "=TEXT(NOW(), 'h:mm:ss AM/PM')"
    VI: "=container.read_clock_state('verse_index').value"
    VR: "=INDEX(Verses[reference], VI + 1)"
    VT: "=INDEX(Verses[text], VI + 1)"
    VC: "=COUNT(Verses[id])"
  functions: [HOUR, MINUTE, SECOND, NOW, TEXT, INDEX, COUNT]
  recalc: auto

displays:
  profiles:
    wall:
      output: hdmi-1
      role: audience
      distance_m: 4.0
      size_in: 55
  projections:
    - profile: wall
      view: clock/full
      style: wall_clock
      interactive: false

scripts:
  - name: clock_render
    ext: .ps
    mode: aot
    inline: |
      from "lib:gen-sheet" import sheet
      from "lib:gen-container" import container
      from "lib:cppux-uxdom" import ux
      import math

      def draw_clock(surface, width, height):
          cx = width / 2
          cy = height / 2
          radius = min(cx, cy) * 0.85

          # Clock face
          surface.fill_circle(cx, cy, radius, "#1A1512")
          surface.stroke_circle(cx, cy, radius, "#D4AF37", 3.0)

          # Hour markers
          for i in range(12):
              angle = math.radians(i * 30 - 90)
              inner = radius * 0.85
              outer = radius * 0.95
              x1 = cx + inner * math.cos(angle)
              y1 = cy + inner * math.sin(angle)
              x2 = cx + outer * math.cos(angle)
              y2 = cy + outer * math.sin(angle)
              surface.stroke_line(x1, y1, x2, y2, "#D4AF37", 3.0)

          # Minute markers
          for i in range(60):
              if i % 5 == 0:
                  continue
              angle = math.radians(i * 6 - 90)
              inner = radius * 0.90
              outer = radius * 0.95
              x1 = cx + inner * math.cos(angle)
              y1 = cy + inner * math.sin(angle)
              x2 = cx + outer * math.cos(angle)
              y2 = cy + outer * math.sin(angle)
              surface.stroke_line(x1, y1, x2, y2, "#6B5B3E", 1.0)

          # Hour numbers
          for i in range(12):
              num = i + 1
              angle = math.radians(i * 30 - 90)
              nr = radius * 0.72
              nx = cx + nr * math.cos(angle)
              ny = cy + nr * math.sin(angle)
              surface.text_centered(nx, ny, str(num), "#D4AF37", 28)

          # Hands
          h = sheet.cell("Clock", "H1") % 12
          m = sheet.cell("Clock", "M1")
          s = sheet.cell("Clock", "S1")

          # Hour hand
          h_angle = math.radians((h + m / 60.0) * 30 - 90)
          h_len = radius * 0.50
          surface.stroke_line(cx, cy,
              cx + h_len * math.cos(h_angle),
              cy + h_len * math.sin(h_angle),
              "#D4AF37", 5.0)

          # Minute hand
          m_angle = math.radians((m + s / 60.0) * 6 - 90)
          m_len = radius * 0.70
          surface.stroke_line(cx, cy,
              cx + m_len * math.cos(m_angle),
              cy + m_len * math.sin(m_angle),
              "#C0A050", 3.0)

          # Second hand
          s_angle = math.radians(s * 6 - 90)
          s_len = radius * 0.78
          surface.stroke_line(cx, cy,
              cx + s_len * math.cos(s_angle),
              cy + s_len * math.sin(s_angle),
              "#CC3333", 1.5)

          # Center cap
          surface.fill_circle(cx, cy, 8, "#D4AF37")

      def render_frame():
          w = 1920
          h = 800
          surface = ux.surface("clock_face", w, h)
          draw_clock(surface, w, h)

          # Day and time below clock
          day = sheet.cell("Clock", "D1")
          time_str = sheet.cell("Clock", "T1")
          surface.text_centered(w / 2, h - 120, day, "#D4AF37", 36)
          surface.text_centered(w / 2, h - 75, time_str, "#C0A050", 28)

          # Bible verse at bottom
          ref = sheet.cell("Clock", "VR")
          verse = sheet.cell("Clock", "VT")
          surface.text_centered(w / 2, h - 30, f'"{verse}"', "#9C8874", 18)
          surface.text_centered(w / 2, h - 8, f"— {ref}", "#6B5B3E", 14)

          ux.present("clock_face")

      def tick():
          render_frame()
          ux.after("1s", tick)

      def main():
          render_frame()
          ux.after("1s", tick)
          ux.run()

  - name: prev_verse
    ext: .ps
    mode: vm
    inline: |
      from "lib:gen-container" import container
      from "lib:gen-sheet" import sheet
      def run():
          idx = int(sheet.cell("Clock", "VI"))
          count = int(sheet.cell("Clock", "VC"))
          new_idx = (idx - 1) % count
          container.write_clock_state("verse_index", { value: new_idx })
          sheet.recalc("Clock")

  - name: next_verse
    ext: .ps
    mode: vm
    inline: |
      from "lib:gen-container" import container
      from "lib:gen-sheet" import sheet
      def run():
          idx = int(sheet.cell("Clock", "VI"))
          count = int(sheet.cell("Clock", "VC"))
          new_idx = (idx + 1) % count
          container.write_clock_state("verse_index", { value: new_idx })
          sheet.recalc("Clock")

  - name: toggle_fullscreen
    ext: .ps
    mode: vm
    inline: |
      from "lib:cppux-uxdom" import ux
      def run():
          ux.toggle_fullscreen()

build:
  artifacts:
    - kind: application_image
      target: linux
      compiler: gcc
      link: static
      package: appliance
    - kind: cppux_backend
      host: cppux/v2
      serve: gen_webserver
```

**How this example works:**

- **Data layer:** Two in-memory tables. `verses` holds 12 seeded Bible verses with reference and text. `clock_state` holds mutable state (current verse index).
- **Sheet engine:** The `Clock` sheet computes hour, minute, second, day name, formatted time, and the current verse text/reference from the verse index. `recalc: auto` ensures values update every tick.
- **Rendering:** The `clock_render` script draws the analog clock face using the UXDOM surface API — circle, hour/minute markers, numbered dial, three hands (gold hour, amber minute, red second), and center cap. Below the face it renders the day name, formatted time, and the current Bible verse with attribution.
- **Animation:** `tick()` re-renders every second via `ux.after("1s", tick)`, creating smooth clock motion.
- **Verse navigation:** Toolbar buttons call `prev_verse` / `next_verse` scripts that cycle the verse index modulo the verse count, write the new index to `clock_state`, and trigger sheet recalculation.
- **Projection:** The `wall` display profile targets a 55-inch screen at 4 meters viewing distance. The `wall_clock` stylesheet scales typography for readability at that distance.
- **Packaging:** Built as an appliance image for dedicated kiosk deployment, plus a backend for remote management.

---

## 12. Appendices

### Appendix A — Core Component Slot Contracts

| Component | Default Slot | Other Slots | Events |
|---|---|---|---|
| `text_editor` | `content` (inout, blob) | `title` (inout), `dirty` (out), `word_count` (out) | `change`, `commit` |
| `list_view` | `items` (in, recordset) | `label` (in, text), `selected` (out, uuid) | `select` |
| `table_view` | `items` (in, recordset) | — | `select` |
| `grid_view` | `items` (in, recordset) | — | `select` |
| `tree_view` | `items` (in, recordset) | — | `select` |
| `search_panel` | `results` (in, recordset) | — | `select` |
| `chart_view` | `series` (in, recordset) | — | — |
| `form_view` | — (via config) | — | `commit` |
| `product_grid` | `items` (in, recordset) | `image`, `label`, `price` | `select`, `tap` |
| `cart_view` | `items` (in, recordset) | `count` (out) | `select`, `inc`, `dec`, `void`, `reorder` |
| `payment_panel` | `amount` (in, money) | `token` (inout, text) | `captured`, `declined` |
| `receipt_view` | `record` (in, record) | — | — |
| `order_totals` | `due` (in, money) | `subtotal`, `tax`, `discount` | — |
| `camera_capture` | `input` (in, stream) | `photos` (out) | `captured` |
| `signature_pad` | `signature` (inout, blob) | — | `signed` |
| `spreadsheet_editor` | `model` (in, sheet) | — | `change` |
| `map_view` | `items` (in, recordset) | — | `select` |
| `calendar_view` | `items` (in, recordset) | — | `select` |
| `timeline_view` | `items` (in, recordset) | — | `select` |

### Appendix B — Material Icon Registry

Categories: `file nav editor chart commerce media ai misc`

Inspect: `python gen_application.py icons [--search TERM]`

Common icons: `note_add folder_open save download upload print content_copy content_paste undo redo delete edit search menu close arrow_back arrow_forward home settings sort refresh sync bar_chart show_chart pie_chart point_of_sale shopping_cart payment receipt photo_camera mic videocam smart_toy tv display_settings lock verified gavel restaurant calendar_month person functions calculate`

### Appendix C — Glossary

| Term | Definition |
|---|---|
| **Slot** | Typed directional data port on a component (in/out/inout) |
| **Binding URI** | Reference connecting a UI element to a data source |
| **Wiring map** | Resolved source→consumer graph used during emission |
| **Lineage** | Dependency graph from sheet cells through ranges to columns |
| **Advisor** | Component that derives physical database design from lineage |
| **Projection** | Audience-scoped view of the same UXDOM with different styling |
| **Form** | Structured data entry definition bound to a container table |
| **Flow** | Multi-step interaction sequence (wizard/checklist/pipeline) |
| **Sheet** | Spreadsheet computation model over container data |
| **Artifact** | Build output: image, backend, plugin, or stream |

---

**Part of the GenContainer family · © 2026 Anthony Matarazzo · MIT**
