<div align="center">

# gen_application

**YAML is the capability manifest. `.ps` is the application. The compiler proves the second lives inside the first.**

![version](https://img.shields.io/badge/gen__application-3.0.0-blue)
![schema](https://img.shields.io/badge/schema-genapp%2Fv3-informational)
![packs](https://img.shields.io/badge/packs-genpack%2Fv1-informational)
![python](https://img.shields.io/badge/python-3.9%2B-3776ab)
![ps](https://img.shields.io/badge/.ps-applications-orange)
![cxx](https://img.shields.io/badge/cxx-components%20%2F%20packs-orange)
![cpp](https://img.shields.io/badge/C%2B%2B-20-00599c)
![platforms](https://img.shields.io/badge/platforms-linux%20%7C%20windows%20%7C%20macos-lightgrey)
![vault](https://img.shields.io/badge/vault-genetic__cipher%20CNSA%202.0-8e44ad)
![license](https://img.shields.io/badge/license-MIT-green)

[What it does](#what-it-does) ·
[Quick start](#-quick-start) ·
[Simple example](#simple-example--notes) ·
[Medium example](#medium-example--expense-tracker) ·
[CLI](#-cli) ·
[Format](#-the-format) ·
[Production Manual](MANUAL.md)

</div>

---

## What it does

`gen_application.py` builds complete applications from one file with two halves:

- **The YAML envelope declares grants** — the data sources, the components the app may use, the devices it may touch, the rendering functions, the I/O channels, and the sandbox ceilings (directories, memory, network, API surface).
- **The embedded `.ps` program is the application** — the window, the toolbar, the views, the forms, the flows, the events, the style, the sound and haptics, and the secondary-display projections.

The compiler parses both, proves that everything the program requests is contained in the grants, and emits the full application. With `--compile` it produces a **native application image linked against cppux for the selected OS**, or a **cppux backend service** that projects the same app to any frontend.

```
application.yaml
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

### The one invariant

> **YAML grants, `.ps` strategizes.** A program may *narrow* its grants, never *widen* them.

That single rule turns the YAML into an auditable, signable capability manifest, and makes the program's reach **provable at compile time** and **enforced again at runtime** — a restricted VM registry in `vm` mode, or an OS sandbox profile (seccomp/landlock, optionally eBPF) in `aot` mode.

### Two languages, two jobs

| Language | Builds | Compile targets |
|---|---|---|
| **`.ps`** | Applications — interface, experience, events, projections | `aot` · `vm` · `hybrid` |
| **cxx** | Components, system modules, pack templates | `aot` · `vm` · `hybrid` |

Both lower through the same processor and host registry, verified against the same `.cxmanifest`.

## Why use it

- **Provable security.** The program cannot reach past the envelope; the compiler says so with codes, and the runtime enforces it.
- **The `.ps` is the renderer.** Window, toolbar, views, forms, flows, style, drawing — all authored in code, not abstracted into config.
- **One storage API.** Every feature reads and writes through the same gen_container component — MapDB, SQLite, PostgreSQL, files, or system-backed virtual tables.
- **The spreadsheet directs the database.** Dynamic ranges declare the workload; an advisor derives indexes and incremental aggregates locally, stored procedures and views on the server.
- **Security is a layer, not a rewrite.** Add a vault and seal columns without touching the UI.
- **One definition, two artifacts.** Native image or headless backend — semantics never change, only the physical profile.
- **Multi-display is a projection.** The same data re-styled for a customer or wall screen with its own fonts, colors, and spacing.

---

## 🚀 Quick start

```bash
git clone https://github.com/amatarazzoconsulting/gen_application.git
cd gen_application
pip install pyyaml

# 1. See what's available
python gen_application.py template --list
python gen_application.py components

# 2. Generate a starter definition
python gen_application.py template --kind notes -o notes.yaml

# 3. Validate + capability check
python gen_application.py lint notes.yaml

# 4. Inspect what the app is allowed to touch
python gen_application.py grants notes.yaml
python gen_application.py sandbox notes.yaml
python gen_application.py wires notes.yaml

# 5. Emit everything (no compilation)
python gen_application.py build notes.yaml -o gen/ --dry-run

# 6. Build a native image
python gen_application.py build notes.yaml -o gen/ --compile --artifact application_image
```

**Requirements:** Python 3.9+, PyYAML.
**For `--compile`:** C++20 toolchain, CMake, `gen_data_component.py`, the `.ps`/cxx processor (`gen-desktop`), and cppux for the target.

---

## Simple example — `notes`

A minimal editor. The YAML grants one MapDB source, three components, a strict sandbox, and a vault. The `.ps` builds the whole interface. The program imports only three modules, calls only the granted functions, and writes only inside the granted directory.

```yaml
apiVersion: genapp/v3
kind: application
metadata: { name: notes, version: 1.0.0, category: office }

data:
  - name: documents
    backend: mapdb
    path: "$STATE/notes/"
    access: readwrite
    columns:
      - { name: id, type: uuid, primary_key: true }
      - { name: title, type: text, access: readwrite }
      - { name: content, type: blob, access: readwrite, sealed: true }
      - { name: updated_at, type: datetime, default: "now()" }

components: [text_editor, list_view, search_panel]

render: { backends: [vector, glyph, blit], functions: [path, fill, text_run, clip],
          gpu: false, fonts: embedded }
io:
  input: [keyboard, pointer]
  output: { displays: [hdmi-0], audio: { channels: 2, sample_rate: 48000 } }

sandbox:
  profile: strict
  dirs: { read: ["$STATE/notes"], write: ["$STATE/notes"], deny: ["$HOME/.ssh"] }
  memory: { budget_bytes: 96MiB, stack: 8MiB, gc: bounded }
  cpu: { quota_ms_per_frame: 8 }
  net: { egress: [], ingress: [] }
  api:
    allow: ["lib:gen-container", "lib:gen-session", "lib:cppux-uxdom"]
    functions: { container: [query, uuid, read_documents, write_documents] }

vault:
  enabled: true
  cipher_component: genetic_cipher
  algorithm: AES-256-GCM
  key: { provider: gcgen, seal: "$STATE/notes/vault.key", unlock: passphrase }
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
```

---

## Medium example — expense tracker

A step up: two related tables, a data-entry form with a dynamic category combo and validation, a sheet that computes monthly totals, a chart bound to a range, a **secondary display projection** with its own transform, plus publishing, sync, and a receipt camera. This is the shape most data-system applications take.

```yaml
apiVersion: genapp/v3
kind: application
metadata: { name: expense_tracker, version: 1.0.0, category: finance }

data:
  - name: expenses
    backend: sqlite
    path: "$STATE/expenses/"
    access: readwrite
    columns:
      - { name: id, type: uuid, primary_key: true }
      - { name: date, type: date, default: "today()" }
      - { name: vendor, type: text, access: readwrite }
      - { name: category_id, type: ref, references: categories.id }
      - { name: amount, type: money, access: readwrite }
      - { name: receipt, type: blob, sealed: true }
      - { name: notes, type: memo }
    indexes:
      - { columns: [date] }
      - { columns: [category_id] }
  - name: categories
    backend: sqlite
    path: "$STATE/expenses/"
    access: read
    columns:
      - { name: id, type: uuid, primary_key: true }
      - { name: name, type: text }
      - { name: budget, type: money }
    seed:
      - { id: c1, name: "Food", budget: 400 }
      - { id: c2, name: "Travel", budget: 300 }
      - { id: c3, name: "Software", budget: 150 }
      - { id: c4, name: "Office", budget: 100 }

components: [table_view, list_view, chart_view, form_view, search_panel]

devices:
  - { class: camera, id: receipt_cam, transport: usb, access: read, purpose: documents }

render: { backends: [vector, glyph, blit], functions: [path, fill, text_run, clip],
          gpu: false, fonts: embedded }
io:
  input: [keyboard, pointer]
  output:
    displays: [hdmi-0, hdmi-1]
    audio: { channels: 2, sample_rate: 48000 }

sandbox:
  profile: strict
  dirs: { read: ["$STATE/expenses"], write: ["$STATE/expenses"], deny: ["$HOME/.ssh"] }
  memory: { budget_bytes: 96MiB, stack: 8MiB, gc: bounded }
  cpu: { quota_ms_per_frame: 8 }
  net: { egress: ["https://sync.example/gen"], ingress: [] }
  api:
    allow: ["lib:gen-container", "lib:gen-session", "lib:gen-sheet",
            "lib:cppux-uxdom", "lib:cppux-display"]
    functions:
      container: [query, uuid, write_expenses, read_categories, execute, refresh]
      sheet: [cell, recalc]
      display: [publish]

vault:
  enabled: true
  cipher_component: genetic_cipher
  algorithm: AES-256-GCM
  key: { provider: gcgen, seal: "$STATE/expenses/vault.key", unlock: passphrase }
  scope: { tables: [expenses], columns: [receipt] }

security:
  require_auth: true
  audit: { enabled: true, append_only: true, sink: audit_log }
  document: { copy: allow, paste: allow, print: allow }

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

    strategy:
        memory: { cache_rows: 20000, eviction: lru }
        api: [container.query, container.uuid, container.write_expenses,
              container.read_categories, container.execute, container.refresh,
              sheet.cell, sheet.recalc, session.get, session.set, display.publish]
        preload: [categories]

    app:
        window: { title: "Expenses", theme: modern, width: 1280, height: 840 }
        toolbar:
            style: classic
            group entry:
                item add { icon: note_add, action: add_entry }
                item save { icon: save, action: "form:expense.submit" }
                item report { icon: summarize, action: export_report }
            group view:
                item find { icon: search, action: finder.open }
                item board { icon: tv, action: show_board }
        view:
            main: table_view#rows {
                items: "container://expenses?order=date desc",
                label: "container://expenses/vendor",
                columns: [date, vendor, amount]
            }
            sidebar: list_view#cats {
                items: "container://categories",
                label: "container://categories/name"
            }
            panel: chart_view#chart { series: "sheet://Spend!ByCategory" }
            dialog: form_view#entry { form: expense }
            dialog: search_panel#finder { results: "container://expenses" }
            statusbar: label { text: "sheet://Spend!B2" }
        style:
            table_view#rows .amount { color: var(--accent); font-variant-numeric: tabular-nums; }
            chart_view#chart { min-height: 220px; }

    form expense:
        table: expenses
        mode: insert
        fields:
            date: { type: date, required: true, default: "today()" }
            vendor: { type: text, required: true }
            category: { type: combo, required: true,
                        source: { query: "SELECT id,name FROM categories" } }
            amount: { type: money, required: true, min: 0 }
            receipt: { type: photo, purpose: receipt }
            notes: { type: memo }
        validate:
            - { expr: "=amount > 0", message: "Amount must be positive" }
        on_commit: after_save

    project:
        display hdmi-1:
            view: spend/board
            interactive: false
            filter: current_month_only
            transform:
                font: grotesk
                scale: 1.8
                weight: 700
                palette: midnight_neon
                accent: "#35E0F1"
                gap: 16px
                uppercase: true
            layout:
                header: { text: "MONTHLY SPEND" }
                list:
                    source: "sheet://Spend!ByCategory"
                    columns: [category, total]
                    spacing: 16px
                footer:
                    total: { anchor: bottom-right, label: "TOTAL",
                             bind: "sheet://Spend!B2", size: 40pt, color: accent }

    on rows.select(row):
        session.set("current/expense_id", row.id)

    on cats.select(row):
        container.refresh("rows", filter="category_id = " + row.id)

    def add_entry():
        ux.open("entry")

    def after_save(rec):
        sheet.recalc("Spend")
        display.publish("hdmi-1", view="spend/board")

    def show_board():
        display.publish("hdmi-1", view="spend/board")

    def export_report():
        ux.export("publish/monthly")

    def main():
        ux.run()

build:
  artifacts:
    - { kind: application_image, target: linux, compiler: gcc, link: static }
    - { kind: cppux_backend, host: cppux/v2, serve: gen_webserver }
```

**What this shows:** a read-only lookup table feeding a dynamic combo, a writable transactional table, sealed receipts under a vault, a sheet that recalculates on commit and drives both a panel and a wall display, and publishing + sync for reporting. Everything the `.ps` touches is contained in the grants.

---

## 📚 More examples

| Tier | Application | Demonstrates |
|---|---|---|
| Simple | `notes` | Grants, `.ps` UI, vault sealing, strict sandbox |
| Simple | `tip_calc` | Sheet-only calculator, memory backend |
| Medium | `expense_tracker` | Forms, dynamic combo, sheet totals, projection, sync |
| System | `file_explorer` | Virtual tables over `lib:cppux-fs`, file ops in `.ps` |
| Complex | `quickbite_pos` | Image grid, condensed ticket, touch ringing, customer display transform |
| Suite | `packs/os_suite` | dictionary · encyclopedia · ai_assistant · web_search · calculator · sheets · mail · contacts · photos · video_maker · daw |

Full definitions live in `examples/`.

---

## 🗂️ The two artifacts

| | `application_image` | `cppux_backend` |
|---|---|---|
| What | Self-contained native app, cppux linked for the selected OS | Headless core; cppux is the presentation tier |
| Presentation | In-process render | `cppux/v2` binary stream + gen_webserver mount |
| Data posture | Local-first + optional sync | Central store; thin frontends |
| Sheet lowers to | MapDB index keys · SQLite indexes · incremental aggregates | SQL views · stored procedures · handler tables |
| Packaging | `portable appimage msi app_bundle appliance` | Service bundle + web definition |

Also available: `cppux_plugin`, `glob_component` (sealed), `binary_stream`, `web_component`.

---

## ⌨️ CLI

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

**Key `build` flags:** `-o/--out` · `--dry-run` · `--compile` · `--artifact KIND` · `--mode aot|vm|hybrid` · `--gdc/--gcgen/--gen-desktop` · `--jobs` · `--strict` · `--report text|json`

| Exit | Meaning | | Exit | Meaning |
|---|---|---|---|---|
| 0 | success | | 6 | emission failed |
| 1 | validation failed | | 10 | missing dependency |
| 2 | usage error | | 11 | pack resolution failed |
| 4 | build/compile failed | | | |

---

## 📄 The format

```yaml
apiVersion: genapp/v3          # required
kind: application              # required

# GRANTS
data:        [ source, ... ]   # list of sources, or { sources: [...] }
components:  [ ref, ... ]      # allowlist, or { allow: [...], deny: [...] }
devices:     [ ... ]
render:      { backends, functions, gpu, fonts }
io:          { input, output: { displays, audio, haptics, print } }
sandbox:     { profile, dirs, memory, cpu, net, api, ipc, time }
security:    { ... }
vault:       { ... }

# POLICY
sheet:  { name, inputs, ranges, cells, computed_columns, recalc, server }
sync:   { ... }   publish: { ... }   search: { ... }   ai: { ... }

# THE APPLICATION
source:
  language: ps
  mode: aot                    # aot | vm | hybrid
  entry: main
  inline: |
    ...the .ps program...

build:
  artifacts: [ { kind, target, compiler, link, package }, ... ]
```

**Locked flattenings:** `data:` may be a bare list of sources; `components:` may be a bare allowlist; `source:` may be a bare block scalar.

### The `.ps` blocks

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

---

## 🛡️ Enforcement

| Block | Area |
|---|---|
| `A0xx` | Spec / validation |
| `A1xx` | Pack resolution |
| `A2xx` | `.ps`/cxx execution |
| `A3xx` | Bindings (unresolved table/column/source) |
| `A4xx` | Capabilities / devices |
| `A5xx` | Displays |
| `A6xx` | Artifacts / link / package |
| **`A7xx`** | **Containment** — import outside allowlist, denied function, disallowed component/slot, ungranted binding, write to read-only, ungranted device/display/render/io, strategy widening a ceiling, ungranted directory, network outside egress, memory over budget, sound/haptic over limits |

`A7xx` are errors under `profile: strict`. `lint --report json` is machine-readable for CI.

**Runtime:** `vm` mode registers only granted natives in the host registry and meters memory/timers/directories; `aot` mode emits an OS sandbox profile (seccomp-bpf + landlock on Linux) and optionally an eBPF policy for the gen_kernel System JIT layer. Compile-time proof, runtime confinement, one declaration.

---

## 🔗 Integration

| With | How |
|---|---|
| **gen_data_component** | `--compile` builds the data layer from `data:` |
| **gen_container** | One storage API for every feature |
| **genetic_cipher / gcgen** | Vault envelope, sealed columns, sealed artifacts, key sealing |
| **cppux** | Images link it; backends project surfaces to it |
| **gen_desktop** | `.ps`/cxx AOT lowering, `.cxb` bytecode, embedded VM |
| **gen_webserver** | Backend web mounts, handler tables |
| **gen_kernel** | `package: appliance` payloads |

## 🤝 Contributing

Pull requests welcome. New components and templates belong in **packs**, not in `gen_application.py` — the core contains only contracts and lowering rules. Validate before submitting:

```bash
python gen_application.py lint examples/*.yaml --strict
python gen_application.py ps check app.ps --yaml app.yaml
```

## 📜 License

MIT — see [LICENSE](LICENSE).

## 🔭 Related

| Project | Description |
|---|---|
| [gen_data_component](https://github.com/amatarazzoconsulting/gen_data_component) | YAML → C++ data components + gen_container |
| [genetic_cipher](https://github.com/amatarazzoconsulting/genetic_cipher) | Sealed cipher components |
| [gen_kernel](https://github.com/amatarazzoconsulting/gen_kernel) | YAML-driven OS build factory |
| [gen_webserver](https://github.com/amatarazzoconsulting/gen_webserver) | YAML-driven web server factory |
| [gen_desktop](https://github.com/amatarazzoconsulting/gen_desktop) | Desktop builder + CXScript / `.ps` embedded VM |

---

<div align="center">

**Part of the GenContainer family · © 2026 Anthony Matarazzo**

*YAML grants, `.ps` strategizes. One definition, every layer, any screen.*

</div>
```
