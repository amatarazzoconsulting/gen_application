# MANUAL.md

**The LOWL Application Factory — Production Manual**

*Volume I: Foundations, `gen_application`, Data, and Calculation*

---

## 0. About This Manual

### 0.1 Scope

This manual documents the application factory family: the YAML-driven generators that produce operating-system kernels, data components, cipher components, web servers, and complete desktop applications. It is written for the engineer who must build, extend, and operate these tools — not for the end user of the generated applications.

Volume I covers the factory model, the complete `gen_application` schema, the `gen_container` data layer, and the calculation engine. Volume II covers the UI component library, binary streams, `gen_webserver`, security, live data, search/AI, synchronization, multi-surface delivery, and `gen_kernel` integration.

### 0.2 Status legend

Every feature carries a marker. This distinction is the single most important thing in the manual, because conflating specification with implementation is how documentation becomes fiction.

| Marker | Meaning |
|---|---|
| **[I]** | **Implemented.** Working code exists in this repository or was written in full during design. Behavior described is the behavior you get. |
| **[P]** | **Partial.** Code exists but is incomplete, stubbed, or requires integration work. Named gaps are listed. |
| **[D]** | **Designed.** Specification only. No code yet. Treat as a contract to build against. |
| **[E]** | **External.** A separate tool with a verified command-line contract. |

### 0.3 Conventions

Requirement verbs are normative: **MUST** (the tool rejects the document or aborts), **SHOULD** (supported and recommended; deviation degrades a guarantee), **MAY** (optional).

Option paths are written `section.subsection.key`, relative to the document root. Types use the notation `int`, `bool`, `string`, `size`, `duration`, `list<T>`, `map<K,V>`. A trailing `?` means nullable. `‖` separates mutually exclusive alternatives.

Error codes (`A0xx`, `W0xx`, `E0xx`) are exactly those emitted by the tools. Exit codes are the tools' own.

### 0.4 The family at a glance

| Tool | Status | Reads | Emits |
|---|---|---|---|
| `gen_application.py` | **[I]** | `genapp/v1` application YAML | data layer, plugins, cppux shell, scripts, publish views, descriptors |
| `gen_webserver.py` | **[I]** | `genwebserver/v1` server YAML | C++ server, binary streams, browser apps, component definitions |
| `gen_kernel.py` | **[I]** | `genkernel/v1.x` system YAML | verified kernel, signed modules, `kernel-out/`, ISO/VM images |
| `gen_data_component.py` | **[E]** | component YAML | C++ component + cppux ABI bridge + `describe.json` |
| `gcgen.py` | **[E]** | cipher YAML | cipher component, C ABI, loader, Python bindings, sealed blob |
| cppux component library | **[P]** | — | 7 of 42 components written in C++ |
| cppux binary browser | **[D]** | — | widget-stream renderer specification |

---

## 1. The Factory Model

### 1.1 The central idea

Every tool in this family is a **factory**, not a framework. You describe a thing declaratively; the factory resolves that description into verified inputs, generated source, and compiled artifacts. Nothing in a definition is a shell command. Every imperative action is the *consequence* of a declared fact.

This has three consequences that shape everything else:

**Definitions are auditable.** A YAML file plus its lockfile fully determines the output. Two engineers with the same definition and the same pinned inputs get the same artifact.

**Composition replaces code.** An application is assembled from a component registry, not written screen by screen. The generated C++ is a consequence of the composition, not a hand-maintained asset.

**Storage is ubiquitous.** One `data:` block generates one `gen_container` component. Every other feature — editors, forms, charts, reports, search, AI, sync — reads and writes through it. Changing the backend moves the entire application between local, single-file, and enterprise storage without touching a line of hand-written data access.

### 1.2 The artifact chain

```
  gen_kernel.yaml ──► gen_kernel.py ──► kernel-out/ + kernel_manifest.json
                                              │
                                              ▼
                                     gen_desktop.py image ──► ISO / qcow2
                                              ▲
                                              │
  application.yaml ──► gen_application.py ────┤
         │                                    │
         ├──► data/<app>_data.yaml ──► gen_data_component.py ──► lib<app>_data.so
         ├──► plugins/*.yaml       ──► gen_data_component.py ──► lib<plugin>.so
         ├──► ui/<app>_shell.cpp   ──► C++ toolchain          ──► application binary
         ├──► scripts/*.ps         ──► gen_desktop bytecode   ──► *.cxb
         ├──► publish/*.xhtml/.xslt                            ──► reporting views
         └──► stream/<app>_stream.yaml ──► gen_webserver.py   ──► stream server
                                                     │
  cipher.yaml ──► gcgen.py ──► lib<cipher>.so / .gcs ─┘
```

### 1.3 Verified external contracts **[E]**

These are the real command-line surfaces. Do not invent flags.

**`gen_data_component.py`**
```
gen_data_component.py DEFINITION.yaml
  -o/--out DIR   --emit-only   --build
  --target {linux,windows,macos}
  --compiler {gcc,clang,msvc}
  --configuration {Debug,Release,RelWithDebInfo,MinSizeRel}
  --output-type {static,shared,cxb_vm}
  --generator GEN   --clean   --dry-run   -v/--verbose   --version
```
Precedence: **CLI > `build.*` in YAML > tool default.**
Native sections: `metadata`, `memory`, `backends`, `sources`, `transforms`, `publish`, `build`.

**`gcgen.py`**
```
gcgen.py --input FILE | --yaml TEXT
  --out DIR   --include DIR (repeatable)   --ext-path DIR (repeatable)
  --platform NAME   --arch NAME (repeatable)
  --build   --run-tests   --lint   --emit-only
  --log FILE   --verbose   --list-extensions
  --fix-header HPP   --convert GC   --print-schema   --version
```
Exit codes: `0` ok · `1` definition · `2` usage · `3` **header set unusable** · `4` component build · `5` auxiliary build · `6` tests · `7` lint.
Output lands in `<out>/<component>/<platform>-<arch>/`.

> **Critical:** `gcgen` requires `--include` pointing at the **genetic_cipher repo root** (where `genetic_cipher.hpp` lives), and the `--fix-header` hotfix must have been applied once, or every build exits **3**.

---

## 2. `gen_application` — Pipeline and CLI **[I]**

### 2.1 What it does

`gen_application.py` reads one `genapp/v1` application definition and emits every layer a connected desktop application needs. It does not compile C++ itself; with `--compile` it invokes `gen_data_component.py` for the data layer and each plugin.

### 2.2 Emission stages

Stages run in fixed order. Each writes into a subdirectory of the output root.

| Stage | Function | Writes | Requires |
|---|---|---|---|
| validate | `validate_app` | diagnostics | — |
| data | `emit_data_layer` | `data/<app>_data.yaml` | `data:` |
| plugins | `emit_plugins` | `plugins/<name>.yaml` | `plugins:` |
| scripts | `emit_scripts` | `scripts/*`, `*.cxb` | `scripts:` |
| ui | `emit_ui_shell` | `ui/<app>_shell.{hpp,cpp}`, `<app>_icons.json` | `layout:`, `components:` |
| publish | `emit_publish` | `publish/*.{xhtml,xslt,json}`, `publish.json` | `publish:` |
| live | `emit_live` | `live/live.json` | `live.enabled` |
| security | `emit_security` | `security/security.json` | always |
| search | `emit_search_ai` | `search/search.json` | always |
| formulas | `emit_formulas` | `formulas/formulas.json` | `formulas:` |
| sync | `emit_sync` | `sync/sync.json` | `sync.enabled` or `data.cloud_sync.enabled` |
| stream | `emit_stream` | `stream/<app>_stream.yaml`, `<app>_web.json` | `stream.enabled` or outputs |
| manifest | `emit_manifest` | `app_manifest.json` | always |
| build | `build_all` | `build/` | `--compile` |

### 2.3 Exit codes

| Code | Constant | Meaning |
|---|---|---|
| 0 | `EXIT_OK` | Success |
| 1 | `EXIT_VALIDATION` | Schema or semantic validation failed |
| 2 | `EXIT_USAGE` | Bad invocation, unknown template, output exists without `--force` |
| 4 | `EXIT_BUILD` | A component build failed, or diagnostics remain after emission |
| 6 | `EXIT_EMIT` | Emission failure (defined; reserved) |
| 10 | `EXIT_MISSING_DEP` | PyYAML absent |

### 2.4 Subcommands

**`build DEFINITION`** — Validate, emit all layers, optionally compile.

| Flag | Effect |
|---|---|
| `-o, --out DIR` | Output root. Default `<spec_dir>/gen/<metadata.name>`. |
| `--dry-run` | Validate and plan; suppress file writes and subprocess execution. |
| `--compile` | Invoke `gen_data_component.py --build` for the data layer and every plugin. |
| `--gdc PATH` | Path to `gen_data_component.py`. Default `gen_data_component.py` on PATH. |
| `--gcgen PATH` | Path to `gcgen.py`. Carried for sealing integration. |
| `--gen-desktop PATH` | Path to the `.ps` bytecode compiler. Default `gen-desktop`. |
| `--strict` | Promote every warning to an error. |
| `--report text\|json` | Diagnostic format. `json` emits a machine-readable array. |

**`lint DEFINITION`** — Validate only. Accepts `--strict` and `--report`. Runs no emission and no subprocess. This is the pre-commit and CI gate.

**`template`** — Emit a starter definition.

| Flag | Effect |
|---|---|
| `--kind NAME` | One of `word_processor`, `spreadsheet`, `pos_terminal`, `book_reader`. |
| `--name NAME` | Override `metadata.name` (substituted for `@NAME@`). |
| `-o, --output PATH` | Destination. Default `application.yaml`. |
| `--list` | List templates with summaries. |
| `--force` | Overwrite an existing file (else `A091`). |

**`components`** — Print the component registry grouped by category, marking each `[plugin]` or `[shell]`. `--category NAME` filters.

**`icons`** — Print the Material icon registry. `--search TERM` filters by substring.

**`schema`** — Print a full annotated example definition covering every section.

### 2.5 What `--dry-run` actually suppresses

`--dry-run` prevents file writes and subprocess execution. It does **not** prevent validation, resolution, or diagnostic reporting. Use it to inspect a plan before committing to a build. Unlike some sibling tools, `gen_application` writes nothing at all in dry-run mode — no lockfile, no directories.

---

## 3. The `genapp/v1` Schema — Complete Reference

### 3.1 Document skeleton

```yaml
apiVersion: genapp/v1        # [V] must start with "genapp/v1"
kind: application            # [V] must be exactly this string

metadata:   { ... }          # identity
window:     { ... }          # window and theme
layout:     { ... }          # toolbar, sidebar, statusbar
components: [ ... ]          # the composition
data:       { ... }          # gen_container storage
plugins:    [ ... ]          # generated backend components
scripts:    [ ... ]          # inline scripting
publish:    { ... }          # transformed views
live:       { ... }          # live data interface
security:   { ... }          # app + document guards
search:     { ... }          # local search
ai:         { ... }          # assistant over current dataset
formulas:   { ... }          # calculation model
sync:       { ... }          # synchronization
stream:     { ... }          # binary stream / web output
build:      { ... }          # compilation and output forms
```

Only `apiVersion`, `kind`, and `metadata.name` are strictly required. Everything else has a default or is skipped when absent.

### 3.2 `metadata` — identity

```yaml
metadata:
  name: margin_workbench
  version: 1.0.0
  category: office
  description: Low-code pricing and margin application.
```

**`name`** **[V]** is the application identity and MUST match `[a-z][a-z0-9_]{0,63}` — lowercase lead letter, then lowercase alphanumerics and underscores, 1–64 characters. **Hyphens are not permitted.** This is stricter than `gen_kernel`'s `metadata.name`, which allows hyphens; the difference exists because this name becomes a C++ namespace and a library filename. Violation is `A010`. The name determines the output directory, the data-layer component name (`<name>_data`), the shell filenames, and the stream server name.

**`version`** is a free-form version string carried into every generated component's `metadata.version` and into `app_manifest.json`. Use semantic versioning; nothing enforces it, but downstream consumers compare it.

**`category`** **[V]** is advisory and warns (`A011`) when outside the known set: `office`, `media`, `productivity`, `utility`, `community`, `commerce`, `reading`, `creative`, `information`. It is recorded in the manifest and used by desktop shells to file the application in a menu. It does not change generation.

**`description`** is free text propagated into generated component descriptions. Write it for whoever inherits the definition.

### 3.3 `window` — presentation shell

```yaml
window:
  title: "Margin Workbench"
  width: 1440
  height: 900
  theme: modern
  accent_color: "#1565C0"
```

**`title`** becomes the cppux window title in the generated shell. Defaults to the capitalized application name.

**`width`** / **`height`** are the initial window dimensions in pixels, emitted literally into `window_->set_size(...)`. Defaults 1280 × 800. For phone surfaces use device-native dimensions (e.g. 390 × 844); see §13 in Volume II.

**`theme`** **[V]** selects a shell theme: `modern`, `classic`, `minimal`, `dark`. Unknown values warn (`A012`) and fall back to `modern`. The theme is a hint to the cppux runtime; `gen_application` records it but does not itself render.

**`accent_color`** is a hex color string emitted as a comment and used by the shell for toolbar accents. It MUST be a quoted string in YAML — an unquoted `#` starts a comment.

### 3.4 `layout.toolbar` — the Material toolbar

This is the most-used section and the one with the most behavior attached.

```yaml
layout:
  toolbar:
    style: ribbon
    groups:
      - name: file
        items:
          - { id: new,  icon: note_add, action: new,  tooltip: "New document" }
          - { id: save, icon: save,     action: "script:autosave" }
          - { id: sum,  icon: functions, action: "plugin:calc.evaluate" }
          - { id: bold, icon: format_bold, action: "component:text_editor.bold" }
      - name: quick
        items: [undo, redo, search]
```

**`style`** **[V]** is `ribbon`‖`classic`‖`minimal`‖`adaptive`. Unknown values warn (`A013`). `ribbon` renders tabbed groups with labels (Office-style, ~96 px); `classic` is a single labeled row (~48 px); `minimal` is icon-only (~40 px); `adaptive` switches on window width. The style is recorded in `app_manifest.json` and drives the generated shell's toolbar construction.

**`groups`** is an ordered list. Each group MUST have a `name` (**`A014`** is an error, not a warning). Groups render in declaration order with a separator between them. Group names are also the unit of role-based gating in some shells.

**`items`** accepts two forms. The **short form** is a bare string (`[undo, redo]`), which expands to `{id: undo, icon: undo, action: undo}`. The **long form** is a mapping with these keys:

| Key | Default | Meaning |
|---|---|---|
| `id` | `action` or `icon` or `"item"` | Stable identifier; the dispatch key and the role-gating key |
| `icon` | `id` | Material icon name; validated against the registry |
| `action` | `id` | Dispatch target (see §5) |
| `tooltip` | — | Hover text |
| `label` | — | Text label for classic/ribbon styles |
| `group` | enclosing group | Overridden rarely |

**`icon`** **[V]** is checked against the built-in Material registry. An unknown name produces warning **`A015`**, not an error — Material has thousands of icons and the registry is a curated subset. List valid names with `gen_application.py icons`. Use `--strict` in CI to make unknown icons fatal.

**`action`** **[V]** missing on an item with no `id` produces warning `A016`. See §5 for the four dispatch forms.

### 3.5 `layout.sidebar`

```yaml
layout:
  sidebar:
    position: left
    width: 280
    sections:
      - { name: library, widget: file_explorer, binds_to: library.documents }
      - { name: outline, widget: tree_view,     binds_to: document.outline }
```

**`position`** **[V]** is `left`‖`right`; anything else warns (`A017`). **`width`** is pixels. **`sections`** is an ordered list of `{name, widget, binds_to}`. `widget` names a registry component to host in that section; `binds_to` is a dotted data path the runtime resolves against the data layer. Omit the entire `sidebar` block for phone surfaces.

### 3.6 `layout.statusbar`

```yaml
layout:
  statusbar:
    items:
      - { type: label, binds_to: document.word_count }
      - { type: label, binds_to: sync.state }
```

**`items`** is a list of `{type, binds_to}`. Types are `label`, `progress`, `indicator`, `separator`, `button`, `toggle`, `icon`. `binds_to` is a dotted path updated at runtime. The status bar is the cheapest place to surface sync state, calculation state, and AI activity — use it.

### 3.7 `components` — the composition

```yaml
components:
  - { ref: text_editor,  slot: main,  config: { spell_check: true, auto_save: true } }
  - { ref: chart_view,   slot: panel, config: { chart_types: [bar, line] } }
  - { ref: ai_assistant, slot: panel }
  - { ref: table_view,   slot: dialog }
```

**`ref`** **[V]** is REQUIRED (`A021` error) and SHOULD be in the registry (unknown warns `A022`). See §4 for the full catalog.

**`slot`** **[V]** determines placement. Valid values: `main`, `panel`, `sidebar`, `sidebar_section`, `dialog`, `embedded`, `toolbar`, `statusbar`. Unknown warns `A023`.

**Multiple components MAY share `slot: main`.** This is intentional and is how an office suite works: `tab_bar` plus three editors all declare `main`, and the runtime shows the one matching the open document's kind. The generated shell loads all of them.

**`config`** is a free-form map passed to the component. `gen_application` does not validate component configs — they are the component's own contract. Document them per component (Volume II).

An empty `components:` list warns `A020`: the application has no functional blocks.

### 3.8 `data` — the ubiquitous storage API

```yaml
data:
  backend: mapdb
  path: /var/lib/lowl/my_app/
  schema:
    tables:
      documents:
        columns:
          - { name: id,          type: uuid, primary_key: true }
          - { name: title,       type: text }
          - { name: content,     type: blob }
          - { name: modified_at, type: datetime }
  memory:
    budget_bytes: 128MiB
    cache_rows: 50000
    eviction: lru
    on_overflow: spill
  cloud_sync: { enabled: true, provider: s3, sync_mode: bidirectional }
  secondary:
    enabled: false
    driver: postgresql
    uri: "host=db.internal;db=app"
    credentials_env: { DB_USER: "vault://db/user", DB_PASS: "vault://db/pass" }
```

**`backend`** **[V]** MUST be one of `mapdb`, `sqlite`, `postgresql`, `mysql`, `memory`, `csv`, `json`, `xml`, `yaml`, `ini` (`A030` error otherwise). Default `mapdb`. This selects the `gen_container` driver and determines whether the generated component depends on `mapdb` or `universal_db`.

**`path`** is the connection string or filesystem path. For `mapdb` it is a directory; for `sqlite` a file; for `postgresql`/`mysql` a libpq-style string. Default `/var/lib/lowl/<name>/`.

**`schema.tables`** is a map of table name → definition. Each table's `columns` SHOULD be non-empty (`A031` warn) and SHOULD contain a `primary_key: true` column (`A032` warn). Column keys: `name`, `type`, `primary_key`, `nullable`, `unique`, `default`, `precision`, `foreign_key`. Types in common use: `uuid`, `text`, `blob`, `integer`, `decimal`, `datetime`, `json`, `boolean`.

**`memory`** configures the `gen_container` memory governor. `budget_bytes` accepts human sizes (`128MiB`, `1GiB`) and is normalized to an integer. `cache_rows` bounds cached rows. `eviction` is `none`‖`lru`‖`fifo`. `on_overflow` is `evict`‖`spill`‖`stream`‖`throw_error` — use `spill` for any application holding blobs.

**`cloud_sync`** is a convenience alias consumed by the sync stage when no top-level `sync:` exists.

**`secondary`** declares a second backend. When `enabled: true`, the generated data component attaches both. Two topologies are useful: SQLite primary + PostgreSQL secondary (local-first with enterprise replication), or PostgreSQL primary + MapDB secondary (enterprise store with a fast working cache). See §7.

### 3.9 `plugins` — generated backend components

```yaml
plugins:
  - { name: pricing_calc, kind: calculation }
  - { name: rate_dataset, kind: data_set }
  - name: quote_report
    kind: reporting
    output_type: shared
    dependencies: [gencontainer, universal_db, cppux]
    methods:
      - { name: run_report, signature: "(string, object) -> object", async: true }
```

**`name`** is REQUIRED (`A041` error) and becomes the component name, the library filename, and the first half of a `plugin:<name>.<method>` action target.

**`kind`** **[V]** selects a default ABI (see §6). Unknown kinds warn `A040` and fall back to `generic`.

**`backends`, `sources`, `transforms`, `methods`, `memory`, `output_type`, `dependencies`** override the generated defaults. When `methods` is supplied it replaces the kind's defaults entirely.

### 3.10 `scripts` — inline scripting

```yaml
scripts:
  - name: autosave
    ext: .ps
    mode: vm
    inline: |
      # authored in your .ps dialect
  - { name: nightly, source: scripts/nightly.ps, mode: vm }
```

**`source`** ‖ **`inline`** — exactly one is REQUIRED (`A050` error). `source` is a path relative to the definition file; `inline` is a literal block written to `scripts/<name><ext>`.

**`ext`** **[V]** defaults to `.ps`. Recognized: `.ps`, `.cx`, `.py`, `.lowl`. Others warn `A051`.

**`mode`** is `vm`‖`hybrid`‖`aot`, default `vm`. For `.ps` with mode `vm` or `hybrid`, the scripts stage invokes `gen_desktop bytecode <file> -o <stem>.cxb`. Failure warns `A053` and leaves the source in place — it does not abort.

> `gen_application` **copies script bodies verbatim**. It does not parse or validate your `.ps` dialect. A missing `source` file warns `A052` and skips that script.

### 3.11 `publish` — transformed views

```yaml
publish:
  views:
    - { name: quote, format: xhtml, source: quote_lines, title: "Quotation",
        columns: [sku, quantity, unit_rate, line_total] }
    - { name: margin, format: xslt, source: quote_lines, title: "Margin Pack",
        columns: [sku, unit_cost, line_margin] }
    - { name: export, format: csv, source: quotes, columns: [id, total] }
```

**`format`** **[V]** is `xhtml`‖`html`‖`xslt`‖`json`‖`csv`‖`xml`; unknown warns `A060`. **`source`** names the `gen_container` table or query feeding the view (default `data`). **`title`** defaults to the view name. **`columns`** selects and orders fields.

`xhtml`/`html` emit a page with a `publish_render(rows)` JavaScript entry point the runtime calls with `gen_container` data. `xslt` emits a stylesheet transforming a `rows/row` XML serialization. Other formats emit a JSON descriptor. See §9.

### 3.12 `live` — live data interface

```yaml
live:
  enabled: true
  transport: cppux_binary
  port: 9092
  rate_hz: 30
  inputs:  [gps_fix, sensor_reading]
  outputs: [progress, alert]
  backpressure: drop_oldest
```

Emitted only when `enabled: true`. **`transport`** defaults `cppux_binary`; **`port`** 9092; **`rate_hz`** 30; **`backpressure`** `drop_oldest` (also `drop_newest`, `block`, `fail`). `inputs`/`outputs` are declared channel names — the runtime binds them to your transport. This stage emits a **descriptor**, not a server.

### 3.13 `security` — application and document guards

```yaml
security:
  require_auth: true
  session_timeout: 900
  allow_clipboard_read: true
  allow_clipboard_write: false
  allow_print: true
  allow_export: false
  document:
    copy: allow
    cut: deny
    paste: allow
    print: allow
    watermark: true
    drm: false
  encryption:
    at_rest: true
    in_transit: true
    cipher_component: ciphers/seal.yaml
  roles:
    - { name: cashier, allow: [new_sale, pay, receipt] }
    - { name: manager, allow: [void, discount, export] }
```

Application-level defaults: clipboard read/write `true`, print `true`, export `true`, `session_timeout` 0 (no timeout), `require_auth` `false`. Document-level defaults: all four operations `allow`, `watermark` false, `drm` false. Encryption defaults: `at_rest` false, `in_transit` true.

**`roles`** maps role names to allowed toolbar action **ids**. This is the mechanism that hides `void` from a cashier. Always emitted, even when the section is absent, so the runtime has an explicit policy.

### 3.14 `search` and `ai`

```yaml
search:
  enabled: true
  index_backend: local
  sources: [data]
  fields: [title, subject, sku]
  fuzzy: true

ai:
  enabled: true
  scope: current_dataset
  capabilities: [summarize, draft, whatif, triage]
  provider: { type: hybrid }
  cloud:
    endpoint: vault://ai/endpoint
    api_key: vault://ai/key
```

Both are emitted into a single `search/search.json`. Search defaults: enabled true, `index_backend` local, `sources` `[data]`, `fuzzy` true, `local_service` true. AI defaults: enabled false, `scope` `current_dataset`.

**`scope: current_dataset`** is fixed and is the important guarantee: the assistant operates over the application's own `gen_container` data, not an unbounded corpus. **`capabilities`** are named operations the runtime exposes; they are declared, not implemented, by `gen_application`.

### 3.15 `formulas` — the calculation model

```yaml
formulas:
  engine: calc
  backend: data
  recalc: auto
  functions: [SUM, AVG, ROUND, IF, VLOOKUP, SUMIF]
  named_ranges:
    - { name: line_total, expr: "ROUND(quantity * unit_rate, 2)" }
    - { name: quote_total, expr: "SUM(quote_lines.line_total) - quote_discount" }
  sets:
    - name: by_region
      source: quote_lines
      group_by: [region]
      aggregates: [{ field: line_total, fn: SUM }]
    - name: review_queue
      source: quotes
      filter: "margin_pct < 18"
      order_by: [margin_pct]
  dependencies:
    - "unit_rate -> line_total"
    - "line_total -> quote_total"
```

This is the low-code core. See §8 for the full model.

### 3.16 `sync`

```yaml
sync:
  enabled: true
  provider: s3
  mode: bidirectional
  conflict_resolution: ask_user
  schedule: "*/5 * * * *"
  tables: [documents, quotes]
  endpoints: { bucket: lowl-docs }
```

Consumed from `sync:` or, failing that, `data.cloud_sync`. Emitted only when `enabled: true`. Defaults: provider `s3`, mode `bidirectional` (also read from `sync_mode`), conflict resolution `ask_user`, schedule `*/5 * * * *`. `framework` is fixed to `gen_container_sync`.

### 3.17 `stream`

```yaml
stream:
  enabled: true
  port: 9091
  bind: 127.0.0.1
  protocol: cppux/v2
  compression: zstd
  max_frame_size: 32MiB
  title: "Dashboard"
  width: 640
  height: 480
  web_script: scripts/web_portal.ps
  web_mount: /workspace
```

Emitted when `stream.enabled` is true **or** `build.output` contains `binary_stream`. Produces a `gen_webserver`-compatible definition with three binary routes (`/ux/app_state`, `/ux/presentation`, `/ux/events`) and an embedded browser target. When `build.output` contains `web_component`, additionally emits `<app>_web.json` describing a `.ps` VM component for `gen_webserver`.

### 3.18 `build`

```yaml
build:
  output: [glob_component, cppux_plugin, binary_stream, web_component]
  target: linux
  compiler: gcc
  configuration: Release
```

**`output`** **[V]** is a list; unknown entries warn `A070`. The four forms:

| Form | Meaning |
|---|---|
| `glob_component` | Data layer is loadable by other applications |
| `cppux_plugin` | The application is a cppux ABI plugin |
| `binary_stream` | Emit the stream server definition |
| `web_component` | Emit the `.ps` VM web component descriptor |

**`target`** `linux`‖`windows`‖`macos`; **`compiler`** `gcc`‖`clang`‖`msvc`; **`configuration`** `Debug`‖`Release`‖`RelWithDebInfo`‖`MinSizeRel`. These are passed through to every generated `gen_data_component` definition.

---

## 4. The Component Registry **[P]**

Forty-two components. Inspect with `gen_application.py components`. Items marked `[shell]` are chrome instantiated by the generated shell; `[plugin]` items are emitted as `gen_data_component` definitions.

| Category | Components | C++ written |
|---|---|---|
| **layout** (7) | `toolbar` `sidebar` `statusbar` `tab_bar` `split_view` `panel` `dialog` | **all 7 [I]** |
| **editor** (5) | `text_editor` `code_editor` `spreadsheet_editor` `markdown_editor` `form_editor` | [D] |
| **view** (7) | `list_view` `grid_view` `table_view` `tree_view` `calendar_view` `timeline_view` `kanban_view` | [D] |
| **chart** (5) | `chart_view` `graph_renderer` `presentation_view` `map_view` `diagram_view` | [D] |
| **ai** (3) | `ai_assistant` `ai_suggestion_bar` `ai_review_panel` | [D] |
| **nav** (3) | `file_explorer` `search_panel` `version_history` | [D] |
| **pos** (6) | `pos_terminal` `product_grid` `cart_view` `payment_panel` `receipt_view` `inventory_view` | [D] |
| **reading** (3) | `book_reader` `library_view` `annotation_panel` | [D] |
| **community** (3) | `feed_view` `chat_panel` `event_calendar` | [D] |

Each registry entry carries a `cpp` name used in the generated shell's `registry.load("<cpp>")` call. The mapping is not always the identity — `spreadsheet_editor` → `spreadsheet`, `ai_suggestion_bar` → `ai_suggest`, `event_calendar` → `event_cal`. Consult the registry rather than guessing.

Volume II documents each component's C++ API, options, and events.

---

## 5. Actions, Events, and Material Icons

### 5.1 The four dispatch forms

Every toolbar item's `action` resolves to a `(kind, target)` pair. This is the entire event model.

| Form | Kind | Runtime behavior |
|---|---|---|
| `save` | `builtin` | Handled by the cppux runtime |
| `script:autosave` | `script` | `ScriptVM::instance().run("autosave")` |
| `plugin:calc.evaluate` | `plugin` | `ComponentRegistry::invoke("calc.evaluate")` |
| `component:text_editor.bold` | `component` | `ComponentRegistry::invoke("text_editor.bold")` |

The generated shell contains a static `kActions` table mapping item id → `{icon, kind, target}`, and a single `AppShell::dispatch(action_id)` that switches on kind. Unknown ids log to stderr and return.

**Plugin actions dispatch at runtime, not at link time.** This is what makes the shared-store multi-UI pattern (§13, Volume II) work: a phone definition declares `plugins: []` and still dispatches `plugin:jobs_calc.evaluate`, because the registry loads the `.so` the core build produced.

### 5.2 Role gating

`security.roles[].allow` lists action **ids**. The runtime hides or disables items whose id is absent from the active role's allow-list. Gate by id, not by action string — two items may share an action.

### 5.3 Material icons

The registry is a curated subset of Material Design names. Validate with `gen_application.py icons --search <term>`. Common families:

- **File:** `note_add` `save` `folder_open` `download` `upload` `print` `description` `archive`
- **Edit:** `undo` `redo` `cut` `copy` `paste` `delete` `edit` `edit_note`
- **Format:** `format_bold` `format_italic` `format_underlined` `format_size` `format_align_left` `format_list_bulleted` `spellcheck`
- **Data:** `table` `schema` `functions` `calculate` `filter` `sort` `database` `storage`
- **Chart:** `bar_chart` `pie_chart` `show_chart` `analytics` `insights` `query_stats`
- **Commerce:** `point_of_sale` `payments` `credit_card` `receipt_long` `inventory_2` `sell` `store`
- **Mail:** `email` `send` `reply` `forward` `attach_file` `star` `label`
- **Sync:** `sync` `cloud_upload` `cloud_download` `cloud_sync` `refresh` `backup` `sync_problem`
- **AI:** `psychology` `smart_toy` `lightbulb` `auto_stories` `translate`
- **Nav:** `menu` `home` `search` `settings` `chevron_left` `chevron_right` `fullscreen`

> Names like `content_copy`, `summarize`, `inbox`, `smartphone`, and `qr_code_scanner` are **not** in the registry. Use `copy`, `auto_stories`, `email`, `phone`, and `search` respectively.

---

## 6. Plugin Kinds and Their Generated ABIs **[I]**

When `methods:` is omitted, the kind supplies defaults. These eight method families are the entire backend API of a generated application.

| Kind | `gen_data_component` kind | Default methods |
|---|---|---|
| `data_entry` | `source_component` | `validate(object)->object` sync · `submit(object)->bool` async |
| `calculation` | `library_component` | `evaluate(string,object)->object` sync · `evaluate_set(string,object)->object` async |
| `graph` | `widget_component` | `render(object)->object` async |
| `reporting` | `service_component` | `run_report(string,object)->object` async · `export(string,string)->bool` sync |
| `pos` | `service_component` | `open_sale()->object` sync · `add_item(object)->bool` sync · `take_payment(object)->object` async |
| `data_set` | `source_component` | `load(object)->object` async · `filter(object)->object` async |
| `sync` | `service_component` | `push(object)->bool` async · `pull(object)->bool` async · `resolve_conflict(object)->object` sync |
| `spreadsheet` | `service_component` | `run(object)->object` sync |
| `generic` | `library_component` | `run(object)->object` sync |

Every generated plugin also carries a default memory governor (64 MiB, 20 000 rows, LRU, spill), a `primary` backend, and dependencies `[gencontainer, mapdb, cppux]`. Override any of these per plugin.

---

## 7. The `gen_container` Data Layer **[I]**

### 7.1 What gets generated

From `data:`, the factory emits one `service_component` named `<app>_data` containing:

- **backends** — `primary` from `data.backend`/`data.path`, plus `secondary` when enabled
- **sources** — one `rows_<table>` SQL source per table (`SELECT * FROM <table>`)
- **transforms** — a `table_json` transform wrapping rows as `{ "rows": {{rows}} }`
- **publish.abi.methods** — three generic methods plus two per table:

```
list_tables()            -> object   sync
query(string, object)    -> object   async
execute(string, object)  -> bool     sync
read_<table>(object)     -> object   async
write_<table>(object)    -> bool     sync
```

- **memory** — the normalized governor
- **build** — target/compiler/configuration from `build:`, `output_type: shared`, `cppux_version: 1`, dependencies including `gencontainer` and `cppux` plus `mapdb` or `universal_db`

### 7.2 Backend selection

| Backend | Store | Use when |
|---|---|---|
| `mapdb` | directory of `.schema` + `.table` files | local-first, offline, single user, large blobs |
| `sqlite` | one file | single file portability, moderate concurrency |
| `postgresql` / `mysql` | server | multi-user, shared projects, audit, enterprise |
| `memory` | RAM | caches, ephemeral working sets |
| `csv` `json` `xml` `yaml` `ini` | files | interchange, import/export, legacy |

### 7.3 Two topologies

**Local-first with enterprise replication** — SQLite primary, PostgreSQL secondary. The application works offline; sync reconciles.

```yaml
data:
  backend: sqlite
  path: /var/lib/lowl/app/local.db
  secondary:
    enabled: true
    driver: postgresql
    uri: "host=db.internal;db=app"
    credentials_env: { DB_USER: "vault://db/user", DB_PASS: "vault://db/pass" }
```

**Enterprise with a working cache** — PostgreSQL primary, MapDB secondary. Correct for a shared store where latency matters.

```yaml
data:
  backend: postgresql
  path: "host=db.internal;db=app;sslmode=require"
  secondary:
    enabled: true
    driver: mapdb
    uri: /var/lib/lowl/app/cache/
```

### 7.4 The memory governor

`budget_bytes` accepts human sizes and is normalized (`128MiB` → 134217728). `on_overflow` is the critical setting:

- `evict` — drop cached rows; safe, may re-read
- `spill` — write overflow to disk; **required for blob-heavy applications**
- `stream` — process without materializing
- `throw_error` — fail loudly; use in tests to find budget violations

A book reader, mail client, or media app with `throw_error` will fail on the first large attachment. Use `spill`.

---

## 8. The Calculation Engine — Low-Code Business Logic **[I]**

### 8.1 The concept

> `gen_container` is the data layer. The spreadsheet calculation engine is the business-logic layer. **`formulas` is the program.** Everything else is generated.

A customer authors three things — tables, formulas, and a toolbar — and gets a working application. There is no hand-written C++.

### 8.2 `functions`

The function vocabulary available to expressions. Common set: `SUM`, `AVG`, `COUNT`, `COUNTIF`, `SUMIF`, `MIN`, `MAX`, `ROUND`, `IF`, `VLOOKUP`, `CONCAT`. Declared explicitly so the generated engine knows what to compile.

### 8.3 `named_ranges` — reusable business rules

```yaml
named_ranges:
  - { name: unit_rate,   expr: "VLOOKUP(sku, rate_card, base_rate, region, tier)" }
  - { name: landed_cost, expr: "unit_cost + freight + (unit_cost * duty_pct / 100)" }
  - { name: line_total,  expr: "ROUND(quantity * unit_rate, 2)" }
  - { name: line_margin, expr: "line_total - line_cost" }
  - { name: tier_discount, expr: "IF(tier = 'gold', 0.12, IF(tier = 'silver', 0.06, 0.0))" }
  - { name: margin_floor_ok, expr: "IF(quote_margin_pct >= 18, 'PASS', 'REVIEW')" }
```

Each is `{name, expr}`. A named range may reference columns, other named ranges, and table-qualified aggregates (`SUM(quote_lines.line_total)`). Changing a discount tier is a one-line edit — there is no compiled logic to update.

### 8.4 `sets` — aggregations and filtered views

```yaml
sets:
  - name: by_region
    source: quote_lines
    group_by: [region]
    aggregates:
      - { field: line_total,  fn: SUM }
      - { field: line_margin, fn: SUM }
  - name: review_queue
    source: quotes
    filter: "margin_pct < 18"
    order_by: [margin_pct]
```

A set with `group_by` + `aggregates` is a rollup. A set with `filter` + `order_by` is a **queryable view** — the reporting plugin can render it directly, and a publish view can target it. `evaluate_set` computes them.

### 8.5 `dependencies` — recalculation order

```yaml
dependencies:
  - "landed_cost -> line_cost"
  - "unit_rate -> line_total"
  - "line_total -> quote_subtotal"
  - "quote_subtotal -> quote_total"
  - "quote_total -> quote_margin_pct"
```

Edges are `"A -> B"` meaning B depends on A. Declare them, or accept topological inference from the expressions. Explicit edges are faster and make the model readable.

### 8.6 `recalc` and `backend`

`recalc` is `auto`‖`manual`‖`on_commit`. `auto` recomputes on any source change; `manual` waits for `evaluate`; `on_commit` recomputes when a record is submitted. `backend` names the data source the engine reads — normally `data`, the generated data layer.

### 8.7 Worked economics

The Margin Workbench (§6 of the examples) declares eleven named ranges, three sets, and five dependency edges. That produces:

- a `calculation` plugin with `evaluate` / `evaluate_set`
- a `data_set` plugin with `load` / `filter`
- a `data_entry` plugin with `validate` / `submit`
- a `graph` plugin with `render`
- a `reporting` plugin with `run_report` / `export`
- three publishing views
- a cppux shell with twenty-one wired toolbar actions

The customer wrote a YAML file. Conventionally this is a backend, an ORM, a calculation service, a chart library, a report renderer, and a UI.

---

## 9. Publishing and Transforms **[I]**

### 9.1 XHTML views

For `format: xhtml` or `html`, the factory emits a standalone page with a table skeleton and a single entry point:

```javascript
function publish_render(rows) { /* populates #report tbody */ }
```

The cppux runtime — or `gen_webserver` — calls `publish_render` with `gen_container` data. Columns become `<th>` headers in declared order. The page carries a minimal embedded stylesheet so it renders standalone.

### 9.2 XSLT views

For `format: xslt`, the factory emits an XSLT 1.0 stylesheet matching `rows/row` and projecting the declared columns into an HTML table. This requires `gen_container` to produce an **XML serialization**; the facade supports XML output alongside JSON. Use XSLT when you need server-side transformation before the browser sees anything, or when a reporting pipeline already speaks XSLT.

### 9.3 Pass-through formats

`json`, `csv`, `xml` emit a descriptor (`{name, format, source, columns}`) rather than a rendered artifact. The reporting plugin honors the descriptor at `export` time.

### 9.4 The publishing manifest

`publish/publish.json` records the app name, every emitted view with its file path and source, and `engine: gen_container`. This is the contract a web tier reads to discover available reports.

---

## 10. Scripts and the VM **[I]**

### 10.1 Materialization

Each `scripts:` entry becomes a file under `scripts/`. `source:` entries are copied; `inline:` entries are written with the declared `ext`. The original filename is preserved for `source`, and `<name><ext>` is used for `inline`.

### 10.2 Bytecode compilation

For `.ps` files with `mode: vm` or `hybrid`, the stage runs:

```
gen-desktop bytecode scripts/<name>.ps -o scripts/<name>.cxb
```

Success records `bytecode` in the manifest. Failure warns `A053` and continues — the source is still emitted, so a build on a machine without the VM still produces a usable tree.

### 10.3 What the factory does not do

It does not parse, lint, or interpret your script. It does not verify that a `script:` toolbar action names a declared script. Those are runtime concerns. Add a CI check that cross-references `action: "script:X"` against `scripts[].name` if you want that guarantee.

---

## Volume I End — Continue Options

Volume I has established the factory model, the complete `genapp/v1` schema, the component registry, the action/event system, plugin ABIs, the `gen_container` data layer, the calculation engine, publishing, and scripting.

# MANUAL.md — Volume II-A

## The UI Component Library

*Continues from Volume I (§0–§10). Section numbering is continuous.*

---

## 11. Component Library Conventions

### 11.1 Status of the library

Forty-two components are registered. **Seven are written in C++** — the layout category, which is the chrome every application needs. The remaining thirty-five are specified but not yet implemented.

| Category | Count | Status |
|---|---|---|
| layout | 7 | **[I]** written; integration defects listed in §20 |
| editor | 5 | **[D]** |
| view | 7 | **[D]** |
| chart | 5 | **[D]** |
| ai | 3 | **[D]** |
| nav | 3 | **[D]** |
| pos | 6 | **[D]** |
| reading | 3 | **[D]** |
| community | 3 | **[D]** |

The seven implemented components are sufficient to build a working application shell — window chrome, navigation, multi-document tabs, split panes, docked panels, and dialogs. Everything inside the content area is still to be written.

### 11.2 The file set

Every component ships five files:

```
components/<category>/<name>/
  <name>.hpp          # types, config structs, class declarations
  <name>.cpp          # implementation
  <name>_abi.cpp      # extern "C" bridge + CX_PLUGIN registration
  <name>.yaml         # genapp/v1 component definition (options, events)
  CMakeLists.txt      # shared-library target
```

### 11.3 Namespace and base class

All components live in `namespace lowl_components`. Every widget derives from `cppux::Widget` and overrides some subset of:

```cpp
void on_paint(cppux::PaintContext& ctx);
bool on_mouse_down(cppux::MouseEvent& e);
bool on_mouse_up(cppux::MouseEvent& e);
bool on_mouse_move(cppux::MouseEvent& e);
bool on_mouse_leave();
bool on_mouse_wheel(cppux::MouseEvent& e);
bool on_key_down(cppux::KeyEvent& e);
bool on_key_char(cppux::KeyEvent& e);
bool on_double_click(cppux::MouseEvent& e);
void on_resize(int width, int height);
```

Returning `true` means "handled, stop propagation." Composite widgets (`ToolbarGroup`, `SidebarSection`, `StatusSegment`, `PanelManager`) forward to the child whose `bounds().contains(e.x, e.y)` is true.

### 11.4 Assumed cppux surface — **reconcile before building**

> **Important.** These components were written against an *assumed* cppux API. Your actual `cppux-native` headers may differ in names or signatures. Reconcile this list first; most porting effort is here, not in the component logic.

| Assumed symbol | Used for |
|---|---|
| `cppux::Widget` | base class; `bounds()`, `set_bounds()`, `set_focusable()`, `set_tooltip()`, `invalidate()` |
| `cppux::Rect{x,y,width,height}` | geometry; `.contains(x,y)` |
| `cppux::Color::from_hex(...)`, `::white()`, `::transparent()` | colors |
| `cppux::PaintContext` | `set_color`, `set_font`, `set_opacity`, `fill_rect`, `fill_rounded_rect`, `draw_rounded_rect`, `fill_ellipse`, `draw_line`, `draw_text`, `draw_text_wrapped`, `draw_icon`, `measure_text` |
| `cppux::TextAlign` | `LEFT_TOP`, `LEFT_CENTER`, `CENTER`, `RIGHT_CENTER` |
| `cppux::FontWeight` | `MEDIUM`, `SEMIBOLD` |
| `cppux::MouseEvent` | `.x`, `.y`, `.button`, `.delta_y` |
| `cppux::KeyEvent` | `.key`, `.char_code`, `.modifiers` |
| `cppux::Key` | `Enter`, `Space`, `Escape`, `Backspace`, `Tab`, `Left`, `Right`, `Up`, `Down`, `W` |
| `cppux::Modifier` | `CTRL`, `SHIFT` |
| `cppux::MouseButton` | `MIDDLE` |
| `cppux::key_to_shortcut(e)` | shortcut string construction |
| `cppux::time_ms()` | animation timing |
| `cppux::Window`, `cppux::Application` | shell hosting |
| `cppux::ComponentRegistry::instance()` | `.load(name)`, `.invoke(target)` |
| `cppux::ScriptVM::instance()` | `.run(name)` |
| `CX_PLUGIN`, `CPPUX_EXPORT`, `CPPUX_EXPORT_COMPONENT` | ABI macros |

If `draw_icon` does not exist under that name, the Material icon rendering path is the first thing to fix — every toolbar and sidebar item depends on it.

### 11.5 The ABI bridge pattern

Each component exports a small, stable C surface. Handles are opaque; a single static instance is held per library.

```cpp
static std::unique_ptr<Toolbar> g_toolbar;

extern "C" {
  CPPUX_EXPORT const char* toolbar_component_name();
  CPPUX_EXPORT const char* toolbar_component_version();
  CPPUX_EXPORT int   toolbar_create(const char* style, const char* position);
  CPPUX_EXPORT void  toolbar_destroy();
  CPPUX_EXPORT void* toolbar_get_widget();
  /* ...mutators... */
}

CX_PLUGIN(toolbar_component, "1.0.0", "Toolbar component for cppux applications")
CPPUX_EXPORT_COMPONENT(toolbar_component)
```

**Convention:** `<name>_create` returns `0` on success, `-1` on failure. Mutators return `0`/`-1`. String arguments are `const char*` and MAY be `nullptr` (treated as empty). Boolean arguments are `int` (non-zero = true). `get_widget()` returns the raw `cppux::Widget*` for parenting.

> **Lifetime caution.** The single-static-instance pattern means one instance per loaded library. Two toolbars in one process require either two library copies or a refactor to handle-based creation. This is a known limitation, not a design goal.

### 11.6 Component YAML shape

```yaml
apiVersion: genapp/v1
kind: component
metadata: { name, version, category, description }
ui:       { widget_type, focusable, styles, ... }
options:  { <key>: { type, default, min, max, choices } }
events:   [ { name, payload: { <field>: <type> } } ]
build:    { dependencies, output_type }
```

`options` is the component's own contract. `gen_application` passes `components[].config` through **unvalidated** — the component validates at runtime. Declare defaults here so the generator and the runtime agree.

### 11.7 Build

```cmake
cmake_minimum_required(VERSION 3.16)
project(<name> VERSION 1.0.0 LANGUAGES CXX)
set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
add_library(<name> SHARED <name>.cpp <name>_abi.cpp)
target_include_directories(<name> PRIVATE
    ${CMAKE_CURRENT_SOURCE_DIR} ${CMAKE_CURRENT_SOURCE_DIR}/../include)
set_target_properties(<name> PROPERTIES OUTPUT_NAME "<name>" VERSION 1.0.0 SOVERSION 1)
install(TARGETS <name> LIBRARY DESTINATION lib)
```

---

## 12. `toolbar` **[I]**

### 12.1 Purpose

The application's command surface. Four styles, optional ribbon tabs, grouped items, Material icons, toggle state, keyboard shortcuts, and collapse.

### 12.2 Types

```cpp
enum class ToolbarStyle    : uint8_t { RIBBON, CLASSIC, MINIMAL, ADAPTIVE };
enum class ToolbarPosition : uint8_t { TOP, BOTTOM, LEFT, RIGHT };
enum class ItemState       : uint8_t { NORMAL, HOVER, PRESSED, TOGGLED, DISABLED };
```

### 12.3 Configuration

**`ToolbarItemConfig`**

| Field | Type | Default | Meaning |
|---|---|---|---|
| `id` | string | — | dispatch key |
| `label` | string | — | text (classic/ribbon) |
| `icon` | string | — | Material name |
| `tooltip` | string | — | hover text |
| `shortcut` | string | — | appended to tooltip; registered separately for dispatch |
| `action` | string | `id` | dispatch target |
| `toggle` | bool | false | item is a toggle |
| `toggled` | bool | false | current toggle state |
| `enabled` | bool | true | disabled items render at 0.4 opacity |
| `visible` | bool | true | hidden items are skipped in layout |
| `width` | int | 0 | 0 = auto (36 px) |

**`ToolbarGroupConfig`** — `name`, `label`, `items`, `visible`.
**`ToolbarTabConfig`** — `name`, `label`, `icon`, `groups`, `visible`.

**`ToolbarConfig`**

| Field | Default | Meaning |
|---|---|---|
| `style` | `RIBBON` | see §12.2 |
| `position` | `TOP` | edge |
| `height` | 48 | classic height |
| `ribbon_height` | 96 | ribbon height (32 px tab strip + content) |
| `icon_size` | 24 | icon square |
| `item_spacing` | 4 | between items |
| `group_spacing` | 12 | between groups |
| `padding` | 8 | leading inset |
| `show_labels` | true | render text |
| `show_tooltips` | true | hover tooltips |
| `collapsible` / `collapsed` | true / false | collapse to 24 px |
| `background_color` | `#F5F5F5` | |
| `foreground_color` | `#333333` | |
| `accent_color` | `#4A90D9` | toggle underline, active tab |
| `hover_color` | `#E8E8E8` | |
| `active_color` | `#D0D0D0` | pressed |
| `border_color` | `#DDDDDD` | bottom rule |
| `tabs` / `groups` | empty | ribbon tabs ‖ flat groups |

### 12.4 Class API

```cpp
Toolbar(const ToolbarConfig& = {});

void set_style(ToolbarStyle);
void set_position(ToolbarPosition);
void set_collapsed(bool);
void toggle_collapsed();
ToolbarStyle style() const;
bool is_collapsed() const;

void add_tab(const ToolbarTabConfig&);
void remove_tab(const std::string& name);
void set_active_tab(const std::string& name);
void set_active_tab(int index);
ToolbarTab* active_tab();
int tab_count() const;

void add_group(const ToolbarGroupConfig&);
void remove_group(const std::string& name);
ToolbarGroup* find_group(const std::string& name);
int group_count() const;

void add_item(const std::string& group_name, const ToolbarItemConfig&);
void remove_item(const std::string& id);            // see §20
ToolbarItem* find_item(const std::string& id);      // see §20
void set_item_enabled(const std::string& id, bool);
void set_item_toggled(const std::string& id, bool);
void set_item_visible(const std::string& id, bool);

void set_action_handler(std::function<void(const std::string&)>);
void register_shortcut(const std::string& shortcut, const std::string& action);

ToolbarConfig get_config() const;
void apply_config(const ToolbarConfig&);
```

`set_action_handler` receives the resolved **action** string (or `id` when action is empty). `register_shortcut` populates a map consulted in `on_key_down`; the shortcut string in `ToolbarItemConfig` is display-only.

### 12.5 Rendering behavior

- **RIBBON** paints a 32 px tab strip, then the active tab's groups. Active tab gets a 2 px accent underline.
- **CLASSIC / MINIMAL** paint groups left-to-right with a separator at each group's right edge and an optional group label at the bottom.
- **ADAPTIVE** renders ribbon above 800 px width, classic below.
- **Collapsed** paints only the chevron button.
- Item background: hover `#E8E8E8`, pressed `#D0D0D0`, toggled `#D6E4F0` plus a 3 px accent bar at the bottom.
- Tooltip appears after a 500 ms hover timer and appends the shortcut in parentheses.

### 12.6 Events

| Event | Payload |
|---|---|
| `item_clicked` | `{item_id, action}` |
| `tab_changed` | `{tab_name}` |
| `collapsed_changed` | `{collapsed}` |
| `shortcut_triggered` | `{shortcut, action}` |

### 12.7 ABI

```
toolbar_component_name() / toolbar_component_version()
toolbar_create(style, position) -> int
toolbar_destroy()
toolbar_add_tab(name, label) -> int
toolbar_add_group(tab_name, group_name, group_label) -> int
toolbar_add_item(group_name, id, label, icon, action) -> int
toolbar_set_item_enabled(id, enabled) -> int
toolbar_set_item_toggled(id, toggled) -> int
toolbar_set_active_tab(name) -> int
toolbar_set_collapsed(collapsed) -> int
toolbar_get_widget() -> void*
```

> `toolbar_add_group` ignores `tab_name` and adds to the flat group list. For ribbon layouts, populate `ToolbarTabConfig::groups` before construction. See §20.

### 12.8 Usage

```cpp
ToolbarConfig cfg;
cfg.style = ToolbarStyle::RIBBON;

ToolbarTabConfig file_tab;
file_tab.name = "file"; file_tab.label = "File";
ToolbarGroupConfig g; g.name = "file"; g.label = "File";
g.items = {
  {"new",  "New",  "note_add", "New document", "Ctrl+N", "new"},
  {"save", "Save", "save",     "Save",         "Ctrl+S", "script:autosave"},
};
file_tab.groups.push_back(g);
cfg.tabs.push_back(file_tab);

Toolbar tb(cfg);
tb.set_action_handler([&](const std::string& a){ shell.dispatch(a); });
tb.register_shortcut("Ctrl+S", "script:autosave");
```

---

## 13. `sidebar` **[I]**

### 13.1 Purpose

Collapsible navigation with typed sections, item selection, search, and drag-resize.

### 13.2 Types

```cpp
enum class SidebarPosition    : uint8_t { LEFT, RIGHT };
enum class SidebarSectionType : uint8_t { TREE_VIEW, LIST_VIEW, GRID_VIEW, SEARCH, CUSTOM };
enum class SidebarState       : uint8_t { EXPANDED, COLLAPSED, HIDDEN };
```

### 13.3 Configuration

**`SidebarItemConfig`** — `id`, `label`, `icon`, `tooltip`, `action`, `expandable`, `expanded`, `selected`, `enabled`, `depth`, `parent_id`, `children`, `metadata`.

`depth` drives indentation (16 px per level). `metadata["badge"]` renders a pill on the right. `children` is carried but **not flattened** — supply a pre-order list with explicit `depth`, or flatten yourself. See §20.

**`SidebarSectionConfig`** — `name`, `label`, `icon`, `type`, `binds_to`, `collapsible`, `collapsed`, `visible`, `items`, `options`.

**`SidebarConfig`**

| Field | Default |
|---|---|
| `position` | `LEFT` |
| `width` / `min_width` / `max_width` | 260 / 180 / 400 |
| `header_height` | 40 |
| `item_height` | 32 |
| `section_spacing` | 4 |
| `padding` | 8 |
| `resizable` / `collapsible` | true / true |
| `show_header` / `show_search` | true / true |
| `title` / `title_icon` | `"Navigator"` / `"sidebar"` |
| `background_color` | `#F8F9FA` |
| `foreground_color` | `#333333` |
| `border_color` | `#E0E0E0` |
| `hover_color` | `#EEEEEE` |
| `selected_color` | `#E3F2FD` |
| `accent_color` | `#4A90D9` |

### 13.4 Class API

```cpp
Sidebar(const SidebarConfig& = {});

void set_state(SidebarState);
void toggle_state();                 // EXPANDED <-> COLLAPSED
SidebarState state() const;
bool is_visible() const;             // != HIDDEN

void set_width(int);                 // clamped to [min_width, max_width]
int width() const;

void add_section(const SidebarSectionConfig&);
void remove_section(const std::string& name);
SidebarSection* find_section(const std::string& name);
void set_section_collapsed(const std::string& name, bool);
int section_count() const;

void add_item(const std::string& section, const SidebarItemConfig&);
void remove_item(const std::string& id);
SidebarItem* find_item(const std::string& id);
void select_item(const std::string& id);   // exclusive across all sections
void clear_selection();
std::string selected_item_id() const;

void set_search_enabled(bool);
void perform_search(const std::string&);   // see §20

void set_action_handler(std::function<void(const std::string&)>);
void set_selection_handler(std::function<void(const std::string&)>);
```

### 13.5 Interaction

- Clicking a section header toggles collapse (when `collapsible`).
- Clicking an item's chevron toggles expansion without selecting.
- `select_item` clears every section's selection first, then selects and fires `selection_handler_`.
- Dragging the 4 px edge resizes; delta is negated for `RIGHT`.
- Keyboard: `Enter`/`Space` activates, `Right`/`Left` expand/collapse an expandable item.
- Search box: typing fires the handler per keystroke; `Enter` re-fires; the clear button resets.

### 13.6 Events

`item_selected {item_id, action}` · `section_collapsed {section_name, collapsed}` · `search_performed {query}` · `width_changed {width}` · `state_changed {state}`

### 13.7 ABI

```
sidebar_create(title, position, width) -> int
sidebar_add_section(name, label, icon, type) -> int      // type: tree|list|grid|search
sidebar_add_item(section, id, label, icon, action, depth) -> int
sidebar_select_item(id) -> int
sidebar_set_collapsed(collapsed) -> int
sidebar_set_width(width) -> int
sidebar_set_section_collapsed(name, collapsed) -> int
sidebar_get_widget() -> void*
```

---

## 14. `statusbar` **[I]**

### 14.1 Purpose

Bottom-of-window state: labels, progress, indicators, toggles, separators — with **data binding** so the runtime can push values without knowing widget internals.

### 14.2 Types

```cpp
enum class StatusItemType  : uint8_t { LABEL, ICON, PROGRESS, SEPARATOR, BUTTON, TOGGLE, INDICATOR };
enum class StatusAlignment : uint8_t { LEFT, CENTER, RIGHT };
enum class IndicatorState  : uint8_t { IDLE, ACTIVE, SUCCESS, WARNING, ERROR, SYNCING };
```

Indicator colors: idle `#9E9E9E`, active/syncing `#2196F3`, success `#4CAF50`, warning `#FF9800`, error `#F44336`. `SYNCING` additionally pulses at ~500 ms.

### 14.3 Configuration

**`StatusItemConfig`** — `id`, `type`, `alignment`, `text`, `format`, `binds_to`, `icon`, `tooltip`, `progress`, `indeterminate`, `progress_color`, `action`, `toggled`, `indicator_state`, `width`, `min_width`, `padding`, `visible`, `enabled`, `foreground_color`, `font_size`.

> **Quirk:** `font_size` is a `std::string`, not an int. Empty means 12. Set `"11"` rather than `11`. See §20.

**`format`** supports exactly one placeholder, `{value}`, substituted with the bound value. With no format, the bound value replaces the text outright.

**`StatusBarConfig`** — `height` 28, colors (`#F5F5F5` bg, `#666666` fg, `#E0E0E0` border, plus accent/success/warning/error/syncing), `font_family` `"Inter"`, `font_size` 12, `item_spacing` 12, `padding` 8, `show_border` true, `show_grip` true, `segments`.

### 14.4 Class API

```cpp
StatusBar(const StatusBarConfig& = {});

void add_segment(const StatusSegmentConfig&);
void remove_segment(const std::string& name);
StatusSegment* find_segment(const std::string& name);

void add_item(const std::string& segment, const StatusItemConfig&);
void remove_item(const std::string& id);
StatusItem* find_item(const std::string& id);

void set_text(const std::string& item_id, const std::string&);
void set_value(const std::string& item_id, const std::string&);
void set_progress(const std::string& item_id, float);        // clamped 0..1
void set_indicator(const std::string& item_id, IndicatorState);

void bind(const std::string& item_id, const std::string& source);
void update_binding(const std::string& source, const std::string& value);

void set_action_handler(std::function<void(const std::string&)>);
```

### 14.5 The binding mechanism

`bind(item_id, source)` records a forward map and appends to a reverse index. `update_binding(source, value)` fans out to **every** item bound to that source. This is the intended integration point: the runtime pushes `document.word_count`, `sync.state`, `ai.processing` without touching widgets.

```cpp
sb.bind("words", "document.word_count");
sb.bind("sync",  "sync.state");
// later, from the data layer:
sb.update_binding("document.word_count", "1,284");
sb.update_binding("sync.state", "synced");
```

### 14.6 Events

`item_clicked {item_id, action}` · `binding_updated {source, value}` · `indicator_changed {item_id, state}`

### 14.7 ABI

```
statusbar_create(height) -> int
statusbar_add_segment(name, alignment) -> int              // left|center|right
statusbar_add_label(segment, id, text, binds_to) -> int    // auto-binds when binds_to non-empty
statusbar_add_progress(segment, id, width) -> int
statusbar_add_indicator(segment, id) -> int
statusbar_add_separator(segment) -> int
statusbar_set_text(id, text) / statusbar_set_value(id, value) -> int
statusbar_set_progress(id, float) -> int
statusbar_set_indicator(id, state) -> int                  // idle|active|success|warning|error|syncing
statusbar_update_binding(source, value) -> int
statusbar_get_widget() -> void*
```

---

## 15. `tab_bar` **[I]**

### 15.1 Purpose

Multi-document navigation with close buttons, pinning, modified indicators, reordering, and overflow.

### 15.2 Types

```cpp
enum class TabBarStyle     : uint8_t { UNDERLINE, BOXED, PILL, MINIMAL };
enum class TabBarPosition  : uint8_t { TOP, BOTTOM, LEFT, RIGHT };
enum class TabState        : uint8_t { NORMAL, HOVER, ACTIVE, DRAGGING };
enum class TabOverflowMode : uint8_t { SCROLL, DROPDOWN, SHRINK, NONE };
```

### 15.3 Configuration

**`TabConfig`** — `id`, `label`, `icon`, `tooltip`, `color`, `closable`, `closeable` (alias), `draggable`, `pinned`, `modified`, `enabled`, `visible`, `min_width` 80, `max_width` 200, `metadata`.

Pinned tabs render at 40 px, are laid out first, and are not closable. `modified` draws an 8 px `#FF9800` dot.

**`TabBarConfig`** — `style` UNDERLINE, `position` TOP, `overflow_mode` SCROLL, `height` 36, `tab_min_width` 80, `tab_max_width` 200, `tab_spacing` 2, `padding` 4, `show_new_button`/`show_close_buttons`/`show_icons`/`show_modified_indicator` true, `allow_reorder`/`allow_close`/`allow_new`/`middle_click_close` true, colors, `tabs`, `active_tab_id`.

### 15.4 Class API

```cpp
TabBar(const TabBarConfig& = {});

void add_tab(const TabConfig&);
void add_tab(const std::string& id, const std::string& label, const std::string& icon = "");
void remove_tab(const std::string& id);
void close_tab(const std::string& id);       // see §20 (double handler)
Tab* find_tab(const std::string& id);
Tab* get_tab(int index);
int  tab_count() const;
int  tab_index(const std::string& id) const;

void set_active_tab(const std::string& id);
void set_active_tab(int index);
std::string active_tab_id() const;
Tab* active_tab();
void activate_next_tab();                    // wraps
void activate_prev_tab();                    // wraps

void set_tab_modified(const std::string&, bool);
void set_tab_pinned(const std::string&, bool);
void set_tab_label(const std::string&, const std::string&);   // stub, §20
void set_tab_icon(const std::string&, const std::string&);    // stub, §20

void move_tab(const std::string& id, int new_index);
void move_tab_left(const std::string& id);
void move_tab_right(const std::string& id);

void scroll_left();  void scroll_right();     // §20: missing helper
bool can_scroll_left() const; bool can_scroll_right() const;

void set_tab_click_handler(std::function<void(const std::string&)>);
void set_tab_close_handler(std::function<void(const std::string&)>);
void set_new_tab_handler(std::function<void()>);
void set_reorder_handler(std::function<void(const std::string&, int)>);
```

### 15.5 Keyboard

`Ctrl+Tab` next · `Ctrl+Shift+Tab` previous · `Ctrl+W` close active · middle-click closes.

### 15.6 Events

`tab_selected {tab_id}` · `tab_closed {tab_id}` · `tab_reordered {tab_id, new_index}` · `new_tab_requested {}` · `tab_pinned {tab_id, pinned}`

### 15.7 ABI

```
tab_bar_create(style) -> int                 // underline|boxed|pill|minimal
tab_bar_add_tab(id, label, icon) -> int
tab_bar_remove_tab(id) -> int
tab_bar_set_active(id) -> int
tab_bar_set_modified(id, modified) -> int
tab_bar_set_pinned(id, pinned) -> int
tab_bar_move_tab(id, new_index) -> int
tab_bar_tab_count() -> int
tab_bar_get_widget() -> void*
```

---

## 16. `split_view` **[I]**

### 16.1 Purpose

Two resizable panes with a draggable divider — the backbone of mail (list ‖ reader) and editor-with-preview layouts.

### 16.2 Types

```cpp
enum class SplitOrientation  : uint8_t { HORIZONTAL, VERTICAL };
enum class DividerStyle      : uint8_t { LINE, HANDLE, GRADIENT, NONE };
enum class CollapseDirection : uint8_t { FIRST, SECOND, NONE };
```

`HORIZONTAL` = side-by-side, vertical divider. `VERTICAL` = stacked, horizontal divider.

### 16.3 Configuration

**`SplitPanelConfig`** — `name`, `title`, `icon`, `min_size` 100, `max_size` 0 (unlimited), `preferred_size` 0, `collapsible`, `collapsed`, `resizable`, `visible`, `background_color`, `metadata`.

**`SplitViewConfig`** — `orientation` HORIZONTAL, `divider_style` HANDLE, `collapse_direction` NONE, `divider_width` 6, `divider_hover_width` 8, `split_ratio` 0.5, `min_panel_size` 50, `allow_collapse`/`allow_resize`/`show_divider`/`double_click_collapse` true, `divider_color` `#E0E0E0`, `divider_hover_color` `#4A90D9`, `divider_active_color` `#2196F3`, `background_color` `#F5F5F5`, `first_panel`, `second_panel`.

### 16.4 Class API

```cpp
SplitView(const SplitViewConfig& = {});

void set_orientation(SplitOrientation);
void toggle_orientation();
SplitOrientation orientation() const;

void  set_split_ratio(float);      // clamped 0..1; min/max panel not enforced (§20)
float split_ratio() const;
void  set_split_position(int pixels);
int   split_position() const;

SplitPanel* first_panel();
SplitPanel* second_panel();
void set_panel_content(int index, cppux::Widget*);

void collapse_panel(int index);
void expand_panel(int index);
void toggle_panel(int index);
bool is_panel_collapsed(int index) const;

void set_panel_min_size(int, int);   // stub, §20
void set_panel_max_size(int, int);   // stub, §20
void set_panel_size(int index, int pixels);
int  panel_size(int index) const;

void set_divider_style(DividerStyle);
void set_divider_width(int);

void set_resize_handler(std::function<void(float)>);
void set_collapse_handler(std::function<void(int, bool)>);
void set_orientation_handler(std::function<void(SplitOrientation)>);
```

### 16.5 Interaction

Divider hit area is the divider rect plus 4 px on the drag axis. Dragging updates the ratio live; `resize_handler_` fires on mouse-up. Double-click collapses in `collapse_direction`. `Ctrl+Left/Right` nudges the ratio by 0.05 (Up/Down when vertical). A collapsed panel gets a zero rect and is skipped in painting.

`HANDLE` draws three 4 px dots along the divider's long axis. `GRADIENT` currently delegates to `LINE` (§20).

### 16.6 Events

`split_resized {ratio}` · `panel_collapsed {panel_index, collapsed}` · `orientation_changed {orientation}`

### 16.7 ABI

```
split_view_create(orientation) -> int        // horizontal|vertical
split_view_set_orientation(orientation) -> int
split_view_set_ratio(float) -> int
split_view_collapse_panel(index) / expand_panel(index) / toggle_panel(index) -> int
split_view_is_collapsed(index) -> int
split_view_get_widget() -> void*
```

---

## 17. `panel` **[I]**

### 17.1 Purpose

Dockable, collapsible, pinnable container with a header and action buttons. `PanelManager` arbitrates four docks.

### 17.2 Types

```cpp
enum class PanelDock        : uint8_t { LEFT, RIGHT, TOP, BOTTOM, FLOATING };
enum class PanelState       : uint8_t { EXPANDED, COLLAPSED, HIDDEN, PINNED };
enum class PanelHeaderStyle : uint8_t { DEFAULT, MINIMAL, TABS, NONE };
```

### 17.3 Configuration

**`PanelActionConfig`** — `id`, `icon`, `tooltip`, `action`, `toggle`, `toggled`, `visible`.

The strings `"close"`, `"collapse"`, and `"pin"` are **reserved actions** wired to the panel's own handlers.

**`PanelConfig`** — `name`, `title`, `icon`, `dock` RIGHT, `header_style` DEFAULT, `width` 300, `height` 200, `min_width` 150, `max_width` 500, `min_height` 100, `max_height` 400, `resizable`/`collapsible`/`closeable`/`pinnable` true, `pinned`/`floating`/`modal` false, `background_color` `#FFFFFF`, `header_color` `#F5F5F5`, `border_color` `#E0E0E0`, `accent_color` `#4A90D9`, `header_actions`, `metadata`.

> **Header actions default to empty.** The YAML lists collapse/pin/close, but the C++ constructor does not populate them. Add them explicitly (§17.7) or via `panel_add_action`. See §20.

### 17.4 Class API

```cpp
Panel(const PanelConfig& = {});

void set_state(PanelState);
PanelState state() const;
void expand(); void collapse(); void toggle(); void hide(); void show();
bool is_expanded() const; bool is_collapsed() const; bool is_hidden() const;

void set_pinned(bool); void toggle_pinned(); bool is_pinned() const;
void set_dock(PanelDock); PanelDock dock() const;

void set_width(int);   // clamped
void set_height(int);  // clamped
int width() const; int height() const;

void set_content(cppux::Widget*);
cppux::Widget* content() const;
PanelHeader* header();
void set_title(const std::string&);
void set_icon(const std::string&);

void add_header_action(const PanelActionConfig&);
void remove_header_action(const std::string& id);
void set_action_toggled(const std::string& id, bool);

void set_close_handler(std::function<void()>);
void set_collapse_handler(std::function<void(bool)>);
void set_pin_handler(std::function<void(bool)>);
void set_resize_handler(std::function<void(int,int)>);
void set_action_handler(std::function<void(const std::string&)>);

void animate_expand();   // stub: calls expand()
void animate_collapse(); // stub: calls collapse()
```

### 17.5 `PanelManager`

```cpp
void add_panel(std::unique_ptr<Panel>);
void remove_panel(const std::string& name);
Panel* find_panel(const std::string& name);
int panel_count() const;
void set_panel_dock(const std::string& name, PanelDock);
std::vector<Panel*> panels_in_dock(PanelDock);
void expand_all(); void collapse_all(); void hide_all(); void show_all();
void layout();
```

`layout()` computes the maximum width per left/right dock and maximum height per top/bottom dock, then insets each panel accordingly. Top/bottom panels span the width remaining between the side docks. Hidden panels are skipped. **Multiple panels in the same dock overlap** — stacking is not implemented (§20).

### 17.6 Events

`panel_closed {panel_name}` · `panel_collapsed {panel_name, collapsed}` · `panel_pinned {panel_name, pinned}` · `panel_resized {panel_name, width, height}` · `action_triggered {action_id}`

### 17.7 Usage — populating the header

```cpp
PanelConfig cfg;
cfg.name = "ai"; cfg.title = "AI Assistant"; cfg.icon = "smart_toy";
cfg.dock = PanelDock::RIGHT; cfg.width = 320;
cfg.header_actions = {
  {"collapse", "chevron_right", "Collapse", "collapse", false, false, true},
  {"pin",      "flag",          "Pin",      "pin",      true,  false, true},
  {"close",    "close",         "Close",    "close",    false, false, true},
};
Panel p(cfg);
p.set_content(&ai_widget);
p.set_collapse_handler([&](bool c){ shell.relayout(); });
```

### 17.8 ABI

```
panel_create(title, dock) -> int             // left|right|top|bottom|floating
panel_set_state(state) -> int                // expanded|collapsed|hidden
panel_toggle() -> int
panel_set_pinned(pinned) -> int
panel_set_width(w) / panel_set_height(h) -> int
panel_set_title(title) -> int
panel_add_action(id, icon, action) -> int
panel_get_widget() -> void*
```

---

## 18. `dialog` **[I]**

### 18.1 Purpose

Modal and modeless windows: title bar, content area, button bar. Specializations for message, input, and progress.

### 18.2 Types

```cpp
enum class DialogType     : uint8_t { GENERIC, MESSAGE, INPUT, CONFIRM, FILE_OPEN,
                                      FILE_SAVE, COLOR_PICKER, FONT_PICKER, PROGRESS, SETTINGS };
enum class DialogModality : uint8_t { MODAL, MODELESS, APPLICATION_MODAL };
enum class DialogButton   : uint8_t { OK, CANCEL, YES, NO, APPLY, CLOSE, HELP, CUSTOM };
enum class DialogResult   : uint8_t { NONE, OK, CANCEL, YES, NO, APPLY, CLOSE, CUSTOM };
enum class DialogIcon     : uint8_t { NONE, INFO, WARNING, ERROR, QUESTION };
```

### 18.3 Configuration

**`DialogButtonConfig`** — `type`, `label`, `icon`, `action`, `is_default`, `is_cancel`, `enabled`, `visible`. Empty `label` falls back to the type's canonical text.

**`DialogConfig`** — `name`, `title`, `icon`, `message`, `type` GENERIC, `modality` MODAL, `dialog_icon` NONE, `width` 400, `height` 300, `min_width` 200, `max_width` 800, `min_height` 150, `max_height` 600, `resizable` false, `closeable` true, `center_on_parent` true, `show_title_bar` true, `show_button_bar` true, `animate` true, `background_color` `#FFFFFF`, `title_color` `#333333`, `border_color` `#E0E0E0`, `accent_color` `#4A90D9`, `overlay_color` `rgba(0,0,0,0.3)`, `buttons`, `metadata`.

Geometry is fixed: title bar 40 px, button bar 52 px, buttons 80×32 right-aligned with 8 px gaps.

### 18.4 Class API

```cpp
Dialog(const DialogConfig& = {});

void show(); void hide(); void close();
bool is_visible() const;
void set_result(DialogResult); DialogResult result() const;

void set_content(cppux::Widget*);
cppux::Widget* content() const;
void set_message(const std::string&);

void add_button(const DialogButtonConfig&);
void remove_button(int index);
void set_button_enabled(int index, bool);

void center_on_screen();                       // stub, §20
void center_on_parent(cppux::Widget* parent);
void set_position(int x, int y);

void set_close_handler(std::function<void(DialogResult)>);
void set_button_handler(std::function<void(DialogResult)>);

static DialogResult show_message(title, message, DialogIcon = INFO);
static bool         show_confirm(title, message);
static std::string  show_input(title, prompt, default_value = "");
```

> **The static helpers do not block.** They construct, `show()`, and return immediately — so they always yield `NONE` / `false` / `""`. A modal event loop is required (§20). Use the instance API with handlers until then.

### 18.5 Specializations

| Class | Notes |
|---|---|
| `MessageDialog(title, message, icon, buttons={})` | defaults to a single OK; 350×180 |
| `InputDialog(title, prompt, default="")` | carries `value_`; **no text field is created** (§20) |
| `ProgressDialog(title, message)` | `set_progress`, `set_indeterminate`; 350×150, no button bar, not closeable. **`set_message` recurses infinitely** (§20) |

### 18.6 Events

`dialog_opened {dialog_name}` · `dialog_closed {dialog_name, result}` · `button_clicked {button_type}`

### 18.7 ABI

```
dialog_create(title, type) -> int      // message|input|confirm|progress|settings
dialog_show() / dialog_hide() / dialog_close() -> int
dialog_set_message(message) -> int
dialog_add_button(type, label) -> int  // ok|cancel|yes|no|apply|close
dialog_show_message(title, message) -> int    // returns DialogResult cast
dialog_show_confirm(title, message) -> int    // 1 = yes
dialog_get_widget() -> void*
```

---

## 19. The Remaining Thirty-Five Components **[D]**

Specification sketches. Each will follow the §11.2 file set and §11.5 YAML shape.

### 19.1 Editors

| Component | Core options | Notes |
|---|---|---|
| `text_editor` | `mode` (plain‖rich_text), `spell_check`, `word_wrap`, `auto_save`, `auto_save_interval`, `font_family`, `font_size`, `line_spacing`, `show_ruler`, `show_line_numbers`, `tab_width` | Emits `content_changed`, `selection_changed`, `cursor_moved`, `save_requested`. Toolbar targets: `bold`, `italic`, `underline`, `align`, `bullets`, `font_size`, `spellcheck`. |
| `code_editor` | `language`, `theme`, `line_numbers`, `tab_width`, `auto_complete`, `bracket_match`, `fold` | Syntax highlighting via a lexer table; no LSP in v1. |
| `spreadsheet_editor` | `show_formula_bar`, `show_grid_lines`, `frozen_rows`, `frozen_cols`, `recalc` | Hosts the calc engine (§8). Cell model backed by `gen_container`. |
| `markdown_editor` | `live_preview`, `split_ratio`, `syntax_highlight`, `gfm` | Composes `text_editor` + a renderer. |
| `form_editor` | `fields`, `required`, `one_field_per_row`, `touch_targets`, `validation_mode` | Field types: text, number, date, select, checkbox, file, json. |

### 19.2 Views

`list_view` (`mode` flat‖threaded‖card, `primary_field`, `secondary_field`, `badge_field`, `swipe_actions`, `touch_targets`, `show_preview`) · `grid_view` (`columns`, `show_thumbnails`, `multi_select`) · `table_view` (`columns`, `sortable`, `filterable`, `page_size`) · `tree_view` (`expandable`, `checkboxes`, `indent_per_level`) · `calendar_view` (`view_modes`, `rsvp`) · `timeline_view` (`zoom_range`, `lane_grouping`) · `kanban_view` (`columns`, `wip_limits`, `drag_between_columns`).

### 19.3 Charts

`chart_view` (`chart_types`, `data_source`, `legend`, `axis_format`) · `graph_renderer` (`engine` cairo‖skia, `antialias`, `dpi`) · `presentation_view` (`slide_size`, `transitions`, `presenter_mode`) · `map_view` (`tile_source`, `show_places`, `show_routes`, `clustering`) · `diagram_view` (`diagram_types`, `snap_to_grid`, `connector_style`).

### 19.4 AI

`ai_assistant` (`capabilities`, `context_window`, `temperature`, `max_tokens`, `streaming`, `show_history`, `max_history`) · `ai_suggestion_bar` (`trigger_delay_ms`, `max_suggestions`, `accept_key`) · `ai_review_panel` (`layout` side_by_side‖unified, `show_diff`, `accept_reject`).

### 19.5 Navigation

`file_explorer` (`root`, `show_hidden`, `preview`, `operations`) · `search_panel` (`advanced_filters`, `voice_input`, `saved_searches`) · `version_history` (`compare_mode`, `restore`, `max_revisions`).

### 19.6 POS

`pos_terminal` · `product_grid` (`columns`, `show_images`, `show_prices`, `category_filter`, `touch_targets`) · `cart_view` (`editable_quantities`, `show_subtotal`) · `payment_panel` (`methods`, `split_payment`) · `receipt_view` (`paper_width`, `printer`) · `inventory_view` (`low_stock_threshold`, `reorder_alert`).

### 19.7 Reading

`book_reader` (`formats`, `font_family`, `font_size`, `line_spacing`, `margins`, `themes`) · `library_view` (`show_covers`, `sort_by`, `group_by`) · `annotation_panel` (`highlight_colors`, `note_types`).

### 19.8 Community

`feed_view` (`post_types`, `infinite_scroll`, `show_reactions`) · `chat_panel` (`group_chat`, `direct_messages`, `file_sharing`) · `event_calendar` (`view_modes`, `rsvp`, `reminders`).

---

## 20. Known Defects Register

These are real defects in the seven implemented components. They are listed rather than hidden because a manual that omits them is worse than no manual.

### 20.1 Compile blockers — fix first

| ID | Component | Defect | Fix |
|---|---|---|---|
| **L-01** | `toolbar` | `Toolbar::find_item` contains `for (auto& group : *tab)` but `ToolbarTab` has no `begin()`/`end()`. **Will not compile.** | Add `groups()` accessor returning `const std::vector<std::unique_ptr<ToolbarGroup>>&`, iterate that. |
| **L-02** | `tab_bar` | `scroll_right()` and `can_scroll_right()` call `total_tabs_width()`, which is never declared or defined. **Will not compile.** | Add `int total_tabs_width() const;` summing per-tab widths plus spacing. |

### 20.2 Runtime faults

| ID | Component | Defect | Impact | Fix |
|---|---|---|---|---|
| **L-03** | `dialog` | `ProgressDialog::set_message(m)` calls `set_message(m)` — unbounded recursion. | Stack overflow on first call. | Call `Dialog::set_message(m)`. |
| **L-04** | `panel` | `is_collapsed()` tests `state_ == COLLAPSED`, but `on_paint` gates content on `state_ == EXPANDED`. A `PINNED` panel paints no content. | Pinned panels appear empty. | Paint content when `state_ == EXPANDED \|\| state_ == PINNED`. |
| **L-05** | `tab_bar` | `close_tab()` calls `remove_tab()` then fires `tab_close_handler_`; the `Tab` close path already fired it. | Handler runs twice. | Fire only in `close_tab`, or only in the `Tab` callback. |
| **L-06** | `split_view`, `panel` | `apply_config()` rebuilds `divider_` / `header_` without re-registering handlers. | Drag and header buttons stop working after reconfigure. | Extract a `wire_children()` helper; call from ctor and `apply_config`. |
| **L-07** | `dialog` | `MessageDialog` / `InputDialog` / `ProgressDialog` call `apply_config` in their ctor, which rebuilds the bars and drops handlers. | Buttons and close do nothing. | Same as L-06. |

### 20.3 Layout defects

| ID | Component | Defect | Fix |
|---|---|---|---|
| **L-08** | all composites | `layout_items()` / `layout_groups()` run in the constructor, when `bounds()` is still zero-sized. Children get zero width until the first `on_resize`. | Call layout from `on_resize` and after `set_bounds`; guard against zero bounds. |
| **L-09** | `toolbar` | `ToolbarTab::layout_groups` uses a hard-coded 200 px per group. | Measure items; sum widths. |
| **L-10** | `statusbar` | `StatusBar::layout` uses a hard-coded 200 px per segment; `CENTER` alignment is never laid out; `StatusItem::preferred_width` is unused. | Measure via `PaintContext`; implement center band. |
| **L-11** | `panel` | `PanelManager` overlaps multiple panels in the same dock. | Implement stacking or tabbing per dock. |
| **L-12** | `panel` | `PanelHeader::hit_action` indexes by position including invisible actions, while `paint_actions` skips them. | Build a visible-action index used by both. |
| **L-13** | `dialog` | `center_on_parent` uses `config_.width/height`, not `bounds()`. | Use bounds. |

### 20.4 Stubs — declared but not implemented

| ID | Component | Member |
|---|---|---|
| **L-14** | `toolbar` | `remove_item` (empty body) |
| **L-15** | `sidebar` | `perform_search` (no filtering) |
| **L-16** | `tab_bar` | `set_tab_label`, `set_tab_icon`, `paint_scroll_buttons`, `paint_overflow_dropdown` |
| **L-17** | `split_view` | `set_panel_min_size`, `set_panel_max_size`, `paint_gradient`; `min_panel_size` unenforced in `set_split_ratio` |
| **L-18** | `panel` | `animate_expand`, `animate_collapse` (call non-animated versions) |
| **L-19** | `dialog` | `center_on_screen`, `paint_overlay`, `animate_open`, `animate_close`; static `show_*` helpers do not block; `InputDialog` creates no text field |

### 20.5 Design limitations (not bugs)

| ID | Scope | Limitation |
|---|---|---|
| **L-20** | all | One static instance per loaded library. Multiple instances need a handle-based ABI. |
| **L-21** | `sidebar` | `children` is carried but not flattened; supply pre-order items with explicit `depth`. |
| **L-22** | `statusbar` | `StatusItemConfig::font_size` is a `std::string`. |
| **L-23** | `toolbar` | `toolbar_add_group` ignores `tab_name`; ribbon groups must be set pre-construction. |
| **L-24** | all | Written against an assumed cppux API (§11.4). Reconcile before building. |

### 20.6 Recommended fix order

1. **L-01, L-02** — nothing builds until these are gone.
2. **L-24** — reconcile the cppux surface; expect renames.
3. **L-03, L-04, L-05** — crashes and visibly wrong behavior.
4. **L-06, L-07, L-08** — reconfiguration and first-paint correctness.
5. **L-09 … L-13** — layout fidelity.
6. **L-14 … L-19** — fill stubs as features are needed.

---

