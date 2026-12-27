
<div align="center">

# gen_application

**One YAML definition → a complete, connected application.**

Data layer · plugin components · UXDOM interface · cxx scripts · forms & wizards ·
device input · verification channels · multi-display projection · a spreadsheet that
directs the database engine · publishing · search + AI · sync · streaming.

![version](https://img.shields.io/badge/gen__application-2.0.0-blue)
![schema](https://img.shields.io/badge/schema-genapp%2Fv2-informational)
![packs](https://img.shields.io/badge/packs-genpack%2Fv1-informational)
![python](https://img.shields.io/badge/python-3.9%2B-3776ab)
![cxx](https://img.shields.io/badge/cxx-CXScript%20ABI%202-orange)
![cpp](https://img.shields.io/badge/C%2B%2B-20-00599c)
![platforms](https://img.shields.io/badge/platforms-linux%20%7C%20windows%20%7C%20macos-lightgrey)
![artifacts](https://img.shields.io/badge/artifacts-image%20%7C%20backend%20%7C%20plugin-success)
![license](https://img.shields.io/badge/license-MIT-green)

[Quick Start](#-quick-start) ·
[How Binding Works](#-how-binding-works) ·
[Examples](#-examples) ·
[CLI](#-cli) ·
[Schema](#-the-yaml-format) ·
[Production Manual](MANUAL.md)

</div>

---

## What it does

`gen_application.py` reads a single YAML definition and **manufactures a complete
application** — it doesn't hand-write apps, it composes them from reusable pieces
authored in **cxx (CXScript)** and shipped in external **packs**.

```
application.yaml (genapp/v2)
      │
      ▼
gen_application.py ── resolves packs ── executes cxx templates
      │
      ├── data/        gen_container storage (MapDB · SQLite · PostgreSQL · files)
      ├── plugins/     calculation · graph · reporting · POS · sync components
      ├── uxdom/       UI documents (.uxd) + stylesheets (.cxs)
      ├── scripts/     cxx → AOT C++20 or embedded .cxb bytecode
      ├── forms/       typed fields, dynamic combos, sheet validation
      ├── flows/       wizards · checklists · pipelines
      ├── devices/     typed capture (camera · scanner · scale · card reader …)
      ├── verify/      secondary-channel integrity checks
      ├── displays/    profiles + audience projections (HDMI · integrated · TV)
      ├── sheet/       dynamic ranges → index advisor → server procedures
      ├── publish/     reports · receipts · labels · print · web views
      ├── server/      stored procedures · views · GenContainer-table handlers
      └── app_manifest.json
      │
      ▼  --compile
artifacts/  →  application_image (cppux-linked, per-OS)  ·  cppux_backend (service)
```

Every feature reads and writes through the **same gen_container component**, so
storage is ubiquitous: local MapDB today, SQLite for a single file, PostgreSQL for
enterprise — all from one definition.

## Why use it

- **Compose, don't code.** Applications are assembled from a registry of pack components.
- **One storage API.** Data access is generated once and shared by every feature.
- **The schema is the wiring diagram.** Controls are named where their data lives —
  one authoritative place, checked by lint, compiled into correct ABI calls.
- **The spreadsheet instructs the data engine.** Dynamic ranges declare the workload;
  the generator derives indexes and incremental aggregates locally, stored procedures
  and views on the server.
- **One definition, two artifacts.** A native cppux-linked image for the selected OS,
  or a headless backend that projects the same app to any cppux frontend.
- **Real-world input.** Devices, OCR/STT verification, and audience-scoped projections
  are generic contracts — packs supply the domain.
- **Icons that just work.** Curated Material Design registry with validation.
- **Publishing built in.** The same UXDOM renders natively, streams, and transforms
  to XHTML/XSLT for reports, receipts, and the web.

## The two artifacts

| | `application_image` | `cppux_backend` |
|---|---|---|
| **What** | Self-contained native app, cppux linked for the selected OS | Headless app core; cppux is the presentation tier |
| **Presentation** | In-process render | `cppux/v2` binary stream + gen_webserver mount |
| **Data posture** | Local-first + optional sync | Central store; thin frontends |
| **Sheet lowers to** | MapDB index keys · SQLite indexes · incremental aggregates | SQL views · stored procedures · handler tables |
| **Use for** | Desktop apps · kiosks · appliance payloads | Server-hosted apps · mixed-OS clients |

Semantics never change between artifacts — only the lowering profile does.
Also available: `cppux_plugin`, `glob_component` (sealed), `binary_stream`, `web_component`.

---

## 🚀 Quick Start

```bash
git clone https://github.com/amatarazzoconsulting/gen_application.git
cd gen_application
pip install pyyaml

# 1. See what's available
python gen_application.py pack list
python gen_application.py template --list
python gen_application.py components

# 2. Generate a starter definition
python gen_application.py template --kind notes -o notes.yaml

# 3. Validate it (bindings, capabilities, sheet lineage)
python gen_application.py lint notes.yaml

# 4. See the wiring diagram
python gen_application.py wires notes.yaml

# 5. Emit everything (no compilation)
python gen_application.py build notes.yaml -o gen/ --dry-run

# 6. Emit for real
python gen_application.py build notes.yaml -o gen/

# 7. Build a native image
python gen_application.py build notes.yaml -o gen/ --compile --artifact application_image
```

**Requirements:** Python 3.9+, PyYAML.
**For `--compile`:** a C++20 toolchain (gcc/clang/msvc), CMake, `gen_data_component.py`,
the cxx processor (`gen_desktop`), and cppux for the selected target.

---

## 🔌 How binding works

> **The rule: sources name their consumers.** Container wiring lives in the data
> section. Components declare only behavior. The pack declares a control's data
> slots once; the app author just names the control.

```yaml
components:
  - { id: docs,   ref: list_view,   slot: sidebar }
  - { id: editor, ref: text_editor, slot: main, config: { spell_check: true } }

data:
  backend: mapdb
  path: /var/lib/lowl/notes/
  schema:
    tables:
      documents:
        current: { key: session://current/document_id, set_by: docs.select }
        controls: [docs]                                   # rowset consumers
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: title, type: text, controls: [editor.title, docs.label] }
          - { name: content, type: blob, control: editor } # default slot
```

Read the table and you see the whole data flow: `docs` lists it, selection sets the
current row, `editor` edits title/content. The generator compiles this single
declaration site into per-table ABI calls (`read_documents`, `write_documents`),
UXDOM subscriptions, the currency handler, and a transactional commit pipeline:

```
validate → write → sheet recalc (same txn) → verify → publish → sync outbox → events
```

A spec that passes lint **cannot generate an unconnected widget or an ambiguous
write path.** Non-container sources follow the same principle at their own site:
sheet cells/ranges declare `controls:`, devices declare `bind:`, verify rules declare
`controls:`.

---

## 🧩 Packs & cxx templates

Templates, features, and components are **external packs** authored in cxx — the
Python file is an orchestrator only.

```
packs/
  core/                      # layout · editors · views · charts · nav · pos …
  forms_common/              # contact · address · consent · payment · signature
  devices_documents/         # camera · scanner · OCR channels
  devices_payments/          # card reader · barcode/QR
  solutions/                 # domain compositions (zero core changes)
```

A component is a typed slot contract plus a cxx generator:

```python
# packs/core/components/quote_panel/quote.cxx
from "lib:gen" import gen

def generate():
    uxdom:
        panel#quote:
            row { label "Premium"; value { slot: premium, class: premium } }
            row { label "Risk";    value { slot: risk } }
    style:
        .premium { font-size: 22pt; color: var(accent); }
        @display(role == audience) { .premium { font-size: 30pt; } }
```

cxx literals (`form:` `sheet:` `uxdom:` `style:` `on:` `requires`) lower to AOT C++20
or embedded VM bytecode through the **same host registry**, verified against the same
`.cxmanifest`. Measure types (`72.5 kg`, `120 mmHg`) are unit-checked at compile time.

---

## 📊 The sheet-directed data engine

Named ranges are **queries with dynamic extent** — they grow and shrink with the
table. Formula lineage drives physical design:

```yaml
sheet:
  name: Underwrite
  inputs:
    amount:       "form://loan_terms/amount"
    rate:         "form://loan_terms/rate"
    term_years:   "form://loan_terms/term_years"
    monthly_debt: "form://assets_debts/monthly_debt"
  cells:
    B2: { formula: "=PMT(rate/12, term_years*12, -amount)", controls: [uw.payment] }
    B3: { formula: "=(B2 + monthly_debt) / monthly_gross",  controls: [uw.dti] }
    B5: { formula: "=IF(AND(B3 <= 0.43, B4 <= 0.80), 'QUALIFY', 'REVIEW')",
          controls: [uw.verdict] }
  recalc: on_commit
  server: { lower: procedures, refresh: "0 2 * * *" }
```

- **Local:** the advisor selects MapDB hash-index keys, emits SQLite covering indexes,
  and maintains aggregates incrementally — inside the write transaction.
- **Server:** the identical cells lower to stored procedures / materialized views /
  CXScript handlers in GenContainer tables.
- **Round-trip:** edit the live sheet in `spreadsheet_editor`; changes parse back into
  the model and regenerate as a diffed migration.

---

## 📚 Examples

| | Application | What it shows |
|---|---|---|
| 🟢 Simple | [`notes`](examples/notes.yaml) | Minimal editor — currency, port wiring, dirty-state toolbar |
| 🟢 Simple | [`tip_calc`](examples/tip_calc.yaml) | Sheet-only, memory backend, computed fields |
| 🟡 Medium | [`expense_tracker`](examples/expense_tracker.yaml) | Forms, cascading combos, sheet-driven indexes, reporting, sync |
| 🔴 Complex | [`guardline_auto`](examples/guardline_auto.yaml) | **Car insurance** — FNOL wizard, sheet quoting, OCR VIN verify, customer desk projection, claims backend |
| 🔴 Complex | [`meridian_lending`](examples/meridian_lending.yaml) | **Lending** — origination wizard, DTI/LTV/PMT underwriting, income OCR verify, e-sign, nightly procedures |
| 🔴 Complex | [`harbor_realty`](examples/harbor_realty.yaml) | **Real estate** — live CMA over dynamic comps, MLS sync, flyers, office-TV gallery, client portal |
| 🔴 Complex | [`quickbite_kiosk`](examples/quickbite_kiosk.yaml) | **Restaurant kiosk** — menu/cart/POS, sheet totals, kitchen projection, tokenized payments, offline-first |

Every example is fully wired under the data-anchored model and lint-clean.
Full architecture walkthroughs live in the [Production Manual](MANUAL.md).

```bash
python gen_application.py lint examples/*.yaml
python gen_application.py build examples/quickbite_kiosk.yaml -o gen/ --compile \
    --artifact application_image --target linux --compiler gcc
```

---

## ⌨️ CLI

```
gen_application.py <command> [options]
```

| Command | Purpose |
|---|---|
| `build DEFINITION` | Validate, resolve packs, execute cxx templates, emit, optionally compile |
| `lint DEFINITION...` | Validate bindings, capabilities, sheet lineage |
| `wires DEFINITION` | Print the wiring diagram (source → controls, access, currency) |
| `template` | List or emit a starter definition |
| `components` | List the merged registry with pack provenance |
| `icons` | List/search the Material icon registry |
| `schema` | Print the annotated schema (whole or one section) |
| `pack` | `list` · `show` · `verify` · `install` |
| `cxx` | `compile FILE [--mode aot\|vm]` · `check FILE` |

**Key `build` flags:** `-o/--out` · `--dry-run` · `--compile` · `--artifact KIND`
(repeatable) · `--target linux|windows|macos` · `--compiler gcc|clang|msvc` ·
`--configuration` · `--pack-path` · `--gdc/--gcgen/--gen-desktop PATH` · `--jobs N` ·
`--no-cache` · `--strict` · `--report text|json`

| Exit | Meaning | | Exit | Meaning |
|---|---|---|---|---|
| 0 | success | | 6 | emission failed |
| 1 | validation failed | | 10 | missing dependency |
| 2 | usage error | | 11 | pack resolution failed |
| 4 | build/compile failed | | | |

---

## 📄 The YAML format

```yaml
apiVersion: genapp/v2
kind: application

metadata:   { name, version, category, description, author, license, icon }
window:     { title, width, height, theme, accent_color, resizable }
layout:     { toolbar, sidebar, statusbar }
packs:      [ { id, version, path } ]
requires:   { capability: { optional, fallback } }
components: [ { id, ref, slot, config, events } ]
data:       { backend, path, uri, schema, memory, advisor, secondary, cloud_sync }
plugins:    [ { name, kind, methods, sources, transforms } ]
scripts:    [ { name, ext: .cx|.ps|.py|.lowl, mode: aot|vm|hybrid, inline|source } ]
forms:      [ { name, table, mode, key, fields, validate, on_commit } ]
flows:      [ { name, kind: wizard|checklist|pipeline, steps, branch, on_complete } ]
devices:    [ { class, id, bind, transport, manual_override, provenance } ]
verify:     [ { name, channel, field, comparator, policy, controls } ]
displays:   { profiles, projections }
sheet:      { name, inputs, ranges, cells, computed_columns, recalc, server }
publish:    { views: [ { name, format, kind, source, trigger } ] }
live:       { enabled, transport, port, rate_hz, backpressure }
security:   { require_auth, auth, document, encryption, audit, privacy }
search:     { enabled, index_backend, fuzzy, sources }
ai:         { enabled, provider, scope, capabilities, channels }
sync:       { enabled, provider, endpoint, mode, conflict_resolution, policy, outbox }
stream:     { enabled, port, protocol, compression, web_mount }
build:      { artifacts: [ { kind, target, compiler, link, scripts, package } ] }
```

**Action grammar:** `<builtin>` · `script:<name>` · `plugin:<name>.<method>` ·
`component:<id>.<method>` · `form:<name>.<verb>` · `flow:<name>.<verb>` ·
`sheet:<model>.<op>` · `display:<profile>.<op>` · `set:<uri>=<expr>`

**Binding URIs:** `container://` · `sheet://Model!ref` · `form://form/field` ·
`component://id/slot` · `device://class/channel` · `ai://cap(channel)` ·
`flow://name/key` · `session://key` · `spec://path`

Every option, default, and validation rule is documented verbosely in the
[Production Manual](MANUAL.md). `genapp/v1` specs build unchanged with migration warnings.

---

## 🗂️ Output structure

```
gen/<name>/
  app_manifest.json         # spec hash, pack provenance, capability resolution, artifacts
  data/<name>_data.yaml     # gen_container definition (advisor-applied)
  plugins/*.yaml
  uxdom/*.uxd  styles/*.cxs
  ui/<name>_shell.hpp/.cpp  # loader shell: window + dispatch + uxdom.load
  scripts/*.cx *.cxb *.gen.cpp
  forms/*.form.yaml  flows/*.flow.yaml
  sheet/<name>_sheet.yaml  sheet/lineage.json  sheet/advisor.json  sheet/wiring.json
  devices/  verify/  displays/
  publish/*  live/  security/  search/  sync/  stream/
  server/procedures.sql  server/views.sql  server/handlers/*.cx
  artifacts/<kind>-<target>/
```

## 🔗 Integration

| With | How |
|---|---|
| **gen_data_component** | `--compile` builds `data/` and each plugin |
| **gen_container** | Every feature reads/writes through the generated data layer |
| **genetic_cipher** | `sealed` columns, sealed components, encrypted output |
| **cppux** | Images link it; backends project surfaces to it; plugins load into it |
| **gen_desktop / cxx** | AOT lowering, `.cxb` bytecode, embedded VM, `.cxmanifest` verification |
| **gen_webserver** | Backend web mounts; CXScript handlers in GenContainer tables |
| **gen_kernel** | `package: appliance` payload manifests |

## 🩺 Diagnostics

| Block | Area |
|---|---|
| `A0xx` | Spec / validation |
| `A1xx` | Pack resolution |
| `A2xx` | cxx compile |
| `A3xx` | Bindings / sheet (unresolved control, type mismatch, ambiguous write path…) |
| `A4xx` | Capabilities / devices |
| `A5xx` | Displays |
| `A6xx` | Artifacts / link / package |

`lint --report json` emits machine-readable `{code, level, message, path, pack}`.

## 🤝 Contributing

Pull requests welcome. Validate before submitting:

```bash
python gen_application.py lint examples/*.yaml
python gen_application.py pack verify packs/*
```

New components and templates belong in **packs**, not in `gen_application.py` —
the core contains only contracts and lowering rules.

## 📜 License

MIT — see [LICENSE](LICENSE).

## 🔭 Related

| Project | Description |
|---|---|
| [gen_data_component](https://github.com/amatarazzoconsulting/gen_data_component) | YAML → C++ data components + gen_container |
| [genetic_cipher](https://github.com/amatarazzoconsulting/genetic_cipher) | Sealed cipher components |
| [gen_kernel](https://github.com/amatarazzoconsulting/gen_kernel) | YAML-driven OS build factory |
| [gen_webserver](https://github.com/amatarazzoconsulting/gen_webserver) | YAML-driven web server factory |
| [gen_desktop](https://github.com/amatarazzoconsulting/gen_desktop) | Desktop builder + CXScript / embedded VM |

---

<div align="center">

**Part of the GenContainer family · © 2026 Anthony Matarazzo**

*Sources name their consumers. One definition, every layer, any screen.*

</div>
```
