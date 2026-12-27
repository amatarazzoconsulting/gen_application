Below are the two requested headline applications (full `genapp/v2` with embedded cxx), then the OS-bundled suite in both **cxx** (native/AOT lane) and **.ps** (VM/web lane).

**One schema addition these need** — system-backed virtual tables. A table may be sourced from a cppux system component instead of a database file; columns and `control:`/`controls:` wiring work identically, so *sources name their consumers* still holds:

```yaml
data:
  schema:
    tables:
      files:
        source: { component: "lib:cppux-fs", kind: directory_listing,
                  params: { path: "session://current/dir" }, refresh: on_demand }
        columns: [ ... ]
```

**System modules used:** `lib:cppux-fs`, `lib:cppux-pkg`, `lib:cppux-sysinfo`, `lib:cppux-http`, `lib:cppux-media`, `lib:cppux-mail`, `lib:cppux-midi`, `lib:cppux-audio`, `lib:cppux-render`, plus `lib:gen-container`, `lib:gen-sheet`, `lib:gen-ai`, `lib:gen-sec`, `lib:gen-session`, `lib:cppux-uxdom`, `lib:cppux-display`.

---

# 1. File Explorer

```yaml
apiVersion: genapp/v2
kind: application
metadata: { name: file_explorer, category: utility, version: 1.0.0,
            description: "Browse, preview, and manage the filesystem" }
window: { title: "Files", width: 1280, height: 800, theme: modern }

layout:
  toolbar:
    style: classic
    groups:
      - name: navigate
        items:
          - { id: back,    icon: arrow_back,    action: "script:nav_back" }
          - { id: up,      icon: expand_less,   action: "script:nav_up" }
          - { id: home,    icon: home,          action: "script:nav_home" }
          - { id: refresh, icon: refresh,       action: "script:refresh_dir" }
      - name: edit
        items:
          - { id: new_folder, icon: note_add,      action: "script:make_folder" }
          - { id: rename,     icon: edit,          action: "script:rename_entry",
              enabled_when: "component://files/selected != null" }
          - { id: copy,       icon: content_copy,  action: "script:copy_selection" }
          - { id: paste,      icon: content_paste, action: "script:paste_clipboard" }
          - { id: trash,      icon: delete,        action: "script:trash_selection" }
      - name: view
        items:
          - { id: find,   icon: search,      action: "component:finder.open" }
          - { id: sort,   icon: sort,        action: "script:cycle_sort" }
          - { id: hidden, icon: visibility,  action: "script:toggle_hidden" }
  sidebar:
    position: left
    width: 260
    sections:
      - { name: places, widget: tree_view, binds_to: "container://dirs" }
  statusbar:
    items:
      - { type: label, bind: { text: "session://current/dir" } }
      - { type: label, bind: { text: "sheet://DirStats!B2" } }   # item count
      - { type: label, bind: { text: "sheet://DirStats!B3" } }   # total bytes

components:
  - { id: tree,    ref: tree_view,    slot: sidebar }
  - { id: files,   ref: grid_view,    slot: main,
      config: { view: icons, thumbnails: true, multi_select: true },
      events: { activate: "script:open_entry" } }
  - { id: preview, ref: text_editor,  slot: panel, config: { readonly: true, spell_check: false } }
  - { id: finder,  ref: search_panel, slot: dialog }

requires:
  fs.read: {}
  fs.write: { optional: true, fallback: read_only }

data:
  backend: sqlite
  path: /var/lib/lowl/file_explorer/          # local index/cache only
  schema:
    tables:
      dirs:
        source: { component: "lib:cppux-fs", kind: directory_tree,
                  params: { roots: [home, mounts], depth: 6 } }
        current: { key: "session://current/dir", set_by: tree.select }
        controls: [tree]
        columns:
          - { name: id,   type: text, primary_key: true }
          - { name: path, type: text, controls: [tree.label] }
          - { name: name, type: text }
      files:
        source: { component: "lib:cppux-fs", kind: directory_listing,
                  params: { path: "session://current/dir", hidden: "session://view/hidden" },
                  refresh: on_demand }
        current: { key: "session://current/file_id", set_by: files.select }
        controls: [files, { id: finder, filter: "name LIKE ${query}" }]
        columns:
          - { name: id,       type: text, primary_key: true }
          - { name: name,     type: text, controls: [files.label] }
          - { name: kind,     type: enum, values: [dir, text, image, audio, video, archive, other] }
          - { name: size,     type: bigint }
          - { name: modified, type: datetime }
          - { name: content,  type: blob, controls: [ { id: preview, access: read } ] }
      clipboard:
        columns:
          - { name: id,   type: uuid, primary_key: true }
          - { name: path, type: text }
          - { name: op,   type: enum, values: [copy, cut] }
  memory: { budget_bytes: 96MiB, cache_rows: 40000, eviction: lru }

sheet:
  name: DirStats
  ranges:
    Entries: container.table("files")
  cells:
    B2: "=COUNT(Entries[id])"
    B3: "=SUM(Entries[size])"
  recalc: auto

scripts:
  - name: refresh_dir
    ext: .cx
    mode: aot
    inline: |
      from "lib:gen-container" import container
      from "lib:gen-session" import session
      from "lib:cppux-fs" import fs
      def run():
          d = session.get("current/dir") or fs.home()
          session.set("current/dir", d)
          container.refresh("files")
          container.refresh("dirs")

  - name: nav_home
    ext: .cx
    mode: aot
    inline: |
      from "lib:cppux-fs" import fs
      from "lib:gen-session" import session
      from "lib:gen-container" import container
      def run():
          session.set("current/dir", fs.home())
          session.push("nav/history", fs.home())
          container.refresh("files")

  - name: nav_up
    ext: .cx
    mode: aot
    inline: |
      from "lib:cppux-fs" import fs
      from "lib:gen-session" import session
      from "lib:gen-container" import container
      def run():
          parent = fs.parent(session.get("current/dir"))
          if parent:
              session.set("current/dir", parent)
              session.push("nav/history", parent)
              container.refresh("files")

  - name: nav_back
    ext: .cx
    mode: aot
    inline: |
      from "lib:gen-session" import session
      from "lib:gen-container" import container
      def run():
          prev = session.pop("nav/history")
          if prev:
              session.set("current/dir", prev)
              container.refresh("files")

  - name: open_entry
    ext: .cx
    mode: hybrid
    inline: |
      from "lib:cppux-fs" import fs
      from "lib:gen-session" import session
      from "lib:gen-container" import container
      from "lib:cppux-uxdom" import ux
      def run(row):
          if row.kind == "dir":
              session.set("current/dir", row.path)
              session.push("nav/history", row.path)
              container.refresh("files")
          elif row.kind in ("text", "other"):
              session.set("current/file_id", row.id)
              ux.show("preview")
          else:
              fs.open_with(row.path)          # hand off to the registered app

  - name: make_folder
    ext: .cx
    mode: aot
    inline: |
      from "lib:cppux-fs" import fs
      from "lib:gen-session" import session
      from "lib:gen-container" import container
      from "lib:cppux-uxdom" import ux
      def run():
          name = ux.prompt("New folder name")
          if name:
              fs.mkdir(session.get("current/dir"), name)
              container.refresh("files")

  - name: rename_entry
    ext: .cx
    mode: aot
    inline: |
      from "lib:cppux-fs" import fs
      from "lib:gen-container" import container
      from "lib:cppux-uxdom" import ux
      def run(row):
          new = ux.prompt("Rename", default=row.name)
          if new and new != row.name:
              fs.rename(row.path, new)
              container.refresh("files")

  - name: copy_selection
    ext: .cx
    mode: aot
    inline: |
      from "lib:gen-container" import container
      from "lib:cppux-uxdom" import ux
      def run():
          container.execute("DELETE FROM clipboard")
          for row in ux.selection("files"):
              container.write_clipboard(container.uuid(), { "path": row.path, "op": "copy" })

  - name: paste_clipboard
    ext: .cx
    mode: aot
    inline: |
      from "lib:cppux-fs" import fs
      from "lib:gen-container" import container
      from "lib:gen-session" import session
      def run():
          dest = session.get("current/dir")
          for item in container.query("SELECT * FROM clipboard"):
              if item.op == "copy":
                  fs.copy(item.path, dest)
              else:
                  fs.move(item.path, dest)
          container.execute("DELETE FROM clipboard WHERE op='cut'")
          container.refresh("files")

  - name: trash_selection
    ext: .cx
    mode: aot
    inline: |
      from "lib:cppux-fs" import fs
      from "lib:gen-container" import container
      from "lib:cppux-uxdom" import ux
      def run():
          rows = ux.selection("files")
          if ux.confirm(f"Move {len(rows)} item(s) to trash?"):
              for row in rows:
                  fs.trash(row.path)          # recoverable, never hard delete
              container.refresh("files")

  - name: cycle_sort
    ext: .cx
    mode: vm
    inline: |
      from "lib:gen-session" import session
      from "lib:gen-container" import container
      def run():
          order = ["name", "modified desc", "size desc", "kind"]
          cur = session.get("view/sort") or "name"
          nxt = order[(order.index(cur) + 1) % len(order)] if cur in order else "name"
          session.set("view/sort", nxt)
          container.refresh("files")

  - name: toggle_hidden
    ext: .cx
    mode: vm
    inline: |
      from "lib:gen-session" import session
      from "lib:gen-container" import container
      def run():
          session.set("view/hidden", not session.get("view/hidden"))
          container.refresh("files")

search: { enabled: true, index_backend: local, fuzzy: true, sources: [files] }
security:
  document: { copy: allow, cut: allow, paste: allow, print: allow }
  audit: { enabled: true, append_only: true, sink: audit_log }
build:
  artifacts:
    - { kind: application_image, target: linux, compiler: gcc, scripts: hybrid, package: portable }
```

**Wiring:** `tree.select` sets the current directory → the `files` virtual table re-queries `lib:cppux-fs` → `files.label` shows names, `preview` reads `content` read-only → `DirStats` recalculates count/bytes for the statusbar. All mutations go through cxx scripts and then `container.refresh()`.

---

# 2. Application Manager (installed applications)

```yaml
apiVersion: genapp/v2
kind: application
metadata: { name: app_manager, category: utility, version: 1.0.0,
            description: "Install, update, verify, and remove OS applications" }
window: { title: "Applications", width: 1280, height: 860, theme: modern }

layout:
  toolbar:
    style: ribbon
    groups:
      - name: catalog
        items:
          - { id: refresh, icon: refresh,   action: "script:refresh_index" }
          - { id: find,    icon: search,    action: "component:finder.open" }
          - { id: updates, icon: sync,      action: "script:check_updates" }
      - name: manage
        items:
          - { id: install, icon: download,  action: "flow:install.open",
              enabled_when: "component://catalog/selected != null" }
          - { id: remove,  icon: delete,    action: "script:remove_selected",
              enabled_when: "component://installed/selected != null" }
          - { id: launch,  icon: open_in_new, action: "script:launch_selected" }
          - { id: verify,  icon: verified,  action: "script:verify_selected" }
      - name: system
        items:
          - { id: update_all, icon: upload, action: "script:update_all" }
          - { id: inventory,  icon: print,  action: "plugin:report.run_report" }
  statusbar:
    items:
      - { type: label, bind: { text: "sheet://Inventory!B2" } }   # installed count
      - { type: label, bind: { text: "sheet://Inventory!B3" } }   # updates available

components:
  - { id: installed, ref: table_view,    slot: main }
  - { id: catalog,   ref: grid_view,     slot: panel }
  - { id: ops,       ref: list_view,     slot: sidebar }
  - { id: checks,    ref: verify_panel,  slot: panel }
  - { id: finder,    ref: search_panel,  slot: dialog }
  - { id: detail,    ref: form_view,     slot: dialog, config: { form: app_detail } }

requires:
  pkg.read: {}
  pkg.write: { optional: true, fallback: read_only }
  auth.elevate: {}

flows:
  - name: install
    kind: wizard
    state_table: flow_state
    steps:
      - { id: pick,    component: catalog }
      - { id: review,  form: app_detail, review: true }
      - { id: confirm, form: install_confirm }
      - { id: run,     component: ops }
    on_complete: "script:install_selected"

forms:
  - name: app_detail
    table: available
    mode: update
    key: "session://current/app_id"
    fields:
      name:        { type: text, readonly: true }
      version:     { type: text, readonly: true }
      publisher:   { type: text, readonly: true }
      size:        { type: bigint, readonly: true }
      summary:     { type: memo, readonly: true }
      repo:        { type: combo, source: { query: "SELECT id,name FROM repos WHERE enabled=1" } }
  - name: install_confirm
    table: operations
    mode: insert
    fields:
      accept_deps: { type: bool, required: true, label: "Install required dependencies" }
      verify_sig:  { type: bool, default: true, required: true, label: "Verify package signature" }

devices: []

verify:
  - name: package_signature
    channel: "ai://classify(pkg_signature)"
    field: "form://app_detail/publisher"
    comparator: exact
    policy: block
    audit: true
    controls: [checks]

data:
  backend: sqlite
  path: /var/lib/lowl/app_manager/
  schema:
    tables:
      installed:
        source: { component: "lib:cppux-pkg", kind: installed_packages, refresh: on_demand }
        current: { key: "session://current/installed_id", set_by: installed.select }
        controls: [installed]
        columns:
          - { name: id,        type: text, primary_key: true }
          - { name: name,      type: text, controls: [installed.label] }
          - { name: version,   type: text }
          - { name: publisher, type: text }
          - { name: size,      type: bigint }
          - { name: installed_at, type: datetime }
          - { name: update_available, type: bool }
      available:
        source: { component: "lib:cppux-pkg", kind: repo_index,
                  params: { repos: "container://repos" }, refresh: on_demand }
        current: { key: "session://current/app_id", set_by: catalog.select }
        controls: [catalog, { id: finder, filter: "name LIKE ${query} OR summary LIKE ${query}" }]
        columns:
          - { name: id,        type: text, primary_key: true }
          - { name: name,      type: text, controls: [catalog.label] }
          - { name: version,   type: text }
          - { name: publisher, type: text }
          - { name: size,      type: bigint }
          - { name: summary,   type: memo }
          - { name: repo_id,   type: ref, references: repos.id }
      repos:
        columns:
          - { name: id,      type: text, primary_key: true }
          - { name: name,    type: text }
          - { name: url,     type: text }
          - { name: keyring, type: text }
          - { name: enabled, type: bool, default: true }
      operations:
        controls: [ { id: ops, filter: "state <> 'done'" } ]
        columns:
          - { name: id,       type: uuid, primary_key: true }
          - { name: app_id,   type: text }
          - { name: op,       type: enum, values: [install, remove, update] }
          - { name: state,    type: enum, values: [queued, running, verify, done, failed], default: queued }
          - { name: progress, type: int, default: 0 }
          - { name: log,      type: memo }
          - { name: accept_deps, type: bool }
          - { name: verify_sig,  type: bool }
          - { name: started_at,  type: datetime, default: "now()" }
      flow_state:
        columns: [ { name: id, type: uuid, primary_key: true }, { name: flow, type: text },
                   { name: step, type: text }, { name: answers, type: json } ]
  advisor: { enabled: true, mode: auto }

sheet:
  name: Inventory
  ranges:
    Installed: container.table("installed")
    Updates:   Installed.where("update_available = 1")
    ByRepo:    container.query("SELECT repo_id, COUNT(*) AS n FROM available GROUP BY repo_id")
  cells:
    B2: "=COUNT(Installed[id])"
    B3: "=COUNT(Updates[id])"
  recalc: on_commit

scripts:
  - name: refresh_index
    ext: .cx
    mode: aot
    inline: |
      from "lib:cppux-pkg" import pkg
      from "lib:gen-container" import container
      def run():
          pkg.sync_indexes()                 # apt/dnf/pacman/flatpak/brew/winget behind one ABI
          container.refresh("available")
          container.refresh("installed")

  - name: check_updates
    ext: .cx
    mode: aot
    inline: |
      from "lib:cppux-pkg" import pkg
      from "lib:gen-container" import container
      from "lib:gen-sheet" import sheet
      def run():
          for p in pkg.upgradable():
              container.execute("UPDATE installed SET update_available=1 WHERE id=${p.id}")
          sheet.recalc("Inventory")

  - name: install_selected
    ext: .cx
    mode: hybrid
    inline: |
      from "lib:cppux-pkg" import pkg
      from "lib:gen-container" import container
      from "lib:gen-sec" import sec
      from "lib:gen-session" import session
      def run(rec):
          app = container.read_available(session.get("current/app_id"))
          op  = container.write_operations(container.uuid(),
                  { "app_id": app.id, "op": "install", "state": "queued",
                    "accept_deps": rec.accept_deps, "verify_sig": rec.verify_sig })
          sec.elevate("Install application")            # polkit / sudo prompt
          container.write_operations(op, { "state": "verify" })
          if rec.verify_sig and not pkg.verify_signature(app.id, app.repo_id):
              container.write_operations(op, { "state": "failed", "log": "signature invalid" })
              return
          container.write_operations(op, { "state": "running" })
          for pct in pkg.install(app.id, deps=rec.accept_deps):
              container.write_operations(op, { "progress": pct })
          container.write_operations(op, { "state": "done", "progress": 100 })
          container.refresh("installed")

  - name: remove_selected
    ext: .cx
    mode: aot
    inline: |
      from "lib:cppux-pkg" import pkg
      from "lib:gen-container" import container
      from "lib:gen-sec" import sec
      from "lib:cppux-uxdom" import ux
      def run(row):
          if not ux.confirm(f"Remove {row.name}?"):
              return
          sec.elevate("Remove application")
          op = container.write_operations(container.uuid(),
                 { "app_id": row.id, "op": "remove", "state": "running" })
          pkg.remove(row.id)
          container.write_operations(op, { "state": "done", "progress": 100 })
          container.refresh("installed")

  - name: update_all
    ext: .cx
    mode: hybrid
    inline: |
      from "lib:cppux-pkg" import pkg
      from "lib:gen-container" import container
      from "lib:gen-sec" import sec
      def run():
          sec.elevate("Update all applications")
          for p in container.query("SELECT * FROM installed WHERE update_available=1"):
              op = container.write_operations(container.uuid(),
                     { "app_id": p.id, "op": "update", "state": "running" })
              for pct in pkg.upgrade(p.id):
                  container.write_operations(op, { "progress": pct })
              container.write_operations(op, { "state": "done", "progress": 100 })
          container.refresh("installed")

  - name: launch_selected
    ext: .cx
    mode: vm
    inline: |
      from "lib:cppux-pkg" import pkg
      def run(row):
          pkg.launch(row.id)

  - name: verify_selected
    ext: .cx
    mode: aot
    inline: |
      from "lib:cppux-pkg" import pkg
      from "lib:gen-container" import container
      def run(row):
          ok = pkg.verify_installed(row.id)     # file hashes + signature
          container.write_operations(container.uuid(),
              { "app_id": row.id, "op": "update", "state": "done" if ok else "failed",
                "log": "verified" if ok else "integrity mismatch" })

plugins:
  - { name: report, kind: reporting }
publish:
  views:
    - { name: inventory, format: csv,   kind: export,     source: installed }
    - { name: audit,     format: xhtml, kind: form_print, source: operations }
security:
  require_auth: true
  auth: { provider: pam, roles: [admin, operator] }
  audit: { enabled: true, append_only: true, sink: audit_log }
  encryption: { in_transit: true, cipher_component: genetic_cipher }
search: { enabled: true, sources: [available, installed] }
build:
  artifacts:
    - { kind: application_image, target: linux, compiler: gcc, scripts: hybrid, package: appliance }
```

---

# 3. The OS suite (`packs/os_suite`)

```
packs/os_suite/
  pack.yaml                     # provides: learning.*, media.*, music.*, office.*
  apps/{dictionary,encyclopedia,ai_assistant,web_search,calculator,
        sheets,mail,contacts,photos,video_maker,daw}/template.cxx
  components/{clip_grid,piano_roll,device_chain,mixer_strip,render_queue}/…
```

Each app below is a complete definition; `template --pack os_suite --kind <name>` emits it.

## 3.1 Dictionary — cxx

```yaml
apiVersion: genapp/v2
kind: application
metadata: { name: dictionary, category: reading }
window: { title: "Dictionary", width: 900, height: 700, theme: minimal }
layout:
  toolbar:
    style: minimal
    groups:
      - name: lookup
        items:
          - { id: look, icon: search,     action: "script:lookup" }
          - { id: say,  icon: mic,        action: "script:pronounce" }
          - { id: save, icon: bookmark,   action: "script:save_word" }
components:
  - { id: words,   ref: list_view,   slot: sidebar }
  - { id: entry,   ref: text_editor, slot: main, config: { readonly: true } }
  - { id: finder,  ref: search_panel, slot: dialog }
forms:
  - name: query
    table: lookups
    mode: insert
    fields:
      term: { type: text, required: true }
      lang: { type: combo, options: [en, es, fr, de, no], default: en }
data:
  backend: sqlite
  path: /var/lib/lowl/dictionary/
  schema:
    tables:
      entries:
        source: { component: "lib:cppux-dict", kind: wordnet, refresh: on_demand }
        current: { key: "session://current/entry_id", set_by: words.select }
        controls: [words, { id: finder, filter: "word LIKE ${query}" }]
        columns:
          - { name: id, type: text, primary_key: true }
          - { name: word, type: text, controls: [words.label] }
          - { name: body, type: memo, controls: [ { id: entry, access: read } ] }
          - { name: ipa,  type: text }
      lookups:
        columns: [ { name: id, type: uuid, primary_key: true }, { name: term, type: text },
                   { name: lang, type: text }, { name: at, type: datetime, default: "now()" } ]
      saved:
        columns: [ { name: id, type: uuid, primary_key: true }, { name: word, type: text } ]
scripts:
  - name: lookup
    ext: .cx
    mode: hybrid
    inline: |
      from "lib:cppux-dict" import dict
      from "lib:gen-container" import container
      from "lib:gen-session" import session
      from "lib:cppux-uxdom" import ux
      def run():
          term = ux.prompt("Look up word")
          for e in dict.define(term, lang=session.get("dict/lang") or "en"):
              container.write_entries(e.id, e)
          session.set("current/entry_id", term)
          container.refresh("entries")
  - name: pronounce
    ext: .cx
    mode: vm
    inline: |
      from "lib:cppux-dict" import dict
      from "lib:gen-session" import session
      def run():
          dict.speak(session.get("current/entry_id"))
  - name: save_word
    ext: .cx
    mode: vm
    inline: |
      from "lib:gen-container" import container
      from "lib:gen-session" import session
      def run():
          container.write_saved(container.uuid(), { "word": session.get("current/entry_id") })
search: { enabled: true, fuzzy: true, sources: [entries] }
build: { artifacts: [ { kind: application_image, target: linux, compiler: gcc, package: appliance } ] }
```

## 3.2 Encyclopedia — cxx (offline corpus + optional online)

```yaml
apiVersion: genapp/v2
kind: application
metadata: { name: encyclopedia, category: reading }
window: { title: "Encyclopedia", width: 1200, height: 820, theme: modern }
layout:
  toolbar:
    style: classic
    groups:
      - name: read
        items:
          - { id: find,   icon: search,      action: "component:finder.open" }
          - { id: fetch,  icon: download,    action: "script:fetch_article" }
          - { id: cites,  icon: attach_file, action: "script:show_sources" }
components:
  - { id: topics,  ref: tree_view,     slot: sidebar }
  - { id: article, ref: markdown_editor, slot: main, config: { readonly: true } }
  - { id: media,   ref: grid_view,     slot: panel }
  - { id: finder,  ref: search_panel,  slot: dialog }
data:
  backend: sqlite
  path: /var/lib/lowl/encyclopedia/
  schema:
    tables:
      articles:
        source: { component: "lib:cppux-corpus", kind: zim_reader,
                  params: { archive: "/usr/share/lowl/wiki.zim" }, refresh: on_demand }
        current: { key: "session://current/article_id", set_by: topics.select }
        controls: [topics, { id: finder, filter: "title LIKE ${query}" }]
        columns:
          - { name: id, type: text, primary_key: true }
          - { name: title, type: text, controls: [topics.label] }
          - { name: body, type: blob, controls: [ { id: article, access: read } ] }
          - { name: refs, type: json }
      figures:
        controls: [ { id: media, filter: "article_id = ${session://current/article_id}" } ]
        columns:
          - { name: id, type: text, primary_key: true }
          - { name: article_id, type: ref, references: articles.id }
          - { name: caption, type: text, controls: [media.label] }
          - { name: image, type: blob }
scripts:
  - name: fetch_article
    ext: .cx
    mode: hybrid
    inline: |
      from "lib:cppux-http" import http
      from "lib:gen-container" import container
      from "lib:cppux-uxdom" import ux
      def run():
          title = ux.prompt("Fetch from online encyclopedia")
          doc = http.get_json("https://api.example/wiki/" + title)
          container.write_articles(doc.id, { "title": doc.title, "body": doc.markdown,
                                             "refs": doc.references })
          container.refresh("articles")
  - name: show_sources
    ext: .cx
    mode: vm
    inline: |
      from "lib:gen-container" import container
      from "lib:gen-session" import session
      from "lib:cppux-uxdom" import ux
      def run():
          a = container.read_articles(session.get("current/article_id"))
          ux.dialog("Sources", a.refs)
ai: { enabled: true, provider: hybrid, scope: current_dataset, capabilities: [summarize, classify] }
search: { enabled: true, fuzzy: true, sources: [articles] }
build: { artifacts: [ { kind: application_image, target: linux, compiler: gcc, package: appliance },
                      { kind: web_component } ] }
```

## 3.3 AI Assistant — cxx

```yaml
apiVersion: genapp/v2
kind: application
metadata: { name: ai_assistant, category: productivity }
window: { title: "Assistant", width: 980, height: 760, theme: dark }
layout:
  toolbar:
    style: minimal
    groups:
      - name: chat
        items:
          - { id: ask,   icon: smart_toy,  action: "script:ask" }
          - { id: voice, icon: mic,        action: "script:voice_ask" }
          - { id: local, icon: lock,       action: "script:toggle_local" }
components:
  - { id: threads, ref: list_view,   slot: sidebar }
  - { id: chat,    ref: chat_panel,  slot: main }
  - { id: review,  ref: ai_review_panel, slot: panel }
devices:
  - { class: mic, id: user_mic, transport: system, channel: user }
data:
  backend: sqlite
  path: /var/lib/lowl/assistant/
  schema:
    tables:
      threads:
        current: { key: "session://current/thread_id", set_by: threads.select }
        controls: [threads]
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: title, type: text, controls: [threads.label] }
          - { name: created_at, type: datetime, default: "now()" }
      messages:
        controls: [ { id: chat, filter: "thread_id = ${session://current/thread_id}" } ]
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: thread_id, type: ref, references: threads.id }
          - { name: role, type: enum, values: [user, assistant, tool] }
          - { name: body, type: memo }
          - { name: sealed, type: bool, default: false }
vault:
  enabled: true
  cipher_component: genetic_cipher
  algorithm: AES-256-GCM
  key: { provider: gcgen, seal: vault/assistant.key, unlock: passphrase }
  scope: { tables: [messages], columns: [body] }
scripts:
  - name: ask
    ext: .cx
    mode: hybrid
    inline: |
      from "lib:gen-ai" import ai
      from "lib:gen-container" import container
      from "lib:gen-session" import session
      from "lib:cppux-uxdom" import ux
      def run():
          t = session.get("current/thread_id") or container.write_threads(container.uuid(),
                                                        { "title": "New thread" })
          q = ux.prompt("Ask")
          container.write_messages(container.uuid(), { "thread_id": t, "role": "user", "body": q })
          for chunk in ai.complete(q, scope="current_dataset",
                                   local=session.get("ai/local") or True):
              container.write_messages(container.uuid(),
                  { "thread_id": t, "role": "assistant", "body": chunk })
  - name: voice_ask
    ext: .cx
    mode: vm
    inline: |
      from "lib:gen-ai" import ai
      def run():
          text = ai.stt("user_mic", on_device=True)
          ai.complete(text, scope="current_dataset", local=True)
  - name: toggle_local
    ext: .cx
    mode: vm
    inline: |
      from "lib:gen-session" import session
      def run():
          session.set("ai/local", not session.get("ai/local"))
security:
  document: { copy: allow, paste: allow, print: audit }
  privacy: { retention: "P30D" }
build: { artifacts: [ { kind: application_image, target: linux, compiler: gcc, scripts: hybrid } ] }
```

## 3.4 Search Engines (meta-search) — cxx

```yaml
apiVersion: genapp/v2
kind: application
metadata: { name: web_search, category: utility }
window: { title: "Search", width: 1100, height: 800, theme: modern }
layout:
  toolbar:
    style: minimal
    groups:
      - name: query
        items:
          - { id: go,      icon: search,  action: "script:meta_search" }
          - { id: engines, icon: settings, action: "script:pick_engines" }
components:
  - { id: engines, ref: list_view,   slot: sidebar }
  - { id: results, ref: table_view,  slot: main }
  - { id: preview, ref: text_editor, slot: panel, config: { readonly: true } }
forms:
  - name: query
    table: queries
    mode: insert
    fields:
      q:       { type: text, required: true }
      engines: { type: check_group, source: { query: "SELECT id,name FROM engines WHERE enabled=1" } }
data:
  backend: sqlite
  path: /var/lib/lowl/search/
  schema:
    tables:
      engines:
        controls: [engines]
        columns:
          - { name: id, type: text, primary_key: true }
          - { name: name, type: text, controls: [engines.label] }
          - { name: endpoint, type: text }
          - { name: enabled, type: bool, default: true }
      results:
        current: { key: "session://current/result_id", set_by: results.select }
        controls: [results]
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: engine, type: text }
          - { name: title, type: text, controls: [results.label] }
          - { name: url, type: text }
          - { name: snippet, type: memo, controls: [ { id: preview, access: read } ] }
          - { name: rank, type: real }
      queries:
        columns: [ { name: id, type: uuid, primary_key: true }, { name: q, type: text },
                   { name: at, type: datetime, default: "now()" } ]
sheet:
  name: Fusion
  ranges:
    Hits: container.table("results")
  computed_columns:
    results.rank: "=1.0 / (1 + position) * engine_weight"
  recalc: on_commit
scripts:
  - name: meta_search
    ext: .cx
    mode: hybrid
    inline: |
      from "lib:cppux-http" import http
      from "lib:gen-container" import container
      from "lib:gen-sheet" import sheet
      from "lib:cppux-uxdom" import ux
      def run():
          q = ux.prompt("Search the web")
          container.execute("DELETE FROM results")
          for e in container.query("SELECT * FROM engines WHERE enabled=1"):
              for i, hit in enumerate(http.get_json(e.endpoint, { "q": q }).items):
                  container.write_results(container.uuid(),
                      { "engine": e.id, "title": hit.title, "url": hit.url,
                        "snippet": hit.snippet, "position": i, "engine_weight": e.weight or 1.0 })
          sheet.recalc("Fusion")           # reciprocal-rank fusion across engines
  - name: pick_engines
    ext: .cx
    mode: vm
    inline: |
      from "lib:cppux-uxdom" import ux
      from "lib:gen-container" import container
      def run():
          for e in ux.selection("engines"):
              container.write_engines(e.id, { "enabled": not e.enabled })
security: { privacy: { retention: "P7D" } }
build: { artifacts: [ { kind: application_image, target: linux, compiler: gcc },
                      { kind: web_component } ] }
```

## 3.5 Calculator — cxx (sheet-backed, no database)

```yaml
apiVersion: genapp/v2
kind: application
metadata: { name: calculator, category: utility }
window: { title: "Calculator", width: 420, height: 620, resizable: false, theme: dark }
components:
  - { id: pad,  ref: form_view, slot: main, config: { form: calc } }
  - { id: tape, ref: list_view, slot: sidebar }
forms:
  - name: calc
    table: scratch
    mode: insert
    fields:
      expr:   { type: text, required: true, placeholder: "12 * (3 + 4)" }
      result: { type: computed, expr: "sheet://Calc!B2" }
      memory: { type: real, default: 0 }
      angle:  { type: radio, options: [deg, rad], default: rad }
sheet:
  name: Calc
  inputs: { expr: "form://calc/expr", memory: "form://calc/memory", angle: "form://calc/angle" }
  cells:
    B2: "=EVAL(expr)"
    B3: "=B2 + memory"
  functions: [EVAL, SIN, COS, TAN, LOG, LN, SQRT, POW, ABS, ROUND, PI]
  recalc: auto
data:
  backend: sqlite
  path: /var/lib/lowl/calculator/
  schema:
    tables:
      scratch:
        columns: [ { name: expr, type: text }, { name: memory, type: real }, { name: angle, type: text } ]
      tape:
        controls: [tape]
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: line, type: text, controls: [tape.label] }
          - { name: at, type: datetime, default: "now()" }
scripts:
  - name: commit_tape
    ext: .cx
    mode: vm
    inline: |
      from "lib:gen-container" import container
      from "lib:gen-sheet" import sheet
      from "lib:gen-session" import session
      def run():
          container.write_tape(container.uuid(),
              { "line": session.get("calc/expr") + " = " + str(sheet.cell("Calc","B2")) })
  - name: mem_store
    ext: .cx
    mode: vm
    inline: |
      from "lib:gen-sheet" import sheet
      from "lib:gen-container" import container
      def run():
          container.execute("UPDATE scratch SET memory=" + str(sheet.cell("Calc","B2")))
build: { artifacts: [ { kind: application_image, target: linux, compiler: gcc,
                        scripts: aot, package: appliance } ] }
```

## 3.6 Spreadsheet with interface — cxx

```yaml
apiVersion: genapp/v2
kind: application
metadata: { name: sheets, category: office }
window: { title: "Sheets", width: 1360, height: 860, theme: modern }
layout:
  toolbar:
    style: ribbon
    groups:
      - name: calc
        items:
          - { id: recalc, icon: functions,  action: "sheet:Book.recalc" }
          - { id: chart,  icon: bar_chart,  action: "component:chart.render" }
          - { id: export, icon: download,   action: "plugin:report.export" }
components:
  - { id: book,  ref: spreadsheet_editor, slot: main, config: { model: Book } }
  - { id: chart, ref: chart_view,         slot: panel }
  - { id: sets,  ref: table_view,         slot: sidebar }
data:
  backend: sqlite
  path: /var/lib/lowl/sheets/
  schema:
    tables:
      workbooks:
        current: { key: "session://current/book_id", set_by: sets.select }
        controls: [sets]
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: name, type: text, controls: [sets.label] }
          - { name: cells, type: blob }
      ranges:
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: book_id, type: ref, references: workbooks.id }
          - { name: name, type: text }
          - { name: query, type: memo }
sheet:
  name: Book
  ranges:
    Data: container.query("SELECT * FROM ranges")
  cells:
    B2: "=SUM(Data[id])"
  functions: [SUM, AVG, COUNT, COUNTIF, SUMIF, MIN, MAX, IF, VLOOKUP, PMT, NPV, IRR, ROUND]
  recalc: auto
  server: { lower: views }
plugins:
  - { name: calc,   kind: calculation }
  - { name: report, kind: reporting }
publish:
  views: [ { name: book_export, format: csv, kind: export, source: workbooks } ]
build: { artifacts: [ { kind: application_image, target: linux, compiler: gcc, scripts: hybrid },
                      { kind: cppux_backend, host: cppux/v2, serve: gen_webserver } ] }
```

## 3.7 Email client — cxx

```yaml
apiVersion: genapp/v2
kind: application
metadata: { name: mail, category: productivity }
window: { title: "Mail", width: 1360, height: 880, theme: modern }
layout:
  toolbar:
    style: ribbon
    groups:
      - name: mail
        items:
          - { id: sync,    icon: sync,        action: "script:sync_mail" }
          - { id: compose, icon: note_add,    action: "form:compose.open" }
          - { id: send,    icon: upload,      action: "script:send_mail" }
          - { id: attach,  icon: attach_file, action: "script:attach_file" }
components:
  - { id: folders, ref: tree_view,  slot: sidebar }
  - { id: inbox,   ref: table_view, slot: main }
  - { id: reader,  ref: text_editor, slot: panel, config: { readonly: true } }
  - { id: editor,  ref: form_view,  slot: dialog, config: { form: compose } }
forms:
  - name: compose
    table: outbox
    mode: insert
    fields:
      to:      { type: text, required: true, pattern: "^[^@]+@[^@]+$" }
      cc:      { type: text }
      subject: { type: text, required: true }
      body:    { type: memo, required: true }
      account: { type: combo, source: { query: "SELECT id,label FROM accounts WHERE active=1" } }
data:
  backend: sqlite
  path: /var/lib/lowl/mail/
  schema:
    tables:
      accounts:
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: label, type: text }
          - { name: imap, type: text }
          - { name: smtp, type: text }
          - { name: secret, type: text, sealed: true }
          - { name: active, type: bool, default: true }
      folders:
        current: { key: "session://current/folder_id", set_by: folders.select }
        controls: [folders]
        columns:
          - { name: id, type: text, primary_key: true }
          - { name: name, type: text, controls: [folders.label] }
      messages:
        current: { key: "session://current/message_id", set_by: inbox.select }
        controls: [ { id: inbox, filter: "folder_id = ${session://current/folder_id}" } ]
        columns:
          - { name: id, type: text, primary_key: true }
          - { name: folder_id, type: ref, references: folders.id }
          - { name: subject, type: text, controls: [inbox.label] }
          - { name: from_addr, type: text }
          - { name: received, type: datetime }
          - { name: body, type: blob, sealed: true, controls: [ { id: reader, access: read } ] }
          - { name: unread, type: bool, default: true }
      outbox:
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: to, type: text }
          - { name: cc, type: text }
          - { name: subject, type: text }
          - { name: body, type: memo, sealed: true }
          - { name: account, type: ref, references: accounts.id }
          - { name: state, type: enum, values: [draft, queued, sent, failed], default: draft }
vault:
  enabled: true
  cipher_component: genetic_cipher
  algorithm: AES-256-GCM
  key: { provider: gcgen, seal: vault/mail.key, unlock: passphrase }
  scope: { tables: [messages, outbox, accounts], columns: [body, secret] }
scripts:
  - name: sync_mail
    ext: .cx
    mode: hybrid
    inline: |
      from "lib:cppux-mail" import mail
      from "lib:gen-container" import container
      def run():
          for a in container.query("SELECT * FROM accounts WHERE active=1"):
              for m in mail.fetch(a.id, since=container.max("messages","received")):
                  container.write_messages(m.id, m)
          container.refresh("messages")
  - name: send_mail
    ext: .cx
    mode: aot
    inline: |
      from "lib:cppux-mail" import mail
      from "lib:gen-container" import container
      def run(rec):
          container.write_outbox(rec.id, { "state": "queued" })
          ok = mail.send(rec.account, rec.to, rec.cc, rec.subject, rec.body)
          container.write_outbox(rec.id, { "state": "sent" if ok else "failed" })
  - name: attach_file
    ext: .cx
    mode: vm
    inline: |
      from "lib:cppux-fs" import fs
      from "lib:cppux-mail" import mail
      from "lib:cppux-uxdom" import ux
      def run():
          path = fs.pick_file()
          if path:
              mail.attach(ux.current("editor"), path)
sync: { enabled: true, provider: rest, mode: bidirectional, outbox: true }
security:
  require_auth: true
  audit: { enabled: true, append_only: true, sink: audit_log }
search: { enabled: true, fuzzy: true, sources: [messages] }
build: { artifacts: [ { kind: application_image, target: linux, compiler: gcc, scripts: hybrid } ] }
```

## 3.8 Contacts — cxx

```yaml
apiVersion: genapp/v2
kind: application
metadata: { name: contacts, category: productivity }
window: { title: "Contacts", width: 1000, height: 760, theme: modern }
layout:
  toolbar:
    style: classic
    groups:
      - name: people
        items:
          - { id: add,    icon: note_add, action: "form:contact.open" }
          - { id: save,   icon: save,     action: "form:contact.submit" }
          - { id: vcard,  icon: download, action: "script:export_vcard" }
components:
  - { id: people, ref: list_view, slot: sidebar }
  - { id: card,   ref: form_view, slot: main, config: { form: contact } }
  - { id: finder, ref: search_panel, slot: dialog }
forms:
  - name: contact
    table: contacts
    mode: upsert
    key: "session://current/contact_id"
    fields:
      full_name: { type: text, required: true }
      email:     { type: text, pattern: "^[^@]+@[^@]+$" }
      phone:     { type: text, sealed: true }
      org:       { type: text }
      group:     { type: combo, source: { query: "SELECT id,name FROM groups" } }
      photo:     { type: photo, purpose: avatar }
      notes:     { type: memo, sealed: true }
    validate:
      - { expr: "=OR(LEN(email)>0, LEN(phone)>0)", message: "Email or phone required" }
data:
  backend: sqlite
  path: /var/lib/lowl/contacts/
  schema:
    tables:
      contacts:
        current: { key: "session://current/contact_id", set_by: people.select }
        controls: [people, { id: finder, filter: "full_name LIKE ${query}" }]
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: full_name, type: text, required: true, controls: [people.label] }
          - { name: email, type: text }
          - { name: phone, type: text, sealed: true }
          - { name: org, type: text }
          - { name: group_id, type: ref, references: groups.id }
          - { name: photo, type: blob }
          - { name: notes, type: memo, sealed: true }
      groups:
        columns: [ { name: id, type: uuid, primary_key: true }, { name: name, type: text } ]
vault:
  enabled: true
  cipher_component: genetic_cipher
  key: { provider: gcgen, seal: vault/contacts.key, unlock: passphrase }
  scope: { tables: [contacts], columns: [phone, notes] }
scripts:
  - name: export_vcard
    ext: .cx
    mode: vm
    inline: |
      from "lib:gen-container" import container
      from "lib:cppux-fs" import fs
      def run():
          rows = container.query("SELECT * FROM contacts")
          fs.write_text(fs.pick_save("contacts.vcf"),
                        "\n".join(container.transform(rows,
                          "BEGIN:VCARD\nFN:{full_name}\nEMAIL:{email}\nTEL:{phone}\nEND:VCARD")))
sync: { enabled: true, provider: webdav, mode: bidirectional, schedule: "*/30 * * * *" }
publish: { views: [ { name: directory, format: xhtml, kind: form_print, source: contacts } ] }
build: { artifacts: [ { kind: application_image, target: linux, compiler: gcc, package: appliance } ] }
```

## 3.9 Photo albums — cxx

```yaml
apiVersion: genapp/v2
kind: application
metadata: { name: photos, category: media }
window: { title: "Photos", width: 1360, height: 900, theme: dark }
layout:
  toolbar:
    style: classic
    groups:
      - name: library
        items:
          - { id: import, icon: upload,       action: "script:import_folder" }
          - { id: album,  icon: collections,  action: "script:new_album" }
          - { id: share,  icon: open_in_new,  action: "script:publish_album" }
components:
  - { id: albums, ref: list_view,      slot: sidebar }
  - { id: grid,   ref: grid_view,      slot: main, config: { thumbnails: true } }
  - { id: viewer, ref: presentation_view, slot: dialog }
  - { id: meta,   ref: form_view,      slot: panel, config: { form: photo_meta } }
forms:
  - name: photo_meta
    table: photos
    mode: update
    key: "session://current/photo_id"
    fields:
      caption:  { type: text }
      taken_at: { type: datetime }
      tags:     { type: check_group, source: { query: "SELECT id,name FROM tags" } }
      rating:   { type: slider, min: 0, max: 5, step: 1 }
data:
  backend: sqlite
  path: /var/lib/lowl/photos/
  schema:
    tables:
      albums:
        current: { key: "session://current/album_id", set_by: albums.select }
        controls: [albums]
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: name, type: text, controls: [albums.label] }
      photos:
        current: { key: "session://current/photo_id", set_by: grid.select }
        controls: [ { id: grid, filter: "album_id = ${session://current/album_id}" } ]
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: album_id, type: ref, references: albums.id }
          - { name: path, type: text }
          - { name: thumb, type: blob, controls: [grid.label] }
          - { name: caption, type: text }
          - { name: taken_at, type: datetime }
          - { name: rating, type: int }
          - { name: exif, type: json }
      tags:
        columns: [ { name: id, type: uuid, primary_key: true }, { name: name, type: text } ]
scripts:
  - name: import_folder
    ext: .cx
    mode: hybrid
    inline: |
      from "lib:cppux-fs" import fs
      from "lib:cppux-media" import media
      from "lib:gen-container" import container
      from "lib:gen-session" import session
      def run():
          folder = fs.pick_dir()
          album = session.get("current/album_id")
          for p in fs.list(folder, glob="*.jpg,*.png,*.heic"):
              info = media.probe(p)
              container.write_photos(container.uuid(),
                  { "album_id": album, "path": p, "thumb": media.thumbnail(p, 320),
                    "taken_at": info.taken_at, "exif": info.exif })
          container.refresh("photos")
  - name: new_album
    ext: .cx
    mode: vm
    inline: |
      from "lib:gen-container" import container
      from "lib:cppux-uxdom" import ux
      def run():
          container.write_albums(container.uuid(), { "name": ux.prompt("Album name") })
  - name: publish_album
    ext: .cx
    mode: aot
    inline: |
      from "lib:gen-container" import container
      from "lib:cppux-http" import http
      from "lib:gen-session" import session
      def run():
          rows = container.query("SELECT * FROM photos WHERE album_id=${session://current/album_id}")
          http.post_json("https://gallery.example/albums", { "photos": rows })
publish: { views: [ { name: album_page, format: html, source: photos, trigger: manual } ] }
build: { artifacts: [ { kind: application_image, target: linux, compiler: gcc, scripts: hybrid },
                      { kind: web_component } ] }
```

## 3.10 Video maker — cxx + backend render farm

```yaml
apiVersion: genapp/v2
kind: application
metadata: { name: video_maker, category: creative, version: 1.0.0 }
window: { title: "Video Studio", width: 1600, height: 950, theme: dark }
layout:
  toolbar:
    style: ribbon
    groups:
      - name: edit
        items:
          - { id: import, icon: upload,      action: "script:import_media" }
          - { id: cut,    icon: content_cut, action: "script:split_clip" }
          - { id: render, icon: videocam,    action: "script:submit_render" }
          - { id: poll,   icon: refresh,     action: "script:poll_jobs" }
components:
  - { id: bin,      ref: list_view,     slot: sidebar }
  - { id: timeline, ref: timeline_view, slot: main }
  - { id: jobs,     ref: table_view,    slot: panel }
  - { id: preview,  ref: presentation_view, slot: dialog }
requires:
  media.probe: {}
  render.backend: {}
data:
  backend: sqlite
  path: /var/lib/lowl/video/
  secondary: { enabled: true, driver: postgresql, uri: "postgres://render.central/video", role: central }
  schema:
    tables:
      projects:
        current: { key: "session://current/project_id", set_by: bin.select }
        controls: [bin]
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: name, type: text, controls: [bin.label] }
          - { name: fps, type: int, default: 30 }
          - { name: width, type: int, default: 1920 }
          - { name: height, type: int, default: 1080 }
      media:
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: path, type: text }
          - { name: duration, type: real }
          - { name: probe, type: json }
      clips:
        controls: [ { id: timeline, filter: "project_id = ${session://current/project_id}" } ]
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: project_id, type: ref, references: projects.id }
          - { name: media_id, type: ref, references: media.id }
          - { name: track, type: int }
          - { name: start, type: real }
          - { name: in_point, type: real }
          - { name: out_point, type: real }
          - { name: effects, type: json }
      render_jobs:
        controls: [jobs]
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: project_id, type: ref, references: projects.id }
          - { name: preset, type: enum, values: [preview_720, web_1080, master_4k, archive_prores] }
          - { name: state, type: enum, values: [queued, rendering, done, failed], default: queued }
          - { name: progress, type: int, default: 0 }
          - { name: eta_sec, type: real }
          - { name: output, type: text }
sheet:
  name: RenderPlan
  ranges:
    Clips: container.table("clips")
    Jobs:  container.table("render_jobs")
  cells:
    B2: "=SUM(Clips[out_point] - Clips[in_point])"      # timeline duration
    B3: "=B2 * bitrate_factor / render_speed"           # ETA estimate
  computed_columns:
    render_jobs.eta_sec: "=B3"
  recalc: on_commit
  server: { lower: procedures }
scripts:
  - name: import_media
    ext: .cx
    mode: hybrid
    inline: |
      from "lib:cppux-fs" import fs
      from "lib:cppux-media" import media
      from "lib:gen-container" import container
      def run():
          for p in fs.pick_files(multi=True):
              info = media.probe(p)
              container.write_media(container.uuid(),
                  { "path": p, "duration": info.duration, "probe": info })
  - name: split_clip
    ext: .cx
    mode: vm
    inline: |
      from "lib:gen-container" import container
      from "lib:cppux-uxdom" import ux
      def run():
          c = ux.current("timeline")
          t = ux.playhead()
          container.write_clips(container.uuid(),
              { "project_id": c.project_id, "media_id": c.media_id, "track": c.track,
                "start": t, "in_point": t - c.start + c.in_point, "out_point": c.out_point })
          container.write_clips(c.id, { "out_point": t - c.start + c.in_point })
  - name: submit_render
    ext: .cx
    mode: aot
    inline: |
      from "lib:cppux-render" import render
      from "lib:gen-container" import container
      from "lib:gen-session" import session
      from "lib:cppux-uxdom" import ux
      def run():
          pid = session.get("current/project_id")
          preset = ux.choice("Render preset", ["preview_720","web_1080","master_4k","archive_prores"])
          job = container.write_render_jobs(container.uuid(),
                  { "project_id": pid, "preset": preset, "state": "queued" })
          render.submit(job, project=container.read_projects(pid),
                        clips=container.query("SELECT * FROM clips WHERE project_id=${pid}"),
                        endpoint="https://render.central/jobs")   # backend does the work
  - name: poll_jobs
    ext: .cx
    mode: vm
    inline: |
      from "lib:cppux-render" import render
      from "lib:gen-container" import container
      def run():
          for j in container.query("SELECT * FROM render_jobs WHERE state IN ('queued','rendering')"):
              s = render.status(j.id)
              container.write_render_jobs(j.id,
                  { "state": s.state, "progress": s.progress, "output": s.output })
displays:
  profiles:
    review: { output: hdmi-1, role: audience, distance_m: 2.5, size_in: 43 }
  projections:
    - { profile: review, view: projects/preview, style: tv_large, interactive: false }
sync: { enabled: true, provider: gen_sync, endpoint: "https://render.central/gen",
        mode: bidirectional, outbox: true, policy: { render_jobs: append_only } }
build:
  artifacts:
    - { kind: application_image, target: linux, compiler: gcc, scripts: hybrid }
    - { kind: cppux_backend, host: cppux/v2, serve: gen_webserver }   # render farm service
    - { kind: web_component }                                        # client review portal
```

## 3.11 DAW — MIDI patterns, clip launcher, device chain (Bitwig-style)

```yaml
apiVersion: genapp/v2
kind: application
metadata: { name: daw, category: creative, version: 1.0.0,
            description: "MIDI workstation: clip grid, patterns, devices, mixer" }
window: { title: "DAW", width: 1680, height: 1000, theme: dark, accent_color: "#E8622C" }

layout:
  toolbar:
    style: adaptive
    groups:
      - name: transport
        items:
          - { id: play,   icon: arrow_forward, action: "script:transport_play" }
          - { id: stop,   icon: close,         action: "script:transport_stop" }
          - { id: record, icon: radio_button,  action: "script:transport_record" }
          - { id: metro,  icon: schedule,      action: "script:toggle_metronome" }
      - name: create
        items:
          - { id: new_track, icon: note_add,   action: "script:new_track" }
          - { id: new_clip,  icon: snippet_folder, action: "script:new_clip" }
          - { id: pattern,   icon: functions,  action: "script:generate_pattern" }
      - name: edit
        items:
          - { id: quantize, icon: sort,        action: "script:quantize_clip" }
          - { id: bounce,   icon: download,    action: "script:bounce_track" }
  sidebar:
    position: left
    width: 280
    sections:
      - { name: browser, widget: tree_view, binds_to: "container://presets" }
  statusbar:
    items:
      - { type: label, bind: { text: "session://transport/position" } }
      - { type: label, bind: { text: "sheet://Groove!B2" } }   # swing %
      - { type: label, bind: { text: "session://audio/cpu" } }

components:
  - { id: clips,    ref: grid_view,      slot: main,
      config: { mode: clip_launcher, columns: 8, quantize: "1 bar", color_by_track: true },
      events: { activate: "script:launch_clip" } }
  - { id: arranger, ref: timeline_view,  slot: panel }
  - { id: mixer,    ref: table_view,     slot: panel }
  - { id: devices,  ref: device_chain,   slot: panel }      # pack component: horizontal chain
  - { id: editor,   ref: piano_roll,     slot: dialog }     # pack component: note grid
  - { id: browser,  ref: tree_view,      slot: sidebar }
  - { id: ports,    ref: list_view,      slot: dialog }

requires:
  audio.engine: {}
  midi.io: {}
  device.midi_controller: { optional: true, fallback: virtual_keyboard }

devices:
  - { class: midi_controller, id: keys, transport: usb, bind: "component://editor/notes", sample_hz: 1000 }
  - { class: midi_controller, id: pads, transport: usb, bind: "component://clips/launch" }

data:
  backend: sqlite
  path: /var/lib/lowl/daw/
  schema:
    tables:
      projects:
        current: { key: "session://current/project_id", set_by: browser.select }
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: name, type: text }
          - { name: bpm, type: real, default: 120 }
          - { name: swing, type: real, default: 0 }
          - { name: scale, type: text, default: "chromatic" }
      tracks:
        current: { key: "session://current/track_id", set_by: mixer.select }
        controls: [mixer]
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: project_id, type: ref, references: projects.id }
          - { name: name, type: text, controls: [mixer.label] }
          - { name: kind, type: enum, values: [midi, audio, group, master] }
          - { name: volume, type: real, default: 0.8 }
          - { name: pan, type: real, default: 0.0 }
          - { name: mute, type: bool, default: false }
          - { name: solo, type: bool, default: false }
          - { name: arm, type: bool, default: false }
      clips:
        controls: [ { id: clips, filter: "project_id = ${session://current/project_id}" },
                    { id: arranger, filter: "project_id = ${session://current/project_id}" } ]
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: track_id, type: ref, references: tracks.id }
          - { name: scene, type: int }
          - { name: name, type: text, controls: [clips.label] }
          - { name: length_beats, type: real, default: 4 }
          - { name: loop, type: bool, default: true }
          - { name: playing, type: bool, default: false }
          - { name: color, type: text }
      patterns:
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: clip_id, type: ref, references: clips.id }
          - { name: kind, type: enum, values: [euclid, arp, chord, sequencer, generative] }
          - { name: steps, type: int, default: 16 }
          - { name: pulses, type: int, default: 5 }
          - { name: rotation, type: int, default: 0 }
          - { name: probability, type: real, default: 1.0 }
          - { name: params, type: json }
      notes:
        controls: [ { id: editor, filter: "clip_id = ${session://current/clip_id}" } ]
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: clip_id, type: ref, references: clips.id }
          - { name: pitch, type: int }
          - { name: start, type: real }
          - { name: length, type: real }
          - { name: velocity, type: int, default: 100 }
          - { name: chance, type: real, default: 1.0 }
      device_chain:
        controls: [ { id: devices, filter: "track_id = ${session://current/track_id}" } ]
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: track_id, type: ref, references: tracks.id }
          - { name: position, type: int }
          - { name: plugin, type: text }
          - { name: params, type: json }
          - { name: bypass, type: bool, default: false }
      presets:
        source: { component: "lib:cppux-fs", kind: directory_tree,
                  params: { roots: ["/usr/share/lowl/presets", "~/.lowl/presets"] } }
        controls: [browser]
        columns:
          - { name: id, type: text, primary_key: true }
          - { name: path, type: text, controls: [browser.label] }
          - { name: kind, type: enum, values: [instrument, effect, drumkit, clip] }
      midi_ports:
        source: { component: "lib:cppux-midi", kind: port_list, refresh: on_demand }
        controls: [ports]
        columns:
          - { name: id, type: text, primary_key: true }
          - { name: name, type: text, controls: [ports.label] }
          - { name: direction, type: enum, values: [in, out] }

sheet:
  name: Groove
  inputs:
    steps:  "form://pattern_edit/steps"
    pulses: "form://pattern_edit/pulses"
    swing:  "session://project/swing"
  ranges:
    Notes: container.table("notes")
    Clips: container.table("clips")
  cells:
    B2: "=swing * 100"
    B3: "=EUCLID(steps, pulses)"                  # pattern mask, e.g. 1010100101010010
    B4: "=COUNT(Notes[id])"
    B5: "=AVG(Notes[velocity])"
  computed_columns:
    notes.start: "=QUANTIZE(start, 0.25) + IF(MOD(step,2)=1, swing*0.25, 0)"
  functions: [EUCLID, QUANTIZE, MOD, COUNT, AVG, IF, SCALE_SNAP, ARPEGGIATE]
  recalc: auto

scripts:
  - name: transport_play
    ext: .cx
    mode: aot
    inline: |
      from "lib:cppux-audio" import audio
      from "lib:cppux-midi" import midi
      from "lib:gen-container" import container
      from "lib:gen-session" import session
      def run():
          p = container.read_projects(session.get("current/project_id"))
          audio.set_tempo(p.bpm)
          audio.set_swing(p.swing)
          midi.clock_start()
          audio.play()
          session.set("transport/state", "playing")

  - name: transport_stop
    ext: .cx
    mode: aot
    inline: |
      from "lib:cppux-audio" import audio
      from "lib:cppux-midi" import midi
      from "lib:gen-session" import session
      def run():
          audio.stop()
          midi.clock_stop()
          midi.all_notes_off()
          session.set("transport/state", "stopped")

  - name: transport_record
    ext: .cx
    mode: aot
    inline: |
      from "lib:cppux-audio" import audio
      from "lib:gen-container" import container
      from "lib:gen-session" import session
      def run():
          clip = session.get("current/clip_id")
          audio.record_arm(clip)
          for n in audio.capture_midi():            # live capture into the note table
              container.write_notes(container.uuid(),
                  { "clip_id": clip, "pitch": n.pitch, "start": n.beat,
                    "length": n.length, "velocity": n.velocity })

  - name: launch_clip
    ext: .cx
    mode: aot
    inline: |
      from "lib:cppux-audio" import audio
      from "lib:gen-container" import container
      from "lib:gen-session" import session
      def run(row):
          q = session.get("launch/quantize") or "1 bar"
          audio.launch(row.id, quantize=q)          # Bitwig-style launched clips
          container.execute("UPDATE clips SET playing=0 WHERE track_id=${row.track_id}")
          container.write_clips(row.id, { "playing": True })

  - name: new_track
    ext: .cx
    mode: vm
    inline: |
      from "lib:gen-container" import container
      from "lib:gen-session" import session
      from "lib:cppux-uxdom" import ux
      def run():
          container.write_tracks(container.uuid(),
              { "project_id": session.get("current/project_id"),
                "name": ux.prompt("Track name"), "kind": "midi" })

  - name: new_clip
    ext: .cx
    mode: vm
    inline: |
      from "lib:gen-container" import container
      from "lib:gen-session" import session
      def run():
          container.write_clips(container.uuid(),
              { "track_id": session.get("current/track_id"), "scene": 0,
                "name": "Clip", "length_beats": 4, "loop": True })

  - name: generate_pattern
    ext: .cx
    mode: hybrid
    inline: |
      from "lib:gen-sheet" import sheet
      from "lib:gen-container" import container
      from "lib:gen-session" import session
      from "lib:cppux-uxdom" import ux
      def run():
          clip = session.get("current/clip_id")
          steps  = ux.prompt("Steps", default=16)
          pulses = ux.prompt("Pulses", default=5)
          mask = sheet.eval(f"EUCLID({steps},{pulses})")
          scale = container.read_projects(session.get("current/project_id")).scale
          for i, on in enumerate(mask):
              if on:
                  pitch = sheet.eval(f"SCALE_SNAP({60 + i}, '{scale}')")
                  container.write_notes(container.uuid(),
                      { "clip_id": clip, "pitch": pitch, "start": i * 0.25,
                        "length": 0.25, "velocity": 100, "chance": 1.0 })
          sheet.recalc("Groove")

  - name: quantize_clip
    ext: .cx
    mode: aot
    inline: |
      from "lib:gen-container" import container
      from "lib:gen-sheet" import sheet
      from "lib:gen-session" import session
      def run():
          clip = session.get("current/clip_id")
          for n in container.query("SELECT * FROM notes WHERE clip_id=${clip}"):
              container.write_notes(n.id, { "start": sheet.eval(f"QUANTIZE({n.start}, 0.25)") })

  - name: toggle_metronome
    ext: .cx
    mode: vm
    inline: |
      from "lib:cppux-audio" import audio
      from "lib:gen-session" import session
      def run():
          on = not session.get("transport/metronome")
          session.set("transport/metronome", on)
          audio.metronome(on)

  - name: bounce_track
    ext: .cx
    mode: aot
    inline: |
      from "lib:cppux-render" import render
      from "lib:gen-container" import container
      from "lib:gen-session" import session
      def run():
          t = session.get("current/track_id")
          render.submit_audio(track=container.read_tracks(t),
                              clips=container.query("SELECT * FROM clips WHERE track_id=${t}"),
                              endpoint="https://render.central/stems")

displays:
  profiles:
    main:    { output: hdmi-0, role: operator }
    mixer2:  { output: hdmi-1, role: operator, compact: false }
  projections:
    - { profile: mixer2, view: daw/mixer, style: wide_mixer, interactive: true }

plugins:
  - { name: groove, kind: calculation }
  - { name: report, kind: reporting }
publish:
  views: [ { name: track_sheet, format: csv, kind: export, source: tracks } ]
security:
  document: { copy: allow, paste: allow }
  audit: { enabled: true, append_only: true, sink: audit_log }
build:
  artifacts:
    - { kind: application_image, target: linux, compiler: gcc, link: static, scripts: aot }
    - { kind: cppux_backend, host: cppux/v2, serve: gen_webserver }   # stem/bounce render
```

---

# 4. `.ps` companions (VM / web lane)

`.ps` compiles to `.cxb` and runs in the embedded VM — ideal for hot-loadable logic and gen_webserver page components.

**`dictionary_web.ps`** — published dictionary lookup:

```python
from "lib:gen-container" import container
from "lib:cppux-dict" import dict

def page(req):
    term = req.query.get("q", "")
    if not term:
        return render("search_form.ps", { "title": "Dictionary" })
    hits = dict.define(term, lang=req.query.get("lang", "en"))
    for h in hits:
        container.write_entries(h.id, h)
    return render("entry.ps", { "term": term, "entries": hits })
```

**`calculator_vm.ps`** — hot-loadable calculator logic:

```python
from "lib:gen-sheet" import sheet
from "lib:gen-container" import container

def on_key(key):
    expr = session.get("calc/expr") or ""
    if key == "=":
        value = sheet.eval(expr)
        container.write_tape(container.uuid(), { "line": f"{expr} = {value}" })
        session.set("calc/result", value)
    elif key == "C":
        session.set("calc/expr", "")
    else:
        session.set("calc/expr", expr + key)
    sheet.recalc("Calc")
```

**`daw_pattern.ps`** — live pattern mutation during playback:

```python
from "lib:gen-sheet" import sheet
from "lib:gen-container" import container
from "lib:cppux-audio" import audio

def on_pad(pad, velocity):
    clip = session.get("current/clip_id")
    mask = sheet.eval(f"EUCLID(16, {pad + 3})")
    container.execute("DELETE FROM notes WHERE clip_id=${clip}")
    for i, on in enumerate(mask):
        if on:
            container.write_notes(container.uuid(),
                { "clip_id": clip, "pitch": 36 + i, "start": i * 0.25,
                  "length": 0.25, "velocity": velocity })
    audio.reload_clip(clip)          # seamless relaunch at next quantize boundary
```

**`video_jobs.ps`** — web review portal polling the render backend:

```python
from "lib:cppux-render" import render
from "lib:gen-container" import container

def page(req):
    for j in container.query("SELECT * FROM render_jobs WHERE state <> 'done'"):
        s = render.status(j.id)
        container.write_render_jobs(j.id, { "state": s.state, "progress": s.progress,
                                            "output": s.output })
    return render("jobs.ps", { "jobs": container.query("SELECT * FROM render_jobs") })
```

---

# 5. Build & install

```bash
# emit starters
python gen_application.py template --kind file_explorer -o files.yaml
python gen_application.py template --kind app_manager   -o apps.yaml
python gen_application.py template --pack os_suite --kind daw -o daw.yaml

# check wiring + capabilities
python gen_application.py lint files.yaml apps.yaml daw.yaml
python gen_application.py wires daw.yaml

# build OS-bundled images (appliance payloads for gen_kernel)
python gen_application.py build files.yaml -o gen/ --compile \
    --artifact application_image --target linux --compiler gcc
python gen_application.py build daw.yaml -o gen/ --compile --artifact application_image

# build the video render backend
python gen_application.py build video.yaml -o gen/ --compile --artifact cppux_backend
```

**Two notes on honesty:** `lib:cppux-dict`, `lib:cppux-corpus`, `lib:cppux-midi`, `lib:cppux-audio`, `lib:cppux-render`, and the `device_chain`/`piano_roll` components are **pack-provided** — they must exist in `packs/os_suite` with `.cxmanifest` contracts before `--compile` will link them; `lint` reports them as A403/A312 until then. And the DAW's audio path is deliberately `aot` (no VM in the sample callback loop); only pattern editing and UI logic run in the VM lane.

Want me to write the `packs/os_suite` pack next — `pack.yaml`, the `device_chain`/`piano_roll`/`clip_grid` component contracts, and the `.cxmanifest` import declarations for the MIDI/audio/render system modules?
