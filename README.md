```markdown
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
[Examples](#-examples) ·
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
- **The `.ps` is the renderer.** Window, toolbar, views, forms, flows, style, drawing — all authored in code, not abstracted away into config.
- **One storage API.** Every feature reads and writes through the same gen_container component — MapDB, SQLite, PostgreSQL, files, or system-backed virtual tables.
- **The spreadsheet directs the database.** Dynamic ranges declare the workload; an advisor derives indexes and incremental aggregates locally, stored procedures and views on the server.
- **Security is a layer, not a rewrite.** Add a vault and seal columns without touching the UI.
- **One definition, two artifacts.** Native image or headless backend — semantics never change, only the physical profile.
- **Multi-display is a projection.** The same data re-styled for a customer screen with its own fonts, colors, and spacing.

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

## 📚 Examples

### `notes` — a complete application

YAML grants; `.ps` builds the editor. The vault seals `content`. The program imports only three modules, calls only the granted functions, and writes only inside the granted directory.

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

### `quickbite_pos` — touch POS with a customer display

A grid of images, food names, and prices from GenContainer; a condensed ticket the cashier rings by touch; a secondary display that re-styles the order with a **display transform** (fonts, colors, spacing) and anchors the total bottom-right.

The `.ps` that builds it:

```python
app:
    window: { title: "QuickBite POS", width: 1080, height: 1920, resizable: false, theme: dark }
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
            subtotal: "sheet://Order!B2", tax: "sheet://Order!B3",
            discount: "sheet://Order!B4", due: "sheet://Order!B5"
        }
        dialog: payment_panel#pay {
            amount: "sheet://Order!B5",
            token: "device://card_reader/terminal/token"
        }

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
        layout:
            header: { text: "YOUR ORDER", badge: "session://order/number" }
            list:
                source: "container://order_lines?filter=order_id=${session://current/order_id}&order=sort"
                columns: [qty, name, line_total]
                spacing: 14px
            footer:
                left: { text: "THANK YOU · QUICKBITE" }
                total: { anchor: bottom-right, label: "TOTAL", bind: "sheet://Order!B5",
                         size: 44pt, weight: 900, color: accent }

on menu.tap(item):
    haptic.pulse("select")
    audio.cue("tap")
    oid = session.get("current/order_id")
    existing = container.query("SELECT * FROM order_lines WHERE order_id = ${oid} AND item_id = ${item.id}")
    if existing:
        container.write_order_lines(existing[0].id, { qty: existing[0].qty + 1 })
    else:
        container.write_order_lines(container.uuid(), {
            order_id: oid, item_id: item.id, name: item.name,
            unit_price: item.price, tax_class: item.tax_class, qty: 1 })
    audio.cue("add")
    sheet.recalc("Order")
```

The sheet computes the money once; the cashier panel and the customer display both bind to it, so they never disagree.

### Gallery

| Tier | Application | Demonstrates |
|---|---|---|
| Simple | `notes` | Grants, `.ps` UI, vault sealing, strict sandbox |
| Simple | `tip_calc` | Sheet-only calculator, memory backend |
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
