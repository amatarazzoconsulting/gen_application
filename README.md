# gen_application

**One YAML definition → a complete, connected application.**

![version](https://img.shields.io/badge/gen__application-2.0.0-blue)
![schema](https://img.shields.io/badge/schema-genapp%2Fv2-informational)
![packs](https://img.shields.io/badge/packs-genpack%2Fv1-informational)
![python](https://img.shields.io/badge/python-3.9%2B-3776ab)
![cxx](https://img.shields.io/badge/cxx-CXScript%20ABI%202-orange)
![cpp](https://img.shields.io/badge/C%2B%2B-20-00599c)
![platforms](https://img.shields.io/badge/platforms-linux%20%7C%20windows%20%7C%20macos-lightgrey)
![artifacts](https://img.shields.io/badge/artifacts-image%20%7C%20backend%20%7C%20plugin-success)
![vault](https://img.shields.io/badge/vault-genetic__cipher%20CNSA%202.0-8e44ad)
![license](https://img.shields.io/badge/license-MIT-green)

---

## What it does

`gen_application.py` reads a single YAML definition and manufactures a complete application: data layer, plugin components, a UXDOM interface with stylesheets, cxx scripts, forms and wizard flows, device input, verification channels, multi-display projection, a spreadsheet that directs the database engine, publishing, search + AI, sync, and streaming. It emits definitions and source; with `--compile` it builds either a **native application image linked against cppux for the selected OS** or a **cppux backend service** that projects the same app to any frontend.

Every feature reads and writes through the **same gen_container component** — MapDB locally, SQLite for a single file, PostgreSQL for enterprise, an encrypted **vault** for sensitive data — all from one definition.

## Why use it

- **Compose, don't code.** Applications are assembled from pack components authored in cxx.
- **The schema is the wiring diagram.** Controls are named where their data lives; lint checks every wire; the generator compiles them into correct ABI calls.
- **The spreadsheet instructs the data engine.** Dynamic ranges declare the workload; the advisor derives indexes and incremental aggregates locally, stored procedures and views on the server.
- **One definition, two artifacts.** Native image or headless backend — semantics never change, only the lowering profile.
- **Security is a layer, not a rewrite.** Add a vault and seal columns without touching the UI.

## The two artifacts

| | `application_image` | `cppux_backend` |
|---|---|---|
| What | Self-contained native app, cppux linked for the selected OS | Headless core; cppux is the presentation tier |
| Presentation | In-process render | `cppux/v2` binary stream + gen_webserver mount |
| Data posture | Local-first + optional sync | Central store; thin frontends |
| Sheet lowers to | MapDB index keys · SQLite indexes · incremental aggregates | SQL views · stored procedures · handler tables |

---

## Quick start

```bash
git clone https://github.com/amatarazzoconsulting/gen_application.git
cd gen_application && pip install pyyaml

python gen_application.py template --kind notes -o notes.yaml
python gen_application.py lint notes.yaml
python gen_application.py wires notes.yaml
python gen_application.py build notes.yaml -o gen/ --compile --artifact application_image
```

---

## How binding works

> **The rule: sources name their consumers.** Container wiring lives in the data section (`control`/`controls`, `current`/`set_by`). Sheet cells/ranges, devices, and verify rules declare consumers at their own site. Components declare behavior only; packs declare typed slots once.

A column says which controls read/write it; a table says which controls consume its rowset and what sets the current row. The generator compiles that single declaration site into per-table ABI calls, UXDOM subscriptions, the currency handler, and a transactional commit pipeline:

```
validate → write → sheet recalc (same txn) → verify → publish → sync outbox → events
```

---

## Notes, four ways

The same notes app, grown one capability at a time. Each variant is complete and lint-clean; they compose — you can run the database + vault + calculation together.

### 1. `notes` — minimal, MapDB

The smallest useful app: a list, an editor, a finder. MapDB gives O(1) hash lookups with zero setup.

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
    items:
      - { type: label, bind: { text: "component://editor/word_count" } }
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
        controls: [docs, { id: finder, filter: "title LIKE ${query} OR content LIKE ${query}" }]
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: title, type: text, controls: [editor.title, docs.label] }
          - { name: content, type: blob, control: editor }
          - { name: updated_at, type: datetime, default: "now()" }
search: { enabled: true, sources: [documents] }
build:
  artifacts:
    - { kind: application_image, target: linux, compiler: gcc }
```

### 2. `notes_db` — relational database

Swap the backend to SQLite, add a tag relation and explicit indexes, and let the advisor tune physical design. Nothing in the UI changes — only `data:`.

```yaml
apiVersion: genapp/v2
kind: application
metadata: { name: notes_db, category: office }
window: { title: "Notes", theme: modern }
layout:
  toolbar:
    style: minimal
    groups:
      - name: file
        items:
          - { id: new,  icon: note_add, action: "component:editor.new" }
          - { id: save, icon: save,     action: "component:editor.save" }
          - { id: find, icon: search,   action: "component:finder.open" }
components:
  - { id: docs,   ref: list_view,    slot: sidebar }
  - { id: editor, ref: text_editor,  slot: main, config: { spell_check: true } }
  - { id: finder, ref: search_panel, slot: dialog }
data:
  backend: sqlite
  path: /var/lib/lowl/notes_db/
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
        indexes:
          - { name: ix_documents_updated, columns: [updated_at] }
      tags:
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: name, type: text, unique: true }
      document_tags:
        columns:
          - { name: document_id, type: ref, references: documents.id }
          - { name: tag_id, type: ref, references: tags.id }
        indexes:
          - { name: ix_doctag_doc, columns: [document_id] }
          - { name: ix_doctag_tag, columns: [tag_id] }
  advisor: { enabled: true, mode: auto }
  secondary: { enabled: false, driver: postgresql, uri: "postgres://localhost/notes", role: central }
search: { enabled: true, index_backend: server, sources: [documents] }
build:
  artifacts:
    - { kind: application_image, target: linux, compiler: gcc }
```

**What changed:** `backend: sqlite`, a normalized tag schema, covering indexes, and `advisor: auto`. Flip `secondary.enabled` to replicate to a central PostgreSQL server; the app code is identical.

### 3. `notes_vault` — encrypted vault

Add a **vault**: an encrypted envelope around the data layer, keyed by genetic_cipher and sealed with gcgen. Columns marked `sealed: true` are ciphertext at rest and plaintext only inside an authenticated, unlocked session. The UI and bindings are untouched.

```yaml
apiVersion: genapp/v2
kind: application
metadata: { name: notes_vault, category: office }
window: { title: "Notes Vault", theme: dark }
layout:
  toolbar:
    style: minimal
    groups:
      - name: file
        items:
          - { id: new,    icon: note_add,  action: "component:editor.new" }
          - { id: save,   icon: save,      action: "component:editor.save" }
          - { id: lock,   icon: lock,      action: "script:vault_lock" }
          - { id: unlock, icon: lock_open, action: "script:vault_unlock" }
components:
  - { id: docs,   ref: list_view,    slot: sidebar }
  - { id: editor, ref: text_editor,  slot: main, config: { spell_check: true } }
vault:
  enabled: true
  cipher_component: genetic_cipher
  algorithm: AES-256-GCM            # CNSA 2.0 suite
  hash: SHA-384
  key_wrap: ML-KEM-1024             # post-quantum key encapsulation
  key:
    provider: gcgen
    seal: vault/notes_vault.key     # sealed key blob produced by gcgen
    unlock: passphrase              # passphrase | keyfile | oidc
    rotation: "P90D"
  scope:
    tables: [documents]
    columns: [title, content]
  at_rest: true
  in_transit: true
  zeroize_on_lock: true
data:
  backend: sqlite
  path: /var/lib/lowl/notes_vault/
  schema:
    tables:
      documents:
        current: { key: "session://current/document_id", set_by: docs.select }
        controls: [docs]
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: title, type: text, sealed: true, controls: [editor.title, docs.label] }
          - { name: content, type: blob, sealed: true, control: editor }
          - { name: updated_at, type: datetime, default: "now()" }
scripts:
  - name: vault_unlock
    ext: .cx
    mode: aot
    inline: |
      from "lib:gen-sec" import vault
      def run():
          vault.unlock(passphrase=prompt("Vault passphrase"))
  - name: vault_lock
    ext: .cx
    mode: aot
    inline: |
      from "lib:gen-sec" import vault
      def run():
          vault.lock()
security:
  require_auth: true
  auth: { provider: local, roles: [owner] }
  encryption: { at_rest: true, in_transit: true, cipher_component: genetic_cipher }
  audit: { enabled: true, append_only: true, sink: audit_log }
  document: { copy: audit, paste: allow, print: deny, watermark: true }
build:
  artifacts:
    - { kind: application_image, target: linux, compiler: gcc, link: static }
    - { kind: glob_component }       # sealed, redistributable component via gcgen
```

**What changed:** a `vault:` envelope (AES-256-GCM + SHA-384 + ML-KEM-1024 key wrap, gcgen-sealed key, passphrase unlock, 90-day rotation, zeroize-on-lock), `sealed: true` on the sensitive columns, auth + audit, and lock/unlock scripts. The editor still binds `container://documents/content` — the vault decrypts transparently in-session and re-encrypts on write. `glob_component` emits a sealed artifact.

### 4. `notes_calc` — adding a calculation feature

Add the spreadsheet engine: computed columns (word count, reading time), aggregate cells, a chart bound at a dynamic range, and a `calc` plugin. The advisor turns the formula lineage into indexes and incremental aggregates.

```yaml
apiVersion: genapp/v2
kind: application
metadata: { name: notes_calc, category: office }
window: { title: "Notes + Stats", theme: modern }
layout:
  toolbar:
    style: classic
    groups:
      - name: file
        items:
          - { id: new,   icon: note_add,  action: "component:editor.new" }
          - { id: save,  icon: save,      action: "component:editor.save" }
          - { id: stats, icon: functions, action: "sheet:Stats.recalc" }
  statusbar:
    items:
      - { type: label, bind: { text: "sheet://Stats!B2" } }   # total words
      - { type: label, bind: { text: "sheet://Stats!B3" } }   # avg reading time
components:
  - { id: docs,   ref: list_view,   slot: sidebar }
  - { id: editor, ref: text_editor, slot: main, config: { spell_check: true } }
  - { id: chart,  ref: chart_view,  slot: panel }
data:
  backend: sqlite
  path: /var/lib/lowl/notes_calc/
  schema:
    tables:
      documents:
        current: { key: "session://current/document_id", set_by: docs.select }
        controls: [docs]
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: title, type: text, controls: [editor.title, docs.label] }
          - { name: content, type: blob, control: editor }
          - { name: words, type: int }
          - { name: reading_min, type: real }
          - { name: updated_at, type: datetime, default: "now()" }
  advisor: { enabled: true, mode: auto }
sheet:
  name: Stats
  ranges:
    Documents: container.table("documents")
    Long:      Documents.where("words >= 500")
    ByLength:  container.query("SELECT CASE WHEN words<500 THEN 'short' ELSE 'long' END AS bucket, COUNT(*) AS n FROM documents GROUP BY bucket")
  cells:
    B2: { formula: "=SUM(Documents[words])",            controls: [] }
    B3: { formula: "=AVG(Documents[reading_min])",      controls: [] }
    B4: { formula: "=COUNT(Long[id])",                  controls: [] }
  computed_columns:
    documents.words: "=LEN(content) - LEN(REPLACE(content,' ','')) + 1"
    documents.reading_min: "=words / 200.0"
  functions: [SUM, AVG, COUNT, LEN, REPLACE, IF]
  recalc: on_commit
plugins:
  - { name: calc, kind: calculation }
publish:
  views:
    - { name: stats_report, format: xslt, source: ByLength }
search: { enabled: true, sources: [documents] }
build:
  artifacts:
    - { kind: application_image, target: linux, compiler: gcc }
```

**What changed:** a `sheet:` model with dynamic ranges and aggregate cells, `computed_columns` that maintain `words`/`reading_min` on every commit, a `calc` plugin, and a chart. The advisor sees `Long` filtering on `words` and the `SUM/AVG` aggregates → generates `documents(words)` and incremental maintenance, all inside the write transaction. Bind the chart by adding `controls: [chart.series]` to the `ByLength` range.

> **These compose.** `notes_db` + `vault` + `notes_calc` gives an encrypted, relational, self-calculating notes app — the vault seals `content`, the sheet computes over plaintext in-session, and the advisor indexes the derived columns. No layer knows about the others.

---

## More samples

### `tip_calc` — sheet-only, no database

```yaml
apiVersion: genapp/v2
kind: application
metadata: { name: tip_calc, category: utility }
window: { title: "Tip", width: 420, height: 360, resizable: false, theme: minimal }
components:
  - { id: tip_form, ref: form_view, slot: main, config: { form: tip } }
forms:
  - name: tip
    table: scratch
    mode: insert
    fields:
      bill:   { type: money, required: true, default: 0 }
      pct:    { type: slider, min: 0, max: 30, step: 1, default: 18 }
      people: { type: int, min: 1, default: 1 }
      each:   { type: computed, expr: "sheet://Tip!B2" }
sheet:
  name: Tip
  inputs: { bill: "form://tip/bill", pct: "form://tip/pct", people: "form://tip/people" }
  cells:
    B1: "=bill * (1 + pct/100)"
    B2: "=B1 / people"
  recalc: auto
data:
  backend: memory
  schema:
    tables:
      scratch:
        columns: [ { name: bill, type: money }, { name: pct, type: int }, { name: people, type: int } ]
build:
  artifacts:
    - { kind: application_image, target: linux, compiler: gcc, package: portable }
```

### `expense_tracker` — forms, cascading combos, sheet indexes, reporting, sync

```yaml
apiVersion: genapp/v2
kind: application
metadata: { name: expense_tracker, category: finance }
window: { title: "Expenses", theme: modern }
layout:
  toolbar:
    style: classic
    groups:
      - name: entry
        items:
          - { id: add,    icon: add,       action: "form:expense.open" }
          - { id: save,   icon: save,      action: "form:expense.submit" }
          - { id: report, icon: summarize, action: "plugin:report.run_report" }
  statusbar:
    items:
      - { type: label, bind: { text: "sheet://Spend!B2" } }
components:
  - { id: rows,  ref: table_view, slot: main }
  - { id: chart, ref: chart_view, slot: panel }
  - { id: entry, ref: form_view,  slot: dialog, config: { form: expense } }
forms:
  - name: expense
    table: expenses
    mode: insert
    fields:
      date:     { type: date, required: true, default: "today()" }
      vendor:   { type: text, required: true }
      dept:     { type: combo, store: false, options: [ops, eng, sales] }
      category: { type: combo, required: true,
                  source: { query: "SELECT id,name FROM categories WHERE active=1" } }
      project:  { type: combo,
                  source: { query: "SELECT id,name FROM projects WHERE dept=${form://expense/dept}",
                            params: { dept: "form://expense/dept" }, refresh_on: [dept] } }
      amount:   { type: money, required: true, min: 0 }
      receipt:  { type: photo, purpose: receipt }
    validate:
      - { expr: "=amount > 0", message: "Amount must be positive" }
data:
  backend: sqlite
  path: /var/lib/lowl/expenses/
  schema:
    tables:
      expenses:
        current: { key: "session://current/expense_id", set_by: rows.select }
        controls: [rows]
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: date, type: date, required: true }
          - { name: vendor, type: text }
          - { name: category_id, type: ref, references: categories.id }
          - { name: amount, type: money, required: true }
          - { name: receipt, type: blob }
      categories:
        columns: [ { name: id, type: uuid, primary_key: true }, { name: name, type: text },
                   { name: active, type: bool, default: true } ]
      projects:
        columns: [ { name: id, type: uuid, primary_key: true }, { name: name, type: text },
                   { name: dept, type: text } ]
  memory: { budget_bytes: 64MiB, cache_rows: 20000, eviction: lru }
sheet:
  name: Spend
  ranges:
    Expenses:   container.table("expenses")
    ThisMonth:  Expenses.where("date >= DATE('now','start of month')")
    ByCategory:
      query: container.query("SELECT category_id, SUM(amount) AS total FROM expenses GROUP BY category_id")
      controls: [chart.series]
  cells:
    B2: "=SUM(ThisMonth[amount])"
  recalc: on_commit
plugins: [ { name: report, kind: reporting } ]
publish:
  views:
    - { name: monthly, format: xslt, source: ByCategory }
    - { name: export,  format: csv,  source: expenses, kind: export }
sync: { enabled: true, provider: webdav, mode: bidirectional, schedule: "*/10 * * * *" }
search: { enabled: true, sources: [expenses] }
build:
  artifacts:
    - { kind: application_image, target: linux, compiler: gcc }
```

---

## Complex applications

### `guardline_auto` — car insurance

FNOL wizard, sheet quoting, OCR VIN verification, customer desk projection, claims backend.

```yaml
apiVersion: genapp/v2
kind: application
metadata: { name: guardline_auto, category: insurance, version: 2.1.0 }
window: { title: "Guardline Agent", theme: modern, accent_color: "#0B5FA5" }
layout:
  toolbar:
    style: ribbon
    groups:
      - name: claim
        items:
          - { id: fnol,  icon: note_add,  action: "flow:fnol.open" }
          - { id: quote, icon: calculate, action: "plugin:quote.evaluate" }
          - { id: desk,  icon: tv,        action: "display:desk.toggle" }
components:
  - { id: claims_grid,   ref: table_view,     slot: main }
  - { id: docs,          ref: list_view,      slot: sidebar }
  - { id: quote,         ref: quote_panel,    slot: panel }
  - { id: checks,        ref: verify_panel,   slot: panel }
  - { id: photos,        ref: camera_capture, slot: dialog, config: { device: damage_cam, min: 4 } }
  - { id: policy_form,   ref: form_view,      slot: dialog, config: { form: policy_lookup } }
  - { id: incident_form, ref: form_view,      slot: dialog, config: { form: incident_detail } }
  - { id: quote_form,    ref: form_view,      slot: dialog, config: { form: quote_inputs } }
  - { id: review_form,   ref: form_view,      slot: dialog, config: { form: review_submit } }
requires:
  device.camera: {}
  ai.ocr: { optional: true, fallback: manual_entry }
  display.multi: { optional: true, fallback: single_surface }
flows:
  - name: fnol
    kind: wizard
    state_table: flow_state
    steps:
      - { id: policy,   form: policy_lookup }
      - { id: incident, form: incident_detail }
      - { id: photos,   component: photos }
      - { id: review,   form: review_submit, review: true }
    on_complete: "plugin:claims.file"
forms:
  - name: policy_lookup
    table: policies
    mode: update
    key: "session://current/policy_id"
    fields:
      policy_no: { type: text, required: true, mask: "AA-#######" }
      vin:       { type: text, required: true, pattern: "^[A-HJ-NPR-Z0-9]{17}$" }
  - name: quote_inputs
    table: policies
    mode: update
    key: "session://current/policy_id"
    on_commit: "script:quote_commit"
    fields:
      base_rate:        { type: money, required: true, min: 0 }
      territory_factor: { type: real, default: 1.0 }
      driver_factor:    { type: real, default: 1.0 }
      claims_3y:        { type: int, default: 0 }
  - name: incident_detail
    table: claims
    mode: insert
    fields:
      occurred_at: { type: datetime, required: true, max: "now()" }
      location:    { type: text, required: true }
      injury:      { type: bool, default: false }
      description: { type: memo, required: true }
      estimate:    { type: money, min: 0 }
  - name: review_submit
    table: claims
    mode: update
    key: "session://current/claim_id"
    review: true
    fields:
      consent: { type: bool, required: true, label: "Customer confirms accuracy" }
devices:
  - { class: camera, id: damage_cam, transport: usb, purpose: damage }
  - { class: camera, id: doc_cam,    transport: usb, purpose: documents }
  - { class: mic,    id: customer_mic, transport: system, channel: customer }
verify:
  - { name: vin_ocr, channel: "ai://ocr(doc_cam)", field: "form://policy_lookup/vin",
      comparator: exact, policy: confirm, audit: true, controls: [checks] }
  - { name: spoken_location, channel: "ai://stt(customer_mic)", field: "form://incident_detail/location",
      comparator: fuzzy, tolerance: 0.85, policy: flag, auto_write: false, controls: [checks] }
data:
  backend: sqlite
  path: /var/lib/lowl/guardline/
  secondary: { enabled: true, driver: postgresql, uri: "postgres://claims.central/guardline", role: central }
  schema:
    tables:
      policies:
        current: { key: "session://current/policy_id", set_by: policy_form.commit }
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: policy_no, type: text, unique: true, required: true }
          - { name: vin, type: text, required: true }
          - { name: base_rate, type: money }
          - { name: territory_factor, type: real, default: 1.0 }
          - { name: driver_factor, type: real, default: 1.0 }
          - { name: claims_3y, type: int, default: 0 }
          - { name: premium, type: money, controls: [quote.premium] }
          - { name: risk_score, type: real, controls: [quote.risk] }
      claims:
        current: { key: "session://current/claim_id", set_by: claims_grid.select }
        controls: [claims_grid]
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: policy_id, type: ref, references: policies.id }
          - { name: status, type: enum, values: [draft, filed, assigned, closed], default: draft }
          - { name: occurred_at, type: datetime }
          - { name: location, type: text }
          - { name: injury, type: bool }
          - { name: description, type: memo }
          - { name: estimate, type: money }
          - { name: reserve, type: money }
          - { name: consent, type: bool }
      claim_docs:
        controls: [ { id: docs, filter: "claim_id = ${session://current/claim_id}" } ]
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: claim_id, type: ref, references: claims.id }
          - { name: kind, type: enum, values: [photo, police_report, medical, other], controls: [docs.label] }
          - { name: blob, type: blob, sealed: true }
      customers:
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: full_name, type: text }
          - { name: ssn, type: text, sealed: true }
      flow_state:
        columns: [ { name: id, type: uuid, primary_key: true }, { name: flow, type: text },
                   { name: step, type: text }, { name: answers, type: json } ]
  memory: { budget_bytes: 256MiB, cache_rows: 100000, eviction: lru }
sheet:
  name: Quote
  inputs:
    base_rate: "form://quote_inputs/base_rate"
    territory_factor: "form://quote_inputs/territory_factor"
    driver_factor: "form://quote_inputs/driver_factor"
    claims_3y: "form://quote_inputs/claims_3y"
  ranges:
    OpenClaims: container.query("SELECT * FROM claims WHERE status <> 'closed'")
  cells:
    B2: "=base_rate * territory_factor * driver_factor"
    B3: "=IF(claims_3y >= 2, B2 * 1.25, B2)"
    C2: "=AVG(OpenClaims[reserve])"
  computed_columns:
    policies.risk_score: "=IF(claims_3y >= 2, 1.5, 1.0) * territory_factor"
  recalc: on_commit
  server: { lower: auto, refresh: "*/15 * * * *" }
scripts:
  - name: quote_commit
    ext: .cx
    mode: aot
    inline: |
      from "lib:gen-container" import container
      from "lib:gen-sheet" import sheet
      def run(rec):
          container.write_policies(rec.id, { "premium": sheet.cell("Quote", "B3") })
plugins:
  - { name: quote,  kind: calculation }
  - { name: claims, kind: generic, methods: [file, assign] }
  - { name: report, kind: reporting }
displays:
  profiles:
    desk: { output: hdmi-1, role: audience, distance_m: 1.2, size_in: 24 }
  projections:
    - { profile: desk, view: fnol/review, style: desk_review, filter: current_record_only, interactive: false }
publish:
  views:
    - { name: claim_receipt, format: xhtml, kind: receipt, source: claims, trigger: on_commit }
    - { name: declarations,  format: xhtml, kind: form_print, source: policies }
    - { name: adjuster_report, format: xslt, source: OpenClaims }
sync:
  enabled: true
  provider: gen_sync
  endpoint: "https://claims.central/gen"
  mode: bidirectional
  conflict_resolution: policy
  policy: { claims: append_only, policies: server_wins }
  outbox: true
security:
  require_auth: true
  auth: { provider: oidc, roles: [agent, adjuster, admin] }
  encryption: { at_rest: true, in_transit: true, cipher_component: genetic_cipher }
  audit: { enabled: true, append_only: true, sink: audit_log }
  privacy: { consent_field: "form://review_submit/consent", retention: "P7Y", redact_on_projection: true }
ai:
  enabled: true
  provider: hybrid
  capabilities: [ocr, stt, compare]
  channels:
    customer: { source: "device://mic/customer_mic", capability: stt, on_device: true }
search: { enabled: true, sources: [claims, policies] }
build:
  artifacts:
    - { kind: application_image, target: windows, compiler: msvc, link: static, scripts: hybrid }
    - { kind: cppux_backend, host: cppux/v2, serve: gen_webserver }
```

**cxx — `quote_panel`:**

```python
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

### `meridian_lending` — lending institution

Origination wizard, DTI/LTV/PMT underwriting, income OCR verify, e-sign, nightly stored procedures.

```yaml
apiVersion: genapp/v2
kind: application
metadata: { name: meridian_lending, category: finance, version: 3.0.0 }
window: { title: "Meridian Origination", theme: modern }
layout:
  toolbar:
    style: ribbon
    groups:
      - name: loan
        items:
          - { id: new,        icon: note_add,  action: "flow:application.open" }
          - { id: underwrite, icon: calculate, action: "sheet:Underwrite.recalc" }
          - { id: decide,     icon: gavel,     action: "plugin:decision.run" }
components:
  - { id: apps_grid,     ref: table_view,         slot: main }
  - { id: uw,            ref: underwriting_panel, slot: panel }
  - { id: checks,        ref: verify_panel,       slot: panel }
  - { id: sign,          ref: signature_pad,      slot: dialog }
  - { id: borrower_form, ref: form_view,          slot: dialog, config: { form: borrower } }
  - { id: loan_form,     ref: form_view,          slot: dialog, config: { form: loan_terms } }
  - { id: income_form,   ref: form_view,          slot: dialog, config: { form: income } }
  - { id: assets_form,   ref: form_view,          slot: dialog, config: { form: assets_debts } }
  - { id: disclose_form, ref: form_view,          slot: dialog, config: { form: disclosures } }
requires:
  device.scanner: {}
  device.signature: {}
  ai.ocr: { optional: true, fallback: manual_entry }
flows:
  - name: application
    kind: wizard
    state_table: flow_state
    steps:
      - { id: borrower, form: borrower }
      - { id: loan,     form: loan_terms }
      - { id: income,   form: income }
      - { id: assets,   form: assets_debts }
      - { id: disclose, form: disclosures, review: true }
    on_complete: "plugin:decision.queue"
forms:
  - name: borrower
    table: applicants
    mode: insert
    fields:
      full_name: { type: text, required: true }
      ssn:       { type: text, required: true, sealed: true, mask: "###-##-####" }
      dob:       { type: date, required: true }
  - name: loan_terms
    table: applications
    mode: insert
    fields:
      amount:     { type: money, required: true, min: 1000 }
      term_years: { type: int, required: true, min: 1, max: 40 }
      rate:       { type: decimal, required: true, precision: 4 }
      appraisal:  { type: money, required: true }
      product:    { type: combo, source: { query: "SELECT id,name FROM products WHERE active=1" } }
  - name: income
    table: income_docs
    mode: insert
    fields:
      self_employed: { type: bool, default: false }
      monthly_gross: { type: money, required: true }
      paystub:       { type: photo, purpose: income_doc }
  - name: assets_debts
    table: debts
    mode: insert
    fields:
      monthly_debt: { type: money, required: true }
      assets:       { type: money, required: true }
  - name: disclosures
    table: applications
    mode: update
    key: "session://current/application_id"
    review: true
    fields:
      consent:   { type: bool, required: true }
      signature: { type: signature, purpose: e_sign }
devices:
  - { class: scanner, id: doc_scan, transport: usb, purpose: documents }
  - { class: signature, bind: "form://disclosures/signature", transport: hid }
verify:
  - { name: income_ocr, channel: "ai://ocr(doc_scan)", field: "form://income/monthly_gross",
      comparator: fuzzy, tolerance: 0.90, policy: confirm, audit: true, controls: [checks] }
data:
  backend: sqlite
  path: /var/lib/lowl/meridian/
  secondary: { enabled: true, driver: postgresql, uri: "postgres://uw.central/meridian", role: central }
  schema:
    tables:
      applicants:
        current: { key: "session://current/applicant_id", set_by: borrower_form.commit }
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: full_name, type: text, required: true }
          - { name: ssn, type: text, sealed: true }
          - { name: dob, type: date }
      applications:
        current: { key: "session://current/application_id", set_by: apps_grid.select }
        controls: [apps_grid]
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: applicant_id, type: ref, references: applicants.id }
          - { name: amount, type: money }
          - { name: term_years, type: int }
          - { name: rate, type: decimal }
          - { name: appraisal, type: money }
          - { name: status, type: enum, values: [draft, submitted, uw, approved, denied], default: draft }
          - { name: dti, type: real }
          - { name: ltv, type: real }
          - { name: consent, type: bool }
          - { name: signature, type: blob, sealed: true, controls: [sign] }
      income_docs:
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: application_id, type: ref, references: applications.id }
          - { name: self_employed, type: bool }
          - { name: monthly_gross, type: money }
          - { name: paystub, type: blob, sealed: true }
      debts:
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: application_id, type: ref, references: applications.id }
          - { name: monthly_debt, type: money }
          - { name: assets, type: money }
      products:
        columns: [ { name: id, type: uuid, primary_key: true }, { name: name, type: text },
                   { name: active, type: bool, default: true } ]
      flow_state:
        columns: [ { name: id, type: uuid, primary_key: true }, { name: flow, type: text },
                   { name: step, type: text }, { name: answers, type: json } ]
  advisor: { enabled: true, mode: auto }
sheet:
  name: Underwrite
  inputs:
    amount: "form://loan_terms/amount"
    term_years: "form://loan_terms/term_years"
    rate: "form://loan_terms/rate"
    appraisal: "form://loan_terms/appraisal"
    monthly_debt: "form://assets_debts/monthly_debt"
    monthly_gross: "form://income/monthly_gross"
  ranges:
    InUW: container.query("SELECT * FROM applications WHERE status='uw'")
  cells:
    B2: { formula: "=PMT(rate/12, term_years*12, -amount)", controls: [uw.payment] }
    B3: { formula: "=(B2 + monthly_debt) / monthly_gross",  controls: [uw.dti] }
    B4: { formula: "=amount / appraisal",                   controls: [uw.ltv] }
    B5: { formula: "=IF(AND(B3 <= 0.43, B4 <= 0.80), 'QUALIFY', 'REVIEW')", controls: [uw.verdict] }
  computed_columns:
    applications.dti: "=B3"
    applications.ltv: "=B4"
  functions: [SUM, AVG, IF, AND, OR, PMT, ABS, ROUND]
  recalc: on_commit
  server: { lower: procedures, refresh: "0 2 * * *" }
plugins:
  - { name: decision, kind: generic, methods: [queue, run, explain] }
  - { name: report,   kind: reporting }
publish:
  views:
    - { name: loan_estimate,   format: xhtml, kind: form_print, source: applications }
    - { name: disclosures,     format: xhtml, kind: form_print, source: applications, trigger: on_commit }
    - { name: decision_letter, format: xslt,  source: applications }
sync:
  enabled: true
  provider: gen_sync
  endpoint: "https://uw.central/gen"
  mode: bidirectional
  conflict_resolution: policy
  policy: { applications: server_wins, income_docs: append_only }
  outbox: true
security:
  require_auth: true
  auth: { provider: oidc, roles: [officer, underwriter, admin] }
  document: { copy: audit, paste: allow, print: audit, watermark: true }
  encryption: { at_rest: true, in_transit: true, cipher_component: genetic_cipher }
  audit: { enabled: true, append_only: true, sink: audit_log }
  privacy: { consent_field: "form://disclosures/consent", retention: "P7Y", redact_on_projection: true }
ai: { enabled: true, provider: hybrid, capabilities: [ocr, compare] }
build:
  artifacts:
    - { kind: application_image, target: windows, compiler: msvc, scripts: hybrid }
    - { kind: cppux_backend, host: cppux/v2, serve: gen_webserver }
```

**cxx — `underwriting_panel`:**

```python
from "lib:gen" import gen

def generate():
    uxdom:
        panel#uw:
            grid#ratios:
                row { label "Payment"; value { slot: payment } }
                row { label "DTI";     value { slot: dti } }
                row { label "LTV";     value { slot: ltv } }
            label#verdict { slot: verdict, class: verdict }
    style:
        .verdict { font-size: 20pt; }
        .verdict[text == "REVIEW"] { color: var(danger); }
```

### `harbor_realty` — real estate

Live CMA over dynamic comps, MLS sync, flyers, office-TV gallery, client portal.

```yaml
apiVersion: genapp/v2
kind: application
metadata: { name: harbor_realty, category: realestate, version: 1.4.0 }
window: { title: "Harbor Realty", theme: modern, accent_color: "#1B6E5A" }
layout:
  toolbar:
    style: classic
    groups:
      - name: listing
        items:
          - { id: new,   icon: add_home,  action: "flow:listing_intake.open" }
          - { id: cma,   icon: calculate, action: "sheet:CMA.recalc" }
          - { id: flyer, icon: print,     action: "plugin:report.run_report" }
components:
  - { id: listings_grid, ref: grid_view,      slot: main }
  - { id: cma,           ref: cma_panel,      slot: panel }
  - { id: cal,           ref: calendar_view,  slot: panel }
  - { id: map,           ref: map_view,       slot: dialog }
  - { id: photos,        ref: camera_capture, slot: dialog, config: { device: listing_cam, min: 6 } }
  - { id: property_form, ref: form_view,      slot: dialog, config: { form: property } }
  - { id: rooms_form,    ref: form_view,      slot: dialog, config: { form: rooms } }
  - { id: pricing_form,  ref: form_view,      slot: dialog, config: { form: pricing } }
requires:
  device.camera: { optional: true, fallback: file_picker }
  device.laser_measure: { optional: true, fallback: manual_entry }
  display.multi: { optional: true, fallback: single_surface }
flows:
  - name: listing_intake
    kind: wizard
    state_table: flow_state
    steps:
      - { id: property, form: property }
      - { id: rooms,    form: rooms }
      - { id: photos,   component: photos }
      - { id: pricing,  form: pricing, review: true }
    on_complete: "plugin:mls.push"
forms:
  - name: property
    table: listings
    mode: insert
    fields:
      address:    { type: text, required: true }
      city:       { type: text, required: true }
      beds:       { type: int, min: 0, max: 20 }
      baths:      { type: decimal, precision: 1, min: 0 }
      sqft:       { type: int, min: 100 }
      list_price: { type: money, required: true }
      status:     { type: radio, options: [draft, active, pending, sold], default: draft }
  - name: rooms
    table: rooms
    mode: insert
    fields:
      name:   { type: text, required: true }
      length: { type: measure, unit: m, bind: "device://laser_measure/distance", manual_override: true }
      width:  { type: measure, unit: m, bind: "device://laser_measure/distance", manual_override: true }
      area:   { type: computed, expr: "=length * width" }
  - name: pricing
    table: listings
    mode: update
    key: "session://current/listing_id"
    review: true
    fields:
      list_price: { type: money, required: true }
devices:
  - { class: camera, id: listing_cam, transport: usb, purpose: photos }
  - { class: laser_measure, transport: ble, sample_hz: 2 }
data:
  backend: sqlite
  path: /var/lib/lowl/harbor/
  schema:
    tables:
      listings:
        current: { key: "session://current/listing_id", set_by: listings_grid.select }
        controls: [listings_grid, { id: map, filter: "status='active'" }]
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: address, type: text, required: true }
          - { name: city, type: text }
          - { name: beds, type: int }
          - { name: baths, type: decimal }
          - { name: sqft, type: int }
          - { name: list_price, type: money }
          - { name: status, type: enum, values: [draft, active, pending, sold] }
          - { name: lat, type: real }
          - { name: lon, type: real }
      rooms:
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: listing_id, type: ref, references: listings.id }
          - { name: name, type: text }
          - { name: length, type: measure, unit: m }
          - { name: width, type: measure, unit: m }
      comps:
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: address, type: text }
          - { name: beds, type: int }
          - { name: baths, type: decimal }
          - { name: sqft, type: int }
          - { name: sold_price, type: money }
          - { name: sold_at, type: date }
          - { name: distance_km, type: real }
      showings:
        controls: [cal]
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: listing_id, type: ref, references: listings.id }
          - { name: client_id, type: ref, references: clients.id }
          - { name: at, type: datetime }
      clients:
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: full_name, type: text }
          - { name: email, type: text }
          - { name: phone, type: text, sealed: true }
      flow_state:
        columns: [ { name: id, type: uuid, primary_key: true }, { name: flow, type: text },
                   { name: step, type: text }, { name: answers, type: json } ]
sheet:
  name: CMA
  inputs:
    sqft: "form://property/sqft"
    beds: "form://property/beds"
  ranges:
    Comps:   container.table("comps")
    Nearby:  Comps.where("distance_km <= 3 AND sold_at >= TODAY() - 180")
    Similar:
      query: Nearby.where("beds = ${beds} AND ABS(sqft - ${sqft}) <= 300")
      controls: [cma.comps]
  cells:
    B2: "=AVG(Similar[sold_price] / Similar[sqft])"
    B3: { formula: "=B2 * sqft", controls: [cma.suggested] }
    B4: "=B3 * 0.97"
    B5: "=B3 * 1.03"
    C2: { formula: "=COUNT(Similar[id])", controls: [cma.compcount] }
  recalc: auto
plugins:
  - { name: mls,    kind: sync, methods: [push, pull] }
  - { name: report, kind: reporting }
publish:
  views:
    - { name: flyer,        format: xhtml, kind: form_print, source: listings, template: templates/flyer.xhtml }
    - { name: portal_page,  format: html,  source: listings, trigger: on_commit }
    - { name: signin_sheet, format: xhtml, kind: form_print, source: showings }
displays:
  profiles:
    office_tv: { output: hdmi-1, role: audience, distance_m: 3, size_in: 43 }
  projections:
    - { profile: office_tv, view: listings/gallery, style: tv_large, filter: "status='active'", interactive: false }
sync:
  enabled: true
  provider: rest
  endpoint: "https://mls.example/api"
  mode: bidirectional
  conflict_resolution: policy
  policy: { comps: server_wins, listings: client_wins }
  schedule: "*/30 * * * *"
security:
  require_auth: true
  auth: { provider: local, roles: [agent, broker] }
  encryption: { at_rest: true, cipher_component: genetic_cipher }
  privacy: { redact_on_projection: true }
search: { enabled: true, fuzzy: true, sources: [listings] }
build:
  artifacts:
    - { kind: application_image, target: macos, compiler: clang, package: app_bundle }
    - { kind: cppux_backend, host: cppux/v2, serve: gen_webserver }
    - { kind: web_component }
```

**cxx — `cma_panel`:**

```python
from "lib:gen" import gen
from "lib:gen-sheet" import sheet

def generate():
    uxdom:
        panel#cma:
            label { text: "Suggested list" }
            label#band { slot: suggested, class: price }
            grid { slot: comps, columns: [address, sold_price, sqft, sold_at] }
            label#warning { slot: compcount, class: compcount }
    style:
        .price { font-size: 24pt; color: var(accent); }
        .compcount[value < 3] { color: var(danger); }

def on_listing_saved(rec):
    sheet.recalc("CMA")
```

### `quickbite_kiosk` — restaurant ordering kiosk

Menu/cart/POS, sheet totals, kitchen projection, tokenized payments, offline-first orders.

```yaml
apiVersion: genapp/v2
kind: application
metadata: { name: quickbite_kiosk, category: foodservice, version: 2.0.0 }
window: { title: "QuickBite", width: 1080, height: 1920, resizable: false, theme: dark }
layout:
  toolbar:
    style: minimal
    groups:
      - name: order
        items:
          - { id: start, icon: restaurant, action: "flow:order.open" }
          - { id: pay,   icon: payment,    action: "plugin:pos.take_payment",
              enabled_when: "sheet://Order!B2 > 0" }
components:
  - { id: menu,      ref: product_grid,  slot: main }
  - { id: cart,      ref: cart_view,     slot: sidebar }
  - { id: totals,    ref: order_totals,  slot: panel }
  - { id: pay,       ref: payment_panel, slot: dialog }
  - { id: receipt,   ref: receipt_view,  slot: dialog }
  - { id: mode_form, ref: form_view,     slot: dialog, config: { form: dine_mode } }
  - { id: mod_form,  ref: form_view,     slot: dialog, config: { form: modifiers } }
requires:
  device.card_reader: {}
  device.barcode_scanner: { optional: true, fallback: manual_entry }
  display.multi: { optional: true, fallback: single_surface }
flows:
  - name: order
    kind: pipeline
    state_table: flow_state
    steps:
      - { id: mode,      form: dine_mode }
      - { id: browse,    component: menu }
      - { id: customize, form: modifiers }
      - { id: pay,       component: pay }
      - { id: receipt,   component: receipt, review: true }
    on_complete: "plugin:pos.close_sale"
forms:
  - name: dine_mode
    table: orders
    mode: insert
    fields:
      mode: { type: radio, options: [dine_in, take_out], required: true }
  - name: modifiers
    table: order_lines
    mode: insert
    fields:
      item:         { type: ref, references: menu_items.id, readonly: true }
      size:         { type: radio, options: [small, medium, large], default: medium }
      extras:       { type: check_group, column: modifiers,
                      source: { query: "SELECT id,name,price FROM modifiers WHERE item_id=${form://modifiers/item}",
                                params: { item: "form://modifiers/item" }, refresh_on: [item] } }
      no_allergens: { type: check_group, store: false, options: [no_nuts, no_dairy, no_gluten] }
      qty:          { type: int, min: 1, max: 20, default: 1 }
devices:
  - { class: card_reader, id: terminal, transport: hid, bind: "component://pay/token" }
  - { class: barcode_scanner, id: loyalty, transport: hid, purpose: loyalty }
data:
  backend: sqlite
  path: /var/lib/lowl/quickbite/
  secondary: { enabled: true, driver: postgresql, uri: "postgres://store.central/quickbite", role: central }
  schema:
    tables:
      menu_items:
        controls: [ { id: menu, filter: "available=1" } ]
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: name, type: text, required: true, controls: [menu.label] }
          - { name: category, type: text }
          - { name: price, type: money, required: true }
          - { name: tax_class, type: enum, values: [food, beverage, alcohol], default: food }
          - { name: available, type: bool, default: true }
      orders:
        current: { key: "flow://order/current_id", set_by: mode_form.commit }
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: mode, type: enum, values: [dine_in, take_out] }
          - { name: status, type: enum, values: [open, paid, fired, done], default: open }
          - { name: created_at, type: datetime, default: "now()" }
      order_lines:
        controls: [ { id: cart, filter: "order_id = ${flow://order/current_id}" } ]
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: order_id, type: ref, references: orders.id }
          - { name: item_id, type: ref, references: menu_items.id }
          - { name: qty, type: int, default: 1 }
          - { name: unit_price, type: money }
          - { name: modifiers, type: json }
      payments:
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: order_id, type: ref, references: orders.id }
          - { name: token, type: text, sealed: true }
          - { name: amount, type: money }
          - { name: kind, type: enum, values: [card, cash, loyalty] }
      modifiers:
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: item_id, type: ref, references: menu_items.id }
          - { name: name, type: text }
          - { name: price, type: money }
      flow_state:
        columns: [ { name: id, type: uuid, primary_key: true }, { name: flow, type: text },
                   { name: step, type: text }, { name: answers, type: json } ]
  memory: { budget_bytes: 128MiB, cache_rows: 50000, eviction: lru }
sheet:
  name: Order
  ranges:
    Lines: container.query("SELECT * FROM order_lines WHERE order_id = ${flow://order/current_id}")
  cells:
    B2: { formula: "=SUM(Lines[unit_price] * Lines[qty])",                     controls: [totals.subtotal] }
    B3: { formula: "=SUMIF(Lines[tax_class],'food',Lines[unit_price]) * 0.07", controls: [totals.tax] }
    B4: "=B2 + B3"
    B5: { formula: "=IF(B2 >= 25, B2 * 0.10, 0)",                              controls: [totals.discount] }
    B6: { formula: "=B4 - B5",                                                 controls: [totals.due, pay.amount] }
  recalc: auto
plugins:
  - { name: pos,    kind: pos, methods: [open_sale, add_item, take_payment, close_sale] }
  - { name: report, kind: reporting }
displays:
  profiles:
    kitchen: { output: hdmi-1, role: audience, distance_m: 2, size_in: 32 }
  projections:
    - { profile: kitchen, view: orders/queue, style: kitchen_large,
        filter: "status='paid' OR status='fired'", interactive: false }
publish:
  views:
    - { name: receipt,        format: xhtml, kind: receipt, source: orders, trigger: on_commit }
    - { name: kitchen_ticket, format: xhtml, kind: label,   source: order_lines, trigger: on_commit }
    - { name: sales_eod,      format: csv,   kind: export,  source: orders, trigger: schedule, schedule: "0 23 * * *" }
sync:
  enabled: true
  provider: gen_sync
  endpoint: "https://store.central/gen"
  mode: bidirectional
  conflict_resolution: policy
  policy: { orders: append_only, menu_items: server_wins }
  outbox: true
security:
  require_auth: false
  document: { copy: deny, cut: deny, paste: deny, print: allow }
  encryption: { at_rest: true, in_transit: true, cipher_component: genetic_cipher }
  audit: { enabled: true, append_only: true, sink: audit_log }
stream: { enabled: true, port: 9091, protocol: cppux/v2, compression: zstd }
build:
  artifacts:
    - { kind: application_image, target: linux, compiler: gcc, link: static, scripts: aot, package: appliance }
    - { kind: cppux_backend, host: cppux/v2, serve: gen_webserver }
```

**cxx — `order_totals`:**

```python
from "lib:gen" import gen
from "lib:gen-container" import container
from "lib:gen-sheet" import sheet
from "lib:cppux-display" import display

def generate():
    uxdom:
        panel#totals:
            row { label "Subtotal"; value { slot: subtotal } }
            row { label "Tax";      value { slot: tax } }
            row { label "Discount"; value { slot: discount }, class: discount }
            row#due { label "Due";  value { slot: due }, class: due }
    style:
        .due { font-size: 34pt; }
        .discount { color: var(accent); }
        @display(role == audience) { .due { font-size: 40pt; } }

def on_payment_captured(rec):
    container.write_orders(rec.order_id, { "status": "paid" })
    sheet.recalc("Order")
    display.publish("kitchen", view="orders/queue")

def on_session_end():
    container.execute("DELETE FROM order_lines WHERE order_id=${flow://order/current_id}")
```

---

## Vault & encryption

The vault is an envelope around the data layer, not a separate store. Declare it once; mark columns `sealed: true`; the generator routes those columns through `genetic_cipher` and seals the key with `gcgen`.

| Key | Meaning |
|---|---|
| `cipher_component` | The crypto provider (`genetic_cipher`) |
| `algorithm` / `hash` / `key_wrap` | CNSA 2.0 suite: `AES-256-GCM`, `SHA-384`, `ML-KEM-1024` |
| `key.provider` / `key.seal` | `gcgen`-produced sealed key blob |
| `key.unlock` | `passphrase` · `keyfile` · `oidc` |
| `key.rotation` | ISO-8601 duration (`P90D`) |
| `scope.tables` / `scope.columns` | What the envelope covers |
| `at_rest` / `in_transit` / `zeroize_on_lock` | Envelope behavior |

Plaintext exists only inside an authenticated, unlocked session; writes re-encrypt in the same transaction. The sheet computes over plaintext in-session and stores derived columns sealed if marked. `glob_component` artifacts are sealed for redistribution.

## The calculation feature

Add `sheet:` + a `calculation` plugin to any app. Named ranges are queries with dynamic extent; `inputs:` scopes formula names; `computed_columns` maintain derived values on commit; the advisor turns lineage into indexes and incremental aggregates locally, and into views/procedures on the server. Recalc runs inside the write transaction — no torn reads.

---

## CLI

| Command | Purpose |
|---|---|
| `build DEFINITION` | Validate, resolve packs, execute cxx templates, emit, optionally compile |
| `lint DEFINITION...` | Validate bindings, capabilities, sheet lineage |
| `wires DEFINITION` | Print the wiring diagram |
| `template` | List or emit a starter definition |
| `components` / `icons` / `schema` | Registries and annotated schema |
| `pack` | `list` · `show` · `verify` · `install` |
| `cxx` | `compile FILE [--mode aot\|vm]` · `check FILE` |

**Key `build` flags:** `-o/--out` · `--dry-run` · `--compile` · `--artifact KIND` · `--target` · `--compiler` · `--configuration` · `--pack-path` · `--gdc/--gcgen/--gen-desktop` · `--jobs` · `--no-cache` · `--strict` · `--report text|json`

| Exit | Meaning | | Exit | Meaning |
|---|---|---|---|---|
| 0 | success | | 6 | emission failed |
| 1 | validation failed | | 10 | missing dependency |
| 2 | usage error | | 11 | pack resolution failed |
| 4 | build/compile failed | | | |

## Diagnostics

`A0xx` spec · `A1xx` packs · `A2xx` cxx · `A3xx` bindings/sheet · `A4xx` capabilities/devices · `A5xx` displays · `A6xx` artifacts/link/package. `lint --report json` is machine-readable.

## Integration

| With | How |
|---|---|
| gen_data_component | `--compile` builds data + plugins |
| gen_container | One storage API for every feature |
| genetic_cipher / gcgen | Vault envelope, sealed columns, sealed artifacts |
| cppux | Images link it; backends project to it |
| gen_desktop / cxx | AOT, bytecode, embedded VM, `.cxmanifest` |
| gen_webserver | Backend web mounts, handler tables |
| gen_kernel | `package: appliance` payloads |

## License

MIT — see [LICENSE](LICENSE).

**Part of the GenContainer family · © 2026 Anthony Matarazzo**

*Sources name their consumers. One definition, every layer, any screen.*
