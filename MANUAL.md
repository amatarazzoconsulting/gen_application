# gen_application — Production Manual

**Version 3.0.0 · Schema `genapp/v3` · Pack ABI `genpack/v1`**

---

## Table of Contents

1. [Overview](#1-overview)
2. [Installation](#2-installation)
3. [The v3 Model](#3-the-v3-model)
4. [Binding Model](#4-binding-model)
5. [Capability System](#5-capability-system)
6. [Sheet-Directed Data Engine](#6-sheet-directed-data-engine)
7. [Vault & Security](#7-vault--security)
8. [Artifacts & Deployment](#8-artifacts--deployment)
9. [CLI Reference](#9-cli-reference)
10. [Complete YAML Schema](#10-complete-yaml-schema)
11. [`.ps` Language Reference](#11-ps-language-reference)
12. [Worked Examples](#12-worked-examples)
13. [Diagnostics Reference](#13-diagnostics-reference)
14. [Output Structure](#14-output-structure)
15. [Operations & Troubleshooting](#15-operations--troubleshooting)
16. [Compatibility & Migration](#16-compatibility--migration)
17. [Appendices](#17-appendices)

---

## 1. Overview

### 1.1 What gen_application does

`gen_application.py` is an application factory that manufactures complete desktop, kiosk, and server applications from a single definition file. The definition has two halves:

- **The YAML envelope** declares what the application *may* touch: data sources, components, devices, rendering functions, I/O channels, and sandbox ceilings.
- **The embedded `.ps` program** declares what the application *does*: interface construction, event handling, data manipulation, projections, and user experience.

The compiler parses both, proves that the program stays within the grants, and emits the full application. With `--compile`, it builds native artifacts: application images linked against cppux for the selected OS, or backend services that project the same app to any frontend.

### 1.2 Architecture

```
application.yaml (genapp/v3)
│
├─ GRANTS ────── data sources · component allowlist · devices · render · io
│                sandbox ceiling · vault · security
├─ POLICY ────── sheet engine · sync · publish · search · ai
└─ source: ───── THE APPLICATION (.ps)
                   window · toolbar · view · style · forms · flows
                   events · sound · haptics · projections · rendering
│
▼ compile
grants.json · sandbox/profile.json · uxdom/ · styles/ · ui/ · app.ps[b]
artifacts/<kind>-<target>/
```

### 1.3 The one invariant

> **YAML grants, `.ps` strategizes.** A program may *narrow* its grants, never *widen* them.

This single rule turns the YAML into an auditable, signable capability manifest and makes the program's reach **provable at compile time** and **enforced again at runtime**.

### 1.4 Two languages, two jobs

| Language | Builds | Compile targets |
|---|---|---|
| **`.ps`** | Applications — interface, experience, events, projections | `aot` · `vm` · `hybrid` |
| **cxx** | Components, system modules, pack templates | `aot` · `vm` · `hybrid` |

Both lower through the same processor and host registry, verified against the same `.cxmanifest`.

### 1.5 Why use it

- **Provable security.** The program cannot reach past the envelope; the compiler says so with codes, and the runtime enforces it.
- **The `.ps` is the renderer.** Window, toolbar, views, forms, flows, style, drawing — all authored in code, not abstracted into config.
- **One storage API.** Every feature reads and writes through the same gen_container component — MapDB, SQLite, PostgreSQL, files, or system-backed virtual tables.
- **The spreadsheet directs the database.** Dynamic ranges declare the workload; an advisor derives indexes and incremental aggregates locally, stored procedures and views on the server.
- **Security is a layer, not a rewrite.** Add a vault and seal columns without touching the UI.
- **One definition, two artifacts.** Native image or headless backend — semantics never change, only the physical profile.
- **Multi-display is a projection.** The same data re-styled for a customer or wall screen with its own fonts, colors, and spacing.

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
| `gen-desktop` (cxx/ps processor) | `--gen-desktop` | AOT lowering, `.cxb` bytecode, template execution |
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
# gen_application 3.0.0 (genapp/v3)
```

---

## 3. The v3 Model

### 3.1 File structure

A `genapp/v3` definition is a single YAML file with three top-level sections:

```yaml
apiVersion: genapp/v3
kind: application

metadata: { name: app_name, version: 1.0.0, category: productivity }

# ── GRANTS ────────────────────────────────────────────────
data: [ ... ]              # data sources
components: [ ... ]        # component allowlist
devices: [ ... ]           # device grants
render: { ... }            # rendering functions
io: { ... }                # input/output channels
sandbox: { ... }           # ceiling (dirs, memory, net, api)
security: { ... }          # auth, audit, document policy
vault: { ... }             # encryption envelope

# ── POLICY ────────────────────────────────────────────────
sheet: { ... }             # spreadsheet engine
sync: { ... }              # synchronization
publish: { ... }           # publishing views
search: { ... }            # search config
ai: { ... }                # AI capabilities

# ── THE APPLICATION ───────────────────────────────────────
source:
  language: ps
  mode: aot                # aot | vm | hybrid
  entry: main
  inline: |
    ...the .ps program...

build:
  artifacts: [ ... ]
```

### 3.2 Locked flattenings

To reduce nesting, three sections accept shorthand forms:

1. **`data:`** may be a bare list of sources (no `sources:` wrapper).
2. **`components:`** may be a bare list (the allowlist; `deny:` optional alongside).
3. **`source:`** may be a bare block scalar (the `.ps` program); `language/mode/entry` come from pragmas or `build`.

### 3.3 The commit pipeline

Every write — form submit, editor save, device capture, script mutation — flows through one ordered transaction:

```
validate → write → sheet recalc (same txn) → verify → publish → sync outbox → events/live/projection
```

There is no second write door. This guarantees that derived values, published artifacts, and projected displays never disagree with stored data.

---

## 4. Binding Model

### 4.1 The rule

> **Sources name their consumers.** Container wiring lives in the data section. Components declare behavior only. The pack declares a control's data slots once; the app author names the control.

A column declares which controls read or write it. A table declares which controls consume its rowset and what establishes its current row. Non-container sources (sheet cells/ranges, devices, verify rules) declare consumers at their own site.

### 4.2 Binding URIs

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

### 4.3 Declaration forms

**Column level:**

```yaml
- { name: content, type: blob, control: editor }                     # default slot
- { name: title, type: text, controls: [editor.title, docs.label] }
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

### 4.4 Slots — the pack contract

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

### 4.5 Action grammar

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

### 4.6 The resolution pass

Between validation and emission the resolver:

1. Indexes symbols: tables/columns, component instances/slots, forms/fields, sheet models/ranges/cells, flows, plugins, scripts, devices, session keys.
2. Resolves every declaration to a typed reference; checks existence, type compatibility, direction, required slots, currency, action targets.
3. Builds the **wiring map** — the single input to emission.
4. Emits `sheet/wiring.json` for audit and CI.

Because emission scans one authoritative site, a passing spec cannot generate an unconnected widget or an ambiguous write path.

---

## 5. Capability System

### 5.1 The grant envelope

```yaml
data:
  - name: documents
    backend: mapdb
    path: "$STATE/app/"
    access: readwrite
    columns: [ ... ]

components:
  allow: [text_editor, list_view, search_panel]
  deny: [code_editor, file_explorer]

devices:
  - { class: scale, id: bench, transport: serial, access: read }

render:
  backends: [vector, glyph, blit]
  functions: [path, fill, text_run, clip]
  gpu: false
  fonts: embedded

io:
  input: [keyboard, pointer]
  output:
    displays: [hdmi-0, hdmi-1]
    audio: { channels: 2, sample_rate: 48000 }
    haptics: { devices: [pad0], max_intensity: 0.8, max_duration_ms: 250 }

sandbox:
  profile: strict
  dirs:
    read: ["$STATE/app"]
    write: ["$STATE/app"]
    deny: ["$HOME/.ssh"]
  memory: { budget_bytes: 128MiB, stack: 8MiB, gc: bounded }
  cpu: { quota_ms_per_frame: 8 }
  net: { egress: ["https://sync.example/gen"], ingress: [] }
  api:
    allow: ["lib:gen-container", "lib:gen-session", "lib:cppux-uxdom"]
    functions:
      container: [query, uuid, read_documents, write_documents]
```

### 5.2 Containment checks (A7xx)

The compiler parses the `.ps` AST and extracts every request, then proves containment:

| Code | Violation |
|---|---|
| A701 | Import of a module outside `sandbox.api.allow` |
| A702 | Call to a denied or unlisted function |
| A703 | Component not allowed / explicitly denied |
| A704 | Slot not granted for that component |
| A705 | Binding targets an ungranted table or column |
| A706 | Write intent against a `read` grant |
| A707 | Device use not granted |
| A708 | Render backend/function not granted |
| A709 | I/O channel not granted |
| A710 | Strategy widens a YAML ceiling |
| A711 | Directory outside granted roots |
| A712 | Network endpoint outside egress allowlist |
| A713 | Memory strategy exceeds budget |
| A714 | Sound/haptic exceeds granted intensity, duration, or channel count |

`A7xx` are errors under `profile: strict`. `lint --report json` is machine-readable for CI.

### 5.3 Runtime enforcement

- **`vm` mode:** the host registry registers **only granted natives**. A denied call has no symbol to resolve — the verifier rejects the bytecode at load, and the registry cannot dispatch it. Memory, timers, and directory handles are metered by the sandbox monitor.
- **`aot` mode:** the compiler emits an OS sandbox profile (seccomp-bpf + landlock on Linux, AppContainer/pledge-equivalents elsewhere) and optionally an eBPF policy for the gen_kernel System JIT layer. The generated code contains no path to a denied service.

Compile-time proof plus runtime confinement, from one declaration.

---

## 6. Sheet-Directed Data Engine

### 6.1 Dynamic ranges

Ranges are named queries with dynamic extent — they grow and shrink with the table. Reference columns as `Range[col]`, never fixed cell spans.

```yaml
sheet:
  name: Spend
  ranges:
    ThisMonth: container.query("SELECT * FROM expenses WHERE date >= date('now','start of month')")
    ByCategory: container.query("SELECT category_id, SUM(amount) AS total FROM expenses GROUP BY category_id")
  cells:
    B2: "=SUM(ThisMonth[amount])"
    B3: "=COUNT(ThisMonth[id])"
    B4: "=AVG(ThisMonth[amount])"
  functions: [SUM, COUNT, AVG]
  recalc: on_commit
```

### 6.2 Inputs

Formulas never guess scope. Bare identifiers resolve through `inputs:`:

```yaml
sheet:
  name: Quote
  inputs:
    base_rate: "form://quote_inputs/base_rate"
    territory_factor: "form://quote_inputs/territory_factor"
  cells:
    B2: "=base_rate * territory_factor"
```

### 6.3 Lineage → physical design

The analyzer extracts cell → range → column/filter/aggregate dependencies and writes `sheet/lineage.json`. The advisor turns that into `sheet/advisor.json`:

| Lineage fact | Generated artifact |
|---|---|
| Range filters on `status`, `ts` | SQLite covering index; **MapDB `Keys...` selection** for `GenContainer<T, Keys...>` |
| `SUM/AVG/COUNT` over a hot range | Incrementally maintained aggregate (delta on write) |
| Per-row computed column | AOT computed column or trigger-maintained column |
| Rarely referenced column | Excluded from hot cache under `data.memory` budget |

`advisor.mode: auto` applies these to the emitted data definition; `suggest` emits recommendations only.

### 6.4 Server lowering

The same model compiles for server backends:

- aggregate cells → SQL views / materialized views (`refresh` schedule)
- procedural blocks → stored procedures
- handler blocks → CXScript handlers stored in GenContainer tables (gen_webserver)
- `publish` views format those views via XSLT

### 6.5 Transactions and round-trip

`recalc: on_commit` runs inside the write transaction — no torn reads. Editing the live sheet in `spreadsheet_editor` parses back into the model, lints, and regenerates indexes/procedures as a diffed migration.

---

## 7. Vault & Security

### 7.1 The vault model

The vault is an envelope around the data layer, not a separate store. Declare it once, mark columns `sealed: true`, and the generator routes those columns through `genetic_cipher` with a `gcgen`-sealed key.

```yaml
vault:
  enabled: true
  cipher_component: genetic_cipher
  algorithm: AES-256-GCM
  hash: SHA-384
  key_wrap: ML-KEM-1024
  key:
    provider: gcgen
    seal: "$STATE/app/vault.key"
    unlock: passphrase          # passphrase | keyfile | oidc
    rotation: "P90D"
  scope: { tables: [documents], columns: [content] }
  at_rest: true
  in_transit: true
  zeroize_on_lock: true
```

### 7.2 Semantics

- Plaintext exists only inside an authenticated, unlocked session.
- Writes re-encrypt inside the same transaction.
- The sheet computes over plaintext in-session; derived columns are sealed if marked.
- Audience projections redact sealed fields by construction (`security.privacy.redact_on_projection`).
- `glob_component` artifacts are sealed for redistribution.

### 7.3 Security policy

```yaml
security:
  require_auth: true
  auth: { provider: oidc, roles: [agent, adjuster, admin] }
  allow_clipboard_read: false
  allow_clipboard_write: true
  document: { copy: allow, cut: allow, paste: allow, print: audit,
              watermark: true, drm: false }
  encryption: { at_rest: true, in_transit: true, cipher_component: genetic_cipher }
  audit: { enabled: true, append_only: true, sink: audit_log }
  privacy:
    consent_field: "form://review/consent"
    retention: "P7Y"
    redact_on_projection: true
```

---

## 8. Artifacts & Deployment

### 8.1 The two primary artifacts

| | `application_image` | `cppux_backend` |
|---|---|---|
| **What** | Self-contained native app, cppux linked for the selected OS | Headless core; cppux is the presentation tier |
| **Presentation** | In-process render | `cppux/v2` binary stream + gen_webserver mount |
| **Data posture** | Local-first + optional sync | Central store; thin frontends |
| **Sheet lowers to** | MapDB index keys · SQLite indexes · incremental aggregates | SQL views · stored procedures · handler tables |
| **Packaging** | `portable appimage msi app_bundle appliance` | Service bundle + web definition |

### 8.2 Other artifacts

- `cppux_plugin` — in-process component for a host desktop
- `glob_component` — sealed component via gcgen
- `binary_stream` — cppux/v2 streaming output
- `web_component` — gen_webserver handler

### 8.3 Build configuration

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
```

### 8.4 OS retargeting

Uses the cppux single application header with compile flags only. One generated source set; `target`/`compiler` select flags and the cppux device/font backend. The cxx host registry is identical across OSes.

### 8.5 Appliance payloads

`package: appliance` emits a payload manifest consumable by gen_desktop/gen_kernel for OS-image inclusion.

---

## 9. CLI Reference

### 9.1 Commands

```
gen_application.py <command> [options]
```

| Command | Purpose |
|---|---|
| `build DEFINITION` | Validate, capability-check, emit, optionally compile |
| `lint DEFINITION...` | Validate only |
| `grants DEFINITION` | Print the resolved grant set + what the `.ps` actually uses |
| `sandbox DEFINITION` | Print the effective OS sandbox profile |
| `wires DEFINITION` | Print the wiring diagram (tables, displays, transforms) |
| `template` | List or emit a starter definition |
| `components` / `icons` / `schema` | Registries and annotated schema |
| `pack` | `list` · `install` |
| `ps` | `compile FILE [--mode aot\|vm]` · `check FILE --yaml GRANTS` |
| `migrate` | Lift a `genapp/v2` spec to `genapp/v3` |

### 9.2 `build` options

| Option | Default | Meaning |
|---|---|---|
| `-o, --out DIR` | `gen/<name>` | Output directory |
| `--dry-run` | off | Validate and plan; no writes, no tool invocation |
| `--compile` | off | Build artifacts through the sibling toolchain |
| `--artifact KIND` | all declared | Select artifact kind(s); repeatable |
| `--mode MODE` | per source | Override `aot\|vm\|hybrid` |
| `--gdc PATH` | `$PATH` | Path to `gen_data_component.py` |
| `--gcgen PATH` | `$PATH` | Path to `gcgen` |
| `--gen-desktop PATH` | `$PATH` | Path to the cxx/ps processor |
| `--jobs N` | CPU count | Parallel compile jobs |
| `--no-cache` | off | Bypass the emission cache |
| `--strict` | off | Treat warnings as errors |
| `--report FMT` | `text` | `text` \| `json` diagnostics |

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

## 10. Complete YAML Schema

### 10.1 `metadata`

| Key | Type | Default | Notes |
|---|---|---|---|
| `name` | string | — | **Required.** `[a-z][a-z0-9_]{0,63}`; used for namespaces, paths, artifacts |
| `version` | semver | `1.0.0` | |
| `category` | token | `productivity` | Open lowercase token. Recommended: `office media productivity utility community commerce reading creative information finance insurance realestate foodservice` |
| `description` | string | `""` | |
| `author` | string | `""` | |
| `license` | string | `MIT` | |
| `icon` | icon id | — | Validated against the Material registry |

### 10.2 `window` (inside `.ps` `app:`)

| Key | Default | Notes |
|---|---|---|
| `title` | app name | |
| `width` / `height` | 1280 / 800 | Initial size, px |
| `min_width` / `min_height` | 640 / 480 | |
| `resizable` | `true` | Kiosks set `false` |
| `theme` | `modern` | `modern classic minimal dark`; sets stylesheet variables |
| `accent_color` | `#FF6B1A` | Becomes `var(--accent)` |

### 10.3 `data`

```yaml
data:
  - name: documents
    backend: mapdb              # mapdb|sqlite|postgresql|mysql|memory|csv|json|xml|yaml|ini|file
    path: "$STATE/app/"
    access: readwrite           # read | readwrite
    columns:
      - { name: id, type: uuid, primary_key: true }
      - { name: title, type: text, access: readwrite, controls: [editor.title] }
      - { name: content, type: blob, access: readwrite, sealed: true, control: editor }
    indexes: [ { columns: [updated_at] } ]
```

**Column types:** `uuid text memo blob int bigint decimal real money bool date time datetime json measure enum ref`.

**Column flags:** `primary_key required unique default sealed check unit values references control controls`.

**Index keys:** `name columns unique covering kind` (`kind: hash_keys` for MapDB).

**Memory:** `budget_bytes` (accepts `MiB`/`GiB`), `cache_rows`, `eviction: lru|lfu|fifo`, `on_overflow: spill|evict|error`.

**Advisor:** `auto` applies derived indexes to the emitted data definition; `suggest` writes recommendations only; `off` disables.

**Virtual tables:** `source.component` names a cppux system module; `kind` selects the provider view; `params` may contain binding URIs; `refresh: on_demand|periodic|on_event`. Mutations go through cxx scripts followed by `container.refresh("<table>")`.

### 10.4 `components`

```yaml
components:
  allow:
    - { ref: text_editor, slots: [title, content, dirty, word_count] }
    - { ref: list_view }
  deny: [code_editor, file_explorer]
```

### 10.5 `devices`

```yaml
devices:
  - { class: scale, id: bench, transport: serial, access: read, purpose: measurement }
  - { class: card_reader, id: terminal, transport: hid, access: read, purpose: payment }
```

**Device classes:** `scale bp lidar laser_measure camera mic barcode_scanner card_reader scanner signature caliper gps printer midi_controller`.

### 10.6 `render`

```yaml
render:
  backends: [vector, glyph, blit]
  functions: [path, fill, text_run, clip]
  gpu: false
  fonts: embedded
  max_surface: { width: 1920, height: 1920 }
  frame_budget_ms: 16
```

**Backends:** `canvas vector glyph blit gpu raytrace`.

### 10.7 `io`

```yaml
io:
  input: [keyboard, pointer, touch]
  output:
    displays: [hdmi-0, hdmi-1]
    audio: { channels: 2, sample_rate: 48000, latency_ms: 12 }
    haptics: { devices: [pad0], max_intensity: 0.8, max_duration_ms: 250 }
    print: { device: receipt, width_mm: 80 }
```

### 10.8 `sandbox`

```yaml
sandbox:
  profile: strict                # strict | standard | permissive
  dirs:
    read: ["$STATE/app", "/usr/share/lowl/assets"]
    write: ["$STATE/app"]
    deny: ["$HOME/.ssh", "$HOME/.gnupg"]
  memory: { budget_bytes: 128MiB, stack: 8MiB, gc: bounded }
  cpu: { quota_ms_per_frame: 8, background: throttled }
  net:
    egress: ["https://sync.example/gen"]
    ingress: []
  api:
    allow: ["lib:gen-container", "lib:gen-session", "lib:cppux-uxdom"]
    functions:
      container: [query, uuid, read_documents, write_documents]
  ipc: { channels: ["cppux/v2"], max_message: 4MiB }
  time: { wall_clock: true, monotonic: true, timers: 8 }
```

### 10.9 `vault`

```yaml
vault:
  enabled: true
  cipher_component: genetic_cipher
  algorithm: AES-256-GCM
  hash: SHA-384
  key_wrap: ML-KEM-1024
  key:
    provider: gcgen
    seal: "$STATE/app/vault.key"
    unlock: passphrase
    rotation: "P90D"
  scope: { tables: [documents], columns: [content] }
  at_rest: true
  in_transit: true
  zeroize_on_lock: true
```

### 10.10 `security`

```yaml
security:
  require_auth: true
  auth: { provider: oidc, roles: [agent, adjuster, admin] }
  allow_clipboard_read: false
  allow_clipboard_write: true
  document: { copy: allow, cut: allow, paste: allow, print: audit,
              watermark: true, drm: false }
  encryption: { at_rest: true, in_transit: true, cipher_component: genetic_cipher }
  audit: { enabled: true, append_only: true, sink: audit_log }
  privacy:
    consent_field: "form://review/consent"
    retention: "P7Y"
    redact_on_projection: true
```

### 10.11 `sheet`

```yaml
sheet:
  name: Quote
  engine: calc
  inputs:
    base_rate: "form://quote_inputs/base_rate"
  ranges:
    Policies: container.table("policies")
    AtRisk: Policies.where("claims_3y >= 2")
  cells:
    B2: "=base_rate * territory_factor"
    B3: { formula: "=IF(claims_3y >= 2, B2 * 1.25, B2)", controls: [quote.premium] }
  computed_columns:
    policies.risk_score: "=IF(claims_3y >= 2, 1.5, 1.0)"
  functions: [SUM, AVG, COUNT, IF]
  sets: [region, quarter]
  recalc: on_commit              # auto | on_commit | batch | manual
  advisor: inherit
  server: { lower: auto, refresh: "*/15 * * * *" }
```

### 10.12 `sync`

```yaml
sync:
  enabled: true
  provider: gen_sync             # s3 | webdav | gen_sync | postgres | rest
  endpoint: "https://central.example/gen"
  mode: bidirectional            # bidirectional | push | pull
  conflict_resolution: policy    # ask_user | policy | server_wins | client_wins
  policy: { observations: append_only, customers: clerk_wins }
  schedule: "*/5 * * * *"
  outbox: true
```

### 10.13 `publish`

```yaml
publish:
  views:
    - { name: receipt, format: xhtml, kind: receipt, source: orders, trigger: on_commit }
    - { name: monthly, format: xslt, source: ByCategory }
    - { name: flyer, format: xhtml, kind: form_print, source: listings,
        template: templates/flyer.xhtml }
```

### 10.14 `search` and `ai`

```yaml
search: { enabled: true, index_backend: local, fuzzy: true, sources: [documents] }

ai:
  enabled: true
  provider: hybrid               # local | cloud | hybrid
  scope: current_dataset
  capabilities: [summarize, rewrite, suggest, compare, classify, stt, ocr]
  channels:
    customer: { source: "device://mic/customer_mic", capability: stt, on_device: true }
    clerk: { source: "device://mic/clerk_mic", capability: suggest }
```

### 10.15 `source`

```yaml
source:
  language: ps
  mode: aot                      # aot | vm | hybrid
  entry: main
  inline: |
    ...the .ps program...
```

Or shorthand:

```yaml
source: |
  ...the .ps program...
```

### 10.16 `build`

```yaml
build:
  artifacts:
    - kind: application_image
      target: linux
      compiler: gcc
      configuration: Release
      link: static
      scripts: hybrid
      package: portable
    - kind: cppux_backend
      host: cppux/v2
      serve: gen_webserver
      surface: [uxdom, styles, icons]
```

---

## 11. `.ps` Language Reference

### 11.1 Language shape

`.ps` is Python-like with typed `def` contracts. Capabilities enter only through `import`:

```python
from "lib:gen-container" import container
from "lib:gen-session" import session
from "lib:cppux-uxdom" import ux
```

Both AOT and VM resolve imports through the same host registry, verified against `.cxmanifest`.

### 11.2 Blocks

| Block | Purpose |
|---|---|
| `strategy:` | Narrows sandbox/memory/api/dirs **within** the YAML ceilings |
| `app:` | `window` · `toolbar` · `view` · `style` — the interface |
| `form <name>:` | Fields, validation, commit |
| `flow <name>:` | Wizards, checklists, pipelines |
| `on <event>:` / `def <name>():` | Handlers and procedures |
| `sound:` / `haptic:` | Feedback orchestration |
| `project: display <out>:` | Secondary-display transform + layout |
| `render:` | Drawing calls against granted functions |

### 11.3 Strategy

```python
strategy:
    memory: { cache_rows: 12000, eviction: lru }
    dirs: { write: ["$STATE/app"] }
    api: [container.query, container.uuid, session.get, session.set]
    preload: [documents]
```

Strategy may **narrow** grants (request less than the YAML allows) but never **widen** them. Widening is A710.

### 11.4 App block

```python
app:
    window: { title: "Notes", theme: modern, width: 1200, height: 800 }
    toolbar:
        style: minimal
        group file:
            item new { icon: note_add, action: do_new }
            item save { icon: save, action: do_save, enabled_when: "editor.dirty" }
    view:
        sidebar: list_view#docs {
            items: "container://documents",
            label: "container://documents/title"
        }
        main: text_editor#editor {
            title: "container://documents/title",
            content: "container://documents/content"
        }
    style:
        field:invalid { border: 2px solid var(--danger); }
        .title { font-size: 16pt; }
```

### 11.5 Forms

```python
form note:
    table: documents
    fields:
        title: { type: text, required: true }
        content: { type: memo }
    validate:
        - { expr: "=LEN(title) > 0", message: "Title required" }
```

**Field types:** `text memo int decimal money measure date time datetime bool radio combo check_group slider signature photo file blob barcode computed ref`.

**Field keys:** `type label required unique default placeholder help readonly sealed visible_when mask min max pattern bind provenance column store`.

### 11.6 Flows

```python
flow order:
    kind: pipeline               # wizard | checklist | pipeline
    state_table: orders
    steps:
        - { id: mode, form: dine_mode }
        - { id: browse, component: menu }
        - { id: pay, component: pay }
        - { id: receipt, component: receipt, review: true }
    on_complete: new_order
```

### 11.7 Events and procedures

```python
on docs.select(row):
    session.set("current/document_id", row.id)

def do_save():
    container.write_documents(session.get("current/document_id"),
        { title: editor.title, content: editor.content, updated_at: now() })

def main():
    ux.run()
```

### 11.8 Sound and haptics

```python
sound:
    cue tap { source: "asset://ui/tap.wav", gain: 0.5 }
    cue paid { source: "asset://ui/paid.wav", gain: 0.75 }

haptic:
    pulse select { intensity: 0.25, duration_ms: 35 }
    pulse paid { intensity: 0.6, duration_ms: 120, pattern: [1,0,1] }
```

### 11.9 Projections

```python
project:
    display hdmi-1:
        view: order/customer
        interactive: false
        filter: current_order_only
        transform:
            font: receipt_slab
            scale: 1.6
            weight: 700
            palette: cream_ticket
            accent: "#C2410C"
            gap: 14px
            uppercase: true
        layout:
            header: { text: "YOUR ORDER", badge: "session://order/number" }
            list:
                source: "container://order_lines?filter=order_id=${session://current/order_id}"
                columns: [qty, name, line_total]
            footer:
                total: { anchor: bottom-right, label: "TOTAL", bind: "sheet://Order!B5",
                         size: 44pt, weight: 900, color: accent }
```

**Palettes:** `cream_ticket midnight_neon terminal_green sunset_diner paper_receipt`.

### 11.10 Rendering

```python
render:
    surface waveform { width: 1200, height: 160 }:
        clip { rect: [0,0,1200,160] }
        path { points: audio.peaks(), stroke: var(accent), width: 2 }
        text_run { at: [8,140], text: session.get("transport/position") }
```

---

## 12. Worked Examples

### 12.1 Simple — `notes`

A minimal editor. The YAML grants one MapDB source, three components, a strict sandbox, and a vault. The `.ps` builds the whole interface. The program imports only three modules, calls only the granted functions, and writes only inside the granted directory.

[See README.md for full example]

### 12.2 Medium — `expense_tracker`

Two related tables, a data-entry form with a dynamic category combo and validation, a sheet that computes monthly totals, a chart bound to a range, a secondary display projection with its own transform, plus publishing, sync, and a receipt camera.

[See README.md for full example]

### 12.3 Complex — `quickbite_pos`

A grid of images, food names, and prices from GenContainer; a condensed ticket the cashier rings by touch; a secondary display that re-styles the order with a display transform (fonts, colors, spacing) and anchors the total bottom-right.

[See README.md for full example]

---

## 13. Diagnostics Reference

### 13.1 A0xx — spec and validation

| Code | Meaning |
|---|---|
| A001 | Definition unreadable or not a mapping |
| A002 | `apiVersion` must be `genapp/v3` (or `genapp/v2`) |
| A003 | `kind` must be `application` |
| A010 | v2 spec migrated (warning) |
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

### 13.2 A1xx — packs

| Code | Meaning |
|---|---|
| A101 | Pack not found |
| A103 | Pack shadowed, or install target exists without `--force` |
| A104 | Manifest unreadable or wrong ABI |

### 13.3 A2xx — `.ps`/cxx execution

| Code | Meaning |
|---|---|
| A201 | Template/script cxx execution failed |
| A204 | cxx/ps processor not found; fallback used or check skipped |

### 13.4 A3xx — bindings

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

### 13.5 A4xx / A5xx / A6xx

| Code | Meaning |
|---|---|
| A402 | Optional capability → fallback (info) |
| A403 | Device class not in embedded registry (pack-provided?) |
| A501 | Display profile not defined |
| A601 | Unknown artifact kind |
| A602 | Invalid target, or required tool/CMake not found |
| A603 | Invalid compiler |
| A604 | Tool invocation failed |

### 13.6 A7xx — containment

| Code | Meaning |
|---|---|
| A701 | Import outside allowlist |
| A702 | Denied function call |
| A703 | Disallowed component |
| A704 | Ungranted slot |
| A705 | Ungranted binding |
| A706 | Write to read-only |
| A707 | Ungranted device |
| A708 | Ungranted render function |
| A709 | Ungranted I/O channel |
| A710 | Strategy widens ceiling |
| A711 | Directory outside roots |
| A712 | Network outside egress |
| A713 | Memory over budget |
| A714 | Sound/haptic over limits |

---

## 14. Output Structure

```
gen/<name>/
  app_manifest.json            # generator, spec hash, pack provenance, artifacts, file hashes
  grants.json                  # resolved capability set, hashed
  sandbox/
    profile.json               # OS confinement profile (seccomp/landlock/AppContainer)
    policy.bpf                 # optional eBPF lowering for gen_kernel
  data/<name>_data.yaml        # gen_container definition (advisor-applied)
  plugins/*.yaml
  uxdom/<name>.uxd             # generated UI document
  styles/<name>.cxs            # generated stylesheet
  ui/
    <name>_shell.hpp/.cpp      # loader shell: window + dispatch + uxdom.load
    <name>_icons.json
  app.ps                       # extracted program source
  app.psb                      # compiled .ps bytecode (vm/hybrid)
  app.gen.cpp                  # AOT lowering
  scripts/scripts.json
  forms/<form>.form.yaml
  flows/<flow>.flow.yaml
  sheet/
    <name>_sheet.yaml
    lineage.json               # cell → range → column/filter/aggregate dependencies
    advisor.json               # derived indexes, incremental aggregates
    wiring.json                # binding map
  devices/devices.json
  verify/verify.json
  displays/displays.json
  publish/
    publish.json
    *.xhtml *.xslt *.html *.json *.csv *.xml
  live/live.json
  security/security.json
  vault/vault.json
  search/
    search.json
    ai.json
  sync/sync.json
  stream/
    <name>_stream.yaml
    <name>_web.json
  server/
    views.sql
    procedures.sql
  build/artifacts.json
  artifacts/
    application_image-<target>/
      CMakeLists.txt
      build/
    cppux_backend/
      <name>_backend.yaml
```

---

## 15. Operations & Troubleshooting

### 15.1 Reproducibility

`app_manifest.json` records the spec hash, every pack's id/version/path, and a SHA-256 per emitted file. Two builds of the same spec with the same packs produce identical emission. `--no-cache` forces regeneration.

### 15.2 CI recipe

```bash
python gen_application.py lint examples/*.yaml --strict --report json > diagnostics.json
python gen_application.py grants examples/quickbite_pos.yaml
python gen_application.py sandbox examples/quickbite_pos.yaml
python gen_application.py wires examples/quickbite_pos.yaml
python gen_application.py build examples/quickbite_pos.yaml -o gen/ --dry-run
```

Gate on exit code 1 (validation), 11 (pack resolution), and any `level: error` in the JSON.

### 15.3 Troubleshooting

| Symptom | Likely cause | Fix |
|---|---|---|
| A316 on a composed control | Required `inout` slot never declared | Add `control:`/`controls:` on the target column, or a device `bind:` |
| A317 on a table | Editable column controls but no row currency | Add `current: { key: …, set_by: … }` |
| A322 | Two columns claim the same writable slot | Bind the slot once; use a computed column for derived values |
| A319 on a toolbar action | Target instance not composed | Compose it or retarget the action |
| A403 on a device | Class provided by a pack not installed | `pack install` the domain pack |
| A602 at compile | Toolchain or cppux link set missing | Install the toolchain; pass `--gdc/--gen-desktop` |
| A710 on strategy | Strategy requests more than YAML grants | Narrow the strategy or widen the YAML |
| Widget shows nothing | Wiring exists but source is a virtual table never refreshed | Call `container.refresh("<table>")` after mutation |

### 15.4 Performance checklist

1. Set `data.memory.budget_bytes` realistically; the advisor plans within it.
2. Prefer `recalc: on_commit` over `auto` for write-heavy apps.
3. Keep aggregate cells on filtered ranges, not full tables.
4. Use `advisor.mode: suggest` first; review `sheet/advisor.json` before switching to `auto`.
5. For backend artifacts, set `sheet.server.refresh` to a schedule that matches report freshness needs.

---

## 16. Compatibility & Migration

### 16.1 Version history

- **`genapp/v3`** (current): YAML grants + `.ps` program, capability containment, data-anchored binding.
- **`genapp/v2`**: Unified YAML with inline behavior, port-based binding.
- **`genapp/v1`**: Original schema with formulas/plugins/layout sections.

### 16.2 v2 → v3 migration

```bash
python gen_application.py migrate v2_spec.yaml -o v3_spec.yaml
```

The migrator synthesizes a v3 envelope from v2 sections and lifts inline behavior into the `.ps` program. The result is a working v3 spec that is **tighter** than the original, because the grant set is now explicit.

### 16.3 v1 → v3 migration

```bash
python gen_application.py migrate v1_spec.yaml -o v3_spec.yaml
```

Goes through v2 as an intermediate. Review the synthesized `.ps` and grants carefully.

### 16.4 Pack compatibility

Packs declare `abi: genpack/v1`; cxx components verify against `.cxmanifest` ABI 2 at load. The embedded core pack is always present; external packs shadow it by `(kind, name)`.

---

## 17. Appendices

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
| `product_grid` | `items` (in, recordset) | `image` (in, blob), `label` (in, text), `price` (in, money) | `select($row)`, `tap($row)` |
| `cart_view` | `items` (in, recordset) | `count` (out, int) | `select($row)`, `tap($row)`, `inc($row)`, `dec($row)`, `void($row)`, `reorder($from, $to)` |
| `payment_panel` | `amount` (in, money) | `token` (inout, text, required) | `captured($rec)`, `declined($rec)` |
| `receipt_view` / `book_reader` | `record` (in, record) | — | — |
| `order_totals` | `due` (in, money, required) | `subtotal` (in, money), `tax` (in, money), `discount` (in, money) | — |
| `camera_capture` | `input` (in, stream) | `photos` (out, blobset) | `captured($rec)` |
| `signature_pad` | `signature` (inout, blob, required) | — | `signed($rec)` |
| `device_panel` | `readings` (in, stream) | — | — |
| `verify_panel` | `flags` (in, recordset) | — | — |

### Appendix B — Function library

`SUM AVG COUNT COUNTIF SUMIF MIN MAX IF AND OR NOT LEN REPLACE TODAY NOW ABS ROUND POW SQRT LOG LN SIN COS TAN PI EVAL VLOOKUP PMT NPV IRR MOD QUANTIZE EUCLID SCALE_SNAP ARPEGGIATE`

Domain packs may register additional functions; the processor validates every referenced function against the merged registry.

### Appendix C — Device classes

Embedded: `scale bp lidar laser_measure camera mic barcode_scanner card_reader scanner signature caliper gps printer`.

Pack-provided (e.g. `os_suite`): `midi_controller`, and any domain class implementing the device contract.

### Appendix D — Icon registry categories

`file · nav · editor · chart · commerce · media · ai · misc`.

Inspect with `gen_application.py icons [--search TERM]`. Every `icon:` in a spec is validated against this registry.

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
| **Containment** | The compile-time proof that the program stays within the grants |
| **Strategy** | The `.ps` block that narrows grants within the YAML ceilings |

### Appendix F — System modules

| Module | Provides |
|---|---|
| `lib:gen-container` | `query execute read_* write_* refresh uuid max transform transaction` |
| `lib:gen-session` | `get set push pop` |
| `lib:gen-sheet` | `cell range eval recalc recalc_on_commit` |
| `lib:gen-sec` | `vault.unlock/lock`, `elevate`, guards |
| `lib:gen-ai` | `complete stt ocr compare classify` |
| `lib:gen-sync` | `push pull resolve_conflict` |
| `lib:cppux-uxdom` | `show dialog prompt confirm choice selection current playhead` |
| `lib:cppux-display` | `publish` (projection via `publish_surface`) |
| `lib:cppux-audio` | `cue play stop` |
| `lib:cppux-haptic` | `pulse` |
| `lib:cppux-fs` | `list stat read write copy move rename mkdir trash pick_file pick_dir home parent` |
| `lib:cppux-pkg` | `installed available sync_indexes install remove upgrade upgradable verify_signature verify_installed launch` |
| `lib:cppux-sysinfo` | `os arch memory disk mounts` |
| `lib:cppux-http` | `get_json post_json download` |
| `lib:cppux-media` | `probe thumbnail transcode` |
| `lib:cppux-mail` | `fetch send attach` |
| `lib:cppux-midi` | `ports clock_start clock_stop all_notes_off send` |
| `lib:cppux-render` | `submit submit_audio status` |
| `lib:cppux-dict` | `define speak` |
| `lib:cppux-corpus` | `zim_reader article lookup` |
| `lib:cppux-netinfo` | `networks connect` |

---

**Part of the GenContainer family · © 2026 Anthony Matarazzo · MIT**

*YAML grants, `.ps` strategizes. One definition, every layer, any screen.*
