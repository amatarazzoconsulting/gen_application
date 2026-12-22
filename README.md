```markdown
<p align="center">
  <img src="https://img.shields.io/badge/version-1.0.0-blue" alt="Version">
  <img src="https://img.shields.io/badge/license-MIT-green" alt="License">
  <img src="https://img.shields.io/badge/python-3.9+-yellow" alt="Python">
  <img src="https://img.shields.io/badge/cpp-C%2B%2B20-purple" alt="C++">
  <img src="https://img.shields.io/badge/platform-linux%20%7C%20windows%20%7C%20macos-lightgrey" alt="Platform">
  <img src="https://img.shields.io/badge/components-50-orange" alt="Components">
  <img src="https://img.shields.io/badge/docs-genapp%2Fv1-brightgreen" alt="Schema">
</p>

<p align="center">
  <img src="assets/gen_app_logo.png" alt="gen_app" width="180">
</p>

<h1 align="center">gen_app</h1>

<p align="center">
  <strong>Application Factory for Connected Desktop Applications</strong><br>
  One YAML definition → complete desktop application with AI assistance,<br>
  cloud storage, binary streams, and modern UI components.
</p>

<p align="center">
  <a href="#quick-start">Quick Start</a> •
  <a href="#component-library">Components</a> •
  <a href="#yaml-reference">YAML Reference</a> •
  <a href="#examples">Examples</a> •
  <a href="#architecture">Architecture</a>
</p>

---

## What It Does

**gen_app** is an application factory that generates complete, production-ready desktop applications from YAML definitions. Unlike traditional development where you write UI code, wire databases, and integrate AI manually, gen_app *composes* applications from a library of 50 pre-built components.

```
application.yaml ──▶ gen_app.py ──▶ C++ source ──▶ compiled application
                                       ├── cppux UI components
                                       ├── gen_container data layer
                                       ├── AI assistant integration
                                       ├── binary stream output
                                       └── cloud sync configuration
```

### Key Capabilities

| Capability | Description |
|-----------|-------------|
| **50 UI Components** | Toolbars, sidebars, editors, views, charts, media players, and more |
| **gen_container Storage** | Database-backed file system with local and cloud sync |
| **AI Assistant** | Built-in AI panel with context-aware capabilities |
| **Binary Streams** | CPPUX protocol output for desktop widgets |
| **Multi-Output** | Generates glob components, cppux plugins, and stream servers |
| **Application Templates** | Word processor, spreadsheet, POS, book reader, and 14 more |

### Why gen_app?

| Traditional Development | gen_app |
|------------------------|---------|
| Write UI code for every screen | Compose from component library |
| Wire database connections manually | Declare schema in YAML |
| Integrate AI SDK separately | AI assistant is a component |
| Build sync infrastructure | Cloud sync built-in |
| Create widgets from scratch | Binary stream output included |
| Weeks per application | Hours per application |

---

## Installation

```bash
# Clone the repository
git clone https://github.com/amatarazzoconsulting/gen_app.git
cd gen_app

# Install Python dependency
pip install pyyaml

# Verify installation
python gen_app.py --version
# gen_app 1.0.0

# List available templates
python gen_app.py template --list
```

### Requirements

- Python 3.9+
- PyYAML (`pip install pyyaml`)
- C++20 compiler (gcc 10+, clang 12+, MSVC 19.29+)
- CMake 3.16+

### Related Tools

| Tool | Required For |
|------|-------------|
| [gen_data_component](https://github.com/amatarazzoconsulting/gen_data_component) | C++ component generation |
| [genetic_cipher](https://github.com/amatarazzoconsulting/genetic_cipher) | Encrypted storage |
| [gen_container](https://github.com/amatarazzoconsulting/gen_data_component) | Database facade |
| [cppux](https://github.com/amatarazzoconsulting/cppux) | UI runtime |
| [gen_webserver](https://github.com/amatarazzoconsulting/gen_webserver) | Binary stream server |

---

## Quick Start

### 1. Generate a Template

```bash
# List available templates
python gen_app.py template --list

# Generate a word processor template
python gen_app.py template --kind word_processor -o my_writer.yaml
```

### 2. Customize the YAML

Edit `my_writer.yaml` to configure components, data schema, and AI capabilities.

### 3. Build the Application

```bash
python gen_app.py build my_writer.yaml -o gen/
```

### 4. Run the Output

```bash
cd gen/my_writer/build/
./libmy_writer.so  # Load via cppux runtime
```

---

## Component Library

gen_app includes **50 pre-built components** organized by category.

### Layout Components (7)

| Component | Description | Key Features |
|-----------|-------------|--------------|
| `toolbar` | Application toolbar | Ribbon/classic/minimal styles, tabs, groups, shortcuts |
| `sidebar` | Navigation sidebar | Collapsible sections, tree/list views, search |
| `statusbar` | Status bar | Labels, progress, indicators, data binding |
| `tab_bar` | Multi-document tabs | Close buttons, reordering, pinning, modified indicators |
| `split_view` | Resizable split panels | Horizontal/vertical, draggable divider, collapse |
| `panel` | Dockable panel | Left/right/top/bottom docking, pinning, actions |
| `dialog` | Modal/modeless dialogs | Message, input, confirm, progress types |

### Editor Components (5)

| Component | Description | Key Features |
|-----------|-------------|--------------|
| `text_editor` | Rich text editor | Formatting, spell check, word wrap, auto-save |
| `code_editor` | Code editor | Syntax highlighting, line numbers, auto-complete |
| `spreadsheet_editor` | Spreadsheet grid | Formulas, cell formatting, charts |
| `markdown_editor` | Markdown editor | Live preview, syntax highlighting |
| `form_editor` | Form builder | Drag-and-drop fields, validation |

### View Components (7)

| Component | Description | Key Features |
|-----------|-------------|--------------|
| `list_view` | Scrollable list | Selection, sorting, filtering |
| `grid_view` | Icon grid | Thumbnails, multi-select, drag-drop |
| `table_view` | Data table | Sortable columns, pagination, export |
| `tree_view` | Hierarchical tree | Expand/collapse, checkboxes, drag-drop |
| `calendar_view` | Calendar | Month/week/day views, events |
| `timeline_view` | Timeline | Horizontal timeline, zoom, events |
| `kanban_view` | Kanban board | Columns, drag-drop cards, WIP limits |

### Media Components (7)

| Component | Description | Key Features |
|-----------|-------------|--------------|
| `image_viewer` | Image display | Zoom, pan, rotate, basic edits |
| `video_player` | Video playback | Timeline scrubber, fullscreen, subtitles |
| `audio_player` | Audio playback | Waveform, playlist, equalizer |
| `image_editor` | Image editing | Layers, filters, adjustments, crop |
| `video_editor` | Video editing | Multi-track timeline, transitions, effects |
| `audio_editor` | Audio editing | Multi-track, effects, mixing |
| `viewer_3d` | 3D model viewer | Orbit controls, materials, lighting |

### Chart & Visualization (5)

| Component | Description | Key Features |
|-----------|-------------|--------------|
| `chart_view` | Charts | Bar, line, pie, scatter, area |
| `graph_renderer` | Vector graphics | Cairo/Skia rendering, antialiasing |
| `presentation_view` | Slides | Slide navigation, transitions, presenter mode |
| `map_view` | Interactive map | Markers, routes, layers, clustering |
| `diagram_view` | Diagrams | Flowcharts, org charts, mind maps |

### AI Components (4)

| Component | Description | Key Features |
|-----------|-------------|--------------|
| `ai_assistant` | Chat panel | Context awareness, streaming, history |
| `ai_suggestion_bar` | Inline suggestions | Real-time suggestions while typing |
| `ai_review_panel` | Draft comparison | Side-by-side review, accept/reject |
| `ai_action_menu` | AI operations | Context menu of AI actions |

### Navigation Components (5)

| Component | Description | Key Features |
|-----------|-------------|--------------|
| `file_explorer` | File browser | Tree navigation, previews, operations |
| `project_navigator` | Project structure | Navigate project hierarchy |
| `search_panel` | Full-text search | Filters, highlighting, saved searches |
| `version_history` | Revision browser | Compare versions, restore |
| `tag_manager` | Tagging | Categorize, filter, batch operations |

### Point of Sale (6)

| Component | Description | Key Features |
|-----------|-------------|--------------|
| `pos_terminal` | Sale interface | Touch-friendly, quick sale |
| `product_grid` | Product catalog | Images, categories, search |
| `cart_view` | Sale items | Quantities, discounts, totals |
| `payment_panel` | Payment processing | Multiple methods, split payment |
| `receipt_view` | Receipt display | Printing, email, history |
| `inventory_view` | Stock management | Levels, alerts, reorder |

### Book Reader (4)

| Component | Description | Key Features |
|-----------|-------------|--------------|
| `book_reader` | EPUB/PDF reader | Font control, themes, progress |
| `library_view` | Book collection | Covers, sorting, collections |
| `annotation_panel` | Highlights/notes | Multiple colors, note types |
| `reading_progress` | Progress tracking | Per-book, statistics |

### Community (5)

| Component | Description | Key Features |
|-----------|-------------|--------------|
| `feed_view` | Activity feed | Posts, reactions, infinite scroll |
| `chat_panel` | Messaging | Real-time, file sharing, groups |
| `profile_view` | User profiles | Avatar, bio, activity |
| `event_calendar` | Community events | RSVP, reminders, categories |
| `directory_view` | Member directory | Search, filters, profiles |

---

## YAML Reference

### Top-Level Structure

```yaml
apiVersion: genapp/v1
kind: application

metadata:
  name: my_application
  version: 1.0.0
  category: office
  description: Application description
  icon: assets/icon.png

window: { ... }
layout: { ... }
components: [ ... ]
data: { ... }
ai: { ... }
stream: { ... }
build: { ... }
```

### `metadata` — Application Identity

| Option | Type | Required | Description |
|--------|------|----------|-------------|
| `name` | string | ✅ | Application identifier |
| `version` | string | ✅ | Semantic version |
| `category` | string | — | `office`, `media`, `productivity`, `utility`, `community`, `commerce` |
| `description` | string | — | Free text description |
| `icon` | string | — | Path to application icon |
| `author` | string | — | Author name |
| `license` | string | — | License identifier |

### `window` — Window Configuration

| Option | Type | Default | Description |
|--------|------|---------|-------------|
| `title` | string | *required* | Window title |
| `width` | int | `1280` | Initial width |
| `height` | int | `800` | Initial height |
| `min_width` | int | `800` | Minimum width |
| `min_height` | int | `600` | Minimum height |
| `resizable` | bool | `true` | Allow resizing |
| `theme` | string | `"modern"` | `modern`, `classic`, `minimal`, `dark` |
| `accent_color` | color | `"#4A90D9"` | Primary accent color |
| `font_family` | string | `"Inter"` | Default font |
| `font_size` | int | `14` | Default font size |

### `layout` — Application Shell

```yaml
layout:
  toolbar:
    position: top
    style: ribbon
    groups:
      - name: file
        items: [new, open, save, export]
      - name: edit
        items: [undo, redo, cut, copy, paste]

  sidebar:
    position: left
    width: 260
    collapsible: true
    sections:
      - name: navigation
        widget: tree_view
        binds_to: project.structure

  statusbar:
    enabled: true
    items:
      - { type: label, binds_to: document.word_count, format: "{value} words" }
      - { type: progress, binds_to: ai.processing }

  panels:
    - name: ai_panel
      position: right
      width: 320
      component: ai_assistant
```

#### `layout.toolbar`

| Option | Type | Default | Description |
|--------|------|---------|-------------|
| `position` | string | `"top"` | `top`, `bottom` |
| `style` | string | `"ribbon"` | `ribbon`, `classic`, `minimal` |
| `groups` | list | — | Toolbar groups with items |

#### `layout.sidebar`

| Option | Type | Default | Description |
|--------|------|---------|-------------|
| `position` | string | `"left"` | `left`, `right` |
| `width` | int | `260` | Sidebar width |
| `collapsible` | bool | `true` | Allow collapse |
| `default_collapsed` | bool | `false` | Start collapsed |
| `sections` | list | — | Sidebar sections |

#### `layout.statusbar`

| Option | Type | Default | Description |
|--------|------|---------|-------------|
| `enabled` | bool | `true` | Show status bar |
| `items` | list | — | Status bar items |

### `components` — Component Composition

```yaml
components:
  - ref: text_editor
    slot: main
    config:
      mode: rich_text
      spell_check: true
      auto_save: true

  - ref: ai_assistant
    slot: panel
    config:
      capabilities: [draft, summarize, rewrite]

  - ref: chart_view
    slot: dialog
    config:
      chart_types: [bar, line, pie]
```

| Option | Type | Description |
|--------|------|-------------|
| `ref` | string | Component registry ID |
| `slot` | string | Placement: `main`, `panel`, `sidebar`, `dialog`, `embedded` |
| `config` | map | Component-specific configuration |

### `data` — gen_container Storage

```yaml
data:
  storage: gen_container
  backend: mapdb
  path: /var/lib/lowl/projects/
  cloud_sync:
    enabled: true
    provider: s3
    sync_mode: bidirectional

  schema:
    tables:
      documents:
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: title, type: text }
          - { name: content, type: blob }
          - { name: created_at, type: datetime }
        indexes:
          - { name: by_title, columns: [title] }

  memory:
    budget_bytes: 128MiB
    cache_rows: 50000
    eviction: lru
```

| Option | Type | Description |
|--------|------|-------------|
| `storage` | string | Always `gen_container` |
| `backend` | string | `mapdb`, `sqlite`, `postgresql`, `mysql`, `memory` |
| `path` | string | Local storage path |
| `cloud_sync.enabled` | bool | Enable cloud sync |
| `cloud_sync.provider` | string | `s3`, `gcs`, `azure`, `webdav` |
| `cloud_sync.sync_mode` | string | `bidirectional`, `upload_only`, `download_only` |
| `schema.tables` | map | Table definitions |
| `memory` | map | Memory governor settings |

### `ai` — AI Assistant

```yaml
ai:
  enabled: true
  provider:
    type: hybrid
    model_path: models/assistant
    cloud_endpoint: vault://ai/endpoint

  capabilities:
    - name: summarize
      prompt_template: "Summarize: {selection}"
      output: side_panel
    - name: rewrite
      prompt_template: "Rewrite in {style}: {selection}"
      output: replace_selection

  panel:
    position: right
    width: 320
    show_context: true
    show_history: true
```

| Option | Type | Description |
|--------|------|-------------|
| `enabled` | bool | Enable AI assistant |
| `provider.type` | string | `local`, `cloud`, `hybrid` |
| `provider.model_path` | string | Local model path |
| `provider.cloud_endpoint` | string | Cloud API endpoint |
| `capabilities` | list | AI capability definitions |
| `panel.position` | string | Panel position |
| `panel.width` | int | Panel width |

### `stream` — Binary Stream Output

```yaml
stream:
  enabled: true
  port: 9091
  bind: 127.0.0.1
  protocol: cppux/v2
  compression: zstd

  widget:
    title: "My App"
    width: 400
    height: 300
    shows:
      - { type: document_title, binds_to: document.title }
      - { type: progress, binds_to: ai.processing }
```

| Option | Type | Description |
|--------|------|-------------|
| `enabled` | bool | Enable binary stream |
| `port` | int | Stream port |
| `bind` | string | Bind address |
| `protocol` | string | `cppux/v1`, `cppux/v2` |
| `compression` | string | `none`, `gzip`, `zstd`, `lz4` |
| `widget` | map | Desktop widget configuration |

### `build` — Compilation Settings

```yaml
build:
  output: [glob_component, cppux_plugin, binary_stream]
  target: linux
  compiler: gcc
  configuration: Release
  cipher_repo: ../genetic_cipher
  cppux_source: ../cppux-native
  sealed: false
```

| Option | Type | Description |
|--------|------|-------------|
| `output` | list | Output forms: `glob_component`, `cppux_plugin`, `binary_stream` |
| `target` | string | `linux`, `windows`, `macos` |
| `compiler` | string | `gcc`, `clang`, `msvc` |
| `configuration` | string | `Debug`, `Release` |
| `cipher_repo` | string | Path to genetic_cipher |
| `cppux_source` | string | Path to cppux |
| `sealed` | bool | Seal output with genetic_cipher |

---

## Examples

### Example 1: Minimal Text Editor

```yaml
apiVersion: genapp/v1
kind: application

metadata:
  name: simple_editor
  version: 1.0.0
  category: office

window:
  title: "Simple Editor"
  width: 900
  height: 600
  theme: modern

layout:
  toolbar:
    style: classic
    groups:
      - { name: file, items: [new, open, save] }
      - { name: edit, items: [undo, redo, cut, copy, paste] }

  statusbar:
    items:
      - { type: label, binds_to: document.word_count, format: "{value} words" }

components:
  - ref: text_editor
    slot: main
    config:
      spell_check: true
      word_wrap: true

data:
  storage: gen_container
  backend: mapdb
  path: /var/lib/simple_editor/

build:
  output: [cppux_plugin]
  target: linux
  compiler: gcc
```

### Example 2: Word Processor with AI

```yaml
apiVersion: genapp/v1
kind: application

metadata:
  name: lowl_writer
  version: 1.0.0
  category: office
  description: "Full-featured word processor with AI assistance"

window:
  title: "LOWL Writer"
  width: 1280
  height: 800
  theme: modern
  accent_color: "#4A90D9"

layout:
  toolbar:
    style: ribbon
    groups:
      - { name: file, items: [new, open, save, export, print] }
      - { name: edit, items: [undo, redo, cut, copy, paste, find] }
      - { name: format, items: [bold, italic, underline, font_family, font_size] }
      - { name: insert, items: [image, table, chart, link] }
      - { name: ai, items: [ai_assist, ai_summarize, ai_rewrite] }

  sidebar:
    position: left
    width: 260
    sections:
      - { name: document_map, widget: tree_view, binds_to: document.structure }
      - { name: pages, widget: list_view, binds_to: document.pages }
      - { name: bookmarks, widget: list_view, binds_to: document.bookmarks }

  statusbar:
    items:
      - { type: label, binds_to: document.word_count, format: "{value} words" }
      - { type: label, binds_to: document.page_count, format: "Page {value}" }
      - { type: separator }
      - { type: label, binds_to: storage.sync_status }

components:
  - ref: text_editor
    slot: main
    config:
      mode: rich_text
      spell_check: true
      auto_save: true

  - ref: ai_assistant
    slot: panel
    config:
      capabilities: [draft, summarize, rewrite, translate, outline]

  - ref: chart_view
    slot: dialog
    config:
      chart_types: [bar, line, pie]

data:
  storage: gen_container
  backend: mapdb
  path: /var/lib/lowl/writer/
  cloud_sync:
    enabled: true
    provider: s3
    sync_mode: bidirectional

  schema:
    tables:
      documents:
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: title, type: text }
          - { name: content, type: blob }
          - { name: version, type: integer }
          - { name: modified_at, type: datetime }

      revisions:
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: document_id, type: uuid }
          - { name: content, type: blob }
          - { name: author, type: text }

ai:
  enabled: true
  provider: { type: hybrid }
  capabilities:
    - { name: draft, output: insert_at_cursor }
    - { name: summarize, output: side_panel }
    - { name: rewrite, output: replace_selection }
    - { name: translate, output: replace_selection }

stream:
  enabled: true
  port: 9091
  widget:
    title: "LOWL Writer"
    shows: [document_title, word_count, sync_status]

build:
  output: [glob_component, cppux_plugin, binary_stream]
  target: linux
  compiler: gcc
```

### Example 3: Point of Sale Terminal

```yaml
apiVersion: genapp/v1
kind: application

metadata:
  name: lowl_pos
  version: 1.0.0
  category: commerce
  description: "Point of sale terminal with inventory"

window:
  title: "LOWL POS"
  width: 1024
  height: 768
  theme: modern
  accent_color: "#2E7D32"

layout:
  toolbar:
    style: minimal
    groups:
      - { name: sale, items: [new_sale, hold_sale, void_sale] }
      - { name: products, items: [search_product, scan_barcode] }
      - { name: reports, items: [daily_report, inventory_report] }

  sidebar:
    position: right
    width: 350
    sections:
      - { name: cart, widget: cart_view, binds_to: sale.items }
      - { name: payment, widget: payment_panel, binds_to: sale.payment }

  statusbar:
    items:
      - { type: label, binds_to: sale.total, format: "Total: ${value}" }
      - { type: label, binds_to: sale.tax, format: "Tax: ${value}" }
      - { type: separator }
      - { type: label, binds_to: shift.status }

components:
  - ref: product_grid
    slot: main
    config:
      columns: 4
      show_images: true
      category_filter: true

  - ref: cart_view
    slot: sidebar
    config:
      editable_quantities: true

  - ref: payment_panel
    slot: sidebar
    config:
      methods: [cash, credit_card, debit_card, mobile_pay]

  - ref: receipt_view
    slot: dialog

  - ref: inventory_view
    slot: dialog
    config:
      low_stock_threshold: 5

data:
  storage: gen_container
  backend: sqlite
  path: /var/lib/lowl/pos/

  schema:
    tables:
      products:
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: sku, type: text, unique: true }
          - { name: name, type: text }
          - { name: price, type: decimal, precision: 2 }
          - { name: stock_quantity, type: integer }
          - { name: category_id, type: uuid }

      sales:
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: total, type: decimal, precision: 2 }
          - { name: payment_method, type: text }
          - { name: status, type: text }
          - { name: created_at, type: datetime }

      sale_items:
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: sale_id, type: uuid }
          - { name: product_id, type: uuid }
          - { name: quantity, type: integer }
          - { name: unit_price, type: decimal, precision: 2 }

build:
  output: [glob_component, cppux_plugin]
  target: linux
  compiler: gcc
```

### Example 4: Book Reader with Library

```yaml
apiVersion: genapp/v1
kind: application

metadata:
  name: lowl_reader
  version: 1.0.0
  category: reading
  description: "Book reader with beautiful typography"

window:
  title: "LOWL Reader"
  width: 900
  height: 700
  theme: minimal
  accent_color: "#8B6914"

layout:
  toolbar:
    style: minimal
    groups:
      - { name: library, items: [open_library, import_book, search] }
      - { name: reading, items: [font_size_up, font_size_down, theme_light, theme_dark] }
      - { name: navigate, items: [table_of_contents, bookmarks, notes] }

  sidebar:
    position: left
    width: 280
    sections:
      - { name: library, widget: library_view, binds_to: library.books }
      - { name: toc, widget: tree_view, binds_to: book.table_of_contents }
      - { name: bookmarks, widget: list_view, binds_to: book.bookmarks }

  statusbar:
    items:
      - { type: label, binds_to: book.title }
      - { type: progress, binds_to: reading.progress, width: 200 }
      - { type: label, binds_to: reading.progress, format: "{value}%" }

components:
  - ref: book_reader
    slot: main
    config:
      formats: [epub, pdf, mobi, txt]
      font_family: "Georgia"
      font_size: 18
      line_spacing: 1.6
      themes:
        light: { background: "#FFFFFF", text: "#333333" }
        dark: { background: "#1A1A2E", text: "#E0E0E0" }
        sepia: { background: "#F4ECD8", text: "#5B4636" }

  - ref: library_view
    slot: sidebar
    config:
      show_covers: true
      sort_by: last_read

  - ref: annotation_panel
    slot: panel
    config:
      highlight_colors: ["#FFEB3B", "#4CAF50", "#2196F3", "#F44336"]

  - ref: ai_assistant
    slot: panel
    config:
      capabilities: [summarize, explain, define, discuss]

data:
  storage: gen_container
  backend: mapdb
  path: /var/lib/lowl/reader/

  schema:
    tables:
      books:
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: title, type: text }
          - { name: author, type: text }
          - { name: content, type: blob }
          - { name: format, type: text }
          - { name: cover_image, type: blob, nullable: true }
          - { name: reading_position, type: json, nullable: true }

      annotations:
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: book_id, type: uuid }
          - { name: annotation_type, type: text }
          - { name: content, type: text }
          - { name: position, type: json }

build:
  output: [glob_component, cppux_plugin, binary_stream]
  target: linux
  compiler: gcc
```

### Example 5: Community Lounge

```yaml
apiVersion: genapp/v1
kind: application

metadata:
  name: lowl_lounge
  version: 1.0.0
  category: community
  description: "Community lounge and gathering space"

window:
  title: "LOWL Lounge"
  width: 1100
  height: 750
  theme: modern
  accent_color: "#FF7043"

layout:
  toolbar:
    style: minimal
    groups:
      - { name: community, items: [feed, events, directory, map] }
      - { name: create, items: [new_post, new_event, share_photo] }
      - { name: messages, items: [inbox, compose] }

  sidebar:
    position: left
    width: 240
    sections:
      - { name: spaces, widget: list_view, binds_to: community.spaces }
      - { name: members, widget: directory_view, binds_to: community.members }
      - { name: events, widget: event_calendar, binds_to: community.events }

components:
  - ref: feed_view
    slot: main
    config:
      post_types: [text, photo, event, poll]
      infinite_scroll: true

  - ref: chat_panel
    slot: panel
    config:
      group_chat: true
      file_sharing: true

  - ref: event_calendar
    slot: dialog
    config:
      view_modes: [month, week, list]

  - ref: map_view
    slot: dialog
    config:
      show_events: true
      show_places: true

  - ref: ai_assistant
    slot: panel
    config:
      capabilities: [summarize_feed, suggest_events, draft_post]

data:
  storage: gen_container
  backend: sqlite
  path: /var/lib/lowl/lounge/
  cloud_sync: { enabled: true, provider: s3 }

build:
  output: [glob_component, cppux_plugin, binary_stream]
  target: linux
  compiler: gcc
```

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                          gen_app.py                                  │
│   1. Load YAML    2. Resolve Components    3. Emit    4. Build      │
└────────────────────────────┬────────────────────────────────────────┘
                             │
              ┌──────────────┼──────────────┐
              ▼              ▼              ▼
        ┌──────────┐  ┌──────────┐  ┌──────────────┐
        │ UI       │  │ Data     │  │ AI           │
        │ Components│  │ Layer    │  │ Integration  │
        └────┬─────┘  └────┬─────┘  └──────┬───────┘
             │             │               │
             ▼             ▼               ▼
        ┌──────────┐  ┌──────────┐  ┌──────────────┐
        │ cppux    │  │ gen_     │  │ AI Panel     │
        │ widgets  │  │ container│  │ Capabilities │
        └──────────┘  └──────────┘  └──────────────┘
                             │
              ┌──────────────┼──────────────┐
              ▼              ▼              ▼
        ┌──────────┐  ┌──────────┐  ┌──────────────┐
        │ mapdb    │  │ sqlite   │  │ postgresql   │
        │ (local)  │  │ (local)  │  │ (enterprise) │
        └──────────┘  └──────────┘  └──────────────┘
              │
              ▼
        ┌──────────────┐
        │ Cloud Sync   │
        │ S3/GCS/Azure │
        └──────────────┘
```

### Output Structure

```
gen/
└── my_app/
    ├── components/              # Component YAML definitions
    │   ├── text_editor.yaml
    │   ├── ai_assistant.yaml
    │   └── chart_view.yaml
    ├── my_app_data.yaml         # gen_container definition
    ├── my_app_stream.yaml       # Binary stream server
    ├── my_app_shell.hpp         # Application shell
    ├── my_app_ai.hpp            # AI integration
    ├── app_manifest.json        # Component inventory
    └── build/                   # Compiled output
        ├── libmy_app.so         # cppux plugin
        ├── libmy_app_data.so    # Data layer
        └── my_app_stream        # Stream server
```

---

## Application Templates

| Template | Category | Description |
|----------|----------|-------------|
| `word_processor` | office | Rich text document editor |
| `spreadsheet` | office | Spreadsheet with formulas |
| `presentation` | office | Slide-based presentations |
| `video_editor` | media | Multi-track video editing |
| `film_producer` | media | Film production pipeline |
| `photo_organizer` | media | Photo library and editing |
| `audio_studio` | media | Music and audio production |
| `book_reader` | reading | EPUB/PDF reader with fonts |
| `library_reader` | reading | Library catalog and reader |
| `personal_assistant` | productivity | Next-gen personal attendant |
| `pos_terminal` | commerce | Point of sale / cash register |
| `lounge` | community | Social lounge / gathering space |
| `neighborhood` | community | Neighborhood community app |
| `project_library` | productivity | Universal project manager |
| `news_desk` | information | News and context reader |
| `travel_planner` | utility | Journey and trip planning |
| `map_notebook` | utility | Map-centered notes |
| `ai_studio` | creative | Personal AI creative studio |

```bash
# List templates
python gen_app.py template --list

# Generate a template
python gen_app.py template --kind word_processor -o my_app.yaml
```

---

## CLI Reference

```bash
gen_app.py <command> [options]
```

### Commands

| Command | Description |
|---------|-------------|
| `build` | Build an application from YAML definition |
| `template` | List or copy an application template |
| `lint` | Validate a definition without building |
| `components` | List available components |

### Build Options

| Option | Description |
|--------|-------------|
| `definition` | Path to YAML definition file |
| `-o, --out` | Output directory |
| `--gen-data-component` | Path to gen_data_component.py |
| `--verbose` | Show detailed output |

### Template Options

| Option | Description |
|--------|-------------|
| `--kind` | Template type (default: word_processor) |
| `-o, --output` | Output file path |
| `--list` | List available templates |

### Examples

```bash
# Build an application
python gen_app.py build my_app.yaml -o gen/

# List templates
python gen_app.py template --list

# Generate a template
python gen_app.py template --kind pos_terminal -o my_pos.yaml

# List components
python gen_app.py components
```

---

## Integration

### With gen_data_component

Components generate definitions compatible with gen_data_component:

```bash
python gen_data_component.py components/text_editor.yaml --build
```

### With gen_container

The data layer uses gen_container for unified database access:

```yaml
data:
  storage: gen_container
  backend: mapdb
  schema:
    tables:
      documents: { ... }
```

### With genetic_cipher

Enable sealed storage for encrypted data:

```yaml
build:
  sealed: true
  cipher_repo: ../genetic_cipher
```

### With gen_webserver

Binary stream output can be served via gen_webserver:

```yaml
stream:
  enabled: true
  port: 9091
```

### With cppux

Generated applications are cppux plugins loadable by any cppux runtime:

```cpp
#include <cppux/plugin_sdk.h>

auto component = cppux::load_component("libmy_app.so");
component.call("my_app_component_create");
component.call("my_app_component_start");
```

---

## Error Codes

| Code | Meaning |
|------|---------|
| A001 | Invalid application name |
| A002 | Invalid category |
| A010 | No components defined |
| A011 | Unknown component reference |
| A012 | Invalid slot type |
| A020 | Invalid data backend |
| A021 | Missing schema definition |
| A030 | Invalid AI provider type |
| A031 | Unknown AI capability |
| A040 | Invalid stream protocol |
| A050 | Invalid build target |
| A051 | Invalid compiler |
| A052 | Invalid output type |

---

## Contributing

Pull requests welcome. Please run validation before submitting:

```bash
python gen_app.py lint examples/*.yaml
```

---

## License

MIT — see [LICENSE](LICENSE)

---

## Related Projects

| Project | Description |
|---------|-------------|
| [gen_data_component](https://github.com/amatarazzoconsulting/gen_data_component) | YAML → C++ data components |
| [genetic_cipher](https://github.com/amatarazzoconsulting/genetic_cipher) | Genetic cipher component factory |
| [gen_kernel](https://github.com/amatarazzoconsulting/gen_kernel) | YAML-driven OS build factory |
| [gen_webserver](https://github.com/amatarazzoconsulting/gen_webserver) | YAML-driven web server factory |
| [cppux](https://github.com/amatarazzoconsulting/cppux) | Cross-platform C++ GUI runtime |

---

<p align="center">
  <sub>Part of the GenContainer family · (c) 2026 Anthony Matarazzo</sub>
</p>
```
