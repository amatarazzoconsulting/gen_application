# gen_application — Production Manual

![version](https://img.shields.io/badge/gen__application-2.0.0-blue)
![schema](https://img.shields.io/badge/schema-genapp%2Fv2-informational)
![packs](https://img.shields.io/badge/packs-genpack%2Fv1-informational)
![python](https://img.shields.io/badge/python-3.9%2B-3776ab)
![cxx](https://img.shields.io/badge/cxx-CXScript%20ABI%202-orange)
![cpp](https://img.shields.io/badge/C%2B%2B-20-00599c)
![platforms](https://img.shields.io/badge/platforms-linux%20%7C%20windows%20%7C%20macos-lightgrey)
![vault](https://img.shields.io/badge/vault-genetic__cipher%20CNSA%202.0-8e44ad)
![license](https://img.shields.io/badge/license-MIT-green)

**Version 2.0.0 · Schema `genapp/v2` · Pack ABI `genpack/v1`**

---

## Table of contents

1. [Overview](#1-overview)
2. [Installation](#2-installation)
3. [Quick start](#3-quick-start)
4. [CLI reference](#4-cli-reference)
5. [The binding model](#5-the-binding-model)
6. [YAML reference](#6-yaml-reference)
7. [cxx scripting](#7-cxx-scripting)
8. [UXDOM and stylesheets](#8-uxdom-and-stylesheets)
9. [Packs and components](#9-packs-and-components)
10. [System components and virtual tables](#10-system-components-and-virtual-tables)
11. [The vault](#11-the-vault)
12. [The sheet-directed data engine](#12-the-sheet-directed-data-engine)
13. [Artifacts and deployment](#13-artifacts-and-deployment)
14. [Worked examples](#14-worked-examples)
15. [Diagnostics reference](#15-diagnostics-reference)
16. [Output structure](#16-output-structure)
17. [Operations](#17-operations)
18. [Compatibility](#18-compatibility)
19. [Appendices](#19-appendices)

---

## 1. Overview

### 1.1 What it does

`gen_application.py` reads one YAML definition and manufactures a complete application: data layer, plugin components, UXDOM interface with stylesheets, cxx scripts, forms and flows, device input, verification channels, display projections, a spreadsheet model that directs the database engine, publishing views, search and AI, sync, and streaming. With `--compile` it produces a **native application image linked against cppux for the selected OS**, a **cppux backend service**, or both.

### 1.2 The three architectural commitments

| Commitment | Meaning |
|---|---|
| **Sources name their consumers** | All wiring is declared at the data source (table, column, sheet cell, device, verify rule). Components declare behavior only. |
| **The core knows only contracts** | Domain nouns live in packs; OS nouns live behind cppux backends or compile flags. |
| **One model, many lowerings** | The same definition lowers to a local image or a server backend; semantics never change, only the physical profile. |

### 1.3 Pipeline

```
application.yaml (genapp/v2)
   │
   ├─ load & migrate (v1 → v2)
   ├─ resolve packs (genpack/v1)
   ├─ validate (A0xx)
   ├─ resolve bindings (A3xx) ──► wiring map
   ├─ analyze sheet ──► lineage + advisor
   │
   ▼ emit
data/ plugins/ uxdom/ styles/ ui/ scripts/ forms/ flows/
devices/ verify/ displays/ sheet/ publish/ server/
live/ security/ search/ sync/ stream/ app_manifest.json
   │
   ▼ --compile
artifacts/<kind>-<target>/
```

### 1.4 The commit pipeline

Every write — form submit, editor save, device capture, script mutation — flows through one ordered transaction:

```
validate → write → sheet recalc (same txn) → verify → publish → sync outbox → events/live/projection
```

There is no second write door. This is what guarantees that derived values, published artifacts, and projected displays never disagree with stored data.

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
| `gen_data_component.py` | `--gdc` | building the data layer and plugins |
| `gen-desktop` (cxx processor) | `--gen-desktop` | AOT lowering, `.cxb` bytecode, template execution |
| `gcgen` (genetic_cipher) | `--gcgen` | vault key sealing, sealed components |
| cppux runtime | — | running images, hosting backend surfaces |
| gen_webserver | — | backend web mounts, handler tables |

Missing tools produce **warnings**, not failures: emission always succeeds; compilation degrades gracefully.

### 2.3 Install

```bash
git clone https://github.com/amatarazzoconsulting/gen_application.git
cd gen_application
pip install pyyaml
python gen_application.py --version
# gen_application 2.0.0 (genapp/v2)
```

---

## 3. Quick start

```bash
python gen_application.py pack list                       # what's installed
python gen_application.py template --list                 # available starters
python gen_application.py template --kind notes -o notes.yaml
python gen_application.py lint notes.yaml                 # validate + resolve
python gen_application.py wires notes.yaml                # see the wiring diagram
python gen_application.py build notes.yaml -o gen/ --dry-run
python gen_application.py build notes.yaml -o gen/ --compile --artifact application_image
```

---

## 4. CLI reference

```
gen_application.py <command> [options]
```

### 4.1 Commands

| Command | Purpose |
|---|---|
| `build DEFINITION` | Validate, resolve packs, execute cxx templates, emit all layers, optionally compile |
| `lint DEFINITION...` | Validate only; binding resolution, capability checks, sheet lineage |
| `wires DEFINITION` | Print the wiring diagram (source → control.slot, access, currency) |
| `template` | List or emit a starter definition |
| `components` | List the merged component registry with pack provenance |
| `icons` | List or search the Material icon registry |
| `schema` | Print the annotated schema, whole or one section |
| `pack` | `list` · `show ID` · `verify PATH` · `install SRC` |
| `cxx` | `compile FILE [--mode aot\|vm]` · `check FILE` |

### 4.2 `build` options

| Option | Default | Meaning |
|---|---|---|
| `-o, --out DIR` | `gen/<name>` | Output directory |
| `--dry-run` | off | Validate and plan; no writes, no tool invocation |
| `--compile` | off | Build artifacts through the sibling toolchain |
| `--artifact KIND` | all declared | Select artifact kind(s); repeatable |
| `--target OS` | per artifact | `linux` \| `windows` \| `macos` |
| `--compiler C` | per artifact | `gcc` \| `clang` \| `msvc` |
| `--configuration C` | `Release` | `Release` \| `Debug` \| `RelWithDebInfo` |
| `--pack-path DIR` | — | Add a pack search path; repeatable |
| `--gdc PATH` | `$PATH` | Path to `gen_data_component.py` |
| `--gcgen PATH` | `$PATH` | Path to `gcgen` |
| `--gen-desktop PATH` | `$PATH` | Path to the cxx processor |
| `--jobs N` | CPU count | Parallel compile jobs |
| `--no-cache` | off | Bypass the emission cache |
| `--strict` | off | Treat warnings as errors |
| `--report FMT` | `text` | `text` \| `json` diagnostics |

### 4.3 Other command options

- **`lint`** — `--strict`, `--report`, `--pack-path`, `--artifact KIND` (resolve capabilities against that artifact).
- **`wires`** — `--report text|json`, `--pack-path`.
- **`template`** — `--kind NAME`, `--pack ID`, `--name NAME`, `-o/--output PATH`, `--list`, `--force`, `--gen-desktop PATH`.
- **`components`** — `--pack ID`, `--category NAME`, `--report`, `--pack-path`.
- **`icons`** — `--search TERM`.
- **`schema`** — `--section NAME`, `--format yaml|json`.
- **`pack`** — `list [--report]` · `show ID` · `verify PATH` · `install SRC [--force]`.
- **`cxx`** — `compile FILE --mode aot|vm [-o OUT]` · `check FILE`.

### 4.4 Exit codes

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

## 5. The binding model

### 5.1 The rule

> **Container wiring lives in the data section. Components declare behavior. The pack declares a control's data slots once; the app author names the control.**

A column declares which controls read or write it. A table declares which controls consume its rowset and what establishes its current row. Non-container sources (sheet cells/ranges, devices, verify rules) declare consumers at their own site.

### 5.2 Binding URIs

| URI | Resolves to | Example |
|---|---|---|
| `container://<table>[/<col>][?key=&filter=&order=]` | Table, rowset, or column of the current row | `container://documents/title` |
| `sheet://<Model>!<ref>` | Cell (`B3`) or structured range (`Premium[premium]`) | `sheet://Quote!B3` |
| `form://<form>/<field>` | A form field's current value | `form://incident/vin` |
| `component://<id>/<slot>` | A component instance's slot value | `component://editor/dirty` |
| `device://<class>[/<id>]/<channel>` | Typed device stream or sample | `device://scale/weight` |
| `ai://<capability>(<channel>)` | AI channel result | `ai://stt(customer_mic)` |
| `flow://<flow>/<key>` | Flow state | `flow://order/current_id` |
| `session://<key>` | Session state | `session://current/document_id` |
| `spec://<path>` | Read-only spec value | `spec://window/title` |

### 5.3 Declaration forms

**Column level:**

```yaml
- { name: content, type: blob, control: editor }                     # default slot
- { name: title,   type: text, controls: [editor.title, docs.label] }
- { name: premium, type: money,
    controls: [ { id: quote.premium, access: read },
                { id: desk_total, access: read, format: currency } ] }
```

| Key | Meaning |
|---|---|
| `control: <id>[.<slot>]` | Single consumer; omitted slot uses the pack's default |
| `controls: [...]` | Multiple consumers; string shorthand or rich object |
| rich `id` | `control[.slot]` — required |
| rich `access` | `read` \| `readwrite`; default from slot direction (`inout` → readwrite) |
| rich `format` | Display hint (`currency`, `percent`, `date`) |
| rich `filter` / `order` | Rowset shaping for recordset consumers |

**Table level:**

```yaml
tables:
  documents:
    current: { key: session://current/document_id, set_by: docs.select }
    controls: [docs, { id: finder, filter: "title LIKE ${query}" }]
```

| Key | Meaning |
|---|---|
| `current.key` | Session/flow key holding the active row id |
| `current.set_by` | `<control>.<event>` that writes the key. Payload convention: `select` → `$row.id`, `commit` → `$rec.id` |
| `controls` | Recordset consumers (list/grid/table/search/calendar/map views) |

**Forms** wire by `table:` plus field-name → column-name matching (`column:` overrides). They need no column declarations.

### 5.4 Slots — the pack contract

Declared once in `component.yaml`, never in the app:

```yaml
slots:
  content:    { dir: inout, type: blob, default: true, required: true }
  title:      { dir: inout, type: text }
  dirty:      { dir: out,   type: bool }
  word_count: { dir: out,   type: int }
methods: { new: {}, open: { params: { key: uuid } }, save: {} }
events:  { change: { payload: [field, value] }, commit: { payload: [rec] } }
```

Directions: `in` (control reads), `out` (control publishes), `inout` (two-way). A `required: true` slot must be wired somewhere or lint fails A316.

### 5.5 Action grammar

| Form | Dispatches to |
|---|---|
| `<builtin>` | `new open save export undo redo copy paste print scan import open_library` |
| `script:<name>` | A declared script |
| `plugin:<name>.<method>` | Plugin ABI method |
| `component:<id>.<method>` | Component instance method |
| `form:<name>.<verb>` | `open submit next back reset goto.<step>` |
| `flow:<name>.<verb>` | `open next back` |
| `sheet:<Model>.<op>` | `recalc refresh` |
| `display:<profile>.<op>` | `show hide toggle` |
| `set:<uri>=<expr>` | Assign session/flow state; payload vars `$row $value $field $rec` |

Bare builtins resolve to the focused component's method of that name when it exposes one; lint reports the resolution. Prefer explicit targets.

### 5.6 The resolution pass

Between validation and emission the resolver:

1. Indexes symbols: tables/columns, component instances/slots, forms/fields, sheet models/ranges/cells, flows, plugins, scripts, devices, session keys.
2. Resolves every declaration to a typed reference; checks existence, type compatibility, direction, required slots, currency, action targets.
3. Builds the **wiring map** — the single input to emission.
4. Emits `sheet/wiring.json` for audit and CI.

Because emission scans one authoritative site, a passing spec cannot generate an unconnected widget or an ambiguous write path.

---

## 6. YAML reference

```yaml
apiVersion: genapp/v2      # required
kind: application          # required
```

All sections other than `metadata` are optional. Unknown keys are preserved but warned.

### 6.1 `metadata`

| Key | Type | Default | Notes |
|---|---|---|---|
| `name` | string | — | **Required.** `[a-z][a-z0-9_]{0,63}`; used for namespaces, paths, artifacts |
| `version` | semver | `1.0.0` | |
| `category` | token | `productivity` | Open lowercase token. Recommended: `office media productivity utility community commerce reading creative information finance insurance realestate foodservice` |
| `description` | string | `""` | |
| `author` | string | `""` | |
| `license` | string | `MIT` | |
| `icon` | icon id | — | Validated against the Material registry |

### 6.2 `window`

| Key | Default | Notes |
|---|---|---|
| `title` | app name | |
| `width` / `height` | 1280 / 800 | Initial size, px |
| `min_width` / `min_height` | 640 / 480 | |
| `resizable` | `true` | Kiosks set `false` |
| `theme` | `modern` | `modern classic minimal dark`; sets stylesheet variables |
| `accent_color` | `#4A90D9` | Becomes `var(--accent)` |
| `icon` | metadata.icon | |

### 6.3 `layout`

```yaml
layout:
  toolbar:
    style: ribbon              # ribbon | classic | minimal | adaptive
    groups:
      - name: file
        items:
          - { id: save, icon: save, action: "component:editor.save",
              tooltip: "Save", shortcut: "Ctrl+S",
              enabled_when: "component://editor/dirty = true" }
  sidebar:
    position: left             # left | right
    width: 260
    sections: [ { name: nav, widget: tree_view, binds_to: "container://dirs" } ]
  statusbar:
    items: [ { type: label, bind: { text: "sheet://Stats!B2" } } ]
```

Toolbar item keys: `id` (required, unique), `icon` (required, validated), `action` (required), `tooltip`, `shortcut`, `enabled_when` (expression over binding URIs; live-evaluated).

### 6.4 `packs`

```yaml
packs:
  - { id: core, version: "^2" }
  - { id: forms_common, version: "^1" }
  - { id: os_suite, version: "^1", path: ./vendor/os_suite }
```

Resolution order: `--pack-path` → `$GENAPP_PACK_PATH` → `./packs` → `~/.genapp/packs` → embedded core. Later paths shadow earlier by `(kind, name)`; shadowing warns A103.

### 6.5 `requires`

```yaml
requires:
  device.camera: {}                                       # required
  ai.ocr: { optional: true, fallback: manual_entry }
  display.multi: { optional: true, fallback: single_surface }
```

Capabilities are provided by packs. Resolution is per artifact/target. Unmet optional capabilities degrade to the declared fallback (info A402); unmet required capabilities fail A401.

### 6.6 `components`

```yaml
components:
  - { id: editor, ref: text_editor, slot: main, config: { spell_check: true },
      events: { change: "script:mark_dirty" }, when: "session://mode/edit = true" }
```

| Key | Notes |
|---|---|
| `id` | Instance id; defaults to `ref`. Must be unique |
| `ref` | Registry name (pack-provided) |
| `slot` | `main panel sidebar dialog embedded toolbar statusbar` |
| `config` | Behavior/appearance only — **never data wiring** |
| `events` | Event → action-string map (behavior, not data) |
| `when` | Visibility expression |

### 6.7 `data`

```yaml
data:
  backend: sqlite        # mapdb|sqlite|postgresql|mysql|memory|csv|json|xml|yaml|ini
  path: /var/lib/lowl/app/
  uri: "postgres://host/db"
  schema:
    tables:
      documents:
        current: { key: session://current/document_id, set_by: docs.select }
        controls: [docs]
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: title, type: text, required: true, controls: [editor.title] }
          - { name: body, type: blob, sealed: true, control: editor }
          - { name: weight, type: measure, unit: kg }
          - { name: status, type: enum, values: [draft, filed], default: draft }
          - { name: customer_id, type: ref, references: customers.id }
        indexes:
          - { name: ix_status_ts, columns: [status, created_at], covering: [title] }
      files:                                   # system-backed virtual table
        source: { component: "lib:cppux-fs", kind: directory_listing,
                  params: { path: "session://current/dir" }, refresh: on_demand }
        controls: [files]
        columns: [ ... ]
  memory: { budget_bytes: 128MiB, cache_rows: 50000, eviction: lru, on_overflow: spill }
  advisor: { enabled: true, mode: auto }       # auto | suggest | off
  cloud_sync: { enabled: false, provider: s3, sync_mode: bidirectional }
  secondary: { enabled: false, driver: postgresql, uri: "…", role: central }  # central|replica
```

**Column types:** `uuid text memo blob int bigint decimal real money bool date time datetime json measure enum ref`.

**Column flags:** `primary_key required unique default sealed check unit values references control controls`.

**Index keys:** `name columns unique covering kind` (`kind: hash_keys` for MapDB).

**Memory:** `budget_bytes` (accepts `MiB`/`GiB`), `cache_rows`, `eviction: lru|lfu|fifo`, `on_overflow: spill|evict|error`.

**Advisor:** `auto` applies derived indexes to the emitted data definition; `suggest` writes recommendations only; `off` disables.

**Virtual tables:** `source.component` names a cppux system module; `kind` selects the provider view; `params` may contain binding URIs; `refresh: on_demand|periodic|on_event`. Mutations go through cxx scripts followed by `container.refresh("<table>")`.

### 6.8 `vault`

```yaml
vault:
  enabled: true
  cipher_component: genetic_cipher
  algorithm: AES-256-GCM
  hash: SHA-384
  key_wrap: ML-KEM-1024
  key:
    provider: gcgen
    seal: vault/app.key
    unlock: passphrase          # passphrase | keyfile | oidc
    rotation: "P90D"
  scope: { tables: [documents], columns: [title, body] }
  at_rest: true
  in_transit: true
  zeroize_on_lock: true
```

See [§11](#11-the-vault).

### 6.9 `plugins`

```yaml
plugins:
  - { name: calc, kind: calculation }
  - { name: fraud, kind: generic, methods: [score, explain], output_type: shared }
```

| Kind | Default ABI |
|---|---|
| `data_entry` | `validate`, `submit` |
| `calculation` | `evaluate`, `evaluate_set` |
| `graph` | `render` |
| `reporting` | `run_report`, `export` |
| `pos` | `open_sale`, `add_item`, `take_payment` |
| `data_set` | `load`, `filter` |
| `sync` | `push`, `pull`, `resolve_conflict` |
| `generic` | `run` |

Override with `methods`, `sources`, `transforms`, `backends`, `config`. `output_type: shared|static`.

### 6.10 `scripts`

```yaml
scripts:
  - name: autosave
    ext: .cx                 # .cx | .ps | .py | .lowl
    mode: hybrid             # aot | vm | hybrid
    inline: |
      from "lib:gen-container" import container
      def run(): ...
  - { name: nightly, source: scripts/nightly.cx, mode: aot }
```

`aot` → C++20 compiled in; `vm` → `.cxb` bytecode with the embedded VM; `hybrid` → native core plus bytecode periphery. Both backends resolve through the same host registry, verified by `.cxmanifest`.

### 6.11 `forms`

```yaml
forms:
  - name: expense
    table: expenses
    mode: insert              # insert | update | upsert
    key: session://current/expense_id     # required for update
    title: "Expense"
    layout: grid              # grid | stack | columns
    columns: 2
    fields:
      date:   { type: date, required: true, default: "today()" }
      amount: { type: money, required: true, min: 0 }
      dept:   { type: combo, store: false, options: [ops, eng, sales] }
      project:
        type: combo
        source:
          query: "SELECT id,name FROM projects WHERE dept=${form://expense/dept}"
          params: { dept: "form://expense/dept" }
          refresh_on: [dept]
      total: { type: computed, expr: "sheet://Spend!B2" }
    validate:
      - { expr: "=amount > 0", message: "Amount must be positive" }
    on_commit: "script:after_commit"
    publish: [receipt]
    review: false
```

**Field keys (all types):** `type label required unique default placeholder help readonly sealed visible_when mask min max pattern bind provenance column store`.

**Type-specific keys:**

| Type | Keys |
|---|---|
| `text memo` | `mask pattern max_len` (`#`=digit, `A`=letter, `?`=alnum) |
| `int decimal money` | `min max precision` |
| `measure` | `unit` (unit-checked) |
| `date time datetime` | `min max` (expressions allowed) |
| `radio combo check_group` | `options` **or** `source` |
| `slider` | `min max step` |
| `signature photo file blob` | `purpose max_bytes` |
| `barcode` | `symbologies` |
| `computed` | `expr` (never stored) |
| `ref` | `references display_field` |

`store: false` marks transient fields. `source` queries re-run when any `refresh_on` field changes — this is dynamic filtering for combos, radios, and check groups.

### 6.12 `flows`

```yaml
flows:
  - name: intake
    kind: wizard              # wizard | checklist | pipeline
    state_table: flow_state
    steps:
      - { id: identity, form: demographics }
      - { id: injury,   form: injury_detail, when: "form://incident/injury = TRUE" }
      - { id: photos,   component: photos }
      - { id: review,   form: review_submit, review: true }
    branch: [ { when: "sheet://Triage!B2 = TRUE", goto: urgent } ]
    on_complete: "plugin:claims.file"
```

Steps reference a `form`, a composed `component`, or a `script`. State persists in `state_table`, so long sessions survive restarts.

### 6.13 `devices`

```yaml
devices:
  - { class: scale, bind: "form://vitals/weight", transport: serial, manual_override: true }
  - { class: camera, id: doc_cam, transport: usb, purpose: documents }
  - { class: card_reader, id: terminal, transport: hid, bind: "component://pay/token" }
```

| Key | Notes |
|---|---|
| `class` | Pack-provided token; embedded set in [Appendix C](#appendix-c-device-classes) |
| `id` | Disambiguates multiple devices of one class |
| `bind` | `form://…` or `component://id/slot` |
| `transport` | `hid serial usb ble network camera mic system` |
| `driver` | Override the pack default |
| `sample_hz` | Streaming devices |
| `manual_override` | Default `true` |
| `provenance` | Default `true` — records `{value, source, ts, operator}` |

### 6.14 `verify`

```yaml
verify:
  - name: vin_ocr
    channel: "ai://ocr(doc_cam)"
    field: "form://policy_lookup/vin"
    comparator: exact         # exact | fuzzy | regex | range | sheet
    tolerance: 0.9            # for fuzzy
    policy: confirm           # flag | confirm | block
    auto_write: false         # locked default
    audit: true
    controls: [checks]
```

`flag` marks the field, `confirm` requires operator resolution, `block` prevents commit. Every mismatch and resolution is audited. **`auto_write` defaults to false and should stay false for human-entered data.**

### 6.15 `displays`

```yaml
displays:
  profiles:
    operator: { output: hdmi-0, role: operator }
    panel:    { output: integrated, role: operator, compact: true }
    customer: { output: hdmi-1, role: audience, distance_m: 2.5, size_in: 32 }
  projections:
    - { profile: customer, view: intake/review, style: tv_large,
        filter: current_record_only, interactive: false, transport: local }
```

Profiles: `output`, `role: operator|audience|supervisor`, `distance_m`, `size_in`, `dpi`, `compact`. Projections: `view`, `style`, `filter` (`current_record_only` or an expression), `interactive`, `transport: local|cppux_binary`.

### 6.16 `sheet`

```yaml
sheet:
  name: Quote
  engine: calc
  inputs:                                   # scopes bare names in formulas
    base_rate: "form://quote_inputs/base_rate"
  ranges:
    Policies: container.table("policies")
    AtRisk:   Policies.where("claims_3y >= 2")
    ByRegion:
      query: container.query("SELECT region, SUM(premium) FROM policies GROUP BY region")
      controls: [chart.series]
  cells:
    B2: "=base_rate * territory_factor"
    B3: { formula: "=IF(claims_3y >= 2, B2 * 1.25, B2)", controls: [quote.premium] }
  computed_columns:
    policies.risk_score: "=IF(claims_3y >= 2, 1.5, 1.0)"
  functions: [SUM, AVG, COUNT, IF, PMT]
  sets: [region, quarter]
  recalc: on_commit                         # auto | on_commit | batch | manual
  advisor: inherit
  server: { lower: auto, refresh: "*/15 * * * *" }   # auto|procedures|views|handlers|off
```

See [§12](#12-the-sheet-directed-data-engine).

### 6.17 `publish`

```yaml
publish:
  views:
    - { name: receipt, format: xhtml, kind: receipt, source: orders, trigger: on_commit }
    - { name: monthly, format: xslt, source: ByRegion }
    - { name: flyer, format: xhtml, kind: form_print, source: listings,
        template: templates/flyer.xhtml }
```

`format: xhtml xslt html json csv xml` · `kind: report receipt label form_print review export` · `trigger: manual on_commit schedule` (+ `schedule` cron) · `columns`, `template`, `transform`.

### 6.18 `live`

```yaml
live: { enabled: true, transport: cppux_binary, port: 9092, rate_hz: 30,
        inputs: [sensor_a], outputs: [display_state], backpressure: drop_oldest }
```

`backpressure: drop_oldest | block | latest`.

### 6.19 `security`

```yaml
security:
  require_auth: true
  auth: { provider: oidc, roles: [agent, adjuster, admin] }   # local | oidc | pam
  allow_clipboard_read: false
  allow_clipboard_write: true
  document: { copy: allow, cut: allow, paste: allow, print: audit,
              watermark: true, drm: false }                   # allow | deny | audit
  encryption: { at_rest: true, in_transit: true, cipher_component: genetic_cipher }
  audit: { enabled: true, append_only: true, sink: audit_log }
  privacy: { consent_field: "form://review/consent", retention: "P7Y",
             redact_on_projection: true }
```

### 6.20 `search` and `ai`

```yaml
search: { enabled: true, index_backend: local, fuzzy: true, sources: [documents] }
ai:
  enabled: true
  provider: hybrid            # local | cloud | hybrid
  scope: current_dataset
  capabilities: [summarize, rewrite, suggest, compare, classify, stt, ocr]
  channels:
    customer: { source: "device://mic/customer_mic", capability: stt, on_device: true }
    clerk:    { source: "device://mic/clerk_mic", capability: suggest }
```

### 6.21 `sync`

```yaml
sync:
  enabled: true
  provider: gen_sync          # s3 | webdav | gen_sync | postgres | rest
  endpoint: "https://central.example/gen"
  mode: bidirectional         # bidirectional | push | pull
  conflict_resolution: policy # ask_user | policy | server_wins | client_wins
  policy: { observations: append_only, customers: clerk_wins }
  schedule: "*/5 * * * *"
  outbox: true
```

### 6.22 `stream`

```yaml
stream: { enabled: true, port: 9091, protocol: cppux/v2, compression: zstd,
          title: "My App", web_script: scripts/web.ps, web_mount: /app }
```

### 6.23 `build`

```yaml
build:
  artifacts:
    - kind: application_image
      target: linux            # linux | windows | macos
      compiler: gcc            # gcc | clang | msvc
      configuration: Release
      link: static             # static | shared
      scripts: hybrid          # default script mode for this artifact
      package: portable        # portable | appimage | msi | app_bundle | appliance
    - kind: cppux_backend
      host: cppux/v2
      serve: gen_webserver
      surface: [uxdom, styles, icons]
    - { kind: cppux_plugin }
    - { kind: glob_component }
    - { kind: binary_stream }
    - { kind: web_component }
```

---

## 7. cxx scripting

### 7.1 Language shape

CXScript is Python-like with typed `def` contracts. Capabilities enter only through `import`:

```python
from "lib:cppux-netinfo" import netinfo:
    def networks() -> array
    def connect(ssid: str, key: str) -> bool callback done(ok, err)
```

Both AOT and VM resolve imports through the same host registry; both sides verify against the same `.cxmanifest` (ABI version, signatures, symbols, contract).

### 7.2 Gen-time API (`lib:gen`) — build sandbox

```python
from "lib:gen" import gen

def generate():
    spec = gen.spec                 # parsed application.yaml
    cfg  = gen.config               # this component's config
    gen.icon("save")                # validated Material lookup
    gen.emit("ui/panel.cpp", f"...{interpolation}...")
    gen.emit_yaml("plugins/x.yaml", {...})
    gen.diag("A310", "range has no index hint", level="warn")
```

Sandbox: only `gen.*` natives — no device, network, or clock. Emission is deterministic and cached by `(spec_hash, pack_hash)`.

### 7.3 Literals

| Literal | Lowers to |
|---|---|
| `form:` | UXDOM form + columns/constraints + validation + bindings |
| `sheet:` | ranges/cells/lineage; advisor input; server lowering |
| `uxdom:` | DOM builder calls → `.uxd` + widget tree |
| `style:` | `.cxs` rules |
| `on <event> as x:` | event/stream handler |
| `requires` | capability declaration |
| measure literals | `72.5 kg`, `120 mmHg` — unit-checked |
| `bind` | two-way wiring across UXDOM ↔ container ↔ sheet ↔ device |

### 7.4 Runtime modules

| Module | Purpose |
|---|---|
| `lib:gen-container` | `query execute read_* write_* refresh uuid max transform transaction` |
| `lib:gen-sheet` | `cell range eval recalc recalc_on_commit` |
| `lib:gen-session` | `get set push pop` |
| `lib:gen-sec` | `vault.unlock/lock`, `elevate`, guards |
| `lib:gen-ai` | `complete stt ocr compare classify` |
| `lib:gen-sync` | `push pull resolve_conflict` |
| `lib:cppux-uxdom` | `show dialog prompt confirm choice selection current playhead` |
| `lib:cppux-display` | `publish` (projection via `publish_surface`) |

System modules: see [§10](#10-system-components-and-virtual-tables).

### 7.5 The `.ps` lane

`.ps` compiles to `.cxb` and runs in the embedded VM. Use it for hot-loadable logic and gen_webserver page components:

```python
from "lib:gen-sheet" import sheet
from "lib:gen-container" import container

def on_key(key):
    expr = session.get("calc/expr") or ""
    if key == "=":
        value = sheet.eval(expr)
        container.write_tape(container.uuid(), { "line": f"{expr} = {value}" })
    else:
        session.set("calc/expr", expr + key)
    sheet.recalc("Calc")
```

**Rule of thumb:** real-time paths (audio callbacks, device sampling) use `aot`; UI logic, user extensions, and web pages use `vm`/`.ps`; production apps use `hybrid`.

---

## 8. UXDOM and stylesheets

### 8.1 Documents

Retained-mode XML (`.uxd`). Nodes map to cppux widgets or pack components. Bindings appear as attributes derived from the wiring map:

```xml
<window title="Notes" theme="modern">
  <toolbar style="minimal">
    <group name="file">
      <item id="save" icon="save" action="component:editor.save"
            enabled_when="component://editor/dirty = true"/>
    </group>
  </toolbar>
  <list_view id="docs" slot="sidebar"
      bind:items="container://documents"
      bind:label="container://documents/title"
      on:select="set:session://current/document_id=$row.id"/>
  <text_editor id="editor" slot="main"
      bind:title="container://documents/title"
      bind:content="container://documents/content"/>
  <statusbar><label bind:text="component://editor/word_count"/></statusbar>
</window>
```

The same document renders natively (image), streams over `cppux/v2` (backend), and transforms via XSLT to XHTML (publish/web).

### 8.2 Stylesheets (`.cxs`)

```css
:root { --accent: #4A90D9; --danger: #C0392B; --font-body: 12pt; }
field { font: var(--font-body); padding: 8px; }
field:invalid { border: 2px solid var(--danger); }
field[readonly] { opacity: 0.7; }

@display(role == audience, distance >= 2m) {
  field label { font-size: 28pt; }
  field value { font-size: 34pt; }
  toolbar, sidebar { visibility: hidden; }
}
@display(compact) { form { columns: 1; } }
```

Selectors: type, `#id`, `.class`, `[attr]`, states `:focus :invalid :readonly :disabled`. `@display` queries resolve per projection profile.

---

## 9. Packs and components

### 9.1 Layout

```
packs/<id>/
  pack.yaml
  apps/<kind>/{template.cxx | template.yaml}
  components/<ref>/{component.yaml, component.cxx, default.cxs}
  features/<ref>/{feature.yaml, feature.cxx}
```

### 9.2 `pack.yaml`

```yaml
id: os_suite
version: 1.0.0
abi: genpack/v1
provides: [learning.dict, media.video, music.daw, fs.read, pkg.read]
requires: [core]
```

### 9.3 `component.yaml`

```yaml
category: editor
kind: shell                  # shell | plugin
slots:
  content: { dir: inout, type: blob, default: true, required: true }
methods: [new, open, save]
events:
  commit: { payload: [rec] }
config_schema:
  spell_check: { type: bool, default: false }
requires: []
```

### 9.4 Verification

`pack verify PATH` checks the manifest ABI, runs `cxx check` on every component script, and validates the capability graph. Load-time verification uses `.cxmanifest` on both producer and consumer.

---

## 10. System components and virtual tables

### 10.1 Module catalog

| Module | Provides |
|---|---|
| `lib:cppux-fs` | `list stat read write copy move rename mkdir trash pick_file pick_dir open_with home parent` |
| `lib:cppux-pkg` | `installed available sync_indexes install remove upgrade upgradable verify_signature verify_installed launch` |
| `lib:cppux-sysinfo` | `os arch memory disk mounts` |
| `lib:cppux-http` | `get_json post_json download` |
| `lib:cppux-media` | `probe thumbnail transcode` |
| `lib:cppux-mail` | `fetch send attach` |
| `lib:cppux-midi` | `ports clock_start clock_stop all_notes_off send` |
| `lib:cppux-audio` | `set_tempo set_swing play stop record_arm capture_midi launch metronome reload_clip` |
| `lib:cppux-render` | `submit submit_audio status` |
| `lib:cppux-dict` | `define speak` |
| `lib:cppux-corpus` | `zim_reader article lookup` |

### 10.2 Virtual tables

A table may be sourced from a system module instead of a database file:

```yaml
files:
  source: { component: "lib:cppux-fs", kind: directory_listing,
            params: { path: "session://current/dir", hidden: "session://view/hidden" },
            refresh: on_demand }
  current: { key: "session://current/file_id", set_by: files.select }
  controls: [files]
  columns:
    - { name: name, type: text, controls: [files.label] }
    - { name: size, type: bigint }
```

Columns and consumer declarations work identically to stored tables. Reads go through the module; **mutations go through cxx scripts** followed by `container.refresh("<table>")`, which re-queries the provider and pushes change events to bound controls.

---

## 11. The vault

### 11.1 Model

The vault is an envelope around the data layer, not a separate store. Declare it once, mark columns `sealed: true`, and the generator routes those columns through `genetic_cipher` with a `gcgen`-sealed key.

| Key | Values / meaning |
|---|---|
| `cipher_component` | Crypto provider (`genetic_cipher`) |
| `algorithm` | `AES-256-GCM` (CNSA 2.0) |
| `hash` | `SHA-384` / `SHA-512` |
| `key_wrap` | `ML-KEM-1024` post-quantum encapsulation |
| `key.provider` | `gcgen` |
| `key.seal` | Path to the sealed key blob |
| `key.unlock` | `passphrase` \| `keyfile` \| `oidc` |
| `key.rotation` | ISO-8601 duration (`P90D`) |
| `scope.tables` / `scope.columns` | Envelope coverage |
| `at_rest` / `in_transit` | Envelope behavior |
| `zeroize_on_lock` | Wipe session keys on lock |

### 11.2 Semantics

- Plaintext exists only inside an authenticated, unlocked session.
- Writes re-encrypt inside the same transaction.
- The sheet computes over plaintext in-session; derived columns are sealed if marked.
- Audience projections redact sealed fields by construction (`privacy.redact_on_projection`).
- `glob_component` artifacts are sealed for redistribution.

### 11.3 Lock/unlock

```python
from "lib:gen-sec" import vault
def unlock():
    vault.unlock(passphrase=prompt("Vault passphrase"))
def lock():
    vault.lock()          # zeroizes session keys if configured
```

---

## 12. The sheet-directed data engine

### 12.1 Dynamic ranges

Ranges are named queries with dynamic extent — they grow and shrink with the table. Reference columns as `Range[col]`, never fixed cell spans.

### 12.2 Inputs

Formulas never guess scope. Bare identifiers resolve through `inputs:`:

```yaml
inputs: { amount: "form://loan_terms/amount", rate: "form://loan_terms/rate" }
cells:  { B2: "=PMT(rate/12, term_years*12, -amount)" }
```

### 12.3 Lineage → physical design

The analyzer extracts cell → range → column/filter/aggregate dependencies and writes `sheet/lineage.json`. The advisor turns that into `sheet/advisor.json`:

| Lineage fact | Generated artifact |
|---|---|
| Range filters on `status`, `ts` | SQLite covering index; **MapDB `Keys...` selection** for `GenContainer<T, Keys...>` |
| `SUM/AVG/COUNT` over a hot range | Incrementally maintained aggregate (delta on write) |
| Per-row computed column | AOT computed column or trigger-maintained column |
| Rarely referenced column | Excluded from hot cache under `data.memory` budget |

`advisor.mode: auto` applies these to the emitted data definition; `suggest` emits recommendations only.

### 12.4 Server lowering

The same model compiles for server backends:

- aggregate cells → SQL views / materialized views (`refresh` schedule)
- procedural blocks → stored procedures
- handler blocks → CXScript handlers stored in GenContainer tables (gen_webserver)
- `publish` views format those views via XSLT

### 12.5 Transactions and round-trip

`recalc: on_commit` runs inside the write transaction — no torn reads. Editing the live sheet in `spreadsheet_editor` parses back into the model, lints, and regenerates indexes/procedures as a diffed migration.

---

## 13. Artifacts and deployment

| | `application_image` | `cppux_backend` |
|---|---|---|
| Contains | Executable + UXDOM/styles/assets + embedded `.cxb` + data layer + sealed components | Service binary + surface assets published as data |
| Presentation | In-process cppux render | `publish_surface` → `cppux/v2` stream; gen_webserver mount |
| Data posture | Local-first + optional sync | Central container; thin frontends |
| Sheet lowering | Local physical design | Procedures / views / handler tables |
| Packaging | `portable appimage msi app_bundle appliance` | Service bundle + web definition |

Also: `cppux_plugin` (in-process component), `glob_component` (sealed), `binary_stream`, `web_component`.

**OS retargeting** uses the cppux single application header with compile flags only. One generated source set; `target`/`compiler` select flags and the cppux device/font backend. The cxx host registry is identical across OSes.

**`package: appliance`** emits a payload manifest consumable by gen_desktop/gen_kernel for OS-image inclusion.

---

## 14. Worked examples

### 14.1 Gallery

| Tier | Application | Demonstrates |
|---|---|---|
| Simple | `notes` | Currency, slot wiring, dirty-state toolbar |
| Simple | `tip_calc` | Sheet-only, memory backend, computed fields |
| Variant | `notes_db` | Backend swap, relations, indexes, advisor |
| Variant | `notes_vault` | Vault envelope, sealed columns, lock/unlock |
| Variant | `notes_calc` | Computed columns, aggregates, calc plugin |
| Medium | `expense_tracker` | Cascading combos, sheet indexes, reporting, sync |
| Complex | `guardline_auto` | Insurance: FNOL wizard, quoting, OCR verify, desk projection |
| Complex | `meridian_lending` | Lending: DTI/LTV/PMT, income verify, e-sign, nightly procedures |
| Complex | `harbor_realty` | Real estate: live CMA, MLS sync, flyers, TV gallery |
| Complex | `quickbite_kiosk` | Kiosk: POS, sheet totals, kitchen projection, tokenized payment |
| OS | `file_explorer` | Virtual tables over `lib:cppux-fs`, embedded cxx file ops |
| OS | `app_manager` | `lib:cppux-pkg`, elevation, signature verify, install wizard |
| Suite | dictionary · encyclopedia · ai_assistant · web_search · calculator · sheets · mail · contacts · photos · video_maker · daw | `packs/os_suite` |

Full definitions live in `examples/`; the four complex walkthroughs and the OS suite are in the README.

### 14.2 `notes` — minimal

```yaml
apiVersion: genapp/v2
kind: application
metadata: { name: notes, category: office }
window: { title: "Notes", theme: modern }
layout:
  toolbar:
    style: minimal
    groups:
      - name: file
        items:
          - { id: new,  icon: note_add, action: "component:editor.new" }
          - { id: save, icon: save,     action: "component:editor.save",
              enabled_when: "component://editor/dirty = true" }
          - { id: find, icon: search,   action: "component:finder.open" }
  statusbar:
    items: [ { type: label, bind: { text: "component://editor/word_count" } } ]
components:
  - { id: docs,   ref: list_view,    slot: sidebar }
  - { id: editor, ref: text_editor,  slot: main, config: { spell_check: true } }
  - { id: finder, ref: search_panel, slot: dialog }
data:
  backend: mapdb
  path: /var/lib/lowl/notes/
  schema:
    tables:
      documents:
        current: { key: "session://current/document_id", set_by: docs.select }
        controls: [docs, { id: finder, filter: "title LIKE ${query}" }]
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: title, type: text, controls: [editor.title, docs.label] }
          - { name: content, type: blob, control: editor }
          - { name: updated_at, type: datetime, default: "now()" }
search: { enabled: true, sources: [documents] }
build: { artifacts: [ { kind: application_image, target: linux, compiler: gcc } ] }
```

### 14.3 `notes_vault` — the same app, encrypted

Only `vault:`, `sealed:`, `security:`, and two scripts differ:

```yaml
vault:
  enabled: true
  cipher_component: genetic_cipher
  algorithm: AES-256-GCM
  hash: SHA-384
  key_wrap: ML-KEM-1024
  key: { provider: gcgen, seal: vault/notes.key, unlock: passphrase, rotation: "P90D" }
  scope: { tables: [documents], columns: [title, content] }
  at_rest: true
  zeroize_on_lock: true
data:
  schema:
    tables:
      documents:
        columns:
          - { name: title,   type: text, sealed: true, controls: [editor.title, docs.label] }
          - { name: content, type: blob, sealed: true, control: editor }
security:
  require_auth: true
  audit: { enabled: true, append_only: true, sink: audit_log }
  document: { copy: audit, print: deny, watermark: true }
```

### 14.4 `notes_calc` — adding calculation

```yaml
sheet:
  name: Stats
  ranges:
    Documents: container.table("documents")
    Long:      Documents.where("words >= 500")
  cells:
    B2: "=SUM(Documents[words])"
    B3: "=AVG(Documents[reading_min])"
    B4: "=COUNT(Long[id])"
  computed_columns:
    documents.words: "=LEN(content) - LEN(REPLACE(content,' ','')) + 1"
    documents.reading_min: "=words / 200.0"
  functions: [SUM, AVG, COUNT, LEN, REPLACE]
  recalc: on_commit
plugins: [ { name: calc, kind: calculation } ]
data: { advisor: { enabled: true, mode: auto } }
```

The advisor sees `Long` filtering on `words` and the aggregates → generates `documents(words)` plus incremental maintenance. **These variants compose**: database + vault + calculation is an encrypted, relational, self-calculating notes app.

### 14.5 Reading a complex wiring diagram

```bash
python gen_application.py wires examples/guardline_auto.yaml
```

```
table policies  current=session://current/policy_id set_by=policy_form.commit
  premium -> quote.premium [read]
  risk_score -> quote.risk [read]
table claims  current=session://current/claim_id set_by=claims_grid.select
  rowset -> claims_grid.items
table claim_docs
  rowset -> docs.items  filter=claim_id = ${session://current/claim_id}
  kind -> docs.label [read]
sheet cell B3 -> quote.premium
```

Panels bind at the sheet (live derived values); grids bind at the table (recordsets); forms bind by name (commit paths). Three declaration sites, one rule.

---

## 15. Diagnostics reference

### 15.1 A0xx — spec and validation

| Code | Meaning |
|---|---|
| A001 | Definition unreadable or not a mapping |
| A002 | `apiVersion` must be `genapp/v2` (or `genapp/v1`) |
| A003 | `kind` must be `application` |
| A010 | v1 spec migrated (warning) |
| A020 / A021 | Section must be a mapping / list |
| A030 | `metadata.name` missing or malformed |
| A031 / A032 | Invalid theme / unknown window icon |
| A033 | Invalid toolbar style |
| A034 / A035 / A036 | Toolbar id missing-duplicate / unknown icon / missing action |
| A040 / A041 | Unknown component ref / invalid slot or duplicate id |
| A042 / A043 / A044 | Unknown backend / invalid column type / measure without unit |
| A045 | Invalid plugin kind |
| A046 / A047 / A048 | Invalid script ext / mode / missing body or source |
| A050 / A051 / A052 / A053 | Form missing name-table / invalid field type / computed without expr / measure without unit |
| A054 / A055 | Invalid flow kind / flow without steps |
| A056 / A057 / A058 | Invalid verify comparator / policy / `auto_write=true` discouraged |
| A059 | Invalid `sheet.recalc` |
| A090 / A091 | Unknown template / output exists without `--force` |

### 15.2 A1xx — packs

| Code | Meaning |
|---|---|
| A101 | Pack not found |
| A103 | Pack shadowed, or install target exists without `--force` |
| A104 | Manifest unreadable or wrong ABI |

### 15.3 A2xx — cxx

| Code | Meaning |
|---|---|
| A201 | Template/script cxx execution failed |
| A204 | cxx processor not found; fallback used or check skipped |

### 15.4 A3xx — bindings and sheet

| Code | Meaning |
|---|---|
| A312 | Control not composed, or binding URI unresolved |
| A314 | Column type incompatible with slot type |
| A315 | Access violates slot direction |
| A316 | Required slot unwired |
| A317 | Editable column controls without `current`, or `mode: update` without `key` |
| A318 | Form field has no matching column |
| A319 | Action target not composed/defined, or unknown action kind |
| A321 | Slot missing from contract, or no default slot |
| A322 | Writable slot bound to two sources |
| A323 | `current.set_by` malformed or event not emitted |

### 15.5 A4xx / A5xx / A6xx

| Code | Meaning |
|---|---|
| A402 | Optional capability → fallback (info) |
| A403 | Device class not in embedded registry (pack-provided?) |
| A501 | Display profile not defined |
| A601 | Unknown artifact kind |
| A602 | Invalid target, or required tool/CMake not found |
| A603 | Invalid compiler |
| A604 | Tool invocation failed |

`lint --report json` emits `{level, code, message, path}` for machine consumption.

---

## 16. Output structure

```
gen/<name>/
  app_manifest.json            # generator, spec hash, pack provenance, capabilities, artifacts, file hashes
  data/<name>_data.yaml        # gen_container definition (advisor-applied)
  plugins/<plugin>.yaml
  uxdom/<name>.uxd
  styles/<name>.cxs
  ui/<name>_shell.hpp/.cpp     # loader shell: window + dispatch + uxdom.load
  ui/<name>_icons.json
  scripts/*.cx *.ps *.cxb *.gen.cpp  scripts/scripts.json
  forms/<form>.form.yaml
  flows/<flow>.flow.yaml
  devices/devices.json  verify/verify.json  displays/displays.json
  sheet/<name>_sheet.yaml  sheet/lineage.json  sheet/advisor.json  sheet/wiring.json
  publish/*  publish/publish.json
  live/live.json  security/security.json  search/search.json  search/ai.json  sync/sync.json
  stream/<name>_stream.yaml  stream/<name>_web.json
  server/views.sql  server/procedures.sql
  build/artifacts.json
  artifacts/<kind>-<target>/   # CMakeLists, backend definition, compiled output
```

---

## 17. Operations

### 17.1 Reproducibility

`app_manifest.json` records the spec hash, every pack's id/version/path, and a SHA-256 per emitted file. Two builds of the same spec with the same packs produce identical emission. `--no-cache` forces regeneration.

### 17.2 CI recipe

```bash
python gen_application.py pack verify packs/*
python gen_application.py lint examples/*.yaml --strict --report json > diagnostics.json
python gen_application.py build examples/notes.yaml -o gen/ --dry-run
python gen_application.py wires examples/guardline_auto.yaml --report json > wiring.json
```

Gate on exit code 1 (validation), 11 (pack resolution), and any `level: error` in the JSON.

### 17.3 Troubleshooting

| Symptom | Likely cause | Fix |
|---|---|---|
| A316 on a composed control | Required `inout` slot never declared | Add `control:`/`controls:` on the target column, or a device `bind:` |
| A317 on a table | Editable column controls but no row currency | Add `current: { key: …, set_by: … }` |
| A322 | Two columns claim the same writable slot | Bind the slot once; use a computed column for derived values |
| A319 on a toolbar action | Target instance not composed | Compose it or retarget the action |
| A403 on a device | Class provided by a pack not installed | `pack install` the domain pack |
| A602 at compile | Toolchain or cppux link set missing | Install the toolchain; pass `--gdc/--gen-desktop` |
| Widget shows nothing | Wiring exists but source is a virtual table never refreshed | Call `container.refresh("<table>")` after mutation |

### 17.4 Performance checklist

1. Set `data.memory.budget_bytes` realistically; the advisor plans within it.
2. Prefer `recalc: on_commit` over `auto` for write-heavy apps.
3. Keep aggregate cells on filtered ranges, not full tables.
4. Use `advisor.mode: suggest` first; review `sheet/advisor.json` before switching to `auto`.
5. For backend artifacts, set `sheet.server.refresh` to a schedule that matches report freshness needs.

---

## 18. Compatibility

- `gen_application 2.0.0` implements `genapp/v2`.
- `genapp/v1` specs build unchanged with an A010 migration warning: `formulas` → `sheet`, flat `build` → one `application_image` artifact, `build.output` entries mapped to artifact kinds.
- Packs declare `abi: genpack/v1`; cxx components verify against `.cxmanifest` ABI 2 at load.
- The embedded core pack is always present; external packs shadow it by `(kind, name)`.

---

## 19. Appendices

### Appendix A — Core slot contracts

| Control | Default slot | Other slots | Events |
|---|---|---|---|
| `list_view` | `items` (in, recordset) | `label` (in, text), `selected` (out, uuid) | `select($row)` |
| `table_view` / `grid_view` / `tree_view` | `items` (in, recordset) | — | `select($row)` |
| `calendar_view` / `timeline_view` / `kanban_view` | `items` (in, recordset) | — | `select($row)` |
| `search_panel` | `results` (in, recordset) | — | `select($row)` |
| `text_editor` | `content` (inout, blob, required) | `title` (inout), `dirty`/`word_count` (out) | `change`, `commit($rec)` |
| `code_editor` / `markdown_editor` | `content` (inout, blob, required) | `dirty` (out) | `commit($rec)` |
| `spreadsheet_editor` / `sheet_grid` | `model` (in, sheet) | — | `change($cell)` |
| `form_view` | — (form via `config`) | — | `commit($rec)` |
| `chart_view` / `graph_renderer` | `series` (in, recordset) | — | — |
| `map_view` | `items` (in, recordset) | — | `select($row)` |
| `product_grid` | `items` (in, recordset) | `label` (in, text) | `select($row)` |
| `cart_view` | `items` (in, recordset) | — | `select($row)`, `remove($row)` |
| `payment_panel` | `amount` (in, money) | `token` (inout, text, required) | `captured($rec)` |
| `receipt_view` / `book_reader` | `record` (in, record) | — | — |
| `camera_capture` | `input` (in, stream) | `photos` (out, blobset) | `captured($rec)` |
| `signature_pad` | `signature` (inout, blob, required) | — | `signed($rec)` |
| `verify_panel` | `flags` (in, recordset) | — | — |
| `device_panel` | `readings` (in, stream) | — | — |

### Appendix B — Function library

`SUM AVG COUNT COUNTIF SUMIF MIN MAX IF AND OR NOT LEN REPLACE TODAY NOW ABS ROUND POW SQRT LOG LN SIN COS TAN PI EVAL VLOOKUP PMT NPV IRR MOD QUANTIZE EUCLID SCALE_SNAP ARPEGGIATE`

Domain packs may register additional functions; the processor validates every referenced function against the merged registry.

### Appendix C — Device classes

Embedded: `scale bp lidar laser_measure camera mic barcode_scanner card_reader scanner signature caliper gps printer`.
Pack-provided (e.g. `os_suite`): `midi_controller`, and any domain class implementing the device contract.

### Appendix D — Icon registry categories

`file · nav · editor · chart · commerce · media · ai · misc`. Inspect with `gen_application.py icons [--search TERM]`. Every `icon:` in a spec is validated against this registry.

### Appendix E — Glossary

| Term | Meaning |
|---|---|
| **Slot** | A typed, directional data port declared by a pack component |
| **Currency** | The session/flow key identifying a table's active row |
| **Wiring map** | The resolved source → consumer graph; single input to emission |
| **Lineage** | Cell → range → column/filter/aggregate dependency graph |
| **Advisor** | The component that turns lineage into physical database design |
| **Vault** | The encrypted envelope around sealed columns |
| **Projection** | An audience-scoped, stylesheet-overlaid view of the same UXDOM |
| **Virtual table** | A table sourced from a cppux system module rather than a database file |

---

*Part of the GenContainer family · © 2026 Anthony Matarazzo · MIT*

**Sources name their consumers. One definition, every layer, any screen.**
