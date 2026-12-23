I'll write ten complete, runnable examples that build from a simple scratchpad up to a full enterprise suite — including the office suite, mail system, the phone/desktop dual-UI pattern, and the spreadsheet-engine concept app. Every one is written against the actual `gen_application.py` schema.

---

# Ten Worked Examples

**From a scratchpad to a low-code platform.** Each example is a complete `genapp/v1` definition you can `lint` and `build` as-is. They are ordered by complexity; later ones reuse the patterns of earlier ones.

| # | App | Category | New concepts introduced |
|---|-----|----------|------------------------|
| 1 | Quick Notes | office | window, toolbar, one component, MapDB |
| 2 | Contacts | productivity | `data_entry` plugin, table view, search, CSV publish |
| 3 | Book Reader | reading | blob storage, annotations, AI, stream widget |
| 4 | Field Inspections | utility | forms, XHTML/XSLT publishing, live data, sync |
| 5 | POS Terminal | commerce | POS plugin, security roles, formulas, receipts |
| 6 | **Margin Workbench** | office | **the low-code concept: calc engine + gen_container** |
| 7 | **Office Suite** | office | **writer + sheets + slides, shared store, tabs** |
| 8 | **Mail System** | productivity | **threads, live mail, AI triage, document guards** |
| 9 | **Phone + Desktop** | productivity | **one data layer, two trimmed UIs** |
| 10 | Enterprise Workspace | productivity | everything combined, enterprise backend |

> **Icon rule:** every `icon:` below is in the Material registry (`gen_application.py icons`). Unknown icons warn (`A015`), they don't fail.
> **Name rule:** `metadata.name` is `[a-z][a-z0-9_]` — underscores, not hyphens.
> **Scripts:** inline `.ps` bodies are placeholders; `gen_application` copies them verbatim and compiles to `.cxb` when the VM is present. Write bodies in your own `.ps` dialect.

---

## 1. Quick Notes  `examples/01_notes.yaml`

**Use case.** A single-window scratchpad — the "hello world" of the framework. It proves the whole pipeline (toolbar → editor → gen_container) with the smallest possible definition.

**Demonstrates:** window config, a minimal Material toolbar, one editor component, a one-table MapDB store, search.

```yaml
apiVersion: genapp/v1
kind: application

metadata:
  name: quick_notes
  version: 1.0.0
  category: office
  description: A fast local scratchpad.

window:
  title: "Quick Notes"
  width: 900
  height: 640
  theme: minimal
  accent_color: "#4A90D9"

layout:
  toolbar:
    style: minimal
    groups:
      - name: file
        items:
          - { id: new,  icon: note_add, action: new,  tooltip: "New note" }
          - { id: save, icon: save,     action: save, tooltip: "Save" }
          - { id: find, icon: search,   action: "component:search_panel.open" }
  statusbar:
    items:
      - { type: label, binds_to: note.word_count }

components:
  - { ref: text_editor, slot: main, config: { word_wrap: true, auto_save: true } }

data:
  backend: mapdb
  path: /var/lib/lowl/quick_notes/
  schema:
    tables:
      notes:
        columns:
          - { name: id,         type: uuid, primary_key: true }
          - { name: title,      type: text }
          - { name: body,       type: blob }
          - { name: updated_at, type: datetime }

search: { enabled: true, fuzzy: true, sources: [data] }

build:
  output: [cppux_plugin]
  target: linux
  compiler: gcc
```

```bash
gen_application.py build examples/01_notes.yaml -o gen/ --compile
```

---

## 2. Contacts  `examples/02_contacts.yaml`

**Use case.** An address book shared by other apps (mail, office). Introduces a **data-entry plugin** that validates and submits records, a sortable table, and CSV export.

**Demonstrates:** `data_entry` + `reporting` plugins, `table_view` + `form_editor`, field-scoped search, CSV publishing.

```yaml
apiVersion: genapp/v1
kind: application

metadata:
  name: contacts
  version: 1.0.0
  category: productivity
  description: Shared address book.

window: { title: "Contacts", width: 1100, height: 720, theme: modern }

layout:
  toolbar:
    style: classic
    groups:
      - name: record
        items:
          - { id: add,    icon: add,      action: "plugin:contact_entry.validate" }
          - { id: save,   icon: save,     action: "plugin:contact_entry.submit" }
          - { id: remove, icon: delete,   action: delete }
      - name: data
        items:
          - { id: import, icon: upload,   action: import }
          - { id: export, icon: download, action: "plugin:contact_report.export" }
          - { id: find,   icon: search,   action: "component:search_panel.open" }
  sidebar:
    position: left
    width: 220
    sections:
      - { name: groups, widget: list_view, binds_to: contact.groups }
  statusbar:
    items:
      - { type: label, binds_to: contacts.count }

components:
  - { ref: table_view,  slot: main,   config: { sortable: true } }
  - { ref: form_editor, slot: dialog }

data:
  backend: sqlite
  path: /var/lib/lowl/contacts/contacts.db
  schema:
    tables:
      contacts:
        columns:
          - { name: id,           type: uuid, primary_key: true }
          - { name: display_name, type: text }
          - { name: email,        type: text }
          - { name: phone,        type: text }
          - { name: company,      type: text }
          - { name: group_id,     type: uuid }
      groups:
        columns:
          - { name: id,   type: uuid, primary_key: true }
          - { name: name, type: text }

plugins:
  - { name: contact_entry,  kind: data_entry }
  - { name: contact_report, kind: reporting }

search: { enabled: true, fuzzy: true, fields: [display_name, email, company] }

publish:
  views:
    - { name: directory, format: csv, source: contacts,
        columns: [display_name, email, phone, company] }

build:
  output: [cppux_plugin, glob_component]
  target: linux
  compiler: gcc
```

**Note:** `glob_component` output makes the data layer loadable by other applications — this is how Mail (§8) and the Office Suite (§7) reuse the same contacts.

---

## 3. Book Reader  `examples/03_reader.yaml`

**Use case.** A personal e-library with good typography, highlights, and an AI that can explain a passage. Introduces **blob storage**, annotations, and a **binary-stream widget** showing reading progress on the desktop.

**Demonstrates:** reading components, annotation plugin, AI over the current book, `binary_stream` output, memory spill for large blobs.

```yaml
apiVersion: genapp/v1
kind: application

metadata:
  name: book_reader
  version: 1.0.0
  category: reading
  description: E-library reader with annotations.

window: { title: "Reader", width: 980, height: 760, theme: minimal, accent_color: "#8B6914" }

layout:
  toolbar:
    style: minimal
    groups:
      - name: library
        items:
          - { id: open,   icon: menu_book, action: open }
          - { id: import, icon: upload,    action: import }
      - name: reading
        items:
          - { id: bigger, icon: format_size, action: "component:book_reader.font_up" }
          - { id: mark,   icon: bookmark,    action: "plugin:marks.submit" }
          - { id: notes,  icon: edit_note,   action: "component:annotation_panel.open" }
  sidebar:
    position: left
    width: 280
    sections:
      - { name: library, widget: library_view, binds_to: library.books }
      - { name: toc,     widget: tree_view,    binds_to: book.toc }
  statusbar:
    items:
      - { type: label, binds_to: book.title }
      - { type: label, binds_to: reading.percent }

components:
  - ref: book_reader
    slot: main
    config:
      formats: [epub, pdf, txt]
      font_family: "Georgia"
      font_size: 18
      line_spacing: 1.6
      themes:
        light: { background: "#FFFFFF", text: "#333333" }
        dark:  { background: "#1A1A2E", text: "#E0E0E0" }
        sepia: { background: "#F4ECD8", text: "#5B4636" }
  - { ref: library_view,     slot: sidebar, config: { show_covers: true } }
  - { ref: annotation_panel, slot: panel }
  - { ref: ai_assistant,     slot: panel, config: { capabilities: [summarize, explain, define] } }

data:
  backend: mapdb
  path: /var/lib/lowl/book_reader/
  schema:
    tables:
      books:
        columns:
          - { name: id,       type: uuid, primary_key: true }
          - { name: title,    type: text }
          - { name: author,   type: text }
          - { name: content,  type: blob }
          - { name: cover,    type: blob }
          - { name: position, type: json }
      annotations:
        columns:
          - { name: id,      type: uuid, primary_key: true }
          - { name: book_id, type: uuid }
          - { name: kind,    type: text }
          - { name: text,    type: text }
          - { name: locator, type: json }
  memory: { budget_bytes: 256MiB, cache_rows: 2000, on_overflow: spill }

plugins:
  - { name: marks, kind: data_entry }

ai: { enabled: true, scope: current_dataset, capabilities: [summarize, explain, define] }

stream:
  enabled: true
  port: 9095
  title: "Reader"
  width: 420
  height: 300

build:
  output: [cppux_plugin, binary_stream]
  target: linux
  compiler: gcc
```

**Note:** `on_overflow: spill` lets book blobs exceed the RAM budget without failing — essential for media.

---

## 4. Field Inspections  `examples/04_inspections.yaml`

**Use case.** A technician fills out inspection forms offline; results sync when back online and publish to an HTML report and an XSLT defect rollup. Introduces **publishing**, **live data**, and **sync with conflict resolution**.

**Demonstrates:** form entry, XHTML + XSLT publishing from gen_container, live interface, bidirectional sync, at-rest encryption.

```yaml
apiVersion: genapp/v1
kind: application

metadata:
  name: field_inspections
  version: 1.0.0
  category: utility
  description: Offline inspection capture with publishing and sync.

window: { title: "Inspections", width: 1000, height: 780, theme: modern, accent_color: "#2E7D32" }

layout:
  toolbar:
    style: classic
    groups:
      - name: inspection
        items:
          - { id: new,    icon: note_add,     action: "plugin:inspect_entry.validate" }
          - { id: submit, icon: check_circle, action: "plugin:inspect_entry.submit" }
          - { id: photo,  icon: camera,       action: attach_photo }
      - name: report
        items:
          - { id: publish, icon: description, action: "plugin:inspect_report.run_report" }
          - { id: push,    icon: cloud_upload, action: "plugin:inspect_sync.push" }
          - { id: pull,    icon: cloud_download, action: "plugin:inspect_sync.pull" }
  sidebar:
    position: left
    width: 240
    sections:
      - { name: sites,   widget: tree_view, binds_to: sites.tree }
      - { name: pending, widget: list_view, binds_to: inspections.pending }
  statusbar:
    items:
      - { type: label, binds_to: sync.state }
      - { type: label, binds_to: inspections.pending_count }

components:
  - ref: form_editor
    slot: main
    config:
      fields: [site_id, inspector, checklist, defects, notes, severity]
      required: [site_id, inspector, checklist]
  - { ref: table_view, slot: dialog }
  - { ref: map_view,   slot: dialog }

data:
  backend: sqlite
  path: /var/lib/lowl/field_inspections/inspections.db
  schema:
    tables:
      sites:
        columns:
          - { name: id,   type: uuid, primary_key: true }
          - { name: name, type: text }
          - { name: lat,  type: decimal }
          - { name: lon,  type: decimal }
      inspections:
        columns:
          - { name: id,          type: uuid, primary_key: true }
          - { name: site_id,     type: uuid }
          - { name: inspector,   type: text }
          - { name: checklist,   type: json }
          - { name: defects,     type: json }
          - { name: severity,    type: text }
          - { name: captured_at, type: datetime }
          - { name: sync_state,  type: text }
      photos:
        columns:
          - { name: id,            type: uuid, primary_key: true }
          - { name: inspection_id, type: uuid }
          - { name: image,         type: blob }
  memory: { budget_bytes: 128MiB, on_overflow: spill }

plugins:
  - { name: inspect_entry,  kind: data_entry }
  - { name: inspect_report, kind: reporting }
  - { name: inspect_sync,   kind: sync }

publish:
  views:
    - { name: sheet,   format: xhtml, source: inspections, title: "Inspection Report",
        columns: [site_id, inspector, severity, captured_at] }
    - { name: defects, format: xslt,  source: inspections, title: "Defect Summary",
        columns: [site_id, severity, defects] }
    - { name: export,  format: csv,   source: inspections,
        columns: [id, site_id, inspector, severity, captured_at] }

live:
  enabled: true
  transport: cppux_binary
  port: 9096
  rate_hz: 5
  inputs: [gps_fix, sensor_reading]
  outputs: [inspection_progress, defect_alert]
  backpressure: drop_oldest

sync:
  enabled: true
  provider: s3
  mode: bidirectional
  conflict_resolution: keep_both
  schedule: "*/10 * * * *"
  tables: [inspections, photos]

security:
  require_auth: true
  encryption: { at_rest: true, in_transit: true }

build:
  output: [cppux_plugin, binary_stream]
  target: linux
  compiler: gcc
```

**Note:** `conflict_resolution: keep_both` is correct for offline field work — two inspectors editing the same site produce two records, never a lost edit.

---

## 5. POS Terminal  `examples/05_pos.yaml`

**Use case.** A shop counter: touch-friendly product grid, cart, split payment, receipt printing, and stock decrement. Introduces **security roles**, **document guards**, and **formulas** for line/tax math.

**Demonstrates:** POS plugin, role-based action gating, clipboard restrictions, decimal money columns, formula-driven totals.

```yaml
apiVersion: genapp/v1
kind: application

metadata:
  name: pos_terminal
  version: 1.0.0
  category: commerce
  description: Counter sales with inventory and receipts.

window: { title: "Point of Sale", width: 1024, height: 768, theme: modern, accent_color: "#2E7D32" }

layout:
  toolbar:
    style: minimal
    groups:
      - name: sale
        items:
          - { id: new_sale, icon: point_of_sale, action: "plugin:sales.open_sale" }
          - { id: hold,     icon: pause,         action: hold_sale }
          - { id: void,     icon: cancel,        action: void_sale }
      - name: lookup
        items:
          - { id: scan,     icon: search,        action: scan_barcode }
          - { id: discount, icon: sell,          action: apply_discount }
      - name: close
        items:
          - { id: pay,      icon: payments,      action: "plugin:sales.take_payment" }
          - { id: receipt,  icon: receipt_long,  action: "component:receipt_view.open" }
      - name: backoffice
        items:
          - { id: stock,    icon: inventory_2,   action: "component:inventory_view.open" }
          - { id: report,   icon: analytics,     action: "plugin:sales_report.run_report" }
  sidebar:
    position: right
    width: 340
    sections:
      - { name: cart,    widget: cart_view,     binds_to: sale.items }
      - { name: payment, widget: payment_panel, binds_to: sale.payment }
  statusbar:
    items:
      - { type: label, binds_to: sale.total }
      - { type: label, binds_to: sale.tax }
      - { type: label, binds_to: shift.cashier }

components:
  - { ref: product_grid, slot: main, config: { columns: 4, show_images: true, touch_targets: large } }
  - { ref: cart_view,    slot: sidebar }
  - { ref: payment_panel, slot: panel, config: { methods: [cash, credit_card, debit_card, mobile_pay], split_payment: true } }
  - { ref: receipt_view,  slot: dialog, config: { paper_width: 80mm } }
  - { ref: inventory_view, slot: dialog, config: { low_stock_threshold: 5 } }

data:
  backend: sqlite
  path: /var/lib/lowl/pos_terminal/pos.db
  schema:
    tables:
      products:
        columns:
          - { name: id,       type: uuid, primary_key: true }
          - { name: sku,      type: text }
          - { name: name,     type: text }
          - { name: price,    type: decimal }
          - { name: cost,     type: decimal }
          - { name: tax_rate, type: decimal }
          - { name: stock,    type: integer }
          - { name: barcode,  type: text }
      sales:
        columns:
          - { name: id,             type: uuid, primary_key: true }
          - { name: sale_number,    type: integer }
          - { name: cashier_id,     type: uuid }
          - { name: subtotal,       type: decimal }
          - { name: tax,            type: decimal }
          - { name: total,          type: decimal }
          - { name: payment_method, type: text }
          - { name: status,         type: text }
          - { name: closed_at,      type: datetime }
      sale_lines:
        columns:
          - { name: id,         type: uuid, primary_key: true }
          - { name: sale_id,    type: uuid }
          - { name: product_id, type: uuid }
          - { name: quantity,   type: integer }
          - { name: unit_price, type: decimal }
          - { name: line_total, type: decimal }
      shifts:
        columns:
          - { name: id,           type: uuid, primary_key: true }
          - { name: cashier_id,   type: uuid }
          - { name: opening_cash, type: decimal }
          - { name: closing_cash, type: decimal }
          - { name: opened_at,    type: datetime }

plugins:
  - { name: sales,        kind: pos }
  - { name: sales_report, kind: reporting }
  - { name: stock_sync,   kind: sync }

formulas:
  engine: calc
  functions: [SUM, ROUND, IF]
  named_ranges:
    - { name: line_total, expr: "quantity * unit_price" }
    - { name: sale_tax,   expr: "ROUND(line_total * tax_rate, 2)" }
  recalc: auto
  backend: data

publish:
  views:
    - { name: daily_z, format: xhtml, source: sales, title: "Daily Z Report",
        columns: [sale_number, total, payment_method, closed_at] }
    - { name: reorder, format: xslt, source: products, title: "Reorder List",
        columns: [sku, name, stock] }

security:
  require_auth: true
  allow_clipboard_write: false
  allow_export: false
  session_timeout: 900
  document: { copy: deny, cut: deny, paste: allow, print: allow }
  roles:
    - { name: cashier, allow: [new_sale, pay, receipt, scan] }
    - { name: manager, allow: [void, discount, report, stock, export] }

sync:
  enabled: true
  provider: s3
  mode: upload_only
  tables: [sales, sale_lines]
  schedule: "*/15 * * * *"

build:
  output: [cppux_plugin]
  target: linux
  compiler: gcc
```

**Note:** `security.roles` gates toolbar actions by id — `void` is invisible to a cashier. `formulas` computes money once, in the generated calc engine, so there is no hand-written arithmetic.

---

## 6. Margin Workbench — the low-code concept  `examples/06_margin.yaml`

**Use case.** This is the flagship pattern you asked for: **a customer builds a real business application by writing tables, formulas, and a toolbar — no C++.** A pricing/margin tool: rate cards, cost bases, tiered discounts, quote lines, live margin charts, and a printable quote. Conventionally this is six services and six months; here it is one YAML file.

**The concept in one sentence:** *gen_container is the data layer, the spreadsheet calculation engine is the business-logic layer, and `formulas` is the program — everything else is generated.*

The customer authors only three things:

1. **Tables** — what the business stores.
2. **Formulas / named ranges / sets** — what the business computes.
3. **Components + toolbar actions** — what the user sees and clicks.

The generated plugins expose exactly eight backend methods (`evaluate`, `evaluate_set`, `load`, `filter`, `run_report`, `export`, `render`, `submit`). That is the entire API.

**Demonstrates:** formula-driven logic, sets as aggregations, named ranges as reusable rules, four cooperating plugins on one store, AI what-if, live price feed, multi-format publishing.

```yaml
apiVersion: genapp/v1
kind: application

metadata:
  name: margin_workbench
  version: 1.0.0
  category: office
  description: Low-code pricing and margin app. Logic lives in formulas.

window: { title: "Margin Workbench", width: 1440, height: 900, theme: modern, accent_color: "#1565C0" }

layout:
  toolbar:
    style: ribbon
    groups:
      - name: quote
        items:
          - { id: new_quote, icon: note_add,     action: "plugin:quotes_entry.validate" }
          - { id: commit,    icon: check_circle, action: "plugin:quotes_entry.submit" }
      - name: calculate
        items:
          - { id: recalc,    icon: calculate,    action: "plugin:pricing_calc.evaluate" }
          - { id: tiers,     icon: layers,       action: "plugin:pricing_calc.evaluate_set" }
      - name: analyse
        items:
          - { id: chart,     icon: show_chart,   action: "component:chart_view.render" }
          - { id: whatif,    icon: psychology,   action: "plugin:ai_pricing.run" }
      - name: publish
        items:
          - { id: quote_doc, icon: description,  action: "plugin:quote_report.run_report" }
          - { id: export,    icon: download,     action: "plugin:quote_report.export" }
      - name: data
        items:
          - { id: load,      icon: upload,       action: "plugin:rate_dataset.load" }
          - { id: filter,    icon: filter,       action: "plugin:rate_dataset.filter" }
  sidebar:
    position: left
    width: 260
    sections:
      - { name: quotes,    widget: list_view, binds_to: quotes.open }
      - { name: rate_card, widget: tree_view, binds_to: rate_card.tree }
  statusbar:
    items:
      - { type: label, binds_to: quote.margin_pct }
      - { type: label, binds_to: quote.total }
      - { type: label, binds_to: calc.recalc_state }

components:
  - { ref: spreadsheet_editor, slot: main, config: { show_formula_bar: true, recalc: auto } }
  - { ref: chart_view,    slot: panel, config: { chart_types: [bar, line, scatter] } }
  - { ref: table_view,    slot: dialog }
  - { ref: ai_assistant,  slot: panel, config: { capabilities: [explain_margin, suggest_tier, whatif] } }
  - { ref: version_history, slot: dialog }

data:
  backend: sqlite
  path: /var/lib/lowl/margin_workbench/pricing.db
  schema:
    tables:
      rate_card:
        columns:
          - { name: id,        type: uuid, primary_key: true }
          - { name: sku,       type: text }
          - { name: region,    type: text }
          - { name: tier,      type: text }
          - { name: base_rate, type: decimal }
      cost_basis:
        columns:
          - { name: id,        type: uuid, primary_key: true }
          - { name: sku,       type: text }
          - { name: unit_cost, type: decimal }
          - { name: freight,   type: decimal }
          - { name: duty_pct,  type: decimal }
      customers:
        columns:
          - { name: id,     type: uuid, primary_key: true }
          - { name: name,   type: text }
          - { name: region, type: text }
          - { name: tier,   type: text }
      quotes:
        columns:
          - { name: id,          type: uuid, primary_key: true }
          - { name: customer_id, type: uuid }
          - { name: status,      type: text }
          - { name: subtotal,    type: decimal }
          - { name: discount,    type: decimal }
          - { name: total,       type: decimal }
          - { name: margin_pct,  type: decimal }
      quote_lines:
        columns:
          - { name: id,         type: uuid, primary_key: true }
          - { name: quote_id,   type: uuid }
          - { name: sku,        type: text }
          - { name: quantity,   type: integer }
          - { name: unit_rate,  type: decimal }
          - { name: unit_cost,  type: decimal }
          - { name: line_total, type: decimal }
          - { name: line_margin,type: decimal }
  memory: { budget_bytes: 256MiB, cache_rows: 100000, on_overflow: spill }
  secondary: { enabled: false, driver: postgresql, uri: "host=pricing.internal;db=pricing" }

# ---- THE PROGRAM: business logic as formulas. No C++ is written. ----
formulas:
  engine: calc
  backend: data
  recalc: auto
  functions: [SUM, AVG, ROUND, IF, VLOOKUP, SUMIF]
  named_ranges:
    - { name: unit_rate,       expr: "VLOOKUP(sku, rate_card, base_rate, region, tier)" }
    - { name: landed_cost,     expr: "unit_cost + freight + (unit_cost * duty_pct / 100)" }
    - { name: line_total,      expr: "ROUND(quantity * unit_rate, 2)" }
    - { name: line_cost,       expr: "ROUND(quantity * landed_cost, 2)" }
    - { name: line_margin,     expr: "line_total - line_cost" }
    - { name: tier_discount,   expr: "IF(tier = 'gold', 0.12, IF(tier = 'silver', 0.06, 0.0))" }
    - { name: quote_subtotal,  expr: "SUM(quote_lines.line_total)" }
    - { name: quote_discount,  expr: "ROUND(quote_subtotal * tier_discount, 2)" }
    - { name: quote_total,     expr: "quote_subtotal - quote_discount" }
    - { name: quote_margin_pct,expr: "IF(quote_subtotal = 0, 0, ROUND(100 * (quote_total - SUM(quote_lines.line_cost)) / quote_total, 2))" }
    - { name: margin_floor_ok, expr: "IF(quote_margin_pct >= 18, 'PASS', 'REVIEW')" }
  sets:
    - name: by_region
      source: quote_lines
      group_by: [region]
      aggregates: [{ field: line_total, fn: SUM }, { field: line_margin, fn: SUM }]
    - name: by_tier
      source: quotes
      group_by: [tier]
      aggregates: [{ field: total, fn: SUM }, { field: margin_pct, fn: AVG }]
    - name: review_queue
      source: quotes
      filter: "margin_pct < 18"
      order_by: [margin_pct]
  dependencies:
    - "landed_cost -> line_cost"
    - "unit_rate -> line_total"
    - "line_total -> quote_subtotal"
    - "quote_subtotal -> quote_total"
    - "quote_total -> quote_margin_pct"

plugins:
  - { name: pricing_calc,  kind: calculation }
  - { name: rate_dataset,  kind: data_set }
  - { name: quotes_entry,  kind: data_entry }
  - { name: margin_graph,  kind: graph }
  - { name: quote_report,  kind: reporting }
  - { name: ai_pricing,    kind: generic }

publish:
  views:
    - { name: customer_quote, format: xhtml, source: quote_lines, title: "Quotation",
        columns: [sku, quantity, unit_rate, line_total] }
    - { name: internal_margin, format: xslt, source: quote_lines, title: "Margin Pack",
        columns: [sku, quantity, unit_rate, unit_cost, line_margin] }
    - { name: review_queue, format: xhtml, source: quotes, title: "Below Floor",
        columns: [id, customer_id, total, margin_pct] }

live:
  enabled: true
  transport: cppux_binary
  port: 9097
  rate_hz: 2
  inputs: [fx_rate_feed]
  outputs: [quote_total, quote_margin_pct, margin_alert]
  backpressure: block

ai: { enabled: true, scope: current_dataset, capabilities: [explain_margin, suggest_tier, whatif] }

security:
  require_auth: true
  document: { copy: allow, paste: allow, print: allow, watermark: true }
  encryption: { at_rest: true, in_transit: true }
  roles:
    - { name: analyst,  allow: [recalc, chart, load, filter] }
    - { name: approver, allow: [commit, publish, export] }

sync:
  enabled: true
  provider: s3
  mode: bidirectional
  conflict_resolution: ask_user
  tables: [quotes, quote_lines]

build:
  output: [glob_component, cppux_plugin, binary_stream]
  target: linux
  compiler: gcc
```

**Why this is "very little code."** The customer wrote eleven named ranges and three sets. That is the whole pricing engine. Changing a discount is a one-line edit to `tier_discount`; there is no hand-written logic to recompile. Flip `data.secondary.enabled: true` and the same app runs on PostgreSQL. The `review_queue` set (a filtered view) is directly renderable by the reporting plugin and the `Below Floor` publish view.

---

## 7. Office Suite  `examples/07_office.yaml`

**Use case.** Writer, Sheets, and Slides as **one application on one store** — shared library, assets, revisions, and AI. Opening a document swaps the main editor by its `kind`. This is what makes it a *suite*, not three apps.

**Demonstrates:** `tab_bar`, three editors sharing `slot: main`, a `kind`-discriminated `documents` table, revision history, cross-kind publishing.

```yaml
apiVersion: genapp/v1
kind: application

metadata:
  name: office_suite
  version: 1.0.0
  category: office
  description: Writer, Sheets, and Slides on one gen_container store.

window: { title: "Office", width: 1600, height: 950, theme: modern, accent_color: "#1565C0" }

layout:
  toolbar:
    style: ribbon
    groups:
      - name: file
        items:
          - { id: new_doc,   icon: note_add,    action: new_document }
          - { id: new_sheet, icon: table,       action: new_spreadsheet }
          - { id: new_deck,  icon: view_module, action: new_presentation }
          - { id: open,      icon: folder_open, action: open }
          - { id: save,      icon: save,        action: "script:autosave" }
          - { id: export,    icon: download,    action: "plugin:doc_report.export" }
          - { id: print,     icon: print,       action: print }
      - name: edit
        items:
          - { id: undo, icon: undo, action: undo }
          - { id: redo, icon: redo, action: redo }
          - { id: copy, icon: copy, action: copy }
          - { id: paste,icon: paste,action: paste }
          - { id: find, icon: search, action: "component:search_panel.open" }
      - name: format
        items:
          - { id: bold,   icon: format_bold,   action: "component:text_editor.bold" }
          - { id: italic, icon: format_italic, action: "component:text_editor.italic" }
          - { id: under,  icon: format_underlined, action: "component:text_editor.underline" }
          - { id: bullets,icon: format_list_bulleted, action: "component:text_editor.bullets" }
      - name: insert
        items:
          - { id: image, icon: image,     action: insert_asset }
          - { id: chart, icon: bar_chart, action: "plugin:suite_graph.render" }
          - { id: link,  icon: link,      action: insert_link }
      - name: review
        items:
          - { id: spell,   icon: spellcheck, action: "component:text_editor.spellcheck" }
          - { id: history, icon: history,    action: "component:version_history.open" }
      - name: ai
        items:
          - { id: draft,   icon: edit_note,    action: "plugin:suite_ai.run" }
          - { id: summary, icon: auto_stories, action: "plugin:suite_ai.run" }
      - name: present
        items:
          - { id: slides, icon: view_module, action: "component:presentation_view.open" }
          - { id: full,   icon: fullscreen,  action: "component:presentation_view.present" }
  sidebar:
    position: left
    width: 280
    sections:
      - { name: library, widget: file_explorer, binds_to: library.documents }
      - { name: outline, widget: tree_view,     binds_to: document.outline }
      - { name: sheets,  widget: list_view,     binds_to: workbook.sheets }
      - { name: slides,  widget: grid_view,     binds_to: deck.slides }
  statusbar:
    items:
      - { type: label, binds_to: document.kind }
      - { type: label, binds_to: document.word_count }
      - { type: label, binds_to: sync.state }

components:
  - { ref: tab_bar,           slot: main, config: { style: underline, allow_reorder: true } }
  - { ref: text_editor,       slot: main, config: { mode: rich_text, spell_check: true, auto_save: true } }
  - { ref: spreadsheet_editor,slot: main, config: { show_formula_bar: true, recalc: auto } }
  - { ref: presentation_view, slot: main, config: { slide_size: "16:9", presenter_mode: true } }
  - { ref: chart_view,        slot: dialog }
  - { ref: ai_assistant,      slot: panel, config: { capabilities: [draft, summarize, rewrite, translate] } }
  - { ref: ai_review_panel,   slot: panel }
  - { ref: version_history,   slot: dialog }
  - { ref: file_explorer,     slot: sidebar }
  - { ref: search_panel,      slot: dialog }

data:
  backend: mapdb
  path: /var/lib/lowl/office_suite/
  schema:
    tables:
      documents:
        columns:
          - { name: id,          type: uuid, primary_key: true }
          - { name: kind,        type: text }
          - { name: title,       type: text }
          - { name: content,     type: blob }
          - { name: version,     type: integer }
          - { name: folder_id,   type: uuid }
          - { name: modified_at, type: datetime }
      sheets:
        columns:
          - { name: id,          type: uuid, primary_key: true }
          - { name: document_id, type: uuid }
          - { name: name,        type: text }
          - { name: cells,       type: blob }
      slides:
        columns:
          - { name: id,          type: uuid, primary_key: true }
          - { name: document_id, type: uuid }
          - { name: order_index, type: integer }
          - { name: content,     type: blob }
      revisions:
        columns:
          - { name: id,          type: uuid, primary_key: true }
          - { name: document_id, type: uuid }
          - { name: version,     type: integer }
          - { name: content,     type: blob }
          - { name: author,      type: text }
          - { name: created_at,  type: datetime }
      assets:
        columns:
          - { name: id,          type: uuid, primary_key: true }
          - { name: document_id, type: uuid }
          - { name: kind,        type: text }
          - { name: data,        type: blob }
      folders:
        columns:
          - { name: id,        type: uuid, primary_key: true }
          - { name: name,      type: text }
          - { name: parent_id, type: uuid }
  memory: { budget_bytes: 512MiB, cache_rows: 50000, on_overflow: spill }

plugins:
  - { name: suite_calc,  kind: calculation }
  - { name: suite_graph, kind: graph }
  - { name: doc_report,  kind: reporting }
  - { name: suite_ai,    kind: generic }
  - { name: suite_sync,  kind: sync }

formulas:
  engine: calc
  backend: data
  recalc: auto
  functions: [SUM, AVG, COUNT, IF, VLOOKUP, ROUND, CONCAT]

scripts:
  - name: autosave
    ext: .ps
    mode: vm
    inline: |
      # autosave — write current document, append a revision, refresh sync state.
      # (authored in your .ps dialect)

publish:
  views:
    - { name: document_html, format: xhtml, source: documents, title: "Document",
        columns: [title, kind, modified_at] }
    - { name: workbook,      format: xslt,  source: sheets,    title: "Workbook Report",
        columns: [name] }
    - { name: handout,       format: xhtml, source: slides,    title: "Slide Handout",
        columns: [order_index] }

ai: { enabled: true, scope: current_dataset, capabilities: [draft, summarize, rewrite, translate] }

sync:
  enabled: true
  provider: s3
  mode: bidirectional
  conflict_resolution: keep_both
  tables: [documents, sheets, slides, assets]
  schedule: "*/5 * * * *"

build:
  output: [glob_component, cppux_plugin, binary_stream]
  target: linux
  compiler: gcc

stream: { enabled: true, port: 9099, title: "Office", width: 520, height: 360 }
```

**Note:** three components use `slot: main`; `tab_bar` shows the one matching the open document's `kind`. All three read the same `documents` table — that shared store is the suite.

---

## 8. Mail System  `examples/08_mail.yaml`

**Use case.** A desktop mail client with folders, threads, attachments, offline cache, AI triage, and compliance guards. There is **no mail component** in the registry — you compose one from `split_view` + threaded `list_view` + `text_editor`. That is the point of a component library.

**Demonstrates:** composition without a domain widget, `live` push delivery, `sync` reconciliation, AI triage written to a table, clipboard/export restrictions.

```yaml
apiVersion: genapp/v1
kind: application

metadata:
  name: mail_system
  version: 1.0.0
  category: productivity
  description: Threaded mail with offline cache, AI triage, and live delivery.

window: { title: "Mail", width: 1500, height: 900, theme: modern, accent_color: "#00695C" }

layout:
  toolbar:
    style: classic
    groups:
      - name: compose
        items:
          - { id: new,    icon: note_add,    action: "plugin:mail_entry.validate" }
          - { id: send,   icon: send,        action: "plugin:mail_entry.submit" }
          - { id: attach, icon: attach_file, action: attach_file }
      - name: reply
        items:
          - { id: reply,   icon: reply,   action: reply }
          - { id: forward, icon: forward, action: forward }
      - name: organise
        items:
          - { id: archive, icon: archive, action: archive }
          - { id: star,    icon: star,    action: star }
          - { id: label,   icon: label,   action: apply_label }
          - { id: delete,  icon: delete,  action: delete }
      - name: sync
        items:
          - { id: refresh, icon: refresh,      action: "plugin:mail_sync.pull" }
          - { id: push,    icon: cloud_upload, action: "plugin:mail_sync.push" }
      - name: assist
        items:
          - { id: triage,  icon: smart_toy,    action: "plugin:mail_ai.run" }
          - { id: summary, icon: auto_stories, action: "plugin:mail_ai.run" }
          - { id: find,    icon: search,       action: "component:search_panel.open" }
  sidebar:
    position: left
    width: 240
    sections:
      - { name: folders, widget: tree_view, binds_to: mail.folders }
      - { name: labels,  widget: list_view, binds_to: mail.labels }
  statusbar:
    items:
      - { type: label, binds_to: mail.unread_count }
      - { type: label, binds_to: sync.state }

components:
  - { ref: split_view, slot: main, config: { orientation: horizontal, split_ratio: 0.38 } }
  - { ref: list_view,  slot: main, config: { mode: threaded, show_preview: true } }
  - { ref: text_editor,slot: main, config: { mode: rich_text, spell_check: true } }
  - { ref: search_panel, slot: dialog }
  - { ref: ai_assistant, slot: panel, config: { capabilities: [triage, summarize, draft_reply] } }
  - { ref: calendar_view, slot: dialog }

data:
  backend: mapdb
  path: /var/lib/lowl/mail_system/
  schema:
    tables:
      accounts:
        columns:
          - { name: id,        type: uuid, primary_key: true }
          - { name: address,   type: text }
          - { name: imap_host, type: text }
          - { name: smtp_host, type: text }
          - { name: cred_ref,  type: text }
      folders:
        columns:
          - { name: id,         type: uuid, primary_key: true }
          - { name: account_id, type: uuid }
          - { name: name,       type: text }
          - { name: parent_id,  type: uuid }
          - { name: unread,     type: integer }
      messages:
        columns:
          - { name: id,          type: uuid, primary_key: true }
          - { name: folder_id,   type: uuid }
          - { name: thread_id,   type: uuid }
          - { name: from_addr,   type: text }
          - { name: to_addrs,    type: json }
          - { name: subject,     type: text }
          - { name: body,        type: blob }
          - { name: flags,       type: json }
          - { name: received_at, type: datetime }
          - { name: sync_state,  type: text }
      attachments:
        columns:
          - { name: id,         type: uuid, primary_key: true }
          - { name: message_id, type: uuid }
          - { name: filename,   type: text }
          - { name: data,       type: blob }
      outbox:
        columns:
          - { name: id,        type: uuid, primary_key: true }
          - { name: payload,   type: blob }
          - { name: attempts,  type: integer }
          - { name: queued_at, type: datetime }
      ai_triage:
        columns:
          - { name: id,         type: uuid, primary_key: true }
          - { name: message_id, type: uuid }
          - { name: category,   type: text }
          - { name: priority,   type: integer }
          - { name: summary,    type: text }
  memory: { budget_bytes: 512MiB, cache_rows: 200000, on_overflow: spill }

plugins:
  - { name: mail_entry,   kind: data_entry }
  - { name: mail_sync,    kind: sync }
  - { name: mail_ai,      kind: generic }
  - { name: mail_dataset, kind: data_set }

live:
  enabled: true
  transport: cppux_binary
  port: 9100
  rate_hz: 10
  inputs: [imap_idle_notice, smtp_status]
  outputs: [unread_count, new_message_notice]
  backpressure: drop_oldest

search: { enabled: true, fuzzy: true, fields: [subject, from_addr, body] }
ai: { enabled: true, scope: current_dataset, capabilities: [triage, summarize, draft_reply] }

formulas:
  engine: calc
  backend: data
  functions: [COUNT, COUNTIF, SUM, IF]
  named_ranges:
    - { name: unread_total, expr: "SUM(folders.unread)" }
    - { name: is_urgent,    expr: "IF(ai_triage.priority >= 4, 'URGENT', 'NORMAL')" }
  sets:
    - { name: urgent_queue, source: ai_triage, filter: "priority >= 4", order_by: [priority] }

security:
  require_auth: true
  session_timeout: 600
  allow_clipboard_write: false
  allow_export: false
  document: { copy: allow, cut: deny, paste: allow, print: allow, watermark: true }
  encryption: { at_rest: true, in_transit: true, cipher_component: ciphers/mail_seal.yaml }
  roles:
    - { name: reader, allow: [reply, forward, star, archive, find] }
    - { name: owner,  allow: [send, delete, export, triage, push] }

sync:
  enabled: true
  provider: webdav
  mode: bidirectional
  conflict_resolution: keep_newest
  schedule: "*/2 * * * *"
  tables: [messages, folders, outbox]

publish:
  views:
    - { name: thread_print, format: xhtml, source: messages, title: "Conversation",
        columns: [from_addr, subject, received_at] }
    - { name: triage_digest, format: xslt, source: ai_triage, title: "Triage Digest",
        columns: [category, priority, summary] }

build:
  output: [glob_component, cppux_plugin, binary_stream]
  target: linux
  compiler: gcc

stream: { enabled: true, port: 9101, title: "Mail", width: 380, height: 280 }
```

**Note:** `ai_triage` is a *table*, not a service. AI writes rows; `formulas.sets` builds the urgent queue; `publish` renders the digest. `allow_clipboard_write: false` + `document.copy: allow` lets users copy inside the app but not paste out — a common regulated-mail requirement.

---

## 9. Phone + Desktop — one data layer, two UIs  `examples/09_*`

**Use case.** Field staff carry a phone; the office uses a desktop. Both see the **same records, same computed totals, same sync state** — but the phone can't afford a ribbon, a 280px sidebar, and eleven dialogs.

**The mechanism (no `include:` needed):**

1. A **core** definition owns the data + plugins. Build it once with `--compile`.
2. Each **UI** definition declares a byte-identical `data.backend` + `data.path`, so its generated data component opens the *same store*.
3. UI definitions set `plugins: []`. Toolbar actions like `plugin:jobs_calc.evaluate` dispatch at **runtime** through the registry, loading the `.so` the core build produced. No recompilation.

The phone is trimmed: `minimal` toolbar (2 groups vs 7), no sidebar, card `list_view` instead of `table_view`+`split_view`, one dialog, large touch targets, smaller memory, `MinSizeRel`.

### 9a. Core — data + logic owner  `examples/09a_core.yaml`

```yaml
apiVersion: genapp/v1
kind: application
metadata: { name: workspace_core, version: 1.0.0, category: productivity,
            description: Shared data + logic for desktop and phone. }
window: { title: "Workspace Core", width: 640, height: 400, theme: minimal }
components:
  - { ref: table_view, slot: main, config: { read_only: true } }

data:
  backend: sqlite
  path: /var/lib/lowl/workspace/shared.db
  schema:
    tables:
      jobs:
        columns:
          - { name: id,          type: uuid, primary_key: true }
          - { name: customer_id, type: uuid }
          - { name: title,       type: text }
          - { name: status,      type: text }
          - { name: priority,    type: integer }
          - { name: assigned_to, type: text }
          - { name: due_at,      type: datetime }
      job_lines:
        columns:
          - { name: id,         type: uuid, primary_key: true }
          - { name: job_id,     type: uuid }
          - { name: sku,        type: text }
          - { name: quantity,   type: integer }
          - { name: unit_rate,  type: decimal }
          - { name: line_total, type: decimal }
      customers:
        columns:
          - { name: id,      type: uuid, primary_key: true }
          - { name: name,    type: text }
          - { name: phone,   type: text }
      rate_card:
        columns:
          - { name: id,        type: uuid, primary_key: true }
          - { name: sku,       type: text }
          - { name: base_rate, type: decimal }
  memory: { budget_bytes: 128MiB, cache_rows: 50000, on_overflow: spill }

plugins:
  - { name: jobs_calc,    kind: calculation }
  - { name: jobs_entry,   kind: data_entry }
  - { name: jobs_dataset, kind: data_set }
  - { name: jobs_report,  kind: reporting }
  - { name: jobs_sync,    kind: sync }

formulas:
  engine: calc
  backend: data
  recalc: auto
  functions: [SUM, ROUND, IF, VLOOKUP, COUNTIF]
  named_ranges:
    - { name: unit_rate,  expr: "VLOOKUP(sku, rate_card, base_rate)" }
    - { name: line_total, expr: "ROUND(quantity * unit_rate, 2)" }
    - { name: job_total,  expr: "SUM(job_lines.line_total)" }
    - { name: is_overdue, expr: "IF(due_at < NOW(), 'OVERDUE', 'OK')" }
  sets:
    - { name: my_open, source: jobs, filter: "status = 'open'", order_by: [priority, due_at] }

sync: { enabled: true, provider: s3, mode: bidirectional, conflict_resolution: keep_newest,
        schedule: "*/5 * * * *", tables: [jobs, job_lines] }
security: { require_auth: true, encryption: { at_rest: true, in_transit: true } }
build: { output: [glob_component], target: linux, compiler: gcc }
```

### 9b. Desktop UI — full  `examples/09b_desktop.yaml`

```yaml
apiVersion: genapp/v1
kind: application
metadata: { name: workspace_desktop, version: 1.0.0, category: productivity,
            description: Full desktop UI over the shared store. }
window: { title: "Workspace", width: 1560, height: 920, theme: modern, accent_color: "#1565C0" }

layout:
  toolbar:
    style: ribbon
    groups:
      - name: job
        items:
          - { id: new,    icon: note_add,     action: "plugin:jobs_entry.validate" }
          - { id: commit, icon: check_circle, action: "plugin:jobs_entry.submit" }
      - name: calc
        items:
          - { id: recalc, icon: calculate,    action: "plugin:jobs_calc.evaluate" }
          - { id: sets,   icon: functions,    action: "plugin:jobs_calc.evaluate_set" }
      - name: analyse
        items:
          - { id: chart,  icon: show_chart,   action: "component:chart_view.render" }
          - { id: kanban, icon: view_module,  action: "component:kanban_view.open" }
      - name: publish
        items:
          - { id: report, icon: description,  action: "plugin:jobs_report.run_report" }
          - { id: export, icon: download,     action: "plugin:jobs_report.export" }
      - name: sync
        items:
          - { id: push,   icon: cloud_upload, action: "plugin:jobs_sync.push" }
          - { id: pull,   icon: cloud_download, action: "plugin:jobs_sync.pull" }
  sidebar:
    position: left
    width: 280
    sections:
      - { name: queues,    widget: list_view,     binds_to: jobs.sets }
      - { name: customers, widget: tree_view,     binds_to: customers.tree }
      - { name: calendar,  widget: calendar_view, binds_to: jobs.due }
  statusbar:
    items:
      - { type: label, binds_to: jobs.open_count }
      - { type: label, binds_to: sync.state }

components:
  - { ref: split_view, slot: main, config: { orientation: horizontal, split_ratio: 0.42 } }
  - { ref: table_view, slot: main, config: { sortable: true, filterable: true } }
  - { ref: form_editor, slot: main }
  - { ref: kanban_view, slot: dialog }
  - { ref: chart_view,  slot: panel }
  - { ref: map_view,    slot: dialog }
  - { ref: ai_assistant, slot: panel }
  - { ref: version_history, slot: dialog }
  - { ref: search_panel, slot: dialog }

# IDENTICAL to core — this is what shares the store.
data:
  backend: sqlite
  path: /var/lib/lowl/workspace/shared.db
  schema:
    tables:
      jobs:
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: customer_id, type: uuid }
          - { name: title, type: text }
          - { name: status, type: text }
          - { name: priority, type: integer }
          - { name: assigned_to, type: text }
          - { name: due_at, type: datetime }
      job_lines:
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: job_id, type: uuid }
          - { name: sku, type: text }
          - { name: quantity, type: integer }
          - { name: unit_rate, type: decimal }
          - { name: line_total, type: decimal }
      customers:
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: name, type: text }
          - { name: phone, type: text }
      rate_card:
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: sku, type: text }
          - { name: base_rate, type: decimal }
  memory: { budget_bytes: 128MiB, cache_rows: 50000, on_overflow: spill }

plugins: []   # core owns them; actions dispatch at runtime

formulas:
  engine: calc
  backend: data
  recalc: auto
  functions: [SUM, ROUND, IF, VLOOKUP, COUNTIF]
  named_ranges:
    - { name: unit_rate,  expr: "VLOOKUP(sku, rate_card, base_rate)" }
    - { name: line_total, expr: "ROUND(quantity * unit_rate, 2)" }
    - { name: job_total,  expr: "SUM(job_lines.line_total)" }
    - { name: is_overdue, expr: "IF(due_at < NOW(), 'OVERDUE', 'OK')" }

publish:
  views:
    - { name: work_order, format: xhtml, source: jobs, title: "Work Order",
        columns: [title, status, priority, due_at] }

ai: { enabled: true, scope: current_dataset, capabilities: [summarize, prioritise] }
sync: { enabled: true, provider: s3, mode: bidirectional, conflict_resolution: keep_newest,
        schedule: "*/5 * * * *", tables: [jobs, job_lines] }
security: { require_auth: true, encryption: { at_rest: true, in_transit: true } }

build: { output: [cppux_plugin, binary_stream], target: linux, compiler: gcc }
stream: { enabled: true, port: 9102, title: "Workspace", width: 480, height: 340 }
```

### 9c. Phone UI — trimmed  `examples/09c_phone.yaml`

```yaml
apiVersion: genapp/v1
kind: application
metadata: { name: workspace_phone, version: 1.0.0, category: productivity,
            description: Trimmed phone UI over the same shared store. }
window: { title: "Workspace", width: 390, height: 844, theme: minimal, accent_color: "#1565C0" }

layout:
  toolbar:
    style: minimal
    groups:
      - name: main
        items:
          - { id: add,  icon: add,          action: "plugin:jobs_entry.validate" }
          - { id: save, icon: check_circle, action: "plugin:jobs_entry.submit" }
          - { id: find, icon: search,       action: "component:search_panel.open" }
      - name: sync
        items:
          - { id: sync, icon: sync,         action: "plugin:jobs_sync.pull" }
  statusbar:
    items:
      - { type: label, binds_to: jobs.open_count }
      - { type: label, binds_to: sync.state }

components:
  - ref: list_view
    slot: main
    config:
      mode: card
      touch_targets: large
      primary_field: title
      secondary_field: due_at
      badge_field: status
      swipe_actions: [done, defer]
  - { ref: form_editor, slot: dialog, config: { one_field_per_row: true, touch_targets: large } }
  - { ref: search_panel, slot: dialog }

# IDENTICAL to core and desktop.
data:
  backend: sqlite
  path: /var/lib/lowl/workspace/shared.db
  schema:
    tables:
      jobs:
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: customer_id, type: uuid }
          - { name: title, type: text }
          - { name: status, type: text }
          - { name: priority, type: integer }
          - { name: assigned_to, type: text }
          - { name: due_at, type: datetime }
      job_lines:
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: job_id, type: uuid }
          - { name: sku, type: text }
          - { name: quantity, type: integer }
          - { name: unit_rate, type: decimal }
          - { name: line_total, type: decimal }
      customers:
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: name, type: text }
          - { name: phone, type: text }
      rate_card:
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: sku, type: text }
          - { name: base_rate, type: decimal }
  memory: { budget_bytes: 48MiB, cache_rows: 8000, on_overflow: spill }

plugins: []

formulas:
  engine: calc
  backend: data
  recalc: auto
  functions: [SUM, ROUND, IF, VLOOKUP, COUNTIF]
  named_ranges:
    - { name: unit_rate,  expr: "VLOOKUP(sku, rate_card, base_rate)" }
    - { name: line_total, expr: "ROUND(quantity * unit_rate, 2)" }
    - { name: job_total,  expr: "SUM(job_lines.line_total)" }
    - { name: is_overdue, expr: "IF(due_at < NOW(), 'OVERDUE', 'OK')" }

search: { enabled: true, fuzzy: true, fields: [title, name] }
sync: { enabled: true, provider: s3, mode: bidirectional, conflict_resolution: keep_newest,
        schedule: "*/15 * * * *", tables: [jobs] }
security:
  require_auth: true
  session_timeout: 300
  allow_export: false
  allow_print: false
  encryption: { at_rest: true, in_transit: true }
  document: { copy: allow, paste: allow, print: deny }

build: { output: [cppux_plugin], target: linux, compiler: gcc, configuration: MinSizeRel }
```

**Build order matters:**
```bash
gen_application.py build examples/09a_core.yaml    -o gen/ --compile   # owns data + plugins
gen_application.py build examples/09b_desktop.yaml -o gen/             # shell only
gen_application.py build examples/09c_phone.yaml   -o gen/             # shell only
```

| Aspect | Desktop | Phone | Why |
|--------|---------|-------|-----|
| Toolbar | ribbon, 6 groups | minimal, 2 groups | thumb reach |
| Sidebar | 280px, 3 sections | none | no width |
| Main | split + table + form | card list | one column |
| Dialogs | 6 | 2 | modal depth is hostile on mobile |
| Memory | 128MiB | 48MiB | device limit |
| Sync | 5 min | 15 min | battery/data |
| Build | Release | MinSizeRel | binary size |

> Keep the `data` and `formulas` blocks **byte-identical** across the three files (generate them from one source in your own build step). A phone showing a different `job_total` than the desktop is a bug you prevent by construction.

---

## 10. Enterprise Workspace  `examples/10_enterprise.yaml`

**Use case.** The ceiling: documents, mail, POS, jobs, contacts, and analytics on one **PostgreSQL** store with a MapDB working cache, desktop + web surfaces, live dashboards, publishing, AI, and a strict security posture.

**Demonstrates:** `tab_bar` across domains, ten plugins, PostgreSQL primary + MapDB cache (`secondary`), live interfaces, four publish formats, role-gated actions, sealed storage, and a `.ps` VM `web_component`.

```yaml
apiVersion: genapp/v1
kind: application

metadata:
  name: enterprise_workspace
  version: 1.0.0
  category: productivity
  description: Unified enterprise surface on PostgreSQL with a MapDB cache.

window: { title: "Workspace", width: 1920, height: 1080, theme: modern, accent_color: "#0D47A1" }

layout:
  toolbar:
    style: ribbon
    groups:
      - name: create
        items:
          - { id: doc,     icon: note_add,      action: new_document }
          - { id: sheet,   icon: table,         action: new_spreadsheet }
          - { id: message, icon: email,         action: "plugin:mail_entry.validate" }
          - { id: job,     icon: task_alt,      action: "plugin:jobs_entry.validate" }
          - { id: sale,    icon: point_of_sale, action: "plugin:sales.open_sale" }
      - name: edit
        items:
          - { id: save,  icon: save,  action: "script:autosave" }
          - { id: copy,  icon: copy,  action: copy }
          - { id: paste, icon: paste, action: paste }
      - name: compute
        items:
          - { id: recalc, icon: calculate, action: "plugin:core_calc.evaluate" }
          - { id: sets,   icon: functions, action: "plugin:core_calc.evaluate_set" }
          - { id: load,   icon: database,  action: "plugin:core_dataset.load" }
      - name: analyse
        items:
          - { id: chart,   icon: show_chart,  action: "plugin:core_graph.render" }
          - { id: kanban,  icon: view_module, action: "component:kanban_view.open" }
          - { id: map,     icon: map,         action: "component:map_view.open" }
      - name: publish
        items:
          - { id: report, icon: description, action: "plugin:core_report.run_report" }
          - { id: export, icon: download,    action: "plugin:core_report.export" }
      - name: assist
        items:
          - { id: ai,     icon: smart_toy,   action: "plugin:core_ai.run" }
          - { id: find,   icon: search,      action: "component:search_panel.open" }
      - name: sync
        items:
          - { id: push,    icon: cloud_upload, action: "plugin:core_sync.push" }
          - { id: pull,    icon: cloud_download, action: "plugin:core_sync.pull" }
          - { id: resolve, icon: sync_problem, action: "plugin:core_sync.resolve_conflict" }
      - name: admin
        items:
          - { id: history,  icon: history,  action: "component:version_history.open" }
          - { id: settings, icon: settings, action: settings }
  sidebar:
    position: left
    width: 300
    sections:
      - { name: workspaces, widget: tree_view,     binds_to: org.workspaces }
      - { name: library,    widget: file_explorer, binds_to: library.documents }
      - { name: mail,       widget: tree_view,     binds_to: mail.folders }
      - { name: queues,     widget: list_view,     binds_to: jobs.sets }
      - { name: calendar,   widget: calendar_view, binds_to: org.calendar }
  statusbar:
    items:
      - { type: label, binds_to: user.role }
      - { type: label, binds_to: jobs.open_count }
      - { type: label, binds_to: mail.unread_count }
      - { type: label, binds_to: sync.state }

components:
  - { ref: tab_bar,           slot: main }
  - { ref: text_editor,       slot: main, config: { mode: rich_text, auto_save: true } }
  - { ref: spreadsheet_editor,slot: main, config: { recalc: auto } }
  - { ref: presentation_view, slot: main }
  - { ref: list_view,         slot: main, config: { mode: threaded } }
  - { ref: table_view,        slot: main, config: { sortable: true } }
  - { ref: product_grid,      slot: main, config: { columns: 4 } }
  - { ref: kanban_view,       slot: dialog }
  - { ref: chart_view,        slot: panel }
  - { ref: map_view,          slot: dialog }
  - { ref: cart_view,         slot: sidebar }
  - { ref: payment_panel,     slot: panel }
  - { ref: receipt_view,      slot: dialog }
  - { ref: inventory_view,    slot: dialog }
  - { ref: ai_assistant,      slot: panel, config: { capabilities: [summarize, draft, prioritise, whatif, triage] } }
  - { ref: ai_review_panel,   slot: panel }
  - { ref: version_history,   slot: dialog }
  - { ref: search_panel,      slot: dialog }
  - { ref: file_explorer,     slot: sidebar }

data:
  backend: postgresql
  path: "host=workspace.internal;db=workspace;sslmode=require"
  schema:
    tables:
      documents:
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: kind, type: text }
          - { name: title, type: text }
          - { name: content, type: blob }
          - { name: modified_at, type: datetime }
      messages:
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: thread_id, type: uuid }
          - { name: from_addr, type: text }
          - { name: subject, type: text }
          - { name: body, type: blob }
          - { name: received_at, type: datetime }
      jobs:
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: title, type: text }
          - { name: status, type: text }
          - { name: priority, type: integer }
          - { name: due_at, type: datetime }
      job_lines:
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: job_id, type: uuid }
          - { name: sku, type: text }
          - { name: quantity, type: integer }
          - { name: unit_rate, type: decimal }
          - { name: line_total, type: decimal }
      products:
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: sku, type: text }
          - { name: price, type: decimal }
          - { name: stock, type: integer }
      sales:
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: total, type: decimal }
          - { name: payment_method, type: text }
          - { name: closed_at, type: datetime }
      rate_card:
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: sku, type: text }
          - { name: base_rate, type: decimal }
      audit:
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: actor, type: text }
          - { name: action, type: text }
          - { name: target, type: text }
          - { name: created_at, type: datetime }
  memory: { budget_bytes: 1GiB, cache_rows: 500000, on_overflow: spill }
  secondary: { enabled: true, driver: mapdb, uri: /var/lib/lowl/enterprise_workspace/cache/ }

plugins:
  - { name: core_calc,    kind: calculation }
  - { name: core_dataset, kind: data_set }
  - { name: core_graph,   kind: graph }
  - { name: core_report,  kind: reporting }
  - { name: core_sync,    kind: sync }
  - { name: core_ai,      kind: generic }
  - { name: doc_entry,    kind: data_entry }
  - { name: mail_entry,   kind: data_entry }
  - { name: jobs_entry,   kind: data_entry }
  - { name: sales,        kind: pos }

formulas:
  engine: calc
  backend: data
  recalc: auto
  functions: [SUM, AVG, COUNT, COUNTIF, SUMIF, ROUND, IF, VLOOKUP]
  named_ranges:
    - { name: unit_rate,    expr: "VLOOKUP(sku, rate_card, base_rate)" }
    - { name: line_total,   expr: "ROUND(quantity * unit_rate, 2)" }
    - { name: job_total,    expr: "SUM(job_lines.line_total)" }
    - { name: stock_low,    expr: "IF(stock < 10, 'REORDER', 'OK')" }
  sets:
    - { name: revenue_by_day, source: sales, group_by: [closed_at],
        aggregates: [{ field: total, fn: SUM }] }
    - { name: overdue_queue, source: jobs, filter: "due_at < NOW()", order_by: [priority] }
    - { name: reorder_list, source: products, filter: "stock < 10", order_by: [stock] }
  dependencies:
    - "unit_rate -> line_total"
    - "line_total -> job_total"

scripts:
  - { name: autosave, ext: .ps, mode: vm, inline: "# autosave (your .ps dialect)" }
  - { name: web_portal, ext: .ps, mode: vm, inline: "# web portal served by gen_webserver" }

publish:
  views:
    - { name: work_order,   format: xhtml, source: jobs,     title: "Work Order",   columns: [title, status, due_at] }
    - { name: exec_pack,    format: xslt,  source: sales,    title: "Executive Pack", columns: [closed_at, total] }
    - { name: reorder,      format: xhtml, source: products, title: "Reorder List", columns: [sku, stock] }
    - { name: audit_export, format: csv,   source: audit,    columns: [actor, action, target, created_at] }

live:
  enabled: true
  transport: cppux_binary
  port: 9110
  rate_hz: 20
  inputs: [imap_idle_notice, pos_terminal_event, gps_fix]
  outputs: [unread_count, sale_total, job_alert, revenue_tick]
  backpressure: block

search: { enabled: true, fuzzy: true, fields: [title, subject, name, sku, from_addr] }
ai: { enabled: true, scope: current_dataset, capabilities: [summarize, draft, prioritise, whatif, triage] }

security:
  require_auth: true
  session_timeout: 900
  allow_clipboard_write: false
  document: { copy: allow, cut: allow, paste: allow, print: allow, watermark: true }
  encryption: { at_rest: true, in_transit: true, cipher_component: ciphers/enterprise_seal.yaml }
  roles:
    - { name: viewer,  allow: [find, chart, report] }
    - { name: editor,  allow: [doc, sheet, save, message, job, recalc] }
    - { name: cashier, allow: [sale, receipt] }
    - { name: manager, allow: [export, print, resolve, settings] }

sync:
  enabled: true
  provider: s3
  mode: bidirectional
  conflict_resolution: ask_user
  schedule: "*/5 * * * *"
  tables: [documents, messages, jobs, job_lines, sales]

build:
  output: [glob_component, cppux_plugin, binary_stream, web_component]
  target: linux
  compiler: gcc
  configuration: Release

stream:
  enabled: true
  port: 9111
  protocol: cppux/v2
  compression: zstd
  title: "Workspace Dashboard"
  width: 640
  height: 480
  web_script: scripts/web_portal.ps
  web_mount: /workspace
```

**Notes:** `data.secondary` is inverted here — PostgreSQL is primary, MapDB is the working cache (correct for a shared enterprise store). `web_component` + `stream.web_script` produces the `.ps` VM descriptor that `gen_webserver` serves at `/workspace`, so the same data reaches a browser with no second backend.

---

## Build all ten

```bash
#!/usr/bin/env bash
set -euo pipefail
GDC=../gen_data_component/gen_data_component.py

for f in 01_notes 02_contacts 03_reader 04_inspections 05_pos 06_margin 07_office 08_mail; do
  gen_application.py lint  "examples/$f.yaml" --strict
  gen_application.py build "examples/$f.yaml" -o gen/ --compile --gdc "$GDC"
done

# Shared-store trio: core compiles, UIs emit only.
gen_application.py build examples/09a_core.yaml    -o gen/ --compile --gdc "$GDC"
gen_application.py build examples/09b_desktop.yaml -o gen/
gen_application.py build examples/09c_phone.yaml   -o gen/

gen_application.py build examples/10_enterprise.yaml -o gen/ --compile --gdc "$GDC"
```

## The two ideas worth remembering

1. **Storage is ubiquitous.** One `data` block generates one gen_container component (`query`, `execute`, per-table `read_*`/`write_*`). Editors, forms, POS, mail, charts, reports, search, and AI all use it. Change `mapdb` → `postgresql` and the whole app moves to enterprise storage with no hand-written data access.

2. **Formulas are the program.** In §6 the customer wrote eleven named ranges and three sets — that *is* the pricing engine. The spreadsheet engine isn't a feature of the app; it's where the app's logic lives. That's why a working, complex business application costs a YAML file instead of a quarter.

Want me to save these as actual `examples/*.yaml` files in the repo layout and add an `examples/README.md` index that mirrors the table at the top?
