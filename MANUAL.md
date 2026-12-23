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

